from src.application.commands.vault import BootstrapVaultCommand, BootstrapVaultCommandHandler
from src.application.interfaces.i_backup_service import IRuntimeReloader
from src.application.interfaces.i_scheduler_service import ISchedulerService
from src.application.interfaces.i_vault_crypto_service import IVaultCryptoService
from src.infrastructure.database import core as db_core
from src.infrastructure.repositories.app_vault_repository import SQLAppVaultRepository
from src.infrastructure.services.security.key_holder import key_holder
from src.infrastructure.tasks.schedule_registration import register_schedules
from src.shared.logger import logger


class RuntimeReloader(IRuntimeReloader):
    def __init__(self, scheduler: ISchedulerService, vault_crypto: IVaultCryptoService) -> None:
        self._scheduler = scheduler
        self._crypto = vault_crypto

    async def reload_after_restore(self, vault_dek: str | None) -> bool:
        key_holder.clear()

        async with db_core.SessionLocal() as db:
            vaults = SQLAppVaultRepository(db)
            vault = await vaults.get()
            try:
                if (
                    vault is not None
                    and not vault.is_protected
                    and vault_dek is not None
                    and self._crypto.unprotect_with_machine_key(vault.wrapped_dek) is None
                ):
                    vault.rekey_unprotected(
                        wrapped_dek=self._crypto.protect_with_machine_key(vault_dek.encode("ascii")),
                        key_check=self._crypto.make_machine_key_check(),
                    )
                    await vaults.save(vault)
                    logger.info("Restored vault re-protected for this machine")
            except OSError:
                logger.exception("Could not re-protect the restored vault for this machine")

        async with db_core.SessionLocal() as db:
            await BootstrapVaultCommandHandler(
                vault_repository=SQLAppVaultRepository(db), crypto=self._crypto
            ).handle(BootstrapVaultCommand())

        await register_schedules(self._scheduler)
        return key_holder.is_unlocked()
