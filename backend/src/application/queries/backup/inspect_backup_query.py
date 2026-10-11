from __future__ import annotations

from dataclasses import dataclass

from src.application.common.failure import Failure
from src.application.dto.backup.responses import BackupPreviewDTO
from src.application.interfaces.i_backup_service import IBackupService


@dataclass(frozen=True)
class InspectBackupQuery:
    path: str
    password: str | None = None


class InspectBackupQueryHandler:
    def __init__(self, backup_service: IBackupService) -> None:
        self._backups = backup_service

    async def handle(self, query: InspectBackupQuery) -> BackupPreviewDTO | Failure:
        return await self._backups.inspect(query.path, query.password)
