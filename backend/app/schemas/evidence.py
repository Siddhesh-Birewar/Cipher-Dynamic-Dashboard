import math
import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

EvidenceMediaKindLiteral = Literal["document", "image", "audio", "video"]
EvidenceQuarantineStateLiteral = Literal["QUARANTINED", "RELEASED", "REJECTED"]
EvidenceScanStatusLiteral = Literal[
    "PENDING_SCAN",
    "SCAN_UNAVAILABLE",
    "CLEAN",
    "INFECTED",
    "SCAN_FAILED",
]
EvidenceAvailabilityStatusLiteral = Literal[
    "AVAILABLE",
    "PENDING_SCAN",
    "SCAN_BLOCKED",
    "UNAVAILABLE",
    "MISSING_STORAGE_OBJECT",
    "RESTRICTED_REDACTION",
]
EvidenceSensitivityLiteral = Literal[
    "STANDARD",
    "SENSITIVE_PII",
    "RESTRICTED_SAFEGUARDING",
]
EvidenceProvenanceLiteral = Literal["NONE", "DEMONSTRATION", "SYNTHETIC", "VERIFIED_REAL"]

OcrModeLiteral = Literal[
    "NATIVE_PDF_TEXT",
    "SCANNED_DOCUMENT_OCR",
    "IMAGE_OCR",
    "UNSUPPORTED_MEDIA",
]
OcrStatusLiteral = Literal["UNAVAILABLE", "PENDING", "COMPLETED", "FAILED", "UNSUPPORTED"]
OcrCalibrationLiteral = Literal["CALIBRATED", "UNCALIBRATED", "UNAVAILABLE"]

_UNSAFE_HTML_RE = re.compile(r"<\s*script|javascript:|onerror\s*=|onload\s*=", re.IGNORECASE)


def _reject_unsafe_markup(value: str | None, field_name: str) -> str | None:
    if value is not None and _UNSAFE_HTML_RE.search(value):
        raise ValueError(f"Unsafe executable markup rejected in '{field_name}'.")
    return value


class EvidenceMetadataResponse(BaseModel):
    """Canonical immutable evidence attachment metadata separate from raw bytes/OCR."""

    model_config = ConfigDict(extra="forbid")

    evidence_id: str = Field(min_length=1, max_length=64)
    grievance_id: str = Field(min_length=1, max_length=64)
    original_display_filename: str = Field(min_length=1, max_length=255)
    validated_mime_type: str = Field(min_length=3, max_length=120)
    media_kind: EvidenceMediaKindLiteral
    size_bytes: int = Field(ge=1)
    sha256_checksum: str = Field(min_length=64, max_length=64)
    storage_reference_id: str = Field(min_length=1, max_length=120)
    uploaded_by_actor_id: str = Field(min_length=1, max_length=80)
    uploaded_by_name: str = Field(min_length=1, max_length=160)
    uploaded_at: datetime
    data_provenance: EvidenceProvenanceLiteral = "VERIFIED_REAL"
    is_demo: bool = True
    is_original_citizen_media: bool = False
    is_derived_artifact: bool = False
    quarantine_state: EvidenceQuarantineStateLiteral = "QUARANTINED"
    scan_status: EvidenceScanStatusLiteral = "SCAN_UNAVAILABLE"
    scanner_id: str | None = None
    scanner_version: str | None = None
    scanner_definitions_info: str | None = None
    scanned_at: datetime | None = None
    sensitivity_level: EvidenceSensitivityLiteral = "STANDARD"
    availability_status: EvidenceAvailabilityStatusLiteral = "PENDING_SCAN"
    unavailable_reason: str | None = None
    supports_inline_preview: bool = False
    supports_media_streaming: bool = False
    preview_url: str | None = None
    download_url: str | None = None
    stream_url: str | None = None
    rescan_allowed: bool = False
    ocr_allowed: bool = False
    retention_policy_code: str | None = None
    legal_hold_active: bool = False

    @field_validator("original_display_filename", "unavailable_reason")
    @classmethod
    def _validate_safe_strings(cls, v: str | None) -> str | None:
        return _reject_unsafe_markup(v, "evidence_metadata")

    @field_validator("sha256_checksum")
    @classmethod
    def _validate_sha256(cls, v: str) -> str:
        if not re.fullmatch(r"[0-9a-f]{64}", v):
            raise ValueError("sha256_checksum must be a lowercase 64-char hex SHA-256 digest.")
        return v

    @model_validator(mode="after")
    def _enforce_quarantine_and_scan_invariants(self) -> "EvidenceMetadataResponse":
        # Unscanned, quarantined, or non-clean files can never report AVAILABLE.
        if self.availability_status == "AVAILABLE" and (
            self.quarantine_state != "RELEASED" or self.scan_status != "CLEAN"
        ):
            raise ValueError(
                "Quarantined or non-CLEAN evidence cannot report AVAILABLE state."
            )
        return self


class EvidenceInventoryResponse(BaseModel):
    """Authorized evidence list response keeping metadata distinct from raw binaries."""

    model_config = ConfigDict(extra="forbid")

    grievance_id: str
    availability_status: Literal[
        "AVAILABLE",
        "UNAVAILABLE",
        "RESTRICTED_REDACTION",
    ] = "AVAILABLE"
    unavailable_reason: str | None = None
    can_upload_evidence: bool = False
    scanner_status_note: str
    scanner_id: str | None = None
    scanner_version: str | None = None
    original_voice_evidence_id: str | None = None
    original_voice_status_note: str | None = None
    items: list[EvidenceMetadataResponse] = Field(default_factory=list)


class EvidenceUploadResponse(BaseModel):
    """Response returned after bounded multipart upload, signature check & quarantine."""

    model_config = ConfigDict(extra="forbid")

    evidence: EvidenceMetadataResponse
    deduplicated: bool = False
    audit_event_id: str
    grievance_version: int
    evidence_count: int


class EvidenceRescanResponse(BaseModel):
    """Response returned after explicit authorized malware rescan operation."""

    model_config = ConfigDict(extra="forbid")

    evidence: EvidenceMetadataResponse
    audit_event_id: str


class EvidenceOcrResponse(BaseModel):
    """Untrusted OCR extraction output isolated from verified facts and original bytes."""

    model_config = ConfigDict(extra="forbid")

    ocr_record_id: str | None = None
    evidence_id: str
    grievance_id: str
    extraction_mode: OcrModeLiteral
    ocr_status: OcrStatusLiteral = "UNAVAILABLE"
    unavailable_reason: str | None = None
    provider_id: str | None = None
    provider_version: str | None = None
    model_name: str | None = None
    extraction_version: int = 1
    source_sha256_checksum: str | None = None
    pages_processed: int | None = None
    page_limit_applied: bool = False
    truncated_output: bool = False
    extracted_text: str | None = None
    confidence_score: float | None = Field(default=None, ge=0.0, le=1.0)
    confidence_calibration: OcrCalibrationLiteral = "UNAVAILABLE"
    data_provenance: EvidenceProvenanceLiteral = "NONE"
    is_demo: bool = True
    is_untrusted_text: Literal[True] = True
    officer_verified_status: Literal["UNVERIFIED", "OFFICER_VERIFIED"] = "UNVERIFIED"
    processed_at: datetime | None = None
    failure_reason: str | None = None

    @field_validator("confidence_score")
    @classmethod
    def _validate_finite_conf(cls, v: float | None) -> float | None:
        if v is not None and not math.isfinite(v):
            raise ValueError("confidence_score must be finite.")
        return v

    @field_validator("extracted_text", "unavailable_reason", "failure_reason")
    @classmethod
    def _validate_safe_ocr_text(cls, v: str | None) -> str | None:
        return _reject_unsafe_markup(v, "ocr_output")

    @model_validator(mode="after")
    def _enforce_ocr_unavailable_invariants(self) -> "EvidenceOcrResponse":
        if self.ocr_status in {"UNAVAILABLE", "PENDING", "FAILED", "UNSUPPORTED"} and (
            self.extracted_text is not None or self.confidence_score is not None
        ):
            raise ValueError(
                "Unavailable, pending, failed, or unsupported OCR responses must not "
                "fabricate extracted text or confidence scores."
            )
        if self.confidence_score is None:
            if self.confidence_calibration != "UNAVAILABLE":
                raise ValueError(
                    "confidence_calibration must be 'UNAVAILABLE' when confidence_score "
                    "is None."
                )
        elif self.confidence_calibration == "UNAVAILABLE":
            object.__setattr__(self, "confidence_calibration", "UNCALIBRATED")
        return self


class EvidenceAccessEventItem(BaseModel):
    """Sanitized access audit projection omitting raw bytes and OCR text."""

    model_config = ConfigDict(extra="forbid")

    audit_id: str
    evidence_id: str
    action: Literal[
        "UPLOADED",
        "SCAN_UPDATED",
        "PREVIEWED",
        "DOWNLOADED",
        "STREAMED",
        "OCR_ACCESSED",
        "OCR_EXECUTED",
        "DENIED",
    ]
    actor_id: str | None = None
    actor_label: str
    outcome: Literal["SUCCESS", "DENIED"]
    reason_code: str
    occurred_at: datetime


class EvidenceAccessHistoryResponse(BaseModel):
    """Chronological access audit list for a single authorized evidence item."""

    model_config = ConfigDict(extra="forbid")

    grievance_id: str
    evidence_id: str
    items: list[EvidenceAccessEventItem] = Field(default_factory=list)
