from __future__ import annotations

import dataclasses
import hashlib
import hmac
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from ml.resolution_prediction.applicability import run_t11_applicability_audit
from ml.resolution_prediction.baselines import run_t06_baselines
from ml.resolution_prediction.calibration import run_t10_calibration
from ml.resolution_prediction.cli import run_v2_generation
from ml.resolution_prediction.eda import run_full_eda_and_audit
from ml.resolution_prediction.features import (
    LifecycleFeatureTransformer,
    build_and_export_feature_matrices,
)
from ml.resolution_prediction.nonlinear import run_t07_experiments
from ml.resolution_prediction.runtime_engine import (
    _DEFAULT_DEV_RESEARCH_HMAC_KEY,
    HybridResolutionEngine,
    OperationalAuthorizationError,
    ResearchPreviewAuthorization,
    RuntimeBundleError,
    _auth_signing_message,
    _strict_json_loads,
    _validate_safe_bundle_dir,
    mint_server_research_authorization,
    run_t12_runtime_packaging_and_benchmark,
    sanitize_operational_log_record,
    verify_server_research_authorization,
)
from ml.resolution_prediction.runtime_transforms import RuntimeFeatureTransformer
from ml.resolution_prediction.survival import run_t08_survival_experiments


def _payload(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "grievance_id": "GRV-SEC-001",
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
        "police_pendency_prior_pct": 32.0,
        "recovery_rate_prior_pct": 44.0,
    }
    base.update(overrides)
    return base


def test_t13_strict_json_duplicate_nan_and_unsafe_path_guards(tmp_path: Path) -> None:
    with pytest.raises(RuntimeBundleError, match="duplicate key"):
        _strict_json_loads('{"a": 1, "a": 2}')
    with pytest.raises(RuntimeBundleError, match="non-finite"):
        _strict_json_loads('{"x": NaN}')
    with pytest.raises(RuntimeBundleError, match="non-finite"):
        _strict_json_loads('{"x": Infinity}')
    with pytest.raises(RuntimeBundleError, match="Malformed JSON"):
        _strict_json_loads("{bad json")

    with pytest.raises(RuntimeBundleError, match="traversal"):
        _validate_safe_bundle_dir(tmp_path / ".." / "escape")

    bad_dir = tmp_path / "bad_bundle"
    bad_dir.mkdir()
    (bad_dir / "model.pkl").write_bytes(b"pickle")
    with pytest.raises(RuntimeBundleError, match="Unsafe artifact extension"):
        _validate_safe_bundle_dir(bad_dir)

    outside_dir = tmp_path / "other"
    outside_dir.mkdir()
    with pytest.raises(RuntimeBundleError, match="escapes allowed root"):
        _validate_safe_bundle_dir(outside_dir, allowed_root=bad_dir)


def test_t13_security_hardening_external_release_and_auth_enforcement(
    tmp_path: Path,
) -> None:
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
    run_t12_runtime_packaging_and_benchmark(
        features_dir=fdir,
        baselines_dir=bdir,
        t08_dir=t8dir,
        calibration_dir=caldir,
        applicability_dir=appdir,
        output_dir=rtdir,
        quick=True,
    )
    rel_path = cohort_dir / "t13_release" / "trusted_release_v2_1_t13.json"

    # 2.F: Require external release metadata strictly outside bundle_dir
    with pytest.raises(RuntimeBundleError, match="External trusted release metadata"):
        HybridResolutionEngine.from_bundle_dir(rtdir, require_trusted_release=True)

    inside_rel = rtdir / "sneaky_release.json"
    inside_rel.write_text(rel_path.read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(RuntimeBundleError, match="cannot reside inside bundle_dir"):
        HybridResolutionEngine.from_bundle_dir(
            rtdir, trusted_release_path=inside_rel, require_trusted_release=True
        )

    bad_rel = cohort_dir / "t13_release" / "bad_release.json"
    rel_obj = json.loads(rel_path.read_text(encoding="utf-8"))
    rel_obj["bundle_file_sha256"] = "0" * 64
    bad_rel.write_text(json.dumps(rel_obj), encoding="utf-8")
    with pytest.raises(RuntimeBundleError, match="external trusted release"):
        HybridResolutionEngine.from_bundle_dir(
            rtdir, trusted_release_path=bad_rel, require_trusted_release=True
        )

    engine = HybridResolutionEngine.from_bundle_dir(
        rtdir,
        trusted_release_path=rel_path,
        require_trusted_release=True,
        allowed_root=cohort_dir,
    )

    # 2.A: Research diagnostics disabled by default on default operational payload
    r_def = engine.predict_single(_payload())
    assert r_def.research_diagnostics is None
    assert r_def.operational_contract.availability_status == "UNAVAILABLE"
    assert r_def.operational_contract.prediction_source == "NONE"

    # 2.B: Unauthenticated or forged research authorization must fail closed
    with pytest.raises(OperationalAuthorizationError):
        engine.predict_single(
            _payload(record_provenance="SYNTHETIC_DEMO"),
            include_research_diagnostics=True,
            research_authorization=None,
        )
    forged = ResearchPreviewAuthorization(
        environment="dev",
        issued_by="spoofed",
        issued_at_utc="2026-12-06T00:00:00+00:00",
        expires_at_utc="2099-01-01T00:00:00+00:00",
        signature_hmac_sha256="deadbeef",
    )
    with pytest.raises(OperationalAuthorizationError, match="signature"):
        engine.predict_single(
            _payload(record_provenance="SYNTHETIC_DEMO"),
            include_research_diagnostics=True,
            research_authorization=forged,
        )

    # 2.B2: Expired or mismatched-grievance/snapshot token must fail closed
    exp_sig = hmac.new(
        _DEFAULT_DEV_RESEARCH_HMAC_KEY,
        _auth_signing_message(
            environment="dev",
            issued_by="cipher.server.research_gate",
            issued_at_utc="2020-01-01T00:00:00+00:00",
            expires_at_utc="2020-01-01T00:01:00+00:00",
            operation="research_preview",
            grievance_id="GRV-SEC-001",
            snapshot_sha256="snap-abc",
        ),
        hashlib.sha256,
    ).hexdigest()
    expired_auth = ResearchPreviewAuthorization(
        environment="dev",
        issued_by="cipher.server.research_gate",
        issued_at_utc="2020-01-01T00:00:00+00:00",
        expires_at_utc="2020-01-01T00:01:00+00:00",
        operation="research_preview",
        grievance_id="GRV-SEC-001",
        snapshot_sha256="snap-abc",
        signature_hmac_sha256=exp_sig,
    )
    with pytest.raises(OperationalAuthorizationError, match="expired"):
        engine.predict_single(
            _payload(record_provenance="SYNTHETIC_DEMO"),
            include_research_diagnostics=True,
            research_authorization=expired_auth,
        )

    snap_auth = mint_server_research_authorization(
        environment="dev",
        grievance_id="GRV-SEC-001",
        snapshot_sha256="snap-expected",
        ttl_seconds=60,
    )
    with pytest.raises(OperationalAuthorizationError, match="snapshot_sha256"):
        verify_server_research_authorization(
            snap_auth,
            expected_grievance_id="GRV-SEC-001",
            expected_snapshot_sha256="snap-other",
        )

    bound_auth = mint_server_research_authorization(
        environment="dev",
        grievance_id="GRV-OTHER-999",
        snapshot_sha256="snap-other",
        ttl_seconds=60,
    )
    with pytest.raises(OperationalAuthorizationError, match="grievance_id"):
        engine.predict_single(
            _payload(record_provenance="SYNTHETIC_DEMO"),
            include_research_diagnostics=True,
            research_authorization=bound_auth,
        )

    # 2.B3: Authorized synthetic inference maintains float64 conservation <= 1e-12
    good_auth = mint_server_research_authorization(
        environment="dev",
        grievance_id="GRV-SEC-001",
        ttl_seconds=60,
    )
    r_synth = engine.predict_single(
        _payload(record_provenance="SYNTHETIC_DEMO"),
        include_research_diagnostics=True,
        research_authorization=good_auth,
    )
    assert r_synth.research_diagnostics is not None
    parsed = json.loads(r_synth.model_dump_json())
    diag_parsed = parsed["research_diagnostics"]
    for hk in ("24", "72", "168"):
        s_all = diag_parsed["competing_risk_overall_survival"][hk]
        cif_sum = sum(
            float(diag_parsed["competing_risk_cif_by_cause"][c][hk] or 0.0)
            for c in diag_parsed["competing_risk_cif_by_cause"]
        )
        assert abs(s_all + cif_sum - 1.0) <= 1e-12

    # 2.C: Valid server token MUST STILL reject OPERATIONAL records
    srv_auth = mint_server_research_authorization(environment="dev")
    with pytest.raises(OperationalAuthorizationError, match="OPERATIONAL"):
        engine.predict_single(
            _payload(record_provenance="OPERATIONAL"),
            include_research_diagnostics=True,
            research_authorization=srv_auth,
        )

    # 2.E: Safeguarding operational responses & logs must omit specific domain & research data
    r_sg = engine.predict_single(
        _payload(
            domain_id="CHILD_PROTECTION",
            workspace_id="CHILD_PROTECTION",
            category_id="RESTRICTED_CSAM",
            police_pendency_prior_pct=None,
            recovery_rate_prior_pct=None,
            prior_resolution_basis="MISSING",
        )
    )
    assert "CHILD_PROTECTION" not in r_sg.operational_contract.unavailable_reason
    assert r_sg.research_diagnostics is None
    log_rec = sanitize_operational_log_record(r_sg)
    assert set(log_rec.keys()) == {
        "grievance_id",
        "mode",
        "availability_status",
        "prediction_source",
        "supported_domain",
        "model_version",
        "unavailable_reason",
    }

    # 2.H: Verify clean runtime subprocess imports ZERO offline ML dependencies
    repo_root = Path(__file__).resolve().parents[3]
    probe = (
        "import sys; "
        "from pathlib import Path; "
        "from ml.resolution_prediction.runtime_engine import "
        "HybridResolutionEngine, assert_safe_runtime_imports; "
        f"eng = HybridResolutionEngine.from_bundle_dir(Path({str(rtdir)!r}), "
        f"trusted_release_path=Path({str(rel_path)!r}), require_trusted_release=True); "
        "res = eng.predict_single({'grievance_id': 'SUB-1', 'mode': 'intake', "
        "'domain_id': 'PROPERTY_THEFT', 'workspace_id': 'GENERAL_GRIEVANCES', "
        "'category_id': 'PROPERTY_THEFT_OTHER', 'severity_tier': 'MEDIUM', "
        "'jurisdiction_tier': 'STATE_UT', 'resolved_state': 'Maharashtra', "
        "'prior_resolution_basis': 'EXACT_STATE', 'intake_channel': 'PORTAL', "
        "'has_initial_evidence': True, 'police_pendency_prior_pct': 30.0, "
        "'recovery_rate_prior_pct': 40.0}); "
        "assert_safe_runtime_imports(('scipy', 'sklearn', 'pyarrow', "
        "'joblib', 'xgboost', 'dill')); "
        "assert res.operational_contract.availability_status == 'UNAVAILABLE'; "
        "print('CLEAN_RUNTIME_IMPORTS_OK')"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=repo_root,
        env={"PYTHONPATH": str(repo_root)},
        capture_output=True,
        text=True,
        check=True,
    )
    assert "CLEAN_RUNTIME_IMPORTS_OK" in proc.stdout


def test_t13_runtime_feature_transformer_parity() -> None:
    """Ensure RuntimeFeatureTransformer matches LifecycleFeatureTransformer identically."""
    train_rows = [
        {
            "domain_id": "CYBERCRIME",
            "workspace_id": "CYBERCRIME_WORKSPACE",
            "category_id": "UPI_SCAM",
            "sub_cohort_tag": "STANDARD",
            "severity_tier": "HIGH",
            "jurisdiction_tier": "METROPOLITAN_CITY",
            "resolved_state": "Maharashtra",
            "prior_resolution_basis": "EXACT_CITY",
            "intake_channel": "1930",
            "has_initial_evidence": True,
            "police_pendency_prior_pct": 33.4,
            "recovery_rate_prior_pct": 21.0,
            "elapsed_at_observation_hours": 12.0,
            "stage_count_at_observation": 2,
            "evidence_supplemented_by_t0": False,
            "clarifications_requested_by_t0": 0,
        },
        {
            "domain_id": "PROPERTY_THEFT",
            "workspace_id": "GENERAL_GRIEVANCES",
            "category_id": "PROPERTY_THEFT_OTHER",
            "sub_cohort_tag": None,
            "severity_tier": "MEDIUM",
            "jurisdiction_tier": "STATE_UT",
            "resolved_state": "Karnataka",
            "prior_resolution_basis": "EXACT_STATE",
            "intake_channel": "PORTAL",
            "has_initial_evidence": False,
            "police_pendency_prior_pct": 40.0,
            "recovery_rate_prior_pct": 35.0,
            "elapsed_at_observation_hours": 48.0,
            "stage_count_at_observation": 4,
            "evidence_supplemented_by_t0": True,
            "clarifications_requested_by_t0": 2,
        },
    ]
    in_train_rows = [
        {k: v for k, v in r.items() if not str(k).endswith(("hours", "observation", "_by_t0"))}
        for r in train_rows
    ]
    in_tf_full = LifecycleFeatureTransformer.fit(
        in_train_rows,
        mode="intake",
        source_dataset_hash="h0",
        config_hash="c0",
        provenance={"synthetic": True},
    )
    cp_tf_full = LifecycleFeatureTransformer.fit(
        train_rows,
        mode="checkpoint",
        source_dataset_hash="h0",
        config_hash="c0",
        provenance={"synthetic": True},
    )
    in_rt = RuntimeFeatureTransformer(in_tf_full.metadata)
    cp_rt = RuntimeFeatureTransformer(cp_tf_full.metadata)

    in_row = {
        "domain_id": "CYBERCRIME",
        "workspace_id": "CYBERCRIME_WORKSPACE",
        "category_id": "UPI_SCAM",
        "sub_cohort_tag": None,
        "severity_tier": "HIGH",
        "jurisdiction_tier": "METROPOLITAN_CITY",
        "resolved_state": "Maharashtra",
        "prior_resolution_basis": "EXACT_CITY",
        "intake_channel": "1930",
        "has_initial_evidence": True,
        "police_pendency_prior_pct": 33.4,
        "recovery_rate_prior_pct": None,
    }
    x_full, d_full = in_tf_full.transform_single(in_row)
    x_rt, d_rt = in_rt.transform_single(in_row)
    assert np.array_equal(x_full, x_rt)
    assert dataclasses.asdict(d_full) == dataclasses.asdict(d_rt)

    cp_row = {
        **in_row,
        "elapsed_at_observation_hours": 36.0,
        "stage_count_at_observation": 3,
        "evidence_supplemented_by_t0": True,
        "clarifications_requested_by_t0": 1,
    }
    xc_full, dc_full = cp_tf_full.transform_single(cp_row)
    xc_rt, dc_rt = cp_rt.transform_single(cp_row)
    assert np.array_equal(xc_full, xc_rt)
    assert dataclasses.asdict(dc_full) == dataclasses.asdict(dc_rt)
    for ab in (
        "full",
        "no_geography",
        "no_severity",
        "no_pendency_priors",
        "minimal_taxonomy_only",
    ):
        assert in_rt.ablation_indices(ab) == in_tf_full.ablation_indices(ab)
        assert cp_rt.ablation_indices(ab) == cp_tf_full.ablation_indices(ab)
