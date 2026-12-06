import hashlib
import json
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
REQUIRED_CANONICAL_DOMAINS: frozenset[CanonicalDomainLiteral] = frozenset(
    {
        "CYBERCRIME",
        "WOMEN_SAFETY",
        "PROPERTY_THEFT",
        "CHILD_PROTECTION",
        "GENERAL_GRIEVANCES",
    }
)
REQUIRED_SPLITS: frozenset[Literal["TRAIN", "CAL", "VAL", "TEST"]] = frozenset(
    {"TRAIN", "CAL", "VAL", "TEST"}
)
REQUIRED_SEVERITIES: frozenset[Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]] = frozenset(
    {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
)


class SeverityDistributionAssumption(BaseModel):
    """Explicitly labeled synthetic severity proportions (not empirical truth)."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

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

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    closure_median_hours: float = Field(gt=0.0)
    closure_log_sigma: float = Field(gt=0.05, le=2.5)
    weibull_shape_k: float = Field(default=1.15, gt=0.1, le=5.0)
    mixture_tail_prob: float = Field(default=0.18, ge=0.0, le=0.5)
    mixture_tail_multiplier: float = Field(default=4.5, ge=1.0, le=20.0)
    mixture_tail_log_sigma: float = Field(default=1.10, gt=0.05, le=3.0)
    piecewise_breakpoints_hours: tuple[float, float] = (72.0, 720.0)
    piecewise_hazard_multipliers: tuple[float, float, float] = (1.35, 1.0, 0.45)
    milestone_median_hours: float = Field(gt=0.0)
    milestone_log_sigma: float = Field(default=0.70, gt=0.05, le=2.5)
    derived_from_statutory_sla: Literal[False] = False
    is_simulation_assumption: Literal[True] = True

    @model_validator(mode="after")
    def validate_family_params(self) -> "BaselineEventDistributionSpec":
        b1, b2 = self.piecewise_breakpoints_hours
        if not (0.0 < b1 < b2):
            raise ValueError(
                "piecewise_breakpoints_hours must be positive & increasing (0 < b1 < b2)."
            )
        if any(m <= 0.0 for m in self.piecewise_hazard_multipliers):
            raise ValueError("piecewise_hazard_multipliers must all be strictly positive.")
        return self


class ObservationWindowSpec(BaseModel):
    """Independent administrative follow-up cutoff C_i range (C_min, C_max)."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    censor_min_hours: float = Field(gt=0.0)
    censor_max_hours: float = Field(gt=0.0)

    @model_validator(mode="after")
    def validate_bounds(self) -> "ObservationWindowSpec":
        if self.censor_max_hours <= self.censor_min_hours:
            raise ValueError("censor_max_hours must strictly exceed censor_min_hours.")
        return self


class GeographySamplingSpec(BaseModel):
    """Controls METRO_CITY vs STATE_UT and synthetic territorial sampling assumption."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    metro_city_probability: float = Field(ge=0.0, le=1.0)
    territory_weighting: Literal["SYNTHETIC_WEIGHTED_ASSUMPTION", "UNIFORM_SENSITIVITY"]
    require_state_disambiguation: Literal[True] = True


class CovariateEffectSpec(BaseModel):
    """Finite log-time additive effects across structural covariates."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    severity_log_shifts: dict[Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"], float]
    police_pendency_slope_per_pct: float = Field(ge=-1.0, le=1.0)
    metro_tier_log_shift: float = Field(ge=-5.0, le=5.0)
    has_evidence_log_shift: float = Field(ge=-5.0, le=5.0)
    helpline_channel_log_shift: float = Field(ge=-5.0, le=5.0)

    @model_validator(mode="after")
    def validate_effects(self) -> "CovariateEffectSpec":
        if set(self.severity_log_shifts.keys()) != REQUIRED_SEVERITIES:
            raise ValueError(
                "severity_log_shifts must specify all 4 levels: LOW, MEDIUM, HIGH, CRITICAL."
            )
        for sev, val in self.severity_log_shifts.items():
            if not math.isfinite(val) or abs(val) > 5.0:
                raise ValueError(f"Severity shift for '{sev}' out of finite bounds [-5, 5].")
        return self


class MissingDataScenarioSpec(BaseModel):
    """Controlled missingness perturbation probabilities for robustness testing."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    drop_optional_prior_prob: float = Field(default=0.0, ge=0.0, le=0.5)
    unmapped_city_alias_prob: float = Field(default=0.0, ge=0.0, le=0.5)


class CompetingRiskRatesSpec(BaseModel):
    """Competing-risk cause-specific base probabilities over total synthetic intake.

    Total competing probability sum must stay strictly <= 0.75 so that at least 25% of latent
    trajectories follow the substantive investigation/closure pathway cleanly.
    """

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    duplicate_closure_prob: float = Field(ge=0.0, le=0.5)
    citizen_withdrawal_prob: float = Field(ge=0.0, le=0.5)
    jurisdiction_transfer_prob: float = Field(ge=0.0, le=0.5)
    administrative_disposal_prob: float = Field(default=0.0, ge=0.0, le=0.5)

    @model_validator(mode="after")
    def validate_combined_rate(self) -> "CompetingRiskRatesSpec":
        total = (
            self.duplicate_closure_prob
            + self.citizen_withdrawal_prob
            + self.jurisdiction_transfer_prob
            + self.administrative_disposal_prob
        )
        if total > 0.75:
            raise ValueError(
                f"Combined competing-risk probability ({total:.3f}) exceeds 0.75 cap."
            )
        return self


class StressTestScenarioSpec(BaseModel):
    """Named stress scenario overriding hazard family, censoring, or missingness cleanly."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    scenario_id: str = Field(min_length=3, max_length=64)
    description: str = Field(min_length=10, max_length=320)
    hazard_family: HazardFamilyLiteral
    censor_window_multiplier: float = Field(default=1.0, gt=0.1, le=10.0)
    missing_data: MissingDataScenarioSpec


class V2SimulatorConfig(BaseModel):
    """Complete typed V2 simulation specification (V2 generator contract)."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    config_version: str = Field(default="2.0.0-t03")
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
        if set(self.domain_proportions.keys()) != REQUIRED_CANONICAL_DOMAINS:
            raise ValueError("domain_proportions must contain all 5 canonical CIPHER domains.")
        for dom, weight in self.domain_proportions.items():
            if not math.isfinite(weight) or weight <= 0.0 or weight >= 1.0:
                raise ValueError(
                    f"Domain weight for '{dom}' must lie strictly in (0, 1) (got {weight})."
                )
        dom_sum = sum(self.domain_proportions.values())
        if not math.isclose(dom_sum, 1.0, abs_tol=1e-4):
            raise ValueError(f"domain_proportions must sum to 1.0 (got {dom_sum}).")

        if set(self.split_ratios.keys()) != REQUIRED_SPLITS:
            raise ValueError("split_ratios must contain all 4 splits: TRAIN, CAL, VAL, TEST.")
        for sp, ratio in self.split_ratios.items():
            if not math.isfinite(ratio) or ratio <= 0.0 or ratio >= 1.0:
                raise ValueError(
                    f"Split ratio for '{sp}' must lie strictly in (0, 1) (got {ratio})."
                )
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

        scenario_ids = [s.scenario_id for s in self.stress_scenarios]
        if len(set(scenario_ids)) != len(scenario_ids):
            raise ValueError("stress_scenarios must have unique scenario_id values.")
        return self

    def config_hash(self) -> str:
        """Return canonical SHA-256 digest invariant to dictionary key insertion order."""
        payload = self.model_dump(mode="json")
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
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
                territory_weighting="SYNTHETIC_WEIGHTED_ASSUMPTION",
            ),
            "WOMEN_SAFETY": GeographySamplingSpec(
                metro_city_probability=0.40,
                territory_weighting="SYNTHETIC_WEIGHTED_ASSUMPTION",
            ),
            "PROPERTY_THEFT": GeographySamplingSpec(
                metro_city_probability=0.35,
                territory_weighting="SYNTHETIC_WEIGHTED_ASSUMPTION",
            ),
            "GENERAL_GRIEVANCES": GeographySamplingSpec(
                metro_city_probability=0.30,
                territory_weighting="SYNTHETIC_WEIGHTED_ASSUMPTION",
            ),
            "CHILD_PROTECTION": GeographySamplingSpec(
                metro_city_probability=0.35,
                territory_weighting="SYNTHETIC_WEIGHTED_ASSUMPTION",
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
