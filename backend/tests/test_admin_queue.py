import os

import pytest
from fastapi.testclient import TestClient

from app.core.config import REPO_ROOT, Settings
from app.main import create_app


def _login(client: TestClient, persona_id: str) -> None:
    res = client.post("/api/v1/auth/login", json={"persona_id": persona_id})
    assert res.status_code == 200


def test_admin_queue_unassigned_and_sla_filters_match_overview_counts(
    client: TestClient,
) -> None:
    _login(client, "DEV_DISTRICT_ADMIN")

    overview = client.get("/api/v1/dashboard/overview").json()

    unassigned = client.get(
        "/api/v1/admin/grievances",
        params={"unassigned_only": True, "page_size": 50},
    )
    assert unassigned.status_code == 200
    unassigned_body = unassigned.json()
    assert unassigned_body["total"] == overview["unassigned_cases"]
    assert all(item["assigned_officer_id"] is None for item in unassigned_body["items"])

    sla_risk = client.get(
        "/api/v1/admin/grievances",
        params={"sla_state": "AT_RISK_OR_BREACHED", "page_size": 50},
    )
    assert sla_risk.status_code == 200
    sla_risk_body = sla_risk.json()
    assert sla_risk_body["total"] == overview["sla_at_risk_or_breached"]
    assert all(item["sla_state"] in {"AT_RISK", "BREACHED"} for item in sla_risk_body["items"])

    for state in ("BREACHED", "AT_RISK", "ON_TRACK"):
        res = client.get(
            "/api/v1/admin/grievances",
            params={"sla_state": state, "page_size": 50},
        )
        assert res.status_code == 200
        assert all(item["sla_state"] == state for item in res.json()["items"])

    paused = client.get(
        "/api/v1/admin/grievances",
        params={"sla_state": "PAUSED"},
    )
    assert paused.status_code == 200
    assert paused.json()["total"] == 0


def test_admin_queue_pin_emergency_and_sorting_orders(client: TestClient) -> None:
    _login(client, "DEV_CYBER_ADMIN")

    # pin_emergency_first=true keeps emergency cases first even when sorting priority desc
    pinned = client.get(
        "/api/v1/admin/grievances",
        params={
            "sort_by": "priority",
            "sort_dir": "desc",
            "pin_emergency_first": True,
            "page_size": 50,
        },
    )
    assert pinned.status_code == 200
    pinned_items = pinned.json()["items"]
    assert len(pinned_items) == 6
    assert pinned_items[0]["is_emergency"] is True
    assert pinned_items[1]["is_emergency"] is True
    assert all(not item["is_emergency"] for item in pinned_items[2:])
    # Non-emergency tail is sorted P4 -> P3 -> P2
    tail_priorities = [item["priority"] for item in pinned_items[2:]]
    assert tail_priorities == sorted(
        tail_priorities,
        key=lambda p: {"P1": 0, "P2": 1, "P3": 2, "P4": 3}[p],
        reverse=True,
    )

    # pin_emergency_first=false honors strict priority order P1 < P2 < P3 < P4 (asc)
    unpinned_asc = client.get(
        "/api/v1/admin/grievances",
        params={
            "sort_by": "priority",
            "sort_dir": "asc",
            "pin_emergency_first": False,
            "page_size": 50,
        },
    )
    assert unpinned_asc.status_code == 200
    asc_priorities = [item["priority"] for item in unpinned_asc.json()["items"]]
    assert asc_priorities == ["P1", "P1", "P2", "P2", "P3", "P4"]

    # pin_emergency_first=false with sla_due_at asc puts breached/lowest hours first
    sla_asc = client.get(
        "/api/v1/admin/grievances",
        params={
            "sort_by": "sla_due_at",
            "sort_dir": "asc",
            "pin_emergency_first": False,
            "page_size": 50,
        },
    )
    assert sla_asc.status_code == 200
    sla_hours = [item["sla_remaining_hours"] for item in sla_asc.json()["items"]]
    assert sla_hours == sorted(sla_hours)

    # assigned_officer_id filter works cleanly
    by_officer = client.get(
        "/api/v1/admin/grievances",
        params={"assigned_officer_id": "actor_dev_cyber_admin", "page_size": 50},
    )
    assert by_officer.status_code == 200
    assert all(
        item["assigned_officer_id"] == "actor_dev_cyber_admin"
        for item in by_officer.json()["items"]
    )


def test_admin_queue_enforces_rbac_abac_and_never_leaks_restricted_cases(
    client: TestClient,
) -> None:
    _login(client, "DEV_DISTRICT_ADMIN")

    for params in (
        {"unassigned_only": True, "page_size": 50},
        {"sla_state": "AT_RISK_OR_BREACHED", "page_size": 50},
        {
            "sort_by": "priority",
            "sort_dir": "asc",
            "pin_emergency_first": False,
            "page_size": 50,
        },
        {"sort_by": "created_at", "sort_dir": "desc", "page_size": 50},
    ):
        res = client.get("/api/v1/admin/grievances", params=params)
        assert res.status_code == 200
        items = res.json()["items"]
        assert all(not item["is_restricted"] for item in items)
        assert all(item["domain_id"] in {"CYBERCRIME", "PROPERTY_THEFT"} for item in items)


@pytest.mark.skipif(
    not os.getenv("CIPHER_INTEGRATION_DATABASE_URL"),
    reason="CIPHER_INTEGRATION_DATABASE_URL not set for live PostgreSQL admin queue tests",
)
def test_postgres_admin_queue_filtering_and_sorting_parity() -> None:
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
        _login(tc, "DEV_DISTRICT_ADMIN")
        overview = tc.get("/api/v1/dashboard/overview").json()

        unassigned = tc.get(
            "/api/v1/admin/grievances",
            params={"unassigned_only": True, "page_size": 50},
        )
        assert unassigned.status_code == 200
        assert unassigned.json()["total"] == overview["unassigned_cases"]

        sla_risk = tc.get(
            "/api/v1/admin/grievances",
            params={"sla_state": "AT_RISK_OR_BREACHED", "page_size": 50},
        )
        assert sla_risk.status_code == 200
        assert sla_risk.json()["total"] == overview["sla_at_risk_or_breached"]

        sla_sorted = tc.get(
            "/api/v1/admin/grievances",
            params={
                "sort_by": "sla_due_at",
                "sort_dir": "asc",
                "pin_emergency_first": False,
                "page_size": 50,
            },
        )
        assert sla_sorted.status_code == 200
        hours = [item["sla_remaining_hours"] for item in sla_sorted.json()["items"]]
        assert hours == sorted(hours)

        prio_desc = tc.get(
            "/api/v1/admin/grievances",
            params={
                "sort_by": "priority",
                "sort_dir": "desc",
                "pin_emergency_first": True,
                "page_size": 50,
            },
        )
        assert prio_desc.status_code == 200
        items = prio_desc.json()["items"]
        assert items[0]["is_emergency"] is True
        assert all(not item["is_restricted"] for item in items)
