import math
import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.grievance import PriorityLiteral, SeverityLiteral

DataProvenanceLiteral = Literal["NONE", "DEMONSTRATION", "SYNTHETIC", "VERIFIED_REAL"]
IntelligenceAvailabilityLiteral = Literal[
    "AVAILABLE",
    "UNAVAILABLE",
    "NOT_ASSESSED",
    "PROVIDER_ERROR",
    "RESTRICTED_REDACTION",
]
ReviewStatusLiteral = Literal[
    "NOT_ASSESSED",
    "REVIEW_PENDING",
    "ACCEPTED",
    "CORRECTED",
    "REJECTED",
]
ClaimTypeLiteral = Literal["CITIZEN_REPORTED", "AI_SUGGESTED", "OFFICER_VERIFIED"]
ImportanceLiteral = Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]

_UNSAFE_HTML_RE = re.compile(r"<\s*script|javascript:|onerror\s*=|onload\s*=", re.IGNORECASE)


def _reject_unsafe_markup(value: str | None, field_name: str) -> str | None:
    if value is not None and _UNSAFE_HTML_RE.search(value):
        raise ValueError(f"Unsafe executable markup rejected in '{field_name}'.")
    return value


class SourceReferenceItem(BaseModel):
    """Reference linking an extracted item back to authorized intake or evidence source."""

    model_config = ConfigDict(extra="forbid")

    source_kind: Literal["INTAKE_NARRATIVE", "TRANSLATION", "TRANSCRIPT", "EVIDENCE_REF"]
    source_id: str = Field(min_length=1, max_length=80)
    excerpt_label: str = Field(min_length=1, max_length=200)
    requires_sensitive_clearance: bool = False

    @field_validator("source_id", "excerpt_label")
    @classmethod
    def _validate_safe_strings(cls, v: str) -> str:
        _reject_unsafe_markup(v, "source_reference")
        return v


class ExtractedFactItem(BaseModel):
    """Typed fact extracted from untrusted intake text with reported/verified attribution."""

    model_config = ConfigDict(extra="forbid")

    fact_id: str = Field(min_length=1, max_length=64)
    statement: str = Field(min_length=1, max_length=500)
    claim_type: ClaimTypeLiteral
    source_reference: SourceReferenceItem | None = None
    is_sensitive_pii: bool = False
    is_masked: bool = False

    @field_validator("statement")
    @classmethod
    def _validate_statement(cls, v: str) -> str:
        _reject_unsafe_markup(v, "statement")
        return v


class ExtractedEntityItem(BaseModel):
    """Typed entity mentioned in intake records with explicit masking state."""

    model_config = ConfigDict(extra="forbid")

    entity_id: str = Field(min_length=1, max_length=64)
    entity_type: Literal[
        "PERSON_REF",
        "ORGANIZATION",
        "PAYMENT_INSTRUMENT",
        "PLATFORM_HANDLE",
        "LOCATION_REF",
        "IDENTIFIER",
        "OTHER",
    ]
    display_value: str = Field(min_length=1, max_length=200)
    claim_type: ClaimTypeLiteral = "AI_SUGGESTED"
    source_reference: SourceReferenceItem | None = None
    is_sensitive_pii: bool = False
    is_masked: bool = False

    @field_validator("display_value")
    @classmethod
    def _validate_display(cls, v: str) -> str:
        _reject_unsafe_markup(v, "display_value")
        return v


class ExtractedEventItem(BaseModel):
    """Typed timeline event extracted from citizen report (separate from official log)."""

    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(min_length=1, max_length=64)
    event_label: str = Field(min_length=1, max_length=240)
    reported_time_note: str | None = Field(default=None, max_length=120)
    claim_type: ClaimTypeLiteral = "CITIZEN_REPORTED"
    source_reference: SourceReferenceItem | None = None

    @field_validator("event_label", "reported_time_note")
    @classmethod
    def _validate_event_text(cls, v: str | None) -> str | None:
        return _reject_unsafe_markup(v, "extracted_event")


class MissingInfoItem(BaseModel):
    """Identified intake or investigation gap requiring human follow-up."""

    model_config = ConfigDict(extra="forbid")

    gap_id: str = Field(min_length=1, max_length=64)
    missing_item: str = Field(min_length=1, max_length=240)
    importance: ImportanceLiteral = "MEDIUM"
    policy_basis: str | None = Field(default=None, max_length=240)

    @field_validator("missing_item", "policy_basis")
    @classmethod
    def _validate_gap_text(cls, v: str | None) -> str | None:
        return _reject_unsafe_markup(v, "missing_information")


class OfficerReviewRecord(BaseModel):
    """Audit-safe officer review/correction record separate from raw AI output."""

    model_config = ConfigDict(extra="forbid")

    review_status: ReviewStatusLiteral = "NOT_ASSESSED"
    reviewer_actor_id: str | None = None
    reviewer_name: str | None = None
    reviewed_at: datetime | None = None
    previous_summary_reference: str | None = None
    corrected_summary_text: str | None = None
    correction_reason: str | None = None
    record_version: int = 1


class OfficerReviewRequest(BaseModel):
    """Validated human officer decision on an AI intelligence assessment."""

    model_config = ConfigDict(extra="forbid")

    decision: Literal["ACCEPTED", "CORRECTED", "REJECTED"]
    corrected_summary_text: str | None = Field(default=None, max_length=2000)
    reason: str = Field(min_length=5, max_length=500)
    expected_version: int = Field(ge=1)

    @model_validator(mode="after")
    def _require_corrected_text_when_correcting(self) -> "OfficerReviewRequest":
        _reject_unsafe_markup(self.corrected_summary_text, "corrected_summary_text")
        _reject_unsafe_markup(self.reason, "reason")
        if self.decision == "CORRECTED" and not (
            self.corrected_summary_text and self.corrected_summary_text.strip()
        ):
            raise ValueError(
                "corrected_summary_text is required when decision is 'CORRECTED'."
            )
        return self


class CaseAiIntelligenceResponse(BaseModel):
    """Strict validated AI case summary & extraction representation (M04)."""

    model_config = ConfigDict(extra="forbid")

    grievance_id: str
    availability_status: IntelligenceAvailabilityLiteral
    unavailable_reason: str | None = None
    provider_id: str | None = None
    model_version: str | None = None
    data_provenance: DataProvenanceLiteral = "NONE"
    is_demo: bool = True
    assessed_at: datetime | None = None
    record_version: int = 1

    suggested_domain_id: str | None = None
    suggested_category_id: str | None = None
    summary_text: str | None = None
    classification_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    confidence_unavailable_reason: str | None = None

    extracted_facts: list[ExtractedFactItem] = Field(default_factory=list)
    extracted_entities: list[ExtractedEntityItem] = Field(default_factory=list)
    extracted_events: list[ExtractedEventItem] = Field(default_factory=list)
    missing_information: list[MissingInfoItem] = Field(default_factory=list)
    source_references: list[SourceReferenceItem] = Field(default_factory=list)

    review_status: ReviewStatusLiteral = "NOT_ASSESSED"
    officer_review: OfficerReviewRecord = Field(default_factory=OfficerReviewRecord)

    @field_validator("classification_confidence")
    @classmethod
    def _validate_finite_confidence(cls, v: float | None) -> float | None:
        if v is not None and not math.isfinite(v):
            raise ValueError("classification_confidence must be finite.")
        return v

    @field_validator("summary_text", "unavailable_reason", "confidence_unavailable_reason")
    @classmethod
    def _validate_summary_text(cls, v: str | None) -> str | None:
        return _reject_unsafe_markup(v, "summary_text")

    @model_validator(mode="after")
    def _enforce_unavailable_invariants(self) -> "CaseAiIntelligenceResponse":
        if self.availability_status in {"UNAVAILABLE", "NOT_ASSESSED", "PROVIDER_ERROR"} and (
            self.summary_text is not None
            or self.classification_confidence is not None
            or self.extracted_facts
            or self.extracted_entities
            or self.extracted_events
        ):
            raise ValueError(
                "Unavailable or failed AI intelligence responses must not carry "
                "fabricated summaries, confidence scores, facts, entities, or events."
            )
        return self


class UrgencyAssessmentItem(BaseModel):
    """Advisory urgency signal returned strictly from documented policy or provider."""

    model_config = ConfigDict(extra="forbid")

    level: Literal["IMMEDIATE", "HIGH", "MODERATE", "STANDARD"]
    summary: str = Field(min_length=1, max_length=300)
    basis: str = Field(min_length=1, max_length=300)


class AffectedPopulationItem(BaseModel):
    """Population scope summary populated only when empirically known/reported."""

    model_config = ConfigDict(extra="forbid")

    scope_label: str = Field(min_length=1, max_length=160)
    estimated_count_note: str | None = Field(default=None, max_length=160)


class PriorityOverrideRequest(BaseModel):
    """Authorized manual priority override request with mandatory rationale."""

    model_config = ConfigDict(extra="forbid")

    new_priority: PriorityLiteral
    reason: str = Field(min_length=5, max_length=500)
    expected_version: int = Field(ge=1)

    @field_validator("reason")
    @classmethod
    def _validate_reason_safe(cls, v: str) -> str:
        _reject_unsafe_markup(v, "reason")
        if len(v.strip()) < 5:
            raise ValueError("Mandatory override reason must contain at least 5 characters.")
        return v.strip()


class PriorityOverrideRecord(BaseModel):
    """Recorded human priority override distinct from advisory recommendations."""

    model_config = ConfigDict(extra="forbid")

    previous_priority: PriorityLiteral
    updated_priority: PriorityLiteral
    actor_id: str
    reason: str
    overridden_at: datetime
    record_version: int


class CasePriorityAssessmentResponse(BaseModel):
    """Priority & severity assessment keeping operational state separate from advisory."""

    model_config = ConfigDict(extra="forbid")

    grievance_id: str
    current_priority: PriorityLiteral
    current_severity: SeverityLiteral
    is_emergency: bool
    record_version: int = 1

    availability_status: IntelligenceAvailabilityLiteral = "UNAVAILABLE"
    unavailable_reason: str | None = None
    recommended_priority: PriorityLiteral | None = None
    recommended_severity: SeverityLiteral | None = None
    urgency_assessment: UrgencyAssessmentItem | None = None
    affected_population: AffectedPopulationItem | None = None
    assessment_explanation: str | None = None
    assessment_source: str | None = None
    policy_or_model_version: str | None = None
    data_provenance: DataProvenanceLiteral = "NONE"
    is_demo: bool = True
    assessed_at: datetime | None = None
    review_status: ReviewStatusLiteral = "NOT_ASSESSED"
    latest_override: PriorityOverrideRecord | None = None

    @model_validator(mode="after")
    def _enforce_unavailable_priority_invariants(
        self,
    ) -> "CasePriorityAssessmentResponse":
        if self.availability_status in {"UNAVAILABLE", "NOT_ASSESSED", "PROVIDER_ERROR"} and (
            self.recommended_priority is not None
            or self.recommended_severity is not None
            or self.urgency_assessment is not None
        ):
            raise ValueError(
                "Unavailable priority assessment must not invent recommended priority, "
                "severity, or urgency values."
            )
        return self
