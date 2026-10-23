import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from sqlalchemy import Engine, create_engine

from src.application.common.backup import backup_codec
from src.application.common.backup.backup_codec import FILE_EXTENSION, BackupCodec, BackupCounts, BackupInfo
from src.application.common.failure import Failure
from src.domain.common.base import Base
from src.i18n.keys import Keys
from src.infrastructure.database.init_db import _import_aggregate_modules
from src.infrastructure.database.migrations import (
    MigrationError,
    MigrationFailure,
    Migrator,
    get_migrator,
)
from src.infrastructure.database.schema_signature import schema_signature
from src.infrastructure.services.backup.sqlite_backup_service import SqliteBackupService
from src.infrastructure.services.security.export_crypto_service import ExportCryptoService

_PASSWORD = "correct horse battery"

_ENV = """
from alembic import context

context.configure(connection=context.config.attributes["connection"])
with context.begin_transaction():
    context.run_migrations()
"""

# Revision one creates the tables the backup service reads; revision two adds a column to one of
# them, standing in for "an update changed the schema".
_REV_ONE = """
from alembic import op

revision = "a1"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE TABLE projects (id INTEGER NOT NULL, name VARCHAR(50), deleted_at DATETIME, PRIMARY KEY (id))")
    op.execute("CREATE TABLE endpoints (id INTEGER NOT NULL, type VARCHAR(10), deleted_at DATETIME, PRIMARY KEY (id))")
    op.execute("CREATE TABLE cron_jobs (id INTEGER NOT NULL, deleted_at DATETIME, PRIMARY KEY (id))")
    op.execute("CREATE TABLE check_runs (id INTEGER NOT NULL, PRIMARY KEY (id))")
    op.execute("CREATE TABLE app_vault (id INTEGER NOT NULL, is_protected BOOLEAN NOT NULL, PRIMARY KEY (id))")
"""

_REV_TWO = """
import sqlalchemy as sa
from alembic import op

revision = "b2"
down_revision = "a1"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("projects") as batch:
        batch.add_column(sa.Column("note", sa.String(20), nullable=True))
    op.execute("UPDATE projects SET note = 'migrated'")
"""

_REV_TWO_BROKEN = _REV_TWO.replace('    op.execute("UPDATE projects SET note = \'migrated\'")', '    raise RuntimeError("boom")')


def _migrator(tmp_path: Path, *, broken: bool = False) -> Migrator:
    root = tmp_path / ("alembic_broken" if broken else "alembic")
    (root / "versions").mkdir(parents=True)
    (root / "env.py").write_text(_ENV)
    (root / "versions" / "a1_tables.py").write_text(_REV_ONE)
    (root / "versions" / "b2_note.py").write_text(_REV_TWO_BROKEN if broken else _REV_TWO)
    return Migrator(root)


def _database_at_one(*, versioned: bool, projects: tuple[str, ...] = ("Alpha", "Beta")) -> bytes:
    with closing(sqlite3.connect(":memory:")) as connection:
        connection.executescript(
            """
            CREATE TABLE projects (id INTEGER NOT NULL, name VARCHAR(50), deleted_at DATETIME, PRIMARY KEY (id));
            CREATE TABLE endpoints (id INTEGER NOT NULL, type VARCHAR(10), deleted_at DATETIME, PRIMARY KEY (id));
            CREATE TABLE cron_jobs (id INTEGER NOT NULL, deleted_at DATETIME, PRIMARY KEY (id));
            CREATE TABLE check_runs (id INTEGER NOT NULL, PRIMARY KEY (id));
            CREATE TABLE app_vault (id INTEGER NOT NULL, is_protected BOOLEAN NOT NULL, PRIMARY KEY (id));
            INSERT INTO app_vault (id, is_protected) VALUES (1, 0);
            """
        )
        for index, name in enumerate(projects):
            connection.execute("INSERT INTO projects (id, name) VALUES (?, ?)", (index + 1, name))
        if versioned:
            connection.executescript(
                """
                CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL, CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num));
                INSERT INTO alembic_version VALUES ('a1');
                """
            )
        connection.commit()
        return connection.serialize()


def _read(db_bytes: bytes, sql: str) -> list[tuple]:
    with closing(sqlite3.connect(":memory:")) as connection:
        connection.deserialize(db_bytes)
        return connection.execute(sql).fetchall()


# region Migrator

def test_an_empty_database_is_built_up_to_the_newest_revision(tmp_path: Path):
    result = _migrator(tmp_path).migrate_bytes(sqlite3.connect(":memory:").serialize())

    assert result.outcome.from_revision is None
    assert _read(result.db_bytes, "SELECT version_num FROM alembic_version") == [("b2",)]
    assert "note" in [row[1] for row in _read(result.db_bytes, "PRAGMA table_info(projects)")]


def test_an_older_database_is_upgraded_and_keeps_its_data(tmp_path: Path):
    result = _migrator(tmp_path).migrate_bytes(_database_at_one(versioned=True))

    assert result.outcome.upgraded is True
    assert _read(result.db_bytes, "SELECT name, note FROM projects ORDER BY id") == [
        ("Alpha", "migrated"),
        ("Beta", "migrated"),
    ]
    assert _read(result.db_bytes, "SELECT version_num FROM alembic_version") == [("b2",)]


def test_a_database_from_before_migrations_is_adopted_as_the_baseline(tmp_path: Path):
    result = _migrator(tmp_path).migrate_bytes(_database_at_one(versioned=False))

    assert result.outcome.from_revision == "a1"
    assert result.outcome.to_revision == "b2"
    assert _read(result.db_bytes, "SELECT name FROM projects ORDER BY id") == [("Alpha",), ("Beta",)]


def test_a_database_that_is_not_the_baseline_layout_is_not_guessed_at(tmp_path: Path):
    db_bytes = _database_at_one(versioned=False)
    with closing(sqlite3.connect(":memory:")) as connection:
        connection.deserialize(db_bytes)
        connection.execute("ALTER TABLE projects ADD COLUMN surprise TEXT")
        db_bytes = connection.serialize()

    with pytest.raises(MigrationError) as raised:
        _migrator(tmp_path).migrate_bytes(db_bytes)

    assert raised.value.reason is MigrationFailure.UNRECOGNISED


def test_a_database_from_a_newer_version_is_refused(tmp_path: Path):
    db_bytes = _read_modified(_database_at_one(versioned=True), "UPDATE alembic_version SET version_num = 'zz9'")

    with pytest.raises(MigrationError) as raised:
        _migrator(tmp_path).migrate_bytes(db_bytes)

    assert raised.value.reason is MigrationFailure.NEWER


def test_a_database_already_up_to_date_is_not_reported_as_upgraded(tmp_path: Path):
    migrator = _migrator(tmp_path)
    current = migrator.migrate_bytes(_database_at_one(versioned=True)).db_bytes

    again = migrator.migrate_bytes(current)

    assert again.outcome.upgraded is False


def test_a_failing_migration_raises_and_leaves_the_input_untouched(tmp_path: Path):
    original = _database_at_one(versioned=True)

    with pytest.raises(MigrationError) as raised:
        _migrator(tmp_path, broken=True).migrate_bytes(original)

    assert raised.value.reason is MigrationFailure.FAILED
    assert _read(original, "SELECT version_num FROM alembic_version") == [("a1",)]


def _read_modified(db_bytes: bytes, sql: str) -> bytes:
    with closing(sqlite3.connect(":memory:")) as connection:
        connection.deserialize(db_bytes)
        connection.execute(sql)
        connection.commit()
        return connection.serialize()

# endregion Migrator


# region The real migrations

def test_the_real_migrations_have_one_root_and_one_head():
    migrator = get_migrator()

    assert migrator.baseline_revision
    assert migrator.head_revision


def test_the_migrations_produce_exactly_what_the_models_declare():
    """If this fails, a model changed without a migration — run `alembic revision --autogenerate`."""
    _import_aggregate_modules()
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with engine.connect() as connection:
        from_models = schema_signature(lambda sql: connection.exec_driver_sql(sql).fetchall())
    engine.dispose()

    migrated = get_migrator().migrate_bytes(sqlite3.connect(":memory:").serialize())
    with closing(sqlite3.connect(":memory:")) as raw:
        raw.deserialize(migrated.db_bytes)
        from_migrations = schema_signature(lambda sql: raw.execute(sql).fetchall())

    assert from_migrations == from_models

# endregion The real migrations


# region Restoring an older backup

@pytest.fixture(autouse=True)
def fast_kdf(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(backup_codec, "KDF_TIME_COST", 1)
    monkeypatch.setattr(backup_codec, "KDF_MEMORY_COST_KIB", 8192)
    monkeypatch.setattr(backup_codec, "KDF_PARALLELISM", 1)


async def _no_dispose() -> None:
    return None


async def _backup_file(tmp_path: Path, db_bytes: bytes, revision: str | None) -> Path:
    info = BackupInfo(
        created_at="2026-10-05T10:00:00+00:00",
        app_version="0.1.0",
        schema_signature="unused",
        schema_revision=revision,
        counts=BackupCounts(projects=2, endpoints=0, cron_jobs=0, check_runs=0),
        vault_protected=True,
        vault_dek=None,
    )
    blob = await BackupCodec(ExportCryptoService()).seal(info, db_bytes, _PASSWORD)
    path = tmp_path / f"old{FILE_EXTENSION}"
    path.write_bytes(blob)
    return path


def _live_service(tmp_path: Path, migrator: Migrator) -> tuple[SqliteBackupService, Path]:
    live_path = tmp_path / "app.db"
    live = migrator.migrate_bytes(_database_at_one(versioned=True, projects=("Live only",))).db_bytes
    with closing(sqlite3.connect(":memory:")) as source, closing(sqlite3.connect(live_path)) as target:
        source.deserialize(live)
        source.backup(target)
    service = SqliteBackupService(
        db_path=live_path,
        safety_dir=tmp_path / "safety",
        codec=BackupCodec(ExportCryptoService()),
        migrator=migrator,
        app_version="0.2.0",
        dispose_engine=_no_dispose,
    )
    return service, live_path


@pytest.mark.anyio
async def test_a_backup_from_an_older_version_is_upgraded_as_it_is_restored(tmp_path: Path):
    migrator = _migrator(tmp_path)
    service, live_path = _live_service(tmp_path, migrator)
    backup = await _backup_file(tmp_path, _database_at_one(versioned=True), "a1")

    preview = await service.inspect(str(backup), _PASSWORD)
    restored = await service.restore(str(backup), _PASSWORD)

    assert not isinstance(preview, Failure)
    assert preview.will_upgrade is True
    assert not isinstance(restored, Failure)
    with closing(sqlite3.connect(live_path)) as connection:
        assert connection.execute("SELECT name, note FROM projects ORDER BY id").fetchall() == [
            ("Alpha", "migrated"),
            ("Beta", "migrated"),
        ]
        assert connection.execute("SELECT version_num FROM alembic_version").fetchall() == [("b2",)]


@pytest.mark.anyio
async def test_a_backup_from_before_migrations_existed_can_still_be_restored(tmp_path: Path):
    migrator = _migrator(tmp_path)
    service, live_path = _live_service(tmp_path, migrator)
    backup = await _backup_file(tmp_path, _database_at_one(versioned=False), None)

    restored = await service.restore(str(backup), _PASSWORD)

    assert not isinstance(restored, Failure)
    with closing(sqlite3.connect(live_path)) as connection:
        assert connection.execute("SELECT name FROM projects ORDER BY id").fetchall() == [("Alpha",), ("Beta",)]


@pytest.mark.anyio
async def test_a_backup_from_a_newer_version_is_refused_and_changes_nothing(tmp_path: Path):
    migrator = _migrator(tmp_path)
    service, live_path = _live_service(tmp_path, migrator)
    newer = _read_modified(_database_at_one(versioned=True), "UPDATE alembic_version SET version_num = 'zz9'")
    backup = await _backup_file(tmp_path, newer, "zz9")

    assert await service.restore(str(backup), _PASSWORD) == Failure(Keys.backup.newer_schema)
    with closing(sqlite3.connect(live_path)) as connection:
        assert connection.execute("SELECT name FROM projects").fetchall() == [("Live only",)]
    assert not (tmp_path / "safety").exists()


@pytest.mark.anyio
async def test_a_backup_that_cannot_be_upgraded_is_refused_and_changes_nothing(tmp_path: Path):
    service, live_path = _live_service(tmp_path, _migrator(tmp_path))
    broken_service = SqliteBackupService(
        db_path=live_path,
        safety_dir=tmp_path / "safety",
        codec=BackupCodec(ExportCryptoService()),
        migrator=_migrator(tmp_path, broken=True),
        app_version="0.2.0",
        dispose_engine=_no_dispose,
    )
    backup = await _backup_file(tmp_path, _database_at_one(versioned=True), "a1")

    assert await broken_service.restore(str(backup), _PASSWORD) == Failure(Keys.backup.migration_failed)
    assert not (tmp_path / "safety").exists()
    del service

# endregion Restoring an older backup


def test_column_order_does_not_change_the_schema_signature():
    def signature(create_sql: str) -> str:
        with closing(sqlite3.connect(":memory:")) as connection:
            connection.execute(create_sql)
            return schema_signature(lambda sql: connection.execute(sql).fetchall())

    assert signature("CREATE TABLE t (a INTEGER NOT NULL, b TEXT)") == signature(
        "CREATE TABLE t (b TEXT, a INTEGER NOT NULL)"
    )
    assert signature("CREATE TABLE t (a INTEGER NOT NULL, b TEXT)") != signature(
        "CREATE TABLE t (a INTEGER NOT NULL, b TEXT, c TEXT)"
    )


# region Auth methods migration

def _database_before_auth_methods() -> tuple[sqlite3.Connection, Engine]:
    from alembic import command
    from sqlalchemy.pool import StaticPool

    migrator = get_migrator()
    raw = sqlite3.connect(":memory:")
    engine = create_engine("sqlite://", creator=lambda: raw, poolclass=StaticPool)
    with engine.begin() as connection:
        migrator._run(connection, lambda config: command.upgrade(config, "0fd239868640"))
    raw.executescript(
        """
        INSERT INTO projects (id, name, is_active) VALUES ('p1', 'P', 1);
        INSERT INTO project_monitoring_profiles (id, project_id) VALUES ('m1', 'p1');
        INSERT INTO project_environments (id, monitoring_profile_id, name, base_url, is_default, sort_order)
            VALUES ('e-login', 'm1', 'With login', 'https://a.example.com', 1, 0),
                   ('e-plain', 'm1', 'Plain', 'https://b.example.com', 0, 1);
        """
    )
    columns = (
        "(id, project_id, environment_id, name, method, path, headers, query_params, requires_auth,"
        " timeout_seconds, expected_status, match_mode, is_active, status, type)"
    )
    rows = [
        ("a", "e-login", "A", "/a", 1, "MONITOR"),
        ("b", "e-login", "B", "/b", 0, "MONITOR"),
        ("t", "e-login", "Token request", "/oauth/token", 0, "TOKEN"),
    ]
    for id_, environment_id, name, path, requires_auth, type_ in rows:
        raw.execute(
            f"INSERT INTO endpoints {columns} VALUES (?, 'p1', ?, ?, 'GET', ?, '{{}}', '{{}}', ?, 30, 200,"
            " 'STATUS_ONLY', 1, 'UNKNOWN', ?)",
            (id_, environment_id, name, path, requires_auth, type_),
        )
    # Rows that point at an endpoint: rebuilding the table would violate their foreign keys.
    raw.execute(
        "INSERT INTO check_runs (id, started_at, total_count, healthy_count, corrupted_count,"
        " unreachable_count, skipped_locked_count) VALUES ('r1', '2026-01-01', 1, 1, 0, 0, 0)"
    )
    raw.execute(
        "INSERT INTO endpoint_check_results (id, check_run_id, endpoint_id, status)"
        " VALUES ('x1', 'r1', 'a', 'HEALTHY')"
    )
    raw.commit()
    return raw, engine


def _assert_auth_methods_applied(db_bytes: bytes) -> None:
    with closing(sqlite3.connect(":memory:")) as upgraded:
        upgraded.deserialize(db_bytes)
        modes = dict(upgraded.execute("SELECT id, auth_mode FROM endpoints"))
        environments = dict(upgraded.execute("SELECT id, auth_type FROM project_environments"))
        columns = {row[1] for row in upgraded.execute("PRAGMA table_info(endpoints)")}
        results = upgraded.execute("SELECT count(*) FROM endpoint_check_results").fetchone()[0]

    assert "requires_auth" not in columns
    assert results == 1
    assert modes == {"a": "INHERIT", "b": "NONE", "t": "NONE"}
    assert environments == {"e-login": "LOGIN_REQUEST", "e-plain": "NONE"}


def test_auth_methods_migration_carries_requires_auth_and_logins_over():
    """`requires_auth` became an endpoint auth mode; an environment's login became an auth method."""
    raw, engine = _database_before_auth_methods()
    try:
        migrated = get_migrator().migrate_bytes(raw.serialize())
    finally:
        engine.dispose()
        raw.close()

    _assert_auth_methods_applied(migrated.db_bytes)


def test_auth_methods_migration_finishes_a_database_a_failed_attempt_left_half_done():
    """SQLite keeps DDL that ran before a failure, so a retry must cope with columns already added."""
    raw, engine = _database_before_auth_methods()
    try:
        raw.execute("ALTER TABLE endpoints ADD COLUMN auth_mode VARCHAR(7) DEFAULT 'INHERIT' NOT NULL")
        raw.execute("ALTER TABLE project_environments ADD COLUMN auth_type VARCHAR(13) DEFAULT 'NONE' NOT NULL")
        raw.commit()
        migrated = get_migrator().migrate_bytes(raw.serialize())
    finally:
        engine.dispose()
        raw.close()

    _assert_auth_methods_applied(migrated.db_bytes)

# endregion Auth methods migration
