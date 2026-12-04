from fastapi.testclient import TestClient

from app.core.audit import InMemoryAuditLog


def _login(client: TestClient, persona_id: str) -> str:
    res = client.post("/api/v1/auth/login", json={"persona_id": persona_id})
    assert res.status_code == 200
    return str(res.json()["csrf_token"])


def test_filter_and_overview_never_leak_unauthorized_records(client: TestClient) -> None:
    _login(client, "DEV_FIN_FRAUD_OFFICER")

    list_res = client.get("/api/v1/grievances")
    assert list_res.status_code == 200
    list_body = list_res.json()
    ids = [item["grievance_id"] for item in list_body["items"]]
    assert ids == ["CIP-DEMO-2026-0042", "CIP-DEMO-2026-0078", "CIP-DEMO-2026-0043"]
    assert list_body["total"] == 3

    # Requesting a domain outside persona scope returns zero items and leaks nothing.
    tampered_res = client.get("/api/v1/grievances", params={"domain": "CHILD_PROTECTION"})
    assert tampered_res.status_code == 200
    assert tampered_res.json()["items"] == []
    assert tampered_res.json()["total"] == 0

    overview_res = client.get("/api/v1/dashboard/overview")
    assert overview_res.status_code == 200
    overview = overview_res.json()
    assert overview["total_accessible_cases"] == 3
    assert overview["emergency_cases"] == 1
    assert overview["restricted_aggregate_note"] is not None


def test_readonly_auditor_can_read_but_cannot_mutate(client: TestClient) -> None:
    csrf = _login(client, "DEV_READONLY_AUDITOR")

    detail = client.get("/api/v1/grievances/CIP-DEMO-2026-0042")
    assert detail.status_code == 200
    body = detail.json()
    assert body["can_current_user_mutate"] is False
    assert body["allowed_next_statuses"] == []

    mutation = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0042/status",
        headers={"X-CSRF-Token": csrf},
        json={"new_status": "ESCALATED", "reason": "Auditor override attempt"},
    )
    assert mutation.status_code == 403
    assert mutation.json()["error"]["code"] == "FORBIDDEN_CASE_MUTATION"


def test_status_transition_validation_csrf_timeline_and_audit(client: TestClient) -> None:
    csrf = _login(client, "DEV_CYBER_ADMIN")

    # Missing CSRF rejected before mutation.
    no_csrf = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0042/status",
        json={"new_status": "ESCALATED", "reason": "Valid escalation reason"},
    )
    assert no_csrf.status_code == 403
    assert no_csrf.json()["error"]["code"] == "CSRF_VALIDATION_FAILED"

    # Invalid workflow transition (IN_REVIEW -> SUBMITTED) rejected.
    invalid = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0042/status",
        headers={"X-CSRF-Token": csrf},
        json={"new_status": "SUBMITTED", "reason": "Cannot revert to submitted"},
    )
    assert invalid.status_code == 400
    assert invalid.json()["error"]["code"] == "INVALID_STATUS_TRANSITION"

    # Valid workflow transition (IN_REVIEW -> ESCALATED) succeeds and records timeline + audit.
    valid = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0042/status",
        headers={"X-CSRF-Token": csrf},
        json={
            "new_status": "ESCALATED",
            "reason": "Escalated for priority bank freeze coordination",
            "expected_version": 1,
        },
    )
    assert valid.status_code == 200
    updated_body = valid.json()
    assert updated_body["grievance"]["status"] == "ESCALATED"
    assert updated_body["grievance"]["version"] == 2
    assert updated_body["timeline_event"]["event_type"] == "STATUS_CHANGED"
    assert updated_body["audit_event_id"].startswith("aud_")

    # Optimistic concurrency conflict with stale expected_version=1 returns 409.
    stale = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0042/status",
        headers={"X-CSRF-Token": csrf},
        json={
            "new_status": "RESOLVED",
            "reason": "Attempt with stale version",
            "expected_version": 1,
        },
    )
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "VERSION_CONFLICT"

    # Timeline endpoint reflects new status event.
    tl = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/timeline")
    assert tl.status_code == 200
    tl_events = tl.json()["events"]
    assert tl_events[0]["event_type"] == "STATUS_CHANGED"
    assert "Escalated for priority bank freeze coordination" in tl_events[0]["description"]

    audit_log: InMemoryAuditLog = client.app.state.audit_log
    status_audits = audit_log.list_events(event_type="STATUS_CHANGED")
    assert len(status_audits) == 1
    assert status_audits[0].reason_code == "IN_REVIEW_TO_ESCALATED"


def test_shared_edge_case_fixtures_and_filters(client: TestClient) -> None:
    _login(client, "DEV_DISTRICT_ADMIN")

    # Search & domain filters work cleanly over authorized DIST-01 cases.
    filtered = client.get(
        "/api/v1/grievances",
        params={"search": "Lockout", "domain": "CYBERCRIME", "status": "TRIAGE"},
    )
    assert filtered.status_code == 200
    items = filtered.json()["items"]
    assert len(items) == 1
    assert items[0]["grievance_id"] == "CIP-DEMO-2026-0115"
    assert items[0]["assigned_officer_id"] is None

    # Detail includes prediction unavailability and classification confidence notes.
    detail = client.get("/api/v1/grievances/CIP-DEMO-2026-0115")
    assert detail.status_code == 200
    body = detail.json()
    assert body["prediction_status"]["available"] is False
    assert body["classification_confidence_note"] is not None

    # Invalid status/priority query filters return RFC7807 INVALID_FILTER.
    bad_status = client.get("/api/v1/grievances", params={"status": "BOGUS_STATE"})
    assert bad_status.status_code == 400
    assert bad_status.json()["error"]["code"] == "INVALID_FILTER"
