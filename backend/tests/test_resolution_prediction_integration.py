from __future__ import annotations

import json
import sys
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.audit import AuditEventRecord
from app.core.config import REPO_ROOT, Settings
from app.core.personas import get_persona_definition
from app.main import create_app
from app.services.grievance_repo import (
    InMemoryMockGrievanceRepository,
    StoredEvidenceRecord,
    _build_seed_grievances,
)
from app.services.resolution_prediction_service import ResolutionPredictionService


def _login(client: TestClient, persona_id: str) -> None:
    res = client.post("/api/v1/auth/login", json={"persona_id": persona_id})
    assert res.status_code == 200, res.text


def _has_local_bundle() -> bool:
    root = REPO_ROOT / "ml" / "artifacts" / "resolution_prediction" / "v2_1"
    return (root / "t12_runtime_bundle" / "runtime_bundle_v2_1_t12.json").is_file() and (
        root / "t13_release" / "trusted_release_v2_1_t13.json"
    ).is_file()


def test_runtime_lifecycle_readiness_and_zero_offline_imports(client: TestClient) -> None:
    for mod in ("scipy", "sklearn", "pyarrow", "xgboost", "joblib", "dill"):
        assert mod not in sys.modules

    ready = client.get("/health/ready")
    assert ready.status_code in {200, 503}
    deps = ready.json()["dependencies"]
    assert "resolution_prediction" in deps
    if _has_local_bundle():
        assert deps["resolution_prediction"]["status"] == "ok"
        svc: ResolutionPredictionService = client.app.state.resolution_prediction_service
        assert svc.is_ready is True
        assert svc.init_duration_ms >= 0.0
    else:
        assert deps["resolution_prediction"]["status"] == "unavailable"


def test_missing_or_tampered_bundle_degrades_gracefully(tmp_path: Path) -> None:
    missing_settings = Settings(
        env="test",
        persistence_mode="memory",
        shared_configs_dir=REPO_ROOT / "shared" / "configs",
        resolution_prediction_bundle_dir=tmp_path / "missing_bundle",
        resolution_prediction_trusted_release_path=tmp_path / "missing_rel.json",
    )
    app = create_app(settings=missing_settings)
    with TestClient(app) as tc:
        assert tc.get("/health/live").status_code == 200
        ready = tc.get("/health/ready").json()
        assert ready["dependencies"]["resolution_prediction"]["status"] == "unavailable"
        _login(tc, "DEV_CYBER_ADMIN")
        pred = tc.get("/api/v1/grievances/CIP-DEMO-2026-0042/resolution-prediction")
        assert pred.status_code == 200
        body = pred.json()
        assert body["availability_status"] == "UNAVAILABLE"
        assert body["prediction_source"] == "NONE"
        assert body["estimated_remaining_duration_hours"] is None
        assert body["sla_breach_probability"] is None

    if _has_local_bundle():
        pin = json.loads(
            (REPO_ROOT / "scripts" / "resolution_prediction_release_pin.json").read_text(
                encoding="utf-8"
            )
        )
        pin["release_metadata_sha256"] = "0" * 64
        bad_pin = tmp_path / "bad_pin.json"
        bad_pin.write_text(json.dumps(pin), encoding="utf-8")
        tampered = Settings(
            env="test",
            persistence_mode="memory",
            shared_configs_dir=REPO_ROOT / "shared" / "configs",
            resolution_prediction_release_pin_path=bad_pin,
        )
        svc = ResolutionPredictionService(tampered)
        svc.initialize()
        assert svc.is_ready is False
        assert svc.get_readiness_dependency().status == "unavailable"
        svc.shutdown()


def test_test_path_rejection_and_production_preview_block() -> None:
    with pytest.raises(ValueError, match="CIPHER_RESEARCH_PREVIEW_ENABLED"):
        Settings(
            env="production",
            auth_mode="production",
            persistence_mode="memory",
            shared_configs_dir=REPO_ROOT / "shared" / "configs",
            research_preview_enabled=True,
        )

    bad_test_path = Settings(
        env="test",
        persistence_mode="memory",
        shared_configs_dir=REPO_ROOT / "shared" / "configs",
        resolution_prediction_bundle_dir=REPO_ROOT / "ml" / "test_split_forbidden",
    )
    svc = ResolutionPredictionService(bad_test_path)
    svc.initialize()
    assert svc.is_ready is False
    svc.shutdown()


def test_operational_endpoint_suppression_authz_safeguarding_and_headers(
    client: TestClient,
) -> None:
    # Unauthenticated rejected
    unauth = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/resolution-prediction")
    assert unauth.status_code == 401

    # Authorized cyber admin reads supported CYBERCRIME demo fixture -> still UNAVAILABLE
    _login(client, "DEV_CYBER_ADMIN")
    res = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/resolution-prediction")
    assert res.status_code == 200
    assert "no-store" in res.headers.get("Cache-Control", "")
    body = res.json()
    assert body["availability_status"] == "UNAVAILABLE"
    assert body["prediction_source"] == "NONE"
    assert body["estimated_remaining_duration_hours"] is None
    assert body["prediction_range_hours"] is None
    assert body["sla_breach_probability"] is None
    assert "research_diagnostics" not in body

    # Cross-jurisdiction & restricted safeguarding masking (404)
    rest_res = client.get("/api/v1/grievances/CIP-DEMO-2026-0084/resolution-prediction")
    cross_res = client.get("/api/v1/grievances/CIP-DEMO-2026-0115/resolution-prediction")
    assert rest_res.status_code == 404
    assert cross_res.status_code == 403

    # Cleared safeguarding supervisor sees scrubbed reason without domain leak
    _login(client, "DEV_CHILD_PROTECTION_OFFICER")
    sg_res = client.get("/api/v1/grievances/CIP-DEMO-2026-0092/resolution-prediction")
    assert sg_res.status_code == 200
    sg_body = sg_res.json()
    assert sg_body["availability_status"] == "UNAVAILABLE"
    assert sg_body["supported_domain"] is False
    assert "CHILD_PROTECTION" not in sg_body["unavailable_reason"]
    assert "SAFEGUARDING_DOMAIN_EXCLUDED" in sg_body["unavailable_reason"]


def test_causal_adapter_intake_invariance_evidence_timing_and_version_bump() -> None:
    repo = InMemoryMockGrievanceRepository()
    settings = Settings(
        env="test",
        persistence_mode="memory",
        shared_configs_dir=REPO_ROOT / "shared" / "configs",
    )
    svc = ResolutionPredictionService(settings)
    svc.initialize()
    try:
        base_item = repo.get_by_id("CIP-DEMO-2026-0042")
        assert base_item is not None

        # 1. Original intake (version=1) succeeds causally with initial_evidence=False
        c_intake = svc.extract_causal_snapshot(
            item=base_item,
            repo=repo,
            requested_mode="intake",
            observation_at=base_item.submitted_at,
        )
        assert c_intake.eligible is True
        assert c_intake.applicability_input is not None
        assert c_intake.applicability_input.has_initial_evidence is False

        # 2. Evidence uploaded AFTER submitted_at does not leak into intake; visible at +3h
        later_ev = StoredEvidenceRecord(
            evidence_id="EV-CAUSAL-1",
            grievance_id=base_item.grievance_id,
            original_display_filename="stmt.pdf",
            declared_mime_type="application/pdf",
            validated_mime_type="application/pdf",
            media_kind="DOCUMENT",
            size_bytes=512,
            sha256_checksum="a" * 64,
            storage_provider_id="local",
            opaque_quarantine_id=None,
            opaque_storage_key="k1",
            quarantine_state="CLEAN",
            scan_status="CLEAN",
            scanner_id="test",
            scanner_version="1",
            scanner_definitions_info="1",
            scan_detail=None,
            scanned_at=base_item.submitted_at + timedelta(hours=2),
            availability_status="AVAILABLE",
            unavailable_reason=None,
            sensitivity_level="STANDARD",
            is_original_citizen_media=True,
            is_derived_artifact=False,
            supports_inline_preview=True,
            supports_media_streaming=False,
            data_provenance="DEMONSTRATION",
            is_demo=True,
            uploaded_by_actor_id="actor_dev_fin_fraud_officer",
            uploaded_by_name="M. Joshi",
            uploaded_at=base_item.submitted_at + timedelta(hours=2),
            retention_policy_code=None,
            retention_hold_until=None,
            legal_hold_active=False,
            created_at=base_item.submitted_at + timedelta(hours=2),
            updated_at=base_item.submitted_at + timedelta(hours=2),
        )
        actor = get_persona_definition("DEV_CYBER_ADMIN").to_identity()  # type: ignore[union-attr]
        audit = AuditEventRecord(
            audit_id="AUD-CAUSAL-1",
            event_type="UPLOADED",
            actor_id=actor.actor_id,
            persona_id=actor.persona_id,
            target_resource=base_item.grievance_id,
            outcome="SUCCESS",
            reason_code="EVIDENCE_UPLOADED",
            request_id="req_1",
            details_json={},
            created_at=later_ev.uploaded_at,
        )
        repo.create_evidence_attachment(
            record=later_ev,
            event=base_item.timeline[0],
            audit_record=audit,
        )
        c_cp_before = svc.extract_causal_snapshot(
            item=base_item,
            repo=repo,
            requested_mode="checkpoint",
            observation_at=base_item.submitted_at + timedelta(hours=1),
        )
        c_cp_after = svc.extract_causal_snapshot(
            item=base_item,
            repo=repo,
            requested_mode="checkpoint",
            observation_at=base_item.submitted_at + timedelta(hours=3),
        )
        assert c_cp_before.applicability_input is not None
        assert c_cp_after.applicability_input is not None
        assert c_cp_before.applicability_input.evidence_supplemented_by_t0 is False
        assert c_cp_after.applicability_input.evidence_supplemented_by_t0 is True

        # 3. Priority override bumps version -> intake snapshot refuses mutable reconstruction
        updated_item, _ = repo.override_priority(
            grievance_id=base_item.grievance_id,
            new_priority="P2",
            reason="Causal invariance test override.",
            actor=actor,
            overridden_at=base_item.submitted_at + timedelta(hours=4),
            event=base_item.timeline[0],
            audit_record=audit,
            expected_version=base_item.version,
        )
        c_mutated_intake = svc.extract_causal_snapshot(
            item=updated_item,
            repo=repo,
            requested_mode="intake",
            observation_at=updated_item.submitted_at,
        )
        assert c_mutated_intake.eligible is False
        assert c_mutated_intake.abstention_reason == "CAUSAL_ORIGINAL_INTAKE_SNAPSHOT_MUTATED"
        assert c_mutated_intake.snapshot_sha256 != c_intake.snapshot_sha256

        # 4. Missing intake snapshot abstains cleanly
        orphan = _build_seed_grievances()[0]
        orphan.grievance_id = "CIP-ORPHAN-9999"
        orphan.is_demo = False
        c_missing = svc.extract_causal_snapshot(
            item=orphan,
            repo=repo,
            requested_mode="intake",
            observation_at=orphan.submitted_at,
        )
        assert c_missing.eligible is False
        assert c_missing.abstention_reason == "HISTORICAL_INTAKE_SNAPSHOT_UNAVAILABLE"
        eval_op = svc.evaluate_operational(item=orphan, repo=repo)
        assert eval_op.contract.is_demo is False
        assert eval_op.contract.availability_status == "UNAVAILABLE"

        # 5. Terminal grievance triggers explicit terminal abstention
        if svc.is_ready:
            term = repo.get_by_id("CIP-DEMO-2026-0071")
            assert term is not None
            res_term = svc.evaluate_operational(item=term, repo=repo)
            assert "TERMINAL_CASE_CLOSED_OR_RESOLVED" in res_term.contract.unavailable_reason
    finally:
        svc.shutdown()


def test_authorized_synthetic_preview_adapter_conservation_and_horizons() -> None:
    if not _has_local_bundle():
        pytest.skip("Local runtime bundle not installed.")

    repo = InMemoryMockGrievanceRepository()
    settings = Settings(
        env="test",
        persistence_mode="memory",
        shared_configs_dir=REPO_ROOT / "shared" / "configs",
        research_preview_enabled=True,
        research_preview_hmac_secret="test-preview-hmac-secret-32bytes!",
    )
    svc = ResolutionPredictionService(settings)
    svc.initialize()
    try:
        cyber_demo = repo.get_by_id("CIP-DEMO-2026-0042")
        assert cyber_demo is not None

        # 1. Missing geography prior on raw seed falls back honestly to AJ curve
        pred_fb = svc.evaluate_authorized_synthetic_preview(
            item=cyber_demo,
            repo=repo,
            actor_id="actor_dev_cyber_admin",
            requested_mode="checkpoint",
            observation_at=cyber_demo.submitted_at + timedelta(hours=6),
        )
        assert pred_fb.operational_contract.availability_status == "UNAVAILABLE"
        rd_fb = pred_fb.research_diagnostics
        assert rd_fb is not None
        assert rd_fb.authorized_for_operational_use is False
        assert rd_fb.provenance.is_synthetic is True
        assert rd_fb.provenance.is_training_eligible_operational is False
        assert rd_fb.empirical_aj_cif_substantive
        assert rd_fb.max_supported_horizon_hours is not None
        assert rd_fb.max_supported_horizon_hours <= 168.0

        # 2. Canonical Indian metro prior runs full survival + competing risk conservation
        loc_rec = repo.get_location_record(cyber_demo.grievance_id)
        assert loc_rec is not None
        loc_rec.city_or_tehsil = "Mumbai"
        loc_rec.jurisdiction_type = "METRO_CITY"
        pred = svc.evaluate_authorized_synthetic_preview(
            item=cyber_demo,
            repo=repo,
            actor_id="actor_dev_cyber_admin",
            requested_mode="checkpoint",
            observation_at=cyber_demo.submitted_at + timedelta(hours=6),
        )
        rd = pred.research_diagnostics
        assert rd is not None
        # 2160h and CYBERCRIME 720h remain unsupported
        assert rd.competing_risk_overall_survival.get("720") is None
        assert rd.competing_risk_overall_survival.get("2160") is None
        assert rd.max_supported_horizon_hours is not None
        assert rd.max_supported_horizon_hours <= 714.0
        # Conservation error S_all + sum F_k = 1.0 on supported 168h horizon
        s_map = rd.competing_risk_overall_survival
        h_key = next(k for k in ("168", "168.0", "168h") if k in s_map)
        s_all = s_map[h_key]
        assert s_all is not None
        cif_sum = sum(
            float(rd.competing_risk_cif_by_cause[c][h_key])  # type: ignore[arg-type]
            for c in rd.competing_risk_cif_by_cause
        )
        assert abs(s_all + cif_sum - 1.0) <= 1e-8
        # Model-specific interval ownership (elapsed=6h <= 252h -> static conditional)
        iv = rd.uncertainty_intervals["p25-p75"]
        assert iv.calibrator_method in {"ipcw_cqr_log_scale", "identity"}
        assert iv.formal_finite_sample_guarantee is False

        # Operational record strictly forbidden even when research_preview_enabled=True
        op_item = _build_seed_grievances()[0]
        op_item.is_demo = False
        with pytest.raises(PermissionError, match="OPERATIONAL"):
            svc.evaluate_authorized_synthetic_preview(
                item=op_item,
                repo=repo,
                actor_id="actor_dev_cyber_admin",
            )
    finally:
        svc.shutdown()
