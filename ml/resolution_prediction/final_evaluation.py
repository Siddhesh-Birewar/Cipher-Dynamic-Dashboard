from __future__ import annotations

import hashlib
import json
import math
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow.parquet as pq
from ml.resolution_prediction.applicability import (
    SAFEGUARDING_DOMAINS,
    ApplicabilityInput,
)
from ml.resolution_prediction.baselines import (
    LoadedSplitData,
    _assert_valid_weights_and_durations,
    compute_binary_horizon_metrics,
    compute_ipcw_c_index,
    compute_weighted_auroc,
)
from ml.resolution_prediction.calibration import (
    T10_MIN_CLASS_COUNT,
    T10_MIN_HORIZON_ESS,
    T10_MIN_HORIZON_N,
    LoadedCalData,
    _apply_interval_calibrator,
    _apply_static_conditional_with_calibrator,
    _clean_json_float,
    _compute_static_conditional_raw_survival,
    _compute_weighted_ece_and_reliability,
    _evaluate_interval_coverage_diagnostics,
    _json_dumps_strict,
    _predict_competing_risk_with_calibrator,
    _recover_val_subgroup_labels,
    apply_survival_calibrator,
    verify_and_load_calibrator_bundle,
)
from ml.resolution_prediction.comparison import (
    COMMON_3_HORIZONS,
    COMMON_4_HORIZONS,
    CONTINUOUS_GRID_168,
    CONTINUOUS_GRID_720,
    _cluster_c_index_matrices,
    _conditional_admin_ipcw_weight,
    _evaluate_candidate_predictions,
    _evaluate_track_a_duration,
    _evaluate_tracks_c_d_competing_risk,
    _fit_admin_censoring_km_train_only,
    _prepare_continuous_grid_targets,
    verify_and_load_all_candidates,
)
from ml.resolution_prediction.features import (
    CHECKPOINT_RESIDUAL_HORIZONS_HOURS,
    LifecycleFeatureTransformer,
    _sha256_file,
)
from ml.resolution_prediction.leakage import FORBIDDEN_TRAINING_FEATURE_NAMES
from ml.resolution_prediction.nonlinear import (
    _effective_sample_size,
    compute_horizon_monotonicity_violations,
    compute_integrated_brier_score,
)
from ml.resolution_prediction.preprocessing import (
    CLOSURE_SLA_HORIZONS_HOURS,
    TrainOnlyCensoringCurve,
)
from ml.resolution_prediction.runtime_engine import (
    HybridResolutionEngine,
    OperationalAuthorizationError,
    mint_server_research_authorization,
)
from ml.resolution_prediction.runtime_transforms import PredictionModeLiteral
from ml.resolution_prediction.survival import CAUSE_NAME_TO_CODE

T14_VERSION = "2.1.0-t14"
T14_BOOTSTRAP_SEED = 202614
T14_BOOTSTRAP_DEFAULT_B = 500
HOURS_PER_DAY = 24.0

# Pre-registered SHA-256 locks verified prior to opening sealed TEST (T14 Protocol Sec 1).
PRE_REGISTERED_V2_1_SHA256: dict[str, str] = {
    "baseline/dataset_manifest.json": (
        "0cbe9ddf729adda7f4872fd084a6dd2e308008be5fbe575650528da3cedf6d64"
    ),
    "features/feature_matrix_manifest.json": (
        "fc643b615ec9dfb9ba1768b819d2cd28bf6108b5cd47e2b80d8720faaf460b23"
    ),
    "features/intake_transformer.json": (
        "f87c704e6619e9a97668cdf5ff7261b3c12c90200787336f9beef38d33cc8a01"
    ),
    "features/checkpoint_transformer.json": (
        "2aa3d4915b214c206fc32e5ec1a4b4075ef0c142e52238ea9a62a7a2369af846"
    ),
    "baselines/intake_baselines_v2_1_t06.json": (
        "3c9a5043b757dbb72a381679e12df56fc5b1f42ab8df977616c8f624fda2c2ee"
    ),
    "baselines/checkpoint_baselines_v2_1_t06.json": (
        "e6fe711f52ddf9ebc9c0bdf61d65897d278fa9cadcb61dff3841839b6edfb8c3"
    ),
    "t07_models/t07_model_manifest.json": (
        "f27a36effa06cddb8fa769ceca3f568860b8e4b88140062d97401e8b1251c046"
    ),
    "t08_survival_models/intake_survival_v2_1_t08.json": (
        "5e809a0a8dc7ad140cc0fb82b7819db90da5c380769fdbcb13d3ba21652c5b03"
    ),
    "t08_survival_models/checkpoint_survival_v2_1_t08.json": (
        "f436553fade728b2caa4735b3da83c067465d168190f70b87f3d833f315b0eca"
    ),
    "t10_calibration/calibrator_v2_1_t10.json": (
        "1963460a1d47c453e36473f826e37e4ef77601690879eb12cfef49730e3f0435"
    ),
    "t11_applicability/applicability_policy_v2_1_t11.json": (
        "c9a83cd188f83ad0c42189a120c7fbc56467e9b23b549af7859d68a4b1034b8d"
    ),
    "t12_runtime_bundle/runtime_bundle_v2_1_t12.json": (
        "0308984babf3edaa36b6ecf6476c64012696d422d9b60ea586e8901c22da3cdd"
    ),
}

PRE_REGISTERED_RELEASE_META_SHA256 = (
    "6db2b0f0ce841d3105214cb41fa83226655cc4bcd59aa1b1177475fcef35bf8c"
)

FLAGGED_SLICES_FROM_T10_T11: tuple[tuple[str, str], ...] = (
    ("category_id", "CYBER_HARASSMENT_SOCIAL"),
    ("category_id", "CYBER_IDENTITY_THEFT"),
    ("category_id", "CYBER_SECURITY_ATTACKS"),
    ("category_id", "CYBER_OTHER"),
    ("severity_tier", "CRITICAL"),
    ("prior_availability", "TIER_AGGREGATE_FALLBACK"),
    ("missing_feature_pattern", "ANY_KEY_MISSING"),
)


class SealedTestAuthorizationError(PermissionError):
    """Raised if sealed TEST access is attempted without explicit T14 authorization."""


class SealedTestIntegrityError(ValueError):
    """Raised on artifact hash mismatch, split leakage, schema violations, or drift."""


def _hours_to_days(val: float | None, digits: int = 3) -> float | None:
    if val is None or not math.isfinite(float(val)):
        return None
    return round(float(val) / HOURS_PER_DAY, digits)


def _check_v2_1_pre_registered_hashes(
    v2_1_dir: Path,
    *,
    release_pin_path: Path | None,
) -> dict[str, Any]:
    """Verify every frozen T04-T13 SHA-256 digest before touching any TEST rows."""
    verified: dict[str, dict[str, Any]] = {}
    for rel_path, expected_prefix in PRE_REGISTERED_V2_1_SHA256.items():
        fp = v2_1_dir / rel_path
        if not fp.exists():
            raise SealedTestIntegrityError(f"Missing frozen artifact: {fp}")
        actual = _sha256_file(fp)
        if not actual.startswith(expected_prefix):
            raise SealedTestIntegrityError(
                f"SHA-256 lock mismatch on {rel_path}: "
                f"expected {expected_prefix}, got {actual}"
            )
        verified[rel_path] = {"size_bytes": fp.stat().st_size, "sha256": actual}

    release_path = v2_1_dir / "t13_release" / "trusted_release_v2_1_t13.json"
    if not release_path.exists():
        raise SealedTestIntegrityError(f"Missing T13 release metadata: {release_path}")
    rel_data = json.loads(release_path.read_text(encoding="utf-8"))
    if rel_data.get("release_metadata_sha256") != PRE_REGISTERED_RELEASE_META_SHA256:
        raise SealedTestIntegrityError("T13 trusted_release internal SHA-256 mismatch")
    if release_pin_path is not None and release_pin_path.exists():
        pin_data = json.loads(release_pin_path.read_text(encoding="utf-8"))
        if pin_data.get("release_metadata_sha256") != PRE_REGISTERED_RELEASE_META_SHA256:
            raise SealedTestIntegrityError("Committed scripts release pin SHA-256 mismatch")
    verified["t13_release/trusted_release_v2_1_t13.json"] = {
        "size_bytes": release_path.stat().st_size,
        "sha256": _sha256_file(release_path),
        "release_metadata_sha256": rel_data["release_metadata_sha256"],
    }
    return verified


def _verify_partition_isolation_and_schema(
    *,
    baseline_cases_path: Path,
    features_dir: Path,
    feature_manifest: dict[str, Any],
    dataset_manifest: dict[str, Any],
) -> dict[str, Any]:
    """Verify 0 case_group_id overlap, chronological order, & 0 outcome cols in features."""
    tbl = pq.read_table(
        baseline_cases_path,
        columns=[
            "case_id",
            "case_group_id",
            "split",
            "registered_at",
            "ascertainment_cutoff_at",
            "domain_id",
            "is_synthetic",
            "is_training_eligible_operational",
            "source_id",
            "source_type",
        ],
    )
    splits = tbl["split"].to_pylist()
    case_ids = tbl["case_id"].to_pylist()
    groups = tbl["case_group_id"].to_pylist()
    regs = tbl["registered_at"].to_pylist()
    is_synth = tbl["is_synthetic"].to_pylist()
    op_elig = tbl["is_training_eligible_operational"].to_pylist()
    src_ids = tbl["source_id"].to_pylist()

    groups_by_split: dict[str, set[str]] = {
        "TRAIN": set(),
        "CAL": set(),
        "VAL": set(),
        "TEST": set(),
    }
    cases_by_split: dict[str, set[str]] = {
        "TRAIN": set(),
        "CAL": set(),
        "VAL": set(),
        "TEST": set(),
    }
    reg_bounds: dict[str, list[str]] = {"TRAIN": [], "CAL": [], "VAL": [], "TEST": []}
    test_synth_ok = True
    test_op_false = True
    test_sources: set[str] = set()

    for sp, cid, gid, r_at, syn, ope, src in zip(
        splits, case_ids, groups, regs, is_synth, op_elig, src_ids, strict=True
    ):
        sp_s = str(sp)
        if sp_s not in groups_by_split:
            raise SealedTestIntegrityError(f"Unexpected split value in baseline_cases: {sp_s}")
        groups_by_split[sp_s].add(str(gid))
        cases_by_split[sp_s].add(str(cid))
        reg_bounds[sp_s].append(str(r_at))
        if sp_s == "TEST":
            test_synth_ok = test_synth_ok and bool(syn)
            test_op_false = test_op_false and (not bool(ope))
            test_sources.add(str(src))

    split_names = ("TRAIN", "CAL", "VAL", "TEST")
    overlaps: dict[str, int] = {}
    for i, s1 in enumerate(split_names):
        for s2 in split_names[i + 1 :]:
            ov = len(groups_by_split[s1] & groups_by_split[s2])
            overlaps[f"{s1}__{s2}"] = ov
            if ov != 0:
                raise SealedTestIntegrityError(
                    f"Split leakage detected: {ov} overlapping case_group_id in {s1} vs {s2}"
                )

    if not test_synth_ok or not test_op_false:
        raise SealedTestIntegrityError(
            "TEST rows must remain strictly synthetic and operational-ineligible"
        )

    def _parse_iso(ts: str) -> datetime:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))

    min_max_reg: dict[str, dict[str, str]] = {}
    for sp_s in split_names:
        if not reg_bounds[sp_s]:
            raise SealedTestIntegrityError(f"Empty {sp_s} partition in baseline_cases")
        dts = [_parse_iso(v) for v in reg_bounds[sp_s]]
        min_max_reg[sp_s] = {
            "min_registered_at": min(dts).isoformat(),
            "max_registered_at": max(dts).isoformat(),
        }

    bounds_map = dataset_manifest["chronological_boundaries_utc"]
    val_asc = _parse_iso(str(bounds_map["val_ascertainment_utc"]))
    test_min_reg = _parse_iso(min_max_reg["TEST"]["min_registered_at"])
    val_max_reg = _parse_iso(min_max_reg["VAL"]["max_registered_at"])
    if not (val_max_reg < test_min_reg and val_asc <= test_min_reg):
        raise SealedTestIntegrityError(
            f"Chronological split isolation violated: VAL ascertainment={val_asc.isoformat()} "
            f"vs TEST min={test_min_reg.isoformat()}"
        )

    prohibited = (
        set(FORBIDDEN_TRAINING_FEATURE_NAMES)
        - {"snapshot_id", "case_id", "case_group_id", "split"}
    ) | {
        "is_informative_competing_risk",
        "ipcw_substantive_event_weight",
        "landmark_cond_ipcw_event_weight",
    }
    schema_checks: dict[str, Any] = {}
    artifacts_meta = feature_manifest.get("artifacts", {})
    for mode in ("intake", "checkpoint"):
        fp = features_dir / f"{mode}_test_features.parquet"
        tp = features_dir / f"{mode}_test_targets.parquet"
        for p in (fp, tp):
            if not p.exists():
                raise SealedTestIntegrityError(f"Missing sealed TEST parquet: {p}")
            exp_sha = artifacts_meta.get(p.name, {}).get("sha256")
            if exp_sha and _sha256_file(p) != exp_sha:
                raise SealedTestIntegrityError(
                    f"Feature manifest SHA-256 mismatch on {p.name}"
                )

        f_names = set(pq.read_schema(fp).names)
        leaked = sorted(f_names & prohibited)
        if leaked:
            raise SealedTestIntegrityError(
                f"Prohibited outcome/leakage columns present in {fp.name}: {leaked}"
            )
        t_cols = pq.read_table(tp, columns=["snapshot_id", "case_id", "split"])
        t_splits = {str(s) for s in t_cols["split"].to_pylist()}
        if t_splits != {"TEST"}:
            raise SealedTestIntegrityError(f"Non-TEST rows inside {tp.name}: {t_splits}")
        t_cids = {str(c) for c in t_cols["case_id"].to_pylist()}
        if not t_cids.issubset(cases_by_split["TEST"]):
            raise SealedTestIntegrityError(f"Unknown case_id inside {tp.name}")
        if mode == "intake" and t_cids != cases_by_split["TEST"]:
            raise SealedTestIntegrityError(
                "Intake TEST case_id set mismatch vs baseline_cases"
            )
        f_sids = pq.read_table(fp, columns=["snapshot_id"])["snapshot_id"].to_pylist()
        if f_sids != t_cols["snapshot_id"].to_pylist():
            raise SealedTestIntegrityError(f"Snapshot ID order mismatch in {mode}/TEST")
        schema_checks[mode] = {
            "rows": len(f_sids),
            "unique_cases": len(t_cids),
            "prohibited_feature_cols_found": 0,
            "snapshot_id_aligned": True,
        }

    return {
        "split_counts": {k: len(v) for k, v in cases_by_split.items()},
        "unique_case_groups_by_split": {k: len(v) for k, v in groups_by_split.items()},
        "case_group_id_pairwise_overlaps": overlaps,
        "registration_windows": min_max_reg,
        "val_ascertainment_utc": val_asc.isoformat(),
        "test_before_val_ascertainment_gap_seconds": round(
            (test_min_reg - val_asc).total_seconds(), 2
        ),
        "test_all_synthetic": test_synth_ok,
        "test_all_operational_ineligible": test_op_false,
        "test_source_ids": sorted(test_sources),
        "latent_truth_opened": False,
        "test_refit_performed": False,
        "schema_and_alignment": schema_checks,
    }


def _load_authorized_test_split(
    features_dir: Path,
    *,
    mode: PredictionModeLiteral,
    transformer: LifecycleFeatureTransformer,
) -> LoadedCalData:
    """Load sealed TEST split STRICTLY inside authorized T14 evaluation."""
    feat_path = features_dir / f"{mode}_test_features.parquet"
    targ_path = features_dir / f"{mode}_test_targets.parquet"
    feat_table = pq.read_table(feat_path)
    targ_table = pq.read_table(targ_path)

    x = np.column_stack(
        [
            np.asarray(feat_table[col].to_pylist(), dtype=np.float64)
            for col in transformer.feature_names
        ]
    )
    if not np.all(np.isfinite(x)):
        raise SealedTestIntegrityError(f"Non-finite features in {mode}/TEST")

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
    _assert_valid_weights_and_durations(obs_dur, ipcw_w, f"{mode}_test_event_weight")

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
        _assert_valid_weights_and_durations(obs_dur, w_arr, f"{mode}_test_{hi}h")
        h_weight[h] = w_arr

    base = LoadedSplitData(
        split_name="TEST",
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


def _extract_test_payloads(
    features_dir: Path,
    *,
    mode: PredictionModeLiteral,
) -> list[ApplicabilityInput]:
    """Build exact ApplicabilityInput payloads from raw TEST snapshot rows aligned by ID."""
    targ_t = pq.read_table(
        features_dir / f"{mode}_test_targets.parquet",
        columns=["snapshot_id", "case_id", "split"],
    )
    snap_path = features_dir.parent / "baseline" / f"{mode}_snapshots.parquet"
    cols = [
        "snapshot_id",
        "case_id",
        "split",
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
        "elapsed_at_observation_hours",
        "stage_count_at_observation",
    ]
    if mode == "checkpoint":
        cols.extend(["evidence_supplemented_by_t0", "clarifications_requested_by_t0"])

    snap_t = pq.read_table(snap_path, columns=cols, filters=[("split", "=", "TEST")])
    by_sid = {str(r["snapshot_id"]): r for r in snap_t.to_pylist()}
    targ_sids = [str(v) for v in targ_t["snapshot_id"].to_pylist()]
    if set(targ_sids) - set(by_sid):
        raise SealedTestIntegrityError(f"Snapshot ID missing from {snap_path.name}")

    out: list[ApplicabilityInput] = []
    for i, sid in enumerate(targ_sids):
        r = by_sid[sid]
        pol_v = (
            None
            if r["police_pendency_prior_pct"] is None
            else float(r["police_pendency_prior_pct"])
        )
        rec_v = (
            None
            if r["recovery_rate_prior_pct"] is None
            else float(r["recovery_rate_prior_pct"])
        )
        out.append(
            ApplicabilityInput(
                grievance_id=f"{r['case_id']}|{mode}|{i}",
                mode=mode,
                domain_id=str(r["domain_id"]),
                workspace_id=str(r["workspace_id"]),
                category_id=str(r["category_id"]),
                sub_cohort_tag=r["sub_cohort_tag"],
                severity_tier=str(r["severity_tier"]),
                jurisdiction_tier=str(r["jurisdiction_tier"]),
                resolved_state=r["resolved_state"],
                prior_resolution_basis=str(r["prior_resolution_basis"]),
                intake_channel=str(r["intake_channel"]),
                has_initial_evidence=bool(r["has_initial_evidence"]),
                police_pendency_prior_pct=pol_v,
                recovery_rate_prior_pct=rec_v,
                elapsed_at_observation_hours=(
                    float(r["elapsed_at_observation_hours"]) if mode == "checkpoint" else None
                ),
                stage_count_at_observation=(
                    int(r["stage_count_at_observation"]) if mode == "checkpoint" else None
                ),
                evidence_supplemented_by_t0=(
                    bool(r["evidence_supplemented_by_t0"]) if mode == "checkpoint" else None
                ),
                clarifications_requested_by_t0=(
                    int(r["clarifications_requested_by_t0"]) if mode == "checkpoint" else None
                ),
                record_provenance="RESEARCH_EVALUATION",
            )
        )
    return out


def _evaluate_survival_reliability_suite(
    *,
    probs_by_h: dict[float, np.ndarray],
    data: LoadedSplitData,
    horizons: tuple[float, ...],
    train_prev: dict[float, float],
    cont_targets_168: list[tuple[float, np.ndarray, np.ndarray, np.ndarray]] | None,
    cont_probs_168: np.ndarray | None,
    cont_targets_720: list[tuple[float, np.ndarray, np.ndarray, np.ndarray]] | None,
    cont_probs_720: np.ndarray | None,
) -> dict[str, Any]:
    """Evaluate discrimination, Brier/BSS vs TRAIN prevalence, IBS, & 10-bin reliability."""
    h_out: dict[str, Any] = {}
    brier_per_h: dict[float, float] = {}
    probs_valid: dict[float, np.ndarray] = {}
    sup_masks: dict[float, np.ndarray] = {}
    n_total = len(data.is_supported)

    for h in horizons:
        hk = str(int(h))
        if h not in probs_by_h:
            h_out[hk] = {
                "supported": False,
                "status": "UNSUPPORTED",
                "n_eval": 0,
                "overall_availability_rate": 0.0,
            }
            continue
        p_arr = probs_by_h[h]
        hm = (
            data.is_supported
            & data.horizon_supported[h]
            & (data.horizon_breach_label[h] >= 0.0)
            & (data.horizon_ipcw_weight[h] > 0.0)
            & np.isfinite(p_arr)
        )
        idx = np.flatnonzero(hm)
        if len(idx) < 20 or len(np.unique(data.horizon_breach_label[h][idx])) < 2:
            h_out[hk] = {
                "supported": False,
                "status": "UNSUPPORTED_OR_INSUFFICIENT",
                "n_eval": int(len(idx)),
                "overall_availability_rate": round(len(idx) / max(n_total, 1), 6),
            }
            continue
        w_h = data.horizon_ipcw_weight[h][idx]
        y_h = data.horizon_breach_label[h][idx]
        p_clip = np.clip(p_arr[idx], 1e-7, 1.0 - 1e-7)
        bm = compute_binary_horizon_metrics(
            y_h, p_clip, w_h, train_prevalence=train_prev.get(h, 0.5)
        )
        rel = _compute_weighted_ece_and_reliability(y_h, p_clip, w_h, n_bins=10)
        entry = {
            **bm,
            "supported": True,
            "effective_sample_size": _effective_sample_size(w_h),
            "overall_availability_rate": round(len(idx) / max(n_total, 1), 6),
            "ece": rel["ece"],
            "calib_intercept": rel["calib_intercept"],
            "calib_slope": rel["calib_slope"],
            "reliability_bins": rel["bins"],
        }
        h_out[hk] = entry
        brier_per_h[h] = bm["ipcw_brier_score"]
        probs_valid[h] = np.clip(p_arr, 1e-9, 1.0 - 1e-9)
        sup_masks[h] = data.is_supported & data.horizon_supported[h]

    if 2160.0 not in [float(x) for x in horizons]:
        h_out["2160"] = {
            "supported": False,
            "status": "GLOBALLY_UNSUPPORTED",
            "n_eval": 0,
            "overall_availability_rate": 0.0,
        }

    # Common 3-horizon & 4-horizon IBS
    common3 = data.is_supported.copy()
    for h in COMMON_3_HORIZONS:
        if h not in probs_by_h:
            common3 = np.zeros_like(common3)
            break
        common3 &= (
            data.horizon_supported[h]
            & (data.horizon_breach_label[h] >= 0.0)
            & (data.horizon_ipcw_weight[h] > 0.0)
            & np.isfinite(probs_by_h[h])
        )
    idx3 = np.flatnonzero(common3)
    b_c3 = {
        h: compute_binary_horizon_metrics(
            data.horizon_breach_label[h][idx3],
            np.clip(probs_by_h[h][idx3], 1e-9, 1.0 - 1e-9),
            data.horizon_ipcw_weight[h][idx3],
            train_prevalence=train_prev.get(h, 0.5),
        )["ipcw_brier_score"]
        for h in COMMON_3_HORIZONS
        if len(idx3) >= 20 and len(np.unique(data.horizon_breach_label[h][idx3])) >= 2
    }
    common4 = common3.copy()
    if 720.0 in probs_by_h:
        common4 &= (
            data.horizon_supported[720.0]
            & (data.horizon_breach_label[720.0] >= 0.0)
            & (data.horizon_ipcw_weight[720.0] > 0.0)
            & np.isfinite(probs_by_h[720.0])
        )
    else:
        common4 = np.zeros_like(common3)
    idx4 = np.flatnonzero(common4)
    b_c4 = {
        h: compute_binary_horizon_metrics(
            data.horizon_breach_label[h][idx4],
            np.clip(probs_by_h[h][idx4], 1e-9, 1.0 - 1e-9),
            data.horizon_ipcw_weight[h][idx4],
            train_prevalence=train_prev.get(h, 0.5),
        )["ipcw_brier_score"]
        for h in COMMON_4_HORIZONS
        if len(idx4) >= 20 and len(np.unique(data.horizon_breach_label[h][idx4])) >= 2
    }

    from ml.resolution_prediction.comparison import _compute_continuous_grid_ibs

    c_ibs_168 = (
        _compute_continuous_grid_ibs(cont_probs_168, cont_targets_168)
        if cont_targets_168 and cont_probs_168 is not None
        else None
    )
    c_ibs_720 = (
        _compute_continuous_grid_ibs(cont_probs_720, cont_targets_720)
        if cont_targets_720 and cont_probs_720 is not None
        else None
    )
    mono = (
        compute_horizon_monotonicity_violations(probs_valid, sup_masks)
        if len(probs_valid) >= 2
        else {"any_pair_violations": 0, "any_pair_violation_rate": 0.0}
    )

    return {
        "horizon_metrics": h_out,
        "ibs_24h_168h_per_horizon": compute_integrated_brier_score(
            {h: brier_per_h[h] for h in COMMON_3_HORIZONS if h in brier_per_h}
        ),
        "ibs_24h_168h_common_cohort": compute_integrated_brier_score(b_c3),
        "common_3_cohort_n": int(len(idx3)),
        "ibs_24h_720h_common_cohort": compute_integrated_brier_score(b_c4),
        "common_4_cohort_n": int(len(idx4)),
        "ibs_continuous_24h_168h_12h_step": _clean_json_float(c_ibs_168),
        "ibs_continuous_24h_720h_12h_step": _clean_json_float(c_ibs_720),
        "monotonicity": mono,
    }


def _add_days_to_duration_report(dur_res: dict[str, Any], *, is_cox: bool) -> dict[str, Any]:
    out = dict(dur_res)
    out["ipcw_mae_days"] = _hours_to_days(out.get("ipcw_mae_hours"))
    out["ipcw_medae_days"] = _hours_to_days(out.get("ipcw_medae_hours"))
    out["error_metric_basis"] = (
        "curve_inversion_q50_hours_rank_uses_hazard_score"
        if is_cox
        else "native_hours_q50_point_estimate"
    )
    return out


def _compute_ece_value(y_true: np.ndarray, y_prob: np.ndarray, weights: np.ndarray) -> float:
    w_sum = float(np.sum(weights))
    if w_sum <= 0.0:
        return math.nan
    p = np.clip(y_prob, 1e-6, 1.0 - 1e-6)
    edges = np.linspace(0.0, 1.0, 11)
    ece = 0.0
    for b in range(10):
        lo, hi = float(edges[b]), float(edges[b + 1])
        m = (p >= lo) & (p <= hi if b == 9 else p < hi)
        if np.any(m):
            wb = weights[m]
            wb_s = float(np.sum(wb))
            if wb_s > 0.0:
                ece += (wb_s / w_sum) * abs(
                    float(np.sum(wb * p[m]) / wb_s) - float(np.sum(wb * y_true[m]) / wb_s)
                )
    return float(ece)


def _run_t14_cluster_bootstrap(
    test_data: LoadedSplitData,
    *,
    models: dict[str, dict[str, np.ndarray]],
    paired_pairs: list[tuple[str, str]],
    cif1_by_h: dict[float, np.ndarray] | None,
    km_admin_train: TrainOnlyCensoringCurve,
    n_boot: int,
    seed: int,
) -> dict[str, Any]:
    """Exact case_group_id cluster bootstrap (B=500, seed=202614) for headline & deltas."""
    rng = np.random.default_rng(seed)
    sup_idx = np.flatnonzero(test_data.is_supported)
    uniq_g: dict[str, int] = {}
    row_to_grp = np.empty(len(sup_idx), dtype=np.int64)
    groups: list[list[int]] = []
    for k, row_i in enumerate(sup_idx):
        gname = str(test_data.case_group_id[row_i])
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
        return {"skipped": True, "n_clusters": n_grp, "n_boot": n_boot, "seed": seed}

    sampled_all = rng.integers(0, n_grp, size=(n_boot, n_grp))
    m_mat = np.zeros((n_boot, n_grp), dtype=np.float64)
    for b_i in range(n_boot):
        m_mat[b_i] = np.bincount(sampled_all[b_i], minlength=n_grp)

    d_sup = test_data.observed_duration[sup_idx]
    ev_sup = test_data.event_observed[sup_idx]
    w_sup = test_data.ipcw_event_weight[sup_idx]

    c_mats: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    c_vals: dict[str, np.ndarray] = {}
    h_vals: dict[str, dict[str, list[float]]] = {}
    brier_grid_boot: dict[str, dict[float, np.ndarray]] = {}
    ibs3_vals: dict[str, list[float]] = {}

    # Precompute 3-horizon weighted Brier sums per cluster
    common3 = test_data.is_supported.copy()
    for h in COMMON_3_HORIZONS:
        common3 &= (
            test_data.horizon_supported[h]
            & (test_data.horizon_breach_label[h] >= 0.0)
            & (test_data.horizon_ipcw_weight[h] > 0.0)
        )
    hm_168 = (
        test_data.horizon_supported[168.0]
        & (test_data.horizon_breach_label[168.0] >= 0.0)
        & (test_data.horizon_ipcw_weight[168.0] > 0.0)
    )

    for m_name, m_data in models.items():
        if "rank_hours" in m_data:
            a_m, b_m = _cluster_c_index_matrices(
                d_sup, ev_sup, w_sup, m_data["rank_hours"][sup_idx], row_to_grp, n_grp
            )
            c_mats[m_name] = (a_m, b_m)
            num = np.sum(m_mat * (m_mat @ a_m), axis=1)
            den = np.sum(m_mat * (m_mat @ b_m), axis=1)
            c_vals[m_name] = np.where(den > 0.0, num / np.maximum(den, 1e-12), math.nan)

        b_h_boot: dict[float, np.ndarray] = {}
        for h in COMMON_3_HORIZONS:
            p_h_key = f"s_{int(h)}"
            if p_h_key not in m_data:
                continue
            p_arr = np.clip(m_data[p_h_key][sup_idx], 1e-7, 1.0 - 1e-7)
            mask_c3 = common3[sup_idx] & np.isfinite(p_arr)
            wh = test_data.horizon_ipcw_weight[h][sup_idx]
            yh = test_data.horizon_breach_label[h][sup_idx]
            gw = np.bincount(row_to_grp[mask_c3], weights=wh[mask_c3], minlength=n_grp)
            gb = np.bincount(
                row_to_grp[mask_c3],
                weights=wh[mask_c3] * (p_arr[mask_c3] - yh[mask_c3]) ** 2,
                minlength=n_grp,
            )
            w_boot = m_mat @ gw
            b_h_boot[h] = np.where(
                w_boot > 0.0, (m_mat @ gb) / np.maximum(w_boot, 1e-12), math.nan
            )
        brier_grid_boot[m_name] = b_h_boot
        ibs_list: list[float] = []
        if len(b_h_boot) == 3:
            for b_i in range(n_boot):
                bh_map = {h: float(b_h_boot[h][b_i]) for h in COMMON_3_HORIZONS}
                if all(math.isfinite(v) for v in bh_map.values()):
                    ibs_v = compute_integrated_brier_score(bh_map)
                    if ibs_v is not None:
                        ibs_list.append(ibs_v)
        ibs3_vals[m_name] = ibs_list

        auc_list: list[float] = []
        ece_list: list[float] = []
        br168_list: list[float] = []
        if "s_168" in m_data:
            p168 = np.clip(m_data["s_168"], 1e-7, 1.0 - 1e-7)
            y168 = test_data.horizon_breach_label[168.0]
            w168 = test_data.horizon_ipcw_weight[168.0]
            for b_i in range(n_boot):
                b_idx = np.concatenate([grp_arrays[g] for g in sampled_all[b_i]])
                hm = hm_168[b_idx] & np.isfinite(p168[b_idx])
                if np.sum(hm) >= 20:
                    hb = b_idx[hm]
                    au = compute_weighted_auroc(y168[hb], p168[hb], w168[hb])
                    ec = _compute_ece_value(y168[hb], p168[hb], w168[hb])
                    br = float(
                        np.sum(w168[hb] * (p168[hb] - y168[hb]) ** 2) / np.sum(w168[hb])
                    )
                    if math.isfinite(au) and math.isfinite(ec):
                        auc_list.append(au)
                        ece_list.append(ec)
                        br168_list.append(br)
        h_vals[m_name] = {"auroc_168": auc_list, "ece_168": ece_list, "brier_168": br168_list}

    # Optional Competing-Risk CIF IBS_[24, 168] bootstrap
    cif_ibs_boot: list[float] = []
    if cif1_by_h and all(h in cif1_by_h for h in COMMON_3_HORIZONS):
        cif_b_mat: dict[float, np.ndarray] = {}
        for h in COMMON_3_HORIZONS:
            gw = np.zeros(n_grp, dtype=np.float64)
            gb = np.zeros(n_grp, dtype=np.float64)
            for k, row_i in enumerate(sup_idx):
                if not test_data.horizon_supported[h][row_i]:
                    continue
                obs_h = float(test_data.observed_duration[row_i])
                dom = test_data.domain_id[row_i]
                t0_v = (
                    float(test_data.landmark_hours[row_i])
                    if test_data.landmark_hours is not None
                    else 0.0
                )
                if test_data.event_observed[row_i] and obs_h <= h:
                    yv = 1.0
                    wv = _conditional_admin_ipcw_weight(km_admin_train, dom, obs_h, t0_v)
                elif test_data.is_competing_risk[row_i] and obs_h <= h:
                    yv = 0.0
                    wv = _conditional_admin_ipcw_weight(km_admin_train, dom, obs_h, t0_v)
                elif obs_h > h:
                    yv = 0.0
                    wv = _conditional_admin_ipcw_weight(km_admin_train, dom, h, t0_v)
                else:
                    continue
                if wv > 0.0 and math.isfinite(float(cif1_by_h[h][row_i])):
                    gid = int(row_to_grp[k])
                    gw[gid] += wv
                    gb[gid] += wv * (float(cif1_by_h[h][row_i]) - yv) ** 2
            w_b = m_mat @ gw
            cif_b_mat[h] = np.where(w_b > 0.0, (m_mat @ gb) / np.maximum(w_b, 1e-12), math.nan)
        for b_i in range(n_boot):
            bh = {h: float(cif_b_mat[h][b_i]) for h in COMMON_3_HORIZONS}
            if all(math.isfinite(v) for v in bh.values()):
                iv = compute_integrated_brier_score(bh)
                if iv is not None:
                    cif_ibs_boot.append(iv)

    def _ci_stats(vals: list[float] | np.ndarray) -> dict[str, Any]:
        arr = np.asarray([float(v) for v in vals if math.isfinite(float(v))], dtype=np.float64)
        undef = int(n_boot - len(arr))
        if len(arr) == 0:
            return {
                "mean": None,
                "median": None,
                "ci_lower_95": None,
                "ci_upper_95": None,
                "undefined_replicates": undef,
            }
        q = np.quantile(arr, [0.025, 0.5, 0.975])
        return {
            "mean": round(float(np.mean(arr)), 6),
            "median": round(float(q[1]), 6),
            "ci_lower_95": round(float(q[0]), 6),
            "ci_upper_95": round(float(q[2]), 6),
            "undefined_replicates": undef,
        }

    headlines: dict[str, Any] = {}
    for m_name in models:
        ent: dict[str, Any] = {}
        if m_name in c_vals:
            ent["uno_c_tau_720h"] = _ci_stats(c_vals[m_name])
        if ibs3_vals.get(m_name):
            ent["ibs_24h_168h_common_cohort"] = _ci_stats(ibs3_vals[m_name])
        if h_vals[m_name]["auroc_168"]:
            ent["auroc_168h"] = _ci_stats(h_vals[m_name]["auroc_168"])
            ent["ece_168h"] = _ci_stats(h_vals[m_name]["ece_168"])
            ent["brier_168h"] = _ci_stats(h_vals[m_name]["brier_168"])
        headlines[m_name] = ent

    if cif_ibs_boot:
        headlines["competing_cox_cif1_ibs_24h_168h"] = _ci_stats(cif_ibs_boot)

    paired_out: dict[str, Any] = {}
    for cand_a, base_b in paired_pairs:
        if cand_a not in models or base_b not in models:
            continue
        p_ent: dict[str, Any] = {}
        if cand_a in c_vals and base_b in c_vals:
            p_ent["delta_uno_c_tau_720h"] = _ci_stats(c_vals[cand_a] - c_vals[base_b])
        if len(ibs3_vals.get(cand_a, [])) == len(ibs3_vals.get(base_b, [])) > 0:
            da = np.asarray(ibs3_vals[cand_a]) - np.asarray(ibs3_vals[base_b])
            p_ent["delta_ibs_24h_168h"] = _ci_stats(da)
        if len(h_vals[cand_a]["auroc_168"]) == len(h_vals[base_b]["auroc_168"]) > 0:
            p_ent["delta_auroc_168h"] = _ci_stats(
                np.asarray(h_vals[cand_a]["auroc_168"])
                - np.asarray(h_vals[base_b]["auroc_168"])
            )
            p_ent["delta_ece_168h"] = _ci_stats(
                np.asarray(h_vals[cand_a]["ece_168"]) - np.asarray(h_vals[base_b]["ece_168"])
            )
            p_ent["delta_brier_168h"] = _ci_stats(
                np.asarray(h_vals[cand_a]["brier_168"])
                - np.asarray(h_vals[base_b]["brier_168"])
            )
        paired_out[f"{cand_a}__minus__{base_b}"] = p_ent

    return {
        "n_boot": n_boot,
        "seed": seed,
        "n_clusters": n_grp,
        "n_supported_rows": int(len(sup_idx)),
        "effective_sample_size": _effective_sample_size(w_sup[ev_sup & (w_sup > 0.0)]),
        "statistical_note": (
            f"Quantile binomial SE ~ {math.sqrt(0.025 * 0.975 / n_boot):.4f}; "
            "confidence interval spanning 0 does not prove equivalence."
        ),
        "model_cis": headlines,
        "paired_deltas": paired_out,
    }


def _evaluate_test_subgroups(
    *,
    s_cal: np.ndarray,
    cal_data: LoadedCalData,
    tf: LifecycleFeatureTransformer,
    horizons: tuple[float, ...],
) -> dict[str, Any]:
    """Audit all subgroup dimensions + carried-forward T10/T11 slices on sealed TEST."""
    d = cal_data.base
    extra = _recover_val_subgroup_labels(d, tf)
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
    by_axis: dict[str, Any] = {}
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
            low_support = (
                len(idx) < T10_MIN_HORIZON_N
                or ess_h < T10_MIN_HORIZON_ESS
                or ev_c < T10_MIN_CLASS_COUNT
                or nev_c < T10_MIN_CLASS_COUNT
            )
            entry: dict[str, Any] = {
                "n_total": n_g,
                "n_supported": n_sup,
                "n_168h_eval": int(len(idx)),
                "ess_168h": ess_h,
                "events": ev_c,
                "non_events": nev_c,
                "support_rule_origin": "PRELIMINARY_T10_T11_SCREEN_NOT_TUNED_ON_TEST",
                "support_status": (
                    "LOW_SUPPORT_BELOW_PRELIMINARY_SCREEN"
                    if low_support
                    else "ELIGIBLE_SCREENING_ESS_GE_50"
                ),
            }
            if len(idx) >= 5 and ev_c >= 1 and nev_c >= 1:
                p_h = np.clip(s_cal[idx, h168_j], 1e-7, 1.0 - 1e-7)
                prev = float(np.sum(w_h * y_h) / np.sum(w_h))
                bm = compute_binary_horizon_metrics(y_h, p_h, w_h, train_prevalence=prev)
                rel = _compute_weighted_ece_and_reliability(y_h, p_h, w_h, n_bins=8)
                entry["ipcw_auroc_168h"] = _clean_json_float(bm["ipcw_auroc"])
                entry["ipcw_brier_168h"] = _clean_json_float(bm["ipcw_brier_score"])
                entry["ece_168h"] = rel["ece"]
                entry["ece_over_0_05"] = bool(rel["ece"] is not None and rel["ece"] > 0.05)
            ax_out[g_val] = entry
        by_axis[ax_name] = ax_out

    flagged: dict[str, Any] = {}
    for ax_name, slice_val in FLAGGED_SLICES_FROM_T10_T11:
        if slice_val in by_axis.get(ax_name, {}):
            flagged[f"{ax_name}={slice_val}"] = by_axis[ax_name][slice_val]
    if "336h" in by_axis.get("landmark_hours", {}):
        flagged["landmark_hours=336h"] = by_axis["landmark_hours"]["336h"]

    return {"by_axis": by_axis, "carried_forward_flagged_slices": flagged}


def _evaluate_track_a_mode(
    *,
    mode: PredictionModeLiteral,
    cal_data: LoadedCalData,
    loaded: dict[str, Any],
    cal_bundle: dict[str, Any],
    km_admin_train: TrainOnlyCensoringCurve,
    n_boot: int,
    boot_seed: int,
) -> dict[str, Any]:
    """Track A full-model evaluation on sealed TEST for one lifecycle mode."""
    d = cal_data.base
    tf: LifecycleFeatureTransformer = loaded["transformers"][mode]
    t06_b = loaded["t06_bundles"][mode]
    horizons: tuple[float, ...] = (
        tuple(h for h in CLOSURE_SLA_HORIZONS_HOURS if h <= 720.0)
        if mode == "intake"
        else CHECKPOINT_RESIDUAL_HORIZONS_HOURS
    )
    train_prev: dict[float, float] = {
        float(h): float(t06_b.logistic_models["full"][str(int(h))].train_target_mean)
        for h in horizons
        if str(int(h)) in t06_b.logistic_models["full"]
    }

    all_mask = np.ones(len(d.x), dtype=bool)
    preds = _evaluate_candidate_predictions(
        loaded=loaded,
        mode=mode,
        ablation="full",
        data=d,
        compute_continuous=True,
    )
    ct_168 = _prepare_continuous_grid_targets(
        d, CONTINUOUS_GRID_168, d.is_supported, km_admin_train
    )
    ct_720 = _prepare_continuous_grid_targets(
        d, CONTINUOUS_GRID_720, d.is_supported, km_admin_train
    )

    duration_table: dict[str, Any] = {}
    survival_table: dict[str, Any] = {}
    for fam, fdata in preds.items():
        if "point_hours" in fdata:
            dur = _evaluate_track_a_duration(
                d, fdata["point_hours"], fdata["rank_hours"], all_mask
            )
            duration_table[fam] = _add_days_to_duration_report(
                dur, is_cox=fam in ("cox_ph", "xgb_cox")
            )
        if "surv_by_h" in fdata:
            survival_table[fam] = _evaluate_survival_reliability_suite(
                probs_by_h=fdata["surv_by_h"],
                data=d,
                horizons=horizons,
                train_prev=train_prev,
                cont_targets_168=ct_168 if "cont_168" in fdata else None,
                cont_probs_168=fdata.get("cont_168"),
                cont_targets_720=ct_720 if "cont_720" in fdata else None,
                cont_probs_720=fdata.get("cont_720"),
            )

    # Calibrated primary curves & static-conditional evaluation
    calibrated_primaries: dict[str, Any] = {}
    boot_models: dict[str, dict[str, np.ndarray]] = {}
    surv_cals = cal_bundle["survival_calibrators"]
    cr_cals = cal_bundle["competing_risk_calibrators"]
    int_cals = cal_bundle["interval_calibrators"]
    h_arr = np.asarray(horizons, dtype=np.float64)

    for cname in ("km", "logistic", "xgb", "weibull", "loglogistic", "lognormal"):
        if cname in preds:
            ent: dict[str, Any] = {}
            if "rank_hours" in preds[cname]:
                ent["rank_hours"] = preds[cname]["rank_hours"]
            for h in COMMON_3_HORIZONS:
                if h in preds[cname].get("surv_by_h", {}):
                    ent[f"s_{int(h)}"] = preds[cname]["surv_by_h"][h]
            if ent:
                boot_models[cname] = ent

    if mode == "intake":
        cal_ln = surv_cals["intake__lognormal"]
        raw_s = np.column_stack([preds["lognormal"]["surv_by_h"][h] for h in horizons])
        s_cal_ln = apply_survival_calibrator(raw_s, cal_ln)
        c168_ln = (
            apply_survival_calibrator(preds["lognormal"]["cont_168"], cal_ln)
            if "cont_168" in preds["lognormal"]
            else None
        )
        c720_ln = (
            apply_survival_calibrator(preds["lognormal"]["cont_720"], cal_ln)
            if "cont_720" in preds["lognormal"]
            else None
        )
        calibrated_primaries["intake_lognormal_calibrated"] = (
            _evaluate_survival_reliability_suite(
                probs_by_h={h: s_cal_ln[:, j] for j, h in enumerate(horizons)},
                data=d,
                horizons=horizons,
                train_prev=train_prev,
                cont_targets_168=ct_168,
                cont_probs_168=c168_ln,
                cont_targets_720=ct_720,
                cont_probs_720=c720_ln,
            )
        )
        calibrated_primaries["intake_lognormal_calibrated"]["calibrator_method"] = cal_ln[
            "method"
        ]
        subgroups = _evaluate_test_subgroups(
            s_cal=s_cal_ln, cal_data=cal_data, tf=tf, horizons=horizons
        )
        primary_for_boot = "lognormal"
    else:
        assert d.landmark_hours is not None
        cal_ded = surv_cals["checkpoint__loglogistic"]
        raw_ded = np.column_stack([preds["loglogistic"]["surv_by_h"][h] for h in horizons])
        s_cal_ded = apply_survival_calibrator(raw_ded, cal_ded)
        calibrated_primaries["checkpoint_dedicated_loglogistic_calibrated"] = (
            _evaluate_survival_reliability_suite(
                probs_by_h={h: s_cal_ded[:, j] for j, h in enumerate(horizons)},
                data=d,
                horizons=horizons,
                train_prev=train_prev,
                cont_targets_168=ct_168,
                cont_probs_168=apply_survival_calibrator(
                    preds["loglogistic"]["cont_168"], cal_ded
                ),
                cont_targets_720=ct_720,
                cont_probs_720=apply_survival_calibrator(
                    preds["loglogistic"]["cont_720"], cal_ded
                ),
            )
        )
        calibrated_primaries["checkpoint_dedicated_loglogistic_calibrated"][
            "calibrator_method"
        ] = cal_ded["method"]

        # Static conditional intake survival evaluated at checkpoint TEST
        in_mod = loaded["t08_bundles"]["intake"]["models"]["full"]["lognormal"]
        in_mod_ll = loaded["t08_bundles"]["intake"]["models"]["full"]["loglogistic"]
        cal_stat = surv_cals["checkpoint__static_conditional_loglogistic"]
        for label_sc, sc_mod in (
            ("static_conditional_loglogistic_raw", in_mod_ll),
            ("static_conditional_lognormal_raw", in_mod),
        ):
            s_sc = _compute_static_conditional_raw_survival(
                intake_model=sc_mod,
                in_tf=loaded["transformers"]["intake"],
                cp_data=d,
                cp_tf=tf,
                eval_horizons=h_arr,
            )
            ev_sc = _evaluate_survival_reliability_suite(
                probs_by_h={h: s_sc[:, j] for j, h in enumerate(horizons)},
                data=d,
                horizons=horizons,
                train_prev=train_prev,
                cont_targets_168=None,
                cont_probs_168=None,
                cont_targets_720=None,
                cont_probs_720=None,
            )
            sup_i = np.flatnonzero(d.is_supported)
            c_sc = compute_ipcw_c_index(
                d.observed_duration[sup_i],
                d.event_observed[sup_i],
                d.ipcw_event_weight[sup_i],
                s_sc[sup_i, horizons.index(168.0)],
                tau_hours=720.0,
            )
            ev_sc["uno_c_tau_720h_from_168h_prob"] = (
                round(c_sc, 6) if math.isfinite(c_sc) else None
            )
            calibrated_primaries[label_sc] = ev_sc
            if label_sc == "static_conditional_loglogistic_raw":
                boot_models["static_conditional_loglogistic"] = {
                    "rank_hours": s_sc[:, horizons.index(168.0)],
                    **{
                        f"s_{int(h)}": s_sc[:, j] for j, h in enumerate(horizons) if h <= 168.0
                    },
                }

        s_cal_sc = _apply_static_conditional_with_calibrator(
            intake_model=in_mod_ll,
            in_tf=loaded["transformers"]["intake"],
            cp_data=d,
            cp_tf=tf,
            eval_horizons=h_arr,
            cal_params=cal_stat,
        )
        ev_cal_sc = _evaluate_survival_reliability_suite(
            probs_by_h={h: s_cal_sc[:, j] for j, h in enumerate(horizons)},
            data=d,
            horizons=horizons,
            train_prev=train_prev,
            cont_targets_168=None,
            cont_probs_168=None,
            cont_targets_720=None,
            cont_probs_720=None,
        )
        ev_cal_sc["calibrator_method"] = cal_stat["method"]
        calibrated_primaries["static_conditional_loglogistic_calibrated"] = ev_cal_sc
        subgroups = _evaluate_test_subgroups(
            s_cal=s_cal_ded, cal_data=cal_data, tf=tf, horizons=horizons
        )
        primary_for_boot = "loglogistic"

    # Competing risks (raw & T10 calibrated) + conservation check
    cr_raw_res = _evaluate_tracks_c_d_competing_risk(
        data=d,
        aj_preds=preds["aalen_johansen"],
        cr_preds=preds["competing_cox"],
        km_admin_train=km_admin_train,
        horizons=horizons,
    )
    cr_cal_params = cr_cals[mode]
    cr_mod = loaded["t08_bundles"][mode]["models"]["full"]["competing_cox"]
    x_full = d.x[:, tf.ablation_indices("full")]
    cr_dense = _predict_competing_risk_with_calibrator(
        cr_mod, x_full, CONTINUOUS_GRID_720, cr_cal_params
    )
    sup_idx = np.flatnonzero(d.is_supported)
    s_d = cr_dense["s_overall"][sup_idx]
    f_d = {c: mat[sup_idx] for c, mat in cr_dense["cif_by_cause"].items()}
    cons_pre = float(np.max(np.abs((s_d + sum(f_d.values())) - 1.0)))
    cr_h_cal = _predict_competing_risk_with_calibrator(cr_mod, x_full, h_arr, cr_cal_params)
    cr_preds_cal = {
        "cif_by_cause_h": {
            c: {h: mat[:, j] for j, h in enumerate(horizons)}
            for c, mat in cr_h_cal["cif_by_cause"].items()
        },
        "s_dense": cr_dense["s_overall"],
        "cif_dense": cr_dense["cif_by_cause"],
    }
    cr_cal_bundle_res = _evaluate_tracks_c_d_competing_risk(
        data=d,
        aj_preds=preds["aalen_johansen"],
        cr_preds=cr_preds_cal,
        km_admin_train=km_admin_train,
        horizons=horizons,
    )
    cr_cal_res = cr_cal_bundle_res["competing_cox"]
    cr_cal_res["calibrator_method"] = cr_cal_params["method"]
    cr_cal_res["pre_json_max_conservation_error"] = cons_pre

    # Landmark bucket & 252h routing comparison on checkpoint
    track_e_landmarks: dict[str, Any] = {}
    if mode == "checkpoint" and d.landmark_hours is not None:
        s_sc_h = boot_models["static_conditional_loglogistic"]
        s_ded_h = preds["loglogistic"]["surv_by_h"]
        for label_b, b_mask in (
            ("t0_6h", d.landmark_hours == 6.0),
            ("t0_24h", d.landmark_hours == 24.0),
            ("t0_72h", d.landmark_hours == 72.0),
            ("t0_168h", d.landmark_hours == 168.0),
            ("t0_336h", d.landmark_hours == 336.0),
            ("stratum_le_252h", d.landmark_hours <= 252.0),
            ("stratum_gt_252h", d.landmark_hours > 252.0),
        ):
            m_sup = d.is_supported & b_mask
            hm168 = (
                m_sup
                & d.horizon_supported[168.0]
                & (d.horizon_breach_label[168.0] >= 0.0)
                & (d.horizon_ipcw_weight[168.0] > 0.0)
            )
            idx168 = np.flatnonzero(hm168)
            b_ent: dict[str, Any] = {
                "n_total": int(np.sum(b_mask)),
                "n_supported": int(np.sum(m_sup)),
                "n_168h_eval": int(len(idx168)),
            }
            if (
                len(idx168) >= 10
                and len(np.unique(d.horizon_breach_label[168.0][idx168])) == 2
            ):
                y_b = d.horizon_breach_label[168.0][idx168]
                w_b = d.horizon_ipcw_weight[168.0][idx168]
                for mod_k, prob_arr in (
                    ("static_conditional_loglogistic", s_sc_h["s_168"][idx168]),
                    ("dedicated_checkpoint_loglogistic", s_ded_h[168.0][idx168]),
                ):
                    bm = compute_binary_horizon_metrics(
                        y_b,
                        np.clip(prob_arr, 1e-7, 1.0 - 1e-7),
                        w_b,
                        train_prevalence=train_prev.get(168.0, 0.5),
                    )
                    rel = _compute_weighted_ece_and_reliability(
                        y_b, np.clip(prob_arr, 1e-7, 1.0 - 1e-7), w_b, n_bins=8
                    )
                    b_ent[mod_k] = {
                        "auroc_168h": bm["ipcw_auroc"],
                        "brier_168h": bm["ipcw_brier_score"],
                        "bss_168h": bm["brier_skill_score"],
                        "ece_168h": rel["ece"],
                    }
            track_e_landmarks[label_b] = b_ent

    # Track F Quantile intervals (primary, CQR-calibrated, Quantile HGB research comparator)
    track_f_intervals: dict[str, Any] = {}
    if mode == "intake":
        mod_ln = loaded["t08_bundles"]["intake"]["models"]["full"]["lognormal"]
        from ml.resolution_prediction.survival import predict_aft_quantiles_hours

        qs_ln = predict_aft_quantiles_hours(mod_ln, x_full, (0.10, 0.25, 0.50, 0.75, 0.90))
        for lbl, lo_q, hi_q, nom, cal_key in (
            ("p25-p75", 0.25, 0.75, 0.50, "intake__lognormal__p25_p75"),
            ("p10-p90", 0.10, 0.90, 0.80, "intake__lognormal__p10_p90"),
        ):
            raw_d = _evaluate_interval_coverage_diagnostics(
                cal_data,
                qs_ln[lo_q],
                qs_ln[0.50],
                qs_ln[hi_q],
                nominal_coverage=nom,
                estimand_label=f"intake_lognormal_raw_{lbl}",
            )
            c_lo, c_med, c_hi = _apply_interval_calibrator(
                qs_ln[lo_q], qs_ln[0.50], qs_ln[hi_q], int_cals[cal_key]
            )
            cal_d = _evaluate_interval_coverage_diagnostics(
                cal_data,
                c_lo,
                c_med,
                c_hi,
                nominal_coverage=nom,
                estimand_label=f"intake_lognormal_calibrated_{lbl}",
            )
            cal_d["calibrator_method"] = int_cals[cal_key]["method"]
            cal_d["median_interval_width_days"] = _hours_to_days(
                cal_d.get("median_interval_width_hours")
            )
            track_f_intervals[f"intake_lognormal_{lbl}"] = {"raw": raw_d, "calibrated": cal_d}
    else:
        mod_ll = loaded["t08_bundles"]["checkpoint"]["models"]["full"]["loglogistic"]
        from ml.resolution_prediction.survival import predict_aft_quantiles_hours

        qs_ll = predict_aft_quantiles_hours(mod_ll, x_full, (0.10, 0.25, 0.50, 0.75, 0.90))
        for lbl, lo_q, hi_q, nom, cal_key in (
            ("p25-p75", 0.25, 0.75, 0.50, "checkpoint__loglogistic__p25_p75"),
            ("p10-p90", 0.10, 0.90, 0.80, "checkpoint__loglogistic__p10_p90"),
        ):
            c_lo, c_med, c_hi = _apply_interval_calibrator(
                qs_ll[lo_q], qs_ll[0.50], qs_ll[hi_q], int_cals[cal_key]
            )
            cal_d = _evaluate_interval_coverage_diagnostics(
                cal_data,
                c_lo,
                c_med,
                c_hi,
                nominal_coverage=nom,
                estimand_label=f"checkpoint_loglogistic_calibrated_{lbl}",
            )
            cal_d["calibrator_method"] = int_cals[cal_key]["method"]
            cal_d["median_interval_width_days"] = _hours_to_days(
                cal_d.get("median_interval_width_hours")
            )
            track_f_intervals[f"checkpoint_loglogistic_{lbl}"] = {"calibrated_all": cal_d}

    if "quantile_hgb" in preds:
        qh_d = _evaluate_interval_coverage_diagnostics(
            cal_data,
            preds["quantile_hgb"]["q25"],
            preds["quantile_hgb"]["q50"],
            preds["quantile_hgb"]["q75"],
            nominal_coverage=0.50,
            estimand_label=f"{mode}_quantile_hgb_research_only_p25_p75",
        )
        qh_d["median_interval_width_days"] = _hours_to_days(
            qh_d.get("median_interval_width_hours")
        )
        qh_d["p10_p90_available"] = False
        track_f_intervals[f"{mode}_quantile_hgb_research_p25_p75"] = qh_d

    # Competing-risk CIF quantile availability (null if F1(720h) < q)
    f1_720 = cr_cal_res["horizons"].get("720")
    cr_f1_dense = cr_dense["cif_by_cause"]["SUBSTANTIVE_VERIFIED_RESOLUTION"]
    cr_med_defined = int(np.sum(cr_f1_dense[sup_idx, -1] >= 0.50))
    cr_q25_defined = int(np.sum(cr_f1_dense[sup_idx, -1] >= 0.25))
    track_f_intervals[f"{mode}_competing_cox_cif_quantile_support"] = {
        "n_supported": int(len(sup_idx)),
        "cif1_q25_defined_count": cr_q25_defined,
        "cif1_q50_defined_count": cr_med_defined,
        "cif1_q50_null_unattained_count": int(len(sup_idx) - cr_med_defined),
        "cif1_720h_evaluated": f1_720 is not None,
    }

    # Case-group cluster bootstrap (B=500, seed=202614)
    pairs = [
        (primary_for_boot, "xgb"),
        (primary_for_boot, "logistic"),
        (primary_for_boot, "km"),
    ]
    if mode == "checkpoint":
        pairs.append(("loglogistic", "static_conditional_loglogistic"))
    boot_res = _run_t14_cluster_bootstrap(
        d,
        models=boot_models,
        paired_pairs=pairs,
        cif1_by_h=cr_preds_cal["cif_by_cause_h"]["SUBSTANTIVE_VERIFIED_RESOLUTION"],
        km_admin_train=km_admin_train,
        n_boot=n_boot,
        seed=boot_seed,
    )

    routed_s_offline = (
        s_cal_ln
        if mode == "intake"
        else np.where((d.landmark_hours <= 252.0)[:, None], s_cal_sc, s_cal_ded)
    )
    parity_cache = {
        "horizons": horizons,
        "s_routed": routed_s_offline,
        "cr_s": cr_h_cal["s_overall"],
        "cr_f1": cr_h_cal["cif_by_cause"]["SUBSTANTIVE_VERIFIED_RESOLUTION"],
    }

    report = {
        "mode": mode,
        "train_prevalences": {str(int(k)): round(v, 6) for k, v in train_prev.items()},
        "test_aj_reference": cr_raw_res["aalen_johansen"],
        "track_a_duration": duration_table,
        "track_b_survival_raw": survival_table,
        "track_b_survival_calibrated_and_conditional": calibrated_primaries,
        "tracks_c_d_competing_risk": {
            "raw": cr_raw_res["competing_cox"],
            "calibrated": cr_cal_res,
        },
        "track_e_landmarks": track_e_landmarks,
        "track_f_uncertainty": track_f_intervals,
        "subgroups": subgroups,
        "cluster_bootstrap": boot_res,
    }
    return report, parity_cache


def _evaluate_track_b_runtime(
    *,
    engine: HybridResolutionEngine,
    features_dir: Path,
    transformers: dict[str, LifecycleFeatureTransformer],
    test_data_by_mode: dict[PredictionModeLiteral, LoadedCalData],
    track_a_by_mode: dict[str, Any],
    parity_cache_by_mode: dict[str, dict[str, Any]],
    verify_v2_1_rules: bool,
) -> dict[str, Any]:
    """Track B end-to-end HybridResolutionEngine evaluation over ALL sealed TEST records."""
    secret = b"t14-sealed-test-research-hmac-key"
    auth = mint_server_research_authorization(
        environment="test",
        issued_by="t14_final_evaluation",
        secret_override=secret,
    )

    # 1. Operational enforcement & authorization bypass checks
    probe_payload = _extract_test_payloads(features_dir, mode="intake")[:5]
    op_check = engine.predict_batch(probe_payload, include_research_diagnostics=False)
    if any(r.operational_contract.availability_status != "UNAVAILABLE" for r in op_check):
        raise SealedTestIntegrityError("Operational call leaked non-UNAVAILABLE prediction!")
    if any(r.operational_contract.sla_breach_probability is not None for r in op_check):
        raise SealedTestIntegrityError("Operational contract leaked sla_breach_probability!")
    if any(r.research_diagnostics is not None for r in op_check):
        raise SealedTestIntegrityError("Operational call leaked research_diagnostics!")

    override_blocked = False
    try:
        engine.predict_batch(probe_payload, allow_operational_override=True)
    except OperationalAuthorizationError:
        override_blocked = True

    unauth_blocked = False
    try:
        engine.predict_batch(
            probe_payload, include_research_diagnostics=True, research_authorization=None
        )
    except OperationalAuthorizationError:
        unauth_blocked = True

    forged_auth = auth.model_copy(update={"signature_hmac_sha256": "0" * 64})
    forged_blocked = False
    try:
        engine.predict_batch(
            probe_payload,
            include_research_diagnostics=True,
            research_authorization=forged_auth,
            research_hmac_secret=secret,
        )
    except OperationalAuthorizationError:
        forged_blocked = True

    op_prov_blocked = False
    try:
        op_pay = probe_payload[0].model_copy(update={"record_provenance": "OPERATIONAL"})
        engine.predict_single(
            op_pay,
            include_research_diagnostics=True,
            research_authorization=auth,
            research_hmac_secret=secret,
        )
    except OperationalAuthorizationError:
        op_prov_blocked = True

    if not all((override_blocked, unauth_blocked, forged_blocked, op_prov_blocked)):
        raise SealedTestIntegrityError(
            "Authorization security gate check failed during Track B!"
        )

    mode_reports: dict[str, Any] = {}
    for mode in ("intake", "checkpoint"):
        payloads = _extract_test_payloads(features_dir, mode=mode)
        cal_d = test_data_by_mode[mode]
        d = cal_d.base

        # Operational full-split verification
        op_all = engine.predict_batch(payloads, include_research_diagnostics=False)
        op_unavail = sum(
            1 for r in op_all if r.operational_contract.availability_status == "UNAVAILABLE"
        )

        # Timed batch inference across ALL rows
        t0_b = time.perf_counter()
        batch_res = engine.predict_batch(
            payloads,
            include_research_diagnostics=True,
            research_authorization=auth,
            research_hmac_secret=secret,
        )
        batch_ms = (time.perf_counter() - t0_b) * 1000.0

        # Stratified single-record parity + single-record latency benchmark
        single_idxs = sorted(
            {
                int(i)
                for i in np.linspace(0, len(payloads) - 1, min(120, len(payloads)), dtype=int)
            }
        )
        single_times_ms: list[float] = []
        max_single_batch_diff = 0.0
        for s_i in single_idxs:
            ts0 = time.perf_counter()
            s_out = engine.predict_single(
                payloads[s_i],
                include_research_diagnostics=True,
                research_authorization=auth,
                research_hmac_secret=secret,
            )
            single_times_ms.append((time.perf_counter() - ts0) * 1000.0)
            b_d = json.loads(batch_res[s_i].model_dump_json())
            s_d = json.loads(s_out.model_dump_json())
            b_d["operational_contract"].pop("prediction_timestamp", None)
            s_d["operational_contract"].pop("prediction_timestamp", None)
            if b_d.get("research_diagnostics") and s_d.get("research_diagnostics"):
                for k_prob in ("cause_specific_survival_probs",):
                    bm_p = b_d["research_diagnostics"][k_prob]
                    sm_p = s_d["research_diagnostics"][k_prob]
                    for hk in ("24", "72", "168", "720", "2160"):
                        bv, sv = bm_p.get(hk), sm_p.get(hk)
                        if bv is not None and sv is not None:
                            max_single_batch_diff = max(
                                max_single_batch_diff, abs(float(bv) - float(sv))
                            )

        # JSON serialization + conservation + routing + safeguarding audit over EVERY row
        gate_counts = {"AVAILABLE": 0, "LIMITED": 0, "UNAVAILABLE": 0}
        safeguarding_rows = 0
        safeguarding_leaks = 0
        unsupported_2160_leaks = 0
        cyber_720_leaks = 0
        fallback_rows = 0
        fallback_provenance_ok = 0
        routing_252_ok = 0
        routing_total = 0
        max_post_json_cons_err = 0.0
        non_finite_json_count = 0
        model_cov_s168 = np.full(len(payloads), math.nan, dtype=np.float64)
        all_routed_s168 = np.full(len(payloads), math.nan, dtype=np.float64)
        p50_lo = np.full(len(payloads), math.nan, dtype=np.float64)
        p50_med = np.full(len(payloads), math.nan, dtype=np.float64)
        p50_hi = np.full(len(payloads), math.nan, dtype=np.float64)
        p80_lo = np.full(len(payloads), math.nan, dtype=np.float64)
        p80_med = np.full(len(payloads), math.nan, dtype=np.float64)
        p80_hi = np.full(len(payloads), math.nan, dtype=np.float64)

        for idx, res in enumerate(batch_res):
            gate_counts[res.applicability.gate_decision_status] += 1
            dom = d.domain_id[idx]
            if dom in SAFEGUARDING_DOMAINS:
                safeguarding_rows += 1
                if (
                    res.research_diagnostics is not None
                    or res.applicability.gate_decision_status != "UNAVAILABLE"
                ):
                    safeguarding_leaks += 1
            if res.research_diagnostics is None:
                continue

            try:
                raw_json = res.model_dump_json()
                parsed = json.loads(raw_json)
            except Exception:
                non_finite_json_count += 1
                continue

            rd = parsed["research_diagnostics"]
            cs = rd["cause_specific_survival_probs"]
            if cs.get("2160") is not None:
                unsupported_2160_leaks += 1
            if dom == "CYBERCRIME" and cs.get("720") is not None:
                cyber_720_leaks += 1
            if cs.get("168") is not None:
                all_routed_s168[idx] = float(cs["168"])
                if not res.applicability.ownership.use_empirical_fallback_only:
                    model_cov_s168[idx] = float(cs["168"])

            if res.applicability.ownership.use_empirical_fallback_only:
                fallback_rows += 1
                prov = rd.get("provenance") or {}
                if (
                    prov.get("fallback_origin")
                    == "SYNTHETIC_V2_TRAIN_AALEN_JOHANSEN_NOT_OPERATIONAL"
                ):
                    fallback_provenance_ok += 1
            else:
                if mode == "checkpoint" and d.landmark_hours is not None:
                    routing_total += 1
                    elap = float(d.landmark_hours[idx])
                    expected_owner = (
                        "t08_static_conditional_loglogistic"
                        if elap <= 252.0
                        else "t08_checkpoint_dedicated_loglogistic"
                    )
                    if res.applicability.ownership.survival_curve_owner == expected_owner:
                        routing_252_ok += 1

                # Post-JSON competing risk conservation check on 24/72/168/720 horizons
                cr_s = rd.get("competing_risk_overall_survival") or {}
                cr_cifs = rd.get("competing_risk_cif_by_cause") or {}
                for hk in ("24", "72", "168", "720"):
                    sv = cr_s.get(hk)
                    if sv is not None:
                        c_sum = sum(
                            float(cr_cifs[c][hk])
                            for c in cr_cifs
                            if cr_cifs[c].get(hk) is not None
                        )
                        max_post_json_cons_err = max(
                            max_post_json_cons_err, abs((float(sv) + c_sum) - 1.0)
                        )

            u50 = rd["uncertainty_intervals"]["p25-p75"]
            if u50["available"]:
                p50_lo[idx] = float(u50["lower_hours"])
                p50_med[idx] = float(u50["median_hours"])
                p50_hi[idx] = float(u50["upper_hours"])
            u80 = rd["uncertainty_intervals"]["p10-p90"]
            if u80["available"]:
                p80_lo[idx] = float(u80["lower_hours"])
                p80_med[idx] = float(u80["median_hours"])
                p80_hi[idx] = float(u80["upper_hours"])

        # Offline Track A vs Runtime Track B genuine parity across non-fallback cells
        pc = parity_cache_by_mode[mode]
        h_list = list(pc["horizons"])
        max_offline_runtime_diff = 0.0
        max_offline_runtime_cr_diff = 0.0
        for idx, res in enumerate(batch_res):
            if (
                not d.is_supported[idx]
                or res.research_diagnostics is None
                or res.applicability.ownership.use_empirical_fallback_only
            ):
                continue
            rd_b = res.research_diagnostics
            for j_h, h_val in enumerate(h_list):
                hk = str(int(h_val))
                sv = rd_b.cause_specific_survival_probs.get(hk)
                if sv is not None:
                    diff_s = abs(float(sv) - float(pc["s_routed"][idx, j_h]))
                    max_offline_runtime_diff = max(max_offline_runtime_diff, diff_s)
                if rd_b.competing_risk_overall_survival and rd_b.competing_risk_cif_by_cause:
                    crs = rd_b.competing_risk_overall_survival.get(hk)
                    crf1 = rd_b.competing_risk_cif_by_cause[
                        "SUBSTANTIVE_VERIFIED_RESOLUTION"
                    ].get(hk)
                    if crs is not None:
                        max_offline_runtime_cr_diff = max(
                            max_offline_runtime_cr_diff,
                            abs(float(crs) - float(pc["cr_s"][idx, j_h])),
                        )
                    if crf1 is not None:
                        max_offline_runtime_cr_diff = max(
                            max_offline_runtime_cr_diff,
                            abs(float(crf1) - float(pc["cr_f1"][idx, j_h])),
                        )

        # End-to-end routed Track B 168h metrics & runtime uncertainty diagnostics
        hm_rt = (
            d.is_supported
            & d.horizon_supported[168.0]
            & (d.horizon_breach_label[168.0] >= 0.0)
            & (d.horizon_ipcw_weight[168.0] > 0.0)
            & np.isfinite(all_routed_s168)
        )
        idx_rt = np.flatnonzero(hm_rt)
        train_prev_168 = float(track_a_by_mode[mode]["train_prevalences"].get("168", 0.5))
        rt_168_metrics = (
            compute_binary_horizon_metrics(
                d.horizon_breach_label[168.0][idx_rt],
                np.clip(all_routed_s168[idx_rt], 1e-7, 1.0 - 1e-7),
                d.horizon_ipcw_weight[168.0][idx_rt],
                train_prevalence=train_prev_168,
            )
            if len(idx_rt) >= 20
            else {}
        )
        rt_168_rel = (
            _compute_weighted_ece_and_reliability(
                d.horizon_breach_label[168.0][idx_rt],
                np.clip(all_routed_s168[idx_rt], 1e-7, 1.0 - 1e-7),
                d.horizon_ipcw_weight[168.0][idx_rt],
                n_bins=10,
            )
            if len(idx_rt) >= 20
            else {}
        )
        rt_p50 = _evaluate_interval_coverage_diagnostics(
            cal_d,
            p50_lo,
            p50_med,
            p50_hi,
            nominal_coverage=0.50,
            estimand_label=f"track_b_runtime_{mode}_p25_p75",
        )
        rt_p80 = _evaluate_interval_coverage_diagnostics(
            cal_d,
            p80_lo,
            p80_med,
            p80_hi,
            nominal_coverage=0.80,
            estimand_label=f"track_b_runtime_{mode}_p10_p90",
        )

        # Verify T11 CYBER_HARASSMENT_SOCIAL / CYBER_SECURITY_ATTACKS interval suppression
        supp_check_cats = {"CYBER_HARASSMENT_SOCIAL", "CYBER_SECURITY_ATTACKS"}
        suppressed_ok = sum(
            1
            for idx, r in enumerate(batch_res)
            if d.category_id[idx] in supp_check_cats
            and r.research_diagnostics is not None
            and not r.research_diagnostics.uncertainty_intervals["p25-p75"].available
        )
        supp_total = sum(
            1 for idx in range(len(batch_res)) if d.category_id[idx] in supp_check_cats
        )

        mode_reports[mode] = {
            "n_total": len(payloads),
            "unique_case_groups": len({str(v) for v in d.case_group_id}),
            "operational_unavailable_count": op_unavail,
            "operational_unavailable_rate": round(op_unavail / max(len(payloads), 1), 6),
            "gate_decision_counts": gate_counts,
            "safeguarding_rows": safeguarding_rows,
            "safeguarding_leaks": safeguarding_leaks,
            "unsupported_2160h_leaks": unsupported_2160_leaks,
            "cybercrime_720h_leaks": cyber_720_leaks,
            "missing_or_fallback_prior_rows": fallback_rows,
            "fallback_provenance_correct": fallback_provenance_ok,
            "checkpoint_252h_routing_correct": routing_252_ok,
            "checkpoint_252h_routing_total": routing_total,
            "low_ess_category_interval_suppression": {
                "checked": supp_total,
                "correctly_suppressed": suppressed_ok,
            },
            "post_json_max_conservation_error": max_post_json_cons_err,
            "non_finite_json_count": non_finite_json_count,
            "max_single_vs_batch_diff": max_single_batch_diff,
            "max_offline_vs_runtime_diff": max_offline_runtime_diff,
            "max_offline_vs_runtime_competing_risk_diff": max_offline_runtime_cr_diff,
            "latency_ms": {
                "batch_full_split_ms": round(batch_ms, 2),
                "batch_per_record_ms": round(batch_ms / max(len(payloads), 1), 4),
                "single_p50_ms": round(float(np.median(single_times_ms)), 3),
                "single_p95_ms": round(float(np.quantile(single_times_ms, 0.95)), 3),
            },
            "end_to_end_168h_routed": {
                **rt_168_metrics,
                "ece": rt_168_rel.get("ece"),
                "calib_intercept": rt_168_rel.get("calib_intercept"),
                "calib_slope": rt_168_rel.get("calib_slope"),
            },
            "end_to_end_uncertainty": {"p25_p75": rt_p50, "p10_p90": rt_p80},
            "v2_1_rules_enforced": verify_v2_1_rules,
        }

    return {
        "security_gates": {
            "allow_operational_override_blocked": override_blocked,
            "missing_research_auth_blocked": unauth_blocked,
            "forged_hmac_blocked": forged_blocked,
            "operational_provenance_research_blocked": op_prov_blocked,
        },
        "modes": mode_reports,
    }


def _evaluate_t14_gates(
    *,
    integrity: dict[str, Any],
    track_a: dict[str, Any],
    track_b: dict[str, Any],
) -> dict[str, Any]:
    """Compute final Stage A (Synthetic) & Stage B (Operational) gate statuses A-F."""
    tb_in = track_b["modes"]["intake"]
    tb_cp = track_b["modes"]["checkpoint"]
    sec = track_b["security_gates"]

    parity_ok = (
        tb_in["max_offline_vs_runtime_diff"] <= 1e-12
        and tb_cp["max_offline_vs_runtime_diff"] <= 1e-12
        and tb_in["max_offline_vs_runtime_competing_risk_diff"] <= 1e-12
        and tb_cp["max_offline_vs_runtime_competing_risk_diff"] <= 1e-12
    )
    eng_static_ok = (
        all(sec.values())
        and sum(integrity["case_group_id_pairwise_overlaps"].values()) == 0
        and tb_in["safeguarding_leaks"] == 0
        and tb_cp["safeguarding_leaks"] == 0
        and tb_in["unsupported_2160h_leaks"] == 0
        and tb_cp["unsupported_2160h_leaks"] == 0
        and tb_in["cybercrime_720h_leaks"] == 0
        and tb_cp["cybercrime_720h_leaks"] == 0
        and tb_in["non_finite_json_count"] == 0
        and tb_cp["non_finite_json_count"] == 0
        and tb_in["operational_unavailable_rate"] == 1.0
        and tb_cp["operational_unavailable_rate"] == 1.0
        and tb_in["max_single_vs_batch_diff"] <= 1e-12
        and tb_cp["max_single_vs_batch_diff"] <= 1e-12
    )
    eng_ok = eng_static_ok and parity_ok

    in_cal = track_a["intake"]["track_b_survival_calibrated_and_conditional"][
        "intake_lognormal_calibrated"
    ]
    cp_cal = track_a["checkpoint"]["track_b_survival_calibrated_and_conditional"][
        "checkpoint_dedicated_loglogistic_calibrated"
    ]
    in_c = track_a["intake"]["track_a_duration"]["lognormal"].get("uno_ipcw_c_index_tau_720h")
    cp_c = track_a["checkpoint"]["track_a_duration"]["loglogistic"].get(
        "uno_ipcw_c_index_tau_720h"
    )
    in_168 = in_cal["horizon_metrics"].get("168", {})
    cp_168 = cp_cal["horizon_metrics"].get("168", {})
    in_pred_ok = (
        in_168.get("ece") is not None
        and in_168["ece"] <= 0.05
        and in_168.get("brier_skill_score", -1.0) > 0.0
        and (in_c is not None and in_c >= 0.65)
    )
    cp_pred_ok = (
        cp_168.get("ece") is not None
        and cp_168["ece"] <= 0.05
        and cp_168.get("brier_skill_score", -1.0) > 0.0
        and (cp_c is not None and cp_c >= 0.65)
    )
    if in_pred_ok and cp_pred_ok:
        pred_status = "PASS"
    elif (in_168.get("brier_skill_score", -1.0) > 0.0) or (
        cp_168.get("brier_skill_score", -1.0) > 0.0
    ):
        pred_status = "PARTIAL"
    else:
        pred_status = "FAIL"

    in_cr = track_a["intake"]["tracks_c_d_competing_risk"]["calibrated"]
    cp_cr = track_a["checkpoint"]["tracks_c_d_competing_risk"]["calibrated"]
    cons_ok = (
        in_cr["probability_consistency"]["max_conservation_error"] <= 1e-10
        and cp_cr["probability_consistency"]["max_conservation_error"] <= 1e-10
        and tb_in["post_json_max_conservation_error"] <= 1e-10
        and tb_cp["post_json_max_conservation_error"] <= 1e-10
        and in_cr["probability_consistency"]["survival_monotonicity_violations"] == 0
        and cp_cr["probability_consistency"]["survival_monotonicity_violations"] == 0
        and in_cr["probability_consistency"]["out_of_bounds_count"] == 0
        and cp_cr["probability_consistency"]["out_of_bounds_count"] == 0
    )

    in_p50_raw = track_a["intake"]["track_f_uncertainty"]["intake_lognormal_p25-p75"][
        "calibrated"
    ].get("ipcw_coverage_gap_vs_nominal")
    in_p80_raw = track_a["intake"]["track_f_uncertainty"]["intake_lognormal_p10-p90"][
        "calibrated"
    ].get("ipcw_coverage_gap_vs_nominal")
    cp_p50_raw = track_a["checkpoint"]["track_f_uncertainty"][
        "checkpoint_loglogistic_p25-p75"
    ]["calibrated_all"].get("ipcw_coverage_gap_vs_nominal")
    in_p50_gap = abs(float(in_p50_raw)) if in_p50_raw is not None else None
    in_p80_gap = abs(float(in_p80_raw)) if in_p80_raw is not None else None
    cp_p50_gap = abs(float(cp_p50_raw)) if cp_p50_raw is not None else None
    unc_status = (
        "PASS"
        if (
            in_p50_gap is not None
            and in_p80_gap is not None
            and cp_p50_gap is not None
            and max(in_p50_gap, in_p80_gap, cp_p50_gap) <= 0.05
        )
        else "PARTIAL"
    )

    in_sub_over = [
        k
        for k, v in track_a["intake"]["subgroups"]["carried_forward_flagged_slices"].items()
        if v.get("ece_over_0_05")
    ]
    sub_routing_ok = (
        tb_in["fallback_provenance_correct"] == tb_in["missing_or_fallback_prior_rows"]
        and tb_cp["fallback_provenance_correct"] == tb_cp["missing_or_fallback_prior_rows"]
        and tb_cp["checkpoint_252h_routing_correct"] == tb_cp["checkpoint_252h_routing_total"]
    )
    sub_status = (
        "PARTIAL"
        if (sub_routing_ok and in_sub_over)
        else ("PASS" if sub_routing_ok else "FAIL")
    )

    return {
        "A_engineering_verification": {
            "status": "PASS" if eng_ok else "FAIL",
            "source_authority": "T11/T12/T13 runtime & leakage contracts",
            "leakage_security_and_abstention_ok": eng_static_ok,
            "single_vs_batch_parity_ok": (
                tb_in["max_single_vs_batch_diff"] <= 1e-12
                and tb_cp["max_single_vs_batch_diff"] <= 1e-12
            ),
            "offline_vs_runtime_parity_ok": parity_ok,
            "intake_offline_vs_runtime_max_diff": tb_in["max_offline_vs_runtime_diff"],
            "checkpoint_offline_vs_runtime_max_diff": tb_cp["max_offline_vs_runtime_diff"],
        },
        "B_synthetic_predictive_performance": {
            "status": pred_status,
            "source_authority": (
                "T09/T10/EMPIRICAL_VALIDATION_REQUIREMENTS (synthetic benchmark)"
            ),
            "intake_uno_c": in_c,
            "intake_168h_ece": in_168.get("ece"),
            "intake_168h_bss": in_168.get("brier_skill_score"),
            "checkpoint_uno_c": cp_c,
            "checkpoint_168h_ece": cp_168.get("ece"),
            "checkpoint_168h_bss": cp_168.get("brier_skill_score"),
        },
        "C_mathematical_probability_consistency": {
            "status": "PASS" if cons_ok else "FAIL",
            "source_authority": (
                "T08/T10/T13 product-integral conservation & monotonicity invariants"
            ),
            "intake_pre_json_max_err": in_cr["probability_consistency"][
                "max_conservation_error"
            ],
            "intake_post_json_max_err": tb_in["post_json_max_conservation_error"],
            "checkpoint_pre_json_max_err": cp_cr["probability_consistency"][
                "max_conservation_error"
            ],
            "checkpoint_post_json_max_err": tb_cp["post_json_max_conservation_error"],
        },
        "D_uncertainty_limitations": {
            "status": unc_status,
            "formal_finite_sample_guarantee": False,
            "intake_p50_abs_gap": round(in_p50_gap, 6) if in_p50_gap is not None else None,
            "intake_p80_abs_gap": round(in_p80_gap, 6) if in_p80_gap is not None else None,
            "checkpoint_p50_abs_gap": round(cp_p50_gap, 6) if cp_p50_gap is not None else None,
        },
        "E_subgroup_applicability": {
            "status": sub_status,
            "routing_invariants_exact": sub_routing_ok,
            "flagged_slices_ece_over_0_05": in_sub_over,
        },
        "F_empirical_operational_validation": {
            "status": "BLOCKED",
            "reason": (
                "No genuine Indian operational grievance lifecycles evaluated; "
                "Stage B requires >= 500 resolved/censored real operational cases per domain."
            ),
        },
    }


def run_t14_sealed_test_evaluation(
    *,
    v2_1_dir: Path,
    metrics_output_path: Path,
    authorize_sealed_test_evaluation: bool = False,
    verify_v2_1_protocol_hashes: bool = True,
    release_pin_path: Path | None = None,
    n_boot: int = T14_BOOTSTRAP_DEFAULT_B,
    boot_seed: int = T14_BOOTSTRAP_SEED,
) -> dict[str, Any]:
    """Execute single-shot independent Track A & Track B sealed TEST evaluation (T14)."""
    if not authorize_sealed_test_evaluation:
        raise SealedTestAuthorizationError(
            "Sealed TEST evaluation blocked: authorize_sealed_test_evaluation=True required."
        )

    baseline_cases_path = v2_1_dir / "baseline" / "baseline_cases.parquet"
    dataset_manifest_path = v2_1_dir / "baseline" / "dataset_manifest.json"
    features_dir = v2_1_dir / "features"
    baselines_dir = v2_1_dir / "baselines"
    t07_dir = v2_1_dir / "t07_models"
    t08_dir = v2_1_dir / "t08_survival_models"
    cal_dir = v2_1_dir / "t10_calibration"
    t12_dir = v2_1_dir / "t12_runtime_bundle"
    t13_rel_path = v2_1_dir / "t13_release" / "trusted_release_v2_1_t13.json"

    verified_hashes: dict[str, Any] = {}
    if verify_v2_1_protocol_hashes:
        verified_hashes = _check_v2_1_pre_registered_hashes(
            v2_1_dir, release_pin_path=release_pin_path
        )

    dataset_manifest = json.loads(dataset_manifest_path.read_text(encoding="utf-8"))
    loaded = verify_and_load_all_candidates(
        features_dir=features_dir,
        baselines_dir=baselines_dir,
        t07_dir=t07_dir,
        t08_dir=t08_dir,
    )
    cal_bundle = verify_and_load_calibrator_bundle(
        cal_dir, features_dir=features_dir, baselines_dir=baselines_dir, t08_dir=t08_dir
    )
    integrity = _verify_partition_isolation_and_schema(
        baseline_cases_path=baseline_cases_path,
        features_dir=features_dir,
        feature_manifest=loaded["feature_manifest"],
        dataset_manifest=dataset_manifest,
    )

    km_admin_train = _fit_admin_censoring_km_train_only(baseline_cases_path)
    test_data_by_mode: dict[PredictionModeLiteral, LoadedCalData] = {
        m: _load_authorized_test_split(
            features_dir, mode=m, transformer=loaded["transformers"][m]
        )
        for m in ("intake", "checkpoint")
    }

    # Run Track A across frozen models
    track_a: dict[str, Any] = {}
    parity_cache: dict[str, dict[str, Any]] = {}
    for mode in ("intake", "checkpoint"):
        rep_m, pc_m = _evaluate_track_a_mode(
            mode=mode,
            cal_data=test_data_by_mode[mode],
            loaded=loaded,
            cal_bundle=cal_bundle,
            km_admin_train=km_admin_train,
            n_boot=n_boot,
            boot_seed=boot_seed,
        )
        track_a[mode] = rep_m
        parity_cache[mode] = pc_m

    engine = HybridResolutionEngine.from_bundle_dir(
        t12_dir,
        trusted_release_path=t13_rel_path if verify_v2_1_protocol_hashes else None,
        require_trusted_release=verify_v2_1_protocol_hashes,
        allowed_root=v2_1_dir.resolve(),
    )
    track_b = _evaluate_track_b_runtime(
        engine=engine,
        features_dir=features_dir,
        transformers=loaded["transformers"],
        test_data_by_mode=test_data_by_mode,
        track_a_by_mode=track_a,
        parity_cache_by_mode=parity_cache,
        verify_v2_1_rules=verify_v2_1_protocol_hashes,
    )

    gates = _evaluate_t14_gates(integrity=integrity, track_a=track_a, track_b=track_b)
    metrics_payload: dict[str, Any] = {
        "evaluation_version": T14_VERSION,
        "protocol_reference": "T14_FINAL_EVALUATION_PROTOCOL.md",
        "epistemic_classification": "SYNTHETIC_BENCHMARK_EVALUATION_NOT_OPERATIONAL",
        "operational_predictions_enabled": False,
        "test_refit_performed": False,
        "latent_truth_opened": False,
        "verified_frozen_hashes": verified_hashes,
        "partition_and_leakage_audit": integrity,
        "track_a_statistical_models": track_a,
        "track_b_integrated_runtime": track_b,
        "acceptance_gates": gates,
    }

    metrics_output_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_json = _json_dumps_strict(metrics_payload)
    metrics_output_path.write_text(metrics_json, encoding="utf-8")
    metrics_sha = hashlib.sha256(metrics_json.encode("utf-8")).hexdigest()

    # Optional gitignored local manifest record
    local_eval_dir = v2_1_dir / "t14_evaluation"
    local_eval_dir.mkdir(parents=True, exist_ok=True)
    (local_eval_dir / "t14_eval_summary_manifest.json").write_text(
        _json_dumps_strict(
            {
                "evaluation_version": T14_VERSION,
                "metrics_output_path": str(metrics_output_path),
                "metrics_sha256": metrics_sha,
                "acceptance_gates": gates,
            }
        ),
        encoding="utf-8",
    )
    return {
        **metrics_payload,
        "metrics_output_path": str(metrics_output_path),
        "metrics_sha256": metrics_sha,
    }
