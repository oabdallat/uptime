import asyncio

from src.application.common.app_configurations.security_settings import SecuritySettings
from src.infrastructure.database import core as db_core
from src.infrastructure.repositories.app_configuration_repository import SQLAppConfigurationRepository
from src.infrastructure.repositories.app_vault_repository import SQLAppVaultRepository
from src.infrastructure.services.app_configuration_service import AppConfigurationService
from src.infrastructure.services.security.cryptography_service import CryptographyService
from src.infrastructure.services.security.key_holder import key_holder
from src.infrastructure.services.security.vault_activity import VaultActivity, vault_activity
from src.shared.logger import logger

AUTO_LOCK_CHECK_INTERVAL_SECONDS = 30.0


async def _load_policy_if_lockable() -> SecuritySettings | None:
    if not key_holder.is_unlocked():
        return None
    async with db_core.SessionLocal() as db:
        vault = await SQLAppVaultRepository(db).get()
        if vault is None or not vault.requires_unlock:
            return None
        app_configurations = AppConfigurationService(
            repository=SQLAppConfigurationRepository(db), cryptography=CryptographyService()
        )
        return await app_configurations.get_settings(SecuritySettings)


async def lock_vault_if_idle(activity: VaultActivity = vault_activity) -> bool:
    policy = await _load_policy_if_lockable()
    if policy is None or policy.vault_auto_lock_mode != "after_idle":
        return False
    if activity.idle_seconds(key_holder.unlocked_at()) < policy.vault_auto_lock_minutes * 60:
        return False

    key_holder.clear()
    logger.info(
        "Vault locked after {minutes} idle minute(s)", minutes=policy.vault_auto_lock_minutes
    )
    return True


async def lock_vault_on_window_close() -> bool:
    policy = await _load_policy_if_lockable()
    if policy is None or policy.vault_auto_lock_mode != "on_window_close":
        return False

    key_holder.clear()
    logger.info("Vault locked because the main window was closed")
    return True


async def run_auto_lock_loop(interval_seconds: float = AUTO_LOCK_CHECK_INTERVAL_SECONDS) -> None:
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            await lock_vault_if_idle()
        except Exception:
            logger.exception("Vault idle auto-lock check failed")
