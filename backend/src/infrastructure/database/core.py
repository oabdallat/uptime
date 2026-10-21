import asyncio
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from typing import Annotated, TypeVar

from fastapi import Depends
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from src.application.common.constants.path import DATA_DIR
from src.domain.common.base import Base  # noqa: F401 — re-export for convenience
from src.domain.common.encrypted_types import configure_field_cipher
from src.infrastructure.services.security.field_cipher import KeyHolderFieldCipher
from src.shared.configuration import get_config

configure_field_cipher(KeyHolderFieldCipher())

DATABASE_PATH = DATA_DIR / "app.db"
DATABASE_URL = f"sqlite+aiosqlite:///{DATABASE_PATH.as_posix()}"
SYNC_DATABASE_URL = DATABASE_URL.replace("+aiosqlite", "")  # for Alembic, which runs sync
_is_sqlite = DATABASE_URL.startswith("sqlite")

_db_cfg = get_config().database
_engine_kwargs: dict = {"echo": _db_cfg.echo}
if _is_sqlite:
    _engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    _engine_kwargs.update(
        pool_size=_db_cfg.pool_size,
        max_overflow=_db_cfg.max_overflow,
        pool_pre_ping=_db_cfg.pool_pre_ping,
    )

engine = create_async_engine(DATABASE_URL, **_engine_kwargs)


def _set_sqlite_pragmas(dbapi_connection, connection_record) -> None:
    if not _is_sqlite:
        return
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.execute("PRAGMA secure_delete=ON")  # zero overwritten/deleted cells, don't leave old plaintext behind
    cursor.close()


event.listen(engine.sync_engine, "connect", _set_sqlite_pragmas)

SessionLocal = async_sessionmaker(
    autocommit=False, autoflush=False, expire_on_commit=False, bind=engine
)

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
        isolated = create_async_engine(
            DATABASE_URL, poolclass=NullPool, **{k: v for k, v in _engine_kwargs.items() if k in ("echo", "connect_args")}
        )
        event.listen(isolated.sync_engine, "connect", _set_sqlite_pragmas)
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
