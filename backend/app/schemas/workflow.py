"""Strict Pydantic v2 schemas for B07 Dynamic Investigation Workflow & Officer Actions."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

WorkflowProvenanceLiteral = Literal["DEMONSTRATION", "VERIFIED_OFFICIAL"]
TaskStatusLiteral = Literal["PENDING", "IN_PROGRESS", "COMPLETED", "CANCELLED"]
TaskPriorityLiteral = Literal["HIGH", "MEDIUM", "LOW"]
NoteTypeLiteral = Literal[
    "OBSERVATION", "INTERNAL", "ACTION_RECORD", "FOLLOW_UP", "INFO_REQUEST"
]
NoteVisibilityLiteral = Literal["INTERNAL_ONLY", "SUPERVISOR_ONLY", "CITIZEN_PREPARED_DRAFT"]
RecommendationDecisionLiteral = Literal["ACCEPTED", "MODIFIED", "DISMISSED"]
CoordinationRequestTypeLiteral = Literal[
    "REASSIGNMENT_REQUEST",
    "INTERDEPARTMENTAL_COORDINATION",
    "JURISDICTION_TRANSFER",
]
CoordinationStatusLiteral = Literal["OPEN", "APPROVED", "REJECTED", "COMPLETED"]
ResolutionOutcomeLiteral = Literal[
    "SUBSTANTIVE_RESOLUTION",
    "ADMINISTRATIVE_DISPOSAL",
    "DUPLICATE_LINKAGE",
    "CITIZEN_WITHDRAWAL",
    "JURISDICTION_TRANSFER",
]
ResolutionProposalStatusLiteral = Literal["PROPOSED", "APPROVED", "REJECTED"]


class WorkflowStageStateModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stage_id: str
    label: str
    order: int
    required: bool
    is_active_condition: bool
    is_current: bool
    is_completed: bool
    requires_approval: bool
    checkpoint_approved: bool
    allowed_next_stages: list[str] = Field(default_factory=list)


class InvestigationTaskModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str
    grievance_id: str
    workflow_stage_id: str
    title: str
    description: str = ""
    assigned_officer_id: str | None = None
    assigned_officer_name: str | None = None
    priority: TaskPriorityLiteral = "MEDIUM"
    due_at: datetime | None = None
    status: TaskStatusLiteral = "PENDING"
    is_required: bool = False
    is_followup: bool = False
    depends_on_task_ids: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    completion_notes: str | None = None
    completed_at: datetime | None = None
    cancelled_reason: str | None = None
    cancelled_at: datetime | None = None
    created_by_actor_id: str
    record_version: int = 1
    created_at: datetime
    updated_at: datetime


class NoteRevisionEntryModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    revision_number: int
    body: str
    edited_by_actor_id: str
    edited_by_name: str
    edited_at: datetime


class InvestigationNoteModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note_id: str
    grievance_id: str
    note_type: NoteTypeLiteral
    visibility: NoteVisibilityLiteral
    body: str
    evidence_ids: list[str] = Field(default_factory=list)
    author_actor_id: str
    author_name: str
    author_role: str
    revision_number: int = 1
    revision_history: list[NoteRevisionEntryModel] = Field(default_factory=list)
    record_version: int = 1
    created_at: datetime
    updated_at: datetime


class IntelligentRecommendationModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recommendation_key: str
    category: Literal[
        "INVESTIGATION_STEP",
        "MISSING_EVIDENCE",
        "DEPARTMENT_COORDINATION",
        "AUTHORIZED_RESOURCE",
    ]
    suggested_action: str
    reason: str
    source_provenance: str
    applicable_stage_id: str
    availability_status: Literal["AVAILABLE", "UNAVAILABLE"] = "AVAILABLE"
    confidence: float | None = None
    human_review_required: Literal[True] = True
    review_decision: RecommendationDecisionLiteral | None = None
    review_note: str | None = None
    reviewed_by_name: str | None = None
    reviewed_at: datetime | None = None


class CoordinationRequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: str
    grievance_id: str
    request_type: CoordinationRequestTypeLiteral
    target_department_id: str | None = None
    target_officer_id: str | None = None
    target_jurisdiction_id: str | None = None
    status: CoordinationStatusLiteral = "OPEN"
    reason: str
    requested_by_actor_id: str
    requested_by_name: str
    decided_by_actor_id: str | None = None
    decision_note: str | None = None
    decided_at: datetime | None = None
    record_version: int = 1
    created_at: datetime
    updated_at: datetime


class ResolutionProposalModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proposal_id: str
    grievance_id: str
    outcome_category: ResolutionOutcomeLiteral
    findings_summary: str
    action_taken: str
    evidence_ids: list[str] = Field(default_factory=list)
    status: ResolutionProposalStatusLiteral = "PROPOSED"
    proposed_by_actor_id: str
    proposed_by_name: str
    proposed_at: datetime
    reviewed_by_actor_id: str | None = None
    reviewed_by_name: str | None = None
    review_note: str | None = None
    reviewed_at: datetime | None = None
    record_version: int = 1


class CaseWorkflowResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    grievance_id: str
    workflow_id: str
    workflow_version: str
    workflow_label: str
    workflow_provenance: WorkflowProvenanceLiteral = "DEMONSTRATION"
    is_verified_official_procedure: bool = False
    provenance_notice: str
    current_stage_id: str
    progress_pct: float
    next_recommended_action: str
    record_version: int = 1
    can_mutate_workflow: bool = False
    can_approve_checkpoints_and_resolutions: bool = False
    stages: list[WorkflowStageStateModel] = Field(default_factory=list)
    tasks: list[InvestigationTaskModel] = Field(default_factory=list)
    notes: list[InvestigationNoteModel] = Field(default_factory=list)
    recommendations: list[IntelligentRecommendationModel] = Field(default_factory=list)
    coordination_requests: list[CoordinationRequestModel] = Field(default_factory=list)
    resolution_proposals: list[ResolutionProposalModel] = Field(default_factory=list)
    citizen_communication_boundary_notice: str = (
        "Info requests persist an internal CITIZEN_PREPARED_DRAFT workflow note and dispatch "
        "a linked citizen communication record when Communication Hub delivery is enabled."
    )


class StageTransitionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_stage_id: str = Field(min_length=2, max_length=80)
    reason: str = Field(min_length=10, max_length=1000)
    expected_record_version: int = Field(ge=1)


class CheckpointApprovalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=10, max_length=1000)
    expected_record_version: int = Field(ge=1)


class CreateTaskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workflow_stage_id: str = Field(min_length=2, max_length=80)
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=1500)
    assigned_officer_id: str | None = Field(default=None, max_length=80)
    assigned_officer_name: str | None = Field(default=None, max_length=160)
    priority: TaskPriorityLiteral = "MEDIUM"
    due_at: datetime | None = None
    is_required: bool = False
    is_followup: bool = False
    depends_on_task_ids: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)


class UpdateTaskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: TaskStatusLiteral | None = None
    assigned_officer_id: str | None = Field(default=None, max_length=80)
    assigned_officer_name: str | None = Field(default=None, max_length=160)
    priority: TaskPriorityLiteral | None = None
    due_at: datetime | None = None
    completion_notes: str | None = Field(default=None, max_length=1500)
    cancelled_reason: str | None = Field(default=None, max_length=1000)
    evidence_ids: list[str] | None = None
    expected_record_version: int = Field(ge=1)


class CreateNoteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note_type: NoteTypeLiteral = "OBSERVATION"
    visibility: NoteVisibilityLiteral = "INTERNAL_ONLY"
    body: str = Field(min_length=5, max_length=4000)
    evidence_ids: list[str] = Field(default_factory=list)


class ReviseNoteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: str = Field(min_length=5, max_length=4000)
    expected_record_version: int = Field(ge=1)


class ReviewRecommendationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recommendation_key: str = Field(min_length=2, max_length=120)
    suggested_action: str = Field(min_length=3, max_length=300)
    decision: RecommendationDecisionLiteral
    reason: str = Field(min_length=10, max_length=1000)


class CreateCoordinationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_type: CoordinationRequestTypeLiteral
    target_department_id: str | None = Field(default=None, max_length=80)
    target_officer_id: str | None = Field(default=None, max_length=80)
    target_jurisdiction_id: str | None = Field(default=None, max_length=80)
    reason: str = Field(min_length=10, max_length=1000)


class DecideCoordinationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["APPROVED", "REJECTED", "COMPLETED"]
    decision_note: str = Field(min_length=10, max_length=1000)
    expected_record_version: int = Field(ge=1)


class InfoRequestPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    requested_items: str = Field(min_length=10, max_length=2000)
    reason: str = Field(min_length=10, max_length=1000)
    expected_grievance_version: int = Field(ge=1)


class CreateResolutionProposalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    outcome_category: ResolutionOutcomeLiteral
    findings_summary: str = Field(min_length=15, max_length=3000)
    action_taken: str = Field(min_length=10, max_length=2000)
    evidence_ids: list[str] = Field(default_factory=list)


class ReviewResolutionProposalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["APPROVED", "REJECTED"]
    review_note: str = Field(min_length=10, max_length=1500)
    expected_record_version: int = Field(ge=1)
    expected_grievance_version: int = Field(ge=1)
