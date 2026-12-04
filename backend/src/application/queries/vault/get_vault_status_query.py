from __future__ import annotations

from dataclasses import dataclass

from src.application.dto.vault.responses import VaultStatusDTO
from src.domain.interfaces.i_app_vault_repository import IAppVaultRepository
from src.infrastructure.services.security.key_holder import key_holder


@dataclass(frozen=True)
class GetVaultStatusQuery:
    pass


class GetVaultStatusQueryHandler:
    def __init__(self, vault_repository: IAppVaultRepository) -> None:
        self._vaults = vault_repository

    async def handle(self, _: GetVaultStatusQuery) -> VaultStatusDTO:
        vault = await self._vaults.get()
        is_protected = vault.requires_unlock if vault else False
        is_unlocked = key_holder.is_unlocked()
        key_error = not is_protected and not is_unlocked  # no vault at all: it could not be created

        return VaultStatusDTO(
            is_protected=is_protected,
            is_unlocked=is_unlocked,
            key_error=key_error,
            unlock_method=vault.unlock_method if vault else "none",
        )
