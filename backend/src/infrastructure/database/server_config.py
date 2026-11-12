from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from typing import Literal

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.engine import URL

from src.application.common.constants.path import DATA_DIR
from src.shared.app_mode import is_server

CONFIG_FILE = DATA_DIR / "server.config"
DatabaseKind = Literal["sqlite", "postgresql"]
DATABASE_FILE = DATA_DIR / "app.db"
DEFAULT_POSTGRES_PORT = 5432


class ServerConfigError(RuntimeError):
    pass


@dataclass(frozen=True)
class DatabaseSettings:
    """Where the app keeps its data. The desktop app always uses SQLite; a server chooses on first run."""

    kind: DatabaseKind = "sqlite"
    host: str = ""
    port: int = DEFAULT_POSTGRES_PORT
    database: str = ""
    username: str = ""
    password: str = ""
    ssl: bool = False

    @property
    def is_sqlite(self) -> bool:
        return self.kind == "sqlite"

    def async_url(self) -> URL:
        return self._url("sqlite+aiosqlite" if self.is_sqlite else "postgresql+asyncpg", "ssl")

    def sync_url(self) -> URL:
        """For Alembic and APScheduler's job store, which are synchronous."""
        return self._url("sqlite" if self.is_sqlite else "postgresql+psycopg2", "sslmode")

    def _url(self, driver: str, ssl_param: str) -> URL:
        if self.is_sqlite:
            return URL.create(driver, database=DATABASE_FILE.as_posix())
        return URL.create(
            driver,
            username=self.username or None,
            password=self.password or None,
            host=self.host,
            port=self.port,
            database=self.database,
            query={ssl_param: "require"} if self.ssl else {},
        )


def _cipher() -> Fernet:
    from src.infrastructure.services.security.server_secret import config_wrapping_key

    return Fernet(config_wrapping_key())


def load() -> DatabaseSettings | None:
    """The server's saved choice, or None before the first-run setup has completed."""
    if not CONFIG_FILE.exists():
        return None
    try:
        data = json.loads(_cipher().decrypt(CONFIG_FILE.read_bytes()))
    except InvalidToken as exc:
        raise ServerConfigError(
            f"{CONFIG_FILE} cannot be read: UPTIME_SECRET_KEY (or server.secret) is not the one it was saved with"
        ) from exc
    return DatabaseSettings(**data["database"])


def save(settings: DatabaseSettings) -> None:
    data = _cipher().encrypt(json.dumps({"database": asdict(settings)}).encode("utf-8"))
    fd = os.open(CONFIG_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)


def resolve() -> DatabaseSettings:
    """What the process should connect to right now."""
    return (load() if is_server() else None) or DatabaseSettings()
