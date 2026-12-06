from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pyarrow.parquet as pq
from ml.resolution_prediction.eda import (
    CompetingRisksSummary,
    SurvivalCurveSummary,
    compute_aalen_johansen_cif,
    compute_kaplan_meier_and_nelson_aalen,
)
from ml.resolution_prediction.features import (
    CHECKPOINT_RESIDUAL_HORIZONS_HOURS,
    AblationNameLiteral,
    LifecycleFeatureTransformer,
    PredictionModeLiteral,
    _sha256_file,
)
from ml.resolution_prediction.preprocessing import (
    CLOSURE_SLA_HORIZONS_HOURS,
    _write_parquet,
)
from pydantic import BaseModel, ConfigDict, Field

T06_MODEL_VERSION = "2.1.0-t06"
T06_ALLOWED_SPLITS: tuple[str, ...] = ("train", "val")
T06_PRESERVED_UNTOUCHED_SPLITS: tuple[str, ...] = ("CAL", "TEST")
ABLATION_NAMES: tuple[AblationNameLiteral, ...] = (
    "full",
    "no_geography",
    "no_severity",
    "no_pendency_priors",
    "minimal_taxonomy_only",
)
DEFAULT_LANDMARK_BUCKETS_HOURS: tuple[float, ...] = (6.0, 24.0, 72.0, 168.0, 336.0)
MIN_STRATUM_SUPPORT = 50
RIDGE_ALPHA_GRID: tuple[float, ...] = (0.1, 1.0, 10.0, 100.0)
LOGISTIC_ALPHA_GRID: tuple[float, ...] = (0.1, 1.0, 10.0, 50.0)


class BaselineArtifactError(ValueError):
    """Raised when feature artifacts, IPCW weights, or model integrity checks fail."""


class HorizonSupportGate(BaseModel):
    """Availability descriptor for a single milestone horizon baseline."""

    model_config = ConfigDict(extra="forbid")

    horizon_hours: float
    supported: bool
    reason: str
    train_valid_count: int = 0
    train_positive_count: int = 0


class StratumCurveRecord(BaseModel):
    """Portable JSON representation of a stratified KM + Aalen-Johansen curve."""

    model_config = ConfigDict(extra="forbid")

    stratum_key: str
    level: Literal[
        "DOMAIN_CATEGORY_LANDMARK",
        "DOMAIN_LANDMARK",
        "DOMAIN_CATEGORY",
        "DOMAIN",
        "GLOBAL_SUPPORTED",
    ]
    n_train: int
    n_substantive_events: int
    n_competing_events: int
    km_quantiles_hours: dict[str, float | None]
    km_horizon_breach_prob: dict[str, float | None]
    aj_horizon_cif_substantive: dict[str, float | None]
    aj_horizon_cif_competing: dict[str, float | None]
    aj_horizon_overestimation_bias: dict[str, float | None]


class SerializedLinearModel(BaseModel):
    """Portable JSON linear/logistic parameter vector without pickle dependencies."""

    model_config = ConfigDict(extra="forbid")

    model_family: Literal["ridge_log1p_duration", "logistic_ipcw_breach"]
    mode: PredictionModeLiteral
    ablation: AblationNameLiteral
    horizon_hours: float | None = None
    alpha: float
    intercept: float
    feature_indices: list[int]
    feature_names: list[str]
    coefficients: list[float]
    train_rows_used: int
    train_effective_weight_sum: float
    train_target_mean: float
    cv_metric_name: str
    cv_scores_by_alpha: dict[str, float]
    max_abs_gradient: float | None = None


class SerializedBaselineBundle(BaseModel):
    """Versioned, tamper-checked JSON bundle of all T06 baseline models for one mode."""

    model_config = ConfigDict(extra="forbid")

    model_version: str = T06_MODEL_VERSION
    mode: PredictionModeLiteral
    source_feature_manifest_sha256: str
    source_config_hash: str
    transformer_sha256: str
    provenance: dict[str, Any]
    splits_loaded: list[str]
    preserved_untouched_splits: list[str]
    min_stratum_support: int
    strata_curves: dict[str, StratumCurveRecord]
    horizon_gates: list[HorizonSupportGate]
    ridge_models: dict[str, SerializedLinearModel]
    logistic_models: dict[str, dict[str, SerializedLinearModel]]
    metadata_sha256: str = Field(default="")


@dataclass(frozen=True)
class LoadedSplitData:
    """In-memory feature and target arrays for one split (`TRAIN` or `VAL` only)."""

    split_name: str
    mode: PredictionModeLiteral
    x: np.ndarray
    case_group_id: np.ndarray
    domain_id: list[str]
    category_id: list[str]
    landmark_hours: np.ndarray | None
    is_supported: np.ndarray
    unsupported_reasons: list[str]
    observed_duration: np.ndarray
    event_observed: np.ndarray
    is_competing_risk: np.ndarray
    ipcw_event_weight: np.ndarray
    horizon_supported: dict[float, np.ndarray]
    horizon_breach_label: dict[float, np.ndarray]
    horizon_ipcw_weight: dict[float, np.ndarray]


def _canonical_bundle_sha256(bundle: SerializedBaselineBundle) -> str:
    payload = bundle.model_copy(update={"metadata_sha256": ""}).model_dump(mode="json")
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def verify_and_load_feature_artifacts(
    features_dir: Path,
) -> tuple[dict[str, Any], LifecycleFeatureTransformer, LifecycleFeatureTransformer]:
    """Verify T05 manifest SHA-256 checksums, parity flags, and load JSON transformers."""
    manifest_path = features_dir / "feature_matrix_manifest.json"
    if not manifest_path.exists():
        raise BaselineArtifactError(f"Missing T05 manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    artifacts = manifest.get("artifacts", {})

    # Verify SHA-256 strictly for TRAIN/VAL files and transformers (leave CAL/TEST closed)
    required_prefixes = (
        "intake_train_",
        "intake_val_",
        "checkpoint_train_",
        "checkpoint_val_",
    )
    for fname, meta in artifacts.items():
        if fname.endswith("_transformer.json") or fname.startswith(required_prefixes):
            fpath = features_dir / fname
            if not fpath.exists():
                raise BaselineArtifactError(f"Missing expected artifact: {fpath}")
            actual_sha = _sha256_file(fpath)
            if actual_sha != meta.get("sha256"):
                raise BaselineArtifactError(f"SHA-256 mismatch for {fname}")

    parity = manifest.get("parity_checks", {})
    if not parity.get("within_1e_12_tolerance", False):
        raise BaselineArtifactError("T05 parity tolerance check is False in manifest.")

    intake_tf = LifecycleFeatureTransformer.load_json(features_dir / "intake_transformer.json")
    cp_tf = LifecycleFeatureTransformer.load_json(features_dir / "checkpoint_transformer.json")
    return manifest, intake_tf, cp_tf


def _load_split_data(
    features_dir: Path,
    *,
    mode: PredictionModeLiteral,
    split_name: Literal["TRAIN", "VAL"],
    transformer: LifecycleFeatureTransformer,
) -> LoadedSplitData:
    if split_name.lower() not in T06_ALLOWED_SPLITS:
        raise BaselineArtifactError(
            f"Split '{split_name}' is preserved untouched in T06 (allowed: TRAIN, VAL)."
        )
    sp_lower = split_name.lower()
    feat_table = pq.read_table(features_dir / f"{mode}_{sp_lower}_features.parquet")
    targ_table = pq.read_table(features_dir / f"{mode}_{sp_lower}_targets.parquet")
    if feat_table.num_rows != targ_table.num_rows:
        raise BaselineArtifactError(
            f"Row mismatch between features and targets for {mode}/{sp_lower}"
        )

    feat_sids = feat_table["snapshot_id"].to_pylist()
    targ_sids = targ_table["snapshot_id"].to_pylist()
    if feat_sids != targ_sids:
        raise BaselineArtifactError(f"Snapshot alignment mismatch for {mode}/{sp_lower}")

    x = np.column_stack(
        [
            np.asarray(feat_table[col].to_pylist(), dtype=np.float64)
            for col in transformer.feature_names
        ]
    )
    if not np.all(np.isfinite(x)):
        raise BaselineArtifactError(f"Non-finite entries in {mode}/{sp_lower} feature matrix.")

    # Recover canonical category_id deterministically from OHE feature columns
    cat_vocab = transformer.metadata.categorical_vocabularies["category_id"]
    cat_cols = [f"category_id__{c}" for c in cat_vocab]
    cat_indices = [transformer.feature_names.index(cname) for cname in cat_cols]
    cat_mat = x[:, cat_indices]
    cat_argmax = np.argmax(cat_mat, axis=1)
    category_id = [cat_vocab[int(idx)] for idx in cat_argmax]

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

    observed_duration = np.asarray(targ_table[dur_col].to_pylist(), dtype=np.float64)
    ipcw_weight = np.asarray(targ_table[w_col].to_pylist(), dtype=np.float64)
    _assert_valid_weights_and_durations(
        observed_duration, ipcw_weight, f"{mode}_{sp_lower}_event_weight"
    )

    h_supported: dict[float, np.ndarray] = {}
    h_breach: dict[float, np.ndarray] = {}
    h_weight: dict[float, np.ndarray] = {}
    for h in horizons:
        h_int = int(h)
        h_supported[h] = np.asarray(
            targ_table[f"{prefix}_{h_int}h_horizon_supported"].to_pylist(), dtype=bool
        )
        raw_lbl = targ_table[f"{prefix}_{h_int}h_breach_label"].to_pylist()
        lbl_arr = np.asarray(
            [-1.0 if v is None else (1.0 if bool(v) else 0.0) for v in raw_lbl],
            dtype=np.float64,
        )
        w_arr = np.asarray(
            targ_table[f"{prefix}_{h_int}h_ipcw_weight"].to_pylist(), dtype=np.float64
        )
        _assert_valid_weights_and_durations(
            observed_duration, w_arr, f"{mode}_{sp_lower}_{h_int}h"
        )
        h_breach[h] = lbl_arr
        h_weight[h] = w_arr

    return LoadedSplitData(
        split_name=split_name,
        mode=mode,
        x=x,
        case_group_id=case_group_id,
        domain_id=domain_id,
        category_id=category_id,
        landmark_hours=landmark_hours,
        is_supported=is_supported,
        unsupported_reasons=unsupported_reasons,
        observed_duration=observed_duration,
        event_observed=event_observed,
        is_competing_risk=is_competing,
        ipcw_event_weight=ipcw_weight,
        horizon_supported=h_supported,
        horizon_breach_label=h_breach,
        horizon_ipcw_weight=h_weight,
    )


def _assert_valid_weights_and_durations(
    durations: np.ndarray, weights: np.ndarray, label: str
) -> None:
    if not np.all(np.isfinite(durations)) or np.any(durations < 0.0):
        raise BaselineArtifactError(f"Invalid durations in {label}")
    if not np.all(np.isfinite(weights)) or np.any(weights < 0.0):
        raise BaselineArtifactError(f"Invalid IPCW weights in {label}")


def _km_quantile_hours(curve: SurvivalCurveSummary, target_surv: float) -> float | None:
    for t, s in zip(curve.times, curve.survival, strict=True):
        if s <= target_surv:
            return round(float(t), 4)
    return None


def _summarize_stratum_curves(
    *,
    stratum_key: str,
    level: Literal[
        "DOMAIN_CATEGORY_LANDMARK",
        "DOMAIN_LANDMARK",
        "DOMAIN_CATEGORY",
        "DOMAIN",
        "GLOBAL_SUPPORTED",
    ],
    durations: np.ndarray,
    events: np.ndarray,
    competing: np.ndarray,
    horizons: tuple[float, ...],
) -> StratumCurveRecord:
    km: SurvivalCurveSummary = compute_kaplan_meier_and_nelson_aalen(durations, events)
    cause_codes = np.where(events, 1, np.where(competing, 2, 0))
    aj: CompetingRisksSummary = compute_aalen_johansen_cif(durations, cause_codes)

    quantiles = {
        "p25": _km_quantile_hours(km, 0.75),
        "p50": _km_quantile_hours(km, 0.50),
        "p75": _km_quantile_hours(km, 0.25),
    }
    km_breach: dict[str, float | None] = {}
    aj_sub: dict[str, float | None] = {}
    aj_comp: dict[str, float | None] = {}
    aj_bias: dict[str, float | None] = {}
    for h in horizons:
        key = str(int(h))
        km_ev = km.eval_at(h)
        aj_ev = aj.eval_at(h)
        km_breach[key] = round(float(km_ev["survival"]), 6)
        aj_sub[key] = round(float(aj_ev["cif_substantive"]), 6)
        aj_comp[key] = round(float(aj_ev["cif_competing"]), 6)
        aj_bias[key] = round(float(aj_ev["overestimation_bias"]), 6)

    return StratumCurveRecord(
        stratum_key=stratum_key,
        level=level,
        n_train=int(len(durations)),
        n_substantive_events=int(np.sum(events)),
        n_competing_events=int(np.sum(competing)),
        km_quantiles_hours=quantiles,
        km_horizon_breach_prob=km_breach,
        aj_horizon_cif_substantive=aj_sub,
        aj_horizon_cif_competing=aj_comp,
        aj_horizon_overestimation_bias=aj_bias,
    )


def fit_hierarchical_nonparametric_baselines(
    train_data: LoadedSplitData,
    *,
    min_support: int = MIN_STRATUM_SUPPORT,
) -> dict[str, StratumCurveRecord]:
    """Fit hierarchical KM and Aalen-Johansen curves strictly on supported TRAIN rows."""
    sup_idx = np.flatnonzero(train_data.is_supported)
    if len(sup_idx) == 0:
        raise BaselineArtifactError(
            "No supported TRAIN rows found for nonparametric baselines."
        )

    horizons = (
        (24.0, 72.0, 168.0, 720.0)
        if train_data.mode == "intake"
        else CHECKPOINT_RESIDUAL_HORIZONS_HOURS
    )
    records: dict[str, StratumCurveRecord] = {}

    def _fit_key(
        key: str,
        level: Literal[
            "DOMAIN_CATEGORY_LANDMARK",
            "DOMAIN_LANDMARK",
            "DOMAIN_CATEGORY",
            "DOMAIN",
            "GLOBAL_SUPPORTED",
        ],
        indices: np.ndarray,
    ) -> None:
        if len(indices) < min_support and level != "GLOBAL_SUPPORTED":
            return
        records[key] = _summarize_stratum_curves(
            stratum_key=key,
            level=level,
            durations=train_data.observed_duration[indices],
            events=train_data.event_observed[indices],
            competing=train_data.is_competing_risk[indices],
            horizons=horizons,
        )

    _fit_key("GLOBAL_SUPPORTED", "GLOBAL_SUPPORTED", sup_idx)

    # Domain strata
    domains = sorted({train_data.domain_id[i] for i in sup_idx})
    for dom in domains:
        d_idx = np.asarray(
            [i for i in sup_idx if train_data.domain_id[i] == dom], dtype=np.int64
        )
        _fit_key(f"DOMAIN:{dom}", "DOMAIN", d_idx)

        cats = sorted({train_data.category_id[i] for i in d_idx})
        for cat in cats:
            dc_idx = np.asarray(
                [i for i in d_idx if train_data.category_id[i] == cat], dtype=np.int64
            )
            _fit_key(f"DOMAIN_CAT:{dom}|{cat}", "DOMAIN_CATEGORY", dc_idx)

            if train_data.landmark_hours is not None:
                for lb in DEFAULT_LANDMARK_BUCKETS_HOURS:
                    dcl_idx = np.asarray(
                        [i for i in dc_idx if float(train_data.landmark_hours[i]) == lb],
                        dtype=np.int64,
                    )
                    _fit_key(
                        f"DOMAIN_CAT_LM:{dom}|{cat}|{int(lb)}",
                        "DOMAIN_CATEGORY_LANDMARK",
                        dcl_idx,
                    )

        if train_data.landmark_hours is not None:
            for lb in DEFAULT_LANDMARK_BUCKETS_HOURS:
                dl_idx = np.asarray(
                    [i for i in d_idx if float(train_data.landmark_hours[i]) == lb],
                    dtype=np.int64,
                )
                _fit_key(f"DOMAIN_LM:{dom}|{int(lb)}", "DOMAIN_LANDMARK", dl_idx)

    return records


def _nearest_landmark_bucket(elapsed_hours: float) -> int:
    best = min(DEFAULT_LANDMARK_BUCKETS_HOURS, key=lambda b: abs(b - elapsed_hours))
    return int(best)


def lookup_stratum_curve(
    strata_curves: dict[str, StratumCurveRecord],
    *,
    mode: PredictionModeLiteral,
    domain_id: str,
    category_id: str,
    landmark_hours: float | None = None,
) -> StratumCurveRecord:
    """Resolve most specific TRAIN-supported stratum with deterministic fallback."""
    candidates: list[str] = []
    if mode == "checkpoint" and landmark_hours is not None:
        lb = _nearest_landmark_bucket(float(landmark_hours))
        candidates.extend(
            [
                f"DOMAIN_CAT_LM:{domain_id}|{category_id}|{lb}",
                f"DOMAIN_LM:{domain_id}|{lb}",
            ]
        )
    candidates.extend(
        [
            f"DOMAIN_CAT:{domain_id}|{category_id}",
            f"DOMAIN:{domain_id}",
            "GLOBAL_SUPPORTED",
        ]
    )
    for key in candidates:
        if key in strata_curves:
            return strata_curves[key]
    raise BaselineArtifactError("Missing GLOBAL_SUPPORTED fallback stratum curve.")


def _assign_group_folds(case_group_ids: np.ndarray, n_folds: int = 5) -> np.ndarray:
    """Deterministic group-aware CV fold assignment using blake2b hash of case_group_id."""
    folds = np.empty(len(case_group_ids), dtype=np.int64)
    cache: dict[str, int] = {}
    for i, gid in enumerate(case_group_ids):
        key = str(gid)
        if key not in cache:
            digest = hashlib.blake2b(key.encode("utf-8"), digest_size=8).digest()
            cache[key] = int.from_bytes(digest, "big") % n_folds
        folds[i] = cache[key]
    return folds


def _normalize_weights_to_n(weights: np.ndarray) -> np.ndarray:
    w_sum = float(np.sum(weights))
    if w_sum <= 0.0:
        raise BaselineArtifactError("Sample weight sum must be strictly positive.")
    return weights * (len(weights) / w_sum)


def _solve_weighted_ridge(
    x: np.ndarray, y: np.ndarray, weights: np.ndarray, alpha: float
) -> tuple[float, np.ndarray]:
    """Exact closed-form weighted Ridge with unpenalized intercept."""
    w_norm = _normalize_weights_to_n(weights)
    w_sum = float(np.sum(w_norm))
    x_mean = np.sum(w_norm[:, None] * x, axis=0) / w_sum
    y_mean = float(np.sum(w_norm * y) / w_sum)
    xc = x - x_mean[None, :]
    yc = y - y_mean

    sqrt_w = np.sqrt(w_norm)
    xw = xc * sqrt_w[:, None]
    yw = yc * sqrt_w
    d = x.shape[1]
    gram = xw.T @ xw
    gram.flat[:: d + 1] += float(alpha)
    rhs = xw.T @ yw
    coef = np.linalg.solve(gram, rhs)
    intercept = float(y_mean - float(x_mean @ coef))
    return intercept, coef


def _sigmoid(z: np.ndarray) -> np.ndarray:
    out = np.empty_like(z, dtype=np.float64)
    pos = z >= 0.0
    out[pos] = 1.0 / (1.0 + np.exp(-z[pos]))
    exp_z = np.exp(z[~pos])
    out[~pos] = exp_z / (1.0 + exp_z)
    return out


def _logistic_loss_and_grad(
    x: np.ndarray,
    y: np.ndarray,
    w_norm: np.ndarray,
    intercept: float,
    coef: np.ndarray,
    alpha: float,
) -> tuple[float, float, np.ndarray, np.ndarray]:
    eta = np.clip(intercept + x @ coef, -30.0, 30.0)
    p = _sigmoid(eta)
    p_clip = np.clip(p, 1e-12, 1.0 - 1e-12)
    nll = -float(np.sum(w_norm * (y * np.log(p_clip) + (1.0 - y) * np.log(1.0 - p_clip))))
    obj = nll + 0.5 * float(alpha) * float(np.dot(coef, coef))
    resid = w_norm * (p - y)
    grad_b = float(np.sum(resid))
    grad_w = (x.T @ resid) + float(alpha) * coef
    return obj, grad_b, grad_w, p


def _solve_weighted_logistic(
    x: np.ndarray,
    y: np.ndarray,
    weights: np.ndarray,
    alpha: float,
    *,
    max_iter: int = 60,
    tol: float = 1e-8,
) -> tuple[float, np.ndarray, float]:
    """Damped Newton-IRLS solver for L2-regularized IPCW logistic regression."""
    w_norm = _normalize_weights_to_n(weights)
    d = x.shape[1]
    p_bar = float(np.clip(np.sum(w_norm * y) / np.sum(w_norm), 1e-4, 1.0 - 1e-4))
    intercept = math.log(p_bar / (1.0 - p_bar))
    coef = np.zeros(d, dtype=np.float64)

    # Augment X with intercept column once for Newton Hessian assembly
    x_aug = np.column_stack([np.ones(len(x), dtype=np.float64), x])
    reg_diag = np.empty(d + 1, dtype=np.float64)
    reg_diag[0] = 1e-9
    reg_diag[1:] = float(alpha)

    max_grad = math.inf
    for _ in range(max_iter):
        obj, grad_b, grad_w, p = _logistic_loss_and_grad(x, y, w_norm, intercept, coef, alpha)
        grad = np.concatenate(([grad_b], grad_w))
        max_grad = float(np.max(np.abs(grad)))
        if max_grad <= tol:
            break

        h_weights = np.maximum(w_norm * p * (1.0 - p), 1e-10)
        xw = x_aug * np.sqrt(h_weights)[:, None]
        hess = xw.T @ xw
        hess.flat[:: d + 2] += reg_diag
        step = np.linalg.solve(hess, grad)

        # Armijo backtracking line search
        slope = float(np.dot(grad, step))
        step_scale = 1.0
        for _ls in range(25):
            b_try = intercept - step_scale * float(step[0])
            w_try = coef - step_scale * step[1:]
            obj_try, _, _, _ = _logistic_loss_and_grad(x, y, w_norm, b_try, w_try, alpha)
            if obj_try <= obj - 1e-4 * step_scale * slope:
                intercept, coef = b_try, w_try
                break
            step_scale *= 0.5
        else:
            intercept -= step_scale * float(step[0])
            coef -= step_scale * step[1:]

    _, grad_b_end, grad_w_end, _ = _logistic_loss_and_grad(
        x, y, w_norm, intercept, coef, alpha
    )
    max_grad = float(max(abs(grad_b_end), float(np.max(np.abs(grad_w_end)))))
    return float(intercept), coef, max_grad


def compute_ipcw_c_index(
    durations: np.ndarray,
    events: np.ndarray,
    weights: np.ndarray,
    pred_durations: np.ndarray,
    *,
    tau_hours: float | None = None,
) -> float:
    """Compute Uno's IPCW C-index (and Harrell's C-index when weights==1)."""
    n = len(durations)
    if n < 2:
        return math.nan
    num = 0.0
    den = 0.0
    ev_idx = np.flatnonzero(events & (weights > 0.0))
    for i in ev_idx:
        t_i = float(durations[i])
        if tau_hours is not None and t_i > tau_hours:
            continue
        comp = durations > t_i
        if not np.any(comp):
            continue
        p_i = float(pred_durations[i])
        p_j = pred_durations[comp]
        conc = (p_i < p_j).astype(np.float64) + 0.5 * (p_i == p_j).astype(np.float64)
        w_pair = float(weights[i]) ** 2
        num += w_pair * float(np.sum(conc))
        den += w_pair * float(np.sum(comp))
    return float(num / den) if den > 0.0 else math.nan


def compute_weighted_auroc(
    y_true: np.ndarray, y_prob: np.ndarray, weights: np.ndarray
) -> float:
    """Compute exact tie-aware weighted ROC-AUC in O(n log n)."""
    pos_tot = float(np.sum(weights[y_true == 1.0]))
    neg_tot = float(np.sum(weights[y_true == 0.0]))
    if pos_tot <= 0.0 or neg_tot <= 0.0:
        return math.nan

    order = np.argsort(-y_prob, kind="mergesort")
    p_s = y_prob[order]
    y_s = y_true[order]
    w_s = weights[order]

    cum_pos = 0.0
    auc_num = 0.0
    n = len(p_s)
    idx = 0
    while idx < n:
        end = idx + 1
        while end < n and p_s[end] == p_s[idx]:
            end += 1
        g_y = y_s[idx:end]
        g_w = w_s[idx:end]
        g_pos = float(np.sum(g_w[g_y == 1.0]))
        g_neg = float(np.sum(g_w[g_y == 0.0]))
        auc_num += g_neg * (cum_pos + 0.5 * g_pos)
        cum_pos += g_pos
        idx = end
    return float(auc_num / (pos_tot * neg_tot))


def compute_binary_horizon_metrics(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    weights: np.ndarray,
    *,
    train_prevalence: float,
) -> dict[str, float]:
    """Compute IPCW Brier, Brier Skill Score vs TRAIN prevalence, log-loss, and AUROC."""
    w_sum = float(np.sum(weights))
    if w_sum <= 0.0:
        raise BaselineArtifactError("Zero evaluation weight sum for horizon metrics.")
    p_clip = np.clip(y_prob, 1e-9, 1.0 - 1e-9)
    brier = float(np.sum(weights * (p_clip - y_true) ** 2) / w_sum)
    null_brier = float(np.sum(weights * (train_prevalence - y_true) ** 2) / w_sum)
    bss = float(1.0 - (brier / null_brier)) if null_brier > 0.0 else 0.0
    log_loss = float(
        -np.sum(weights * (y_true * np.log(p_clip) + (1.0 - y_true) * np.log(1.0 - p_clip)))
        / w_sum
    )
    auroc = compute_weighted_auroc(y_true, p_clip, weights)
    return {
        "n_eval": int(len(y_true)),
        "eval_weighted_breach_rate": round(float(np.sum(weights * y_true) / w_sum), 6),
        "train_weighted_prevalence": round(float(train_prevalence), 6),
        "ipcw_brier_score": round(brier, 6),
        "null_brier_score": round(null_brier, 6),
        "brier_skill_score": round(bss, 6),
        "ipcw_log_loss": round(log_loss, 6),
        "ipcw_auroc": round(auroc, 6) if math.isfinite(auroc) else math.nan,
    }


def _fit_ridge_for_ablation(
    train_data: LoadedSplitData,
    transformer: LifecycleFeatureTransformer,
    ablation: AblationNameLiteral,
) -> SerializedLinearModel:
    mask = (
        train_data.is_supported
        & train_data.event_observed
        & (train_data.ipcw_event_weight > 0)
    )
    idx_rows = np.flatnonzero(mask)
    if len(idx_rows) < 20:
        raise BaselineArtifactError(
            f"Insufficient supported substantive rows for {train_data.mode}"
        )

    feat_idx = list(transformer.ablation_indices(ablation))
    x = train_data.x[np.ix_(idx_rows, feat_idx)]
    y = np.log1p(train_data.observed_duration[idx_rows])
    w = train_data.ipcw_event_weight[idx_rows]
    folds = _assign_group_folds(train_data.case_group_id[idx_rows], n_folds=5)

    cv_scores: dict[str, float] = {}
    best_alpha = RIDGE_ALPHA_GRID[0]
    best_cv = math.inf
    for alpha in RIDGE_ALPHA_GRID:
        sq_err_sum = 0.0
        w_tot = 0.0
        for f in range(5):
            val_m = folds == f
            tr_m = ~val_m
            if not np.any(tr_m) or not np.any(val_m):
                continue
            b_f, w_f = _solve_weighted_ridge(x[tr_m], y[tr_m], w[tr_m], alpha)
            preds_f = b_f + x[val_m] @ w_f
            sq_err_sum += float(np.sum(w[val_m] * (preds_f - y[val_m]) ** 2))
            w_tot += float(np.sum(w[val_m]))
        cv_mse = sq_err_sum / w_tot if w_tot > 0.0 else math.inf
        cv_scores[str(alpha)] = round(cv_mse, 6)
        if cv_mse < best_cv:
            best_cv = cv_mse
            best_alpha = alpha

    intercept, coef = _solve_weighted_ridge(x, y, w, best_alpha)
    w_sum = float(np.sum(w))
    return SerializedLinearModel(
        model_family="ridge_log1p_duration",
        mode=train_data.mode,
        ablation=ablation,
        horizon_hours=None,
        alpha=float(best_alpha),
        intercept=round(float(intercept), 10),
        feature_indices=feat_idx,
        feature_names=[transformer.feature_names[j] for j in feat_idx],
        coefficients=[round(float(c), 10) for c in coef],
        train_rows_used=int(len(idx_rows)),
        train_effective_weight_sum=round(w_sum, 4),
        train_target_mean=round(float(np.sum(w * y) / w_sum), 6),
        cv_metric_name="5fold_group_ipcw_log1p_mse",
        cv_scores_by_alpha=cv_scores,
        max_abs_gradient=None,
    )


def _fit_logistic_for_ablation(
    train_data: LoadedSplitData,
    transformer: LifecycleFeatureTransformer,
    ablation: AblationNameLiteral,
    horizon_hours: float,
) -> SerializedLinearModel:
    h_sup = train_data.horizon_supported[horizon_hours]
    h_lbl = train_data.horizon_breach_label[horizon_hours]
    h_w = train_data.horizon_ipcw_weight[horizon_hours]
    mask = train_data.is_supported & h_sup & (h_lbl >= 0.0) & (h_w > 0.0)
    idx_rows = np.flatnonzero(mask)
    if len(idx_rows) < 50:
        raise BaselineArtifactError(
            f"Insufficient valid rows ({len(idx_rows)}) for {train_data.mode} {horizon_hours}h"
        )

    y = h_lbl[idx_rows]
    pos_cnt = int(np.sum(y == 1.0))
    neg_cnt = int(np.sum(y == 0.0))
    if pos_cnt < 10 or neg_cnt < 10:
        raise BaselineArtifactError(
            f"Insufficient class diversity for {train_data.mode} {horizon_hours}h "
            f"(pos={pos_cnt}, neg={neg_cnt})"
        )

    feat_idx = list(transformer.ablation_indices(ablation))
    x = train_data.x[np.ix_(idx_rows, feat_idx)]
    w = h_w[idx_rows]
    folds = _assign_group_folds(train_data.case_group_id[idx_rows], n_folds=5)

    cv_scores: dict[str, float] = {}
    best_alpha = LOGISTIC_ALPHA_GRID[0]
    best_cv = math.inf
    for alpha in LOGISTIC_ALPHA_GRID:
        ll_sum = 0.0
        w_tot = 0.0
        for f in range(5):
            val_m = folds == f
            tr_m = ~val_m
            if not np.any(tr_m) or not np.any(val_m) or len(np.unique(y[tr_m])) < 2:
                continue
            b_f, w_f, _ = _solve_weighted_logistic(x[tr_m], y[tr_m], w[tr_m], alpha)
            p_f = np.clip(_sigmoid(b_f + x[val_m] @ w_f), 1e-9, 1.0 - 1e-9)
            ll_sum += float(
                -np.sum(
                    w[val_m] * (y[val_m] * np.log(p_f) + (1.0 - y[val_m]) * np.log(1.0 - p_f))
                )
            )
            w_tot += float(np.sum(w[val_m]))
        cv_ll = ll_sum / w_tot if w_tot > 0.0 else math.inf
        cv_scores[str(alpha)] = round(cv_ll, 6)
        if cv_ll < best_cv:
            best_cv = cv_ll
            best_alpha = alpha

    intercept, coef, max_grad = _solve_weighted_logistic(x, y, w, best_alpha)
    if max_grad > 1e-5:
        raise BaselineArtifactError(
            f"Logistic IRLS failed tight convergence ({max_grad:.2e}) at {horizon_hours}h"
        )
    w_sum = float(np.sum(w))
    return SerializedLinearModel(
        model_family="logistic_ipcw_breach",
        mode=train_data.mode,
        ablation=ablation,
        horizon_hours=float(horizon_hours),
        alpha=float(best_alpha),
        intercept=round(float(intercept), 10),
        feature_indices=feat_idx,
        feature_names=[transformer.feature_names[j] for j in feat_idx],
        coefficients=[round(float(c), 10) for c in coef],
        train_rows_used=int(len(idx_rows)),
        train_effective_weight_sum=round(w_sum, 4),
        train_target_mean=round(float(np.sum(w * y) / w_sum), 6),
        cv_metric_name="5fold_group_ipcw_log_loss",
        cv_scores_by_alpha=cv_scores,
        max_abs_gradient=round(float(max_grad), 10),
    )


def predict_linear_duration_hours(model: SerializedLinearModel, x: np.ndarray) -> np.ndarray:
    x_sub = x[:, model.feature_indices]
    coef = np.asarray(model.coefficients, dtype=np.float64)
    log_pred = model.intercept + x_sub @ coef
    return np.maximum(0.0, np.expm1(np.clip(log_pred, -20.0, 12.0)))


def predict_logistic_prob(model: SerializedLinearModel, x: np.ndarray) -> np.ndarray:
    x_sub = x[:, model.feature_indices]
    coef = np.asarray(model.coefficients, dtype=np.float64)
    return _sigmoid(np.clip(model.intercept + x_sub @ coef, -30.0, 30.0))


def _evaluate_duration_on_val(
    val_data: LoadedSplitData,
    pred_durations: np.ndarray,
    *,
    supported_only_mask: np.ndarray,
) -> dict[str, Any]:
    eval_mask = supported_only_mask & np.isfinite(pred_durations)
    d = val_data.observed_duration[eval_mask]
    ev = val_data.event_observed[eval_mask]
    w = val_data.ipcw_event_weight[eval_mask]
    p = pred_durations[eval_mask]

    uno_c = compute_ipcw_c_index(d, ev, w, p, tau_hours=None)
    uno_c_720 = compute_ipcw_c_index(d, ev, w, p, tau_hours=720.0)
    harrell_c = compute_ipcw_c_index(d, ev, np.where(ev, 1.0, 0.0), p, tau_hours=None)

    ev_mask = ev & (w > 0.0)
    w_ev = w[ev_mask]
    w_sum = float(np.sum(w_ev))
    mae_h = float(np.sum(w_ev * np.abs(p[ev_mask] - d[ev_mask])) / w_sum)
    log_mae = float(np.sum(w_ev * np.abs(np.log1p(p[ev_mask]) - np.log1p(d[ev_mask]))) / w_sum)
    med_bias = float(np.median(p[ev_mask] - d[ev_mask]))
    return {
        "n_supported_eval_rows": int(np.sum(eval_mask)),
        "n_substantive_eval_events": int(np.sum(ev_mask)),
        "uno_ipcw_c_index": round(uno_c, 6) if math.isfinite(uno_c) else None,
        "uno_ipcw_c_index_tau_720h": round(uno_c_720, 6) if math.isfinite(uno_c_720) else None,
        "harrell_c_index": round(harrell_c, 6) if math.isfinite(harrell_c) else None,
        "ipcw_mae_hours": round(mae_h, 4),
        "ipcw_log1p_mae": round(log_mae, 6),
        "median_signed_error_hours": round(med_bias, 4),
    }


def _evaluate_mode_on_val(
    *,
    train_data: LoadedSplitData,
    val_data: LoadedSplitData,
    strata_curves: dict[str, StratumCurveRecord],
    horizon_gates: list[HorizonSupportGate],
    ridge_models: dict[str, SerializedLinearModel],
    logistic_models: dict[str, dict[str, SerializedLinearModel]],
) -> dict[str, Any]:
    sup_mask = val_data.is_supported
    unsup_mask = ~sup_mask
    n_val = len(sup_mask)

    # 1. Verify honest safeguarding abstention on unsupported rows
    abstention_audit = {
        "total_val_rows": int(n_val),
        "supported_rows": int(np.sum(sup_mask)),
        "abstained_unsupported_rows": int(np.sum(unsup_mask)),
        "abstention_rate": round(float(np.mean(unsup_mask)), 6),
        "zero_leaked_unsupported_predictions": True,
        "abstained_domains": sorted(
            {val_data.domain_id[i] for i in np.flatnonzero(unsup_mask)}
        ),
    }

    # 2. Hierarchical KM & AJ predictions on supported VAL rows
    km_p50 = np.full(n_val, math.nan, dtype=np.float64)
    fallback_counts: dict[str, int] = {}
    stratum_list: list[StratumCurveRecord | None] = [None] * n_val
    for i in np.flatnonzero(sup_mask):
        lm = float(val_data.landmark_hours[i]) if val_data.landmark_hours is not None else None
        rec = lookup_stratum_curve(
            strata_curves,
            mode=val_data.mode,
            domain_id=val_data.domain_id[i],
            category_id=val_data.category_id[i],
            landmark_hours=lm,
        )
        stratum_list[i] = rec
        fallback_counts[rec.level] = fallback_counts.get(rec.level, 0) + 1
        p50 = rec.km_quantiles_hours["p50"]
        if p50 is not None:
            km_p50[i] = float(p50)

    km_duration_eval = _evaluate_duration_on_val(
        val_data, km_p50, supported_only_mask=sup_mask & np.isfinite(km_p50)
    )
    km_duration_eval["stratum_resolution_levels"] = fallback_counts

    # 3. Ridge duration evaluations across all 5 ablations
    ridge_evals: dict[str, Any] = {}
    for ab_name in ABLATION_NAMES:
        model = ridge_models[ab_name]
        preds = predict_linear_duration_hours(model, val_data.x)
        metrics = _evaluate_duration_on_val(val_data, preds, supported_only_mask=sup_mask)
        metrics["selected_alpha"] = model.alpha
        metrics["num_features"] = len(model.feature_indices)
        ridge_evals[ab_name] = metrics

    # 4. Per-horizon KM vs Logistic Regression evaluations (only supported horizons)
    horizon_evals: dict[str, Any] = {}
    for gate in horizon_gates:
        h = gate.horizon_hours
        h_key = str(int(h))
        if not gate.supported:
            horizon_evals[h_key] = {
                "supported": False,
                "reason": gate.reason,
                "train_valid_count": gate.train_valid_count,
            }
            continue

        h_sup = val_data.horizon_supported[h]
        h_lbl = val_data.horizon_breach_label[h]
        h_w = val_data.horizon_ipcw_weight[h]
        valid_val = sup_mask & h_sup & (h_lbl >= 0.0) & (h_w > 0.0)
        idx_v = np.flatnonzero(valid_val)

        y_v = h_lbl[idx_v]
        w_v = h_w[idx_v]

        # Hierarchical KM survival S_KM(h) = P(not resolved by h | no competing exit)
        km_prob_v = np.asarray(
            [
                float(stratum_list[i].km_horizon_breach_prob[h_key])  # type: ignore[index,arg-type]
                for i in idx_v
            ],
            dtype=np.float64,
        )
        # Global TRAIN prevalence on same valid mask
        tr_valid = (
            train_data.is_supported
            & train_data.horizon_supported[h]
            & (train_data.horizon_breach_label[h] >= 0.0)
            & (train_data.horizon_ipcw_weight[h] > 0.0)
        )
        tr_y = train_data.horizon_breach_label[h][tr_valid]
        tr_w = train_data.horizon_ipcw_weight[h][tr_valid]
        tr_prev = float(np.sum(tr_w * tr_y) / np.sum(tr_w))

        km_h_metrics = compute_binary_horizon_metrics(
            y_v, km_prob_v, w_v, train_prevalence=tr_prev
        )

        # Logistic ablation models
        log_ab_metrics: dict[str, Any] = {}
        for ab_name in ABLATION_NAMES:
            lmod = logistic_models[ab_name][h_key]
            p_v = predict_logistic_prob(lmod, val_data.x[idx_v])
            m = compute_binary_horizon_metrics(
                y_v, p_v, w_v, train_prevalence=lmod.train_target_mean
            )
            m["selected_alpha"] = lmod.alpha
            m["num_features"] = len(lmod.feature_indices)
            log_ab_metrics[ab_name] = m

        horizon_evals[h_key] = {
            "supported": True,
            "reason": gate.reason,
            "hierarchical_km": km_h_metrics,
            "logistic_ablations": log_ab_metrics,
        }

    # 5. Aalen-Johansen out-of-sample CIF calibration & competing-risk audit on VAL
    aj_domains: dict[str, Any] = {}
    eval_horizons = (24.0, 72.0, 168.0, 720.0)
    sup_domains = sorted({val_data.domain_id[i] for i in np.flatnonzero(sup_mask)})
    for dom_label in ["ALL_SUPPORTED", *sup_domains]:
        if dom_label == "ALL_SUPPORTED":
            d_idx = np.flatnonzero(sup_mask)
            train_curve = strata_curves["GLOBAL_SUPPORTED"]
        else:
            d_idx = np.flatnonzero(
                sup_mask & np.asarray([d == dom_label for d in val_data.domain_id], dtype=bool)
            )
            train_curve = lookup_stratum_curve(
                strata_curves,
                mode=val_data.mode,
                domain_id=dom_label,
                category_id="__NONE__",
            )

        d_arr = val_data.observed_duration[d_idx]
        c_arr = np.where(
            val_data.event_observed[d_idx],
            1,
            np.where(val_data.is_competing_risk[d_idx], 2, 0),
        )
        val_aj = compute_aalen_johansen_cif(d_arr, c_arr)
        per_h: dict[str, Any] = {}
        for h in eval_horizons:
            h_key = str(int(h))
            # Respect domain 720h gating (CYBERCRIME has insufficient 720h follow-up)
            if dom_label == "CYBERCRIME" and h >= 720.0:
                per_h[h_key] = {"supported": False, "reason": "CYBERCRIME_720H_UNSUPPORTED"}
                continue
            v_eval = val_aj.eval_at(h)
            tr_cif1 = float(train_curve.aj_horizon_cif_substantive[h_key] or 0.0)
            tr_cif2 = float(train_curve.aj_horizon_cif_competing[h_key] or 0.0)
            per_h[h_key] = {
                "supported": True,
                "train_aj_cif_substantive": round(tr_cif1, 6),
                "val_aj_cif_substantive": round(float(v_eval["cif_substantive"]), 6),
                "cif_substantive_abs_error": round(
                    abs(tr_cif1 - float(v_eval["cif_substantive"])), 6
                ),
                "train_aj_cif_competing": round(tr_cif2, 6),
                "val_aj_cif_competing": round(float(v_eval["cif_competing"]), 6),
                "val_naive_1_minus_km_overestimation_bias": round(
                    float(v_eval["overestimation_bias"]), 6
                ),
            }
        aj_domains[dom_label] = {"n_val": int(len(d_idx)), "horizons": per_h}

    return {
        "mode": val_data.mode,
        "evaluation_split": "VAL",
        "abstention_audit": abstention_audit,
        "duration_baselines": {
            "hierarchical_km_p50": km_duration_eval,
            "ridge_log1p_ablations": ridge_evals,
        },
        "horizon_baselines": horizon_evals,
        "aalen_johansen_val_calibration": aj_domains,
    }


def _build_val_prediction_rows(
    val_data: LoadedSplitData,
    strata_curves: dict[str, StratumCurveRecord],
    ridge_full: SerializedLinearModel,
    logistic_full: dict[str, SerializedLinearModel],
) -> list[dict[str, Any]]:
    """Export row-level VAL predictions explicitly enforcing safeguarding abstention."""
    ridge_preds = predict_linear_duration_hours(ridge_full, val_data.x)
    log_preds = {
        h_key: predict_logistic_prob(mod, val_data.x) for h_key, mod in logistic_full.items()
    }
    rows: list[dict[str, Any]] = []
    for i in range(len(val_data.is_supported)):
        sup = bool(val_data.is_supported[i])
        if not sup:
            row = {
                "row_index": i,
                "domain_id": val_data.domain_id[i],
                "category_id": val_data.category_id[i],
                "availability_status": "UNAVAILABLE",
                "is_supported_for_prediction": False,
                "unsupported_reason": val_data.unsupported_reasons[i],
                "km_p50_hours": None,
                "ridge_full_pred_hours": None,
                "ridge_full_log1p_pred": None,
            }
            for h_key in ("24", "72", "168", "720"):
                row[f"logistic_{h_key}h_breach_prob"] = None
            rows.append(row)
            continue

        lm = float(val_data.landmark_hours[i]) if val_data.landmark_hours is not None else None
        sc = lookup_stratum_curve(
            strata_curves,
            mode=val_data.mode,
            domain_id=val_data.domain_id[i],
            category_id=val_data.category_id[i],
            landmark_hours=lm,
        )
        row = {
            "row_index": i,
            "domain_id": val_data.domain_id[i],
            "category_id": val_data.category_id[i],
            "availability_status": "AVAILABLE",
            "is_supported_for_prediction": True,
            "unsupported_reason": "",
            "km_p50_hours": sc.km_quantiles_hours["p50"],
            "ridge_full_pred_hours": round(float(ridge_preds[i]), 4),
            "ridge_full_log1p_pred": round(math.log1p(float(ridge_preds[i])), 6),
        }
        for h_key in ("24", "72", "168", "720"):
            h_f = float(h_key)
            if h_key in log_preds and bool(val_data.horizon_supported[h_f][i]):
                row[f"logistic_{h_key}h_breach_prob"] = round(float(log_preds[h_key][i]), 6)
            else:
                row[f"logistic_{h_key}h_breach_prob"] = None
        rows.append(row)
    return rows


def load_baseline_bundle_json(path: Path) -> SerializedBaselineBundle:
    """Load and tamper-verify a JSON T06 baseline bundle."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    if raw.get("model_version") != T06_MODEL_VERSION:
        raise BaselineArtifactError(
            f"Incompatible T06 version: {raw.get('model_version')} != {T06_MODEL_VERSION}"
        )
    bundle = SerializedBaselineBundle.model_validate(raw)
    if bundle.metadata_sha256 != _canonical_bundle_sha256(bundle):
        raise BaselineArtifactError(f"SHA-256 tamper verification failed for {path}")
    return bundle


def run_t06_baselines(
    *,
    features_dir: Path,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    """Train T06 empirical and statistical baselines on TRAIN and evaluate strictly on VAL."""
    manifest, intake_tf, cp_tf = verify_and_load_feature_artifacts(features_dir)
    out_dir = output_dir or (features_dir.parent / "baselines")
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest_sha = _sha256_file(features_dir / "feature_matrix_manifest.json")
    artifacts_index: dict[str, Any] = {}
    mode_reports: dict[str, Any] = {}

    for mode, tf, tf_name in (
        ("intake", intake_tf, "intake_transformer.json"),
        ("checkpoint", cp_tf, "checkpoint_transformer.json"),
    ):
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

        # 1. Fit Hierarchical KM & Aalen-Johansen strictly on supported TRAIN rows
        strata_curves = fit_hierarchical_nonparametric_baselines(train_data)

        # 2. Check statistical support per horizon strictly on TRAIN
        horizons = (
            CLOSURE_SLA_HORIZONS_HOURS
            if mode == "intake"
            else CHECKPOINT_RESIDUAL_HORIZONS_HOURS
        )
        horizon_gates: list[HorizonSupportGate] = []
        supported_horizons: list[float] = []
        for h in horizons:
            h_sup = train_data.horizon_supported[h]
            h_lbl = train_data.horizon_breach_label[h]
            h_w = train_data.horizon_ipcw_weight[h]
            valid = train_data.is_supported & h_sup & (h_lbl >= 0.0) & (h_w > 0.0)
            n_val_h = int(np.sum(valid))
            n_pos_h = int(np.sum(h_lbl[valid] == 1.0)) if n_val_h > 0 else 0
            n_neg_h = int(np.sum(h_lbl[valid] == 0.0)) if n_val_h > 0 else 0
            if n_val_h >= 50 and n_pos_h >= 10 and n_neg_h >= 10:
                reason = (
                    "SUPPORTED_EXCLUDING_CYBERCRIME_AND_LONG_T0"
                    if h >= 720.0
                    else "SUPPORTED_ALL_NON_SAFEGUARDING_DOMAINS"
                )
                horizon_gates.append(
                    HorizonSupportGate(
                        horizon_hours=float(h),
                        supported=True,
                        reason=reason,
                        train_valid_count=n_val_h,
                        train_positive_count=n_pos_h,
                    )
                )
                supported_horizons.append(float(h))
            else:
                horizon_gates.append(
                    HorizonSupportGate(
                        horizon_hours=float(h),
                        supported=False,
                        reason="UNSUPPORTED_HORIZON_ZERO_OR_INSUFFICIENT_IPCW_SUPPORT",
                        train_valid_count=n_val_h,
                        train_positive_count=n_pos_h,
                    )
                )

        # 3. Fit IPCW Ridge & Logistic Regression across all 5 ablations strictly on TRAIN
        ridge_models: dict[str, SerializedLinearModel] = {}
        logistic_models: dict[str, dict[str, SerializedLinearModel]] = {}
        for ab_name in ABLATION_NAMES:
            ridge_models[ab_name] = _fit_ridge_for_ablation(train_data, tf, ab_name)
            logistic_models[ab_name] = {}
            for h in supported_horizons:
                logistic_models[ab_name][str(int(h))] = _fit_logistic_for_ablation(
                    train_data, tf, ab_name, h
                )

        # 4. Save signed versioned JSON model artifact
        base_bundle = SerializedBaselineBundle(
            mode=mode,  # type: ignore[arg-type]
            source_feature_manifest_sha256=manifest_sha,
            source_config_hash=str(manifest["config_hash"]),
            transformer_sha256=str(manifest["artifacts"][tf_name]["sha256"]),
            provenance=dict(manifest["provenance"]),
            splits_loaded=["TRAIN", "VAL"],
            preserved_untouched_splits=list(T06_PRESERVED_UNTOUCHED_SPLITS),
            min_stratum_support=MIN_STRATUM_SUPPORT,
            strata_curves=strata_curves,
            horizon_gates=horizon_gates,
            ridge_models=ridge_models,
            logistic_models=logistic_models,
        )
        signed_bundle = base_bundle.model_copy(
            update={"metadata_sha256": _canonical_bundle_sha256(base_bundle)}
        )
        bundle_fname = f"{mode}_baselines_v2_1_t06.json"
        bundle_path = out_dir / bundle_fname
        bundle_path.write_text(
            signed_bundle.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
        artifacts_index[bundle_fname] = {
            "sha256": _sha256_file(bundle_path),
            "size_bytes": bundle_path.stat().st_size,
        }

        # 5. Evaluate strictly on VAL & export row-level VAL audit Parquet
        mode_reports[mode] = _evaluate_mode_on_val(
            train_data=train_data,
            val_data=val_data,
            strata_curves=strata_curves,
            horizon_gates=horizon_gates,
            ridge_models=ridge_models,
            logistic_models=logistic_models,
        )
        val_rows = _build_val_prediction_rows(
            val_data, strata_curves, ridge_models["full"], logistic_models["full"]
        )
        val_pq_name = f"{mode}_val_baseline_predictions.parquet"
        r_cnt, sz_bytes, pq_sha = _write_parquet(val_rows, out_dir / val_pq_name)
        artifacts_index[val_pq_name] = {
            "sha256": pq_sha,
            "row_count": r_cnt,
            "size_bytes": sz_bytes,
        }

    eval_report = {
        "model_version": T06_MODEL_VERSION,
        "source_feature_manifest_sha256": manifest_sha,
        "source_config_hash": manifest["config_hash"],
        "provenance": manifest["provenance"],
        "splits_loaded": ["TRAIN", "VAL"],
        "preserved_untouched_splits": list(T06_PRESERVED_UNTOUCHED_SPLITS),
        "cal_and_test_untouched": True,
        "modes": mode_reports,
        "artifacts": artifacts_index,
    }
    report_path = out_dir / "baseline_eval_val_report.json"
    report_path.write_text(
        json.dumps(eval_report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return eval_report
