from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from ml.resolution_prediction.baselines import _load_split_data, run_t06_baselines
from ml.resolution_prediction.cli import run_v2_generation
from ml.resolution_prediction.eda import run_full_eda_and_audit
from ml.resolution_prediction.features import (
    LifecycleFeatureTransformer,
    build_and_export_feature_matrices,
    extract_raw_mode_inputs,
)
from ml.resolution_prediction.nonlinear import (
    T07_TRAINING_SEED,
    NonlinearArtifactError,
    _build_regressor,
    compute_horizon_monotonicity_violations,
    compute_integrated_brier_score,
    compute_quantile_diagnostics,
    load_saved_nonlinear_model,
    run_t07_experiments,
)


def test_quantile_crossing_ibs_and_horizon_monotonicity_diagnostics() -> None:
    # Trapezoidal IBS over [24, 72, 168]:
    # 48*0.15 + 96*0.25 = 7.2 + 24.0 = 31.2 / 144 = 0.216667
    ibs = compute_integrated_brier_score({24.0: 0.10, 72.0: 0.20, 168.0: 0.30})
    assert ibs == pytest.approx(0.216667, abs=1e-6)

    # Monotonicity violation detection where P(not resolved by 72h) < P(not resolved by 168h)
    probs = {
        24.0: np.array([0.90, 0.85, 0.80]),
        72.0: np.array([0.70, 0.40, 0.60]),
        168.0: np.array([0.50, 0.55, 0.40]),
    }
    sups = {h: np.array([True, True, True]) for h in (24.0, 72.0, 168.0)}
    mono = compute_horizon_monotonicity_violations(probs, sups)
    assert mono["any_pair_violations"] == 1
    assert mono["pairwise"]["72h_lt_168h"]["violations"] == 1
    assert mono["pairwise"]["24h_lt_72h"]["violations"] == 0

    # Quantile diagnostics catch raw crossings + explicit uncalibrated status
    dummy_val = type(
        "_DummyVal",
        (),
        {
            "event_observed": np.array([True, True, False]),
            "ipcw_event_weight": np.array([1.2, 1.5, 0.0]),
            "observed_duration": np.array([100.0, 200.0, 250.0]),
            "is_competing_risk": np.array([False, False, False]),
        },
    )()
    q_diag = compute_quantile_diagnostics(
        dummy_val,  # type: ignore[arg-type]
        q25_hours=np.array([50.0, 180.0, 60.0]),
        q50_hours=np.array([110.0, 150.0, 120.0]),  # crossing at idx 1 (150 < 180)
        q75_hours=np.array([180.0, 240.0, 200.0]),  # censored idx 2 has C=250 > p75=200
        supported_mask=np.array([True, True, True]),
    )
    assert q_diag["calibration_status"] == "UNCALIBRATED_EXPERIMENTAL_PENDING_T10"
    assert q_diag["raw_crossing_25_50_rate"] == pytest.approx(1.0 / 3.0, abs=1e-5)
    assert q_diag["admin_censored_c_gt_p75_rate"] == pytest.approx(1.0)


def test_weighted_training_and_deterministic_xgb_native_json_reload(tmp_path: Path) -> None:
    rng = np.random.default_rng(42)
    x = rng.normal(size=(180, 5))
    y = 2.0 + 0.7 * x[:, 0] - 0.5 * x[:, 1] + rng.normal(scale=0.1, size=180)
    w_uniform = np.ones(180)
    w_skewed = np.where(x[:, 0] > 0.0, 8.0, 0.2)

    params = {
        "n_estimators": 40,
        "learning_rate": 0.1,
        "max_depth": 3,
        "min_child_weight": 5.0,
        "reg_lambda": 2.0,
        "subsample": 0.9,
        "colsample_bytree": 0.9,
    }
    m1 = _build_regressor("xgb", params, T07_TRAINING_SEED)
    m1.fit(x, y, sample_weight=w_skewed)
    m2 = _build_regressor("xgb", params, T07_TRAINING_SEED)
    m2.fit(x, y, sample_weight=w_skewed)
    m_unw = _build_regressor("xgb", params, T07_TRAINING_SEED)
    m_unw.fit(x, y, sample_weight=w_uniform)

    # Identical seed yields exact deterministic predictions; sample weighting changes fit
    p1 = m1.predict(x[:20])
    p2 = m2.predict(x[:20])
    p_unw = m_unw.predict(x[:20])
    assert float(np.max(np.abs(p1 - p2))) <= 1e-12
    assert float(np.max(np.abs(p1 - p_unw))) > 1e-3

    # Native XGBoost JSON export + reload parity
    json_path = tmp_path / "xgb_test.json"
    m1.save_model(json_path)
    reloaded = load_saved_nonlinear_model(json_path, "xgb", "duration_log1p")
    assert float(np.max(np.abs(p1 - reloaded.predict(x[:20])))) <= 1e-12

    with pytest.raises(NonlinearArtifactError):
        load_saved_nonlinear_model(tmp_path / "bad.bin", "xgb", "duration_log1p")


def test_end_to_end_t07_isolation_abstention_parity_and_unknown_missing(
    tmp_path: Path,
) -> None:
    root = tmp_path / "cohort"
    run_v2_generation(output_dir=root, baseline_cases=400, stress_cases=40)
    run_full_eda_and_audit(v2_baseline_dir=root / "baseline", v2_1_root_dir=root)
    build_and_export_feature_matrices(v2_1_root_dir=root)
    run_t06_baselines(features_dir=root / "features", output_dir=root / "baselines")

    t07_dir = root / "t07_models"
    rep = run_t07_experiments(
        features_dir=root / "features",
        baselines_dir=root / "baselines",
        baseline_cases_path=root / "baseline" / "baseline_cases.parquet",
        stress_dir=root / "stress",
        output_dir=t07_dir,
        quick=True,
    )
    assert rep["splits_loaded"] == ["TRAIN", "VAL"]
    assert rep["preserved_untouched_splits"] == ["CAL", "TEST"]
    assert rep["cal_and_test_untouched"] is True

    # Verify intake 2160h remains skipped/unsupported & safeguarding domains stay UNAVAILABLE
    in_rep = rep["modes"]["intake"]
    assert "2160" in in_rep["skipped_horizons"]
    abst = in_rep["abstention_verification"]
    assert abst["operational_status_on_safeguarding"] == "UNAVAILABLE"
    assert abst["abstained_safeguarding_rows"] > 0
    assert {"CHILD_PROTECTION", "WOMEN_SAFETY"}.issubset(set(abst["abstained_domains"]))

    # Isolated safeguarding eval exists cleanly without enabling operational status
    sg_map = in_rep["subgroup_and_safeguarding"]["isolated_synthetic_safeguarding_eval"]
    for sg in sg_map.values():
        assert sg["operational_status"] == "UNAVAILABLE_SAFEGUARDING_PENDING_T11"
        assert sg["validated"] is False

    # Load manifest & test native XGBoost JSON reload + single-row parity with feature pipeline
    manifest = json.loads((t07_dir / "t07_model_manifest.json").read_text(encoding="utf-8"))
    xgb_rec = next(
        a
        for a in manifest["artifacts"]
        if a["algorithm"] == "xgb"
        and a["mode"] == "intake"
        and a["ablation"] == "full"
        and a["task"] == "duration_log1p"
    )
    assert xgb_rec["artifact_format"] == "xgboost_native_json"
    xgb_mod = load_saved_nonlinear_model(
        t07_dir / xgb_rec["relative_path"], "xgb", "duration_log1p"
    )

    in_tf = LifecycleFeatureTransformer.load_json(
        root / "features" / "intake_transformer.json"
    )
    val_loaded = _load_split_data(
        root / "features", mode="intake", split_name="VAL", transformer=in_tf
    )
    batch_pred = xgb_mod.predict(val_loaded.x[:5, xgb_rec["feature_indices"]])

    # Compare against online transform_single from VAL raw intake snapshot
    import pyarrow.parquet as pq

    snaps = [
        r
        for r in pq.read_table(root / "baseline" / "intake_snapshots.parquet").to_pylist()
        if r["split"] == "VAL"
    ][:5]
    single_vecs = np.vstack(
        [in_tf.transform_single(extract_raw_mode_inputs(s, "intake"))[0] for s in snaps]
    )
    single_pred = xgb_mod.predict(single_vecs[:, xgb_rec["feature_indices"]])
    assert float(np.max(np.abs(batch_pred - single_pred))) <= 1e-12

    # Missing priors yield finite predictions; unknown domain / safeguarding mark UNAVAILABLE
    base_raw = extract_raw_mode_inputs(snaps[0], "intake")
    miss_raw = {
        **base_raw,
        "police_pendency_prior_pct": None,
        "recovery_rate_prior_pct": None,
    }
    v_miss, d_miss = in_tf.transform_single(miss_raw)
    assert np.isfinite(float(xgb_mod.predict(v_miss[None, xgb_rec["feature_indices"]])[0]))
    assert isinstance(d_miss.is_supported_for_prediction, bool)

    unk_raw = {**base_raw, "domain_id": "UNSEEN_DOMAIN"}
    _, d_unk = in_tf.transform_single(unk_raw)
    assert d_unk.is_supported_for_prediction is False
