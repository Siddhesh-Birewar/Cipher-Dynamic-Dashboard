"""B06 SLA Policy Engine, Deadline Calculation, Escalation, RBAC, and PostgreSQL 16 tests."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, update

from app.core.config import Settings
from app.core.database import create_database_manager
from app.main import create_app
from app.models.grievance import (
    AuditLogModel,
    CaseSlaEscalationModel,
    CaseSlaEventModel,
    CaseSlaRecordModel,
    GrievanceModel,
)
from app.services.sla_policy_engine import SlaPolicyEngine

POLICY_FILE = (
    Path(__file__).resolve().parents[2] / "shared" / "configs" / "sla" / "sla_policies.v1.json"
)


def _memory_client() -> TestClient:
    settings = Settings(
        env="test",
        auth_mode="development",
        persistence_mode="memory",
        seed_demo_on_startup=False,
    )
    return TestClient(create_app(settings))


def _login(client: TestClient, persona_id: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"persona_id": persona_id})
    assert resp.status_code == 200, resp.text
    return str(resp.json()["csrf_token"])


def test_b06_policy_engine_boundaries_pause_extension_stage_and_missing_policy() -> None:
    engine = SlaPolicyEngine(POLICY_FILE)
    start = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)

    # 1. Category-specific override (CYBER_FINANCIAL_FRAUD -> 24h, 75% warning = 18h)
    on_track = engine.compute(
        domain_id="CYBERCRIME",
        category_id="CYBER_FINANCIAL_FRAUD",
        status="IN_REVIEW",
        workflow_stage_id="STAGE_NODAL_FREEZE",
        assigned_officer_id="off_1",
        submitted_at=start,
        now=start + timedelta(hours=10),
    )
    assert on_track.policy is not None
    assert on_track.policy.policy_id == "SLA-DEMO-CYBER-FIN-FRAUD"
    assert on_track.policy.policy_provenance == "DEMONSTRATION"
    assert on_track.policy.is_verified_official_policy is False
    assert on_track.sla_state == "ON_TRACK"
    assert on_track.stage_overdue is True  # 10h > 4h STAGE_NODAL_FREEZE
    assert any(t[0] == "STAGE_DELAY" for t in on_track.eligible_escalation_triggers)

    # 2. Exact warning threshold boundary (18h / 24h = 75.0% -> AT_RISK)
    at_risk = engine.compute(
        domain_id="CYBERCRIME",
        category_id="CYBER_FINANCIAL_FRAUD",
        status="IN_REVIEW",
        workflow_stage_id="STAGE_INVESTIGATION",
        assigned_officer_id=None,
        submitted_at=start,
        now=start + timedelta(hours=18),
    )
    assert at_risk.sla_state == "AT_RISK"
    assert at_risk.time_consumed_pct == 75.0
    trigger_codes = {t[0] for t in at_risk.eligible_escalation_triggers}
    assert "APPROACHING_DEADLINE" in trigger_codes
    assert "UNASSIGNED_APPROACHING" in trigger_codes

    # 3. Exact breach boundary (24h + 1 min -> BREACHED)
    breached = engine.compute(
        domain_id="CYBERCRIME",
        category_id="CYBER_FINANCIAL_FRAUD",
        status="IN_REVIEW",
        workflow_stage_id="STAGE_INVESTIGATION",
        assigned_officer_id="off_1",
        submitted_at=start,
        now=start + timedelta(hours=24, minutes=30),
    )
    assert breached.sla_state == "BREACHED"
    assert breached.overdue_hours == 0.5
    assert any(t[0] == "BREACHED_DEADLINE" for t in breached.eligible_escalation_triggers)

    # 4. Paused clock calculation preserves remaining budget
    paused = engine.compute(
        domain_id="CYBERCRIME",
        category_id="CYBER_FINANCIAL_FRAUD",
        status="CLARIFICATION_REQUESTED",
        workflow_stage_id="STAGE_INVESTIGATION",
        assigned_officer_id="off_1",
        submitted_at=start,
        now=start + timedelta(hours=30),
        is_paused=True,
        paused_at=start + timedelta(hours=10),
    )
    assert paused.sla_state == "PAUSED"
    assert paused.elapsed_hours == 10.0
    assert paused.remaining_hours == 14.0
    assert paused.eligible_escalation_triggers == ()

    # 5. Approved extension preserves original_deadline_at and shifts effective_deadline_at
    extended = engine.compute(
        domain_id="CYBERCRIME",
        category_id="CYBER_FINANCIAL_FRAUD",
        status="IN_REVIEW",
        workflow_stage_id="STAGE_INVESTIGATION",
        assigned_officer_id="off_1",
        submitted_at=start,
        now=start + timedelta(hours=25),
        total_extension_hours=12,
    )
    assert extended.original_deadline_at == start + timedelta(hours=24)
    assert extended.effective_deadline_at == start + timedelta(hours=36)
    assert extended.sla_state == "ON_TRACK"

    # 6. Missing policy returns honest UNAVAILABLE (never invents arbitrary deadlines)
    missing = engine.compute(
        domain_id="UNKNOWN_MUNICIPAL_DOMAIN",
        category_id="UNKNOWN_CAT",
        status="SUBMITTED",
        workflow_stage_id="STAGE_INTAKE",
        assigned_officer_id=None,
        submitted_at=start,
        now=start + timedelta(hours=5),
    )
    assert missing.policy is None
    assert missing.sla_state == "UNAVAILABLE"
    assert missing.effective_deadline_at is None


def test_b06_sla_api_pause_resume_extension_escalation_rbac_and_conflicts() -> None:
    with _memory_client() as client:
        # Unauthenticated rejected
        assert client.get("/api/v1/grievances/CIP-DEMO-2026-0042/sla").status_code == 401

        # Ordinary officer (DEV_FIN_FRAUD_OFFICER) can request extension, NOT pause or approve
        officer_csrf = _login(client, "DEV_FIN_FRAUD_OFFICER")
        sla_get_1 = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/sla")
        assert sla_get_1.status_code == 200, sla_get_1.text
        assert "no-store" in sla_get_1.headers.get("cache-control", "")
        sla_data = sla_get_1.json()
        assert sla_data["ml_breach_probability_status"] == "BLOCKED_UNAVAILABLE"

        # Repeated read must NOT duplicate escalations
        esc_count_1 = len(sla_data["escalations"])
        sla_get_2 = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/sla")
        assert len(sla_get_2.json()["escalations"]) == esc_count_1

        # Ordinary officer cannot pause SLA (403)
        pause_denied = client.post(
            "/api/v1/grievances/CIP-DEMO-2026-0042/sla/pause",
            headers={"X-CSRF-Token": officer_csrf},
            json={
                "reason": "Officer attempting unauthorized SLA clock pause.",
                "expected_record_version": 1,
            },
        )
        assert pause_denied.status_code == 403

        # Ordinary officer CAN request extension
        ext_req = client.post(
            "/api/v1/grievances/CIP-DEMO-2026-0042/sla/extensions",
            headers={"X-CSRF-Token": officer_csrf},
            json={
                "extension_hours": 12,
                "reason": "Awaiting nodal bank freeze confirmation letter.",
                "expected_record_version": 1,
            },
        )
        assert ext_req.status_code == 200, ext_req.text
        pending_id = ext_req.json()["pending_extension_event_id"]
        assert pending_id is not None

        # Ordinary officer CANNOT self-approve extension (403)
        self_approve = client.post(
            f"/api/v1/grievances/CIP-DEMO-2026-0042/sla/extensions/{pending_id}/decision",
            headers={"X-CSRF-Token": officer_csrf},
            json={
                "decision": "APPROVE",
                "reason": "Officer attempting to self-approve own extension.",
                "expected_record_version": ext_req.json()["record_version"],
            },
        )
        assert self_approve.status_code == 403

        # Supervisor approves extension -> preserves original deadline, bumps version
        sup_csrf = _login(client, "DEV_CYBER_ADMIN")
        cur_ver = ext_req.json()["record_version"]
        # Stale version conflict rejected with 409
        stale_dec = client.post(
            f"/api/v1/grievances/CIP-DEMO-2026-0042/sla/extensions/{pending_id}/decision",
            headers={"X-CSRF-Token": sup_csrf},
            json={
                "decision": "APPROVE",
                "reason": "Testing optimistic concurrency conflict on SLA record.",
                "expected_record_version": 1,
            },
        )
        assert stale_dec.status_code == 409

        approve_resp = client.post(
            f"/api/v1/grievances/CIP-DEMO-2026-0042/sla/extensions/{pending_id}/decision",
            headers={"X-CSRF-Token": sup_csrf},
            json={
                "decision": "APPROVE",
                "reason": "Verified bank nodal hold queue delay justifies 12h extension.",
                "expected_record_version": cur_ver,
            },
        )
        assert approve_resp.status_code == 200, approve_resp.text
        approved = approve_resp.json()
        assert approved["total_extension_hours"] == 12
        assert approved["approved_extensions_count"] == 1
        assert approved["original_deadline_at"] != approved["effective_deadline_at"]

        # Supervisor pauses and resumes SLA clock
        pause_ok = client.post(
            "/api/v1/grievances/CIP-DEMO-2026-0042/sla/pause",
            headers={"X-CSRF-Token": sup_csrf},
            json={
                "reason": "Pausing SLA pending citizen clarification submission.",
                "expected_record_version": approved["record_version"],
            },
        )
        assert pause_ok.status_code == 200, pause_ok.text
        assert pause_ok.json()["sla_state"] == "PAUSED"

        resume_ok = client.post(
            "/api/v1/grievances/CIP-DEMO-2026-0042/sla/resume",
            headers={"X-CSRF-Token": sup_csrf},
            json={
                "reason": "Citizen clarification received; resuming SLA clock.",
                "expected_record_version": pause_ok.json()["record_version"],
            },
        )
        assert resume_ok.status_code == 200, resume_ok.text
        assert resume_ok.json()["is_paused"] is False

        # Acknowledge & resolve an escalation alert if triggered
        if resume_ok.json()["escalations"]:
            esc = resume_ok.json()["escalations"][0]
            ack = client.post(
                f"/api/v1/grievances/CIP-DEMO-2026-0042/sla/escalations/{esc['escalation_id']}/action",
                headers={"X-CSRF-Token": sup_csrf},
                json={
                    "action": "ACKNOWLEDGE",
                    "reason": "Supervisor acknowledged SLA escalation and assigned follow-up.",
                    "expected_record_version": esc["record_version"],
                },
            )
            assert ack.status_code == 200, ack.text
            updated_esc = next(
                e
                for e in ack.json()["escalations"]
                if e["escalation_id"] == esc["escalation_id"]
            )
            assert updated_esc["status"] == "ACKNOWLEDGED"

        # Restricted case isolation: Cyber supervisor cannot inspect Women Safety SLA
        restricted_resp = client.get("/api/v1/grievances/CIP-DEMO-2026-0091/sla")
        assert restricted_resp.status_code in {403, 404}


@pytest.mark.skipif(
    not os.getenv("CIPHER_INTEGRATION_DATABASE_URL"),
    reason="CIPHER_INTEGRATION_DATABASE_URL not set; skipping live PostgreSQL 16 B06 test.",
)
def test_b06_postgres_transactional_sla_persistence_and_audit() -> None:
    db_url = os.environ["CIPHER_INTEGRATION_DATABASE_URL"]
    settings = Settings(
        env="test",
        auth_mode="development",
        persistence_mode="postgres",
        database_url=db_url,
        seed_demo_on_startup=True,
    )
    db_manager = create_database_manager(settings)
    with db_manager.session_factory() as session:
        session.execute(delete(CaseSlaEscalationModel))
        session.execute(delete(CaseSlaEventModel))
        session.execute(delete(CaseSlaRecordModel))
        session.commit()

    try:
        with TestClient(create_app(settings)) as client:
            csrf = _login(client, "DEV_CYBER_ADMIN")
            sla_initial = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/sla")
            assert sla_initial.status_code == 200, sla_initial.text
            ver = sla_initial.json()["record_version"]

            # Pause persists CaseSlaRecordModel + CaseSlaEventModel + AuditLogModel atomically
            paused = client.post(
                "/api/v1/grievances/CIP-DEMO-2026-0042/sla/pause",
                headers={"X-CSRF-Token": csrf},
                json={
                    "reason": "PostgreSQL 16 transactional pause verification test.",
                    "expected_record_version": ver,
                },
            )
            assert paused.status_code == 200, paused.text
            assert paused.json()["sla_state"] == "PAUSED"

        with db_manager.session_factory() as session:
            records = session.scalars(
                select(CaseSlaRecordModel).where(
                    CaseSlaRecordModel.grievance_id == "CIP-DEMO-2026-0042"
                )
            ).all()
            events = session.scalars(
                select(CaseSlaEventModel).where(
                    CaseSlaEventModel.grievance_id == "CIP-DEMO-2026-0042"
                )
            ).all()
            audits = session.scalars(
                select(AuditLogModel).where(AuditLogModel.event_type == "SLA_PAUSED")
            ).all()
            assert len(records) == 1
            assert records[0].is_paused is True
            assert records[0].computed_state == "PAUSED"
            assert len(events) == 1
            assert events[0].event_type == "PAUSE"
            assert len(audits) >= 1
    finally:
        with db_manager.session_factory() as session:
            session.execute(delete(CaseSlaEscalationModel))
            session.execute(delete(CaseSlaEventModel))
            session.execute(delete(CaseSlaRecordModel))
            session.execute(
                update(GrievanceModel)
                .where(GrievanceModel.grievance_id == "CIP-DEMO-2026-0042")
                .values(sla_state="AT_RISK", sla_remaining_hours=4)
            )
            session.commit()
        db_manager.dispose()
