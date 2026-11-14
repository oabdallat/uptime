"""Databases written by the standalone web build (before it was merged into this app) keep working."""

import sqlite3

import pytest
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from src.infrastructure.database.migrations import get_migrator


def _columns(db_bytes: bytes, table: str) -> set[str]:
    raw = sqlite3.connect(":memory:")
    try:
        raw.deserialize(db_bytes)
        return {row[1] for row in raw.execute(f"PRAGMA table_info({table})")}
    finally:
        raw.close()


def _web_build_database(revision: str) -> bytes:
    """The schema the web build left behind: no `windows_lock`, stamped with its own revision."""
    raw = sqlite3.connect(":memory:")
    engine = create_engine("sqlite://", creator=lambda: raw, poolclass=StaticPool)
    try:
        with engine.begin() as connection:
            get_migrator().migrate_connection(connection)
            connection.exec_driver_sql("DROP TABLE app_users")  # added after the web build was retired
            connection.exec_driver_sql("DROP TABLE project_environment_credentials")  # so was this one
            connection.exec_driver_sql("ALTER TABLE app_vault DROP COLUMN windows_lock")
            if revision == "c3a1d7e5b902":  # that build had not yet added the base URL override
                connection.exec_driver_sql("ALTER TABLE endpoints DROP COLUMN base_url_override")
            connection.exec_driver_sql("UPDATE alembic_version SET version_num = ?", (revision,))
        return raw.serialize()
    finally:
        engine.dispose()
        raw.close()


@pytest.mark.parametrize("retired_revision", ["c3a1d7e5b902", "b8e2f41a6d07"])
def test_web_build_database_is_adopted_and_brought_to_head(retired_revision: str) -> None:
    migrated = get_migrator().migrate_bytes(_web_build_database(retired_revision))

    assert migrated.outcome.to_revision == get_migrator().head_revision
    assert "windows_lock" in _columns(migrated.db_bytes, "app_vault")
    assert "base_url_override" in _columns(migrated.db_bytes, "endpoints")


def test_adopting_is_a_one_off() -> None:
    once = get_migrator().migrate_bytes(_web_build_database("b8e2f41a6d07"))
    again = get_migrator().migrate_bytes(once.db_bytes)

    assert again.outcome.from_revision == again.outcome.to_revision == get_migrator().head_revision
