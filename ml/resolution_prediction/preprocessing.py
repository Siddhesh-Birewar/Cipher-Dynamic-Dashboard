from __future__ import annotations

import hashlib
import importlib.metadata
import json
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from ml.resolution_prediction.data_registry import assert_dataset_eligible
from ml.resolution_prediction.generator import GENERATOR_VERSION, SimulatedCohortBundle
from ml.resolution_prediction.leakage import (
    TemporalSplitBoundaries,
    assert_clean_feature_columns,
    validate_snapshot_partition_isolation,
)
from ml.resolution_prediction.sla_targets import evaluate_sla_status

DATASET_SCHEMA_VERSION = "2.0.0-t03"

# Training-safe covariate lists (audited against FORBIDDEN_TRAINING_FEATURE_NAMES)
INTAKE_FEATURE_COLUMNS: tuple[str, ...] = (
    "snapshot_index",
    "elapsed_at_observation_hours",
    "domain_id",
    "workspace_id",
    "category_id",
    "sub_cohort_tag",
    "is_restricted",
    "jurisdiction_tier",
    "normalized_location_key",
    "resolved_state",
    "severity_tier",
    "intake_channel",
    "has_initial_evidence",
    "police_pendency_prior_pct",
    "court_pendency_prior_pct",
    "recovery_rate_prior_pct",
    "prior_resolution_basis",
    "stage_count_at_observation",
    "has_conditional_mid_lifecycle_features",
)

CHECKPOINT_FEATURE_COLUMNS: tuple[str, ...] = INTAKE_FEATURE_COLUMNS + (
    "evidence_supplemented_by_t0",
    "clarifications_requested_by_t0",
)

CLOSURE_SLA_HORIZONS_HOURS: tuple[float, ...] = (24.0, 72.0, 168.0, 720.0, 2160.0)


@dataclass(frozen=True)
class TrainOnlyCensoringCurve:
    """Kaplan-Meier censoring survival G_hat(t) = P(C > t) fitted strictly on TRAIN rows."""

    domain_curves: dict[str, tuple[list[float], list[float]]]
    global_times: list[float]
    global_survival: list[float]
    train_case_count: int
    g_floor: float = 0.05

    def eval_survival(self, domain_id: str, t_hours: float) -> float:
        """Return clipped TRAIN-only censoring survival G_hat(t) with right-continuity."""
        if domain_id in self.domain_curves:
            times, surv = self.domain_curves[domain_id]
        else:
            times, surv = self.global_times, self.global_survival
        if not times or t_hours <= 0.0:
            return 1.0
        idx = int(np.searchsorted(times, t_hours, side="right")) - 1
        val = 1.0 if idx < 0 else surv[idx]
        return float(max(self.g_floor, min(1.0, val)))


def _km_curve(
    durations: np.ndarray, admin_censored: np.ndarray
) -> tuple[list[float], list[float]]:
    """Compute step-function Kaplan-Meier curve for administrative censoring time C."""
    if len(durations) == 0:
        return [], []
    order = np.argsort(durations, kind="mergesort")
    d_sorted = durations[order]
    c_sorted = admin_censored[order]

    unique_times = np.unique(d_sorted[c_sorted])
    if len(unique_times) == 0:
        return [float(d_sorted[-1])], [1.0]

    times_out: list[float] = []
    surv_out: list[float] = []
    s_cur = 1.0
    n_total = len(d_sorted)
    start_idx = 0

    for ut in unique_times:
        # Advance n_at_risk index to first element >= ut
        while start_idx < n_total and d_sorted[start_idx] < ut:
            start_idx += 1
        n_risk = n_total - start_idx
        if n_risk <= 0:
            break
        end_idx = start_idx
        n_events = 0
        while end_idx < n_total and d_sorted[end_idx] == ut:
            if c_sorted[end_idx]:
                n_events += 1
            end_idx += 1
        s_cur *= max(0.0, 1.0 - (n_events / n_risk))
        times_out.append(float(ut))
        surv_out.append(float(s_cur))
        start_idx = end_idx

    return times_out, surv_out


def fit_train_only_censoring_km(
    case_rows: list[dict[str, Any]],
    *,
    g_floor: float = 0.05,
) -> TrainOnlyCensoringCurve:
    """Estimate censoring G_hat(t) using ONLY TRAIN rows (never CAL/VAL/TEST)."""
    train_rows = [r for r in case_rows if r["split"] == "TRAIN"]
    if not train_rows:
        raise ValueError("Cannot fit censoring estimator: zero TRAIN rows present.")

    all_dur = np.array(
        [float(r["observed_duration_hours"]) for r in train_rows], dtype=np.float64
    )
    all_cens = np.array(
        [
            r["censoring_mechanism"] == "NON_INFORMATIVE_ADMINISTRATIVE_CUTOFF"
            for r in train_rows
        ],
        dtype=bool,
    )
    g_times, g_surv = _km_curve(all_dur, all_cens)

    dom_curves: dict[str, tuple[list[float], list[float]]] = {}
    for dom in sorted({r["domain_id"] for r in train_rows}):
        d_rows = [r for r in train_rows if r["domain_id"] == dom]
        d_dur = np.array(
            [float(r["observed_duration_hours"]) for r in d_rows], dtype=np.float64
        )
        d_cens = np.array(
            [
                r["censoring_mechanism"] == "NON_INFORMATIVE_ADMINISTRATIVE_CUTOFF"
                for r in d_rows
            ],
            dtype=bool,
        )
        dom_curves[dom] = _km_curve(d_dur, d_cens)

    return TrainOnlyCensoringCurve(
        domain_curves=dom_curves,
        global_times=g_times,
        global_survival=g_surv,
        train_case_count=len(train_rows),
        g_floor=g_floor,
    )


def compute_chronological_boundaries(
    case_rows: list[dict[str, Any]],
) -> TemporalSplitBoundaries:
    """Derive exact non-overlapping UTC chronological boundaries across TRAIN/CAL/VAL/TEST."""
    by_split: dict[str, list[datetime]] = {"TRAIN": [], "CAL": [], "VAL": [], "TEST": []}
    for r in case_rows:
        by_split[r["split"]].append(r["registered_at"])
    for sp, ts_list in by_split.items():
        if not ts_list:
            raise ValueError(
                f"Split '{sp}' has zero cases; cannot verify chronological splits."
            )

    train_end = max(by_split["TRAIN"])
    cal_end = max(by_split["CAL"])
    val_end = max(by_split["VAL"])
    test_end = max(by_split["TEST"])
    bounds = TemporalSplitBoundaries(
        train_end_utc=train_end,
        cal_end_utc=cal_end,
        val_end_utc=val_end,
        test_end_utc=test_end,
    )
    bounds.validate_order()
    return bounds


def build_censor_aware_targets(
    bundle: SimulatedCohortBundle,
    *,
    censor_curve: TrainOnlyCensoringCurve | None = None,
    horizons_hours: tuple[float, ...] = CLOSURE_SLA_HORIZONS_HOURS,
) -> tuple[list[dict[str, Any]], TrainOnlyCensoringCurve]:
    """Construct censor-aware targets & TRAIN-only IPCW weights with competing risks."""
    km = censor_curve or fit_train_only_censoring_km(bundle.case_rows)
    target_rows: list[dict[str, Any]] = []

    for r in bundle.case_rows:
        dom = str(r["domain_id"])
        obs_h = float(r["observed_duration_hours"])
        cens_h = float(r["censor_time_hours"])
        ev_obs = bool(r["event_observed"])
        is_comp = bool(r["is_informative_competing_risk"])
        outcome = str(r["outcome_type"])

        g_at_obs = km.eval_survival(dom, obs_h)
        ipcw_event_weight = round(1.0 / g_at_obs, 6) if ev_obs else 0.0

        row: dict[str, Any] = {
            "case_id": r["case_id"],
            "case_group_id": r["case_group_id"],
            "split": r["split"],
            "domain_id": dom,
            "category_id": r["category_id"],
            "observed_duration_hours": obs_h,
            "censor_time_hours": cens_h,
            "event_observed": ev_obs,
            "is_informative_competing_risk": is_comp,
            "outcome_type": outcome,
            "censoring_mechanism": r["censoring_mechanism"],
            "train_only_g_hat_obs": round(g_at_obs, 6),
            "ipcw_substantive_event_weight": ipcw_event_weight,
            "ipcw_estimator_scope": "TRAIN_ONLY_KM_DOMAIN_STRATIFIED",
        }

        for h in horizons_hours:
            h_int = int(h)
            sla_eval = evaluate_sla_status(
                target_id=f"CLOSURE_{h_int}H",
                sla_hours=h,
                observation_elapsed_hours=cens_h,
                event_observed=ev_obs,
                event_elapsed_hours=obs_h if ev_obs else None,
                is_applicable=True,
                is_cancelled_or_competing=is_comp,
                competing_event_elapsed_hours=obs_h if is_comp else None,
                competing_reason=outcome if is_comp else None,
            )
            row[f"closure_{h_int}h_status"] = sla_eval.status
            row[f"closure_{h_int}h_breach_label"] = sla_eval.binary_breach_label

            if sla_eval.binary_breach_label is None:
                # Right-censored before horizon h OR interrupted before horizon h
                row[f"closure_{h_int}h_ipcw_weight"] = 0.0
            else:
                eval_t = min(obs_h, h)
                g_h = km.eval_survival(dom, eval_t)
                row[f"closure_{h_int}h_ipcw_weight"] = round(1.0 / g_h, 6)

        target_rows.append(row)

    return target_rows, km


def verify_bundle_leakage_and_eligibility(
    bundle: SimulatedCohortBundle,
) -> tuple[TemporalSplitBoundaries, dict[str, int], dict[str, int]]:
    """Run all T03 structural, temporal, cross-split, feature, and eligibility checks."""
    assert_dataset_eligible(
        "CIPHER_SYNTHETIC_V2",
        "SYNTHETIC_EXPERIMENTAL_TRAINING",
        is_demo_or_synthetic_row=True,
    )
    assert_clean_feature_columns(INTAKE_FEATURE_COLUMNS)
    assert_clean_feature_columns(CHECKPOINT_FEATURE_COLUMNS)

    latent_cols = {
        "latent_substantive_hours",
        "latent_competing_hours",
        "latent_censor_hours",
        "latent_linear_predictor",
    }
    for tbl_name, rows in (
        ("case_rows", bundle.case_rows),
        ("intake_feature_rows", bundle.intake_feature_rows),
        ("checkpoint_feature_rows", bundle.checkpoint_feature_rows),
    ):
        if rows and latent_cols.intersection(rows[0].keys()):
            raise ValueError(f"Latent truth leaked into '{tbl_name}'.")

    obs_by_case = {r["case_id"]: float(r["observed_duration_hours"]) for r in bundle.case_rows}
    for cp in bundle.checkpoint_feature_rows:
        cid = cp["case_id"]
        t0 = float(cp["elapsed_at_observation_hours"])
        if not (0.0 < t0 < obs_by_case[cid]):
            raise ValueError(
                f"Checkpoint {cp['snapshot_id']} violates 0 < {t0} < {obs_by_case[cid]}."
            )

    bounds = compute_chronological_boundaries(bundle.case_rows)
    case_split_counts = dict(Counter(r["split"] for r in bundle.case_rows))
    all_snaps = bundle.intake_snapshots + bundle.checkpoint_snapshots
    if all_snaps:
        snapshot_split_counts = dict(
            validate_snapshot_partition_isolation(all_snaps, boundaries=bounds)
        )
    else:
        snapshot_split_counts = dict(case_split_counts)
    return bounds, case_split_counts, snapshot_split_counts


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _write_parquet(rows: list[dict[str, Any]], path: Path) -> tuple[int, int, str]:
    """Serialize row dicts to Parquet cleanly and return (row_count, byte_size, sha256)."""
    if not rows:
        raise ValueError(f"Cannot write empty Parquet dataset to {path}.")
    table = pa.Table.from_pylist(rows)
    pq.write_table(table, path, compression="snappy")
    return table.num_rows, path.stat().st_size, _sha256_file(path)


def export_v2_artifacts(
    bundle: SimulatedCohortBundle,
    *,
    output_dir: Path,
    repro_command: str,
) -> Path:
    """Export separated V2 datasets, truth diagnostics, schema docs, and signed manifest."""
    bounds, case_split_counts, snapshot_split_counts = verify_bundle_leakage_and_eligibility(
        bundle
    )
    target_rows, km_curve = build_censor_aware_targets(bundle)

    output_dir.mkdir(parents=True, exist_ok=True)
    artifact_specs: dict[str, tuple[list[dict[str, Any]], str]] = {
        "baseline_cases.parquet": (
            bundle.case_rows,
            "Baseline synthetic case table (covariates + observed survival/censoring).",
        ),
        "intake_snapshots.parquet": (
            bundle.intake_feature_rows,
            "Intake-time t0=0 causal snapshot table (zero mid-lifecycle or future fields).",
        ),
        "checkpoint_snapshots.parquet": (
            bundle.checkpoint_feature_rows,
            "Conditional checkpoint t0>0 causal snapshot table (strictly events <= t0).",
        ),
        "milestone_targets.parquet": (
            bundle.milestone_target_rows,
            "Independent intermediate milestone targets & censored SLA compliance labels.",
        ),
        "censor_aware_targets.parquet": (
            target_rows,
            "Censor-aware closure targets & TRAIN-only IPCW metadata with competing flags.",
        ),
        "lifecycle_events.parquet": (
            bundle.lifecycle_event_rows,
            "Chronological observed synthetic workflow progression & closure event log.",
        ),
        "diagnostic_latent_truth.parquet": (
            bundle.diagnostic_truth_rows,
            "ISOLATED diagnostic latent truth (sub/competing/censor) — NOT for training.",
        ),
    }

    files_meta: dict[str, Any] = {}
    schema_columns: dict[str, list[str]] = {}
    for fname, (rows, desc) in artifact_specs.items():
        fpath = output_dir / fname
        nrows, nbytes, digest = _write_parquet(rows, fpath)
        files_meta[fname] = {
            "description": desc,
            "row_count": nrows,
            "size_bytes": nbytes,
            "sha256": digest,
        }
        schema_columns[fname] = list(rows[0].keys())

    schema_doc_path = output_dir / "schema_and_columns.json"
    schema_doc_payload = {
        "schema_version": DATASET_SCHEMA_VERSION,
        "generator_version": GENERATOR_VERSION,
        "intake_training_feature_columns": list(INTAKE_FEATURE_COLUMNS),
        "checkpoint_training_feature_columns": list(CHECKPOINT_FEATURE_COLUMNS),
        "table_columns": schema_columns,
    }
    schema_doc_path.write_text(
        json.dumps(schema_doc_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    files_meta["schema_and_columns.json"] = {
        "description": "Machine-readable schema & column governance inventory.",
        "row_count": len(schema_columns),
        "size_bytes": schema_doc_path.stat().st_size,
        "sha256": _sha256_file(schema_doc_path),
    }

    # Cohort summary metrics for manifest auditability
    outcomes = Counter(r["outcome_type"] for r in bundle.case_rows)
    domains = Counter(r["domain_id"] for r in bundle.case_rows)
    mile_states = Counter(r["milestone_state"] for r in bundle.milestone_target_rows)
    sla_statuses = Counter(r["sla_status"] for r in bundle.milestone_target_rows)

    dep_versions: dict[str, str] = {}
    for pkg in ("pydantic", "numpy", "pyarrow"):
        try:
            dep_versions[pkg] = importlib.metadata.version(pkg)
        except importlib.metadata.PackageNotFoundError:
            dep_versions[pkg] = "unknown"

    manifest = {
        "dataset_id": f"CIPHER_SYNTHETIC_V2_{bundle.scenario_id}",
        "schema_version": DATASET_SCHEMA_VERSION,
        "generator_version": GENERATOR_VERSION,
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "scenario_id": bundle.scenario_id,
        "hazard_family": bundle.hazard_family,
        "reproducible_seed": bundle.seed,
        "config_hash": bundle.config_hash,
        "reproduction_command": repro_command,
        "provenance": {
            "source_id": "CIPHER_SYNTHETIC_V2",
            "source_type": "SYNTHETIC_CALIBRATED_V2",
            "is_demo": False,
            "is_synthetic": True,
            "is_training_eligible_operational": False,
            "is_training_eligible_experimental": True,
        },
        "counts": {
            "unique_cases": len(bundle.case_rows),
            "intake_snapshots": len(bundle.intake_feature_rows),
            "checkpoint_snapshots": len(bundle.checkpoint_feature_rows),
            "total_snapshots": (
                len(bundle.intake_feature_rows) + len(bundle.checkpoint_feature_rows)
            ),
            "milestone_targets": len(bundle.milestone_target_rows),
            "lifecycle_events": len(bundle.lifecycle_event_rows),
            "case_splits": case_split_counts,
            "snapshot_splits": snapshot_split_counts,
            "domains": dict(domains),
            "outcomes": dict(outcomes),
            "milestone_states": dict(mile_states),
            "milestone_sla_statuses": dict(sla_statuses),
        },
        "chronological_boundaries_utc": {
            "train_end_utc": bounds.train_end_utc.isoformat(),
            "cal_end_utc": bounds.cal_end_utc.isoformat(),
            "val_end_utc": bounds.val_end_utc.isoformat(),
            "test_end_utc": bounds.test_end_utc.isoformat(),
        },
        "train_only_censoring_km_global": {
            f"{int(h)}h": round(km_curve.eval_survival("GLOBAL", h), 6)
            for h in CLOSURE_SLA_HORIZONS_HOURS
        },
        "dependency_versions": dep_versions,
        "artifacts": files_meta,
    }
    manifest_path = output_dir / "dataset_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest_path


def verify_artifact_manifest(artifact_dir: Path) -> dict[str, Any]:
    """Verify file presence, Parquet row counts, and SHA-256 digests against manifest."""
    manifest_path = artifact_dir / "dataset_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for fname, meta in manifest["artifacts"].items():
        fpath = artifact_dir / fname
        if not fpath.exists():
            raise FileNotFoundError(f"Manifest artifact missing: {fpath}")
        actual_hash = _sha256_file(fpath)
        if actual_hash != meta["sha256"]:
            raise ValueError(
                f"SHA-256 mismatch for {fname}: expected {meta['sha256']}, got {actual_hash}."
            )
        if fname.endswith(".parquet"):
            pq_meta = pq.read_metadata(fpath)
            if pq_meta.num_rows != meta["row_count"]:
                raise ValueError(
                    f"Parquet row count mismatch for {fname}: expected {meta['row_count']}, "
                    f"got {pq_meta.num_rows}."
                )
    return manifest


def inspect_bounded_nyc311_structural_sample(
    *,
    limit: int = 100,
    timeout_seconds: float = 8.0,
) -> dict[str, Any]:
    """Inspect a tiny NYC 311 public API sample strictly for right-censoring pipeline checks.

    Never downloads the full dataset, excludes all PII/address/geo coordinates, enforces
    EXTERNAL_STRUCTURAL_BENCHMARKING provenance, and degrades gracefully if offline/blocked.
    """
    assert_dataset_eligible("NYC_311", "EXTERNAL_STRUCTURAL_BENCHMARKING")
    capped_limit = max(1, min(limit, 250))
    url = (
        "https://data.cityofnewyork.us/resource/erm2-nwe9.json"
        f"?$limit={capped_limit}"
        "&$select=unique_key,created_date,closed_date,complaint_type,agency,status"
        "&$order=created_date%20DESC"
    )
    req = Request(url, headers={"User-Agent": "CIPHER-T03-StructuralCheck/1.0"})
    try:
        with urlopen(req, timeout=timeout_seconds) as resp:
            raw_rows = json.loads(resp.read().decode("utf-8"))
    except (URLError, TimeoutError, ValueError) as exc:
        return {
            "status": "NETWORK_UNAVAILABLE_OR_BLOCKED",
            "source_id": "NYC_311",
            "permitted_scope": "EXTERNAL_STRUCTURAL_BENCHMARKING",
            "error": str(exc),
            "rows_inspected": 0,
        }

    # Parse timestamps into censoring survival semantics (zero location/PII retained)
    parsed_now = datetime.now(UTC)
    parsed_count = 0
    closed_count = 0
    open_censored_count = 0
    invalid_chronology_count = 0

    for item in raw_rows:
        created_raw = item.get("created_date")
        if not created_raw:
            continue
        created_dt = datetime.fromisoformat(created_raw.replace("Z", "+00:00"))
        if created_dt.tzinfo is None:
            created_dt = created_dt.replace(tzinfo=UTC)
        closed_raw = item.get("closed_date")
        if closed_raw:
            closed_dt = datetime.fromisoformat(closed_raw.replace("Z", "+00:00"))
            if closed_dt.tzinfo is None:
                closed_dt = closed_dt.replace(tzinfo=UTC)
            if closed_dt < created_dt:
                invalid_chronology_count += 1
                continue
            closed_count += 1
        else:
            _ = max(0.0, (parsed_now - created_dt).total_seconds() / 3600.0)
            open_censored_count += 1
        parsed_count += 1

    return {
        "status": "OK",
        "source_id": "NYC_311",
        "permitted_scope": "EXTERNAL_STRUCTURAL_BENCHMARKING",
        "rows_inspected": parsed_count,
        "closed_observed_count": closed_count,
        "open_right_censored_count": open_censored_count,
        "invalid_chronology_skipped": invalid_chronology_count,
        "indian_investigation_transfer_allowed": False,
    }
