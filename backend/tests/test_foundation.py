import os

import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import REPO_ROOT, Settings
from app.core.errors import AppError
from app.main import create_app


def test_app_initialization_and_liveness(client: TestClient) -> None:
    response = client.get("/health/live", headers={"X-Request-ID": "req_test_live_001"})
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "req_test_live_001"
    body = response.json()
    assert body["status"] == "ok"
    assert "timestamp" in body
    assert body["timestamp"].endswith("Z")


def test_readiness_returns_503_when_postgres_unavailable(client: TestClient) -> None:
    response = client.get("/health/ready")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "not_ready"
    assert body["dependencies"]["database"]["status"] == "unavailable"
    assert body["dependencies"]["frozen_configs"]["status"] == "ok"
    assert "5999" not in body["dependencies"]["database"]["detail"]
    assert "cipher_dev_local_only" not in str(body)


def test_readiness_returns_200_when_database_healthy(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        client.app.state.db_manager,
        "check_connectivity",
        lambda: (True, "PostgreSQL connection verified."),
    )
    response = client.get("/health/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["dependencies"]["database"]["status"] == "ok"


def test_system_info_excludes_secrets_and_paths(client: TestClient) -> None:
    response = client.get("/api/v1/system/info")
    assert response.status_code == 200
    body = response.json()
    assert body["api_prefix"] == "/api/v1"
    assert body["taxonomy_version"] == "1.0.0-frozen"
    assert body["workspace_config_count"] == 11
    assert body["implemented_endpoints"] == [
        "GET /health/live",
        "GET /health/ready",
        "GET /api/v1/system/info",
    ]
    serialized = str(body)
    assert "postgresql" not in serialized.lower()
    assert "/Users/" not in serialized


def test_settings_rejects_sqlite_and_wildcard_cors(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValidationError):
        Settings(database_url="sqlite:///./test.db")

    with pytest.raises(ValidationError):
        Settings(allowed_origins="*")

    monkeypatch.setenv("CIPHER_ALLOWED_ORIGINS", "http://127.0.0.1:5173,http://localhost:5173")
    env_settings = Settings(
        database_url="postgresql+psycopg://cipher_dev:pw@127.0.0.1:5999/cipher_dev"
    )
    assert env_settings.allowed_origins == [
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ]


def test_standardized_errors_and_safe_unhandled_exception(test_settings: Settings) -> None:
    app = create_app(settings=test_settings)
    extra = APIRouter()

    @extra.get("/_test/app-error")
    def trigger_app_error() -> None:
        raise AppError(
            status_code=400,
            code="INVALID_FILTER",
            title="Invalid Filter",
            message="Unsupported filter parameter.",
        )

    @extra.get("/_test/crash")
    def trigger_crash() -> None:
        raise RuntimeError("SECRET_INTERNAL_DSN_SHOULD_NOT_LEAK")

    app.include_router(extra)

    with TestClient(app, raise_server_exceptions=False) as tc:
        r1 = tc.get("/_test/app-error")
        assert r1.status_code == 400
        assert r1.headers["content-type"].startswith("application/problem+json")
        assert r1.json()["error"]["code"] == "INVALID_FILTER"
        assert r1.json()["error"]["request_id"].startswith("req_")

        r2 = tc.get("/_test/crash")
        assert r2.status_code == 500
        assert r2.json()["error"]["code"] == "INTERNAL_SERVER_ERROR"
        assert "SECRET_INTERNAL_DSN_SHOULD_NOT_LEAK" not in r2.text
        assert "Traceback" not in r2.text

        r3 = tc.get("/nonexistent-route")
        assert r3.status_code == 404
        assert r3.json()["error"]["code"] == "HTTP_404"


def test_openapi_schema_generation(client: TestClient) -> None:
    response = client.get("/openapi.json")
    assert response.status_code == 200
    spec = response.json()
    assert "/health/live" in spec["paths"]
    assert "/health/ready" in spec["paths"]
    assert "/api/v1/system/info" in spec["paths"]
    assert spec["openapi"].startswith("3.1")


@pytest.mark.skipif(
    not os.getenv("CIPHER_INTEGRATION_DATABASE_URL"),
    reason="CIPHER_INTEGRATION_DATABASE_URL not set for live PostgreSQL integration test",
)
def test_live_postgres_readiness_and_session_lifecycle() -> None:
    live_url = os.environ["CIPHER_INTEGRATION_DATABASE_URL"]
    settings = Settings(
        env="test",
        database_url=live_url,
        shared_configs_dir=REPO_ROOT / "shared" / "configs",
    )
    app = create_app(settings=settings)
    with TestClient(app) as tc:
        res = tc.get("/health/ready")
        assert res.status_code == 200
        assert res.json()["status"] == "ready"
        gen = app.state.db_manager.get_session()
        session = next(gen)
        assert session.is_active
        gen.close()
