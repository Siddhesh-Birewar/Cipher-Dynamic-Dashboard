from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from pydantic import ValidationError

from app.schemas.evidence import (
    EvidenceMediaKindLiteral,
    EvidenceOcrResponse,
    OcrModeLiteral,
)


class ExternalOcrTransmissionBlockedError(PermissionError):
    """Raised when sensitive evidence attempts to invoke an external OCR service."""


class OcrProviderValidationError(ValueError):
    """Raised when OCR output fails schema, safety, or attribution validation."""


@dataclass(frozen=True, slots=True)
class OcrInput:
    """Bounded OCR extraction envelope referencing validated private evidence."""

    evidence_id: str
    grievance_id: str
    validated_mime_type: str
    media_kind: EvidenceMediaKindLiteral
    file_path: Path | None
    is_restricted: bool
    contains_sensitive_pii: bool
    is_external_provider: bool = False
    external_ocr_authorized: bool = False
    is_demo_case: bool = True


class OcrProvider(Protocol):
    """Replaceable OCR contract supporting PyMuPDF (native PDF) & local glm-ocr."""

    provider_id: str
    supports_restricted_cases: bool

    def extract_text(self, payload: OcrInput) -> EvidenceOcrResponse: ...


def resolve_ocr_mode(
    validated_mime_type: str, media_kind: EvidenceMediaKindLiteral
) -> OcrModeLiteral:
    if media_kind in {"audio", "video"}:
        return "UNSUPPORTED_MEDIA"
    if validated_mime_type == "application/pdf":
        # Future D08 pipeline uses PyMuPDF first for native PDFs and falls back to glm-ocr
        # on scanned pages without installing duplicate Ollama models.
        return "NATIVE_PDF_TEXT"
    if media_kind == "image":
        return "IMAGE_OCR"
    return "SCANNED_DOCUMENT_OCR"


def ensure_ocr_transmission_allowed(payload: OcrInput) -> None:
    """Disable external OCR by default and permanently block sensitive/restricted media."""
    if not payload.is_external_provider:
        return
    if not payload.external_ocr_authorized:
        raise ExternalOcrTransmissionBlockedError(
            "External OCR services are disabled by default without explicit policy approval."
        )
    if payload.is_restricted or payload.contains_sensitive_pii:
        raise ExternalOcrTransmissionBlockedError(
            "Restricted or sensitive-PII evidence must never be sent to external OCR services."
        )


def validate_provider_ocr_output(
    raw: Any,
    *,
    expected_evidence_id: str,
    expected_grievance_id: str,
    is_demo_case: bool,
) -> EvidenceOcrResponse:
    """Strictly validate untrusted OCR output and prevent forged officer verification."""
    try:
        parsed = EvidenceOcrResponse.model_validate(raw)
    except ValidationError as exc:
        raise OcrProviderValidationError(
            f"Untrusted OCR output failed schema validation: {exc.error_count()} issue(s)."
        ) from exc

    if (
        parsed.evidence_id != expected_evidence_id
        or parsed.grievance_id != expected_grievance_id
    ):
        raise OcrProviderValidationError("OCR response target evidence/grievance mismatch.")
    if parsed.officer_verified_status == "OFFICER_VERIFIED":
        raise OcrProviderValidationError(
            "OCR provider cannot assert OFFICER_VERIFIED status automatically."
        )
    if is_demo_case and parsed.data_provenance == "VERIFIED_REAL":
        raise OcrProviderValidationError(
            "Demo fixture OCR output cannot assert VERIFIED_REAL provenance."
        )
    return parsed


class UnavailableOcrProvider:
    """Honest default OCR provider reporting unavailability without inventing text/scores."""

    provider_id = "NONE"
    supports_restricted_cases = False

    def extract_text(self, payload: OcrInput) -> EvidenceOcrResponse:
        mode = resolve_ocr_mode(payload.validated_mime_type, payload.media_kind)
        if mode == "UNSUPPORTED_MEDIA":
            return EvidenceOcrResponse(
                ocr_record_id=None,
                evidence_id=payload.evidence_id,
                grievance_id=payload.grievance_id,
                extraction_mode="UNSUPPORTED_MEDIA",
                ocr_status="UNSUPPORTED",
                unavailable_reason=(
                    f"OCR does not apply to {payload.media_kind} media; use audio/video "
                    "transcription workflows instead."
                ),
                provider_id=None,
                provider_version=None,
                extracted_text=None,
                confidence_score=None,
                confidence_calibration="UNAVAILABLE",
                data_provenance="NONE",
                is_demo=payload.is_demo_case,
                is_untrusted_text=True,
                officer_verified_status="UNVERIFIED",
                processed_at=None,
            )

        return EvidenceOcrResponse(
            ocr_record_id=None,
            evidence_id=payload.evidence_id,
            grievance_id=payload.grievance_id,
            extraction_mode=mode,
            ocr_status="UNAVAILABLE",
            unavailable_reason=(
                "No OCR extractor is enabled yet in B03 baseline (evaluated PyMuPDF for "
                "native PDFs and local Ollama glm-ocr:latest for scanned pages/images)."
            ),
            provider_id=None,
            provider_version=None,
            extracted_text=None,
            confidence_score=None,
            confidence_calibration="UNAVAILABLE",
            data_provenance="NONE",
            is_demo=payload.is_demo_case,
            is_untrusted_text=True,
            officer_verified_status="UNVERIFIED",
            processed_at=None,
        )


def safe_extract_ocr(provider: OcrProvider, payload: OcrInput) -> EvidenceOcrResponse:
    """Execute OCR provider safely, failing closed on policy block or malformed output."""
    mode = resolve_ocr_mode(payload.validated_mime_type, payload.media_kind)
    try:
        ensure_ocr_transmission_allowed(payload)
        raw = provider.extract_text(payload)
        return validate_provider_ocr_output(
            raw,
            expected_evidence_id=payload.evidence_id,
            expected_grievance_id=payload.grievance_id,
            is_demo_case=payload.is_demo_case,
        )
    except ExternalOcrTransmissionBlockedError as exc:
        return EvidenceOcrResponse(
            ocr_record_id=None,
            evidence_id=payload.evidence_id,
            grievance_id=payload.grievance_id,
            extraction_mode=mode,
            ocr_status="FAILED",
            failure_reason=str(exc),
            provider_id=getattr(provider, "provider_id", None),
            extracted_text=None,
            confidence_score=None,
            confidence_calibration="UNAVAILABLE",
            data_provenance="NONE",
            is_demo=payload.is_demo_case,
            is_untrusted_text=True,
            officer_verified_status="UNVERIFIED",
            processed_at=datetime.now(UTC),
        )
    except Exception:
        return EvidenceOcrResponse(
            ocr_record_id=None,
            evidence_id=payload.evidence_id,
            grievance_id=payload.grievance_id,
            extraction_mode=mode,
            ocr_status="FAILED",
            failure_reason="OCR extraction failed validation or runtime execution.",
            provider_id=getattr(provider, "provider_id", None),
            extracted_text=None,
            confidence_score=None,
            confidence_calibration="UNAVAILABLE",
            data_provenance="NONE",
            is_demo=payload.is_demo_case,
            is_untrusted_text=True,
            officer_verified_status="UNVERIFIED",
            processed_at=datetime.now(UTC),
        )
