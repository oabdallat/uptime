from __future__ import annotations

from dataclasses import dataclass

from src.application.common.failure import Failure
from src.application.dto.backup.responses import BackupFileDTO
from src.application.interfaces.i_backup_service import IBackupService


@dataclass(frozen=True)
class CreateBackupCommand:
    directory: str
    password: str | None = None


class CreateBackupCommandHandler:
    def __init__(self, backup_service: IBackupService) -> None:
        self._backups = backup_service

    async def handle(self, command: CreateBackupCommand) -> BackupFileDTO | Failure:
        return await self._backups.create(command.directory, command.password)
