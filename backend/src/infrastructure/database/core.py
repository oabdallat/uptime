import asyncio
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from typing import Annotated, TypeVar

from fastapi import Depends
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from src.infrastructure.database import server_config
from src.infrastructure.database.server_config import DatabaseSettings
from src.domain.common.base import Base  # noqa: F401 — re-export for convenience
from src.domain.common.encrypted_types import configure_field_cipher
from src.infrastructure.services.security.field_cipher import KeyHolderFieldCipher
from src.shared.configuration import get_config

configure_field_cipher(KeyHolderFieldCipher())

DATABASE_PATH = server_config.DATABASE_FILE
_db_cfg = get_config().database


def _set_sqlite_pragmas(dbapi_connection, connection_record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.execute("PRAGMA secure_delete=ON")  # zero overwritten/deleted cells, don't leave old plaintext behind
    cursor.close()


def _engine_kwargs(settings: DatabaseSettings) -> dict:
    kwargs: dict = {"echo": _db_cfg.echo}
    if settings.is_sqlite:
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs.update(
            pool_size=_db_cfg.pool_size,
            max_overflow=_db_cfg.max_overflow,
            pool_pre_ping=_db_cfg.pool_pre_ping,
        )
    return kwargs


def build_engine(settings: DatabaseSettings, **overrides) -> AsyncEngine:
    kwargs = {**_engine_kwargs(settings), **overrides}
    if "poolclass" in overrides:  # NullPool takes no sizing
        kwargs.pop("pool_size", None)
        kwargs.pop("max_overflow", None)
    new_engine = create_async_engine(settings.async_url(), **kwargs)
    if settings.is_sqlite:
        event.listen(new_engine.sync_engine, "connect", _set_sqlite_pragmas)
    return new_engine


settings: DatabaseSettings = server_config.resolve()
engine: AsyncEngine = build_engine(settings)
SessionLocal = async_sessionmaker(autocommit=False, autoflush=False, expire_on_commit=False, bind=engine)


def sync_url() -> str:
    return settings.sync_url().render_as_string(hide_password=False)


async def configure(new_settings: DatabaseSettings) -> None:
    """Points the whole process at another database (the first-run setup does this once)."""
    global settings, engine, SessionLocal
    previous = engine
    settings = new_settings
    engine = build_engine(new_settings)
    SessionLocal = async_sessionmaker(autocommit=False, autoflush=False, expire_on_commit=False, bind=engine)
    await previous.dispose()


# region Isolated event loops
_isolated_engine: ContextVar[AsyncEngine | None] = ContextVar("isolated_engine", default=None)
_isolated_sessions: ContextVar[async_sessionmaker[AsyncSession] | None] = ContextVar(
    "isolated_sessions", default=None
)

_T = TypeVar("_T")


def open_session() -> AsyncSession:
    return (_isolated_sessions.get() or SessionLocal)()


def current_engine() -> AsyncEngine:
    return _isolated_engine.get() or engine


def run_in_isolated_loop(job: Callable[[], Awaitable[_T]]) -> _T:
    async def runner() -> _T:
        isolated = build_engine(settings, poolclass=NullPool)
        engine_token = _isolated_engine.set(isolated)
        sessions_token = _isolated_sessions.set(
            async_sessionmaker(autocommit=False, autoflush=False, expire_on_commit=False, bind=isolated)
        )
        try:
            return await job()
        finally:
            _isolated_sessions.reset(sessions_token)
            _isolated_engine.reset(engine_token)
            await isolated.dispose()

    return asyncio.run(runner())

# endregion Isolated event loops


async def get_db():
    async with SessionLocal() as db:
        yield db


DbSession = Annotated[AsyncSession, Depends(get_db)]
