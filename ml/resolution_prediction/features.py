from __future__ import annotations

import hashlib
import importlib.metadata
import json
import math
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from ml.resolution_prediction.data_registry import assert_dataset_eligible
from ml.resolution_prediction.leakage import (
    FORBIDDEN_TRAINING_FEATURE_NAMES,
    LeakageViolationError,
    assert_clean_feature_columns,
)
from ml.resolution_prediction.preprocessing import (
    CHECKPOINT_FEATURE_COLUMNS,
    TrainOnlyCensoringCurve,
    fit_train_only_censoring_km,
)
from ml.resolution_prediction.sla_targets import evaluate_sla_status
from ml.resolution_prediction.taxonomy import TaxonomyMappingError, map_canonical_taxonomy
from pydantic import BaseModel, ConfigDict, Field

TRANSFORMER_VERSION = "2.1.0-t05"
FEATURE_SCHEMA_VERSION = "2.1.0-t05"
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

CHECKPOINT_RESIDUAL_HORIZONS_HOURS: tuple[float, ...] = (24.0, 72.0, 168.0, 720.0)


class FeatureValidationError(ValueError):
    """Raised on malformed, non-finite, negative, or schema-incompatible inputs."""


class IncompatibleTransformerError(ValueError):
    """Raised when loading serialized transformer metadata of an incompatible version."""


class FeatureRegistryEntry(BaseModel):
    """Auditable documentation & governance metadata for each candidate raw snapshot column."""

    model_config = ConfigDict(extra="forbid")

    name: str
    dtype: str
    source: str
    modes: tuple[PredictionModeLiteral, ...]
    availability_timestamp: str
    decision: Literal["INCLUDED", "EXCLUDED"]
    transformation: str
    missing_handling: str
    justification: str
    leakage_or_bias_risk: str
    operational_availability: str


def build_feature_registry() -> list[FeatureRegistryEntry]:
    """Return the complete audited 21-column T05 candidate feature registry."""
    return [
        FeatureRegistryEntry(
            name="domain_id",
            dtype="categorical[str]",
            source="Grievance.domain_id (canonical taxonomy)",
            modes=("intake", "checkpoint"),
            availability_timestamp="registered_at (t0=0)",
            decision="INCLUDED",
            transformation="TRAIN-fitted non-ordinal OHE + __UNKNOWN__",
            missing_handling="Explicit __UNKNOWN__ bucket + unsupported domain flag",
            justification="Primary statutory/operational investigation heterogeneity factor.",
            leakage_or_bias_risk="Low if aligned to frozen v1.0.0 taxonomy.",
            operational_availability="AVAILABLE (GrievanceModel.domain_id)",
        ),
        FeatureRegistryEntry(
            name="workspace_id",
            dtype="categorical[str]",
            source="Grievance.workspace_id (queue routing)",
            modes=("intake", "checkpoint"),
            availability_timestamp="registered_at (t0=0)",
            decision="INCLUDED",
            transformation="TRAIN-fitted non-ordinal OHE + __UNKNOWN__",
            missing_handling="Explicit __UNKNOWN__ bucket",
            justification="Distinguishes CYBERCRIME_WORKSPACE vs SENSITIVE_CONTENT_REVIEW.",
            leakage_or_bias_risk="Queue routing determined at intake.",
            operational_availability="AVAILABLE (GrievanceModel.workspace_id)",
        ),
        FeatureRegistryEntry(
            name="category_id",
            dtype="categorical[str]",
            source="Grievance.category_id",
            modes=("intake", "checkpoint"),
            availability_timestamp="registered_at (t0=0)",
            decision="INCLUDED",
            transformation="TRAIN-fitted non-ordinal OHE + __UNKNOWN__",
            missing_handling="Explicit __UNKNOWN__ bucket + unsupported category flag",
            justification="Captures financial fraud vs identity theft vs POCSO CSAM.",
            leakage_or_bias_risk="Must originate from intake/classifier prior to closure.",
            operational_availability="AVAILABLE (GrievanceModel.category_id)",
        ),
        FeatureRegistryEntry(
            name="sub_cohort_tag",
            dtype="nullable categorical[str]",
            source="Classifier/taxonomy mapping (SENIOR_CITIZENS / STANDARD)",
            modes=("intake", "checkpoint"),
            availability_timestamp="registered_at (t0=0)",
            decision="INCLUDED",
            transformation=(
                "OHE {SENIOR_CITIZENS, STANDARD, __MISSING__, __UNKNOWN__} + flag"
            ),
            missing_handling="Explicit sub_cohort_tag_is_missing binary indicator",
            justification="Separates MWPSC tribunal petitions inside GENERAL_GRIEVANCES.",
            leakage_or_bias_risk="Null on non-general domains (structural missingness).",
            operational_availability="REQUIRES_ADAPTER (derive from taxonomy/category config)",
        ),
        FeatureRegistryEntry(
            name="severity_tier",
            dtype="categorical[str]",
            source="Grievance.severity",
            modes=("intake", "checkpoint"),
            availability_timestamp="registered_at (t0=0)",
            decision="INCLUDED",
            transformation=(
                "Non-ordinal OHE {LOW, MEDIUM, HIGH, CRITICAL, UNKNOWN, __UNKNOWN__}"
            ),
            missing_handling="Mapped cleanly to UNKNOWN + severity_is_unknown indicator",
            justification="Avoids imposing arbitrary linear spacing across priority levels.",
            leakage_or_bias_risk="Sensitivity ablation mask 'no_severity' provided.",
            operational_availability="AVAILABLE (GrievanceModel.severity)",
        ),
        FeatureRegistryEntry(
            name="jurisdiction_tier",
            dtype="categorical[str]",
            source="CaseLocationRecord.jurisdiction_type / adapter",
            modes=("intake", "checkpoint"),
            availability_timestamp="registered_at (t0=0)",
            decision="INCLUDED",
            transformation="Non-ordinal OHE {METRO_CITY, STATE_UT, __UNKNOWN__}",
            missing_handling="Mapped to __UNKNOWN__",
            justification="NCRB pendency tables split cleanly by METRO_CITY vs STATE_UT.",
            leakage_or_bias_risk="None when resolved before triage outcome.",
            operational_availability="REQUIRES_ADAPTER (CaseLocationRecord.jurisdiction_type)",
        ),
        FeatureRegistryEntry(
            name="resolved_state",
            dtype="nullable categorical[str]",
            source="CaseLocationRecord.state_or_ut / taxonomy normalizer",
            modes=("intake", "checkpoint"),
            availability_timestamp="registered_at (t0=0)",
            decision="INCLUDED",
            transformation=(
                "Frequency-capped TRAIN top-12 states + __OTHER_STATE__ + __MISSING__"
            ),
            missing_handling="Explicit resolved_state_is_missing indicator",
            justification="Stabilizes geo dimension while preventing city OHE sparsity.",
            leakage_or_bias_risk="Sensitivity mask 'no_geography' audits regional shortcut.",
            operational_availability="AVAILABLE_WITH_ADAPTER (CaseLocationRecord.state_or_ut)",
        ),
        FeatureRegistryEntry(
            name="prior_resolution_basis",
            dtype="categorical[str]",
            source="VersionedBenchmarkRegistry.resolve_location_and_priors",
            modes=("intake", "checkpoint"),
            availability_timestamp="registered_at (t0=0)",
            decision="INCLUDED",
            transformation=(
                "OHE {EXACT_CITY, EXACT_STATE, TIER_AGGREGATE_FALLBACK, MISSING, __UNKNOWN__}"
            ),
            missing_handling="Explicit __UNKNOWN__ bucket",
            justification="Flags exact city vs fallback prior reliability for estimators.",
            leakage_or_bias_risk="Server-side static prior lookup only.",
            operational_availability=(
                "REQUIRES_SERVER_LOOKUP (taxonomy.resolve_location_and_priors)"
            ),
        ),
        FeatureRegistryEntry(
            name="intake_channel",
            dtype="categorical[str]",
            source="Grievance.intake_channel",
            modes=("intake", "checkpoint"),
            availability_timestamp="registered_at (t0=0)",
            decision="INCLUDED",
            transformation="Canonical alias normalization + TRAIN OHE + __UNKNOWN__",
            missing_handling="Unknown channel strings preserved cleanly in __UNKNOWN__",
            justification="Helpline 1930/112 vs portal intakes differ structurally at t=0.",
            leakage_or_bias_risk="Raw string casing variation handled via alias map.",
            operational_availability="AVAILABLE (GrievanceModel.intake_channel normalized)",
        ),
        FeatureRegistryEntry(
            name="has_initial_evidence",
            dtype="bool",
            source="Intake submission attachments at t0=0",
            modes=("intake", "checkpoint"),
            availability_timestamp="registered_at (t0=0)",
            decision="INCLUDED",
            transformation="Binary float 0.0 / 1.0",
            missing_handling="Invalid/None raises validation error in strict numeric mode",
            justification="Initial supporting documents accelerate verification triage.",
            leakage_or_bias_risk="Must reflect t0=0 upload count, NOT mutable current count!",
            operational_availability=(
                "REQUIRES_CAUSAL_QUERY (EvidenceAttachment.created_at <= submitted_at)"
            ),
        ),
        FeatureRegistryEntry(
            name="police_pendency_prior_pct",
            dtype="nullable float [0, 100]",
            source="NCRB 2024 Police Disposal Tables",
            modes=("intake", "checkpoint"),
            availability_timestamp="registered_at (t0=0)",
            decision="INCLUDED",
            transformation="TRAIN z-score (mean-imputed only paired with is_missing=1.0)",
            missing_handling="Explicit police_pendency_prior_is_missing (true for POCSO)",
            justification="Macro policing backlog context without mixing court trial stats.",
            leakage_or_bias_risk=(
                "Sensitivity ablation 'no_pendency_priors' tracks dependence."
            ),
            operational_availability=(
                "REQUIRES_SERVER_LOOKUP (taxonomy.resolve_location_and_priors)"
            ),
        ),
        FeatureRegistryEntry(
            name="recovery_rate_prior_pct",
            dtype="nullable float [0, 100]",
            source="NCRB 2024 Property / Cyber Recovery Tables",
            modes=("intake", "checkpoint"),
            availability_timestamp="registered_at (t0=0)",
            decision="INCLUDED",
            transformation=(
                "TRAIN z-score paired with explicit recovery_rate_prior_is_missing"
            ),
            missing_handling="Explicit missing indicator (null outside Property/Cyber)",
            justification="Domain-specific property/financial recovery macro signal.",
            leakage_or_bias_risk="Null on Women Safety & Child Protection.",
            operational_availability="REQUIRES_SERVER_LOOKUP",
        ),
        FeatureRegistryEntry(
            name="elapsed_at_observation_hours",
            dtype="float > 0",
            source="Prospective observation_at - registered_at",
            modes=("checkpoint",),
            availability_timestamp="observation_at (t0 > 0)",
            decision="INCLUDED",
            transformation="log1p(hours) standardized on TRAIN landmarks",
            missing_handling="Must be finite and strictly > 0.0 in checkpoint mode",
            justification="Conditioning time t0 for residual survival S(t0 + delta | T > t0).",
            leakage_or_bias_risk="Excluded from intake mode (constant 0.0); reject in intake.",
            operational_availability="AVAILABLE (now_utc - GrievanceModel.submitted_at)",
        ),
        FeatureRegistryEntry(
            name="stage_count_at_observation",
            dtype="int >= 1",
            source="GrievanceLifecycleEvent count with occurred_at <= observation_at",
            modes=("checkpoint",),
            availability_timestamp="observation_at (t0 > 0)",
            decision="INCLUDED",
            transformation="TRAIN z-score standardization",
            missing_handling="Validated finite integer >= 1",
            justification="Causal count of observed progression steps completed up to t0.",
            leakage_or_bias_risk="Excluded from intake mode (constant 1); must filter <= t0.",
            operational_availability=(
                "AVAILABLE (COUNT GrievanceLifecycleEvent WHERE occurred_at <= t0)"
            ),
        ),
        FeatureRegistryEntry(
            name="evidence_supplemented_by_t0",
            dtype="bool",
            source="Post-intake EvidenceAttachment count in (0, t0]",
            modes=("checkpoint",),
            availability_timestamp="observation_at (t0 > 0)",
            decision="INCLUDED",
            transformation="Binary float 0.0 / 1.0",
            missing_handling="Coerced strictly from bool",
            justification="Captures post-intake evidence enrichment observed prior to t0.",
            leakage_or_bias_risk="Excluded from intake mode; strictly causal filter <= t0.",
            operational_availability=(
                "REQUIRES_CAUSAL_QUERY (EvidenceAttachment WHERE created_at <= t0)"
            ),
        ),
        FeatureRegistryEntry(
            name="clarifications_requested_by_t0",
            dtype="int >= 0",
            source="Clarification events with occurred_at <= observation_at",
            modes=("checkpoint",),
            availability_timestamp="observation_at (t0 > 0)",
            decision="INCLUDED",
            transformation="TRAIN z-score + clarifications_has_any binary indicator",
            missing_handling="Validated finite integer >= 0",
            justification="Signals citizen follow-up wait cycles already triggered by t0.",
            leakage_or_bias_risk="Excluded from intake mode; strictly causal filter <= t0.",
            operational_availability="AVAILABLE (CaseTimelineEvent WHERE created_at <= t0)",
        ),
        # --- 5 Governance / Metadata / Incompatible / High-Cardinality Exclusions ---
        FeatureRegistryEntry(
            name="snapshot_index",
            dtype="int (0 or 1)",
            source="Snapshot row metadata",
            modes=(),
            availability_timestamp="observation_at",
            decision="EXCLUDED",
            transformation="Dropped by LifecycleFeatureTransformer",
            missing_handling="Ignored if present on input record",
            justification="Pure mode metadata (intake=0, checkpoint=1); separate modes.",
            leakage_or_bias_risk="Constant zero-variance column inside each mode.",
            operational_availability="N/A (orchestrator mode selection)",
        ),
        FeatureRegistryEntry(
            name="has_conditional_mid_lifecycle_features",
            dtype="bool",
            source="FeatureAvailabilityFlags",
            modes=(),
            availability_timestamp="observation_at",
            decision="EXCLUDED",
            transformation="Dropped by LifecycleFeatureTransformer",
            missing_handling="Ignored if present on input record",
            justification="Mode availability flag metadata rather than domain covariate.",
            leakage_or_bias_risk="Constant within each separate mode contract.",
            operational_availability="N/A",
        ),
        FeatureRegistryEntry(
            name="is_restricted",
            dtype="bool",
            source="Grievance.is_restricted (RBAC / queue visibility)",
            modes=(),
            availability_timestamp="registered_at",
            decision="EXCLUDED",
            transformation="Dropped by LifecycleFeatureTransformer",
            missing_handling="Ignored if present on input record",
            justification="Access-control RBAC metadata; redundant with domain/workspace.",
            leakage_or_bias_risk="Excluding RBAC attributes avoids policy/permission drift.",
            operational_availability="AVAILABLE (access control only — do not feed model)",
        ),
        FeatureRegistryEntry(
            name="court_pendency_prior_pct",
            dtype="nullable float [0, 100]",
            source="NCRB Table 4A.61 Judicial Court Disposal",
            modes=(),
            availability_timestamp="registered_at",
            decision="EXCLUDED",
            transformation="Dropped from police/grievance prediction feature vectors",
            missing_handling="Ignored if present on input record",
            justification="Judicial trial delays, NOT grievance/police disposal times.",
            leakage_or_bias_risk="Mixing court backlog causes conceptual target mismatch.",
            operational_availability="EXCLUDED_BY_DESIGN",
        ),
        FeatureRegistryEntry(
            name="normalized_location_key",
            dtype="str",
            source="Raw city/district/state key",
            modes=(),
            availability_timestamp="registered_at",
            decision="EXCLUDED",
            transformation="Replaced by jurisdiction_tier + capped state + prior_basis",
            missing_handling="Ignored if present on input record",
            justification="Prevents high-cardinality city OHE overfitting & instability.",
            leakage_or_bias_risk="High cardinality memorization risk across rare cities.",
            operational_availability="Mapped upstream before transformer",
        ),
    ]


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


class LifecycleFeatureTransformer:
    """Shared deterministic TRAIN-fitted transformer for batch & online inference."""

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
        self.feature_names: tuple[str, ...] = tuple(metadata.output_feature_names)
        self._vocab_index: dict[str, dict[str, int]] = {
            col: {cat: idx for idx, cat in enumerate(cats)}
            for col, cats in metadata.categorical_vocabularies.items()
        }

    @classmethod
    def fit(
        cls,
        train_records: list[dict[str, Any]],
        *,
        mode: PredictionModeLiteral,
        source_dataset_hash: str,
        config_hash: str,
        provenance: dict[str, Any],
        top_state_cap: int = 12,
    ) -> LifecycleFeatureTransformer:
        """Fit vocabularies & numeric standardization strictly on TRAIN split records."""
        if not train_records:
            raise FeatureValidationError(
                "Cannot fit LifecycleFeatureTransformer on empty TRAIN set."
            )
        for idx, rec in enumerate(train_records):
            if "split" in rec and rec["split"] != "TRAIN":
                raise LeakageViolationError(
                    f"Non-TRAIN row ('{rec['split']}' at index {idx}) cannot enter .fit()!"
                )
            _validate_record_strict(rec, mode=mode, allow_excluded_metadata=True)

        clean_rows = [extract_raw_mode_inputs(r, mode=mode) for r in train_records]
        n = len(clean_rows)

        # Categorical vocabularies built deterministically from sorted TRAIN values
        cat_vocabs: dict[str, list[str]] = {}
        for col in ("domain_id", "workspace_id", "category_id"):
            seen = sorted({str(r[col]).strip().upper() for r in clean_rows})
            cat_vocabs[col] = seen + ["__UNKNOWN__"]

        cat_vocabs["sub_cohort_tag"] = [
            "SENIOR_CITIZENS",
            "STANDARD",
            "__MISSING__",
            "__UNKNOWN__",
        ]
        cat_vocabs["severity_tier"] = [
            "LOW",
            "MEDIUM",
            "HIGH",
            "CRITICAL",
            "UNKNOWN",
            "__UNKNOWN__",
        ]
        cat_vocabs["jurisdiction_tier"] = ["METRO_CITY", "STATE_UT", "__UNKNOWN__"]
        cat_vocabs["prior_resolution_basis"] = [
            "EXACT_CITY",
            "EXACT_STATE",
            "TIER_AGGREGATE_FALLBACK",
            "MISSING",
            "__UNKNOWN__",
        ]

        chan_seen = sorted({_normalize_channel(r["intake_channel"]) for r in clean_rows})
        if "__UNKNOWN__" not in chan_seen:
            chan_seen.append("__UNKNOWN__")
        cat_vocabs["intake_channel"] = chan_seen

        # Cap high-cardinality state labels to top_k TRAIN states (tie-broken by name)
        state_counts = Counter(
            str(r["resolved_state"]).strip()
            for r in clean_rows
            if r["resolved_state"] is not None and str(r["resolved_state"]).strip()
        )
        top_states = [
            st
            for st, _ in sorted(state_counts.items(), key=lambda kv: (-kv[1], kv[0]))[
                :top_state_cap
            ]
        ]
        cat_vocabs["resolved_state"] = sorted(top_states) + [
            "__OTHER_STATE__",
            "__MISSING__",
            "__UNKNOWN__",
        ]

        # Numeric TRAIN statistics (only non-missing values enter mean/std)
        numeric_stats: dict[str, dict[str, float]] = {}
        for col in ("police_pendency_prior_pct", "recovery_rate_prior_pct"):
            vals = [float(r[col]) for r in clean_rows if r[col] is not None]
            numeric_stats[col] = _fit_mean_std(vals)

        if mode == "checkpoint":
            elap_logs = [
                math.log1p(float(r["elapsed_at_observation_hours"])) for r in clean_rows
            ]
            stg_vals = [float(r["stage_count_at_observation"]) for r in clean_rows]
            clar_vals = [float(r["clarifications_requested_by_t0"]) for r in clean_rows]
            numeric_stats["elapsed_log1p"] = _fit_mean_std(elap_logs)
            numeric_stats["stage_count"] = _fit_mean_std(stg_vals)
            numeric_stats["clarifications_count"] = _fit_mean_std(clar_vals)

        output_names = _build_output_feature_names(mode=mode, cat_vocabs=cat_vocabs)
        assert_clean_feature_columns(output_names)
        if any(f in EXCLUDED_GOVERNANCE_AND_METADATA_FIELDS for f in output_names):
            raise LeakageViolationError(
                "Excluded governance metadata appeared in output features."
            )

        dep_versions: dict[str, str] = {}
        for pkg in ("numpy", "pyarrow", "pydantic"):
            try:
                dep_versions[pkg] = importlib.metadata.version(pkg)
            except importlib.metadata.PackageNotFoundError:
                dep_versions[pkg] = "unknown"

        selected = (
            list(SELECTED_CHECKPOINT_INPUT_FIELDS)
            if mode == "checkpoint"
            else list(SELECTED_INTAKE_INPUT_FIELDS)
        )
        excluded = sorted(set(CHECKPOINT_FEATURE_COLUMNS) - set(selected))
        base_meta = SerializedTransformerMetadata(
            mode=mode,
            source_dataset_hash=source_dataset_hash,
            config_hash=config_hash,
            train_row_count=n,
            top_state_cap=top_state_cap,
            categorical_vocabularies=cat_vocabs,
            numeric_stats=numeric_stats,
            output_feature_names=output_names,
            selected_raw_fields=selected,
            excluded_fields=excluded,
            dependency_versions=dep_versions,
            provenance=provenance,
        )
        digest = _compute_metadata_sha256(base_meta)
        signed_meta = base_meta.model_copy(update={"metadata_sha256": digest})
        return cls(signed_meta)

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

        col_offsets: dict[str, int] = {}
        cursor = 0
        for col, cats in self.metadata.categorical_vocabularies.items():
            col_offsets[col] = cursor
            cursor += len(cats)
        num_start = cursor

        top_states_set = set(self.metadata.categorical_vocabularies["resolved_state"]) - {
            "__OTHER_STATE__",
            "__MISSING__",
            "__UNKNOWN__",
        }

        def _set_cat(r_idx: int, col_name: str, norm_val: str) -> bool:
            vocab = self._vocab_index[col_name]
            if norm_val in vocab:
                out[r_idx, col_offsets[col_name] + vocab[norm_val]] = 1.0
                return False
            out[r_idx, col_offsets[col_name] + vocab["__UNKNOWN__"]] = 1.0
            return True

        for row_i, raw in enumerate(records):
            if strict_input_only:
                _validate_record_strict(raw, mode=self.mode, allow_excluded_metadata=True)
            unknown_fields: list[str] = []
            unsupported_reasons: list[str] = []

            # Required canonical categoricals
            for req_cat in ("domain_id", "workspace_id", "category_id"):
                val_raw = raw.get(req_cat)
                norm = str(val_raw).strip().upper() if val_raw is not None else "__UNKNOWN__"
                if _set_cat(row_i, req_cat, norm):
                    unknown_fields.append(req_cat)
                    unsupported_reasons.append(f"UNKNOWN_{req_cat.upper()}:{norm}")

            # Verify valid canonical taxonomy combination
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

            # Nullable sub_cohort_tag
            if sub_raw is None or str(sub_raw).strip() == "":
                _set_cat(row_i, "sub_cohort_tag", "__MISSING__")
                sub_missing = 1.0
            else:
                sub_missing = 0.0
                if _set_cat(row_i, "sub_cohort_tag", str(sub_raw).strip().upper()):
                    unknown_fields.append("sub_cohort_tag")

            # Severity
            sev_raw = raw.get("severity_tier")
            sev_norm = str(sev_raw).strip().upper() if sev_raw is not None else "__UNKNOWN__"
            if _set_cat(row_i, "severity_tier", sev_norm):
                unknown_fields.append("severity_tier")

            # Jurisdiction tier
            tier_raw = raw.get("jurisdiction_tier")
            tier_norm = (
                str(tier_raw).strip().upper() if tier_raw is not None else "__UNKNOWN__"
            )
            if _set_cat(row_i, "jurisdiction_tier", tier_norm):
                unknown_fields.append("jurisdiction_tier")

            # High-cardinality protected resolved_state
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

            # Prior basis
            pb_raw = raw.get("prior_resolution_basis")
            pb_norm = str(pb_raw).strip().upper() if pb_raw is not None else "__UNKNOWN__"
            if _set_cat(row_i, "prior_resolution_basis", pb_norm):
                unknown_fields.append("prior_resolution_basis")

            # Intake channel
            ch_norm = _normalize_channel(raw.get("intake_channel"))
            if (
                _set_cat(row_i, "intake_channel", ch_norm) or ch_norm == "__UNKNOWN__"
            ) and "intake_channel" not in unknown_fields:
                unknown_fields.append("intake_channel")

            # Numeric & binary indicators aligned strictly to _build_output_feature_names()
            idx = num_start
            out[row_i, idx] = sub_missing
            idx += 1
            out[row_i, idx] = state_missing
            idx += 1
            out[row_i, idx] = 1.0 if sev_norm in {"UNKNOWN", "__UNKNOWN__"} else 0.0
            idx += 1
            out[row_i, idx] = _validate_bool(
                raw.get("has_initial_evidence"), "has_initial_evidence"
            )
            idx += 1

            pol_raw = raw.get("police_pendency_prior_pct")
            pol_z, pol_miss = _transform_pct(
                pol_raw,
                "police_pendency_prior_pct",
                self.metadata.numeric_stats["police_pendency_prior_pct"],
            )
            out[row_i, idx] = pol_z
            idx += 1
            out[row_i, idx] = pol_miss
            idx += 1

            rec_raw = raw.get("recovery_rate_prior_pct")
            rec_z, rec_miss = _transform_pct(
                rec_raw,
                "recovery_rate_prior_pct",
                self.metadata.numeric_stats["recovery_rate_prior_pct"],
            )
            out[row_i, idx] = rec_z
            idx += 1
            out[row_i, idx] = rec_miss
            idx += 1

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
                out[row_i, idx] = _apply_z(
                    math.log1p(elap), self.metadata.numeric_stats["elapsed_log1p"]
                )
                idx += 1
                out[row_i, idx] = _apply_z(
                    float(stg), self.metadata.numeric_stats["stage_count"]
                )
                idx += 1
                out[row_i, idx] = evid_supp
                idx += 1
                out[row_i, idx] = _apply_z(
                    float(clar_cnt), self.metadata.numeric_stats["clarifications_count"]
                )
                idx += 1
                out[row_i, idx] = 1.0 if clar_cnt > 0 else 0.0
                idx += 1

            assert idx == d
            diags.append(
                TransformDiagnostics(
                    feature_transform_valid=True,
                    is_supported_for_prediction=len(unsupported_reasons) == 0,
                    unknown_categorical_fields=tuple(unknown_fields),
                    unsupported_reasons=tuple(unsupported_reasons),
                )
            )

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
        # minimal_taxonomy_only
        keep_pfx = ("domain_id__", "workspace_id__", "category_id__", "sub_cohort_tag__")
        keep_exact = {"sub_cohort_tag_is_missing", "elapsed_log1p_z"}
        return tuple(
            i
            for i, name in enumerate(self.feature_names)
            if name.startswith(keep_pfx) or name in keep_exact
        )

    def save_json(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.metadata.model_dump_json(indent=2) + "\n", encoding="utf-8")
        return path

    @classmethod
    def load_json(cls, path: Path) -> LifecycleFeatureTransformer:
        raw = json.loads(path.read_text(encoding="utf-8"))
        t_ver = raw.get("transformer_version")
        s_ver = raw.get("feature_schema_version")
        if t_ver != TRANSFORMER_VERSION or s_ver != FEATURE_SCHEMA_VERSION:
            raise IncompatibleTransformerError(
                f"Incompatible transformer/schema version ({t_ver}, {s_ver}); "
                f"expected ({TRANSFORMER_VERSION}, {FEATURE_SCHEMA_VERSION})."
            )
        meta = SerializedTransformerMetadata.model_validate(raw)
        expected_digest = _compute_metadata_sha256(
            meta.model_copy(update={"metadata_sha256": ""})
        )
        if meta.metadata_sha256 != expected_digest:
            raise IncompatibleTransformerError(
                "Transformer metadata SHA-256 verification failed."
            )
        return cls(meta)


def extract_raw_mode_inputs(
    record: dict[str, Any], mode: PredictionModeLiteral
) -> dict[str, Any]:
    """Extract only allowed candidate raw input columns for the prediction mode."""
    allowed_cols = (
        SELECTED_CHECKPOINT_INPUT_FIELDS
        if mode == "checkpoint"
        else SELECTED_INTAKE_INPUT_FIELDS
    )
    return {col: record.get(col) for col in allowed_cols if col in record}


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


def _fit_mean_std(vals: list[float]) -> dict[str, float]:
    if not vals:
        return {"mean": 0.0, "std": 1.0, "count": 0.0}
    arr = np.asarray(vals, dtype=np.float64)
    if not np.all(np.isfinite(arr)):
        raise FeatureValidationError(
            "Non-finite value encountered while fitting TRAIN numeric stats."
        )
    std = float(np.std(arr))
    return {
        "mean": round(float(np.mean(arr)), 10),
        "std": round(std if std > 1e-8 else 1.0, 10),
        "count": float(len(vals)),
    }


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


def _build_output_feature_names(
    *, mode: PredictionModeLiteral, cat_vocabs: dict[str, list[str]]
) -> list[str]:
    names: list[str] = []
    for col, cats in cat_vocabs.items():
        for cat in cats:
            names.append(f"{col}__{cat}")
    names.extend(
        [
            "sub_cohort_tag_is_missing",
            "resolved_state_is_missing",
            "severity_is_unknown",
            "has_initial_evidence",
            "police_pendency_prior_z",
            "police_pendency_prior_is_missing",
            "recovery_rate_prior_z",
            "recovery_rate_prior_is_missing",
        ]
    )
    if mode == "checkpoint":
        names.extend(
            [
                "elapsed_log1p_z",
                "stage_count_z",
                "evidence_supplemented_by_t0",
                "clarifications_count_z",
                "clarifications_has_any",
            ]
        )
    return names


def _compute_metadata_sha256(meta: SerializedTransformerMetadata) -> str:
    payload = meta.model_dump(mode="json")
    payload.pop("metadata_sha256", None)
    canon = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_and_export_feature_matrices(
    *,
    v2_1_root_dir: Path,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    """Fit TRAIN-only intake & checkpoint transformers and build split matrices."""
    base_dir = v2_1_root_dir / "baseline"
    manifest = json.loads((base_dir / "dataset_manifest.json").read_text(encoding="utf-8"))
    prov = manifest["provenance"]
    assert_dataset_eligible(
        "CIPHER_SYNTHETIC_V2",
        "SYNTHETIC_EXPERIMENTAL_TRAINING",
        is_demo_or_synthetic_row=True,
    )

    cases = pq.read_table(base_dir / "baseline_cases.parquet").to_pylist()
    intakes = pq.read_table(base_dir / "intake_snapshots.parquet").to_pylist()
    checkpoints = pq.read_table(base_dir / "checkpoint_snapshots.parquet").to_pylist()
    intake_targets_all = pq.read_table(base_dir / "censor_aware_targets.parquet").to_pylist()

    case_by_id = {r["case_id"]: r for r in cases}
    target_by_id = {r["case_id"]: r for r in intake_targets_all}
    km_train: TrainOnlyCensoringCurve = fit_train_only_censoring_km(cases)

    # Verify exact 1:1 intake join cardinality and zero cross-split leakage
    if len(intakes) != len(cases) or {r["case_id"] for r in intakes} != set(case_by_id):
        raise ValueError("Intake snapshots vs baseline cases cardinality mismatch.")
    if not {r["case_id"] for r in checkpoints}.issubset(set(case_by_id)):
        raise ValueError("Checkpoint snapshot case_id missing from baseline cases.")

    out_root = output_dir or (v2_1_root_dir / "features")
    out_root.mkdir(parents=True, exist_ok=True)
    source_manifest_hash = _sha256_file(base_dir / "dataset_manifest.json")

    # Fit transformers strictly on TRAIN split rows
    train_intakes = [
        extract_raw_mode_inputs(r, "intake") for r in intakes if r["split"] == "TRAIN"
    ]
    train_checkpoints = [
        extract_raw_mode_inputs(r, "checkpoint") for r in checkpoints if r["split"] == "TRAIN"
    ]
    intake_tf = LifecycleFeatureTransformer.fit(
        train_intakes,
        mode="intake",
        source_dataset_hash=source_manifest_hash,
        config_hash=manifest["config_hash"],
        provenance=prov,
    )
    checkpoint_tf = LifecycleFeatureTransformer.fit(
        train_checkpoints,
        mode="checkpoint",
        source_dataset_hash=source_manifest_hash,
        config_hash=manifest["config_hash"],
        provenance=prov,
    )
    intake_tf_path = intake_tf.save_json(out_root / "intake_transformer.json")
    checkpoint_tf_path = checkpoint_tf.save_json(out_root / "checkpoint_transformer.json")

    # Export partition matrices + joined target/grouping tables
    artifacts_meta: dict[str, Any] = {
        "intake_transformer.json": {
            "sha256": _sha256_file(intake_tf_path),
            "size_bytes": intake_tf_path.stat().st_size,
        },
        "checkpoint_transformer.json": {
            "sha256": _sha256_file(checkpoint_tf_path),
            "size_bytes": checkpoint_tf_path.stat().st_size,
        },
    }
    shapes: dict[str, dict[str, list[int]]] = {"intake": {}, "checkpoint": {}}

    for sp in ("TRAIN", "CAL", "VAL", "TEST"):
        sp_lower = sp.lower()
        sp_intakes = [r for r in intakes if r["split"] == sp]
        sp_inputs = [extract_raw_mode_inputs(r, "intake") for r in sp_intakes]
        x_in, diags_in = intake_tf.transform_batch(sp_inputs, strict_input_only=True)
        shapes["intake"][sp] = [int(x_in.shape[0]), int(x_in.shape[1])]

        in_feat_rows: list[dict[str, Any]] = []
        in_targ_rows: list[dict[str, Any]] = []
        for idx_r, snap in enumerate(sp_intakes):
            cid = snap["case_id"]
            if target_by_id[cid]["split"] != sp or case_by_id[cid]["split"] != sp:
                raise LeakageViolationError(f"Split mismatch during intake join for {cid}.")
            frow = {
                "snapshot_id": snap["snapshot_id"],
                "case_id": cid,
                "case_group_id": snap["case_group_id"],
            }
            for col_j, fname in enumerate(intake_tf.feature_names):
                frow[fname] = float(x_in[idx_r, col_j])
            in_feat_rows.append(frow)

            trow = dict(target_by_id[cid])
            trow["snapshot_id"] = snap["snapshot_id"]
            trow["is_supported_for_prediction"] = diags_in[idx_r].is_supported_for_prediction
            trow["unsupported_reasons"] = ",".join(diags_in[idx_r].unsupported_reasons)
            trow["unknown_categorical_fields"] = ",".join(
                diags_in[idx_r].unknown_categorical_fields
            )
            in_targ_rows.append(trow)

        _write_feature_parquet(
            in_feat_rows, out_root / f"intake_{sp_lower}_features.parquet", artifacts_meta
        )
        _write_feature_parquet(
            in_targ_rows, out_root / f"intake_{sp_lower}_targets.parquet", artifacts_meta
        )

        # Checkpoint mode partition (residual outcomes & G(t0+u)/G(t0) landmark weights)
        sp_cps = [r for r in checkpoints if r["split"] == sp]
        sp_cp_inputs = [extract_raw_mode_inputs(r, "checkpoint") for r in sp_cps]
        x_cp, diags_cp = checkpoint_tf.transform_batch(sp_cp_inputs, strict_input_only=True)
        shapes["checkpoint"][sp] = [int(x_cp.shape[0]), int(x_cp.shape[1])]

        cp_feat_rows: list[dict[str, Any]] = []
        cp_targ_rows: list[dict[str, Any]] = []
        for idx_r, snap in enumerate(sp_cps):
            cid = snap["case_id"]
            base_c = case_by_id[cid]
            if base_c["split"] != sp:
                raise LeakageViolationError(
                    f"Split mismatch during checkpoint join for {cid}."
                )
            t0 = float(snap["elapsed_at_observation_hours"])
            dom = str(base_c["domain_id"])
            total_obs = float(base_c["observed_duration_hours"])
            total_cens = float(base_c["censor_time_hours"])
            res_obs = max(0.0, total_obs - t0)
            res_cens = max(0.0, total_cens - t0)
            ev_obs = bool(base_c["event_observed"])
            is_comp = bool(base_c["is_informative_competing_risk"])

            frow = {
                "snapshot_id": snap["snapshot_id"],
                "case_id": cid,
                "case_group_id": snap["case_group_id"],
                "scheduled_landmark_hours": t0,
            }
            for col_j, fname in enumerate(checkpoint_tf.feature_names):
                frow[fname] = float(x_cp[idx_r, col_j])
            cp_feat_rows.append(frow)

            # Landmark-conditional censoring survival G(Y^- | C > t0) = G(Y^-) / G(t0)
            _, g_t0_raw, _ = km_train.eval_left_limit(dom, t0)
            _, g_y_raw, _ = km_train.eval_left_limit(dom, total_obs)
            cond_g_obs = min(
                1.0, max(km_train.g_floor, g_y_raw / max(g_t0_raw, km_train.g_floor))
            )
            cond_event_w = round(1.0 / cond_g_obs, 6) if ev_obs else 0.0

            cp_trow: dict[str, Any] = {
                "snapshot_id": snap["snapshot_id"],
                "case_id": cid,
                "case_group_id": snap["case_group_id"],
                "split": sp,
                "domain_id": dom,
                "scheduled_landmark_hours": t0,
                "observed_residual_hours": round(res_obs, 4),
                "censor_residual_hours": round(res_cens, 4),
                "event_observed": ev_obs,
                "is_informative_competing_risk": is_comp,
                "outcome_type": base_c["outcome_type"],
                "censoring_mechanism": base_c["censoring_mechanism"],
                "landmark_cond_g_hat_obs": round(cond_g_obs, 6),
                "landmark_cond_ipcw_event_weight": cond_event_w,
                "ipcw_estimand_scope": "CONDITIONAL_LANDMARK_RESIDUAL_G_RATIO",
                "is_supported_for_prediction": diags_cp[idx_r].is_supported_for_prediction,
                "unsupported_reasons": ",".join(diags_cp[idx_r].unsupported_reasons),
            }
            for dh in CHECKPOINT_RESIDUAL_HORIZONS_HOURS:
                dh_int = int(dh)
                abs_h = t0 + dh
                h_sup, _, _ = km_train.is_horizon_supported(dom, abs_h)
                sla_res = evaluate_sla_status(
                    target_id=f"RESIDUAL_{dh_int}H",
                    sla_hours=dh,
                    observation_elapsed_hours=res_cens,
                    event_observed=ev_obs,
                    event_elapsed_hours=res_obs if ev_obs else None,
                    is_applicable=True,
                    is_cancelled_or_competing=is_comp,
                    competing_event_elapsed_hours=res_obs if is_comp else None,
                    competing_reason=str(base_c["outcome_type"]) if is_comp else None,
                )
                cp_trow[f"residual_{dh_int}h_horizon_supported"] = h_sup
                cp_trow[f"residual_{dh_int}h_status"] = sla_res.status
                cp_trow[f"residual_{dh_int}h_breach_label"] = sla_res.binary_breach_label
                if not h_sup or sla_res.binary_breach_label is None:
                    cp_trow[f"residual_{dh_int}h_ipcw_weight"] = 0.0
                else:
                    eval_abs = min(total_obs, abs_h)
                    _, g_abs_raw, _ = km_train.eval_left_limit(dom, eval_abs)
                    cond_g_h = min(
                        1.0,
                        max(km_train.g_floor, g_abs_raw / max(g_t0_raw, km_train.g_floor)),
                    )
                    cp_trow[f"residual_{dh_int}h_ipcw_weight"] = round(1.0 / cond_g_h, 6)
            cp_targ_rows.append(cp_trow)

        _write_feature_parquet(
            cp_feat_rows, out_root / f"checkpoint_{sp_lower}_features.parquet", artifacts_meta
        )
        _write_feature_parquet(
            cp_targ_rows, out_root / f"checkpoint_{sp_lower}_targets.parquet", artifacts_meta
        )

    # Parity verification check on sample TRAIN + VAL records (batch vs single & reload)
    val_sample = [
        extract_raw_mode_inputs(r, "intake") for r in intakes if r["split"] == "VAL"
    ][:10]
    sample_batch = train_intakes[:10] + val_sample
    x_batch, _ = intake_tf.transform_batch(sample_batch)
    x_single = np.vstack([intake_tf.transform_single(r)[0] for r in sample_batch])
    max_batch_single_diff = float(np.max(np.abs(x_batch - x_single)))
    reloaded_in = LifecycleFeatureTransformer.load_json(intake_tf_path)
    x_reload, _ = reloaded_in.transform_batch(sample_batch)
    max_reload_diff = float(np.max(np.abs(x_batch - x_reload)))

    ab_list = (
        "full",
        "no_geography",
        "no_severity",
        "no_pendency_priors",
        "minimal_taxonomy_only",
    )
    ablation_dims = {
        ab: len(intake_tf.ablation_indices(ab))  # type: ignore[arg-type]
        for ab in ab_list
    }
    ablation_dims_cp = {
        ab: len(checkpoint_tf.ablation_indices(ab))  # type: ignore[arg-type]
        for ab in ab_list
    }

    feat_manifest = {
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "transformer_version": TRANSFORMER_VERSION,
        "source_dataset_hash": source_manifest_hash,
        "config_hash": manifest["config_hash"],
        "provenance": prov,
        "shapes": shapes,
        "intake_feature_count": len(intake_tf.feature_names),
        "checkpoint_feature_count": len(checkpoint_tf.feature_names),
        "ablation_dimensions": {"intake": ablation_dims, "checkpoint": ablation_dims_cp},
        "parity_checks": {
            "batch_vs_single_max_abs_diff": max_batch_single_diff,
            "json_reload_max_abs_diff": max_reload_diff,
            "within_1e_12_tolerance": max(max_batch_single_diff, max_reload_diff) <= 1e-12,
        },
        "artifacts": artifacts_meta,
    }
    fman_path = out_root / "feature_matrix_manifest.json"
    fman_path.write_text(
        json.dumps(feat_manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return feat_manifest


def _write_feature_parquet(
    rows: list[dict[str, Any]], path: Path, artifacts_meta: dict[str, Any]
) -> None:
    if not rows:
        raise ValueError(f"Empty table cannot be written to {path}.")
    table = pa.Table.from_pylist(rows)
    pq.write_table(table, path, compression="snappy")
    artifacts_meta[path.name] = {
        "row_count": table.num_rows,
        "col_count": table.num_columns,
        "size_bytes": path.stat().st_size,
        "sha256": _sha256_file(path),
    }
