from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.audit import InMemoryAuditLog
from app.core.config import REPO_ROOT, Settings
from app.main import create_app


def _login_persona(client: TestClient, persona_id: str) -> str:
    response = client.post("/api/v1/auth/login", json={"persona_id": persona_id})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["authenticated"] is True
    assert body["user"]["persona_id"] == persona_id
    csrf_token = body["csrf_token"]
    assert csrf_token
    return str(csrf_token)


def test_list_dev_personas_returns_eight_canonical_active_personas(
    client: TestClient,
) -> None:
    response = client.get("/api/v1/auth/personas")
    assert response.status_code == 200
    body = response.json()
    assert body["auth_mode"] == "development"
    persona_ids = [item["persona_id"] for item in body["personas"]]
    assert persona_ids == [
        "DEV_DISTRICT_ADMIN",
        "DEV_CYBER_ADMIN",
        "DEV_FIN_FRAUD_OFFICER",
        "DEV_WOMEN_SAFETY_OFFICER",
        "DEV_CHILD_PROTECTION_OFFICER",
        "DEV_GENERAL_ADMIN",
        "DEV_SENSITIVE_REVIEWER",
        "DEV_READONLY_AUDITOR",
    ]
    assert "DEV_INACTIVE_OFFICER" not in persona_ids


def test_unauthenticated_requests_are_rejected(client: TestClient) -> None:
    endpoints = [
        ("GET", "/api/v1/auth/me"),
        ("POST", "/api/v1/auth/logout"),
        ("GET", "/api/v1/dashboard/overview"),
        ("GET", "/api/v1/grievances"),
        ("GET", "/api/v1/grievances/CIP-DEMO-2026-0042"),
        ("GET", "/api/v1/grievances/CIP-DEMO-2026-0042/timeline"),
        ("PATCH", "/api/v1/grievances/CIP-DEMO-2026-0042/status"),
    ]
    for method, path in endpoints:
        response = client.request(method, path)
        assert response.status_code == 401, f"{method} {path} -> {response.status_code}"
        assert response.json()["error"]["code"] == "AUTHENTICATION_REQUIRED"


def test_invalid_and_inactive_persona_logins_fail(client: TestClient) -> None:
    r_invalid = client.post("/api/v1/auth/login", json={"persona_id": "NON_EXISTENT"})
    assert r_invalid.status_code == 400
    assert r_invalid.json()["error"]["code"] == "INVALID_PERSONA"

    r_inactive = client.post("/api/v1/auth/login", json={"persona_id": "DEV_INACTIVE_OFFICER"})
    assert r_inactive.status_code == 403
    assert r_inactive.json()["error"]["code"] == "ACCOUNT_INACTIVE"


def test_cookie_csrf_and_logout_lifecycle(client: TestClient) -> None:
    csrf = _login_persona(client, "DEV_CYBER_ADMIN")
    assert "cipher_dev_session" in client.cookies

    me_res = client.get("/api/v1/auth/me")
    assert me_res.status_code == 200
    assert me_res.json()["user"]["persona_id"] == "DEV_CYBER_ADMIN"

    # Logout without CSRF fails.
    no_csrf_logout = client.post("/api/v1/auth/logout")
    assert no_csrf_logout.status_code == 403
    assert no_csrf_logout.json()["error"]["code"] == "CSRF_VALIDATION_FAILED"

    # Logout with valid CSRF succeeds and invalidates session server-side.
    ok_logout = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    assert ok_logout.status_code == 200
    assert ok_logout.json()["logged_out"] is True

    after_logout = client.get("/api/v1/auth/me")
    assert after_logout.status_code == 401


def test_expired_session_is_rejected(test_settings: Settings) -> None:
    app = create_app(settings=test_settings)
    with TestClient(app, raise_server_exceptions=False) as tc:
        _login_persona(tc, "DEV_CYBER_ADMIN")
        session_id = tc.cookies.get(test_settings.session_cookie_name)
        assert session_id is not None

        # Force deterministic expiration in the server session store.
        record = app.state.auth_service.store._sessions[session_id]
        record.expires_at = datetime.now(UTC) - timedelta(seconds=10)

        expired_res = tc.get("/api/v1/auth/me")
        assert expired_res.status_code == 401
        assert expired_res.json()["error"]["code"] == "SESSION_EXPIRED"


def test_spoofed_client_role_headers_do_not_grant_privileges(client: TestClient) -> None:
    spoof_headers = {
        "X-Persona-Id": "DEV_CHILD_PROTECTION_OFFICER",
        "X-Roles": "ROLE_CHILD_SAFEGUARDING_OFFICER,ROLE_DISTRICT_ADMIN",
        "X-Actor-Id": "actor_dev_child_protection_officer",
    }
    anon = client.get("/api/v1/grievances/CIP-DEMO-2026-0092", headers=spoof_headers)
    assert anon.status_code == 401

    _login_persona(client, "DEV_CYBER_ADMIN")
    # Spoofed header while authenticated still masks restricted child protection case as 404.
    masked = client.get("/api/v1/grievances/CIP-DEMO-2026-0092", headers=spoof_headers)
    assert masked.status_code == 404
    assert masked.json()["error"]["code"] == "CASE_NOT_FOUND"


def test_rbac_abac_cross_domain_jurisdiction_subdomain_and_404_masking(
    client: TestClient,
) -> None:
    # 1. Financial Fraud Officer: allowed CYBER_FINANCIAL_FRAUD across DIST-01 & DIST-02;
    # denied CYBER_IDENTITY_THEFT (403) and restricted cases (404).
    _login_persona(client, "DEV_FIN_FRAUD_OFFICER")
    assert client.get("/api/v1/grievances/CIP-DEMO-2026-0042").status_code == 200
    assert client.get("/api/v1/grievances/CIP-DEMO-2026-0078").status_code == 200

    cross_subdomain = client.get("/api/v1/grievances/CIP-DEMO-2026-0051")
    assert cross_subdomain.status_code == 403
    assert cross_subdomain.json()["error"]["code"] == "FORBIDDEN_CASE_ACCESS"
    assert "Impersonation" not in cross_subdomain.text

    cross_domain = client.get("/api/v1/grievances/CIP-DEMO-2026-0110")
    assert cross_domain.status_code == 403

    restricted_ws = client.get("/api/v1/grievances/CIP-DEMO-2026-0084")
    assert restricted_ws.status_code == 404

    # 2. Cyber Admin (DIST-01): allowed DIST-01 cyber cases, denied DIST-02 & restricted.
    _login_persona(client, "DEV_CYBER_ADMIN")
    assert client.get("/api/v1/grievances/CIP-DEMO-2026-0051").status_code == 200
    assert client.get("/api/v1/grievances/CIP-DEMO-2026-0078").status_code == 403
    assert client.get("/api/v1/grievances/CIP-DEMO-2026-0084").status_code == 404
    assert client.get("/api/v1/grievances/CIP-DEMO-2026-0092").status_code == 404

    # 3. District Admin: non-restricted cross-domain in DIST-01 OK, restricted STILL 404.
    _login_persona(client, "DEV_DISTRICT_ADMIN")
    assert client.get("/api/v1/grievances/CIP-DEMO-2026-0110").status_code == 200
    assert client.get("/api/v1/grievances/CIP-DEMO-2026-0099").status_code == 404

    # 4. Restricted cells strictly isolated to matching clearance.
    _login_persona(client, "DEV_WOMEN_SAFETY_OFFICER")
    assert client.get("/api/v1/grievances/CIP-DEMO-2026-0084").status_code == 200
    assert client.get("/api/v1/grievances/CIP-DEMO-2026-0092").status_code == 404

    _login_persona(client, "DEV_CHILD_PROTECTION_OFFICER")
    assert client.get("/api/v1/grievances/CIP-DEMO-2026-0092").status_code == 200
    assert client.get("/api/v1/grievances/CIP-DEMO-2026-0084").status_code == 404

    _login_persona(client, "DEV_SENSITIVE_REVIEWER")
    assert client.get("/api/v1/grievances/CIP-DEMO-2026-0099").status_code == 200
    assert client.get("/api/v1/grievances/CIP-DEMO-2026-0092").status_code == 404

    _login_persona(client, "DEV_GENERAL_ADMIN")
    assert client.get("/api/v1/grievances/CIP-DEMO-2026-0115").status_code == 200
    assert client.get("/api/v1/grievances/CIP-DEMO-2026-0042").status_code == 403


def test_dev_auth_fails_closed_in_staging_and_production() -> None:
    with pytest.raises(ValidationError):
        Settings(env="production")

    with pytest.raises(ValidationError):
        Settings(env="staging", auth_mode="development")

    prod_settings = Settings(
        env="production",
        auth_mode="production",
        database_url="postgresql+psycopg://cipher_dev:pw@127.0.0.1:5999/cipher_prod",
        allowed_origins=["https://cipher.example.gov.in"],
        shared_configs_dir=REPO_ROOT / "shared" / "configs",
    )
    prod_app = create_app(settings=prod_settings)
    with TestClient(prod_app, raise_server_exceptions=False) as tc:
        personas_res = tc.get("/api/v1/auth/personas")
        assert personas_res.status_code == 404
        assert personas_res.json()["error"]["code"] == "DEV_AUTH_DISABLED"

        login_res = tc.post("/api/v1/auth/login", json={"persona_id": "DEV_CYBER_ADMIN"})
        assert login_res.status_code == 403
        assert login_res.json()["error"]["code"] == "DEV_AUTH_DISABLED"

        # Cookie tokens cannot activate protected routes in production mode.
        tc.cookies.set(prod_settings.session_cookie_name, "forged_dev_token")
        me_res = tc.get("/api/v1/auth/me")
        assert me_res.status_code == 401


def test_audit_log_records_security_events_without_secrets(client: TestClient) -> None:
    csrf = _login_persona(client, "DEV_CYBER_ADMIN")
    client.get("/api/v1/grievances/CIP-DEMO-2026-0092")
    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})

    audit_log: InMemoryAuditLog = client.app.state.audit_log
    events = audit_log.list_events()
    types = [e.event_type for e in events]
    assert "LOGIN" in types
    assert "ACCESS_DENIED" in types
    assert "LOGOUT" in types

    serialized = str([e.model_dump() for e in events])
    assert csrf not in serialized
    assert "cipher_dev_local_only" not in serialized
