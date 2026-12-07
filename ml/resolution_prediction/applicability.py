from __future__ import annotations

import hashlib
import json
import math
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

import numpy as np
from ml.resolution_prediction.leakage import LeakageViolationError
from ml.resolution_prediction.runtime_transforms import (
    SELECTED_CHECKPOINT_INPUT_FIELDS,
    SELECTED_INTAKE_INPUT_FIELDS,
    PredictionModeLiteral,
    RuntimeFeatureTransformer,
    TransformDiagnostics,
)
from ml.resolution_prediction.runtime_transforms import (
    sha256_file as _sha256_file,
)
from ml.resolution_prediction.taxonomy import TaxonomyMappingError, map_canonical_taxonomy
from pydantic import BaseModel, ConfigDict, Field

if TYPE_CHECKING:
    from ml.resolution_prediction.features import LifecycleFeatureTransformer

T11_VERSION = "2.1.0-t11"
T11_ALLOWED_AUDIT_SPLITS: tuple[str, ...] = ("VAL", "CAL")
T11_PRESERVED_UNTOUCHED_SPLITS: tuple[str, ...] = ("TEST",)

# Operational predictions remain strictly UNAVAILABLE through T11 (until T12-T14 sign-off).
DEFAULT_OPERATIONAL_PREDICTIONS_ENABLED = False

AvailabilityStatusLiteral = Literal["AVAILABLE", "LIMITED", "UNAVAILABLE"]
HorizonDecisionLiteral = Literal["SUPPORTED", "LIMITED_CAUTION", "UNSUPPORTED"]
PredictionSourceLiteral = Literal[
    "SURVIVAL_MODEL",
    "GRADIENT_BOOSTED",
    "HISTORICAL_MEDIAN",
    "SIMILAR_CASES",
    "DEMO_FIXTURE",
    "NONE",
]

SAFEGUARDING_DOMAINS: frozenset[str] = frozenset({"CHILD_PROTECTION", "WOMEN_SAFETY"})
SUPPORTED_DOMAINS: frozenset[str] = frozenset(
    {"CYBERCRIME", "PROPERTY_THEFT", "GENERAL_GRIEVANCES"}
)
SUPPORTED_HORIZONS_HOURS: tuple[int, ...] = (24, 72, 168, 720, 2160)
CORE_CALIBRATED_HORIZONS_HOURS: tuple[int, ...] = (24, 72, 168)
MAX_CALIBRATED_QUANTILE_HORIZON_HOURS = 720.0
MAX_VALIDATED_CHECKPOINT_LANDMARK_HOURS = 336.0
EARLY_STATIC_COND_LANDMARK_CEILING_HOURS = 252.0  # midpoint between 168h and 336h landmarks

TERMINAL_CASE_STATUSES: frozenset[str] = frozenset(
    {
        "RESOLVED",
        "CLOSED",
        "WITHDRAWN",
        "CITIZEN_WITHDRAWAL",
        "DUPLICATE_CLOSURE",
        "DUPLICATE_CLOSED",
        "JURISDICTION_TRANSFER",
        "TRANSFERRED",
        "TERMINAL",
    }
)

# Subgroups flagged during T10 CAL OOF screening (168h ECE > 0.05 or ESS < 50).
HIGH_ECE_CAUTION_CATEGORIES: dict[str, dict[str, Any]] = {
    "CYBER_HARASSMENT_SOCIAL": {
        "intake_168h_ece": 0.117985,
        "checkpoint_168h_ess": 42.53,
        "checkpoint_below_min_ess": True,
        "reason_code": "SUBGROUP_CYBER_HARASSMENT_LOW_SUPPORT",
    },
    "CYBER_SECURITY_ATTACKS": {
        "intake_168h_ece": 0.067072,
        "checkpoint_168h_ess": 41.40,
        "checkpoint_below_min_ess": True,
        "reason_code": "SUBGROUP_CYBER_SECURITY_LOW_SUPPORT",
    },
    "CYBER_IDENTITY_THEFT": {
        "intake_168h_ece": 0.088814,
        "checkpoint_168h_ess": 81.04,
        "checkpoint_below_min_ess": False,
        "reason_code": "SUBGROUP_CYBER_IDENTITY_ECE_CAUTION",
    },
    "CYBER_OTHER": {
        "intake_168h_ece": 0.084956,
        "checkpoint_168h_ess": 62.01,
        "checkpoint_below_min_ess": False,
        "reason_code": "SUBGROUP_CYBER_OTHER_ECE_CAUTION",
    },
}

SEVERITY_CAUTION_RULES: dict[str, str] = {
    "CRITICAL": "SUBGROUP_CRITICAL_SEVERITY_ECE_CAUTION",
}

PRIOR_BASIS_POLICY: dict[str, dict[str, str]] = {
    "EXACT_CITY": {"status": "SUPPORTED", "code": ""},
    "EXACT_STATE": {"status": "SUPPORTED", "code": ""},
    "TIER_AGGREGATE_FALLBACK": {
        "status": "LIMITED",
        "code": "PRIOR_TIER_AGGREGATE_FALLBACK_CAUTION",
    },
    "MISSING": {
        "status": "MISSING_FALLBACK",
        "code": "MISSING_POLICE_PRIOR_EMPIRICAL_FALLBACK",
    },
}

EMPIRICAL_VALIDATION_REQUIREMENTS: dict[str, Any] = {
    "version": T11_VERSION,
    "minimum_eval_support": {
        "min_n": 50,
        "min_ess": 50.0,
        "min_events": 10,
        "min_non_events": 10,
    },
    "discrimination_and_calibration_gates": {
        "max_target_primary_ece_168h": 0.05,
        "min_brier_skill_score": 0.0,
        "require_competing_risk_conservation_tol": 1e-10,
        "require_zero_survival_monotonicity_violations": True,
        "require_zero_cif_monotonicity_violations": True,
        "require_zero_quantile_ordering_violations": True,
    },
    "uncertainty_contract_gates": {
        "max_supported_quantile_horizon_hours": MAX_CALIBRATED_QUANTILE_HORIZON_HOURS,
        "unattained_cif_quantile_policy": "EXPLICIT_NULL_UNAVAILABLE",
        "formal_finite_sample_guarantee": False,
        "required_uncertainty_disclosure": (
            "Asymptotic IPCW-estimated coverage conditional on independent censoring within "
            "domain and <=720h support; finite-sample guarantees are NOT established."
        ),
    },
    "real_world_operational_prerequisites": [
        "PASS T14 frozen sealed TEST validation cleanly with zero protocol breaches.",
        "Complete shadow-mode evaluation on >=500 real operational cases per target domain "
        "(zero synthetic training data leakage).",
        "Confirm empirical subgroup ECE <= 0.05 (or re-fit lightweight domain recalibrator "
        "on clean operational calibration split) and independent safeguarding board sign-off "
        "before enabling CHILD_PROTECTION or WOMEN_SAFETY.",
    ],
}


class ApplicabilityArtifactError(ValueError):
    """Raised when frozen bundle hashes fail or audit attempts to touch sealed TEST."""


class ApplicabilityInput(BaseModel):
    """Sanitized causal runtime input passed to the T11 deterministic gate."""

    model_config = ConfigDict(extra="forbid")

    grievance_id: str | None = None
    mode: PredictionModeLiteral
    domain_id: str | None = None
    workspace_id: str | None = None
    category_id: str | None = None
    sub_cohort_tag: str | None = None
    severity_tier: str | None = None
    jurisdiction_tier: str | None = None
    resolved_state: str | None = None
    prior_resolution_basis: str | None = None
    intake_channel: str | None = None
    has_initial_evidence: bool | int | None = None
    police_pendency_prior_pct: float | None = None
    recovery_rate_prior_pct: float | None = None
    elapsed_at_observation_hours: float | None = None
    stage_count_at_observation: int | None = None
    evidence_supplemented_by_t0: bool | int | None = None
    clarifications_requested_by_t0: int | None = None
    case_status: str | None = None
    is_terminal: bool = False
    record_provenance: Literal["OPERATIONAL", "SYNTHETIC_DEMO", "RESEARCH_EVALUATION"] = (
        "OPERATIONAL"
    )


class HorizonEligibility(BaseModel):
    """Per-horizon deterministic availability and estimand ownership status."""

    model_config = ConfigDict(extra="forbid")

    horizon_hours: int
    status: HorizonDecisionLiteral
    reason_codes: list[str] = Field(default_factory=list)


class ModelOwnershipSpec(BaseModel):
    """Explicit separation preventing estimand conflation across model families."""

    model_config = ConfigDict(extra="forbid")

    prediction_source: PredictionSourceLiteral
    survival_curve_owner: str | None = None
    survival_calibrator_method: str | None = None
    competing_cif_owner: str | None = None
    interval_owner: str | None = None
    interval_calibrator_method: str | None = None
    interval_suppression_reasons: list[str] = Field(default_factory=list)
    allowed_quantile_pairs: list[str] = Field(default_factory=list)
    statutory_sla_breach_prediction: Literal["UNIMPLEMENTED"] = "UNIMPLEMENTED"
    use_empirical_fallback_only: bool = False


class T12RuntimeContractPreview(BaseModel):
    """Bridge aligning T11/T12 ML outputs to ResolutionPredictionContract fields."""

    model_config = ConfigDict(extra="forbid")

    grievance_id: str
    availability_status: AvailabilityStatusLiteral = "UNAVAILABLE"
    prediction_source: PredictionSourceLiteral = "NONE"
    supported_domain: bool = False
    estimated_remaining_duration_hours: float | None = None
    prediction_range_hours: list[float] | None = None
    model_version: str | None = None
    prediction_timestamp: str
    uncertainty_info: str | None = None
    sla_breach_probability: None = None
    unavailable_reason: str
    is_demo: bool = True


class ApplicabilityDecision(BaseModel):
    """Complete deterministic output of T11 applicability & honest abstention gate."""

    model_config = ConfigDict(extra="forbid")

    policy_version: str = T11_VERSION
    mode: PredictionModeLiteral
    # Operational circuit breaker: strictly UNAVAILABLE until T12-T14 release.
    operational_availability_status: Literal["UNAVAILABLE"] = "UNAVAILABLE"
    operational_reason_code: str = "OPERATIONAL_PREDICTIONS_DISABLED_PENDING_T12_T14"
    # Empirical applicability status under T11 rules (inspected by tests & T12 runtime).
    gate_decision_status: AvailabilityStatusLiteral
    # Effective external status respects operational_predictions_enabled flag.
    effective_availability_status: AvailabilityStatusLiteral
    supported_domain: bool
    safeguarding_blocked: bool = False
    reason_codes: list[str]
    primary_reason_code: str
    caution_flags: list[str] = Field(default_factory=list)
    horizons: dict[str, HorizonEligibility]
    supported_horizon_hours: list[int] = Field(default_factory=list)
    ownership: ModelOwnershipSpec
    runtime_contract_preview: T12RuntimeContractPreview


def _assert_not_test_path(path: Path) -> None:
    low = path.name.lower()
    if "_test_" in low or (low.startswith("test_") and path.suffix == ".parquet"):
        raise ApplicabilityArtifactError(f"Blocked forbidden TEST split access: {path}")


def _json_dumps_strict(obj: Any) -> str:
    return json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n"


def _add_unique(items: list[str], code: str) -> None:
    if code and code not in items:
        items.append(code)


def _abstain_decision(
    *,
    raw: ApplicabilityInput,
    reason_codes: list[str],
    safeguarding_blocked: bool,
    supported_domain: bool,
    model_version: str,
) -> ApplicabilityDecision:
    horizons = {
        str(h): HorizonEligibility(
            horizon_hours=h,
            status="UNSUPPORTED",
            reason_codes=list(reason_codes),
        )
        for h in SUPPORTED_HORIZONS_HOURS
    }
    primary = reason_codes[0] if reason_codes else "APPLICABILITY_GATE_BLOCKED"
    ownership = ModelOwnershipSpec(
        prediction_source="NONE",
        statutory_sla_breach_prediction="UNIMPLEMENTED",
    )
    ts = datetime.now(UTC).isoformat()
    preview = T12RuntimeContractPreview(
        grievance_id=raw.grievance_id or "UNASSIGNED",
        availability_status="UNAVAILABLE",
        prediction_source="NONE",
        supported_domain=supported_domain,
        estimated_remaining_duration_hours=None,
        prediction_range_hours=None,
        model_version=model_version,
        prediction_timestamp=ts,
        uncertainty_info=(
            "Prediction unavailable: "
            + ", ".join(reason_codes)
            + ". Statutory SLA milestone prediction remains UNIMPLEMENTED."
        ),
        sla_breach_probability=None,
        unavailable_reason="OPERATIONAL_PREDICTIONS_DISABLED_PENDING_T12_T14|" + primary,
        is_demo=True,
    )
    return ApplicabilityDecision(
        mode=raw.mode,
        gate_decision_status="UNAVAILABLE",
        effective_availability_status="UNAVAILABLE",
        supported_domain=supported_domain,
        safeguarding_blocked=safeguarding_blocked,
        reason_codes=reason_codes,
        primary_reason_code=primary,
        caution_flags=[],
        horizons=horizons,
        supported_horizon_hours=[],
        ownership=ownership,
        runtime_contract_preview=preview,
    )


def evaluate_applicability(
    payload: ApplicabilityInput | dict[str, Any],
    *,
    transformer: RuntimeFeatureTransformer | LifecycleFeatureTransformer,
    calibrator_bundle: dict[str, Any] | None = None,
    operational_predictions_enabled: bool = DEFAULT_OPERATIONAL_PREDICTIONS_ENABLED,
) -> ApplicabilityDecision:
    """Apply deterministic T11 domain, horizon, prior, subgroup, and ownership gates."""
    if isinstance(payload, ApplicabilityInput):
        raw = payload
        raw_dict = raw.model_dump()
    else:
        raw_dict = dict(payload)
        raw = ApplicabilityInput(**raw_dict)

    if transformer.mode != raw.mode:
        raise ApplicabilityArtifactError(
            f"Mode mismatch: payload '{raw.mode}' vs transformer '{transformer.mode}'"
        )

    cal_version = (
        str(calibrator_bundle.get("calibrator_version", T11_VERSION))
        if calibrator_bundle is not None
        else T11_VERSION
    )
    reason_codes: list[str] = []
    caution_flags: list[str] = []

    # 1. Terminal case gate (open remaining duration is undefined for closed cases)
    status_norm = str(raw.case_status or "").strip().upper()
    if raw.is_terminal or status_norm in TERMINAL_CASE_STATUSES:
        _add_unique(reason_codes, "TERMINAL_CASE_NO_REMAINING_DURATION")
        return _abstain_decision(
            raw=raw,
            reason_codes=reason_codes,
            safeguarding_blocked=False,
            supported_domain=False,
            model_version=cal_version,
        )

    # 2. Numeric integrity & causal checkpoint precondition checks before T05 transform
    pct_checks = (
        ("police_pendency_prior_pct", raw.police_pendency_prior_pct),
        ("recovery_rate_prior_pct", raw.recovery_rate_prior_pct),
    )
    for fname, fval in pct_checks:
        if fval is not None and (not math.isfinite(float(fval)) or fval < 0.0 or fval > 100.0):
            _add_unique(reason_codes, f"INVALID_NUMERIC_RANGE:{fname}")

    if raw.mode == "checkpoint":
        elap = raw.elapsed_at_observation_hours
        stg = raw.stage_count_at_observation
        clar = raw.clarifications_requested_by_t0
        if elap is None or not math.isfinite(float(elap)) or float(elap) <= 0.0:
            _add_unique(reason_codes, "INVALID_CHECKPOINT_ELAPSED_HOURS")
        if stg is None or int(stg) < 1:
            _add_unique(reason_codes, "INVALID_CHECKPOINT_STAGE_COUNT")
        if clar is not None and int(clar) < 0:
            _add_unique(reason_codes, "INVALID_CHECKPOINT_CLARIFICATIONS_COUNT")
        if reason_codes:
            return _abstain_decision(
                raw=raw,
                reason_codes=reason_codes,
                safeguarding_blocked=False,
                supported_domain=False,
                model_version=cal_version,
            )

    if reason_codes:
        return _abstain_decision(
            raw=raw,
            reason_codes=reason_codes,
            safeguarding_blocked=False,
            supported_domain=False,
            model_version=cal_version,
        )

    # 3. Canonical taxonomy validation & T05 feature transform verification
    dom_str = str(raw.domain_id or "").strip().upper()
    cat_str = str(raw.category_id or "").strip().upper()
    ws_str = str(raw.workspace_id or "").strip().upper() if raw.workspace_id else None

    try:
        tax = map_canonical_taxonomy(
            raw_domain_id=dom_str,
            category_id=cat_str,
            raw_workspace_id=ws_str,
            sub_cohort_tag=raw.sub_cohort_tag,
        )
    except TaxonomyMappingError:
        is_sg_hint = dom_str in SAFEGUARDING_DOMAINS or cat_str.startswith("RESTRICTED_")
        if is_sg_hint:
            _add_unique(reason_codes, f"SAFEGUARDING_DOMAIN_EXCLUDED:{dom_str or cat_str}")
        else:
            _add_unique(reason_codes, "INVALID_OR_UNKNOWN_TAXONOMY")
        return _abstain_decision(
            raw=raw,
            reason_codes=reason_codes,
            safeguarding_blocked=is_sg_hint,
            supported_domain=False,
            model_version=cal_version,
        )

    if tax.is_restricted or tax.domain_id in SAFEGUARDING_DOMAINS:
        _add_unique(reason_codes, f"SAFEGUARDING_DOMAIN_EXCLUDED:{tax.domain_id}")
        return _abstain_decision(
            raw=raw,
            reason_codes=reason_codes,
            safeguarding_blocked=True,
            supported_domain=False,
            model_version=cal_version,
        )

    try:
        allowed_fields = (
            SELECTED_INTAKE_INPUT_FIELDS
            if raw.mode == "intake"
            else SELECTED_CHECKPOINT_INPUT_FIELDS
        )
        if raw.mode == "intake" and (
            raw.elapsed_at_observation_hours is not None
            or raw.stage_count_at_observation is not None
            or raw.evidence_supplemented_by_t0 is not None
            or raw.clarifications_requested_by_t0 is not None
        ):
            raise LeakageViolationError(
                "Checkpoint-only observation fields provided to intake mode."
            )
        tf_record = {k: getattr(raw, k) for k in allowed_fields}
        _, diags = transformer.transform_batch([tf_record], strict_input_only=True)
        diag: TransformDiagnostics = diags[0]
    except (ValueError, LeakageViolationError) as exc:
        _add_unique(reason_codes, f"FEATURE_CONTRACT_REJECTED:{type(exc).__name__}")
        return _abstain_decision(
            raw=raw,
            reason_codes=reason_codes,
            safeguarding_blocked=False,
            supported_domain=tax.domain_id in SUPPORTED_DOMAINS,
            model_version=cal_version,
        )

    if not diag.is_supported_for_prediction:
        for r in diag.unsupported_reasons:
            _add_unique(reason_codes, r)
        return _abstain_decision(
            raw=raw,
            reason_codes=reason_codes or ["T05_UNSUPPORTED_INPUT"],
            safeguarding_blocked=False,
            supported_domain=tax.domain_id in SUPPORTED_DOMAINS,
            model_version=cal_version,
        )

    if "intake_channel" in diag.unknown_categorical_fields:
        _add_unique(reason_codes, "UNKNOWN_INTAKE_CHANNEL_UNSUPPORTED")
        return _abstain_decision(
            raw=raw,
            reason_codes=reason_codes,
            safeguarding_blocked=False,
            supported_domain=True,
            model_version=cal_version,
        )

    # 4. Checkpoint landmark range verification (>336h was never generated or validated)
    interval_suppressions: list[str] = []
    use_empirical_fallback = False
    is_limited = False
    surv_owner: str
    surv_cal_method = "identity"
    interval_owner: str | None
    interval_cal_method: str | None

    if raw.mode == "intake":
        surv_owner = "t08_intake_lognormal_aft"
        interval_owner = "t08_intake_lognormal_aft"
        interval_cal_method = "ipcw_cqr_log_scale(p10_p90)_&_identity(p25_p75)"
        if calibrator_bundle is not None:
            surv_cal_method = str(
                calibrator_bundle.get("survival_calibrators", {})
                .get("intake__lognormal", {})
                .get("method", "identity")
            )
    else:
        elap_h = float(raw.elapsed_at_observation_hours or 0.0)
        if elap_h > MAX_VALIDATED_CHECKPOINT_LANDMARK_HOURS:
            _add_unique(reason_codes, "LANDMARK_OUTSIDE_VALIDATED_RANGE_GT_336H")
            return _abstain_decision(
                raw=raw,
                reason_codes=reason_codes,
                safeguarding_blocked=False,
                supported_domain=True,
                model_version=cal_version,
            )
        # Ownership resolution between static conditional survival and dedicated intervals:
        # <=252h (6h..168h landmarks): static_conditional_loglogistic leads OOF IBS (0.147655).
        # (252h, 336h]: static conditional ECE spikes to 0.1937 on CAL -> switch survival to
        # dedicated loglogistic (ECE 0.1189) with caution and suppress parametric bands.
        if elap_h <= EARLY_STATIC_COND_LANDMARK_CEILING_HOURS:
            surv_owner = "t08_static_conditional_loglogistic"
            if calibrator_bundle is not None:
                surv_cal_method = str(
                    calibrator_bundle.get("survival_calibrators", {})
                    .get("checkpoint__static_conditional_loglogistic", {})
                    .get("method", "identity")
                )
        else:
            surv_owner = "t08_checkpoint_dedicated_loglogistic"
            if calibrator_bundle is not None:
                surv_cal_method = str(
                    calibrator_bundle.get("survival_calibrators", {})
                    .get("checkpoint__loglogistic", {})
                    .get("method", "identity")
                )
            is_limited = True
            _add_unique(caution_flags, "LATE_LANDMARK_336H_CAUTION")
            _add_unique(reason_codes, "LATE_LANDMARK_336H_CAUTION")
            _add_unique(interval_suppressions, "LATE_LANDMARK_336H_INTERVAL_CAUTION")
        interval_owner = "t08_checkpoint_dedicated_loglogistic"
        interval_cal_method = "ipcw_cqr_log_scale(p25_p75,p10_p90)"

    # 5. Statutory macro prior & missingness gate
    pb_norm = str(raw.prior_resolution_basis or "MISSING").strip().upper()
    pb_meta = PRIOR_BASIS_POLICY.get(
        pb_norm,
        {"status": "MISSING_FALLBACK", "code": "UNKNOWN_PRIOR_BASIS_EMPIRICAL_FALLBACK"},
    )
    if pb_meta["status"] == "MISSING_FALLBACK" or raw.police_pendency_prior_pct is None:
        # Zero non-safeguarding empirical support without police pendency priors (-0.1174
        # AUROC drop in T09). Route away from covariate AFT/Cox to T06 empirical prior.
        use_empirical_fallback = True
        is_limited = True
        _add_unique(reason_codes, "MISSING_POLICE_PRIOR_EMPIRICAL_FALLBACK")
        _add_unique(caution_flags, "MISSING_POLICE_PRIOR_EMPIRICAL_FALLBACK")
        _add_unique(interval_suppressions, "COVARIATE_INTERVALS_SUPPRESSED_MISSING_PRIOR")
        surv_owner = "t06_aalen_johansen_stratum_prior"
        surv_cal_method = "empirical_nonparametric"
        interval_owner = None
        interval_cal_method = None
    elif pb_meta["status"] == "LIMITED":
        is_limited = True
        _add_unique(caution_flags, pb_meta["code"])
        _add_unique(reason_codes, pb_meta["code"])
        if raw.mode == "checkpoint":
            # Checkpoint TIER_AGGREGATE_FALLBACK had CAL 168h ECE = 0.1245 -> suppress band.
            _add_unique(interval_suppressions, "CHECKPOINT_TIER_FALLBACK_HIGH_ECE")

    if (
        tax.domain_id in {"CYBERCRIME", "PROPERTY_THEFT"}
        and raw.recovery_rate_prior_pct is None
        and not use_empirical_fallback
    ):
        is_limited = True
        _add_unique(caution_flags, "MISSING_DOMAIN_RECOVERY_PRIOR_CAUTION")
        _add_unique(reason_codes, "MISSING_DOMAIN_RECOVERY_PRIOR_CAUTION")

    # 6. Subgroup calibration screening carry-forward from T10 (ECE > 0.05 or ESS < 50)
    if tax.category_id in HIGH_ECE_CAUTION_CATEGORIES:
        cat_meta = HIGH_ECE_CAUTION_CATEGORIES[tax.category_id]
        is_limited = True
        _add_unique(caution_flags, str(cat_meta["reason_code"]))
        _add_unique(reason_codes, str(cat_meta["reason_code"]))
        if raw.mode == "checkpoint" and cat_meta["checkpoint_below_min_ess"]:
            _add_unique(interval_suppressions, "SUBGROUP_CHECKPOINT_ESS_LT_50_SUPPRESSED")
            interval_owner = None
            interval_cal_method = None

    sev_norm = str(raw.severity_tier or "UNKNOWN").strip().upper()
    if sev_norm in SEVERITY_CAUTION_RULES:
        is_limited = True
        _add_unique(caution_flags, SEVERITY_CAUTION_RULES[sev_norm])
        _add_unique(reason_codes, SEVERITY_CAUTION_RULES[sev_norm])
    elif (
        sev_norm in {"UNKNOWN", "__UNKNOWN__"}
        or "severity_tier" in diag.unknown_categorical_fields
    ):
        is_limited = True
        _add_unique(caution_flags, "UNKNOWN_SEVERITY_CAUTION")
        _add_unique(reason_codes, "UNKNOWN_SEVERITY_CAUTION")

    if (
        str(raw.jurisdiction_tier or "").strip().upper() == "METRO_CITY"
        and raw.mode == "checkpoint"
    ):
        _add_unique(caution_flags, "CHECKPOINT_METRO_CITY_ECE_MONITOR")

    # 7. Horizon-by-horizon support policy (never extrapolate 2160h or CYBERCRIME 720h)
    horizons: dict[str, HorizonEligibility] = {}
    supported_horizon_list: list[int] = []
    for h in SUPPORTED_HORIZONS_HOURS:
        h_reasons: list[str] = []
        if h == 2160:
            h_status: HorizonDecisionLiteral = "UNSUPPORTED"
            h_reasons.append("UNSUPPORTED_HORIZON_2160H_INSUFFICIENT_FOLLOWUP")
        elif h == 720 and tax.domain_id == "CYBERCRIME":
            h_status = "UNSUPPORTED"
            h_reasons.append("UNSUPPORTED_HORIZON_720H_CYBERCRIME_FOLLOWUP_CEILING")
            is_limited = True
            _add_unique(reason_codes, "PARTIAL_HORIZON_CYBERCRIME_CAPPED_AT_168H")
        else:
            if h == 720 and use_empirical_fallback:
                h_status = "UNSUPPORTED"
                h_reasons.append("EMPIRICAL_AJ_STRATUM_720H_CENSORING_LIMIT")
            else:
                h_status = "LIMITED_CAUTION" if is_limited else "SUPPORTED"
                h_reasons.extend(caution_flags)
                supported_horizon_list.append(h)
        horizons[str(h)] = HorizonEligibility(
            horizon_hours=h,
            status=h_status,
            reason_codes=h_reasons,
        )

    gate_status: AvailabilityStatusLiteral = "LIMITED" if is_limited else "AVAILABLE"
    if not reason_codes:
        _add_unique(reason_codes, "ELIGIBLE_SUPPORTED_COHORT")

    effective_status: AvailabilityStatusLiteral = (
        gate_status if operational_predictions_enabled else "UNAVAILABLE"
    )
    allowed_pairs = [] if interval_owner is None else ["p25-p75", "p10-p90"]
    pred_source: PredictionSourceLiteral = (
        "HISTORICAL_MEDIAN" if use_empirical_fallback else "SURVIVAL_MODEL"
    )
    comp_owner = None if use_empirical_fallback else f"t08_{raw.mode}_competing_cox"
    ownership = ModelOwnershipSpec(
        prediction_source=pred_source,
        survival_curve_owner=surv_owner,
        survival_calibrator_method=surv_cal_method,
        competing_cif_owner=comp_owner,
        interval_owner=interval_owner,
        interval_calibrator_method=interval_cal_method,
        interval_suppression_reasons=interval_suppressions,
        allowed_quantile_pairs=allowed_pairs,
        statutory_sla_breach_prediction="UNIMPLEMENTED",
        use_empirical_fallback_only=use_empirical_fallback,
    )

    ts = datetime.now(UTC).isoformat()
    primary_code = reason_codes[0]
    unavail_reason = (
        f"OPERATIONAL_PREDICTIONS_DISABLED_PENDING_T12_T14|GATE_{gate_status}:{primary_code}"
        if not operational_predictions_enabled
        else f"GATE_{gate_status}:{primary_code}"
    )
    preview_source: PredictionSourceLiteral = (
        pred_source if operational_predictions_enabled else "NONE"
    )
    preview = T12RuntimeContractPreview(
        grievance_id=raw.grievance_id or "UNASSIGNED",
        availability_status=effective_status,
        prediction_source=preview_source,
        supported_domain=True,
        estimated_remaining_duration_hours=None,
        prediction_range_hours=None,
        model_version=cal_version,
        prediction_timestamp=ts,
        uncertainty_info=(
            "Asymptotic IPCW-estimated coverage <=720h only; formal finite-sample "
            "guarantees NOT established. Cause-specific survival != cumulative incidence; "
            "quantiles >720h or unattained CIF return null. Statutory SLA breach remains "
            "UNIMPLEMENTED."
        ),
        sla_breach_probability=None,
        unavailable_reason=unavail_reason,
        is_demo=True,
    )
    return ApplicabilityDecision(
        mode=raw.mode,
        gate_decision_status=gate_status,
        effective_availability_status=effective_status,
        supported_domain=True,
        safeguarding_blocked=False,
        reason_codes=reason_codes,
        primary_reason_code=primary_code,
        caution_flags=caution_flags,
        horizons=horizons,
        supported_horizon_hours=supported_horizon_list,
        ownership=ownership,
        runtime_contract_preview=preview,
    )


def _audit_split_applicability(
    *,
    features_dir: Path,
    split_name: Literal["CAL", "VAL"],
    mode: PredictionModeLiteral,
    transformer: LifecycleFeatureTransformer,
    manifest: dict[str, Any],
    calibrator_bundle: dict[str, Any],
) -> dict[str, Any]:
    """Run deterministic T11 applicability gate audit over CAL or VAL (never TEST)."""
    import pyarrow.parquet as pq

    sp_low = split_name.lower()
    feat_path = features_dir / f"{mode}_{sp_low}_features.parquet"
    targ_path = features_dir / f"{mode}_{sp_low}_targets.parquet"
    _assert_not_test_path(feat_path)
    _assert_not_test_path(targ_path)

    artifacts_meta = manifest.get("artifacts", {})
    for p in (feat_path, targ_path):
        if not p.exists():
            raise ApplicabilityArtifactError(f"Missing artifact for T11 audit: {p}")
        exp = artifacts_meta.get(p.name, {}).get("sha256")
        if not exp or _sha256_file(p) != exp:
            raise ApplicabilityArtifactError(f"SHA-256 verification failed for {p.name}")

    feat_t = pq.read_table(feat_path)
    targ_t = pq.read_table(targ_path)
    splits = {str(s) for s in targ_t["split"].to_pylist()}
    if splits != {split_name}:
        raise ApplicabilityArtifactError(f"Expected {split_name} split rows, found {splits}")

    x = np.column_stack(
        [
            np.asarray(feat_t[col].to_pylist(), dtype=np.float64)
            for col in transformer.feature_names
        ]
    )

    def _decode_ohe(prefix: str, fallback: str) -> list[str]:
        cols = [c for c in transformer.feature_names if c.startswith(prefix)]
        idxs = [transformer.feature_names.index(c) for c in cols]
        labels = [c[len(prefix) :] for c in cols]
        if not idxs:
            return [fallback] * len(x)
        sub = x[:, idxs]
        am = np.argmax(sub, axis=1)
        row_sum = np.sum(sub, axis=1)
        return [labels[int(j)] if row_sum[r] > 0.5 else fallback for r, j in enumerate(am)]

    domains = [str(v) for v in targ_t["domain_id"].to_pylist()]
    cats = _decode_ohe("category_id__", "__UNKNOWN__")
    wss = _decode_ohe("workspace_id__", "__UNKNOWN__")
    subs = _decode_ohe("sub_cohort_tag__", "__MISSING__")
    sevs = _decode_ohe("severity_tier__", "__UNKNOWN__")
    tiers = _decode_ohe("jurisdiction_tier__", "__UNKNOWN__")
    states = _decode_ohe("resolved_state__", "__MISSING__")
    pbases = _decode_ohe("prior_resolution_basis__", "MISSING")
    channels = _decode_ohe("intake_channel__", "PORTAL")

    has_ev_idx = transformer.feature_names.index("has_initial_evidence")
    pol_miss_idx = transformer.feature_names.index("police_pendency_prior_is_missing")
    rec_miss_idx = transformer.feature_names.index("recovery_rate_prior_is_missing")

    # Recover positive elapsed hours from T05 log1p z-score stats when in checkpoint mode
    if mode == "checkpoint":
        lms = np.asarray(targ_t["scheduled_landmark_hours"].to_pylist(), dtype=np.float64)
        elap_idx = transformer.feature_names.index("elapsed_log1p_z")
        elap_stats = transformer.metadata.numeric_stats["elapsed_log1p"]
        std_v = float(elap_stats["std"]) if float(elap_stats["std"]) > 0 else 1.0
        mean_v = float(elap_stats["mean"])
        elap_hours = np.expm1(x[:, elap_idx] * std_v + mean_v)
    else:
        lms = np.zeros(len(x), dtype=np.float64)
        elap_hours = None

    counts_gate: dict[str, int] = {"AVAILABLE": 0, "LIMITED": 0, "UNAVAILABLE": 0}
    counts_eff: dict[str, int] = {"AVAILABLE": 0, "LIMITED": 0, "UNAVAILABLE": 0}
    by_domain: dict[str, dict[str, int]] = {}
    reason_hist: dict[str, int] = {}
    ownership_hist: dict[str, int] = {}
    horizon_counts: dict[str, dict[str, int]] = {
        str(h): {"SUPPORTED": 0, "LIMITED_CAUTION": 0, "UNSUPPORTED": 0}
        for h in SUPPORTED_HORIZONS_HOURS
    }
    sup_flag_t05 = targ_t["is_supported_for_prediction"].to_pylist()
    safeguarding_mismatches = 0

    for i in range(len(x)):
        st_val = None if states[i] in {"__MISSING__", "__OTHER_STATE__"} else states[i]
        sub_val = None if subs[i] == "__MISSING__" else subs[i]
        pol_val = None if x[i, pol_miss_idx] > 0.5 or pbases[i] == "MISSING" else 40.0
        rec_val = None if x[i, rec_miss_idx] > 0.5 else 30.0
        payload = ApplicabilityInput(
            grievance_id=f"{split_name}-{mode}-{i}",
            mode=mode,
            domain_id=domains[i],
            workspace_id=wss[i],
            category_id=cats[i],
            sub_cohort_tag=sub_val,
            severity_tier=sevs[i],
            jurisdiction_tier=tiers[i],
            resolved_state=st_val,
            prior_resolution_basis=pbases[i],
            intake_channel=channels[i],
            has_initial_evidence=bool(x[i, has_ev_idx] > 0.5),
            police_pendency_prior_pct=pol_val,
            recovery_rate_prior_pct=rec_val,
            elapsed_at_observation_hours=(
                float(lms[i]) if lms[i] > 0 else float(elap_hours[i])
            )
            if elap_hours is not None
            else None,
            stage_count_at_observation=2 if mode == "checkpoint" else None,
            evidence_supplemented_by_t0=False if mode == "checkpoint" else None,
            clarifications_requested_by_t0=0 if mode == "checkpoint" else None,
        )
        dec = evaluate_applicability(
            payload,
            transformer=transformer,
            calibrator_bundle=calibrator_bundle,
            operational_predictions_enabled=False,
        )
        counts_gate[dec.gate_decision_status] += 1
        counts_eff[dec.effective_availability_status] += 1
        if not bool(sup_flag_t05[i]) and dec.gate_decision_status != "UNAVAILABLE":
            safeguarding_mismatches += 1
        dom_b = by_domain.setdefault(
            domains[i], {"AVAILABLE": 0, "LIMITED": 0, "UNAVAILABLE": 0}
        )
        dom_b[dec.gate_decision_status] += 1
        for rc in dec.reason_codes:
            reason_hist[rc] = reason_hist.get(rc, 0) + 1
        own_key = dec.ownership.survival_curve_owner or "NONE"
        ownership_hist[own_key] = ownership_hist.get(own_key, 0) + 1
        for hk, he in dec.horizons.items():
            horizon_counts[hk][he.status] += 1

    return {
        "split": split_name,
        "mode": mode,
        "total_rows": int(len(x)),
        "gate_decision_counts": counts_gate,
        "effective_operational_counts": counts_eff,
        "safeguarding_mismatches": safeguarding_mismatches,
        "by_domain_gate_counts": by_domain,
        "survival_ownership_counts": ownership_hist,
        "horizon_decision_counts": horizon_counts,
        "top_reason_codes": dict(sorted(reason_hist.items(), key=lambda kv: (-kv[1], kv[0]))),
    }


def run_t11_applicability_audit(
    *,
    features_dir: Path,
    baselines_dir: Path,
    t08_dir: Path,
    calibration_dir: Path,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    """Verify frozen artifacts, export T11 policy spec, and audit gates on VAL & CAL."""
    from ml.resolution_prediction.baselines import verify_and_load_feature_artifacts
    from ml.resolution_prediction.calibration import verify_and_load_calibrator_bundle

    feat_man, in_tf, cp_tf = verify_and_load_feature_artifacts(features_dir)
    cal_bundle = verify_and_load_calibrator_bundle(
        calibration_dir,
        features_dir=features_dir,
        baselines_dir=baselines_dir,
        t08_dir=t08_dir,
    )

    out_dir = output_dir or (features_dir.parent / "t11_applicability")
    out_dir.mkdir(parents=True, exist_ok=True)

    tf_by_mode = {"intake": in_tf, "checkpoint": cp_tf}
    audit_results: dict[str, Any] = {}
    for sp in ("VAL", "CAL"):
        sp_map: dict[str, Any] = {}
        for m in ("intake", "checkpoint"):
            sp_map[m] = _audit_split_applicability(
                features_dir=features_dir,
                split_name=sp,
                mode=m,
                transformer=tf_by_mode[m],
                manifest=feat_man,
                calibrator_bundle=cal_bundle,
            )
        audit_results[sp] = sp_map

    spec_doc: dict[str, Any] = {
        "policy_version": T11_VERSION,
        "operational_predictions_enabled": DEFAULT_OPERATIONAL_PREDICTIONS_ENABLED,
        "operational_status": "UNAVAILABLE",
        "splits_audited": list(T11_ALLOWED_AUDIT_SPLITS),
        "preserved_untouched_splits": list(T11_PRESERVED_UNTOUCHED_SPLITS),
        "test_remained_sealed": True,
        "source_config_hash": feat_man["config_hash"],
        "transformer_hashes": cal_bundle["transformer_hashes"],
        "base_model_bundle_hashes": cal_bundle["base_model_bundle_hashes"],
        "calibrator_sha256": cal_bundle["calibrator_sha256"],
        "calibrator_file_sha256": _sha256_file(calibration_dir / "calibrator_v2_1_t10.json"),
        "safeguarding_excluded_domains": sorted(SAFEGUARDING_DOMAINS),
        "supported_domains": sorted(SUPPORTED_DOMAINS),
        "supported_horizons_hours": list(SUPPORTED_HORIZONS_HOURS),
        "core_calibrated_horizons_hours": list(CORE_CALIBRATED_HORIZONS_HOURS),
        "max_calibrated_quantile_horizon_hours": MAX_CALIBRATED_QUANTILE_HORIZON_HOURS,
        "checkpoint_ownership_policy": {
            "early_landmarks_le_252h_survival_owner": "t08_static_conditional_loglogistic",
            "late_landmark_252h_to_336h_survival_owner": (
                "t08_checkpoint_dedicated_loglogistic"
            ),
            "beyond_336h_landmark_policy": (
                "UNAVAILABLE (LANDMARK_OUTSIDE_VALIDATED_RANGE_GT_336H)"
            ),
            "calibrated_interval_owner": "t08_checkpoint_dedicated_loglogistic",
            "competing_cif_owner": "t08_checkpoint_competing_cox",
        },
        "missing_prior_fallback_policy": (
            "Missing police pendency prior or prior_resolution_basis=MISSING routes to "
            "LIMITED (HISTORICAL_MEDIAN: t06_aalen_johansen_stratum_prior), suppressing "
            "covariate AFT/Cox point & interval extrapolation; recovery_rate_prior_pct=None "
            "is permitted cleanly on GENERAL_GRIEVANCES."
        ),
        "subgroup_caution_categories": HIGH_ECE_CAUTION_CATEGORIES,
        "severity_cautions": SEVERITY_CAUTION_RULES,
        "empirical_validation_requirements": EMPIRICAL_VALIDATION_REQUIREMENTS,
    }
    raw_sp = json.dumps(spec_doc, sort_keys=True, separators=(",", ":"), allow_nan=False)
    spec_doc["policy_sha256"] = hashlib.sha256(raw_sp.encode("utf-8")).hexdigest()

    spec_path = out_dir / "applicability_policy_v2_1_t11.json"
    spec_path.write_text(_json_dumps_strict(spec_doc), encoding="utf-8")

    audit_report: dict[str, Any] = {
        "policy_version": T11_VERSION,
        "policy_sha256": spec_doc["policy_sha256"],
        "operational_predictions_enabled": DEFAULT_OPERATIONAL_PREDICTIONS_ENABLED,
        "operational_status": "UNAVAILABLE",
        "splits_audited": list(T11_ALLOWED_AUDIT_SPLITS),
        "preserved_untouched_splits": list(T11_PRESERVED_UNTOUCHED_SPLITS),
        "test_remained_sealed": True,
        "audit_by_split": audit_results,
    }
    rep_path = out_dir / "t11_gate_audit_report.json"
    rep_path.write_text(_json_dumps_strict(audit_report), encoding="utf-8")

    art_records = [
        {
            "name": p.name,
            "sha256": _sha256_file(p),
            "size_bytes": p.stat().st_size,
            "format": "portable_policy_json" if "policy" in p.name else "portable_audit_json",
        }
        for p in (spec_path, rep_path)
    ]
    man_doc: dict[str, Any] = {
        "policy_version": T11_VERSION,
        "policy_sha256": spec_doc["policy_sha256"],
        "splits_audited": list(T11_ALLOWED_AUDIT_SPLITS),
        "preserved_untouched_splits": list(T11_PRESERVED_UNTOUCHED_SPLITS),
        "test_remained_sealed": True,
        "operational_status": "UNAVAILABLE",
        "calibrator_sha256": cal_bundle["calibrator_sha256"],
        "transformer_hashes": cal_bundle["transformer_hashes"],
        "artifacts": art_records,
        "total_artifact_bytes": sum(a["size_bytes"] for a in art_records),
    }
    man_raw = json.dumps(man_doc, sort_keys=True, separators=(",", ":"), allow_nan=False)
    man_doc["manifest_sha256"] = hashlib.sha256(man_raw.encode("utf-8")).hexdigest()
    (out_dir / "t11_applicability_manifest.json").write_text(
        _json_dumps_strict(man_doc), encoding="utf-8"
    )
    return audit_report


def verify_and_load_applicability_policy(
    applicability_dir: Path,
    *,
    features_dir: Path,
    calibration_dir: Path,
) -> dict[str, Any]:
    """Verify SHA-256 integrity and compatibility of T11 applicability policy bundle."""
    from ml.resolution_prediction.baselines import verify_and_load_feature_artifacts

    man_path = applicability_dir / "t11_applicability_manifest.json"
    if not man_path.exists():
        raise ApplicabilityArtifactError(f"Missing T11 manifest: {man_path}")
    man = json.loads(man_path.read_text(encoding="utf-8"))
    for rec in man.get("artifacts", []):
        ap = applicability_dir / str(rec["name"])
        if not ap.exists() or _sha256_file(ap) != rec["sha256"]:
            raise ApplicabilityArtifactError(f"T11 artifact checksum mismatch: {rec['name']}")

    pol = json.loads(
        (applicability_dir / "applicability_policy_v2_1_t11.json").read_text(encoding="utf-8")
    )
    _, in_tf, cp_tf = verify_and_load_feature_artifacts(features_dir)
    if (
        pol["transformer_hashes"]["intake_sha256"] != in_tf.metadata.metadata_sha256
        or pol["transformer_hashes"]["checkpoint_sha256"] != cp_tf.metadata.metadata_sha256
    ):
        raise ApplicabilityArtifactError("Incompatible T05 feature transformer hash")

    cal_file_sha = _sha256_file(calibration_dir / "calibrator_v2_1_t10.json")
    cal_doc = json.loads(
        (calibration_dir / "calibrator_v2_1_t10.json").read_text(encoding="utf-8")
    )
    if (
        pol["calibrator_sha256"] != cal_doc["calibrator_sha256"]
        or pol.get("calibrator_file_sha256") != cal_file_sha
    ):
        raise ApplicabilityArtifactError("Incompatible or tampered T10 calibrator artifact")
    return pol
