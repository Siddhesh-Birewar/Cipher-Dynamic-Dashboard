from __future__ import annotations

import math
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest
from ml.resolution_prediction.eda import (
    audit_exported_cohort,
    compute_aalen_johansen_cif,
    compute_ipcw_diagnostics,
    compute_kaplan_meier_and_nelson_aalen,
)
from ml.resolution_prediction.generator import PROSPECTIVE_LANDMARK_HOURS, generate_v2_cohort
from ml.resolution_prediction.leakage import (
    LeakageViolationError,
    TemporalSplitBoundaries,
    validate_snapshot_partition_isolation,
)
from ml.resolution_prediction.preprocessing import (
    build_censor_aware_targets,
    export_v2_artifacts,
    fit_train_only_censoring_km,
)
from ml.resolution_prediction.simulator_config import build_default_v2_simulator_config
from ml.resolution_prediction.tests.test_t02_validation import _sample_snapshot


def test_prospective_landmark_scheduling_and_officer_assignment() -> None:
    cfg = build_default_v2_simulator_config()
    bundle = generate_v2_cohort(cfg, num_cases=400)
    obs_by_case = {r["case_id"]: float(r["observed_duration_hours"]) for r in bundle.case_rows}

    landmark_set = set(PROSPECTIVE_LANDMARK_HOURS)
    for cp in bundle.checkpoint_feature_rows:
        t0 = float(cp["elapsed_at_observation_hours"])
        assert t0 in landmark_set
        assert obs_by_case[cp["case_id"]] > t0

    # Officer assignment latency draws in [0.25, 6.0] without clamping to 0.4 * Y
    early_cases = {cid for cid, y in obs_by_case.items() if 6.0 < y <= 15.0}
    early_assign = [
        float(e["elapsed_hours"])
        for e in bundle.lifecycle_event_rows
        if e["event_type"] == "OFFICER_ASSIGNED" and e["case_id"] in early_cases
    ]
    if early_assign:
        # At least some early 6-15h cases must receive assignments > 0.4 * 6.0 = 2.4h cleanly
        assert max(early_assign) <= 6.0
        assert any(a > 2.4 for a in early_assign)


def test_strict_non_overlapping_ascertainment_cutoffs() -> None:
    cfg = build_default_v2_simulator_config()
    bundle = generate_v2_cohort(cfg, num_cases=300)

    by_split = {
        sp: [r for r in bundle.case_rows if r["split"] == sp]
        for sp in ("TRAIN", "CAL", "VAL", "TEST")
    }
    assert max(r["observed_end_at"] for r in by_split["TRAIN"]) < min(
        r["registered_at"] for r in by_split["CAL"]
    )
    assert max(r["observed_end_at"] for r in by_split["CAL"]) < min(
        r["registered_at"] for r in by_split["VAL"]
    )
    assert max(r["observed_end_at"] for r in by_split["VAL"]) < min(
        r["registered_at"] for r in by_split["TEST"]
    )

    # Explicitly verify LeakageViolationError fires if an observation extends past split cutoff
    reg = datetime(2026, 4, 10, 0, 0, tzinfo=UTC)
    late_snap = _sample_snapshot(
        case_id="CASE_LATE",
        group_id="GRP_LATE",
        split="TRAIN",
        registered_at=reg,
        observation_at=datetime(2026, 9, 5, 0, 0, tzinfo=UTC),
    )
    bounds = TemporalSplitBoundaries(
        train_end_utc=datetime(2026, 6, 30, tzinfo=UTC),
        cal_end_utc=datetime(2026, 10, 31, tzinfo=UTC),
        val_end_utc=datetime(2027, 2, 15, tzinfo=UTC),
        test_end_utc=datetime(2027, 6, 30, tzinfo=UTC),
        train_ascertainment_utc=datetime(2026, 8, 31, tzinfo=UTC),
        cal_ascertainment_utc=datetime(2026, 12, 31, tzinfo=UTC),
        val_ascertainment_utc=datetime(2027, 4, 15, tzinfo=UTC),
        test_ascertainment_utc=datetime(2027, 9, 15, tzinfo=UTC),
    )
    with pytest.raises(LeakageViolationError, match="train_ascertainment_utc"):
        validate_snapshot_partition_isolation([late_snap], boundaries=bounds)


def test_km_and_nelson_aalen_numerical_correctness_with_ties() -> None:
    # Tied time t=10: one observed event + one right-censored row -> n_risk(10) = 4, d(10) = 1
    durations = np.array([10.0, 10.0, 20.0, 30.0])
    events = np.array([True, False, True, True])
    res = compute_kaplan_meier_and_nelson_aalen(durations, events)

    at_10 = res.eval_at(10.0)
    assert at_10["n_at_risk"] == 4
    assert math.isclose(float(at_10["survival"]), 0.75, rel_tol=1e-9)
    assert math.isclose(float(at_10["nelson_aalen"]), 0.25, rel_tol=1e-9)

    at_20 = res.eval_at(20.0)
    # At t=20: n_risk = 2, d = 1 -> S(20) = 0.75 * 0.5 = 0.375; H(20) = 0.25 + 0.5 = 0.75
    assert math.isclose(float(at_20["survival"]), 0.375, rel_tol=1e-9)
    assert math.isclose(float(at_20["nelson_aalen"]), 0.75, rel_tol=1e-9)
    assert (
        0.0
        <= float(at_20["ci_lower"])
        <= float(at_20["survival"])
        <= float(at_20["ci_upper"])
        <= 1.0
    )


def test_aalen_johansen_cif_exact_math() -> None:
    # Competing event (cause=2) at t=10, substantive (cause=1) at t=20 & t=40, censored at t=30
    durations = np.array([10.0, 20.0, 30.0, 40.0])
    causes = np.array([2, 1, 0, 1])
    cif = compute_aalen_johansen_cif(durations, causes)

    at_40 = cif.eval_at(40.0)
    # Probability conservation: CIF_1 + CIF_2 + S_all == 1.0
    total_mass = (
        float(at_40["cif_substantive"])
        + float(at_40["cif_competing"])
        + float(at_40["overall_survival"])
    )
    assert math.isclose(total_mass, 1.0, abs_tol=1e-6)
    # Naive 1 - KM(cs) ignores competing risk 10.0 -> strictly overestimates CIF_1
    assert float(at_40["naive_cs_substantive"]) > float(at_40["cif_substantive"])


def test_ipcw_left_limit_ties_and_unsupported_horizons() -> None:
    # Construct 4 TRAIN rows with event at t=50 and tied censoring at t=50
    rows = [
        {
            "split": "TRAIN",
            "domain_id": "CYBERCRIME",
            "observed_duration_hours": 50.0,
            "censoring_mechanism": "NON_INFORMATIVE_ADMINISTRATIVE_CUTOFF",
        },
        {
            "split": "TRAIN",
            "domain_id": "CYBERCRIME",
            "observed_duration_hours": 50.0,
            "censoring_mechanism": "NOT_CENSORED_EVENT_OBSERVED",
        },
        {
            "split": "TRAIN",
            "domain_id": "CYBERCRIME",
            "observed_duration_hours": 100.0,
            "censoring_mechanism": "NOT_CENSORED_EVENT_OBSERVED",
        },
        {
            "split": "TRAIN",
            "domain_id": "CYBERCRIME",
            "observed_duration_hours": 120.0,
            "censoring_mechanism": "NON_INFORMATIVE_ADMINISTRATIVE_CUTOFF",
        },
    ]
    km = fit_train_only_censoring_km(rows, g_floor=0.05, min_risk_set=1)
    # Left-limit at exact tied censoring t=50^- equals 1.0; post-censor t=60 drops to 0.75!
    g_clip_50_minus, g_raw_50_minus, _ = km.eval_left_limit("CYBERCRIME", 50.0)
    assert math.isclose(g_raw_50_minus, 1.0, rel_tol=1e-9)
    assert math.isclose(g_clip_50_minus, 1.0, rel_tol=1e-9)
    g_clip_60_minus, g_raw_60_minus, _ = km.eval_left_limit("CYBERCRIME", 60.0)
    assert math.isclose(g_raw_60_minus, 0.75, rel_tol=1e-9)
    assert math.isclose(g_clip_60_minus, 0.75, rel_tol=1e-9)

    # Unsupported horizon t=2160h (> max_obs=120h) MUST NOT report supported even with g_floor!
    sup_2160, raw_2160, n_risk_2160 = km.is_horizon_supported("CYBERCRIME", 2160.0)
    assert sup_2160 is False
    assert raw_2160 == 0.0
    assert n_risk_2160 == 0


def test_exported_t04_artifact_integrity_and_horizon_support(tmp_path: Path) -> None:
    cfg = build_default_v2_simulator_config()
    bundle = generate_v2_cohort(cfg, num_cases=300)
    export_v2_artifacts(bundle, output_dir=tmp_path, repro_command="pytest-t04")

    audit = audit_exported_cohort(tmp_path)
    assert audit["operational_training_eligible_rows"] == 0
    assert audit["non_synthetic_rows"] == 0
    assert audit["duplicate_ids"] == {
        "cases": 0,
        "intake_snapshots": 0,
        "checkpoint_snapshots": 0,
    }
    assert audit["non_finite_float_count"] == 0
    assert audit["latent_leak_cols"] == []
    assert audit["cross_split_case_overlaps"] == 0
    assert audit["cross_split_group_overlaps"] == 0
    assert audit["has_explicit_ascertainment_cutoffs"] is True
    assert audit["outcome_overlap_past_next_split_count"] == 0
    assert audit["lifecycle_event_past_ascertainment_count"] == 0
    assert audit["checkpoint_strictly_prior_to_exit"] is True
    assert audit["false_negative_unknown_milestones"] == 0

    targets, _ = build_censor_aware_targets(bundle)
    diag = compute_ipcw_diagnostics(bundle.case_rows, targets)
    assert "CYBERCRIME" in diag["horizon_ipcw_summary"]["2160h"]["unsupported_domains"]
