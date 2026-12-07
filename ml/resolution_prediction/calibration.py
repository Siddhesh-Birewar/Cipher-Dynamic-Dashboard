from __future__ import annotations

import hashlib
import importlib.metadata
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pyarrow.parquet as pq
from ml.resolution_prediction.baselines import (
    BaselineArtifactError,
    LoadedSplitData,
    _assert_valid_weights_and_durations,
    _assign_group_folds,
    compute_binary_horizon_metrics,
    load_baseline_bundle_json,
    verify_and_load_feature_artifacts,
)
from ml.resolution_prediction.comparison import (
    DENSE_QUANTILE_GRID,
    verify_and_load_all_candidates,
)
from ml.resolution_prediction.eda import compute_aalen_johansen_cif
from ml.resolution_prediction.features import (
    CHECKPOINT_RESIDUAL_HORIZONS_HOURS,
    LifecycleFeatureTransformer,
    PredictionModeLiteral,
    _sha256_file,
)
from ml.resolution_prediction.nonlinear import (
    _effective_sample_size,
    _recover_val_subgroup_labels,
    compute_horizon_monotonicity_violations,
    compute_integrated_brier_score,
)
from ml.resolution_prediction.preprocessing import (
    CLOSURE_SLA_HORIZONS_HOURS,
    TrainOnlyCensoringCurve,
    fit_train_only_censoring_km,
)
from ml.resolution_prediction.survival import (
    CAUSE_CODE_TO_NAME,
    CAUSE_NAME_TO_CODE,
    _quantile_from_survival_curve,
    predict_aft_quantiles_hours,
    predict_aft_survival_matrix,
    predict_competing_risk_at_times,
    predict_cox_survival_matrix,
)
from scipy.optimize import minimize
from scipy.special import expit, logit
from sklearn.isotonic import IsotonicRegression

T10_VERSION = "2.1.0-t10"
T10_ALLOWED_SPLITS: tuple[str, ...] = ("CAL",)
T10_PRESERVED_UNTOUCHED_SPLITS: tuple[str, ...] = ("TEST",)
T10_MIN_HORIZON_N = 50
T10_MIN_HORIZON_ESS = 50.0
T10_MIN_CLASS_COUNT = 10
T10_IMPROVEMENT_TOL_IBS = 0.0002
T10_CALIBRATION_HORIZONS: tuple[float, ...] = (24.0, 72.0, 168.0, 720.0)


class CalibrationArtifactError(ValueError):
    """Raised when CAL/TEST isolation, manifest checksums, or coherence gates fail."""


@dataclass(frozen=True)
class LoadedCalData:
    """Authorized CAL partition arrays with competing-risk cause codes and censoring."""

    base: LoadedSplitData
    outcome_type: list[str]
    cause_codes: np.ndarray
    censor_time_hours: np.ndarray


def _assert_not_test_path(path: Path) -> None:
    low = path.name.lower()
    if "_test_" in low or low.startswith("test_") and path.suffix == ".parquet":
        raise CalibrationArtifactError(f"Blocked forbidden TEST access: {path}")


def _json_dumps_strict(obj: Any) -> str:
    """Serialize JSON strictly rejecting NaN/Infinity tokens per Section 13."""
    return json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n"


def verify_and_load_cal_split(
    features_dir: Path,
    *,
    mode: PredictionModeLiteral,
    transformer: LifecycleFeatureTransformer,
    manifest: dict[str, Any],
) -> LoadedCalData:
    """Verify SHA-256 checksums and load authorized CAL split strictly (never TEST)."""
    feat_path = features_dir / f"{mode}_cal_features.parquet"
    targ_path = features_dir / f"{mode}_cal_targets.parquet"
    _assert_not_test_path(feat_path)
    _assert_not_test_path(targ_path)

    artifacts_meta = manifest.get("artifacts", {})
    for p in (feat_path, targ_path):
        if not p.exists():
            raise CalibrationArtifactError(f"Missing CAL artifact: {p}")
        exp_sha = artifacts_meta.get(p.name, {}).get("sha256")
        if not exp_sha or _sha256_file(p) != exp_sha:
            raise CalibrationArtifactError(f"SHA-256 verification failed for {p.name}")

    feat_table = pq.read_table(feat_path)
    targ_table = pq.read_table(targ_path)
    if feat_table.num_rows != targ_table.num_rows:
        raise CalibrationArtifactError(
            f"Row mismatch between features and targets for {mode}/cal"
        )
    if feat_table["snapshot_id"].to_pylist() != targ_table["snapshot_id"].to_pylist():
        raise CalibrationArtifactError(f"Snapshot ID order mismatch for {mode}/cal")

    splits = {str(s) for s in targ_table["split"].to_pylist()}
    if splits != {"CAL"}:
        raise CalibrationArtifactError(f"Expected strictly CAL split rows, found: {splits}")

    x = np.column_stack(
        [
            np.asarray(feat_table[col].to_pylist(), dtype=np.float64)
            for col in transformer.feature_names
        ]
    )
    if not np.all(np.isfinite(x)):
        raise CalibrationArtifactError(f"Non-finite features in {mode}/cal")

    cat_vocab = transformer.metadata.categorical_vocabularies["category_id"]
    cat_cols = [f"category_id__{c}" for c in cat_vocab]
    cat_idx = [transformer.feature_names.index(c) for c in cat_cols]
    cat_argmax = np.argmax(x[:, cat_idx], axis=1)
    category_id = [cat_vocab[int(j)] for j in cat_argmax]

    domain_id = [str(v) for v in targ_table["domain_id"].to_pylist()]
    case_group_id = np.asarray(targ_table["case_group_id"].to_pylist())
    is_supported = np.asarray(
        targ_table["is_supported_for_prediction"].to_pylist(), dtype=bool
    )
    unsupported_reasons = [str(v) for v in targ_table["unsupported_reasons"].to_pylist()]
    event_observed = np.asarray(targ_table["event_observed"].to_pylist(), dtype=bool)
    is_competing = np.asarray(
        targ_table["is_informative_competing_risk"].to_pylist(), dtype=bool
    )
    outcome_type = [str(v) for v in targ_table["outcome_type"].to_pylist()]
    censor_col = "censor_time_hours" if mode == "intake" else "censor_residual_hours"
    censor_times = np.asarray(targ_table[censor_col].to_pylist(), dtype=np.float64)
    cause_codes = np.asarray(
        [
            CAUSE_NAME_TO_CODE.get(ot, 0) if ev or cr else 0
            for ot, ev, cr in zip(outcome_type, event_observed, is_competing, strict=True)
        ],
        dtype=np.int64,
    )

    if mode == "intake":
        dur_col = "observed_duration_hours"
        w_col = "ipcw_substantive_event_weight"
        horizons = CLOSURE_SLA_HORIZONS_HOURS
        prefix = "closure"
        landmark_hours = None
    else:
        dur_col = "observed_residual_hours"
        w_col = "landmark_cond_ipcw_event_weight"
        horizons = CHECKPOINT_RESIDUAL_HORIZONS_HOURS
        prefix = "residual"
        landmark_hours = np.asarray(
            targ_table["scheduled_landmark_hours"].to_pylist(), dtype=np.float64
        )

    obs_dur = np.asarray(targ_table[dur_col].to_pylist(), dtype=np.float64)
    ipcw_w = np.asarray(targ_table[w_col].to_pylist(), dtype=np.float64)
    try:
        _assert_valid_weights_and_durations(obs_dur, ipcw_w, f"{mode}_cal_event_weight")
    except BaselineArtifactError as exc:
        raise CalibrationArtifactError(str(exc)) from exc

    h_supported: dict[float, np.ndarray] = {}
    h_breach: dict[float, np.ndarray] = {}
    h_weight: dict[float, np.ndarray] = {}
    for h in horizons:
        hi = int(h)
        h_supported[h] = np.asarray(
            targ_table[f"{prefix}_{hi}h_horizon_supported"].to_pylist(), dtype=bool
        )
        raw_lbl = targ_table[f"{prefix}_{hi}h_breach_label"].to_pylist()
        h_breach[h] = np.asarray(
            [-1.0 if v is None else (1.0 if bool(v) else 0.0) for v in raw_lbl],
            dtype=np.float64,
        )
        raw_w = targ_table[f"{prefix}_{hi}h_ipcw_weight"].to_pylist()
        w_arr = np.asarray(
            [0.0 if v is None else float(v) for v in raw_w],
            dtype=np.float64,
        )
        try:
            _assert_valid_weights_and_durations(obs_dur, w_arr, f"{mode}_cal_{hi}h")
        except BaselineArtifactError as exc:
            raise CalibrationArtifactError(str(exc)) from exc
        h_weight[h] = w_arr

    base = LoadedSplitData(
        split_name="CAL",
        mode=mode,
        x=x,
        case_group_id=case_group_id,
        domain_id=domain_id,
        category_id=category_id,
        landmark_hours=landmark_hours,
        is_supported=is_supported,
        unsupported_reasons=unsupported_reasons,
        observed_duration=obs_dur,
        event_observed=event_observed,
        is_competing_risk=is_competing,
        ipcw_event_weight=ipcw_w,
        horizon_supported=h_supported,
        horizon_breach_label=h_breach,
        horizon_ipcw_weight=h_weight,
    )
    return LoadedCalData(
        base=base,
        outcome_type=outcome_type,
        cause_codes=cause_codes,
        censor_time_hours=censor_times,
    )


def _fit_admin_censoring_km_train_only(baseline_cases_path: Path) -> TrainOnlyCensoringCurve:
    """Load strictly TRAIN rows from baseline_cases via predicate pushdown (TEST sealed)."""
    train_cases = pq.read_table(
        baseline_cases_path, filters=[("split", "=", "TRAIN")]
    ).to_pylist()
    if not train_cases or any(str(r.get("split")) != "TRAIN" for r in train_cases):
        raise CalibrationArtifactError("Invalid TRAIN-only censoring slice")
    return fit_train_only_censoring_km(train_cases)


def _cond_admin_ipcw(
    km_admin: TrainOnlyCensoringCurve, dom: str, rel_t: float, t0: float
) -> float:
    gc_end, _, _ = km_admin.eval_left_limit(dom, t0 + rel_t)
    if t0 <= 0.0:
        return 1.0 / max(gc_end, 1e-6)
    gc_0, _, _ = km_admin.eval_left_limit(dom, t0)
    return max(gc_0, 1e-6) / max(gc_end, 1e-6)


def _weighted_quantile(values: np.ndarray, weights: np.ndarray, q: float) -> float:
    if len(values) == 0 or float(np.sum(weights)) <= 0.0:
        return math.nan
    order = np.argsort(values, kind="mergesort")
    v_s = values[order]
    w_s = weights[order]
    cum = np.cumsum(w_s)
    target = float(np.clip(q, 0.0, 1.0)) * float(cum[-1])
    idx = int(np.searchsorted(cum, target, side="left"))
    return float(v_s[min(idx, len(v_s) - 1)])


def _compute_weighted_ece_and_reliability(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    weights: np.ndarray,
    *,
    n_bins: int = 10,
) -> dict[str, Any]:
    """Compute censor-aware (IPCW-weighted) ECE, reliability bins, and logit slope."""
    w_sum = float(np.sum(weights))
    if w_sum <= 0.0 or len(y_true) == 0:
        return {"ece": None, "calib_intercept": None, "calib_slope": None, "bins": []}

    p = np.clip(y_prob, 1e-6, 1.0 - 1e-6)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    bins_out: list[dict[str, Any]] = []
    for b in range(n_bins):
        lo, hi = float(edges[b]), float(edges[b + 1])
        m = (p >= lo) & (p <= hi if b == n_bins - 1 else p < hi)
        if not np.any(m):
            continue
        wb = weights[m]
        w_b = float(np.sum(wb))
        if w_b <= 0.0:
            continue
        mean_p = float(np.sum(wb * p[m]) / w_b)
        obs_y = float(np.sum(wb * y_true[m]) / w_b)
        ece += (w_b / w_sum) * abs(mean_p - obs_y)
        bins_out.append(
            {
                "bin_low": round(lo, 2),
                "bin_high": round(hi, 2),
                "n": int(np.sum(m)),
                "ess": _effective_sample_size(wb),
                "mean_pred": round(mean_p, 6),
                "weighted_obs": round(obs_y, 6),
            }
        )

    # Fit IPCW logistic calibration intercept & slope: logit(P) = a + b * logit(p_raw)
    if len(np.unique(y_true)) < 2:
        intercept, slope = None, None
    else:
        lp = logit(p)

        def _obj(ab: np.ndarray) -> float:
            q_hat = np.clip(expit(ab[0] + ab[1] * lp), 1e-7, 1.0 - 1e-7)
            ll = -np.sum(
                weights * (y_true * np.log(q_hat) + (1.0 - y_true) * np.log(1.0 - q_hat))
            )
            return float(ll / w_sum) + 1e-4 * float(ab[0] ** 2 + (ab[1] - 1.0) ** 2)

        res = minimize(
            _obj,
            np.array([0.0, 1.0]),
            method="L-BFGS-B",
            bounds=[(-4.0, 4.0), (0.05, 5.0)],
        )
        intercept = round(float(res.x[0]), 6)
        slope = round(float(res.x[1]), 6)

    return {
        "ece": round(float(ece), 6),
        "calib_intercept": intercept,
        "calib_slope": slope,
        "bins": bins_out,
    }


def _clean_json_float(val: float | None, digits: int = 6) -> float | None:
    if val is None or not math.isfinite(float(val)):
        return None
    return round(float(val), digits)


def apply_survival_calibrator(
    raw_surv: np.ndarray,
    cal_params: dict[str, Any],
) -> np.ndarray:
    """Apply coherent monotone survival calibrator preserving S(0)=1 and [0,1] bounds."""
    method = cal_params["method"]
    s_clip = np.clip(raw_surv, 1e-9, 1.0 - 1e-9)
    if method == "identity":
        return np.where(raw_surv >= 1.0 - 1e-12, 1.0, s_clip)
    if method == "power_cumulative_hazard":
        alpha = float(cal_params["alpha"])
        gamma = float(cal_params["gamma"])
        h_raw = -np.log(s_clip)
        h_cal = math.exp(alpha) * np.power(np.maximum(h_raw, 1e-12), gamma)
        s_cal = np.exp(-np.clip(h_cal, 0.0, 40.0))
        return np.where(raw_surv >= 1.0 - 1e-12, 1.0, np.clip(s_cal, 1e-7, 1.0 - 1e-7))
    if method == "shared_logit_shift_scale":
        a = float(cal_params["intercept"])
        b = float(cal_params["slope"])
        s_cal = expit(np.clip(a + b * logit(s_clip), -30.0, 30.0))
        return np.where(raw_surv >= 1.0 - 1e-12, 1.0, np.clip(s_cal, 1e-7, 1.0 - 1e-7))
    if method == "monotone_pav_curve":
        knots_x = np.asarray(cal_params["knots_x"], dtype=np.float64)
        knots_y = np.asarray(cal_params["knots_y"], dtype=np.float64)
        s_cal = np.interp(s_clip, knots_x, knots_y)
        return np.where(raw_surv >= 1.0 - 1e-12, 1.0, np.clip(s_cal, 1e-7, 1.0 - 1e-7))
    raise CalibrationArtifactError(f"Unknown survival calibrator method: {method}")


def _fit_survival_calibrator_on_arrays(
    s_raw_mat: np.ndarray,
    data: LoadedSplitData,
    row_indices: np.ndarray,
    horizons: tuple[float, ...],
    method: Literal[
        "identity",
        "power_cumulative_hazard",
        "shared_logit_shift_scale",
        "monotone_pav_curve",
    ],
) -> dict[str, Any]:
    """Fit coherent survival calibrator over pooled CAL training folds."""
    if method == "identity":
        return {"method": "identity"}

    p_list: list[np.ndarray] = []
    y_list: list[np.ndarray] = []
    w_list: list[np.ndarray] = []
    for j, h in enumerate(horizons):
        if h > 720.0:
            continue
        hm = (
            data.is_supported[row_indices]
            & data.horizon_supported[h][row_indices]
            & (data.horizon_breach_label[h][row_indices] >= 0.0)
            & (data.horizon_ipcw_weight[h][row_indices] > 0.0)
        )
        sel = row_indices[hm]
        if len(sel) < 10 or len(np.unique(data.horizon_breach_label[h][sel])) < 2:
            continue
        wh = data.horizon_ipcw_weight[h][sel]
        # Balance equal weight per horizon so high-N 24h doesn't swamp 168h/720h
        wh_norm = wh / max(float(np.sum(wh)), 1e-9)
        p_list.append(s_raw_mat[sel, j])
        y_list.append(data.horizon_breach_label[h][sel])
        w_list.append(wh_norm)

    if not p_list:
        return {"method": "identity", "fallback_reason": "INSUFFICIENT_HORIZON_DATA"}

    s_all = np.clip(np.concatenate(p_list), 1e-7, 1.0 - 1e-7)
    y_all = np.concatenate(y_list)
    w_all = np.concatenate(w_list)
    raw_w_ess = _effective_sample_size(w_all)
    if len(s_all) < T10_MIN_HORIZON_N or raw_w_ess < T10_MIN_HORIZON_ESS:
        return {"method": "identity", "fallback_reason": f"LOW_SUPPORT_ESS_{raw_w_ess}"}

    if method == "power_cumulative_hazard":
        h_raw = -np.log(s_all)

        def _loss_pch(params: np.ndarray) -> float:
            alpha, gamma = float(params[0]), float(params[1])
            s_hat = np.exp(-np.clip(math.exp(alpha) * np.power(h_raw, gamma), 1e-12, 40.0))
            s_hat = np.clip(s_hat, 1e-7, 1.0 - 1e-7)
            ll = -np.sum(w_all * (y_all * np.log(s_hat) + (1.0 - y_all) * np.log(1.0 - s_hat)))
            reg = 0.005 * (alpha**2 + (gamma - 1.0) ** 2)
            return float(ll / np.sum(w_all)) + reg

        res = minimize(
            _loss_pch,
            np.array([0.0, 1.0]),
            method="L-BFGS-B",
            bounds=[(-2.0, 2.0), (0.35, 3.0)],
        )
        if not res.success or not np.all(np.isfinite(res.x)):
            return {"method": "identity", "fallback_reason": "OPTIMIZER_FAILURE"}
        return {
            "method": "power_cumulative_hazard",
            "alpha": round(float(res.x[0]), 8),
            "gamma": round(float(res.x[1]), 8),
        }

    if method == "shared_logit_shift_scale":
        lp = logit(s_all)

        def _loss_lss(params: np.ndarray) -> float:
            a, b = float(params[0]), float(params[1])
            s_hat = np.clip(expit(np.clip(a + b * lp, -30.0, 30.0)), 1e-7, 1.0 - 1e-7)
            ll = -np.sum(w_all * (y_all * np.log(s_hat) + (1.0 - y_all) * np.log(1.0 - s_hat)))
            reg = 0.005 * (a**2 + (b - 1.0) ** 2)
            return float(ll / np.sum(w_all)) + reg

        res = minimize(
            _loss_lss,
            np.array([0.0, 1.0]),
            method="L-BFGS-B",
            bounds=[(-2.5, 2.5), (0.35, 3.0)],
        )
        if not res.success or not np.all(np.isfinite(res.x)):
            return {"method": "identity", "fallback_reason": "OPTIMIZER_FAILURE"}
        return {
            "method": "shared_logit_shift_scale",
            "intercept": round(float(res.x[0]), 8),
            "slope": round(float(res.x[1]), 8),
        }

    if method == "monotone_pav_curve":
        if raw_w_ess < 150.0:
            return {"method": "identity", "fallback_reason": f"PAV_LOW_ESS_{raw_w_ess}"}
        iso = IsotonicRegression(
            y_min=1e-5, y_max=1.0 - 1e-5, increasing=True, out_of_bounds="clip"
        )
        iso.fit(s_all, y_all, sample_weight=w_all)
        grid_x = np.linspace(0.0, 1.0, 101)
        grid_y = iso.predict(grid_x)
        grid_y[0] = 0.0
        grid_y[-1] = 1.0
        # Enforce strict monotonicity at boundary anchors
        grid_y = np.maximum.accumulate(grid_y)
        return {
            "method": "monotone_pav_curve",
            "knots_x": [round(float(v), 4) for v in grid_x],
            "knots_y": [round(float(v), 8) for v in grid_y],
        }

    raise CalibrationArtifactError(f"Unsupported survival calibrator: {method}")


def _evaluate_survival_calibrator_predictions(
    s_pred: np.ndarray,
    data: LoadedSplitData,
    horizons: tuple[float, ...],
    train_prev: dict[float, float],
) -> dict[str, Any]:
    """Evaluate coherent calibrated survival matrix across CAL horizons."""
    h_out: dict[str, Any] = {}
    briers_3: dict[float, float] = {}
    briers_4: dict[float, float] = {}
    probs_map: dict[float, np.ndarray] = {}
    sup_map: dict[float, np.ndarray] = {}
    ece_vals: list[float] = []
    n_total = len(data.is_supported)

    for j, h in enumerate(horizons):
        if h > 720.0:
            continue
        hk = str(int(h))
        hm = (
            data.is_supported
            & data.horizon_supported[h]
            & (data.horizon_breach_label[h] >= 0.0)
            & (data.horizon_ipcw_weight[h] > 0.0)
        )
        idx = np.flatnonzero(hm)
        w_h = data.horizon_ipcw_weight[h][idx] if len(idx) else np.array([])
        ess_h = _effective_sample_size(w_h)
        y_h = data.horizon_breach_label[h][idx] if len(idx) else np.array([])
        pos_cnt = int(np.sum(y_h == 1.0))
        neg_cnt = int(np.sum(y_h == 0.0))

        if (
            len(idx) < T10_MIN_HORIZON_N
            or ess_h < T10_MIN_HORIZON_ESS
            or pos_cnt < T10_MIN_CLASS_COUNT
            or neg_cnt < T10_MIN_CLASS_COUNT
        ):
            h_out[hk] = {
                "supported": False,
                "reason": "BELOW_MIN_N_OR_ESS_OR_CLASS_SUPPORT",
                "n_eval": int(len(idx)),
                "ess": ess_h,
                "overall_availability_rate": round(len(idx) / max(n_total, 1), 6),
            }
            continue

        p_h = np.clip(s_pred[idx, j], 1e-7, 1.0 - 1e-7)
        bm = compute_binary_horizon_metrics(
            y_h, p_h, w_h, train_prevalence=train_prev.get(h, 0.5)
        )
        rel = _compute_weighted_ece_and_reliability(y_h, p_h, w_h)
        h_out[hk] = {
            "supported": True,
            "n_eval": int(len(idx)),
            "ess": ess_h,
            "overall_availability_rate": round(len(idx) / max(n_total, 1), 6),
            "ipcw_auroc": _clean_json_float(bm["ipcw_auroc"]),
            "ipcw_brier_score": _clean_json_float(bm["ipcw_brier_score"]),
            "brier_skill_score": _clean_json_float(bm["brier_skill_score"]),
            "ipcw_log_loss": _clean_json_float(bm["ipcw_log_loss"]),
            "ece": rel["ece"],
            "calib_intercept": rel["calib_intercept"],
            "calib_slope": rel["calib_slope"],
            "reliability_bins": rel["bins"],
            "flag_ece_gt_0_05": bool(rel["ece"] is not None and rel["ece"] > 0.05),
            "flag_bss_le_0": bool(bm["brier_skill_score"] <= 0.0),
        }
        if h <= 168.0:
            briers_3[h] = bm["ipcw_brier_score"]
        briers_4[h] = bm["ipcw_brier_score"]
        if rel["ece"] is not None:
            ece_vals.append(float(rel["ece"]))
        probs_map[h] = np.clip(s_pred[:, j], 1e-7, 1.0 - 1e-7)
        sup_map[h] = data.is_supported & data.horizon_supported[h]

    mono = (
        compute_horizon_monotonicity_violations(probs_map, sup_map)
        if len(probs_map) >= 2
        else {"any_pair_violations": 0, "any_pair_violation_rate": 0.0}
    )
    oob = int(np.sum((s_pred < -1e-12) | (s_pred > 1.0 + 1e-12)))
    ll_list = [
        h_out[hk]["ipcw_log_loss"]
        for hk in ("24", "72", "168", "720")
        if h_out.get(hk, {}).get("supported") and h_out[hk].get("ipcw_log_loss") is not None
    ]
    return {
        "horizons": h_out,
        "ibs_24h_168h": _clean_json_float(compute_integrated_brier_score(briers_3)),
        "ibs_24h_720h": _clean_json_float(compute_integrated_brier_score(briers_4)),
        "mean_ipcw_log_loss": _clean_json_float(float(np.mean(ll_list))) if ll_list else None,
        "mean_ece": _clean_json_float(float(np.mean(ece_vals))) if ece_vals else None,
        "monotonicity_violations": int(mono.get("any_pair_violations", 0)),
        "probability_oob_count": oob,
    }


def _compute_static_conditional_raw_survival(
    intake_model: dict[str, Any],
    in_tf: LifecycleFeatureTransformer,
    cp_tf: LifecycleFeatureTransformer,
    cp_data: LoadedSplitData,
    eval_horizons: np.ndarray,
) -> np.ndarray:
    """Compute S_in(t0 + u | X_in) / S_in(t0 | X_in) for checkpoint CAL rows."""
    assert cp_data.landmark_hours is not None
    in_full_idx = list(in_tf.ablation_indices("full"))
    x_cp_in = np.column_stack(
        [
            cp_data.x[:, cp_tf.feature_names.index(c)]
            if c in cp_tf.feature_names
            else np.zeros(len(cp_data.x), dtype=np.float64)
            for c in in_tf.feature_names
        ]
    )[:, in_full_idx]

    out = np.ones((len(cp_data.x), len(eval_horizons)), dtype=np.float64)
    for t0_v in np.unique(cp_data.landmark_hours):
        m = cp_data.landmark_hours == t0_v
        s0 = np.maximum(
            predict_aft_survival_matrix(intake_model, x_cp_in[m], np.asarray([float(t0_v)])),
            1e-8,
        )
        su = predict_aft_survival_matrix(intake_model, x_cp_in[m], float(t0_v) + eval_horizons)
        out[m] = np.clip(su / s0, 0.0, 1.0)
    return out


def _apply_static_conditional_with_calibrator(
    intake_model: dict[str, Any],
    cal_params: dict[str, Any],
    in_tf: LifecycleFeatureTransformer,
    cp_tf: LifecycleFeatureTransformer,
    cp_data: LoadedSplitData,
    eval_horizons: np.ndarray,
) -> np.ndarray:
    """Derive conditional survival strictly from the calibrated underlying intake curve."""
    assert cp_data.landmark_hours is not None
    in_full_idx = list(in_tf.ablation_indices("full"))
    x_cp_in = np.column_stack(
        [
            cp_data.x[:, cp_tf.feature_names.index(c)]
            if c in cp_tf.feature_names
            else np.zeros(len(cp_data.x), dtype=np.float64)
            for c in in_tf.feature_names
        ]
    )[:, in_full_idx]

    out = np.ones((len(cp_data.x), len(eval_horizons)), dtype=np.float64)
    for t0_v in np.unique(cp_data.landmark_hours):
        m = cp_data.landmark_hours == t0_v
        s0_raw = predict_aft_survival_matrix(
            intake_model, x_cp_in[m], np.asarray([float(t0_v)])
        )
        su_raw = predict_aft_survival_matrix(
            intake_model, x_cp_in[m], float(t0_v) + eval_horizons
        )
        s0_cal = np.maximum(apply_survival_calibrator(s0_raw, cal_params), 1e-8)
        su_cal = apply_survival_calibrator(su_raw, cal_params)
        out[m] = np.clip(su_cal / s0_cal, 0.0, 1.0)
    return out


def _predict_competing_risk_with_calibrator(
    cr_model: dict[str, Any],
    x: np.ndarray,
    eval_times: np.ndarray,
    cr_cal: dict[str, Any],
    *,
    batch_size: int = 256,
) -> dict[str, Any]:
    """Coherent joint cause-hazard calibration followed by exact CIF product-integral."""
    method = cr_cal["method"]
    if method == "identity":
        return predict_competing_risk_at_times(cr_model, x, eval_times, batch_size=batch_size)

    union_t = np.asarray(cr_model["union_event_times"], dtype=np.float64)
    causes = [CAUSE_CODE_TO_NAME[c] for c in (1, 2, 3, 4)]
    n = x.shape[0]
    m_eval = len(eval_times)
    s_out = np.ones((n, m_eval), dtype=np.float64)
    f_out = {c: np.zeros((n, m_eval), dtype=np.float64) for c in causes}
    if len(union_t) == 0:
        return {"s_overall": s_out, "cif_by_cause": f_out}

    dh0_raw = np.column_stack(
        [np.asarray(cr_model["dh0_by_cause"][c], dtype=np.float64) for c in causes]
    )
    if method == "joint_hazard_scale":
        gammas = np.asarray(
            [float(cr_cal["cause_scales"][c]) for c in causes], dtype=np.float64
        )
        dh0_cal = dh0_raw * gammas[None, :]
    elif method == "power_cause_hazard":
        alphas = np.asarray(
            [float(cr_cal["cause_alphas"][c]) for c in causes], dtype=np.float64
        )
        betas = np.asarray([float(cr_cal["cause_betas"][c]) for c in causes], dtype=np.float64)
        h0_cum = np.cumsum(dh0_raw, axis=0)
        h0_cal = alphas[None, :] * np.power(np.maximum(h0_cum, 0.0), betas[None, :])
        dh0_cal = np.vstack([h0_cal[:1], np.maximum(0.0, np.diff(h0_cal, axis=0))])
    else:
        raise CalibrationArtifactError(f"Unsupported competing calibrator: {method}")

    betas_x = np.column_stack(
        [
            np.asarray(cr_model["cause_models"][c]["coefficients"], dtype=np.float64)
            for c in causes
        ]
    )
    eval_idx = np.searchsorted(union_t, eval_times, side="right") - 1
    valid_eval = eval_idx >= 0

    for start in range(0, n, batch_size):
        end = min(n, start + batch_size)
        xb = x[start:end]
        risk_b = np.exp(np.clip(xb @ betas_x, -20.0, 20.0))
        dh_b = risk_b[:, None, :] * dh0_cal[None, :, :]
        dh_tot = np.sum(dh_b, axis=2)
        h_cum = np.cumsum(dh_tot, axis=1)
        s_grid = np.exp(-h_cum)
        s_prev = np.ones_like(s_grid)
        s_prev[:, 1:] = s_grid[:, :-1]
        step_exit = s_prev - s_grid
        safe_tot = np.where(dh_tot > 0.0, dh_tot, 1.0)
        frac_cause = np.where(dh_tot[:, :, None] > 0.0, dh_b / safe_tot[:, :, None], 0.0)
        f_grid = np.cumsum(step_exit[:, :, None] * frac_cause, axis=1)
        if np.any(valid_eval):
            idx_pos = eval_idx[valid_eval]
            s_out[start:end, valid_eval] = s_grid[:, idx_pos]
            for c_idx, cname in enumerate(causes):
                f_out[cname][start:end, valid_eval] = f_grid[:, idx_pos, c_idx]

    return {"s_overall": s_out, "cif_by_cause": f_out}


def _build_competing_horizon_targets(
    cal_data: LoadedCalData,
    km_admin_train: TrainOnlyCensoringCurve,
    horizons: tuple[float, ...],
) -> dict[float, dict[str, Any]]:
    """Build IPCW unconditional cause indicators Y_k(h) for k in 1..4 on CAL."""
    d = cal_data.base
    out: dict[float, dict[str, Any]] = {}
    t0_arr = d.landmark_hours
    for h in horizons:
        if h > 720.0:
            continue
        idx_list: list[int] = []
        w_list: list[float] = []
        cause_list: list[int] = []
        for i in np.flatnonzero(d.is_supported & d.horizon_supported[h]):
            obs_h = float(d.observed_duration[i])
            c_code = int(cal_data.cause_codes[i])
            dom = d.domain_id[i]
            t0_v = float(t0_arr[i]) if t0_arr is not None else 0.0
            if c_code > 0 and obs_h <= h:
                wv = _cond_admin_ipcw(km_admin_train, dom, obs_h, t0_v)
                y_code = c_code
            elif obs_h > h:
                wv = _cond_admin_ipcw(km_admin_train, dom, h, t0_v)
                y_code = 0  # still event-free at h
            else:
                continue
            if wv > 0.0:
                idx_list.append(int(i))
                w_list.append(wv)
                cause_list.append(y_code)
        out[h] = {
            "idx": np.asarray(idx_list, dtype=np.int64),
            "weights": np.asarray(w_list, dtype=np.float64),
            "event_cause_at_h": np.asarray(cause_list, dtype=np.int64),
        }
    return out


def _fit_competing_calibrator_on_folds(
    cr_model: dict[str, Any],
    x_ab: np.ndarray,
    cal_data: LoadedCalData,
    cr_targets: dict[float, dict[str, Any]],
    fit_rows_mask: np.ndarray,
    horizons: tuple[float, ...],
    method: Literal["identity", "joint_hazard_scale", "power_cause_hazard"],
) -> dict[str, Any]:
    """Fit coherent joint cause-hazard parameters on training folds via OOF CAL targets."""
    if method == "identity":
        return {"method": "identity"}

    causes = [CAUSE_CODE_TO_NAME[c] for c in (1, 2, 3, 4)]
    union_t = np.asarray(cr_model["union_event_times"], dtype=np.float64)
    if len(union_t) == 0:
        return {"method": "identity", "fallback_reason": "EMPTY_BASELINE_GRID"}

    dh0_raw = np.column_stack(
        [np.asarray(cr_model["dh0_by_cause"][c], dtype=np.float64) for c in causes]
    )
    betas_x = np.column_stack(
        [
            np.asarray(cr_model["cause_models"][c]["coefficients"], dtype=np.float64)
            for c in causes
        ]
    )
    h_arr = np.asarray(sorted(h for h in horizons if h <= 720.0), dtype=np.float64)

    # Filter per-horizon evaluation slices to fit_rows_mask and verify support
    fit_slices: list[tuple[int, np.ndarray, np.ndarray, np.ndarray]] = []
    tot_w_items = 0.0
    for j_h, h in enumerate(h_arr):
        td = cr_targets[float(h)]
        keep = fit_rows_mask[td["idx"]]
        if int(np.sum(keep)) < 20:
            continue
        fit_slices.append(
            (j_h, td["idx"][keep], td["weights"][keep], td["event_cause_at_h"][keep])
        )
        tot_w_items += float(np.sum(td["weights"][keep]))
    if not fit_slices or tot_w_items < T10_MIN_HORIZON_ESS:
        return {"method": "identity", "fallback_reason": "LOW_COMPETING_SUPPORT"}

    # Coarsen union_t <= max(h_arr) into <=30 sub-bins per horizon segment to keep
    # L-BFGS-B optimization ~100x faster while preserving exact horizon cumulative jumps.
    bin_dh0_list: list[np.ndarray] = []
    eval_pos_list: list[int] = []
    prev_h = -1e-9
    for h_bound in h_arr:
        seg_idx = np.flatnonzero((union_t > prev_h) & (union_t <= float(h_bound)))
        if len(seg_idx) > 0:
            n_chunks = min(len(seg_idx), 30)
            for ch in np.array_split(seg_idx, n_chunks):
                bin_dh0_list.append(np.sum(dh0_raw[ch], axis=0))
        eval_pos_list.append(len(bin_dh0_list) - 1)
        prev_h = float(h_bound)
    if not bin_dh0_list:
        return {"method": "identity", "fallback_reason": "EMPTY_COARSE_GRID"}

    dh0_bin = np.vstack(bin_dh0_list)
    eval_pos = np.asarray(eval_pos_list, dtype=np.int64)
    valid_eval = eval_pos >= 0

    risk_all = np.exp(np.clip(x_ab @ betas_x, -20.0, 20.0))

    def _reconstruct_at_h(dh0_c: np.ndarray, sub_idx: np.ndarray) -> np.ndarray:
        # Returns (len(sub_idx), len(h_arr), 5) where last axis is [S_all, F1, F2, F3, F4]
        dh_b = risk_all[sub_idx, None, :] * dh0_c[None, :, :]
        h_cum = np.cumsum(np.sum(dh_b, axis=2), axis=1)
        s_grid = np.exp(-h_cum)
        s_prev = np.ones_like(s_grid)
        s_prev[:, 1:] = s_grid[:, :-1]
        dh_tot = np.sum(dh_b, axis=2)
        safe_tot = np.where(dh_tot > 0.0, dh_tot, 1.0)
        frac = np.where(dh_tot[:, :, None] > 0.0, dh_b / safe_tot[:, :, None], 0.0)
        f_grid = np.cumsum((s_prev - s_grid)[:, :, None] * frac, axis=1)

        out_prob = np.zeros((len(sub_idx), len(h_arr), 5), dtype=np.float64)
        out_prob[:, :, 0] = 1.0
        if np.any(valid_eval):
            idx_p = eval_pos[valid_eval]
            out_prob[:, valid_eval, 0] = s_grid[:, idx_p]
            out_prob[:, valid_eval, 1:5] = f_grid[:, idx_p, :]
        return out_prob

    # Deduplicate union indices involved across all fit_slices for speed
    all_fit_idx = np.unique(np.concatenate([s[1] for s in fit_slices]))
    pos_map = np.empty(len(cal_data.base.x), dtype=np.int64)
    pos_map[all_fit_idx] = np.arange(len(all_fit_idx))

    if method == "joint_hazard_scale":

        def _obj_scale(log_g: np.ndarray) -> float:
            gammas = np.exp(log_g)
            probs = _reconstruct_at_h(dh0_bin * gammas[None, :], all_fit_idx)
            loss = 0.0
            n_h_used = 0
            for j_h, idx_h, w_h, c_h in fit_slices:
                p_sub = np.clip(probs[pos_map[idx_h], j_h, :], 1e-7, 1.0 - 1e-7)
                chosen = p_sub[np.arange(len(idx_h)), c_h]
                loss += float(-np.sum(w_h * np.log(chosen)) / np.sum(w_h))
                n_h_used += 1
            return (loss / max(n_h_used, 1)) + 0.01 * float(np.sum(log_g**2))

        res = minimize(
            _obj_scale,
            np.zeros(4, dtype=np.float64),
            method="L-BFGS-B",
            bounds=[(-1.4, 1.4)] * 4,
            options={"maxiter": 60},
        )
        if not res.success or not np.all(np.isfinite(res.x)):
            return {"method": "identity", "fallback_reason": "OPT_FAIL"}
        scales = np.exp(res.x)
        return {
            "method": "joint_hazard_scale",
            "cause_scales": {c: round(float(scales[k]), 8) for k, c in enumerate(causes)},
        }

    if method == "power_cause_hazard":
        h0_cum = np.cumsum(dh0_bin, axis=0)

        def _obj_pwr(theta: np.ndarray) -> float:
            alphas = np.exp(theta[:4])
            betas = np.exp(theta[4:])
            h0_cal = alphas[None, :] * np.power(np.maximum(h0_cum, 0.0), betas[None, :])
            dh_c = np.vstack([h0_cal[:1], np.maximum(0.0, np.diff(h0_cal, axis=0))])
            probs = _reconstruct_at_h(dh_c, all_fit_idx)
            loss = 0.0
            n_h_used = 0
            for j_h, idx_h, w_h, c_h in fit_slices:
                p_sub = np.clip(probs[pos_map[idx_h], j_h, :], 1e-7, 1.0 - 1e-7)
                chosen = p_sub[np.arange(len(idx_h)), c_h]
                loss += float(-np.sum(w_h * np.log(chosen)) / np.sum(w_h))
                n_h_used += 1
            return (loss / max(n_h_used, 1)) + 0.02 * float(np.sum(theta**2))

        res = minimize(
            _obj_pwr,
            np.zeros(8, dtype=np.float64),
            method="L-BFGS-B",
            bounds=[(-1.2, 1.2)] * 4 + [(-0.7, 0.7)] * 4,
            options={"maxiter": 60},
        )
        if not res.success or not np.all(np.isfinite(res.x)):
            return {"method": "identity", "fallback_reason": "OPT_FAIL"}
        alphas = np.exp(res.x[:4])
        betas = np.exp(res.x[4:])
        return {
            "method": "power_cause_hazard",
            "cause_alphas": {c: round(float(alphas[k]), 8) for k, c in enumerate(causes)},
            "cause_betas": {c: round(float(betas[k]), 8) for k, c in enumerate(causes)},
        }

    raise CalibrationArtifactError(f"Unsupported competing calibrator: {method}")


def _evaluate_competing_oof_probs(
    pred_dict: dict[str, Any],
    cal_data: LoadedCalData,
    cr_targets: dict[float, dict[str, Any]],
    horizons: tuple[float, ...],
    km_admin_train: TrainOnlyCensoringCurve,
) -> dict[str, Any]:
    """Verify conservation, monotonicity, and per-cause calibration on competing CIFs."""
    d = cal_data.base
    idx_s = np.flatnonzero(d.is_supported)
    causes = [CAUSE_CODE_TO_NAME[c] for c in (1, 2, 3, 4)]

    s_all = pred_dict["s_overall"][idx_s]
    f_all = {c: pred_dict["cif_by_cause"][c][idx_s] for c in causes}
    sum_f = sum(f_all.values())
    cons_err = float(np.max(np.abs((s_all + sum_f) - 1.0))) if len(idx_s) else 0.0
    s_mono = int(np.sum(np.diff(s_all, axis=1) > 1e-10)) if s_all.shape[1] > 1 else 0
    f_mono = int(sum(np.sum(np.diff(arr, axis=1) < -1e-10) for arr in f_all.values()))
    oob = int(
        np.sum((s_all < -1e-12) | (s_all > 1.0 + 1e-12))
        + sum(np.sum((arr < -1e-12) | (arr > 1.0 + 1e-12)) for arr in f_all.values())
    )

    # Empirical AJ CIF on CAL strictly for aggregate audit (in addition to individual IPCW)
    d_s = d.observed_duration[idx_s]
    causes_bin = np.where(
        d.event_observed[idx_s], 1, np.where(d.is_competing_risk[idx_s], 2, 0)
    )
    cal_aj = compute_aalen_johansen_cif(d_s, causes_bin) if len(idx_s) >= 20 else None

    per_cause_summary: dict[str, Any] = {}
    mean_ibs_list: list[float] = []
    mean_ece_list: list[float] = []
    mean_ll_list: list[float] = []

    for code, cname in zip((1, 2, 3, 4), causes, strict=True):
        c_horizons: dict[str, Any] = {}
        b_3: dict[float, float] = {}
        for j_h, h in enumerate(horizons):
            if h > 720.0:
                continue
            hk = str(int(h))
            td = cr_targets[float(h)]
            idx_h = td["idx"]
            w_h = td["weights"]
            y_h = (td["event_cause_at_h"] == code).astype(np.float64)
            ess_h = _effective_sample_size(w_h)
            pos_c = int(np.sum(y_h == 1.0))
            neg_c = int(np.sum(y_h == 0.0))
            p_h = np.clip(pred_dict["cif_by_cause"][cname][idx_h, j_h], 1e-7, 1.0 - 1e-7)

            if (
                len(idx_h) < T10_MIN_HORIZON_N
                or ess_h < T10_MIN_HORIZON_ESS
                or pos_c < 3
                or neg_c < 3
            ):
                c_horizons[hk] = {
                    "supported": False,
                    "n_eval": int(len(idx_h)),
                    "ess": ess_h,
                    "pos_events": pos_c,
                }
                continue
            prev = float(np.sum(w_h * y_h) / np.sum(w_h))
            bm = compute_binary_horizon_metrics(y_h, p_h, w_h, train_prevalence=prev)
            rel = _compute_weighted_ece_and_reliability(y_h, p_h, w_h)
            aj_at_h = cal_aj.eval_at(h) if cal_aj is not None and h < 720.0 else None
            c_horizons[hk] = {
                "supported": True,
                "n_eval": int(len(idx_h)),
                "ess": ess_h,
                "pos_events": pos_c,
                "mean_predicted_cif": round(float(np.mean(p_h)), 6),
                "cal_aj_cif": (
                    round(float(aj_at_h["cif_substantive"]), 6)
                    if aj_at_h and code == 1
                    else None
                ),
                "ipcw_auroc": _clean_json_float(bm["ipcw_auroc"]),
                "ipcw_brier_score": _clean_json_float(bm["ipcw_brier_score"]),
                "brier_skill_score": _clean_json_float(bm["brier_skill_score"]),
                "ipcw_log_loss": _clean_json_float(bm["ipcw_log_loss"]),
                "ece": rel["ece"],
                "calib_intercept": rel["calib_intercept"],
                "calib_slope": rel["calib_slope"],
                "reliability_bins": rel["bins"],
            }
            if h <= 168.0:
                b_3[h] = bm["ipcw_brier_score"]
            if rel["ece"] is not None:
                mean_ece_list.append(float(rel["ece"]))
            if bm["ipcw_log_loss"] is not None:
                mean_ll_list.append(float(bm["ipcw_log_loss"]))

        ibs_c = compute_integrated_brier_score(b_3)
        if ibs_c is not None:
            mean_ibs_list.append(float(ibs_c))
        per_cause_summary[cname] = {"ibs_24h_168h": ibs_c, "horizons": c_horizons}

    _ = km_admin_train
    return {
        "probability_consistency": {
            "max_conservation_error": float(f"{cons_err:.3e}"),
            "survival_monotonicity_violations": s_mono,
            "cif_monotonicity_violations": f_mono,
            "out_of_bounds_count": oob,
            "conservation_disclaimer": (
                "Mathematical conservation (S + sum F_k = 1) reflects internal arithmetic "
                "consistency, NOT empirical calibration accuracy."
            ),
        },
        "mean_cause_ibs_24h_168h": (
            _clean_json_float(float(np.mean(mean_ibs_list))) if mean_ibs_list else None
        ),
        "f1_substantive_ibs_24h_168h": per_cause_summary["SUBSTANTIVE_VERIFIED_RESOLUTION"][
            "ibs_24h_168h"
        ],
        "mean_cause_ece": (
            _clean_json_float(float(np.mean(mean_ece_list))) if mean_ece_list else None
        ),
        "mean_cause_log_loss": (
            _clean_json_float(float(np.mean(mean_ll_list))) if mean_ll_list else None
        ),
        "per_cause": per_cause_summary,
    }


def _fit_ipcw_cqr_margin(
    y_dur: np.ndarray,
    ev_obs: np.ndarray,
    ipcw_w: np.ndarray,
    q_low_raw: np.ndarray,
    q_high_raw: np.ndarray,
    fit_mask: np.ndarray,
    *,
    nominal_coverage: float,
) -> dict[str, Any]:
    """Fit IPCW conformal log-scale margin on uncensored events (CAL train folds only)."""
    valid = (
        fit_mask
        & ev_obs
        & (ipcw_w > 0.0)
        & np.isfinite(q_low_raw)
        & np.isfinite(q_high_raw)
        & (q_high_raw >= q_low_raw)
    )
    idx = np.flatnonzero(valid)
    ess = _effective_sample_size(ipcw_w[idx]) if len(idx) else 0.0
    if len(idx) < T10_MIN_HORIZON_N or ess < T10_MIN_HORIZON_ESS:
        return {"method": "identity_quantile", "fallback_reason": f"LOW_ESS_{ess}"}

    l_lo = np.log1p(np.maximum(0.0, q_low_raw[idx]))
    l_hi = np.log1p(np.maximum(0.0, q_high_raw[idx]))
    l_y = np.log1p(np.maximum(0.0, y_dur[idx]))
    width_l = np.maximum(l_hi - l_lo, 0.05)
    scores = np.maximum(l_lo - l_y, l_y - l_hi) / width_l
    margin = _weighted_quantile(scores, ipcw_w[idx], nominal_coverage)
    if not math.isfinite(margin):
        return {"method": "identity_quantile", "fallback_reason": "NON_FINITE_MARGIN"}
    return {
        "method": "ipcw_cqr_log_scale",
        "nominal_coverage": nominal_coverage,
        "log_scale_margin": round(float(np.clip(margin, -0.5, 2.0)), 8),
        "fit_n_events": int(len(idx)),
        "fit_ess": ess,
    }


def _apply_interval_calibrator(
    q_low_raw: np.ndarray,
    q50_raw: np.ndarray,
    q_high_raw: np.ndarray,
    cal_params: dict[str, Any],
    *,
    max_supported_hours: float = 720.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Apply interval margin and gate extrapolated upper bounds (>720h) cleanly to NaN."""
    lo = q_low_raw.copy()
    hi = q_high_raw.copy()
    if cal_params.get("method") == "ipcw_cqr_log_scale":
        m = float(cal_params["log_scale_margin"])
        fin = np.isfinite(lo) & np.isfinite(hi) & (hi >= lo)
        l_lo = np.log1p(np.maximum(0.0, lo[fin]))
        l_hi = np.log1p(np.maximum(0.0, hi[fin]))
        w_l = np.maximum(l_hi - l_lo, 0.05)
        new_lo = np.maximum(0.0, np.expm1(np.maximum(0.0, l_lo - m * w_l)))
        new_hi = np.maximum(new_lo, np.expm1(np.clip(l_hi + m * w_l, 0.0, 12.0)))
        lo[fin] = new_lo
        hi[fin] = new_hi

    # Enforce strict ordering around q50 without silent truncation
    if q50_raw is not None:
        both_f = np.isfinite(lo) & np.isfinite(q50_raw)
        lo = np.where(both_f, np.minimum(lo, q50_raw), lo)
        both_u = np.isfinite(hi) & np.isfinite(q50_raw)
        hi = np.where(both_u, np.maximum(hi, q50_raw), hi)

    # Gate unsupported extrapolations beyond empirical horizon (>720h) strictly to NaN
    supported = (
        np.isfinite(lo)
        & np.isfinite(hi)
        & (lo >= 0.0)
        & (hi <= max_supported_hours)
        & (hi >= lo)
    )
    lo_out = np.where(supported, lo, math.nan)
    hi_out = np.where(supported, hi, math.nan)
    return lo_out, q50_raw, hi_out


def _evaluate_interval_coverage_diagnostics(
    cal_data: LoadedCalData,
    q_low: np.ndarray,
    q50: np.ndarray | None,
    q_high: np.ndarray,
    *,
    nominal_coverage: float,
    estimand_label: str,
) -> dict[str, Any]:
    """Report observed hit rate, IPCW-estimated coverage, widths, and availability."""
    d = cal_data.base
    sup = d.is_supported
    n_total = len(sup)
    n_sup = int(np.sum(sup))

    valid_i = sup & np.isfinite(q_low) & np.isfinite(q_high) & (q_high >= q_low)
    cross_ord = int(
        np.sum(sup & np.isfinite(q_low) & np.isfinite(q_high) & (q_low > q_high + 1e-6))
    )
    if q50 is not None:
        cross_ord += int(
            np.sum(valid_i & np.isfinite(q50) & ((q50 < q_low - 1e-6) | (q_high < q50 - 1e-6)))
        )

    ev_mask = valid_i & d.event_observed & (d.ipcw_event_weight > 0.0)
    idx_ev = np.flatnonzero(ev_mask)
    if len(idx_ev) == 0:
        return {
            "estimand": estimand_label,
            "nominal_coverage": nominal_coverage,
            "supported_interval_rate": 0.0,
            "overall_cohort_availability_rate": 0.0,
            "unsupported_rate_within_eligible": 1.0,
            "ordering_violations": cross_ord,
            "ipcw_estimated_coverage": None,
            "formal_finite_sample_guarantee": False,
        }

    dur_ev = d.observed_duration[idx_ev]
    w_ev = d.ipcw_event_weight[idx_ev]
    hit_ev = (dur_ev >= q_low[idx_ev]) & (dur_ev <= q_high[idx_ev])
    low_miss_ev = dur_ev < q_low[idx_ev]
    high_miss_ev = dur_ev > q_high[idx_ev]

    raw_obs_hit = float(np.mean(hit_ev))
    w_sum = float(np.sum(w_ev))
    ipcw_cov = float(np.sum(w_ev * hit_ev) / w_sum)
    ipcw_low_miss = float(np.sum(w_ev * low_miss_ev) / w_sum)
    ipcw_high_miss = float(np.sum(w_ev * high_miss_ev) / w_sum)

    # Censoring-ambiguity audit: fraction of supported rows censored before upper bound
    cens_ambig = int(np.sum(valid_i & (~d.event_observed) & (d.observed_duration <= q_high)))
    cens_past_hi = int(np.sum(valid_i & (~d.event_observed) & (d.observed_duration > q_high)))
    widths = q_high[valid_i] - q_low[valid_i]

    return {
        "estimand": estimand_label,
        "nominal_coverage": nominal_coverage,
        "n_supported_cohort": n_sup,
        "n_supported_intervals": int(np.sum(valid_i)),
        "supported_interval_rate": round(float(np.sum(valid_i) / max(n_sup, 1)), 6),
        "unsupported_rate_within_eligible": round(
            float(1.0 - np.sum(valid_i) / max(n_sup, 1)), 6
        ),
        "overall_cohort_availability_rate": round(float(np.sum(valid_i) / max(n_total, 1)), 6),
        "n_uncensored_events_eval": int(len(idx_ev)),
        "ess_uncensored_events": _effective_sample_size(w_ev),
        "observed_event_raw_hit_rate": round(raw_obs_hit, 6),
        "ipcw_estimated_coverage": round(ipcw_cov, 6),
        "ipcw_coverage_gap_vs_nominal": round(ipcw_cov - nominal_coverage, 6),
        "ipcw_lower_miss_rate": round(ipcw_low_miss, 6),
        "ipcw_upper_miss_rate": round(ipcw_high_miss, 6),
        "censored_inside_or_below_upper_count": cens_ambig,
        "censored_confirmed_above_upper_count": cens_past_hi,
        "median_interval_width_hours": round(float(np.median(widths)), 2),
        "ordering_violations": cross_ord,
        "formal_finite_sample_guarantee": False,
        "guarantee_note": (
            "Asymptotic IPCW-estimated coverage conditional on independent censoring within "
            "domain and bounded <=720h support; NOT finite-sample distribution-free."
        ),
    }


def _evaluate_calibrated_subgroups(
    s_cal: np.ndarray,
    cal_data: LoadedCalData,
    tf: LifecycleFeatureTransformer,
    horizons: tuple[float, ...],
) -> dict[str, Any]:
    """Section 10: Comprehensive subgroup calibration screen on CAL with ESS >= 50 checks."""
    d = cal_data.base
    extra = _recover_val_subgroup_labels(d, tf)

    # Recover prior_resolution_basis and resolved_state missingness from feature indicators
    p_cols = [
        (i, name[len("prior_resolution_basis__") :])
        for i, name in enumerate(tf.feature_names)
        if name.startswith("prior_resolution_basis__")
    ]
    p_sub = d.x[:, [c[0] for c in p_cols]]
    p_arg = np.argmax(p_sub, axis=1)
    prior_basis = [
        p_cols[int(j)][1] if float(p_sub[r, j]) > 0.5 else "__NONE__"
        for r, j in enumerate(p_arg)
    ]

    miss_flags = [
        i
        for i, n in enumerate(tf.feature_names)
        if n
        in (
            "police_pendency_prior_is_missing",
            "recovery_rate_prior_is_missing",
            "resolved_state_is_missing",
        )
    ]
    miss_any = (
        np.any(d.x[:, miss_flags] > 0.5, axis=1)
        if miss_flags
        else np.zeros(len(d.x), dtype=bool)
    )
    miss_pat = ["ANY_KEY_MISSING" if bool(f) else "COMPLETE_KEY_FEATURES" for f in miss_any]

    axes: dict[str, list[str]] = {
        "domain_id": d.domain_id,
        "category_id": d.category_id,
        "severity_tier": extra["severity_tier"],
        "jurisdiction_tier": extra["jurisdiction_tier"],
        "prior_availability": prior_basis,
        "missing_feature_pattern": miss_pat,
    }
    if d.landmark_hours is not None:
        axes["landmark_hours"] = [f"{int(v)}h" for v in d.landmark_hours]

    h168_j = list(horizons).index(168.0) if 168.0 in horizons else 0
    out: dict[str, Any] = {}
    for ax_name, labels in axes.items():
        ax_out: dict[str, Any] = {}
        for g_val in sorted(set(labels)):
            g_mask = np.asarray([x == g_val for x in labels], dtype=bool)
            n_g = int(np.sum(g_mask))
            sup_g = g_mask & d.is_supported
            n_sup = int(np.sum(sup_g))
            if n_sup == 0:
                ax_out[g_val] = {
                    "n_total": n_g,
                    "n_supported": 0,
                    "operational_status": "UNAVAILABLE",
                    "excluded_reason": "SAFEGUARDING_OR_UNSUPPORTED",
                }
                continue

            hm = (
                sup_g
                & d.horizon_supported[168.0]
                & (d.horizon_breach_label[168.0] >= 0.0)
                & (d.horizon_ipcw_weight[168.0] > 0.0)
            )
            idx = np.flatnonzero(hm)
            w_h = d.horizon_ipcw_weight[168.0][idx] if len(idx) else np.array([])
            y_h = d.horizon_breach_label[168.0][idx] if len(idx) else np.array([])
            ess_h = _effective_sample_size(w_h)
            ev_c = int(np.sum(y_h == 1.0))
            nev_c = int(np.sum(y_h == 0.0))
            if (
                len(idx) < T10_MIN_HORIZON_N
                or ess_h < T10_MIN_HORIZON_ESS
                or ev_c < T10_MIN_CLASS_COUNT
                or nev_c < T10_MIN_CLASS_COUNT
            ):
                ax_out[g_val] = {
                    "n_total": n_g,
                    "n_supported": n_sup,
                    "n_168h_eval": int(len(idx)),
                    "ess_168h": ess_h,
                    "events": ev_c,
                    "non_events": nev_c,
                    "support_status": "UNSTABLE_OR_INSUFFICIENT_SUPPORT",
                }
                continue

            p_h = np.clip(s_cal[idx, h168_j], 1e-7, 1.0 - 1e-7)
            prev = float(np.sum(w_h * y_h) / np.sum(w_h))
            bm = compute_binary_horizon_metrics(y_h, p_h, w_h, train_prevalence=prev)
            rel = _compute_weighted_ece_and_reliability(y_h, p_h, w_h, n_bins=8)
            ax_out[g_val] = {
                "n_total": n_g,
                "n_supported": n_sup,
                "n_168h_eval": int(len(idx)),
                "ess_168h": ess_h,
                "events": ev_c,
                "non_events": nev_c,
                "support_status": "ELIGIBLE_SCREENING_ESS_GE_50",
                "ipcw_brier_168h": _clean_json_float(bm["ipcw_brier_score"]),
                "ece_168h": rel["ece"],
                "calib_slope_168h": rel["calib_slope"],
                "flag_ece_gt_0_05": bool(rel["ece"] is not None and rel["ece"] > 0.05),
            }
        out[ax_name] = ax_out
    return out


def _render_reliability_svg(
    out_path: Path,
    *,
    title: str,
    bins_raw: list[dict[str, Any]],
    bins_cal: list[dict[str, Any]],
    raw_ece: float | None,
    cal_ece: float | None,
) -> None:
    """Render clean, dependency-free SVG reliability diagram comparing raw vs OOF."""
    w, h = 520, 380
    pad_l, pad_r, pad_t, pad_b = 60, 25, 45, 50
    pw, ph = w - pad_l - pad_r, h - pad_t - pad_b

    def _px(x: float) -> float:
        return pad_l + x * pw

    def _py(y: float) -> float:
        return pad_t + (1.0 - y) * ph

    lines = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}">'
        ),
        '<rect width="100%" height="100%" fill="#0f172a"/>',
        (
            f'<text x="{w / 2}" y="26" fill="#f8fafc" font-family="sans-serif" '
            f'font-size="13" text-anchor="middle">{title}</text>'
        ),
        (
            f'<line x1="{_px(0)}" y1="{_py(0)}" x2="{_px(1)}" y2="{_py(1)}" '
            'stroke="#64748b" stroke-dasharray="4,4"/>'
        ),
        (
            f'<rect x="{pad_l}" y="{pad_t}" width="{pw}" height="{ph}" '
            'fill="none" stroke="#475569"/>'
        ),
    ]
    for g in (0.2, 0.4, 0.6, 0.8):
        lines.append(
            f'<line x1="{_px(g)}" y1="{_py(0)}" x2="{_px(g)}" y2="{_py(1)}" stroke="#1e293b"/>'
        )
        lines.append(
            f'<line x1="{_px(0)}" y1="{_py(g)}" x2="{_px(1)}" y2="{_py(g)}" stroke="#1e293b"/>'
        )

    def _poly(bins: list[dict[str, Any]], color: str) -> None:
        if not bins:
            return
        pts = " ".join(f"{_px(b['mean_pred']):.1f},{_py(b['weighted_obs']):.1f}" for b in bins)
        lines.append(
            f'<polyline fill="none" stroke="{color}" stroke-width="2.5" points="{pts}"/>'
        )
        for b in bins:
            lines.append(
                f'<circle cx="{_px(b["mean_pred"]):.1f}" '
                f'cy="{_py(b["weighted_obs"]):.1f}" r="4" fill="{color}"/>'
            )

    _poly(bins_raw, "#f97316")
    _poly(bins_cal, "#22d3ee")
    raw_lbl = f"Raw (ECE={raw_ece})" if raw_ece is not None else "Raw"
    cal_lbl = f"OOF Cal (ECE={cal_ece})" if cal_ece is not None else "OOF Cal"
    lines.extend(
        [
            (
                f'<text x="{pad_l + 12}" y="{pad_t + 20}" fill="#f97316" '
                f'font-family="sans-serif" font-size="11">{raw_lbl}</text>'
            ),
            (
                f'<text x="{pad_l + 12}" y="{pad_t + 38}" fill="#22d3ee" '
                f'font-family="sans-serif" font-size="11">{cal_lbl}</text>'
            ),
            (
                f'<text x="{w / 2}" y="{h - 14}" fill="#cbd5e1" font-family="sans-serif" '
                'font-size="11" text-anchor="middle">Predicted Probability</text>'
            ),
            "</svg>",
        ]
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_t10_calibration(
    *,
    features_dir: Path,
    baselines_dir: Path,
    t07_dir: Path,
    t08_dir: Path,
    baseline_cases_path: Path,
    output_dir: Path | None = None,
    quick: bool = False,
) -> dict[str, Any]:
    """Execute T10 out-of-sample CAL probability & censor-aware uncertainty calibration."""
    loaded = verify_and_load_all_candidates(
        features_dir=features_dir,
        baselines_dir=baselines_dir,
        t07_dir=t07_dir,
        t08_dir=t08_dir,
    )
    feat_manifest, intake_tf, cp_tf = verify_and_load_feature_artifacts(features_dir)
    out_dir = output_dir or (features_dir.parent / "t10_calibration")
    out_dir.mkdir(parents=True, exist_ok=True)
    plots_dir = out_dir / "reliability_plots"
    plots_dir.mkdir(parents=True, exist_ok=True)

    km_admin_train = _fit_admin_censoring_km_train_only(baseline_cases_path)

    cal_by_mode: dict[str, LoadedCalData] = {
        "intake": verify_and_load_cal_split(
            features_dir, mode="intake", transformer=intake_tf, manifest=feat_manifest
        ),
        "checkpoint": verify_and_load_cal_split(
            features_dir, mode="checkpoint", transformer=cp_tf, manifest=feat_manifest
        ),
    }

    t06_bundles = {
        "intake": load_baseline_bundle_json(baselines_dir / "intake_baselines_v2_1_t06.json"),
        "checkpoint": load_baseline_bundle_json(
            baselines_dir / "checkpoint_baselines_v2_1_t06.json"
        ),
    }
    train_prev_by_mode = {
        m: {
            float(h): float(
                t06_bundles[m].logistic_models["full"][str(int(h))].train_target_mean
            )
            for h in T10_CALIBRATION_HORIZONS
            if str(int(h)) in t06_bundles[m].logistic_models["full"]
        }
        for m in ("intake", "checkpoint")
    }

    # --- PART A: Grouped 5-fold CAL Cross-Fitting for Survival Probability Calibration ---
    surv_methods: tuple[
        Literal[
            "identity",
            "power_cumulative_hazard",
            "shared_logit_shift_scale",
            "monotone_pav_curve",
        ],
        ...,
    ] = (
        "identity",
        "power_cumulative_hazard",
        "shared_logit_shift_scale",
        "monotone_pav_curve",
    )

    surv_candidates_spec: list[tuple[str, str]] = [
        ("intake", "lognormal"),
        ("intake", "cox_ph"),
        ("checkpoint", "static_conditional_lognormal"),
        ("checkpoint", "static_conditional_loglogistic"),
        ("checkpoint", "weibull"),
        ("checkpoint", "loglogistic"),
        ("checkpoint", "cox_ph"),
    ]

    cal_horizons = np.asarray(T10_CALIBRATION_HORIZONS, dtype=np.float64)
    cal_eval_h_tuple = T10_CALIBRATION_HORIZONS
    frozen_survival_calibrators: dict[str, Any] = {}
    survival_oof_reports: dict[str, Any] = {}
    cal_insample_diag: dict[str, Any] = {}
    folds_by_mode: dict[str, np.ndarray] = {}

    for m_name, cal_obj in cal_by_mode.items():
        folds = _assign_group_folds(cal_obj.base.case_group_id, n_folds=5)
        # Verify zero case_group_id overlap across grouped CAL folds
        for f_a in range(5):
            g_a = set(cal_obj.base.case_group_id[folds == f_a].tolist())
            g_b = set(cal_obj.base.case_group_id[folds != f_a].tolist())
            if g_a & g_b:
                raise CalibrationArtifactError(f"Case group leakage across {m_name} CAL folds")
        folds_by_mode[m_name] = folds

    # Track raw survival matrices once per candidate
    raw_surv_cache: dict[tuple[str, str], np.ndarray] = {}
    raw_dense_cache: dict[tuple[str, str], np.ndarray] = {}
    for m_name, c_name in surv_candidates_spec:
        cdata = cal_by_mode[m_name].base
        if c_name.startswith("static_conditional_"):
            base_fam = c_name.replace("static_conditional_", "")
            in_mod = loaded["t08_bundles"]["intake"]["models"]["full"][base_fam]
            s_raw = _compute_static_conditional_raw_survival(
                in_mod, intake_tf, cp_tf, cdata, cal_horizons
            )
            s_dense = _compute_static_conditional_raw_survival(
                in_mod, intake_tf, cp_tf, cdata, DENSE_QUANTILE_GRID
            )
        else:
            f_idx = list(loaded["transformers"][m_name].ablation_indices("full"))
            x_ab = cdata.x[:, f_idx]
            mod = loaded["t08_bundles"][m_name]["models"]["full"][c_name]
            if c_name == "cox_ph":
                s_raw = predict_cox_survival_matrix(mod, x_ab, cal_horizons)
                s_dense = predict_cox_survival_matrix(mod, x_ab, DENSE_QUANTILE_GRID)
            else:
                s_raw = predict_aft_survival_matrix(mod, x_ab, cal_horizons)
                s_dense = predict_aft_survival_matrix(mod, x_ab, DENSE_QUANTILE_GRID)
        raw_surv_cache[(m_name, c_name)] = s_raw
        raw_dense_cache[(m_name, c_name)] = s_dense

    for m_name, c_name in surv_candidates_spec:
        cal_obj = cal_by_mode[m_name]
        d = cal_obj.base
        folds = folds_by_mode[m_name]
        s_raw = raw_surv_cache[(m_name, c_name)]
        train_prev = train_prev_by_mode[m_name]
        oof_by_method: dict[str, Any] = {}
        oof_preds_by_method: dict[str, np.ndarray] = {}

        for meth in surv_methods:
            oof_s = np.zeros_like(s_raw)
            for f in range(5):
                val_idx = np.flatnonzero(folds == f)
                tr_idx = np.flatnonzero(folds != f)
                if c_name.startswith("static_conditional_") and meth != "identity":
                    # Fit calibrator on intake CAL predictions; derive conditional consistently
                    base_fam = c_name.replace("static_conditional_", "")
                    in_obj = cal_by_mode["intake"]
                    in_s_raw = raw_surv_cache[
                        (
                            "intake",
                            base_fam if base_fam in ("lognormal", "cox_ph") else "lognormal",
                        )
                    ]
                    if base_fam == "loglogistic":
                        in_mod_ll = loaded["t08_bundles"]["intake"]["models"]["full"][
                            "loglogistic"
                        ]
                        in_f = list(intake_tf.ablation_indices("full"))
                        in_s_raw = predict_aft_survival_matrix(
                            in_mod_ll, in_obj.base.x[:, in_f], cal_horizons
                        )
                    in_folds = folds_by_mode["intake"]
                    # Strictly exclude held-out case_groups in checkpoint fold f
                    held_groups = set(d.case_group_id[val_idx].tolist())
                    in_tr_mask = np.asarray(
                        [
                            (g not in held_groups) and (int(in_folds[r]) != f)
                            for r, g in enumerate(in_obj.base.case_group_id)
                        ],
                        dtype=bool,
                    )
                    in_tr_idx = np.flatnonzero(in_tr_mask)
                    c_params = _fit_survival_calibrator_on_arrays(
                        in_s_raw, in_obj.base, in_tr_idx, cal_eval_h_tuple, meth
                    )
                    in_mod = loaded["t08_bundles"]["intake"]["models"]["full"][base_fam]
                    sub_d = LoadedSplitData(
                        split_name="CAL",
                        mode="checkpoint",
                        x=d.x[val_idx],
                        case_group_id=d.case_group_id[val_idx],
                        domain_id=[d.domain_id[k] for k in val_idx],
                        category_id=[d.category_id[k] for k in val_idx],
                        landmark_hours=d.landmark_hours[val_idx]
                        if d.landmark_hours is not None
                        else None,
                        is_supported=d.is_supported[val_idx],
                        unsupported_reasons=[d.unsupported_reasons[k] for k in val_idx],
                        observed_duration=d.observed_duration[val_idx],
                        event_observed=d.event_observed[val_idx],
                        is_competing_risk=d.is_competing_risk[val_idx],
                        ipcw_event_weight=d.ipcw_event_weight[val_idx],
                        horizon_supported={},
                        horizon_breach_label={},
                        horizon_ipcw_weight={},
                    )
                    oof_s[val_idx] = _apply_static_conditional_with_calibrator(
                        in_mod, c_params, intake_tf, cp_tf, sub_d, cal_horizons
                    )
                else:
                    c_params = _fit_survival_calibrator_on_arrays(
                        s_raw, d, tr_idx, cal_eval_h_tuple, meth
                    )
                    oof_s[val_idx] = apply_survival_calibrator(s_raw[val_idx], c_params)

            oof_preds_by_method[meth] = oof_s
            oof_by_method[meth] = _evaluate_survival_calibrator_predictions(
                oof_s, d, cal_eval_h_tuple, train_prev
            )

        # Select winning method under Section 6/11: prefer identity unless OOF improves
        id_m = oof_by_method["identity"]
        id_ibs = id_m.get("ibs_24h_168h")
        id_ll = id_m.get("mean_ipcw_log_loss")
        best_meth: str = "identity"
        best_ibs = id_ibs if id_ibs is not None else 999.0
        for meth in (
            "power_cumulative_hazard",
            "shared_logit_shift_scale",
            "monotone_pav_curve",
        ):
            cm = oof_by_method[meth]
            if cm["monotonicity_violations"] > 0 or cm["probability_oob_count"] > 0:
                continue
            c_ibs = cm.get("ibs_24h_168h")
            c_ll = cm.get("mean_ipcw_log_loss")
            if (
                id_ibs is not None
                and c_ibs is not None
                and (id_ibs - c_ibs) >= T10_IMPROVEMENT_TOL_IBS
                and (best_ibs - c_ibs) > 0.0
                and (id_ll is None or c_ll is None or c_ll <= id_ll + 0.002)
            ):
                best_meth = meth
                best_ibs = c_ibs

        # Refit ONLY the selected calibration method on full eligible CAL partition
        all_idx = np.arange(len(d.x))
        if c_name.startswith("static_conditional_") and best_meth != "identity":
            base_fam = c_name.replace("static_conditional_", "")
            in_obj = cal_by_mode["intake"]
            in_mod = loaded["t08_bundles"]["intake"]["models"]["full"][base_fam]
            in_f = list(intake_tf.ablation_indices("full"))
            in_s_raw = predict_aft_survival_matrix(
                in_mod, in_obj.base.x[:, in_f], cal_horizons
            )
            final_params = _fit_survival_calibrator_on_arrays(
                in_s_raw,
                in_obj.base,
                np.arange(len(in_obj.base.x)),
                cal_eval_h_tuple,
                best_meth,  # type: ignore[arg-type]
            )
            cal_insample_s = _apply_static_conditional_with_calibrator(
                in_mod, final_params, intake_tf, cp_tf, d, cal_horizons
            )
        else:
            final_params = _fit_survival_calibrator_on_arrays(
                s_raw,
                d,
                all_idx,
                cal_eval_h_tuple,
                best_meth,  # type: ignore[arg-type]
            )
            cal_insample_s = apply_survival_calibrator(s_raw, final_params)

        key = f"{m_name}__{c_name}"
        frozen_survival_calibrators[key] = final_params
        survival_oof_reports[key] = {
            "mode": m_name,
            "base_model": c_name,
            "selected_method": best_meth,
            "final_frozen_params": final_params,
            "oof_by_method": oof_by_method,
            "subgroups_168h_oof": _evaluate_calibrated_subgroups(
                oof_preds_by_method[best_meth],
                cal_obj,
                loaded["transformers"][m_name],
                cal_eval_h_tuple,
            ),
        }
        cal_insample_diag[key] = {
            "in_sample_note": "Full-CAL refit diagnostic ONLY (never independent validation)",
            "metrics": _evaluate_survival_calibrator_predictions(
                cal_insample_s, d, cal_eval_h_tuple, train_prev
            ),
        }

        # Render reliability SVG for primary intake & conditional models
        if key in (
            "intake__lognormal",
            "intake__cox_ph",
            "checkpoint__static_conditional_loglogistic",
        ):
            raw_168 = id_m["horizons"].get("168", {})
            cal_168 = oof_by_method[best_meth]["horizons"].get("168", {})
            _render_reliability_svg(
                plots_dir / f"{key}_168h_reliability.svg",
                title=f"{m_name} {c_name} 168h (method={best_meth})",
                bins_raw=raw_168.get("reliability_bins", []),
                bins_cal=cal_168.get("reliability_bins", []),
                raw_ece=raw_168.get("ece"),
                cal_ece=cal_168.get("ece"),
            )

    # --- PART B: Coherent Competing-Risk Joint Hazard Calibration ---
    cr_methods: tuple[Literal["identity", "joint_hazard_scale", "power_cause_hazard"], ...] = (
        ("identity", "joint_hazard_scale")
        if quick
        else ("identity", "joint_hazard_scale", "power_cause_hazard")
    )
    competing_oof_reports: dict[str, Any] = {}
    frozen_competing_calibrators: dict[str, Any] = {}

    for m_name in ("intake", "checkpoint"):
        cal_obj = cal_by_mode[m_name]
        d = cal_obj.base
        folds = folds_by_mode[m_name]
        f_idx = list(loaded["transformers"][m_name].ablation_indices("full"))
        x_ab = d.x[:, f_idx]
        cr_mod = loaded["t08_bundles"][m_name]["models"]["full"]["competing_cox"]
        cr_targets = _build_competing_horizon_targets(
            cal_obj, km_admin_train, cal_eval_h_tuple
        )
        causes = [CAUSE_CODE_TO_NAME[c] for c in (1, 2, 3, 4)]

        cr_oof_by_method: dict[str, Any] = {}
        cr_oof_preds: dict[str, dict[str, Any]] = {}
        for cmeth in cr_methods:
            oof_s_all = np.ones((len(d.x), len(cal_horizons)), dtype=np.float64)
            oof_cifs = {
                c: np.zeros((len(d.x), len(cal_horizons)), dtype=np.float64) for c in causes
            }
            for f in range(5):
                val_idx = np.flatnonzero(folds == f)
                tr_mask = folds != f
                c_par = _fit_competing_calibrator_on_folds(
                    cr_mod, x_ab, cal_obj, cr_targets, tr_mask, cal_eval_h_tuple, cmeth
                )
                pr = _predict_competing_risk_with_calibrator(
                    cr_mod, x_ab[val_idx], cal_horizons, c_par
                )
                oof_s_all[val_idx] = pr["s_overall"]
                for cname in causes:
                    oof_cifs[cname][val_idx] = pr["cif_by_cause"][cname]
            oof_dict = {"s_overall": oof_s_all, "cif_by_cause": oof_cifs}
            cr_oof_preds[cmeth] = oof_dict
            cr_oof_by_method[cmeth] = _evaluate_competing_oof_probs(
                oof_dict, cal_obj, cr_targets, cal_eval_h_tuple, km_admin_train
            )

        # Select winning competing calibrator if conservation holds & OOF IBS improves
        id_cr = cr_oof_by_method["identity"]
        id_cibs = id_cr.get("mean_cause_ibs_24h_168h")
        best_cmeth = "identity"
        best_cibs = id_cibs if id_cibs is not None else 999.0
        for cmeth in cr_methods:
            if cmeth == "identity":
                continue
            ev_c = cr_oof_by_method[cmeth]
            cons = ev_c["probability_consistency"]
            if (
                cons["max_conservation_error"] > 1e-10
                or cons["survival_monotonicity_violations"] > 0
                or cons["cif_monotonicity_violations"] > 0
                or cons["out_of_bounds_count"] > 0
            ):
                continue
            c_ibs = ev_c.get("mean_cause_ibs_24h_168h")
            if (
                id_cibs is not None
                and c_ibs is not None
                and (id_cibs - c_ibs) >= T10_IMPROVEMENT_TOL_IBS
                and (best_cibs - c_ibs) > 0.0
            ):
                best_cmeth = cmeth
                best_cibs = c_ibs

        final_cr_par = _fit_competing_calibrator_on_folds(
            cr_mod,
            x_ab,
            cal_obj,
            cr_targets,
            np.ones(len(d.x), dtype=bool),
            cal_eval_h_tuple,
            best_cmeth,  # type: ignore[arg-type]
        )
        frozen_competing_calibrators[m_name] = final_cr_par
        competing_oof_reports[m_name] = {
            "selected_method": best_cmeth,
            "final_frozen_params": final_cr_par,
            "oof_by_method": cr_oof_by_method,
        }
        raw_c1_168 = id_cr["per_cause"]["SUBSTANTIVE_VERIFIED_RESOLUTION"]["horizons"].get(
            "168", {}
        )
        cal_c1_168 = cr_oof_by_method[best_cmeth]["per_cause"][
            "SUBSTANTIVE_VERIFIED_RESOLUTION"
        ]["horizons"].get("168", {})
        _render_reliability_svg(
            plots_dir / f"{m_name}_competing_f1_168h_reliability.svg",
            title=f"{m_name} Competing Cox F1 168h (method={best_cmeth})",
            bins_raw=raw_c1_168.get("reliability_bins", []),
            bins_cal=cal_c1_168.get("reliability_bins", []),
            raw_ece=raw_c1_168.get("ece"),
            cal_ece=cal_c1_168.get("ece"),
        )

    # --- PART C: Censor-Aware Uncertainty & Quantile Interval Calibration ---
    uncertainty_reports: dict[str, Any] = {}
    frozen_interval_calibrators: dict[str, Any] = {}

    interval_specs = [
        ("intake", "lognormal", (0.25, 0.75), 0.50),
        ("intake", "lognormal", (0.10, 0.90), 0.80),
        ("intake", "cox_ph", (0.25, 0.75), 0.50),
        ("intake", "quantile_hgb", (0.25, 0.75), 0.50),
        ("checkpoint", "loglogistic", (0.25, 0.75), 0.50),
        ("checkpoint", "loglogistic", (0.10, 0.90), 0.80),
        ("checkpoint", "weibull", (0.25, 0.75), 0.50),
        ("checkpoint", "quantile_hgb", (0.25, 0.75), 0.50),
    ]

    for m_name, b_mod, (ql, qh), nom in interval_specs:
        cal_obj = cal_by_mode[m_name]
        d = cal_obj.base
        folds = folds_by_mode[m_name]
        f_idx = list(loaded["transformers"][m_name].ablation_indices("full"))
        x_ab = d.x[:, f_idx]

        # Extract base quantiles without fabricating unsupported quantiles for Quantile HGB
        if b_mod == "quantile_hgb":
            if (ql, qh) != (0.25, 0.75) or "quantile_hgb" not in loaded["t07_models"][
                m_name
            ].get("full", {}):
                continue
            qmap = loaded["t07_models"][m_name]["full"]["quantile_hgb"]
            fq = list(qmap["0.5"]["record"]["feature_indices"])
            q_lo_raw = np.maximum(
                0.0,
                np.expm1(np.clip(qmap["0.25"]["estimator"].predict(d.x[:, fq]), -20.0, 12.0)),
            )
            q50_raw = np.maximum(
                0.0,
                np.expm1(np.clip(qmap["0.5"]["estimator"].predict(d.x[:, fq]), -20.0, 12.0)),
            )
            q_hi_raw = np.maximum(
                0.0,
                np.expm1(np.clip(qmap["0.75"]["estimator"].predict(d.x[:, fq]), -20.0, 12.0)),
            )
            est_lbl = "cause_specific_regression_quantile_research_only"
        elif b_mod == "cox_ph":
            s_d = raw_dense_cache[(m_name, "cox_ph")]
            q_lo_raw = _quantile_from_survival_curve(DENSE_QUANTILE_GRID, s_d, ql)
            q50_raw = _quantile_from_survival_curve(DENSE_QUANTILE_GRID, s_d, 0.50)
            q_hi_raw = _quantile_from_survival_curve(DENSE_QUANTILE_GRID, s_d, qh)
            est_lbl = "cause_specific_survival_quantile"
        else:
            mod = loaded["t08_bundles"][m_name]["models"]["full"][b_mod]
            qs = predict_aft_quantiles_hours(mod, x_ab, (ql, 0.50, qh))
            q_lo_raw, q50_raw, q_hi_raw = qs[ql], qs[0.50], qs[qh]
            est_lbl = "cause_specific_parametric_aft_quantile"

        lo_id, q50_id, hi_id = _apply_interval_calibrator(
            q_lo_raw, q50_raw, q_hi_raw, {"method": "identity_quantile"}
        )
        diag_id = _evaluate_interval_coverage_diagnostics(
            cal_obj, lo_id, q50_id, hi_id, nominal_coverage=nom, estimand_label=est_lbl
        )

        # Method 2: IPCW Conformalized log-scale margin via 5-fold grouped CAL OOF
        oof_lo_cqr = np.full(len(d.x), math.nan, dtype=np.float64)
        oof_hi_cqr = np.full(len(d.x), math.nan, dtype=np.float64)
        for f in range(5):
            val_idx = np.flatnonzero(folds == f)
            tr_mask = (folds != f) & d.is_supported
            cqr_par = _fit_ipcw_cqr_margin(
                d.observed_duration,
                d.event_observed,
                d.ipcw_event_weight,
                q_lo_raw,
                q_hi_raw,
                tr_mask,
                nominal_coverage=nom,
            )
            v_lo, _, v_hi = _apply_interval_calibrator(
                q_lo_raw[val_idx], q50_raw[val_idx], q_hi_raw[val_idx], cqr_par
            )
            oof_lo_cqr[val_idx] = v_lo
            oof_hi_cqr[val_idx] = v_hi
        diag_cqr = _evaluate_interval_coverage_diagnostics(
            cal_obj,
            oof_lo_cqr,
            q50_raw,
            oof_hi_cqr,
            nominal_coverage=nom,
            estimand_label=est_lbl,
        )

        # Method 3 (when survival calibrator changed curve): calibrated surv quantiles
        surv_key = f"{m_name}__{b_mod}"
        diag_sc: dict[str, Any] | None = None
        if (
            surv_key in frozen_survival_calibrators
            and frozen_survival_calibrators[surv_key]["method"] != "identity"
        ):
            s_d_cal = apply_survival_calibrator(
                raw_dense_cache[(m_name, b_mod)], frozen_survival_calibrators[surv_key]
            )
            sc_lo = _quantile_from_survival_curve(DENSE_QUANTILE_GRID, s_d_cal, ql)
            sc_50 = _quantile_from_survival_curve(DENSE_QUANTILE_GRID, s_d_cal, 0.50)
            sc_hi = _quantile_from_survival_curve(DENSE_QUANTILE_GRID, s_d_cal, qh)
            diag_sc = _evaluate_interval_coverage_diagnostics(
                cal_obj, sc_lo, sc_50, sc_hi, nominal_coverage=nom, estimand_label=est_lbl
            )

        # Select interval calibrator by IPCW coverage proximity without losing >15% support
        id_gap = abs(diag_id.get("ipcw_coverage_gap_vs_nominal") or 1.0)
        cqr_gap = abs(diag_cqr.get("ipcw_coverage_gap_vs_nominal") or 1.0)
        id_avail = float(diag_id.get("supported_interval_rate") or 0.0)
        cqr_avail = float(diag_cqr.get("supported_interval_rate") or 0.0)
        sel_int = (
            "ipcw_cqr_log_scale"
            if (
                diag_cqr.get("ipcw_estimated_coverage") is not None
                and cqr_gap + 0.01 < id_gap
                and cqr_avail >= id_avail - 0.15
                and diag_cqr["ordering_violations"] == 0
            )
            else "identity_quantile"
        )
        final_int_par = (
            _fit_ipcw_cqr_margin(
                d.observed_duration,
                d.event_observed,
                d.ipcw_event_weight,
                q_lo_raw,
                q_hi_raw,
                d.is_supported,
                nominal_coverage=nom,
            )
            if sel_int == "ipcw_cqr_log_scale"
            else {"method": "identity_quantile", "nominal_coverage": nom}
        )

        i_tag = f"{m_name}__{b_mod}__p{int(ql * 100)}_p{int(qh * 100)}"
        frozen_interval_calibrators[i_tag] = final_int_par
        uncertainty_reports[i_tag] = {
            "mode": m_name,
            "base_model": b_mod,
            "interval_label": f"p{int(ql * 100)}-p{int(qh * 100)}",
            "selected_method": sel_int,
            "final_frozen_params": final_int_par,
            "identity_quantile_oof": diag_id,
            "ipcw_cqr_log_scale_oof": diag_cqr,
            "calibrated_surv_quantiles_diag": diag_sc,
            "formal_coverage_guarantee_established": False,
        }

    # Observable Substantive-Resolution CIF Quantiles (Competing-Risk Cox)
    cif_quantile_reports: dict[str, Any] = {}
    for m_name in ("intake", "checkpoint"):
        cal_obj = cal_by_mode[m_name]
        d = cal_obj.base
        f_idx = list(loaded["transformers"][m_name].ablation_indices("full"))
        x_ab = d.x[:, f_idx]
        cr_mod = loaded["t08_bundles"][m_name]["models"]["full"]["competing_cox"]
        cr_par = frozen_competing_calibrators[m_name]
        pr_dense = _predict_competing_risk_with_calibrator(
            cr_mod, x_ab, DENSE_QUANTILE_GRID, cr_par
        )
        f1_dense = pr_dense["cif_by_cause"]["SUBSTANTIVE_VERIFIED_RESOLUTION"]
        q25_c = _quantile_from_survival_curve(DENSE_QUANTILE_GRID, 1.0 - f1_dense, 0.25)
        q50_c = _quantile_from_survival_curve(DENSE_QUANTILE_GRID, 1.0 - f1_dense, 0.50)
        q75_c = _quantile_from_survival_curve(DENSE_QUANTILE_GRID, 1.0 - f1_dense, 0.75)
        q10_c = _quantile_from_survival_curve(DENSE_QUANTILE_GRID, 1.0 - f1_dense, 0.10)
        q90_c = _quantile_from_survival_curve(DENSE_QUANTILE_GRID, 1.0 - f1_dense, 0.90)

        cif_quantile_reports[m_name] = {
            "p25_p75": _evaluate_interval_coverage_diagnostics(
                cal_obj,
                q25_c,
                q50_c,
                q75_c,
                nominal_coverage=0.50,
                estimand_label="observable_substantive_cif_quantile",
            ),
            "p10_p90": _evaluate_interval_coverage_diagnostics(
                cal_obj,
                q10_c,
                q50_c,
                q90_c,
                nominal_coverage=0.80,
                estimand_label="observable_substantive_cif_quantile",
            ),
            "competing_risk_cif_note": (
                "Competing exits (DUPLICATE_CLOSURE, CITIZEN_WITHDRAWAL, "
                "JURISDICTION_TRANSFER) prevent substantive CIF F_1(t|X) from reaching "
                "high quantiles (p75/p90) for a substantial fraction of cases; those "
                "quantiles explicitly remain null/UNAVAILABLE."
            ),
        }

    # --- PART D: Static Conditional vs Dedicated Checkpoint Selection Summary ---
    stat_ll_ibs = survival_oof_reports["checkpoint__static_conditional_loglogistic"][
        "oof_by_method"
    ][
        survival_oof_reports["checkpoint__static_conditional_loglogistic"]["selected_method"]
    ].get("ibs_24h_168h")
    ded_ll_ibs = survival_oof_reports["checkpoint__loglogistic"]["oof_by_method"][
        survival_oof_reports["checkpoint__loglogistic"]["selected_method"]
    ].get("ibs_24h_168h")
    ded_cox_ibs = survival_oof_reports["checkpoint__cox_ph"]["oof_by_method"][
        survival_oof_reports["checkpoint__cox_ph"]["selected_method"]
    ].get("ibs_24h_168h")
    best_ded_ibs = min(v for v in (ded_ll_ibs, ded_cox_ibs, 999.0) if v is not None)
    use_static_cond = (
        stat_ll_ibs is not None and float(stat_ll_ibs) <= float(best_ded_ibs) + 0.002
    )

    # --- PART E: Save Frozen Portable JSON Calibrator Bundle & Manifest ---
    dep_versions = {
        pkg: importlib.metadata.version(pkg)
        for pkg in ("numpy", "pyarrow", "pydantic", "scipy", "scikit-learn", "xgboost")
    }
    calibrator_bundle: dict[str, Any] = {
        "calibrator_version": T10_VERSION,
        "calibration_partition": "CAL",
        "splits_loaded": list(T10_ALLOWED_SPLITS),
        "preserved_untouched_splits": list(T10_PRESERVED_UNTOUCHED_SPLITS),
        "test_remained_sealed": True,
        "operational_status": "UNAVAILABLE",
        "provenance": feat_manifest["provenance"],
        "source_config_hash": feat_manifest["config_hash"],
        "source_dataset_hash": feat_manifest.get("source_dataset_hash", ""),
        "source_feature_manifest_sha256": _sha256_file(
            features_dir / "feature_matrix_manifest.json"
        ),
        "transformer_hashes": {
            "intake_sha256": intake_tf.metadata.metadata_sha256,
            "checkpoint_sha256": cp_tf.metadata.metadata_sha256,
        },
        "base_model_bundle_hashes": {
            "t06_intake_sha256": _sha256_file(loaded["t06_paths"]["intake"]),
            "t06_checkpoint_sha256": _sha256_file(loaded["t06_paths"]["checkpoint"]),
            "t08_intake_sha256": _sha256_file(loaded["t08_paths"]["intake"]),
            "t08_checkpoint_sha256": _sha256_file(loaded["t08_paths"]["checkpoint"]),
        },
        "supported_horizons": [int(h) for h in T10_CALIBRATION_HORIZONS],
        "unsupported_horizons": [2160],
        "subgroup_restrictions": {
            "safeguarding_unavailable_domains": ["CHILD_PROTECTION", "WOMEN_SAFETY"],
            "cybercrime_720h_unsupported": True,
            "min_screening_ess": T10_MIN_HORIZON_ESS,
        },
        "numerical_tolerances": {
            "probability_bounds": [1e-7, 1.0 - 1e-7],
            "conservation_tol": 1e-10,
            "monotonicity_tol": 1e-10,
        },
        "dependencies": dep_versions,
        "survival_calibrators": frozen_survival_calibrators,
        "competing_risk_calibrators": frozen_competing_calibrators,
        "interval_calibrators": frozen_interval_calibrators,
        "frozen_candidate_architecture": {
            "intake_survival_primary": "lognormal",
            "intake_survival_comparator": "cox_ph",
            "checkpoint_conditional_primary": (
                "static_conditional_loglogistic"
                if use_static_cond
                else "dedicated_loglogistic"
            ),
            "checkpoint_dedicated_comparators": ["loglogistic", "weibull", "cox_ph"],
            "competing_risk_primary": "competing_cox",
            "empirical_fallback_reference": "aalen_johansen",
            "point_benchmarks": ["ridge", "xgb"],
            "research_only_interval_comparator": "quantile_hgb",
            "statutory_sla_milestone_prediction": "UNIMPLEMENTED",
        },
    }
    raw_cb = json.dumps(
        calibrator_bundle, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    calibrator_bundle["calibrator_sha256"] = hashlib.sha256(raw_cb.encode("utf-8")).hexdigest()

    bundle_path = out_dir / "calibrator_v2_1_t10.json"
    bundle_path.write_text(_json_dumps_strict(calibrator_bundle), encoding="utf-8")

    # Full CAL assessment report (separating OOF metrics vs in-sample refit)
    eval_report: dict[str, Any] = {
        "calibrator_version": T10_VERSION,
        "splits_loaded": list(T10_ALLOWED_SPLITS),
        "preserved_untouched_splits": list(T10_PRESERVED_UNTOUCHED_SPLITS),
        "test_remained_sealed": True,
        "operational_status": "UNAVAILABLE",
        "epistemic_notice": (
            "CAL was used for grouped 5-fold cross-fitting and method selection; final refit "
            "metrics are in-sample diagnostics only. TEST remains sealed until T14."
        ),
        "cal_sample_summary": {
            m: {
                "total_rows": int(len(cal_by_mode[m].base.x)),
                "supported_rows": int(np.sum(cal_by_mode[m].base.is_supported)),
                "excluded_safeguarding_rows": int(np.sum(~cal_by_mode[m].base.is_supported)),
                "unique_case_groups": int(
                    len(set(cal_by_mode[m].base.case_group_id.tolist()))
                ),
            }
            for m in ("intake", "checkpoint")
        },
        "survival_calibration_oof": survival_oof_reports,
        "competing_risk_calibration_oof": competing_oof_reports,
        "uncertainty_interval_calibration_oof": uncertainty_reports,
        "competing_cif_quantile_availability": cif_quantile_reports,
        "conditional_vs_dedicated_decision": {
            "selected_rule": calibrator_bundle["frozen_candidate_architecture"][
                "checkpoint_conditional_primary"
            ],
            "static_loglogistic_oof_ibs": stat_ll_ibs,
            "dedicated_loglogistic_oof_ibs": ded_ll_ibs,
            "dedicated_cox_ph_oof_ibs": ded_cox_ibs,
        },
        "in_sample_full_cal_diagnostics": cal_insample_diag,
    }
    report_path = out_dir / "t10_cal_evaluation_report.json"
    report_path.write_text(_json_dumps_strict(eval_report), encoding="utf-8")

    art_records = [
        {
            "name": bundle_path.name,
            "sha256": _sha256_file(bundle_path),
            "size_bytes": bundle_path.stat().st_size,
            "format": "portable_calibrator_json",
        },
        {
            "name": report_path.name,
            "sha256": _sha256_file(report_path),
            "size_bytes": report_path.stat().st_size,
            "format": "portable_eval_report_json",
        },
    ]
    for svg_p in sorted(plots_dir.glob("*.svg")):
        art_records.append(
            {
                "name": f"reliability_plots/{svg_p.name}",
                "sha256": _sha256_file(svg_p),
                "size_bytes": svg_p.stat().st_size,
                "format": "svg_plot",
            }
        )

    man_doc: dict[str, Any] = {
        "calibrator_version": T10_VERSION,
        "calibrator_sha256": calibrator_bundle["calibrator_sha256"],
        "splits_loaded": list(T10_ALLOWED_SPLITS),
        "preserved_untouched_splits": list(T10_PRESERVED_UNTOUCHED_SPLITS),
        "test_remained_sealed": True,
        "operational_status": "UNAVAILABLE",
        "source_config_hash": feat_manifest["config_hash"],
        "source_feature_manifest_sha256": calibrator_bundle["source_feature_manifest_sha256"],
        "transformer_hashes": calibrator_bundle["transformer_hashes"],
        "base_model_bundle_hashes": calibrator_bundle["base_model_bundle_hashes"],
        "artifacts": art_records,
        "total_artifact_bytes": sum(a["size_bytes"] for a in art_records),
        "serialization_policy": "100% portable JSON + SVG plots; zero serving pickle/joblib.",
    }
    man_raw = json.dumps(man_doc, sort_keys=True, separators=(",", ":"), allow_nan=False)
    man_doc["manifest_sha256"] = hashlib.sha256(man_raw.encode("utf-8")).hexdigest()
    (out_dir / "t10_calibration_manifest.json").write_text(
        _json_dumps_strict(man_doc), encoding="utf-8"
    )
    return eval_report


def verify_and_load_calibrator_bundle(
    calibration_dir: Path,
    *,
    features_dir: Path,
    baselines_dir: Path,
    t08_dir: Path,
) -> dict[str, Any]:
    """Load and verify frozen T10 calibrator manifest, checksums, and compatibility."""
    man_path = calibration_dir / "t10_calibration_manifest.json"
    if not man_path.exists():
        raise CalibrationArtifactError(f"Missing T10 manifest: {man_path}")
    man = json.loads(man_path.read_text(encoding="utf-8"))
    for rec in man.get("artifacts", []):
        ap = calibration_dir / str(rec["name"])
        if not ap.exists() or _sha256_file(ap) != rec["sha256"]:
            raise CalibrationArtifactError(f"T10 artifact checksum mismatch: {rec['name']}")

    bundle = json.loads(
        (calibration_dir / "calibrator_v2_1_t10.json").read_text(encoding="utf-8")
    )
    _, in_tf, cp_tf = verify_and_load_feature_artifacts(features_dir)
    if (
        bundle["transformer_hashes"]["intake_sha256"] != in_tf.metadata.metadata_sha256
        or bundle["transformer_hashes"]["checkpoint_sha256"] != cp_tf.metadata.metadata_sha256
    ):
        raise CalibrationArtifactError("Incompatible T05 feature transformer version/hash")
    if bundle["base_model_bundle_hashes"]["t08_intake_sha256"] != _sha256_file(
        t08_dir / "intake_survival_v2_1_t08.json"
    ) or bundle["base_model_bundle_hashes"]["t06_intake_sha256"] != _sha256_file(
        baselines_dir / "intake_baselines_v2_1_t06.json"
    ):
        raise CalibrationArtifactError("Incompatible base model artifact hash")
    return bundle
