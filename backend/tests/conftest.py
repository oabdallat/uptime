# ruff: noqa: E402  (the environment below must be set before anything from src is imported)
import asyncio
import os
import sys
import tempfile
from pathlib import Path
from typing import AsyncGenerator, Generator

TEST_ADMIN_USERNAME = "admin@example.com"
TEST_ADMIN_PASSWORD = "admin-test-password"

# The configuration and data directories are read when `src` is first imported, so this comes first.
os.environ.setdefault("ENVIRONMENT", "development")
os.environ.setdefault("UPTIME_ENVIRONMENT", "development")
os.environ.setdefault("UPTIME_DATA_DIR", tempfile.mkdtemp(prefix="uptime-tests-"))
# These are only read in server mode (see `server_mode`); desktop tests ignore them.
os.environ.setdefault("UPTIME_COOKIE_SECURE", "false")
os.environ.setdefault("UPTIME_SECRET_KEY", "test-secret-key-test-secret-key-0123456789")

import pytest
from cryptography.fernet import Fernet
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.domain.common.base import Base
from src.infrastructure.database import core as db_core
from src.infrastructure.database import server_config
from src.infrastructure.services.server_setup import server_setup_service
from src.infrastructure.services.security.password_hasher import Argon2PasswordHasher
from src.infrastructure.repositories.app_user_repository import SQLAppUserRepository
from src.domain.entities.aggregates.app_user.app_user import AppUser
from src.api.security import CSRF_HEADER, CSRF_VALUE
from src.infrastructure.services.security.unlock_throttle import login_throttle, unlock_throttle
from src.infrastructure.services.security.key_holder import key_holder
from src.infrastructure.services.security.launch_token import get_launch_token
from src.shared.app_mode import MODE_ENV, get_app_mode
from src.shared.configuration import get_config

get_config.cache_clear()  # a run from the repo root can load the config before the env above is set


backend_path = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_path))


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
def in_memory_keyring(monkeypatch: pytest.MonkeyPatch) -> None:
    """Off Windows the desktop vault key lives in the system keyring; tests must never touch the real one."""
    if sys.platform == "win32":
        return
    from keyring.backends.SecretService import Keyring

    entries: dict[tuple[str, str], str] = {}
    monkeypatch.setattr(Keyring, "__init__", lambda self: None)
    monkeypatch.setattr(Keyring, "get_password", lambda self, service, user: entries.get((service, user)))
    monkeypatch.setattr(Keyring, "set_password", lambda self, service, user, value: entries.__setitem__((service, user), value))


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
    login_throttle.reset()
    yield
    unlock_throttle.reset()
    login_throttle.reset()


@pytest.fixture
def launch_headers() -> dict:
    return {"X-Launch-Token": get_launch_token()}


# endregion Core fixtures


# region Server mode

@pytest.fixture
def server_mode(monkeypatch: pytest.MonkeyPatch) -> Generator[None, None, None]:
    """Runs the test as a hosted server. The mode is read at app creation, so build the app after this."""
    monkeypatch.setenv(MODE_ENV, "server")
    get_app_mode.cache_clear()
    yield
    get_app_mode.cache_clear()


@pytest.fixture(autouse=True)
def _isolated_server_setup(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Every test starts as a server that has never been set up, with its own config and database files."""
    monkeypatch.setattr(server_config, "CONFIG_FILE", tmp_path / "server.config")
    monkeypatch.setattr(server_config, "DATABASE_FILE", tmp_path / "app.db")
    monkeypatch.setattr(server_setup_service, "_state", server_setup_service._State())


@pytest.fixture
def server_client(server_mode: None, client: TestClient) -> TestClient:
    """`client`, but for an app created in server mode."""
    return client


@pytest.fixture
def ready_server_client(server_client: TestClient) -> TestClient:
    """`server_client` after the first-run setup: the schema exists and the admin account is created."""

    async def seed() -> None:
        async with db_core.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with db_core.SessionLocal() as db:
            await SQLAppUserRepository(db).save(
                AppUser.create(username=TEST_ADMIN_USERNAME, password_hash=Argon2PasswordHasher().hash(TEST_ADMIN_PASSWORD))
            )
        server_setup_service._state.required = False
        activate = server_setup_service._state.activate
        if activate is not None:
            await activate()

    assert server_client.portal is not None
    server_client.portal.call(seed)
    return server_client


@pytest.fixture
def auth_headers(ready_server_client: TestClient) -> dict:
    """Signs the server test client in (the cookie lands in its jar) and returns the CSRF header."""
    server_client = ready_server_client
    response = server_client.post(
        "/api/v1/session",
        json={"username": TEST_ADMIN_USERNAME, "password": TEST_ADMIN_PASSWORD},
        headers={CSRF_HEADER: CSRF_VALUE},
    )
    assert response.status_code == 201, response.text
    return {CSRF_HEADER: CSRF_VALUE}

# endregion Server mode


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
