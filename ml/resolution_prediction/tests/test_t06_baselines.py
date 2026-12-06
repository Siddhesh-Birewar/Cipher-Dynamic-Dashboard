from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import pytest
from ml.resolution_prediction.baselines import (
    ABLATION_NAMES,
    BaselineArtifactError,
    StratumCurveRecord,
    _load_split_data,
    _solve_weighted_logistic,
    _solve_weighted_ridge,
    compute_binary_horizon_metrics,
    compute_ipcw_c_index,
    compute_weighted_auroc,
    load_baseline_bundle_json,
    lookup_stratum_curve,
    run_t06_baselines,
)
from ml.resolution_prediction.cli import run_v2_generation
from ml.resolution_prediction.eda import run_full_eda_and_audit
from ml.resolution_prediction.features import (
    LifecycleFeatureTransformer,
    build_and_export_feature_matrices,
)


def test_metric_numerical_correctness_c_index_and_auroc() -> None:
    # Exact IPCW C-index: times=[10, 20, 30, 40], events=[T, F, T, T]
    d = np.array([10.0, 20.0, 30.0, 40.0])
    ev = np.array([True, False, True, True])
    w = np.array([2.0, 0.0, 1.5, 1.0])
    perfect_pred = np.array([5.0, 15.0, 25.0, 35.0])
    reverse_pred = np.array([40.0, 30.0, 20.0, 10.0])
    assert compute_ipcw_c_index(d, ev, w, perfect_pred) == pytest.approx(1.0)
    assert compute_ipcw_c_index(d, ev, w, reverse_pred) == pytest.approx(0.0)
    # tau=15h counts only i=0 (3 pairs) -> still 1.0 on perfect
    assert compute_ipcw_c_index(d, ev, w, perfect_pred, tau_hours=15.0) == pytest.approx(1.0)

    # Exact tie-aware AUROC: [0.9, 0.5, 0.5, 0.1], y=[1, 1, 0, 0] -> 3.5 / 4 = 0.875
    y_t = np.array([1.0, 1.0, 0.0, 0.0])
    p_t = np.array([0.9, 0.5, 0.5, 0.1])
    w_t = np.ones(4)
    assert compute_weighted_auroc(y_t, p_t, w_t) == pytest.approx(0.875)

    m = compute_binary_horizon_metrics(y_t, p_t, w_t, train_prevalence=0.5)
    assert m["ipcw_auroc"] == pytest.approx(0.875)
    assert m["brier_skill_score"] > 0.0


def test_weighted_ridge_and_logistic_irls_convergence() -> None:
    rng = np.random.default_rng(7)
    x = rng.normal(size=(250, 4))
    w = rng.uniform(0.5, 2.5, size=250)
    true_b = 3.25
    true_coef = np.array([0.8, -0.5, 0.2, 0.0])
    y_reg = true_b + x @ true_coef + rng.normal(scale=0.05, size=250)

    b_r, coef_r = _solve_weighted_ridge(x, y_reg, w, alpha=1e-4)
    assert abs(b_r - true_b) < 0.05
    assert np.max(np.abs(coef_r - true_coef)) < 0.05

    # Exact KKT condition check on normalized weights
    w_norm = w * (len(w) / float(np.sum(w)))
    resid = w_norm * ((b_r + x @ coef_r) - y_reg)
    assert abs(float(np.sum(resid))) < 1e-8
    assert float(np.max(np.abs(x.T @ resid + 1e-4 * coef_r))) < 1e-8

    # Logistic IRLS convergence & sign recovery
    logits = -0.3 + 1.4 * x[:, 0] - 0.9 * x[:, 1]
    y_bin = (logits > 0.0).astype(np.float64)
    b_l, coef_l, max_grad = _solve_weighted_logistic(x, y_bin, w, alpha=1.0)
    assert max_grad <= 1e-7
    assert coef_l[0] > 0.5 and coef_l[1] < -0.3
    assert np.isfinite(b_l)


def test_hierarchical_fallback_and_cal_test_isolation(tmp_path: Path) -> None:
    def _dummy(key: str, lvl: str, med: float) -> StratumCurveRecord:
        return StratumCurveRecord(
            stratum_key=key,
            level=lvl,  # type: ignore[arg-type]
            n_train=100,
            n_substantive_events=70,
            n_competing_events=5,
            km_quantiles_hours={"p25": med / 2, "p50": med, "p75": med * 1.5},
            km_horizon_breach_prob={"168": 0.5},
            aj_horizon_cif_substantive={"168": 0.45},
            aj_horizon_cif_competing={"168": 0.05},
            aj_horizon_overestimation_bias={"168": 0.05},
        )

    strata = {
        "DOMAIN_CAT_LM:CYBERCRIME|CYBER_FINANCIAL_FRAUD|24": _dummy(
            "DOMAIN_CAT_LM:CYBERCRIME|CYBER_FINANCIAL_FRAUD|24",
            "DOMAIN_CATEGORY_LANDMARK",
            120.0,
        ),
        "DOMAIN:CYBERCRIME": _dummy("DOMAIN:CYBERCRIME", "DOMAIN", 200.0),
        "GLOBAL_SUPPORTED": _dummy("GLOBAL_SUPPORTED", "GLOBAL_SUPPORTED", 180.0),
    }
    hit = lookup_stratum_curve(
        strata,
        mode="checkpoint",
        domain_id="CYBERCRIME",
        category_id="CYBER_FINANCIAL_FRAUD",
        landmark_hours=26.0,
    )
    assert hit.stratum_key.endswith("|24")
    fb_dom = lookup_stratum_curve(
        strata,
        mode="checkpoint",
        domain_id="CYBERCRIME",
        category_id="CYBER_OTHER",
        landmark_hours=336.0,
    )
    assert fb_dom.stratum_key == "DOMAIN:CYBERCRIME"
    fb_glob = lookup_stratum_curve(
        strata,
        mode="intake",
        domain_id="UNKNOWN_DOM",
        category_id="UNKNOWN_CAT",
    )
    assert fb_glob.stratum_key == "GLOBAL_SUPPORTED"

    # Guardrail blocks CAL and TEST from ever entering T06 loader
    dummy_tf = LifecycleFeatureTransformer.__new__(LifecycleFeatureTransformer)
    for blocked in ("CAL", "TEST"):
        with pytest.raises(BaselineArtifactError):
            _load_split_data(
                tmp_path,
                mode="intake",
                split_name=blocked,  # type: ignore[arg-type]
                transformer=dummy_tf,
            )


def test_end_to_end_t06_pipeline_ablation_and_json_integrity(tmp_path: Path) -> None:
    v2_1_root = tmp_path / "cohort"
    run_v2_generation(output_dir=v2_1_root, baseline_cases=400, stress_cases=20)
    run_full_eda_and_audit(v2_baseline_dir=v2_1_root / "baseline", v2_1_root_dir=v2_1_root)
    build_and_export_feature_matrices(v2_1_root_dir=v2_1_root)

    base_out = v2_1_root / "baselines"
    rep = run_t06_baselines(features_dir=v2_1_root / "features", output_dir=base_out)
    assert rep["splits_loaded"] == ["TRAIN", "VAL"]
    assert rep["preserved_untouched_splits"] == ["CAL", "TEST"]
    assert rep["cal_and_test_untouched"] is True

    # Verify JSON bundles reload with intact SHA-256 and cover all 5 ablations
    in_bundle = load_baseline_bundle_json(base_out / "intake_baselines_v2_1_t06.json")
    cp_bundle = load_baseline_bundle_json(base_out / "checkpoint_baselines_v2_1_t06.json")
    assert tuple(in_bundle.ridge_models.keys()) == ABLATION_NAMES
    assert tuple(cp_bundle.ridge_models.keys()) == ABLATION_NAMES

    # Intake 2160h must explicitly remain unsupported
    assert rep["modes"]["intake"]["horizon_baselines"]["2160"]["supported"] is False

    # Safeguarding rows must receive availability_status="UNAVAILABLE" and null predictions
    val_pq = pq.read_table(base_out / "intake_val_baseline_predictions.parquet").to_pylist()
    unsup_rows = [r for r in val_pq if not r["is_supported_for_prediction"]]
    assert len(unsup_rows) > 0
    assert all(
        r["availability_status"] == "UNAVAILABLE"
        and r["km_p50_hours"] is None
        and r["ridge_full_pred_hours"] is None
        for r in unsup_rows
    )

    # Tamper detection on JSON bundle
    bad_path = base_out / "tampered.json"
    raw = json.loads((base_out / "intake_baselines_v2_1_t06.json").read_text(encoding="utf-8"))
    raw["ridge_models"]["full"]["intercept"] += 1.0
    bad_path.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(BaselineArtifactError):
        load_baseline_bundle_json(bad_path)
