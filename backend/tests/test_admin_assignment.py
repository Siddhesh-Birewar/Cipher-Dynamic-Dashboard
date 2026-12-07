import os

import pytest
from fastapi.testclient import TestClient

from app.core.audit import InMemoryAuditLog
from app.core.config import REPO_ROOT, Settings
from app.main import create_app


def _login(client: TestClient, persona_id: str) -> str:
    res = client.post("/api/v1/auth/login", json={"persona_id": persona_id})
    assert res.status_code == 200
    return str(res.json()["csrf_token"])


def test_list_eligible_officers_workload_counts_and_sorting(client: TestClient) -> None:
    _login(client, "DEV_CYBER_ADMIN")

    # CIP-DEMO-2026-0043 is CYBER_FINANCIAL_FRAUD in DIST-01 -> eligible:
    # DEV_DISTRICT_ADMIN (0 open, 0 emergency)
    # DEV_FIN_FRAUD_OFFICER (1 open in caller DIST-01 scope [0042], 1 emergency [0042])
    # DEV_CYBER_ADMIN (2 open in DIST-01 [0051, 0060; 0071 is RESOLVED], 1 emergency [0060])
    res = client.get(
        "/api/v1/admin/officers",
        params={"grievance_id": "CIP-DEMO-2026-0043"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["grievance_id"] == "CIP-DEMO-2026-0043"
    officers = body["officers"]
    assert body["total"] == len(officers) == 3

    # Sorted by open_case_count ASC, emergency_case_count ASC, display_name ASC
    assert officers[0]["officer_id"] == "actor_dev_district_admin"
    assert officers[0]["open_case_count"] == 0
    assert officers[0]["emergency_case_count"] == 0

    # DEV_CYBER_ADMIN is scoped to DIST-01, so DIST-02 case 0078 stays excluded.
    assert officers[1]["officer_id"] == "actor_dev_fin_fraud_officer"
    assert officers[1]["open_case_count"] == 1
    assert officers[1]["emergency_case_count"] == 1

    assert officers[2]["officer_id"] == "actor_dev_cyber_admin"
    assert officers[2]["open_case_count"] == 2
    assert officers[2]["emergency_case_count"] == 1

    # Read-only, inactive, and restricted officers are never included
    returned_ids = {o["officer_id"] for o in officers}
    assert "actor_dev_readonly_auditor" not in returned_ids
    assert "actor_dev_inactive" not in returned_ids
    assert "actor_dev_women_safety_officer" not in returned_ids

    # Without grievance_id, caller sees only non-restricted officers in own scope
    scoped_res = client.get("/api/v1/admin/officers")
    assert scoped_res.status_code == 200
    scoped_ids = {o["officer_id"] for o in scoped_res.json()["officers"]}
    assert "actor_dev_cyber_admin" in scoped_ids
    assert "actor_dev_women_safety_officer" not in scoped_ids
    assert "actor_dev_child_protection_officer" not in scoped_ids


def test_assign_and_unassign_officer_updates_version_timeline_and_audit(
    client: TestClient,
) -> None:
    csrf = _login(client, "DEV_CYBER_ADMIN")

    detail_before = client.get("/api/v1/grievances/CIP-DEMO-2026-0043").json()
    assert detail_before["status"] == "SUBMITTED"
    assert detail_before["assigned_officer_id"] is None
    v1 = int(detail_before["version"])

    assign_res = client.patch(
        "/api/v1/admin/grievances/CIP-DEMO-2026-0043/assignment",
        headers={"X-CSRF-Token": csrf},
        json={
            "assigned_officer_id": "actor_dev_fin_fraud_officer",
            "reason": "Assigning financial fraud investigator for UPI trace",
            "expected_version": v1,
        },
    )
    assert assign_res.status_code == 200
    assign_body = assign_res.json()
    assert assign_body["grievance"]["assigned_officer_id"] == "actor_dev_fin_fraud_officer"
    assert "M. Joshi" in assign_body["grievance"]["assigned_officer_name"]
    assert assign_body["grievance"]["department_id"] == "DEPT-CYBER-FIN-FRAUD"
    assert assign_body["grievance"]["status"] == "SUBMITTED"
    assert assign_body["grievance"]["version"] == v1 + 1
    assert assign_body["timeline_event"]["event_type"] == "CASE_ASSIGNED"
    assert assign_body["audit_event_id"].startswith("aud_")

    # Unassigning sets officer to None cleanly and bumps version again
    unassign_res = client.patch(
        "/api/v1/admin/grievances/CIP-DEMO-2026-0043/assignment",
        headers={"X-CSRF-Token": csrf},
        json={
            "assigned_officer_id": None,
            "reason": "Returning to intake queue for shift handoff",
            "expected_version": v1 + 1,
        },
    )
    assert unassign_res.status_code == 200
    unassign_body = unassign_res.json()
    assert unassign_body["grievance"]["assigned_officer_id"] is None
    assert unassign_body["grievance"]["assigned_officer_name"] is None
    assert unassign_body["grievance"]["status"] == "SUBMITTED"
    assert unassign_body["grievance"]["version"] == v1 + 2
    assert unassign_body["timeline_event"]["event_type"] == "CASE_UNASSIGNED"

    audit_log: InMemoryAuditLog = client.app.state.audit_log
    reasons = [e.reason_code for e in audit_log.list_events()]
    assert "OFFICER_ASSIGNED" in reasons
    assert "OFFICER_UNASSIGNED" in reasons


def test_assignment_optimistic_concurrency_conflict_returns_409(client: TestClient) -> None:
    csrf = _login(client, "DEV_CYBER_ADMIN")

    first = client.patch(
        "/api/v1/admin/grievances/CIP-DEMO-2026-0043/assignment",
        headers={"X-CSRF-Token": csrf},
        json={
            "assigned_officer_id": "actor_dev_cyber_admin",
            "reason": "Initial triage assignment",
            "expected_version": 1,
        },
    )
    assert first.status_code == 200

    stale = client.patch(
        "/api/v1/admin/grievances/CIP-DEMO-2026-0043/assignment",
        headers={"X-CSRF-Token": csrf},
        json={
            "assigned_officer_id": "actor_dev_district_admin",
            "reason": "Stale concurrent reassignment attempt",
            "expected_version": 1,
        },
    )
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "VERSION_CONFLICT"


def test_assignment_permissions_csrf_and_404_masking(client: TestClient) -> None:
    # Read-only auditor rejected with 403
    auditor_csrf = _login(client, "DEV_READONLY_AUDITOR")
    auditor_res = client.patch(
        "/api/v1/admin/grievances/CIP-DEMO-2026-0042/assignment",
        headers={"X-CSRF-Token": auditor_csrf},
        json={
            "assigned_officer_id": "actor_dev_cyber_admin",
            "reason": "Auditor assignment attempt",
        },
    )
    assert auditor_res.status_code == 403
    assert auditor_res.json()["error"]["code"] == "FORBIDDEN_CASE_ASSIGNMENT"

    # Officer without can_assign_cases rejected with 403
    fin_csrf = _login(client, "DEV_FIN_FRAUD_OFFICER")
    fin_res = client.patch(
        "/api/v1/admin/grievances/CIP-DEMO-2026-0042/assignment",
        headers={"X-CSRF-Token": fin_csrf},
        json={
            "assigned_officer_id": "actor_dev_fin_fraud_officer",
            "reason": "Self-assign without assign permission",
        },
    )
    assert fin_res.status_code == 403
    assert fin_res.json()["error"]["code"] == "FORBIDDEN_CASE_ASSIGNMENT"

    # Uncleared district admin gets 404 masking on restricted cases
    district_csrf = _login(client, "DEV_DISTRICT_ADMIN")
    masked_officers = client.get(
        "/api/v1/admin/officers",
        params={"grievance_id": "CIP-DEMO-2026-0092"},
    )
    assert masked_officers.status_code == 404
    assert masked_officers.json()["error"]["code"] == "CASE_NOT_FOUND"

    masked_assign = client.patch(
        "/api/v1/admin/grievances/CIP-DEMO-2026-0092/assignment",
        headers={"X-CSRF-Token": district_csrf},
        json={
            "assigned_officer_id": "actor_dev_child_protection_officer",
            "reason": "Unauthorized restricted probe",
        },
    )
    assert masked_assign.status_code == 404
    assert masked_assign.json()["error"]["code"] == "CASE_NOT_FOUND"

    # Missing CSRF token on PATCH fails with 403 CSRF_VALIDATION_FAILED
    no_csrf = client.patch(
        "/api/v1/admin/grievances/CIP-DEMO-2026-0043/assignment",
        json={
            "assigned_officer_id": "actor_dev_cyber_admin",
            "reason": "Missing CSRF header test",
        },
    )
    assert no_csrf.status_code == 403
    assert no_csrf.json()["error"]["code"] == "CSRF_VALIDATION_FAILED"


def test_assignment_rejects_inactive_readonly_out_of_scope_and_uncleared_targets(
    client: TestClient,
) -> None:
    csrf = _login(client, "DEV_CYBER_ADMIN")

    for bad_target in (
        "actor_dev_inactive",
        "DEV_INACTIVE_OFFICER",
        "actor_dev_readonly_auditor",
        "actor_dev_general_admin",
        "actor_dev_women_safety_officer",
        "nonexistent_officer_id",
    ):
        res = client.patch(
            "/api/v1/admin/grievances/CIP-DEMO-2026-0043/assignment",
            headers={"X-CSRF-Token": csrf},
            json={
                "assigned_officer_id": bad_target,
                "reason": "Testing ineligible target rejection",
            },
        )
        assert res.status_code == 422, f"Expected 422 for {bad_target}, got {res.status_code}"

    # Cleared Sensitive Reviewer cannot assign uncleared cyber admin to restricted case
    sr_csrf = _login(client, "DEV_SENSITIVE_REVIEWER")
    # CIP-DEMO-2026-0099 is RESTRICTED_ONLINE_SEXUAL_ABUSE in SENSITIVE_CONTENT_REVIEW
    uncleared_res = client.patch(
        "/api/v1/admin/grievances/CIP-DEMO-2026-0099/assignment",
        headers={"X-CSRF-Token": sr_csrf},
        json={
            "assigned_officer_id": "actor_dev_cyber_admin",
            "reason": "Attempting to assign uncleared officer to restricted case",
        },
    )
    assert uncleared_res.status_code == 422
    assert uncleared_res.json()["error"]["code"] == "INELIGIBLE_TARGET_OFFICER"


@pytest.mark.skipif(
    not os.getenv("CIPHER_INTEGRATION_DATABASE_URL"),
    reason="CIPHER_INTEGRATION_DATABASE_URL not set for live PostgreSQL assignment tests",
)
def test_postgres_admin_workload_and_assignment_persistence() -> None:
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

        officers_res = tc.get(
            "/api/v1/admin/officers",
            params={"grievance_id": "CIP-DEMO-2026-0043"},
        )
        assert officers_res.status_code == 200
        assert officers_res.json()["total"] == 3

        cur = tc.get("/api/v1/grievances/CIP-DEMO-2026-0043").json()
        cur_ver = int(cur["version"])

        assigned = tc.patch(
            "/api/v1/admin/grievances/CIP-DEMO-2026-0043/assignment",
            headers={"X-CSRF-Token": csrf},
            json={
                "assigned_officer_id": "actor_dev_cyber_admin",
                "reason": "PostgreSQL assignment persistence check",
                "expected_version": cur_ver,
            },
        )
        assert assigned.status_code == 200
        assert assigned.json()["grievance"]["version"] == cur_ver + 1

        # Stale version rejected atomically by SQL UPDATE ... WHERE version = expected_version
        conflict = tc.patch(
            "/api/v1/admin/grievances/CIP-DEMO-2026-0043/assignment",
            headers={"X-CSRF-Token": csrf},
            json={
                "assigned_officer_id": "actor_dev_district_admin",
                "reason": "Stale version check",
                "expected_version": cur_ver,
            },
        )
        assert conflict.status_code == 409

        # Restore original unassigned state for cleanliness
        restored = tc.patch(
            "/api/v1/admin/grievances/CIP-DEMO-2026-0043/assignment",
            headers={"X-CSRF-Token": csrf},
            json={
                "assigned_officer_id": None,
                "reason": "Restoring unassigned test fixture state",
                "expected_version": cur_ver + 1,
            },
        )
        assert restored.status_code == 200
