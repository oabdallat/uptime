from __future__ import annotations

from dataclasses import dataclass

from src.application.common.failure import Failure
from src.application.common.windows_verification import verification_failure
from src.application.dto.vault.responses import VaultStatusDTO
from src.application.interfaces.i_vault_crypto_service import IVaultCryptoService
from src.application.interfaces.i_windows_verifier import IWindowsVerifier
from src.domain.interfaces.i_app_vault_repository import IAppVaultRepository
from src.i18n.keys import Keys
from src.infrastructure.services.security.key_holder import key_holder


@dataclass(frozen=True)
class UnlockVaultWithWindowsCommand:
    pass


class UnlockVaultWithWindowsCommandHandler:
    def __init__(
        self,
        vault_repository: IAppVaultRepository,
        crypto: IVaultCryptoService,
        verifier: IWindowsVerifier,
    ) -> None:
        self._vaults = vault_repository
        self._crypto = crypto
        self._verifier = verifier

    async def handle(self, _: UnlockVaultWithWindowsCommand) -> VaultStatusDTO | Failure:
        vault = await self._vaults.get()
        if vault is None or not vault.windows_lock:
            return Failure.conflict(Keys.vault.windows_lock_not_enabled)

        outcome = await self._verifier.verify("Unlock Uptime")
        failure = verification_failure(outcome)
        if failure is not None:
            return failure

        dek = self._crypto.unprotect_with_machine_key(vault.wrapped_dek)
        if dek is None:
            return Failure.unauthorized(Keys.vault.key_unreadable)

        key_holder.set_key(dek)
        return VaultStatusDTO(is_protected=True, is_unlocked=True, unlock_method="windows")
