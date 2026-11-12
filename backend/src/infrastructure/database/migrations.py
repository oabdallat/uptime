from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from enum import Enum
from functools import lru_cache
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Connection
from sqlalchemy.pool import StaticPool

from src.application.common.constants.path import ALEMBIC_DIR
from src.infrastructure.database import core as db_core
from src.infrastructure.database.schema_signature import schema_signature
from src.shared.logger import logger


# The hosted web build used to be a separate project with its own chain: it dropped `app_vault.windows_lock`
# (a server has no Windows account) and recorded these revisions. Each one is mapped to the revision in this
# chain that has the same schema apart from that column, so those databases keep working after the merge.
_RETIRED_WEB_REVISIONS: dict[str, str] = {
    "c3a1d7e5b902": "77f778d4fdbf",  # drop_windows_lock
    "b8e2f41a6d07": "a3c1d7e45b92",  # endpoint_base_url_override, applied after drop_windows_lock
}


class MigrationFailure(Enum):
    NEWER = "newer"  # created by a newer version of the app than this one
    UNRECOGNISED = "unrecognised"  # no version recorded and not the baseline layout
    FAILED = "failed"  # a migration step raised


class MigrationError(Exception):
    def __init__(self, reason: MigrationFailure, detail: str = "") -> None:
        super().__init__(f"{reason.value}: {detail}" if detail else reason.value)
        self.reason = reason


@dataclass(frozen=True)
class MigrationOutcome:
    from_revision: str | None  # None for a database that was empty
    to_revision: str

    @property
    def upgraded(self) -> bool:
        return self.from_revision is not None and self.from_revision != self.to_revision


@dataclass(frozen=True)
class MigratedDatabase:
    db_bytes: bytes
    outcome: MigrationOutcome


class Migrator:
    def __init__(self, script_location: Path) -> None:
        self._script_location = script_location
        self._script = ScriptDirectory(str(script_location))
        self._baseline_signature: str | None = None

    # region Revisions

    @property
    def head_revision(self) -> str:
        head = self._script.get_current_head()
        if head is None:
            raise MigrationError(MigrationFailure.FAILED, "no migrations found")
        return head

    @property
    def baseline_revision(self) -> str:
        bases = self._script.get_bases()
        if len(bases) != 1:
            raise MigrationError(MigrationFailure.FAILED, "expected exactly one root migration")
        return bases[0]

    def _known_revisions(self) -> set[str]:
        return {revision.revision for revision in self._script.walk_revisions()}

    # endregion Revisions

    # region Migrate

    def migrate_connection(self, connection: Connection) -> MigrationOutcome:
        current = MigrationContext.configure(connection).get_current_revision()
        has_tables = bool(set(inspect(connection).get_table_names()) - {"alembic_version"})

        if current is None:
            if not has_tables:
                self._upgrade(connection)
                return MigrationOutcome(None, self.head_revision)

            if connection.dialect.name != "sqlite" or _signature(connection) != self.baseline_signature():
                raise MigrationError(MigrationFailure.UNRECOGNISED)
            self._run(connection, lambda config: command.stamp(config, self.baseline_revision))
            current = self.baseline_revision
        elif current in _RETIRED_WEB_REVISIONS:
            current = _adopt_retired_web_database(connection, current)
        elif current not in self._known_revisions():
            raise MigrationError(MigrationFailure.NEWER, current)

        self._upgrade(connection)
        return MigrationOutcome(current, self.head_revision)

    def migrate_bytes(self, db_bytes: bytes) -> MigratedDatabase:
        raw = sqlite3.connect(":memory:")
        engine = None
        try:
            raw.deserialize(db_bytes)
            raw.execute("PRAGMA foreign_keys=ON")  # same rules as the live connection
            engine = create_engine("sqlite://", creator=lambda: raw, poolclass=StaticPool)
            with engine.begin() as connection:
                outcome = self.migrate_connection(connection)
            return MigratedDatabase(db_bytes=raw.serialize(), outcome=outcome)
        except MigrationError:
            raise
        except Exception as exc:
            raise MigrationError(MigrationFailure.FAILED, str(exc)) from exc
        finally:
            if engine is not None:
                engine.dispose()
            raw.close()

    def baseline_signature(self) -> str:
        if self._baseline_signature is None:
            raw = sqlite3.connect(":memory:")
            engine = create_engine("sqlite://", creator=lambda: raw, poolclass=StaticPool)
            try:
                with engine.begin() as connection:
                    self._run(connection, lambda config: command.upgrade(config, self.baseline_revision))
                    self._baseline_signature = _signature(connection)
            finally:
                engine.dispose()
                raw.close()
        return self._baseline_signature

    # endregion Migrate

    def _upgrade(self, connection: Connection) -> None:
        try:
            self._run(connection, lambda config: command.upgrade(config, "head"))
        except Exception as exc:
            raise MigrationError(MigrationFailure.FAILED, str(exc)) from exc

    def _run(self, connection: Connection, action) -> None:
        config = Config()
        config.set_main_option("script_location", str(self._script_location).replace("%", "%%"))
        config.attributes["connection"] = connection
        action(config)


def _adopt_retired_web_database(connection: Connection, retired: str) -> str:
    target = _RETIRED_WEB_REVISIONS[retired]
    columns = {column["name"] for column in inspect(connection).get_columns("app_vault")}
    if "windows_lock" not in columns:
        default = "FALSE" if connection.dialect.name == "postgresql" else "0"
        connection.exec_driver_sql(f"ALTER TABLE app_vault ADD COLUMN windows_lock BOOLEAN NOT NULL DEFAULT {default}")
    connection.execute(text("UPDATE alembic_version SET version_num = :v"), {"v": target})
    logger.info("Adopted a database from the standalone web build: {old} -> {new}", old=retired, new=target)
    return target


def _signature(connection: Connection) -> str:
    return schema_signature(lambda sql: connection.exec_driver_sql(sql).fetchall())


@lru_cache(maxsize=1)
def get_migrator() -> Migrator:
    return Migrator(ALEMBIC_DIR)


async def migrate_database() -> None:
    migrator = get_migrator()
    async with db_core.engine.begin() as connection:
        outcome = await connection.run_sync(migrator.migrate_connection)
    if outcome.upgraded:
        logger.info(
            "Database migrated from {old} to {new}", old=outcome.from_revision, new=outcome.to_revision
        )
