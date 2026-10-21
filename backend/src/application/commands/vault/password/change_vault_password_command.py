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
class ChangeVaultPasswordCommand:
    current_password: str
    new_password: str


class ChangeVaultPasswordCommandHandler:
    def __init__(
        self,
        vault_repository: IAppVaultRepository,
        crypto: IVaultCryptoService,
    ) -> None:
        self._vaults = vault_repository
        self._crypto = crypto

    async def handle(self, command: ChangeVaultPasswordCommand) -> VaultStatusDTO | Failure:
        vault = await self._vaults.get()
        if vault is None or not vault.is_protected:
            return Failure.conflict(Keys.vault.not_protected)

        assert vault.kdf_salt is not None
        assert vault.kdf_time_cost is not None
        assert vault.kdf_memory_cost_kib is not None
        assert vault.kdf_parallelism is not None

        current_kek = await asyncio.to_thread(
            self._crypto.derive_kek_from_password,
            command.current_password,
            vault.kdf_salt,
            vault.kdf_time_cost,
            vault.kdf_memory_cost_kib,
            vault.kdf_parallelism,
        )
        if not self._crypto.verify_key_check(vault.key_check, current_kek):
            return Failure.unauthorized(Keys.vault.incorrect_password)

        dek = self._crypto.unwrap_dek(vault.wrapped_dek, current_kek)
        if dek is None:
            return Failure.unauthorized(Keys.vault.incorrect_password)

        new_salt = self._crypto.generate_salt()
        new_kek = await asyncio.to_thread(
            self._crypto.derive_kek_from_password,
            command.new_password,
            new_salt,
            DEFAULT_KDF_TIME_COST,
            DEFAULT_KDF_MEMORY_COST_KIB,
            DEFAULT_KDF_PARALLELISM,
        )
        vault.change_password(
            wrapped_dek=self._crypto.wrap_dek(dek, new_kek),
            key_check=self._crypto.make_key_check(new_kek),
            kdf_salt=new_salt,
            time_cost=DEFAULT_KDF_TIME_COST,
            memory_cost_kib=DEFAULT_KDF_MEMORY_COST_KIB,
            parallelism=DEFAULT_KDF_PARALLELISM,
        )
        await self._vaults.save(vault)
        key_holder.set_key(dek)

        return VaultStatusDTO(is_protected=True, is_unlocked=True, unlock_method="password")
