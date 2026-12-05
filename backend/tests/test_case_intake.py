import json
import os
import uuid
from typing import Any

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text

from alembic import command
from app.core.audit import InMemoryAuditLog
from app.core.config import REPO_ROOT, Settings
from app.core.config_registry import BackendConfigRegistry
from app.core.database import create_database_manager
from app.db.seed import seed_development_data
from app.main import create_app


def _login(client: TestClient, persona_id: str) -> str:
    res = client.post("/api/v1/auth/login", json={"persona_id": persona_id})
    assert res.status_code == 200
    return str(res.json()["csrf_token"])


def test_unauthenticated_intake_request_rejected(client: TestClient) -> None:
    res = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/intake")
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "AUTHENTICATION_REQUIRED"


def test_authorized_bilingual_intake_and_cache_control(client: TestClient) -> None:
    _login(client, "DEV_FIN_FRAUD_OFFICER")

    res = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/intake")
    assert res.status_code == 200
    assert res.headers.get("Cache-Control") == "no-store, private"
    assert res.headers.get("Pragma") == "no-cache"

    body = res.json()
    assert body["intake_available"] is True
    assert body["preferred_language"] == "Marathi (mr)"
    assert body["original_language"] == "Marathi (mr)"
    assert "मदत हवी आहे" in body["original_complaint_text"]
    assert body["translated_complaint_text"] is not None
    assert body["translation_target_language"] == "English (en)"
    assert body["field_visibility"]["translation"] == "VISIBLE"
    assert body["voice_recording_available"] is False
    assert body["voice_media_stream_path"] is None
    assert body["field_visibility"]["media_reference"] == "UNAVAILABLE"

    # Original narrative must stay strictly separate from detail.summary.
    detail_body = client.get("/api/v1/grievances/CIP-DEMO-2026-0042").json()
    assert body["original_complaint_text"] != detail_body["summary"]


def test_cross_domain_and_cross_jurisdiction_denial(client: TestClient) -> None:
    _login(client, "DEV_FIN_FRAUD_OFFICER")
    # Financial fraud officer lacks identity theft & general property theft scope.
    cross_domain = client.get("/api/v1/grievances/CIP-DEMO-2026-0051/intake")
    assert cross_domain.status_code == 403
    assert cross_domain.json()["error"]["code"] == "FORBIDDEN_CASE_ACCESS"

    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": "invalid"})
    _login(client, "DEV_CYBER_ADMIN")
    # DEV_CYBER_ADMIN is limited to DIST-01 and denied on DIST-02 case 0078.
    cross_juris = client.get("/api/v1/grievances/CIP-DEMO-2026-0078/intake")
    assert cross_juris.status_code == 403
    assert cross_juris.json()["error"]["code"] == "FORBIDDEN_CASE_ACCESS"


def test_restricted_case_masking_and_cleared_projection(client: TestClient) -> None:
    _login(client, "DEV_DISTRICT_ADMIN")
    denied_restricted = client.get("/api/v1/grievances/CIP-DEMO-2026-0084/intake")
    assert denied_restricted.status_code == 404
    assert denied_restricted.json()["error"]["code"] == "CASE_NOT_FOUND"

    # Cleared Women Safety officer accesses 0084 cleanly, still 404-blocked on 0092 CSAM.
    _login(client, "DEV_WOMEN_SAFETY_OFFICER")
    ws_res = client.get("/api/v1/grievances/CIP-DEMO-2026-0084/intake")
    assert ws_res.status_code == 200
    ws_body = ws_res.json()
    assert ws_body["is_identity_masked"] is False
    assert ws_body["complainant_display_name"] == "Protected Witness 0084 (Fictional Demo)"
    assert ws_body["contact_authorized_detail"] is not None
    assert ws_body["precise_location_label"] is not None
    assert ws_body["field_visibility"]["voice_transcript"] == "VISIBLE"
    assert ws_body["voice_media_status"] == "DEFERRED_MEDIA_INFRA"
    assert ws_body["voice_media_stream_path"] is None

    csam_blocked = client.get("/api/v1/grievances/CIP-DEMO-2026-0092/intake")
    assert csam_blocked.status_code == 404


def test_field_level_redaction_for_non_clearance_and_readonly_personas(
    client: TestClient,
) -> None:
    _login(client, "DEV_CYBER_ADMIN")
    res = client.get("/api/v1/grievances/CIP-DEMO-2026-0051/intake")
    assert res.status_code == 200
    body = res.json()

    # Non-cleared caller never gets unmasked identity, contact, location, or PII.
    assert body["is_identity_masked"] is True
    assert body["complainant_display_name"] is None
    assert body["contact_authorized_detail"] is None
    assert body["precise_location_label"] is None
    assert body["voice_transcript_text"] is None
    assert body["field_visibility"]["contact_details"] == "REDACTED"
    assert body["field_visibility"]["precise_location"] == "REDACTED"
    assert body["field_visibility"]["original_narrative"] == "MASKED"
    assert body["field_visibility"]["voice_transcript"] == "REDACTED"
    assert body["field_visibility"]["media_reference"] == "DEFERRED"
    assert body["voice_media_stream_path"] is None
    raw_json = json.dumps(body)
    assert "+91-98000-05112" not in raw_json
    assert "S. Kulkarni" not in raw_json

    # Read-only auditor accesses authorized non-restricted intake with strict redactions.
    _login(client, "DEV_READONLY_AUDITOR")
    audit_res = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/intake")
    assert audit_res.status_code == 200
    audit_body = audit_res.json()
    assert audit_body["complainant_display_name"] is None
    assert audit_body["contact_authorized_detail"] is None
    assert audit_body["precise_location_label"] is None

    restricted_auditor = client.get("/api/v1/grievances/CIP-DEMO-2026-0084/intake")
    assert restricted_auditor.status_code == 404


def test_transcript_media_deferred_and_missing_intake_states(client: TestClient) -> None:
    _login(client, "DEV_FIN_FRAUD_OFFICER")
    # 0043 has sanitized helpline transcript + deferred media + no translation.
    res_43 = client.get("/api/v1/grievances/CIP-DEMO-2026-0043/intake")
    assert res_43.status_code == 200
    b43 = res_43.json()
    assert b43["translated_complaint_text"] is None
    assert b43["field_visibility"]["translation"] == "UNAVAILABLE"
    assert b43["voice_transcript_text"] is not None
    assert b43["field_visibility"]["voice_transcript"] == "VISIBLE"
    assert b43["voice_recording_available"] is True
    assert b43["voice_media_status"] == "DEFERRED_MEDIA_INFRA"
    assert b43["voice_media_stream_path"] is None

    # General grievance 0110 has narrative but no translation, recording, or transcript.
    _login(client, "DEV_GENERAL_ADMIN")
    res_110 = client.get("/api/v1/grievances/CIP-DEMO-2026-0110/intake")
    assert res_110.status_code == 200
    b110 = res_110.json()
    assert b110["intake_available"] is True
    assert b110["translated_complaint_text"] is None
    assert b110["voice_recording_available"] is False
    assert b110["voice_transcript_text"] is None

    # 0115 intentionally has no intake record and never fabricates complaint text.
    res_115 = client.get("/api/v1/grievances/CIP-DEMO-2026-0115/intake")
    assert res_115.status_code == 200
    b115 = res_115.json()
    assert b115["intake_available"] is False
    assert b115["original_complaint_text"] is None
    assert b115["field_visibility"]["original_narrative"] == "UNAVAILABLE"


def test_intake_audit_log_excludes_sensitive_payloads(client: TestClient) -> None:
    _login(client, "DEV_FIN_FRAUD_OFFICER")
    res = client.get("/api/v1/grievances/CIP-DEMO-2026-0042/intake")
    assert res.status_code == 200

    audit_log: InMemoryAuditLog = client.app.state.audit_log  # type: ignore[attr-defined]
    intake_events = audit_log.list_events(event_type="INTAKE_ACCESSED")
    assert len(intake_events) >= 1
    latest = intake_events[-1]
    assert latest.outcome == "SUCCESS"
    assert latest.target_resource == "grievance:CIP-DEMO-2026-0042:intake"
    serialized = latest.model_dump_json()
    assert "मदत हवी आहे" not in serialized
    assert "+91-98000" not in serialized
    assert "demo-0042@example.invalid" not in serialized


def test_existing_queue_and_status_mutation_responses_unchanged(client: TestClient) -> None:
    csrf = _login(client, "DEV_FIN_FRAUD_OFFICER")

    queue_res = client.get("/api/v1/grievances")
    assert queue_res.status_code == 200
    first_item = queue_res.json()["items"][0]
    for leaked_key in (
        "original_complaint_text",
        "translated_complaint_text",
        "voice_transcript_text",
        "contact_authorized_detail",
        "precise_location_label",
    ):
        assert leaked_key not in first_item

    detail_body = client.get("/api/v1/grievances/CIP-DEMO-2026-0042").json()
    next_status = detail_body["allowed_next_statuses"][0]
    mut_res = client.patch(
        "/api/v1/grievances/CIP-DEMO-2026-0042/status",
        headers={"X-CSRF-Token": csrf},
        json={
            "new_status": next_status,
            "reason": "Verify unchanged GrievanceDetail mutation payload",
        },
    )
    assert mut_res.status_code == 200
    mut_grievance = mut_res.json()["grievance"]
    for leaked_key in (
        "original_complaint_text",
        "translated_complaint_text",
        "voice_transcript_text",
        "contact_authorized_detail",
    ):
        assert leaked_key not in mut_grievance


def test_openapi_schema_sync_includes_intake_contract(client: TestClient) -> None:
    spec_path = REPO_ROOT / "shared" / "openapi" / "openapi.json"
    saved_spec: dict[str, Any] = json.loads(spec_path.read_text(encoding="utf-8"))
    live_spec: dict[str, Any] = client.app.openapi()  # type: ignore[attr-defined]
    assert "/api/v1/grievances/{grievance_id}/intake" in saved_spec["paths"]
    assert "CaseIntakeResponse" in saved_spec["components"]["schemas"]
    assert set(live_spec["paths"].keys()) == set(saved_spec["paths"].keys())


@pytest.mark.skipif(
    not os.getenv("CIPHER_INTEGRATION_DATABASE_URL"),
    reason="CIPHER_INTEGRATION_DATABASE_URL not set for live PostgreSQL persistence tests",
)
def test_postgres_intake_persistence_seed_and_isolated_alembic_migration() -> None:
    live_url = os.environ["CIPHER_INTEGRATION_DATABASE_URL"]
    pg_settings = Settings(
        env="test",
        persistence_mode="postgres",
        seed_demo_on_startup=True,
        database_url=live_url,
        shared_configs_dir=REPO_ROOT / "shared" / "configs",
    )

    # 1. Verify live PostgreSQL persistence & idempotent seeding.
    app = create_app(settings=pg_settings)
    with TestClient(app, raise_server_exceptions=False) as tc:
        _login(tc, "DEV_FIN_FRAUD_OFFICER")
        pg_res = tc.get("/api/v1/grievances/CIP-DEMO-2026-0042/intake")
        assert pg_res.status_code == 200
        assert pg_res.json()["intake_available"] is True
        assert pg_res.json()["preferred_language"] == "Marathi (mr)"

        _login(tc, "DEV_GENERAL_ADMIN")
        pg_115 = tc.get("/api/v1/grievances/CIP-DEMO-2026-0115/intake")
        assert pg_115.status_code == 200
        assert pg_115.json()["intake_available"] is False

    db_mgr = create_database_manager(pg_settings)
    try:
        registry = BackendConfigRegistry(pg_settings.shared_configs_dir)
        repeat_seed = seed_development_data(
            settings=pg_settings, db_manager=db_mgr, registry=registry
        )
        assert repeat_seed["inserted_grievances"] == 0
        assert repeat_seed["inserted_intake_records"] == 0

        with db_mgr.session_factory() as session:
            intake_rows = int(
                session.scalar(text("SELECT count(*) FROM grievance_intake_records")) or 0
            )
            assert intake_rows == 11
    finally:
        db_mgr.dispose()

    # 2. Verify Alembic upgrade/downgrade cycle inside an isolated schema.
    schema_name = f"cipher_mig_test_{uuid.uuid4().hex[:10]}"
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
                assert "grievance_intake_records" in inspect(iso_engine).get_table_names(
                    schema=schema_name
                )
            finally:
                iso_engine.dispose()

            command.downgrade(alembic_cfg, "0002_core_grievance_persistence")
            iso_engine = create_engine(isolated_url)
            try:
                assert "grievance_intake_records" not in inspect(iso_engine).get_table_names(
                    schema=schema_name
                )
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
