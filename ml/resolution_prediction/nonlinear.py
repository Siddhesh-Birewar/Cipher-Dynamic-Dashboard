from __future__ import annotations

import hashlib
import importlib.metadata
import json
import math
import time
from collections import Counter
from pathlib import Path
from typing import Any, Literal

import joblib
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
from ml.resolution_prediction.features import (
    CHECKPOINT_RESIDUAL_HORIZONS_HOURS,
    AblationNameLiteral,
    LifecycleFeatureTransformer,
    PredictionModeLiteral,
    _sha256_file,
    extract_raw_mode_inputs,
)
from ml.resolution_prediction.preprocessing import (
    CLOSURE_SLA_HORIZONS_HOURS,
    fit_train_only_censoring_km,
)
from ml.resolution_prediction.sla_targets import evaluate_sla_status
from pydantic import BaseModel, ConfigDict
from sklearn.ensemble import (
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
    RandomForestClassifier,
    RandomForestRegressor,
)

T07_MODEL_VERSION = "2.1.0-t07"
T07_TRAINING_SEED = 202607
T07_N_JOBS = 4
T07_ALLOWED_SPLITS: tuple[str, ...] = ("train", "val")
T07_PRESERVED_UNTOUCHED_SPLITS: tuple[str, ...] = ("CAL", "TEST")

ModelFamilyLiteral = Literal["rf", "hgb", "xgb"]
STAGE1_ABLATIONS: tuple[AblationNameLiteral, ...] = ("full", "no_geography")
STAGE2_ABLATIONS: tuple[AblationNameLiteral, ...] = (
    "no_severity",
    "no_pendency_priors",
    "minimal_taxonomy_only",
)
STRESS_SCENARIOS: tuple[str, ...] = (
    "baseline_non_informative",
    "heavy_tail_mixture",
    "missing_priors_stress",
    "surge_censoring_shift",
)

RF_GRID: tuple[dict[str, Any], ...] = (
    {"n_estimators": 120, "max_depth": 8, "min_samples_leaf": 15, "max_features": "sqrt"},
    {"n_estimators": 160, "max_depth": 12, "min_samples_leaf": 8, "max_features": "sqrt"},
    {"n_estimators": 160, "max_depth": 16, "min_samples_leaf": 5, "max_features": 0.5},
)
HGB_GRID: tuple[dict[str, Any], ...] = (
    {
        "max_iter": 100,
        "learning_rate": 0.05,
        "max_leaf_nodes": 15,
        "min_samples_leaf": 30,
        "l2_regularization": 1.0,
    },
    {
        "max_iter": 150,
        "learning_rate": 0.05,
        "max_leaf_nodes": 31,
        "min_samples_leaf": 20,
        "l2_regularization": 1.0,
    },
    {
        "max_iter": 150,
        "learning_rate": 0.08,
        "max_leaf_nodes": 31,
        "min_samples_leaf": 40,
        "l2_regularization": 5.0,
    },
)
XGB_GRID: tuple[dict[str, Any], ...] = (
    {
        "n_estimators": 120,
        "learning_rate": 0.05,
        "max_depth": 3,
        "min_child_weight": 15.0,
        "reg_lambda": 5.0,
        "subsample": 0.85,
        "colsample_bytree": 0.85,
    },
    {
        "n_estimators": 160,
        "learning_rate": 0.05,
        "max_depth": 4,
        "min_child_weight": 10.0,
        "reg_lambda": 5.0,
        "subsample": 0.85,
        "colsample_bytree": 0.85,
    },
    {
        "n_estimators": 160,
        "learning_rate": 0.08,
        "max_depth": 5,
        "min_child_weight": 20.0,
        "reg_lambda": 10.0,
        "subsample": 0.85,
        "colsample_bytree": 0.85,
    },
)
QUANTILE_GRID: tuple[dict[str, Any], ...] = (
    {
        "max_iter": 120,
        "learning_rate": 0.05,
        "max_leaf_nodes": 15,
        "min_samples_leaf": 30,
        "l2_regularization": 1.0,
    },
    {
        "max_iter": 160,
        "learning_rate": 0.05,
        "max_leaf_nodes": 31,
        "min_samples_leaf": 25,
        "l2_regularization": 2.0,
    },
)


class NonlinearArtifactError(ValueError):
    """Raised on invalid nonlinear model configuration, leakage, or artifact failure."""


class ModelArtifactRecord(BaseModel):
    """Manifest entry for one serialized T07 estimator."""

    model_config = ConfigDict(extra="forbid")

    artifact_id: str
    relative_path: str
    artifact_format: Literal["xgboost_native_json", "sklearn_research_joblib_non_app"]
    algorithm: str
    task: Literal["duration_log1p", "quantile_log1p", "horizon_breach"]
    mode: PredictionModeLiteral
    ablation: AblationNameLiteral
    horizon_hours: float | None = None
    quantile: float | None = None
    estimand: str
    hyperparameters: dict[str, Any]
    cv_metric_name: str
    cv_scores: list[dict[str, Any]]
    feature_indices: list[int]
    feature_count: int
    train_rows_used: int
    train_effective_sample_size: float
    train_time_seconds: float
    sha256: str
    size_bytes: int


def _grid_for(family: ModelFamilyLiteral, quick: bool) -> tuple[dict[str, Any], ...]:
    if quick:
        if family == "rf":
            return (
                {
                    "n_estimators": 25,
                    "max_depth": 8,
                    "min_samples_leaf": 10,
                    "max_features": "sqrt",
                },
            )
        if family == "hgb":
            return (
                {
                    "max_iter": 30,
                    "learning_rate": 0.08,
                    "max_leaf_nodes": 15,
                    "min_samples_leaf": 20,
                    "l2_regularization": 1.0,
                },
            )
        return (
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
    if family == "rf":
        return RF_GRID
    if family == "hgb":
        return HGB_GRID
    return XGB_GRID


def _build_regressor(family: ModelFamilyLiteral, params: dict[str, Any], seed: int) -> Any:
    if family == "rf":
        return RandomForestRegressor(**params, random_state=seed, n_jobs=T07_N_JOBS)
    if family == "hgb":
        return HistGradientBoostingRegressor(
            loss="squared_error",
            early_stopping=False,
            random_state=seed,
            **params,
        )
    return xgb.XGBRegressor(
        objective="reg:squarederror",
        tree_method="hist",
        nthread=T07_N_JOBS,
        random_state=seed,
        **params,
    )


def _build_classifier(family: ModelFamilyLiteral, params: dict[str, Any], seed: int) -> Any:
    if family == "rf":
        return RandomForestClassifier(**params, random_state=seed, n_jobs=T07_N_JOBS)
    if family == "hgb":
        return HistGradientBoostingClassifier(
            early_stopping=False,
            random_state=seed,
            **params,
        )
    return xgb.XGBClassifier(
        objective="binary:logistic",
        eval_metric="logloss",
        tree_method="hist",
        nthread=T07_N_JOBS,
        random_state=seed,
        **params,
    )


def _save_model_artifact(
    estimator: Any,
    family: str,
    target_dir: Path,
    stem: str,
) -> tuple[Path, str, str, int]:
    """Save XGBoost in native JSON and sklearn research estimators in joblib."""
    target_dir.mkdir(parents=True, exist_ok=True)
    if family == "xgb":
        path = target_dir / f"{stem}.json"
        estimator.save_model(path)
        fmt = "xgboost_native_json"
    else:
        path = target_dir / f"{stem}.joblib"
        joblib.dump(estimator, path, compress=3)
        fmt = "sklearn_research_joblib_non_app"
    return path, fmt, _sha256_file(path), int(path.stat().st_size)


def load_saved_nonlinear_model(path: Path, algorithm: str, task: str) -> Any:
    """Safely reload a saved T07 model (native JSON for XGBoost)."""
    if path.suffix == ".json" and algorithm == "xgb":
        model = xgb.XGBClassifier() if task == "horizon_breach" else xgb.XGBRegressor()
        model.load_model(path)
        return model
    if path.suffix == ".joblib":
        return joblib.load(path)
    raise NonlinearArtifactError(f"Unsupported model artifact format: {path}")


def _weighted_median(values: np.ndarray, weights: np.ndarray) -> float:
    order = np.argsort(values, kind="mergesort")
    v_s = values[order]
    w_s = weights[order]
    cum = np.cumsum(w_s)
    cutoff = 0.5 * float(cum[-1])
    idx = int(np.searchsorted(cum, cutoff, side="left"))
    return float(v_s[min(idx, len(v_s) - 1)])


def _effective_sample_size(weights: np.ndarray) -> float:
    w_sum = float(np.sum(weights))
    w_sq = float(np.sum(weights**2))
    if w_sq <= 0.0:
        return 0.0
    return round((w_sum * w_sum) / w_sq, 2)


def compute_comprehensive_duration_metrics(
    val_data: LoadedSplitData,
    pred_durations: np.ndarray,
    *,
    supported_only_mask: np.ndarray,
    inference_ms: float,
) -> dict[str, Any]:
    """Compute Section 10 censor-aware duration metrics strictly on supported VAL rows."""
    eval_mask = supported_only_mask & np.isfinite(pred_durations)
    d = val_data.observed_duration[eval_mask]
    ev = val_data.event_observed[eval_mask]
    w = val_data.ipcw_event_weight[eval_mask]
    p = np.maximum(0.0, pred_durations[eval_mask])

    uno_c = compute_ipcw_c_index(d, ev, w, p, tau_hours=None)
    uno_c_720 = compute_ipcw_c_index(d, ev, w, p, tau_hours=720.0)
    uno_c_168 = compute_ipcw_c_index(d, ev, w, p, tau_hours=168.0)
    harrell_c = compute_ipcw_c_index(d, ev, np.where(ev, 1.0, 0.0), p, tau_hours=None)

    ev_mask = ev & (w > 0.0)
    w_ev = w[ev_mask]
    w_sum = float(np.sum(w_ev))
    abs_err_h = np.abs(p[ev_mask] - d[ev_mask])
    log_err = np.abs(np.log1p(p[ev_mask]) - np.log1p(d[ev_mask]))

    mae_h = float(np.sum(w_ev * abs_err_h) / w_sum) if w_sum > 0 else math.nan
    medae_h = float(np.median(abs_err_h)) if len(abs_err_h) > 0 else math.nan
    w_medae_h = _weighted_median(abs_err_h, w_ev) if w_sum > 0 else math.nan
    log_mae = float(np.sum(w_ev * log_err) / w_sum) if w_sum > 0 else math.nan
    log_rmse = float(math.sqrt(np.sum(w_ev * (log_err**2)) / w_sum)) if w_sum > 0 else math.nan

    n_rows = int(np.sum(eval_mask))
    return {
        "n_supported_eval_rows": n_rows,
        "n_substantive_eval_events": int(np.sum(ev_mask)),
        "effective_sample_size": _effective_sample_size(w_ev),
        "uno_ipcw_c_index": round(uno_c, 6) if math.isfinite(uno_c) else None,
        "uno_ipcw_c_index_tau_720h": round(uno_c_720, 6) if math.isfinite(uno_c_720) else None,
        "uno_ipcw_c_index_tau_168h": round(uno_c_168, 6) if math.isfinite(uno_c_168) else None,
        "harrell_c_index": round(harrell_c, 6) if math.isfinite(harrell_c) else None,
        "ipcw_mae_hours": round(mae_h, 4) if math.isfinite(mae_h) else None,
        "unweighted_medae_hours": round(medae_h, 4) if math.isfinite(medae_h) else None,
        "ipcw_medae_hours": round(w_medae_h, 4) if math.isfinite(w_medae_h) else None,
        "ipcw_log1p_mae": round(log_mae, 6) if math.isfinite(log_mae) else None,
        "ipcw_log1p_rmse": round(log_rmse, 6) if math.isfinite(log_rmse) else None,
        "inference_time_ms": round(inference_ms, 3),
        "inference_ms_per_1k": round((inference_ms / max(n_rows, 1)) * 1000.0, 3),
    }


def compute_horizon_probability_diagnostics(
    y_true: np.ndarray, y_prob: np.ndarray, weights: np.ndarray
) -> dict[str, Any]:
    """Compute ESS, class counts, and probability quantiles for a horizon slice."""
    qs = np.quantile(y_prob, [0.0, 0.1, 0.5, 0.9, 1.0]) if len(y_prob) else [0.0] * 5
    return {
        "effective_sample_size": _effective_sample_size(weights),
        "positive_count": int(np.sum(y_true == 1.0)),
        "negative_count": int(np.sum(y_true == 0.0)),
        "prob_summary": {
            "min": round(float(qs[0]), 6),
            "p10": round(float(qs[1]), 6),
            "p50": round(float(qs[2]), 6),
            "p90": round(float(qs[3]), 6),
            "max": round(float(qs[4]), 6),
            "mean": round(float(np.mean(y_prob)), 6) if len(y_prob) else 0.0,
        },
    }


def compute_integrated_brier_score(
    horizon_briers: dict[float, float],
) -> float | None:
    """Compute normalized trapezoidal Integrated Brier Score across supported horizons."""
    pts = sorted((float(h), float(b)) for h, b in horizon_briers.items() if math.isfinite(b))
    if len(pts) < 2:
        return None
    times = np.asarray([p[0] for p in pts], dtype=np.float64)
    vals = np.asarray([p[1] for p in pts], dtype=np.float64)
    span = float(times[-1] - times[0])
    if span <= 0.0:
        return None
    ibs = float(np.trapezoid(vals, times) / span)
    return round(ibs, 6)


def compute_horizon_monotonicity_violations(
    probs_by_horizon: dict[float, np.ndarray],
    supported_by_horizon: dict[float, np.ndarray],
    *,
    tol: float = 1e-6,
) -> dict[str, Any]:
    """Measure S(t) monotonicity violations where P(not resolved by h1) < P(... by h2)."""
    hs = sorted(probs_by_horizon.keys())
    pair_stats: dict[str, Any] = {}
    any_row_mask: np.ndarray | None = None
    any_viol_mask: np.ndarray | None = None

    for idx in range(len(hs) - 1):
        h_early = hs[idx]
        h_late = hs[idx + 1]
        common = supported_by_horizon[h_early] & supported_by_horizon[h_late]
        n_common = int(np.sum(common))
        if n_common == 0:
            continue
        viol = (probs_by_horizon[h_early][common] + tol) < probs_by_horizon[h_late][common]
        n_viol = int(np.sum(viol))
        key = f"{int(h_early)}h_lt_{int(h_late)}h"
        pair_stats[key] = {
            "n_comparable": n_common,
            "violations": n_viol,
            "violation_rate": round(n_viol / n_common, 6),
        }
        full_viol = np.zeros_like(common, dtype=bool)
        full_viol[common] = viol
        if any_row_mask is None:
            any_row_mask = common.copy()
            any_viol_mask = full_viol
        else:
            any_row_mask |= common
            assert any_viol_mask is not None
            any_viol_mask |= full_viol

    total_rows = int(np.sum(any_row_mask)) if any_row_mask is not None else 0
    total_viol = int(np.sum(any_viol_mask)) if any_viol_mask is not None else 0
    return {
        "n_evaluated_rows": total_rows,
        "any_pair_violations": total_viol,
        "any_pair_violation_rate": round(total_viol / total_rows, 6) if total_rows else 0.0,
        "pairwise": pair_stats,
    }


def compute_quantile_diagnostics(
    val_data: LoadedSplitData,
    q25_hours: np.ndarray,
    q50_hours: np.ndarray,
    q75_hours: np.ndarray,
    *,
    supported_mask: np.ndarray,
) -> dict[str, Any]:
    """Evaluate uncalibrated quantile width, crossing, and censor-aware plausibility."""
    idx = np.flatnonzero(supported_mask)
    p25 = q25_hours[idx]
    p50 = q50_hours[idx]
    p75 = q75_hours[idx]

    cross_25_50 = p50 < p25
    cross_50_75 = p75 < p50
    any_cross = cross_25_50 | cross_50_75

    # Non-crossing sorted intervals for width reporting (raw crossings still logged above)
    stacked = np.sort(np.column_stack([p25, p50, p75]), axis=1)
    width_h = stacked[:, 2] - stacked[:, 0]
    width_log = np.log1p(stacked[:, 2]) - np.log1p(stacked[:, 0])

    # Censor-aware evaluation: IPCW coverage ONLY on substantive resolutions (explicit caveat)
    ev = val_data.event_observed[idx]
    w = val_data.ipcw_event_weight[idx]
    d = val_data.observed_duration[idx]
    ev_m = ev & (w > 0.0)
    w_ev = w[ev_m]
    in_iqr = (d[ev_m] >= stacked[ev_m, 0]) & (d[ev_m] <= stacked[ev_m, 2])
    below_p50 = d[ev_m] <= stacked[ev_m, 1]
    w_sum = float(np.sum(w_ev))
    ipcw_iqr_hit = float(np.sum(w_ev * in_iqr) / w_sum) if w_sum > 0 else math.nan
    ipcw_below_p50 = float(np.sum(w_ev * below_p50) / w_sum) if w_sum > 0 else math.nan

    # Right-censored admin rows where C > p75 prove true T > p75 (lower-bound miss check)
    admin_cens = (~ev) & (~val_data.is_competing_risk[idx])
    n_cens = int(np.sum(admin_cens))
    cens_exceed_p75 = (
        float(np.mean(d[admin_cens] > stacked[admin_cens, 2])) if n_cens > 0 else math.nan
    )

    return {
        "calibration_status": "UNCALIBRATED_EXPERIMENTAL_PENDING_T10",
        "estimand": "Conditional quantiles Q_q(log1p(T) | X, J=substantive_resolution)",
        "n_supported_val_rows": int(len(idx)),
        "raw_crossing_25_50_rate": round(float(np.mean(cross_25_50)), 6),
        "raw_crossing_50_75_rate": round(float(np.mean(cross_50_75)), 6),
        "raw_any_crossing_rate": round(float(np.mean(any_cross)), 6),
        "mean_iqr_width_hours": round(float(np.mean(width_h)), 4),
        "median_iqr_width_hours": round(float(np.median(width_h)), 4),
        "mean_log1p_width": round(float(np.mean(width_log)), 6),
        "substantive_ipcw_iqr_hit_rate": (
            round(ipcw_iqr_hit, 6) if math.isfinite(ipcw_iqr_hit) else None
        ),
        "substantive_ipcw_below_p50_rate": (
            round(ipcw_below_p50, 6) if math.isfinite(ipcw_below_p50) else None
        ),
        "admin_censored_count": n_cens,
        "admin_censored_c_gt_p75_rate": (
            round(cens_exceed_p75, 6) if math.isfinite(cens_exceed_p75) else None
        ),
    }


def _select_and_fit_regressor(
    train_data: LoadedSplitData,
    transformer: LifecycleFeatureTransformer,
    *,
    family: ModelFamilyLiteral,
    ablation: AblationNameLiteral,
    quick: bool,
) -> tuple[Any, dict[str, Any], list[dict[str, Any]], float, int, float, list[int]]:
    mask = (
        train_data.is_supported
        & train_data.event_observed
        & (train_data.ipcw_event_weight > 0)
    )
    idx_rows = np.flatnonzero(mask)
    feat_idx = list(transformer.ablation_indices(ablation))
    x = train_data.x[np.ix_(idx_rows, feat_idx)]
    y = np.log1p(train_data.observed_duration[idx_rows])
    w = train_data.ipcw_event_weight[idx_rows]
    n_folds = 2 if quick else 5
    folds = _assign_group_folds(train_data.case_group_id[idx_rows], n_folds=n_folds)

    grid = _grid_for(family, quick)
    cv_records: list[dict[str, Any]] = []
    best_params = grid[0]
    best_cv = math.inf

    for params in grid:
        sq_err = 0.0
        w_tot = 0.0
        for f in range(n_folds):
            vm = folds == f
            tm = ~vm
            if not np.any(tm) or not np.any(vm):
                continue
            est_f = _build_regressor(family, params, T07_TRAINING_SEED + f)
            est_f.fit(x[tm], y[tm], sample_weight=w[tm])
            pf = est_f.predict(x[vm])
            sq_err += float(np.sum(w[vm] * (pf - y[vm]) ** 2))
            w_tot += float(np.sum(w[vm]))
        cv_mse = sq_err / w_tot if w_tot > 0 else math.inf
        cv_records.append({"params": params, "cv_ipcw_log1p_mse": round(cv_mse, 6)})
        if cv_mse < best_cv:
            best_cv = cv_mse
            best_params = params

    t0_s = time.perf_counter()
    final_est = _build_regressor(family, best_params, T07_TRAINING_SEED)
    final_est.fit(x, y, sample_weight=w)
    train_sec = time.perf_counter() - t0_s
    return (
        final_est,
        best_params,
        cv_records,
        train_sec,
        int(len(idx_rows)),
        _effective_sample_size(w),
        feat_idx,
    )


def _select_and_fit_classifier(
    train_data: LoadedSplitData,
    transformer: LifecycleFeatureTransformer,
    *,
    family: ModelFamilyLiteral,
    ablation: AblationNameLiteral,
    horizon_hours: float,
    quick: bool,
) -> tuple[Any, dict[str, Any], list[dict[str, Any]], float, int, float, float, list[int]]:
    h_sup = train_data.horizon_supported[horizon_hours]
    h_lbl = train_data.horizon_breach_label[horizon_hours]
    h_w = train_data.horizon_ipcw_weight[horizon_hours]
    mask = train_data.is_supported & h_sup & (h_lbl >= 0.0) & (h_w > 0.0)
    idx_rows = np.flatnonzero(mask)
    y = h_lbl[idx_rows].astype(np.int64)
    w = h_w[idx_rows]
    feat_idx = list(transformer.ablation_indices(ablation))
    x = train_data.x[np.ix_(idx_rows, feat_idx)]
    n_folds = 2 if quick else 5
    folds = _assign_group_folds(train_data.case_group_id[idx_rows], n_folds=n_folds)

    grid = _grid_for(family, quick)
    cv_records: list[dict[str, Any]] = []
    best_params = grid[0]
    best_cv = math.inf

    for params in grid:
        ll_sum = 0.0
        w_tot = 0.0
        for f in range(n_folds):
            vm = folds == f
            tm = ~vm
            if not np.any(tm) or not np.any(vm) or len(np.unique(y[tm])) < 2:
                continue
            est_f = _build_classifier(family, params, T07_TRAINING_SEED + f)
            est_f.fit(x[tm], y[tm], sample_weight=w[tm])
            pf = np.clip(est_f.predict_proba(x[vm])[:, 1], 1e-9, 1.0 - 1e-9)
            ll_sum += float(
                -np.sum(w[vm] * (y[vm] * np.log(pf) + (1 - y[vm]) * np.log(1.0 - pf)))
            )
            w_tot += float(np.sum(w[vm]))
        cv_ll = ll_sum / w_tot if w_tot > 0 else math.inf
        cv_records.append({"params": params, "cv_ipcw_log_loss": round(cv_ll, 6)})
        if cv_ll < best_cv:
            best_cv = cv_ll
            best_params = params

    t0_s = time.perf_counter()
    final_est = _build_classifier(family, best_params, T07_TRAINING_SEED)
    final_est.fit(x, y, sample_weight=w)
    train_sec = time.perf_counter() - t0_s
    train_prev = float(np.sum(w * y) / np.sum(w))
    return (
        final_est,
        best_params,
        cv_records,
        train_sec,
        int(len(idx_rows)),
        _effective_sample_size(w),
        train_prev,
        feat_idx,
    )


def _select_and_fit_quantile_hgb(
    train_data: LoadedSplitData,
    transformer: LifecycleFeatureTransformer,
    *,
    ablation: AblationNameLiteral,
    quick: bool,
) -> tuple[
    dict[float, HistGradientBoostingRegressor],
    dict[str, Any],
    list[dict[str, Any]],
    float,
    int,
    float,
    list[int],
]:
    mask = (
        train_data.is_supported
        & train_data.event_observed
        & (train_data.ipcw_event_weight > 0)
    )
    idx_rows = np.flatnonzero(mask)
    feat_idx = list(transformer.ablation_indices(ablation))
    x = train_data.x[np.ix_(idx_rows, feat_idx)]
    y = np.log1p(train_data.observed_duration[idx_rows])
    w = train_data.ipcw_event_weight[idx_rows]
    n_folds = 2 if quick else 5
    folds = _assign_group_folds(train_data.case_group_id[idx_rows], n_folds=n_folds)

    grid = (
        (
            {
                "max_iter": 30,
                "learning_rate": 0.08,
                "max_leaf_nodes": 15,
                "min_samples_leaf": 20,
                "l2_regularization": 1.0,
            },
        )
        if quick
        else QUANTILE_GRID
    )
    cv_records: list[dict[str, Any]] = []
    best_params = grid[0]
    best_cv = math.inf

    for params in grid:
        abs_err = 0.0
        w_tot = 0.0
        for f in range(n_folds):
            vm = folds == f
            tm = ~vm
            if not np.any(tm) or not np.any(vm):
                continue
            est_f = HistGradientBoostingRegressor(
                loss="quantile",
                quantile=0.50,
                early_stopping=False,
                random_state=T07_TRAINING_SEED + f,
                **params,
            )
            est_f.fit(x[tm], y[tm], sample_weight=w[tm])
            pf = est_f.predict(x[vm])
            abs_err += float(np.sum(w[vm] * np.abs(pf - y[vm])))
            w_tot += float(np.sum(w[vm]))
        cv_mae = abs_err / w_tot if w_tot > 0 else math.inf
        cv_records.append({"params": params, "cv_ipcw_p50_log1p_mae": round(cv_mae, 6)})
        if cv_mae < best_cv:
            best_cv = cv_mae
            best_params = params

    t0_s = time.perf_counter()
    models: dict[float, HistGradientBoostingRegressor] = {}
    for q in (0.25, 0.50, 0.75):
        mod = HistGradientBoostingRegressor(
            loss="quantile",
            quantile=q,
            early_stopping=False,
            random_state=T07_TRAINING_SEED,
            **best_params,
        )
        mod.fit(x, y, sample_weight=w)
        models[q] = mod
    train_sec = time.perf_counter() - t0_s
    return (
        models,
        best_params,
        cv_records,
        train_sec,
        int(len(idx_rows)),
        _effective_sample_size(w),
        feat_idx,
    )


def compute_group_bootstrap_deltas(
    val_data: LoadedSplitData,
    *,
    base_pred_hours: np.ndarray,
    cand_pred_hours: np.ndarray,
    horizon_hours: float,
    base_prob: np.ndarray,
    cand_prob: np.ndarray,
    n_boot: int = 200,
) -> dict[str, Any]:
    """Cluster bootstrap (by case_group_id) 95% CIs comparing candidate vs T06 on VAL."""
    rng = np.random.default_rng(T07_TRAINING_SEED)
    sup_idx = np.flatnonzero(val_data.is_supported)
    grp_to_rows: dict[str, list[int]] = {}
    for i in sup_idx:
        gid = str(val_data.case_group_id[i])
        grp_to_rows.setdefault(gid, []).append(int(i))
    groups = [np.asarray(v, dtype=np.int64) for v in grp_to_rows.values()]
    n_grp = len(groups)
    if n_grp < 10:
        return {"n_clusters": n_grp, "skipped": True}

    h_sup = val_data.horizon_supported[horizon_hours]
    h_lbl = val_data.horizon_breach_label[horizon_hours]
    h_w = val_data.horizon_ipcw_weight[horizon_hours]

    dc_list: list[float] = []
    dmae_list: list[float] = []
    dauc_list: list[float] = []
    dbrier_list: list[float] = []

    for _ in range(n_boot):
        sampled = rng.integers(0, n_grp, size=n_grp)
        b_idx = np.concatenate([groups[g] for g in sampled])

        d_b = val_data.observed_duration[b_idx]
        ev_b = val_data.event_observed[b_idx]
        w_b = val_data.ipcw_event_weight[b_idx]
        c_base = compute_ipcw_c_index(d_b, ev_b, w_b, base_pred_hours[b_idx], tau_hours=720.0)
        c_cand = compute_ipcw_c_index(d_b, ev_b, w_b, cand_pred_hours[b_idx], tau_hours=720.0)
        if math.isfinite(c_base) and math.isfinite(c_cand):
            dc_list.append(c_cand - c_base)

        ev_m = ev_b & (w_b > 0.0)
        if np.any(ev_m):
            w_ev = w_b[ev_m]
            w_sum = float(np.sum(w_ev))
            mae_base = float(
                np.sum(w_ev * np.abs(base_pred_hours[b_idx][ev_m] - d_b[ev_m])) / w_sum
            )
            mae_cand = float(
                np.sum(w_ev * np.abs(cand_pred_hours[b_idx][ev_m] - d_b[ev_m])) / w_sum
            )
            dmae_list.append(mae_cand - mae_base)

        hm = h_sup[b_idx] & (h_lbl[b_idx] >= 0.0) & (h_w[b_idx] > 0.0)
        if np.sum(hm) >= 20:
            hb_idx = b_idx[hm]
            yh = h_lbl[hb_idx]
            wh = h_w[hb_idx]
            m_b = compute_binary_horizon_metrics(
                yh, base_prob[hb_idx], wh, train_prevalence=0.5
            )
            m_c = compute_binary_horizon_metrics(
                yh, cand_prob[hb_idx], wh, train_prevalence=0.5
            )
            if math.isfinite(m_b["ipcw_auroc"]) and math.isfinite(m_c["ipcw_auroc"]):
                dauc_list.append(m_c["ipcw_auroc"] - m_b["ipcw_auroc"])
                dbrier_list.append(m_c["ipcw_brier_score"] - m_b["ipcw_brier_score"])

    def _ci(vals: list[float]) -> dict[str, float | None]:
        if not vals:
            return {"mean": None, "ci_lower_95": None, "ci_upper_95": None}
        q = np.quantile(vals, [0.025, 0.5, 0.975])
        return {
            "mean": round(float(np.mean(vals)), 6),
            "median": round(float(q[1]), 6),
            "ci_lower_95": round(float(q[0]), 6),
            "ci_upper_95": round(float(q[2]), 6),
        }

    return {
        "n_boot": n_boot,
        "n_clusters": n_grp,
        "delta_uno_c_tau_720h": _ci(dc_list),
        "delta_ipcw_mae_hours": _ci(dmae_list),
        f"delta_auroc_{int(horizon_hours)}h": _ci(dauc_list),
        f"delta_brier_{int(horizon_hours)}h": _ci(dbrier_list),
    }


def _recover_val_subgroup_labels(
    val_data: LoadedSplitData, transformer: LifecycleFeatureTransformer
) -> dict[str, list[str]]:
    """Recover severity, jurisdiction_tier, prior missingness deterministically from X."""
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
    rec_miss_idx = names.index("recovery_rate_prior_is_missing")

    n = len(val_data.is_supported)
    sev_labels: list[str] = []
    jur_labels: list[str] = []
    pol_labels: list[str] = []
    rec_labels: list[str] = []
    lm_labels: list[str] = []

    for i in range(n):
        row_x = val_data.x[i]
        sev_labels.append(max(sev_cols, key=lambda kv: float(row_x[kv[1]]))[0])
        jur_labels.append(max(jur_cols, key=lambda kv: float(row_x[kv[1]]))[0])
        pol_labels.append("MISSING" if row_x[pol_miss_idx] >= 0.5 else "PRESENT")
        rec_labels.append("MISSING" if row_x[rec_miss_idx] >= 0.5 else "PRESENT")
        if val_data.landmark_hours is not None:
            lm_labels.append(f"{int(val_data.landmark_hours[i])}h")
        else:
            lm_labels.append("INTAKE_T0")

    return {
        "domain_id": val_data.domain_id,
        "severity_tier": sev_labels,
        "jurisdiction_tier": jur_labels,
        "police_prior": pol_labels,
        "recovery_prior": rec_labels,
        "landmark": lm_labels,
    }


def evaluate_val_subgroups_and_safeguarding(
    val_data: LoadedSplitData,
    transformer: LifecycleFeatureTransformer,
    *,
    pred_hours_by_model: dict[str, np.ndarray],
    pred_prob168_by_model: dict[str, np.ndarray],
    train_prev_168: float,
) -> dict[str, Any]:
    """Evaluate VAL subgroups (supported) + isolated synthetic safeguarding diagnostics."""
    subgroups = _recover_val_subgroup_labels(val_data, transformer)
    h168_sup = val_data.horizon_supported[168.0]
    h168_lbl = val_data.horizon_breach_label[168.0]
    h168_w = val_data.horizon_ipcw_weight[168.0]

    def _eval_mask(row_mask: np.ndarray) -> dict[str, Any]:
        n_rows = int(np.sum(row_mask))
        res: dict[str, Any] = {"n_rows": n_rows}
        if n_rows < 20:
            res["note"] = "SMALL_SUBGROUP_UNDER_20"
            return res

        ev_cnt = int(
            np.sum(row_mask & val_data.event_observed & (val_data.ipcw_event_weight > 0))
        )
        if ev_cnt >= 10:
            dur_out: dict[str, Any] = {}
            for m_name, p_arr in pred_hours_by_model.items():
                m_dur = compute_comprehensive_duration_metrics(
                    val_data, p_arr, supported_only_mask=row_mask, inference_ms=0.0
                )
                dur_out[m_name] = {
                    "uno_c_tau_720h": m_dur["uno_ipcw_c_index_tau_720h"],
                    "ipcw_mae_hours": m_dur["ipcw_mae_hours"],
                    "ipcw_log1p_mae": m_dur["ipcw_log1p_mae"],
                }
            res["duration"] = dur_out

        hm = row_mask & h168_sup & (h168_lbl >= 0.0) & (h168_w > 0.0)
        idx_h = np.flatnonzero(hm)
        if len(idx_h) >= 20 and len(np.unique(h168_lbl[idx_h])) == 2:
            clf_out: dict[str, Any] = {}
            for m_name, pr_arr in pred_prob168_by_model.items():
                bm = compute_binary_horizon_metrics(
                    h168_lbl[idx_h],
                    pr_arr[idx_h],
                    h168_w[idx_h],
                    train_prevalence=train_prev_168,
                )
                clf_out[m_name] = {
                    "n_eval": bm["n_eval"],
                    "ipcw_auroc": bm["ipcw_auroc"],
                    "ipcw_brier": bm["ipcw_brier_score"],
                }
            res["horizon_168h"] = clf_out
        return res

    supported_breakdown: dict[str, dict[str, Any]] = {}
    axes = (
        "domain_id",
        "severity_tier",
        "jurisdiction_tier",
        "police_prior",
        "recovery_prior",
    )
    if val_data.mode == "checkpoint":
        axes = (*axes, "landmark")

    for axis in axes:
        labels = subgroups[axis]
        axis_out: dict[str, Any] = {}
        for val_name in sorted(set(labels)):
            m = val_data.is_supported & np.asarray([x == val_name for x in labels], dtype=bool)
            if np.any(m):
                axis_out[val_name] = _eval_mask(m)
        supported_breakdown[axis] = axis_out

    # Isolated synthetic-only diagnostic on CHILD_PROTECTION & WOMEN_SAFETY (never operational)
    isolated_safeguarding: dict[str, Any] = {}
    for sg_dom in ("CHILD_PROTECTION", "WOMEN_SAFETY"):
        m_sg = (~val_data.is_supported) & np.asarray(
            [d == sg_dom for d in val_data.domain_id], dtype=bool
        )
        if np.any(m_sg):
            sg_res = _eval_mask(m_sg)
            sg_res["operational_status"] = "UNAVAILABLE_SAFEGUARDING_PENDING_T11"
            sg_res["validated"] = False
            isolated_safeguarding[sg_dom] = sg_res

    return {
        "supported_subgroups": supported_breakdown,
        "isolated_synthetic_safeguarding_eval": isolated_safeguarding,
    }


def run_forward_chaining_temporal_check(
    *,
    baseline_cases_path: Path,
    train_data: LoadedSplitData,
    transformer: LifecycleFeatureTransformer,
    quick: bool,
) -> dict[str, Any]:
    """Causal forward-chaining validation strictly inside TRAIN (group-isolated)."""
    if not baseline_cases_path.exists():
        return {"skipped": True, "reason": "baseline_cases.parquet unavailable"}

    bc_table = pq.read_table(baseline_cases_path)
    case_map = {r["case_id"]: r for r in bc_table.to_pylist() if r["split"] == "TRAIN"}
    feat_table = pq.read_table(
        baseline_cases_path.parents[1] / "features" / "intake_train_features.parquet"
    )
    case_ids = feat_table["case_id"].to_pylist()

    sup_indices = np.flatnonzero(train_data.is_supported)
    reg_times = [case_map[case_ids[i]]["registered_at"] for i in sup_indices]
    sorted_ts = sorted(reg_times)
    cutoff = sorted_ts[int(0.60 * len(sorted_ts))]

    # Group by case_group_id using max registered_at to maintain strict group isolation
    grp_max_reg: dict[str, Any] = {}
    grp_min_reg: dict[str, Any] = {}
    for i in sup_indices:
        gid = str(train_data.case_group_id[i])
        rt = case_map[case_ids[i]]["registered_at"]
        if gid not in grp_max_reg or rt > grp_max_reg[gid]:
            grp_max_reg[gid] = rt
        if gid not in grp_min_reg or rt < grp_min_reg[gid]:
            grp_min_reg[gid] = rt

    early_idx: list[int] = []
    future_idx: list[int] = []
    for i in sup_indices:
        gid = str(train_data.case_group_id[i])
        if grp_max_reg[gid] <= cutoff:
            early_idx.append(int(i))
        elif grp_min_reg[gid] > cutoff:
            future_idx.append(int(i))

    if len(early_idx) < 80 or len(future_idx) < 40:
        return {"skipped": True, "reason": "insufficient_temporal_partition_rows"}

    # Causally censor early training rows at cutoff (no future observation leakage)
    early_rows_for_km: list[dict[str, Any]] = []
    early_obs_dur: list[float] = []
    early_ev_obs: list[bool] = []
    early_dom: list[str] = []
    for i in early_idx:
        cr = case_map[case_ids[i]]
        max_elapsed_at_cutoff = max(
            1e-3, (cutoff - cr["registered_at"]).total_seconds() / 3600.0
        )
        orig_obs = float(cr["observed_duration_hours"])
        if cr["observed_end_at"] <= cutoff:
            t_c = orig_obs
            ev_c = bool(cr["event_observed"])
            admin_c = cr["censoring_mechanism"] == "NON_INFORMATIVE_ADMINISTRATIVE_CUTOFF"
        else:
            t_c = min(orig_obs, max_elapsed_at_cutoff)
            ev_c = False
            admin_c = True
        early_obs_dur.append(t_c)
        early_ev_obs.append(ev_c)
        early_dom.append(str(cr["domain_id"]))
        early_rows_for_km.append(
            {
                "split": "TRAIN",
                "domain_id": cr["domain_id"],
                "observed_duration_hours": t_c,
                "censoring_mechanism": (
                    "NON_INFORMATIVE_ADMINISTRATIVE_CUTOFF" if admin_c else "OTHER"
                ),
            }
        )

    km_early = fit_train_only_censoring_km(early_rows_for_km)
    early_weights = np.zeros(len(early_idx), dtype=np.float64)
    for k, (dom, dur, ev_c) in enumerate(
        zip(early_dom, early_obs_dur, early_ev_obs, strict=True)
    ):
        if ev_c:
            g_clip, _, _ = km_early.eval_left_limit(dom, dur)
            early_weights[k] = 1.0 / g_clip

    early_fit_m = np.asarray(early_ev_obs, dtype=bool) & (early_weights > 0.0)
    if np.sum(early_fit_m) < 30:
        return {"skipped": True, "reason": "insufficient_uncensored_early_rows"}

    e_arr = np.asarray(early_idx, dtype=np.int64)[early_fit_m]
    f_arr = np.asarray(future_idx, dtype=np.int64)
    y_e = np.log1p(np.asarray(early_obs_dur, dtype=np.float64)[early_fit_m])
    w_e = early_weights[early_fit_m]

    results: dict[str, Any] = {
        "cutoff_utc": cutoff.isoformat(),
        "n_early_total": len(early_idx),
        "n_early_substantive_uncensored": int(len(e_arr)),
        "n_future_train_block": int(len(f_arr)),
        "candidates": {},
    }
    feat_idx = list(transformer.ablation_indices("full"))
    x_e = train_data.x[np.ix_(e_arr, feat_idx)]
    x_f = train_data.x[np.ix_(f_arr, feat_idx)]

    for fam in ("hgb", "xgb"):
        params = _grid_for(fam, quick=True)[0]
        est = _build_regressor(fam, params, T07_TRAINING_SEED)
        est.fit(x_e, y_e, sample_weight=w_e)
        pred_f = np.maximum(0.0, np.expm1(np.clip(est.predict(x_f), -20.0, 12.0)))
        c_tau = compute_ipcw_c_index(
            train_data.observed_duration[f_arr],
            train_data.event_observed[f_arr],
            train_data.ipcw_event_weight[f_arr],
            pred_f,
            tau_hours=720.0,
        )
        results["candidates"][fam] = {
            "uno_ipcw_c_tau_720h": round(c_tau, 6) if math.isfinite(c_tau) else None
        }
    return results


def run_stress_scenario_robustness(
    *,
    stress_root: Path,
    intake_tf: LifecycleFeatureTransformer,
    intake_ridge_full: Any,
    intake_log168_full: Any,
    intake_hgb_dur: Any,
    intake_hgb_168: Any,
    intake_xgb_dur: Any,
    intake_xgb_168: Any,
) -> dict[str, Any]:
    """Evaluate trained intake models on independent stress cohorts without tuning."""
    if not stress_root.exists():
        return {"skipped": True, "reason": "stress directory unavailable"}

    out: dict[str, Any] = {}
    full_idx = list(intake_tf.ablation_indices("full"))

    for scen in STRESS_SCENARIOS:
        s_dir = stress_root / scen
        if not (s_dir / "baseline_cases.parquet").exists():
            continue
        cases = pq.read_table(s_dir / "baseline_cases.parquet").to_pylist()
        snaps = pq.read_table(s_dir / "intake_snapshots.parquet").to_pylist()
        by_cid = {r["case_id"]: r for r in cases}

        # Derive internal scenario IPCW using TRAIN-only slice of the stress cohort
        km_s = fit_train_only_censoring_km(cases)
        # Evaluate on all supported (non-safeguarding) rows in the independent scenario
        raw_inputs: list[dict[str, Any]] = []
        meta_rows: list[dict[str, Any]] = []
        for sn in snaps:
            c = by_cid[sn["case_id"]]
            raw_inputs.append(extract_raw_mode_inputs(sn, "intake"))
            meta_rows.append(c)

        x_s, diags = intake_tf.transform_batch(raw_inputs, strict_input_only=True)
        sup = np.asarray([d.is_supported_for_prediction for d in diags], dtype=bool)
        idx_s = np.flatnonzero(sup)
        if len(idx_s) < 20:
            continue

        d_arr = np.asarray([float(meta_rows[i]["observed_duration_hours"]) for i in idx_s])
        ev_arr = np.asarray([bool(meta_rows[i]["event_observed"]) for i in idx_s], dtype=bool)
        w_arr = np.zeros(len(idx_s), dtype=np.float64)
        for k, i in enumerate(idx_s):
            if ev_arr[k]:
                gc, _, _ = km_s.eval_left_limit(str(meta_rows[i]["domain_id"]), d_arr[k])
                w_arr[k] = 1.0 / gc

        # 168h breach labels on supported rows
        y168_list: list[float] = []
        w168_list: list[float] = []
        keep168: list[int] = []
        for k, i in enumerate(idx_s):
            c = meta_rows[i]
            obs_h = float(c["observed_duration_hours"])
            cens_h = float(c["censor_time_hours"])
            ev_b = bool(c["event_observed"])
            comp_b = bool(c["is_informative_competing_risk"])
            ev_s = evaluate_sla_status(
                target_id="CLOSURE_168H",
                sla_hours=168.0,
                observation_elapsed_hours=cens_h,
                event_observed=ev_b,
                event_elapsed_hours=obs_h if ev_b else None,
                is_applicable=True,
                is_cancelled_or_competing=comp_b,
                competing_event_elapsed_hours=obs_h if comp_b else None,
                competing_reason=str(c["outcome_type"]) if comp_b else None,
            )
            if ev_s.binary_breach_label is not None:
                gc_h, _, _ = km_s.eval_left_limit(str(c["domain_id"]), min(obs_h, 168.0))
                y168_list.append(1.0 if ev_s.binary_breach_label else 0.0)
                w168_list.append(1.0 / gc_h)
                keep168.append(k)

        x_sup = x_s[idx_s]
        x_full = x_sup[:, full_idx]
        yk = np.asarray(y168_list, dtype=np.float64)
        wk = np.asarray(w168_list, dtype=np.float64)
        k_idx = np.asarray(keep168, dtype=np.int64)

        out[scen] = {
            "n_supported_cases": int(len(idx_s)),
            "ridge_full": _score_stress_model(
                intake_ridge_full,
                intake_log168_full,
                x_sup=x_sup,
                x_full=x_full,
                d_arr=d_arr,
                ev_arr=ev_arr,
                w_arr=w_arr,
                yk=yk,
                wk=wk,
                k_idx=k_idx,
                is_linear=True,
            ),
            "hgb_full": _score_stress_model(
                intake_hgb_dur,
                intake_hgb_168,
                x_sup=x_sup,
                x_full=x_full,
                d_arr=d_arr,
                ev_arr=ev_arr,
                w_arr=w_arr,
                yk=yk,
                wk=wk,
                k_idx=k_idx,
            ),
            "xgb_full": _score_stress_model(
                intake_xgb_dur,
                intake_xgb_168,
                x_sup=x_sup,
                x_full=x_full,
                d_arr=d_arr,
                ev_arr=ev_arr,
                w_arr=w_arr,
                yk=yk,
                wk=wk,
                k_idx=k_idx,
            ),
        }
    return out


def _score_stress_model(
    dur_est: Any,
    clf_est: Any,
    *,
    x_sup: np.ndarray,
    x_full: np.ndarray,
    d_arr: np.ndarray,
    ev_arr: np.ndarray,
    w_arr: np.ndarray,
    yk: np.ndarray,
    wk: np.ndarray,
    k_idx: np.ndarray,
    is_linear: bool = False,
) -> dict[str, Any]:
    if is_linear:
        p_h = predict_linear_duration_hours(dur_est, x_sup)
        pr168 = predict_logistic_prob(clf_est, x_sup)
    else:
        p_h = np.maximum(0.0, np.expm1(np.clip(dur_est.predict(x_full), -20.0, 12.0)))
        pr168 = clf_est.predict_proba(x_full)[:, 1]

    c_val = compute_ipcw_c_index(d_arr, ev_arr, w_arr, p_h, tau_hours=720.0)
    evm = ev_arr & (w_arr > 0)
    mae = float(np.sum(w_arr[evm] * np.abs(p_h[evm] - d_arr[evm])) / np.sum(w_arr[evm]))
    res_m: dict[str, Any] = {
        "uno_c_tau_720h": round(c_val, 6) if math.isfinite(c_val) else None,
        "ipcw_mae_hours": round(mae, 2),
    }
    if len(k_idx) >= 20 and len(np.unique(yk)) == 2:
        bm = compute_binary_horizon_metrics(yk, pr168[k_idx], wk, train_prevalence=0.5)
        res_m["auroc_168h"] = bm["ipcw_auroc"]
        res_m["brier_168h"] = bm["ipcw_brier_score"]
    return res_m


def run_t07_experiments(
    *,
    features_dir: Path,
    baselines_dir: Path,
    baseline_cases_path: Path | None = None,
    stress_dir: Path | None = None,
    output_dir: Path | None = None,
    quick: bool = False,
) -> dict[str, Any]:
    """Train and evaluate T07 nonlinear models strictly on TRAIN and VAL (CAL/TEST sealed)."""
    manifest, intake_tf, cp_tf = verify_and_load_feature_artifacts(features_dir)
    out_dir = output_dir or (features_dir.parent / "t07_models")
    out_dir.mkdir(parents=True, exist_ok=True)
    artifacts_manifest: list[ModelArtifactRecord] = []
    mode_results: dict[str, Any] = {}

    intake_refs: dict[str, Any] = {}
    t06_bundles = {
        "intake": load_baseline_bundle_json(baselines_dir / "intake_baselines_v2_1_t06.json"),
        "checkpoint": load_baseline_bundle_json(
            baselines_dir / "checkpoint_baselines_v2_1_t06.json"
        ),
    }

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
        sup_val = val_data.is_supported
        unsup_val = ~sup_val

        # Identify empirically supported horizons strictly from TRAIN
        horizons = (
            CLOSURE_SLA_HORIZONS_HOURS
            if mode == "intake"
            else CHECKPOINT_RESIDUAL_HORIZONS_HOURS
        )
        supported_horizons: list[float] = []
        skipped_horizons: dict[str, str] = {}
        for h in horizons:
            valid = (
                train_data.is_supported
                & train_data.horizon_supported[h]
                & (train_data.horizon_breach_label[h] >= 0.0)
                & (train_data.horizon_ipcw_weight[h] > 0.0)
            )
            n_v = int(np.sum(valid))
            y_v = train_data.horizon_breach_label[h][valid] if n_v > 0 else np.array([])
            if n_v >= 50 and int(np.sum(y_v == 1.0)) >= 10 and int(np.sum(y_v == 0.0)) >= 10:
                supported_horizons.append(float(h))
            else:
                skipped_horizons[str(int(h))] = (
                    "UNSUPPORTED_HORIZON_ZERO_OR_INSUFFICIENT_IPCW_SUPPORT"
                )

        # Staged experiments: Stage 1 (full, no_geography) on RF/HGB/XGB; Stage 2 on HGB/XGB
        families_by_ablation: dict[AblationNameLiteral, tuple[ModelFamilyLiteral, ...]] = {
            "full": ("rf", "hgb", "xgb"),
            "no_geography": ("rf", "hgb", "xgb"),
            "no_severity": ("hgb", "xgb"),
            "no_pendency_priors": ("hgb", "xgb"),
            "minimal_taxonomy_only": ("hgb", "xgb"),
        }

        dur_evals: dict[str, dict[str, Any]] = {ab: {} for ab in ABLATION_NAMES}
        hor_evals: dict[str, dict[str, dict[str, Any]]] = {ab: {} for ab in ABLATION_NAMES}
        ibs_evals: dict[str, dict[str, Any]] = {ab: {} for ab in ABLATION_NAMES}
        mono_evals: dict[str, dict[str, Any]] = {ab: {} for ab in ABLATION_NAMES}
        quantile_evals: dict[str, Any] = {}

        full_val_dur_preds: dict[str, np.ndarray] = {}
        full_val_168_preds: dict[str, np.ndarray] = {}
        full_estimators_dur: dict[str, Any] = {}
        full_estimators_168: dict[str, Any] = {}

        # Include T06 Ridge & Logistic "full" predictions for comparison & bootstrap
        ridge_full_val = predict_linear_duration_hours(t06_b.ridge_models["full"], val_data.x)
        full_val_dur_preds["ridge_t06"] = ridge_full_val
        if "168" in t06_b.logistic_models["full"]:
            full_val_168_preds["logistic_t06"] = predict_logistic_prob(
                t06_b.logistic_models["full"]["168"], val_data.x
            )

        for ab_name, fams in families_by_ablation.items():
            for fam in fams:
                # A/B/C Duration Regressor
                (
                    est_d,
                    params_d,
                    cv_d,
                    tr_sec_d,
                    n_tr_d,
                    ess_d,
                    f_idx,
                ) = _select_and_fit_regressor(
                    train_data, tf, family=fam, ablation=ab_name, quick=quick
                )
                stem_d = f"{mode}_{ab_name}_{fam}_duration"
                p_d, fmt_d, sha_d, sz_d = _save_model_artifact(
                    est_d, fam, out_dir / mode, stem_d
                )
                artifacts_manifest.append(
                    ModelArtifactRecord(
                        artifact_id=stem_d,
                        relative_path=str(p_d.relative_to(out_dir)),
                        artifact_format=fmt_d,  # type: ignore[arg-type]
                        algorithm=fam,
                        task="duration_log1p",
                        mode=mode,  # type: ignore[arg-type]
                        ablation=ab_name,
                        estimand=("E[log1p(T) | X, substantive_resolution] with IPCW weights"),
                        hyperparameters=params_d,
                        cv_metric_name="5fold_group_ipcw_log1p_mse",
                        cv_scores=cv_d,
                        feature_indices=f_idx,
                        feature_count=len(f_idx),
                        train_rows_used=n_tr_d,
                        train_effective_sample_size=ess_d,
                        train_time_seconds=round(tr_sec_d, 4),
                        sha256=sha_d,
                        size_bytes=sz_d,
                    )
                )

                t_inf0 = time.perf_counter()
                pred_val_d = np.maximum(
                    0.0, np.expm1(np.clip(est_d.predict(val_data.x[:, f_idx]), -20.0, 12.0))
                )
                inf_ms_d = (time.perf_counter() - t_inf0) * 1000.0
                dur_m = compute_comprehensive_duration_metrics(
                    val_data,
                    pred_val_d,
                    supported_only_mask=sup_val,
                    inference_ms=inf_ms_d,
                )
                dur_m["hyperparameters"] = params_d
                dur_m["train_time_seconds"] = round(tr_sec_d, 4)
                dur_evals[ab_name][fam] = dur_m
                if ab_name == "full":
                    full_val_dur_preds[fam] = pred_val_d
                    full_estimators_dur[fam] = est_d

                # A/B/C Horizon Classifiers
                probs_by_h: dict[float, np.ndarray] = {}
                brier_24_168: dict[float, float] = {}
                brier_all: dict[float, float] = {}
                for h in supported_horizons:
                    h_key = str(int(h))
                    (
                        est_c,
                        params_c,
                        cv_c,
                        tr_sec_c,
                        n_tr_c,
                        ess_c,
                        tr_prev,
                        f_idx_c,
                    ) = _select_and_fit_classifier(
                        train_data,
                        tf,
                        family=fam,
                        ablation=ab_name,
                        horizon_hours=h,
                        quick=quick,
                    )
                    stem_c = f"{mode}_{ab_name}_{fam}_horizon_{h_key}h"
                    p_c, fmt_c, sha_c, sz_c = _save_model_artifact(
                        est_c, fam, out_dir / mode, stem_c
                    )
                    artifacts_manifest.append(
                        ModelArtifactRecord(
                            artifact_id=stem_c,
                            relative_path=str(p_c.relative_to(out_dir)),
                            artifact_format=fmt_c,  # type: ignore[arg-type]
                            algorithm=fam,
                            task="horizon_breach",
                            mode=mode,  # type: ignore[arg-type]
                            ablation=ab_name,
                            horizon_hours=h,
                            estimand=(
                                f"P(not substantively resolved by {h_key}h | "
                                "no competing exit before horizon, X)"
                            ),
                            hyperparameters=params_c,
                            cv_metric_name="5fold_group_ipcw_log_loss",
                            cv_scores=cv_c,
                            feature_indices=f_idx_c,
                            feature_count=len(f_idx_c),
                            train_rows_used=n_tr_c,
                            train_effective_sample_size=ess_c,
                            train_time_seconds=round(tr_sec_c, 4),
                            sha256=sha_c,
                            size_bytes=sz_c,
                        )
                    )

                    t_ic0 = time.perf_counter()
                    prob_all_val = est_c.predict_proba(val_data.x[:, f_idx_c])[:, 1]
                    inf_ms_c = (time.perf_counter() - t_ic0) * 1000.0
                    probs_by_h[h] = prob_all_val
                    if ab_name == "full" and h_key == "168":
                        full_val_168_preds[fam] = prob_all_val
                        full_estimators_168[fam] = est_c

                    hm = (
                        sup_val
                        & val_data.horizon_supported[h]
                        & (val_data.horizon_breach_label[h] >= 0.0)
                        & (val_data.horizon_ipcw_weight[h] > 0.0)
                    )
                    idx_hv = np.flatnonzero(hm)
                    bm = compute_binary_horizon_metrics(
                        val_data.horizon_breach_label[h][idx_hv],
                        prob_all_val[idx_hv],
                        val_data.horizon_ipcw_weight[h][idx_hv],
                        train_prevalence=tr_prev,
                    )
                    diag_h = compute_horizon_probability_diagnostics(
                        val_data.horizon_breach_label[h][idx_hv],
                        prob_all_val[idx_hv],
                        val_data.horizon_ipcw_weight[h][idx_hv],
                    )
                    bm.update(diag_h)
                    bm["hyperparameters"] = params_c
                    bm["train_time_seconds"] = round(tr_sec_c, 4)
                    bm["inference_time_ms"] = round(inf_ms_c, 3)
                    hor_evals[ab_name].setdefault(h_key, {})[fam] = bm
                    if h <= 168.0:
                        brier_24_168[h] = bm["ipcw_brier_score"]
                    brier_all[h] = bm["ipcw_brier_score"]

                sup_h_masks = {
                    h: sup_val & val_data.horizon_supported[h] for h in supported_horizons
                }
                mono_evals[ab_name][fam] = compute_horizon_monotonicity_violations(
                    probs_by_h, sup_h_masks
                )
                ibs_evals[ab_name][fam] = {
                    "ibs_24h_168h": compute_integrated_brier_score(brier_24_168),
                    "ibs_all_supported": compute_integrated_brier_score(brier_all),
                }

        # D. Quantile Gradient Boosting (`p25`, `p50`, `p75`) for Stage 1 ablations
        for q_ab in STAGE1_ABLATIONS:
            q_mods, q_params, q_cv, q_sec, q_n, q_ess, q_idx = _select_and_fit_quantile_hgb(
                train_data, tf, ablation=q_ab, quick=quick
            )
            q_preds_h: dict[float, np.ndarray] = {}
            for q_val, q_est in q_mods.items():
                q_tag = f"q{int(round(q_val * 100))}"
                stem_q = f"{mode}_{q_ab}_quantile_hgb_{q_tag}"
                pq_p, fmt_q, sha_q, sz_q = _save_model_artifact(
                    q_est, "hgb", out_dir / mode, stem_q
                )
                artifacts_manifest.append(
                    ModelArtifactRecord(
                        artifact_id=stem_q,
                        relative_path=str(pq_p.relative_to(out_dir)),
                        artifact_format=fmt_q,  # type: ignore[arg-type]
                        algorithm="quantile_hgb",
                        task="quantile_log1p",
                        mode=mode,  # type: ignore[arg-type]
                        ablation=q_ab,
                        quantile=q_val,
                        estimand=(
                            f"Uncalibrated conditional Q_{q_val:.2f}(log1p(T) | X, J=1)"
                        ),
                        hyperparameters=q_params,
                        cv_metric_name="5fold_group_ipcw_p50_log1p_mae",
                        cv_scores=q_cv,
                        feature_indices=q_idx,
                        feature_count=len(q_idx),
                        train_rows_used=q_n,
                        train_effective_sample_size=q_ess,
                        train_time_seconds=round(q_sec, 4),
                        sha256=sha_q,
                        size_bytes=sz_q,
                    )
                )
                q_preds_h[q_val] = np.maximum(
                    0.0,
                    np.expm1(np.clip(q_est.predict(val_data.x[:, q_idx]), -20.0, 12.0)),
                )

            q_diag = compute_quantile_diagnostics(
                val_data,
                q_preds_h[0.25],
                q_preds_h[0.50],
                q_preds_h[0.75],
                supported_mask=sup_val,
            )
            p50_dur = compute_comprehensive_duration_metrics(
                val_data,
                q_preds_h[0.50],
                supported_only_mask=sup_val,
                inference_ms=0.0,
            )
            quantile_evals[q_ab] = {
                "quantile_diagnostics": q_diag,
                "p50_duration_metrics": p50_dur,
                "hyperparameters": q_params,
                "train_time_seconds": round(q_sec, 4),
            }

        # Group-clustered bootstrap CIs comparing HGB & XGB vs T06 Ridge/Logistic ("full")
        n_boot = 25 if quick else 200
        boot_vs_t06: dict[str, Any] = {}
        if "logistic_t06" in full_val_168_preds:
            for cand_fam in ("rf", "hgb", "xgb"):
                boot_vs_t06[cand_fam] = compute_group_bootstrap_deltas(
                    val_data,
                    base_pred_hours=full_val_dur_preds["ridge_t06"],
                    cand_pred_hours=full_val_dur_preds[cand_fam],
                    horizon_hours=168.0,
                    base_prob=full_val_168_preds["logistic_t06"],
                    cand_prob=full_val_168_preds[cand_fam],
                    n_boot=n_boot,
                )

        # Subgroup & isolated safeguarding evaluation on VAL
        tr168_prev = (
            t06_b.logistic_models["full"]["168"].train_target_mean
            if "168" in t06_b.logistic_models["full"]
            else 0.5
        )
        subgroup_eval = evaluate_val_subgroups_and_safeguarding(
            val_data,
            tf,
            pred_hours_by_model={
                k: full_val_dur_preds[k] for k in ("ridge_t06", "hgb", "xgb")
            },
            pred_prob168_by_model={
                k: full_val_168_preds[k]
                for k in ("logistic_t06", "hgb", "xgb")
                if k in full_val_168_preds
            },
            train_prev_168=tr168_prev,
        )

        # Operational abstention verification on VAL safeguarding rows
        abstention_check = {
            "total_val_rows": int(len(sup_val)),
            "supported_val_rows": int(np.sum(sup_val)),
            "abstained_safeguarding_rows": int(np.sum(unsup_val)),
            "abstained_domains": sorted(
                {val_data.domain_id[i] for i in np.flatnonzero(unsup_val)}
            ),
            "operational_status_on_safeguarding": "UNAVAILABLE",
            "skipped_horizons": skipped_horizons,
        }

        mode_entry: dict[str, Any] = {
            "mode": mode,
            "supported_horizons": supported_horizons,
            "skipped_horizons": skipped_horizons,
            "abstention_verification": abstention_check,
            "duration_results": dur_evals,
            "horizon_results": hor_evals,
            "integrated_brier_scores": ibs_evals,
            "horizon_monotonicity": mono_evals,
            "quantile_results": quantile_evals,
            "group_bootstrap_vs_t06_full": boot_vs_t06,
            "subgroup_and_safeguarding": subgroup_eval,
        }
        if mode == "intake":
            if baseline_cases_path is not None:
                mode_entry["forward_chaining_temporal_check"] = (
                    run_forward_chaining_temporal_check(
                        baseline_cases_path=baseline_cases_path,
                        train_data=train_data,
                        transformer=tf,
                        quick=quick,
                    )
                )
            intake_refs = {
                "ridge_full": t06_b.ridge_models["full"],
                "logistic_168": t06_b.logistic_models["full"].get("168"),
                "hgb_dur": full_estimators_dur["hgb"],
                "hgb_168": full_estimators_168.get("hgb"),
                "xgb_dur": full_estimators_dur["xgb"],
                "xgb_168": full_estimators_168.get("xgb"),
            }
        mode_results[mode] = mode_entry

    # Stress-scenario robustness (intake) using TRAIN-fitted models without any tuning
    stress_results: dict[str, Any] = {"skipped": True}
    if (
        stress_dir is not None
        and intake_refs.get("logistic_168") is not None
        and intake_refs.get("hgb_168") is not None
        and intake_refs.get("xgb_168") is not None
    ):
        stress_results = run_stress_scenario_robustness(
            stress_root=stress_dir,
            intake_tf=intake_tf,
            intake_ridge_full=intake_refs["ridge_full"],
            intake_log168_full=intake_refs["logistic_168"],
            intake_hgb_dur=intake_refs["hgb_dur"],
            intake_hgb_168=intake_refs["hgb_168"],
            intake_xgb_dur=intake_refs["xgb_dur"],
            intake_xgb_168=intake_refs["xgb_168"],
        )

    dep_versions = {
        pkg: importlib.metadata.version(pkg)
        for pkg in (
            "numpy",
            "pyarrow",
            "pydantic",
            "scikit-learn",
            "xgboost",
            "scipy",
            "joblib",
        )
    }
    manifest_doc = {
        "model_version": T07_MODEL_VERSION,
        "training_seed": T07_TRAINING_SEED,
        "cpu_n_jobs": T07_N_JOBS,
        "dependencies": dep_versions,
        "source_feature_manifest_sha256": _sha256_file(
            features_dir / "feature_matrix_manifest.json"
        ),
        "source_config_hash": manifest["config_hash"],
        "transformer_hashes": {
            "intake": manifest["artifacts"]["intake_transformer.json"]["sha256"],
            "checkpoint": manifest["artifacts"]["checkpoint_transformer.json"]["sha256"],
        },
        "provenance": manifest["provenance"],
        "splits_loaded": ["TRAIN", "VAL"],
        "preserved_untouched_splits": list(T07_PRESERVED_UNTOUCHED_SPLITS),
        "cal_and_test_untouched": True,
        "security_and_integrity_note": (
            "SHA-256 hashes establish artifact integrity only, not cryptographic signer "
            "authenticity. XGBoost artifacts use native JSON; sklearn joblib artifacts "
            "are restricted strictly to experimental T07/T09 research directories."
        ),
        "artifacts": [a.model_dump(mode="json") for a in artifacts_manifest],
    }
    raw_man = json.dumps(manifest_doc, sort_keys=True, separators=(",", ":")).encode("utf-8")
    manifest_doc["manifest_sha256"] = hashlib.sha256(raw_man).hexdigest()
    (out_dir / "t07_model_manifest.json").write_text(
        json.dumps(manifest_doc, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    eval_report = {
        "model_version": T07_MODEL_VERSION,
        "training_seed": T07_TRAINING_SEED,
        "splits_loaded": ["TRAIN", "VAL"],
        "preserved_untouched_splits": list(T07_PRESERVED_UNTOUCHED_SPLITS),
        "cal_and_test_untouched": True,
        "provenance": manifest["provenance"],
        "modes": mode_results,
        "stress_scenario_robustness": stress_results,
        "artifact_count": len(artifacts_manifest),
        "total_artifact_bytes": sum(a.size_bytes for a in artifacts_manifest),
        "artifact_bytes_by_family": dict(
            Counter()
            + Counter(
                {
                    fam: sum(a.size_bytes for a in artifacts_manifest if a.algorithm == fam)
                    for fam in ("rf", "hgb", "xgb", "quantile_hgb")
                }
            )
        ),
    }
    (out_dir / "t07_val_evaluation_report.json").write_text(
        json.dumps(eval_report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return eval_report
