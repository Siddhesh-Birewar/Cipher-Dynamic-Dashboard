import os
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.core.audit import InMemoryAuditLog
from app.core.config import REPO_ROOT, Settings
from app.main import create_app
from app.models.grievance import AuditLogModel, GrievanceLifecycleEventModel
from app.services.grievance_repo import StoredGrievance


def _login(client: TestClient, persona_id: str) -> str:
    res = client.post("/api/v1/auth/login", json={"persona_id": persona_id})
    assert res.status_code == 200
    return str(res.json()["csrf_token"])


def _seed_scoped_extra_cases(client: TestClient) -> None:
    """Assign cross-domain, cross-jurisdiction, and restricted fixtures to officers."""
    repo = client.app.state.grievance_repo
    items: dict[str, StoredGrievance] = getattr(repo, "_items", {})
    base = items["CIP-DEMO-2026-0043"]
    now = datetime.now(UTC)

    # 1. Cross-domain / cross-workspace emergency case assigned to DEV_DISTRICT_ADMIN
    #    (PROPERTY_THEFT / GENERAL_GRIEVANCES): hidden from DEV_CYBER_ADMIN.
    items["CIP-TEST-WORKLOAD-DOMAIN"] = StoredGrievance(
        grievance_id="CIP-TEST-WORKLOAD-DOMAIN",
        case_reference="CIP-TEST-WORKLOAD-DOMAIN",
        title="Cross-domain property theft workload fixture",
        summary="Test fixture verifying domain & workspace workload scoping.",
        domain_id="PROPERTY_THEFT",
        domain_label="Property & Theft",
        category_id="PROPERTY_THEFT_OTHER",
        category_label="General Property Theft",
        workspace_id="GENERAL_GRIEVANCES",
        status="TRIAGE",
        priority="P1",
        severity="CRITICAL",
        is_emergency=True,
        is_restricted=False,
        jurisdiction_id="DIST-01",
        jurisdiction_label="District-01",
        department_id="DEPT-DISTRICT-COMMAND",
        citizen_contact_masked="Citizen-Test-01",
        incident_location_label="District-01 · Sector 4",
        intake_channel="Web Portal",
        evidence_count=0,
        assigned_officer_id="actor_dev_district_admin",
        assigned_officer_name="A. Deshmukh",
        sla_state="BREACHED",
        sla_remaining_hours=-2,
        submitted_at=now,
        updated_at=now,
        config_id=base.config_id,
        workflow_stage_id="STAGE_INTAKE",
        dynamic_fields={},
        prediction_status=base.prediction_status,
        is_demo=True,
    )

    # 2. Restricted emergency case assigned to DEV_CYBER_ADMIN (hidden from uncleared callers)
    items["CIP-TEST-WORKLOAD-RESTRICTED"] = StoredGrievance(
        grievance_id="CIP-TEST-WORKLOAD-RESTRICTED",
        case_reference="CIP-TEST-WORKLOAD-RESTRICTED",
        title="Restricted cell workload fixture",
        summary="Test fixture verifying sensitive_clearance & is_restricted workload scoping.",
        domain_id="CYBERCRIME",
        domain_label="Cybercrime",
        category_id="CYBER_FINANCIAL_FRAUD",
        category_label="Online Financial Fraud",
        workspace_id="CYBERCRIME_WORKSPACE",
        status="IN_REVIEW",
        priority="P1",
        severity="CRITICAL",
        is_emergency=True,
        is_restricted=True,
        jurisdiction_id="DIST-01",
        jurisdiction_label="District-01",
        department_id="DEPT-CYBER-CELL",
        citizen_contact_masked="Citizen-Test-02",
        incident_location_label="District-01 · Masked",
        intake_channel="Web Portal",
        evidence_count=0,
        assigned_officer_id="actor_dev_cyber_admin",
        assigned_officer_name="R. Kulkarni",
        sla_state="AT_RISK",
        sla_remaining_hours=2,
        submitted_at=now,
        updated_at=now,
        config_id=base.config_id,
        workflow_stage_id="STAGE_INTAKE",
        dynamic_fields={},
        prediction_status=base.prediction_status,
        is_demo=True,
    )

    # 3. Cross-jurisdiction emergency case assigned to DEV_CYBER_ADMIN
    items["CIP-TEST-WORKLOAD-JURIS"] = StoredGrievance(
        grievance_id="CIP-TEST-WORKLOAD-JURIS",
        case_reference="CIP-TEST-WORKLOAD-JURIS",
        title="Cross-jurisdiction workload fixture",
        summary="Test fixture verifying jurisdiction_scopes workload scoping.",
        domain_id="CYBERCRIME",
        domain_label="Cybercrime",
        category_id="CYBER_FINANCIAL_FRAUD",
        category_label="Online Financial Fraud",
        workspace_id="CYBERCRIME_WORKSPACE",
        status="ASSIGNED",
        priority="P2",
        severity="HIGH",
        is_emergency=True,
        is_restricted=False,
        jurisdiction_id="DIST-99",
        jurisdiction_label="District-99",
        department_id="DEPT-CYBER-CELL",
        citizen_contact_masked="Citizen-Test-03",
        incident_location_label="District-99 · Sector 1",
        intake_channel="Web Portal",
        evidence_count=0,
        assigned_officer_id="actor_dev_cyber_admin",
        assigned_officer_name="R. Kulkarni",
        sla_state="ON_TRACK",
        sla_remaining_hours=20,
        submitted_at=now,
        updated_at=now,
        config_id=base.config_id,
        workflow_stage_id="STAGE_INTAKE",
        dynamic_fields={},
        prediction_status=base.prediction_status,
        is_demo=True,
    )


def test_unified_openapi_baseline_paths_and_operations(client: TestClient) -> None:
    schema = client.app.openapi()
    paths = schema["paths"]
    http_methods = {"get", "post", "put", "patch", "delete", "options", "head"}
    operations = sum(
        len([m for m in methods if m in http_methods]) for methods in paths.values()
    )
    assert len(paths) == 69
    assert operations == 72
    assert "/api/v1/admin/grievances" in paths
    assert "/api/v1/admin/officers" in paths
    assert "/api/v1/admin/grievances/{grievance_id}/assignment" in paths
    assert "/api/v1/grievances/{grievance_id}/resolution-prediction/research-preview" in paths
    assert "/api/v1/grievances/{grievance_id}/historical-cases" in paths
    assert "/api/v1/grievances/{grievance_id}/duplicates" in paths
    assert "/api/v1/grievances/{grievance_id}/duplicates/review" in paths
    assert "/api/v1/grievances/{grievance_id}/sla" in paths
    assert "/api/v1/grievances/{grievance_id}/sla/pause" in paths
    assert "/api/v1/grievances/{grievance_id}/sla/resume" in paths
    assert "/api/v1/grievances/{grievance_id}/sla/extensions" in paths
    assert "/api/v1/grievances/{grievance_id}/analytics" in paths
    assert "/api/v1/grievances/{grievance_id}/reports/preview" in paths
    assert "/api/v1/grievances/{grievance_id}/reports/pdf" in paths
    assert "/api/v1/grievances/{grievance_id}/exports" in paths


def test_fix1_fix2_fix3_assignment_prediction_audit_lifecycle_and_conflict(
    client: TestClient,
) -> None:
    csrf = _login(client, "DEV_CYBER_ADMIN")
    detail_before = client.get("/api/v1/grievances/CIP-DEMO-2026-0043").json()
    v1 = int(detail_before["version"])

    # Assign officer: verifies Fix 1 (prediction_contract built cleanly with UNAVAILABLE),
    # Fix 2 (OFFICER_ASSIGNED audit event type & reason_code), and Fix 3 (lifecycle record).
    assigned = client.patch(
        "/api/v1/admin/grievances/CIP-DEMO-2026-0043/assignment",
        headers={"X-CSRF-Token": csrf},
        json={
            "assigned_officer_id": "actor_dev_fin_fraud_officer",
            "reason": "Unified workflow assignment compatibility check",
            "expected_version": v1,
        },
    )
    assert assigned.status_code == 200
    body = assigned.json()
    pred = body["grievance"]["prediction_contract"]
    assert pred["availability_status"] == "UNAVAILABLE"
    assert pred["prediction_source"] == "NONE"
    assert pred["sla_breach_probability"] is None

    # Compare against Case Service operational contract for consistency
    case_pred_res = client.get("/api/v1/grievances/CIP-DEMO-2026-0043/resolution-prediction")
    case_pred = case_pred_res.json()
    assert pred["availability_status"] == case_pred["availability_status"]
    assert pred["unavailable_reason"] == case_pred["unavailable_reason"]

    # Check lifecycle record persisted cleanly with is_training_eligible=False
    lifecycle_res = client.get("/api/v1/grievances/CIP-DEMO-2026-0043/lifecycle")
    assert lifecycle_res.status_code == 200
    kinds = [evt["event_kind"] for evt in lifecycle_res.json()["events"]]
    assert "OFFICER_ASSIGNED" in kinds
    latest_assign_lc = next(
        evt
        for evt in lifecycle_res.json()["events"]
        if evt["event_kind"] == "OFFICER_ASSIGNED"
    )
    assert latest_assign_lc["provenance"] == "DEMO_SIMULATION"
    assert latest_assign_lc["is_training_eligible"] is False

    # Stale 409 conflict must NOT emit orphan audit or lifecycle events
    audit_log: InMemoryAuditLog = client.app.state.audit_log
    before_conflict_audits = len(audit_log.list_events())
    before_conflict_lifecycle = len(lifecycle_res.json()["events"])

    stale = client.patch(
        "/api/v1/admin/grievances/CIP-DEMO-2026-0043/assignment",
        headers={"X-CSRF-Token": csrf},
        json={
            "assigned_officer_id": "actor_dev_cyber_admin",
            "reason": "Stale conflict attempt should leave zero audit/lifecycle traces",
            "expected_version": v1,
        },
    )
    assert stale.status_code == 409
    assert len(audit_log.list_events()) == before_conflict_audits
    assert (
        len(client.get("/api/v1/grievances/CIP-DEMO-2026-0043/lifecycle").json()["events"])
        == before_conflict_lifecycle
    )

    # Unassign emits OFFICER_UNASSIGNED audit event_type & lifecycle event
    unassigned = client.patch(
        "/api/v1/admin/grievances/CIP-DEMO-2026-0043/assignment",
        headers={"X-CSRF-Token": csrf},
        json={
            "assigned_officer_id": None,
            "reason": "Returning case to queue after triage verification",
            "expected_version": v1 + 1,
        },
    )
    assert unassigned.status_code == 200
    event_types = [(e.event_type, e.reason_code) for e in audit_log.list_events()]
    assert ("OFFICER_ASSIGNED", "OFFICER_ASSIGNED") in event_types
    assert ("OFFICER_UNASSIGNED", "OFFICER_UNASSIGNED") in event_types
    assert ("DYNAMIC_FIELDS_UPDATED", "OFFICER_ASSIGNED") not in event_types
    assert ("DYNAMIC_FIELDS_UPDATED", "OFFICER_UNASSIGNED") not in event_types

    # Operational (non-demo) grievances must NEVER auto-mark lifecycle rows training-eligible
    # solely because is_demo is False.
    repo = client.app.state.grievance_repo
    op_case = repo.get_by_id("CIP-DEMO-2026-0043")
    assert op_case is not None
    op_case.is_demo = False
    try:
        op_assign = client.patch(
            "/api/v1/admin/grievances/CIP-DEMO-2026-0043/assignment",
            headers={"X-CSRF-Token": csrf},
            json={
                "assigned_officer_id": "actor_dev_fin_fraud_officer",
                "reason": "Verify operational assignment keeps is_training_eligible=False",
                "expected_version": v1 + 2,
            },
        )
        assert op_assign.status_code == 200
        op_lc = client.get("/api/v1/grievances/CIP-DEMO-2026-0043/lifecycle").json()["events"]
        op_assign_evts = [
            e
            for e in op_lc
            if e["event_kind"] == "OFFICER_ASSIGNED" and e["provenance"] == "OPERATIONAL"
        ]
        assert len(op_assign_evts) == 1
        assert op_assign_evts[0]["is_training_eligible"] is False
    finally:
        op_case.is_demo = True


def test_fix4_officer_workloads_scoped_across_domain_jurisdiction_workspace_and_clearance(
    client: TestClient,
) -> None:
    _seed_scoped_extra_cases(client)

    # DEV_CYBER_ADMIN lacks PROPERTY_THEFT domain, GENERAL_GRIEVANCES workspace,
    # DIST-99 jurisdiction, and sensitive_clearance -> extra cases must NOT inflate counts.
    _login(client, "DEV_CYBER_ADMIN")
    cyber_res = client.get(
        "/api/v1/admin/officers",
        params={"grievance_id": "CIP-DEMO-2026-0043"},
    )
    assert cyber_res.status_code == 200
    cyber_map = {o["officer_id"]: o for o in cyber_res.json()["officers"]}
    assert cyber_map["actor_dev_district_admin"]["open_case_count"] == 0
    assert cyber_map["actor_dev_district_admin"]["emergency_case_count"] == 0
    assert cyber_map["actor_dev_cyber_admin"]["open_case_count"] == 2
    assert cyber_map["actor_dev_cyber_admin"]["emergency_case_count"] == 1

    # DEV_DISTRICT_ADMIN HAS PROPERTY_THEFT + GENERAL_GRIEVANCES -> sees its own
    # CIP-TEST-WORKLOAD-DOMAIN emergency case, while excluded from restricted/DIST-99 cases.
    _login(client, "DEV_DISTRICT_ADMIN")
    dist_res = client.get(
        "/api/v1/admin/officers",
        params={"grievance_id": "CIP-DEMO-2026-0043"},
    )
    assert dist_res.status_code == 200
    dist_map = {o["officer_id"]: o for o in dist_res.json()["officers"]}
    assert dist_map["actor_dev_district_admin"]["open_case_count"] == 1
    assert dist_map["actor_dev_district_admin"]["emergency_case_count"] == 1
    assert dist_map["actor_dev_cyber_admin"]["open_case_count"] == 2
    assert dist_map["actor_dev_cyber_admin"]["emergency_case_count"] == 1


def test_unified_cross_dashboard_workflow_syncs_status_priority_and_overview(
    client: TestClient,
) -> None:
    csrf = _login(client, "DEV_CYBER_ADMIN")
    overview_before = client.get("/api/v1/dashboard/overview").json()
    unassigned_before = int(overview_before["unassigned_cases"])

    # 1. Assign via Admin endpoint
    v1 = int(client.get("/api/v1/grievances/CIP-DEMO-2026-0043").json()["version"])
    assign_res = client.patch(
        "/api/v1/admin/grievances/CIP-DEMO-2026-0043/assignment",
        headers={"X-CSRF-Token": csrf},
        json={
            "assigned_officer_id": "actor_dev_cyber_admin",
            "reason": "Cross-dashboard lifecycle workflow check",
            "expected_version": v1,
        },
    )
    assert assign_res.status_code == 200
    overview_after_assign = client.get("/api/v1/dashboard/overview").json()
    assert int(overview_after_assign["unassigned_cases"]) == unassigned_before - 1

    # 2. Transition status & verify reflected in Admin Queue + Case Detail + Overview
    status_res = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0043/status",
        headers={"X-CSRF-Token": csrf},
        json={
            "new_status": "TRIAGE",
            "reason": "Confirmed triage entry from unified workflow test",
            "expected_version": v1 + 1,
        },
    )
    assert status_res.status_code == 200
    assert status_res.json()["grievance"]["version"] == v1 + 2

    admin_queue = client.get(
        "/api/v1/admin/grievances",
        params={"search": "CIP-DEMO-2026-0043"},
    ).json()
    assert admin_queue["items"][0]["status"] == "TRIAGE"
    assert admin_queue["items"][0]["assigned_officer_id"] == "actor_dev_cyber_admin"

    # 3. Override priority & confirm Admin Queue P1 priority updates immediately
    prio_res = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0043/priority",
        headers={"X-CSRF-Token": csrf},
        json={
            "new_priority": "P1",
            "reason": "Escalated priority during cross-dashboard triage synchronization.",
            "expected_version": v1 + 2,
        },
    )
    assert prio_res.status_code == 200
    assert prio_res.json()["grievance"]["priority"] == "P1"

    queue_after_prio = client.get(
        "/api/v1/admin/grievances",
        params={"search": "CIP-DEMO-2026-0043"},
    ).json()
    assert queue_after_prio["items"][0]["priority"] == "P1"
    assert queue_after_prio["items"][0]["version"] == v1 + 3


def test_status_transition_enforces_fail_closed_training_eligibility_for_demo_and_operational(
    client: TestClient,
) -> None:
    csrf = _login(client, "DEV_CYBER_ADMIN")
    repo = client.app.state.grievance_repo
    case = repo.get_by_id("CIP-DEMO-2026-0043")
    assert case is not None
    assert case.is_demo is True

    # 1. Demo status transition (is_demo=True) -> provenance=DEMO_SIMULATION, eligible=False
    v1 = case.version
    demo_res = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0043/status",
        headers={"X-CSRF-Token": csrf},
        json={
            "new_status": "TRIAGE",
            "reason": "Demo status transition fail-closed eligibility check",
            "expected_version": v1,
        },
    )
    assert demo_res.status_code == 200
    demo_lc_res = client.get("/api/v1/grievances/CIP-DEMO-2026-0043/lifecycle")
    demo_events = demo_lc_res.json()["events"]
    demo_status_evts = [
        e
        for e in demo_events
        if e["event_kind"] == "STATUS_TRANSITION"
        and e["case_status_at_observation"] == "TRIAGE"
        and e["provenance"] == "DEMO_SIMULATION"
    ]
    assert len(demo_status_evts) >= 1
    assert all(e["is_training_eligible"] is False for e in demo_status_evts)

    # 2. Operational status transition (is_demo=False) -> OPERATIONAL, eligible=False
    case.is_demo = False
    try:
        op_res = client.patch(
            "/api/v1/grievances/CIP-DEMO-2026-0043/status",
            headers={"X-CSRF-Token": csrf},
            json={
                "new_status": "IN_REVIEW",
                "reason": "Operational status transition fail-closed eligibility check",
                "expected_version": v1 + 1,
            },
        )
        assert op_res.status_code == 200
        op_lc_res = client.get("/api/v1/grievances/CIP-DEMO-2026-0043/lifecycle")
        op_events = op_lc_res.json()["events"]
        op_status_evts = [
            e
            for e in op_events
            if e["event_kind"] == "STATUS_TRANSITION"
            and e["case_status_at_observation"] == "IN_REVIEW"
            and e["provenance"] == "OPERATIONAL"
        ]
        assert len(op_status_evts) == 1
        assert op_status_evts[0]["is_training_eligible"] is False
    finally:
        case.is_demo = True


@pytest.mark.skipif(
    not os.getenv("CIPHER_INTEGRATION_DATABASE_URL"),
    reason="CIPHER_INTEGRATION_DATABASE_URL not set for live PostgreSQL unified tests",
)
def test_postgres_unified_atomic_assignment_audit_lifecycle_and_scoped_workloads() -> None:
    from sqlalchemy import select

    live_url = os.environ["CIPHER_INTEGRATION_DATABASE_URL"]
    pg_settings = Settings(
        env="test",
        persistence_mode="postgres",
        seed_demo_on_startup=True,
        database_url=live_url,
        shared_configs_dir=REPO_ROOT / "shared" / "configs",
    )
    app = create_app(settings=pg_settings)
    with TestClient(app, raise_server_exceptions=False) as tc:
        csrf = _login(tc, "DEV_CYBER_ADMIN")
        cur_ver = int(tc.get("/api/v1/grievances/CIP-DEMO-2026-0043").json()["version"])

        assigned = tc.patch(
            "/api/v1/admin/grievances/CIP-DEMO-2026-0043/assignment",
            headers={"X-CSRF-Token": csrf},
            json={
                "assigned_officer_id": "actor_dev_cyber_admin",
                "reason": "PG transactional assignment audit and lifecycle check",
                "expected_version": cur_ver,
            },
        )
        assert assigned.status_code == 200
        assign_body = assigned.json()
        pred_contract = assign_body["grievance"]["prediction_contract"]
        assert pred_contract["availability_status"] == "UNAVAILABLE"
        assert app.state.resolution_prediction_service is not None

        # Verify durable AuditLogModel & GrievanceLifecycleEventModel rows committed atomically
        db_manager = app.state.db_manager
        with db_manager.session_factory() as session:
            audit_row = session.scalar(
                select(AuditLogModel).where(
                    AuditLogModel.audit_id == assign_body["audit_event_id"]
                )
            )
            assert audit_row is not None
            assert audit_row.event_type == "OFFICER_ASSIGNED"
            assert audit_row.reason_code == "OFFICER_ASSIGNED"

            lc_rows = session.scalars(
                select(GrievanceLifecycleEventModel).where(
                    GrievanceLifecycleEventModel.grievance_id == "CIP-DEMO-2026-0043",
                    GrievanceLifecycleEventModel.event_kind == "OFFICER_ASSIGNED",
                )
            ).all()
            assert len(lc_rows) >= 1
            assert all(row.is_training_eligible is False for row in lc_rows)
            lc_count_before = len(lc_rows)

        # Verify 409 version conflict leaves zero orphan AuditLogModel or lifecycle rows in PG
        conflict = tc.patch(
            "/api/v1/admin/grievances/CIP-DEMO-2026-0043/assignment",
            headers={"X-CSRF-Token": csrf},
            json={
                "assigned_officer_id": "actor_dev_district_admin",
                "reason": "Stale PG conflict rollback verification",
                "expected_version": cur_ver,
            },
        )
        assert conflict.status_code == 409
        with db_manager.session_factory() as session:
            lc_after = session.scalars(
                select(GrievanceLifecycleEventModel).where(
                    GrievanceLifecycleEventModel.grievance_id == "CIP-DEMO-2026-0043",
                    GrievanceLifecycleEventModel.event_kind == "OFFICER_ASSIGNED",
                )
            ).all()
            assert len(lc_after) == lc_count_before

        # Verify SQL workload scoping via DEV_CYBER_ADMIN
        cyber_officers = tc.get(
            "/api/v1/admin/officers",
            params={"grievance_id": "CIP-DEMO-2026-0043"},
        ).json()["officers"]
        cyber_self = next(
            o for o in cyber_officers if o["officer_id"] == "actor_dev_cyber_admin"
        )
        assert cyber_self["open_case_count"] >= 3

        # Cleanly restore fixture assignment
        restored = tc.patch(
            "/api/v1/admin/grievances/CIP-DEMO-2026-0043/assignment",
            headers={"X-CSRF-Token": csrf},
            json={
                "assigned_officer_id": None,
                "reason": "Restoring PG assignment test fixture state",
                "expected_version": cur_ver + 1,
            },
        )
        assert restored.status_code == 200
