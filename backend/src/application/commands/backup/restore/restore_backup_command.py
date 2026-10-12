from __future__ import annotations

from dataclasses import dataclass

from src.application.common.failure import Failure
from src.application.dto.backup.responses import RestoreResultDTO
from src.application.interfaces.i_backup_service import IBackupService, IRuntimeReloader


@dataclass(frozen=True)
class RestoreBackupCommand:
    path: str
    password: str | None = None


class RestoreBackupCommandHandler:
    def __init__(self, backup_service: IBackupService, runtime_reloader: IRuntimeReloader) -> None:
        self._backups = backup_service
        self._runtime = runtime_reloader

    async def handle(self, command: RestoreBackupCommand) -> RestoreResultDTO | Failure:
        restored = await self._backups.restore(command.path, command.password)
        if isinstance(restored, Failure):
            return restored
        unlocked = await self._runtime.reload_after_restore(restored.vault_dek)
        return RestoreResultDTO(
            requires_unlock=not unlocked, safety_backup_path=restored.safety_backup_path
        )
