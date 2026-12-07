from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.config_engine import ResolutionPredictionContract

KnownStatusLiteral = Literal[
    "SUBMITTED",
    "TRIAGE",
    "IN_REVIEW",
    "CLARIFICATION_REQUESTED",
    "ASSIGNED",
    "ESCALATED",
    "RESOLVED",
    "REOPENED",
    "CLOSED",
]

PriorityLiteral = Literal["P1", "P2", "P3", "P4"]
SeverityLiteral = Literal["CRITICAL", "HIGH", "MEDIUM", "LOW", "UNKNOWN"]
SlaStateLiteral = Literal[
    "ON_TRACK", "AT_RISK", "BREACHED", "PAUSED", "COMPLETED", "UNAVAILABLE"
]


class PredictionStatusModel(BaseModel):
    """Explicit feature-flag/unavailability state for ML resolution prediction."""

    available: bool = False
    status: Literal["UNAVAILABLE", "DISABLED_BY_FEATURE_FLAG"] = "UNAVAILABLE"
    reason: str


class CaseTimelineEvent(BaseModel):
    """Chronological grievance workflow or authorization audit event."""

    event_id: str
    grievance_id: str
    event_type: str
    title: str
    description: str
    actor_id: str
    actor_name: str
    actor_role: str
    created_at: datetime
    metadata: dict[str, str] = Field(default_factory=dict)


class GrievanceListItem(BaseModel):
    """Shared grievance queue projection consumed by Dashboard A and navigation views."""

    grievance_id: str
    case_reference: str
    title: str
    domain_id: str
    domain_label: str
    category_id: str
    category_label: str
    workspace_id: str
    status: KnownStatusLiteral
    priority: PriorityLiteral
    severity: SeverityLiteral
    is_emergency: bool
    is_restricted: bool
    jurisdiction_id: str
    jurisdiction_label: str
    department_id: str
    assigned_officer_id: str | None = None
    assigned_officer_name: str | None = None
    sla_state: SlaStateLiteral
    sla_remaining_hours: int
    submitted_at: datetime
    updated_at: datetime
    version: int


class GrievanceDetail(GrievanceListItem):
    """Shared individual case detail projection with masked citizen fields and workflow."""

    summary: str
    citizen_contact_masked: str
    incident_location_label: str
    intake_channel: str
    evidence_count: int
    optional_fields_notes: str | None = None
    classification_confidence_note: str | None = None
    classification_status: str = "CLASSIFIED"
    config_id: str | None = None
    workflow_stage_id: str = "STAGE_INTAKE"
    dynamic_fields: dict[str, Any] = Field(default_factory=dict)
    is_demo: bool = True
    prediction_status: PredictionStatusModel
    prediction_contract: ResolutionPredictionContract | None = None
    allowed_next_statuses: list[KnownStatusLiteral] = Field(default_factory=list)
    can_current_user_mutate: bool = False
    recent_timeline: list[CaseTimelineEvent] = Field(default_factory=list)


class PaginatedGrievanceResponse(BaseModel):
    """Canonical paginated response wrapper matching docs/api-contracts.md."""

    items: list[GrievanceListItem]
    total: int
    page: int
    page_size: int
    has_next: bool


class CaseTimelineResponse(BaseModel):
    """Timeline history response for a single authorized grievance."""

    grievance_id: str
    events: list[CaseTimelineEvent]


class GrievanceStatusUpdate(BaseModel):
    """Authorized workflow status transition request."""

    new_status: KnownStatusLiteral
    reason: str = Field(min_length=5, max_length=500)
    expected_version: int | None = None


class GrievanceStatusUpdateResponse(BaseModel):
    """Result of an authorized status transition."""

    grievance: GrievanceDetail
    timeline_event: CaseTimelineEvent
    audit_event_id: str


class OverviewCountItem(BaseModel):
    """Count bucket used in department overview aggregates."""

    key: str
    label: str
    count: int


class DepartmentOverviewResponse(BaseModel):
    """Authorized overview summary computed strictly over cases visible to current actor."""

    total_accessible_cases: int
    emergency_cases: int
    unassigned_cases: int
    sla_at_risk_or_breached: int
    by_domain: list[OverviewCountItem]
    by_status: list[OverviewCountItem]
    restricted_aggregate_note: str | None = None
    generated_at: datetime


FieldAccessStatusLiteral = Literal[
    "VISIBLE",
    "MASKED",
    "REDACTED",
    "UNAVAILABLE",
    "DEFERRED",
]


class IntakeFieldVisibility(BaseModel):
    """Per-field server-side projection policy evaluated for the active caller."""

    complainant_identity: FieldAccessStatusLiteral
    contact_details: FieldAccessStatusLiteral
    precise_location: FieldAccessStatusLiteral
    original_narrative: FieldAccessStatusLiteral
    translation: FieldAccessStatusLiteral
    voice_transcript: FieldAccessStatusLiteral
    media_reference: FieldAccessStatusLiteral


class CaseIntakeResponse(BaseModel):
    """Authorized complainant & immutable original grievance intake projection (M02-M03)."""

    grievance_id: str
    case_reference: str
    intake_available: bool = True
    unavailable_reason: str | None = None
    data_provenance: str | None = None

    # M02 — Complainant & location metadata (server-masked unless authorized clearance exists)
    complainant_reference: str | None = None
    complainant_display_name: str | None = None
    is_identity_masked: bool = True
    contact_summary_masked: str
    contact_authorized_detail: str | None = None
    preferred_language: str | None = None
    jurisdiction_id: str
    jurisdiction_label: str
    incident_location_label: str
    precise_location_label: str | None = None
    field_masking_policy: Literal[
        "STANDARD_MASKED",
        "CLEARANCE_SCOPED_REVEAL",
        "RESTRICTED_SAFEGUARDED",
    ] = "STANDARD_MASKED"
    field_visibility: IntakeFieldVisibility

    # M03 — Immutable original complaint, translation, transcript & deferred media state
    intake_channel: str
    submitted_at: datetime
    original_complaint_text: str | None = None
    original_language: str | None = None
    translated_complaint_text: str | None = None
    translation_target_language: str | None = None
    translation_method: str | None = None
    voice_recording_available: bool = False
    voice_media_status: Literal["UNAVAILABLE", "DEFERRED_MEDIA_INFRA"] = "UNAVAILABLE"
    voice_media_stream_path: str | None = None
    voice_recording_duration_seconds: int | None = None
    voice_transcript_text: str | None = None
    voice_transcript_language: str | None = None
