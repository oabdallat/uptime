from __future__ import annotations

import asyncio
import secrets
from collections.abc import Awaitable, Callable

from sqlalchemy import text
from sqlalchemy.pool import NullPool

from src.application.dto.server_setup.requests import DatabaseChoiceRequest
from src.application.interfaces.i_password_hasher import IPasswordHasher
from src.application.interfaces.i_server_setup_service import IServerSetupService
from src.domain.entities.aggregates.app_user.app_user import AppUser
from src.i18n.keys import Keys
from src.infrastructure.database import core as db_core
from src.infrastructure.database import server_config
from src.infrastructure.database.migrations import migrate_database
from src.infrastructure.database.server_config import DatabaseSettings
from src.infrastructure.repositories.app_user_repository import SQLAppUserRepository
from src.shared.logger import logger

_CONNECT_TIMEOUT_SECONDS = 10
_MAX_MESSAGE_CHARS = 300


class _State:
    """Process-wide: whether the first-run setup is still to do, and the code that unlocks it."""

    def __init__(self) -> None:
        self.required = False
        self.code = ""
        self.lock = asyncio.Lock()
        self.activate: Callable[[], Awaitable[None]] | None = None


_state = _State()


def to_settings(choice: DatabaseChoiceRequest) -> DatabaseSettings:
    return DatabaseSettings(**choice.model_dump())


async def prepare(activate: Callable[[], Awaitable[None]]) -> bool:
    """Called once at startup on a server. True when it is already set up (so the app can start fully)."""
    _state.activate = activate
    if server_config.load() is not None:
        await migrate_database()
        async with db_core.SessionLocal() as db:
            if await SQLAppUserRepository(db).count() > 0:
                return True
    _state.required = True
    _state.code = secrets.token_urlsafe(9)
    # stdout rather than the logger: the log level or console setting must not hide the only way in
    print(f"FIRST-RUN SETUP REQUIRED. Open the site and enter this setup code: {_state.code}", flush=True)
    return False


class ServerSetupService(IServerSetupService):
    def __init__(self, hasher: IPasswordHasher) -> None:
        self._hasher = hasher

    def is_required(self) -> bool:
        return _state.required

    def database_kind(self) -> str:
        return db_core.settings.kind

    def verify_code(self, code: str) -> bool:
        return bool(_state.code) and secrets.compare_digest(code.encode(), _state.code.encode())

    async def test_database(self, database: DatabaseChoiceRequest) -> str | None:
        settings = to_settings(database)
        if settings.is_sqlite:
            return None
        engine = db_core.build_engine(settings, poolclass=NullPool)
        try:
            async with asyncio.timeout(_CONNECT_TIMEOUT_SECONDS):
                async with engine.connect() as connection:
                    await connection.execute(text("SELECT 1"))
            return None
        except Exception as exc:
            first_line = (str(exc).strip().splitlines() or [""])[0]
            return (first_line or type(exc).__name__)[:_MAX_MESSAGE_CHARS]
        finally:
            await engine.dispose()

    async def complete(self, database: DatabaseChoiceRequest, username: str, password: str) -> str | None:
        async with _state.lock:
            if not _state.required:
                return Keys.server_setup.not_required
            settings = to_settings(database)
            previous = db_core.settings
            try:
                await db_core.configure(settings)
                await migrate_database()
                async with db_core.SessionLocal() as db:
                    users = SQLAppUserRepository(db)
                    if await users.get_by_username(username) is not None:
                        await db_core.configure(previous)
                        return Keys.server_setup.username_taken
                    await users.save(AppUser.create(username=username, password_hash=await asyncio.to_thread(self._hasher.hash, password)))
                server_config.save(settings)
            except Exception as exc:
                logger.error("First-run setup failed: {error}", error=exc)
                await db_core.configure(previous)
                return Keys.server_setup.failed

            _state.required = False
            _state.code = ""
            if _state.activate is not None:
                try:
                    await _state.activate()
                except Exception as exc:
                    logger.error("Setup finished but the services could not start: {error}", error=exc)
            return None
