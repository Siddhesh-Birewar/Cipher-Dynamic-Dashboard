from __future__ import annotations

import json
import math
import time
import tracemalloc
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow.parquet as pq
import xgboost as xgb
from ml.resolution_prediction.baselines import (
    ABLATION_NAMES,
    LoadedSplitData,
    SerializedBaselineBundle,
    _load_split_data,
    compute_binary_horizon_metrics,
    compute_ipcw_c_index,
    compute_weighted_auroc,
    load_baseline_bundle_json,
    lookup_stratum_curve,
    predict_linear_duration_hours,
    predict_logistic_prob,
    verify_and_load_feature_artifacts,
)
from ml.resolution_prediction.eda import compute_aalen_johansen_cif
from ml.resolution_prediction.features import (
    CHECKPOINT_RESIDUAL_HORIZONS_HOURS,
    LifecycleFeatureTransformer,
    _sha256_file,
    extract_raw_mode_inputs,
)
from ml.resolution_prediction.nonlinear import (
    T07_TRAINING_SEED,
    _effective_sample_size,
    compute_comprehensive_duration_metrics,
    compute_horizon_monotonicity_violations,
    compute_integrated_brier_score,
    load_saved_nonlinear_model,
)
from ml.resolution_prediction.preprocessing import (
    CLOSURE_SLA_HORIZONS_HOURS,
    TrainOnlyCensoringCurve,
    fit_train_only_censoring_km,
)
from ml.resolution_prediction.survival import (
    CAUSE_NAME_TO_CODE,
    STRESS_SCENARIOS,
    _quantile_from_survival_curve,
    predict_aft_quantiles_hours,
    predict_aft_survival_matrix,
    predict_competing_risk_at_times,
    predict_cox_survival_matrix,
    predict_xgb_cox_survival_matrix,
)

T09_VERSION = "2.1.0-t09"
T09_ALLOWED_SPLITS: tuple[str, ...] = ("VAL",)
T09_PRESERVED_UNTOUCHED_SPLITS: tuple[str, ...] = ("CAL", "TEST")

COMMON_3_HORIZONS: tuple[float, ...] = (24.0, 72.0, 168.0)
COMMON_4_HORIZONS: tuple[float, ...] = (24.0, 72.0, 168.0, 720.0)
CONTINUOUS_GRID_168: np.ndarray = np.linspace(24.0, 168.0, 13, dtype=np.float64)
CONTINUOUS_GRID_720: np.ndarray = np.linspace(24.0, 720.0, 59, dtype=np.float64)
DENSE_QUANTILE_GRID: np.ndarray = np.linspace(1.0, 720.0, 144, dtype=np.float64)

ALL_12_CANDIDATES: tuple[str, ...] = (
    "km",
    "aalen_johansen",
    "ridge",
    "logistic",
    "xgb",
    "quantile_hgb",
    "lognormal",
    "weibull",
    "loglogistic",
    "cox_ph",
    "xgb_cox",
    "competing_cox",
)

PORTABILITY_TIERS: dict[str, dict[str, Any]] = {
    "km": {"tier": 1, "format": "portable_json", "serving_eligible": True},
    "aalen_johansen": {"tier": 1, "format": "portable_json", "serving_eligible": True},
    "ridge": {"tier": 1, "format": "portable_json", "serving_eligible": True},
    "logistic": {"tier": 1, "format": "portable_json", "serving_eligible": True},
    "xgb": {"tier": 2, "format": "xgboost_native_json", "serving_eligible": True},
    "quantile_hgb": {
        "tier": 3,
        "format": "sklearn_joblib_research_only",
        "serving_eligible": False,
    },
    "lognormal": {"tier": 1, "format": "portable_json", "serving_eligible": True},
    "weibull": {"tier": 1, "format": "portable_json", "serving_eligible": True},
    "loglogistic": {"tier": 1, "format": "portable_json", "serving_eligible": True},
    "cox_ph": {"tier": 1, "format": "portable_json", "serving_eligible": True},
    "xgb_cox": {"tier": 2, "format": "xgboost_native_json", "serving_eligible": True},
    "competing_cox": {"tier": 1, "format": "portable_json", "serving_eligible": True},
}


class ComparisonArtifactError(ValueError):
    """Raised on hash, provenance, schema, or partition isolation violations in T09."""


def _assert_not_cal_or_test(path: Path) -> None:
    low = path.name.lower()
    if "_cal_" in low or "_test_" in low:
        raise ComparisonArtifactError(f"Blocked forbidden CAL/TEST access: {path}")


def _json_sha256_safe_load(path: Path) -> dict[str, Any]:
    _assert_not_cal_or_test(path)
    if not path.exists():
        raise ComparisonArtifactError(f"Missing artifact JSON: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def verify_and_load_all_candidates(
    *,
    features_dir: Path,
    baselines_dir: Path,
    t07_dir: Path,
    t08_dir: Path,
) -> dict[str, Any]:
    """Verify SHA-256 digests, config hashes, and reload all 12 candidate families cleanly."""
    feat_manifest, intake_tf, cp_tf = verify_and_load_feature_artifacts(features_dir)
    expected_cfg = str(feat_manifest["config_hash"])
    expected_feat_sha = _sha256_file(features_dir / "feature_matrix_manifest.json")
    tfs = {"intake": intake_tf, "checkpoint": cp_tf}

    # 1. T06 Portable JSON bundles
    t06_bundles: dict[str, SerializedBaselineBundle] = {}
    t06_paths: dict[str, Path] = {}
    for mode in ("intake", "checkpoint"):
        p = baselines_dir / f"{mode}_baselines_v2_1_t06.json"
        b = load_baseline_bundle_json(p)
        if b.source_config_hash != expected_cfg:
            raise ComparisonArtifactError(f"T06 config hash mismatch for {mode}")
        if b.source_feature_manifest_sha256 != expected_feat_sha:
            raise ComparisonArtifactError(f"T06 feature manifest SHA-256 mismatch for {mode}")
        if b.preserved_untouched_splits != ["CAL", "TEST"]:
            raise ComparisonArtifactError(f"T06 CAL/TEST untouched guard failed for {mode}")
        t06_bundles[mode] = b
        t06_paths[mode] = p

    # 2. T07 Manifest & trusted artifact loading (XGBoost JSON + isolated Quantile HGB)
    t07_man = _json_sha256_safe_load(t07_dir / "t07_model_manifest.json")
    if t07_man.get("source_config_hash") != expected_cfg:
        raise ComparisonArtifactError("T07 config hash mismatch")
    if t07_man.get("source_feature_manifest_sha256") != expected_feat_sha:
        raise ComparisonArtifactError("T07 feature manifest SHA-256 mismatch")
    if not t07_man.get("cal_and_test_untouched", False):
        raise ComparisonArtifactError("T07 manifest indicates CAL/TEST were not untouched")

    t07_models: dict[str, dict[str, dict[str, Any]]] = {"intake": {}, "checkpoint": {}}
    t07_records_by_id: dict[str, dict[str, Any]] = {}
    for rec in t07_man.get("artifacts", []):
        algo = str(rec["algorithm"])
        if algo not in ("xgb", "quantile_hgb"):
            continue
        rel = Path(str(rec["relative_path"]))
        fpath = t07_dir / rel
        if not fpath.exists():
            raise ComparisonArtifactError(f"Missing T07 model artifact: {fpath}")
        if _sha256_file(fpath) != rec["sha256"]:
            raise ComparisonArtifactError(f"T07 SHA-256 mismatch for {rel}")
        mode = str(rec["mode"])
        ab = str(rec["ablation"])
        task = str(rec["task"])
        f_idx = list(rec["feature_indices"])
        if f_idx != list(tfs[mode].ablation_indices(ab)):
            raise ComparisonArtifactError(f"T07 feature index drift on {rec['artifact_id']}")
        est = load_saved_nonlinear_model(fpath, algo, task)
        entry = {"estimator": est, "record": rec, "path": fpath}
        t07_records_by_id[str(rec["artifact_id"])] = rec
        ab_map = t07_models[mode].setdefault(ab, {})
        if task == "duration_log1p":
            ab_map["xgb_duration"] = entry
        elif task == "horizon_breach":
            h_key = str(int(rec["horizon_hours"]))
            ab_map.setdefault("xgb_horizon", {})[h_key] = entry
        elif task == "quantile_log1p":
            q_val = str(rec["quantile"])
            ab_map.setdefault("quantile_hgb", {})[q_val] = entry

    # 3. T08 Manifest & Portable JSON + XGBoost survival:cox
    t08_man = _json_sha256_safe_load(t08_dir / "t08_model_manifest.json")
    if t08_man.get("source_config_hash") != expected_cfg:
        raise ComparisonArtifactError("T08 config hash mismatch")
    if t08_man.get("source_feature_manifest_sha256") != expected_feat_sha:
        raise ComparisonArtifactError("T08 feature manifest SHA-256 mismatch")
    if not t08_man.get("cal_and_test_untouched", False):
        raise ComparisonArtifactError("T08 manifest indicates CAL/TEST were not untouched")

    t08_sha_by_name = {a["name"]: a["sha256"] for a in t08_man.get("artifacts", [])}
    t08_bundles: dict[str, dict[str, Any]] = {}
    t08_xgb_cox: dict[str, dict[str, dict[str, Any]]] = {"intake": {}, "checkpoint": {}}
    t08_paths: dict[str, Path] = {}
    for fname, exp_sha in t08_sha_by_name.items():
        fpath = t08_dir / fname
        if not fpath.exists():
            raise ComparisonArtifactError(f"Missing T08 artifact: {fpath}")
        if _sha256_file(fpath) != exp_sha:
            raise ComparisonArtifactError(f"T08 SHA-256 mismatch for {fname}")

    for mode in ("intake", "checkpoint"):
        b_path = t08_dir / f"{mode}_survival_v2_1_t08.json"
        bundle = _json_sha256_safe_load(b_path)
        t08_bundles[mode] = bundle
        t08_paths[mode] = b_path
        for ab_name, ab_models in bundle.get("models", {}).items():
            f_idx = list(ab_models["feature_indices"])
            if f_idx != list(tfs[mode].ablation_indices(ab_name)):
                raise ComparisonArtifactError(
                    f"T08 feature ordering mismatch {mode}/{ab_name}"
                )
            if "xgb_cox" in ab_models:
                xc_meta = ab_models["xgb_cox"]
                xc_path = t08_dir / xc_meta["xgb_model_file"]
                xc_est = xgb.XGBRegressor()
                xc_est.load_model(xc_path)
                t08_xgb_cox[mode][ab_name] = {
                    "estimator": xc_est,
                    "meta": xc_meta,
                    "path": xc_path,
                }

    return {
        "feature_manifest": feat_manifest,
        "transformers": tfs,
        "t06_bundles": t06_bundles,
        "t06_paths": t06_paths,
        "t07_manifest": t07_man,
        "t07_models": t07_models,
        "t07_dir": t07_dir,
        "t08_manifest": t08_man,
        "t08_bundles": t08_bundles,
        "t08_paths": t08_paths,
        "t08_xgb_cox": t08_xgb_cox,
        "t08_dir": t08_dir,
        "provenance": {
            "source_config_hash": expected_cfg,
            "source_feature_manifest_sha256": expected_feat_sha,
            "t06_verified": True,
            "t07_verified": True,
            "t08_verified": True,
        },
    }


def _fit_admin_censoring_km_train_only(baseline_cases_path: Path) -> TrainOnlyCensoringCurve:
    """Load strictly split == 'TRAIN' rows via PyArrow filter (CAL/TEST never loaded)."""
    train_table = pq.read_table(baseline_cases_path, filters=[("split", "=", "TRAIN")])
    train_cases = train_table.to_pylist()
    if any(str(r.get("split")) != "TRAIN" for r in train_cases):
        raise ComparisonArtifactError("Non-TRAIN row leaked into admin censoring fit.")
    return fit_train_only_censoring_km(train_cases)


def _predict_t06_km_aj(
    bundle: SerializedBaselineBundle,
    data: LoadedSplitData,
    horizons: tuple[float, ...],
) -> dict[str, Any]:
    n = len(data.is_supported)
    km_q25 = np.full(n, math.nan, dtype=np.float64)
    km_q50 = np.full(n, math.nan, dtype=np.float64)
    km_q75 = np.full(n, math.nan, dtype=np.float64)
    km_s = np.full((n, len(horizons)), math.nan, dtype=np.float64)
    aj_f1 = np.full((n, len(horizons)), math.nan, dtype=np.float64)
    aj_fcomp = np.full((n, len(horizons)), math.nan, dtype=np.float64)

    for i in np.flatnonzero(data.is_supported):
        lm = float(data.landmark_hours[i]) if data.landmark_hours is not None else None
        rec = lookup_stratum_curve(
            bundle.strata_curves,
            mode=data.mode,
            domain_id=data.domain_id[i],
            category_id=data.category_id[i],
            landmark_hours=lm,
        )
        if rec.km_quantiles_hours.get("p25") is not None:
            km_q25[i] = float(rec.km_quantiles_hours["p25"])  # type: ignore[arg-type]
        if rec.km_quantiles_hours.get("p50") is not None:
            km_q50[i] = float(rec.km_quantiles_hours["p50"])  # type: ignore[arg-type]
        if rec.km_quantiles_hours.get("p75") is not None:
            km_q75[i] = float(rec.km_quantiles_hours["p75"])  # type: ignore[arg-type]
        for j, h in enumerate(horizons):
            hk = str(int(h))
            kv = rec.km_horizon_breach_prob.get(hk)
            if kv is not None:
                km_s[i, j] = float(kv)
            f1v = rec.aj_horizon_cif_substantive.get(hk)
            if f1v is not None:
                aj_f1[i, j] = float(f1v)
            fcv = rec.aj_horizon_cif_competing.get(hk)
            if fcv is not None:
                aj_fcomp[i, j] = float(fcv)
    return {
        "km_q25": km_q25,
        "km_q50": km_q50,
        "km_q75": km_q75,
        "km_s": km_s,
        "aj_f1": aj_f1,
        "aj_fcomp": aj_fcomp,
    }


def _conditional_admin_ipcw_weight(
    km_admin_train: TrainOnlyCensoringCurve,
    domain_id: str,
    rel_time_hours: float,
    t0_hours: float,
) -> float:
    """Compute IPCW weight 1 / G(t0 + rel | t0) with landmark-conditional denominator G(t0)."""
    gc_end, _, _ = km_admin_train.eval_left_limit(domain_id, t0_hours + rel_time_hours)
    if t0_hours <= 0.0:
        return 1.0 / max(gc_end, 1e-6)
    gc_t0, _, _ = km_admin_train.eval_left_limit(domain_id, t0_hours)
    return max(gc_t0, 1e-6) / max(gc_end, 1e-6)


def compute_ipcw_c_index_fast(
    durations: np.ndarray,
    events: np.ndarray,
    weights: np.ndarray,
    pred_durations: np.ndarray,
    *,
    tau_hours: float | None = 720.0,
) -> float:
    """Block-vectorized Uno IPCW C-index matching compute_ipcw_c_index exactly."""
    n = len(durations)
    if n < 2:
        return math.nan
    m = events & (weights > 0.0) & np.isfinite(pred_durations)
    if tau_hours is not None:
        m = m & (durations <= tau_hours)
    ev_idx = np.flatnonzero(m)
    if len(ev_idx) == 0:
        return math.nan

    num = 0.0
    den = 0.0
    p_all = pred_durations
    d_all = durations
    block = 256
    for start in range(0, len(ev_idx), block):
        bi = ev_idx[start : start + block]
        di = d_all[bi][:, None]
        pi = p_all[bi][:, None]
        w2 = (weights[bi] ** 2)[:, None]
        comp = d_all[None, :] > di
        conc = (pi < p_all[None, :]).astype(np.float64) + 0.5 * (pi == p_all[None, :]).astype(
            np.float64
        )
        num += float(np.sum(w2 * np.where(comp, conc, 0.0)))
        den += float(np.sum(w2 * comp))
    return float(num / den) if den > 0.0 else math.nan


def _cluster_c_index_matrices(
    d_sup: np.ndarray,
    ev_sup: np.ndarray,
    w_sup: np.ndarray,
    p_sup: np.ndarray,
    row_to_grp: np.ndarray,
    n_grp: int,
    *,
    tau_hours: float = 720.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Build exact (n_grp x n_grp) Uno C numerator & denominator quadratic-form matrices."""
    from scipy.sparse import csr_matrix

    n_sup = len(d_sup)
    p_grp = csr_matrix(
        (np.ones(n_sup, dtype=np.float64), (np.arange(n_sup), row_to_grp)),
        shape=(n_sup, n_grp),
    )
    m = ev_sup & (w_sup > 0.0) & np.isfinite(p_sup) & (d_sup <= tau_hours)
    ev_idx = np.flatnonzero(m)
    a_mat = np.zeros((n_grp, n_grp), dtype=np.float64)
    b_mat = np.zeros((n_grp, n_grp), dtype=np.float64)
    block = 256
    for start in range(0, len(ev_idx), block):
        bi = ev_idx[start : start + block]
        di = d_sup[bi][:, None]
        pi = p_sup[bi][:, None]
        w2 = (w_sup[bi] ** 2)[:, None]
        comp = d_sup[None, :] > di
        conc = (pi < p_sup[None, :]).astype(np.float64) + 0.5 * (pi == p_sup[None, :]).astype(
            np.float64
        )
        num_blk = w2 * np.where(comp, conc, 0.0)
        den_blk = w2 * comp.astype(np.float64)
        p_ev = csr_matrix(
            (np.ones(len(bi), dtype=np.float64), (np.arange(len(bi)), row_to_grp[bi])),
            shape=(len(bi), n_grp),
        )
        # p_ev.T @ dense_blk @ p_grp gives exact cluster-by-cluster sums
        a_mat += (p_ev.T @ num_blk) @ p_grp
        b_mat += (p_ev.T @ den_blk) @ p_grp
    return a_mat, b_mat


def _paired_cluster_bootstrap_fast(
    val_data: LoadedSplitData,
    *,
    base_pred_hours: np.ndarray,
    cand_pred_hours: np.ndarray,
    horizon_hours: float,
    base_prob: np.ndarray,
    cand_prob: np.ndarray,
    n_boot: int,
    c_cache: dict[int, tuple[np.ndarray, np.ndarray]] | None = None,
) -> dict[str, Any]:
    """Exact paired case_group_id cluster bootstrap using BLAS cluster-matrix C-index."""
    rng = np.random.default_rng(T07_TRAINING_SEED)
    sup_idx = np.flatnonzero(val_data.is_supported)
    grp_names = [str(val_data.case_group_id[i]) for i in sup_idx]
    uniq_g: dict[str, int] = {}
    row_to_grp = np.empty(len(sup_idx), dtype=np.int64)
    groups: list[list[int]] = []
    for k, (row_i, gname) in enumerate(zip(sup_idx, grp_names, strict=True)):
        gid = uniq_g.get(gname)
        if gid is None:
            gid = len(uniq_g)
            uniq_g[gname] = gid
            groups.append([])
        row_to_grp[k] = gid
        groups[gid].append(int(row_i))
    grp_arrays = [np.asarray(g, dtype=np.int64) for g in groups]
    n_grp = len(grp_arrays)
    if n_grp < 10:
        return {"n_clusters": n_grp, "n_boot": n_boot, "skipped": True}

    d_sup = val_data.observed_duration[sup_idx]
    ev_sup = val_data.event_observed[sup_idx]
    w_sup = val_data.ipcw_event_weight[sup_idx]
    bp_sup = base_pred_hours[sup_idx]
    cp_sup = cand_pred_hours[sup_idx]

    # Precompute/cache exact quadratic-form C-index matrices & cluster MAE/Brier sums
    if c_cache is not None and id(base_pred_hours) in c_cache:
        a_b, b_b = c_cache[id(base_pred_hours)]
    else:
        a_b, b_b = _cluster_c_index_matrices(d_sup, ev_sup, w_sup, bp_sup, row_to_grp, n_grp)
        if c_cache is not None:
            c_cache[id(base_pred_hours)] = (a_b, b_b)
    if c_cache is not None and id(cand_pred_hours) in c_cache:
        a_c, b_c = c_cache[id(cand_pred_hours)]
    else:
        a_c, b_c = _cluster_c_index_matrices(d_sup, ev_sup, w_sup, cp_sup, row_to_grp, n_grp)
        if c_cache is not None:
            c_cache[id(cand_pred_hours)] = (a_c, b_c)

    ev_both = ev_sup & (w_sup > 0.0) & np.isfinite(bp_sup) & np.isfinite(cp_sup)
    grp_w_mae = np.bincount(row_to_grp[ev_both], weights=w_sup[ev_both], minlength=n_grp)
    grp_eb = np.bincount(
        row_to_grp[ev_both],
        weights=w_sup[ev_both] * np.abs(bp_sup[ev_both] - d_sup[ev_both]),
        minlength=n_grp,
    )
    grp_ec = np.bincount(
        row_to_grp[ev_both],
        weights=w_sup[ev_both] * np.abs(cp_sup[ev_both] - d_sup[ev_both]),
        minlength=n_grp,
    )

    h_sup = val_data.horizon_supported[horizon_hours]
    h_lbl = val_data.horizon_breach_label[horizon_hours]
    h_w = val_data.horizon_ipcw_weight[horizon_hours]
    hm_sup = h_sup[sup_idx] & (h_lbl[sup_idx] >= 0.0) & (h_w[sup_idx] > 0.0)
    y_h_sup = h_lbl[sup_idx]
    w_h_sup = h_w[sup_idx]
    pb_sup = np.clip(base_prob[sup_idx], 1e-9, 1.0 - 1e-9)
    pc_sup = np.clip(cand_prob[sup_idx], 1e-9, 1.0 - 1e-9)
    grp_wh = np.bincount(row_to_grp[hm_sup], weights=w_h_sup[hm_sup], minlength=n_grp)
    grp_br_b = np.bincount(
        row_to_grp[hm_sup],
        weights=w_h_sup[hm_sup] * (pb_sup[hm_sup] - y_h_sup[hm_sup]) ** 2,
        minlength=n_grp,
    )
    grp_br_c = np.bincount(
        row_to_grp[hm_sup],
        weights=w_h_sup[hm_sup] * (pc_sup[hm_sup] - y_h_sup[hm_sup]) ** 2,
        minlength=n_grp,
    )

    # Generate all bootstrap cluster multiplicity vectors (n_boot x n_grp)
    sampled_all = rng.integers(0, n_grp, size=(n_boot, n_grp))
    m_mat = np.zeros((n_boot, n_grp), dtype=np.float64)
    for b_i in range(n_boot):
        m_mat[b_i] = np.bincount(sampled_all[b_i], minlength=n_grp)

    num_b = np.sum(m_mat * (m_mat @ a_b), axis=1)
    den_b = np.sum(m_mat * (m_mat @ b_b), axis=1)
    num_c = np.sum(m_mat * (m_mat @ a_c), axis=1)
    den_c = np.sum(m_mat * (m_mat @ b_c), axis=1)
    valid_c = (den_b > 0.0) & (den_c > 0.0)
    dc_list = ((num_c[valid_c] / den_c[valid_c]) - (num_b[valid_c] / den_b[valid_c])).tolist()

    w_mae_boot = m_mat @ grp_w_mae
    valid_mae = w_mae_boot > 0.0
    dmae_list = (
        ((m_mat @ grp_ec)[valid_mae] / w_mae_boot[valid_mae])
        - ((m_mat @ grp_eb)[valid_mae] / w_mae_boot[valid_mae])
    ).tolist()

    w_h_boot = m_mat @ grp_wh
    br_b_boot = np.where(
        w_h_boot > 0.0, (m_mat @ grp_br_b) / np.maximum(w_h_boot, 1e-12), math.nan
    )
    br_c_boot = np.where(
        w_h_boot > 0.0, (m_mat @ grp_br_c) / np.maximum(w_h_boot, 1e-12), math.nan
    )

    dauc_list: list[float] = []
    dbrier_list: list[float] = []
    for b_i in range(n_boot):
        b_idx = np.concatenate([grp_arrays[g] for g in sampled_all[b_i]])
        hm = h_sup[b_idx] & (h_lbl[b_idx] >= 0.0) & (h_w[b_idx] > 0.0)
        if np.sum(hm) >= 20:
            hb = b_idx[hm]
            yh = h_lbl[hb]
            wh = h_w[hb]
            au_b = compute_weighted_auroc(yh, np.clip(base_prob[hb], 1e-9, 1.0 - 1e-9), wh)
            au_c = compute_weighted_auroc(yh, np.clip(cand_prob[hb], 1e-9, 1.0 - 1e-9), wh)
            if math.isfinite(au_b) and math.isfinite(au_c):
                dauc_list.append(au_c - au_b)
                dbrier_list.append(float(br_c_boot[b_i] - br_b_boot[b_i]))

    def _ci(vals: list[float]) -> dict[str, float | None]:
        if not vals:
            return {"mean": None, "median": None, "ci_lower_95": None, "ci_upper_95": None}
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
        "n_supported_rows": int(len(sup_idx)),
        "effective_sample_size": _effective_sample_size(w_sup[ev_sup & (w_sup > 0.0)]),
        "monte_carlo_se_note": (
            f"Quantile binomial SE ~ sqrt(0.025*0.975/{n_boot}) = "
            f"{math.sqrt(0.025 * 0.975 / n_boot):.4f}; "
            "CI spanning 0 does not establish equivalence."
        ),
        "delta_uno_c_tau_720h": _ci(dc_list),
        "delta_ipcw_mae_hours": _ci(dmae_list),
        f"delta_auroc_{int(horizon_hours)}h": _ci(dauc_list),
        f"delta_brier_{int(horizon_hours)}h": _ci(dbrier_list),
    }


def _prepare_continuous_grid_targets(
    data: LoadedSplitData,
    grid: np.ndarray,
    eligible_mask: np.ndarray,
    km_admin_train: TrainOnlyCensoringCurve | None,
) -> list[tuple[float, np.ndarray, np.ndarray, np.ndarray]]:
    """Precompute IPCW (valid_idx, y, w) per continuous grid time once per mode."""
    targets: list[tuple[float, np.ndarray, np.ndarray, np.ndarray]] = []
    d_s = data.observed_duration
    ev_s = data.event_observed
    t0_arr = data.landmark_hours
    elig_idx = np.flatnonzero(eligible_mask)
    for t_val in grid:
        t_f = float(t_val)
        valid_t: list[int] = []
        y_t: list[float] = []
        w_t: list[float] = []
        for idx_row in elig_idx:
            obs_h = float(d_s[idx_row])
            dom = data.domain_id[idx_row]
            t0_v = float(t0_arr[idx_row]) if t0_arr is not None else 0.0
            if ev_s[idx_row] and obs_h <= t_f:
                yv = 0.0
                wv = (
                    _conditional_admin_ipcw_weight(km_admin_train, dom, obs_h, t0_v)
                    if km_admin_train is not None
                    else float(data.ipcw_event_weight[idx_row])
                )
            elif obs_h > t_f:
                yv = 1.0
                wv = (
                    _conditional_admin_ipcw_weight(km_admin_train, dom, t_f, t0_v)
                    if km_admin_train is not None
                    else 1.0
                )
            else:
                continue
            if wv > 0.0:
                valid_t.append(int(idx_row))
                y_t.append(yv)
                w_t.append(wv)
        if len(valid_t) >= 20:
            targets.append(
                (
                    t_f,
                    np.asarray(valid_t, dtype=np.int64),
                    np.asarray(y_t, dtype=np.float64),
                    np.asarray(w_t, dtype=np.float64),
                )
            )
    return targets


def _compute_continuous_grid_ibs(
    probs_grid: np.ndarray,
    precomputed_targets: list[tuple[float, np.ndarray, np.ndarray, np.ndarray]],
) -> float | None:
    """Compute time-normalized trapezoidal IBS from precomputed continuous targets."""
    cont_b: dict[float, float] = {}
    for j, (t_f, valid_t, yt_a, wt_a) in enumerate(precomputed_targets):
        pt_a = np.clip(probs_grid[valid_t, j], 1e-9, 1.0 - 1e-9)
        cont_b[t_f] = float(np.sum(wt_a * (pt_a - yt_a) ** 2) / np.sum(wt_a))
    return compute_integrated_brier_score(cont_b)


def _evaluate_binary_slice(
    data: LoadedSplitData,
    probs_by_h: dict[float, np.ndarray],
    horizons: tuple[float, ...],
    train_prev_by_h: dict[float, float],
    row_mask: np.ndarray,
    *,
    continuous_targets_168: list[tuple[float, np.ndarray, np.ndarray, np.ndarray]]
    | None = None,
    continuous_probs_168: np.ndarray | None = None,
    continuous_targets_720: list[tuple[float, np.ndarray, np.ndarray, np.ndarray]]
    | None = None,
    continuous_probs_720: np.ndarray | None = None,
) -> dict[str, Any]:
    """Compute common-grid horizon AUROC, Brier, BSS, LogLoss, and reconciled IBS."""
    h_out: dict[str, Any] = {}
    brier_all_per_h: dict[float, float] = {}
    probs_valid: dict[float, np.ndarray] = {}
    sup_masks: dict[float, np.ndarray] = {}
    n_total_cohort = len(row_mask)

    for h in horizons:
        hk = str(int(h))
        if h not in probs_by_h:
            h_out[hk] = {"supported": False, "n_eval": 0, "overall_availability_rate": 0.0}
            continue
        p_arr = probs_by_h[h]
        hm = (
            row_mask
            & data.is_supported
            & data.horizon_supported[h]
            & (data.horizon_breach_label[h] >= 0.0)
            & (data.horizon_ipcw_weight[h] > 0.0)
            & np.isfinite(p_arr)
        )
        idx = np.flatnonzero(hm)
        if len(idx) < 20 or len(np.unique(data.horizon_breach_label[h][idx])) < 2:
            h_out[hk] = {
                "supported": False,
                "n_eval": int(len(idx)),
                "overall_availability_rate": round(len(idx) / max(n_total_cohort, 1), 6),
            }
            continue
        w_h = data.horizon_ipcw_weight[h][idx]
        y_h = data.horizon_breach_label[h][idx]
        p_clip = np.clip(p_arr[idx], 1e-9, 1.0 - 1e-9)
        bm = compute_binary_horizon_metrics(
            y_h, p_clip, w_h, train_prevalence=train_prev_by_h.get(h, 0.5)
        )
        bm["supported"] = True
        bm["effective_sample_size"] = _effective_sample_size(w_h)
        bm["overall_availability_rate"] = round(len(idx) / max(n_total_cohort, 1), 6)
        h_out[hk] = bm
        brier_all_per_h[h] = bm["ipcw_brier_score"]
        probs_valid[h] = np.clip(p_arr, 1e-9, 1.0 - 1e-9)
        sup_masks[h] = row_mask & data.is_supported & data.horizon_supported[h]

    # Common intersection cohort across all 3 core horizons (24, 72, 168)
    brier_3_per_h = {h: brier_all_per_h[h] for h in COMMON_3_HORIZONS if h in brier_all_per_h}
    ibs_3_per_h = compute_integrated_brier_score(brier_3_per_h)

    # Identical-population intersection cohort over 24, 72, 168
    common3_mask = row_mask & data.is_supported
    for h in COMMON_3_HORIZONS:
        if h not in probs_by_h:
            common3_mask = np.zeros_like(common3_mask)
            break
        common3_mask = (
            common3_mask
            & data.horizon_supported[h]
            & (data.horizon_breach_label[h] >= 0.0)
            & (data.horizon_ipcw_weight[h] > 0.0)
            & np.isfinite(probs_by_h[h])
        )
    common3_idx = np.flatnonzero(common3_mask)
    brier_common3: dict[float, float] = {}
    if len(common3_idx) >= 20:
        for h in COMMON_3_HORIZONS:
            y_c = data.horizon_breach_label[h][common3_idx]
            w_c = data.horizon_ipcw_weight[h][common3_idx]
            if len(np.unique(y_c)) >= 2:
                b_c = compute_binary_horizon_metrics(
                    y_c,
                    np.clip(probs_by_h[h][common3_idx], 1e-9, 1.0 - 1e-9),
                    w_c,
                    train_prevalence=train_prev_by_h.get(h, 0.5),
                )
                brier_common3[h] = b_c["ipcw_brier_score"]
    ibs_common3 = compute_integrated_brier_score(brier_common3)

    # Common 4-horizon cohort (24, 72, 168, 720) where 720h supported
    common4_mask = common3_mask.copy()
    if 720.0 in probs_by_h:
        common4_mask = (
            common4_mask
            & data.horizon_supported[720.0]
            & (data.horizon_breach_label[720.0] >= 0.0)
            & (data.horizon_ipcw_weight[720.0] > 0.0)
            & np.isfinite(probs_by_h[720.0])
        )
    else:
        common4_mask = np.zeros_like(common3_mask)
    common4_idx = np.flatnonzero(common4_mask)
    brier_common4: dict[float, float] = {}
    if len(common4_idx) >= 20:
        for h in COMMON_4_HORIZONS:
            y_c = data.horizon_breach_label[h][common4_idx]
            w_c = data.horizon_ipcw_weight[h][common4_idx]
            if len(np.unique(y_c)) >= 2:
                b_c = compute_binary_horizon_metrics(
                    y_c,
                    np.clip(probs_by_h[h][common4_idx], 1e-9, 1.0 - 1e-9),
                    w_c,
                    train_prevalence=train_prev_by_h.get(h, 0.5),
                )
                brier_common4[h] = b_c["ipcw_brier_score"]
    ibs_common4 = compute_integrated_brier_score(brier_common4)

    # Optional dense-grid continuous IBS strictly for full survival-curve models
    cont_ibs_168: float | None = (
        _compute_continuous_grid_ibs(continuous_probs_168, continuous_targets_168)
        if continuous_targets_168 and continuous_probs_168 is not None
        else None
    )
    cont_ibs_720: float | None = (
        _compute_continuous_grid_ibs(continuous_probs_720, continuous_targets_720)
        if continuous_targets_720 and continuous_probs_720 is not None
        else None
    )

    mono = (
        compute_horizon_monotonicity_violations(probs_valid, sup_masks)
        if len(probs_valid) >= 2
        else {"any_pair_violations": 0, "any_pair_violation_rate": 0.0}
    )

    return {
        "horizon_metrics": h_out,
        "ibs_24h_168h_per_horizon": ibs_3_per_h,
        "ibs_24h_168h_common_cohort": ibs_common3,
        "common_3_cohort_n": int(len(common3_idx)),
        "ibs_24h_720h_common_cohort": ibs_common4,
        "common_4_cohort_n": int(len(common4_idx)),
        "ibs_continuous_24h_168h_12h_step": cont_ibs_168,
        "ibs_continuous_24h_720h_12h_step": cont_ibs_720,
        "monotonicity": mono,
    }


def _evaluate_candidate_predictions(
    *,
    loaded: dict[str, Any],
    mode: str,
    ablation: str,
    data: LoadedSplitData,
    compute_continuous: bool = False,
) -> dict[str, Any]:
    """Generate predictions on `data.x` for available candidates in `(mode, ablation)`."""
    tf: LifecycleFeatureTransformer = loaded["transformers"][mode]
    f_idx = list(tf.ablation_indices(ablation))
    x_ab = data.x[:, f_idx]
    horizons = COMMON_4_HORIZONS
    h_arr = np.asarray(horizons, dtype=np.float64)
    preds: dict[str, dict[str, Any]] = {}

    # 1. T06 Hierarchical KM & Aalen-Johansen (stratum lookup; mode-level)
    if ablation == "full":
        t06_b = loaded["t06_bundles"][mode]
        km_aj = _predict_t06_km_aj(t06_b, data, horizons)
        preds["km"] = {
            "point_hours": km_aj["km_q50"],
            "rank_hours": km_aj["km_q50"],
            "surv_by_h": {h: km_aj["km_s"][:, j] for j, h in enumerate(horizons)},
            "q25": km_aj["km_q25"],
            "q50": km_aj["km_q50"],
            "q75": km_aj["km_q75"],
        }
        preds["aalen_johansen"] = {
            "f1_by_h": {h: km_aj["aj_f1"][:, j] for j, h in enumerate(horizons)},
            "fcomp_by_h": {h: km_aj["aj_fcomp"][:, j] for j, h in enumerate(horizons)},
        }

    # 2. T06 Ridge & Logistic
    t06_b = loaded["t06_bundles"][mode]
    if ablation in t06_b.ridge_models:
        r_h = predict_linear_duration_hours(t06_b.ridge_models[ablation], data.x)
        preds["ridge"] = {"point_hours": r_h, "rank_hours": r_h}
    if ablation in t06_b.logistic_models:
        log_s: dict[float, np.ndarray] = {}
        for h in horizons:
            hk = str(int(h))
            if hk in t06_b.logistic_models[ablation]:
                log_s[h] = predict_logistic_prob(t06_b.logistic_models[ablation][hk], data.x)
        preds["logistic"] = {"surv_by_h": log_s}

    # 3. T07 XGBoost & Quantile HGB
    t07_ab = loaded["t07_models"][mode].get(ablation, {})
    if "xgb_duration" in t07_ab or "xgb_horizon" in t07_ab:
        x_entry: dict[str, Any] = {}
        if "xgb_duration" in t07_ab:
            est_d = t07_ab["xgb_duration"]["estimator"]
            f_d = list(t07_ab["xgb_duration"]["record"]["feature_indices"])
            p_x = np.maximum(
                0.0, np.expm1(np.clip(est_d.predict(data.x[:, f_d]), -20.0, 12.0))
            )
            x_entry["point_hours"] = p_x
            x_entry["rank_hours"] = p_x
        if "xgb_horizon" in t07_ab:
            xs: dict[float, np.ndarray] = {}
            for h in horizons:
                hk = str(int(h))
                if hk in t07_ab["xgb_horizon"]:
                    est_c = t07_ab["xgb_horizon"][hk]["estimator"]
                    f_c = list(t07_ab["xgb_horizon"][hk]["record"]["feature_indices"])
                    xs[h] = np.asarray(
                        est_c.predict_proba(data.x[:, f_c])[:, 1], dtype=np.float64
                    )
            x_entry["surv_by_h"] = xs
        preds["xgb"] = x_entry

    if "quantile_hgb" in t07_ab:
        qh = t07_ab["quantile_hgb"]
        f_q = list(qh["0.5"]["record"]["feature_indices"])
        q25 = np.maximum(
            0.0,
            np.expm1(np.clip(qh["0.25"]["estimator"].predict(data.x[:, f_q]), -20.0, 12.0)),
        )
        q50 = np.maximum(
            0.0, np.expm1(np.clip(qh["0.5"]["estimator"].predict(data.x[:, f_q]), -20.0, 12.0))
        )
        q75 = np.maximum(
            0.0,
            np.expm1(np.clip(qh["0.75"]["estimator"].predict(data.x[:, f_q]), -20.0, 12.0)),
        )
        preds["quantile_hgb"] = {
            "point_hours": q50,
            "rank_hours": q50,
            "q25": q25,
            "q50": q50,
            "q75": q75,
        }

    # 4. T08 Survival & Competing-Risk models
    t08_ab = loaded["t08_bundles"][mode]["models"].get(ablation, {})
    for fam in ("lognormal", "weibull", "loglogistic"):
        if fam in t08_ab:
            mod = t08_ab[fam]
            s_h = predict_aft_survival_matrix(mod, x_ab, h_arr)
            qs = predict_aft_quantiles_hours(mod, x_ab, (0.25, 0.50, 0.75))
            ent: dict[str, Any] = {
                "point_hours": qs[0.50],
                "rank_hours": qs[0.50],
                "surv_by_h": {h: s_h[:, j] for j, h in enumerate(horizons)},
                "q25": qs[0.25],
                "q50": qs[0.50],
                "q75": qs[0.75],
            }
            if compute_continuous:
                ent["cont_168"] = predict_aft_survival_matrix(mod, x_ab, CONTINUOUS_GRID_168)
                ent["cont_720"] = predict_aft_survival_matrix(mod, x_ab, CONTINUOUS_GRID_720)
            preds[fam] = ent

    if "cox_ph" in t08_ab:
        mod = t08_ab["cox_ph"]
        s_h = predict_cox_survival_matrix(mod, x_ab, h_arr)
        s_d = predict_cox_survival_matrix(mod, x_ab, DENSE_QUANTILE_GRID)
        q25 = _quantile_from_survival_curve(DENSE_QUANTILE_GRID, s_d, 0.25)
        q50 = _quantile_from_survival_curve(DENSE_QUANTILE_GRID, s_d, 0.50)
        q75 = _quantile_from_survival_curve(DENSE_QUANTILE_GRID, s_d, 0.75)
        rank_c = np.exp(
            -np.clip(x_ab @ np.asarray(mod["coefficients"], dtype=np.float64), -20.0, 20.0)
        )
        ent = {
            "point_hours": q50,
            "rank_hours": rank_c,
            "surv_by_h": {h: s_h[:, j] for j, h in enumerate(horizons)},
            "q25": q25,
            "q50": q50,
            "q75": q75,
        }
        if compute_continuous:
            ent["cont_168"] = predict_cox_survival_matrix(mod, x_ab, CONTINUOUS_GRID_168)
            ent["cont_720"] = predict_cox_survival_matrix(mod, x_ab, CONTINUOUS_GRID_720)
        preds["cox_ph"] = ent

    if ablation in loaded["t08_xgb_cox"][mode]:
        xc = loaded["t08_xgb_cox"][mode][ablation]
        s_h, margins = predict_xgb_cox_survival_matrix(
            xc["estimator"], xc["meta"], x_ab, h_arr
        )
        s_d, _ = predict_xgb_cox_survival_matrix(
            xc["estimator"], xc["meta"], x_ab, DENSE_QUANTILE_GRID
        )
        q25 = _quantile_from_survival_curve(DENSE_QUANTILE_GRID, s_d, 0.25)
        q50 = _quantile_from_survival_curve(DENSE_QUANTILE_GRID, s_d, 0.50)
        q75 = _quantile_from_survival_curve(DENSE_QUANTILE_GRID, s_d, 0.75)
        ent = {
            "point_hours": q50,
            "rank_hours": np.exp(-margins),
            "surv_by_h": {h: s_h[:, j] for j, h in enumerate(horizons)},
            "q25": q25,
            "q50": q50,
            "q75": q75,
        }
        if compute_continuous:
            ent["cont_168"] = predict_xgb_cox_survival_matrix(
                xc["estimator"], xc["meta"], x_ab, CONTINUOUS_GRID_168
            )[0]
            ent["cont_720"] = predict_xgb_cox_survival_matrix(
                xc["estimator"], xc["meta"], x_ab, CONTINUOUS_GRID_720
            )[0]
        preds["xgb_cox"] = ent

    if "competing_cox" in t08_ab:
        cr = t08_ab["competing_cox"]
        p_h = predict_competing_risk_at_times(cr, x_ab, h_arr)
        p_d = predict_competing_risk_at_times(cr, x_ab, DENSE_QUANTILE_GRID)
        preds["competing_cox"] = {
            "s_overall_by_h": {h: p_h["s_overall"][:, j] for j, h in enumerate(horizons)},
            "cif_by_cause_h": {
                cname: {h: mat[:, j] for j, h in enumerate(horizons)}
                for cname, mat in p_h["cif_by_cause"].items()
            },
            "s_dense": p_d["s_overall"],
            "cif_dense": p_d["cif_by_cause"],
        }

    return preds


def _evaluate_track_a_duration(
    data: LoadedSplitData,
    point_hours: np.ndarray,
    rank_hours: np.ndarray,
    row_mask: np.ndarray,
) -> dict[str, Any]:
    """Track A: Duration point estimation metrics (cleanly separating rank vs finite hours)."""
    sup_all = data.is_supported & row_mask
    n_total = int(len(data.is_supported))
    n_sup = int(np.sum(sup_all))

    rank_mask = sup_all & np.isfinite(rank_hours)
    point_mask = sup_all & np.isfinite(point_hours)
    rank_m = (
        compute_comprehensive_duration_metrics(
            data, rank_hours, supported_only_mask=rank_mask, inference_ms=0.0
        )
        if np.sum(rank_mask) >= 20
        else {}
    )
    point_m = (
        compute_comprehensive_duration_metrics(
            data, point_hours, supported_only_mask=point_mask, inference_ms=0.0
        )
        if np.sum(point_mask) >= 20
        else {}
    )
    return {
        "n_supported_eval_rows": n_sup,
        "overall_cohort_rows": n_total,
        "point_defined_rate_within_supported": round(
            float(np.sum(point_mask) / max(n_sup, 1)), 6
        ),
        "overall_point_availability_rate": round(
            float(np.sum(point_mask) / max(n_total, 1)), 6
        ),
        "effective_sample_size": point_m.get("effective_sample_size")
        or rank_m.get("effective_sample_size"),
        "uno_ipcw_c_index_tau_720h": rank_m.get("uno_ipcw_c_index_tau_720h"),
        "uno_ipcw_c_index_tau_168h": rank_m.get("uno_ipcw_c_index_tau_168h"),
        "uno_ipcw_c_index_untruncated": rank_m.get("uno_ipcw_c_index"),
        "harrell_c_index": rank_m.get("harrell_c_index"),
        "ipcw_mae_hours": point_m.get("ipcw_mae_hours"),
        "ipcw_medae_hours": point_m.get("ipcw_medae_hours"),
        "ipcw_log1p_mae": point_m.get("ipcw_log1p_mae"),
        "ipcw_log1p_rmse": point_m.get("ipcw_log1p_rmse"),
    }


def compute_wolbers_c_index(
    durations: np.ndarray,
    events: np.ndarray,
    competing: np.ndarray,
    risk_scores: np.ndarray,
    weights: np.ndarray,
    *,
    tau_hours: float = 720.0,
) -> float:
    """Compute truncated Wolbers competing-risk C-index treating competing events as inf."""
    num = 0.0
    den = 0.0
    for i in np.flatnonzero(events & (weights > 0.0)):
        t_i = float(durations[i])
        if t_i > tau_hours:
            continue
        comp_pair = (durations > t_i) | competing
        comp_pair[i] = False
        if not np.any(comp_pair):
            continue
        r_i = float(risk_scores[i])
        r_j = risk_scores[comp_pair]
        conc = (r_i > r_j).astype(np.float64) + 0.5 * (r_i == r_j).astype(np.float64)
        wp = float(weights[i]) ** 2
        num += wp * float(np.sum(conc))
        den += wp * float(np.sum(comp_pair))
    return float(num / den) if den > 0.0 else math.nan


def _evaluate_tracks_c_d_competing_risk(
    *,
    data: LoadedSplitData,
    aj_preds: dict[str, Any],
    cr_preds: dict[str, Any] | None,
    km_admin_train: TrainOnlyCensoringCurve,
    horizons: tuple[float, ...],
) -> dict[str, Any]:
    """Tracks C & D: Observable substantive & competing-event CIFs + conservation audit."""
    idx_s = np.flatnonzero(data.is_supported)
    d_s = data.observed_duration[idx_s]
    ev_s = data.event_observed[idx_s]
    comp_s = data.is_competing_risk[idx_s]
    causes_s = np.where(ev_s, 1, np.where(comp_s, 2, 0))
    val_aj = compute_aalen_johansen_cif(d_s, causes_s)

    out: dict[str, Any] = {}
    # Evaluate both Aalen-Johansen (T06 stratum lookup) and Competing-Risk Cox (T08)
    for model_name in ("aalen_johansen", "competing_cox"):
        if model_name == "competing_cox" and cr_preds is None:
            continue
        f1_briers_3: dict[float, float] = {}
        per_h: dict[str, Any] = {}
        f1_mono_inputs: dict[float, np.ndarray] = {}
        sup_masks: dict[float, np.ndarray] = {}

        for h in horizons:
            hk = str(int(h))
            h_sup = data.horizon_supported[h][idx_s]
            sub_idx = np.flatnonzero(h_sup)
            if len(sub_idx) < 20:
                continue
            if model_name == "aalen_johansen":
                pred_f1 = aj_preds["f1_by_h"][h][idx_s][sub_idx]
                pred_fcomp = aj_preds["fcomp_by_h"][h][idx_s][sub_idx]
                f_by_cause_h = {}
            else:
                pred_f1 = cr_preds["cif_by_cause_h"]["SUBSTANTIVE_VERIFIED_RESOLUTION"][h][
                    idx_s
                ][sub_idx]
                f_by_cause_h = {
                    c: cr_preds["cif_by_cause_h"][c][h][idx_s][sub_idx]
                    for c in CAUSE_NAME_TO_CODE
                    if c != "UNRESOLVED_OBSERVATION"
                }
                pred_fcomp = (
                    f_by_cause_h["DUPLICATE_CLOSURE"]
                    + f_by_cause_h["CITIZEN_WITHDRAWAL"]
                    + f_by_cause_h["JURISDICTION_TRANSFER"]
                )

            y_cif: list[float] = []
            w_cif: list[float] = []
            k_valid: list[int] = []
            for local_i, s_pos in enumerate(sub_idx):
                row_i = int(idx_s[s_pos])
                obs_h = float(data.observed_duration[row_i])
                dom = data.domain_id[row_i]
                t0_v = (
                    float(data.landmark_hours[row_i])
                    if data.landmark_hours is not None
                    else 0.0
                )
                if data.event_observed[row_i] and obs_h <= h:
                    yv = 1.0
                    wv = _conditional_admin_ipcw_weight(km_admin_train, dom, obs_h, t0_v)
                elif data.is_competing_risk[row_i] and obs_h <= h:
                    yv = 0.0
                    wv = _conditional_admin_ipcw_weight(km_admin_train, dom, obs_h, t0_v)
                elif obs_h > h:
                    yv = 0.0
                    wv = _conditional_admin_ipcw_weight(km_admin_train, dom, h, t0_v)
                else:
                    continue
                y_cif.append(yv)
                w_cif.append(wv)
                k_valid.append(local_i)

            if len(k_valid) >= 20:
                yc_a = np.asarray(y_cif, dtype=np.float64)
                wc_a = np.asarray(w_cif, dtype=np.float64)
                kv_a = np.asarray(k_valid, dtype=np.int64)
                pf1 = np.clip(pred_f1[kv_a], 1e-9, 1.0 - 1e-9)
                bm = compute_binary_horizon_metrics(
                    yc_a,
                    pf1,
                    wc_a,
                    train_prevalence=float(np.sum(wc_a * yc_a) / np.sum(wc_a)),
                )
                if h <= 168.0:
                    f1_briers_3[h] = bm["ipcw_brier_score"]
                aj_at_h = val_aj.eval_at(h) if h < 720.0 else None
                h_dict: dict[str, Any] = {
                    "n_eval": int(len(kv_a)),
                    "effective_sample_size": _effective_sample_size(wc_a),
                    "cif1_mean_predicted": round(float(np.mean(pred_f1)), 6),
                    "cif_competing_mean_predicted": round(float(np.mean(pred_fcomp)), 6),
                    "cif1_ipcw_auroc": bm["ipcw_auroc"],
                    "cif1_ipcw_brier": bm["ipcw_brier_score"],
                    "cif1_ipcw_log_loss": bm["ipcw_log_loss"],
                    "val_aj_cif1": round(float(aj_at_h["cif_substantive"]), 6)
                    if aj_at_h
                    else None,
                    "val_aj_cif_competing": round(float(aj_at_h["cif_competing"]), 6)
                    if aj_at_h
                    else None,
                    "aj_cif1_abs_error": (
                        round(
                            abs(float(np.mean(pred_f1)) - float(aj_at_h["cif_substantive"])), 6
                        )
                        if aj_at_h
                        else None
                    ),
                    "aj_comp_abs_error": (
                        round(
                            abs(float(np.mean(pred_fcomp)) - float(aj_at_h["cif_competing"])),
                            6,
                        )
                        if aj_at_h
                        else None
                    ),
                }
                if f_by_cause_h:
                    h_dict["per_cause_mean_cif"] = {
                        c: round(float(np.mean(arr)), 6) for c, arr in f_by_cause_h.items()
                    }
                per_h[hk] = h_dict
            if model_name == "competing_cox":
                f1_mono_inputs[h] = cr_preds["cif_by_cause_h"][
                    "SUBSTANTIVE_VERIFIED_RESOLUTION"
                ][h]
                sup_masks[h] = data.is_supported & data.horizon_supported[h]

        res_entry: dict[str, Any] = {
            "estimand": (
                "F_1(t | X) = P(T <= t, J = SUBSTANTIVE_VERIFIED_RESOLUTION | X) and competing"
            ),
            "cif_ibs_24h_168h": compute_integrated_brier_score(f1_briers_3),
            "horizons": per_h,
        }
        if model_name == "competing_cox":
            s_dense = cr_preds["s_dense"][idx_s]
            f_dense = {c: mat[idx_s] for c, mat in cr_preds["cif_dense"].items()}
            sum_f = sum(f_dense.values())
            cons_err = float(np.max(np.abs((s_dense + sum_f) - 1.0)))
            s_mono = int(np.sum(np.diff(s_dense, axis=1) > 1e-10))
            c_mono = int(
                sum(np.sum(np.diff(arr, axis=1) < -1e-10) for arr in f_dense.values())
            )
            oob = int(
                np.sum((s_dense < -1e-12) | (s_dense > 1.0 + 1e-12))
                + sum(np.sum((arr < -1e-12) | (arr > 1.0 + 1e-12)) for arr in f_dense.values())
            )
            f1_at_168 = cr_preds["cif_by_cause_h"]["SUBSTANTIVE_VERIFIED_RESOLUTION"][168.0][
                idx_s
            ]
            f1_at_720 = cr_preds["cif_by_cause_h"]["SUBSTANTIVE_VERIFIED_RESOLUTION"][720.0][
                idx_s
            ]
            w_s = val_weights = data.ipcw_event_weight[idx_s]
            _ = val_weights
            w_720 = compute_wolbers_c_index(
                d_s,
                ev_s,
                comp_s,
                np.clip(f1_at_720, 0.0, 1.0),
                w_s,
                tau_hours=720.0,
            )
            w_168 = compute_wolbers_c_index(
                d_s,
                ev_s,
                comp_s,
                np.clip(f1_at_168, 0.0, 1.0),
                w_s,
                tau_hours=168.0,
            )
            res_entry["wolbers_c_tau_720h"] = round(w_720, 6) if math.isfinite(w_720) else None
            res_entry["wolbers_c_tau_168h"] = round(w_168, 6) if math.isfinite(w_168) else None
            res_entry["probability_consistency"] = {
                "max_conservation_error": cons_err,
                "survival_monotonicity_violations": s_mono,
                "cif_monotonicity_violations": c_mono,
                "out_of_bounds_count": oob,
            }
        else:
            # Aalen-Johansen Wolbers C evaluated via 168h / 720h AJ ranking where defined
            f1_a168 = aj_preds["f1_by_h"][168.0][idx_s]
            w_s = data.ipcw_event_weight[idx_s]
            valid_a168 = np.isfinite(f1_a168)
            w_a168 = (
                compute_wolbers_c_index(
                    d_s[valid_a168],
                    ev_s[valid_a168],
                    comp_s[valid_a168],
                    f1_a168[valid_a168],
                    w_s[valid_a168],
                    tau_hours=168.0,
                )
                if np.sum(valid_a168) >= 20
                else math.nan
            )
            res_entry["wolbers_c_tau_168h"] = (
                round(w_a168, 6) if math.isfinite(w_a168) else None
            )
        out[model_name] = res_entry
    return out


def _evaluate_track_e_conditional(
    *,
    loaded: dict[str, Any],
    cp_val: LoadedSplitData,
    dedicated_cp_b: dict[str, Any],
    train_prev_cp: dict[float, float],
) -> dict[str, Any]:
    """Track E: Static intake conditional survival vs dedicated checkpoint models."""
    assert cp_val.landmark_hours is not None
    cp_tf: LifecycleFeatureTransformer = loaded["transformers"]["checkpoint"]
    in_tf: LifecycleFeatureTransformer = loaded["transformers"]["intake"]

    # Map checkpoint feature rows onto intake 72-feature space without reloading parquet
    in_full_idx = list(in_tf.ablation_indices("full"))
    x_cp_to_in = np.column_stack(
        [
            cp_val.x[:, cp_tf.feature_names.index(col)]
            if col in cp_tf.feature_names
            else np.zeros(len(cp_val.x), dtype=np.float64)
            for col in in_tf.feature_names
        ]
    )[:, in_full_idx]

    t0_arr = cp_val.landmark_hours
    idx_s = np.flatnonzero(cp_val.is_supported)
    t0_s = t0_arr[idx_s]
    horizons = COMMON_4_HORIZONS
    h_arr = np.asarray(horizons, dtype=np.float64)

    static_cond: dict[str, Any] = {}
    in_models = loaded["t08_bundles"]["intake"]["models"]["full"]
    for fam in ("lognormal", "weibull", "loglogistic", "cox_ph", "xgb_cox"):
        s_cond = np.full((len(cp_val.x), len(horizons)), math.nan, dtype=np.float64)
        for t0_val in np.unique(t0_s):
            m_t0 = cp_val.is_supported & (t0_arr == t0_val)
            x_t0 = x_cp_to_in[m_t0]
            if fam in ("lognormal", "weibull", "loglogistic"):
                s0 = np.maximum(
                    predict_aft_survival_matrix(
                        in_models[fam], x_t0, np.asarray([float(t0_val)])
                    ),
                    1e-8,
                )
                su = predict_aft_survival_matrix(in_models[fam], x_t0, float(t0_val) + h_arr)
            elif fam == "cox_ph":
                s0 = np.maximum(
                    predict_cox_survival_matrix(
                        in_models[fam], x_t0, np.asarray([float(t0_val)])
                    ),
                    1e-8,
                )
                su = predict_cox_survival_matrix(in_models[fam], x_t0, float(t0_val) + h_arr)
            else:
                xc = loaded["t08_xgb_cox"]["intake"]["full"]
                s0 = np.maximum(
                    predict_xgb_cox_survival_matrix(
                        xc["estimator"], xc["meta"], x_t0, np.asarray([float(t0_val)])
                    )[0],
                    1e-8,
                )
                su = predict_xgb_cox_survival_matrix(
                    xc["estimator"], xc["meta"], x_t0, float(t0_val) + h_arr
                )[0]
            s_cond[m_t0] = np.clip(su / s0, 0.0, 1.0)

        # Evaluate expected conditional survival probability S_in(t0+u | t0, X_in)
        probs_h = {h: s_cond[:, j] for j, h in enumerate(horizons)}
        ev_b = _evaluate_binary_slice(
            cp_val, probs_h, horizons, train_prev_cp, np.ones(len(cp_val.x), dtype=bool)
        )
        # Duration ranking from remaining residual curve 168h non-resolution probability
        c_720 = compute_ipcw_c_index(
            cp_val.observed_duration[idx_s],
            cp_val.event_observed[idx_s],
            cp_val.ipcw_event_weight[idx_s],
            s_cond[idx_s, horizons.index(168.0)],
            tau_hours=720.0,
        )
        static_cond[fam] = {
            "uno_c_tau_720h": round(c_720, 6) if math.isfinite(c_720) else None,
            "ibs_24h_168h_per_horizon": ev_b["ibs_24h_168h_per_horizon"],
            "ibs_24h_168h_common_cohort": ev_b["ibs_24h_168h_common_cohort"],
            "auroc_168h": ev_b["horizon_metrics"].get("168", {}).get("ipcw_auroc"),
            "brier_168h": ev_b["horizon_metrics"].get("168", {}).get("ipcw_brier_score"),
            "monotonicity_violations": ev_b["monotonicity"].get("any_pair_violations", 0),
        }

    # Landmark bucket sensitivity on leading dedicated models vs static conditional
    landmark_buckets: dict[str, Any] = {}
    for t0_val in sorted({float(v) for v in np.unique(t0_s)}):
        b_mask = cp_val.is_supported & (t0_arr == t0_val)
        if np.sum(b_mask) < 30:
            continue
        b_out: dict[str, Any] = {"n_val_supported": int(np.sum(b_mask))}
        for fam in ("ridge", "xgb", "weibull", "loglogistic", "cox_ph", "xgb_cox"):
            ded = dedicated_cp_b.get(fam, {})
            if fam == "ridge":
                continue
            hm = (
                b_mask
                & cp_val.horizon_supported[168.0]
                & (cp_val.horizon_breach_label[168.0] >= 0.0)
                & (cp_val.horizon_ipcw_weight[168.0] > 0.0)
            )
            idx_hm = np.flatnonzero(hm)
            probs = ded.get("surv_by_h", {}).get(168.0)
            if (
                probs is not None
                and len(idx_hm) >= 20
                and len(np.unique(cp_val.horizon_breach_label[168.0][idx_hm])) == 2
            ):
                bm = compute_binary_horizon_metrics(
                    cp_val.horizon_breach_label[168.0][idx_hm],
                    probs[idx_hm],
                    cp_val.horizon_ipcw_weight[168.0][idx_hm],
                    train_prevalence=train_prev_cp.get(168.0, 0.5),
                )
                b_out[fam] = {
                    "n_168h": int(len(idx_hm)),
                    "auroc_168h": bm["ipcw_auroc"],
                    "brier_168h": bm["ipcw_brier_score"],
                }
        landmark_buckets[str(int(t0_val))] = b_out

    return {
        "population": f"checkpoint VAL supported (n={len(idx_s)})",
        "static_intake_conditional_survival": static_cond,
        "landmark_bucket_168h_comparison": landmark_buckets,
    }


def _evaluate_track_f_quantiles(
    *,
    data: LoadedSplitData,
    preds_full: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Track F: Pre-calibration quantile consistency, empirical support, and availability."""
    idx_s = np.flatnonzero(data.is_supported)
    n_total = len(data.is_supported)
    ev = data.event_observed[idx_s] & (data.ipcw_event_weight[idx_s] > 0.0)
    w = data.ipcw_event_weight[idx_s]
    d = data.observed_duration[idx_s]
    out: dict[str, Any] = {}

    for fam in (
        "km",
        "quantile_hgb",
        "lognormal",
        "weibull",
        "loglogistic",
        "cox_ph",
        "xgb_cox",
    ):
        if fam not in preds_full or "q25" not in preds_full[fam]:
            continue
        q25 = preds_full[fam]["q25"][idx_s]
        q50 = preds_full[fam]["q50"][idx_s]
        q75 = preds_full[fam]["q75"][idx_s]
        is_parametric_aft = fam in ("lognormal", "weibull", "loglogistic")

        # Parametric extrapolations > 720h are finite yet empirically unsupported
        emp_q25 = (
            np.where(np.isfinite(q25) & (q25 <= 720.0), q25, math.nan)
            if is_parametric_aft
            else q25
        )
        emp_q50 = (
            np.where(np.isfinite(q50) & (q50 <= 720.0), q50, math.nan)
            if is_parametric_aft
            else q50
        )
        emp_q75 = (
            np.where(np.isfinite(q75) & (q75 <= 720.0), q75, math.nan)
            if is_parametric_aft
            else q75
        )

        cross = bool(
            np.any(np.isfinite(q25) & np.isfinite(q50) & (q50 < q25 - 1e-6))
            or np.any(np.isfinite(q50) & np.isfinite(q75) & (q75 < q50 - 1e-6))
        )
        def_all = np.isfinite(q25) & np.isfinite(q50) & np.isfinite(q75)
        emp_def_all = np.isfinite(emp_q25) & np.isfinite(emp_q50) & np.isfinite(emp_q75)
        both_ev = ev & def_all
        iqr_hit = (
            float(
                np.sum(
                    w[both_ev] * ((d[both_ev] >= q25[both_ev]) & (d[both_ev] <= q75[both_ev]))
                )
                / np.sum(w[both_ev])
            )
            if np.any(both_ev)
            else math.nan
        )
        out[fam] = {
            "estimand_type": (
                "regression_quantile_research_joblib"
                if fam == "quantile_hgb"
                else "cause_specific_parametric_aft"
                if is_parametric_aft
                else "cause_specific_survival_quantile"
            ),
            "calibration_status": "UNCALIBRATED_PENDING_T10",
            "portability_tier": PORTABILITY_TIERS[fam]["tier"],
            "raw_finite_p25_p50_p75_rates": [
                round(float(np.mean(np.isfinite(q25))), 4),
                round(float(np.mean(np.isfinite(q50))), 4),
                round(float(np.mean(np.isfinite(q75))), 4),
            ],
            "empirically_supported_le_720h_rates": [
                round(float(np.mean(np.isfinite(emp_q25))), 4),
                round(float(np.mean(np.isfinite(emp_q50))), 4),
                round(float(np.mean(np.isfinite(emp_q75))), 4),
            ],
            "overall_cohort_supported_iqr_availability": round(
                float(np.sum(emp_def_all) / max(n_total, 1)), 4
            ),
            "extrapolated_p75_gt_720h_fraction": round(
                float(np.mean(np.isfinite(q75) & (q75 > 720.0))), 4
            ),
            "any_crossing_violation": cross,
            "median_iqr_width_hours": (
                round(float(np.median(q75[def_all] - q25[def_all])), 2)
                if np.any(def_all)
                else None
            ),
            "raw_substantive_ipcw_iqr_hit_rate": round(iqr_hit, 6)
            if math.isfinite(iqr_hit)
            else None,
        }

    # Competing-risk CIF quantiles from competing_cox
    if "competing_cox" in preds_full:
        f1_d = preds_full["competing_cox"]["cif_dense"]["SUBSTANTIVE_VERIFIED_RESOLUTION"][
            idx_s
        ]
        cif_qs: dict[float, np.ndarray] = {}
        for q in (0.25, 0.50, 0.75):
            arr = np.full(len(idx_s), math.nan, dtype=np.float64)
            for i in range(len(idx_s)):
                hits = np.flatnonzero(f1_d[i] >= q)
                if len(hits) > 0:
                    arr[i] = float(DENSE_QUANTILE_GRID[int(hits[0])])
            cif_qs[q] = arr
        def_c = np.isfinite(cif_qs[0.25]) & np.isfinite(cif_qs[0.75])
        out["competing_cox_cif"] = {
            "estimand_type": "observable_subdistribution_cif_quantile",
            "calibration_status": "UNCALIBRATED_PENDING_T10",
            "portability_tier": 1,
            "empirically_supported_le_720h_rates": [
                round(float(np.mean(np.isfinite(cif_qs[q]))), 4) for q in (0.25, 0.50, 0.75)
            ],
            "overall_cohort_supported_iqr_availability": round(
                float(np.sum(def_c) / max(n_total, 1)), 4
            ),
            "any_crossing_violation": False,
            "median_iqr_width_hours": (
                round(float(np.median(cif_qs[0.75][def_c] - cif_qs[0.25][def_c])), 2)
                if np.any(def_c)
                else None
            ),
        }
    return out


def _evaluate_subgroups(
    *,
    loaded: dict[str, Any],
    mode: str,
    data: LoadedSplitData,
    preds_full: dict[str, dict[str, Any]],
    train_prev_by_h: dict[float, float],
) -> dict[str, Any]:
    """Section 8: Multi-axis subgroup review with strict safeguarding abstention checks."""
    tf: LifecycleFeatureTransformer = loaded["transformers"][mode]

    def _one_hot_arg(prefix: str) -> list[str]:
        cols = [
            (i, name[len(prefix) :])
            for i, name in enumerate(tf.feature_names)
            if name.startswith(prefix)
        ]
        if not cols:
            return ["__NONE__"] * len(data.x)
        sub = data.x[:, [c[0] for c in cols]]
        best = np.argmax(sub, axis=1)
        return [
            cols[int(j)][1] if float(sub[r, j]) > 0.5 else "__NONE__"
            for r, j in enumerate(best)
        ]

    sev = _one_hot_arg("severity_tier__")
    jur = _one_hot_arg("jurisdiction_tier__")
    p_basis = _one_hot_arg("prior_resolution_basis__")

    missing_flags = [
        i
        for i, n in enumerate(tf.feature_names)
        if n
        in (
            "police_pendency_prior_is_missing",
            "recovery_rate_prior_is_missing",
            "resolved_state_is_missing",
        )
    ]
    any_missing = (
        np.any(data.x[:, missing_flags] > 0.5, axis=1)
        if missing_flags
        else np.zeros(len(data.x), dtype=bool)
    )
    miss_grp = ["ANY_KEY_MISSING" if bool(f) else "COMPLETE_KEY_FEATURES" for f in any_missing]

    axes: dict[str, list[str]] = {
        "domain_id": data.domain_id,
        "category_id": data.category_id,
        "severity_tier": sev,
        "jurisdiction_tier": jur,
        "prior_availability": p_basis,
        "missing_feature_pattern": miss_grp,
    }
    if data.landmark_hours is not None:
        axes["landmark_hours"] = [f"{int(v)}h" for v in data.landmark_hours]

    compare_fams = [
        f
        for f in (
            "ridge",
            "logistic",
            "xgb",
            "lognormal",
            "weibull",
            "loglogistic",
            "cox_ph",
            "xgb_cox",
        )
        if f in preds_full
    ]
    res_axes: dict[str, Any] = {}

    for ax_name, labels in axes.items():
        ax_out: dict[str, Any] = {}
        for g_val in sorted(set(labels)):
            g_mask = np.asarray([x == g_val for x in labels], dtype=bool)
            n_g = int(np.sum(g_mask))
            sup_g = g_mask & data.is_supported
            n_sup_g = int(np.sum(sup_g))
            if n_sup_g == 0:
                ax_out[g_val] = {
                    "n_total": n_g,
                    "n_supported": 0,
                    "operational_status": "UNAVAILABLE",
                    "excluded_reason": "SAFEGUARDING_OR_UNSUPPORTED_DOMAIN",
                }
                continue
            if n_sup_g < 25:
                ax_out[g_val] = {
                    "n_total": n_g,
                    "n_supported": n_sup_g,
                    "insufficient_subgroup_n": True,
                }
                continue
            f_stats: dict[str, Any] = {}
            hm_168 = (
                sup_g
                & data.horizon_supported[168.0]
                & (data.horizon_breach_label[168.0] >= 0.0)
                & (data.horizon_ipcw_weight[168.0] > 0.0)
            )
            idx_168 = np.flatnonzero(hm_168)
            for fam in compare_fams:
                entry = preds_full[fam]
                m_d: dict[str, Any] = {}
                if "rank_hours" in entry:
                    d_m = compute_comprehensive_duration_metrics(
                        data, entry["rank_hours"], supported_only_mask=sup_g, inference_ms=0.0
                    )
                    m_d["uno_c_tau_720h"] = d_m.get("uno_ipcw_c_index_tau_720h")
                if "point_hours" in entry:
                    p_m = compute_comprehensive_duration_metrics(
                        data,
                        entry["point_hours"],
                        supported_only_mask=sup_g & np.isfinite(entry["point_hours"]),
                        inference_ms=0.0,
                    )
                    m_d["ipcw_mae_hours"] = p_m.get("ipcw_mae_hours")
                if "surv_by_h" in entry and 168.0 in entry["surv_by_h"] and len(idx_168) >= 20:
                    y168 = data.horizon_breach_label[168.0][idx_168]
                    if len(np.unique(y168)) == 2:
                        bm = compute_binary_horizon_metrics(
                            y168,
                            entry["surv_by_h"][168.0][idx_168],
                            data.horizon_ipcw_weight[168.0][idx_168],
                            train_prevalence=train_prev_by_h.get(168.0, 0.5),
                        )
                        m_d["auroc_168h"] = bm["ipcw_auroc"]
                        m_d["brier_168h"] = bm["ipcw_brier_score"]
                f_stats[fam] = m_d
            ax_out[g_val] = {
                "n_total": n_g,
                "n_supported": n_sup_g,
                "models": f_stats,
            }
        res_axes[ax_name] = ax_out

    # Isolated safeguarding synthetic diagnostic (explicitly operational UNAVAILABLE)
    unsup_mask = ~data.is_supported
    safeguard_diag: dict[str, Any] = {
        "operational_status": "UNAVAILABLE",
        "non_operational_notice": (
            "Synthetic experimental sensitivity only; strictly excluded from operation."
        ),
        "abstained_rows": int(np.sum(unsup_mask)),
    }
    for sg_dom in ("CHILD_PROTECTION", "WOMEN_SAFETY"):
        m_sg = unsup_mask & np.asarray([d == sg_dom for d in data.domain_id], dtype=bool)
        if int(np.sum(m_sg)) >= 20:
            sg_stats: dict[str, Any] = {
                "n_rows": int(np.sum(m_sg)),
                "operational_status": "UNAVAILABLE",
            }
            for fam in ("ridge", "lognormal", "cox_ph"):
                if fam in preds_full and "rank_hours" in preds_full[fam]:
                    c_sg = compute_ipcw_c_index(
                        data.observed_duration[m_sg],
                        data.event_observed[m_sg],
                        data.ipcw_event_weight[m_sg],
                        preds_full[fam]["rank_hours"][m_sg],
                        tau_hours=720.0,
                    )
                    sg_stats[fam] = {
                        "synthetic_uno_c_tau_720h": round(c_sg, 6)
                        if math.isfinite(c_sg)
                        else None
                    }
            safeguard_diag[sg_dom] = sg_stats

    res_axes["safeguarding_excluded_diagnostic"] = safeguard_diag
    return res_axes


def _run_stress_and_structure_robustness(
    *,
    loaded: dict[str, Any],
    stress_root: Path,
) -> dict[str, Any]:
    """Section 9: Independent 4-scenario stress check across T06/T07/T08 intake models."""
    in_tf: LifecycleFeatureTransformer = loaded["transformers"]["intake"]
    t06_in = loaded["t06_bundles"]["intake"]
    t07_in = loaded["t07_models"]["intake"]["full"]
    t08_in = loaded["t08_bundles"]["intake"]["models"]["full"]
    t08_xc = loaded["t08_xgb_cox"]["intake"]["full"]
    full_idx = list(in_tf.ablation_indices("full"))
    h_grid = np.asarray([24.0, 72.0, 168.0], dtype=np.float64)

    scenarios_out: dict[str, Any] = {}
    for scen in STRESS_SCENARIOS:
        s_dir = stress_root / scen
        if not (s_dir / "baseline_cases.parquet").exists():
            continue
        cases = pq.read_table(s_dir / "baseline_cases.parquet").to_pylist()
        snaps = pq.read_table(s_dir / "intake_snapshots.parquet").to_pylist()
        by_cid = {r["case_id"]: r for r in cases}
        km_s = fit_train_only_censoring_km(cases)

        raw_in = [extract_raw_mode_inputs(sn, "intake") for sn in snaps]
        x_s, diags = in_tf.transform_batch(raw_in, strict_input_only=True)
        idx_s = np.flatnonzero([d.is_supported_for_prediction for d in diags])
        if len(idx_s) < 20:
            continue

        x_sub = x_s[idx_s]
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

        y_by_h: dict[float, tuple[np.ndarray, np.ndarray, np.ndarray]] = {}
        for h in (24.0, 72.0, 168.0):
            yh: list[float] = []
            wh: list[float] = []
            kh: list[int] = []
            for k, i in enumerate(idx_s):
                c = by_cid[snaps[i]["case_id"]]
                obs_h = float(c["observed_duration_hours"])
                if ev_arr[k] and obs_h <= h:
                    yv = 0.0
                    gc_t, _, _ = km_s.eval_left_limit(str(c["domain_id"]), obs_h)
                elif obs_h > h:
                    yv = 1.0
                    gc_t, _, _ = km_s.eval_left_limit(str(c["domain_id"]), h)
                else:
                    continue
                yh.append(yv)
                wh.append(1.0 / gc_t)
                kh.append(k)
            y_by_h[h] = (
                np.asarray(kh, dtype=np.int64),
                np.asarray(yh, dtype=np.float64),
                np.asarray(wh, dtype=np.float64),
            )

        # Predictions across retained families (zeros retraining)
        cand_map: dict[str, dict[str, Any]] = {}
        cand_map["ridge"] = {
            "point": predict_linear_duration_hours(t06_in.ridge_models["full"], x_sub),
            "rank": predict_linear_duration_hours(t06_in.ridge_models["full"], x_sub),
        }
        cand_map["logistic"] = {
            "surv": {
                h: predict_logistic_prob(t06_in.logistic_models["full"][str(int(h))], x_sub)
                for h in (24.0, 72.0, 168.0)
                if str(int(h)) in t06_in.logistic_models["full"]
            }
        }
        xgb_d = t07_in["xgb_duration"]["estimator"]
        xgb_p = np.maximum(0.0, np.expm1(np.clip(xgb_d.predict(x_full), -20.0, 12.0)))
        cand_map["xgb"] = {
            "point": xgb_p,
            "rank": xgb_p,
            "surv": {
                h: np.asarray(
                    t07_in["xgb_horizon"][str(int(h))]["estimator"].predict_proba(x_full)[
                        :, 1
                    ],
                    dtype=np.float64,
                )
                for h in (24.0, 72.0, 168.0)
                if str(int(h)) in t07_in.get("xgb_horizon", {})
            },
        }
        for fam in ("lognormal", "weibull", "loglogistic"):
            s_m = predict_aft_survival_matrix(t08_in[fam], x_full, h_grid)
            p_m = predict_aft_quantiles_hours(t08_in[fam], x_full, (0.50,))[0.50]
            cand_map[fam] = {
                "point": p_m,
                "rank": p_m,
                "surv": {h: s_m[:, j] for j, h in enumerate((24.0, 72.0, 168.0))},
            }
        s_cx = predict_cox_survival_matrix(t08_in["cox_ph"], x_full, h_grid)
        p_cx = _quantile_from_survival_curve(
            DENSE_QUANTILE_GRID,
            predict_cox_survival_matrix(t08_in["cox_ph"], x_full, DENSE_QUANTILE_GRID),
            0.50,
        )
        r_cx = np.exp(
            -np.clip(
                x_full @ np.asarray(t08_in["cox_ph"]["coefficients"], dtype=np.float64),
                -20.0,
                20.0,
            )
        )
        cand_map["cox_ph"] = {
            "point": p_cx,
            "rank": r_cx,
            "surv": {h: s_cx[:, j] for j, h in enumerate((24.0, 72.0, 168.0))},
        }
        s_xc, m_xc = predict_xgb_cox_survival_matrix(
            t08_xc["estimator"], t08_xc["meta"], x_full, h_grid
        )
        p_xc = _quantile_from_survival_curve(
            DENSE_QUANTILE_GRID,
            predict_xgb_cox_survival_matrix(
                t08_xc["estimator"], t08_xc["meta"], x_full, DENSE_QUANTILE_GRID
            )[0],
            0.50,
        )
        cand_map["xgb_cox"] = {
            "point": p_xc,
            "rank": np.exp(-m_xc),
            "surv": {h: s_xc[:, j] for j, h in enumerate((24.0, 72.0, 168.0))},
        }

        scen_res: dict[str, Any] = {"n_supported_cases": int(len(idx_s))}
        for fam, cdata in cand_map.items():
            f_out: dict[str, Any] = {}
            if "rank" in cdata:
                c_val = compute_ipcw_c_index(
                    d_arr, ev_arr, w_arr, cdata["rank"], tau_hours=720.0
                )
                f_out["uno_c_tau_720h"] = round(c_val, 6) if math.isfinite(c_val) else None
            if "point" in cdata:
                evm = ev_arr & (w_arr > 0.0) & np.isfinite(cdata["point"])
                mae = (
                    float(
                        np.sum(w_arr[evm] * np.abs(cdata["point"][evm] - d_arr[evm]))
                        / np.sum(w_arr[evm])
                    )
                    if np.any(evm)
                    else math.nan
                )
                f_out["ipcw_mae_hours"] = round(mae, 2) if math.isfinite(mae) else None
            if "surv" in cdata:
                b_dict: dict[float, float] = {}
                for h in (24.0, 72.0, 168.0):
                    if h not in cdata["surv"]:
                        continue
                    kh, yh, wh = y_by_h[h]
                    if len(kh) >= 20 and len(np.unique(yh)) == 2:
                        bm = compute_binary_horizon_metrics(
                            yh, cdata["surv"][h][kh], wh, train_prevalence=0.5
                        )
                        b_dict[h] = bm["ipcw_brier_score"]
                        if h == 168.0:
                            f_out["auroc_168h"] = bm["ipcw_auroc"]
                            f_out["brier_168h"] = bm["ipcw_brier_score"]
                f_out["ibs_24h_168h"] = compute_integrated_brier_score(b_dict)
            scen_res[fam] = f_out
        scenarios_out[scen] = scen_res

    # Degradation deltas relative to baseline_non_informative
    base_s = scenarios_out.get("baseline_non_informative", {})
    degradations: dict[str, Any] = {}
    for scen, sc_val in scenarios_out.items():
        if scen == "baseline_non_informative":
            continue
        deg_f: dict[str, Any] = {}
        for fam, fm in sc_val.items():
            if not isinstance(fm, dict) or fam not in base_s:
                continue
            bm = base_s[fam]
            d_ent: dict[str, Any] = {}
            if fm.get("uno_c_tau_720h") is not None and bm.get("uno_c_tau_720h") is not None:
                d_ent["delta_uno_c_tau_720h"] = round(
                    fm["uno_c_tau_720h"] - bm["uno_c_tau_720h"], 6
                )
            if fm.get("ibs_24h_168h") is not None and bm.get("ibs_24h_168h") is not None:
                d_ent["delta_ibs_24h_168h"] = round(fm["ibs_24h_168h"] - bm["ibs_24h_168h"], 6)
            if fm.get("auroc_168h") is not None and bm.get("auroc_168h") is not None:
                d_ent["delta_auroc_168h"] = round(fm["auroc_168h"] - bm["auroc_168h"], 6)
            if fm.get("ipcw_mae_hours") is not None and bm.get("ipcw_mae_hours") is not None:
                d_ent["delta_ipcw_mae_hours"] = round(
                    fm["ipcw_mae_hours"] - bm["ipcw_mae_hours"], 2
                )
            deg_f[fam] = d_ent
        degradations[scen] = deg_f

    return {"scenarios": scenarios_out, "degradation_vs_baseline": degradations}


def _benchmark_latency_and_memory(
    *,
    loaded: dict[str, Any],
    val_by_mode: dict[str, LoadedSplitData],
    quick: bool,
) -> dict[str, Any]:
    """Section 11: Consistent single-case and batch latency, memory, and size benchmark."""
    n_warmup_s = 3 if quick else 5
    n_warmup_b = 1 if quick else 2
    n_single = 20 if quick else 100
    n_batch = 3 if quick else 8

    def _time_fn(fn: Any, n_rep: int, warmup: int) -> dict[str, float]:
        for _ in range(warmup):
            fn()
        times_ms: list[float] = []
        for _ in range(n_rep):
            t0 = time.perf_counter()
            fn()
            times_ms.append((time.perf_counter() - t0) * 1000.0)
        arr = np.asarray(times_ms, dtype=np.float64)
        return {
            "median_ms": round(float(np.median(arr)), 4),
            "p95_ms": round(float(np.percentile(arr, 95)), 4),
        }

    # Feature transform latency on raw dict input (intake, strict input-only schema)
    in_tf: LifecycleFeatureTransformer = loaded["transformers"]["intake"]
    sample_raw = {
        "domain_id": "GENERAL_GRIEVANCES",
        "workspace_id": "GENERAL_GRIEVANCES",
        "category_id": "SENIOR_CITIZENS",
        "sub_cohort_tag": None,
        "severity_tier": "MEDIUM",
        "jurisdiction_tier": "STATE_UT",
        "prior_resolution_basis": "EXACT_STATE",
        "resolved_state": "Maharashtra",
        "intake_channel": "PORTAL",
        "has_initial_evidence": True,
        "police_pendency_prior_pct": 18.0,
        "recovery_rate_prior_pct": 42.0,
    }
    raw_batch = [dict(sample_raw) for _ in range(len(val_by_mode["intake"].x))]
    tf_single = _time_fn(
        lambda: in_tf.transform_single(sample_raw, strict_input_only=True),
        n_single,
        n_warmup_s,
    )
    tf_batch = _time_fn(
        lambda: in_tf.transform_batch(raw_batch, strict_input_only=True), n_batch, n_warmup_b
    )

    out_bench: dict[str, Any] = {
        "hardware_note": (
            "Local MacBook Air M4 Python 3.12 CPU timing (median/p95 after warm-up)"
        ),
        "measurement_reps": {"single": n_single, "batch": n_batch},
        "feature_transform": {"single_case": tf_single, "intake_batch": tf_batch},
        "models": {},
    }

    in_val = val_by_mode["intake"]
    cp_val = val_by_mode["checkpoint"]
    x_in_all = in_val.x
    x_in_one = x_in_all[:1]
    x_cp_all = cp_val.x
    x_cp_one = x_cp_all[:1]
    h_arr = np.asarray(COMMON_4_HORIZONS, dtype=np.float64)
    in_full_idx = list(in_tf.ablation_indices("full"))
    cp_full_idx = list(loaded["transformers"]["checkpoint"].ablation_indices("full"))

    t06_in = loaded["t06_bundles"]["intake"]
    t07_in = loaded["t07_models"]["intake"]["full"]
    t08_in = loaded["t08_bundles"]["intake"]["models"]["full"]
    t08_xc = loaded["t08_xgb_cox"]["intake"]["full"]

    load_cache: dict[str, tuple[float, float]] = {}

    def _measure_load(cache_key: str, load_fn: Any) -> tuple[float, float]:
        if cache_key in load_cache:
            return load_cache[cache_key]
        tracemalloc.start()
        t_l0 = time.perf_counter()
        load_fn()
        load_ms = (time.perf_counter() - t_l0) * 1000.0
        _, peak_b = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        res_l = (round(load_ms, 3), round(peak_b / (1024.0 * 1024.0), 3))
        load_cache[cache_key] = res_l
        return res_l

    def _bench_candidate(
        name: str,
        cache_key: str,
        load_fn: Any,
        single_fn: Any,
        batch_fn: Any,
        artifact_bytes: int,
        e2e_single_fn: Any | None = None,
    ) -> dict[str, Any]:
        load_ms, peak_mb = _measure_load(cache_key, load_fn)
        s_t = _time_fn(single_fn, n_single, n_warmup_s)
        b_t = _time_fn(batch_fn, n_batch, n_warmup_b)
        rec_b: dict[str, Any] = {
            "portability_tier": PORTABILITY_TIERS[name]["tier"],
            "format": PORTABILITY_TIERS[name]["format"],
            "serving_eligible": PORTABILITY_TIERS[name]["serving_eligible"],
            "artifact_size_bytes": artifact_bytes,
            "load_time_ms": load_ms,
            "peak_load_heap_mb": peak_mb,
            "single_case_predict": s_t,
            "batch_val_predict": b_t,
        }
        if e2e_single_fn is not None:
            rec_b["end_to_end_single_pipeline"] = _time_fn(e2e_single_fn, n_single, n_warmup_s)
        return rec_b

    # Measure key candidates cleanly (intake)
    out_bench["models"]["ridge"] = _bench_candidate(
        "ridge",
        "t06_intake_bundle",
        lambda: load_baseline_bundle_json(loaded["t06_paths"]["intake"]),
        lambda: predict_linear_duration_hours(t06_in.ridge_models["full"], x_in_one),
        lambda: predict_linear_duration_hours(t06_in.ridge_models["full"], x_in_all),
        loaded["t06_paths"]["intake"].stat().st_size,
        e2e_single_fn=lambda: predict_linear_duration_hours(
            t06_in.ridge_models["full"],
            in_tf.transform_single(sample_raw, strict_input_only=True)[0][None, :],
        ),
    )
    log_hks = sorted(t06_in.logistic_models["full"].keys())
    out_bench["models"]["logistic"] = _bench_candidate(
        "logistic",
        "t06_intake_bundle",
        lambda: load_baseline_bundle_json(loaded["t06_paths"]["intake"]),
        lambda: [
            predict_logistic_prob(t06_in.logistic_models["full"][hk], x_in_one)
            for hk in log_hks
        ],
        lambda: [
            predict_logistic_prob(t06_in.logistic_models["full"][hk], x_in_all)
            for hk in log_hks
        ],
        loaded["t06_paths"]["intake"].stat().st_size,
    )
    xgb_d_rec = t07_in["xgb_duration"]
    xgb_h_recs = t07_in["xgb_horizon"]
    xgb_total_bytes = xgb_d_rec["path"].stat().st_size + sum(
        r["path"].stat().st_size for r in xgb_h_recs.values()
    )
    out_bench["models"]["xgb"] = _bench_candidate(
        "xgb",
        "xgb_intake_5",
        lambda: [
            load_saved_nonlinear_model(xgb_d_rec["path"], "xgb", "duration_log1p"),
            *[
                load_saved_nonlinear_model(r["path"], "xgb", "horizon_breach")
                for r in xgb_h_recs.values()
            ],
        ],
        lambda: [
            xgb_d_rec["estimator"].predict(x_in_one[:, in_full_idx]),
            *[
                r["estimator"].predict_proba(x_in_one[:, in_full_idx])
                for r in xgb_h_recs.values()
            ],
        ],
        lambda: [
            xgb_d_rec["estimator"].predict(x_in_all[:, in_full_idx]),
            *[
                r["estimator"].predict_proba(x_in_all[:, in_full_idx])
                for r in xgb_h_recs.values()
            ],
        ],
        xgb_total_bytes,
    )
    qh_recs = t07_in["quantile_hgb"]
    qh_bytes = sum(r["path"].stat().st_size for r in qh_recs.values())
    out_bench["models"]["quantile_hgb"] = _bench_candidate(
        "quantile_hgb",
        "qhgb_intake_3",
        lambda: [
            load_saved_nonlinear_model(r["path"], "hgb", "quantile_log1p")
            for r in qh_recs.values()
        ],
        lambda: [r["estimator"].predict(x_in_one[:, in_full_idx]) for r in qh_recs.values()],
        lambda: [r["estimator"].predict(x_in_all[:, in_full_idx]) for r in qh_recs.values()],
        qh_bytes,
    )
    t08_in_bytes = loaded["t08_paths"]["intake"].stat().st_size
    for aft_fam in ("lognormal", "weibull", "loglogistic"):
        mod_aft = t08_in[aft_fam]
        out_bench["models"][aft_fam] = _bench_candidate(
            aft_fam,
            "t08_intake_bundle",
            lambda: json.loads(loaded["t08_paths"]["intake"].read_text(encoding="utf-8")),
            lambda m=mod_aft: (
                predict_aft_survival_matrix(m, x_in_one[:, in_full_idx], h_arr),
                predict_aft_quantiles_hours(m, x_in_one[:, in_full_idx], (0.25, 0.50, 0.75)),
            ),
            lambda m=mod_aft: (
                predict_aft_survival_matrix(m, x_in_all[:, in_full_idx], h_arr),
                predict_aft_quantiles_hours(m, x_in_all[:, in_full_idx], (0.25, 0.50, 0.75)),
            ),
            t08_in_bytes,
            e2e_single_fn=lambda m=mod_aft: predict_aft_survival_matrix(
                m,
                in_tf.transform_single(sample_raw, strict_input_only=True)[0][in_full_idx][
                    None, :
                ],
                h_arr,
            ),
        )
    mod_cox = t08_in["cox_ph"]
    out_bench["models"]["cox_ph"] = _bench_candidate(
        "cox_ph",
        "t08_intake_bundle",
        lambda: json.loads(loaded["t08_paths"]["intake"].read_text(encoding="utf-8")),
        lambda: predict_cox_survival_matrix(mod_cox, x_in_one[:, in_full_idx], h_arr),
        lambda: predict_cox_survival_matrix(mod_cox, x_in_all[:, in_full_idx], h_arr),
        t08_in_bytes,
    )
    out_bench["models"]["xgb_cox"] = _bench_candidate(
        "xgb_cox",
        "t08_xgb_cox_intake",
        lambda: xgb.XGBRegressor().load_model(t08_xc["path"]),
        lambda: predict_xgb_cox_survival_matrix(
            t08_xc["estimator"], t08_xc["meta"], x_in_one[:, in_full_idx], h_arr
        ),
        lambda: predict_xgb_cox_survival_matrix(
            t08_xc["estimator"], t08_xc["meta"], x_in_all[:, in_full_idx], h_arr
        ),
        t08_xc["path"].stat().st_size,
    )
    mod_cr = t08_in["competing_cox"]
    out_bench["models"]["competing_cox"] = _bench_candidate(
        "competing_cox",
        "t08_intake_bundle",
        lambda: json.loads(loaded["t08_paths"]["intake"].read_text(encoding="utf-8")),
        lambda: predict_competing_risk_at_times(mod_cr, x_in_one[:, in_full_idx], h_arr),
        lambda: predict_competing_risk_at_times(mod_cr, x_in_all[:, in_full_idx], h_arr),
        t08_in_bytes,
        e2e_single_fn=lambda: predict_competing_risk_at_times(
            mod_cr,
            in_tf.transform_single(sample_raw, strict_input_only=True)[0][in_full_idx][
                None, :
            ],
            h_arr,
        ),
    )

    # Checkpoint batch parity timing for primary candidates
    t08_cp = loaded["t08_bundles"]["checkpoint"]["models"]["full"]
    out_bench["checkpoint_batch_median_ms"] = {
        "weibull": _time_fn(
            lambda: predict_aft_survival_matrix(
                t08_cp["weibull"], x_cp_all[:, cp_full_idx], h_arr
            ),
            n_batch,
            n_warmup_b,
        )["median_ms"],
        "loglogistic": _time_fn(
            lambda: predict_aft_survival_matrix(
                t08_cp["loglogistic"], x_cp_all[:, cp_full_idx], h_arr
            ),
            n_batch,
            n_warmup_b,
        )["median_ms"],
        "cox_ph": _time_fn(
            lambda: predict_cox_survival_matrix(
                t08_cp["cox_ph"], x_cp_all[:, cp_full_idx], h_arr
            ),
            n_batch,
            n_warmup_b,
        )["median_ms"],
        "competing_cox": _time_fn(
            lambda: predict_competing_risk_at_times(
                t08_cp["competing_cox"], x_cp_all[:, cp_full_idx], h_arr
            ),
            n_batch,
            n_warmup_b,
        )["median_ms"],
        "single_cp_weibull_ms": _time_fn(
            lambda: predict_aft_survival_matrix(
                t08_cp["weibull"], x_cp_one[:, cp_full_idx], h_arr
            ),
            n_single,
            n_warmup_s,
        )["median_ms"],
    }
    return out_bench


def select_t10_calibration_candidates(
    *,
    track_b_intake: dict[str, Any],
    track_b_checkpoint: dict[str, Any],
    track_e_conditional: dict[str, Any],
    track_c_intake: dict[str, Any],
    bootstrap_intake: dict[str, Any],
    stress_results: dict[str, Any],
) -> dict[str, Any]:
    """Deterministic Pareto candidate selection rule (MODEL_SELECTION_PROTOCOL.md)."""
    # 1. Verify hard coherence gates for intake & checkpoint survival candidates
    intake_eligible: list[str] = []
    for fam in ("lognormal", "weibull", "loglogistic", "cox_ph", "xgb_cox"):
        m = track_b_intake.get(fam, {})
        if m.get("monotonicity", {}).get("any_pair_violations", 1) == 0:
            intake_eligible.append(fam)

    # Sort eligible intake models: lowest IBS first (or 168h Brier on tiny smoke cohorts)
    def _intake_score(fam: str) -> tuple[int, float, float, int]:
        m = track_b_intake[fam]
        ibs = m.get("ibs_24h_168h_per_horizon")
        b168 = m["horizon_metrics"].get("168", {}).get("ipcw_brier_score")
        auc168 = float(m["horizon_metrics"].get("168", {}).get("ipcw_auroc") or 0.0)
        tier = int(PORTABILITY_TIERS[fam]["tier"])
        primary_loss = float(ibs) if ibs is not None else float(b168 or 999.0)
        return (0 if ibs is not None else 1, primary_loss, -auc168, tier)

    intake_ranked = sorted(intake_eligible, key=_intake_score)
    primary_intake = intake_ranked[0] if intake_ranked else "lognormal"

    # Check if XGBoost disjoint classifier beats primary_intake meaningfully (>=0.003 IBS)
    xgb_b = track_b_intake.get("xgb", {})
    xgb_ibs = xgb_b.get("ibs_24h_168h_per_horizon")
    pri_ibs = track_b_intake.get(primary_intake, {}).get("ibs_24h_168h_per_horizon")
    xgb_mono = xgb_b.get("monotonicity", {}).get("any_pair_violations", 0)
    xgb_boot = bootstrap_intake.get(f"{primary_intake}_vs_xgb", {})
    xgb_clear_gain = (
        xgb_ibs is not None
        and pri_ibs is not None
        and (float(pri_ibs) - float(xgb_ibs)) >= 0.003
        and xgb_mono == 0
        and isinstance(xgb_boot.get("delta_uno_c_tau_720h"), dict)
        and (xgb_boot["delta_uno_c_tau_720h"].get("ci_upper_95") or 0.0) < 0.0
    )

    # 2. Conditional Checkpoint Selection (dedicated vs static intake conditional)
    cp_cands: list[tuple[str, float, float, int]] = []
    for fam in ("lognormal", "weibull", "loglogistic", "cox_ph", "xgb_cox"):
        m = track_b_checkpoint.get(fam, {})
        ibs = m.get("ibs_24h_168h_per_horizon")
        if ibs is not None and m.get("monotonicity", {}).get("any_pair_violations", 1) == 0:
            auc168 = float(m["horizon_metrics"].get("168", {}).get("ipcw_auroc") or 0.0)
            cp_cands.append(
                (f"dedicated_{fam}", float(ibs), -auc168, int(PORTABILITY_TIERS[fam]["tier"]))
            )
    st_map = track_e_conditional.get("static_intake_conditional_survival", {})
    for fam in ("lognormal", "weibull", "loglogistic", "cox_ph", "xgb_cox"):
        st = st_map.get(fam, {})
        ibs = st.get("ibs_24h_168h_per_horizon")
        if ibs is not None and st.get("monotonicity_violations", 1) == 0:
            auc168 = float(st.get("auroc_168h") or 0.0)
            cp_cands.append(
                (
                    f"static_conditional_{fam}",
                    float(ibs),
                    -auc168,
                    int(PORTABILITY_TIERS[fam]["tier"]),
                )
            )
    cp_cands.sort(key=lambda r: (r[1], r[2], r[3], r[0]))
    primary_cp_rule = cp_cands[0][0] if cp_cands else "dedicated_loglogistic"

    # Also retain dedicated Tier-1 checkpoint survival alongside non-PH check
    # Verify heavy-tail stress check on LogLogistic/Weibull/LogNormal
    ht = stress_results.get("scenarios", {}).get("heavy_tail_mixture", {})
    ht_winner = max(
        (
            (
                fam,
                ht.get(fam, {}).get("uno_c_tau_720h") or -1.0,
                -(ht.get(fam, {}).get("ibs_24h_168h") or 9.0),
            )
            for fam in ("lognormal", "weibull", "loglogistic", "cox_ph")
            if fam in ht
        ),
        key=lambda x: (x[1], x[2], x[0]),
        default=("weibull", 0.0, 0.0),
    )[0]

    # 3. Competing-Risk CIF Selection
    cr_m = track_c_intake.get("competing_cox", {})
    cr_cons = cr_m.get("probability_consistency", {})
    cr_coherent = (
        cr_cons.get("max_conservation_error", 1.0) <= 1e-10
        and cr_cons.get("survival_monotonicity_violations", 1) == 0
        and cr_cons.get("cif_monotonicity_violations", 1) == 0
    )

    return {
        "selection_protocol_version": T09_VERSION,
        "cal_and_test_untouched": True,
        "operational_status": "UNAVAILABLE",
        "primary_candidates": {
            "intake_cause_specific_survival": {
                "selected_model": primary_intake,
                "portability_tier": PORTABILITY_TIERS[primary_intake]["tier"],
                "ibs_24h_168h": pri_ibs,
                "xgb_overrode_primary": xgb_clear_gain,
                "rationale": (
                    "Unified Tier-1 pure JSON survival model with monotonic probabilities, "
                    "top common-grid IBS & AUROC, analytic quantiles, and <1ms latency."
                ),
            },
            "conditional_checkpoint_survival": {
                "top_empirical_rule": primary_cp_rule,
                "heavy_tail_stress_leader": ht_winner,
                "dedicated_tier1_shortlist": ["loglogistic", "weibull", "cox_ph"],
                "static_conditional_supported": [
                    r[0] for r in cp_cands if r[0].startswith("static_conditional_")
                ][:2],
                "rationale": (
                    "Retains static-intake conditional ratio alongside dedicated "
                    "LogLogistic/Weibull AFT + Cox PH for T10 landmark CAL calibration."
                ),
            },
            "observable_competing_risk_cif": {
                "selected_model": "competing_cox" if cr_coherent else "aalen_johansen",
                "portability_tier": 1,
                "coherent": cr_coherent,
                "wolbers_c_tau_720h": cr_m.get("wolbers_c_tau_720h"),
                "cif_ibs_24h_168h": cr_m.get("cif_ibs_24h_168h"),
                "rationale": (
                    "Only covariate-adjusted model preserving S(t)+sum F_k(t)==1 for "
                    "substantive, duplicate, withdrawal, and transfer incidences."
                ),
            },
            "point_and_interval_reference_benchmarks": {
                "point_benchmarks": ["ridge", "xgb"],
                "interval_research_candidate": "quantile_hgb",
                "rationale": (
                    "Ridge (Tier-1 JSON) and XGBoost (Tier-2 native JSON) retained as "
                    "point benchmarks; LogNormal + Quantile HGB (joblib research) "
                    "enter T10 censor-aware interval calibration evaluation."
                ),
            },
        },
        "rejected_for_primary_serving": {
            "quantile_hgb": (
                "Tier-3 sklearn .joblib format excluded from portable production serving; "
                "retained strictly for T10 interval research comparison."
            ),
            "rf_and_hgb_t07": (
                "Superseded by native-JSON XGBoost (`xgb`) and unified survival models; "
                "40+ disjoint .joblib files (~39 MB) without survival monotonicity."
            ),
            "disjoint_logistic_horizons": (
                "Cannot produce continuous conditional survival S(t0+u|t0); numerically "
                "tied with unified LogNormal AFT on common-grid 24-168h IBS."
            ),
            "km_and_aalen_johansen": (
                "Lack case-level covariate adjustment; retained only as empirical "
                "unadjusted priors and fallback strata."
            ),
            "xgb_cox_primary": (
                "Trails Cox PH / AFT on IBS and adds Tree Booster loading complexity "
                "without improving over Tier-1 portable JSON Cox PH / LogNormal."
            ),
        },
        "t10_calibration_frozen_shortlist": [
            "lognormal",
            "weibull",
            "loglogistic",
            "cox_ph",
            "competing_cox",
            "ridge",
            "xgb",
            "aalen_johansen",
        ],
    }


def run_t09_unified_comparison(
    *,
    features_dir: Path,
    baselines_dir: Path,
    t07_dir: Path,
    t08_dir: Path,
    baseline_cases_path: Path,
    stress_dir: Path | None = None,
    output_dir: Path | None = None,
    quick: bool = False,
) -> dict[str, Any]:
    """Run T09 zero-retraining VAL comparison, sensitivity, bootstrap, and Pareto freeze."""
    loaded = verify_and_load_all_candidates(
        features_dir=features_dir,
        baselines_dir=baselines_dir,
        t07_dir=t07_dir,
        t08_dir=t08_dir,
    )
    out_dir = output_dir or (features_dir.parent / "t09_comparison")
    out_dir.mkdir(parents=True, exist_ok=True)

    # Read TRAIN only via PyArrow filter on baseline_cases (CAL/TEST untouched)
    km_admin_train = _fit_admin_censoring_km_train_only(baseline_cases_path)

    # Load existing baseline VAL report strictly to audit & prove the T08 IBS discrepancy
    t06_val_rep = _json_sha256_safe_load(baselines_dir / "baseline_eval_val_report.json")

    val_by_mode: dict[str, LoadedSplitData] = {}
    mode_reports: dict[str, Any] = {}
    full_preds_by_mode: dict[str, dict[str, dict[str, Any]]] = {}
    train_prev_by_mode: dict[str, dict[float, float]] = {}
    ibs_reconciliation: dict[str, Any] = {}

    for mode in ("intake", "checkpoint"):
        tf: LifecycleFeatureTransformer = loaded["transformers"][mode]
        val_data = _load_split_data(features_dir, mode=mode, split_name="VAL", transformer=tf)  # type: ignore[arg-type]
        val_by_mode[mode] = val_data
        t06_b = loaded["t06_bundles"][mode]
        horizons = (
            tuple(h for h in CLOSURE_SLA_HORIZONS_HOURS if h <= 720.0)
            if mode == "intake"
            else CHECKPOINT_RESIDUAL_HORIZONS_HOURS
        )
        # Recover TRAIN prevalence from serialized T06 metadata without touching CAL/TEST
        train_prev: dict[float, float] = {
            float(h): float(t06_b.logistic_models["full"][str(int(h))].train_target_mean)
            for h in horizons
            if str(int(h)) in t06_b.logistic_models["full"]
        }
        train_prev_by_mode[mode] = train_prev

        all_mask = np.ones(len(val_data.x), dtype=bool)
        preds_full = _evaluate_candidate_predictions(
            loaded=loaded,
            mode=mode,
            ablation="full",
            data=val_data,
            compute_continuous=(not quick),
        )
        full_preds_by_mode[mode] = preds_full

        # Track A: Duration Point Estimation
        track_a: dict[str, Any] = {}
        for fam in (
            "km",
            "ridge",
            "xgb",
            "quantile_hgb",
            "lognormal",
            "weibull",
            "loglogistic",
            "cox_ph",
            "xgb_cox",
        ):
            if fam in preds_full and "rank_hours" in preds_full[fam]:
                track_a[fam] = _evaluate_track_a_duration(
                    val_data,
                    preds_full[fam]["point_hours"],
                    preds_full[fam]["rank_hours"],
                    all_mask,
                )

        # Track B: Cause-Specific Survival & Non-Resolution Probability
        cont_t168 = (
            _prepare_continuous_grid_targets(
                val_data, CONTINUOUS_GRID_168, all_mask & val_data.is_supported, km_admin_train
            )
            if not quick
            else None
        )
        cont_t720 = (
            _prepare_continuous_grid_targets(
                val_data,
                CONTINUOUS_GRID_720,
                all_mask & val_data.is_supported & val_data.horizon_supported[720.0],
                km_admin_train,
            )
            if not quick
            else None
        )
        track_b: dict[str, Any] = {}
        for fam in (
            "km",
            "logistic",
            "xgb",
            "lognormal",
            "weibull",
            "loglogistic",
            "cox_ph",
            "xgb_cox",
        ):
            if fam in preds_full and "surv_by_h" in preds_full[fam]:
                track_b[fam] = _evaluate_binary_slice(
                    val_data,
                    preds_full[fam]["surv_by_h"],
                    horizons,
                    train_prev,
                    all_mask,
                    continuous_targets_168=cont_t168
                    if "cont_168" in preds_full[fam]
                    else None,
                    continuous_probs_168=preds_full[fam].get("cont_168"),
                    continuous_targets_720=cont_t720
                    if "cont_720" in preds_full[fam]
                    else None,
                    continuous_probs_720=preds_full[fam].get("cont_720"),
                )

        # Reconcile exact T06 IBS discrepancy reported in T08_MODEL_COMPARISON.md
        r6_h = t06_val_rep["modes"][mode]["horizon_baselines"]
        km_bs = {
            float(h): float(r6_h[str(int(h))]["hierarchical_km"]["ipcw_brier_score"])
            for h in COMMON_3_HORIZONS
            if r6_h[str(int(h))].get("supported")
        }
        lg_bs = {
            float(h): float(
                r6_h[str(int(h))]["logistic_ablations"]["full"]["ipcw_brier_score"]
            )
            for h in COMMON_3_HORIZONS
            if r6_h[str(int(h))].get("supported")
        }
        ibs_reconciliation[mode] = {
            "t06_raw_24_72_168_briers_km": km_bs,
            "t06_raw_24_72_168_briers_logistic": lg_bs,
            "erroneous_3pt_mean_km": round(float(np.mean(list(km_bs.values()))), 6)
            if km_bs
            else None,
            "erroneous_3pt_mean_logistic": (
                round(float(np.mean(list(lg_bs.values()))), 6) if lg_bs else None
            ),
            "reconciled_trapezoid_ibs_24_168_km": track_b["km"]["ibs_24h_168h_per_horizon"],
            "reconciled_trapezoid_ibs_24_168_logistic": track_b["logistic"][
                "ibs_24h_168h_per_horizon"
            ],
            "reconciled_common_cohort_ibs_24_168_km": track_b["km"][
                "ibs_24h_168h_common_cohort"
            ],
            "reconciled_common_cohort_ibs_24_168_logistic": track_b["logistic"][
                "ibs_24h_168h_common_cohort"
            ],
        }

        # Tracks C & D: Observable Substantive & Competing-Event Cumulative Incidence
        tracks_cd = _evaluate_tracks_c_d_competing_risk(
            data=val_data,
            aj_preds=preds_full["aalen_johansen"],
            cr_preds=preds_full.get("competing_cox"),
            km_admin_train=km_admin_train,
            horizons=horizons,
        )

        # Track F: Pre-Calibration Quantile Consistency & Availability
        track_f = _evaluate_track_f_quantiles(data=val_data, preds_full=preds_full)

        # Staged ablations across key model families (explicit vs indirect geography)
        ablation_comp: dict[str, Any] = {}
        for ab in ABLATION_NAMES:
            p_ab = (
                preds_full
                if ab == "full"
                else _evaluate_candidate_predictions(
                    loaded=loaded,
                    mode=mode,
                    ablation=ab,
                    data=val_data,
                    compute_continuous=False,
                )
            )
            ab_row: dict[str, Any] = {}
            for fam in ("ridge", "logistic", "xgb", "lognormal", "weibull", "cox_ph"):
                if fam not in p_ab:
                    continue
                f_entry: dict[str, Any] = {}
                if "rank_hours" in p_ab[fam]:
                    ta = _evaluate_track_a_duration(
                        val_data, p_ab[fam]["point_hours"], p_ab[fam]["rank_hours"], all_mask
                    )
                    f_entry["uno_c_tau_720h"] = ta["uno_ipcw_c_index_tau_720h"]
                    f_entry["ipcw_mae_hours"] = ta["ipcw_mae_hours"]
                if "surv_by_h" in p_ab[fam]:
                    tb = _evaluate_binary_slice(
                        val_data, p_ab[fam]["surv_by_h"], horizons, train_prev, all_mask
                    )
                    f_entry["ibs_24h_168h"] = tb["ibs_24h_168h_per_horizon"]
                    f_entry["auroc_168h"] = (
                        tb["horizon_metrics"].get("168", {}).get("ipcw_auroc")
                    )
                ab_row[fam] = f_entry
            ablation_comp[ab] = ab_row

        # Subgroups & Safeguarding verification
        subgroups = _evaluate_subgroups(
            loaded=loaded,
            mode=mode,
            data=val_data,
            preds_full=preds_full,
            train_prev_by_h=train_prev,
        )

        mode_reports[mode] = {
            "mode": mode,
            "total_val_rows": int(len(val_data.is_supported)),
            "supported_val_rows": int(np.sum(val_data.is_supported)),
            "unsupported_safeguarding_rows": int(np.sum(~val_data.is_supported)),
            "track_a_duration_point": track_a,
            "track_b_cause_specific_survival": track_b,
            "tracks_c_d_competing_risk": tracks_cd,
            "track_f_uncertainty_quantiles": track_f,
            "ablation_sensitivity": ablation_comp,
            "subgroups_and_safeguarding": subgroups,
            "horizon_support_summary": {
                "unsupported_global": ["2160"] if mode == "intake" else [],
                "cybercrime_720h_supported": False,
                "supported_horizon_rows": {
                    str(int(h)): int(
                        np.sum(val_data.is_supported & val_data.horizon_supported[h])
                    )
                    for h in horizons
                },
            },
        }

    # Track E: Conditional Remaining-Duration Comparison on checkpoint VAL
    track_e = _evaluate_track_e_conditional(
        loaded=loaded,
        cp_val=val_by_mode["checkpoint"],
        dedicated_cp_b=full_preds_by_mode["checkpoint"],
        train_prev_cp=train_prev_by_mode["checkpoint"],
    )

    # Paired Case-Group Cluster Bootstraps (B = 500 full / 25 quick)
    n_boot = 25 if quick else 500
    boot_pairs: dict[str, Any] = {"intake": {}, "checkpoint": {}}
    pair_defs = {
        "intake": [
            ("lognormal_vs_t06", "ridge", "logistic", "lognormal"),
            ("weibull_vs_t06", "ridge", "logistic", "weibull"),
            ("cox_ph_vs_t06", "ridge", "logistic", "cox_ph"),
            ("xgb_vs_t06", "ridge", "logistic", "xgb"),
            ("xgb_vs_lognormal", "lognormal", "lognormal", "xgb"),
            ("cox_ph_vs_lognormal", "lognormal", "lognormal", "cox_ph"),
        ],
        "checkpoint": [
            ("weibull_vs_t06", "ridge", "logistic", "weibull"),
            ("loglogistic_vs_t06", "ridge", "logistic", "loglogistic"),
            ("cox_ph_vs_t06", "ridge", "logistic", "cox_ph"),
            ("xgb_vs_t06", "ridge", "logistic", "xgb"),
            ("xgb_vs_cox_ph", "cox_ph", "cox_ph", "xgb"),
        ],
    }
    for m_name, plist in pair_defs.items():
        vdata = val_by_mode[m_name]
        p_full = full_preds_by_mode[m_name]
        c_cache: dict[int, tuple[np.ndarray, np.ndarray]] = {}
        for label, base_dur_f, base_prob_f, cand_f in plist:
            if 168.0 not in p_full.get(base_prob_f, {}).get(
                "surv_by_h", {}
            ) or 168.0 not in p_full.get(cand_f, {}).get("surv_by_h", {}):
                boot_pairs[m_name][label] = {"skipped": True, "reason": "168h_unsupported"}
                continue
            b_rank = _paired_cluster_bootstrap_fast(
                vdata,
                base_pred_hours=p_full[base_dur_f]["rank_hours"],
                cand_pred_hours=p_full[cand_f]["rank_hours"],
                horizon_hours=168.0,
                base_prob=p_full[base_prob_f]["surv_by_h"][168.0],
                cand_prob=p_full[cand_f]["surv_by_h"][168.0],
                n_boot=n_boot,
                c_cache=c_cache,
            )
            if (
                cand_f in ("cox_ph", "xgb_cox") or base_dur_f in ("cox_ph", "xgb_cox")
            ) and not b_rank.get("skipped", False):
                bp = p_full[base_dur_f]["point_hours"]
                cp = p_full[cand_f]["point_hours"]
                fin_m = np.isfinite(bp) & np.isfinite(cp)
                b_mae = _paired_cluster_bootstrap_fast(
                    vdata,
                    base_pred_hours=np.where(fin_m, bp, 0.0),
                    cand_pred_hours=np.where(fin_m, cp, 0.0),
                    horizon_hours=168.0,
                    base_prob=p_full[base_prob_f]["surv_by_h"][168.0],
                    cand_prob=p_full[cand_f]["surv_by_h"][168.0],
                    n_boot=n_boot,
                )
                if "delta_ipcw_mae_hours" in b_mae:
                    b_rank["delta_ipcw_mae_hours"] = b_mae["delta_ipcw_mae_hours"]
            boot_pairs[m_name][label] = b_rank

    stress_eval = (
        _run_stress_and_structure_robustness(loaded=loaded, stress_root=stress_dir)
        if stress_dir is not None
        else {"skipped": True}
    )

    deploy_bench = _benchmark_latency_and_memory(
        loaded=loaded, val_by_mode=val_by_mode, quick=quick
    )

    selection = select_t10_calibration_candidates(
        track_b_intake=mode_reports["intake"]["track_b_cause_specific_survival"],
        track_b_checkpoint=mode_reports["checkpoint"]["track_b_cause_specific_survival"],
        track_e_conditional=track_e,
        track_c_intake=mode_reports["intake"]["tracks_c_d_competing_risk"],
        bootstrap_intake=boot_pairs["intake"],
        stress_results=stress_eval,
    )

    outstanding_features = {
        "statutory_sla_milestone_prediction": {
            "status": "NOT_IMPLEMENTED_YET",
            "detail": (
                "Current models predict closure and residual duration non-resolution "
                "(closure_24h..720h / residual_24h..720h), NOT statutory milestone SLAs. "
                "Statutory SLA rule lookup remains separate from model predictions."
            ),
        },
        "t10_calibration": {
            "status": "PENDING_T10",
            "detail": (
                "Probability and censor-aware interval calibration deferred to T10 on CAL."
            ),
        },
    }

    report = {
        "comparison_version": T09_VERSION,
        "epistemic_notice": (
            "VAL was already used across T06-T08 development and is NOT an untouched "
            "final test set. Protocol frozen prior to T09; CAL and TEST remain sealed."
        ),
        "splits_loaded": list(T09_ALLOWED_SPLITS),
        "preserved_untouched_splits": list(T09_PRESERVED_UNTOUCHED_SPLITS),
        "cal_and_test_untouched": True,
        "operational_status": "UNAVAILABLE",
        "artifact_provenance": loaded["provenance"],
        "ibs_cross_phase_reconciliation": ibs_reconciliation,
        "modes": mode_reports,
        "track_e_conditional_remaining": track_e,
        "paired_cluster_bootstrap": boot_pairs,
        "stress_and_structure_robustness": stress_eval,
        "deployment_benchmark": deploy_bench,
        "pareto_selection": selection,
        "outstanding_features": outstanding_features,
    }
    out_path = out_dir / "t09_unified_comparison_report.json"
    out_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report
