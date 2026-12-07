from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np
from ml.resolution_prediction.leakage import (
    FORBIDDEN_TRAINING_FEATURE_NAMES,
    LeakageViolationError,
)
from ml.resolution_prediction.taxonomy import TaxonomyMappingError, map_canonical_taxonomy
from pydantic import BaseModel, ConfigDict, Field

TRANSFORMER_VERSION = "2.1.0-t05"
FEATURE_SCHEMA_VERSION = "2.1.0-t05"
RUNTIME_TRANSFORMER_IMPL_VERSION = "2.1.2-t14-r1"
PredictionModeLiteral = Literal["intake", "checkpoint"]
AblationNameLiteral = Literal[
    "full",
    "no_geography",
    "no_severity",
    "no_pendency_priors",
    "minimal_taxonomy_only",
]

EXCLUDED_GOVERNANCE_AND_METADATA_FIELDS: frozenset[str] = frozenset(
    {
        "snapshot_index",
        "has_conditional_mid_lifecycle_features",
        "is_restricted",
        "court_pendency_prior_pct",
        "normalized_location_key",
    }
)

CHECKPOINT_ONLY_INPUT_FIELDS: tuple[str, ...] = (
    "elapsed_at_observation_hours",
    "stage_count_at_observation",
    "evidence_supplemented_by_t0",
    "clarifications_requested_by_t0",
)

SELECTED_INTAKE_INPUT_FIELDS: tuple[str, ...] = (
    "domain_id",
    "workspace_id",
    "category_id",
    "sub_cohort_tag",
    "severity_tier",
    "jurisdiction_tier",
    "resolved_state",
    "prior_resolution_basis",
    "intake_channel",
    "has_initial_evidence",
    "police_pendency_prior_pct",
    "recovery_rate_prior_pct",
)

SELECTED_CHECKPOINT_INPUT_FIELDS: tuple[str, ...] = (
    SELECTED_INTAKE_INPUT_FIELDS + CHECKPOINT_ONLY_INPUT_FIELDS
)

_CHANNEL_ALIASES: dict[str, str] = {
    "PORTAL": "PORTAL",
    "WEB PORTAL": "PORTAL",
    "WEB_PORTAL": "PORTAL",
    "HELPLINE_1930": "HELPLINE_1930",
    "1930": "HELPLINE_1930",
    "HELPLINE 1930": "HELPLINE_1930",
    "HELPLINE_112": "HELPLINE_112",
    "112": "HELPLINE_112",
    "HELPLINE 112": "HELPLINE_112",
    "STATION_DESK": "STATION_DESK",
    "POLICE STATION": "STATION_DESK",
    "OTHER": "OTHER",
}

DEFAULT_LANDMARK_BUCKETS_HOURS: tuple[float, ...] = (6.0, 24.0, 72.0, 168.0, 336.0)

CAUSE_CODE_TO_NAME: dict[int, str] = {
    0: "UNRESOLVED_OBSERVATION",
    1: "SUBSTANTIVE_VERIFIED_RESOLUTION",
    2: "DUPLICATE_CLOSURE",
    3: "CITIZEN_WITHDRAWAL",
    4: "JURISDICTION_TRANSFER",
}


class FeatureValidationError(ValueError):
    """Raised on malformed, non-finite, negative, or schema-incompatible inputs."""


class IncompatibleTransformerError(ValueError):
    """Raised when loading serialized transformer metadata of an incompatible version."""


class RuntimeStratumError(ValueError):
    """Raised when lookup stratum fallback curve is missing from runtime bundle."""


@dataclass(frozen=True)
class TransformDiagnostics:
    """Per-record deterministic transformation support & unknown-category audit."""

    feature_transform_valid: bool
    is_supported_for_prediction: bool
    unknown_categorical_fields: tuple[str, ...]
    unsupported_reasons: tuple[str, ...]


class SerializedTransformerMetadata(BaseModel):
    """JSON-only versioned preprocessing artifact (no pickle/joblib)."""

    model_config = ConfigDict(extra="forbid")

    transformer_version: str = TRANSFORMER_VERSION
    feature_schema_version: str = FEATURE_SCHEMA_VERSION
    mode: PredictionModeLiteral
    source_dataset_hash: str
    config_hash: str
    training_partition: Literal["TRAIN"] = "TRAIN"
    train_row_count: int = Field(ge=1)
    top_state_cap: int = 12
    categorical_vocabularies: dict[str, list[str]]
    numeric_stats: dict[str, dict[str, float]]
    output_feature_names: list[str]
    selected_raw_fields: list[str]
    excluded_fields: list[str]
    dependency_versions: dict[str, str]
    provenance: dict[str, Any]
    metadata_sha256: str = ""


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


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file using stdlib hashlib only."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _validate_record_strict(
    record: dict[str, Any],
    *,
    mode: PredictionModeLiteral,
    allow_excluded_metadata: bool = True,
) -> None:
    keys = set(record.keys())
    forbidden_hits = sorted(keys.intersection(FORBIDDEN_TRAINING_FEATURE_NAMES))
    if forbidden_hits:
        raise LeakageViolationError(
            f"Target, censoring, or latent truth keys rejected: {forbidden_hits}"
        )
    if mode == "intake":
        future_hits = sorted(keys.intersection(CHECKPOINT_ONLY_INPUT_FIELDS))
        if future_hits:
            raise LeakageViolationError(
                f"Future/mid-lifecycle fields rejected in intake mode: {future_hits}"
            )
    if not allow_excluded_metadata:
        excl_hits = sorted(keys.intersection(EXCLUDED_GOVERNANCE_AND_METADATA_FIELDS))
        if excl_hits:
            raise LeakageViolationError(f"Excluded governance metadata passed: {excl_hits}")


def _normalize_channel(val: Any) -> str:
    if val is None:
        return "__UNKNOWN__"
    clean = str(val).strip().upper()
    return _CHANNEL_ALIASES.get(clean, "__UNKNOWN__")


def _apply_z(val: float, stats: dict[str, float]) -> float:
    return (val - stats["mean"]) / stats["std"]


def _transform_pct(val: Any, name: str, stats: dict[str, float]) -> tuple[float, float]:
    if val is None:
        return 0.0, 1.0
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise FeatureValidationError(
            f"{name} must be float or None (got {type(val).__name__})."
        )
    fval = float(val)
    if not math.isfinite(fval) or fval < 0.0 or fval > 100.0:
        raise FeatureValidationError(f"{name} must be finite in [0, 100] (got {fval}).")
    return _apply_z(fval, stats), 0.0


def _validate_bool(val: Any, name: str) -> float:
    if not isinstance(val, bool):
        raise FeatureValidationError(f"{name} must be a boolean (got {val!r}).")
    return 1.0 if val else 0.0


def _validate_positive_finite(val: Any, name: str) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise FeatureValidationError(f"{name} must be numeric (got {val!r}).")
    fval = float(val)
    if not math.isfinite(fval) or fval <= 0.0:
        raise FeatureValidationError(f"{name} must be finite and strictly > 0 (got {fval}).")
    return fval


def _validate_non_neg_int(val: Any, name: str, *, min_val: int) -> int:
    if isinstance(val, bool) or not isinstance(val, int):
        raise FeatureValidationError(f"{name} must be an integer (got {val!r}).")
    if val < min_val:
        raise FeatureValidationError(f"{name} must be >= {min_val} (got {val}).")
    return val


def compute_transformer_metadata_sha256(meta: SerializedTransformerMetadata) -> str:
    """Compute canonical SHA-256 of serialized transformer metadata."""
    payload = meta.model_dump(mode="json")
    payload.pop("metadata_sha256", None)
    canon = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


_REQUIRED_CATEGORICAL_COLUMNS: frozenset[str] = frozenset(
    {
        "domain_id",
        "workspace_id",
        "category_id",
        "sub_cohort_tag",
        "severity_tier",
        "jurisdiction_tier",
        "prior_resolution_basis",
        "intake_channel",
        "resolved_state",
    }
)
_BASE_NUMERIC_AND_INDICATOR_FEATURES: tuple[str, ...] = (
    "sub_cohort_tag_is_missing",
    "resolved_state_is_missing",
    "severity_is_unknown",
    "has_initial_evidence",
    "police_pendency_prior_z",
    "police_pendency_prior_is_missing",
    "recovery_rate_prior_z",
    "recovery_rate_prior_is_missing",
)
_CHECKPOINT_EXTRA_FEATURES: tuple[str, ...] = (
    "elapsed_log1p_z",
    "stage_count_z",
    "evidence_supplemented_by_t0",
    "clarifications_count_z",
    "clarifications_has_any",
)


class RuntimeFeatureTransformer:
    """Zero-offline-dependency deterministic feature transformer for online inference."""

    def __init__(self, metadata: SerializedTransformerMetadata) -> None:
        if metadata.transformer_version != TRANSFORMER_VERSION:
            raise IncompatibleTransformerError(
                f"Expected transformer_version={TRANSFORMER_VERSION}, "
                f"got {metadata.transformer_version}."
            )
        if metadata.feature_schema_version != FEATURE_SCHEMA_VERSION:
            raise IncompatibleTransformerError(
                f"Expected feature_schema_version={FEATURE_SCHEMA_VERSION}, "
                f"got {metadata.feature_schema_version}."
            )
        self.metadata = metadata
        self.mode: PredictionModeLiteral = metadata.mode
        self.transformer_impl_version: str = RUNTIME_TRANSFORMER_IMPL_VERSION
        self.feature_names: tuple[str, ...] = tuple(metadata.output_feature_names)
        if not self.feature_names:
            raise IncompatibleTransformerError("Empty output_feature_names rejected.")

        name_to_idx: dict[str, int] = {}
        for idx, fname in enumerate(self.feature_names):
            if not isinstance(fname, str) or not fname:
                raise IncompatibleTransformerError(
                    f"Invalid canonical feature name: {fname!r}"
                )
            if fname in name_to_idx:
                raise IncompatibleTransformerError(
                    f"Duplicate canonical feature name '{fname}' in output_feature_names."
                )
            name_to_idx[fname] = idx

        vocab_cols = set(metadata.categorical_vocabularies.keys())
        if vocab_cols != _REQUIRED_CATEGORICAL_COLUMNS:
            missing = sorted(_REQUIRED_CATEGORICAL_COLUMNS - vocab_cols)
            extra = sorted(vocab_cols - _REQUIRED_CATEGORICAL_COLUMNS)
            raise IncompatibleTransformerError(
                f"Invalid categorical_vocabularies keys (missing={missing}, extra={extra})."
            )

        claimed_indices: set[int] = set()
        self._vocab_index: dict[str, dict[str, int]] = {}
        self._cat_feature_index: dict[str, dict[str, int]] = {}
        for col, cats in metadata.categorical_vocabularies.items():
            if not cats:
                raise IncompatibleTransformerError(
                    f"Empty vocabulary for categorical '{col}'."
                )
            if len(set(cats)) != len(cats):
                raise IncompatibleTransformerError(
                    f"Duplicate category labels in vocabulary for '{col}'."
                )
            if "__UNKNOWN__" not in cats:
                raise IncompatibleTransformerError(
                    f"Category '{col}' vocabulary missing mandatory '__UNKNOWN__' fallback."
                )
            if col in {"sub_cohort_tag", "resolved_state"} and "__MISSING__" not in cats:
                raise IncompatibleTransformerError(
                    f"Category '{col}' vocabulary missing mandatory '__MISSING__' sentinel."
                )
            if col == "resolved_state" and "__OTHER_STATE__" not in cats:
                raise IncompatibleTransformerError(
                    "resolved_state vocabulary missing mandatory '__OTHER_STATE__' sentinel."
                )

            v_idx: dict[str, int] = {}
            c_map: dict[str, int] = {}
            for pos, cat in enumerate(cats):
                if not isinstance(cat, str) or not cat:
                    raise IncompatibleTransformerError(
                        f"Invalid category label {cat!r} in '{col}'."
                    )
                canonical = f"{col}__{cat}"
                if canonical not in name_to_idx:
                    raise IncompatibleTransformerError(
                        f"Missing required categorical column '{canonical}' in "
                        "output_feature_names."
                    )
                out_idx = name_to_idx[canonical]
                if out_idx in claimed_indices:
                    raise IncompatibleTransformerError(
                        "Ambiguous feature column ownership at "
                        f"index {out_idx} ('{canonical}')."
                    )
                claimed_indices.add(out_idx)
                v_idx[cat] = pos
                c_map[cat] = out_idx
            self._vocab_index[col] = v_idx
            self._cat_feature_index[col] = c_map

        expected_num = list(_BASE_NUMERIC_AND_INDICATOR_FEATURES)
        if self.mode == "checkpoint":
            expected_num.extend(_CHECKPOINT_EXTRA_FEATURES)
        elif self.mode != "intake":
            raise IncompatibleTransformerError(f"Unsupported transformer mode: {self.mode!r}")

        self._num_feature_index: dict[str, int] = {}
        for num_col in expected_num:
            if num_col not in name_to_idx:
                raise IncompatibleTransformerError(
                    f"Missing required numerical/indicator column '{num_col}' in "
                    "output_feature_names."
                )
            out_idx = name_to_idx[num_col]
            if out_idx in claimed_indices:
                raise IncompatibleTransformerError(
                    f"Ambiguous feature column ownership at index {out_idx} ('{num_col}')."
                )
            claimed_indices.add(out_idx)
            self._num_feature_index[num_col] = out_idx

        if len(claimed_indices) != len(self.feature_names):
            unclaimed = [
                f for idx, f in enumerate(self.feature_names) if idx not in claimed_indices
            ]
            raise IncompatibleTransformerError(
                f"Unexpected feature dimension/columns in output_feature_names: {unclaimed}"
            )

        req_stats = {"police_pendency_prior_pct", "recovery_rate_prior_pct"}
        if self.mode == "checkpoint":
            req_stats |= {"elapsed_log1p", "stage_count", "clarifications_count"}
        for stat_k in sorted(req_stats):
            st = metadata.numeric_stats.get(stat_k)
            if not isinstance(st, dict) or "mean" not in st or "std" not in st:
                raise IncompatibleTransformerError(
                    f"Missing numeric_stats entry for '{stat_k}'."
                )
            mean_v, std_v = st["mean"], st["std"]
            if (
                isinstance(mean_v, bool)
                or isinstance(std_v, bool)
                or not isinstance(mean_v, (int, float))
                or not isinstance(std_v, (int, float))
                or not math.isfinite(float(mean_v))
                or not math.isfinite(float(std_v))
                or float(std_v) <= 0.0
            ):
                raise IncompatibleTransformerError(
                    f"Invalid numeric_stats for '{stat_k}': mean={mean_v!r}, std={std_v!r}."
                )

    def verify_canonical_feature_contract(self) -> bool:
        """Confirm canonical feature mapping resolves every column cleanly."""
        total_cat = sum(len(v) for v in self._cat_feature_index.values())
        return (total_cat + len(self._num_feature_index)) == len(self.feature_names)

    def transform_single(
        self,
        record: dict[str, Any],
        *,
        strict_input_only: bool = True,
    ) -> tuple[np.ndarray, TransformDiagnostics]:
        """Deterministically transform a single dict into a 1D vector + support audit."""
        mat, diags = self.transform_batch([record], strict_input_only=strict_input_only)
        return mat[0], diags[0]

    def transform_batch(
        self,
        records: list[dict[str, Any]],
        *,
        strict_input_only: bool = True,
    ) -> tuple[np.ndarray, list[TransformDiagnostics]]:
        """Transform N records consistently without batch-size or order dependence."""
        n = len(records)
        d = len(self.feature_names)
        out = np.zeros((n, d), dtype=np.float64)
        diags: list[TransformDiagnostics] = []
        if n == 0:
            return out, diags

        top_states_set = set(self.metadata.categorical_vocabularies["resolved_state"]) - {
            "__OTHER_STATE__",
            "__MISSING__",
            "__UNKNOWN__",
        }
        num_idx = self._num_feature_index

        def _set_cat(r_idx: int, col_name: str, norm_val: str) -> bool:
            col_indices = self._cat_feature_index[col_name]
            if norm_val in col_indices:
                out[r_idx, col_indices[norm_val]] = 1.0
                return False
            out[r_idx, col_indices["__UNKNOWN__"]] = 1.0
            return True

        for row_i, raw in enumerate(records):
            if strict_input_only:
                _validate_record_strict(raw, mode=self.mode, allow_excluded_metadata=True)
            unknown_fields: list[str] = []
            unsupported_reasons: list[str] = []

            for req_cat in ("domain_id", "workspace_id", "category_id"):
                val_raw = raw.get(req_cat)
                norm = str(val_raw).strip().upper() if val_raw is not None else "__UNKNOWN__"
                if _set_cat(row_i, req_cat, norm):
                    unknown_fields.append(req_cat)
                    unsupported_reasons.append(f"UNKNOWN_{req_cat.upper()}:{norm}")

            dom_s = str(raw.get("domain_id", "")).strip()
            cat_s = str(raw.get("category_id", "")).strip()
            ws_s = str(raw.get("workspace_id", "")).strip()
            sub_raw = raw.get("sub_cohort_tag")
            try:
                tax_mapped = map_canonical_taxonomy(
                    raw_domain_id=dom_s,
                    category_id=cat_s,
                    raw_workspace_id=ws_s or None,
                    sub_cohort_tag=str(sub_raw) if sub_raw is not None else None,
                )
                if tax_mapped.is_restricted:
                    unsupported_reasons.append(
                        f"SAFEGUARDING_UNVALIDATED_PENDING_T11:{tax_mapped.domain_id}"
                    )
            except TaxonomyMappingError:
                unsupported_reasons.append("INVALID_TAXONOMY_COMBINATION")

            if sub_raw is None or str(sub_raw).strip() == "":
                _set_cat(row_i, "sub_cohort_tag", "__MISSING__")
                sub_missing = 1.0
            else:
                sub_missing = 0.0
                if _set_cat(row_i, "sub_cohort_tag", str(sub_raw).strip().upper()):
                    unknown_fields.append("sub_cohort_tag")

            sev_raw = raw.get("severity_tier")
            sev_norm = str(sev_raw).strip().upper() if sev_raw is not None else "__UNKNOWN__"
            if _set_cat(row_i, "severity_tier", sev_norm):
                unknown_fields.append("severity_tier")

            tier_raw = raw.get("jurisdiction_tier")
            tier_norm = (
                str(tier_raw).strip().upper() if tier_raw is not None else "__UNKNOWN__"
            )
            if _set_cat(row_i, "jurisdiction_tier", tier_norm):
                unknown_fields.append("jurisdiction_tier")

            st_raw = raw.get("resolved_state")
            if st_raw is None or str(st_raw).strip() == "":
                _set_cat(row_i, "resolved_state", "__MISSING__")
                state_missing = 1.0
            else:
                state_missing = 0.0
                st_clean = str(st_raw).strip()
                if st_clean in top_states_set:
                    _set_cat(row_i, "resolved_state", st_clean)
                else:
                    _set_cat(row_i, "resolved_state", "__OTHER_STATE__")
                    unknown_fields.append("resolved_state_low_freq_or_unseen")

            pb_raw = raw.get("prior_resolution_basis")
            pb_norm = str(pb_raw).strip().upper() if pb_raw is not None else "__UNKNOWN__"
            if _set_cat(row_i, "prior_resolution_basis", pb_norm):
                unknown_fields.append("prior_resolution_basis")

            ch_norm = _normalize_channel(raw.get("intake_channel"))
            if (
                _set_cat(row_i, "intake_channel", ch_norm) or ch_norm == "__UNKNOWN__"
            ) and "intake_channel" not in unknown_fields:
                unknown_fields.append("intake_channel")

            out[row_i, num_idx["sub_cohort_tag_is_missing"]] = sub_missing
            out[row_i, num_idx["resolved_state_is_missing"]] = state_missing
            out[row_i, num_idx["severity_is_unknown"]] = (
                1.0 if sev_norm in {"UNKNOWN", "__UNKNOWN__"} else 0.0
            )
            out[row_i, num_idx["has_initial_evidence"]] = _validate_bool(
                raw.get("has_initial_evidence"), "has_initial_evidence"
            )

            pol_raw = raw.get("police_pendency_prior_pct")
            pol_z, pol_miss = _transform_pct(
                pol_raw,
                "police_pendency_prior_pct",
                self.metadata.numeric_stats["police_pendency_prior_pct"],
            )
            out[row_i, num_idx["police_pendency_prior_z"]] = pol_z
            out[row_i, num_idx["police_pendency_prior_is_missing"]] = pol_miss

            rec_raw = raw.get("recovery_rate_prior_pct")
            rec_z, rec_miss = _transform_pct(
                rec_raw,
                "recovery_rate_prior_pct",
                self.metadata.numeric_stats["recovery_rate_prior_pct"],
            )
            out[row_i, num_idx["recovery_rate_prior_z"]] = rec_z
            out[row_i, num_idx["recovery_rate_prior_is_missing"]] = rec_miss

            if self.mode == "checkpoint":
                elap = _validate_positive_finite(
                    raw.get("elapsed_at_observation_hours"), "elapsed_at_observation_hours"
                )
                stg = _validate_non_neg_int(
                    raw.get("stage_count_at_observation"),
                    "stage_count_at_observation",
                    min_val=1,
                )
                evid_supp = _validate_bool(
                    raw.get("evidence_supplemented_by_t0"), "evidence_supplemented_by_t0"
                )
                clar_cnt = _validate_non_neg_int(
                    raw.get("clarifications_requested_by_t0"),
                    "clarifications_requested_by_t0",
                    min_val=0,
                )
                out[row_i, num_idx["elapsed_log1p_z"]] = _apply_z(
                    math.log1p(elap), self.metadata.numeric_stats["elapsed_log1p"]
                )
                out[row_i, num_idx["stage_count_z"]] = _apply_z(
                    float(stg), self.metadata.numeric_stats["stage_count"]
                )
                out[row_i, num_idx["evidence_supplemented_by_t0"]] = evid_supp
                out[row_i, num_idx["clarifications_count_z"]] = _apply_z(
                    float(clar_cnt), self.metadata.numeric_stats["clarifications_count"]
                )
                out[row_i, num_idx["clarifications_has_any"]] = 1.0 if clar_cnt > 0 else 0.0

            diags.append(
                TransformDiagnostics(
                    feature_transform_valid=True,
                    is_supported_for_prediction=len(unsupported_reasons) == 0,
                    unknown_categorical_fields=tuple(unknown_fields),
                    unsupported_reasons=tuple(unsupported_reasons),
                )
            )

        if not np.all(np.isfinite(out)):
            raise FeatureValidationError("Non-finite transformed runtime features detected.")
        return out, diags

    def ablation_indices(self, ablation: AblationNameLiteral) -> tuple[int, ...]:
        """Return exact column indices matching sensitivity/ablation specifications."""
        if ablation == "full":
            return tuple(range(len(self.feature_names)))
        if ablation == "no_geography":
            drop_pfx = ("jurisdiction_tier__", "resolved_state__", "prior_resolution_basis__")
            drop_exact = {"resolved_state_is_missing"}
            return tuple(
                i
                for i, name in enumerate(self.feature_names)
                if not name.startswith(drop_pfx) and name not in drop_exact
            )
        if ablation == "no_severity":
            return tuple(
                i
                for i, name in enumerate(self.feature_names)
                if not name.startswith("severity_tier__") and name != "severity_is_unknown"
            )
        if ablation == "no_pendency_priors":
            drop_pfx = (
                "police_pendency_prior_",
                "recovery_rate_prior_",
                "prior_resolution_basis__",
            )
            return tuple(
                i for i, name in enumerate(self.feature_names) if not name.startswith(drop_pfx)
            )
        keep_pfx = ("domain_id__", "workspace_id__", "category_id__", "sub_cohort_tag__")
        keep_exact = {"sub_cohort_tag_is_missing", "elapsed_log1p_z"}
        return tuple(
            i
            for i, name in enumerate(self.feature_names)
            if name.startswith(keep_pfx) or name in keep_exact
        )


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
    raise RuntimeStratumError("Missing GLOBAL_SUPPORTED fallback stratum curve.")
