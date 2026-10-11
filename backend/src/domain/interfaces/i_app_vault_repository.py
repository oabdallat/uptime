from typing import Protocol

from src.domain.entities.aggregates.app_vault.app_vault import AppVault

class IAppVaultRepository(Protocol):
    async def get(self) -> AppVault | None: ...

    async def save(self, vault: AppVault) -> AppVault: ...
