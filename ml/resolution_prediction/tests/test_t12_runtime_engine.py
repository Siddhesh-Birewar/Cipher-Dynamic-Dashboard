from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from ml.resolution_prediction.applicability import run_t11_applicability_audit
from ml.resolution_prediction.baselines import run_t06_baselines
from ml.resolution_prediction.calibration import run_t10_calibration
from ml.resolution_prediction.cli import run_v2_generation
from ml.resolution_prediction.eda import run_full_eda_and_audit
from ml.resolution_prediction.features import build_and_export_feature_matrices
from ml.resolution_prediction.nonlinear import run_t07_experiments
from ml.resolution_prediction.runtime_engine import (
    HybridResolutionEngine,
    OperationalAuthorizationError,
    RuntimeBundleError,
    _assert_not_test_path,
    mint_server_research_authorization,
    run_t12_runtime_packaging_and_benchmark,
)
from ml.resolution_prediction.survival import run_t08_survival_experiments


def _sample_intake(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "grievance_id": "GRV-T12-001",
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
        "police_pendency_prior_pct": 31.0,
        "recovery_rate_prior_pct": 42.0,
        "record_provenance": "RESEARCH_EVALUATION",
    }
    base.update(overrides)
    return base


def _sample_checkpoint(**overrides: object) -> dict[str, object]:
    base = _sample_intake(
        mode="checkpoint",
        elapsed_at_observation_hours=168.0,
        stage_count_at_observation=3,
        evidence_supplemented_by_t0=True,
        clarifications_requested_by_t0=1,
    )
    base.update(overrides)
    return base


def test_t12_end_to_end_bundle_parity_bypass_prevention_and_provenance(
    tmp_path: Path,
) -> None:
    with pytest.raises(RuntimeBundleError, match="Blocked forbidden TEST"):
        _assert_not_test_path(Path("/tmp/features/checkpoint_test_targets.parquet"))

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
    rtdir = cohort_dir / "t12_runtime_bundle"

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
    run_t11_applicability_audit(
        features_dir=fdir,
        baselines_dir=bdir,
        t08_dir=t8dir,
        calibration_dir=caldir,
        output_dir=appdir,
    )
    bench = run_t12_runtime_packaging_and_benchmark(
        features_dir=fdir,
        baselines_dir=bdir,
        t08_dir=t8dir,
        calibration_dir=caldir,
        applicability_dir=appdir,
        output_dir=rtdir,
        quick=True,
    )
    assert bench["operational_status"] == "UNAVAILABLE"
    assert bench["test_remained_sealed"] is True
    assert bench["parity_verification"]["single_vs_batch_max_abs_diff"] <= 1e-12
    assert bench["parity_verification"]["concurrency_4_workers_exact_match"] is True
    assert bench["size_reduction_ratio"] > 1.0
    assert not any(rtdir.glob("*.pkl")) and not any(rtdir.glob("*.joblib"))

    rel_path = cohort_dir / "t13_release" / "trusted_release_v2_1_t13.json"
    engine = HybridResolutionEngine.from_bundle_dir(
        rtdir,
        trusted_release_path=rel_path,
        require_trusted_release=True,
    )
    srv_auth = mint_server_research_authorization(environment="test")

    # 1. Operational authorization bypass must be impossible
    with pytest.raises(OperationalAuthorizationError):
        engine.predict_single(_sample_intake(), allow_operational_override=True)
    with pytest.raises(OperationalAuthorizationError):
        engine.predict_batch([_sample_intake()], allow_operational_override=True)

    # 2. Primary PROPERTY_THEFT intake: operational UNAVAILABLE + research diagnostics exact
    batch_inputs = [
        _sample_intake(),
        _sample_intake(
            grievance_id="GRV-CYBER-1",
            domain_id="CYBERCRIME",
            workspace_id="CYBERCRIME_WORKSPACE",
            category_id="CYBER_FINANCIAL_FRAUD",
        ),
        _sample_intake(
            grievance_id="GRV-FALLBACK-1",
            prior_resolution_basis="MISSING",
            police_pendency_prior_pct=None,
        ),
        _sample_intake(
            grievance_id="GRV-SG-1",
            domain_id="CHILD_PROTECTION",
            workspace_id="CHILD_PROTECTION",
            category_id="RESTRICTED_CSAM",
            prior_resolution_basis="MISSING",
            police_pendency_prior_pct=None,
            recovery_rate_prior_pct=None,
        ),
    ]
    in_batch = engine.predict_batch(
        batch_inputs,
        include_research_diagnostics=True,
        research_authorization=srv_auth,
    )
    for i, rec_res in enumerate(in_batch):
        assert rec_res.operational_contract.availability_status == "UNAVAILABLE"
        assert rec_res.operational_contract.prediction_source == "NONE"
        assert rec_res.operational_contract.sla_breach_probability is None
        assert rec_res.operational_contract.is_demo is False
        assert rec_res.operational_contract.is_synthetic_bundle is True
        single = engine.predict_single(
            batch_inputs[i],
            include_research_diagnostics=True,
            research_authorization=srv_auth,
        )
        assert single.applicability.gate_decision_status == (
            rec_res.applicability.gate_decision_status
        )
        if single.research_diagnostics and rec_res.research_diagnostics:
            s_map = single.research_diagnostics.cause_specific_survival_probs
            b_map = rec_res.research_diagnostics.cause_specific_survival_probs
            assert set(s_map.keys()) == set(b_map.keys())
            for hk, s_val in s_map.items():
                b_val = b_map[hk]
                if s_val is None or b_val is None:
                    assert s_val is None and b_val is None
                else:
                    assert abs(s_val - b_val) <= 1e-12

    # Cybercrime 720h and 2160h gated to None
    r_cyber = in_batch[1]
    assert r_cyber.applicability.gate_decision_status == "LIMITED"
    assert r_cyber.research_diagnostics is not None
    assert r_cyber.research_diagnostics.cause_specific_survival_probs["720"] is None
    assert r_cyber.research_diagnostics.cause_specific_survival_probs["2160"] is None
    assert r_cyber.research_diagnostics.competing_risk_overall_survival["720"] is None

    # Synthetic fallback provenance check
    r_fb = in_batch[2]
    assert r_fb.applicability.gate_decision_status == "LIMITED"
    assert r_fb.research_diagnostics is not None
    assert r_fb.research_diagnostics.provenance.is_synthetic is True
    assert r_fb.research_diagnostics.provenance.is_demo is False
    assert r_fb.research_diagnostics.provenance.is_training_eligible_operational is False
    assert (
        r_fb.research_diagnostics.provenance.fallback_origin
        == "SYNTHETIC_V2_TRAIN_AALEN_JOHANSEN_NOT_OPERATIONAL"
    )
    assert r_fb.research_diagnostics.uncertainty_intervals["p25-p75"].available is False

    # Safeguarding completely abstained
    r_sg = in_batch[3]
    assert r_sg.applicability.gate_decision_status == "UNAVAILABLE"
    assert r_sg.research_diagnostics is None

    # 3. Checkpoint landmark ownership & cybercrime remaining followup horizon cap
    r_cp_168 = engine.predict_single(
        _sample_checkpoint(elapsed_at_observation_hours=168.0),
        include_research_diagnostics=True,
        research_authorization=srv_auth,
    )
    assert (
        r_cp_168.applicability.ownership.survival_curve_owner
        == "t08_static_conditional_loglogistic"
    )
    assert (
        r_cp_168.applicability.ownership.interval_owner
        == "t08_checkpoint_dedicated_loglogistic"
    )
    r_cp_336_cy = engine.predict_single(
        _sample_checkpoint(
            domain_id="CYBERCRIME",
            workspace_id="CYBERCRIME_WORKSPACE",
            category_id="CYBER_HARASSMENT_SOCIAL",
            elapsed_at_observation_hours=336.0,
        ),
        include_research_diagnostics=True,
        research_authorization=srv_auth,
    )
    assert (
        r_cp_336_cy.applicability.ownership.survival_curve_owner
        == "t08_checkpoint_dedicated_loglogistic"
    )
    assert r_cp_336_cy.research_diagnostics is not None
    assert r_cp_336_cy.research_diagnostics.cause_specific_survival_probs["720"] is None
    assert r_cp_336_cy.research_diagnostics.uncertainty_intervals["p25-p75"].available is False

    # 4. Concurrent multi-thread deterministic inference (default operational-safe path)
    payloads = [_sample_intake(grievance_id=f"CONC-{k}") for k in range(16)]
    with ThreadPoolExecutor(max_workers=4) as ex:
        res_t = list(ex.map(engine.predict_single, payloads))
    assert all(r.operational_contract.availability_status == "UNAVAILABLE" for r in res_t)
    assert all(r.research_diagnostics is None for r in res_t)

    # 5. Tamper & security rejection checks on loaded bundle
    bad_sec = json.loads((rtdir / "runtime_bundle_v2_1_t12.json").read_text(encoding="utf-8"))
    bad_sec["runtime_security_policy"]["operational_predictions_enabled"] = True
    with pytest.raises(OperationalAuthorizationError):
        HybridResolutionEngine(bad_sec)

    bad_pkl = json.loads((rtdir / "runtime_bundle_v2_1_t12.json").read_text(encoding="utf-8"))
    bad_pkl["runtime_security_policy"]["allow_pickle_or_joblib"] = True
    with pytest.raises(RuntimeBundleError, match="pickle/joblib"):
        HybridResolutionEngine(bad_pkl)

    b_file = rtdir / "runtime_bundle_v2_1_t12.json"
    b_file.write_text(b_file.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(RuntimeBundleError, match="SHA-256 mismatch"):
        HybridResolutionEngine.from_bundle_dir(rtdir)


def test_t12_local_v2_1_runtime_bundle_integrity_and_parity() -> None:
    root = Path(__file__).resolve().parents[2] / "artifacts" / "resolution_prediction" / "v2_1"
    rtdir = root / "t12_runtime_bundle"
    reldir = root / "t13_release" / "trusted_release_v2_1_t13.json"
    if not (rtdir / "runtime_bundle_v2_1_t12.json").exists() or not reldir.exists():
        pytest.skip("Local full v2_1 T12/T13 artifacts not present on CI runner")

    engine = HybridResolutionEngine.from_bundle_dir(
        rtdir,
        trusted_release_path=reldir,
        require_trusted_release=True,
    )
    srv_auth = mint_server_research_authorization(environment="test")
    res_default = engine.predict_single(_sample_intake())
    assert res_default.operational_contract.availability_status == "UNAVAILABLE"
    assert res_default.research_diagnostics is None

    res = engine.predict_single(
        _sample_intake(),
        include_research_diagnostics=True,
        research_authorization=srv_auth,
    )
    assert res.research_diagnostics is not None
    for hk in ("24", "72", "168", "720"):
        s_all = res.research_diagnostics.competing_risk_overall_survival[hk]
        assert s_all is not None
        f_sum = sum(
            res.research_diagnostics.competing_risk_cif_by_cause[c][hk] or 0.0
            for c in res.research_diagnostics.competing_risk_cif_by_cause
        )
        assert abs(s_all + f_sum - 1.0) < 1e-8
