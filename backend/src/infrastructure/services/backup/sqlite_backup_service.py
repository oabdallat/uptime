from __future__ import annotations

import asyncio
import os
import sqlite3
import sys
from collections.abc import Awaitable, Callable
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from src.application.common.backup.backup_codec import (
    FILE_EXTENSION,
    MAX_BACKUP_FILE_BYTES,
    BackupCodec,
    BackupContents,
    BackupInfo,
)
from src.application.common.failure import Failure
from src.application.dto.backup.responses import BackupCountsDTO, BackupFileDTO, BackupPreviewDTO
from src.application.interfaces.i_backup_service import IBackupService, RestoredBackup
from src.i18n.keys import Keys
from src.infrastructure.database.migrations import MigrationError, MigrationFailure, Migrator
from src.infrastructure.services.backup import sqlite_snapshot
from src.infrastructure.services.security.key_holder import key_holder
from src.shared.app_mode import is_server
from src.shared.logger import logger

_BACKUP_PREFIX = "uptime-backup"
_SAFETY_PREFIX = "pre-restore"
_SAFETY_KEEP = 3

_operation_lock = asyncio.Lock()

_MIGRATION_FAILURES = {
    MigrationFailure.NEWER: Keys.backup.newer_schema,
    MigrationFailure.UNRECOGNISED: Keys.backup.schema_mismatch,
    MigrationFailure.FAILED: Keys.backup.migration_failed,
}


class SqliteBackupService(IBackupService):
    def __init__(
        self,
        *,
        db_path: Path,
        safety_dir: Path,
        codec: BackupCodec,
        migrator: Migrator,
        app_version: str,
        dispose_engine: Callable[[], Awaitable[None]],
    ) -> None:
        self._db_path = db_path
        self._safety_dir = safety_dir
        self._codec = codec
        self._migrator = migrator
        self._app_version = app_version
        self._dispose_engine = dispose_engine

    # region Create

    async def create(self, directory: str, password: str | None) -> BackupFileDTO | Failure:
        target = Path(directory)
        if not target.is_dir():
            return Failure(Keys.backup.invalid_path)
        if _operation_lock.locked():
            return Failure.conflict(Keys.backup.in_progress)
        async with _operation_lock:
            return await self._write_backup(target, _BACKUP_PREFIX, password)

    async def _write_backup(
        self, directory: Path, prefix: str, password: str | None
    ) -> BackupFileDTO | Failure:
        try:
            db_bytes = await asyncio.to_thread(sqlite_snapshot.snapshot, self._db_path)
        except (sqlite3.Error, OSError):
            logger.exception("Could not snapshot the database for a backup")
            return Failure(Keys.backup.io_failed)

        facts = await asyncio.to_thread(sqlite_snapshot.read_facts, db_bytes)
        if not facts.is_healthy:
            return Failure(Keys.backup.integrity_failed)

        protected = bool(facts.vault_protected)
        vault_dek = None
        if not protected and password:
            if not key_holder.is_unlocked():
                return Failure.locked(Keys.vault.locked)
            vault_dek = key_holder.require_dek().decode("ascii")

        created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        blob = await self._codec.seal(
            BackupInfo(
                created_at=created_at,
                app_version=self._app_version,
                schema_signature=facts.schema_signature,
                schema_revision=facts.schema_revision,
                counts=facts.counts,
                vault_protected=protected,
                vault_dek=vault_dek,
            ),
            db_bytes,
            password,
        )

        path = _free_path(directory, prefix)
        try:
            await asyncio.to_thread(_write_atomically, path, blob)
        except OSError:
            logger.exception("Could not write the backup file")
            return Failure(Keys.backup.io_failed)

        logger.info("Backup written ({size} bytes)", size=len(blob))
        return BackupFileDTO(
            path=str(path), filename=path.name, size_bytes=len(blob), created_at=created_at
        )

    # endregion Create

    # region Inspect

    async def inspect(self, path: str, password: str | None) -> BackupPreviewDTO | Failure:
        source = await self._read_file(path)
        if isinstance(source, Failure):
            return source
        blob, size_bytes = source

        header = self._codec.peek(blob)
        if isinstance(header, Failure):
            return header
        if header.encrypted and not password:
            return BackupPreviewDTO(
                encrypted=True,
                requires_password=True,
                created_at=header.created_at,
                app_version=header.app_version,
                size_bytes=size_bytes,
                counts=None,
                vault_protected=None,
                will_upgrade=False,
            )

        opened = await self._open_verified(blob, password)
        if isinstance(opened, Failure):
            return opened
        contents, upgraded = opened
        counts = sqlite_snapshot.read_facts(contents.db_bytes).counts
        return BackupPreviewDTO(
            encrypted=header.encrypted,
            requires_password=False,
            created_at=contents.manifest.created_at,
            app_version=contents.manifest.app_version,
            size_bytes=size_bytes,
            counts=BackupCountsDTO(
                projects=counts.projects,
                endpoints=counts.endpoints,
                cron_jobs=counts.cron_jobs,
                check_runs=counts.check_runs,
            ),
            vault_protected=contents.manifest.vault_protected,
            will_upgrade=upgraded,
        )

    # endregion Inspect

    # region Restore

    async def restore(self, path: str, password: str | None) -> RestoredBackup | Failure:
        if _operation_lock.locked():
            return Failure.conflict(Keys.backup.in_progress)
        async with _operation_lock:
            source = await self._read_file(path)
            if isinstance(source, Failure):
                return source
            blob, _ = source
            opened = await self._open_verified(blob, password)
            if isinstance(opened, Failure):
                return opened
            contents, _ = opened

            self._safety_dir.mkdir(parents=True, exist_ok=True)
            safety = await self._write_backup(self._safety_dir, _SAFETY_PREFIX, password)
            if isinstance(safety, Failure):
                return safety
            _prune_safety_copies(self._safety_dir)

            try:
                await self._dispose_engine()
                await asyncio.to_thread(sqlite_snapshot.overwrite, self._db_path, contents.db_bytes)
            except (sqlite3.Error, OSError):
                logger.exception("Restore failed while replacing the database")
                return Failure(Keys.backup.restore_failed)

            logger.info("Database restored from a backup created {at}", at=contents.manifest.created_at)
            return RestoredBackup(
                safety_backup_path=safety.path,
                vault_dek=None if contents.manifest.vault_protected else contents.manifest.vault_dek,
            )

    # endregion Restore

    # region Helpers

    async def _read_file(self, path: str) -> tuple[bytes, int] | Failure:
        source = Path(path)
        if not source.is_file() or source.suffix.lower() != FILE_EXTENSION:
            return Failure(Keys.backup.invalid_path)
        try:
            size_bytes = source.stat().st_size
            if size_bytes > MAX_BACKUP_FILE_BYTES:
                return Failure(Keys.backup.file_too_large)
            return await asyncio.to_thread(source.read_bytes), size_bytes
        except OSError:
            return Failure(Keys.backup.io_failed)

    async def _open_verified(
        self, blob: bytes, password: str | None
    ) -> tuple[BackupContents, bool] | Failure:
        contents = await self._codec.open(blob, password)
        if isinstance(contents, Failure):
            return contents

        facts = await asyncio.to_thread(sqlite_snapshot.read_facts, contents.db_bytes)
        if not facts.is_healthy:
            return Failure(Keys.backup.integrity_failed)

        try:
            migrated = await asyncio.to_thread(self._migrator.migrate_bytes, contents.db_bytes)
        except MigrationError as error:
            logger.warning("Backup cannot be migrated: {error}", error=error)
            return Failure(_MIGRATION_FAILURES[error.reason])
        migrated_facts = await asyncio.to_thread(sqlite_snapshot.read_facts, migrated.db_bytes)
        if not migrated_facts.is_healthy:
            return Failure(Keys.backup.integrity_failed)

        try:
            live_signature = await asyncio.to_thread(
                sqlite_snapshot.live_schema_signature, self._db_path
            )
        except (sqlite3.Error, OSError):
            return Failure(Keys.backup.io_failed)
        if migrated_facts.schema_signature != live_signature:
            return Failure(Keys.backup.schema_mismatch)
        # Only the Windows desktop can open a Windows-locked vault; restoring it elsewhere is a lockout.
        if migrated_facts.windows_lock and (sys.platform != "win32" or is_server()):
            return Failure(Keys.backup.windows_lock)
        return replace(contents, db_bytes=migrated.db_bytes), migrated.outcome.upgraded

    # endregion Helpers


def _free_path(directory: Path, prefix: str) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    candidate = directory / f"{prefix}-{stamp}{FILE_EXTENSION}"
    counter = 1
    while candidate.exists():
        counter += 1
        candidate = directory / f"{prefix}-{stamp}-{counter}{FILE_EXTENSION}"
    return candidate


def _write_atomically(path: Path, blob: bytes) -> None:
    temporary = path.with_name(path.name + ".tmp")
    try:
        with temporary.open("wb") as file:
            file.write(blob)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _prune_safety_copies(directory: Path) -> None:
    copies = sorted(directory.glob(f"{_SAFETY_PREFIX}-*{FILE_EXTENSION}"), key=lambda p: p.stat().st_mtime)
    for stale in copies[:-_SAFETY_KEEP]:
        stale.unlink(missing_ok=True)
