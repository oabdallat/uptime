from __future__ import annotations

from dataclasses import dataclass

from src.application.common.failure import Failure
from src.application.dto.vault.responses import VaultStatusDTO
from src.application.interfaces.i_windows_verifier import IWindowsVerifier
from src.application.common.windows_verification import verification_failure
from src.domain.interfaces.i_app_vault_repository import IAppVaultRepository
from src.i18n.keys import Keys
from src.infrastructure.services.security.key_holder import key_holder


@dataclass(frozen=True)
class EnableWindowsLockCommand:
    pass


class EnableWindowsLockCommandHandler:
    def __init__(self, vault_repository: IAppVaultRepository, verifier: IWindowsVerifier) -> None:
        self._vaults = vault_repository
        self._verifier = verifier

    async def handle(self, _: EnableWindowsLockCommand) -> VaultStatusDTO | Failure:
        vault = await self._vaults.get()
        if vault is None:
            return Failure.conflict(Keys.vault.not_protected)
        if vault.is_protected:
            return Failure.conflict(Keys.vault.password_protected)
        if vault.windows_lock:
            return Failure.conflict(Keys.vault.windows_lock_enabled)
        if not key_holder.is_unlocked():
            return Failure.locked(Keys.vault.locked)

        outcome = await self._verifier.verify("Turn on the Windows lock for Uptime")
        failure = verification_failure(outcome)
        if failure is not None:
            return failure

        vault.enable_windows_lock()
        await self._vaults.save(vault)
        return VaultStatusDTO(is_protected=True, is_unlocked=True, unlock_method="windows")
