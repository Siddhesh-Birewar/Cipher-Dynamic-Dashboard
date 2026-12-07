import math
from datetime import datetime
from typing import Literal

from ml.resolution_prediction.taxonomy import CanonicalDomainLiteral, CanonicalWorkspaceLiteral
from pydantic import BaseModel, ConfigDict, Field, model_validator

CompetingOutcomeLiteral = Literal[
    "SUBSTANTIVE_VERIFIED_RESOLUTION",
    "DUPLICATE_CLOSURE",
    "CITIZEN_WITHDRAWAL",
    "JURISDICTION_TRANSFER",
    "ADMINISTRATIVE_DISPOSAL",
    "REOPENED_AFTER_CLOSURE",
    "UNRESOLVED_OBSERVATION",
]

MilestoneStateLiteral = Literal[
    "TRIGGERED_MET",
    "TRIGGERED_BREACHED",
    "MISSED_PAST_DEADLINE",
    "PENDING_WITHIN_DEADLINE",
    "CANCELLED_BY_COMPETING_EVENT",
    "NOT_APPLICABLE",
]

CensoringMechanismLiteral = Literal[
    "NON_INFORMATIVE_ADMINISTRATIVE_CUTOFF",
    "INFORMATIVE_COMPETING_RISK",
    "NOT_CENSORED_EVENT_OBSERVED",
]

SplitLiteral = Literal["TRAIN", "CAL", "VAL", "TEST"]


class EstimandSpecification(BaseModel):
    """Explicit statistical estimand preventing target/censoring conflation."""

    model_config = ConfigDict(extra="forbid")

    target_name: Literal[
        "CAUSE_SPECIFIC_SUBSTANTIVE_CLOSURE_SURVIVAL",
        "CUMULATIVE_INCIDENCE_SUBSTANTIVE_CLOSURE",
        "INTERMEDIATE_MILESTONE_COMPLETION",
    ]
    time_origin: str = "registered_at (UTC)"
    event_of_interest: CompetingOutcomeLiteral = "SUBSTANTIVE_VERIFIED_RESOLUTION"
    competing_events_treated_as_informative: tuple[CompetingOutcomeLiteral, ...] = (
        "DUPLICATE_CLOSURE",
        "CITIZEN_WITHDRAWAL",
        "JURISDICTION_TRANSFER",
        "ADMINISTRATIVE_DISPOSAL",
    )
    conditional_conditioning_rule: str = (
        "Predict S(t0 + delta | T > t0, X(t0)) using strictly features with "
        "available_at <= observation_at."
    )


class CaseIdentityRecord(BaseModel):
    """Canonical case & cluster identity for cross-split leakage prevention."""

    model_config = ConfigDict(extra="forbid")

    case_id: str = Field(min_length=3, max_length=64)
    case_group_id: str = Field(
        min_length=3,
        max_length=64,
        description="Duplicate cluster or shared incident ID kept together within one split.",
    )
    snapshot_id: str = Field(min_length=3, max_length=80)


class CanonicalTaxonomyDescriptor(BaseModel):
    """Validated canonical taxonomy representation inside lifecycle snapshots."""

    model_config = ConfigDict(extra="forbid")

    domain_id: CanonicalDomainLiteral
    workspace_id: CanonicalWorkspaceLiteral
    category_id: str = Field(min_length=2, max_length=80)
    sub_cohort_tag: str | None = None
    is_restricted: bool
    taxonomy_version: str = Field(min_length=3, max_length=32)


class IntakeTimeCovariates(BaseModel):
    """Intake-time covariates available strictly at t=0 registration."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    jurisdiction_tier: Literal["STATE_UT", "METRO_CITY"]
    normalized_location_key: str = Field(min_length=2, max_length=120)
    resolved_state: str | None = Field(default=None, max_length=80)
    severity_tier: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL", "UNKNOWN"]
    intake_channel: Literal["PORTAL", "HELPLINE_1930", "HELPLINE_112", "STATION_DESK", "OTHER"]
    has_initial_evidence: bool
    police_pendency_prior_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    court_pendency_prior_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    recovery_rate_prior_pct: float | None = Field(default=None, ge=0.0, le=100.0)


class ObservationTimestampWindow(BaseModel):
    """UTC observation window ensuring causality (registered_at <= observation_at)."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    registered_at: datetime
    observation_at: datetime
    elapsed_at_observation_hours: float = Field(ge=0.0)
    snapshot_index: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_chronology(self) -> "ObservationTimestampWindow":
        if self.registered_at.tzinfo is None or self.observation_at.tzinfo is None:
            raise ValueError(
                "registered_at and observation_at must be timezone-aware UTC timestamps."
            )
        if self.observation_at < self.registered_at:
            raise ValueError("observation_at cannot precede registered_at.")
        if not math.isfinite(self.elapsed_at_observation_hours):
            raise ValueError("elapsed_at_observation_hours must be finite.")
        return self


class ClosureEventRecord(BaseModel):
    """Substantive closure vs competing closure vs unresolved observation."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    outcome_type: CompetingOutcomeLiteral
    event_at: datetime | None = None
    event_elapsed_hours: float | None = Field(default=None, ge=0.0)
    reopened_at: datetime | None = None
    is_substantive_resolution: bool
    is_informative_competing_risk: bool

    @model_validator(mode="after")
    def validate_outcome_consistency(self) -> "ClosureEventRecord":
        if self.outcome_type == "UNRESOLVED_OBSERVATION":
            if self.event_at is not None or self.event_elapsed_hours is not None:
                raise ValueError(
                    "UNRESOLVED_OBSERVATION must not report a realized closure event."
                )
            if self.is_substantive_resolution:
                raise ValueError(
                    "UNRESOLVED_OBSERVATION cannot mark is_substantive_resolution=True."
                )
            return self

        if self.event_at is None or self.event_elapsed_hours is None:
            raise ValueError(
                f"Outcome '{self.outcome_type}' requires event_at and event_elapsed_hours."
            )
        if self.outcome_type == "SUBSTANTIVE_VERIFIED_RESOLUTION":
            if not self.is_substantive_resolution or self.is_informative_competing_risk:
                raise ValueError(
                    "SUBSTANTIVE_VERIFIED_RESOLUTION must have is_substantive_resolution=True "
                    "and is_informative_competing_risk=False."
                )
        elif self.outcome_type in {
            "DUPLICATE_CLOSURE",
            "CITIZEN_WITHDRAWAL",
            "JURISDICTION_TRANSFER",
            "ADMINISTRATIVE_DISPOSAL",
        }:
            if self.is_substantive_resolution:
                raise ValueError(
                    f"Competing outcome '{self.outcome_type}' cannot be substantive."
                )
            if not self.is_informative_competing_risk:
                raise ValueError(
                    f"Competing closure outcome '{self.outcome_type}' must NOT "
                    "default to non-informative censoring "
                    "(is_informative_competing_risk=True required)."
                )
        elif self.outcome_type == "REOPENED_AFTER_CLOSURE" and self.reopened_at is None:
            raise ValueError("REOPENED_AFTER_CLOSURE requires reopened_at timestamp.")
        return self


class MilestoneEventRecord(BaseModel):
    """Independent intermediate statutory or operational SLA milestone trajectory."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    milestone_id: str = Field(min_length=2, max_length=64)
    benchmark_id: str = Field(min_length=2, max_length=80)
    deadline_hours: float | None = Field(default=None, gt=0.0)
    state: MilestoneStateLiteral
    occurred_at: datetime | None = None
    occurred_elapsed_hours: float | None = Field(default=None, ge=0.0)
    completed_before_closure: bool | None = None

    @model_validator(mode="after")
    def validate_milestone(self) -> "MilestoneEventRecord":
        if self.state == "NOT_APPLICABLE":
            return self
        if self.deadline_hours is None:
            raise ValueError("Applicable milestones must specify positive deadline_hours.")
        if self.state in {"TRIGGERED_MET", "TRIGGERED_BREACHED"} and (
            self.occurred_at is None or self.occurred_elapsed_hours is None
        ):
            raise ValueError(
                f"Milestone '{self.state}' requires occurred_at & occurred_elapsed_hours."
            )
        return self


class CensoringRecord(BaseModel):
    """Explicit survival time, censoring horizon, and mechanism representation."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    censor_time_hours: float = Field(ge=0.0)
    observed_duration_hours: float = Field(ge=0.0)
    event_observed: bool
    censoring_mechanism: CensoringMechanismLiteral

    @model_validator(mode="after")
    def validate_censoring_math(self) -> "CensoringRecord":
        for val_name, val in (
            ("censor_time_hours", self.censor_time_hours),
            ("observed_duration_hours", self.observed_duration_hours),
        ):
            if not math.isfinite(val):
                raise ValueError(f"{val_name} must be finite.")
        if self.event_observed and self.censoring_mechanism != "NOT_CENSORED_EVENT_OBSERVED":
            raise ValueError(
                "Observed events must carry censoring_mechanism='NOT_CENSORED_EVENT_OBSERVED'."
            )
        if (
            not self.event_observed
            and self.censoring_mechanism == "NOT_CENSORED_EVENT_OBSERVED"
        ):
            raise ValueError("Censored rows cannot carry NOT_CENSORED_EVENT_OBSERVED.")
        if (
            self.event_observed
            and self.observed_duration_hours > self.censor_time_hours + 1e-6
        ):
            raise ValueError(
                "Observed resolution time cannot exceed administrative censor_time_hours."
            )
        return self


class DataProvenanceDescriptor(BaseModel):
    """Strict provenance preventing demo/synthetic leakage into operational flows."""

    model_config = ConfigDict(extra="forbid")

    source_id: Literal[
        "CIPHER_OPERATIONAL",
        "CIPHER_SYNTHETIC_V1",
        "CIPHER_SYNTHETIC_V2",
        "NYC_311",
        "CFPB_COMPLAINTS",
    ]
    source_type: Literal["OPERATIONAL", "SYNTHETIC_CALIBRATED_V2", "EXTERNAL_BENCHMARK"]
    is_demo: bool
    is_synthetic: bool
    is_training_eligible_operational: bool = False
    is_training_eligible_experimental: bool = False

    @model_validator(mode="after")
    def enforce_safety(self) -> "DataProvenanceDescriptor":
        if (self.is_demo or self.is_synthetic) and self.is_training_eligible_operational:
            raise ValueError(
                "Demo or synthetic rows can NEVER set is_training_eligible_operational=True."
            )
        if self.source_type != "OPERATIONAL" and self.is_training_eligible_operational:
            raise ValueError(
                "Only verified OPERATIONAL rows allow is_training_eligible_operational=True."
            )
        return self


class DatasetSplitAssignment(BaseModel):
    """Dataset partition assignment separating calibration cleanly from validation/test."""

    model_config = ConfigDict(extra="forbid")

    split: SplitLiteral
    split_cohort_label: str = Field(min_length=1, max_length=64)
    is_reserved_final_eval: bool = False

    @model_validator(mode="after")
    def validate_reserved_test(self) -> "DatasetSplitAssignment":
        if self.split == "TEST" and not self.is_reserved_final_eval:
            raise ValueError(
                "TEST split records must explicitly mark is_reserved_final_eval=True."
            )
        return self


class FeatureAvailabilityFlags(BaseModel):
    """Prediction-time availability tracking with explicit feature timestamps."""

    model_config = ConfigDict(extra="forbid")

    feature_available_at: datetime
    prior_resolution_basis: Literal[
        "EXACT_CITY",
        "EXACT_STATE",
        "TIER_AGGREGATE_FALLBACK",
        "MISSING",
    ]
    has_police_pendency_prior: bool
    has_court_pendency_prior: bool
    has_conditional_mid_lifecycle_features: bool = False
    stage_count_at_observation: int = Field(default=0, ge=0)


class LifecycleSnapshotRecord(BaseModel):
    """Complete, leakage-checked V2 lifecycle snapshot combining all 12 contract blocks."""

    model_config = ConfigDict(extra="forbid")

    identity: CaseIdentityRecord
    taxonomy: CanonicalTaxonomyDescriptor
    intake_covariates: IntakeTimeCovariates
    window: ObservationTimestampWindow
    closure: ClosureEventRecord
    milestones: list[MilestoneEventRecord] = Field(default_factory=list)
    censoring: CensoringRecord
    provenance: DataProvenanceDescriptor
    split_assignment: DatasetSplitAssignment
    feature_availability: FeatureAvailabilityFlags
    estimand: EstimandSpecification

    @model_validator(mode="after")
    def validate_snapshot_invariants(self) -> "LifecycleSnapshotRecord":
        if self.feature_availability.feature_available_at > self.window.observation_at:
            raise ValueError(
                "Causal boundary violation: feature_available_at > observation_at."
            )
        if (
            self.closure.outcome_type == "SUBSTANTIVE_VERIFIED_RESOLUTION"
            and not self.censoring.event_observed
        ):
            raise ValueError(
                "SUBSTANTIVE_VERIFIED_RESOLUTION requires censoring.event_observed=True."
            )
        if (
            self.closure.is_informative_competing_risk
            and self.censoring.censoring_mechanism != "INFORMATIVE_COMPETING_RISK"
        ):
            raise ValueError(
                "Competing closure outcomes must carry "
                "censoring_mechanism='INFORMATIVE_COMPETING_RISK'."
            )
        if (
            self.closure.event_at is not None
            and self.closure.event_at < self.window.registered_at
        ):
            raise ValueError("Closure event timestamp cannot precede case registration.")
        if (
            self.closure.event_at is not None
            and self.closure.event_at > self.window.observation_at
        ):
            raise ValueError(
                "Future-event leakage: closure.event_at exceeds observation_at cutoff."
            )
        if (
            self.closure.event_elapsed_hours is not None
            and self.closure.event_elapsed_hours
            > self.window.elapsed_at_observation_hours + 1e-6
        ):
            raise ValueError(
                "Future-event leakage: closure.event_elapsed_hours exceeds observation cutoff."
            )
        if (
            self.censoring.observed_duration_hours
            > self.window.elapsed_at_observation_hours + 1e-6
        ):
            raise ValueError(
                "observed_duration_hours cannot exceed elapsed_at_observation_hours."
            )
        for m in self.milestones:
            if (
                m.occurred_elapsed_hours is not None
                and m.occurred_elapsed_hours > self.window.elapsed_at_observation_hours + 1e-6
            ):
                raise ValueError(
                    f"Future-event leakage: '{m.milestone_id}' elapsed hours exceed cutoff."
                )
            if m.occurred_at is not None:
                if m.occurred_at < self.window.registered_at:
                    raise ValueError(
                        f"Milestone '{m.milestone_id}' occurred_at precedes registered_at."
                    )
                if m.occurred_at > self.window.observation_at:
                    raise ValueError(
                        f"Future-event leakage: '{m.milestone_id}' occurred "
                        "after observation_at."
                    )
                if self.closure.event_at is not None and m.occurred_at > self.closure.event_at:
                    raise ValueError(
                        f"Milestone '{m.milestone_id}' cannot occur after closure.event_at."
                    )
        return self
