from __future__ import annotations

from dataclasses import dataclass

from src.application.common.failure import Failure
from src.application.dto.vault.responses import VaultStatusDTO
from src.domain.interfaces.i_app_vault_repository import IAppVaultRepository
from src.i18n.keys import Keys
from src.infrastructure.services.security.key_holder import key_holder


@dataclass(frozen=True)
class LockVaultCommand:
    pass


class LockVaultCommandHandler:
    def __init__(self, vault_repository: IAppVaultRepository) -> None:
        self._vaults = vault_repository

    async def handle(self, _: LockVaultCommand) -> VaultStatusDTO | Failure:
        vault = await self._vaults.get()
        if vault is None or not vault.requires_unlock:
            return Failure.conflict(Keys.vault.not_protected)

        key_holder.clear()
        return VaultStatusDTO(
            is_protected=True, is_unlocked=False, unlock_method=vault.unlock_method
        )
