from __future__ import annotations

from dataclasses import dataclass

from src.application.interfaces.i_vault_crypto_service import IVaultCryptoService
from src.domain.entities.aggregates.app_vault.app_vault import AppVault
from src.domain.interfaces.i_app_vault_repository import IAppVaultRepository
from src.infrastructure.services.security.key_holder import key_holder
from src.shared.logger import logger


@dataclass(frozen=True)
class BootstrapVaultCommand:
    pass


class BootstrapVaultCommandHandler:
    def __init__(
        self,
        vault_repository: IAppVaultRepository,
        crypto: IVaultCryptoService,
    ) -> None:
        self._vaults = vault_repository
        self._crypto = crypto

    async def handle(self, _: BootstrapVaultCommand) -> None:
        try:
            await self._bootstrap()
        except OSError:  # the app still starts; the unlock page reports the key problem
            logger.exception("The machine key is not available — leaving the vault locked until a restart")

    async def _bootstrap(self) -> None:
        vault = await self._vaults.get()

        if vault is None:
            await self._create_unprotected_vault()
            return

        if vault.requires_unlock:
            logger.info("Vault is locked with {method} — waiting for unlock", method=vault.unlock_method)
            return

        dek = self._crypto.unprotect_with_machine_key(vault.wrapped_dek)
        if dek is not None:
            key_holder.set_key(dek)
            logger.info("Vault auto-unlocked (unprotected)")
            return

        legacy_dek = self._crypto.migrate_legacy_keyfile_dek(vault.wrapped_dek)
        if legacy_dek is not None:
            vault.rekey_unprotected(
                wrapped_dek=self._crypto.protect_with_machine_key(legacy_dek),
                key_check=self._crypto.make_machine_key_check(),
            )
            await self._vaults.save(vault)
            key_holder.set_key(legacy_dek)
            logger.info("Vault migrated off the legacy keyfile scheme, and auto-unlocked")
            return

        logger.error(
            "Vault DEK could not be decrypted with this machine's key (or migrated from a legacy "
            "keyfile) — leaving locked. On a desktop that means the vault was created under a different "
            "Windows account; on a server, that UPTIME_SECRET_KEY (or data/server.secret) is not the one "
            "the vault was created with."
        )

    async def _create_unprotected_vault(self) -> None:
        dek = self._crypto.generate_dek()
        vault = AppVault.create_unprotected(
            wrapped_dek=self._crypto.protect_with_machine_key(dek),
            key_check=self._crypto.make_machine_key_check(),
        )
        await self._vaults.save(vault)
        key_holder.set_key(dek)
        logger.info("Vault initialized (unprotected)")
