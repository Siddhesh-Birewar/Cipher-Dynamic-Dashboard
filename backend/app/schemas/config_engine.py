from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.conditions import ConditionRule

FieldTypeLiteral = Literal[
    "text",
    "multiline_text",
    "integer",
    "decimal",
    "currency",
    "boolean",
    "date",
    "datetime",
    "enum",
    "multi_select",
    "reference_id",
    "readonly",
]

SensitivityLevelLiteral = Literal["STANDARD", "PII", "RESTRICTED"]
WidgetImplementationStatusLiteral = Literal[
    "IMPLEMENTED",
    "PLACEHOLDER",
    "UNAVAILABLE",
    "UNAUTHORIZED",
    "UNSUPPORTED",
]
PredictionAvailabilityLiteral = Literal["AVAILABLE", "LIMITED", "UNAVAILABLE"]
PredictionSourceLiteral = Literal[
    "SURVIVAL_MODEL",
    "GRADIENT_BOOSTED",
    "HISTORICAL_MEDIAN",
    "SIMILAR_CASES",
    "DEMO_FIXTURE",
    "NONE",
]


class FieldValidationRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    min_value: float | None = None
    max_value: float | None = None
    min_length: int | None = None
    max_length: int | None = None
    pattern: str | None = None
    currency_code: str | None = None


class DynamicFieldDefinition(BaseModel):
    """Validated field metadata separating structure/validation from stored case values."""

    model_config = ConfigDict(extra="forbid")

    field_id: str
    label: str
    description: str | None = None
    field_type: FieldTypeLiteral
    required: bool = False
    editable: bool = True
    is_verified_only: bool = False
    pii_sensitive: bool = False
    sensitivity_level: SensitivityLevelLiteral = "STANDARD"
    allowed_values: list[str] = Field(default_factory=list)
    display_format: str | None = None
    validation: FieldValidationRule | None = None
    visibility_condition: ConditionRule | None = None
    editability_condition: ConditionRule | None = None
    required_permissions: list[str] = Field(default_factory=list)


class AuthorizedDynamicFieldDescriptor(BaseModel):
    """Field descriptor serialized to authorized callers with computed presentation flags."""

    field_id: str
    label: str
    description: str | None = None
    field_type: FieldTypeLiteral
    required: bool
    editable_for_current_user: bool
    is_verified_only: bool
    pii_sensitive: bool
    sensitivity_level: SensitivityLevelLiteral
    allowed_values: list[str] = Field(default_factory=list)
    display_format: str | None = None
    validation: FieldValidationRule | None = None
    visibility_condition: ConditionRule | None = None
    currently_visible: bool = True
    is_masked_for_current_user: bool = False


class DashboardSectionDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    section_id: str
    title: str
    description: str | None = None
    visibility_condition: ConditionRule | None = None
    fields: list[DynamicFieldDefinition] = Field(default_factory=list)


class AuthorizedDashboardSection(BaseModel):
    section_id: str
    title: str
    description: str | None = None
    currently_visible: bool = True
    fields: list[AuthorizedDynamicFieldDescriptor] = Field(default_factory=list)


class WidgetCatalogEntry(BaseModel):
    widget_id: str
    title: str
    widget_type: str
    implementation_status: WidgetImplementationStatusLiteral = "IMPLEMENTED"
    backend_query_id: str | None = None
    data_source_tier: str = "LIVE_PORTAL"
    enabled: bool = True
    required_permissions: list[str] = Field(default_factory=list)
    empty_state_message: str = "Unavailable."


class AuthorizedWidgetDescriptor(BaseModel):
    widget_id: str
    title: str
    widget_type: str
    status: WidgetImplementationStatusLiteral
    data_source_tier: str
    enabled: bool
    empty_state_message: str


class WorkflowStageConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stage_id: str
    label: str
    sequence: int
    required_tasks: list[str] = Field(default_factory=list)
    applicable_condition: ConditionRule | None = None
    required_permissions: list[str] = Field(default_factory=list)


class WorkflowConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workflow_id: str
    display_name: str
    is_demo_workflow: bool = True
    stages: list[WorkflowStageConfig] = Field(min_length=1)


class AuthorizedWorkflowStage(BaseModel):
    stage_id: str
    label: str
    sequence: int
    required_tasks: list[str]
    applicable: bool = True
    completion_state: Literal["COMPLETED", "ACTIVE", "PENDING"]
    permitted_for_current_user: bool


class AuthorizedWorkflowRepresentation(BaseModel):
    workflow_id: str
    display_name: str
    is_demo_workflow: bool
    current_stage_id: str
    stages: list[AuthorizedWorkflowStage]


class CaseDashboardConfigFile(BaseModel):
    """Schema v1.1.0 case definition parsed & validated from dashboards/cases/."""

    model_config = ConfigDict(extra="forbid")

    config_id: str
    schema_version: Literal["1.1.0"]
    dashboard_type: Literal["CASE_DETAIL"]
    display_name: str
    domain_id: str | None = None
    category_ids: list[str] = Field(default_factory=list)
    workspace_id: str
    is_restricted: bool = False
    is_domain_default: bool = False
    is_fallback: bool = False
    required_permissions: list[str] = Field(default_factory=list)
    sensitivity_restrictions: list[str] = Field(default_factory=list)
    allowed_actions: list[str] = Field(default_factory=list)
    widgets: list[str] = Field(min_length=1)
    sections: list[DashboardSectionDefinition] = Field(default_factory=list)
    workflow: WorkflowConfig
    feature_availability: dict[str, bool] = Field(default_factory=dict)


class ConfigurationProvenance(BaseModel):
    resolution_strategy: Literal[
        "EXPLICIT_CASE_CONFIG",
        "DOMAIN_AND_CATEGORY",
        "DOMAIN_DEFAULT",
        "GENERIC_FALLBACK",
    ]
    source_filename: str
    registry_version: str
    taxonomy_version: str


class CaseDashboardDefinitionResponse(BaseModel):
    """Authorized metadata definition resolved for a specific grievance & caller."""

    grievance_id: str
    config_id: str
    schema_version: str
    dashboard_type: Literal["CASE_DETAIL"] = "CASE_DETAIL"
    display_name: str
    domain_id: str
    category_id: str
    workspace_id: str
    is_fallback: bool
    fallback_reason: str | None = None
    provenance: ConfigurationProvenance
    sensitivity_restrictions: list[str] = Field(default_factory=list)
    sections: list[AuthorizedDashboardSection]
    widgets: list[AuthorizedWidgetDescriptor]
    workflow: AuthorizedWorkflowRepresentation
    allowed_actions: list[str]
    feature_availability: dict[str, bool]


class WorkspaceQueueColumnDescriptor(BaseModel):
    key: str
    label: str
    visible: bool = True


class WorkspaceFilterDescriptor(BaseModel):
    filter_id: str
    label: str
    filter_type: Literal["search", "select", "date_range"]
    options: list[str] = Field(default_factory=list)


class WorkspaceDashboardDefinitionResponse(BaseModel):
    """Authorized Dashboard A workspace metadata resolved from frozen workspace configs."""

    dashboard_id: str
    workspace_id: str
    display_name: str
    schema_version: str = "1.1.0"
    is_restricted: bool
    sensitivity_restrictions: list[str] = Field(default_factory=list)
    queue_columns: list[WorkspaceQueueColumnDescriptor]
    available_filters: list[WorkspaceFilterDescriptor]
    overview_widgets: list[AuthorizedWidgetDescriptor]
    allowed_actions: list[str]
    feature_availability: dict[str, bool]


class DynamicFieldValuesUpdateRequest(BaseModel):
    """Authorized mutation request scoped to editable dynamic fields only."""

    values: dict[str, Any] = Field(default_factory=dict)
    expected_version: int | None = None


class ResolutionPredictionContract(BaseModel):
    """T00-T14 compatible prediction availability contract (honest unavailable default)."""

    grievance_id: str
    availability_status: PredictionAvailabilityLiteral = "UNAVAILABLE"
    prediction_source: PredictionSourceLiteral = "NONE"
    supported_domain: bool = False
    estimated_remaining_duration_hours: float | None = None
    prediction_range_hours: list[float] | None = None
    model_version: str | None = None
    prediction_timestamp: datetime
    uncertainty_info: str | None = None
    sla_breach_probability: float | None = None
    unavailable_reason: str
    is_demo: bool = True


class ResearchQuantileInterval(BaseModel):
    """Censor-aware interval bounded within validated domain and landmark limits."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    interval_label: str
    nominal_coverage: float
    available: bool
    lower_hours: float | None = None
    median_hours: float | None = None
    upper_hours: float | None = None
    calibrator_method: str | None = None
    unavailable_reason: str | None = None
    formal_finite_sample_guarantee: Literal[False] = False
    coverage_caveat: str = (
        "Experimentally assessed using censor-aware methods on synthetic data; "
        "formal finite-sample coverage guarantees not established."
    )


class ResearchDurationDistribution(BaseModel):
    """Explicit quantile summary separating counterfactual survival vs observable CIF."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    available: bool
    distribution_owner: str | None = None
    p10_hours: float | None = None
    p25_hours: float | None = None
    p50_hours: float | None = None
    p75_hours: float | None = None
    p90_hours: float | None = None
    max_horizon_hours: float | None = None
    unavailable_reason: str | None = None
    experimental_notice: str


class ResearchProvenanceSpec(BaseModel):
    """Explicit synthetic origin preventing confusion with real operational history."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    is_synthetic: Literal[True] = True
    model_training_provenance: Literal["SYNTHETIC_CALIBRATED_V2"] = "SYNTHETIC_CALIBRATED_V2"
    is_training_eligible_operational: Literal[False] = False
    demo_provenance_tag: str
    fallback_origin: str
    stratum_key: str | None = None
    stratum_level: str | None = None
    stratum_n_train: int | None = None


class ResearchModelOwnershipSpec(BaseModel):
    """Explicit estimand and calibration ownership breakdown."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    prediction_source: PredictionSourceLiteral
    survival_curve_owner: str | None = None
    survival_calibrator_method: str | None = None
    competing_cif_owner: str | None = None
    interval_owner: str | None = None
    interval_calibrator_method: str | None = None
    interval_suppression_reasons: list[str] = Field(default_factory=list)
    use_empirical_fallback_only: bool = False


class ResearchPreviewContract(BaseModel):
    """Strict non-operational synthetic research preview response contract (T13)."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    grievance_id: str
    case_version: int
    observation_at: datetime
    prediction_mode: Literal["intake", "checkpoint"]
    availability_status: PredictionAvailabilityLiteral
    authorized_for_operational_use: Literal[False] = False
    is_demo_record: bool
    supported_domain: bool
    provenance: ResearchProvenanceSpec
    reason_codes: list[str] = Field(default_factory=list)
    caution_codes: list[str] = Field(default_factory=list)
    supported_horizons_hours: list[int] = Field(default_factory=list)
    unsupported_horizons_hours: list[int] = Field(default_factory=list)
    max_supported_horizon_hours: float | None = None
    model_version: str | None = None
    runtime_version: str | None = None
    calibrator_version: str | None = None
    applicability_policy_version: str | None = None
    bundle_sha256: str | None = None
    model_ownership: ResearchModelOwnershipSpec
    cause_specific_survival_probs: dict[str, float | None] = Field(default_factory=dict)
    overall_event_free_survival: dict[str, float | None] = Field(default_factory=dict)
    substantive_resolution_cif: dict[str, float | None] = Field(default_factory=dict)
    duplicate_closure_cif: dict[str, float | None] = Field(default_factory=dict)
    withdrawal_cif: dict[str, float | None] = Field(default_factory=dict)
    transfer_cif: dict[str, float | None] = Field(default_factory=dict)
    cause_specific_quantiles: ResearchDurationDistribution | None = None
    observable_cif_quantiles: ResearchDurationDistribution | None = None
    uncertainty_intervals: dict[str, ResearchQuantileInterval] = Field(default_factory=dict)
    synthetic_aalen_johansen_cif: dict[str, float | None] | None = None
    sla_breach_probability: None = None
    statutory_sla_breach_prediction: Literal["UNIMPLEMENTED"] = "UNIMPLEMENTED"
    estimand_notice: str
    experimental_disclaimer: str = (
        "Synthetic experimental prediction — not authorized for operational decision-making."
    )


class GrievanceLifecycleEventRecord(BaseModel):
    """Lifecycle observation timestamp record prepared for T00-T14 without leakage."""

    lifecycle_event_id: str
    grievance_id: str
    event_kind: str
    case_status_at_observation: str
    workflow_stage_id: str | None = None
    occurred_at: datetime
    observed_at: datetime
    actor_id: str
    actor_role: str
    provenance: Literal["DEMO_SIMULATION", "OPERATIONAL"]
    is_training_eligible: bool = False
    notes: str | None = None


class GrievanceLifecycleResponse(BaseModel):
    grievance_id: str
    is_demo_record: bool
    sla_vs_prediction_note: str
    events: list[GrievanceLifecycleEventRecord]
