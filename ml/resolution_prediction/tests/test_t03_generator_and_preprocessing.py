from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest
from ml.resolution_prediction.data_registry import (
    DatasetEligibilityError,
    assert_dataset_eligible,
)
from ml.resolution_prediction.generator import generate_v2_cohort, sample_event_time_hours
from ml.resolution_prediction.leakage import (
    FORBIDDEN_TRAINING_FEATURE_NAMES,
    LeakageViolationError,
    assert_clean_feature_columns,
)
from ml.resolution_prediction.preprocessing import (
    CHECKPOINT_FEATURE_COLUMNS,
    INTAKE_FEATURE_COLUMNS,
    build_censor_aware_targets,
    export_v2_artifacts,
    fit_train_only_censoring_km,
    verify_artifact_manifest,
    verify_bundle_leakage_and_eligibility,
)
from ml.resolution_prediction.schemas import (
    CensoringRecord,
)
from ml.resolution_prediction.simulator_config import (
    BaselineEventDistributionSpec,
    CompetingRiskRatesSpec,
    CovariateEffectSpec,
    V2SimulatorConfig,
    build_default_v2_simulator_config,
)
from ml.resolution_prediction.sla_targets import evaluate_sla_status
from ml.resolution_prediction.taxonomy import map_canonical_taxonomy
from pydantic import ValidationError


@pytest.mark.parametrize("bad_val", [math.nan, math.inf, -math.inf, -1.0])
def test_rejects_nan_infinity_and_negative_durations(bad_val: float) -> None:
    with pytest.raises((ValidationError, ValueError)):
        CensoringRecord(
            censor_time_hours=bad_val,
            observed_duration_hours=10.0,
            event_observed=False,
            censoring_mechanism="NON_INFORMATIVE_ADMINISTRATIVE_CUTOFF",
        )
    with pytest.raises(ValueError):
        evaluate_sla_status(
            target_id="M_TEST",
            sla_hours=24.0,
            observation_elapsed_hours=bad_val,
            event_observed=False,
        )


def test_sla_gap_fixes_unknown_policy_and_competing_preservation() -> None:
    # Unknown policy when is_applicable=True & sla_hours=None != NOT_APPLICABLE
    unk_policy = evaluate_sla_status(
        target_id="M_MISSING_POLICY",
        sla_hours=None,
        observation_elapsed_hours=12.0,
        event_observed=False,
        is_applicable=True,
    )
    assert unk_policy.status == "UNKNOWN"
    assert unk_policy.policy_status == "POLICY_UNKNOWN"
    assert unk_policy.binary_breach_label is None

    inapp = evaluate_sla_status(
        target_id="M_OPT",
        sla_hours=None,
        observation_elapsed_hours=12.0,
        event_observed=False,
        is_applicable=False,
    )
    assert inapp.status == "NOT_APPLICABLE"
    assert inapp.policy_status == "POLICY_NOT_APPLICABLE"

    # Milestone completed at 6h BEFORE competing duplicate closure at 15h preserves MET!
    met_before_competing = evaluate_sla_status(
        target_id="M_24H",
        sla_hours=24.0,
        observation_elapsed_hours=100.0,
        event_observed=True,
        event_elapsed_hours=6.0,
        is_applicable=True,
        is_cancelled_or_competing=True,
        competing_event_elapsed_hours=15.0,
        competing_reason="DUPLICATE_CLOSURE",
    )
    assert met_before_competing.status == "MET"
    assert met_before_competing.binary_breach_label is False

    # Competing interruption at 30h > 24h deadline after missing milestone -> BREACHED
    missed_before_competing = evaluate_sla_status(
        target_id="M_24H",
        sla_hours=24.0,
        observation_elapsed_hours=100.0,
        event_observed=False,
        is_applicable=True,
        is_cancelled_or_competing=True,
        competing_event_elapsed_hours=30.0,
        competing_reason="JURISDICTION_TRANSFER",
    )
    assert missed_before_competing.status == "BREACHED"
    assert missed_before_competing.binary_breach_label is True

    # Observed event strictly after observation cutoff rejected
    with pytest.raises(ValueError):
        evaluate_sla_status(
            target_id="M_24H",
            sla_hours=24.0,
            observation_elapsed_hours=10.0,
            event_observed=True,
            event_elapsed_hours=12.0,
        )


def test_config_validation_canonical_hash_and_unique_scenarios() -> None:
    cfg = build_default_v2_simulator_config()

    # Negative/ >1 individual split ratios that still sum to 1.0 must fail!
    bad_splits = cfg.model_dump()
    bad_splits["split_ratios"] = {"TRAIN": 1.2, "CAL": 0.1, "VAL": -0.4, "TEST": 0.1}
    with pytest.raises(ValidationError):
        V2SimulatorConfig.model_validate(bad_splits)

    # Duplicate stress_scenarios scenario_id rejected
    dup_scen = cfg.model_dump()
    dup_scen["stress_scenarios"].append(dup_scen["stress_scenarios"][0])
    with pytest.raises(ValidationError):
        V2SimulatorConfig.model_validate(dup_scen)

    # Non-finite covariate effects rejected
    with pytest.raises(ValidationError):
        CovariateEffectSpec(
            severity_log_shifts={"LOW": 0.1, "MEDIUM": 0.0, "HIGH": -0.1, "CRITICAL": -0.2},
            police_pendency_slope_per_pct=math.inf,
            metro_tier_log_shift=-0.1,
            has_evidence_log_shift=-0.1,
            helpline_channel_log_shift=-0.1,
        )

    # Competing risks combined > 0.75 rejected
    with pytest.raises(ValidationError):
        CompetingRiskRatesSpec(
            duplicate_closure_prob=0.35,
            citizen_withdrawal_prob=0.25,
            jurisdiction_transfer_prob=0.20,
        )

    # Canonical hashing invariant to dict key order
    reordered = cfg.model_dump()
    reordered["split_ratios"] = {
        k: reordered["split_ratios"][k] for k in ("TEST", "VAL", "CAL", "TRAIN")
    }
    cfg2 = V2SimulatorConfig.model_validate(reordered)
    assert cfg.config_hash() == cfg2.config_hash()


@pytest.mark.parametrize(
    "family",
    ["LOGNORMAL", "WEIBULL", "PIECEWISE_EXPONENTIAL", "MIXTURE_LOGNORMAL"],
)
def test_distribution_parameterization_numerical_correctness(family: str) -> None:
    spec = BaselineEventDistributionSpec(
        closure_median_hours=120.0,
        closure_log_sigma=0.60,
        weibull_shape_k=1.35,
        mixture_tail_prob=0.20,
        mixture_tail_multiplier=4.0,
        mixture_tail_log_sigma=0.95,
        piecewise_breakpoints_hours=(80.0, 240.0),
        piecewise_hazard_multipliers=(1.0, 1.0, 1.0),
        milestone_median_hours=18.0,
    )
    rng = np.random.default_rng(12345)
    eta = 0.25
    draws = sample_event_time_hours(
        rng,
        family=family,  # type: ignore[arg-type]
        spec=spec,
        linear_predictor=eta,
        size=12000,
    )
    assert np.all(np.isfinite(draws)) and np.all(draws > 0.0)
    expected_med = 120.0 * math.exp(eta)
    emp_med = float(np.median(draws))
    if family != "MIXTURE_LOGNORMAL":
        assert math.isclose(emp_med, expected_med, rel_tol=0.06)
    else:
        assert emp_med > expected_med * 0.95


def test_deterministic_generation_and_sla_intervention_invariance() -> None:
    cfg = build_default_v2_simulator_config()
    b1 = generate_v2_cohort(cfg, num_cases=250)
    b2 = generate_v2_cohort(cfg, num_cases=250)
    assert b1.case_rows == b2.case_rows
    assert b1.diagnostic_truth_rows == b2.diagnostic_truth_rows

    # SLA threshold intervention MUST NOT alter latent closure or milestone draw streams
    b_intervened = generate_v2_cohort(
        cfg,
        num_cases=250,
        sla_override_hours={
            "M_CYBER_GOLDEN_FREEZE_24H": 6.0,
            "M_CYBER_EFIR_72H": 12.0,
            "M_POCSO_CWC_REPORT_24H": 48.0,
        },
    )
    assert b1.diagnostic_truth_rows == b_intervened.diagnostic_truth_rows
    assert [
        (r["observed_duration_hours"], r["outcome_type"], r["censor_time_hours"])
        for r in b1.case_rows
    ] == [
        (r["observed_duration_hours"], r["outcome_type"], r["censor_time_hours"])
        for r in b_intervened.case_rows
    ]


def test_censoring_competing_zero_false_negatives_taxonomy_and_leakage(
    tmp_path: Path,
) -> None:
    cfg = build_default_v2_simulator_config()
    bundle = generate_v2_cohort(cfg, num_cases=400)

    # Frozen taxonomy validity on every single row
    for r in bundle.case_rows:
        tax = map_canonical_taxonomy(
            raw_domain_id=r["domain_id"],
            category_id=r["category_id"],
            raw_workspace_id=r["workspace_id"],
            sub_cohort_tag=r["sub_cohort_tag"],
        )
        assert tax.domain_id == r["domain_id"]
        assert r["is_training_eligible_operational"] is False

    # Competing risks & censoring semantics match truth
    for r, tr in zip(bundle.case_rows, bundle.diagnostic_truth_rows, strict=True):
        t_sub = tr["latent_substantive_hours"]
        t_comp = (
            tr["latent_competing_hours"]
            if tr["latent_competing_hours"] is not None
            else math.inf
        )
        t_cens = tr["latent_censor_hours"]
        expected_y = round(min(min(t_sub, t_comp), t_cens), 4)
        assert math.isclose(r["observed_duration_hours"], expected_y, abs_tol=1e-3)
        if r["is_informative_competing_risk"]:
            assert r["censoring_mechanism"] == "INFORMATIVE_COMPETING_RISK"
            assert not r["event_observed"]

    # Zero false negative binary_breach_label on early censored rows (UNKNOWN -> None)
    for m in bundle.milestone_target_rows:
        if m["sla_status"] == "UNKNOWN":
            assert m["binary_breach_label"] is None

    bounds, case_splits, snap_splits = verify_bundle_leakage_and_eligibility(bundle)
    assert sum(case_splits.values()) == 400
    assert sum(snap_splits.values()) >= 400
    assert bounds.train_end_utc < bounds.cal_end_utc < bounds.val_end_utc < bounds.test_end_utc

    # Clean feature column verification blocks diagnostic truth columns
    assert_clean_feature_columns(INTAKE_FEATURE_COLUMNS)
    assert_clean_feature_columns(CHECKPOINT_FEATURE_COLUMNS)
    with pytest.raises(LeakageViolationError):
        assert_clean_feature_columns(["domain_id", "latent_substantive_hours"])
    assert "latent_substantive_hours" in FORBIDDEN_TRAINING_FEATURE_NAMES

    # TRAIN-only censoring KM invariant to VAL/TEST label perturbations
    km1 = fit_train_only_censoring_km(bundle.case_rows)
    mutated_rows = []
    for r in bundle.case_rows:
        rc = dict(r)
        if rc["split"] in {"VAL", "TEST"}:
            rc["observed_duration_hours"] = 99999.0
            rc["censoring_mechanism"] = "NON_INFORMATIVE_ADMINISTRATIVE_CUTOFF"
        mutated_rows.append(rc)
    km2 = fit_train_only_censoring_km(mutated_rows)
    assert km1.eval_survival("CYBERCRIME", 72.0) == km2.eval_survival("CYBERCRIME", 72.0)

    # Censor-aware targets preserve early censoring & competing indicators
    targets, _ = build_censor_aware_targets(bundle, censor_curve=km1)
    assert len(targets) == 400
    assert all(
        row["closure_72h_breach_label"] is None
        for row in targets
        if row["closure_72h_status"] == "UNKNOWN"
    )

    # Operational eligibility strictly rejects synthetic export
    with pytest.raises(DatasetEligibilityError):
        assert_dataset_eligible(
            "CIPHER_SYNTHETIC_V2",
            "OPERATIONAL_TRAINING",
            is_demo_or_synthetic_row=True,
        )

    # Parquet serialization + manifest + SHA-256 verification + tamper detection
    export_v2_artifacts(bundle, output_dir=tmp_path, repro_command="pytest-repro")
    manifest = verify_artifact_manifest(tmp_path)
    assert manifest["counts"]["unique_cases"] == 400

    # Tampering breaks manifest verification cleanly
    (tmp_path / "schema_and_columns.json").write_text("tampered\n", encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        verify_artifact_manifest(tmp_path)


def test_all_four_stress_scenarios_reproducible_and_distinct() -> None:
    cfg = build_default_v2_simulator_config()
    by_id: dict[str, dict[str, float]] = {}
    for scen in cfg.stress_scenarios:
        b1 = generate_v2_cohort(cfg, num_cases=200, scenario=scen)
        b2 = generate_v2_cohort(cfg, num_cases=200, scenario=scen)
        assert b1.case_rows == b2.case_rows
        admin_cens_rate = sum(
            1 for r in b1.case_rows if r["outcome_type"] == "UNRESOLVED_OBSERVATION"
        ) / len(b1.case_rows)
        missing_prior_rate = sum(
            1
            for r in b1.case_rows
            if r["prior_resolution_basis"] in {"MISSING", "TIER_AGGREGATE_FALLBACK"}
        ) / len(b1.case_rows)
        p95_obs = float(
            np.percentile([r["observed_duration_hours"] for r in b1.case_rows], 95)
        )
        by_id[scen.scenario_id] = {
            "admin_cens_rate": admin_cens_rate,
            "missing_prior_rate": missing_prior_rate,
            "p95_obs": p95_obs,
        }

    # SURGE_CENSORING_SHIFT (0.5x window) increases censoring substantially vs baseline
    assert (
        by_id["SURGE_CENSORING_SHIFT"]["admin_cens_rate"]
        > by_id["BASELINE_NON_INFORMATIVE"]["admin_cens_rate"]
    )
    # MISSING_PRIORS_STRESS injects substantially higher missing/fallback rates
    assert (
        by_id["MISSING_PRIORS_STRESS"]["missing_prior_rate"]
        > by_id["BASELINE_NON_INFORMATIVE"]["missing_prior_rate"]
    )
    # HEAVY_TAIL_MIXTURE stretches upper tail duration
    assert (
        by_id["HEAVY_TAIL_MIXTURE"]["p95_obs"] >= by_id["BASELINE_NON_INFORMATIVE"]["p95_obs"]
    )
