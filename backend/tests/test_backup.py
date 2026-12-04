import sqlite3
import struct
from dataclasses import replace
from pathlib import Path
from typing import Any, cast
from unittest.mock import MagicMock

import pytest
from cryptography.fernet import Fernet
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from src.api.dependencies import get_backup_service
from src.application.common.backup import backup_codec
from src.application.common.backup.backup_codec import (
    FILE_EXTENSION,
    BackupCodec,
    BackupCounts,
    BackupInfo,
)
from src.application.common.failure import Failure
from src.domain.common.base import Base
from src.domain.entities.aggregates.app_vault.app_vault import AppVault
from src.domain.entities.aggregates.project.project import Project
from src.i18n.keys import Keys
from src.infrastructure.database.init_db import _import_aggregate_modules
from src.infrastructure.database.migrations import get_migrator
from src.infrastructure.services.backup.runtime_reloader import RuntimeReloader
from src.infrastructure.services.backup.sqlite_backup_service import SqliteBackupService
from src.infrastructure.services.security.export_crypto_service import ExportCryptoService
from src.infrastructure.services.security.key_holder import key_holder
from src.infrastructure.services.security.vault_crypto_service import VaultCryptoService

_PASSWORD = "correct horse battery"


@pytest.fixture(autouse=True)
def fast_kdf(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(backup_codec, "KDF_TIME_COST", 1)
    monkeypatch.setattr(backup_codec, "KDF_MEMORY_COST_KIB", 8192)
    monkeypatch.setattr(backup_codec, "KDF_PARALLELISM", 1)


def _info(**overrides: Any) -> BackupInfo:
    base = BackupInfo(
        created_at="2026-10-05T10:00:00+00:00",
        app_version="0.1.0",
        schema_signature="sig",
        schema_revision=None,
        counts=BackupCounts(projects=1, endpoints=2, cron_jobs=3, check_runs=4),
        vault_protected=True,
        vault_dek=None,
    )
    return replace(base, **overrides)


def _make_database(
    path: Path, *, projects: int = 1, protected: bool = False, wal: bool = True
) -> None:
    _import_aggregate_modules()
    engine = create_engine(f"sqlite:///{path.as_posix()}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(AppVault(id=1, is_protected=protected, wrapped_dek="wrapped", key_check="check"))
        for index in range(projects):
            session.add(Project.create(name=f"Project {index}"))
        session.commit()
    engine.dispose()
    with sqlite3.connect(path) as connection:  # a database written by this version is stamped at head
        connection.execute(
            "CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL, "
            "CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num))"
        )
        connection.execute("INSERT INTO alembic_version VALUES (?)", (get_migrator().head_revision,))
    if wal:  # the app always runs its database in WAL mode
        with sqlite3.connect(path) as connection:
            connection.execute("PRAGMA journal_mode=WAL")


def _project_names(path: Path) -> list[str]:
    with sqlite3.connect(path) as connection:
        return [row[0] for row in connection.execute("SELECT name FROM projects ORDER BY name")]


async def _no_dispose() -> None:
    return None


def _service(tmp_path: Path, db_path: Path) -> SqliteBackupService:
    return SqliteBackupService(
        db_path=db_path,
        safety_dir=tmp_path / "safety",
        codec=BackupCodec(ExportCryptoService()),
        migrator=get_migrator(),
        app_version="0.1.0",
        dispose_engine=_no_dispose,
    )


# region Codec

@pytest.mark.anyio
async def test_codec_round_trips_database_and_manifest():
    codec = BackupCodec(ExportCryptoService())
    database = b"SQLite format 3\0" + bytes(range(256)) * 400

    blob = await codec.seal(_info(vault_protected=False, vault_dek="dek"), database, _PASSWORD)
    opened = await codec.open(blob, _PASSWORD)

    assert not isinstance(opened, Failure)
    assert opened.db_bytes == database
    assert opened.manifest.counts.endpoints == 2
    assert opened.manifest.vault_dek == "dek"


@pytest.mark.anyio
async def test_codec_never_stores_the_database_or_dek_in_clear():
    codec = BackupCodec(ExportCryptoService())
    marker = b"super-recognisable-database-content" * 20

    blob = await codec.seal(_info(vault_protected=False, vault_dek="visible-dek-value"), marker, _PASSWORD)

    assert marker not in blob
    assert b"visible-dek-value" not in blob


@pytest.mark.anyio
async def test_codec_wrong_password_is_rejected():
    codec = BackupCodec(ExportCryptoService())
    blob = await codec.seal(_info(), b"data", _PASSWORD)

    result = await codec.open(blob, "not the password")

    assert result == Failure(Keys.backup.decryption_failed)


@pytest.mark.anyio
@pytest.mark.parametrize("position", ["header", "ciphertext", "last_byte"])
async def test_codec_detects_any_tampering(position: str):
    codec = BackupCodec(ExportCryptoService())
    blob = bytearray(await codec.seal(_info(), b"data" * 100, _PASSWORD))
    header_end = len(backup_codec.MAGIC) + 4 + struct.unpack(">I", blob[8:12])[0]
    index = {"header": header_end - 30, "ciphertext": header_end + 40, "last_byte": len(blob) - 1}[position]
    blob[index] ^= 0x01

    result = await codec.open(bytes(blob), _PASSWORD)

    assert isinstance(result, Failure)


@pytest.mark.anyio
async def test_codec_rejects_truncated_and_garbage_files():
    codec = BackupCodec(ExportCryptoService())
    blob = await codec.seal(_info(), b"data" * 100, _PASSWORD)

    assert isinstance(await codec.open(blob[:-20], _PASSWORD), Failure)
    assert await codec.open(b"not a backup at all", _PASSWORD) == Failure(Keys.backup.invalid_file)
    assert await codec.open(b"", _PASSWORD) == Failure(Keys.backup.invalid_file)


@pytest.mark.anyio
async def test_codec_rejects_backups_from_a_newer_format():
    codec = BackupCodec(ExportCryptoService())
    blob = await codec.seal(_info(), b"data", _PASSWORD)

    result = await codec.open(blob.replace(b'"version":1', b'"version":9', 1), _PASSWORD)

    assert result == Failure(Keys.backup.unsupported_version)


@pytest.mark.anyio
async def test_codec_uses_a_fresh_salt_and_nonce_each_time():
    codec = BackupCodec(ExportCryptoService())

    first = await codec.seal(_info(), b"data", _PASSWORD)
    second = await codec.seal(_info(), b"data", _PASSWORD)

    assert first != second


@pytest.mark.anyio
async def test_codec_without_a_password_writes_a_readable_file_without_the_dek():
    codec = BackupCodec(ExportCryptoService())
    database = b"SQLite format 3\0" + b"plain-database-content" * 50

    blob = await codec.seal(_info(vault_protected=False, vault_dek="secret-dek"), database, None)
    header = codec.peek(blob)
    opened = await codec.open(blob, None)

    assert not isinstance(header, Failure)
    assert header.encrypted is False
    assert not isinstance(opened, Failure)
    assert opened.db_bytes == database
    assert opened.manifest.vault_dek is None
    assert b"secret-dek" not in blob


@pytest.mark.anyio
async def test_codec_ignores_a_password_for_a_file_that_is_not_encrypted():
    codec = BackupCodec(ExportCryptoService())
    blob = await codec.seal(_info(), b"data", None)

    opened = await codec.open(blob, _PASSWORD)

    assert not isinstance(opened, Failure)
    assert opened.db_bytes == b"data"


@pytest.mark.anyio
async def test_codec_asks_for_a_password_when_the_file_is_encrypted():
    codec = BackupCodec(ExportCryptoService())
    blob = await codec.seal(_info(), b"data", _PASSWORD)

    header = codec.peek(blob)

    assert not isinstance(header, Failure)
    assert header.encrypted is True
    assert await codec.open(blob, None) == Failure(Keys.backup.password_required)


@pytest.mark.anyio
async def test_codec_detects_a_damaged_unencrypted_file():
    codec = BackupCodec(ExportCryptoService())
    blob = bytearray(await codec.seal(_info(), b"data" * 100, None))
    blob[-1] ^= 0x01

    assert isinstance(await codec.open(bytes(blob), None), Failure)

# endregion Codec


# region Service

@pytest.mark.anyio
async def test_create_writes_an_openable_backup(tmp_path: Path):
    db_path = tmp_path / "app.db"
    _make_database(db_path, projects=2)
    destination = tmp_path / "out"
    destination.mkdir()

    created = await _service(tmp_path, db_path).create(str(destination), _PASSWORD)

    assert not isinstance(created, Failure)
    assert Path(created.path).parent == destination
    assert created.filename.endswith(FILE_EXTENSION)
    assert not list(destination.glob("*.tmp"))
    preview = await _service(tmp_path, db_path).inspect(created.path, _PASSWORD)
    assert not isinstance(preview, Failure)
    assert preview.counts is not None and preview.counts.projects == 2
    assert preview.encrypted is True
    assert preview.requires_password is False
    assert preview.vault_protected is False


@pytest.mark.anyio
async def test_a_wal_mode_database_can_be_backed_up_and_restored_and_stays_wal(tmp_path: Path):
    db_path = tmp_path / "app.db"
    _make_database(db_path, projects=2, wal=True)
    service = _service(tmp_path, db_path)

    created = await service.create(str(tmp_path), _PASSWORD)
    assert not isinstance(created, Failure)
    with sqlite3.connect(db_path) as connection:
        connection.execute("DELETE FROM projects")
    restored = await service.restore(created.path, _PASSWORD)

    assert not isinstance(restored, Failure)
    assert _project_names(db_path) == ["Project 0", "Project 1"]
    with sqlite3.connect(db_path) as connection:
        assert connection.execute("PRAGMA journal_mode").fetchone() == ("wal",)


@pytest.mark.anyio
async def test_create_rejects_a_missing_directory(tmp_path: Path):
    db_path = tmp_path / "app.db"
    _make_database(db_path)

    result = await _service(tmp_path, db_path).create(str(tmp_path / "nope"), _PASSWORD)

    assert result == Failure(Keys.backup.invalid_path)


@pytest.mark.anyio
async def test_create_never_overwrites_an_existing_backup(tmp_path: Path):
    db_path = tmp_path / "app.db"
    _make_database(db_path)
    service = _service(tmp_path, db_path)

    first = await service.create(str(tmp_path), _PASSWORD)
    second = await service.create(str(tmp_path), _PASSWORD)

    assert not isinstance(first, Failure) and not isinstance(second, Failure)
    assert first.path != second.path


@pytest.mark.anyio
async def test_restore_replaces_data_and_keeps_an_encrypted_undo_copy(tmp_path: Path):
    db_path = tmp_path / "app.db"
    _make_database(db_path, projects=2)
    service = _service(tmp_path, db_path)
    created = await service.create(str(tmp_path), _PASSWORD)
    assert not isinstance(created, Failure)

    with sqlite3.connect(db_path) as connection:
        connection.execute("DELETE FROM projects")
        connection.execute("INSERT INTO projects (id, name, is_active, created_at, updated_at) "
                           "VALUES ('x', 'Later change', 1, '2026-01-01', '2026-01-01')")
    assert _project_names(db_path) == ["Later change"]

    restored = await service.restore(created.path, _PASSWORD)

    assert not isinstance(restored, Failure)
    assert _project_names(db_path) == ["Project 0", "Project 1"]
    undo_copies = list((tmp_path / "safety").glob(f"pre-restore-*{FILE_EXTENSION}"))
    assert len(undo_copies) == 1
    assert b"Later change" not in undo_copies[0].read_bytes()  # encrypted, not a raw database copy
    undone = await service.restore(str(undo_copies[0]), _PASSWORD)
    assert not isinstance(undone, Failure)
    assert _project_names(db_path) == ["Later change"]


@pytest.mark.anyio
async def test_restore_with_the_wrong_password_changes_nothing(tmp_path: Path):
    db_path = tmp_path / "app.db"
    _make_database(db_path, projects=2)
    service = _service(tmp_path, db_path)
    created = await service.create(str(tmp_path), _PASSWORD)
    assert not isinstance(created, Failure)
    before = _project_names(db_path)

    result = await service.restore(created.path, "wrong wrong wrong")

    assert result == Failure(Keys.backup.decryption_failed)
    assert _project_names(db_path) == before
    assert not (tmp_path / "safety").exists()


@pytest.mark.anyio
async def test_restore_refuses_a_backup_with_a_different_schema(tmp_path: Path):
    db_path = tmp_path / "app.db"
    _make_database(db_path)
    service = _service(tmp_path, db_path)
    created = await service.create(str(tmp_path), _PASSWORD)
    assert not isinstance(created, Failure)

    with sqlite3.connect(db_path) as connection:  # the app moved on: a column the backup lacks
        connection.execute("ALTER TABLE projects ADD COLUMN brand_new TEXT")

    assert await service.inspect(created.path, _PASSWORD) == Failure(Keys.backup.schema_mismatch)
    assert await service.restore(created.path, _PASSWORD) == Failure(Keys.backup.schema_mismatch)


@pytest.mark.anyio
async def test_restore_refuses_a_backup_whose_database_is_corrupt(tmp_path: Path):
    db_path = tmp_path / "app.db"
    _make_database(db_path)
    service = _service(tmp_path, db_path)
    codec = BackupCodec(ExportCryptoService())
    blob = await codec.seal(_info(), b"this is not a sqlite database" * 50, _PASSWORD)
    bad = tmp_path / f"bad{FILE_EXTENSION}"
    bad.write_bytes(blob)

    assert await service.restore(str(bad), _PASSWORD) == Failure(Keys.backup.integrity_failed)


@pytest.mark.anyio
async def test_restore_rejects_paths_that_are_not_backup_files(tmp_path: Path):
    db_path = tmp_path / "app.db"
    _make_database(db_path)
    service = _service(tmp_path, db_path)
    other = tmp_path / "notes.txt"
    other.write_text("hi")

    assert await service.restore(str(other), _PASSWORD) == Failure(Keys.backup.invalid_path)
    assert await service.restore(str(tmp_path / f"missing{FILE_EXTENSION}"), _PASSWORD) == Failure(
        Keys.backup.invalid_path
    )


@pytest.mark.anyio
async def test_backup_of_an_unprotected_vault_carries_its_key_so_it_survives_a_new_account(tmp_path: Path):
    db_path = tmp_path / "app.db"
    _make_database(db_path, protected=False)
    service = _service(tmp_path, db_path)
    created = await service.create(str(tmp_path), _PASSWORD)
    assert not isinstance(created, Failure)

    restored = await service.restore(created.path, _PASSWORD)

    assert not isinstance(restored, Failure)
    assert restored.vault_dek == key_holder.require_dek().decode("ascii")


@pytest.mark.anyio
async def test_backup_of_a_password_protected_vault_does_not_embed_the_key(tmp_path: Path):
    db_path = tmp_path / "app.db"
    _make_database(db_path, protected=True)
    service = _service(tmp_path, db_path)
    created = await service.create(str(tmp_path), _PASSWORD)
    assert not isinstance(created, Failure)

    restored = await service.restore(created.path, _PASSWORD)

    assert not isinstance(restored, Failure)
    assert restored.vault_dek is None


@pytest.mark.anyio
async def test_an_unencrypted_backup_round_trips_without_any_password(tmp_path: Path):
    db_path = tmp_path / "app.db"
    _make_database(db_path, projects=2)
    service = _service(tmp_path, db_path)

    created = await service.create(str(tmp_path), None)
    assert not isinstance(created, Failure)
    preview = await service.inspect(created.path, None)
    assert not isinstance(preview, Failure)
    assert preview.encrypted is False
    assert preview.requires_password is False
    assert preview.counts is not None and preview.counts.projects == 2
    with sqlite3.connect(db_path) as connection:
        connection.execute("DELETE FROM projects")
    restored = await service.restore(created.path, None)

    assert not isinstance(restored, Failure)
    assert restored.vault_dek is None  # an unencrypted file never carries the vault key
    assert _project_names(db_path) == ["Project 0", "Project 1"]


@pytest.mark.anyio
async def test_creating_an_unencrypted_backup_does_not_need_the_vault_unlocked(tmp_path: Path):
    db_path = tmp_path / "app.db"
    _make_database(db_path, protected=False)
    key_holder.clear()

    created = await _service(tmp_path, db_path).create(str(tmp_path), None)

    assert not isinstance(created, Failure)


@pytest.mark.anyio
async def test_inspect_of_an_encrypted_backup_without_a_password_only_asks_for_one(tmp_path: Path):
    db_path = tmp_path / "app.db"
    _make_database(db_path, projects=2)
    service = _service(tmp_path, db_path)
    created = await service.create(str(tmp_path), _PASSWORD)
    assert not isinstance(created, Failure)

    preview = await service.inspect(created.path, None)

    assert not isinstance(preview, Failure)
    assert preview.encrypted is True
    assert preview.requires_password is True
    assert preview.counts is None
    assert preview.created_at


@pytest.mark.anyio
async def test_restore_of_an_encrypted_backup_without_a_password_changes_nothing(tmp_path: Path):
    db_path = tmp_path / "app.db"
    _make_database(db_path, projects=2)
    service = _service(tmp_path, db_path)
    created = await service.create(str(tmp_path), _PASSWORD)
    assert not isinstance(created, Failure)

    result = await service.restore(created.path, None)

    assert result == Failure(Keys.backup.password_required)
    assert not (tmp_path / "safety").exists()

# endregion Service


# region Runtime reload

class _OtherAccountCrypto(VaultCryptoService):
    def __init__(self) -> None:
        self._wrapped: dict[str, bytes] = {}

    def protect_with_machine_key(self, data: bytes) -> str:
        token = f"wrapped-{len(self._wrapped)}"
        self._wrapped[token] = data
        return token

    def make_machine_key_check(self) -> str:
        return "check-for-this-account"

    def unprotect_with_machine_key(self, protected: str) -> bytes | None:
        return self._wrapped.get(protected)


@pytest.mark.anyio
async def test_reload_reprotects_the_carried_key_when_the_old_wrapper_cannot_be_opened(db_session):
    db_session.add(AppVault(id=1, is_protected=False, wrapped_dek="from-another-account", key_check="x"))
    await db_session.commit()
    key_holder.clear()
    carried = Fernet.generate_key()
    scheduler = MagicMock()

    unlocked = await RuntimeReloader(scheduler, _OtherAccountCrypto()).reload_after_restore(
        carried.decode("ascii")
    )

    assert unlocked is True
    assert key_holder.require_dek() == carried
    scheduler.reconcile_cron_jobs.assert_called_once()


@pytest.mark.anyio
async def test_reload_leaves_a_password_protected_vault_locked(db_session):
    db_session.add(
        AppVault(id=1, is_protected=True, wrapped_dek="w", key_check="k", kdf_salt=b"s" * 16,
                 kdf_time_cost=1, kdf_memory_cost_kib=8192, kdf_parallelism=1)
    )
    await db_session.commit()

    unlocked = await RuntimeReloader(MagicMock(), VaultCryptoService()).reload_after_restore(None)

    assert unlocked is False
    assert not key_holder.is_unlocked()

# endregion Runtime reload


# region API

@pytest.fixture
def backup_api(client: TestClient, tmp_path: Path) -> TestClient:
    db_path = tmp_path / "app.db"
    _make_database(db_path)
    service = _service(tmp_path, db_path)
    cast(FastAPI, client.app).dependency_overrides[get_backup_service] = lambda: service
    return client


def test_backup_api_round_trip(backup_api: TestClient, launch_headers: dict, tmp_path: Path):
    created = backup_api.post(
        "/api/v1/backups", json={"directory": str(tmp_path), "password": _PASSWORD}, headers=launch_headers
    )
    assert created.status_code == 201, created.text
    path = created.json()["path"]

    inspected = backup_api.post(
        "/api/v1/backups/inspect", json={"path": path, "password": _PASSWORD}, headers=launch_headers
    )
    assert inspected.status_code == 200, inspected.text
    assert inspected.json()["counts"]["projects"] == 1

    restored = backup_api.post(
        "/api/v1/backups/restore", json={"path": path, "password": _PASSWORD}, headers=launch_headers
    )
    assert restored.status_code == 200, restored.text
    assert restored.json()["requiresUnlock"] is False
    assert restored.json()["safetyBackupPath"]


def test_backup_api_without_a_password_is_unencrypted_and_needs_none_to_restore(
    backup_api: TestClient, launch_headers: dict, tmp_path: Path
):
    created = backup_api.post(
        "/api/v1/backups", json={"directory": str(tmp_path)}, headers=launch_headers
    )
    assert created.status_code == 201, created.text
    path = created.json()["path"]

    inspected = backup_api.post("/api/v1/backups/inspect", json={"path": path}, headers=launch_headers)
    restored = backup_api.post("/api/v1/backups/restore", json={"path": path}, headers=launch_headers)

    assert inspected.json()["encrypted"] is False
    assert inspected.json()["requiresPassword"] is False
    assert restored.status_code == 200, restored.text


def test_backup_api_asks_for_the_password_of_an_encrypted_backup(
    backup_api: TestClient, launch_headers: dict, tmp_path: Path
):
    path = backup_api.post(
        "/api/v1/backups", json={"directory": str(tmp_path), "password": _PASSWORD}, headers=launch_headers
    ).json()["path"]

    inspected = backup_api.post("/api/v1/backups/inspect", json={"path": path}, headers=launch_headers)
    restored = backup_api.post("/api/v1/backups/restore", json={"path": path}, headers=launch_headers)

    assert inspected.status_code == 200
    assert inspected.json()["requiresPassword"] is True
    assert inspected.json()["counts"] is None
    assert restored.status_code == 400
    assert restored.json()["message_code"] == Keys.backup.password_required


def test_backup_api_wrong_password_returns_400(backup_api: TestClient, launch_headers: dict, tmp_path: Path):
    path = backup_api.post(
        "/api/v1/backups", json={"directory": str(tmp_path), "password": _PASSWORD}, headers=launch_headers
    ).json()["path"]

    response = backup_api.post(
        "/api/v1/backups/restore", json={"path": path, "password": "wrong wrong wrong"}, headers=launch_headers
    )

    assert response.status_code == 400
    assert response.json()["message_code"] == Keys.backup.decryption_failed


def test_backup_api_validates_input(client: TestClient, launch_headers: dict, tmp_path: Path):
    short = client.post(
        "/api/v1/backups", json={"directory": str(tmp_path), "password": "1234567"}, headers=launch_headers
    )
    wrong_type = client.post(
        "/api/v1/backups/inspect", json={"path": "C:/x/notes.txt", "password": "p"}, headers=launch_headers
    )

    assert short.status_code == 422
    assert wrong_type.status_code == 422


def test_backup_api_requires_unlocked_vault(client: TestClient, launch_headers: dict, tmp_path: Path):
    client.post("/api/v1/vault/password", json={"newPassword": "hunter22"}, headers=launch_headers)
    client.post("/api/v1/vault/lock", headers=launch_headers)

    response = client.post(
        "/api/v1/backups", json={"directory": str(tmp_path), "password": _PASSWORD}, headers=launch_headers
    )

    assert response.status_code == 423

# endregion API


@pytest.mark.anyio
async def test_a_windows_locked_backup_is_refused_where_it_could_never_be_unlocked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    db_path = tmp_path / "uptime.db"
    _make_database(db_path)
    with sqlite3.connect(db_path) as connection:
        connection.execute("UPDATE app_vault SET windows_lock = 1")
    service = _service(tmp_path, db_path)
    created = await service.create(str(tmp_path), None)
    assert not isinstance(created, Failure)
    monkeypatch.setattr("src.infrastructure.services.backup.sqlite_backup_service.sys.platform", "linux")

    assert await service.restore(created.path, None) == Failure(Keys.backup.windows_lock)
