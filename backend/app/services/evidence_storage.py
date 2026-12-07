import hashlib
import os
import re
import time
import uuid
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

_OPAQUE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$")


class StorageSecurityError(PermissionError):
    """Raised when a storage path escapes the private root or uses unsafe identifiers."""


class EvidenceSizeLimitError(ValueError):
    """Raised when a streamed upload exceeds the configured byte limit."""


class EmptyUploadError(ValueError):
    """Raised when a streamed upload contains zero bytes."""


class MissingStorageObjectError(FileNotFoundError):
    """Raised when an expected evidence object is absent from private storage."""


class InvalidByteRangeError(ValueError):
    """Raised when an HTTP Range header is malformed or outside object bounds."""


@dataclass(frozen=True, slots=True)
class QuarantineStreamResult:
    """Integrity metadata produced strictly via chunked streaming write."""

    opaque_quarantine_id: str
    size_bytes: int
    sha256_checksum: str


@dataclass(frozen=True, slots=True)
class ByteRangeSpec:
    """Resolved inclusive HTTP Range bounds for partial media streaming (206)."""

    start: int
    end: int
    total_size: int

    @property
    def content_length(self) -> int:
        return self.end - self.start + 1

    @property
    def content_range_header(self) -> str:
        return f"bytes {self.start}-{self.end}/{self.total_size}"


def resolve_http_byte_range(
    range_header: str | None,
    *,
    total_size: int,
    max_chunk_bytes: int = 2 * 1024 * 1024,
) -> ByteRangeSpec | None:
    """Parse a single HTTP byte range (bytes=start-end) for seeking playback."""
    if total_size <= 0:
        raise MissingStorageObjectError("Cannot stream empty or missing storage object.")
    if range_header is None or not range_header.strip():
        return None
    raw = range_header.strip()
    if "," in raw or not raw.lower().startswith("bytes="):
        raise InvalidByteRangeError("Only single explicit 'bytes=' ranges are supported.")
    spec = raw[6:].strip()
    if "-" not in spec:
        raise InvalidByteRangeError("Malformed byte range specification.")
    start_str, end_str = spec.split("-", 1)
    if not start_str and not end_str:
        raise InvalidByteRangeError("Empty byte range bounds.")

    if not start_str:
        # Suffix byte range: bytes=-N
        try:
            suffix_len = int(end_str)
        except ValueError as exc:
            raise InvalidByteRangeError("Invalid suffix byte length.") from exc
        if suffix_len <= 0:
            raise InvalidByteRangeError("Suffix byte length must be positive.")
        start = max(0, total_size - suffix_len)
        end = total_size - 1
        return ByteRangeSpec(start=start, end=end, total_size=total_size)

    try:
        start = int(start_str)
    except ValueError as exc:
        raise InvalidByteRangeError("Invalid range start byte offset.") from exc
    if start < 0 or start >= total_size:
        raise InvalidByteRangeError("Requested range start exceeds object size.")

    if end_str:
        try:
            end = int(end_str)
        except ValueError as exc:
            raise InvalidByteRangeError("Invalid range end byte offset.") from exc
        if end < start:
            raise InvalidByteRangeError("Range end offset cannot precede start offset.")
        end = min(end, total_size - 1)
    else:
        end = min(start + max_chunk_bytes - 1, total_size - 1)

    return ByteRangeSpec(start=start, end=end, total_size=total_size)


class EvidenceStorageProvider(Protocol):
    """Replaceable private evidence binary backend (local FS dev -> S3-compatible later)."""

    provider_id: str

    def put_quarantine_stream(
        self,
        chunks: Iterable[bytes],
        *,
        max_bytes: int,
    ) -> QuarantineStreamResult: ...

    def promote_to_immutable(
        self,
        *,
        opaque_quarantine_id: str,
        target_storage_key: str,
        expected_sha256: str,
    ) -> str: ...

    def discard_quarantine(self, opaque_quarantine_id: str) -> None: ...

    def object_exists(self, storage_key: str) -> bool: ...

    def verify_object_checksum(self, storage_key: str, expected_sha256: str) -> bool: ...

    def open_range_stream(
        self,
        storage_key: str,
        *,
        byte_range: ByteRangeSpec | None = None,
        chunk_size: int = 65536,
    ) -> Iterator[bytes]: ...


def _validate_opaque_identifier(identifier: str) -> str:
    if (
        not identifier
        or ".." in identifier
        or "/" in identifier
        or "\\" in identifier
        or "\x00" in identifier
        or not _OPAQUE_SEGMENT_RE.fullmatch(identifier)
    ):
        raise StorageSecurityError(
            "Opaque storage identifier failed traversal and character validation."
        )
    return identifier


def _ensure_private_storage_root(root_dir: Path) -> Path:
    if root_dir.is_symlink():
        raise StorageSecurityError("Private evidence storage root cannot be a symlink.")
    resolved = root_dir.resolve()
    parts = [part.lower() for part in resolved.parts]
    for forbidden_parent in ("frontend", "public", "dist", "static"):
        if forbidden_parent in parts:
            raise StorageSecurityError(
                f"Private evidence storage cannot reside inside '{forbidden_parent}'."
            )
    return resolved


class LocalPrivateEvidenceStorageProvider:
    """Private filesystem storage separating quarantined uploads from immutable objects."""

    provider_id = "LOCAL_PRIVATE_FS"

    def __init__(self, root_dir: Path) -> None:
        self._root = _ensure_private_storage_root(root_dir)
        quarantine_raw = self._root / "quarantine"
        objects_raw = self._root / "objects"
        if quarantine_raw.is_symlink() or objects_raw.is_symlink():
            raise StorageSecurityError(
                "Quarantine and immutable object directories must not be symlinks."
            )
        quarantine_raw.mkdir(parents=True, exist_ok=True)
        objects_raw.mkdir(parents=True, exist_ok=True)
        self._quarantine_dir = quarantine_raw.resolve()
        self._objects_dir = objects_raw.resolve()

    @property
    def root_dir(self) -> Path:
        return self._root

    def _quarantine_path(self, opaque_id: str) -> Path:
        safe_id = _validate_opaque_identifier(opaque_id)
        raw_candidate = self._quarantine_dir / f"{safe_id}.part"
        if raw_candidate.is_symlink():
            raise StorageSecurityError("Symlinks are prohibited inside quarantine storage.")
        candidate = raw_candidate.resolve()
        if candidate.parent != self._quarantine_dir:
            raise StorageSecurityError("Quarantine path escaped quarantine root.")
        return candidate

    def _object_path(self, storage_key: str) -> Path:
        safe_key = _validate_opaque_identifier(storage_key)
        raw_candidate = self._objects_dir / safe_key
        if raw_candidate.is_symlink():
            raise StorageSecurityError("Symlinks are prohibited inside immutable storage.")
        candidate = raw_candidate.resolve()
        if candidate.parent != self._objects_dir:
            raise StorageSecurityError("Storage object path escaped objects root.")
        return candidate

    def get_quarantine_file_path(self, opaque_quarantine_id: str) -> Path:
        """Internal validated filesystem handle for quarantine scanning/validation."""
        path = self._quarantine_path(opaque_quarantine_id)
        if not path.is_file():
            raise MissingStorageObjectError(
                f"Quarantined upload '{opaque_quarantine_id}' is missing."
            )
        return path

    def get_object_file_path(self, storage_key: str) -> Path:
        """Internal validated filesystem handle for OCR or integrity verification only."""
        path = self._object_path(storage_key)
        if not path.is_file():
            raise MissingStorageObjectError(f"Evidence object '{storage_key}' is missing.")
        return path

    def quarantine_exists(self, opaque_quarantine_id: str) -> bool:
        try:
            return self._quarantine_path(opaque_quarantine_id).is_file()
        except StorageSecurityError:
            return False

    def compensate_rollback_promoted_object(self, storage_key: str) -> None:
        """Compensating cleanup invoked solely when DB commit fails right after promotion."""
        obj = self._object_path(storage_key)
        if obj.is_file():
            os.chmod(obj, 0o600)
            obj.unlink(missing_ok=True)

    def cleanup_orphan_quarantine_files(
        self,
        *,
        referenced_quarantine_ids: set[str],
        min_age_seconds: int = 3600,
    ) -> int:
        """Remove unreferenced stale quarantine .part files left by interrupted uploads."""
        removed = 0
        cutoff = time.time() - max(0, min_age_seconds)
        for entry in self._quarantine_dir.iterdir():
            if entry.is_symlink() or not entry.is_file() or entry.suffix != ".part":
                continue
            q_id = entry.stem
            if q_id in referenced_quarantine_ids:
                continue
            if min_age_seconds == 0 or entry.stat().st_mtime <= cutoff:
                entry.unlink(missing_ok=True)
                removed += 1
        return removed

    def put_quarantine_stream(
        self,
        chunks: Iterable[bytes],
        *,
        max_bytes: int,
    ) -> QuarantineStreamResult:
        """Stream chunks cleanly to quarantine with bounded size and cleanup on error."""
        opaque_id = f"q_{uuid.uuid4().hex}"
        temp_path = self._quarantine_path(opaque_id)
        digest = hashlib.sha256()
        total = 0

        try:
            with temp_path.open("wb") as handle:
                for chunk in chunks:
                    if not chunk:
                        continue
                    total += len(chunk)
                    if total > max_bytes:
                        raise EvidenceSizeLimitError(
                            f"Uploaded file exceeded configured maximum of {max_bytes} bytes."
                        )
                    digest.update(chunk)
                    handle.write(chunk)

            if total == 0:
                raise EmptyUploadError("Uploaded evidence stream contained zero bytes.")
            os.chmod(temp_path, 0o600)
            return QuarantineStreamResult(
                opaque_quarantine_id=opaque_id,
                size_bytes=total,
                sha256_checksum=digest.hexdigest(),
            )
        except Exception:
            temp_path.unlink(missing_ok=True)
            raise

    def promote_to_immutable(
        self,
        *,
        opaque_quarantine_id: str,
        target_storage_key: str,
        expected_sha256: str,
    ) -> str:
        """Promote CLEAN quarantine artifact to immutable storage without overwrite."""
        src = self._quarantine_path(opaque_quarantine_id)
        if not src.is_file():
            raise MissingStorageObjectError(
                f"Quarantined upload '{opaque_quarantine_id}' is missing."
            )
        dst = self._object_path(target_storage_key)
        if dst.exists():
            raise FileExistsError(
                f"Target storage key '{target_storage_key}' already exists (no overwrite)."
            )

        # Re-hash quarantined file stream before promotion to detect tampering/corruption.
        digest = hashlib.sha256()
        with src.open("rb") as handle:
            while buf := handle.read(65536):
                digest.update(buf)
        if digest.hexdigest() != expected_sha256:
            raise StorageSecurityError(
                "Quarantined evidence checksum mismatch detected before promotion."
            )

        src.replace(dst)
        os.chmod(dst, 0o440)
        return target_storage_key

    def discard_quarantine(self, opaque_quarantine_id: str) -> None:
        """Delete failed, infected, or aborted quarantine artifacts."""
        self._quarantine_path(opaque_quarantine_id).unlink(missing_ok=True)

    def object_exists(self, storage_key: str) -> bool:
        return self._object_path(storage_key).is_file()

    def get_object_size(self, storage_key: str) -> int:
        obj = self._object_path(storage_key)
        if not obj.is_file():
            raise MissingStorageObjectError(f"Evidence object '{storage_key}' is missing.")
        return obj.stat().st_size

    def verify_object_checksum(self, storage_key: str, expected_sha256: str) -> bool:
        obj = self._object_path(storage_key)
        if not obj.is_file():
            raise MissingStorageObjectError(f"Evidence object '{storage_key}' is missing.")
        digest = hashlib.sha256()
        with obj.open("rb") as handle:
            while buf := handle.read(65536):
                digest.update(buf)
        return digest.hexdigest() == expected_sha256

    def open_range_stream(
        self,
        storage_key: str,
        *,
        byte_range: ByteRangeSpec | None = None,
        chunk_size: int = 65536,
    ) -> Iterator[bytes]:
        obj = self._object_path(storage_key)
        if not obj.is_file():
            raise MissingStorageObjectError(
                f"Evidence object '{storage_key}' could not be located in storage."
            )
        total_size = obj.stat().st_size
        start = byte_range.start if byte_range else 0
        end = byte_range.end if byte_range else (total_size - 1)
        remaining = max(0, end - start + 1)

        def _stream() -> Iterator[bytes]:
            with obj.open("rb") as handle:
                handle.seek(start)
                left = remaining
                while left > 0:
                    data = handle.read(min(chunk_size, left))
                    if not data:
                        break
                    left -= len(data)
                    yield data

        return _stream()
