from __future__ import annotations

import json
import math
from pathlib import Path

import pytest
from ml.resolution_prediction.applicability import (
    ApplicabilityArtifactError,
    _assert_not_test_path,
    evaluate_applicability,
    run_t11_applicability_audit,
    verify_and_load_applicability_policy,
)
from ml.resolution_prediction.baselines import (
    run_t06_baselines,
    verify_and_load_feature_artifacts,
)
from ml.resolution_prediction.calibration import run_t10_calibration
from ml.resolution_prediction.cli import run_v2_generation
from ml.resolution_prediction.eda import run_full_eda_and_audit
from ml.resolution_prediction.features import build_and_export_feature_matrices
from ml.resolution_prediction.nonlinear import run_t07_experiments
from ml.resolution_prediction.survival import run_t08_survival_experiments


def _clean_intake_payload(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "grievance_id": "GRV-T11-001",
        "mode": "intake",
        "domain_id": "PROPERTY_THEFT",
        "workspace_id": "GENERAL_GRIEVANCES",
        "category_id": "PROPERTY_THEFT_OTHER",
        "sub_cohort_tag": "STANDARD",
        "severity_tier": "MEDIUM",
        "jurisdiction_tier": "STATE_UT",
        "resolved_state": "Maharashtra",
        "prior_resolution_basis": "EXACT_STATE",
        "intake_channel": "PORTAL",
        "has_initial_evidence": True,
        "police_pendency_prior_pct": 32.5,
        "recovery_rate_prior_pct": 41.0,
    }
    base.update(overrides)
    return base


def _clean_checkpoint_payload(**overrides: object) -> dict[str, object]:
    base = _clean_intake_payload(
        mode="checkpoint",
        elapsed_at_observation_hours=72.0,
        stage_count_at_observation=2,
        evidence_supplemented_by_t0=True,
        clarifications_requested_by_t0=0,
    )
    base.update(overrides)
    return base


def test_t11_safeguarding_invalid_and_horizon_gates(tmp_path: Path) -> None:
    with pytest.raises(ApplicabilityArtifactError, match="Blocked forbidden TEST"):
        _assert_not_test_path(Path("/tmp/features/intake_test_features.parquet"))

    cohort_dir = tmp_path / "v2_1"
    run_v2_generation(output_dir=cohort_dir, baseline_cases=250, stress_cases=100)
    run_full_eda_and_audit(
        v2_baseline_dir=cohort_dir / "baseline",
        v2_1_root_dir=cohort_dir,
    )
    fdir = cohort_dir / "features"
    bdir = cohort_dir / "baselines"
    t7dir = cohort_dir / "t07_models"
    t8dir = cohort_dir / "t08_survival_models"
    caldir = cohort_dir / "t10_calibration"
    appdir = cohort_dir / "t11_applicability"

    build_and_export_feature_matrices(v2_1_root_dir=cohort_dir, output_dir=fdir)
    run_t06_baselines(features_dir=fdir, output_dir=bdir)
    run_t07_experiments(
        features_dir=fdir,
        baselines_dir=bdir,
        baseline_cases_path=cohort_dir / "baseline" / "baseline_cases.parquet",
        stress_dir=cohort_dir / "stress",
        output_dir=t7dir,
        quick=True,
    )
    run_t08_survival_experiments(
        features_dir=fdir,
        baselines_dir=bdir,
        baseline_cases_path=cohort_dir / "baseline" / "baseline_cases.parquet",
        stress_dir=cohort_dir / "stress",
        output_dir=t8dir,
        quick=True,
    )
    run_t10_calibration(
        features_dir=fdir,
        baselines_dir=bdir,
        t07_dir=t7dir,
        t08_dir=t8dir,
        baseline_cases_path=cohort_dir / "baseline" / "baseline_cases.parquet",
        output_dir=caldir,
        quick=True,
    )

    rep = run_t11_applicability_audit(
        features_dir=fdir,
        baselines_dir=bdir,
        t08_dir=t8dir,
        calibration_dir=caldir,
        output_dir=appdir,
    )
    assert rep["splits_audited"] == ["VAL", "CAL"]
    assert rep["preserved_untouched_splits"] == ["TEST"]
    assert rep["test_remained_sealed"] is True
    assert rep["operational_status"] == "UNAVAILABLE"

    _, in_tf, cp_tf = verify_and_load_feature_artifacts(fdir)
    cal_bundle = json.loads((caldir / "calibrator_v2_1_t10.json").read_text(encoding="utf-8"))

    # 1. Operational status stays strictly UNAVAILABLE even when gate is AVAILABLE
    dec_ok = evaluate_applicability(
        _clean_intake_payload(),
        transformer=in_tf,
        calibrator_bundle=cal_bundle,
    )
    assert dec_ok.gate_decision_status == "AVAILABLE"
    assert dec_ok.effective_availability_status == "UNAVAILABLE"
    assert dec_ok.runtime_contract_preview.availability_status == "UNAVAILABLE"
    assert dec_ok.supported_horizon_hours == [24, 72, 168, 720]
    assert dec_ok.horizons["2160"].status == "UNSUPPORTED"
    assert dec_ok.ownership.statutory_sla_breach_prediction == "UNIMPLEMENTED"

    # When T12-T14 preview toggle is explicitly enabled in unit tests, contract maps cleanly
    dec_preview = evaluate_applicability(
        _clean_intake_payload(),
        transformer=in_tf,
        calibrator_bundle=cal_bundle,
        operational_predictions_enabled=True,
    )
    assert dec_preview.effective_availability_status == "AVAILABLE"
    assert dec_preview.runtime_contract_preview.prediction_source == "SURVIVAL_MODEL"

    # 2. GENERAL_GRIEVANCES with structural None recovery_rate_prior_pct stays AVAILABLE
    dec_gg = evaluate_applicability(
        _clean_intake_payload(
            domain_id="GENERAL_GRIEVANCES",
            category_id="SENIOR_CITIZENS",
            sub_cohort_tag="SENIOR_CITIZENS",
            recovery_rate_prior_pct=None,
        ),
        transformer=in_tf,
        calibrator_bundle=cal_bundle,
    )
    assert dec_gg.gate_decision_status == "AVAILABLE"
    assert dec_gg.supported_horizon_hours == [24, 72, 168, 720]

    # 3. Safeguarding domains unconditionally blocked (even if operational flag flipped)
    for sg_dom, sg_ws, sg_cat in (
        ("CHILD_PROTECTION", "CHILD_PROTECTION", "RESTRICTED_CSAM"),
        ("WOMEN_SAFETY", "WOMEN_SAFETY", "RESTRICTED_WOMEN_HARASSMENT_ONLINE"),
    ):
        dec_sg = evaluate_applicability(
            _clean_intake_payload(
                domain_id=sg_dom,
                workspace_id=sg_ws,
                category_id=sg_cat,
                police_pendency_prior_pct=None,
                recovery_rate_prior_pct=None,
                prior_resolution_basis="MISSING",
            ),
            transformer=in_tf,
            calibrator_bundle=cal_bundle,
            operational_predictions_enabled=True,
        )
        assert dec_sg.gate_decision_status == "UNAVAILABLE"
        assert dec_sg.effective_availability_status == "UNAVAILABLE"
        assert dec_sg.safeguarding_blocked is True
        assert dec_sg.supported_horizon_hours == []
        assert dec_sg.ownership.prediction_source == "NONE"

    # 4. Terminal case, unknown taxonomy, negative/NaN numeric, bad intake checkpoint fields
    dec_term = evaluate_applicability(
        _clean_intake_payload(case_status="RESOLVED", is_terminal=True),
        transformer=in_tf,
        calibrator_bundle=cal_bundle,
    )
    assert dec_term.gate_decision_status == "UNAVAILABLE"
    assert "TERMINAL_CASE_NO_REMAINING_DURATION" in dec_term.reason_codes

    dec_unk = evaluate_applicability(
        _clean_intake_payload(domain_id="UNKNOWN_DOMAIN"),
        transformer=in_tf,
        calibrator_bundle=cal_bundle,
    )
    assert dec_unk.gate_decision_status == "UNAVAILABLE"
    assert "INVALID_OR_UNKNOWN_TAXONOMY" in dec_unk.reason_codes

    dec_nan = evaluate_applicability(
        _clean_intake_payload(police_pendency_prior_pct=math.nan),
        transformer=in_tf,
        calibrator_bundle=cal_bundle,
    )
    assert dec_nan.gate_decision_status == "UNAVAILABLE"

    dec_leak = evaluate_applicability(
        _clean_intake_payload(elapsed_at_observation_hours=24.0),
        transformer=in_tf,
        calibrator_bundle=cal_bundle,
    )
    assert dec_leak.gate_decision_status == "UNAVAILABLE"
    assert any("LeakageViolationError" in rc for rc in dec_leak.reason_codes)

    # 5. Missing police prior -> routes cleanly to LIMITED empirical Aalen-Johansen fallback
    dec_mp = evaluate_applicability(
        _clean_intake_payload(
            prior_resolution_basis="MISSING",
            police_pendency_prior_pct=None,
        ),
        transformer=in_tf,
        calibrator_bundle=cal_bundle,
        operational_predictions_enabled=True,
    )
    assert dec_mp.gate_decision_status == "LIMITED"
    assert dec_mp.ownership.prediction_source == "HISTORICAL_MEDIAN"
    assert dec_mp.ownership.use_empirical_fallback_only is True
    assert dec_mp.ownership.survival_curve_owner == "t06_aalen_johansen_stratum_prior"
    assert dec_mp.ownership.interval_owner is None
    assert dec_mp.horizons["720"].status == "UNSUPPORTED"

    # 6. CYBERCRIME 720h blocked + subgroup low-ESS checkpoint interval suppression
    dec_cy_fin = evaluate_applicability(
        _clean_intake_payload(
            domain_id="CYBERCRIME",
            workspace_id="CYBERCRIME_WORKSPACE",
            category_id="CYBER_FINANCIAL_FRAUD",
        ),
        transformer=in_tf,
        calibrator_bundle=cal_bundle,
    )
    assert dec_cy_fin.gate_decision_status == "LIMITED"
    assert dec_cy_fin.horizons["720"].status == "UNSUPPORTED"
    assert dec_cy_fin.supported_horizon_hours == [24, 72, 168]

    dec_cy_low = evaluate_applicability(
        _clean_checkpoint_payload(
            domain_id="CYBERCRIME",
            workspace_id="CYBERCRIME_WORKSPACE",
            category_id="CYBER_HARASSMENT_SOCIAL",
        ),
        transformer=cp_tf,
        calibrator_bundle=cal_bundle,
    )
    assert dec_cy_low.gate_decision_status == "LIMITED"
    assert dec_cy_low.ownership.interval_owner is None
    assert (
        "SUBGROUP_CHECKPOINT_ESS_LT_50_SUPPRESSED"
        in dec_cy_low.ownership.interval_suppression_reasons
    )

    # 7. Checkpoint interval ownership resolution vs >336h abstention
    dec_early = evaluate_applicability(
        _clean_checkpoint_payload(elapsed_at_observation_hours=168.0),
        transformer=cp_tf,
        calibrator_bundle=cal_bundle,
    )
    assert dec_early.ownership.survival_curve_owner == "t08_static_conditional_loglogistic"
    assert dec_early.ownership.interval_owner == "t08_checkpoint_dedicated_loglogistic"

    dec_336 = evaluate_applicability(
        _clean_checkpoint_payload(elapsed_at_observation_hours=336.0),
        transformer=cp_tf,
        calibrator_bundle=cal_bundle,
    )
    assert dec_336.gate_decision_status == "LIMITED"
    assert dec_336.ownership.survival_curve_owner == "t08_checkpoint_dedicated_loglogistic"
    assert "LATE_LANDMARK_336H_CAUTION" in dec_336.reason_codes

    dec_gt336 = evaluate_applicability(
        _clean_checkpoint_payload(elapsed_at_observation_hours=400.0),
        transformer=cp_tf,
        calibrator_bundle=cal_bundle,
    )
    assert dec_gt336.gate_decision_status == "UNAVAILABLE"
    assert "LANDMARK_OUTSIDE_VALIDATED_RANGE_GT_336H" in dec_gt336.reason_codes

    # 8. Tamper rejection for T11 policy & T10 calibrator hashes
    pol = verify_and_load_applicability_policy(
        appdir, features_dir=fdir, calibration_dir=caldir
    )
    assert pol["operational_status"] == "UNAVAILABLE"

    cal_json = caldir / "calibrator_v2_1_t10.json"
    cal_json.write_text(cal_json.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(ApplicabilityArtifactError, match="tampered T10 calibrator"):
        verify_and_load_applicability_policy(appdir, features_dir=fdir, calibration_dir=caldir)


def test_t11_local_v2_1_audit_artifact_integrity() -> None:
    root = Path(__file__).resolve().parents[2] / "artifacts" / "resolution_prediction" / "v2_1"
    appdir = root / "t11_applicability"
    if not (appdir / "applicability_policy_v2_1_t11.json").exists():
        pytest.skip("Local full v2_1 T11 artifacts not present on CI runner")

    pol = verify_and_load_applicability_policy(
        appdir,
        features_dir=root / "features",
        calibration_dir=root / "t10_calibration",
    )
    assert pol["operational_status"] == "UNAVAILABLE"
    assert pol["test_remained_sealed"] is True

    rep = json.loads((appdir / "t11_gate_audit_report.json").read_text(encoding="utf-8"))
    for sp in ("VAL", "CAL"):
        for mode in ("intake", "checkpoint"):
            sub = rep["audit_by_split"][sp][mode]
            assert sub["safeguarding_mismatches"] == 0
            assert sub["effective_operational_counts"]["AVAILABLE"] == 0
            assert sub["effective_operational_counts"]["LIMITED"] == 0
            assert sub["effective_operational_counts"]["UNAVAILABLE"] == sub["total_rows"]
