from __future__ import annotations

import asyncio
from dataclasses import dataclass

from src.application.common.failure import Failure
from src.application.dto.vault.responses import VaultStatusDTO
from src.application.interfaces.i_vault_crypto_service import IVaultCryptoService
from src.domain.interfaces.i_app_vault_repository import IAppVaultRepository
from src.i18n.keys import Keys
from src.infrastructure.services.security.key_holder import key_holder


@dataclass(frozen=True)
class RemoveVaultPasswordCommand:
    current_password: str


class RemoveVaultPasswordCommandHandler:
    def __init__(
        self,
        vault_repository: IAppVaultRepository,
        crypto: IVaultCryptoService,
    ) -> None:
        self._vaults = vault_repository
        self._crypto = crypto

    async def handle(self, command: RemoveVaultPasswordCommand) -> VaultStatusDTO | Failure:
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

        try:
            wrapped_dek = self._crypto.protect_with_machine_key(dek)
            key_check = self._crypto.make_machine_key_check()
        except OSError:
            return Failure(Keys.vault.keyring_unavailable, http_status=503)
        vault.remove_password(wrapped_dek=wrapped_dek, key_check=key_check)
        await self._vaults.save(vault)
        key_holder.set_key(dek)

        return VaultStatusDTO(is_protected=False, is_unlocked=True)
