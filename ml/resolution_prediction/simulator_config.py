import hashlib
import math
from typing import Literal

from ml.resolution_prediction.taxonomy import CanonicalDomainLiteral
from pydantic import BaseModel, ConfigDict, Field, model_validator

HazardFamilyLiteral = Literal[
    "LOGNORMAL",
    "WEIBULL",
    "PIECEWISE_EXPONENTIAL",
    "MIXTURE_LOGNORMAL",
]


class SeverityDistributionAssumption(BaseModel):
    """Explicitly labeled synthetic severity proportions (not empirical truth)."""

    model_config = ConfigDict(extra="forbid")

    LOW: float = Field(ge=0.0, le=1.0)
    MEDIUM: float = Field(ge=0.0, le=1.0)
    HIGH: float = Field(ge=0.0, le=1.0)
    CRITICAL: float = Field(ge=0.0, le=1.0)
    is_simulation_assumption: Literal[True] = True
    assumption_note: str = Field(min_length=10, max_length=240)

    @model_validator(mode="after")
    def check_sum(self) -> "SeverityDistributionAssumption":
        total = self.LOW + self.MEDIUM + self.HIGH + self.CRITICAL
        if not math.isclose(total, 1.0, abs_tol=1e-4):
            raise ValueError(f"Severity distribution must sum to 1.0 (got {total}).")
        return self


class BaselineEventDistributionSpec(BaseModel):
    """Domain baseline closure & milestone timing distribution detached from policy SLAs."""

    model_config = ConfigDict(extra="forbid")

    closure_median_hours: float = Field(gt=0.0)
    closure_log_sigma: float = Field(gt=0.05, le=2.5)
    weibull_shape_k: float = Field(default=1.15, gt=0.1, le=5.0)
    milestone_median_hours: float = Field(gt=0.0)
    derived_from_statutory_sla: Literal[False] = False
    is_simulation_assumption: Literal[True] = True


class ObservationWindowSpec(BaseModel):
    """Independent administrative follow-up cutoff C_i range (C_min, C_max)."""

    model_config = ConfigDict(extra="forbid")

    censor_min_hours: float = Field(gt=0.0)
    censor_max_hours: float = Field(gt=0.0)

    @model_validator(mode="after")
    def validate_bounds(self) -> "ObservationWindowSpec":
        if self.censor_max_hours <= self.censor_min_hours:
            raise ValueError("censor_max_hours must strictly exceed censor_min_hours.")
        return self


class GeographySamplingSpec(BaseModel):
    """Controls METRO_CITY vs STATE_UT and population vs uniform territorial weights."""

    model_config = ConfigDict(extra="forbid")

    metro_city_probability: float = Field(ge=0.0, le=1.0)
    territory_weighting: Literal["POPULATION_WEIGHTED_ASSUMPTION", "UNIFORM_SENSITIVITY"]
    require_state_disambiguation: Literal[True] = True


class CovariateEffectSpec(BaseModel):
    """Log-time additive effects across structural covariates."""

    model_config = ConfigDict(extra="forbid")

    severity_log_shifts: dict[Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"], float]
    police_pendency_slope_per_pct: float
    metro_tier_log_shift: float
    has_evidence_log_shift: float
    helpline_channel_log_shift: float


class MissingDataScenarioSpec(BaseModel):
    """Controlled missingness perturbation probabilities for robustness testing."""

    model_config = ConfigDict(extra="forbid")

    drop_optional_prior_prob: float = Field(default=0.0, ge=0.0, le=0.5)
    unmapped_city_alias_prob: float = Field(default=0.0, ge=0.0, le=0.5)


class CompetingRiskRatesSpec(BaseModel):
    """Base hazards for non-substantive competing closure modes."""

    model_config = ConfigDict(extra="forbid")

    duplicate_closure_prob: float = Field(ge=0.0, le=0.5)
    citizen_withdrawal_prob: float = Field(ge=0.0, le=0.5)
    jurisdiction_transfer_prob: float = Field(ge=0.0, le=0.5)


class StressTestScenarioSpec(BaseModel):
    """Named stress scenario overriding hazard family, censoring, or missingness cleanly."""

    model_config = ConfigDict(extra="forbid")

    scenario_id: str = Field(min_length=3, max_length=64)
    description: str = Field(min_length=10, max_length=320)
    hazard_family: HazardFamilyLiteral
    censor_window_multiplier: float = Field(default=1.0, gt=0.1, le=10.0)
    missing_data: MissingDataScenarioSpec


class V2SimulatorConfig(BaseModel):
    """Complete typed V2 simulation specification without executing generation."""

    model_config = ConfigDict(extra="forbid")

    config_version: str = Field(default="2.0.0-t02")
    reproducible_seed: int = Field(default=20261206, ge=0)
    total_rows_planned: int = Field(default=25000, ge=100, le=500000)
    hazard_family: HazardFamilyLiteral = "LOGNORMAL"
    prohibit_sla_derived_duration: Literal[True] = True
    split_ratios: dict[Literal["TRAIN", "CAL", "VAL", "TEST"], float]
    domain_proportions: dict[CanonicalDomainLiteral, float]
    severity_distributions: dict[CanonicalDomainLiteral, SeverityDistributionAssumption]
    geography: dict[CanonicalDomainLiteral, GeographySamplingSpec]
    baseline_event_distributions: dict[CanonicalDomainLiteral, BaselineEventDistributionSpec]
    covariate_effects: CovariateEffectSpec
    observation_windows: dict[CanonicalDomainLiteral, ObservationWindowSpec]
    competing_risks: CompetingRiskRatesSpec
    missing_data: MissingDataScenarioSpec
    stress_scenarios: list[StressTestScenarioSpec] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_proportions_and_domains(self) -> "V2SimulatorConfig":
        dom_sum = sum(self.domain_proportions.values())
        if not math.isclose(dom_sum, 1.0, abs_tol=1e-4):
            raise ValueError(f"domain_proportions must sum to 1.0 (got {dom_sum}).")
        split_sum = sum(self.split_ratios.values())
        if not math.isclose(split_sum, 1.0, abs_tol=1e-4):
            raise ValueError(f"split_ratios must sum to 1.0 (got {split_sum}).")
        expected_domains = set(self.domain_proportions.keys())
        for field_name, mapping in (
            ("severity_distributions", self.severity_distributions),
            ("geography", self.geography),
            ("baseline_event_distributions", self.baseline_event_distributions),
            ("observation_windows", self.observation_windows),
        ):
            if set(mapping.keys()) != expected_domains:
                raise ValueError(f"{field_name} keys must match domain_proportions exactly.")
        return self

    def config_hash(self) -> str:
        """Return deterministic SHA-256 digest of normalized JSON config."""
        canonical = self.model_dump_json()
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_default_v2_simulator_config() -> V2SimulatorConfig:
    """Construct reproducible default T02 simulation config (assumptions explicitly marked)."""
    return V2SimulatorConfig(
        reproducible_seed=20261206,
        total_rows_planned=25000,
        hazard_family="LOGNORMAL",
        split_ratios={"TRAIN": 0.60, "CAL": 0.15, "VAL": 0.10, "TEST": 0.15},
        domain_proportions={
            "CYBERCRIME": 0.35,
            "WOMEN_SAFETY": 0.15,
            "PROPERTY_THEFT": 0.25,
            "GENERAL_GRIEVANCES": 0.15,
            "CHILD_PROTECTION": 0.10,
        },
        severity_distributions={
            "CYBERCRIME": SeverityDistributionAssumption(
                LOW=0.15,
                MEDIUM=0.40,
                HIGH=0.30,
                CRITICAL=0.15,
                assumption_note=(
                    "Simulation assumption pending operational telemetry distribution."
                ),
            ),
            "WOMEN_SAFETY": SeverityDistributionAssumption(
                LOW=0.05,
                MEDIUM=0.25,
                HIGH=0.40,
                CRITICAL=0.30,
                assumption_note="Simulation assumption reflecting higher urgent triage mix.",
            ),
            "PROPERTY_THEFT": SeverityDistributionAssumption(
                LOW=0.25,
                MEDIUM=0.45,
                HIGH=0.22,
                CRITICAL=0.08,
                assumption_note=(
                    "Simulation assumption pending operational telemetry distribution."
                ),
            ),
            "GENERAL_GRIEVANCES": SeverityDistributionAssumption(
                LOW=0.25,
                MEDIUM=0.45,
                HIGH=0.20,
                CRITICAL=0.10,
                assumption_note=(
                    "Simulation assumption pending operational telemetry distribution."
                ),
            ),
            "CHILD_PROTECTION": SeverityDistributionAssumption(
                LOW=0.02,
                MEDIUM=0.13,
                HIGH=0.35,
                CRITICAL=0.50,
                assumption_note=(
                    "Simulation assumption reflecting statutory safeguarding priority."
                ),
            ),
        },
        geography={
            "CYBERCRIME": GeographySamplingSpec(
                metro_city_probability=0.45,
                territory_weighting="POPULATION_WEIGHTED_ASSUMPTION",
            ),
            "WOMEN_SAFETY": GeographySamplingSpec(
                metro_city_probability=0.40,
                territory_weighting="POPULATION_WEIGHTED_ASSUMPTION",
            ),
            "PROPERTY_THEFT": GeographySamplingSpec(
                metro_city_probability=0.35,
                territory_weighting="POPULATION_WEIGHTED_ASSUMPTION",
            ),
            "GENERAL_GRIEVANCES": GeographySamplingSpec(
                metro_city_probability=0.30,
                territory_weighting="POPULATION_WEIGHTED_ASSUMPTION",
            ),
            "CHILD_PROTECTION": GeographySamplingSpec(
                metro_city_probability=0.35,
                territory_weighting="POPULATION_WEIGHTED_ASSUMPTION",
            ),
        },
        baseline_event_distributions={
            "CYBERCRIME": BaselineEventDistributionSpec(
                closure_median_hours=180.0,
                closure_log_sigma=0.80,
                milestone_median_hours=18.0,
            ),
            "WOMEN_SAFETY": BaselineEventDistributionSpec(
                closure_median_hours=360.0,
                closure_log_sigma=0.75,
                milestone_median_hours=16.0,
            ),
            "PROPERTY_THEFT": BaselineEventDistributionSpec(
                closure_median_hours=420.0,
                closure_log_sigma=0.85,
                milestone_median_hours=20.0,
            ),
            "GENERAL_GRIEVANCES": BaselineEventDistributionSpec(
                closure_median_hours=336.0,
                closure_log_sigma=0.75,
                milestone_median_hours=96.0,
            ),
            "CHILD_PROTECTION": BaselineEventDistributionSpec(
                closure_median_hours=480.0,
                closure_log_sigma=0.85,
                milestone_median_hours=14.0,
            ),
        },
        covariate_effects=CovariateEffectSpec(
            severity_log_shifts={"LOW": 0.25, "MEDIUM": 0.0, "HIGH": -0.25, "CRITICAL": -0.50},
            police_pendency_slope_per_pct=0.012,
            metro_tier_log_shift=-0.12,
            has_evidence_log_shift=-0.18,
            helpline_channel_log_shift=-0.10,
        ),
        observation_windows={
            "CYBERCRIME": ObservationWindowSpec(censor_min_hours=12.0, censor_max_hours=720.0),
            "WOMEN_SAFETY": ObservationWindowSpec(
                censor_min_hours=12.0, censor_max_hours=1440.0
            ),
            "PROPERTY_THEFT": ObservationWindowSpec(
                censor_min_hours=24.0, censor_max_hours=1440.0
            ),
            "GENERAL_GRIEVANCES": ObservationWindowSpec(
                censor_min_hours=24.0, censor_max_hours=2880.0
            ),
            "CHILD_PROTECTION": ObservationWindowSpec(
                censor_min_hours=12.0, censor_max_hours=1440.0
            ),
        },
        competing_risks=CompetingRiskRatesSpec(
            duplicate_closure_prob=0.06,
            citizen_withdrawal_prob=0.03,
            jurisdiction_transfer_prob=0.05,
        ),
        missing_data=MissingDataScenarioSpec(
            drop_optional_prior_prob=0.0,
            unmapped_city_alias_prob=0.0,
        ),
        stress_scenarios=[
            StressTestScenarioSpec(
                scenario_id="BASELINE_NON_INFORMATIVE",
                description=(
                    "LogNormal closure hazard independent of administrative censoring."
                ),
                hazard_family="LOGNORMAL",
                censor_window_multiplier=1.0,
                missing_data=MissingDataScenarioSpec(),
            ),
            StressTestScenarioSpec(
                scenario_id="HEAVY_TAIL_MIXTURE",
                description="Mixture LogNormal testing long-tail investigation delays.",
                hazard_family="MIXTURE_LOGNORMAL",
                censor_window_multiplier=1.0,
                missing_data=MissingDataScenarioSpec(),
            ),
            StressTestScenarioSpec(
                scenario_id="MISSING_PRIORS_STRESS",
                description="Tests abstention/fallback under missing city/state priors.",
                hazard_family="WEIBULL",
                censor_window_multiplier=1.0,
                missing_data=MissingDataScenarioSpec(
                    drop_optional_prior_prob=0.25,
                    unmapped_city_alias_prob=0.15,
                ),
            ),
            StressTestScenarioSpec(
                scenario_id="SURGE_CENSORING_SHIFT",
                description="Tightens observation windows (0.5x) to stress IPCW weighting.",
                hazard_family="PIECEWISE_EXPONENTIAL",
                censor_window_multiplier=0.5,
                missing_data=MissingDataScenarioSpec(),
            ),
        ],
    )
