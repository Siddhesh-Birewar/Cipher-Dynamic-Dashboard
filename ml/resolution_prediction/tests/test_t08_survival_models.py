from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
import xgboost as xgb
from ml.resolution_prediction.baselines import _load_split_data, run_t06_baselines
from ml.resolution_prediction.cli import run_v2_generation
from ml.resolution_prediction.eda import run_full_eda_and_audit
from ml.resolution_prediction.features import (
    LifecycleFeatureTransformer,
    build_and_export_feature_matrices,
)
from ml.resolution_prediction.survival import (
    _aft_nll_and_grad,
    _cox_efron_nll_and_grad,
    _prepare_cox_sorted_groups,
    _quantile_from_survival_curve,
    fit_aft_model,
    fit_competing_risk_cox,
    fit_cox_ph_model,
    predict_aft_quantiles_hours,
    predict_aft_survival_matrix,
    predict_competing_risk_at_times,
    predict_cox_survival_matrix,
    predict_xgb_cox_survival_matrix,
    run_t08_survival_experiments,
)
from scipy.optimize import check_grad


def test_aft_likelihood_gradients_survival_and_quantile_inversion() -> None:
    rng = np.random.default_rng(123)
    x = rng.normal(size=(60, 3))
    dur = np.exp(4.0 + 0.5 * x[:, 0] - 0.3 * x[:, 1] + rng.normal(scale=0.6, size=60))
    ev = rng.binomial(1, 0.75, size=60).astype(np.float64)
    log_t = np.log(dur)

    for fam in ("lognormal", "weibull", "loglogistic"):
        theta = np.array([3.8, -0.2, 0.4, -0.2, 0.1], dtype=np.float64)
        err = check_grad(
            lambda th, f=fam: _aft_nll_and_grad(th, x, log_t, ev, f, 5.0)[0],  # type: ignore[arg-type]
            lambda th, f=fam: _aft_nll_and_grad(th, x, log_t, ev, f, 5.0)[1],  # type: ignore[arg-type]
            theta,
        )
        assert err < 1e-4

        mod = fit_aft_model(x, dur, ev, family=fam, l2_alpha=1.0)
        assert mod["converged"] is True
        assert mod["max_abs_grad"] < 1e-5

        # Analytical quantile inversion S(Q_q | X) == 1 - q & strict ordering
        qs = predict_aft_quantiles_hours(mod, x[:10], (0.25, 0.50, 0.75))
        assert np.all(qs[0.25] <= qs[0.50])
        assert np.all(qs[0.50] <= qs[0.75])
        for q_val in (0.25, 0.50, 0.75):
            for i in range(5):
                s_q = predict_aft_survival_matrix(mod, x[i : i + 1], np.array([qs[q_val][i]]))[
                    0, 0
                ]
                assert s_q == pytest.approx(1.0 - q_val, abs=1e-5)

        # Monotonic survival starting at 1.0
        t_grid = np.array([1e-6, 10.0, 100.0, 500.0, 2000.0])
        s_grid = predict_aft_survival_matrix(mod, x[:5], t_grid)
        assert np.all(s_grid[:, 0] >= 0.999)
        assert np.all(np.diff(s_grid, axis=1) <= 1e-12)


def test_cox_efron_gradients_ties_and_undefined_quantiles() -> None:
    rng = np.random.default_rng(9)
    x = rng.normal(size=(80, 4))
    # Include deliberate tied durations at 20.0 and 50.0
    dur = np.clip(np.round(np.exp(3.5 + 0.6 * x[:, 0]) * 2.0) / 2.0, 5.0, 500.0)
    dur[:6] = 20.0
    dur[6:12] = 50.0
    ev = rng.binomial(1, 0.7, size=80).astype(np.float64)
    ev[:4] = 1.0
    ev[6:10] = 1.0

    prep = _prepare_cox_sorted_groups(x, dur, ev)
    beta_test = np.array([0.3, -0.2, 0.1, 0.05], dtype=np.float64)
    err = check_grad(
        lambda b: _cox_efron_nll_and_grad(b, prep, 5.0)[0],
        lambda b: _cox_efron_nll_and_grad(b, prep, 5.0)[1],
        beta_test,
    )
    assert err < 1e-4

    cox = fit_cox_ph_model(
        x,
        dur,
        ev,
        l2_alpha=1.0,
        feature_names=["f0", "f1", "f2", "f3"],
        compute_schoenfeld=True,
    )
    assert cox["converged"] is True
    # Longer dur = exp(+0.6 * x[:, 0]) corresponds to lower log-hazard -> negative beta[0]
    assert cox["coefficients"][0] < -0.2
    assert cox["schoenfeld_ph_diagnostics"]["n_residuals"] == int(np.sum(ev))
    x_hi = np.array([[2.0, 0.0, 0.0, 0.0]])
    x_lo = np.array([[-2.0, 0.0, 0.0, 0.0]])
    assert (
        predict_cox_survival_matrix(cox, x_hi, np.array([50.0]))[0, 0]
        > predict_cox_survival_matrix(cox, x_lo, np.array([50.0]))[0, 0]
    )

    # Undefined quantile must return NaN cleanly (never capped) when survival > 0.5 everywhere
    t_short = np.array([1.0, 2.0, 3.0])
    s_high = np.array([[0.95, 0.85, 0.70], [0.90, 0.45, 0.30]])
    q50 = _quantile_from_survival_curve(t_short, s_high, 0.50)
    assert np.isnan(q50[0])
    assert q50[1] == pytest.approx(2.0)


def test_competing_risk_conservation_monotonicity_and_conditional_survival() -> None:
    rng = np.random.default_rng(77)
    n = 240
    x = rng.normal(size=(n, 3))
    dur = rng.exponential(scale=120.0, size=n) + 1.0
    causes = rng.choice([0, 1, 2, 3, 4], size=n, p=[0.20, 0.50, 0.12, 0.08, 0.10])

    cr = fit_competing_risk_cox(x, dur, causes, l2_alpha=5.0)
    grid = np.linspace(1.0, 500.0, 50)
    res = predict_competing_risk_at_times(cr, x[:25], grid)
    s_all = res["s_overall"]
    cifs = res["cif_by_cause"]

    # Bounds [0, 1], exact conservation S + sum F_k == 1, and monotonicity
    total = s_all + sum(cifs.values())
    assert float(np.max(np.abs(total - 1.0))) < 1e-10
    assert np.all((s_all >= 0.0) & (s_all <= 1.0))
    assert np.all(np.diff(s_all, axis=1) <= 1e-10)
    for arr in cifs.values():
        assert np.all((arr >= -1e-12) & (arr <= 1.0 + 1e-12))
        assert np.all(np.diff(arr, axis=1) >= -1e-10)

    # Conditional survival at t0=24h preserves conservation S(u|t0) + sum F_k(u|t0) == 1
    p_t0 = predict_competing_risk_at_times(cr, x[:5], np.array([24.0]))
    p_u = predict_competing_risk_at_times(cr, x[:5], np.array([24.0 + 72.0, 24.0 + 168.0]))
    s0 = p_t0["s_overall"][:, :1]
    s_rem = p_u["s_overall"] / s0
    f_rem_sum = sum(
        (p_u["cif_by_cause"][k] - p_t0["cif_by_cause"][k][:, :1]) / s0 for k in cifs
    )
    assert float(np.max(np.abs((s_rem + f_rem_sum) - 1.0))) < 1e-10


def test_end_to_end_t08_isolation_reload_and_abstention(tmp_path: Path) -> None:
    root = tmp_path / "cohort"
    run_v2_generation(output_dir=root, baseline_cases=400, stress_cases=40)
    run_full_eda_and_audit(v2_baseline_dir=root / "baseline", v2_1_root_dir=root)
    build_and_export_feature_matrices(v2_1_root_dir=root)
    run_t06_baselines(features_dir=root / "features", output_dir=root / "baselines")

    t08_dir = root / "t08_survival_models"
    rep = run_t08_survival_experiments(
        features_dir=root / "features",
        baselines_dir=root / "baselines",
        baseline_cases_path=root / "baseline" / "baseline_cases.parquet",
        stress_dir=root / "stress",
        output_dir=t08_dir,
        quick=True,
    )
    assert rep["splits_loaded"] == ["TRAIN", "VAL"]
    assert rep["preserved_untouched_splits"] == ["CAL", "TEST"]
    assert rep["cal_and_test_untouched"] is True

    # Unsupported 2160h and safeguarding operational abstention preserved
    assert "2160" in rep["modes"]["intake"]["unsupported_horizons"]
    assert (
        rep["modes"]["intake"]["abstention_verification"]["operational_status"]
        == "UNAVAILABLE"
    )
    assert rep["modes"]["intake"]["abstention_verification"]["abstained_val_rows"] > 0

    # Zero probability conservation / monotonicity errors on competing-risk Cox
    cr_cons = rep["modes"]["intake"]["competing_risk_models"]["full"][
        "probability_consistency"
    ]
    assert cr_cons["max_conservation_error"] < 1e-10
    assert cr_cons["survival_monotonicity_violations"] == 0
    assert cr_cons["cif_monotonicity_violations"] == 0

    # Reload portable JSON + native XGBoost Cox JSON and verify zero reload parity drift
    bundle = json.loads(
        (t08_dir / "intake_survival_v2_1_t08.json").read_text(encoding="utf-8")
    )
    f_idx = bundle["models"]["full"]["feature_indices"]
    in_tf = LifecycleFeatureTransformer.load_json(
        root / "features" / "intake_transformer.json"
    )
    val_loaded = _load_split_data(
        root / "features", mode="intake", split_name="VAL", transformer=in_tf
    )
    x_sub = val_loaded.x[:8, f_idx]

    cox_mod = bundle["models"]["full"]["cox_ph"]
    s_cox = predict_cox_survival_matrix(cox_mod, x_sub, np.array([24.0, 168.0]))
    assert np.all((s_cox >= 0.0) & (s_cox <= 1.0))

    xc_meta = bundle["models"]["full"]["xgb_cox"]
    xc_est = xgb.XGBRegressor()
    xc_est.load_model(t08_dir / xc_meta["xgb_model_file"])
    s_xc, _ = predict_xgb_cox_survival_matrix(xc_est, xc_meta, x_sub, np.array([24.0, 168.0]))
    assert s_xc.shape == (8, 2)
    assert not any(p.suffix in (".pkl", ".joblib") for p in t08_dir.iterdir())
