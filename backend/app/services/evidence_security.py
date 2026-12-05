import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, Protocol

from app.core.audit import InMemoryAuditLog
from app.core.authz import (
    GrievanceAccessSubject,
    authorize_case_mutation,
    authorize_case_read,
)
from app.core.errors import AppError
from app.schemas.auth import AdministratorIdentity
from app.schemas.evidence import (
    EvidenceMediaKindLiteral,
    EvidenceMetadataResponse,
    EvidenceScanStatusLiteral,
)

DEFAULT_MAX_EVIDENCE_BYTES = 10 * 1024 * 1024  # 10 MiB V1 baseline (PROP-08 aligned)

_FORBIDDEN_EXECUTABLE_PREFIXES = (
    b"MZ",  # PE/COFF Windows executable / DLL
    b"\x7fELF",  # ELF executable / shared object
    b"\xfe\xed\xfa\xce",  # Mach-O 32-bit
    b"\xce\xfa\xed\xfe",
    b"\xfe\xed\xfa\xcf",  # Mach-O 64-bit
    b"\xcf\xfa\xed\xfe",
    b"\xca\xfe\xba\xbe",  # Universal Mach-O / Java class
    b"#!",  # Unix shell/script shebang
)

_ACTIVE_WEB_MARKUP_RE = re.compile(
    rb"<\s*(?:!doctype\s+html|html|script|svg|iframe|object|embed)\b",
    re.IGNORECASE,
)

_EXT_TO_ALLOWED_MIMES: dict[str, set[str]] = {
    ".pdf": {"application/pdf"},
    ".png": {"image/png"},
    ".jpg": {"image/jpeg"},
    ".jpeg": {"image/jpeg"},
    ".webp": {"image/webp"},
    ".wav": {"audio/wav", "audio/x-wav"},
    ".ogg": {"audio/ogg"},
    ".mp3": {"audio/mpeg"},
    ".mp4": {"video/mp4", "audio/mp4"},
    ".m4a": {"audio/mp4", "video/mp4"},
    ".webm": {"video/webm", "audio/webm"},
    ".txt": {"text/plain"},
    ".log": {"text/plain"},
    ".csv": {"text/plain", "text/csv"},
}

_MIME_TO_MEDIA_KIND: dict[str, EvidenceMediaKindLiteral] = {
    "application/pdf": "document",
    "text/plain": "document",
    "image/png": "image",
    "image/jpeg": "image",
    "image/webp": "image",
    "audio/wav": "audio",
    "audio/ogg": "audio",
    "audio/mpeg": "audio",
    "audio/mp4": "audio",
    "audio/webm": "audio",
    "video/mp4": "video",
    "video/webm": "video",
}


class EvidenceValidationError(ValueError):
    """Raised when filename, signature, or MIME type violates evidence policy."""


@dataclass(frozen=True, slots=True)
class ValidatedSignatureResult:
    """Authoritative file type & MIME determined from binary magic bytes."""

    sanitized_filename: str
    validated_mime_type: str
    media_kind: EvidenceMediaKindLiteral
    supports_inline_preview: bool
    supports_media_streaming: bool


@dataclass(frozen=True, slots=True)
class MalwareScanResult:
    """Scanner verdict isolating unscanned/failed states cleanly from CLEAN."""

    scan_status: EvidenceScanStatusLiteral
    scanner_id: str | None
    scanner_version: str | None
    scanned_at: datetime | None
    detail: str


class MalwareScannerProvider(Protocol):
    """Replaceable malware scanner contract (ClamAV clamd sidecar compatible)."""

    scanner_id: str

    def scan_file(self, file_path: Path, *, sha256_checksum: str) -> MalwareScanResult: ...


class UnavailableMalwareScannerProvider:
    """Fail-closed default scanner preserving SCAN_UNAVAILABLE instead of faking CLEAN."""

    scanner_id = "NONE"

    def scan_file(self, file_path: Path, *, sha256_checksum: str) -> MalwareScanResult:
        _ = (file_path, sha256_checksum)
        return MalwareScanResult(
            scan_status="SCAN_UNAVAILABLE",
            scanner_id=None,
            scanner_version=None,
            scanned_at=None,
            detail=(
                "Malware scanner unavailable (clamd sidecar not connected); "
                "evidence remains quarantined and blocked from preview or download."
            ),
        )


def evaluate_scanner_verdict(
    scanner: MalwareScannerProvider,
    file_path: Path,
    *,
    sha256_checksum: str,
) -> MalwareScanResult:
    """Run malware scanner safely; scanner errors fail closed as SCAN_FAILED."""
    try:
        return scanner.scan_file(file_path, sha256_checksum=sha256_checksum)
    except Exception:
        return MalwareScanResult(
            scan_status="SCAN_FAILED",
            scanner_id=getattr(scanner, "scanner_id", None),
            scanner_version=None,
            scanned_at=datetime.now(UTC),
            detail="Malware scanner execution failed; file remains quarantined.",
        )


def sanitize_display_filename(raw_filename: str) -> str:
    """Reject traversal, control characters, scripts, and unsafe path separators."""
    if not raw_filename or "\x00" in raw_filename:
        raise EvidenceValidationError("Invalid empty or NUL-byte filename.")
    if ".." in raw_filename or "/" in raw_filename or "\\" in raw_filename:
        raise EvidenceValidationError(
            "Path traversal segments and directory separators are prohibited in filenames."
        )
    cleaned = re.sub(r"[\x00-\x1f\x7f]", "", raw_filename).strip()
    if not cleaned or cleaned.startswith("."):
        raise EvidenceValidationError("Hidden or malformed evidence filenames are prohibited.")
    if re.search(r"[<>\"'`]|javascript:|onerror\s*=|onload\s*=", cleaned, re.IGNORECASE):
        raise EvidenceValidationError("Unsafe characters rejected in evidence filename.")
    if len(cleaned) > 255:
        raise EvidenceValidationError("Evidence filename exceeds 255 characters.")
    return cleaned


def _detect_magic_mime(header: bytes, ext: str) -> str | None:
    if any(header.startswith(prefix) for prefix in _FORBIDDEN_EXECUTABLE_PREFIXES):
        raise EvidenceValidationError(
            "Executable binary signatures (PE/ELF/Mach-O/script) are strictly prohibited."
        )
    if _ACTIVE_WEB_MARKUP_RE.search(header[:2048]):
        raise EvidenceValidationError(
            "Active HTML, SVG, or script content is strictly prohibited in evidence uploads."
        )

    if header.startswith(b"%PDF-"):
        return "application/pdf"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if header.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "image/webp"
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WAVE":
        return "audio/wav"
    if header.startswith(b"OggS"):
        return "audio/ogg"
    if header.startswith(b"ID3") or (
        len(header) >= 2 and header[0] == 0xFF and (header[1] & 0xE6) in (0xE2, 0xE0)
    ):
        return "audio/mpeg"
    if len(header) >= 12 and header[4:8] == b"ftyp":
        return "audio/mp4" if ext == ".m4a" else "video/mp4"
    if header.startswith(b"\x1a\x45\xdf\xa3"):
        return "audio/webm" if "audio" in ext else "video/webm"

    if ext in {".txt", ".log", ".csv"}:
        if b"\x00" in header[:2048]:
            raise EvidenceValidationError("Binary null bytes rejected inside text evidence.")
        try:
            header[:4096].decode("utf-8")
        except UnicodeDecodeError as exc:
            raise EvidenceValidationError(
                "Text evidence upload is not valid UTF-8 content."
            ) from exc
        return "text/plain"

    return None


def validate_file_signature(
    header_bytes: bytes,
    *,
    raw_filename: str,
    declared_mime_type: str,
) -> ValidatedSignatureResult:
    """Validate filename, extension, declared MIME, and binary magic signature together."""
    safe_name = sanitize_display_filename(raw_filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in _EXT_TO_ALLOWED_MIMES:
        raise EvidenceValidationError(
            f"File extension '{ext or 'none'}' is not on the authorized evidence allowlist."
        )

    normalized_declared = declared_mime_type.split(";", 1)[0].strip().lower()
    if not normalized_declared or normalized_declared not in _EXT_TO_ALLOWED_MIMES[ext]:
        raise EvidenceValidationError(
            f"Declared MIME type '{normalized_declared}' is invalid for extension '{ext}'."
        )

    detected_mime = _detect_magic_mime(header_bytes, ext)
    if detected_mime is None:
        raise EvidenceValidationError(
            "Unable to validate binary magic signature against allowed evidence types."
        )

    # Normalize audio/x-wav -> audio/wav and text/csv -> text/plain expectations.
    canonical_declared = (
        "audio/wav"
        if normalized_declared == "audio/x-wav"
        else ("text/plain" if normalized_declared == "text/csv" else normalized_declared)
    )
    if detected_mime != canonical_declared:
        # Allow MP4/WebM container declared as either audio/* or video/* cleanly.
        compatible_pair = {detected_mime, canonical_declared} in (
            {"video/mp4", "audio/mp4"},
            {"video/webm", "audio/webm"},
        )
        if not compatible_pair:
            raise EvidenceValidationError(
                f"Declared MIME '{normalized_declared}' mismatches validated binary "
                f"signature '{detected_mime}'."
            )
        final_mime = canonical_declared
    else:
        final_mime = detected_mime

    media_kind = _MIME_TO_MEDIA_KIND[final_mime]
    return ValidatedSignatureResult(
        sanitized_filename=safe_name,
        validated_mime_type=final_mime,
        media_kind=media_kind,
        supports_inline_preview=media_kind in {"image", "document"},
        supports_media_streaming=media_kind in {"audio", "video"},
    )


def authorize_evidence_upload(
    *,
    actor: AdministratorIdentity,
    grievance: GrievanceAccessSubject,
    audit_log: InMemoryAuditLog,
    request_id: str,
) -> None:
    """Enforce case read scope + non-readonly mutation authority for evidence uploads."""
    authorize_case_mutation(
        actor=actor,
        grievance=grievance,
        audit_log=audit_log,
        request_id=request_id,
    )


def authorize_evidence_access(
    *,
    actor: AdministratorIdentity,
    grievance: GrievanceAccessSubject,
    evidence: EvidenceMetadataResponse,
    audit_log: InMemoryAuditLog,
    request_id: str,
) -> None:
    """Re-verify case access, sensitive clearance, and CLEAN scan status before access."""
    authorize_case_read(
        actor=actor,
        grievance=grievance,
        audit_log=audit_log,
        request_id=request_id,
    )
    if evidence.grievance_id != grievance.grievance_id:
        audit_log.record(
            event_type="ACCESS_DENIED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance.grievance_id}:evidence:{evidence.evidence_id}",
            outcome="DENIED",
            reason_code="CROSS_GRIEVANCE_EVIDENCE_MISMATCH",
            request_id=request_id,
        )
        raise AppError(
            status_code=404,
            code="EVIDENCE_NOT_FOUND",
            title="Evidence Not Found",
            message="Requested evidence item does not belong to this grievance.",
        )

    can_view_sensitive = (
        actor.permissions.can_view_sensitive_fields
        and actor.sensitive_clearance
        and "ROLE_READONLY_AUDITOR" not in actor.roles
    )
    if (
        evidence.sensitivity_level in {"SENSITIVE_PII", "RESTRICTED_SAFEGUARDING"}
        and not can_view_sensitive
    ):
        audit_log.record(
            event_type="ACCESS_DENIED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance.grievance_id}:evidence:{evidence.evidence_id}",
            outcome="DENIED",
            reason_code="SENSITIVE_EVIDENCE_CLEARANCE_REQUIRED",
            request_id=request_id,
        )
        raise AppError(
            status_code=403,
            code="FORBIDDEN_SENSITIVE_EVIDENCE",
            title="Sensitive Evidence Clearance Required",
            message=(
                "Accessing sensitive or safeguarding evidence requires explicit clearance."
            ),
        )

    if (
        evidence.quarantine_state != "RELEASED"
        or evidence.scan_status != "CLEAN"
        or evidence.availability_status != "AVAILABLE"
    ):
        audit_log.record(
            event_type="ACCESS_DENIED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=f"grievance:{grievance.grievance_id}:evidence:{evidence.evidence_id}",
            outcome="DENIED",
            reason_code=f"EVIDENCE_BLOCKED_{evidence.scan_status}",
            request_id=request_id,
        )
        raise AppError(
            status_code=423,
            code="EVIDENCE_QUARANTINED_OR_UNSCANNED",
            title="Evidence Quarantined or Unscanned",
            message=(
                f"Evidence access is blocked while scan_status='{evidence.scan_status}' "
                f"and quarantine_state='{evidence.quarantine_state}'."
            ),
        )


def build_evidence_response_headers(
    evidence: EvidenceMetadataResponse,
    *,
    disposition: Literal["attachment", "inline"] = "attachment",
) -> dict[str, str]:
    """Return hardened headers preventing content sniffing and active rendering."""
    safe_name = sanitize_display_filename(evidence.original_display_filename)
    mode = (
        "inline"
        if disposition == "inline" and evidence.supports_inline_preview
        else "attachment"
    )
    return {
        "Content-Type": evidence.validated_mime_type,
        "Content-Disposition": f'{mode}; filename="{safe_name}"',
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'none'; sandbox",
        "Cache-Control": "no-store, private",
        "Pragma": "no-cache",
        "Vary": "Cookie",
    }
