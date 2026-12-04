import asyncio
import time
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from src.api import app as app_module
from src.api.app import create_app
from src.i18n.keys import Keys
from src.infrastructure.database import core as db_core
from src.infrastructure.services.security.key_holder import key_holder
from src.infrastructure.services.security.vault_activity import vault_activity
from src.infrastructure.tasks import vault_auto_lock_executor as executor


def test_auto_lock_without_launch_token_returns_401(client: TestClient):
    response = client.get("/api/v1/vault/auto-lock")
    assert response.status_code == 401


def test_auto_lock_defaults_to_never(client: TestClient, launch_headers: dict):
    response = client.get("/api/v1/vault/auto-lock", headers=launch_headers)
    assert response.status_code == 200
    assert response.json() == {"mode": "never", "minutes": 15}


def test_auto_lock_round_trip(client: TestClient, launch_headers: dict):
    put = client.put(
        "/api/v1/vault/auto-lock",
        json={"mode": "after_idle", "minutes": 30},
        headers=launch_headers,
    )
    assert put.status_code == 200
    assert put.json() == {"mode": "after_idle", "minutes": 30}

    get = client.get("/api/v1/vault/auto-lock", headers=launch_headers)
    assert get.json() == {"mode": "after_idle", "minutes": 30}

    client.put("/api/v1/vault/auto-lock", json={"mode": "on_window_close"}, headers=launch_headers)
    get = client.get("/api/v1/vault/auto-lock", headers=launch_headers)
    assert get.json() == {"mode": "on_window_close", "minutes": 15}


def test_auto_lock_rejects_unknown_mode(client: TestClient, launch_headers: dict):
    response = client.put(
        "/api/v1/vault/auto-lock", json={"mode": "sometimes", "minutes": 5}, headers=launch_headers
    )
    assert response.status_code == 422


def test_auto_lock_rejects_out_of_range_minutes(client: TestClient, launch_headers: dict):
    for minutes in (0, 1441):
        response = client.put(
            "/api/v1/vault/auto-lock",
            json={"mode": "after_idle", "minutes": minutes},
            headers=launch_headers,
        )
        assert response.status_code == 422


def test_auto_lock_cannot_be_changed_while_locked(client: TestClient, launch_headers: dict):
    client.post("/api/v1/vault/password", json={"newPassword": "hunter22"}, headers=launch_headers)
    client.post("/api/v1/vault/lock", headers=launch_headers)

    response = client.put(
        "/api/v1/vault/auto-lock", json={"mode": "never", "minutes": 15}, headers=launch_headers
    )
    assert response.status_code == 423
    assert response.json()["message_code"] == Keys.vault.locked

    assert client.get("/api/v1/vault/auto-lock", headers=launch_headers).status_code == 200


# region Background loop (wired into the app lifespan)

def test_idle_vault_is_locked_by_the_background_loop(
    monkeypatch: pytest.MonkeyPatch, client_with_fast_auto_lock: TestClient, launch_headers: dict
):
    client = client_with_fast_auto_lock
    client.post("/api/v1/vault/password", json={"newPassword": "hunter22"}, headers=launch_headers)
    client.put(
        "/api/v1/vault/auto-lock", json={"mode": "after_idle", "minutes": 1}, headers=launch_headers
    )

    long_ago = time.monotonic() - 7200
    monkeypatch.setattr(vault_activity, "_last_activity", long_ago)
    monkeypatch.setattr(key_holder, "_unlocked_at", long_ago)

    deadline = time.monotonic() + 5
    while key_holder.is_unlocked() and time.monotonic() < deadline:
        time.sleep(0.05)

    status = client.get("/api/v1/vault/status", headers=launch_headers).json()
    assert status["isUnlocked"] is False
    assert status["isProtected"] is True


@pytest.fixture
def client_with_fast_auto_lock(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Generator[TestClient, None, None]:
    # A file database: the in-memory one is a single connection, so the loop closing its session
    # could roll back a request's uncommitted write.
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'auto_lock.db'}")
    monkeypatch.setattr(db_core, "engine", engine)
    monkeypatch.setattr(db_core, "SessionLocal", async_sessionmaker(expire_on_commit=False, autoflush=False, bind=engine))
    monkeypatch.setattr(
        app_module, "run_auto_lock_loop", lambda: executor.run_auto_lock_loop(interval_seconds=0.05)
    )
    app = create_app()
    with TestClient(app, base_url="http://127.0.0.1") as test_client:
        yield test_client
    asyncio.run(db_core.engine.dispose())

# endregion Background loop (wired into the app lifespan)
