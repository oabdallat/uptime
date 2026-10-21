from __future__ import annotations

import asyncio
from dataclasses import dataclass

from src.application.common.failure import Failure
from src.application.dto.vault.responses import VaultStatusDTO
from src.application.interfaces.i_vault_crypto_service import IVaultCryptoService
from src.domain.interfaces.i_app_vault_repository import IAppVaultRepository
from src.i18n.keys import Keys
from src.infrastructure.services.security.key_holder import key_holder
from src.infrastructure.services.security.vault_crypto_service import (
    DEFAULT_KDF_MEMORY_COST_KIB,
    DEFAULT_KDF_PARALLELISM,
    DEFAULT_KDF_TIME_COST,
)


@dataclass(frozen=True)
class SetVaultPasswordCommand:
    new_password: str


class SetVaultPasswordCommandHandler:
    def __init__(
        self,
        vault_repository: IAppVaultRepository,
        crypto: IVaultCryptoService,
    ) -> None:
        self._vaults = vault_repository
        self._crypto = crypto

    async def handle(self, command: SetVaultPasswordCommand) -> VaultStatusDTO | Failure:
        vault = await self._vaults.get()
        if vault is None or vault.is_protected:
            return Failure.conflict(Keys.vault.already_setup)
        if vault.windows_lock:
            return Failure.conflict(Keys.vault.windows_lock_enabled)
        if not key_holder.is_unlocked():
            return Failure.locked(Keys.vault.locked)

        dek = key_holder.require_dek()
        salt = self._crypto.generate_salt()
        kek = await asyncio.to_thread(
            self._crypto.derive_kek_from_password,
            command.new_password,
            salt,
            DEFAULT_KDF_TIME_COST,
            DEFAULT_KDF_MEMORY_COST_KIB,
            DEFAULT_KDF_PARALLELISM,
        )

        vault.setup_password(
            wrapped_dek=self._crypto.wrap_dek(dek, kek),
            key_check=self._crypto.make_key_check(kek),
            kdf_salt=salt,
            time_cost=DEFAULT_KDF_TIME_COST,
            memory_cost_kib=DEFAULT_KDF_MEMORY_COST_KIB,
            parallelism=DEFAULT_KDF_PARALLELISM,
        )
        await self._vaults.save(vault)

        return VaultStatusDTO(is_protected=True, is_unlocked=True, unlock_method="password")
