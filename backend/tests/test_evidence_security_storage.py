import hashlib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from app.core.audit import InMemoryAuditLog
from app.core.errors import AppError
from app.core.personas import DEV_PERSONAS
from app.schemas.evidence import EvidenceMetadataResponse
from app.services.evidence_security import (
    EvidenceValidationError,
    MalwareScanResult,
    UnavailableMalwareScannerProvider,
    authorize_evidence_access,
    authorize_evidence_upload,
    build_evidence_response_headers,
    evaluate_scanner_verdict,
    sanitize_display_filename,
    validate_file_signature,
)
from app.services.evidence_storage import (
    EmptyUploadError,
    EvidenceSizeLimitError,
    InvalidByteRangeError,
    LocalPrivateEvidenceStorageProvider,
    MissingStorageObjectError,
    StorageSecurityError,
    resolve_http_byte_range,
)
from app.services.grievance_repo import InMemoryMockGrievanceRepository
from app.services.ocr_provider import (
    OcrInput,
    UnavailableOcrProvider,
    ensure_ocr_transmission_allowed,
    safe_extract_ocr,
)


def _sample_metadata(
    *,
    evidence_id: str = "evd_01",
    grievance_id: str = "CIP-DEMO-2026-0042",
    scan_status: str = "CLEAN",
    quarantine_state: str = "RELEASED",
    availability_status: str = "AVAILABLE",
    sensitivity_level: str = "STANDARD",
) -> EvidenceMetadataResponse:
    return EvidenceMetadataResponse.model_validate(
        {
            "evidence_id": evidence_id,
            "grievance_id": grievance_id,
            "original_display_filename": "bank_statement.pdf",
            "validated_mime_type": "application/pdf",
            "media_kind": "document",
            "size_bytes": 128,
            "sha256_checksum": "a" * 64,
            "storage_reference_id": "obj_test_01",
            "uploaded_by_actor_id": "actor_dev_fin_fraud_officer",
            "uploaded_by_name": "M. Joshi",
            "uploaded_at": datetime.now(UTC),
            "data_provenance": "DEMONSTRATION",
            "is_demo": True,
            "quarantine_state": quarantine_state,
            "scan_status": scan_status,
            "sensitivity_level": sensitivity_level,
            "availability_status": availability_status,
            "supports_inline_preview": availability_status == "AVAILABLE",
        }
    )


def test_storage_rejects_public_frontend_roots_and_traversal_keys(tmp_path: Path) -> None:
    forbidden = tmp_path / "frontend" / "public" / "uploads"
    with pytest.raises(StorageSecurityError, match="frontend"):
        LocalPrivateEvidenceStorageProvider(forbidden)

    store = LocalPrivateEvidenceStorageProvider(tmp_path / "private_vault")
    with pytest.raises(StorageSecurityError):
        store.object_exists("../escape")
    with pytest.raises(StorageSecurityError):
        store.discard_quarantine("sub/dir")


def test_streaming_upload_checksum_promotion_immutability_and_missing_object(
    tmp_path: Path,
) -> None:
    store = LocalPrivateEvidenceStorageProvider(tmp_path / "private_vault")
    sample_pdf = b"%PDF-1.7\n1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    expected_sha = hashlib.sha256(sample_pdf).hexdigest()

    q_res = store.put_quarantine_stream([sample_pdf[:10], sample_pdf[10:]], max_bytes=1024)
    assert q_res.size_bytes == len(sample_pdf)
    assert q_res.sha256_checksum == expected_sha

    # Cannot promote with mismatched checksum.
    with pytest.raises(StorageSecurityError, match="checksum mismatch"):
        store.promote_to_immutable(
            opaque_quarantine_id=q_res.opaque_quarantine_id,
            target_storage_key="evd_obj_001",
            expected_sha256="b" * 64,
        )

    # Valid promotion + no arbitrary overwrite.
    key = store.promote_to_immutable(
        opaque_quarantine_id=q_res.opaque_quarantine_id,
        target_storage_key="evd_obj_001",
        expected_sha256=expected_sha,
    )
    assert store.object_exists(key) is True
    assert store.verify_object_checksum(key, expected_sha) is True

    # HTTP Range partial byte streaming works cleanly.
    spec = resolve_http_byte_range("bytes=0-4", total_size=len(sample_pdf))
    assert spec is not None
    assert spec.content_range_header == f"bytes 0-4/{len(sample_pdf)}"
    assert b"".join(store.open_range_stream(key, byte_range=spec)) == b"%PDF-"

    with pytest.raises(InvalidByteRangeError):
        resolve_http_byte_range("bytes=5000-6000", total_size=len(sample_pdf))

    # Overwriting existing object fails cleanly.
    q_dup = store.put_quarantine_stream([sample_pdf], max_bytes=1024)
    with pytest.raises(FileExistsError):
        store.promote_to_immutable(
            opaque_quarantine_id=q_dup.opaque_quarantine_id,
            target_storage_key="evd_obj_001",
            expected_sha256=expected_sha,
        )
    store.discard_quarantine(q_dup.opaque_quarantine_id)

    # Removing backing file triggers honest MissingStorageObjectError.
    (store.root_dir / "objects" / key).unlink()
    assert store.object_exists(key) is False
    with pytest.raises(MissingStorageObjectError):
        store.verify_object_checksum(key, expected_sha)


def test_oversized_and_empty_uploads_cleanup_quarantine_files(tmp_path: Path) -> None:
    store = LocalPrivateEvidenceStorageProvider(tmp_path / "private_vault")
    with pytest.raises(EvidenceSizeLimitError):
        store.put_quarantine_stream([b"x" * 600, b"y" * 600], max_bytes=1000)
    assert list((store.root_dir / "quarantine").iterdir()) == []

    with pytest.raises(EmptyUploadError):
        store.put_quarantine_stream([b""], max_bytes=1000)
    assert list((store.root_dir / "quarantine").iterdir()) == []


def test_signature_mime_mismatch_executables_and_path_traversal_rejected() -> None:
    # Valid signatures pass.
    pdf_sig = validate_file_signature(
        b"%PDF-1.5\n...", raw_filename="receipt_01.pdf", declared_mime_type="application/pdf"
    )
    assert pdf_sig.validated_mime_type == "application/pdf"
    assert pdf_sig.media_kind == "document"

    png_sig = validate_file_signature(
        b"\x89PNG\r\n\x1a\n\x00\x00", raw_filename="shot.png", declared_mime_type="image/png"
    )
    assert png_sig.media_kind == "image"

    ogg_sig = validate_file_signature(
        b"OggS\x00\x02", raw_filename="voice_note.ogg", declared_mime_type="audio/ogg"
    )
    assert ogg_sig.media_kind == "audio"
    assert ogg_sig.supports_media_streaming is True

    # Unsupported extension / HTML / SVG / executables rejected.
    with pytest.raises(EvidenceValidationError):
        validate_file_signature(
            b"MZ\x90\x00", raw_filename="payload.exe", declared_mime_type="application/pdf"
        )
    with pytest.raises(EvidenceValidationError):
        validate_file_signature(
            b"<svg><script>alert(1)</script></svg>",
            raw_filename="icon.svg",
            declared_mime_type="image/svg+xml",
        )
    with pytest.raises(EvidenceValidationError, match="Executable binary signatures"):
        validate_file_signature(
            b"MZ\x90\x00fake",
            raw_filename="disguised.pdf",
            declared_mime_type="application/pdf",
        )

    # Incorrect MIME declaration (PNG bytes claiming PDF) rejected.
    with pytest.raises(EvidenceValidationError, match="mismatches validated binary signature"):
        validate_file_signature(
            b"\x89PNG\r\n\x1a\n",
            raw_filename="image.pdf",
            declared_mime_type="application/pdf",
        )

    # HTML/script inside UTF-8 .txt rejected.
    with pytest.raises(EvidenceValidationError, match="Active HTML"):
        validate_file_signature(
            b"<html><script>evil()</script></html>",
            raw_filename="notes.txt",
            declared_mime_type="text/plain",
        )

    # Path traversal and hidden filenames rejected.
    for bad_name in ("../../etc/passwd", r"..\evil.pdf", ".htaccess", "bad\x00.pdf"):
        with pytest.raises(EvidenceValidationError):
            sanitize_display_filename(bad_name)


def test_scanner_outage_pending_denial_and_authorization_boundaries(
    tmp_path: Path,
) -> None:
    repo = InMemoryMockGrievanceRepository()
    audit_log = InMemoryAuditLog()

    fin_officer = DEV_PERSONAS["DEV_FIN_FRAUD_OFFICER"].to_identity()
    auditor = DEV_PERSONAS["DEV_READONLY_AUDITOR"].to_identity()
    district_admin = DEV_PERSONAS["DEV_DISTRICT_ADMIN"].to_identity()
    ws_officer = DEV_PERSONAS["DEV_WOMEN_SAFETY_OFFICER"].to_identity()

    case_042 = repo.get_by_id("CIP-DEMO-2026-0042")
    case_051 = repo.get_by_id("CIP-DEMO-2026-0051")
    case_084 = repo.get_by_id("CIP-DEMO-2026-0084")
    assert case_042 and case_051 and case_084

    # Default scanner MUST never say CLEAN -> preserves SCAN_UNAVAILABLE.
    default_scan = UnavailableMalwareScannerProvider().scan_file(
        tmp_path / "dummy.pdf", sha256_checksum="a" * 64
    )
    assert default_scan.scan_status == "SCAN_UNAVAILABLE"

    class CrashingScanner:
        scanner_id = "TEST_CRASH_SCANNER"

        def scan_file(self, file_path: Path, *, sha256_checksum: str) -> MalwareScanResult:
            raise ConnectionError("clamd unreachable")

    failed_scan = evaluate_scanner_verdict(
        CrashingScanner(), tmp_path / "dummy.pdf", sha256_checksum="a" * 64
    )
    assert failed_scan.scan_status == "SCAN_FAILED"

    # Read-only auditor and cross-domain uploads rejected cleanly.
    with pytest.raises(AppError) as ro_exc:
        authorize_evidence_upload(
            actor=auditor, grievance=case_042, audit_log=audit_log, request_id="req_1"
        )
    assert ro_exc.value.status_code == 403

    with pytest.raises(AppError) as cross_exc:
        authorize_evidence_upload(
            actor=fin_officer, grievance=case_051, audit_log=audit_log, request_id="req_2"
        )
    assert cross_exc.value.status_code == 403

    # Pending/quarantined/unavailable scans block ordinary access.
    pending_evd = _sample_metadata(
        scan_status="PENDING_SCAN",
        quarantine_state="QUARANTINED",
        availability_status="PENDING_SCAN",
    )
    with pytest.raises(AppError) as pend_exc:
        authorize_evidence_access(
            actor=fin_officer,
            grievance=case_042,
            evidence=pending_evd,
            audit_log=audit_log,
            request_id="req_3",
        )
    assert pend_exc.value.status_code == 423

    # Cross-grievance mismatch blocked cleanly (404).
    wrong_case_evd = _sample_metadata(grievance_id="CIP-DEMO-2026-0051")
    with pytest.raises(AppError) as mismatch_exc:
        authorize_evidence_access(
            actor=fin_officer,
            grievance=case_042,
            evidence=wrong_case_evd,
            audit_log=audit_log,
            request_id="req_4",
        )
    assert mismatch_exc.value.status_code == 404

    # Restricted safeguarding evidence: 404 for non-cleared district admin, 200 for WS officer.
    restricted_evd = _sample_metadata(
        grievance_id="CIP-DEMO-2026-0084", sensitivity_level="RESTRICTED_SAFEGUARDING"
    )
    with pytest.raises(AppError) as rest_denied:
        authorize_evidence_access(
            actor=district_admin,
            grievance=case_084,
            evidence=restricted_evd,
            audit_log=audit_log,
            request_id="req_5",
        )
    assert rest_denied.value.status_code == 404

    authorize_evidence_access(
        actor=ws_officer,
        grievance=case_084,
        evidence=restricted_evd,
        audit_log=audit_log,
        request_id="req_6",
    )

    headers = build_evidence_response_headers(restricted_evd, disposition="attachment")
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["Cache-Control"] == "no-store, private"
    assert "sandbox" in headers["Content-Security-Policy"]
    assert headers["Content-Disposition"].startswith("attachment; filename=")


def test_ocr_unavailable_provenance_untrusted_text_and_external_blocking(
    tmp_path: Path,
) -> None:
    pdf_input = OcrInput(
        evidence_id="evd_01",
        grievance_id="CIP-DEMO-2026-0042",
        validated_mime_type="application/pdf",
        media_kind="document",
        file_path=tmp_path / "doc.pdf",
        is_restricted=False,
        contains_sensitive_pii=True,
    )
    default_res = UnavailableOcrProvider().extract_text(pdf_input)
    assert default_res.ocr_status == "UNAVAILABLE"
    assert default_res.extraction_mode == "NATIVE_PDF_TEXT"
    assert default_res.extracted_text is None
    assert default_res.confidence_score is None
    assert default_res.is_untrusted_text is True

    audio_res = UnavailableOcrProvider().extract_text(
        OcrInput(
            evidence_id="evd_02",
            grievance_id="CIP-DEMO-2026-0042",
            validated_mime_type="audio/ogg",
            media_kind="audio",
            file_path=None,
            is_restricted=False,
            contains_sensitive_pii=False,
        )
    )
    assert audio_res.ocr_status == "UNSUPPORTED"
    assert audio_res.extraction_mode == "UNSUPPORTED_MEDIA"

    # External OCR blocked by default and for sensitive/restricted records.
    ext_sensitive = OcrInput(
        evidence_id="evd_01",
        grievance_id="CIP-DEMO-2026-0042",
        validated_mime_type="application/pdf",
        media_kind="document",
        file_path=None,
        is_restricted=False,
        contains_sensitive_pii=True,
        is_external_provider=True,
        external_ocr_authorized=False,
    )
    with pytest.raises(PermissionError):
        ensure_ocr_transmission_allowed(ext_sensitive)

    # XSS or forged OFFICER_VERIFIED from untrusted OCR provider fails closed cleanly.
    class UnsafeOcrProvider:
        provider_id = "UNTRUSTED_OCR"
        supports_restricted_cases = False

        def extract_text(self, payload: OcrInput) -> Any:
            return {
                "ocr_record_id": "ocr_1",
                "evidence_id": payload.evidence_id,
                "grievance_id": payload.grievance_id,
                "extraction_mode": "IMAGE_OCR",
                "ocr_status": "COMPLETED",
                "extracted_text": "<script>alert(1)</script>",
                "officer_verified_status": "OFFICER_VERIFIED",
                "data_provenance": "DEMONSTRATION",
            }

    blocked = safe_extract_ocr(UnsafeOcrProvider(), pdf_input)
    assert blocked.ocr_status == "FAILED"
    assert blocked.extracted_text is None
    assert blocked.officer_verified_status == "UNVERIFIED"

    class ValidFixtureOcrProvider:
        provider_id = "DEMO_GLM_OCR"
        supports_restricted_cases = False

        def extract_text(self, payload: OcrInput) -> Any:
            return {
                "ocr_record_id": "ocr_fixture_1",
                "evidence_id": payload.evidence_id,
                "grievance_id": payload.grievance_id,
                "extraction_mode": "NATIVE_PDF_TEXT",
                "ocr_status": "COMPLETED",
                "provider_id": "DEMO_PYMUPDF",
                "provider_version": "fixture-1.0",
                "extracted_text": "UTR DEMO-9081 AMOUNT INR 42500",
                "confidence_score": 0.91,
                "confidence_calibration": "UNCALIBRATED",
                "data_provenance": "DEMONSTRATION",
                "is_demo": True,
                "processed_at": datetime.now(UTC).isoformat(),
            }

    valid_res = safe_extract_ocr(ValidFixtureOcrProvider(), pdf_input)
    assert valid_res.ocr_status == "COMPLETED"
    assert valid_res.provider_id == "DEMO_PYMUPDF"
    assert valid_res.is_untrusted_text is True
    assert valid_res.officer_verified_status == "UNVERIFIED"
