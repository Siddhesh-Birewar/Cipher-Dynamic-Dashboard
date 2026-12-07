from __future__ import annotations

import hashlib
import importlib.metadata
import json
import math
import time
from collections import Counter
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pyarrow.parquet as pq
import xgboost as xgb
from ml.resolution_prediction.baselines import (
    ABLATION_NAMES,
    LoadedSplitData,
    _assign_group_folds,
    _load_split_data,
    compute_binary_horizon_metrics,
    compute_ipcw_c_index,
    load_baseline_bundle_json,
    predict_linear_duration_hours,
    predict_logistic_prob,
    verify_and_load_feature_artifacts,
)
from ml.resolution_prediction.eda import compute_aalen_johansen_cif
from ml.resolution_prediction.features import (
    CHECKPOINT_RESIDUAL_HORIZONS_HOURS,
    AblationNameLiteral,
    LifecycleFeatureTransformer,
    _sha256_file,
    extract_raw_mode_inputs,
)
from ml.resolution_prediction.nonlinear import (
    STRESS_SCENARIOS,
    compute_comprehensive_duration_metrics,
    compute_horizon_monotonicity_violations,
    compute_integrated_brier_score,
)
from ml.resolution_prediction.preprocessing import (
    CLOSURE_SLA_HORIZONS_HOURS,
    TrainOnlyCensoringCurve,
    fit_train_only_censoring_km,
)
from scipy.optimize import minimize
from scipy.special import expit, log_ndtr
from scipy.stats import pearsonr

T08_MODEL_VERSION = "2.1.0-t08"
T08_SEED = 202608
T08_MIN_DURATION_HOURS = 1e-3
T08_PRESERVED_UNTOUCHED_SPLITS: tuple[str, ...] = ("CAL", "TEST")

AftFamilyLiteral = Literal["lognormal", "weibull", "loglogistic"]
L2_GRID: tuple[float, ...] = (1.0, 10.0, 100.0)
XGB_COX_GRID: tuple[dict[str, Any], ...] = (
    {
        "n_estimators": 80,
        "learning_rate": 0.06,
        "max_depth": 3,
        "min_child_weight": 15.0,
        "reg_lambda": 5.0,
        "subsample": 0.85,
        "colsample_bytree": 0.85,
    },
    {
        "n_estimators": 140,
        "learning_rate": 0.05,
        "max_depth": 3,
        "min_child_weight": 20.0,
        "reg_lambda": 10.0,
        "subsample": 0.85,
        "colsample_bytree": 0.85,
    },
)
CAUSE_NAME_TO_CODE: dict[str, int] = {
    "UNRESOLVED_OBSERVATION": 0,
    "SUBSTANTIVE_VERIFIED_RESOLUTION": 1,
    "DUPLICATE_CLOSURE": 2,
    "CITIZEN_WITHDRAWAL": 3,
    "JURISDICTION_TRANSFER": 4,
}
CAUSE_CODE_TO_NAME: dict[int, str] = {v: k for k, v in CAUSE_NAME_TO_CODE.items()}
TARGETED_ABLATIONS_BY_FAMILY: dict[AblationNameLiteral, tuple[str, ...]] = {
    "full": ("lognormal", "weibull", "loglogistic", "cox_ph", "xgb_cox", "competing_cox"),
    "no_geography": (
        "lognormal",
        "weibull",
        "loglogistic",
        "cox_ph",
        "xgb_cox",
        "competing_cox",
    ),
    "no_severity": ("weibull", "cox_ph"),
    "no_pendency_priors": ("weibull", "cox_ph"),
    "minimal_taxonomy_only": ("weibull", "cox_ph"),
}


class SurvivalModelError(ValueError):
    """Raised when survival likelihoods, constraints, or artifacts fail checks."""


def _softplus(z: np.ndarray) -> np.ndarray:
    return np.logaddexp(0.0, z)


def _aft_nll_and_grad(
    theta: np.ndarray,
    x: np.ndarray,
    log_t: np.ndarray,
    events: np.ndarray,
    family: AftFamilyLiteral,
    l2_alpha: float,
) -> tuple[float, np.ndarray]:
    """Mean negative log-likelihood + L2 penalty & exact gradient for AFT families."""
    n, _ = x.shape
    intercept = float(theta[0])
    gamma = float(np.clip(theta[1], -4.0, 4.0))
    beta = theta[2:]
    sigma = math.exp(gamma)
    inv_sigma = 1.0 / sigma
    eta = intercept + x @ beta
    z = (log_t - eta) * inv_sigma
    ev = events.astype(np.float64)

    if family == "lognormal":
        z_c = z
        log_phi = -0.5 * math.log(2.0 * math.pi) - 0.5 * (z_c * z_c)
        log_sf = log_ndtr(-z_c)
        ll = ev * (-gamma + log_phi) + (1.0 - ev) * log_sf
        # Numerically safe inverse Mills ratio phi(z) / Phi(-z) even at large z > 20
        imr = np.where(
            z_c > 25.0,
            z_c + 1.0 / np.maximum(z_c, 1.0),
            np.exp(np.clip(log_phi - log_sf, -50.0, 50.0)),
        )
        d_nll_dz = ev * z_c + (1.0 - ev) * imr
    elif family == "weibull":
        z_c = np.clip(z, -40.0, 20.0)
        exp_z = np.exp(z_c)
        ll = ev * (-gamma + z_c) - exp_z
        d_nll_dz = exp_z - ev
    else:  # loglogistic
        z_c = np.clip(z, -40.0, 40.0)
        sp = _softplus(z_c)
        p = expit(z_c)
        ll = ev * (-gamma + z_c) - (1.0 + ev) * sp
        d_nll_dz = (1.0 + ev) * p - ev

    d_nll_deta = -inv_sigma * d_nll_dz
    d_nll_dgamma = float(np.sum(ev - z_c * d_nll_dz))
    reg = 0.5 * float(l2_alpha) * float(np.dot(beta, beta)) / n
    obj = -float(np.sum(ll)) / n + reg

    grad_b = float(np.sum(d_nll_deta)) / n
    grad_gamma = d_nll_dgamma / n
    grad_beta = (x.T @ d_nll_deta) / n + (float(l2_alpha) / n) * beta
    return obj, np.concatenate(([grad_b, grad_gamma], grad_beta))


def fit_aft_model(
    x: np.ndarray,
    durations: np.ndarray,
    events: np.ndarray,
    *,
    family: AftFamilyLiteral,
    l2_alpha: float,
) -> dict[str, Any]:
    """Fit regularized parametric AFT via L-BFGS-B on censored log-likelihood."""
    log_t = np.log(np.maximum(durations, T08_MIN_DURATION_HOURS))
    d = x.shape[1]
    ev_mask = events > 0.5
    init_b = float(np.median(log_t[ev_mask])) if np.any(ev_mask) else float(np.median(log_t))
    theta0 = np.zeros(d + 2, dtype=np.float64)
    theta0[0] = init_b
    theta0[1] = 0.0

    bounds: list[tuple[float | None, float | None]] = [(None, None), (-4.0, 4.0)] + [
        (None, None)
    ] * d
    t0 = time.perf_counter()
    res = minimize(
        _aft_nll_and_grad,
        theta0,
        args=(x, log_t, events, family, l2_alpha),
        method="L-BFGS-B",
        jac=True,
        bounds=bounds,
        options={"maxiter": 400, "ftol": 1e-10, "gtol": 1e-6},
    )
    fit_sec = time.perf_counter() - t0
    if not res.success or not np.all(np.isfinite(res.x)):
        raise SurvivalModelError(f"{family} AFT failed to converge: {res.message}")

    theta = res.x
    sigma = math.exp(float(theta[1]))
    grad_norm = float(np.max(np.abs(res.jac)))
    return {
        "family": family,
        "l2_alpha": float(l2_alpha),
        "intercept": round(float(theta[0]), 10),
        "log_sigma": round(float(theta[1]), 10),
        "sigma": round(sigma, 10),
        "coefficients": [round(float(v), 10) for v in theta[2:]],
        "converged": bool(res.success),
        "n_iter": int(res.nit),
        "final_nll": round(float(res.fun), 6),
        "max_abs_grad": round(grad_norm, 8),
        "train_time_seconds": round(fit_sec, 4),
    }


def predict_aft_survival_matrix(
    model: dict[str, Any], x: np.ndarray, times_hours: np.ndarray
) -> np.ndarray:
    """Compute survival S(t | X) of shape (n_samples, len(times_hours))."""
    eta = float(model["intercept"]) + x @ np.asarray(model["coefficients"], dtype=np.float64)
    sigma = float(model["sigma"])
    log_t = np.log(np.maximum(times_hours, T08_MIN_DURATION_HOURS))
    z = (log_t[None, :] - eta[:, None]) / sigma
    fam = model["family"]
    if fam == "lognormal":
        return np.exp(log_ndtr(-z))
    if fam == "weibull":
        return np.exp(-np.exp(np.clip(z, -40.0, 20.0)))
    return 1.0 / (1.0 + np.exp(np.clip(z, -40.0, 40.0)))


def predict_aft_quantiles_hours(
    model: dict[str, Any], x: np.ndarray, quantiles: tuple[float, ...] = (0.25, 0.50, 0.75)
) -> dict[float, np.ndarray]:
    """Analytical cause-specific quantile durations from AFT survival distribution."""
    from scipy.stats import norm

    eta = float(model["intercept"]) + x @ np.asarray(model["coefficients"], dtype=np.float64)
    sigma = float(model["sigma"])
    fam = model["family"]
    out: dict[float, np.ndarray] = {}
    for q in quantiles:
        if fam == "lognormal":
            zq = float(norm.ppf(q))
        elif fam == "weibull":
            zq = math.log(-math.log(1.0 - q))
        else:
            zq = math.log(q / (1.0 - q))
        out[q] = np.exp(np.clip(eta + sigma * zq, -20.0, 12.0))
    return out


def _prepare_cox_sorted_groups(
    x: np.ndarray, durations: np.ndarray, events: np.ndarray
) -> dict[str, Any]:
    """Sort once by time descending so risk-set cumsums execute in O(N)."""
    order = np.argsort(-durations, kind="mergesort")
    d_desc = np.asarray(durations, dtype=np.float64)[order]
    e_desc = np.asarray(events, dtype=np.float64)[order] > 0.5
    x_desc = np.asarray(x, dtype=np.float64)[order]

    # Identify unique event times (ascending or descending blocks)
    unique_t_desc, first_idx, counts = np.unique(
        -d_desc, return_index=True, return_counts=True
    )
    # Build contiguous slices per unique time in descending time order
    # Note: np.unique(-d_desc) sorts -d_desc ascending == d_desc descending
    t_slices: list[tuple[float, int, int, np.ndarray]] = []
    pos = 0
    n = len(d_desc)
    while pos < n:
        t_val = d_desc[pos]
        end = pos + 1
        while end < n and d_desc[end] == t_val:
            end += 1
        ev_local = np.flatnonzero(e_desc[pos:end])
        if len(ev_local) > 0:
            t_slices.append((float(t_val), pos, end, pos + ev_local))
        pos = end
    return {
        "n": n,
        "x_desc": x_desc,
        "e_desc": e_desc,
        "d_desc": d_desc,
        "t_slices": t_slices,
        "n_events": int(np.sum(e_desc)),
    }


def _cox_efron_nll_and_grad(
    beta: np.ndarray, prep: dict[str, Any], l2_alpha: float
) -> tuple[float, np.ndarray]:
    """L2-regularized Cox Efron partial negative log-likelihood & exact gradient."""
    x_desc = prep["x_desc"]
    t_slices = prep["t_slices"]
    n_ev = max(prep["n_events"], 1)

    eta = np.clip(x_desc @ beta, -25.0, 25.0)
    w = np.exp(eta)
    wx = w[:, None] * x_desc

    # Prefix sums over time-descending arrays give risk-set sums for all j: t_j >= t_k
    r_w_prefix = np.cumsum(w)
    r_wx_prefix = np.cumsum(wx, axis=0)

    log_lik = 0.0
    grad_accum = np.zeros_like(beta)

    for _t_val, _s_start, s_end, ev_idx in t_slices:
        d_m = len(ev_idx)
        r_m = float(r_w_prefix[s_end - 1])
        rx_m = r_wx_prefix[s_end - 1]
        log_lik += float(np.sum(eta[ev_idx]))
        grad_accum -= np.sum(x_desc[ev_idx], axis=0)

        if d_m == 1:
            log_lik -= math.log(max(r_m, 1e-12))
            grad_accum += rx_m / max(r_m, 1e-12)
            continue

        d_w = float(np.sum(w[ev_idx]))
        d_wx = np.sum(wx[ev_idx], axis=0)
        for ell in range(d_m):
            theta_l = ell / d_m
            denom = max(r_m - theta_l * d_w, 1e-12)
            log_lik -= math.log(denom)
            grad_accum += (rx_m - theta_l * d_wx) / denom

    obj = -log_lik / n_ev + 0.5 * (float(l2_alpha) / n_ev) * float(np.dot(beta, beta))
    grad = grad_accum / n_ev + (float(l2_alpha) / n_ev) * beta
    return obj, grad


def _compute_efron_baseline_hazard(
    prep: dict[str, Any], beta: np.ndarray
) -> tuple[list[float], list[float]]:
    """Compute exact ascending event times & Efron cumulative baseline hazard increments."""
    eta = np.clip(prep["x_desc"] @ beta, -25.0, 25.0)
    w = np.exp(eta)
    r_w_prefix = np.cumsum(w)

    times_asc: list[float] = []
    dh0_asc: list[float] = []
    # t_slices is ordered by descending time; reverse to get ascending chronological jumps
    for t_val, _s_start, s_end, ev_idx in reversed(prep["t_slices"]):
        d_m = len(ev_idx)
        r_m = float(r_w_prefix[s_end - 1])
        if d_m == 1:
            dh = 1.0 / max(r_m, 1e-12)
        else:
            d_w = float(np.sum(w[ev_idx]))
            dh = sum(1.0 / max(r_m - (ell / d_m) * d_w, 1e-12) for ell in range(d_m))
        times_asc.append(round(float(t_val), 6))
        dh0_asc.append(float(dh))
    return times_asc, dh0_asc


def fit_cox_ph_model(
    x: np.ndarray,
    durations: np.ndarray,
    events: np.ndarray,
    *,
    l2_alpha: float,
    feature_names: list[str] | None = None,
    compute_schoenfeld: bool = False,
) -> dict[str, Any]:
    """Fit L2-regularized Cox PH (Efron ties) + baseline cumulative hazard & PH test."""
    prep = _prepare_cox_sorted_groups(x, durations, events)
    d = x.shape[1]
    beta0 = np.zeros(d, dtype=np.float64)

    t0 = time.perf_counter()
    res = minimize(
        _cox_efron_nll_and_grad,
        beta0,
        args=(prep, l2_alpha),
        method="L-BFGS-B",
        jac=True,
        options={"maxiter": 300, "ftol": 1e-10, "gtol": 1e-6},
    )
    fit_sec = time.perf_counter() - t0
    if not res.success or not np.all(np.isfinite(res.x)):
        raise SurvivalModelError(f"Cox PH failed to converge: {res.message}")

    beta = res.x
    times_asc, dh0_asc = _compute_efron_baseline_hazard(prep, beta)
    h0_cum = np.cumsum(dh0_asc)

    ph_diag: dict[str, Any] = {}
    if compute_schoenfeld and feature_names is not None and len(times_asc) >= 20:
        ph_diag = _compute_schoenfeld_ph_test(prep, beta, feature_names)

    return {
        "family": "cox_ph_efron",
        "l2_alpha": float(l2_alpha),
        "coefficients": [round(float(v), 10) for v in beta],
        "baseline_times": times_asc,
        "baseline_dh0": [round(float(v), 12) for v in dh0_asc],
        "baseline_h0": [round(float(v), 10) for v in h0_cum],
        "converged": bool(res.success),
        "n_iter": int(res.nit),
        "final_partial_nll": round(float(res.fun), 6),
        "max_abs_grad": round(float(np.max(np.abs(res.jac))), 8),
        "n_events": prep["n_events"],
        "train_time_seconds": round(fit_sec, 4),
        "schoenfeld_ph_diagnostics": ph_diag,
    }


def _compute_schoenfeld_ph_test(
    prep: dict[str, Any], beta: np.ndarray, feature_names: list[str]
) -> dict[str, Any]:
    """Test proportional hazards via correlation of Schoenfeld residuals with log(t)."""
    x_desc = prep["x_desc"]
    eta = np.clip(x_desc @ beta, -25.0, 25.0)
    w = np.exp(eta)
    r_w_prefix = np.cumsum(w)
    r_wx_prefix = np.cumsum(w[:, None] * x_desc, axis=0)

    resids: list[np.ndarray] = []
    ev_log_times: list[float] = []
    for t_val, _s_start, s_end, ev_idx in reversed(prep["t_slices"]):
        x_bar = r_wx_prefix[s_end - 1] / max(float(r_w_prefix[s_end - 1]), 1e-12)
        lt = math.log(max(t_val, T08_MIN_DURATION_HOURS))
        for ei in ev_idx:
            resids.append(x_desc[ei] - x_bar)
            ev_log_times.append(lt)

    r_mat = np.vstack(resids)
    lt_arr = np.asarray(ev_log_times, dtype=np.float64)
    violations: list[dict[str, Any]] = []
    max_abs_rho = 0.0
    p_thresh = 0.01 / max(len(feature_names), 1)

    for j, fname in enumerate(feature_names):
        col = r_mat[:, j]
        if float(np.std(col)) < 1e-10:
            continue
        rho, pval = pearsonr(col, lt_arr)
        if not math.isfinite(rho):
            continue
        max_abs_rho = max(max_abs_rho, abs(float(rho)))
        if pval < p_thresh and abs(float(rho)) >= 0.05:
            violations.append(
                {
                    "feature": fname,
                    "rho_log_time": round(float(rho), 4),
                    "p_value": float(f"{pval:.3e}"),
                }
            )
    violations.sort(key=lambda r: abs(r["rho_log_time"]), reverse=True)
    return {
        "n_residuals": int(len(lt_arr)),
        "bonferroni_p_threshold": float(f"{p_thresh:.3e}"),
        "n_flagged_covariates": len(violations),
        "max_abs_rho": round(max_abs_rho, 4),
        "top_violations": violations[:10],
    }


def predict_cox_survival_matrix(
    model: dict[str, Any], x: np.ndarray, times_hours: np.ndarray
) -> np.ndarray:
    """Evaluate Cox S(t | X) = exp(-H0(t) * exp(X @ beta)) on arbitrary horizon array."""
    beta = np.asarray(model["coefficients"], dtype=np.float64)
    risk = np.exp(np.clip(x @ beta, -25.0, 25.0))
    b_times = np.asarray(model["baseline_times"], dtype=np.float64)
    b_h0 = np.asarray(model["baseline_h0"], dtype=np.float64)

    h0_eval = np.zeros(len(times_hours), dtype=np.float64)
    if len(b_times) > 0:
        idx = np.searchsorted(b_times, times_hours, side="right") - 1
        pos = idx >= 0
        h0_eval[pos] = b_h0[idx[pos]]
    return np.exp(-risk[:, None] * h0_eval[None, :])


def _quantile_from_survival_curve(
    times_grid: np.ndarray, surv_mat: np.ndarray, q: float
) -> np.ndarray:
    """Return earliest t where 1 - S(t) >= q, or NaN if curve never reaches q."""
    cdf = 1.0 - surv_mat
    out = np.full(surv_mat.shape[0], math.nan, dtype=np.float64)
    for i in range(surv_mat.shape[0]):
        hits = np.flatnonzero(cdf[i] >= q)
        if len(hits) > 0:
            out[i] = float(times_grid[int(hits[0])])
    return out


def fit_competing_risk_cox(
    x: np.ndarray,
    durations: np.ndarray,
    cause_codes: np.ndarray,
    *,
    l2_alpha: float,
) -> dict[str, Any]:
    """Fit cause-specific Cox PH models for substantive (1) and competing causes (2..4)."""
    t0 = time.perf_counter()
    cause_models: dict[str, dict[str, Any]] = {}
    all_event_times_set: set[float] = set()

    for code in (1, 2, 3, 4):
        c_name = CAUSE_CODE_TO_NAME[code]
        ev_k = (cause_codes == code).astype(np.float64)
        n_ev = int(np.sum(ev_k))
        if n_ev < 5:
            cause_models[c_name] = {
                "cause_code": code,
                "active": False,
                "n_events": n_ev,
                "coefficients": [0.0] * x.shape[1],
                "baseline_times": [],
                "baseline_dh0": [],
            }
            continue
        c_mod = fit_cox_ph_model(x, durations, ev_k, l2_alpha=l2_alpha)
        c_mod["cause_code"] = code
        c_mod["active"] = True
        cause_models[c_name] = c_mod
        all_event_times_set.update(c_mod["baseline_times"])

    union_times = sorted(all_event_times_set)
    t_arr = np.asarray(union_times, dtype=np.float64)
    # Align discrete cause hazard increments onto common sorted union event grid
    dh0_by_cause: dict[str, list[float]] = {}
    for code in (1, 2, 3, 4):
        c_name = CAUSE_CODE_TO_NAME[code]
        c_mod = cause_models[c_name]
        aligned = np.zeros(len(union_times), dtype=np.float64)
        if c_mod["active"] and len(c_mod["baseline_times"]) > 0:
            bt = np.asarray(c_mod["baseline_times"], dtype=np.float64)
            bdh = np.asarray(c_mod["baseline_dh0"], dtype=np.float64)
            idx = np.searchsorted(t_arr, bt)
            aligned[idx] = bdh
        dh0_by_cause[c_name] = [round(float(v), 12) for v in aligned]
        # Strip redundant per-cause baseline arrays to keep bundle compact
        c_mod.pop("baseline_times", None)
        c_mod.pop("baseline_h0", None)
        c_mod.pop("baseline_dh0", None)

    return {
        "family": "competing_risk_cause_specific_cox",
        "l2_alpha": float(l2_alpha),
        "union_event_times": union_times,
        "dh0_by_cause": dh0_by_cause,
        "cause_models": cause_models,
        "train_time_seconds": round(time.perf_counter() - t0, 4),
    }


def predict_competing_risk_at_times(
    cr_model: dict[str, Any],
    x: np.ndarray,
    eval_times_hours: np.ndarray,
    *,
    batch_size: int = 256,
) -> dict[str, Any]:
    """Integrate coherent overall survival and cause-specific CIFs F_1..F_4."""
    union_t = np.asarray(cr_model["union_event_times"], dtype=np.float64)
    n = x.shape[0]
    m_eval = len(eval_times_hours)
    causes = [CAUSE_CODE_TO_NAME[c] for c in (1, 2, 3, 4)]

    s_out = np.ones((n, m_eval), dtype=np.float64)
    f_out = {c: np.zeros((n, m_eval), dtype=np.float64) for c in causes}
    if len(union_t) == 0:
        return {"s_overall": s_out, "cif_by_cause": f_out}

    dh0_mat = np.column_stack(
        [np.asarray(cr_model["dh0_by_cause"][c], dtype=np.float64) for c in causes]
    )  # (T_grid, 4)
    betas = np.column_stack(
        [
            np.asarray(cr_model["cause_models"][c]["coefficients"], dtype=np.float64)
            for c in causes
        ]
    )  # (D, 4)
    eval_idx = np.searchsorted(union_t, eval_times_hours, side="right") - 1
    valid_eval = eval_idx >= 0

    for start in range(0, n, batch_size):
        end = min(n, start + batch_size)
        xb = x[start:end]
        risk_b = np.exp(np.clip(xb @ betas, -20.0, 20.0))  # (B, 4)
        # Cause hazard jumps: shape (B, T_grid, 4)
        dh_b = risk_b[:, None, :] * dh0_mat[None, :, :]
        dh_tot = np.sum(dh_b, axis=2)  # (B, T_grid)

        h_cum = np.cumsum(dh_tot, axis=1)
        s_grid = np.exp(-h_cum)
        # S(t_{m-1}) before step m
        s_prev = np.ones_like(s_grid)
        s_prev[:, 1:] = s_grid[:, :-1]

        # Exact continuous-interval competing increment preserving S + sum F_k == 1
        step_exit = s_prev - s_grid
        safe_tot = np.where(dh_tot > 0.0, dh_tot, 1.0)
        frac_cause = np.where(dh_tot[:, :, None] > 0.0, dh_b / safe_tot[:, :, None], 0.0)
        df_b = step_exit[:, :, None] * frac_cause
        f_grid = np.cumsum(df_b, axis=1)  # (B, T_grid, 4)

        if np.any(valid_eval):
            idx_pos = eval_idx[valid_eval]
            s_out[start:end, valid_eval] = s_grid[:, idx_pos]
            for c_idx, cname in enumerate(causes):
                f_out[cname][start:end, valid_eval] = f_grid[:, idx_pos, c_idx]

    return {"s_overall": s_out, "cif_by_cause": f_out}


def fit_xgb_cox_model(
    x: np.ndarray,
    durations: np.ndarray,
    events: np.ndarray,
    *,
    params: dict[str, Any],
) -> tuple[xgb.XGBRegressor, dict[str, Any]]:
    """Fit XGBoost survival:cox + Breslow baseline cumulative hazard."""
    y_xgb = np.where(events > 0.5, durations, -durations)
    t0 = time.perf_counter()
    est = xgb.XGBRegressor(
        objective="survival:cox",
        eval_metric="cox-nloglik",
        tree_method="hist",
        nthread=4,
        random_state=T08_SEED,
        **params,
    )
    est.fit(x, y_xgb)
    fit_sec = time.perf_counter() - t0

    # Derive Breslow baseline cumulative hazard strictly from TRAIN predictions
    margins = np.clip(est.predict(x, output_margin=True), -25.0, 25.0)
    risk = np.exp(margins)
    order = np.argsort(-durations, kind="mergesort")
    d_desc = durations[order]
    e_desc = events[order] > 0.5
    r_desc = risk[order]
    r_cum = np.cumsum(r_desc)

    times_asc: list[float] = []
    dh0_asc: list[float] = []
    pos = len(d_desc) - 1
    while pos >= 0:
        t_val = d_desc[pos]
        start = pos
        while start > 0 and d_desc[start - 1] == t_val:
            start -= 1
        d_m = int(np.sum(e_desc[start : pos + 1]))
        if d_m > 0:
            r_m = float(r_cum[pos])
            times_asc.append(round(float(t_val), 6))
            dh0_asc.append(float(d_m / max(r_m, 1e-12)))
        pos = start - 1

    meta = {
        "family": "xgb_cox",
        "params": params,
        "baseline_times": times_asc,
        "baseline_h0": [round(float(v), 10) for v in np.cumsum(dh0_asc)],
        "train_time_seconds": round(fit_sec, 4),
    }
    return est, meta


def predict_xgb_cox_survival_matrix(
    est: xgb.XGBRegressor, meta: dict[str, Any], x: np.ndarray, times_hours: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    margins = np.clip(est.predict(x, output_margin=True), -25.0, 25.0)
    risk = np.exp(margins)
    b_times = np.asarray(meta["baseline_times"], dtype=np.float64)
    b_h0 = np.asarray(meta["baseline_h0"], dtype=np.float64)
    h0_eval = np.zeros(len(times_hours), dtype=np.float64)
    if len(b_times) > 0:
        idx = np.searchsorted(b_times, times_hours, side="right") - 1
        pos = idx >= 0
        h0_eval[pos] = b_h0[idx[pos]]
    return np.exp(-risk[:, None] * h0_eval[None, :]), margins


def _select_best_l2(
    train_data: LoadedSplitData,
    feat_idx: list[int],
    *,
    kind: Literal["lognormal", "weibull", "loglogistic", "cox_ph"],
    quick: bool,
) -> tuple[float, list[dict[str, Any]]]:
    sup_idx = np.flatnonzero(train_data.is_supported)
    x = train_data.x[np.ix_(sup_idx, feat_idx)]
    dur = np.maximum(train_data.observed_duration[sup_idx], T08_MIN_DURATION_HOURS)
    ev = train_data.event_observed[sup_idx].astype(np.float64)
    n_folds = 2 if quick else 5
    folds = _assign_group_folds(train_data.case_group_id[sup_idx], n_folds=n_folds)
    grid = (L2_GRID[1],) if quick else L2_GRID

    best_alpha = grid[0]
    best_cv = math.inf
    cv_records: list[dict[str, Any]] = []
    for alpha in grid:
        fold_losses: list[float] = []
        for f in range(n_folds):
            vm = folds == f
            tm = ~vm
            if not np.any(tm) or not np.any(vm) or np.sum(ev[vm]) < 5:
                continue
            if kind == "cox_ph":
                mod = fit_cox_ph_model(x[tm], dur[tm], ev[tm], l2_alpha=alpha)
                prep_v = _prepare_cox_sorted_groups(x[vm], dur[vm], ev[vm])
                val_nll, _ = _cox_efron_nll_and_grad(
                    np.asarray(mod["coefficients"], dtype=np.float64), prep_v, l2_alpha=0.0
                )
            else:
                mod = fit_aft_model(x[tm], dur[tm], ev[tm], family=kind, l2_alpha=alpha)
                theta_v = np.concatenate(
                    ([mod["intercept"], mod["log_sigma"]], np.asarray(mod["coefficients"]))
                )
                val_nll, _ = _aft_nll_and_grad(
                    theta_v,
                    x[vm],
                    np.log(dur[vm]),
                    ev[vm],
                    kind,
                    l2_alpha=0.0,
                )
            fold_losses.append(val_nll)
        mean_cv = float(np.mean(fold_losses)) if fold_losses else math.inf
        cv_records.append({"l2_alpha": alpha, "cv_val_nll": round(mean_cv, 6)})
        if mean_cv < best_cv:
            best_cv = mean_cv
            best_alpha = alpha
    return best_alpha, cv_records


def _select_and_fit_xgb_cox(
    train_data: LoadedSplitData, feat_idx: list[int], *, quick: bool
) -> tuple[xgb.XGBRegressor, dict[str, Any], list[dict[str, Any]]]:
    sup_idx = np.flatnonzero(train_data.is_supported)
    x = train_data.x[np.ix_(sup_idx, feat_idx)]
    dur = np.maximum(train_data.observed_duration[sup_idx], T08_MIN_DURATION_HOURS)
    ev = train_data.event_observed[sup_idx].astype(np.float64)
    n_folds = 2 if quick else 5
    folds = _assign_group_folds(train_data.case_group_id[sup_idx], n_folds=n_folds)
    grid = (
        (
            {
                "n_estimators": 25,
                "learning_rate": 0.08,
                "max_depth": 3,
                "min_child_weight": 5.0,
                "reg_lambda": 2.0,
                "subsample": 0.85,
                "colsample_bytree": 0.85,
            },
        )
        if quick
        else XGB_COX_GRID
    )
    best_params = grid[0]
    best_c = -math.inf
    cv_recs: list[dict[str, Any]] = []
    for params in grid:
        cs: list[float] = []
        for f in range(n_folds):
            vm = folds == f
            tm = ~vm
            if not np.any(tm) or not np.any(vm) or np.sum(ev[vm]) < 5:
                continue
            est_f, _ = fit_xgb_cox_model(x[tm], dur[tm], ev[tm], params=params)
            pred_t = -est_f.predict(x[vm], output_margin=True)
            c_v = compute_ipcw_c_index(
                dur[vm],
                ev[vm] > 0.5,
                np.where(ev[vm] > 0.5, 1.0, 0.0),
                pred_t,
                tau_hours=720.0,
            )
            if math.isfinite(c_v):
                cs.append(c_v)
        mean_c = float(np.mean(cs)) if cs else -math.inf
        cv_recs.append({"params": params, "cv_harrell_c_tau_720h": round(mean_c, 6)})
        if mean_c > best_c:
            best_c = mean_c
            best_params = params

    final_est, final_meta = fit_xgb_cox_model(x, dur, ev, params=best_params)
    return final_est, final_meta, cv_recs


def _evaluate_survival_on_val(
    val_data: LoadedSplitData,
    *,
    surv_horizons: np.ndarray,
    horizons: tuple[float, ...],
    pred_durations: np.ndarray,
    concordance_rank_hours: np.ndarray | None = None,
    q25: np.ndarray | None,
    q50: np.ndarray | None,
    q75: np.ndarray | None,
    train_prevalence_by_h: dict[float, float],
    inference_ms: float,
) -> dict[str, Any]:
    """Evaluate cause-specific survival predictions strictly on supported VAL rows."""
    sup = val_data.is_supported
    rank_arr = concordance_rank_hours if concordance_rank_hours is not None else pred_durations
    rank_m = compute_comprehensive_duration_metrics(
        val_data, rank_arr, supported_only_mask=sup, inference_ms=inference_ms
    )
    dur_m = compute_comprehensive_duration_metrics(
        val_data, pred_durations, supported_only_mask=sup, inference_ms=inference_ms
    )
    dur_m["uno_ipcw_c_index"] = rank_m["uno_ipcw_c_index"]
    dur_m["uno_ipcw_c_index_tau_720h"] = rank_m["uno_ipcw_c_index_tau_720h"]
    dur_m["uno_ipcw_c_index_tau_168h"] = rank_m["uno_ipcw_c_index_tau_168h"]
    dur_m["harrell_c_index"] = rank_m["harrell_c_index"]

    h_out: dict[str, Any] = {}
    brier_24_168: dict[float, float] = {}
    brier_all: dict[float, float] = {}
    probs_by_h: dict[float, np.ndarray] = {}
    sup_h_masks: dict[float, np.ndarray] = {}

    for col_j, h in enumerate(horizons):
        h_key = str(int(h))
        p_breach_all = np.clip(surv_horizons[:, col_j], 1e-9, 1.0 - 1e-9)
        hm = (
            sup
            & val_data.horizon_supported[h]
            & (val_data.horizon_breach_label[h] >= 0.0)
            & (val_data.horizon_ipcw_weight[h] > 0.0)
        )
        idx_h = np.flatnonzero(hm)
        if len(idx_h) < 20 or len(np.unique(val_data.horizon_breach_label[h][idx_h])) < 2:
            h_out[h_key] = {"supported": False, "n_eval": int(len(idx_h))}
            continue

        bm = compute_binary_horizon_metrics(
            val_data.horizon_breach_label[h][idx_h],
            p_breach_all[idx_h],
            val_data.horizon_ipcw_weight[h][idx_h],
            train_prevalence=train_prevalence_by_h[h],
        )
        h_out[h_key] = {"supported": True, **bm}
        probs_by_h[h] = p_breach_all
        sup_h_masks[h] = sup & val_data.horizon_supported[h]
        if h <= 168.0:
            brier_24_168[h] = bm["ipcw_brier_score"]
        brier_all[h] = bm["ipcw_brier_score"]

    mono = compute_horizon_monotonicity_violations(probs_by_h, sup_h_masks)
    q_diag: dict[str, Any] = {}
    if q25 is not None and q50 is not None and q75 is not None:
        idx_s = np.flatnonzero(sup)
        def_mask = np.isfinite(q25[idx_s]) & np.isfinite(q50[idx_s]) & np.isfinite(q75[idx_s])
        # Count crossing ONLY where adjacent quantiles are finite
        cross_25_50 = np.any(
            np.isfinite(q25[idx_s])
            & np.isfinite(q50[idx_s])
            & (q50[idx_s] < q25[idx_s] - 1e-6)
        )
        cross_50_75 = np.any(
            np.isfinite(q50[idx_s])
            & np.isfinite(q75[idx_s])
            & (q75[idx_s] < q50[idx_s] - 1e-6)
        )
        ev = val_data.event_observed[idx_s] & (val_data.ipcw_event_weight[idx_s] > 0.0)
        w = val_data.ipcw_event_weight[idx_s]
        d = val_data.observed_duration[idx_s]
        both_ev = ev & def_mask
        iqr_hit = (
            float(
                np.sum(
                    w[both_ev]
                    * (
                        (d[both_ev] >= q25[idx_s][both_ev])
                        & (d[both_ev] <= q75[idx_s][both_ev])
                    )
                )
                / np.sum(w[both_ev])
            )
            if np.any(both_ev)
            else math.nan
        )
        q_diag = {
            "calibration_status": "UNCALIBRATED_EXPERIMENTAL_PENDING_T10",
            "p25_available_rate": round(float(np.mean(np.isfinite(q25[idx_s]))), 6),
            "p50_available_rate": round(float(np.mean(np.isfinite(q50[idx_s]))), 6),
            "p75_available_rate": round(float(np.mean(np.isfinite(q75[idx_s]))), 6),
            "any_crossing_violation": bool(cross_25_50 or cross_50_75),
            "median_iqr_width_hours": (
                round(float(np.median(q75[idx_s][def_mask] - q25[idx_s][def_mask])), 4)
                if np.any(def_mask)
                else None
            ),
            "substantive_ipcw_iqr_hit_rate": (
                round(iqr_hit, 6) if math.isfinite(iqr_hit) else None
            ),
        }

    return {
        "duration_metrics": dur_m,
        "horizon_metrics": h_out,
        "ibs_24h_168h": compute_integrated_brier_score(brier_24_168),
        "ibs_all_supported": compute_integrated_brier_score(brier_all),
        "monotonicity": mono,
        "quantiles": q_diag,
    }


def _evaluate_competing_risk_on_val(
    cr_model: dict[str, Any],
    *,
    x_sub: np.ndarray,
    val_data: LoadedSplitData,
    km_admin_train: TrainOnlyCensoringCurve,
    horizons: tuple[float, ...],
    t0_offsets: np.ndarray | None = None,
) -> dict[str, Any]:
    """Evaluate competing-risk CIF calibration, probability conservation, and Wolbers C."""
    sup = val_data.is_supported
    idx_s = np.flatnonzero(sup)
    x_s = x_sub[idx_s]
    dense_grid = np.linspace(1.0, 720.0, 144)

    t_inf0 = time.perf_counter()
    if t0_offsets is None:
        pred_h = predict_competing_risk_at_times(cr_model, x_s, np.asarray(horizons))
        pred_dense = predict_competing_risk_at_times(cr_model, x_s, dense_grid)
        s_h = pred_h["s_overall"]
        f_h = pred_h["cif_by_cause"]
        s_dense = pred_dense["s_overall"]
        f_dense = pred_dense["cif_by_cause"]
    else:
        # Conditional survival from intake covariates at observed landmark t0
        t0_s = t0_offsets[idx_s]
        s_h = np.zeros((len(idx_s), len(horizons)), dtype=np.float64)
        f_h = {
            c: np.zeros((len(idx_s), len(horizons)), dtype=np.float64)
            for c in CAUSE_NAME_TO_CODE
            if c != "UNRESOLVED_OBSERVATION"
        }
        s_dense = np.zeros((len(idx_s), len(dense_grid)), dtype=np.float64)
        f_dense = {c: np.zeros_like(s_dense) for c in f_h}
        for t0_val in np.unique(t0_s):
            mask_t0 = t0_s == t0_val
            x_t0 = x_s[mask_t0]
            base_pred = predict_competing_risk_at_times(
                cr_model, x_t0, np.asarray([float(t0_val)])
            )
            s_t0 = np.maximum(base_pred["s_overall"][:, :1], 1e-8)
            h_pred = predict_competing_risk_at_times(
                cr_model, x_t0, float(t0_val) + np.asarray(horizons)
            )
            d_pred = predict_competing_risk_at_times(
                cr_model, x_t0, float(t0_val) + dense_grid
            )
            s_h[mask_t0] = np.clip(h_pred["s_overall"] / s_t0, 0.0, 1.0)
            s_dense[mask_t0] = np.clip(d_pred["s_overall"] / s_t0, 0.0, 1.0)
            for cname in f_h:
                f_t0 = base_pred["cif_by_cause"][cname][:, :1]
                f_h[cname][mask_t0] = np.clip(
                    (h_pred["cif_by_cause"][cname] - f_t0) / s_t0, 0.0, 1.0
                )
                f_dense[cname][mask_t0] = np.clip(
                    (d_pred["cif_by_cause"][cname] - f_t0) / s_t0, 0.0, 1.0
                )
    inf_ms = (time.perf_counter() - t_inf0) * 1000.0

    # 1. Exact probability consistency & conservation audit across dense 1..720h grid
    sum_f_dense = sum(f_dense.values())
    cons_err = np.max(np.abs((s_dense + sum_f_dense) - 1.0))
    surv_mono_viol = int(np.sum(np.diff(s_dense, axis=1) > 1e-10))
    cif_mono_viol = int(sum(np.sum(np.diff(arr, axis=1) < -1e-10) for arr in f_dense.values()))
    out_of_bounds = int(
        np.sum((s_dense < -1e-12) | (s_dense > 1.0 + 1e-12))
        + sum(np.sum((arr < -1e-12) | (arr > 1.0 + 1e-12)) for arr in f_dense.values())
    )

    # 2. Competing-risk CIF quantiles for SUBSTANTIVE_VERIFIED_RESOLUTION (never fabricated)
    f1_dense = f_dense["SUBSTANTIVE_VERIFIED_RESOLUTION"]
    cif_q: dict[str, Any] = {}
    for q in (0.25, 0.50, 0.75):
        q_vals = np.full(len(idx_s), math.nan, dtype=np.float64)
        for i in range(len(idx_s)):
            hits = np.flatnonzero(f1_dense[i] >= q)
            if len(hits) > 0:
                q_vals[i] = float(dense_grid[int(hits[0])])
        avail = float(np.mean(np.isfinite(q_vals)))
        cif_q[f"cif_p{int(q * 100)}_available_rate"] = round(avail, 6)
        cif_q[f"cif_p{int(q * 100)}_median_hours_when_defined"] = (
            round(float(np.nanmedian(q_vals)), 4) if np.any(np.isfinite(q_vals)) else None
        )

    # 3. Empirical VAL Aalen-Johansen calibration error & Unconditional CIF_1 Brier/AUROC
    d_s = val_data.observed_duration[idx_s]
    ev_s = val_data.event_observed[idx_s]
    comp_s = val_data.is_competing_risk[idx_s]
    causes_s = np.where(ev_s, 1, np.where(comp_s, 2, 0))
    val_aj = compute_aalen_johansen_cif(d_s, causes_s)

    cif_calib: dict[str, Any] = {}
    cif1_brier_24_168: dict[float, float] = {}
    for col_j, h in enumerate(horizons):
        h_key = str(int(h))
        h_sup_mask = val_data.horizon_supported[h][idx_s]
        if int(np.sum(h_sup_mask)) < 20:
            continue
        aj_eval = val_aj.eval_at(h) if h < 720.0 else None
        pred_f1 = f_h["SUBSTANTIVE_VERIFIED_RESOLUTION"][h_sup_mask, col_j]
        pred_f_comp = sum(
            f_h[c][h_sup_mask, col_j]
            for c in ("DUPLICATE_CLOSURE", "CITIZEN_WITHDRAWAL", "JURISDICTION_TRANSFER")
        )

        # Unconditional CIF IPCW weights: competing exits before h have known y_cif=0
        y_cif: list[float] = []
        w_cif: list[float] = []
        p_cif: list[float] = []
        for loc_k, orig_i in enumerate(idx_s):
            if not val_data.horizon_supported[h][orig_i]:
                continue
            obs_h = float(val_data.observed_duration[orig_i])
            ev_b = bool(val_data.event_observed[orig_i])
            comp_b = bool(val_data.is_competing_risk[orig_i])
            dom = str(val_data.domain_id[orig_i])
            t0_v = float(t0_offsets[orig_i]) if t0_offsets is not None else 0.0
            abs_obs = t0_v + obs_h
            abs_h = t0_v + h

            if ev_b and obs_h <= h:
                y_val = 1.0
                g_num_t = abs_obs
            elif comp_b and obs_h <= h:
                y_val = 0.0
                g_num_t = abs_obs
            elif obs_h > h:
                y_val = 0.0
                g_num_t = abs_h
            else:
                continue  # Administratively censored before h -> IPCW 0 weight

            _, g_t0, _ = (
                km_admin_train.eval_left_limit(dom, t0_v) if t0_v > 0 else (1.0, 1.0, 0)
            )
            _, g_eval, _ = km_admin_train.eval_left_limit(dom, g_num_t)
            g_cond = max(
                km_admin_train.g_floor, min(1.0, g_eval / max(g_t0, km_admin_train.g_floor))
            )
            y_cif.append(y_val)
            w_cif.append(1.0 / g_cond)
            p_cif.append(float(f_h["SUBSTANTIVE_VERIFIED_RESOLUTION"][loc_k, col_j]))

        y_arr = np.asarray(y_cif, dtype=np.float64)
        w_arr = np.asarray(w_cif, dtype=np.float64)
        p_arr = np.asarray(p_cif, dtype=np.float64)
        cif_bm = compute_binary_horizon_metrics(y_arr, p_arr, w_arr, train_prevalence=0.5)
        if h <= 168.0:
            cif1_brier_24_168[h] = cif_bm["ipcw_brier_score"]

        entry: dict[str, Any] = {
            "n_cif_eval": int(len(y_arr)),
            "mean_pred_cif_substantive": round(float(np.mean(pred_f1)), 6),
            "mean_pred_cif_competing": round(float(np.mean(pred_f_comp)), 6),
            "cif1_ipcw_brier": cif_bm["ipcw_brier_score"],
            "cif1_ipcw_auroc": cif_bm["ipcw_auroc"],
        }
        if aj_eval is not None:
            entry["val_empirical_aj_cif_substantive"] = aj_eval["cif_substantive"]
            entry["val_empirical_aj_cif_competing"] = aj_eval["cif_competing"]
            entry["cif_substantive_abs_error_vs_aj"] = round(
                abs(float(np.mean(pred_f1)) - float(aj_eval["cif_substantive"])), 6
            )
            entry["cif_competing_abs_error_vs_aj"] = round(
                abs(float(np.mean(pred_f_comp)) - float(aj_eval["cif_competing"])), 6
            )
        cif_calib[h_key] = entry

    # 4. Wolbers competing-risk C-index on F1(168h | X)
    idx_168 = horizons.index(168.0) if 168.0 in horizons else 0
    risk_168 = f_h["SUBSTANTIVE_VERIFIED_RESOLUTION"][:, idx_168]
    # Note: lower predicted 168h CIF corresponds to longer time -> pass -risk_168 as time proxy
    wolbers_num = 0.0
    wolbers_den = 0.0
    w_s = val_data.ipcw_event_weight[idx_s]
    for i in np.flatnonzero(ev_s & (w_s > 0.0)):
        t_i = float(d_s[i])
        if t_i > 720.0:
            continue
        comp_pair = (d_s > t_i) | (comp_s)
        comp_pair[i] = False
        if not np.any(comp_pair):
            continue
        r_i = float(risk_168[i])
        r_j = risk_168[comp_pair]
        conc = (r_i > r_j).astype(np.float64) + 0.5 * (r_i == r_j).astype(np.float64)
        wp = float(w_s[i]) ** 2
        wolbers_num += wp * float(np.sum(conc))
        wolbers_den += wp * float(np.sum(comp_pair))
    wolbers_c = float(wolbers_num / wolbers_den) if wolbers_den > 0 else math.nan

    return {
        "inference_time_ms": round(inf_ms, 3),
        "probability_consistency": {
            "max_conservation_error": float(f"{cons_err:.3e}"),
            "survival_monotonicity_violations": surv_mono_viol,
            "cif_monotonicity_violations": cif_mono_viol,
            "out_of_bounds_count": out_of_bounds,
        },
        "cif_quantiles": cif_q,
        "wolbers_competing_risk_c_index_tau_720h": (
            round(wolbers_c, 6) if math.isfinite(wolbers_c) else None
        ),
        "cif_ibs_24h_168h": compute_integrated_brier_score(cif1_brier_24_168),
        "horizons": cif_calib,
    }


def _evaluate_intake_conditional_on_checkpoint(
    *,
    intake_tf: LifecycleFeatureTransformer,
    intake_models: dict[str, Any],
    xgb_cox_est: xgb.XGBRegressor | None,
    baseline_dir: Path,
    cp_val_data: LoadedSplitData,
    km_admin_train: TrainOnlyCensoringCurve,
    train_prev_cp: dict[float, float],
    horizons: tuple[float, ...],
) -> dict[str, Any]:
    """Compare static intake conditional survival S(t0+u|X)/S(t0|X) on checkpoint_val."""
    cp_feat_t = pq.read_table(
        baseline_dir.parent / "features" / "checkpoint_val_features.parquet"
    )
    cp_case_ids = cp_feat_t["case_id"].to_pylist()
    intake_snaps = {
        r["case_id"]: r
        for r in pq.read_table(baseline_dir / "intake_snapshots.parquet").to_pylist()
        if r["split"] == "VAL"
    }
    raw_in = [extract_raw_mode_inputs(intake_snaps[cid], "intake") for cid in cp_case_ids]
    x_in_aligned, _ = intake_tf.transform_batch(raw_in, strict_input_only=True)
    full_in_idx = list(intake_tf.ablation_indices("full"))
    x_in_full = x_in_aligned[:, full_in_idx]
    assert cp_val_data.landmark_hours is not None
    t0_arr = cp_val_data.landmark_hours

    results: dict[str, Any] = {}
    for fam in ("lognormal", "weibull", "loglogistic", "cox_ph", "xgb_cox"):
        if fam not in intake_models:
            continue
        mod = intake_models[fam]
        n = len(t0_arr)
        s_rem = np.zeros((n, len(horizons)), dtype=np.float64)
        pred_rem_med = np.full(n, math.nan, dtype=np.float64)
        rank_rem = np.zeros(n, dtype=np.float64)
        rem_grid = np.linspace(1.0, 720.0, 144)

        t0_c = time.perf_counter()
        for i in range(n):
            ti = float(t0_arr[i])
            xi = x_in_full[i : i + 1]
            eval_pts = np.concatenate(([ti], ti + np.asarray(horizons), ti + rem_grid))
            if fam == "cox_ph":
                s_pts = predict_cox_survival_matrix(mod, xi, eval_pts)[0]
            elif fam == "xgb_cox":
                assert xgb_cox_est is not None
                s_pts, _ = predict_xgb_cox_survival_matrix(xgb_cox_est, mod, xi, eval_pts)
                s_pts = s_pts[0]
            else:
                s_pts = predict_aft_survival_matrix(mod, xi, eval_pts)[0]
            s_t0 = max(float(s_pts[0]), 1e-8)
            s_rem[i] = np.clip(s_pts[1 : 1 + len(horizons)] / s_t0, 0.0, 1.0)
            s_curve = np.clip(s_pts[1 + len(horizons) :] / s_t0, 0.0, 1.0)
            hits = np.flatnonzero((1.0 - s_curve) >= 0.5)
            if len(hits) > 0:
                pred_rem_med[i] = float(rem_grid[int(hits[0])])
            # Expected truncated residual mean on [0, 720h] gives smooth monotonic ranking
            rank_rem[i] = float(np.trapezoid(s_curve, rem_grid))
        inf_ms = (time.perf_counter() - t0_c) * 1000.0

        results[fam] = _evaluate_survival_on_val(
            cp_val_data,
            surv_horizons=s_rem,
            horizons=horizons,
            pred_durations=pred_rem_med,
            concordance_rank_hours=rank_rem,
            q25=None,
            q50=None,
            q75=None,
            train_prevalence_by_h=train_prev_cp,
            inference_ms=inf_ms,
        )

    if "competing_cox" in intake_models:
        results["competing_cox"] = _evaluate_competing_risk_on_val(
            intake_models["competing_cox"],
            x_sub=x_in_full,
            val_data=cp_val_data,
            km_admin_train=km_admin_train,
            horizons=horizons,
            t0_offsets=t0_arr,
        )
    return results


def _run_t08_stress_robustness(
    *,
    stress_root: Path,
    intake_tf: LifecycleFeatureTransformer,
    full_models: dict[str, Any],
    xgb_cox_est: xgb.XGBRegressor | None,
) -> dict[str, Any]:
    """Evaluate intake survival models across 4 independent stress cohorts."""
    if not stress_root.exists():
        return {"skipped": True}
    full_idx = list(intake_tf.ablation_indices("full"))
    out: dict[str, Any] = {}
    h_grid = np.asarray([24.0, 72.0, 168.0], dtype=np.float64)

    for scen in STRESS_SCENARIOS:
        s_dir = stress_root / scen
        if not (s_dir / "baseline_cases.parquet").exists():
            continue
        cases = pq.read_table(s_dir / "baseline_cases.parquet").to_pylist()
        snaps = pq.read_table(s_dir / "intake_snapshots.parquet").to_pylist()
        by_cid = {r["case_id"]: r for r in cases}
        km_s = fit_train_only_censoring_km(cases)

        raw_in = [extract_raw_mode_inputs(sn, "intake") for sn in snaps]
        x_s, diags = intake_tf.transform_batch(raw_in, strict_input_only=True)
        idx_s = np.flatnonzero([d.is_supported_for_prediction for d in diags])
        if len(idx_s) < 20:
            continue

        x_full = x_s[np.ix_(idx_s, full_idx)]
        d_arr = np.asarray(
            [float(by_cid[snaps[i]["case_id"]]["observed_duration_hours"]) for i in idx_s]
        )
        ev_arr = np.asarray(
            [bool(by_cid[snaps[i]["case_id"]]["event_observed"]) for i in idx_s]
        )
        w_arr = np.zeros(len(idx_s), dtype=np.float64)
        for k, i in enumerate(idx_s):
            if ev_arr[k]:
                gc, _, _ = km_s.eval_left_limit(
                    str(by_cid[snaps[i]["case_id"]]["domain_id"]), d_arr[k]
                )
                w_arr[k] = 1.0 / gc

        # 168h cause-specific targets on stress cohort
        y168: list[float] = []
        w168: list[float] = []
        k168: list[int] = []
        for k, i in enumerate(idx_s):
            c = by_cid[snaps[i]["case_id"]]
            obs_h = float(c["observed_duration_hours"])
            if ev_arr[k] and obs_h <= 168.0:
                yv = 0.0
                gc_t, _, _ = km_s.eval_left_limit(str(c["domain_id"]), obs_h)
            elif obs_h > 168.0:
                yv = 1.0
                gc_t, _, _ = km_s.eval_left_limit(str(c["domain_id"]), 168.0)
            else:
                continue
            y168.append(yv)
            w168.append(1.0 / gc_t)
            k168.append(k)
        y168_arr = np.asarray(y168, dtype=np.float64)
        w168_arr = np.asarray(w168, dtype=np.float64)
        k168_idx = np.asarray(k168, dtype=np.int64)

        scen_out: dict[str, Any] = {"n_supported_cases": int(len(idx_s))}
        for fam in ("weibull", "lognormal", "loglogistic", "cox_ph", "xgb_cox"):
            mod = full_models[fam]
            if fam == "cox_ph":
                s_m = predict_cox_survival_matrix(mod, x_full, h_grid)
                p_h = _quantile_from_survival_curve(
                    np.linspace(1.0, 720.0, 144),
                    predict_cox_survival_matrix(mod, x_full, np.linspace(1.0, 720.0, 144)),
                    0.5,
                )
                r_arr = np.exp(
                    -np.clip(
                        x_full @ np.asarray(mod["coefficients"], dtype=np.float64),
                        -20.0,
                        20.0,
                    )
                )
            elif fam == "xgb_cox":
                assert xgb_cox_est is not None
                s_m, margins_s = predict_xgb_cox_survival_matrix(
                    xgb_cox_est, mod, x_full, h_grid
                )
                p_h = _quantile_from_survival_curve(
                    np.linspace(1.0, 720.0, 144),
                    predict_xgb_cox_survival_matrix(
                        xgb_cox_est, mod, x_full, np.linspace(1.0, 720.0, 144)
                    )[0],
                    0.5,
                )
                r_arr = np.exp(-margins_s)
            else:
                s_m = predict_aft_survival_matrix(mod, x_full, h_grid)
                p_h = predict_aft_quantiles_hours(mod, x_full, (0.50,))[0.50]
                r_arr = p_h

            c_val = compute_ipcw_c_index(d_arr, ev_arr, w_arr, r_arr, tau_hours=720.0)
            evm = ev_arr & (w_arr > 0) & np.isfinite(p_h)
            mae = (
                float(np.sum(w_arr[evm] * np.abs(p_h[evm] - d_arr[evm])) / np.sum(w_arr[evm]))
                if np.any(evm)
                else math.nan
            )
            m_dict: dict[str, Any] = {
                "uno_c_tau_720h": round(c_val, 6) if math.isfinite(c_val) else None,
                "ipcw_mae_hours": round(mae, 2) if math.isfinite(mae) else None,
                "p50_available_rate": round(float(np.mean(np.isfinite(p_h))), 4),
            }
            if len(k168_idx) >= 20 and len(np.unique(y168_arr)) == 2:
                bm = compute_binary_horizon_metrics(
                    y168_arr, s_m[k168_idx, 2], w168_arr, train_prevalence=0.5
                )
                m_dict["auroc_168h"] = bm["ipcw_auroc"]
                m_dict["brier_168h"] = bm["ipcw_brier_score"]
            scen_out[fam] = m_dict
        out[scen] = scen_out
    return out


def _evaluate_subgroups_t08(
    val_data: LoadedSplitData,
    transformer: LifecycleFeatureTransformer,
    *,
    p_pred_by_fam: dict[str, np.ndarray],
    p_rank_by_fam: dict[str, np.ndarray],
    s168_by_fam: dict[str, np.ndarray],
    train_prev_168: float,
) -> dict[str, Any]:
    """Evaluate supported VAL subgroups + isolated synthetic safeguarding diagnostics."""
    names = transformer.feature_names
    sev_cols = [
        (c.replace("severity_tier__", ""), names.index(c))
        for c in names
        if c.startswith("severity_tier__")
    ]
    jur_cols = [
        (c.replace("jurisdiction_tier__", ""), names.index(c))
        for c in names
        if c.startswith("jurisdiction_tier__")
    ]
    pol_miss_idx = names.index("police_pendency_prior_is_missing")

    n = len(val_data.is_supported)
    sev_lbl = [max(sev_cols, key=lambda kv: float(val_data.x[i, kv[1]]))[0] for i in range(n)]
    jur_lbl = [max(jur_cols, key=lambda kv: float(val_data.x[i, kv[1]]))[0] for i in range(n)]
    pol_lbl = [
        "MISSING" if val_data.x[i, pol_miss_idx] >= 0.5 else "PRESENT" for i in range(n)
    ]

    h168_sup = val_data.horizon_supported[168.0]
    h168_lbl = val_data.horizon_breach_label[168.0]
    h168_w = val_data.horizon_ipcw_weight[168.0]

    def _score_mask(mask: np.ndarray) -> dict[str, Any]:
        out: dict[str, Any] = {"n_rows": int(np.sum(mask))}
        if out["n_rows"] < 20:
            return out
        hm = mask & h168_sup & (h168_lbl >= 0.0) & (h168_w > 0.0)
        idx_h = np.flatnonzero(hm)
        for fam in ("weibull", "cox_ph", "xgb_cox"):
            dm = compute_comprehensive_duration_metrics(
                val_data, p_pred_by_fam[fam], supported_only_mask=mask, inference_ms=0.0
            )
            rm = compute_comprehensive_duration_metrics(
                val_data, p_rank_by_fam[fam], supported_only_mask=mask, inference_ms=0.0
            )
            f_entry: dict[str, Any] = {
                "uno_c_tau_720h": rm["uno_ipcw_c_index_tau_720h"],
                "ipcw_mae_hours": dm["ipcw_mae_hours"],
            }
            if len(idx_h) >= 20 and len(np.unique(h168_lbl[idx_h])) == 2:
                bm = compute_binary_horizon_metrics(
                    h168_lbl[idx_h],
                    s168_by_fam[fam][idx_h],
                    h168_w[idx_h],
                    train_prevalence=train_prev_168,
                )
                f_entry["auroc_168h"] = bm["ipcw_auroc"]
                f_entry["brier_168h"] = bm["ipcw_brier_score"]
            out[fam] = f_entry
        return out

    sub_out: dict[str, Any] = {}
    for axis_name, labels in (
        ("domain_id", val_data.domain_id),
        ("severity_tier", sev_lbl),
        ("jurisdiction_tier", jur_lbl),
        ("police_prior", pol_lbl),
    ):
        ax_map: dict[str, Any] = {}
        for val_k in sorted(set(labels)):
            m = val_data.is_supported & np.asarray([x == val_k for x in labels], dtype=bool)
            if np.any(m):
                ax_map[val_k] = _score_mask(m)
        sub_out[axis_name] = ax_map

    iso_sg: dict[str, Any] = {}
    for sg_dom in ("CHILD_PROTECTION", "WOMEN_SAFETY"):
        m_sg = (~val_data.is_supported) & np.asarray(
            [d == sg_dom for d in val_data.domain_id], dtype=bool
        )
        if np.any(m_sg):
            sg_r = _score_mask(m_sg)
            sg_r["operational_status"] = "UNAVAILABLE_SAFEGUARDING_PENDING_T11"
            sg_r["validated"] = False
            iso_sg[sg_dom] = sg_r

    return {"supported": sub_out, "isolated_synthetic_safeguarding": iso_sg}


def _bootstrap_survival_vs_t06(
    val_data: LoadedSplitData,
    *,
    ridge_hours: np.ndarray,
    log168_probs: np.ndarray,
    cand_hours: np.ndarray,
    cand_168_probs: np.ndarray,
    n_boot: int,
) -> dict[str, Any]:
    from ml.resolution_prediction.nonlinear import compute_group_bootstrap_deltas

    return compute_group_bootstrap_deltas(
        val_data,
        base_pred_hours=ridge_hours,
        cand_pred_hours=cand_hours,
        horizon_hours=168.0,
        base_prob=log168_probs,
        cand_prob=cand_168_probs,
        n_boot=n_boot,
    )


def run_t08_survival_experiments(
    *,
    features_dir: Path,
    baselines_dir: Path,
    baseline_cases_path: Path,
    stress_dir: Path | None = None,
    output_dir: Path | None = None,
    quick: bool = False,
) -> dict[str, Any]:
    """Train and evaluate T08 survival and competing-risk models on TRAIN and VAL only."""
    manifest, intake_tf, cp_tf = verify_and_load_feature_artifacts(features_dir)
    out_dir = output_dir or (features_dir.parent / "t08_survival_models")
    out_dir.mkdir(parents=True, exist_ok=True)

    # Fit administrative-censoring KM strictly on TRAIN from baseline_cases
    all_cases = pq.read_table(baseline_cases_path).to_pylist()
    train_only_cases = [r for r in all_cases if r["split"] == "TRAIN"]
    km_admin_train = fit_train_only_censoring_km(train_only_cases)

    t06_bundles = {
        "intake": load_baseline_bundle_json(baselines_dir / "intake_baselines_v2_1_t06.json"),
        "checkpoint": load_baseline_bundle_json(
            baselines_dir / "checkpoint_baselines_v2_1_t06.json"
        ),
    }

    artifacts_index: list[dict[str, Any]] = []
    mode_reports: dict[str, Any] = {}
    intake_full_models: dict[str, Any] = {}
    intake_xgb_cox_est: xgb.XGBRegressor | None = None
    dense_grid = np.linspace(1.0, 720.0, 144)

    for mode, tf in (("intake", intake_tf), ("checkpoint", cp_tf)):
        train_data = _load_split_data(
            features_dir,
            mode=mode,  # type: ignore[arg-type]
            split_name="TRAIN",
            transformer=tf,
        )
        val_data = _load_split_data(
            features_dir,
            mode=mode,  # type: ignore[arg-type]
            split_name="VAL",
            transformer=tf,
        )
        t06_b = t06_bundles[mode]

        horizons = (
            tuple(h for h in CLOSURE_SLA_HORIZONS_HOURS if h <= 720.0)
            if mode == "intake"
            else CHECKPOINT_RESIDUAL_HORIZONS_HOURS
        )
        h_arr = np.asarray(horizons, dtype=np.float64)

        # Recover cause codes strictly for TRAIN rows from censor_aware_targets / features
        tr_t_pq = pq.read_table(features_dir / f"{mode}_train_targets.parquet")
        tr_outcomes = tr_t_pq["outcome_type"].to_pylist()
        tr_sup_idx = np.flatnonzero(train_data.is_supported)
        tr_x_all = train_data.x[tr_sup_idx]
        tr_dur = np.maximum(train_data.observed_duration[tr_sup_idx], T08_MIN_DURATION_HOURS)
        tr_ev = train_data.event_observed[tr_sup_idx].astype(np.float64)
        tr_causes = np.asarray(
            [CAUSE_NAME_TO_CODE[tr_outcomes[i]] for i in tr_sup_idx], dtype=np.int64
        )

        train_prev_by_h: dict[float, float] = {}
        for h in horizons:
            hm_tr = (
                train_data.is_supported
                & train_data.horizon_supported[h]
                & (train_data.horizon_breach_label[h] >= 0.0)
                & (train_data.horizon_ipcw_weight[h] > 0.0)
            )
            w_t = train_data.horizon_ipcw_weight[h][hm_tr]
            y_t = train_data.horizon_breach_label[h][hm_tr]
            w_sum_t = float(np.sum(w_t))
            train_prev_by_h[h] = float(np.sum(w_t * y_t) / w_sum_t) if w_sum_t > 0.0 else 0.5

        portable_bundle: dict[str, Any] = {
            "model_version": T08_MODEL_VERSION,
            "mode": mode,
            "source_config_hash": manifest["config_hash"],
            "transformer_sha256": manifest["artifacts"][f"{mode}_transformer.json"]["sha256"],
            "provenance": manifest["provenance"],
            "splits_loaded": ["TRAIN", "VAL"],
            "preserved_untouched_splits": list(T08_PRESERVED_UNTOUCHED_SPLITS),
            "cal_and_test_untouched": True,
            "train_population": {
                "n_supported": int(len(tr_sup_idx)),
                "outcome_counts": dict(Counter(tr_outcomes[i] for i in tr_sup_idx)),
            },
            "models": {},
        }

        cause_specific_eval: dict[str, dict[str, Any]] = {ab: {} for ab in ABLATION_NAMES}
        competing_eval: dict[str, Any] = {}
        val_pred_full: dict[str, np.ndarray] = {}
        val_rank_full: dict[str, np.ndarray] = {}
        val_s168_full: dict[str, np.ndarray] = {}
        boot_vs_t06: dict[str, Any] = {}
        mode_xgb_cox_est: xgb.XGBRegressor | None = None

        for ab_name, fam_list in TARGETED_ABLATIONS_BY_FAMILY.items():
            f_idx = list(tf.ablation_indices(ab_name))
            f_names = [tf.feature_names[j] for j in f_idx]
            x_tr_ab = tr_x_all[:, f_idx]
            x_val_ab = val_data.x[:, f_idx]
            portable_bundle["models"][ab_name] = {"feature_indices": f_idx}

            for fam in fam_list:
                if fam in ("lognormal", "weibull", "loglogistic"):
                    best_a, cv_r = _select_best_l2(train_data, f_idx, kind=fam, quick=quick)  # type: ignore[arg-type]
                    mod = fit_aft_model(x_tr_ab, tr_dur, tr_ev, family=fam, l2_alpha=best_a)  # type: ignore[arg-type]
                    mod["cv_scores"] = cv_r
                    portable_bundle["models"][ab_name][fam] = mod
                    t0_i = time.perf_counter()
                    s_h = predict_aft_survival_matrix(mod, x_val_ab, h_arr)
                    qs = predict_aft_quantiles_hours(mod, x_val_ab, (0.25, 0.50, 0.75))
                    inf_ms = (time.perf_counter() - t0_i) * 1000.0
                    cause_specific_eval[ab_name][fam] = _evaluate_survival_on_val(
                        val_data,
                        surv_horizons=s_h,
                        horizons=horizons,
                        pred_durations=qs[0.50],
                        q25=qs[0.25],
                        q50=qs[0.50],
                        q75=qs[0.75],
                        train_prevalence_by_h=train_prev_by_h,
                        inference_ms=inf_ms,
                    )
                    if ab_name == "full":
                        val_pred_full[fam] = qs[0.50]
                        val_rank_full[fam] = qs[0.50]
                        val_s168_full[fam] = s_h[:, horizons.index(168.0)]
                        if mode == "intake":
                            intake_full_models[fam] = mod

                elif fam == "cox_ph":
                    best_a, cv_r = _select_best_l2(
                        train_data, f_idx, kind="cox_ph", quick=quick
                    )
                    mod = fit_cox_ph_model(
                        x_tr_ab,
                        tr_dur,
                        tr_ev,
                        l2_alpha=best_a,
                        feature_names=f_names,
                        compute_schoenfeld=(ab_name == "full"),
                    )
                    mod["cv_scores"] = cv_r
                    portable_bundle["models"][ab_name][fam] = mod
                    t0_i = time.perf_counter()
                    s_h = predict_cox_survival_matrix(mod, x_val_ab, h_arr)
                    s_dense = predict_cox_survival_matrix(mod, x_val_ab, dense_grid)
                    q25 = _quantile_from_survival_curve(dense_grid, s_dense, 0.25)
                    q50 = _quantile_from_survival_curve(dense_grid, s_dense, 0.50)
                    q75 = _quantile_from_survival_curve(dense_grid, s_dense, 0.75)
                    rank_cox = np.exp(
                        -np.clip(
                            x_val_ab @ np.asarray(mod["coefficients"], dtype=np.float64),
                            -20.0,
                            20.0,
                        )
                    )
                    inf_ms = (time.perf_counter() - t0_i) * 1000.0
                    ev_r = _evaluate_survival_on_val(
                        val_data,
                        surv_horizons=s_h,
                        horizons=horizons,
                        pred_durations=q50,
                        concordance_rank_hours=rank_cox,
                        q25=q25,
                        q50=q50,
                        q75=q75,
                        train_prevalence_by_h=train_prev_by_h,
                        inference_ms=inf_ms,
                    )
                    ev_r["schoenfeld_ph_diagnostics"] = mod.get(
                        "schoenfeld_ph_diagnostics", {}
                    )
                    cause_specific_eval[ab_name][fam] = ev_r
                    if ab_name == "full":
                        val_pred_full[fam] = q50
                        val_rank_full[fam] = rank_cox
                        val_s168_full[fam] = s_h[:, horizons.index(168.0)]
                        if mode == "intake":
                            intake_full_models[fam] = mod

                elif fam == "xgb_cox":
                    est_xc, meta_xc, cv_xc = _select_and_fit_xgb_cox(
                        train_data, f_idx, quick=quick
                    )
                    meta_xc["cv_scores"] = cv_xc
                    xgb_path = out_dir / f"{mode}_{ab_name}_xgb_cox.json"
                    est_xc.save_model(xgb_path)
                    artifacts_index.append(
                        {
                            "name": xgb_path.name,
                            "sha256": _sha256_file(xgb_path),
                            "size_bytes": xgb_path.stat().st_size,
                            "format": "xgboost_native_json",
                        }
                    )
                    meta_xc["xgb_model_file"] = xgb_path.name
                    portable_bundle["models"][ab_name][fam] = meta_xc

                    t0_i = time.perf_counter()
                    s_h, margins_xc = predict_xgb_cox_survival_matrix(
                        est_xc, meta_xc, x_val_ab, h_arr
                    )
                    s_dense, _ = predict_xgb_cox_survival_matrix(
                        est_xc, meta_xc, x_val_ab, dense_grid
                    )
                    q25 = _quantile_from_survival_curve(dense_grid, s_dense, 0.25)
                    q50 = _quantile_from_survival_curve(dense_grid, s_dense, 0.50)
                    q75 = _quantile_from_survival_curve(dense_grid, s_dense, 0.75)
                    rank_xc = np.exp(-margins_xc)
                    inf_ms = (time.perf_counter() - t0_i) * 1000.0
                    cause_specific_eval[ab_name][fam] = _evaluate_survival_on_val(
                        val_data,
                        surv_horizons=s_h,
                        horizons=horizons,
                        pred_durations=q50,
                        concordance_rank_hours=rank_xc,
                        q25=q25,
                        q50=q50,
                        q75=q75,
                        train_prevalence_by_h=train_prev_by_h,
                        inference_ms=inf_ms,
                    )
                    if ab_name == "full":
                        mode_xgb_cox_est = est_xc
                        val_pred_full[fam] = q50
                        val_rank_full[fam] = rank_xc
                        val_s168_full[fam] = s_h[:, horizons.index(168.0)]
                        if mode == "intake":
                            intake_full_models[fam] = meta_xc
                            intake_xgb_cox_est = est_xc

                elif fam == "competing_cox":
                    cr_alpha = float(
                        portable_bundle["models"][ab_name]
                        .get("cox_ph", {})
                        .get("l2_alpha", 10.0)
                    )
                    cr_mod = fit_competing_risk_cox(
                        x_tr_ab, tr_dur, tr_causes, l2_alpha=cr_alpha
                    )
                    portable_bundle["models"][ab_name][fam] = cr_mod
                    competing_eval[ab_name] = _evaluate_competing_risk_on_val(
                        cr_mod,
                        x_sub=x_val_ab,
                        val_data=val_data,
                        km_admin_train=km_admin_train,
                        horizons=horizons,
                    )
                    if ab_name == "full" and mode == "intake":
                        intake_full_models[fam] = cr_mod

        # Save portable JSON bundle for this mode
        bundle_path = out_dir / f"{mode}_survival_v2_1_t08.json"
        bundle_raw = json.dumps(portable_bundle, indent=2, sort_keys=True) + "\n"
        bundle_path.write_text(bundle_raw, encoding="utf-8")
        artifacts_index.append(
            {
                "name": bundle_path.name,
                "sha256": _sha256_file(bundle_path),
                "size_bytes": bundle_path.stat().st_size,
                "format": "portable_survival_json",
            }
        )

        # Bootstrap comparisons on VAL vs T06 Ridge & Logistic (full)
        ridge_val_h = predict_linear_duration_hours(t06_b.ridge_models["full"], val_data.x)
        if "168" in t06_b.logistic_models["full"] and 168.0 in horizons:
            log168_val_p = predict_logistic_prob(
                t06_b.logistic_models["full"]["168"], val_data.x
            )
            n_boot = 25 if quick else 200
            for fam in ("weibull", "lognormal", "cox_ph", "xgb_cox"):
                b_res = _bootstrap_survival_vs_t06(
                    val_data,
                    ridge_hours=ridge_val_h,
                    log168_probs=log168_val_p,
                    cand_hours=val_rank_full[fam],
                    cand_168_probs=val_s168_full[fam],
                    n_boot=n_boot,
                )
                if fam in ("cox_ph", "xgb_cox") and not b_res.get("skipped", False):
                    # Keep rank Uno C delta; evaluate MAE delta strictly where p50 is defined
                    finite_mask = np.isfinite(val_pred_full[fam])
                    b_mae = _bootstrap_survival_vs_t06(
                        val_data,
                        ridge_hours=ridge_val_h,
                        log168_probs=log168_val_p,
                        cand_hours=np.where(finite_mask, val_pred_full[fam], ridge_val_h),
                        cand_168_probs=val_s168_full[fam],
                        n_boot=n_boot,
                    )
                    if "delta_ipcw_mae_hours" in b_mae:
                        b_res["delta_ipcw_mae_hours"] = b_mae["delta_ipcw_mae_hours"]
                boot_vs_t06[fam] = b_res

        subgroups_eval = _evaluate_subgroups_t08(
            val_data,
            tf,
            p_pred_by_fam=val_pred_full,
            p_rank_by_fam=val_rank_full,
            s168_by_fam=val_s168_full,
            train_prev_168=train_prev_by_h.get(168.0, 0.5),
        )

        mode_entry: dict[str, Any] = {
            "mode": mode,
            "supported_horizons": list(horizons),
            "unsupported_horizons": ["2160"] if mode == "intake" else [],
            "cause_specific_survival": cause_specific_eval,
            "competing_risk_models": competing_eval,
            "group_bootstrap_vs_t06_full": boot_vs_t06,
            "subgroups_and_safeguarding": subgroups_eval,
            "abstention_verification": {
                "abstained_val_rows": int(np.sum(~val_data.is_supported)),
                "operational_status": "UNAVAILABLE",
            },
        }
        if mode == "checkpoint":
            mode_entry["fixed_intake_conditional_on_checkpoint_val"] = (
                _evaluate_intake_conditional_on_checkpoint(
                    intake_tf=intake_tf,
                    intake_models=intake_full_models,
                    xgb_cox_est=intake_xgb_cox_est,
                    baseline_dir=baseline_cases_path.parent,
                    cp_val_data=val_data,
                    km_admin_train=km_admin_train,
                    train_prev_cp=train_prev_by_h,
                    horizons=horizons,
                )
            )
            _ = mode_xgb_cox_est  # preserved cleanly
        mode_reports[mode] = mode_entry

    stress_eval = (
        _run_t08_stress_robustness(
            stress_root=stress_dir,
            intake_tf=intake_tf,
            full_models=intake_full_models,
            xgb_cox_est=intake_xgb_cox_est,
        )
        if stress_dir is not None
        else {"skipped": True}
    )

    temporal_check = _run_t08_temporal_sensitivity_check(
        all_cases=all_cases,
        features_dir=features_dir,
        intake_tf=intake_tf,
    )

    dep_versions = {
        pkg: importlib.metadata.version(pkg)
        for pkg in ("numpy", "pyarrow", "pydantic", "scipy", "scikit-learn", "xgboost")
    }
    man_doc = {
        "model_version": T08_MODEL_VERSION,
        "seed": T08_SEED,
        "dependencies": dep_versions,
        "source_config_hash": manifest["config_hash"],
        "source_feature_manifest_sha256": _sha256_file(
            features_dir / "feature_matrix_manifest.json"
        ),
        "provenance": manifest["provenance"],
        "splits_loaded": ["TRAIN", "VAL"],
        "preserved_untouched_splits": list(T08_PRESERVED_UNTOUCHED_SPLITS),
        "cal_and_test_untouched": True,
        "serialization_policy": (
            "100% portable JSON coefficients/hazards + XGBoost native JSON; "
            "zero pickle or joblib files emitted."
        ),
        "artifacts": artifacts_index,
        "total_artifact_bytes": sum(a["size_bytes"] for a in artifacts_index),
    }
    raw_m = json.dumps(man_doc, sort_keys=True, separators=(",", ":")).encode("utf-8")
    man_doc["manifest_sha256"] = hashlib.sha256(raw_m).hexdigest()
    (out_dir / "t08_model_manifest.json").write_text(
        json.dumps(man_doc, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    eval_doc = {
        "model_version": T08_MODEL_VERSION,
        "splits_loaded": ["TRAIN", "VAL"],
        "preserved_untouched_splits": list(T08_PRESERVED_UNTOUCHED_SPLITS),
        "cal_and_test_untouched": True,
        "provenance": manifest["provenance"],
        "modes": mode_reports,
        "temporal_forward_chaining_check": temporal_check,
        "stress_scenario_robustness": stress_eval,
        "artifact_count": len(artifacts_index),
        "total_artifact_bytes": man_doc["total_artifact_bytes"],
    }
    (out_dir / "t08_val_evaluation_report.json").write_text(
        json.dumps(eval_doc, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return eval_doc


def _run_t08_temporal_sensitivity_check(
    *,
    all_cases: list[dict[str, Any]],
    features_dir: Path,
    intake_tf: LifecycleFeatureTransformer,
) -> dict[str, Any]:
    """Causal forward-chaining survival validation strictly inside TRAIN."""
    tr_data = _load_split_data(
        features_dir, mode="intake", split_name="TRAIN", transformer=intake_tf
    )
    case_map = {r["case_id"]: r for r in all_cases if r["split"] == "TRAIN"}
    case_ids = pq.read_table(features_dir / "intake_train_features.parquet")[
        "case_id"
    ].to_pylist()
    sup_idx = np.flatnonzero(tr_data.is_supported)
    if len(sup_idx) < 120:
        return {"skipped": True}

    cutoff = sorted(case_map[case_ids[i]]["registered_at"] for i in sup_idx)[
        int(0.60 * len(sup_idx))
    ]
    grp_max: dict[str, Any] = {}
    grp_min: dict[str, Any] = {}
    for i in sup_idx:
        gid = str(tr_data.case_group_id[i])
        rt = case_map[case_ids[i]]["registered_at"]
        grp_max[gid] = rt if gid not in grp_max or rt > grp_max[gid] else grp_max[gid]
        grp_min[gid] = rt if gid not in grp_min or rt < grp_min[gid] else grp_min[gid]

    early_i = [int(i) for i in sup_idx if grp_max[str(tr_data.case_group_id[i])] <= cutoff]
    fut_i = [int(i) for i in sup_idx if grp_min[str(tr_data.case_group_id[i])] > cutoff]
    if len(early_i) < 60 or len(fut_i) < 30:
        return {"skipped": True}

    e_dur = []
    e_ev = []
    for i in early_i:
        cr = case_map[case_ids[i]]
        max_el = max(
            T08_MIN_DURATION_HOURS, (cutoff - cr["registered_at"]).total_seconds() / 3600.0
        )
        orig = float(cr["observed_duration_hours"])
        if cr["observed_end_at"] <= cutoff:
            e_dur.append(orig)
            e_ev.append(1.0 if cr["event_observed"] else 0.0)
        else:
            e_dur.append(min(orig, max_el))
            e_ev.append(0.0)

    f_idx = list(intake_tf.ablation_indices("full"))
    x_e = tr_data.x[np.ix_(early_i, f_idx)]
    x_f = tr_data.x[np.ix_(fut_i, f_idx)]
    d_e = np.asarray(e_dur, dtype=np.float64)
    ev_e = np.asarray(e_ev, dtype=np.float64)
    f_arr = np.asarray(fut_i, dtype=np.int64)

    wb = fit_aft_model(x_e, d_e, ev_e, family="weibull", l2_alpha=10.0)
    cx = fit_cox_ph_model(x_e, d_e, ev_e, l2_alpha=10.0)
    p_wb = predict_aft_quantiles_hours(wb, x_f, (0.50,))[0.50]
    r_cx = np.exp(
        -np.clip(x_f @ np.asarray(cx["coefficients"], dtype=np.float64), -20.0, 20.0)
    )

    c_wb = compute_ipcw_c_index(
        tr_data.observed_duration[f_arr],
        tr_data.event_observed[f_arr],
        tr_data.ipcw_event_weight[f_arr],
        p_wb,
        tau_hours=720.0,
    )
    c_cx = compute_ipcw_c_index(
        tr_data.observed_duration[f_arr],
        tr_data.event_observed[f_arr],
        tr_data.ipcw_event_weight[f_arr],
        r_cx,
        tau_hours=720.0,
    )
    return {
        "cutoff_utc": cutoff.isoformat(),
        "n_early": len(early_i),
        "n_future": len(fut_i),
        "weibull_uno_c_tau_720h": round(c_wb, 6) if math.isfinite(c_wb) else None,
        "cox_ph_uno_c_tau_720h": round(c_cx, 6) if math.isfinite(c_cx) else None,
    }
