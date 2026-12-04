import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import REPO_ROOT, Settings
from app.core.config_registry import BackendConfigRegistry
from app.core.database import create_database_manager
from app.db.seed import seed_development_data
from app.main import create_app


@pytest.mark.skipif(
    not os.getenv("CIPHER_INTEGRATION_DATABASE_URL"),
    reason="CIPHER_INTEGRATION_DATABASE_URL not set for live PostgreSQL persistence tests",
)
def test_postgres_seed_persistence_lifecycle_and_restart() -> None:
    live_url = os.environ["CIPHER_INTEGRATION_DATABASE_URL"]
    pg_settings = Settings(
        env="test",
        persistence_mode="postgres",
        seed_demo_on_startup=True,
        database_url=live_url,
        shared_configs_dir=REPO_ROOT / "shared" / "configs",
    )

    # 1. Verify seeding fails in production settings.
    prod_settings = Settings(
        env="production",
        auth_mode="production",
        database_url=live_url,
        allowed_origins=["https://cipher.example.gov.in"],
        shared_configs_dir=REPO_ROOT / "shared" / "configs",
    )
    db_mgr = create_database_manager(pg_settings)
    try:
        registry = BackendConfigRegistry(pg_settings.shared_configs_dir)
        with pytest.raises(RuntimeError, match="disabled"):
            seed_development_data(settings=prod_settings, db_manager=db_mgr, registry=registry)

        # Confirm idempotent seed count >= 12.
        with db_mgr.session_factory() as session:
            count_before = int(session.scalar(text("SELECT count(*) FROM grievances")) or 0)
            assert count_before >= 12
        second_seed = seed_development_data(
            settings=pg_settings, db_manager=db_mgr, registry=registry
        )
        assert second_seed["inserted_grievances"] == 0
    finally:
        db_mgr.dispose()

    # 2. Boot app instance #1, mutate status & dynamic field, then dispose ("restart").
    app1 = create_app(settings=pg_settings)
    with TestClient(app1, raise_server_exceptions=False) as tc1:
        login = tc1.post("/api/v1/auth/login", json={"persona_id": "DEV_CYBER_ADMIN"})
        assert login.status_code == 200
        csrf = str(login.json()["csrf_token"])

        # SQL authorization filtering never leaks restricted/out-of-scope counts.
        q_res = tc1.get("/api/v1/grievances")
        assert q_res.status_code == 200
        assert q_res.json()["total"] == 6
        assert tc1.get("/api/v1/grievances/CIP-DEMO-2026-0092").status_code == 404

        cur = tc1.get("/api/v1/grievances/CIP-DEMO-2026-0042").json()
        cur_ver = int(cur["version"])
        next_target = cur["allowed_next_statuses"][0]
        status_res = tc1.patch(
            "/api/v1/grievances/CIP-DEMO-2026-0042/status",
            headers={"X-CSRF-Token": csrf},
            json={
                "new_status": next_target,
                "reason": "PostgreSQL restart persistence check",
                "expected_version": cur_ver,
            },
        )
        assert status_res.status_code == 200
        new_ver = int(status_res.json()["grievance"]["version"])

        dyn_res = tc1.patch(
            "/api/v1/grievances/CIP-DEMO-2026-0042/dynamic-fields",
            headers={"X-CSRF-Token": csrf},
            json={
                "values": {"nodal_coordination_note": "Persisted across DB restart."},
                "expected_version": new_ver,
            },
        )
        assert dyn_res.status_code == 200

    # 3. Boot app instance #2 and verify persisted updates + non-training lifecycle provenance.
    app2 = create_app(settings=pg_settings)
    with TestClient(app2, raise_server_exceptions=False) as tc2:
        tc2.post("/api/v1/auth/login", json={"persona_id": "DEV_CYBER_ADMIN"})
        reloaded = tc2.get("/api/v1/grievances/CIP-DEMO-2026-0042")
        assert reloaded.status_code == 200
        reloaded_body = reloaded.json()
        assert reloaded_body["status"] == next_target
        assert (
            reloaded_body["dynamic_fields"]["nodal_coordination_note"]
            == "Persisted across DB restart."
        )

        lifecycle = tc2.get("/api/v1/grievances/CIP-DEMO-2026-0042/lifecycle")
        assert lifecycle.status_code == 200
        lc_body = lifecycle.json()
        assert lc_body["is_demo_record"] is True
        assert all(evt["is_training_eligible"] is False for evt in lc_body["events"])
        assert any(evt["event_kind"] == "STATUS_TRANSITION" for evt in lc_body["events"])
