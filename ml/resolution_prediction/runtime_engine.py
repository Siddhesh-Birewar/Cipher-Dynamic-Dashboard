from __future__ import annotations

import hashlib
import json
import math
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pyarrow.parquet as pq
from ml.resolution_prediction.applicability import (
    DEFAULT_OPERATIONAL_PREDICTIONS_ENABLED,
    ApplicabilityDecision,
    ApplicabilityInput,
    evaluate_applicability,
    verify_and_load_applicability_policy,
)
from ml.resolution_prediction.baselines import (
    StratumCurveRecord,
    load_baseline_bundle_json,
    lookup_stratum_curve,
    verify_and_load_feature_artifacts,
)
from ml.resolution_prediction.calibration import (
    apply_survival_calibrator,
    verify_and_load_calibrator_bundle,
)
from ml.resolution_prediction.features import (
    SELECTED_INTAKE_INPUT_FIELDS,
    LifecycleFeatureTransformer,
    PredictionModeLiteral,
    SerializedTransformerMetadata,
    _sha256_file,
)
from ml.resolution_prediction.survival import CAUSE_CODE_TO_NAME
from pydantic import BaseModel, ConfigDict, Field
from scipy.special import log_ndtr
from scipy.stats import norm

T12_VERSION = "2.1.0-t12"
T12_ALLOWED_VERIFY_SPLITS: tuple[str, ...] = ("VAL", "CAL")
T12_PRESERVED_UNTOUCHED_SPLITS: tuple[str, ...] = ("TEST",)

SYNTHETIC_PROVENANCE_TAG: dict[str, Any] = {
    "source_id": "CIPHER_SYNTHETIC_V2",
    "source_type": "SYNTHETIC_CALIBRATED_V2",
    "is_synthetic": True,
    "is_demo": False,
    "is_training_eligible_operational": False,
    "fallback_stratum_source": "CIPHER_SYNTHETIC_V2_TRAIN_AALEN_JOHANSEN",
}

DOMAIN_FOLLOWUP_CEILING_HOURS: dict[str, float] = {
    "CYBERCRIME": 720.0,
    "PROPERTY_THEFT": 1440.0,
    "GENERAL_GRIEVANCES": 2160.0,
}


class RuntimeBundleError(ValueError):
    """Raised on checksum tamper, schema mismatch, or unsafe deserialization."""


class OperationalAuthorizationError(PermissionError):
    """Raised if caller attempts to bypass operational UNAVAILABLE authorization."""


class QuantileIntervalResult(BaseModel):
    """Censor-aware interval bounded explicitly inside domain+landmark horizon limits."""

    model_config = ConfigDict(extra="forbid")

    interval_label: str
    nominal_coverage: float
    available: bool
    lower_hours: float | None = None
    median_hours: float | None = None
    upper_hours: float | None = None
    calibrator_method: str | None = None
    unavailable_reason: str | None = None
    formal_finite_sample_guarantee: Literal[False] = False


class FallbackProvenanceSpec(BaseModel):
    """Explicit synthetic origin metadata preventing confusion with operational history."""

    model_config = ConfigDict(extra="forbid")

    is_synthetic: Literal[True] = True
    is_demo: Literal[False] = False
    is_training_eligible_operational: Literal[False] = False
    source_type: Literal["SYNTHETIC_CALIBRATED_V2"] = "SYNTHETIC_CALIBRATED_V2"
    fallback_origin: str
    stratum_key: str | None = None
    stratum_level: str | None = None
    stratum_n_train: int | None = None


class ResearchInferencePayload(BaseModel):
    """Non-operational estimand-separated outputs exposed only in research_diagnostics."""

    model_config = ConfigDict(extra="forbid")

    authorized_for_operational_use: Literal[False] = False
    estimand_notice: str = (
        "NON-OPERATIONAL RESEARCH OUTPUT ONLY. Cause-specific survival S(t|X) is NOT "
        "observable closure probability F_1(t|X), and neither is statutory SLA risk."
    )
    provenance: FallbackProvenanceSpec
    max_supported_horizon_hours: float | None = None
    cause_specific_survival_probs: dict[str, float | None] = Field(default_factory=dict)
    competing_risk_overall_survival: dict[str, float | None] = Field(default_factory=dict)
    competing_risk_cif_by_cause: dict[str, dict[str, float | None]] = Field(
        default_factory=dict
    )
    empirical_aj_cif_substantive: dict[str, float | None] = Field(default_factory=dict)
    uncertainty_intervals: dict[str, QuantileIntervalResult] = Field(default_factory=dict)


class OperationalContractOutput(BaseModel):
    """Strict ResolutionPredictionContract alignment keeping operational status UNAVAILABLE."""

    model_config = ConfigDict(extra="forbid")

    grievance_id: str
    availability_status: Literal["UNAVAILABLE"] = "UNAVAILABLE"
    prediction_source: Literal["NONE"] = "NONE"
    supported_domain: bool
    estimated_remaining_duration_hours: None = None
    prediction_range_hours: None = None
    model_version: str
    prediction_timestamp: str
    uncertainty_info: str
    sla_breach_probability: None = None
    unavailable_reason: str
    is_demo: Literal[False] = False
    is_synthetic_bundle: Literal[True] = True


class HybridPredictionResult(BaseModel):
    """Complete deterministic output returned by HybridResolutionEngine."""

    model_config = ConfigDict(extra="forbid")

    runtime_version: str = T12_VERSION
    mode: PredictionModeLiteral
    applicability: ApplicabilityDecision
    operational_contract: OperationalContractOutput
    research_diagnostics: ResearchInferencePayload | None = None


def _assert_not_test_path(path: Path) -> None:
    low = path.name.lower()
    if "_test_" in low or (low.startswith("test_") and path.suffix == ".parquet"):
        raise RuntimeBundleError(f"Blocked forbidden TEST split access: {path}")


def _json_dumps_strict(obj: Any) -> str:
    return json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n"


def _strip_competing_for_runtime(cr: dict[str, Any]) -> dict[str, Any]:
    return {
        "family": cr["family"],
        "union_event_times": cr["union_event_times"],
        "dh0_by_cause": cr["dh0_by_cause"],
        "cause_models": {
            cname: {"coefficients": cmod["coefficients"]}
            for cname, cmod in cr["cause_models"].items()
        },
    }


def _strip_aft_for_runtime(mod: dict[str, Any]) -> dict[str, Any]:
    return {
        "family": mod["family"],
        "intercept": mod["intercept"],
        "sigma": mod["sigma"],
        "coefficients": mod["coefficients"],
    }


def package_t12_runtime_bundle(
    *,
    features_dir: Path,
    baselines_dir: Path,
    t08_dir: Path,
    calibration_dir: Path,
    applicability_dir: Path,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    """Assemble minimal, 100% pure-JSON tamper-locked T12 runtime bundle."""
    feat_man, in_tf, cp_tf = verify_and_load_feature_artifacts(features_dir)
    t06_in = load_baseline_bundle_json(baselines_dir / "intake_baselines_v2_1_t06.json")
    t06_cp = load_baseline_bundle_json(baselines_dir / "checkpoint_baselines_v2_1_t06.json")

    t08_in_path = t08_dir / "intake_survival_v2_1_t08.json"
    t08_cp_path = t08_dir / "checkpoint_survival_v2_1_t08.json"
    t08_in = json.loads(t08_in_path.read_text(encoding="utf-8"))
    t08_cp = json.loads(t08_cp_path.read_text(encoding="utf-8"))

    cal_bundle = verify_and_load_calibrator_bundle(
        calibration_dir,
        features_dir=features_dir,
        baselines_dir=baselines_dir,
        t08_dir=t08_dir,
    )
    app_policy = verify_and_load_applicability_policy(
        applicability_dir,
        features_dir=features_dir,
        calibration_dir=calibration_dir,
    )

    out_dir = output_dir or (features_dir.parent / "t12_runtime_bundle")
    out_dir.mkdir(parents=True, exist_ok=True)

    in_full = t08_in["models"]["full"]
    cp_full = t08_cp["models"]["full"]

    runtime_bundle: dict[str, Any] = {
        "runtime_version": T12_VERSION,
        "source_config_hash": feat_man["config_hash"],
        "preserved_untouched_splits": list(T12_PRESERVED_UNTOUCHED_SPLITS),
        "test_remained_sealed": True,
        "provenance": dict(SYNTHETIC_PROVENANCE_TAG),
        "runtime_security_policy": {
            "operational_predictions_enabled": DEFAULT_OPERATIONAL_PREDICTIONS_ENABLED,
            "operational_status": "UNAVAILABLE",
            "allow_pickle_or_joblib": False,
            "allow_research_only_quantile_hgb": False,
            "requires_t14_and_shadow_authorization": True,
        },
        "upstream_hashes": {
            "feature_manifest_sha256": _sha256_file(
                features_dir / "feature_matrix_manifest.json"
            ),
            "intake_transformer_sha256": in_tf.metadata.metadata_sha256,
            "checkpoint_transformer_sha256": cp_tf.metadata.metadata_sha256,
            "t06_intake_sha256": _sha256_file(
                baselines_dir / "intake_baselines_v2_1_t06.json"
            ),
            "t06_checkpoint_sha256": _sha256_file(
                baselines_dir / "checkpoint_baselines_v2_1_t06.json"
            ),
            "t08_intake_sha256": _sha256_file(t08_in_path),
            "t08_checkpoint_sha256": _sha256_file(t08_cp_path),
            "t10_calibrator_sha256": cal_bundle["calibrator_sha256"],
            "t11_policy_sha256": app_policy["policy_sha256"],
        },
        "transformers": {
            "intake": in_tf.metadata.model_dump(),
            "checkpoint": cp_tf.metadata.model_dump(),
        },
        "empirical_strata": {
            "min_stratum_support": t06_in.min_stratum_support,
            "intake": {k: v.model_dump() for k, v in t06_in.strata_curves.items()},
            "checkpoint": {k: v.model_dump() for k, v in t06_cp.strata_curves.items()},
        },
        "models": {
            "intake": {
                "feature_indices": in_full["feature_indices"],
                "lognormal": _strip_aft_for_runtime(in_full["lognormal"]),
                "loglogistic": _strip_aft_for_runtime(in_full["loglogistic"]),
                "competing_cox": _strip_competing_for_runtime(in_full["competing_cox"]),
            },
            "checkpoint": {
                "feature_indices": cp_full["feature_indices"],
                "loglogistic": _strip_aft_for_runtime(cp_full["loglogistic"]),
                "competing_cox": _strip_competing_for_runtime(cp_full["competing_cox"]),
            },
        },
        "calibrators": {
            "calibrator_version": cal_bundle["calibrator_version"],
            "calibrator_sha256": cal_bundle["calibrator_sha256"],
            "survival_calibrators": cal_bundle["survival_calibrators"],
            "competing_risk_calibrators": cal_bundle["competing_risk_calibrators"],
            "interval_calibrators": cal_bundle["interval_calibrators"],
        },
        "applicability_policy": {
            "policy_version": app_policy["policy_version"],
            "policy_sha256": app_policy["policy_sha256"],
            "empirical_validation_requirements": app_policy[
                "empirical_validation_requirements"
            ],
        },
    }
    raw_rb = json.dumps(runtime_bundle, sort_keys=True, separators=(",", ":"), allow_nan=False)
    runtime_bundle["bundle_sha256"] = hashlib.sha256(raw_rb.encode("utf-8")).hexdigest()

    bundle_path = out_dir / "runtime_bundle_v2_1_t12.json"
    bundle_path.write_text(_json_dumps_strict(runtime_bundle), encoding="utf-8")

    raw_upstream_bytes = (
        (features_dir / "intake_transformer.json").stat().st_size
        + (features_dir / "checkpoint_transformer.json").stat().st_size
        + (baselines_dir / "intake_baselines_v2_1_t06.json").stat().st_size
        + (baselines_dir / "checkpoint_baselines_v2_1_t06.json").stat().st_size
        + t08_in_path.stat().st_size
        + t08_cp_path.stat().st_size
        + (calibration_dir / "calibrator_v2_1_t10.json").stat().st_size
        + (applicability_dir / "applicability_policy_v2_1_t11.json").stat().st_size
    )

    bundle_bytes = bundle_path.stat().st_size
    manifest_doc: dict[str, Any] = {
        "runtime_version": T12_VERSION,
        "bundle_sha256": runtime_bundle["bundle_sha256"],
        "bundle_file_sha256": _sha256_file(bundle_path),
        "bundle_size_bytes": bundle_bytes,
        "upstream_raw_total_bytes": raw_upstream_bytes,
        "size_reduction_ratio": round(raw_upstream_bytes / max(bundle_bytes, 1), 2),
        "upstream_hashes": runtime_bundle["upstream_hashes"],
        "preserved_untouched_splits": list(T12_PRESERVED_UNTOUCHED_SPLITS),
        "test_remained_sealed": True,
        "operational_status": "UNAVAILABLE",
        "serialization_policy": "100% portable JSON; zero pickle/joblib/catboost binaries.",
    }
    raw_man = json.dumps(manifest_doc, sort_keys=True, separators=(",", ":"), allow_nan=False)
    manifest_doc["manifest_sha256"] = hashlib.sha256(raw_man.encode("utf-8")).hexdigest()
    (out_dir / "t12_runtime_manifest.json").write_text(
        _json_dumps_strict(manifest_doc), encoding="utf-8"
    )
    return manifest_doc


def _precompile_aft(mod: dict[str, Any]) -> dict[str, Any]:
    coef = np.asarray(mod["coefficients"], dtype=np.float64).copy()
    coef.setflags(write=False)
    return {
        "family": str(mod["family"]),
        "intercept": float(mod["intercept"]),
        "sigma": float(mod["sigma"]),
        "coef": coef,
    }


def _precompile_competing_cox(cr: dict[str, Any]) -> dict[str, Any]:
    causes = [CAUSE_CODE_TO_NAME[c] for c in (1, 2, 3, 4)]
    union_t = np.asarray(cr["union_event_times"], dtype=np.float64).copy()
    betas = np.column_stack(
        [np.asarray(cr["cause_models"][c]["coefficients"], dtype=np.float64) for c in causes]
    ).copy()
    dh0 = np.column_stack(
        [np.asarray(cr["dh0_by_cause"][c], dtype=np.float64) for c in causes]
    ).copy()
    h_grid = np.array([24.0, 72.0, 168.0, 720.0], dtype=np.float64)
    eval_idx = (
        np.searchsorted(union_t, h_grid, side="right") - 1
        if len(union_t) > 0
        else np.array([-1, -1, -1, -1], dtype=np.int64)
    )
    for arr in (union_t, betas, dh0, h_grid, eval_idx):
        arr.setflags(write=False)
    return {
        "causes": tuple(causes),
        "union_t": union_t,
        "betas": betas,
        "dh0": dh0,
        "h_grid": h_grid,
        "eval_idx": eval_idx,
    }


def _fast_aft_survival(comp: dict[str, Any], x: np.ndarray, times: np.ndarray) -> np.ndarray:
    eta = comp["intercept"] + x @ comp["coef"]
    sigma = comp["sigma"]
    log_t = np.log(np.maximum(times, 1e-4))
    z = (
        (log_t - eta[:, None]) / sigma
        if log_t.ndim == 2
        else (log_t[None, :] - eta[:, None]) / sigma
    )
    fam = comp["family"]
    if fam == "lognormal":
        return np.exp(log_ndtr(-z))
    if fam == "weibull":
        return np.exp(-np.exp(np.clip(z, -40.0, 20.0)))
    return 1.0 / (1.0 + np.exp(np.clip(z, -40.0, 40.0)))


def _fast_aft_quantiles(
    comp: dict[str, Any], x: np.ndarray, qs: tuple[float, ...]
) -> dict[float, np.ndarray]:
    eta = comp["intercept"] + x @ comp["coef"]
    sigma = comp["sigma"]
    fam = comp["family"]
    out: dict[float, np.ndarray] = {}
    for q in qs:
        if fam == "lognormal":
            zq = float(norm.ppf(q))
        elif fam == "weibull":
            zq = math.log(-math.log(1.0 - q))
        else:
            zq = math.log(q / (1.0 - q))
        out[q] = np.exp(np.clip(eta + sigma * zq, -20.0, 12.0))
    return out


def _fast_competing_predict(comp: dict[str, Any], x: np.ndarray) -> dict[str, Any]:
    union_t = comp["union_t"]
    n = x.shape[0]
    m = len(comp["h_grid"])
    causes = comp["causes"]
    s_out = np.ones((n, m), dtype=np.float64)
    f_out = {c: np.zeros((n, m), dtype=np.float64) for c in causes}
    if len(union_t) == 0:
        return {"s_overall": s_out, "cif_by_cause": f_out}

    valid = comp["eval_idx"] >= 0
    idx_pos = comp["eval_idx"][valid]
    dh0 = comp["dh0"]
    betas = comp["betas"]

    for start in range(0, n, 128):
        end = min(n, start + 128)
        xb = x[start:end]
        risk_b = np.exp(np.clip(xb @ betas, -20.0, 20.0))
        dh_b = risk_b[:, None, :] * dh0[None, :, :]
        dh_tot = np.sum(dh_b, axis=2)
        s_grid = np.exp(-np.cumsum(dh_tot, axis=1))
        s_prev = np.ones_like(s_grid)
        s_prev[:, 1:] = s_grid[:, :-1]
        step_exit = s_prev - s_grid
        safe_tot = np.where(dh_tot > 0.0, dh_tot, 1.0)
        frac = np.where(dh_tot[:, :, None] > 0.0, dh_b / safe_tot[:, :, None], 0.0)
        f_grid = np.cumsum(step_exit[:, :, None] * frac, axis=1)
        if np.any(valid):
            s_out[start:end, valid] = s_grid[:, idx_pos]
            for j, cname in enumerate(causes):
                f_out[cname][start:end, valid] = f_grid[:, idx_pos, j]
    return {"s_overall": s_out, "cif_by_cause": f_out}


def _apply_cqr_interval_single(
    q_lo: float,
    q_50: float,
    q_hi: float,
    cal_par: dict[str, Any],
    *,
    max_horizon_hours: float,
    label: str,
    nominal: float,
    suppressed_reasons: list[str],
) -> QuantileIntervalResult:
    if suppressed_reasons:
        return QuantileIntervalResult(
            interval_label=label,
            nominal_coverage=nominal,
            available=False,
            calibrator_method=None,
            unavailable_reason=",".join(suppressed_reasons),
        )
    method = str(cal_par.get("method", "identity_quantile"))
    lo, med, hi = q_lo, q_50, q_hi
    if method == "ipcw_cqr_log_scale":
        margin = float(cal_par["log_scale_margin"])
        l_lo = math.log1p(max(0.0, lo))
        l_hi = math.log1p(max(0.0, hi))
        w = max(l_hi - l_lo, 0.05)
        lo = max(0.0, math.expm1(l_lo - margin * w))
        hi = max(0.0, math.expm1(l_hi + margin * w))
        if hi < lo:
            lo, hi = min(lo, med), max(hi, med)

    if hi > max_horizon_hours or lo > max_horizon_hours or med > max_horizon_hours:
        return QuantileIntervalResult(
            interval_label=label,
            nominal_coverage=nominal,
            available=False,
            calibrator_method=method,
            unavailable_reason=f"QUANTILE_EXCEEDS_SUPPORTED_HORIZON_{int(max_horizon_hours)}H",
        )
    lo_r = round(float(lo), 4)
    med_r = round(float(max(lo, min(med, hi))), 4)
    hi_r = round(float(max(med, hi)), 4)
    return QuantileIntervalResult(
        interval_label=label,
        nominal_coverage=nominal,
        available=True,
        lower_hours=lo_r,
        median_hours=med_r,
        upper_hours=hi_r,
        calibrator_method=method,
    )


class HybridResolutionEngine:
    """Thread-safe, pure-JSON T12 hybrid inference orchestrator with hard operational gate."""

    def __init__(self, bundle: dict[str, Any]) -> None:
        if bundle.get("runtime_version") != T12_VERSION:
            raise RuntimeBundleError(
                f"Incompatible runtime version: {bundle.get('runtime_version')}"
            )
        sec = bundle.get("runtime_security_policy", {})
        if sec.get("allow_pickle_or_joblib") is not False:
            raise RuntimeBundleError("Unsafe bundle: pickle/joblib forbidden in T12")
        if sec.get("operational_predictions_enabled") is not False:
            raise OperationalAuthorizationError(
                "Bypass rejected: operational predictions cannot be enabled in T12 bundle"
            )
        check_copy = dict(bundle)
        exp_sha = check_copy.pop("bundle_sha256", "")
        calc_sha = hashlib.sha256(
            json.dumps(
                check_copy, sort_keys=True, separators=(",", ":"), allow_nan=False
            ).encode("utf-8")
        ).hexdigest()
        if not exp_sha or calc_sha != exp_sha:
            raise RuntimeBundleError("Runtime bundle internal SHA-256 tamper check failed")

        self.bundle = bundle
        self.runtime_version = str(bundle["runtime_version"])
        self.transformers: dict[str, LifecycleFeatureTransformer] = {
            m: LifecycleFeatureTransformer(
                SerializedTransformerMetadata(**bundle["transformers"][m])
            )
            for m in ("intake", "checkpoint")
        }
        up = bundle["upstream_hashes"]
        if (
            self.transformers["intake"].metadata.metadata_sha256
            != up["intake_transformer_sha256"]
            or self.transformers["checkpoint"].metadata.metadata_sha256
            != up["checkpoint_transformer_sha256"]
        ):
            raise RuntimeBundleError("Transformer SHA-256 mismatch inside T12 bundle")

        self.strata: dict[str, dict[str, StratumCurveRecord]] = {
            m: {k: StratumCurveRecord(**v) for k, v in bundle["empirical_strata"][m].items()}
            for m in ("intake", "checkpoint")
        }

        in_m = bundle["models"]["intake"]
        cp_m = bundle["models"]["checkpoint"]
        self._feat_idx: dict[str, list[int]] = {
            "intake": list(in_m["feature_indices"]),
            "checkpoint": list(cp_m["feature_indices"]),
        }
        self._aft: dict[str, dict[str, Any]] = {
            "intake_lognormal": _precompile_aft(in_m["lognormal"]),
            "intake_loglogistic": _precompile_aft(in_m["loglogistic"]),
            "checkpoint_loglogistic": _precompile_aft(cp_m["loglogistic"]),
        }
        self._cr: dict[str, dict[str, Any]] = {
            "intake": _precompile_competing_cox(in_m["competing_cox"]),
            "checkpoint": _precompile_competing_cox(cp_m["competing_cox"]),
        }
        self._calibrators = bundle["calibrators"]
        self._h_eval = np.array([24.0, 72.0, 168.0, 720.0], dtype=np.float64)
        self._h_eval.setflags(write=False)

    @classmethod
    def from_bundle_dir(cls, bundle_dir: Path) -> HybridResolutionEngine:
        """Verify t12_runtime_manifest.json checksums and construct frozen engine."""
        man_path = bundle_dir / "t12_runtime_manifest.json"
        b_path = bundle_dir / "runtime_bundle_v2_1_t12.json"
        if not man_path.exists() or not b_path.exists():
            raise RuntimeBundleError(f"Missing T12 runtime manifest or bundle in {bundle_dir}")
        man = json.loads(man_path.read_text(encoding="utf-8"))
        if _sha256_file(b_path) != man.get("bundle_file_sha256"):
            raise RuntimeBundleError("T12 runtime bundle file SHA-256 mismatch")
        bundle = json.loads(b_path.read_text(encoding="utf-8"))
        if bundle.get("bundle_sha256") != man.get("bundle_sha256"):
            raise RuntimeBundleError("T12 manifest vs bundle internal hash mismatch")
        return cls(bundle)

    def _build_operational_contract(
        self,
        *,
        grievance_id: str,
        dec: ApplicabilityDecision,
        model_ver: str,
    ) -> OperationalContractOutput:
        return OperationalContractOutput(
            grievance_id=grievance_id,
            supported_domain=dec.supported_domain,
            model_version=model_ver,
            prediction_timestamp=datetime.now(UTC).isoformat(),
            uncertainty_info=(
                "Operational predictions disabled until genuine prospective validation and "
                "T14 sealed TEST sign-off. Synthetic calibrated v2 bundle cannot be served "
                "as operational inference; statutory SLA breach prediction is UNIMPLEMENTED."
            ),
            unavailable_reason=(
                "OPERATIONAL_PREDICTIONS_DISABLED_PENDING_EMPIRICAL_VALIDATION|"
                f"GATE_{dec.gate_decision_status}:{dec.primary_reason_code}"
            ),
        )

    def _domain_landmark_max_horizon(
        self, domain_id: str, elapsed_h: float, is_fallback: bool
    ) -> tuple[float, dict[int, bool]]:
        dom_ceil = DOMAIN_FOLLOWUP_CEILING_HOURS.get(domain_id, 720.0)
        rem_ceil = max(0.0, dom_ceil - elapsed_h)
        h_map: dict[int, bool] = {}
        for h in (24, 72, 168, 720):
            blocked_720 = h == 720 and (domain_id == "CYBERCRIME" or is_fallback)
            h_map[h] = not (blocked_720 or elapsed_h + float(h) > dom_ceil)
        dom_prob_cap = 168.0 if (domain_id == "CYBERCRIME" or is_fallback) else 720.0
        q_cap = min(dom_prob_cap if domain_id == "CYBERCRIME" else 720.0, rem_ceil)
        return q_cap, h_map

    def predict_batch(
        self,
        payloads: list[ApplicabilityInput | dict[str, Any]],
        *,
        include_research_diagnostics: bool = True,
        allow_operational_override: bool = False,
    ) -> list[HybridPredictionResult]:
        """Run deterministic applicability-gated batch inference (bit-exact vs single)."""
        if allow_operational_override:
            raise OperationalAuthorizationError(
                "Operational predictions cannot be authorized without verified T14 sign-off"
            )
        if not payloads:
            return []

        inputs: list[ApplicabilityInput] = [
            p if isinstance(p, ApplicabilityInput) else ApplicabilityInput(**dict(p))
            for p in payloads
        ]
        modes = {p.mode for p in inputs}
        if len(modes) != 1:
            raise RuntimeBundleError("predict_batch requires uniform mode across batch items")
        mode: PredictionModeLiteral = next(iter(modes))
        tf = self.transformers[mode]
        in_tf = self.transformers["intake"]
        model_ver = f"{self.runtime_version}|cal={self._calibrators['calibrator_version']}"

        decs = [
            evaluate_applicability(
                p,
                transformer=tf,
                calibrator_bundle=self._calibrators,
                operational_predictions_enabled=False,
            )
            for p in inputs
        ]
        results: list[HybridPredictionResult | None] = [None] * len(inputs)

        if not include_research_diagnostics:
            for idx, (inp, dec) in enumerate(zip(inputs, decs, strict=True)):
                results[idx] = HybridPredictionResult(
                    mode=mode,
                    applicability=dec,
                    operational_contract=self._build_operational_contract(
                        grievance_id=inp.grievance_id or f"ROW-{idx}",
                        dec=dec,
                        model_ver=model_ver,
                    ),
                    research_diagnostics=None,
                )
            return [r for r in results if r is not None]

        # Partition indices by path: abstained, empirical fallback, or covariate survival
        surv_idxs: list[int] = []
        static_cond_idxs: list[int] = []
        ab_feat_records: dict[int, dict[str, Any]] = {}
        in_view_records: dict[int, dict[str, Any]] = {}

        for idx, (inp, dec) in enumerate(zip(inputs, decs, strict=True)):
            if dec.gate_decision_status == "UNAVAILABLE":
                results[idx] = HybridPredictionResult(
                    mode=mode,
                    applicability=dec,
                    operational_contract=self._build_operational_contract(
                        grievance_id=inp.grievance_id or f"ROW-{idx}",
                        dec=dec,
                        model_ver=model_ver,
                    ),
                    research_diagnostics=None,
                )
                continue

            if dec.ownership.use_empirical_fallback_only:
                elap = float(inp.elapsed_at_observation_hours or 0.0)
                dom_str = str(inp.domain_id or "").strip().upper()
                cat_str = str(inp.category_id or "").strip().upper()
                st_rec = lookup_stratum_curve(
                    self.strata[mode],
                    mode=mode,
                    domain_id=dom_str,
                    category_id=cat_str,
                    landmark_hours=elap if mode == "checkpoint" else None,
                )
                q_cap, h_ok = self._domain_landmark_max_horizon(dom_str, elap, True)
                cs_surv: dict[str, float | None] = {"2160": None}
                aj_cif: dict[str, float | None] = {"2160": None}
                for h_int in (24, 72, 168, 720):
                    hk = str(h_int)
                    ok = h_ok[h_int] and dec.horizons[hk].status != "UNSUPPORTED"
                    cs_surv[hk] = st_rec.km_horizon_breach_prob.get(hk) if ok else None
                    aj_cif[hk] = st_rec.aj_horizon_cif_substantive.get(hk) if ok else None

                prov = FallbackProvenanceSpec(
                    fallback_origin="SYNTHETIC_V2_TRAIN_AALEN_JOHANSEN_NOT_OPERATIONAL",
                    stratum_key=st_rec.stratum_key,
                    stratum_level=st_rec.level,
                    stratum_n_train=st_rec.n_train,
                )
                res_p = ResearchInferencePayload(
                    provenance=prov,
                    max_supported_horizon_hours=round(q_cap, 2),
                    cause_specific_survival_probs=cs_surv,
                    empirical_aj_cif_substantive=aj_cif,
                    uncertainty_intervals={
                        lbl: QuantileIntervalResult(
                            interval_label=lbl,
                            nominal_coverage=nom,
                            available=False,
                            unavailable_reason="COVARIATE_INTERVALS_SUPPRESSED_MISSING_PRIOR",
                        )
                        for lbl, nom in (("p25-p75", 0.50), ("p10-p90", 0.80))
                    },
                )
                results[idx] = HybridPredictionResult(
                    mode=mode,
                    applicability=dec,
                    operational_contract=self._build_operational_contract(
                        grievance_id=inp.grievance_id or f"ROW-{idx}",
                        dec=dec,
                        model_ver=model_ver,
                    ),
                    research_diagnostics=res_p,
                )
                continue

            # Validated covariate model path
            surv_idxs.append(idx)
            ab_feat_records[idx] = {
                k: getattr(inp, k) for k in tf.metadata.selected_raw_fields
            }
            if dec.ownership.survival_curve_owner == "t08_static_conditional_loglogistic":
                static_cond_idxs.append(idx)
                in_view_records[idx] = {
                    k: getattr(inp, k) for k in SELECTED_INTAKE_INPUT_FIELDS
                }

        if surv_idxs:
            f_idx = self._feat_idx[mode]
            x_full, _ = tf.transform_batch(
                [ab_feat_records[i] for i in surv_idxs], strict_input_only=True
            )
            x_ab = x_full[:, f_idx]

            # Competing-risk Cox integrated CIF (exact across 24, 72, 168, 720)
            cr_out = _fast_competing_predict(self._cr[mode], x_ab)

            # Main survival + intervals
            if mode == "intake":
                s_raw = _fast_aft_survival(self._aft["intake_lognormal"], x_ab, self._h_eval)
                s_cal = apply_survival_calibrator(
                    s_raw, self._calibrators["survival_calibrators"]["intake__lognormal"]
                )
                qs = _fast_aft_quantiles(
                    self._aft["intake_lognormal"], x_ab, (0.10, 0.25, 0.50, 0.75, 0.90)
                )
                par_iqr = self._calibrators["interval_calibrators"][
                    "intake__lognormal__p25_p75"
                ]
                par_80 = self._calibrators["interval_calibrators"][
                    "intake__lognormal__p10_p90"
                ]
            else:
                s_raw = _fast_aft_survival(
                    self._aft["checkpoint_loglogistic"], x_ab, self._h_eval
                )
                s_cal = apply_survival_calibrator(
                    s_raw, self._calibrators["survival_calibrators"]["checkpoint__loglogistic"]
                )
                qs = _fast_aft_quantiles(
                    self._aft["checkpoint_loglogistic"], x_ab, (0.10, 0.25, 0.50, 0.75, 0.90)
                )
                par_iqr = self._calibrators["interval_calibrators"][
                    "checkpoint__loglogistic__p25_p75"
                ]
                par_80 = self._calibrators["interval_calibrators"][
                    "checkpoint__loglogistic__p10_p90"
                ]

            # Static conditional survival derivation for landmarks <= 252h
            static_cond_map: dict[int, np.ndarray] = {}
            if static_cond_idxs:
                x_in_f, _ = in_tf.transform_batch(
                    [in_view_records[i] for i in static_cond_idxs], strict_input_only=True
                )
                x_in_ab = x_in_f[:, self._feat_idx["intake"]]
                t0_arr = np.asarray(
                    [
                        float(inputs[i].elapsed_at_observation_hours or 0.0)
                        for i in static_cond_idxs
                    ],
                    dtype=np.float64,
                )
                times_mat = np.column_stack([t0_arr, t0_arr[:, None] + self._h_eval[None, :]])
                s_in_raw = _fast_aft_survival(
                    self._aft["intake_loglogistic"], x_in_ab, times_mat
                )
                s_in_cal = apply_survival_calibrator(
                    s_in_raw,
                    self._calibrators["survival_calibrators"][
                        "checkpoint__static_conditional_loglogistic"
                    ],
                )
                s_t0 = np.maximum(s_in_cal[:, :1], 1e-6)
                s_cond = np.minimum.accumulate(
                    np.clip(s_in_cal[:, 1:] / s_t0, 0.0, 1.0), axis=1
                )
                for local_j, row_idx in enumerate(static_cond_idxs):
                    static_cond_map[row_idx] = s_cond[local_j]

            for local_i, row_idx in enumerate(surv_idxs):
                inp = inputs[row_idx]
                dec = decs[row_idx]
                elap = float(inp.elapsed_at_observation_hours or 0.0)
                dom_str = str(inp.domain_id or "").strip().upper()
                q_cap, h_ok = self._domain_landmark_max_horizon(dom_str, elap, False)

                s_row = (
                    static_cond_map[row_idx] if row_idx in static_cond_map else s_cal[local_i]
                )
                cs_surv: dict[str, float | None] = {"2160": None}
                cr_all: dict[str, float | None] = {"2160": None}
                cr_cifs: dict[str, dict[str, float | None]] = {
                    c: {"2160": None} for c in self._cr[mode]["causes"]
                }
                for j_h, h_int in enumerate((24, 72, 168, 720)):
                    hk = str(h_int)
                    ok = h_ok[h_int] and dec.horizons[hk].status != "UNSUPPORTED"
                    cs_surv[hk] = round(float(s_row[j_h]), 8) if ok else None
                    cr_all[hk] = (
                        round(float(cr_out["s_overall"][local_i, j_h]), 10) if ok else None
                    )
                    for cname in self._cr[mode]["causes"]:
                        cr_cifs[cname][hk] = (
                            round(float(cr_out["cif_by_cause"][cname][local_i, j_h]), 10)
                            if ok
                            else None
                        )

                supp_r = (
                    list(dec.ownership.interval_suppression_reasons)
                    if dec.ownership.interval_owner is None
                    else []
                )
                intervals = {
                    "p25-p75": _apply_cqr_interval_single(
                        float(qs[0.25][local_i]),
                        float(qs[0.50][local_i]),
                        float(qs[0.75][local_i]),
                        par_iqr,
                        max_horizon_hours=q_cap,
                        label="p25-p75",
                        nominal=0.50,
                        suppressed_reasons=supp_r,
                    ),
                    "p10-p90": _apply_cqr_interval_single(
                        float(qs[0.10][local_i]),
                        float(qs[0.50][local_i]),
                        float(qs[0.90][local_i]),
                        par_80,
                        max_horizon_hours=q_cap,
                        label="p10-p90",
                        nominal=0.80,
                        suppressed_reasons=supp_r,
                    ),
                }
                prov = FallbackProvenanceSpec(
                    fallback_origin="NONE_PRIMARY_SYNTHETIC_SURVIVAL_MODEL"
                )
                res_p = ResearchInferencePayload(
                    provenance=prov,
                    max_supported_horizon_hours=round(q_cap, 2),
                    cause_specific_survival_probs=cs_surv,
                    competing_risk_overall_survival=cr_all,
                    competing_risk_cif_by_cause=cr_cifs,
                    uncertainty_intervals=intervals,
                )
                results[row_idx] = HybridPredictionResult(
                    mode=mode,
                    applicability=dec,
                    operational_contract=self._build_operational_contract(
                        grievance_id=inp.grievance_id or f"ROW-{row_idx}",
                        dec=dec,
                        model_ver=model_ver,
                    ),
                    research_diagnostics=res_p,
                )

        return [r for r in results if r is not None]

    def predict_single(
        self,
        payload: ApplicabilityInput | dict[str, Any],
        *,
        include_research_diagnostics: bool = True,
        allow_operational_override: bool = False,
    ) -> HybridPredictionResult:
        """Execute deterministic single-record runtime inference with gate enforcement."""
        return self.predict_batch(
            [payload],
            include_research_diagnostics=include_research_diagnostics,
            allow_operational_override=allow_operational_override,
        )[0]


def _extract_payloads_from_split(
    features_dir: Path,
    *,
    split_name: Literal["VAL", "CAL"],
    mode: PredictionModeLiteral,
    transformer: LifecycleFeatureTransformer,
    limit: int | None = None,
) -> list[ApplicabilityInput]:
    sp_low = split_name.lower()
    feat_path = features_dir / f"{mode}_{sp_low}_features.parquet"
    targ_path = features_dir / f"{mode}_{sp_low}_targets.parquet"
    _assert_not_test_path(feat_path)
    _assert_not_test_path(targ_path)

    feat_t = pq.read_table(feat_path)
    targ_t = pq.read_table(targ_path)
    splits = {str(s) for s in targ_t["split"].to_pylist()}
    if splits != {split_name}:
        raise RuntimeBundleError(f"Expected {split_name} split rows, got {splits}")

    x = np.column_stack(
        [
            np.asarray(feat_t[col].to_pylist(), dtype=np.float64)
            for col in transformer.feature_names
        ]
    )

    def _dec(pfx: str, fb: str) -> list[str]:
        cols = [c for c in transformer.feature_names if c.startswith(pfx)]
        idxs = [transformer.feature_names.index(c) for c in cols]
        lbls = [c[len(pfx) :] for c in cols]
        sub = x[:, idxs]
        am = np.argmax(sub, axis=1)
        rs = np.sum(sub, axis=1)
        return [lbls[int(j)] if rs[r] > 0.5 else fb for r, j in enumerate(am)]

    domains = [str(v) for v in targ_t["domain_id"].to_pylist()]
    cats = _dec("category_id__", "__UNKNOWN__")
    wss = _dec("workspace_id__", "__UNKNOWN__")
    subs = _dec("sub_cohort_tag__", "__MISSING__")
    sevs = _dec("severity_tier__", "__UNKNOWN__")
    tiers = _dec("jurisdiction_tier__", "__UNKNOWN__")
    states = _dec("resolved_state__", "__MISSING__")
    pbases = _dec("prior_resolution_basis__", "MISSING")
    channels = _dec("intake_channel__", "PORTAL")
    has_ev = transformer.feature_names.index("has_initial_evidence")
    pol_m = transformer.feature_names.index("police_pendency_prior_is_missing")
    rec_m = transformer.feature_names.index("recovery_rate_prior_is_missing")
    pol_z = transformer.feature_names.index("police_pendency_prior_z")
    rec_z = transformer.feature_names.index("recovery_rate_prior_z")
    pol_st = transformer.metadata.numeric_stats["police_pendency_prior_pct"]
    rec_st = transformer.metadata.numeric_stats["recovery_rate_prior_pct"]
    lms = (
        np.asarray(targ_t["scheduled_landmark_hours"].to_pylist(), dtype=np.float64)
        if mode == "checkpoint"
        else None
    )

    n_rows = len(x) if limit is None else min(limit, len(x))
    out: list[ApplicabilityInput] = []
    for i in range(n_rows):
        pol_v = (
            None
            if x[i, pol_m] > 0.5
            else round(
                float(np.clip(x[i, pol_z] * pol_st["std"] + pol_st["mean"], 0.0, 100.0)), 4
            )
        )
        rec_v = (
            None
            if x[i, rec_m] > 0.5
            else round(
                float(np.clip(x[i, rec_z] * rec_st["std"] + rec_st["mean"], 0.0, 100.0)), 4
            )
        )
        out.append(
            ApplicabilityInput(
                grievance_id=f"{split_name}-{mode}-{i}",
                mode=mode,
                domain_id=domains[i],
                workspace_id=wss[i],
                category_id=cats[i],
                sub_cohort_tag=None if subs[i] == "__MISSING__" else subs[i],
                severity_tier=sevs[i],
                jurisdiction_tier=tiers[i],
                resolved_state=None
                if states[i] in {"__MISSING__", "__OTHER_STATE__"}
                else states[i],
                prior_resolution_basis=pbases[i],
                intake_channel=channels[i],
                has_initial_evidence=bool(x[i, has_ev] > 0.5),
                police_pendency_prior_pct=pol_v,
                recovery_rate_prior_pct=rec_v,
                elapsed_at_observation_hours=float(lms[i]) if lms is not None else None,
                stage_count_at_observation=2 if mode == "checkpoint" else None,
                evidence_supplemented_by_t0=False if mode == "checkpoint" else None,
                clarifications_requested_by_t0=0 if mode == "checkpoint" else None,
            )
        )
    return out


def run_t12_runtime_packaging_and_benchmark(
    *,
    features_dir: Path,
    baselines_dir: Path,
    t08_dir: Path,
    calibration_dir: Path,
    applicability_dir: Path,
    output_dir: Path | None = None,
    quick: bool = False,
) -> dict[str, Any]:
    """Package portable T12 JSON bundle, verify VAL parity & concurrency, & benchmark."""
    out_dir = output_dir or (features_dir.parent / "t12_runtime_bundle")
    manifest = package_t12_runtime_bundle(
        features_dir=features_dir,
        baselines_dir=baselines_dir,
        t08_dir=t08_dir,
        calibration_dir=calibration_dir,
        applicability_dir=applicability_dir,
        output_dir=out_dir,
    )

    t_load0 = time.perf_counter()
    engine = HybridResolutionEngine.from_bundle_dir(out_dir)
    cold_load_ms = round((time.perf_counter() - t_load0) * 1000.0, 3)

    bench_limit = 60 if quick else 200
    val_intake = _extract_payloads_from_split(
        features_dir,
        split_name="VAL",
        mode="intake",
        transformer=engine.transformers["intake"],
        limit=bench_limit,
    )
    val_cp = _extract_payloads_from_split(
        features_dir,
        split_name="VAL",
        mode="checkpoint",
        transformer=engine.transformers["checkpoint"],
        limit=bench_limit,
    )

    # Single vs Batch parity + Competing conservation verification
    max_s_diff = 0.0
    max_cons_err = 0.0
    parity_samples = min(30, len(val_intake), len(val_cp))
    for mode_s, recs in (("intake", val_intake), ("checkpoint", val_cp)):
        _ = mode_s
        batch_res = engine.predict_batch(recs[:parity_samples])
        for i in range(parity_samples):
            single_r = engine.predict_single(recs[i])
            if batch_res[i].operational_contract.availability_status != "UNAVAILABLE":
                raise RuntimeBundleError("Operational availability breach in parity check")
            assert single_r.applicability.gate_decision_status == (
                batch_res[i].applicability.gate_decision_status
            )
            rd_b = batch_res[i].research_diagnostics
            rd_s = single_r.research_diagnostics
            if rd_b is not None and rd_s is not None:
                for hk, sv in rd_b.cause_specific_survival_probs.items():
                    sv_s = rd_s.cause_specific_survival_probs.get(hk)
                    if sv is not None and sv_s is not None:
                        max_s_diff = max(max_s_diff, abs(sv - sv_s))
                for hk, s_all in rd_b.competing_risk_overall_survival.items():
                    if s_all is not None:
                        sum_f = sum(
                            rd_b.competing_risk_cif_by_cause[c][hk] or 0.0
                            for c in rd_b.competing_risk_cif_by_cause
                        )
                        max_cons_err = max(max_cons_err, abs(s_all + sum_f - 1.0))

    # Latency benchmark (operational UNAVAILABLE path & research-enabled path)
    bench_in_single: list[float] = []
    bench_cp_single: list[float] = []
    for r in val_intake:
        t0 = time.perf_counter()
        _ = engine.predict_single(r)
        bench_in_single.append((time.perf_counter() - t0) * 1000.0)
    for r in val_cp:
        t0 = time.perf_counter()
        _ = engine.predict_single(r)
        bench_cp_single.append((time.perf_counter() - t0) * 1000.0)

    t0_bi = time.perf_counter()
    _ = engine.predict_batch(val_intake)
    batch_in_ms = (time.perf_counter() - t0_bi) * 1000.0

    t0_bc = time.perf_counter()
    _ = engine.predict_batch(val_cp)
    batch_cp_ms = (time.perf_counter() - t0_bc) * 1000.0

    # Concurrent multi-thread deterministic inference check
    conc_inputs = val_intake[:24]
    seq_preds = [
        engine.predict_single(p).applicability.gate_decision_status for p in conc_inputs
    ]
    with ThreadPoolExecutor(max_workers=4) as ex:
        par_preds = list(
            ex.map(
                lambda p: engine.predict_single(p).applicability.gate_decision_status,
                conc_inputs,
            )
        )
    if seq_preds != par_preds:
        raise RuntimeBundleError("Concurrent inference produced non-deterministic states")

    bench_report: dict[str, Any] = {
        "runtime_version": T12_VERSION,
        "bundle_sha256": manifest["bundle_sha256"],
        "bundle_size_bytes": manifest["bundle_size_bytes"],
        "upstream_raw_total_bytes": manifest["upstream_raw_total_bytes"],
        "size_reduction_ratio": manifest["size_reduction_ratio"],
        "cold_load_ms": cold_load_ms,
        "preserved_untouched_splits": list(T12_PRESERVED_UNTOUCHED_SPLITS),
        "test_remained_sealed": True,
        "operational_status": "UNAVAILABLE",
        "parity_verification": {
            "rows_verified_per_mode": parity_samples,
            "single_vs_batch_max_abs_diff": max_s_diff,
            "max_competing_conservation_error": float(f"{max_cons_err:.3e}"),
            "concurrency_4_workers_exact_match": True,
        },
        "latency_benchmarks_ms": {
            "intake_single_mean_ms": round(float(np.mean(bench_in_single)), 4),
            "intake_single_p95_ms": round(float(np.percentile(bench_in_single, 95)), 4),
            "checkpoint_single_mean_ms": round(float(np.mean(bench_cp_single)), 4),
            "checkpoint_single_p95_ms": round(float(np.percentile(bench_cp_single, 95)), 4),
            "intake_batch_total_ms": round(batch_in_ms, 3),
            "intake_batch_per_row_ms": round(batch_in_ms / max(len(val_intake), 1), 4),
            "checkpoint_batch_total_ms": round(batch_cp_ms, 3),
            "checkpoint_batch_per_row_ms": round(batch_cp_ms / max(len(val_cp), 1), 4),
            "batch_n_rows_per_mode": len(val_intake),
        },
    }
    (out_dir / "t12_benchmark_report.json").write_text(
        _json_dumps_strict(bench_report), encoding="utf-8"
    )
    return bench_report
