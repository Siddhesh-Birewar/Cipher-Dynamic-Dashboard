"""Strict Pydantic v2 contracts for B06 SLA Monitoring, Deadlines, and Escalation."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ExtendedSlaStateLiteral = Literal[
    "ON_TRACK",
    "AT_RISK",
    "BREACHED",
    "PAUSED",
    "COMPLETED",
    "UNAVAILABLE",
]

SlaPolicyProvenanceLiteral = Literal["DEMONSTRATION", "VERIFIED_OFFICIAL", "UNAVAILABLE"]

SlaEventTypeLiteral = Literal[
    "PAUSE",
    "RESUME",
    "EXTENSION_REQUESTED",
    "EXTENSION_APPROVED",
    "EXTENSION_REJECTED",
    "STAGE_DEADLINE_CHANGED",
    "BREACH_RECORDED",
]

SlaEscalationTriggerLiteral = Literal[
    "APPROACHING_DEADLINE",
    "BREACHED_DEADLINE",
    "STAGE_DELAY",
    "UNASSIGNED_APPROACHING",
]

SlaEscalationStatusLiteral = Literal["OPEN", "ACKNOWLEDGED", "RESOLVED"]


class SlaPolicySummaryModel(BaseModel):
    """Metadata and provenance for the applied SLA policy."""

    model_config = ConfigDict(extra="forbid")

    policy_id: str | None = None
    policy_version: str | None = None
    policy_provenance: SlaPolicyProvenanceLiteral = "UNAVAILABLE"
    is_verified_official_policy: bool = False
    provenance_notice: str
    effective_from: datetime | None = None
    resolution_deadline_hours: int | None = None
    warning_threshold_pct: float | None = None
    pause_allowed: bool = False
    max_extension_hours: int | None = None
    max_extensions_count: int | None = None


class SlaEventItemModel(BaseModel):
    """Append-only SLA pause, resume, extension, or breach event record."""

    model_config = ConfigDict(extra="forbid")

    event_id: str
    grievance_id: str
    event_type: SlaEventTypeLiteral
    event_status: Literal["RECORDED", "PENDING_APPROVAL", "APPROVED", "REJECTED"] = "RECORDED"
    actor_id: str
    actor_name: str
    actor_role: str
    reason: str
    previous_state: str | None = None
    new_state: str | None = None
    previous_deadline_at: datetime | None = None
    new_deadline_at: datetime | None = None
    extension_hours: int | None = None
    created_at: datetime


class SlaEscalationItemModel(BaseModel):
    """Rule-based SLA escalation alert distinct from emergency priority."""

    model_config = ConfigDict(extra="forbid")

    escalation_id: str
    grievance_id: str
    trigger_code: SlaEscalationTriggerLiteral
    status: SlaEscalationStatusLiteral
    summary: str
    triggered_at: datetime
    responsible_officer_id: str | None = None
    acknowledged_by_actor_id: str | None = None
    acknowledged_at: datetime | None = None
    acknowledgment_note: str | None = None
    resolved_by_actor_id: str | None = None
    resolved_at: datetime | None = None
    resolution_note: str | None = None
    record_version: int = 1


class SlaAvailableActionsModel(BaseModel):
    """Server-computed capability flags for the active caller on this case's SLA."""

    model_config = ConfigDict(extra="forbid")

    can_pause: bool = False
    can_resume: bool = False
    can_request_extension: bool = False
    can_decide_extension: bool = False
    can_manage_escalations: bool = False


class CaseSlaStatusResponse(BaseModel):
    """Authoritative B06 SLA status, deadline breakdown, history, and escalations."""

    model_config = ConfigDict(extra="forbid")

    grievance_id: str
    record_version: int = 1
    availability_status: Literal["AVAILABLE", "UNAVAILABLE"] = "AVAILABLE"
    unavailable_reason: str | None = None
    sla_state: ExtendedSlaStateLiteral
    clock_started_at: datetime | None = None
    original_deadline_at: datetime | None = None
    effective_deadline_at: datetime | None = None
    current_stage_id: str | None = None
    current_stage_deadline_at: datetime | None = None
    stage_overdue: bool = False
    elapsed_hours: float | None = None
    remaining_hours: float | None = None
    overdue_hours: float = 0.0
    time_consumed_pct: float | None = None
    is_paused: bool = False
    paused_at: datetime | None = None
    total_paused_hours: float = 0.0
    total_extension_hours: int = 0
    approved_extensions_count: int = 0
    pending_extension_event_id: str | None = None
    responsible_officer_id: str | None = None
    responsible_officer_name: str | None = None
    ml_breach_probability_status: Literal["BLOCKED_UNAVAILABLE"] = "BLOCKED_UNAVAILABLE"
    ml_breach_probability_notice: str = (
        "Operational ML SLA breach probability remains BLOCKED pending empirical validation "
        "(CASE-M12-04). Indicators shown are strictly deterministic rule-based states."
    )
    policy: SlaPolicySummaryModel
    available_actions: SlaAvailableActionsModel
    events: list[SlaEventItemModel] = Field(default_factory=list)
    escalations: list[SlaEscalationItemModel] = Field(default_factory=list)
    computed_at: datetime


class SlaPauseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=10, max_length=1000)
    expected_record_version: int = Field(ge=1)


class SlaResumeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=10, max_length=1000)
    expected_record_version: int = Field(ge=1)


class SlaExtensionRequestPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    extension_hours: int = Field(ge=1, le=240)
    reason: str = Field(min_length=10, max_length=1000)
    expected_record_version: int = Field(ge=1)


class SlaExtensionDecisionPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["APPROVE", "REJECT"]
    reason: str = Field(min_length=10, max_length=1000)
    expected_record_version: int = Field(ge=1)


class SlaEscalationActionPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["ACKNOWLEDGE", "RESOLVE"]
    reason: str = Field(min_length=10, max_length=1000)
    expected_record_version: int = Field(ge=1)
