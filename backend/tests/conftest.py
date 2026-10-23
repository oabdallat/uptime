import asyncio
import os
import sys
import tempfile
from pathlib import Path
from typing import AsyncGenerator, Generator


import pytest
from cryptography.fernet import Fernet
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.domain.common.base import Base
from src.infrastructure.database import core as db_core
from src.infrastructure.services.security.unlock_throttle import unlock_throttle
from src.infrastructure.services.security.key_holder import key_holder
from src.infrastructure.services.security.launch_token import get_launch_token


backend_path = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_path))

os.environ.setdefault("ENVIRONMENT", "development")
os.environ.setdefault("UPTIME_DATA_DIR", tempfile.mkdtemp(prefix="uptime-tests-"))

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


def _make_test_db() -> tuple:
    engine = create_async_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        echo=False,
    )
    session_factory = async_sessionmaker(
        autocommit=False, autoflush=False, expire_on_commit=False, bind=engine
    )
    return engine, session_factory


# region Core fixtures

@pytest.fixture(scope="function")
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(autouse=True)
def vault_key():
    """Encrypted columns need an unlocked vault to write; tests that exercise the locked
    state clear the key themselves."""
    was_unlocked = key_holder.is_unlocked()
    previous = key_holder.require_dek() if was_unlocked else None
    key_holder.set_key(Fernet.generate_key())
    yield
    if previous is not None:
        key_holder.set_key(previous)
    else:
        key_holder.clear()


@pytest.fixture(scope="function")
def session_factory(monkeypatch: pytest.MonkeyPatch) -> async_sessionmaker:
    engine, factory = _make_test_db()
    monkeypatch.setattr(db_core, "SessionLocal", factory)
    monkeypatch.setattr(db_core, "engine", engine)
    return factory


@pytest.fixture(scope="function")
async def db_session(session_factory: async_sessionmaker) -> AsyncGenerator[AsyncSession, None]:
    async with db_core.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session = session_factory()
    try:
        yield session
    finally:
        await session.close()
        await db_core.engine.dispose()


@pytest.fixture(scope="function")
def client(session_factory: async_sessionmaker) -> Generator[TestClient, None, None]:
    app = create_app()
    try:
        with TestClient(app, base_url="http://127.0.0.1") as test_client:
            yield test_client
    finally:
        asyncio.run(db_core.engine.dispose())


@pytest.fixture(autouse=True)
def _reset_unlock_throttle() -> Generator[None, None, None]:
    unlock_throttle.reset()
    yield
    unlock_throttle.reset()


@pytest.fixture
def launch_headers() -> dict:
    return {"X-Launch-Token": get_launch_token()}

# endregion Core fixtures


# region Project helpers

def create_monitored_project(
    client: TestClient,
    headers: dict,
    *,
    name: str = "Prod API",
    base_url: str = "https://api.example.com",
    token_request: dict | None = None,
    auth: dict | None = None,
) -> tuple[str, str]:
    environment: dict = {"name": "Default", "baseUrl": base_url, "isDefault": True}
    if token_request is not None:
        environment["auth"] = {"type": "login_request", "tokenRequest": token_request}
    if auth is not None:
        environment["auth"] = auth
    monitoring: dict = {"environments": [environment]}
    response = client.post(
        "/api/v1/projects",
        json={"name": name, "monitoring": monitoring},
        headers=headers,
    )
    body = response.json()
    project_id = body["id"]
    environment_id = body["monitoring"]["environments"][0]["id"]
    return project_id, environment_id


def create_endpoint(
    client: TestClient,
    headers: dict,
    project_id: str,
    environment_id: str,
    *,
    name: str = "Health",
    path: str = "/health",
    **extra: object,
) -> str:
    response = client.post(
        "/api/v1/endpoints",
        json={
            "projectId": project_id,
            "environmentId": environment_id,
            "name": name,
            "path": path,
            **extra,
        },
        headers=headers,
    )
    return response.json()["id"]

# endregion Project helpers
