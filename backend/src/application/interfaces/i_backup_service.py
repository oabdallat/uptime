from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.application.common.failure import Failure
from src.application.dto.backup.responses import BackupFileDTO, BackupPreviewDTO


@dataclass(frozen=True)
class RestoredBackup:
    safety_backup_path: str | None
    vault_dek: str | None


class IBackupService(ABC):
    @abstractmethod
    async def create(self, directory: str, password: str | None) -> BackupFileDTO | Failure: ...

    @abstractmethod
    async def inspect(self, path: str, password: str | None) -> BackupPreviewDTO | Failure: ...

    @abstractmethod
    async def restore(self, path: str, password: str | None) -> RestoredBackup | Failure: ...


class IRuntimeReloader(ABC):
    @abstractmethod
    async def reload_after_restore(self, vault_dek: str | None) -> bool:
        """Re-reads everything the app holds in memory from the restored database.

        Returns True when the vault ended up unlocked.
        """
