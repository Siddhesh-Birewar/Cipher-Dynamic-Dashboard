from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow.parquet as pq
from ml.resolution_prediction.leakage import (
    FORBIDDEN_TRAINING_FEATURE_NAMES,
    TemporalSplitBoundaries,
    assert_clean_feature_columns,
)
from ml.resolution_prediction.preprocessing import (
    CHECKPOINT_FEATURE_COLUMNS,
    CLOSURE_SLA_HORIZONS_HOURS,
    INTAKE_FEATURE_COLUMNS,
    fit_train_only_censoring_km,
    verify_artifact_manifest,
)


@dataclass(frozen=True)
class SurvivalCurveSummary:
    """Kaplan-Meier survival, Greenwood 95% CI, and Nelson-Aalen cumulative hazard."""

    times: list[float]
    survival: list[float]
    ci_lower: list[float]
    ci_upper: list[float]
    nelson_aalen_hazard: list[float]
    n_at_risk: list[int]
    n_events: list[int]
    n_total: int

    def eval_at(self, t_hours: float) -> dict[str, float | int]:
        if not self.times or t_hours < self.times[0]:
            return {
                "survival": 1.0,
                "ci_lower": 1.0,
                "ci_upper": 1.0,
                "nelson_aalen": 0.0,
                "n_at_risk": self.n_total,
            }
        idx = int(np.searchsorted(self.times, t_hours, side="right")) - 1
        return {
            "survival": round(self.survival[idx], 6),
            "ci_lower": round(self.ci_lower[idx], 6),
            "ci_upper": round(self.ci_upper[idx], 6),
            "nelson_aalen": round(self.nelson_aalen_hazard[idx], 6),
            "n_at_risk": self.n_at_risk[idx],
        }

    def median_survival_hours(self) -> float | None:
        for t, s in zip(self.times, self.survival, strict=True):
            if s <= 0.5:
                return round(float(t), 4)
        return None


@dataclass(frozen=True)
class CompetingRisksSummary:
    """Aalen-Johansen cause-specific CIF vs naive 1 - KM(cs) overestimation audit."""

    times: list[float]
    overall_survival: list[float]
    cif_substantive: list[float]
    cif_competing: list[float]
    naive_cs_substantive: list[float]
    n_at_risk: list[int]

    def eval_at(self, t_hours: float) -> dict[str, float | int]:
        if not self.times or t_hours < self.times[0]:
            return {
                "overall_survival": 1.0,
                "cif_substantive": 0.0,
                "cif_competing": 0.0,
                "naive_cs_substantive": 0.0,
                "overestimation_bias": 0.0,
                "n_at_risk": self.n_at_risk[0] if self.n_at_risk else 0,
            }
        idx = int(np.searchsorted(self.times, t_hours, side="right")) - 1
        cif1 = self.cif_substantive[idx]
        naive1 = self.naive_cs_substantive[idx]
        return {
            "overall_survival": round(self.overall_survival[idx], 6),
            "cif_substantive": round(cif1, 6),
            "cif_competing": round(self.cif_competing[idx], 6),
            "naive_cs_substantive": round(naive1, 6),
            "overestimation_bias": round(naive1 - cif1, 6),
            "n_at_risk": self.n_at_risk[idx],
        }


def compute_kaplan_meier_and_nelson_aalen(
    durations: np.ndarray, events: np.ndarray
) -> SurvivalCurveSummary:
    """Compute exact tie-aware KM survival, Greenwood 95% CI, and Nelson-Aalen hazard."""
    n_total = int(len(durations))
    if n_total == 0:
        return SurvivalCurveSummary([], [], [], [], [], [], [], 0)
    order = np.argsort(durations, kind="mergesort")
    d_sorted = np.asarray(durations, dtype=np.float64)[order]
    e_sorted = np.asarray(events, dtype=bool)[order]

    event_times = np.unique(d_sorted[e_sorted])
    if len(event_times) == 0:
        return SurvivalCurveSummary(
            [float(d_sorted[-1])], [1.0], [1.0], [1.0], [0.0], [n_total], [0], n_total
        )

    times: list[float] = []
    surv: list[float] = []
    ci_lo: list[float] = []
    ci_hi: list[float] = []
    na_haz: list[float] = []
    n_risk_list: list[int] = []
    n_ev_list: list[int] = []

    s_cur = 1.0
    gw_sum = 0.0
    h_cur = 0.0
    start_idx = 0

    for ut in event_times:
        while start_idx < n_total and d_sorted[start_idx] < ut:
            start_idx += 1
        n_risk = n_total - start_idx
        if n_risk <= 0:
            break
        end_idx = start_idx
        d_u = 0
        while end_idx < n_total and d_sorted[end_idx] == ut:
            if e_sorted[end_idx]:
                d_u += 1
            end_idx += 1

        s_cur *= max(0.0, 1.0 - (d_u / n_risk))
        h_cur += d_u / n_risk
        if n_risk > d_u:
            gw_sum += d_u / (n_risk * (n_risk - d_u))
        se = s_cur * math.sqrt(max(0.0, gw_sum))
        times.append(float(ut))
        surv.append(float(s_cur))
        ci_lo.append(float(max(0.0, s_cur - 1.96 * se)))
        ci_hi.append(float(min(1.0, s_cur + 1.96 * se)))
        na_haz.append(float(h_cur))
        n_risk_list.append(int(n_risk))
        n_ev_list.append(int(d_u))
        start_idx = end_idx

    return SurvivalCurveSummary(
        times, surv, ci_lo, ci_hi, na_haz, n_risk_list, n_ev_list, n_total
    )


def compute_aalen_johansen_cif(
    durations: np.ndarray, cause_codes: np.ndarray
) -> CompetingRisksSummary:
    """Compute Aalen-Johansen CIF for substantive (1) vs competing (2) exits vs naive KM."""
    n_total = int(len(durations))
    if n_total == 0:
        return CompetingRisksSummary([], [], [], [], [], [])

    order = np.argsort(durations, kind="mergesort")
    d_sorted = np.asarray(durations, dtype=np.float64)[order]
    c_sorted = np.asarray(cause_codes, dtype=np.int64)[order]

    event_times = np.unique(d_sorted[c_sorted > 0])
    if len(event_times) == 0:
        return CompetingRisksSummary(
            [float(d_sorted[-1])], [1.0], [0.0], [0.0], [0.0], [n_total]
        )

    times: list[float] = []
    s_all_list: list[float] = []
    cif1_list: list[float] = []
    cif2_list: list[float] = []
    naive1_list: list[float] = []
    risk_list: list[int] = []

    s_all = 1.0
    s_cs1 = 1.0
    cif1 = 0.0
    cif2 = 0.0
    start_idx = 0

    for ut in event_times:
        while start_idx < n_total and d_sorted[start_idx] < ut:
            start_idx += 1
        n_risk = n_total - start_idx
        if n_risk <= 0:
            break
        end_idx = start_idx
        d1 = 0
        d2 = 0
        while end_idx < n_total and d_sorted[end_idx] == ut:
            if c_sorted[end_idx] == 1:
                d1 += 1
            elif c_sorted[end_idx] == 2:
                d2 += 1
            end_idx += 1

        s_prev = s_all
        cif1 += s_prev * (d1 / n_risk)
        cif2 += s_prev * (d2 / n_risk)
        s_all *= max(0.0, 1.0 - ((d1 + d2) / n_risk))
        if d1 > 0:
            s_cs1 *= max(0.0, 1.0 - (d1 / n_risk))

        times.append(float(ut))
        s_all_list.append(float(s_all))
        cif1_list.append(float(cif1))
        cif2_list.append(float(cif2))
        naive1_list.append(float(1.0 - s_cs1))
        risk_list.append(int(n_risk))
        start_idx = end_idx

    return CompetingRisksSummary(
        times, s_all_list, cif1_list, cif2_list, naive1_list, risk_list
    )


def audit_exported_cohort(artifact_dir: Path) -> dict[str, Any]:
    """Read exported Parquet files and verify integrity, causality, and split cutoffs."""
    manifest = verify_artifact_manifest(artifact_dir)

    cases = pq.read_table(artifact_dir / "baseline_cases.parquet").to_pylist()
    intakes = pq.read_table(artifact_dir / "intake_snapshots.parquet").to_pylist()
    checkpoints = pq.read_table(artifact_dir / "checkpoint_snapshots.parquet").to_pylist()
    milestones = pq.read_table(artifact_dir / "milestone_targets.parquet").to_pylist()
    targets = pq.read_table(artifact_dir / "censor_aware_targets.parquet").to_pylist()
    events = pq.read_table(artifact_dir / "lifecycle_events.parquet").to_pylist()
    truth = pq.read_table(artifact_dir / "diagnostic_latent_truth.parquet").to_pylist()

    # Provenance & eligibility checks
    op_eligible_count = sum(1 for r in cases if r["is_training_eligible_operational"])
    non_synth_count = sum(1 for r in cases if not r["is_synthetic"])

    # Duplicate ID checks
    dup_cases = len(cases) - len({r["case_id"] for r in cases})
    dup_intakes = len(intakes) - len({r["snapshot_id"] for r in intakes})
    dup_checkpoints = len(checkpoints) - len({r["snapshot_id"] for r in checkpoints})

    # Null & non-finite float audit
    null_counts: dict[str, int] = {}
    non_finite_count = 0
    for col in cases[0]:
        vals = [r[col] for r in cases]
        n_null = sum(1 for v in vals if v is None)
        if n_null:
            null_counts[col] = n_null
        for v in vals:
            if isinstance(v, float) and not math.isfinite(v):
                non_finite_count += 1

    # Feature/truth isolation
    assert_clean_feature_columns(INTAKE_FEATURE_COLUMNS)
    assert_clean_feature_columns(CHECKPOINT_FEATURE_COLUMNS)
    latent_leak_cols = sorted(
        FORBIDDEN_TRAINING_FEATURE_NAMES.intersection(truth[0].keys())
        & set(INTAKE_FEATURE_COLUMNS + CHECKPOINT_FEATURE_COLUMNS)
    )

    # Cross-split case_id & case_group_id checks
    case_splits: dict[str, set[str]] = defaultdict(set)
    group_splits: dict[str, set[str]] = defaultdict(set)
    for row in cases + intakes + checkpoints:
        case_splits[row["case_id"]].add(row["split"])
        group_splits[row["case_group_id"]].add(row["split"])
    cross_case_leaks = sum(1 for s in case_splits.values() if len(s) > 1)
    cross_group_leaks = sum(1 for s in group_splits.values() if len(s) > 1)

    # Chronological cutoff & label availability audit
    reg_by_split: dict[str, list[Any]] = defaultdict(list)
    for r in cases:
        reg_by_split[r["split"]].append(r["registered_at"])
    asc_bounds = manifest.get("chronological_boundaries_utc", {})
    has_asc = asc_bounds.get("train_ascertainment_utc") is not None

    bounds = TemporalSplitBoundaries(
        train_end_utc=max(reg_by_split["TRAIN"]),
        cal_end_utc=max(reg_by_split["CAL"]),
        val_end_utc=max(reg_by_split["VAL"]),
        test_end_utc=max(reg_by_split["TEST"]),
    )
    bounds.validate_order()

    outcome_overlap_violations = 0
    next_reg_start = {
        "TRAIN": min(reg_by_split["CAL"]),
        "CAL": min(reg_by_split["VAL"]),
        "VAL": min(reg_by_split["TEST"]),
    }
    for r in cases:
        sp = r["split"]
        if sp in next_reg_start:
            obs_end = r["registered_at"] + timedelta(hours=float(r["observed_duration_hours"]))
            if obs_end >= next_reg_start[sp]:
                outcome_overlap_violations += 1

    event_cutoff_violations = 0
    case_asc = {r["case_id"]: r.get("ascertainment_cutoff_at") for r in cases}
    for ev in events:
        cutoff_dt = case_asc.get(ev["case_id"])
        if cutoff_dt is not None and ev["event_at"] > cutoff_dt:
            event_cutoff_violations += 1

    # Checkpoint causality & selection bias check
    obs_map = {r["case_id"]: float(r["observed_duration_hours"]) for r in cases}
    cp_t0 = np.array([float(c["elapsed_at_observation_hours"]) for c in checkpoints])
    cp_y = np.array([obs_map[c["case_id"]] for c in checkpoints])
    cp_bounds_ok = all(0.0 < t0 < y for t0, y in zip(cp_t0, cp_y, strict=True))

    assign_t = np.array(
        [float(e["elapsed_hours"]) for e in events if e["event_type"] == "OFFICER_ASSIGNED"]
    )
    assign_y = np.array(
        [obs_map[e["case_id"]] for e in events if e["event_type"] == "OFFICER_ASSIGNED"]
    )
    # Restrict to Y > 6.0 so right-truncation on <6h exits doesn't conflate hazard independence
    gt6_mask = assign_y > 6.0
    assign_corr_gt6 = (
        round(float(np.corrcoef(assign_t[gt6_mask], assign_y[gt6_mask])[0, 1]), 5)
        if np.sum(gt6_mask) > 5
        else 0.0
    )

    # Zero false negative SLA labels
    false_neg_unknown = sum(
        1
        for m in milestones
        if m["sla_status"] == "UNKNOWN" and m["binary_breach_label"] is not None
    )

    return {
        "dataset_id": manifest["dataset_id"],
        "schema_version": manifest["schema_version"],
        "generator_version": manifest["generator_version"],
        "config_hash": manifest["config_hash"],
        "counts": manifest["counts"],
        "operational_training_eligible_rows": op_eligible_count,
        "non_synthetic_rows": non_synth_count,
        "duplicate_ids": {
            "cases": dup_cases,
            "intake_snapshots": dup_intakes,
            "checkpoint_snapshots": dup_checkpoints,
        },
        "non_finite_float_count": non_finite_count,
        "null_counts": null_counts,
        "latent_leak_cols": latent_leak_cols,
        "cross_split_case_overlaps": cross_case_leaks,
        "cross_split_group_overlaps": cross_group_leaks,
        "has_explicit_ascertainment_cutoffs": has_asc,
        "outcome_overlap_past_next_split_count": outcome_overlap_violations,
        "lifecycle_event_past_ascertainment_count": event_cutoff_violations,
        "checkpoint_strictly_prior_to_exit": cp_bounds_ok,
        "checkpoint_corr_t0_y_on_survivors": round(float(np.corrcoef(cp_t0, cp_y)[0, 1]), 5)
        if len(cp_t0) > 2
        else 0.0,
        "officer_assign_corr_on_y_gt_6h": assign_corr_gt6,
        "false_negative_unknown_milestones": false_neg_unknown,
        "censor_targets_row_count": len(targets),
        "truth_row_count": len(truth),
    }


def _subgroup_stats(rows: list[dict[str, Any]]) -> dict[str, Any]:
    obs = np.array([float(r["observed_duration_hours"]) for r in rows], dtype=np.float64)
    n = len(rows)
    ev_sub = sum(1 for r in rows if r["outcome_type"] == "SUBSTANTIVE_VERIFIED_RESOLUTION")
    cens = sum(1 for r in rows if r["outcome_type"] == "UNRESOLVED_OBSERVATION")
    comp = n - ev_sub - cens
    miss_pol = sum(1 for r in rows if r["police_pendency_prior_pct"] is None)
    return {
        "n": n,
        "substantive_rate": round(ev_sub / n, 4),
        "admin_censoring_rate": round(cens / n, 4),
        "competing_risk_rate": round(comp / n, 4),
        "missing_police_prior_rate": round(miss_pol / n, 4),
        "observed_p25_h": round(float(np.percentile(obs, 25)), 2),
        "observed_median_h": round(float(np.percentile(obs, 50)), 2),
        "observed_p75_h": round(float(np.percentile(obs, 75)), 2),
        "observed_p95_h": round(float(np.percentile(obs, 95)), 2),
    }


def compute_ipcw_diagnostics(
    cases: list[dict[str, Any]],
    targets: list[dict[str, Any]],
) -> dict[str, Any]:
    """Audit TRAIN-only IPCW weight distributions, ESS, unsupported horizons, & floor."""
    floors = (0.02, 0.05, 0.10)
    floor_sensitivity: dict[str, Any] = {}
    for fl in floors:
        km_fl = fit_train_only_censoring_km(cases, g_floor=fl)
        weights = [
            1.0 / km_fl.eval_left_limit(r["domain_id"], float(r["observed_duration_hours"]))[0]
            for r in cases
            if r["event_observed"]
        ]
        w_arr = np.array(weights, dtype=np.float64)
        ess = float((np.sum(w_arr) ** 2) / np.sum(w_arr**2))
        floor_sensitivity[f"floor_{fl:.2f}"] = {
            "max_weight": round(float(np.max(w_arr)), 4),
            "p95_weight": round(float(np.percentile(w_arr, 95)), 4),
            "mean_weight": round(float(np.mean(w_arr)), 4),
            "kish_ess": round(ess, 1),
            "ess_ratio": round(ess / len(w_arr), 4),
            "pct_clipped_events": round(100.0 * float(np.mean(w_arr >= (1.0 / fl - 1e-3))), 3),
        }

    km_default = fit_train_only_censoring_km(cases, g_floor=0.05)
    horizon_summary: dict[str, Any] = {}
    for h in CLOSURE_SLA_HORIZONS_HOURS:
        h_int = int(h)
        w_col = f"closure_{h_int}h_ipcw_weight"
        sup_col = f"closure_{h_int}h_horizon_supported"
        sup_weights = np.array(
            [float(r[w_col]) for r in targets if r[sup_col] and float(r[w_col]) > 0.0],
            dtype=np.float64,
        )
        unsupported_domains = sorted(
            {
                dom
                for dom in km_default.domain_curves
                if not km_default.is_horizon_supported(dom, h)[0]
            }
        )
        ess = (
            float((np.sum(sup_weights) ** 2) / np.sum(sup_weights**2))
            if len(sup_weights) > 0
            else 0.0
        )
        horizon_summary[f"{h_int}h"] = {
            "supported_weight_count": int(len(sup_weights)),
            "unsupported_domains": unsupported_domains,
            "max_weight": round(float(np.max(sup_weights)), 4) if len(sup_weights) else 0.0,
            "p95_weight": round(float(np.percentile(sup_weights, 95)), 4)
            if len(sup_weights)
            else 0.0,
            "kish_ess": round(ess, 1),
        }

    return {
        "domain_conditional_censoring_needed": True,
        "domain_max_train_follow_up_hours": {
            k: round(v, 2) for k, v in km_default.domain_max_observed_hours.items()
        },
        "floor_sensitivity": floor_sensitivity,
        "horizon_ipcw_summary": horizon_summary,
    }


def _svg_line_chart(
    *,
    title: str,
    subtitle: str,
    x_label: str,
    y_label: str,
    series: list[tuple[str, str, list[tuple[float, float]]]],
    x_max: float,
    y_max: float = 1.0,
) -> str:
    w, h = 760, 400
    ml, mr, mt, mb = 70, 175, 52, 56
    pw, ph = w - ml - mr, h - mt - mb
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        'style="background:#ffffff;font-family:Arial,sans-serif">',
        f'<text x="{ml}" y="26" font-size="16" font-weight="bold" fill="#111827">'
        f"{title}</text>",
        f'<text x="{ml}" y="42" font-size="11" fill="#6b7280">{subtitle}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" '
        'fill="#f9fafb" stroke="#d1d5db"/>',
    ]
    for g in range(5):
        yv = y_max * g / 4.0
        yp = mt + ph - (yv / y_max) * ph
        lines.append(
            f'<line x1="{ml}" y1="{yp:.1f}" x2="{ml + pw}" y2="{yp:.1f}" stroke="#e5e7eb"/>'
        )
        lines.append(
            f'<text x="{ml - 8}" y="{yp + 4:.1f}" text-anchor="end" font-size="10" '
            f'fill="#4b5563">{yv:.2f}</text>'
        )
    for g in range(5):
        xv = x_max * g / 4.0
        xp = ml + (xv / x_max) * pw
        lines.append(
            f'<text x="{xp:.1f}" y="{mt + ph + 16}" text-anchor="middle" font-size="10" '
            f'fill="#4b5563">{int(xv)}</text>'
        )

    for idx, (label, color, pts) in enumerate(series):
        coords = " ".join(
            f"{ml + min(x, x_max) / x_max * pw:.1f},{mt + ph - min(y, y_max) / y_max * ph:.1f}"
            for x, y in pts
        )
        lines.append(
            f'<polyline fill="none" stroke="{color}" stroke-width="2.2" points="{coords}"/>'
        )
        ly = mt + 18 + idx * 22
        lines.append(
            f'<rect x="{ml + pw + 12}" y="{ly - 8}" width="12" height="12" fill="{color}"/>'
        )
        lines.append(
            f'<text x="{ml + pw + 30}" y="{ly + 2}" font-size="11" '
            f'fill="#1f2937">{label}</text>'
        )

    lines.append(
        f'<text x="{ml + pw / 2}" y="{h - 12}" text-anchor="middle" font-size="12" '
        f'fill="#374151">{x_label}</text>'
    )
    lines.append(
        f'<text x="18" y="{mt + ph / 2}" transform="rotate(-90 18,{mt + ph / 2})" '
        f'text-anchor="middle" font-size="12" fill="#374151">{y_label}</text>'
    )
    lines.append("</svg>")
    return "\n".join(lines)


def _svg_bar_chart(
    *,
    title: str,
    subtitle: str,
    bars: list[tuple[str, float, str]],
    y_label: str,
) -> str:
    w, h = 720, 360
    ml, mr, mt, mb = 70, 30, 52, 80
    pw, ph = w - ml - mr, h - mt - mb
    y_max = max((v for _, v, _ in bars), default=1.0) * 1.15
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        'style="background:#ffffff;font-family:Arial,sans-serif">',
        f'<text x="{ml}" y="26" font-size="16" font-weight="bold" fill="#111827">'
        f"{title}</text>",
        f'<text x="{ml}" y="42" font-size="11" fill="#6b7280">{subtitle}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" '
        'fill="#f9fafb" stroke="#d1d5db"/>',
    ]
    bw = pw / max(1, len(bars)) * 0.62
    step = pw / max(1, len(bars))
    for i, (lbl, val, color) in enumerate(bars):
        bh = (val / y_max) * ph if y_max > 0 else 0.0
        x = ml + i * step + (step - bw) / 2.0
        y = mt + ph - bh
        lines.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{bh:.1f}" '
            f'fill="{color}"/>'
        )
        lines.append(
            f'<text x="{x + bw / 2:.1f}" y="{y - 6:.1f}" text-anchor="middle" font-size="10" '
            f'fill="#111827">{val:.1f}</text>'
        )
        lines.append(
            f'<text x="{x + bw / 2:.1f}" y="{mt + ph + 18}" text-anchor="middle" '
            f'font-size="10" fill="#374151">{lbl}</text>'
        )
    lines.append(
        f'<text x="18" y="{mt + ph / 2}" transform="rotate(-90 18,{mt + ph / 2})" '
        f'text-anchor="middle" font-size="12" fill="#374151">{y_label}</text>'
    )
    lines.append("</svg>")
    return "\n".join(lines)


def run_full_eda_and_audit(
    *,
    v2_baseline_dir: Path,
    v2_1_root_dir: Path,
) -> dict[str, Any]:
    """Run complete T04 statistical EDA, IPCW/non-circularity audit, and SVG charts."""
    base_dir = v2_1_root_dir / "baseline"
    t03_audit = audit_exported_cohort(v2_baseline_dir)
    t04_audit = audit_exported_cohort(base_dir)

    cases = pq.read_table(base_dir / "baseline_cases.parquet").to_pylist()
    milestones = pq.read_table(base_dir / "milestone_targets.parquet").to_pylist()
    targets = pq.read_table(base_dir / "censor_aware_targets.parquet").to_pylist()
    truth = pq.read_table(base_dir / "diagnostic_latent_truth.parquet").to_pylist()

    # Strictly fit exploratory survival estimators on TRAIN (TEST kept isolated)
    train_cases = [r for r in cases if r["split"] == "TRAIN"]
    dev_cases = [r for r in cases if r["split"] in {"TRAIN", "CAL", "VAL"}]

    grid = [0.0, 24.0, 72.0, 168.0, 360.0, 720.0, 1080.0, 1440.0, 2160.0]
    palette = {
        "CYBERCRIME": "#2563eb",
        "WOMEN_SAFETY": "#dc2626",
        "PROPERTY_THEFT": "#d97706",
        "GENERAL_GRIEVANCES": "#059669",
        "CHILD_PROTECTION": "#7c3aed",
    }

    km_by_domain: dict[str, Any] = {}
    cif_by_domain: dict[str, Any] = {}
    km_series: list[tuple[str, str, list[tuple[float, float]]]] = []
    cens_series: list[tuple[str, str, list[tuple[float, float]]]] = []

    km_cens = fit_train_only_censoring_km(cases)

    for dom in sorted(palette.keys()):
        d_rows = [r for r in train_cases if r["domain_id"] == dom]
        d_dur = np.array(
            [float(r["observed_duration_hours"]) for r in d_rows], dtype=np.float64
        )
        d_sub = np.array(
            [r["outcome_type"] == "SUBSTANTIVE_VERIFIED_RESOLUTION" for r in d_rows],
            dtype=bool,
        )
        d_causes = np.array(
            [
                1
                if r["outcome_type"] == "SUBSTANTIVE_VERIFIED_RESOLUTION"
                else (2 if r["is_informative_competing_risk"] else 0)
                for r in d_rows
            ],
            dtype=np.int64,
        )
        km_res = compute_kaplan_meier_and_nelson_aalen(d_dur, d_sub)
        cif_res = compute_aalen_johansen_cif(d_dur, d_causes)

        km_by_domain[dom] = {
            "train_n": len(d_rows),
            "km_median_hours": km_res.median_survival_hours(),
            "at_horizons": {
                f"{int(h)}h": km_res.eval_at(h) for h in CLOSURE_SLA_HORIZONS_HOURS
            },
        }
        cif_by_domain[dom] = {
            f"{int(h)}h": cif_res.eval_at(h) for h in (72.0, 168.0, 720.0, 1440.0)
        }
        km_series.append(
            (dom, palette[dom], [(h, float(km_res.eval_at(h)["survival"])) for h in grid])
        )
        cens_series.append(
            (dom, palette[dom], [(h, km_cens.eval_raw_survival(dom, h)) for h in grid])
        )

    # Overall TRAIN Aalen-Johansen CIF vs naive overestimation
    all_dur = np.array(
        [float(r["observed_duration_hours"]) for r in train_cases], dtype=np.float64
    )
    all_causes = np.array(
        [
            1
            if r["outcome_type"] == "SUBSTANTIVE_VERIFIED_RESOLUTION"
            else (2 if r["is_informative_competing_risk"] else 0)
            for r in train_cases
        ],
        dtype=np.int64,
    )
    overall_cif = compute_aalen_johansen_cif(all_dur, all_causes)

    # Stratified exploratory tables (on TRAIN+CAL+VAL, TEST excluded!)
    stratified: dict[str, dict[str, Any]] = {}
    for col in (
        "domain_id",
        "category_id",
        "severity_tier",
        "jurisdiction_tier",
        "intake_channel",
        "has_initial_evidence",
        "outcome_type",
    ):
        groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in dev_cases:
            groups[str(r[col])].append(r)
        stratified[col] = {k: _subgroup_stats(v) for k, v in sorted(groups.items())}

    # Top states & cities
    state_grp: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in dev_cases:
        if r["resolved_state"]:
            state_grp[str(r["resolved_state"])].append(r)
    stratified["top_states"] = {
        k: _subgroup_stats(v)
        for k, v in sorted(state_grp.items(), key=lambda kv: -len(kv[1]))[:10]
    }
    split_grp: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in cases:
        split_grp[r["split"]].append(r)
    stratified["split_counts_only"] = {k: len(v) for k, v in sorted(split_grp.items())}

    # Milestone summary
    mile_summary: dict[str, dict[str, int]] = defaultdict(Counter)  # type: ignore[arg-type]
    for m in milestones:
        mile_summary[m["milestone_id"]][m["sla_status"]] += 1

    # IPCW diagnostics (TRAIN-only curve on TRAIN+CAL+VAL)
    ipcw_diag = compute_ipcw_diagnostics(
        dev_cases, [t for t in targets if t["split"] != "TEST"]
    )

    # Non-circularity diagnostics
    obs_all = np.array(
        [float(r["observed_duration_hours"]) for r in dev_cases], dtype=np.float64
    )
    spike_checks = {
        f"{int(d)}h": round(float(np.mean(np.abs(obs_all - d) <= 0.5)), 6)
        for d in (24.0, 72.0, 168.0, 504.0)
    }
    sev_latent_medians: dict[str, float] = {}
    sev_by_id = {r["case_id"]: r["severity_tier"] for r in cases}
    for sev in ("LOW", "MEDIUM", "HIGH", "CRITICAL"):
        vals = [
            float(tr["latent_substantive_hours"])
            for tr in truth
            if sev_by_id[tr["case_id"]] == sev
        ]
        sev_latent_medians[sev] = round(float(np.median(vals)), 2)

    # Single-feature R^2 on log(observed_duration_hours) in TRAIN
    log_y = np.log(np.array([float(r["observed_duration_hours"]) for r in train_cases]))
    r2_by_feature: dict[str, float] = {}
    for feat in ("domain_id", "severity_tier", "jurisdiction_tier", "has_initial_evidence"):
        grp_vals: dict[str, list[float]] = defaultdict(list)
        for r, ly in zip(train_cases, log_y, strict=True):
            grp_vals[str(r[feat])].append(float(ly))
        ss_tot = float(np.sum((log_y - np.mean(log_y)) ** 2))
        ss_between = sum(
            len(vs) * ((np.mean(vs) - float(np.mean(log_y))) ** 2) for vs in grp_vals.values()
        )
        r2_by_feature[feat] = round(ss_between / ss_tot, 4) if ss_tot > 0 else 0.0

    # Stress-scenario comparisons
    stress_comp: dict[str, Any] = {}
    for sdir in sorted((v2_1_root_dir / "stress").iterdir()):
        sm = json.loads((sdir / "dataset_manifest.json").read_text(encoding="utf-8"))
        scases = pq.read_table(sdir / "baseline_cases.parquet").to_pylist()
        stargs = pq.read_table(sdir / "censor_aware_targets.parquet").to_pylist()
        km_s = fit_train_only_censoring_km(scases)
        sw = np.array(
            [float(r["ipcw_substantive_event_weight"]) for r in stargs if r["event_observed"]]
        )
        stress_comp[sm["scenario_id"]] = {
            **_subgroup_stats(scases),
            "hazard_family": sm["hazard_family"],
            "max_ipcw_event_weight": round(float(np.max(sw)), 3),
            "g_720h_global": round(km_s.eval_survival("GLOBAL", 720.0), 4),
        }

    # Generate gitignored SVG visualizations under v2_1/eda_plots/
    plots_dir = v2_1_root_dir / "eda_plots"
    plots_dir.mkdir(parents=True, exist_ok=True)
    (plots_dir / "km_survival_by_domain.svg").write_text(
        _svg_line_chart(
            title="Kaplan-Meier Cause-Specific Survival S(t) (TRAIN Split Only)",
            subtitle="V2.1 Synthetic Cohort — Event: Substantive Resolution",
            x_label="Elapsed Hours Since Registration",
            y_label="Survival Probability S(t)",
            series=km_series,
            x_max=2160.0,
        ),
        encoding="utf-8",
    )
    (plots_dir / "censoring_km_by_domain.svg").write_text(
        _svg_line_chart(
            title="Administrative Censoring Survival G(t) = P(C > t) (TRAIN Split)",
            subtitle="Domain-stratified censoring windows diverge sharply past 720h",
            x_label="Hours Since Registration",
            y_label="Unclipped G(t)",
            series=cens_series,
            x_max=2160.0,
        ),
        encoding="utf-8",
    )
    cif_pts = [
        (
            "CIF: Substantive",
            "#059669",
            [(h, float(overall_cif.eval_at(h)["cif_substantive"])) for h in grid],
        ),
        (
            "Naive 1 - KM (Biased)",
            "#dc2626",
            [(h, float(overall_cif.eval_at(h)["naive_cs_substantive"])) for h in grid],
        ),
        (
            "CIF: Competing Exits",
            "#7c3aed",
            [(h, float(overall_cif.eval_at(h)["cif_competing"])) for h in grid],
        ),
    ]
    (plots_dir / "aalen_johansen_cif.svg").write_text(
        _svg_line_chart(
            title="Aalen-Johansen Cumulative Incidence vs Naive Cause-Specific 1 - KM",
            subtitle=("Naive 1 - KM overestimates substantive probability by ignoring exits"),
            x_label="Hours Since Registration",
            y_label="Cumulative Probability",
            series=cif_pts,
            x_max=2160.0,
        ),
        encoding="utf-8",
    )
    dom_bars = [
        (dom[:10], float(st["observed_median_h"]), palette[dom])
        for dom, st in stratified["domain_id"].items()
    ]
    (plots_dir / "domain_median_durations.svg").write_text(
        _svg_bar_chart(
            title="Observed Median Exit Duration by Canonical Domain (TRAIN+CAL+VAL)",
            subtitle="Simulated values only — NOT empirical Indian resolution times",
            bars=dom_bars,
            y_label="Hours",
        ),
        encoding="utf-8",
    )
    stress_bars = [
        (k[:14], float(v["admin_censoring_rate"]) * 100.0, "#2563eb")
        for k, v in stress_comp.items()
    ]
    (plots_dir / "stress_scenario_comparison.svg").write_text(
        _svg_bar_chart(
            title="Administrative Censoring Rate (%) Across V2.1 Stress Scenarios",
            subtitle="500-case deterministic cohorts per scenario",
            bars=stress_bars,
            y_label="Censoring %",
        ),
        encoding="utf-8",
    )

    report = {
        "t03_before_audit": t03_audit,
        "t04_after_audit": t04_audit,
        "km_by_domain_train": km_by_domain,
        "aalen_johansen_cif_by_domain_train": cif_by_domain,
        "overall_train_aalen_johansen": {
            f"{int(h)}h": overall_cif.eval_at(h) for h in (72.0, 168.0, 720.0, 1440.0)
        },
        "stratified_dev_summary": stratified,
        "milestone_sla_summary": {k: dict(v) for k, v in mile_summary.items()},
        "ipcw_diagnostics": ipcw_diag,
        "non_circularity": {
            "deadline_proximity_density_0_5h": spike_checks,
            "severity_latent_medians_diagnostic_only": sev_latent_medians,
            "single_feature_log_y_r2_train": r2_by_feature,
        },
        "stress_scenario_comparison": stress_comp,
        "plots_generated": sorted(p.name for p in plots_dir.glob("*.svg")),
    }
    out_json = v2_1_root_dir / "eda_audit_report.json"
    out_json.write_text(json.dumps(report, indent=2, default=str) + "\n", encoding="utf-8")
    return report
