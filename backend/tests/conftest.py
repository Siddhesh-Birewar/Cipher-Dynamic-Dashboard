from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

from app.core.config import REPO_ROOT, Settings
from app.main import create_app


@pytest.fixture()
def test_settings() -> Settings:
    return Settings(
        env="test",
        database_url="postgresql+psycopg://cipher_dev:cipher_dev_local_only@127.0.0.1:5999/cipher_test",
        allowed_origins=["http://127.0.0.1:5173"],
        shared_configs_dir=REPO_ROOT / "shared" / "configs",
    )


@pytest.fixture()
def client(test_settings: Settings) -> Generator[TestClient, None, None]:
    app = create_app(settings=test_settings)
    with TestClient(app, raise_server_exceptions=False) as tc:
        yield tc
