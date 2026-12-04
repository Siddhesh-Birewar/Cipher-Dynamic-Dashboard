from unittest.mock import MagicMock

import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient

from app.core.config import REPO_ROOT, Settings
from app.core.database import DatabaseManager
from app.main import create_app


def test_session_lifecycle_commits_and_closes() -> None:
    mgr = DatabaseManager("postgresql+psycopg://cipher_dev:pw@127.0.0.1:5999/cipher_dev")
    mock_session = MagicMock()
    mgr.session_factory = MagicMock(return_value=mock_session)

    gen = mgr.get_session()
    yielded = next(gen)
    assert yielded is mock_session
    with pytest.raises(StopIteration):
        next(gen)

    mock_session.commit.assert_called_once()
    mock_session.rollback.assert_not_called()
    mock_session.close.assert_called_once()
    mgr.dispose()


def test_session_lifecycle_rolls_back_and_closes_on_error() -> None:
    mgr = DatabaseManager("postgresql+psycopg://cipher_dev:pw@127.0.0.1:5999/cipher_dev")
    mock_session = MagicMock()
    mgr.session_factory = MagicMock(return_value=mock_session)

    gen = mgr.get_session()
    next(gen)
    with pytest.raises(RuntimeError):
        gen.throw(RuntimeError("boom"))

    mock_session.rollback.assert_called_once()
    mock_session.commit.assert_not_called()
    mock_session.close.assert_called_once()
    mgr.dispose()


def test_validation_error_format() -> None:
    settings = Settings(
        env="test",
        database_url="postgresql+psycopg://cipher_dev:pw@127.0.0.1:5999/cipher_dev",
        shared_configs_dir=REPO_ROOT / "shared" / "configs",
    )
    app = create_app(settings=settings)
    extra = APIRouter()

    @extra.get("/_test/items/{item_id}")
    def read_item(item_id: int) -> dict[str, int]:
        return {"item_id": item_id}

    app.include_router(extra)
    with TestClient(app) as tc:
        res = tc.get("/_test/items/not-an-int")
        assert res.status_code == 422
        body = res.json()
        assert body["error"]["code"] == "VALIDATION_ERROR"
        assert "issues" in body["error"]["details"]
