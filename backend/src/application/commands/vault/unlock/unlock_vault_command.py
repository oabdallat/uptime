from __future__ import annotations

import asyncio
from dataclasses import dataclass

from src.application.common.failure import Failure
from src.application.dto.vault.responses import VaultStatusDTO
from src.application.interfaces.i_vault_crypto_service import IVaultCryptoService
from src.domain.interfaces.i_app_vault_repository import IAppVaultRepository
from src.i18n.keys import Keys
from src.infrastructure.services.security.key_holder import key_holder
from src.infrastructure.services.security.unlock_throttle import unlock_throttle


@dataclass(frozen=True)
class UnlockVaultCommand:
    password: str


class UnlockVaultCommandHandler:
    def __init__(
        self,
        vault_repository: IAppVaultRepository,
        crypto: IVaultCryptoService,
    ) -> None:
        self._vaults = vault_repository
        self._crypto = crypto

    async def handle(self, command: UnlockVaultCommand) -> VaultStatusDTO | Failure:
        vault = await self._vaults.get()
        if vault is None or not vault.is_protected:
            return Failure.conflict(Keys.vault.not_protected)

        assert vault.kdf_salt is not None
        assert vault.kdf_time_cost is not None
        assert vault.kdf_memory_cost_kib is not None
        assert vault.kdf_parallelism is not None

        async with unlock_throttle.attempt() as attempt:
            kek = await asyncio.to_thread(
                self._crypto.derive_kek_from_password,
                command.password,
                vault.kdf_salt,
                vault.kdf_time_cost,
                vault.kdf_memory_cost_kib,
                vault.kdf_parallelism,
            )
            dek = (
                self._crypto.unwrap_dek(vault.wrapped_dek, kek)
                if self._crypto.verify_key_check(vault.key_check, kek)
                else None
            )
            if dek is None:
                attempt.failed()
                return Failure.unauthorized(Keys.vault.incorrect_password)
            attempt.succeeded()

        key_holder.set_key(dek)
        return VaultStatusDTO(is_protected=True, is_unlocked=True, unlock_method="password")
