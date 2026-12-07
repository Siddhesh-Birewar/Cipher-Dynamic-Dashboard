from __future__ import annotations

import hashlib
import hmac
import json
import math
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

import numpy as np
from ml.resolution_prediction.applicability import (
    DEFAULT_OPERATIONAL_PREDICTIONS_ENABLED,
    ApplicabilityDecision,
    ApplicabilityInput,
    evaluate_applicability,
)
from ml.resolution_prediction.runtime_transforms import (
    CAUSE_CODE_TO_NAME,
    RUNTIME_TRANSFORMER_IMPL_VERSION,
    SELECTED_INTAKE_INPUT_FIELDS,
    PredictionModeLiteral,
    RuntimeFeatureTransformer,
    SerializedTransformerMetadata,
    StratumCurveRecord,
    lookup_stratum_curve,
)
from ml.resolution_prediction.runtime_transforms import (
    sha256_file as _sha256_file,
)
from pydantic import BaseModel, ConfigDict, Field

if TYPE_CHECKING:
    from ml.resolution_prediction.features import LifecycleFeatureTransformer

T12_VERSION = "2.1.0-t12"
T13_RUNTIME_SECURITY_VERSION = "2.1.1-t13-sec"
T14_R1_RUNTIME_VERSION = "2.1.2-t14-r1"
RUNTIME_IMPLEMENTATION_VERSION = T14_R1_RUNTIME_VERSION
REQUIRED_TRANSFORMER_IMPL_VERSION = RUNTIME_TRANSFORMER_IMPL_VERSION
T12_ALLOWED_VERIFY_SPLITS: tuple[str, ...] = ("VAL", "CAL")
T12_PRESERVED_UNTOUCHED_SPLITS: tuple[str, ...] = ("TEST",)

FORBIDDEN_RUNTIME_ARTIFACT_SUFFIXES: frozenset[str] = frozenset(
    {".pkl", ".pickle", ".joblib", ".dill", ".cbm", ".parquet"}
)
FORBIDDEN_RUNTIME_MODULES_DURING_LOAD: tuple[str, ...] = (
    "joblib",
    "dill",
    "cloudpickle",
    "xgboost",
    "scipy",
    "sklearn",
    "pyarrow",
)

_NORM_PPF_EXACT: dict[float, float] = {
    0.10: -1.2815515655446004,
    0.25: -0.6744897501960817,
    0.50: 0.0,
    0.75: 0.6744897501960817,
    0.90: 1.2815515655446004,
}
_SQRT2 = math.sqrt(2.0)
_HALF_LOG_2PI = 0.5 * math.log(2.0 * math.pi)
_DEFAULT_DEV_RESEARCH_HMAC_KEY = b"cipher-dev-research-preview-server-only-key-v2_1"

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
    """Raised on checksum tamper, malformed/duplicate JSON, unsafe path, or schema mismatch."""


class OperationalAuthorizationError(PermissionError):
    """Raised on unauthorized research requests or attempts to bypass UNAVAILABLE."""


class ResearchPreviewAuthorization(BaseModel):
    """Server-minted HMAC-signed context for non-operational research outputs."""

    model_config = ConfigDict(extra="forbid")

    server_authorized: Literal[True] = True
    environment: Literal["dev", "test", "research_sandbox"]
    issued_by: str
    issued_at_utc: str
    expires_at_utc: str
    operation: Literal["research_preview"] = "research_preview"
    grievance_id: str | None = None
    snapshot_sha256: str | None = None
    verified_synthetic_demo_only: Literal[True] = True
    signature_hmac_sha256: str


def _resolve_server_hmac_key(secret_override: bytes | None = None) -> bytes:
    if secret_override is not None:
        return secret_override
    env_key = os.environ.get("CIPHER_RESEARCH_PREVIEW_HMAC_SECRET", "").strip()
    return env_key.encode("utf-8") if env_key else _DEFAULT_DEV_RESEARCH_HMAC_KEY


def _auth_signing_message(
    *,
    environment: str,
    issued_by: str,
    issued_at_utc: str,
    expires_at_utc: str,
    operation: str,
    grievance_id: str | None,
    snapshot_sha256: str | None,
) -> bytes:
    payload = (
        f"{environment}|{issued_by}|{issued_at_utc}|{expires_at_utc}|{operation}|"
        f"{grievance_id or '*'}|{snapshot_sha256 or '*'}|SYNTHETIC_ONLY|T13_SEC"
    )
    return payload.encode("utf-8")


def mint_server_research_authorization(
    *,
    environment: Literal["dev", "test", "research_sandbox"],
    issued_by: str = "cipher.server.research_gate",
    grievance_id: str | None = None,
    snapshot_sha256: str | None = None,
    operation: Literal["research_preview"] = "research_preview",
    ttl_seconds: int = 60,
    secret_override: bytes | None = None,
) -> ResearchPreviewAuthorization:
    """Mint a short-lived context-bound research preview token server-side."""
    now = datetime.now(UTC)
    issued_at = now.isoformat()
    expires_at = (now + timedelta(seconds=max(1, ttl_seconds))).isoformat()
    key = _resolve_server_hmac_key(secret_override)
    sig = hmac.new(
        key,
        _auth_signing_message(
            environment=environment,
            issued_by=issued_by,
            issued_at_utc=issued_at,
            expires_at_utc=expires_at,
            operation=operation,
            grievance_id=grievance_id,
            snapshot_sha256=snapshot_sha256,
        ),
        hashlib.sha256,
    ).hexdigest()
    return ResearchPreviewAuthorization(
        environment=environment,
        issued_by=issued_by,
        issued_at_utc=issued_at,
        expires_at_utc=expires_at,
        operation=operation,
        grievance_id=grievance_id,
        snapshot_sha256=snapshot_sha256,
        signature_hmac_sha256=sig,
    )


def verify_server_research_authorization(
    token: ResearchPreviewAuthorization | None,
    *,
    expected_grievance_id: str | None = None,
    expected_snapshot_sha256: str | None = None,
    expected_operation: str = "research_preview",
    secret_override: bytes | None = None,
) -> None:
    """Verify HMAC signature, TTL expiry, context binding, and synthetic-only scope."""
    if not isinstance(token, ResearchPreviewAuthorization):
        raise OperationalAuthorizationError(
            "Research diagnostics require server-minted ResearchPreviewAuthorization."
        )
    if token.environment == "prod":  # type: ignore[comparison-overlap]
        raise OperationalAuthorizationError("Research diagnostics forbidden in prod.")
    if token.operation != expected_operation:
        raise OperationalAuthorizationError(
            f"Research authorization operation mismatch: '{token.operation}'."
        )
    try:
        expires_dt = datetime.fromisoformat(token.expires_at_utc)
    except ValueError as exc:
        raise OperationalAuthorizationError("Malformed research token expiry.") from exc
    if expires_dt.tzinfo is None:
        expires_dt = expires_dt.replace(tzinfo=UTC)
    if datetime.now(UTC) > expires_dt:
        raise OperationalAuthorizationError("Research preview authorization token expired.")
    if (
        token.grievance_id is not None
        and expected_grievance_id is not None
        and token.grievance_id != expected_grievance_id
    ):
        raise OperationalAuthorizationError(
            "Research preview authorization grievance_id context mismatch."
        )
    if (
        token.snapshot_sha256 is not None
        and expected_snapshot_sha256 is not None
        and token.snapshot_sha256 != expected_snapshot_sha256
    ):
        raise OperationalAuthorizationError(
            "Research preview authorization snapshot_sha256 context mismatch."
        )

    key = _resolve_server_hmac_key(secret_override)
    expected = hmac.new(
        key,
        _auth_signing_message(
            environment=token.environment,
            issued_by=token.issued_by,
            issued_at_utc=token.issued_at_utc,
            expires_at_utc=token.expires_at_utc,
            operation=token.operation,
            grievance_id=token.grievance_id,
            snapshot_sha256=token.snapshot_sha256,
        ),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(token.signature_hmac_sha256, expected):
        raise OperationalAuthorizationError(
            "Invalid server research preview authorization signature."
        )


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
    """Non-operational estimand-separated outputs exposed only under trusted server auth."""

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

    runtime_version: str = RUNTIME_IMPLEMENTATION_VERSION
    mode: PredictionModeLiteral
    applicability: ApplicabilityDecision
    operational_contract: OperationalContractOutput
    research_diagnostics: ResearchInferencePayload | None = None


def sanitize_operational_log_record(result: HybridPredictionResult) -> dict[str, Any]:
    """Build zero-PII, zero-research log metadata safe for operational HTTP/audit logs."""
    oc = result.operational_contract
    return {
        "grievance_id": oc.grievance_id,
        "mode": result.mode,
        "availability_status": oc.availability_status,
        "prediction_source": oc.prediction_source,
        "supported_domain": oc.supported_domain,
        "model_version": oc.model_version,
        "unavailable_reason": oc.unavailable_reason,
    }


def _assert_not_test_path(path: Path) -> None:
    low = path.name.lower()
    if "_test_" in low or (low.startswith("test_") and path.suffix == ".parquet"):
        raise RuntimeBundleError(f"Blocked forbidden TEST split access: {path}")


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for k, v in pairs:
        if k in obj:
            raise RuntimeBundleError(f"Malformed JSON: duplicate key '{k}'")
        obj[k] = v
    return obj


def _reject_non_finite_constant(token: str) -> Any:
    raise RuntimeBundleError(f"Malformed JSON: non-finite constant '{token}' forbidden")


def _strict_json_loads(raw_text: str) -> Any:
    """Parse JSON strictly rejecting malformed syntax, duplicate keys, and NaN/Infinity."""
    try:
        return json.loads(
            raw_text,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_non_finite_constant,
        )
    except RuntimeBundleError:
        raise
    except json.JSONDecodeError as exc:
        raise RuntimeBundleError(f"Malformed JSON payload: {exc}") from exc


def _json_dumps_strict(obj: Any) -> str:
    return json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n"


def _validate_safe_path(path: Path, *, allowed_root: Path | None = None) -> Path:
    if ".." in path.parts:
        raise RuntimeBundleError(f"Unsafe path traversal component rejected: {path}")
    resolved = path.resolve()
    if allowed_root is not None:
        root_res = allowed_root.resolve()
        if not resolved.is_relative_to(root_res):
            raise RuntimeBundleError(
                f"Unsafe path escapes allowed root '{root_res}': {resolved}"
            )
    _assert_not_test_path(resolved)
    return resolved


def _validate_safe_bundle_dir(bundle_dir: Path, *, allowed_root: Path | None = None) -> Path:
    resolved = _validate_safe_path(bundle_dir, allowed_root=allowed_root)
    if not resolved.exists() or not resolved.is_dir():
        raise RuntimeBundleError(f"Missing or non-directory bundle path: {resolved}")
    for entry in resolved.iterdir():
        if entry.suffix.lower() in FORBIDDEN_RUNTIME_ARTIFACT_SUFFIXES:
            raise RuntimeBundleError(
                f"Unsafe artifact extension forbidden in runtime bundle dir: {entry.name}"
            )
    return resolved


def assert_safe_runtime_imports(
    disallow_loaded_modules: tuple[str, ...] = FORBIDDEN_RUNTIME_MODULES_DURING_LOAD,
) -> None:
    """Confirm hazardous deserializers/offline deps are not loaded when disallowed."""
    # Note: standard json/math/pydantic are safe; joblib/dill/cloudpickle/xgboost are flagged.
    found = [m for m in disallow_loaded_modules if m in sys.modules]
    if found:
        raise RuntimeBundleError(
            f"Unsafe or heavy offline modules loaded in runtime scope: {found}"
        )


def _norm_ppf_scalar(q: float) -> float:
    if q in _NORM_PPF_EXACT:
        return _NORM_PPF_EXACT[q]
    raise RuntimeBundleError(f"Unsupported quantile '{q}' in pure-JSON runtime")


def _ndtr_array(z: np.ndarray) -> np.ndarray:
    """Compute Phi(z) without scipy using math.erfc elementwise/vectorized safely."""
    out = np.empty_like(z, dtype=np.float64)
    it = np.nditer(z, flags=["multi_index"])
    for val in it:
        zv = float(val)
        if zv < -25.0:
            # Asymptotic tail: exp(-z^2/2) / (-z * sqrt(2*pi))
            log_p = -0.5 * zv * zv - math.log(-zv) - _HALF_LOG_2PI
            out[it.multi_index] = math.exp(max(log_p, -740.0))
        else:
            out[it.multi_index] = 0.5 * math.erfc(-zv / _SQRT2)
    return out


def _apply_survival_calibrator_safe(
    raw_surv: np.ndarray,
    cal_params: dict[str, Any],
) -> np.ndarray:
    """Pure-numpy coherent monotone survival calibrator (zero scipy/sklearn dependency)."""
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
        lp = np.log(s_clip / (1.0 - s_clip))
        s_cal = 1.0 / (1.0 + np.exp(-np.clip(a + b * lp, -30.0, 30.0)))
        return np.where(raw_surv >= 1.0 - 1e-12, 1.0, np.clip(s_cal, 1e-7, 1.0 - 1e-7))
    if method == "monotone_pav_curve":
        knots_x = np.asarray(cal_params["knots_x"], dtype=np.float64)
        knots_y = np.asarray(cal_params["knots_y"], dtype=np.float64)
        s_cal = np.interp(s_clip, knots_x, knots_y)
        return np.where(raw_surv >= 1.0 - 1e-12, 1.0, np.clip(s_cal, 1e-7, 1.0 - 1e-7))
    raise RuntimeBundleError(f"Unknown survival calibrator method: {method}")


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


def export_trusted_release_metadata(
    bundle_dir: Path,
    *,
    output_release_path: Path,
) -> dict[str, Any]:
    """Export signed external release metadata stored strictly OUTSIDE bundle_dir."""
    b_dir_res = bundle_dir.resolve()
    out_res = output_release_path.resolve()
    if out_res.is_relative_to(b_dir_res):
        raise RuntimeBundleError(
            "Trusted release metadata MUST live strictly outside runtime bundle_dir."
        )
    man_path = b_dir_res / "t12_runtime_manifest.json"
    b_path = b_dir_res / "runtime_bundle_v2_1_t12.json"
    man = _strict_json_loads(man_path.read_text(encoding="utf-8"))
    bundle = _strict_json_loads(b_path.read_text(encoding="utf-8"))
    rel_doc: dict[str, Any] = {
        "release_schema_version": T13_RUNTIME_SECURITY_VERSION,
        "runtime_version": str(man["runtime_version"]),
        "bundle_file_sha256": _sha256_file(b_path),
        "bundle_sha256": str(bundle["bundle_sha256"]),
        "manifest_sha256": str(man["manifest_sha256"]),
        "operational_predictions_enabled": False,
        "operational_status": "UNAVAILABLE",
        "allow_pickle_or_joblib": False,
    }
    raw_r = json.dumps(rel_doc, sort_keys=True, separators=(",", ":"), allow_nan=False)
    rel_doc["release_metadata_sha256"] = hashlib.sha256(raw_r.encode("utf-8")).hexdigest()
    out_res.parent.mkdir(parents=True, exist_ok=True)
    out_res.write_text(_json_dumps_strict(rel_doc), encoding="utf-8")
    return rel_doc


def package_t12_runtime_bundle(
    *,
    features_dir: Path,
    baselines_dir: Path,
    t08_dir: Path,
    calibration_dir: Path,
    applicability_dir: Path,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    """Assemble minimal, 100% pure-JSON tamper-locked T12 runtime bundle (offline tool)."""
    from ml.resolution_prediction.applicability import verify_and_load_applicability_policy
    from ml.resolution_prediction.baselines import (
        load_baseline_bundle_json,
        verify_and_load_feature_artifacts,
    )
    from ml.resolution_prediction.calibration import verify_and_load_calibrator_bundle

    feat_man, in_tf, cp_tf = verify_and_load_feature_artifacts(features_dir)
    t06_in = load_baseline_bundle_json(baselines_dir / "intake_baselines_v2_1_t06.json")
    t06_cp = load_baseline_bundle_json(baselines_dir / "checkpoint_baselines_v2_1_t06.json")

    t08_in_path = t08_dir / "intake_survival_v2_1_t08.json"
    t08_cp_path = t08_dir / "checkpoint_survival_v2_1_t08.json"
    t08_in = _strict_json_loads(t08_in_path.read_text(encoding="utf-8"))
    t08_cp = _strict_json_loads(t08_cp_path.read_text(encoding="utf-8"))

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
        return np.clip(_ndtr_array(-z), 0.0, 1.0)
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
            zq = _norm_ppf_scalar(q)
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
    """Thread-safe, pure-JSON T12/T13-hardened inference orchestrator."""

    def __init__(self, bundle: dict[str, Any]) -> None:
        if not isinstance(bundle, dict):
            raise RuntimeBundleError("Runtime bundle must be a JSON object")
        if bundle.get("runtime_version") != T12_VERSION:
            raise RuntimeBundleError(
                f"Incompatible runtime version: {bundle.get('runtime_version')}"
            )
        sec = bundle.get("runtime_security_policy")
        if not isinstance(sec, dict):
            raise RuntimeBundleError("Missing runtime_security_policy in bundle")
        if sec.get("allow_pickle_or_joblib") is not False:
            raise RuntimeBundleError("Unsafe bundle: pickle/joblib forbidden in runtime")
        if sec.get("operational_predictions_enabled") is not False:
            raise OperationalAuthorizationError(
                "Bypass rejected: operational predictions cannot be enabled in runtime bundle"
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
        self.runtime_version = RUNTIME_IMPLEMENTATION_VERSION
        self.bundle_runtime_version = str(bundle["runtime_version"])
        self.transformer_impl_version = REQUIRED_TRANSFORMER_IMPL_VERSION
        self.calibrator_version = str(bundle["calibrators"]["calibrator_version"])
        self.applicability_policy_version = str(
            bundle.get("applicability_policy", {}).get("policy_version", "2.1.0-t11")
        )
        self.transformers: dict[str, RuntimeFeatureTransformer] = {
            m: RuntimeFeatureTransformer(
                SerializedTransformerMetadata(**bundle["transformers"][m])
            )
            for m in ("intake", "checkpoint")
        }
        for m_name, tf_obj in self.transformers.items():
            if (
                tf_obj.transformer_impl_version != REQUIRED_TRANSFORMER_IMPL_VERSION
                or not tf_obj.verify_canonical_feature_contract()
            ):
                raise RuntimeBundleError(
                    f"Runtime transformer for '{m_name}' failed T14-R1 feature contract check."
                )
        self.feature_contract_verified: bool = True
        up = bundle["upstream_hashes"]
        if (
            self.transformers["intake"].metadata.metadata_sha256
            != up["intake_transformer_sha256"]
            or self.transformers["checkpoint"].metadata.metadata_sha256
            != up["checkpoint_transformer_sha256"]
        ):
            raise RuntimeBundleError("Transformer SHA-256 mismatch inside runtime bundle")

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
    def from_bundle_dir(
        cls,
        bundle_dir: Path,
        *,
        trusted_release_path: Path | None = None,
        require_trusted_release: bool = False,
        allowed_root: Path | None = None,
    ) -> HybridResolutionEngine:
        """Verify path safety, external trusted release metadata (if supplied), & checksums."""
        safe_dir = _validate_safe_bundle_dir(bundle_dir, allowed_root=allowed_root)
        man_path = safe_dir / "t12_runtime_manifest.json"
        b_path = safe_dir / "runtime_bundle_v2_1_t12.json"
        if not man_path.exists() or not b_path.exists():
            raise RuntimeBundleError(f"Missing runtime manifest or bundle in {safe_dir}")

        man = _strict_json_loads(man_path.read_text(encoding="utf-8"))
        b_file_sha = _sha256_file(b_path)
        if b_file_sha != man.get("bundle_file_sha256"):
            raise RuntimeBundleError("Runtime bundle file SHA-256 mismatch")

        bundle = _strict_json_loads(b_path.read_text(encoding="utf-8"))
        if bundle.get("bundle_sha256") != man.get("bundle_sha256"):
            raise RuntimeBundleError("Manifest vs bundle internal SHA-256 mismatch")

        if require_trusted_release and trusted_release_path is None:
            raise RuntimeBundleError(
                "External trusted release metadata path required for verified loading"
            )
        if trusted_release_path is not None:
            rel_res = _validate_safe_path(trusted_release_path, allowed_root=allowed_root)
            if rel_res.is_relative_to(safe_dir):
                raise RuntimeBundleError(
                    "Trusted release metadata cannot reside inside bundle_dir itself"
                )
            if not rel_res.exists():
                raise RuntimeBundleError(f"Missing trusted release metadata: {rel_res}")
            rel = _strict_json_loads(rel_res.read_text(encoding="utf-8"))
            if rel.get("operational_predictions_enabled") is not False:
                raise OperationalAuthorizationError(
                    "External trusted release metadata cannot enable operational mode here"
                )
            if (
                rel.get("bundle_file_sha256") != b_file_sha
                or rel.get("bundle_sha256") != bundle.get("bundle_sha256")
                or rel.get("runtime_version") != bundle.get("runtime_version")
            ):
                raise RuntimeBundleError(
                    "Runtime bundle failed verification against external trusted release"
                )

        return cls(bundle)

    def _build_operational_contract(
        self,
        *,
        grievance_id: str,
        dec: ApplicabilityDecision,
        model_ver: str,
    ) -> OperationalContractOutput:
        reason_tail = (
            "SAFEGUARDING_DOMAIN_EXCLUDED"
            if dec.safeguarding_blocked
            else dec.primary_reason_code
        )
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
                f"GATE_{dec.gate_decision_status}:{reason_tail}"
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
        include_research_diagnostics: bool = False,
        research_authorization: ResearchPreviewAuthorization | None = None,
        research_hmac_secret: bytes | None = None,
        allow_operational_override: bool = False,
    ) -> list[HybridPredictionResult]:
        """Run applicability-gated batch inference (research diagnostics OFF by default)."""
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

        if include_research_diagnostics:
            if (
                not getattr(self, "feature_contract_verified", False)
                or self.runtime_version != RUNTIME_IMPLEMENTATION_VERSION
                or not all(
                    t.verify_canonical_feature_contract() for t in self.transformers.values()
                )
            ):
                raise OperationalAuthorizationError(
                    "Containment gate active: numerical research preview blocked on "
                    "unverified runtime feature transformation contract."
                )
            bound_gid = inputs[0].grievance_id if len(inputs) == 1 else None
            verify_server_research_authorization(
                research_authorization,
                expected_grievance_id=bound_gid,
                secret_override=research_hmac_secret,
            )
            if (
                research_authorization is not None
                and research_authorization.grievance_id is not None
                and any(p.grievance_id != research_authorization.grievance_id for p in inputs)
            ):
                raise OperationalAuthorizationError(
                    "Bound research authorization cannot span multiple grievances."
                )
            for p in inputs:
                if p.record_provenance == "OPERATIONAL":
                    raise OperationalAuthorizationError(
                        "Synthetic research diagnostics forbidden for OPERATIONAL cases"
                    )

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

        # Authorized non-operational research diagnostics path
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

            cr_out = _fast_competing_predict(self._cr[mode], x_ab)

            if mode == "intake":
                s_raw = _fast_aft_survival(self._aft["intake_lognormal"], x_ab, self._h_eval)
                s_cal = _apply_survival_calibrator_safe(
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
                s_cal = _apply_survival_calibrator_safe(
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
                s_in_cal = _apply_survival_calibrator_safe(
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
                    cs_surv[hk] = float(s_row[j_h]) if ok else None
                    cr_all[hk] = float(cr_out["s_overall"][local_i, j_h]) if ok else None
                    for cname in self._cr[mode]["causes"]:
                        cr_cifs[cname][hk] = (
                            float(cr_out["cif_by_cause"][cname][local_i, j_h]) if ok else None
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
        include_research_diagnostics: bool = False,
        research_authorization: ResearchPreviewAuthorization | None = None,
        research_hmac_secret: bytes | None = None,
        allow_operational_override: bool = False,
    ) -> HybridPredictionResult:
        """Execute deterministic single-record runtime inference (diagnostics OFF default)."""
        return self.predict_batch(
            [payload],
            include_research_diagnostics=include_research_diagnostics,
            research_authorization=research_authorization,
            research_hmac_secret=research_hmac_secret,
            allow_operational_override=allow_operational_override,
        )[0]


def _extract_payloads_from_split(
    features_dir: Path,
    *,
    split_name: Literal["VAL", "CAL"],
    mode: PredictionModeLiteral,
    transformer: RuntimeFeatureTransformer | LifecycleFeatureTransformer,
    limit: int | None = None,
    record_provenance: Literal["OPERATIONAL", "SYNTHETIC_DEMO", "RESEARCH_EVALUATION"] = (
        "RESEARCH_EVALUATION"
    ),
) -> list[ApplicabilityInput]:
    import pyarrow.parquet as pq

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
                record_provenance=record_provenance,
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
    """Package JSON bundle, export external release metadata, & benchmark both paths."""
    out_dir = output_dir or (features_dir.parent / "t12_runtime_bundle")
    manifest = package_t12_runtime_bundle(
        features_dir=features_dir,
        baselines_dir=baselines_dir,
        t08_dir=t08_dir,
        calibration_dir=calibration_dir,
        applicability_dir=applicability_dir,
        output_dir=out_dir,
    )
    release_path = out_dir.parent / "t13_release" / "trusted_release_v2_1_t13.json"
    rel_doc = export_trusted_release_metadata(out_dir, output_release_path=release_path)

    t_load0 = time.perf_counter()
    engine = HybridResolutionEngine.from_bundle_dir(
        out_dir,
        trusted_release_path=release_path,
        require_trusted_release=True,
    )
    cold_load_ms = round((time.perf_counter() - t_load0) * 1000.0, 3)

    bench_limit = 60 if quick else 200
    val_intake = _extract_payloads_from_split(
        features_dir,
        split_name="VAL",
        mode="intake",
        transformer=engine.transformers["intake"],
        limit=bench_limit,
        record_provenance="RESEARCH_EVALUATION",
    )
    val_cp = _extract_payloads_from_split(
        features_dir,
        split_name="VAL",
        mode="checkpoint",
        transformer=engine.transformers["checkpoint"],
        limit=bench_limit,
        record_provenance="RESEARCH_EVALUATION",
    )
    srv_auth = mint_server_research_authorization(environment="research_sandbox")

    # Single vs Batch parity + Competing conservation verification (research path)
    max_s_diff = 0.0
    max_cons_err = 0.0
    parity_samples = min(30, len(val_intake), len(val_cp))
    for _mode_s, recs in (("intake", val_intake), ("checkpoint", val_cp)):
        batch_res = engine.predict_batch(
            recs[:parity_samples],
            include_research_diagnostics=True,
            research_authorization=srv_auth,
        )
        for i in range(parity_samples):
            single_r = engine.predict_single(
                recs[i],
                include_research_diagnostics=True,
                research_authorization=srv_auth,
            )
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

    # 1. Benchmark Operational Early-Abstention Path (include_research_diagnostics=False)
    op_in_ms: list[float] = []
    op_cp_ms: list[float] = []
    for r in val_intake:
        t0 = time.perf_counter()
        _ = engine.predict_single(r, include_research_diagnostics=False)
        op_in_ms.append((time.perf_counter() - t0) * 1000.0)
    for r in val_cp:
        t0 = time.perf_counter()
        _ = engine.predict_single(r, include_research_diagnostics=False)
        op_cp_ms.append((time.perf_counter() - t0) * 1000.0)

    # 2. Benchmark Authorized Synthetic Full Inference Path (end-to-end + subcomponents)
    res_in_ms: list[float] = []
    res_cp_ms: list[float] = []
    ser_in_ms: list[float] = []
    for r in val_intake:
        t0 = time.perf_counter()
        out_r = engine.predict_single(
            r,
            include_research_diagnostics=True,
            research_authorization=srv_auth,
        )
        t1 = time.perf_counter()
        _ = out_r.model_dump_json()
        t2 = time.perf_counter()
        res_in_ms.append((t1 - t0) * 1000.0)
        ser_in_ms.append((t2 - t1) * 1000.0)
    for r in val_cp:
        t0 = time.perf_counter()
        _ = engine.predict_single(
            r,
            include_research_diagnostics=True,
            research_authorization=srv_auth,
        )
        res_cp_ms.append((time.perf_counter() - t0) * 1000.0)

    # Subcomponent timing (transform & competing risk on eligible intake rows)
    elig_in = [
        {k: getattr(r, k) for k in engine.transformers["intake"].metadata.selected_raw_fields}
        for r in val_intake[:50]
    ]
    tf_ms: list[float] = []
    cr_ms: list[float] = []
    for rec in elig_in:
        t0 = time.perf_counter()
        x_row, _ = engine.transformers["intake"].transform_batch([rec], strict_input_only=True)
        t1 = time.perf_counter()
        _ = _fast_competing_predict(engine._cr["intake"], x_row[:, engine._feat_idx["intake"]])
        t2 = time.perf_counter()
        tf_ms.append((t1 - t0) * 1000.0)
        cr_ms.append((t2 - t1) * 1000.0)

    t0_bi = time.perf_counter()
    _ = engine.predict_batch(
        val_intake,
        include_research_diagnostics=True,
        research_authorization=srv_auth,
    )
    batch_in_ms = (time.perf_counter() - t0_bi) * 1000.0

    t0_bc = time.perf_counter()
    _ = engine.predict_batch(
        val_cp,
        include_research_diagnostics=True,
        research_authorization=srv_auth,
    )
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
        "runtime_version": RUNTIME_IMPLEMENTATION_VERSION,
        "bundle_runtime_version": T12_VERSION,
        "transformer_impl_version": REQUIRED_TRANSFORMER_IMPL_VERSION,
        "bundle_sha256": manifest["bundle_sha256"],
        "release_metadata_sha256": rel_doc["release_metadata_sha256"],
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
            "max_competing_conservation_error": float(max_cons_err),
            "concurrency_4_workers_exact_match": True,
        },
        "latency_benchmarks_ms": {
            "operational_early_abstention": {
                "intake_p50_ms": round(float(np.percentile(op_in_ms, 50)), 4),
                "intake_p95_ms": round(float(np.percentile(op_in_ms, 95)), 4),
                "checkpoint_p50_ms": round(float(np.percentile(op_cp_ms, 50)), 4),
                "checkpoint_p95_ms": round(float(np.percentile(op_cp_ms, 95)), 4),
            },
            "authorized_synthetic_full_inference": {
                "intake_p50_ms": round(float(np.percentile(res_in_ms, 50)), 4),
                "intake_p95_ms": round(float(np.percentile(res_in_ms, 95)), 4),
                "checkpoint_p50_ms": round(float(np.percentile(res_cp_ms, 50)), 4),
                "checkpoint_p95_ms": round(float(np.percentile(res_cp_ms, 95)), 4),
                "intake_single_mean_ms": round(float(np.mean(res_in_ms)), 4),
                "checkpoint_single_mean_ms": round(float(np.mean(res_cp_ms)), 4),
                "intake_batch_total_ms": round(batch_in_ms, 3),
                "intake_batch_per_row_ms": round(batch_in_ms / max(len(val_intake), 1), 4),
                "checkpoint_batch_total_ms": round(batch_cp_ms, 3),
                "checkpoint_batch_per_row_ms": round(batch_cp_ms / max(len(val_cp), 1), 4),
                "batch_n_rows_per_mode": len(val_intake),
            },
            "subcomponent_breakdown": {
                "feature_transform_p50_ms": round(float(np.percentile(tf_ms, 50)), 4),
                "competing_risk_p50_ms": round(float(np.percentile(cr_ms, 50)), 4),
                "serialization_p50_ms": round(float(np.percentile(ser_in_ms, 50)), 4),
            },
        },
    }
    (out_dir / "t12_benchmark_report.json").write_text(
        _json_dumps_strict(bench_report), encoding="utf-8"
    )
    return bench_report
