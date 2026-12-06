from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest
from ml.resolution_prediction.baselines import (
    LoadedSplitData,
    run_t06_baselines,
    verify_and_load_feature_artifacts,
)
from ml.resolution_prediction.calibration import (
    CalibrationArtifactError,
    LoadedCalData,
    _apply_interval_calibrator,
    _assert_not_test_path,
    _evaluate_interval_coverage_diagnostics,
    _fit_ipcw_cqr_margin,
    _fit_survival_calibrator_on_arrays,
    _json_dumps_strict,
    _quantile_from_survival_curve,
    apply_survival_calibrator,
    run_t10_calibration,
    verify_and_load_cal_split,
    verify_and_load_calibrator_bundle,
)
from ml.resolution_prediction.cli import run_v2_generation
from ml.resolution_prediction.eda import run_full_eda_and_audit
from ml.resolution_prediction.features import build_and_export_feature_matrices
from ml.resolution_prediction.nonlinear import run_t07_experiments
from ml.resolution_prediction.survival import (
    predict_competing_risk_at_times,
    run_t08_survival_experiments,
)


def _dummy_split(n: int = 12, *, split_name: str = "CAL") -> LoadedSplitData:
    rng = np.random.default_rng(7)
    d = rng.uniform(10.0, 500.0, size=n)
    ev = np.array([i % 3 != 0 for i in range(n)], dtype=bool)
    return LoadedSplitData(
        split_name=split_name,
        mode="intake",
        x=np.zeros((n, 4), dtype=np.float64),
        case_group_id=np.array([f"CG-{i // 2}" for i in range(n)]),
        domain_id=["PROPERTY_THEFT" if i % 2 == 0 else "GENERAL_GRIEVANCES" for i in range(n)],
        category_id=[
            "PROPERTY_THEFT_OTHER" if i % 2 == 0 else "SENIOR_CITIZENS" for i in range(n)
        ],
        landmark_hours=None,
        is_supported=np.ones(n, dtype=bool),
        unsupported_reasons=[""] * n,
        observed_duration=d,
        event_observed=ev,
        is_competing_risk=np.zeros(n, dtype=bool),
        ipcw_event_weight=np.where(ev, 1.25, 0.0),
        horizon_supported={h: np.ones(n, dtype=bool) for h in (24.0, 72.0, 168.0, 720.0)},
        horizon_breach_label={
            h: (d > h).astype(np.float64) for h in (24.0, 72.0, 168.0, 720.0)
        },
        horizon_ipcw_weight={h: np.full(n, 1.15) for h in (24.0, 72.0, 168.0, 720.0)},
    )


def test_cal_test_isolation_guards() -> None:
    with pytest.raises(CalibrationArtifactError, match="Blocked forbidden TEST access"):
        _assert_not_test_path(Path("/tmp/features/intake_test_features.parquet"))
    with pytest.raises(CalibrationArtifactError, match="Blocked forbidden TEST access"):
        _assert_not_test_path(Path("/tmp/features/checkpoint_test_targets.parquet"))

    # Tiny low-ESS survival array safely falls back to identity without crashing
    tiny = _dummy_split(n=12, split_name="CAL")
    s_raw = np.column_stack(
        [np.full(12, 0.9), np.full(12, 0.7), np.full(12, 0.5), np.full(12, 0.2)]
    )
    cal_par = _fit_survival_calibrator_on_arrays(
        s_raw,
        tiny,
        np.arange(12),
        (24.0, 72.0, 168.0, 720.0),
        "power_cumulative_hazard",
    )
    assert cal_par["method"] == "identity"
    assert "LOW_SUPPORT_ESS" in str(cal_par.get("fallback_reason", ""))


def test_survival_calibrator_invariants_and_strict_json() -> None:
    raw = np.array(
        [
            [1.0, 0.95, 0.78, 0.52, 0.19],
            [1.0, 0.88, 0.64, 0.35, 0.08],
        ],
        dtype=np.float64,
    )
    for params in (
        {"method": "identity"},
        {"method": "power_cumulative_hazard", "alpha": 0.15, "gamma": 1.12},
        {"method": "shared_logit_shift_scale", "intercept": -0.2, "slope": 0.95},
        {
            "method": "monotone_pav_curve",
            "knots_x": [0.0, 0.25, 0.5, 0.75, 1.0],
            "knots_y": [0.02, 0.22, 0.48, 0.76, 0.99],
        },
    ):
        out = apply_survival_calibrator(raw, params)
        assert np.all((out >= 0.0) & (out <= 1.0))
        assert np.allclose(out[:, 0], 1.0)
        diffs = np.diff(out, axis=1)
        assert np.all(diffs <= 1e-12)

    with pytest.raises(ValueError):
        _json_dumps_strict({"bad": float("nan")})


def test_interval_quantiles_support_gate_and_non_guarantee_flag() -> None:
    grid = np.array([0.0, 24.0, 72.0, 168.0, 360.0, 720.0], dtype=np.float64)
    surv = np.array(
        [
            [1.0, 0.85, 0.65, 0.45, 0.20, 0.05],  # crosses all p10..p90 <= 720h
            [
                1.0,
                0.95,
                0.88,
                0.80,
                0.70,
                0.62,
            ],  # stays > 0.50: p50/p75/p90 unsupported -> nan
        ],
        dtype=np.float64,
    )
    q10 = _quantile_from_survival_curve(grid, surv, 0.10)
    q25 = _quantile_from_survival_curve(grid, surv, 0.25)
    q75 = _quantile_from_survival_curve(grid, surv, 0.75)
    assert math.isfinite(q10[0]) and math.isfinite(q25[0]) and math.isfinite(q75[0])
    assert q10[0] <= q25[0] <= q75[0] <= 720.0
    assert math.isfinite(q10[1]) and q10[1] > 0.0
    assert math.isnan(q75[1])

    # Small CQR array falls back to identity_quantile cleanly & preserves NaN unavailability
    sp = _dummy_split(n=10, split_name="CAL")
    cal_sp = LoadedCalData(
        base=sp,
        outcome_type=[
            "SUBSTANTIVE_VERIFIED_RESOLUTION" if ev else "ADMINISTRATIVE_CENSORED"
            for ev in sp.event_observed
        ],
        cause_codes=np.where(sp.event_observed, 1, 0),
        censor_time_hours=sp.observed_duration + 50.0,
    )
    qlo = np.array([20.0, np.nan] * 5, dtype=np.float64)
    q50 = np.array([60.0, np.nan] * 5, dtype=np.float64)
    qhi = np.array([120.0, np.nan] * 5, dtype=np.float64)
    cqr = _fit_ipcw_cqr_margin(
        sp.observed_duration,
        sp.event_observed,
        sp.ipcw_event_weight,
        qlo,
        qhi,
        np.ones(10, dtype=bool),
        nominal_coverage=0.50,
    )
    assert cqr["method"] == "identity_quantile"
    lo_c, m_c, hi_c = _apply_interval_calibrator(qlo, q50, qhi, cqr)
    assert math.isnan(lo_c[1]) and math.isnan(hi_c[1])
    diag = _evaluate_interval_coverage_diagnostics(
        cal_sp,
        lo_c,
        m_c,
        hi_c,
        nominal_coverage=0.50,
        estimand_label="cause_specific_parametric_aft_quantile",
    )
    assert diag["formal_finite_sample_guarantee"] is False
    assert diag["ordering_violations"] == 0


def test_t10_mini_pipeline_end_to_end_and_tamper_rejection(tmp_path: Path) -> None:
    cohort_dir = tmp_path / "v2_1"
    run_v2_generation(output_dir=cohort_dir, baseline_cases=250, stress_cases=100)
    run_full_eda_and_audit(
        v2_baseline_dir=cohort_dir / "baseline",
        v2_1_root_dir=cohort_dir,
    )
    fdir = cohort_dir / "features"
    bdir = cohort_dir / "baselines"
    t7dir = cohort_dir / "t07_models"
    t8dir = cohort_dir / "t08_survival_models"
    t10dir = cohort_dir / "t10_calibration"

    build_and_export_feature_matrices(v2_1_root_dir=cohort_dir, output_dir=fdir)
    run_t06_baselines(features_dir=fdir, output_dir=bdir)
    run_t07_experiments(
        features_dir=fdir,
        baselines_dir=bdir,
        baseline_cases_path=cohort_dir / "baseline" / "baseline_cases.parquet",
        stress_dir=cohort_dir / "stress",
        output_dir=t7dir,
        quick=True,
    )
    run_t08_survival_experiments(
        features_dir=fdir,
        baselines_dir=bdir,
        baseline_cases_path=cohort_dir / "baseline" / "baseline_cases.parquet",
        stress_dir=cohort_dir / "stress",
        output_dir=t8dir,
        quick=True,
    )
    rep = run_t10_calibration(
        features_dir=fdir,
        baselines_dir=bdir,
        t07_dir=t7dir,
        t08_dir=t8dir,
        baseline_cases_path=cohort_dir / "baseline" / "baseline_cases.parquet",
        output_dir=t10dir,
        quick=True,
    )
    assert rep["splits_loaded"] == ["CAL"]
    assert rep["preserved_untouched_splits"] == ["TEST"]
    assert rep["test_remained_sealed"] is True
    assert rep["operational_status"] == "UNAVAILABLE"

    # Strict JSON no-NaN & reload parity + conservation + transformer immutability
    bundle = verify_and_load_calibrator_bundle(
        t10dir, features_dir=fdir, baselines_dir=bdir, t08_dir=t8dir
    )
    assert bundle["operational_status"] == "UNAVAILABLE"
    assert not any(t10dir.glob("*.pkl")) and not any(t10dir.glob("*.joblib"))
    for cr_rep in rep["competing_risk_calibration_oof"].values():
        cons = cr_rep["oof_by_method"][cr_rep["selected_method"]]["probability_consistency"]
        assert cons["max_conservation_error"] < 1e-10
        assert cons["survival_monotonicity_violations"] == 0
        assert cons["cif_monotonicity_violations"] == 0

    t8_in = json.loads((t8dir / "intake_survival_v2_1_t08.json").read_text(encoding="utf-8"))
    cr_mod = t8_in["models"]["full"]["competing_cox"]
    pr = predict_competing_risk_at_times(
        cr_mod,
        np.zeros(
            (3, len(cr_mod["cause_models"]["SUBSTANTIVE_VERIFIED_RESOLUTION"]["coefficients"]))
        ),
        np.array([24.0, 72.0, 168.0, 720.0]),
    )
    total = pr["s_overall"] + sum(pr["cif_by_cause"].values())
    assert float(np.max(np.abs(total - 1.0))) < 1e-10

    _, in_tf, _ = verify_and_load_feature_artifacts(fdir)
    assert bundle["transformer_hashes"]["intake_sha256"] == in_tf.metadata.metadata_sha256

    # Tampered T08 artifact must be rejected by hash lock
    t8_intake = t8dir / "intake_survival_v2_1_t08.json"
    t8_intake.write_text(t8_intake.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(CalibrationArtifactError, match="Incompatible base model"):
        verify_and_load_calibrator_bundle(
            t10dir, features_dir=fdir, baselines_dir=bdir, t08_dir=t8dir
        )

    # Disallowed split check (SHA mismatch vs VAL data swapped into CAL path)
    man = json.loads((fdir / "feature_matrix_manifest.json").read_text(encoding="utf-8"))
    bad_man = json.loads(json.dumps(man))
    bad_man["artifacts"]["intake_cal_targets.parquet"]["sha256"] = "0" * 64
    with pytest.raises(CalibrationArtifactError, match="SHA-256 verification failed"):
        verify_and_load_cal_split(fdir, mode="intake", transformer=in_tf, manifest=bad_man)

    import shutil

    shutil.copy2(fdir / "intake_val_features.parquet", fdir / "intake_cal_features.parquet")
    shutil.copy2(fdir / "intake_val_targets.parquet", fdir / "intake_cal_targets.parquet")
    swapped_man = json.loads(json.dumps(man))
    swapped_man["artifacts"]["intake_cal_features.parquet"]["sha256"] = man["artifacts"][
        "intake_val_features.parquet"
    ]["sha256"]
    swapped_man["artifacts"]["intake_cal_targets.parquet"]["sha256"] = man["artifacts"][
        "intake_val_targets.parquet"
    ]["sha256"]
    with pytest.raises(CalibrationArtifactError, match="Expected strictly CAL split rows"):
        verify_and_load_cal_split(fdir, mode="intake", transformer=in_tf, manifest=swapped_man)


def test_frozen_v2_1_calibrator_parity_conservation_and_operational_gate() -> None:
    root = Path(__file__).resolve().parents[2] / "artifacts" / "resolution_prediction" / "v2_1"
    t10dir = root / "t10_calibration"
    if not (t10dir / "calibrator_v2_1_t10.json").exists():
        pytest.skip("Local full v2_1 T10 artifacts not present on CI runner")

    fdir = root / "features"
    bdir = root / "baselines"
    t8dir = root / "t08_survival_models"
    bundle = verify_and_load_calibrator_bundle(
        t10dir, features_dir=fdir, baselines_dir=bdir, t08_dir=t8dir
    )
    assert bundle["operational_status"] == "UNAVAILABLE"
    assert bundle["frozen_candidate_architecture"]["statutory_sla_milestone_prediction"] == (
        "UNIMPLEMENTED"
    )

    rep = json.loads((t10dir / "t10_cal_evaluation_report.json").read_text(encoding="utf-8"))
    for cr_rep in rep["competing_risk_calibration_oof"].values():
        cons = cr_rep["oof_by_method"][cr_rep["selected_method"]]["probability_consistency"]
        assert cons["max_conservation_error"] < 1e-10
        assert cons["survival_monotonicity_violations"] == 0
        assert cons["cif_monotonicity_violations"] == 0
        assert cons["out_of_bounds_count"] == 0

    # Verify Competing Risk Cox prediction helper remains callable & exact on small subset
    t8_in = json.loads((t8dir / "intake_survival_v2_1_t08.json").read_text(encoding="utf-8"))
    cr_mod = t8_in["models"]["full"]["competing_cox"]
    pr = predict_competing_risk_at_times(
        cr_mod,
        np.zeros(
            (3, len(cr_mod["cause_models"]["SUBSTANTIVE_VERIFIED_RESOLUTION"]["coefficients"]))
        ),
        np.array([24.0, 72.0, 168.0, 720.0]),
    )
    total = pr["s_overall"] + sum(pr["cif_by_cause"].values())
    assert float(np.max(np.abs(total - 1.0))) < 1e-10
