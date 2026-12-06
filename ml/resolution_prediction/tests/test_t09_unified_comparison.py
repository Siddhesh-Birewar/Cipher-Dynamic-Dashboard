from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest
from ml.resolution_prediction.baselines import (
    _load_split_data,
    compute_ipcw_c_index,
    run_t06_baselines,
)
from ml.resolution_prediction.cli import run_v2_generation
from ml.resolution_prediction.comparison import (
    ComparisonArtifactError,
    _assert_not_cal_or_test,
    _cluster_c_index_matrices,
    _paired_cluster_bootstrap_fast,
    compute_ipcw_c_index_fast,
    run_t09_unified_comparison,
    select_t10_calibration_candidates,
)
from ml.resolution_prediction.eda import run_full_eda_and_audit
from ml.resolution_prediction.features import (
    LifecycleFeatureTransformer,
    build_and_export_feature_matrices,
)
from ml.resolution_prediction.nonlinear import (
    compute_integrated_brier_score,
    run_t07_experiments,
)
from ml.resolution_prediction.survival import run_t08_survival_experiments


def test_trapezoidal_common_grid_ibs_and_t06_reconciliation() -> None:
    # Exact reproduction of T06 VAL intake Briers (24, 72, 168) proving 3-pt mean vs trapezoid
    km_b = {24.0: 0.013203, 72.0: 0.111910, 168.0: 0.226678}
    logit_b = {24.0: 0.013330, 72.0: 0.102581, 168.0: 0.202017}

    assert round(float(np.mean(list(km_b.values()))), 6) == pytest.approx(0.117264, abs=1e-6)
    assert round(float(np.mean(list(logit_b.values()))), 6) == pytest.approx(
        0.105976, abs=1e-6
    )

    assert compute_integrated_brier_score(km_b) == pytest.approx(0.133715, abs=1e-6)
    assert compute_integrated_brier_score(logit_b) == pytest.approx(0.120851, abs=1e-6)
    assert compute_integrated_brier_score({24.0: 0.1}) is None


def test_cluster_matrix_c_index_fast_parity_and_bootstrap_skip_guard() -> None:
    rng = np.random.default_rng(42)
    n = 45
    d = rng.uniform(5.0, 600.0, size=n)
    ev = rng.binomial(1, 0.72, size=n).astype(bool)
    w = np.where(ev, rng.uniform(1.0, 2.2, size=n), 0.0)
    p = rng.uniform(10.0, 500.0, size=n)

    c_ref = compute_ipcw_c_index(d, ev, w, p, tau_hours=720.0)
    c_fast = compute_ipcw_c_index_fast(d, ev, w, p, tau_hours=720.0)
    assert c_fast == pytest.approx(c_ref, abs=1e-12)

    # Verify exact quadratic-form matrix concordance vs explicit cluster resampling
    row_to_grp = np.repeat(np.arange(15), 3)
    a_mat, b_mat = _cluster_c_index_matrices(d, ev, w, p, row_to_grp, 15, tau_hours=720.0)
    sampled = np.array([0, 0, 2, 5, 5, 7, 9, 10, 11, 14, 1, 3, 6, 8, 12])
    m = np.bincount(sampled, minlength=15).astype(np.float64)
    c_quad = float((m @ a_mat @ m) / (m @ b_mat @ m))

    b_rows = np.concatenate([np.arange(g * 3, (g + 1) * 3) for g in sampled])
    c_explicit = compute_ipcw_c_index(
        d[b_rows], ev[b_rows], w[b_rows], p[b_rows], tau_hours=720.0
    )
    assert c_quad == pytest.approx(c_explicit, abs=1e-12)

    # Tiny cluster guard (< 10 clusters) returns skipped=True cleanly
    from ml.resolution_prediction.baselines import LoadedSplitData

    tiny = LoadedSplitData(
        split_name="VAL",
        mode="intake",
        x=np.zeros((8, 4)),
        case_group_id=np.array(["G0", "G0", "G1", "G1", "G2", "G3", "G4", "G5"]),
        domain_id=["GENERAL_GRIEVANCES"] * 8,
        category_id=["UNCLASSIFIED"] * 8,
        landmark_hours=None,
        is_supported=np.ones(8, dtype=bool),
        unsupported_reasons=[""] * 8,
        observed_duration=d[:8],
        event_observed=ev[:8],
        is_competing_risk=np.zeros(8, dtype=bool),
        ipcw_event_weight=w[:8],
        horizon_supported={168.0: np.ones(8, dtype=bool)},
        horizon_breach_label={168.0: np.array([1.0, 0.0] * 4)},
        horizon_ipcw_weight={168.0: np.ones(8)},
    )
    boot = _paired_cluster_bootstrap_fast(
        tiny,
        base_pred_hours=p[:8],
        cand_pred_hours=p[:8],
        horizon_hours=168.0,
        base_prob=np.full(8, 0.5),
        cand_prob=np.full(8, 0.5),
        n_boot=25,
    )
    assert boot["skipped"] is True
    assert boot["n_clusters"] == 6


def test_pareto_selection_determinism_and_cal_test_guard(tmp_path: Path) -> None:
    with pytest.raises(ComparisonArtifactError):
        _assert_not_cal_or_test(tmp_path / "intake_cal_features.parquet")
    with pytest.raises(ComparisonArtifactError):
        _assert_not_cal_or_test(tmp_path / "checkpoint_test_targets.parquet")

    fake_b_in = {
        fam: {
            "ibs_24h_168h_per_horizon": val,
            "horizon_metrics": {"168": {"ipcw_auroc": 0.74}},
            "monotonicity": {"any_pair_violations": 0},
        }
        for fam, val in [
            ("lognormal", 0.120588),
            ("loglogistic", 0.120714),
            ("cox_ph", 0.121679),
            ("weibull", 0.121835),
            ("xgb_cox", 0.122541),
            ("xgb", 0.121403),
        ]
    }
    fake_b_cp = {
        fam: {
            "ibs_24h_168h_per_horizon": val,
            "horizon_metrics": {"168": {"ipcw_auroc": 0.68}},
            "monotonicity": {"any_pair_violations": 0},
        }
        for fam, val in [
            ("loglogistic", 0.15509),
            ("cox_ph", 0.155841),
            ("lognormal", 0.155873),
            ("weibull", 0.155943),
            ("xgb_cox", 0.156461),
        ]
    }
    fake_e = {
        "static_intake_conditional_survival": {
            "loglogistic": {
                "ibs_24h_168h_per_horizon": 0.153123,
                "auroc_168h": 0.6856,
                "monotonicity_violations": 0,
            }
        }
    }
    fake_c = {
        "competing_cox": {
            "probability_consistency": {
                "max_conservation_error": 7.77e-15,
                "survival_monotonicity_violations": 0,
                "cif_monotonicity_violations": 0,
            },
            "wolbers_c_tau_720h": 0.6533,
            "cif_ibs_24h_168h": 0.1192,
        }
    }
    fake_stress = {
        "scenarios": {
            "heavy_tail_mixture": {
                "weibull": {"uno_c_tau_720h": 0.6565, "ibs_24h_168h": 0.1123},
                "cox_ph": {"uno_c_tau_720h": 0.6546, "ibs_24h_168h": 0.1128},
            }
        }
    }
    s1 = select_t10_calibration_candidates(
        track_b_intake=fake_b_in,
        track_b_checkpoint=fake_b_cp,
        track_e_conditional=fake_e,
        track_c_intake=fake_c,
        bootstrap_intake={},
        stress_results=fake_stress,
    )
    s2 = select_t10_calibration_candidates(
        track_b_intake=fake_b_in,
        track_b_checkpoint=fake_b_cp,
        track_e_conditional=fake_e,
        track_c_intake=fake_c,
        bootstrap_intake={},
        stress_results=fake_stress,
    )
    assert s1 == s2
    assert (
        s1["primary_candidates"]["intake_cause_specific_survival"]["selected_model"]
        == "lognormal"
    )
    assert (
        s1["primary_candidates"]["observable_competing_risk_cif"]["selected_model"]
        == "competing_cox"
    )
    assert s1["operational_status"] == "UNAVAILABLE"
    assert s1["cal_and_test_untouched"] is True
    assert "quantile_hgb" in s1["rejected_for_primary_serving"]


def test_end_to_end_t09_pipeline_isolation_estimands_and_tamper_rejection(
    tmp_path: Path,
) -> None:
    root = tmp_path / "cohort"
    run_v2_generation(output_dir=root, baseline_cases=320, stress_cases=40)
    run_full_eda_and_audit(v2_baseline_dir=root / "baseline", v2_1_root_dir=root)
    build_and_export_feature_matrices(v2_1_root_dir=root)
    run_t06_baselines(features_dir=root / "features", output_dir=root / "baselines")
    run_t07_experiments(
        features_dir=root / "features",
        baselines_dir=root / "baselines",
        baseline_cases_path=root / "baseline" / "baseline_cases.parquet",
        stress_dir=root / "stress",
        output_dir=root / "t07_models",
        quick=True,
    )
    run_t08_survival_experiments(
        features_dir=root / "features",
        baselines_dir=root / "baselines",
        baseline_cases_path=root / "baseline" / "baseline_cases.parquet",
        stress_dir=root / "stress",
        output_dir=root / "t08_survival_models",
        quick=True,
    )

    rep = run_t09_unified_comparison(
        features_dir=root / "features",
        baselines_dir=root / "baselines",
        t07_dir=root / "t07_models",
        t08_dir=root / "t08_survival_models",
        baseline_cases_path=root / "baseline" / "baseline_cases.parquet",
        stress_dir=root / "stress",
        output_dir=root / "t09_comparison",
        quick=True,
    )

    assert rep["splits_loaded"] == ["VAL"]
    assert rep["preserved_untouched_splits"] == ["CAL", "TEST"]
    assert rep["cal_and_test_untouched"] is True
    assert rep["operational_status"] == "UNAVAILABLE"

    in_rep = rep["modes"]["intake"]
    assert "2160" in in_rep["horizon_support_summary"]["unsupported_global"]
    assert in_rep["horizon_support_summary"]["cybercrime_720h_supported"] is False
    assert (
        in_rep["subgroups_and_safeguarding"]["safeguarding_excluded_diagnostic"][
            "abstained_rows"
        ]
        > 0
    )
    assert (
        in_rep["subgroups_and_safeguarding"]["domain_id"]["CHILD_PROTECTION"][
            "operational_status"
        ]
        == "UNAVAILABLE"
    )
    cr_cons = in_rep["tracks_c_d_competing_risk"]["competing_cox"]["probability_consistency"]
    assert cr_cons["max_conservation_error"] < 1e-10
    assert cr_cons["survival_monotonicity_violations"] == 0
    assert cr_cons["cif_monotonicity_violations"] == 0

    # Quantile differentiation: AFT tracks extrapolated >720h vs empirical <=720h
    tf_in = in_rep["track_f_uncertainty_quantiles"]
    assert "extrapolated_p75_gt_720h_fraction" in tf_in["lognormal"]
    assert math.isclose(
        tf_in["lognormal"]["empirically_supported_le_720h_rates"][2]
        + tf_in["lognormal"]["extrapolated_p75_gt_720h_fraction"],
        1.0,
        abs_tol=2e-4,
    )
    assert (
        tf_in["competing_cox_cif"]["estimand_type"]
        == "observable_subdistribution_cif_quantile"
    )

    # Artifact tamper check: altering T08 XGB Cox JSON invalidates SHA-256 verification
    man_path = root / "t08_survival_models" / "t08_model_manifest.json"
    man_doc = json.loads(man_path.read_text(encoding="utf-8"))
    xgb_name = next(
        a["name"] for a in man_doc["artifacts"] if a["name"].endswith("_xgb_cox.json")
    )
    (root / "t08_survival_models" / xgb_name).write_text("{}", encoding="utf-8")
    with pytest.raises(ComparisonArtifactError):
        run_t09_unified_comparison(
            features_dir=root / "features",
            baselines_dir=root / "baselines",
            t07_dir=root / "t07_models",
            t08_dir=root / "t08_survival_models",
            baseline_cases_path=root / "baseline" / "baseline_cases.parquet",
            stress_dir=root / "stress",
            output_dir=root / "t09_comparison",
            quick=True,
        )

    # Confirm VAL split still loads cleanly with original transformer
    tf = LifecycleFeatureTransformer.load_json(root / "features" / "intake_transformer.json")
    vdata = _load_split_data(
        root / "features", mode="intake", split_name="VAL", transformer=tf
    )
    assert len(vdata.x) > 0
