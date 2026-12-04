from __future__ import annotations

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from src.application.common.backup.backup_codec import BackupCounts
from src.infrastructure.database.schema_signature import schema_signature

_BUSY_TIMEOUT_SECONDS = 30


@dataclass(frozen=True)
class DatabaseFacts:
    is_healthy: bool
    schema_signature: str
    schema_revision: str | None
    counts: BackupCounts
    vault_protected: bool | None
    windows_lock: bool = False


def snapshot(db_path: Path) -> bytes:
    with closing(sqlite3.connect(db_path, timeout=_BUSY_TIMEOUT_SECONDS)) as source, closing(
        sqlite3.connect(":memory:")
    ) as memory:
        source.backup(memory)
        return _as_rollback_journal(memory.serialize())


def _as_rollback_journal(db_bytes: bytes) -> bytes:
    image = bytearray(db_bytes)
    if len(image) > 19:
        image[18] = image[19] = 1
    return bytes(image)


def overwrite(db_path: Path, db_bytes: bytes) -> None:
    with closing(sqlite3.connect(":memory:")) as memory, closing(
        sqlite3.connect(db_path, timeout=_BUSY_TIMEOUT_SECONDS)
    ) as target:
        memory.deserialize(db_bytes)
        memory.backup(target)


def live_schema_signature(db_path: Path) -> str:
    with closing(sqlite3.connect(db_path, timeout=_BUSY_TIMEOUT_SECONDS)) as connection:
        return _signature(connection)


def read_facts(db_bytes: bytes) -> DatabaseFacts:
    with closing(sqlite3.connect(":memory:")) as connection:
        connection.deserialize(db_bytes)
        try:
            is_healthy = (
                connection.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
                and connection.execute("PRAGMA foreign_key_check").fetchall() == []
            )
            return DatabaseFacts(
                is_healthy=is_healthy,
                schema_signature=_signature(connection),
                schema_revision=_schema_revision(connection),
                counts=BackupCounts(
                    projects=_count(connection, "projects", soft_deleted=True),
                    endpoints=_count(connection, "endpoints", soft_deleted=True, where="type = 'MONITOR'"),
                    cron_jobs=_count(connection, "cron_jobs", soft_deleted=True),
                    check_runs=_count(connection, "check_runs"),
                ),
                vault_protected=_vault_protected(connection),
                windows_lock=_windows_lock(connection),
            )
        except sqlite3.DatabaseError:
            return DatabaseFacts(
                False, "", None, BackupCounts(projects=0, endpoints=0, cron_jobs=0, check_runs=0), None
            )


# region Helpers

def _signature(connection: sqlite3.Connection) -> str:
    return schema_signature(lambda sql: connection.execute(sql).fetchall())


def _schema_revision(connection: sqlite3.Connection) -> str | None:
    try:
        row = connection.execute("SELECT version_num FROM alembic_version").fetchone()
    except sqlite3.OperationalError:
        return None  # a database from before migrations existed
    return None if row is None else str(row[0])


def _count(
    connection: sqlite3.Connection, table: str, *, soft_deleted: bool = False, where: str | None = None
) -> int:
    conditions = []
    if soft_deleted:
        conditions.append("deleted_at IS NULL")
    if where:
        conditions.append(where)
    clause = f" WHERE {' AND '.join(conditions)}" if conditions else ""
    row = connection.execute(f'SELECT COUNT(*) FROM "{table}"{clause}').fetchone()
    return int(row[0])


def _vault_protected(connection: sqlite3.Connection) -> bool | None:
    row = connection.execute("SELECT is_protected FROM app_vault LIMIT 1").fetchone()
    return None if row is None else bool(row[0])


def _windows_lock(connection: sqlite3.Connection) -> bool:
    try:
        row = connection.execute("SELECT windows_lock FROM app_vault LIMIT 1").fetchone()
    except sqlite3.OperationalError:
        return False  # older than the column
    return row is not None and bool(row[0])

# endregion Helpers
