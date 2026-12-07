import json
import os
import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text

from alembic import command
from app.core.config import REPO_ROOT, Settings
from app.core.database import create_database_manager
from app.core.personas import DEV_PERSONAS, PersonaDefinition
from app.main import create_app
from app.schemas.auth import PermissionSummary
from app.schemas.case_intelligence import (
    CaseAiIntelligenceResponse,
    CasePriorityAssessmentResponse,
)


def _login(client: TestClient, persona_id: str) -> str:
    res = client.post("/api/v1/auth/login", json={"persona_id": persona_id})
    assert res.status_code == 200
    return str(res.json()["csrf_token"])


def _seed_ai_assessment(
    client: TestClient,
    grievance_id: str,
    *,
    summary_text: str = "Fictional AI assessment summary for B02 API verification.",
    summary_has_sensitive_pii: bool = False,
    confidence: float | None = 0.84,
) -> CaseAiIntelligenceResponse:
    app = client.app  # type: ignore[attr-defined]
    repo = app.state.grievance_repo
    item = repo.get_by_id(grievance_id)
    assert item is not None
    payload = CaseAiIntelligenceResponse.model_validate(
        {
            "grievance_id": grievance_id,
            "availability_status": "AVAILABLE",
            "provider_id": "DEMO_FIXTURE_PROVIDER",
            "model_version": "fixture-v0.2",
            "data_provenance": "DEMONSTRATION",
            "is_demo": True,
            "assessed_at": datetime.now(UTC),
            "suggested_domain_id": item.domain_id,
            "suggested_category_id": item.category_id,
            "summary_text": summary_text,
            "summary_has_sensitive_pii": summary_has_sensitive_pii,
            "classification_confidence": confidence,
            "classification_confidence_calibration": (
                "UNCALIBRATED" if confidence is not None else "UNAVAILABLE"
            ),
            "extracted_facts": [
                {
                    "fact_id": "fact_1",
                    "statement": "Citizen reported collect alert incident.",
                    "claim_type": "CITIZEN_REPORTED",
                    "source_reference": {
                        "source_kind": "INTAKE_NARRATIVE",
                        "source_id": "intake_line_1",
                        "excerpt_label": "Line 1 intake statement",
                    },
                    "is_sensitive_pii": False,
                    "is_masked": False,
                },
                {
                    "fact_id": "fact_2",
                    "statement": "Confidential hotline callback +91-98000-04201.",
                    "claim_type": "AI_SUGGESTED",
                    "source_reference": {
                        "source_kind": "TRANSCRIPT",
                        "source_id": "tr_1",
                        "excerpt_label": "Sensitive callback segment",
                        "requires_sensitive_clearance": True,
                    },
                    "is_sensitive_pii": True,
                    "is_masked": False,
                },
            ],
            "extracted_entities": [
                {
                    "entity_id": "ent_1",
                    "entity_type": "PERSON_REF",
                    "display_value": "Victim Contact Private +91-98000-04201",
                    "claim_type": "CITIZEN_REPORTED",
                    "is_sensitive_pii": True,
                    "is_masked": False,
                }
            ],
            "source_references": [
                {
                    "source_kind": "INTAKE_NARRATIVE",
                    "source_id": "intake_line_1",
                    "excerpt_label": "Line 1 intake statement",
                    "requires_sensitive_clearance": summary_has_sensitive_pii,
                }
            ],
        }
    )
    return repo.create_ai_intelligence_version(
        grievance_id=grievance_id,
        assessment=payload,
        source_grievance_version=item.version,
    )


def _seed_priority_assessment(
    client: TestClient, grievance_id: str
) -> CasePriorityAssessmentResponse:
    app = client.app  # type: ignore[attr-defined]
    repo = app.state.grievance_repo
    item = repo.get_by_id(grievance_id)
    assert item is not None
    payload = CasePriorityAssessmentResponse.model_validate(
        {
            "grievance_id": grievance_id,
            "current_priority": item.priority,
            "current_severity": item.severity,
            "is_emergency": item.is_emergency,
            "record_version": item.version,
            "availability_status": "AVAILABLE",
            "recommended_priority": "P1",
            "recommended_severity": "CRITICAL",
            "urgency_assessment": {
                "level": "IMMEDIATE",
                "summary": "Time-critical payment recall window",
                "basis": "Documented Demo SOP",
            },
            "affected_population": None,
            "assessment_explanation": "Advisory assessment kept distinct from recorded truth.",
            "assessment_source": "DEMO_POLICY_FIXTURE",
            "policy_or_model_version": "sop-fixture-v1",
            "data_provenance": "DEMONSTRATION",
            "is_demo": True,
            "assessed_at": datetime.now(UTC),
            "review_status": "REVIEW_PENDING",
        }
    )
    return repo.create_priority_assessment_version(
        grievance_id=grievance_id,
        assessment=payload,
        source_grievance_version=item.version,
    )


def test_b02_endpoints_require_auth_and_preserve_honest_unavailable_defaults(
    client: TestClient,
) -> None:
    assert (
        client.get("/api/v1/grievances/CIP-DEMO-2026-0042/ai-intelligence").status_code == 401
    )
    prio_unauth = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/priority-assessment")
    assert prio_unauth.status_code == 401

    _login(client, "DEV_FIN_FRAUD_OFFICER")
    ai_res = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/ai-intelligence")
    assert ai_res.status_code == 200
    assert ai_res.headers.get("Cache-Control") == "no-store, private"
    assert ai_res.headers.get("Pragma") == "no-cache"
    ai_body = ai_res.json()
    assert ai_body["availability_status"] == "UNAVAILABLE"
    assert ai_body["data_provenance"] == "NONE"
    assert ai_body["classification_confidence"] is None
    assert ai_body["classification_confidence_calibration"] == "UNAVAILABLE"

    prio_res = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/priority-assessment")
    assert prio_res.status_code == 200
    assert prio_res.headers.get("Cache-Control") == "no-store, private"
    prio_body = prio_res.json()
    assert prio_body["availability_status"] == "UNAVAILABLE"
    assert prio_body["recommended_priority"] is None
    assert prio_body["urgency_assessment"] is None
    assert prio_body["current_priority"] == "P1"


def test_assessment_versioning_immutability_review_and_staleness(
    client: TestClient,
) -> None:
    app = client.app  # type: ignore[attr-defined]
    repo = app.state.grievance_repo

    v1 = _seed_ai_assessment(client, "CIP-DEMO-2026-0042", summary_text="Original AI v1.")
    v2 = _seed_ai_assessment(client, "CIP-DEMO-2026-0042", summary_text="Original AI v2.")
    assert v1.assessment_version == 1
    assert v2.assessment_version == 2

    versions = repo.list_ai_intelligence_versions("CIP-DEMO-2026-0042")
    assert len(versions) == 2
    assert versions[0].is_active is False
    assert versions[0].summary_text == "Original AI v1."
    assert versions[1].is_active is True
    assert versions[1].summary_text == "Original AI v2."

    csrf = _login(client, "DEV_FIN_FRAUD_OFFICER")

    # Reject stale assessment version / stale review version cleanly.
    stale_rev = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0042/ai-intelligence/review",
        headers={"X-CSRF-Token": csrf},
        json={
            "decision": "ACCEPTED",
            "reason": "Trying stale version v1.",
            "expected_version": 1,
            "assessment_id": v1.assessment_id,
            "expected_assessment_version": 1,
        },
    )
    assert stale_rev.status_code == 409
    assert stale_rev.json()["error"]["code"] == "VERSION_CONFLICT"

    # Authorized officer CORRECTED preserves immutable raw AI summary text separately.
    corr_res = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0042/ai-intelligence/review",
        headers={"X-CSRF-Token": csrf},
        json={
            "decision": "CORRECTED",
            "corrected_summary_text": "Officer verified bank hold ref DEMO-PSP-09.",
            "reason": "Validated bank reference against ledger.",
            "expected_version": 1,
            "assessment_id": v2.assessment_id,
            "expected_assessment_version": 2,
        },
    )
    assert corr_res.status_code == 200
    corr_body = corr_res.json()
    assert corr_body["intelligence"]["summary_text"] == "Original AI v2."
    assert corr_body["intelligence"]["review_status"] == "CORRECTED"
    assert (
        corr_body["intelligence"]["officer_review"]["corrected_summary_text"]
        == "Officer verified bank hold ref DEMO-PSP-09."
    )
    assert corr_body["review_event"]["assessment_id"] == v2.assessment_id
    assert corr_body["review_event"]["assessment_version"] == 2
    assert corr_body["review_event"]["previous_review_status"] == "REVIEW_PENDING"
    assert corr_body["review_event"]["updated_review_status"] == "CORRECTED"

    # Officer ACCEPTED never promotes unverified claims to OFFICER_VERIFIED.
    acc_res = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0042/ai-intelligence/review",
        headers={"X-CSRF-Token": csrf},
        json={
            "decision": "ACCEPTED",
            "reason": "Accepting structure as advisory aid.",
            "expected_version": 2,
            "assessment_id": v2.assessment_id,
            "expected_assessment_version": 2,
        },
    )
    assert acc_res.status_code == 200
    facts = acc_res.json()["intelligence"]["extracted_facts"]
    assert facts[0]["claim_type"] == "CITIZEN_REPORTED"
    assert facts[1]["claim_type"] == "AI_SUGGESTED"

    # Updating underlying grievance marks active v2 stale without reactivating superseded v1.
    detail = client.get("/api/v1/grievances/CIP-DEMO-2026-0042").json()
    next_status = detail["allowed_next_statuses"][0]
    mut_res = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0042/status",
        headers={"X-CSRF-Token": csrf},
        json={
            "new_status": next_status,
            "reason": "Advancing workflow status to test stale assessment detection.",
            "expected_version": detail["version"],
        },
    )
    assert mut_res.status_code == 200
    after_ai = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/ai-intelligence").json()
    assert after_ai["assessment_id"] == v2.assessment_id
    assert after_ai["assessment_version"] == 2
    assert after_ai["is_stale"] is True


def test_sensitive_redaction_and_restricted_case_isolation(client: TestClient) -> None:
    _seed_ai_assessment(
        client,
        "CIP-DEMO-2026-0051",
        summary_text="Raw PII narrative containing sensitive Aadhaar-style text.",
        summary_has_sensitive_pii=True,
    )
    _seed_ai_assessment(
        client,
        "CIP-DEMO-2026-0084",
        summary_text="Restricted Women Safety case summary.",
        summary_has_sensitive_pii=True,
    )

    # Restricted case 0084 masked as 404 to non-cleared district admin.
    _login(client, "DEV_DISTRICT_ADMIN")
    assert (
        client.get("/api/v1/grievances/CIP-DEMO-2026-0084/ai-intelligence").status_code == 404
    )

    # Non-restricted sensitive case 0051: non-cleared officer sees masked summary & facts.
    res_051 = client.get("/api/v1/grievances/CIP-DEMO-2026-0051/ai-intelligence")
    assert res_051.status_code == 200
    body_051 = res_051.json()
    assert body_051["summary_is_masked"] is True
    assert body_051["summary_text"] == "[REDACTED — Sensitive clearance required]"
    assert "+91-98000-04201" not in json.dumps(body_051)

    # Non-cleared officer cannot submit review on sensitive PII summary (403).
    csrf_admin = _login(client, "DEV_DISTRICT_ADMIN")
    deny_rev = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0051/ai-intelligence/review",
        headers={"X-CSRF-Token": csrf_admin},
        json={
            "decision": "ACCEPTED",
            "reason": "Non-cleared actor attempt.",
            "expected_version": 1,
        },
    )
    assert deny_rev.status_code == 403

    # Read-only auditor cannot submit AI review or priority override.
    csrf_ro = _login(client, "DEV_READONLY_AUDITOR")
    ro_rev = client.post(
        "/api/v1/grievances/CIP-DEMO-2026-0051/ai-intelligence/review",
        headers={"X-CSRF-Token": csrf_ro},
        json={
            "decision": "ACCEPTED",
            "reason": "Auditor read-only check.",
            "expected_version": 1,
        },
    )
    assert ro_rev.status_code == 403
    ro_prio = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0051/priority",
        headers={"X-CSRF-Token": csrf_ro},
        json={
            "new_priority": "P1",
            "reason": "Auditor priority block.",
            "expected_version": 1,
        },
    )
    assert ro_prio.status_code == 403


def test_explicit_priority_override_permissions_policy_and_queue_sync(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_priority_assessment(client, "CIP-DEMO-2026-0042")
    _seed_priority_assessment(client, "CIP-DEMO-2026-0110")

    # 1. Generic can_update_status=True WITHOUT can_escalate_cases=True MUST be rejected (403).
    limited_persona = PersonaDefinition(
        persona_id="TEST_NO_ESCALATE",
        actor_id="actor_no_escalate",
        display_name="T. Officer (No Escalate)",
        role_label="Status Only Officer",
        roles=("ROLE_CYBER_OFFICER",),
        department_id="DEPT-GENERAL-TRIAGE",
        department_name="General Intake & Triage Desk",
        workspace_ids=("GENERAL_GRIEVANCES",),
        allowed_domains=("PROPERTY_THEFT",),
        allowed_categories=("PROPERTY_THEFT_OTHER",),
        jurisdiction_scopes=("DIST-01",),
        sensitive_clearance=False,
        is_active=True,
        summary="Test persona with generic write without escalation/priority rights.",
        permissions=PermissionSummary(
            can_view_cases=True,
            can_update_status=True,
            can_assign_cases=False,
            can_escalate_cases=False,
            can_view_sensitive_fields=False,
            can_export_masked=False,
        ),
    )
    monkeypatch.setitem(DEV_PERSONAS, "TEST_NO_ESCALATE", limited_persona)
    csrf_limited = _login(client, "TEST_NO_ESCALATE")
    d110 = client.get("/api/v1/grievances/CIP-DEMO-2026-0110").json()
    denied_no_perm = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0110/priority",
        headers={"X-CSRF-Token": csrf_limited},
        json={
            "new_priority": "P2",
            "reason": "Generic write user lacks priority override capability.",
            "expected_version": d110["version"],
        },
    )
    assert denied_no_perm.status_code == 403
    assert denied_no_perm.json()["error"]["code"] == "FORBIDDEN_PRIORITY_OVERRIDE"

    # 2. Emergency/Critical P1 downgrade requires supervisory role & substantive reason.
    csrf_fin = _login(client, "DEV_FIN_FRAUD_OFFICER")
    d042 = client.get("/api/v1/grievances/CIP-DEMO-2026-0042").json()
    non_sup_downgrade = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0042/priority",
        headers={"X-CSRF-Token": csrf_fin},
        json={
            "new_priority": "P3",
            "reason": "Attempted downgrade without supervisor authority.",
            "expected_version": d042["version"],
        },
    )
    assert non_sup_downgrade.status_code == 403
    assert non_sup_downgrade.json()["error"]["code"] == "EMERGENCY_CRITICAL_OVERRIDE_POLICY"

    csrf_sup = _login(client, "DEV_DISTRICT_ADMIN")
    short_reason = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0042/priority",
        headers={"X-CSRF-Token": csrf_sup},
        json={
            "new_priority": "P2",
            "reason": "Too brief",
            "expected_version": d042["version"],
        },
    )
    assert short_reason.status_code == 400
    assert short_reason.json()["error"]["code"] == "CRITICAL_OVERRIDE_REASON_TOO_SHORT"

    # 3. Authorized priority override + concurrent conflict + Admin queue compatibility.
    csrf_gen = _login(client, "DEV_GENERAL_ADMIN")
    ok_res = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0110/priority",
        headers={"X-CSRF-Token": csrf_gen},
        json={
            "new_priority": "P2",
            "reason": "Commuter desk corroborated repeated lock tampering reports.",
            "expected_version": d110["version"],
        },
    )
    assert ok_res.status_code == 200
    ok_body = ok_res.json()
    assert ok_body["grievance"]["priority"] == "P2"
    assert ok_body["grievance"]["version"] == d110["version"] + 1
    assert ok_body["assessment"]["is_stale"] is True
    assert ok_body["override_record"]["previous_priority"] == d110["priority"]
    assert ok_body["override_record"]["updated_priority"] == "P2"

    # Concurrent update with stale expected_version fails cleanly (409).
    conflict_res = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0110/priority",
        headers={"X-CSRF-Token": csrf_gen},
        json={
            "new_priority": "P1",
            "reason": "Concurrent stale request should fail.",
            "expected_version": d110["version"],
        },
    )
    assert conflict_res.status_code == 409
    assert conflict_res.json()["error"]["code"] == "VERSION_CONFLICT"

    # Admin queue reflects updated priority with exact compatible GrievanceListItem schema.
    queue_items = client.get("/api/v1/grievances?domain=PROPERTY_THEFT").json()["items"]
    match_110 = next(x for x in queue_items if x["grievance_id"] == "CIP-DEMO-2026-0110")
    assert match_110["priority"] == "P2"
    assert "summary" not in match_110


def test_openapi_schema_sync_includes_b02_contracts(client: TestClient) -> None:
    spec_path = REPO_ROOT / "shared" / "openapi" / "openapi.json"
    saved_spec: dict[str, Any] = json.loads(spec_path.read_text(encoding="utf-8"))
    live_spec: dict[str, Any] = client.app.openapi()  # type: ignore[attr-defined]
    expected_paths = {
        "/api/v1/grievances/{grievance_id}/ai-intelligence",
        "/api/v1/grievances/{grievance_id}/ai-intelligence/review",
        "/api/v1/grievances/{grievance_id}/priority-assessment",
        "/api/v1/grievances/{grievance_id}/priority",
    }
    assert expected_paths.issubset(saved_spec["paths"].keys())
    assert len(saved_spec["paths"]) >= 22
    assert set(live_spec["paths"].keys()) == set(saved_spec["paths"].keys())


@pytest.mark.skipif(
    not os.getenv("CIPHER_INTEGRATION_DATABASE_URL"),
    reason="CIPHER_INTEGRATION_DATABASE_URL not set for live PostgreSQL persistence tests",
)
def test_postgres_b02_persistence_atomic_rollback_and_isolated_migration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    live_url = os.environ["CIPHER_INTEGRATION_DATABASE_URL"]

    # 1. Disposable schema full migration lifecycle test (base -> head -> 0003 -> head).
    schema_name = f"cipher_b02_mig_{uuid.uuid4().hex[:10]}"
    base_engine = create_engine(live_url)
    try:
        with base_engine.begin() as conn:
            conn.execute(text(f"CREATE SCHEMA {schema_name}"))

        isolated_url = (
            f"{live_url}?options=-csearch_path%3D{schema_name}"
            if "?" not in live_url
            else f"{live_url}&options=-csearch_path%3D{schema_name}"
        )
        alembic_cfg = Config(str(REPO_ROOT / "backend" / "alembic.ini"))
        alembic_cfg.set_main_option("script_location", str(REPO_ROOT / "backend" / "alembic"))
        alembic_cfg.set_main_option("sqlalchemy.url", isolated_url.replace("%", "%%"))

        prev_url = os.environ.get("CIPHER_DATABASE_URL")
        os.environ["CIPHER_DATABASE_URL"] = isolated_url
        try:
            command.upgrade(alembic_cfg, "head")
            iso_engine = create_engine(isolated_url)
            try:
                tables = set(inspect(iso_engine).get_table_names(schema=schema_name))
                assert {
                    "ai_intelligence_records",
                    "ai_review_events",
                    "priority_assessments",
                    "priority_override_logs",
                }.issubset(tables)
            finally:
                iso_engine.dispose()

            command.downgrade(alembic_cfg, "0003_case_intake_records")
            iso_engine = create_engine(isolated_url)
            try:
                after_down = set(inspect(iso_engine).get_table_names(schema=schema_name))
                assert "ai_intelligence_records" not in after_down
                assert "priority_override_logs" not in after_down
                assert "grievance_intake_records" in after_down
            finally:
                iso_engine.dispose()

            command.upgrade(alembic_cfg, "head")
        finally:
            if prev_url is None:
                os.environ.pop("CIPHER_DATABASE_URL", None)
            else:
                os.environ["CIPHER_DATABASE_URL"] = prev_url
    finally:
        with base_engine.begin() as conn:
            conn.execute(text(f"DROP SCHEMA IF EXISTS {schema_name} CASCADE"))
        base_engine.dispose()

    # 2. Disposable PostgreSQL schema E2E persistence, versioning & atomic rollback test.
    # Running against the isolated schema leaves the shared cipher_dev seed untouched.
    pg_settings = Settings(
        env="test",
        persistence_mode="postgres",
        seed_demo_on_startup=True,
        database_url=isolated_url,
        shared_configs_dir=REPO_ROOT / "shared" / "configs",
    )
    schema_name_e2e = f"cipher_b02_e2e_{uuid.uuid4().hex[:10]}"
    isolated_e2e_url = (
        f"{live_url}?options=-csearch_path%3D{schema_name_e2e}"
        if "?" not in live_url
        else f"{live_url}&options=-csearch_path%3D{schema_name_e2e}"
    )
    e2e_engine = create_engine(live_url)
    try:
        with e2e_engine.begin() as conn:
            conn.execute(text(f"CREATE SCHEMA {schema_name_e2e}"))
        e2e_cfg = Config(str(REPO_ROOT / "backend" / "alembic.ini"))
        e2e_cfg.set_main_option("script_location", str(REPO_ROOT / "backend" / "alembic"))
        e2e_cfg.set_main_option("sqlalchemy.url", isolated_e2e_url.replace("%", "%%"))
        prev_e2e_url = os.environ.get("CIPHER_DATABASE_URL")
        os.environ["CIPHER_DATABASE_URL"] = isolated_e2e_url
        try:
            command.upgrade(e2e_cfg, "head")
        finally:
            if prev_e2e_url is None:
                os.environ.pop("CIPHER_DATABASE_URL", None)
            else:
                os.environ["CIPHER_DATABASE_URL"] = prev_e2e_url

        pg_e2e_settings = Settings(
            env="test",
            persistence_mode="postgres",
            seed_demo_on_startup=True,
            database_url=isolated_e2e_url,
            shared_configs_dir=REPO_ROOT / "shared" / "configs",
        )
        app = create_app(settings=pg_e2e_settings)
        with TestClient(app, raise_server_exceptions=False) as tc:
            v1 = _seed_ai_assessment(
                tc, "CIP-DEMO-2026-0115", summary_text="PG AI v1 immutable."
            )
            v2 = _seed_ai_assessment(
                tc, "CIP-DEMO-2026-0115", summary_text="PG AI v2 immutable."
            )
            csrf = _login(tc, "DEV_GENERAL_ADMIN")
            rev = tc.post(
                "/api/v1/grievances/CIP-DEMO-2026-0115/ai-intelligence/review",
                headers={"X-CSRF-Token": csrf},
                json={
                    "decision": "CORRECTED",
                    "corrected_summary_text": "PG Officer verified summary.",
                    "reason": "Verified against live triage desk logs.",
                    "expected_version": 1,
                    "assessment_id": v2.assessment_id,
                    "expected_assessment_version": 2,
                },
            )
            assert rev.status_code == 200
            assert rev.json()["intelligence"]["summary_text"] == "PG AI v2 immutable."
            assert v1.assessment_id != v2.assessment_id

            before = tc.get("/api/v1/grievances/CIP-DEMO-2026-0115").json()
            ovr_ok = tc.patch(
                "/api/v1/grievances/CIP-DEMO-2026-0115/priority",
                headers={"X-CSRF-Token": csrf},
                json={
                    "new_priority": "P2" if before["priority"] != "P2" else "P1",
                    "reason": "Live PostgreSQL atomic priority override check.",
                    "expected_version": before["version"],
                },
            )
            assert ovr_ok.status_code == 200

            # Verify mid-transaction rollback leaves parent grievance unmutated.
            import app.services.postgres_grievance_repo as pg_repo_mod

            class FailingOverrideModel:
                def __init__(self, **kwargs: Any) -> None:
                    raise RuntimeError("Simulated mid-transaction override log failure")

            after_ok = tc.get("/api/v1/grievances/CIP-DEMO-2026-0115").json()
            monkeypatch.setattr(pg_repo_mod, "PriorityOverrideLogModel", FailingOverrideModel)
            rollback_res = tc.patch(
                "/api/v1/grievances/CIP-DEMO-2026-0115/priority",
                headers={"X-CSRF-Token": csrf},
                json={
                    "new_priority": "P4",
                    "reason": "Atomic rollback test must revert grievance update.",
                    "expected_version": after_ok["version"],
                },
            )
            assert rollback_res.status_code == 500
            monkeypatch.undo()

            after_rollback = tc.get("/api/v1/grievances/CIP-DEMO-2026-0115").json()
            assert after_rollback["priority"] == after_ok["priority"]
            assert after_rollback["version"] == after_ok["version"]

        db_mgr = create_database_manager(pg_e2e_settings)
        try:
            with db_mgr.session_factory() as session:
                ai_cnt = int(
                    session.scalar(text("SELECT count(*) FROM ai_intelligence_records")) or 0
                )
                rev_cnt = int(
                    session.scalar(text("SELECT count(*) FROM ai_review_events")) or 0
                )
                ovr_cnt = int(
                    session.scalar(text("SELECT count(*) FROM priority_override_logs")) or 0
                )
                aud_cnt = int(
                    session.scalar(
                        text(
                            "SELECT count(*) FROM audit_logs WHERE event_type IN "
                            "('AI_INTELLIGENCE_REVIEWED','PRIORITY_OVERRIDDEN')"
                        )
                    )
                    or 0
                )
                assert ai_cnt == 2
                assert rev_cnt == 1
                assert ovr_cnt == 1
                assert aud_cnt == 2
        finally:
            db_mgr.dispose()
    finally:
        with e2e_engine.begin() as conn:
            conn.execute(text(f"DROP SCHEMA IF EXISTS {schema_name_e2e} CASCADE"))
        e2e_engine.dispose()
    _ = pg_settings
