from __future__ import annotations

from dataclasses import dataclass

from src.application.common.failure import Failure
from src.application.common.windows_verification import verification_failure
from src.application.dto.vault.responses import VaultStatusDTO
from src.application.interfaces.i_windows_verifier import IWindowsVerifier
from src.domain.interfaces.i_app_vault_repository import IAppVaultRepository
from src.i18n.keys import Keys
from src.infrastructure.services.security.key_holder import key_holder


@dataclass(frozen=True)
class DisableWindowsLockCommand:
    pass


class DisableWindowsLockCommandHandler:
    def __init__(self, vault_repository: IAppVaultRepository, verifier: IWindowsVerifier) -> None:
        self._vaults = vault_repository
        self._verifier = verifier

    async def handle(self, _: DisableWindowsLockCommand) -> VaultStatusDTO | Failure:
        vault = await self._vaults.get()
        if vault is None or not vault.windows_lock:
            return Failure.conflict(Keys.vault.windows_lock_not_enabled)
        if not key_holder.is_unlocked():
            return Failure.locked(Keys.vault.locked)

        outcome = await self._verifier.verify("Turn off the Windows lock for Uptime")
        failure = verification_failure(outcome)
        if failure is not None:
            return failure

        vault.disable_windows_lock()
        await self._vaults.save(vault)
        return VaultStatusDTO(is_protected=False, is_unlocked=True)
