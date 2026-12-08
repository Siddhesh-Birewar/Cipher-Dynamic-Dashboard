"""Strict Pydantic v2 contracts for B09 Case Analytics, Reports & Secure Data Export."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

FieldApplicabilityStatusLiteral = Literal[
    "POPULATED",
    "MISSING",
    "NOT_APPLICABLE",
    "RESTRICTED",
    "UNAVAILABLE",
]

RiskSeverityLiteral = Literal["LOW", "MODERATE", "HIGH", "CRITICAL"]

ReportTypeLiteral = Literal[
    "CASE_SUMMARY",
    "DETAILED_INVESTIGATION",
    "INVESTIGATION_HISTORY",
    "EVIDENCE_INVENTORY",
    "RESOLUTION_SUMMARY",
]

RedactionProfileLiteral = Literal[
    "INTERNAL_INVESTIGATION",
    "SUPERVISOR_AUTHORIZED",
    "CITIZEN_SAFE",
    "REDACTED_EXTERNAL",
]

ExportFormatLiteral = Literal["JSON", "CSV"]


class FieldCompletenessDetailModel(BaseModel):
    """Per-field completeness classification aligned to category & authorization."""

    model_config = ConfigDict(extra="forbid")

    field_key: str
    label: str
    section: str
    required: bool
    status: FieldApplicabilityStatusLiteral
    counts_toward_denominator: bool
    note: str | None = None


class CompletenessCategoryBreakdownModel(BaseModel):
    """Completeness rollup per analytical domain."""

    model_config = ConfigDict(extra="forbid")

    bucket_key: str
    label: str
    applicable_count: int = Field(ge=0)
    populated_count: int = Field(ge=0)
    missing_count: int = Field(ge=0)
    excluded_count: int = Field(ge=0)
    completeness_pct: float | None = Field(default=None, ge=0.0, le=100.0)


class CaseCompletenessAnalyticsModel(BaseModel):
    """Dynamic category-aware completeness distinct from workflow progress."""

    model_config = ConfigDict(extra="forbid")

    applicable_fields_count: int = Field(ge=0)
    populated_fields_count: int = Field(ge=0)
    missing_fields_count: int = Field(ge=0)
    excluded_not_applicable_count: int = Field(ge=0)
    excluded_restricted_count: int = Field(ge=0)
    excluded_unavailable_count: int = Field(ge=0)
    overall_completeness_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    required_applicable_count: int = Field(ge=0)
    required_populated_count: int = Field(ge=0)
    required_completeness_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    missing_required_labels: list[str] = Field(default_factory=list)
    by_category: list[CompletenessCategoryBreakdownModel] = Field(default_factory=list)
    field_details: list[FieldCompletenessDetailModel] = Field(default_factory=list)
    completeness_vs_progress_note: str


class DurationStageEntryModel(BaseModel):
    """Merged timezone-aware duration breakdown per status or workflow stage."""

    model_config = ConfigDict(extra="forbid")

    stage_key: str
    label: str
    duration_hours: float = Field(ge=0.0)
    interval_count: int = Field(ge=0)
    is_current: bool = False
    has_missing_timestamps: bool = False


class CaseInvestigationTimeAnalyticsModel(BaseModel):
    """Timezone-aware investigation timing separating calendar, active, and SLA time."""

    model_config = ConfigDict(extra="forbid")

    submitted_at: datetime | None = None
    first_assigned_at: datetime | None = None
    first_resolved_at: datetime | None = None
    verified_closed_at: datetime | None = None
    reopened_at: datetime | None = None
    computed_at: datetime
    is_closed: bool = False
    is_reopened: bool = False
    reopening_cycles: int = Field(default=0, ge=0)
    total_calendar_elapsed_hours: float | None = Field(default=None, ge=0.0)
    time_to_first_assignment_hours: float | None = Field(default=None, ge=0.0)
    time_to_first_resolution_hours: float | None = Field(default=None, ge=0.0)
    sla_paused_hours: float = Field(default=0.0, ge=0.0)
    active_investigation_hours: float | None = Field(default=None, ge=0.0)
    sla_elapsed_hours: float | None = Field(default=None, ge=0.0)
    sla_remaining_hours: float | None = None
    sla_overdue_hours: float = Field(default=0.0, ge=0.0)
    sla_state: str = "UNAVAILABLE"
    clock_anomaly_detected: bool = False
    clock_anomaly_notes: list[str] = Field(default_factory=list)
    missing_timestamp_fields: list[str] = Field(default_factory=list)
    stage_durations: list[DurationStageEntryModel] = Field(default_factory=list)
    timing_basis_note: str


class WorkflowProgressStageBreakdownModel(BaseModel):
    """Per-stage task completion & checkpoint readiness."""

    model_config = ConfigDict(extra="forbid")

    stage_id: str
    label: str
    order: int
    required: bool
    is_current: bool
    is_completed: bool
    checkpoint_approved: bool
    total_tasks: int = Field(ge=0)
    completed_tasks: int = Field(ge=0)


class CaseWorkflowProgressAnalyticsModel(BaseModel):
    """Workflow and action progress derived strictly from B07 persisted records."""

    model_config = ConfigDict(extra="forbid")

    workflow_id: str
    workflow_label: str
    workflow_provenance: Literal["DEMONSTRATION", "VERIFIED_OFFICIAL"] = "DEMONSTRATION"
    current_stage_id: str
    overall_progress_pct: float = Field(ge=0.0, le=100.0)
    required_stages_total: int = Field(ge=0)
    required_stages_completed: int = Field(ge=0)
    total_tasks: int = Field(ge=0)
    completed_tasks: int = Field(ge=0)
    pending_tasks: int = Field(ge=0)
    in_progress_tasks: int = Field(ge=0)
    cancelled_tasks: int = Field(ge=0)
    open_coordination_requests: int = Field(ge=0)
    open_info_requests: int = Field(ge=0)
    unreviewed_citizen_responses: int = Field(ge=0)
    total_notes: int = Field(ge=0)
    pending_recommendations: int = Field(ge=0)
    resolution_proposals_count: int = Field(ge=0)
    stage_breakdown: list[WorkflowProgressStageBreakdownModel] = Field(default_factory=list)


class DeterministicRiskIndicatorModel(BaseModel):
    """Explainable deterministic rule-based attention/risk signal (never ML prediction)."""

    model_config = ConfigDict(extra="forbid")

    indicator_code: str
    title: str
    triggered: bool
    severity: RiskSeverityLiteral
    rationale: str
    threshold_rule: str
    observed_value: str
    is_statistical_prediction: Literal[False] = False


class RelatedGrievanceSummaryItemModel(BaseModel):
    """Authorized summary of a spatial cluster or historical duplicate match."""

    model_config = ConfigDict(extra="forbid")

    grievance_id: str
    case_reference: str
    relationship_kind: Literal["DUPLICATE_CANDIDATE", "SPATIAL_CLUSTER_MATCH"]
    status: str
    category_label: str
    jurisdiction_label: str
    similarity_or_distance_note: str
    review_decision: str | None = None


class CaseRelatedAnalyticsModel(BaseModel):
    """Authorized B04 location recurrence + B05 duplicate/historical summary."""

    model_config = ConfigDict(extra="forbid")

    duplicate_candidates_count: int = Field(default=0, ge=0)
    confirmed_duplicates_count: int = Field(default=0, ge=0)
    historical_matches_count: int = Field(default=0, ge=0)
    location_recurrence_count: int = Field(default=0, ge=0)
    location_recurrence_status: str = "NONE"
    hidden_restricted_excluded: bool = True
    corpus_isolation_notice: str
    items: list[RelatedGrievanceSummaryItemModel] = Field(default_factory=list)


class CaseAnalyticsResponse(BaseModel):
    """Unified M20 authoritative case analytics response."""

    model_config = ConfigDict(extra="forbid")

    grievance_id: str
    case_reference: str
    title: str
    status: str
    priority: str
    severity: str
    domain_label: str
    category_label: str
    is_restricted: bool
    is_demo: bool
    ml_prediction_status: Literal["UNAVAILABLE"] = "UNAVAILABLE"
    ml_prediction_notice: str = (
        "Operational ML predictions remain UNAVAILABLE (CASE-M12-04). "
        "Analytics metrics and risk indicators here are strictly deterministic rule-based."
    )
    sla_workflow_provenance_notice: str
    completeness: CaseCompletenessAnalyticsModel
    investigation_time: CaseInvestigationTimeAnalyticsModel
    workflow_progress: CaseWorkflowProgressAnalyticsModel
    risk_indicators: list[DeterministicRiskIndicatorModel] = Field(default_factory=list)
    active_risk_count: int = Field(ge=0)
    highest_risk_severity: RiskSeverityLiteral = "LOW"
    related_grievances: CaseRelatedAnalyticsModel
    generated_at: datetime


class ReportGenerateRequest(BaseModel):
    """Authoritative request for structured report preview or PDF generation."""

    model_config = ConfigDict(extra="forbid")

    report_type: ReportTypeLiteral
    redaction_profile: RedactionProfileLiteral
    include_related_summary: bool = True
    max_timeline_events: int = Field(default=100, ge=1, le=500)


class ExportGenerateRequest(BaseModel):
    """Authoritative bounded export request (CSV/JSON)."""

    model_config = ConfigDict(extra="forbid")

    report_type: ReportTypeLiteral
    export_format: ExportFormatLiteral
    redaction_profile: RedactionProfileLiteral
    max_records: int = Field(default=250, ge=1, le=500)


class ReportProvenanceBannerModel(BaseModel):
    """Explicit institutional provenance & non-endorsement notice inside every report."""

    model_config = ConfigDict(extra="forbid")

    system_name: str = "CIPHER Public Grievance Analytics & Reporting"
    is_demo_record: bool
    data_provenance_label: str
    sla_workflow_provenance: Literal["DEMONSTRATION", "VERIFIED_OFFICIAL", "UNAVAILABLE"]
    ml_prediction_status: Literal["UNAVAILABLE"] = "UNAVAILABLE"
    redaction_profile_applied: RedactionProfileLiteral
    official_endorsement_disclaimer: str = (
        "NOT AN OFFICIALLY SIGNED OR ELECTRONICALLY ENDORSED RECORD. "
        "Generated on demand by CIPHER operational case workspace."
    )
    provenance_notice: str
    generated_at: datetime
    generated_by_actor_id: str
    generated_by_role: str


class ReportTableModel(BaseModel):
    """Tabular section shared identically across preview, PDF, and CSV/JSON exports."""

    model_config = ConfigDict(extra="forbid")

    table_id: str
    title: str
    columns: list[str]
    rows: list[list[str]] = Field(default_factory=list)


class ReportSectionModel(BaseModel):
    """Structured report section after mandatory server-side redaction."""

    model_config = ConfigDict(extra="forbid")

    section_id: str
    title: str
    key_values: list[dict[str, str]] = Field(default_factory=list)
    paragraphs: list[str] = Field(default_factory=list)
    tables: list[ReportTableModel] = Field(default_factory=list)


class CaseReportPreviewResponse(BaseModel):
    """Canonical structured report payload returned by preview and wrapped in JSON export."""

    model_config = ConfigDict(extra="forbid")

    export_schema_version: str = "1.0.0"
    report_id: str
    grievance_id: str
    case_reference: str
    report_type: ReportTypeLiteral
    report_title: str
    redaction_profile: RedactionProfileLiteral
    effective_redaction_rules: list[str] = Field(default_factory=list)
    excluded_fields_summary: list[str] = Field(default_factory=list)
    record_limit_applied: int = Field(ge=1, le=500)
    records_included_count: int = Field(ge=0)
    records_truncated: bool = False
    is_restricted_case: bool
    provenance: ReportProvenanceBannerModel
    sections: list[ReportSectionModel] = Field(default_factory=list)
    analytics_snapshot: dict[str, Any] = Field(default_factory=dict)
