from __future__ import annotations

from dataclasses import dataclass

from src.application.common.app_configurations.security_settings import AutoLockMode, SecuritySettings
from src.application.common.failure import Failure
from src.application.dto.vault.responses import VaultAutoLockDTO
from src.application.interfaces.i_app_configuration_service import IAppConfigurationService
from src.i18n.keys import Keys
from src.infrastructure.services.security.key_holder import key_holder


@dataclass(frozen=True)
class SetVaultAutoLockCommand:
    mode: AutoLockMode
    minutes: int


class SetVaultAutoLockCommandHandler:
    def __init__(self, app_configuration_service: IAppConfigurationService) -> None:
        self._app_configurations = app_configuration_service

    async def handle(self, command: SetVaultAutoLockCommand) -> VaultAutoLockDTO | Failure:
        if not key_holder.is_unlocked():
            return Failure.locked(Keys.vault.locked)

        await self._app_configurations.save_settings(
            SecuritySettings(
                vault_auto_lock_mode=command.mode,
                vault_auto_lock_minutes=command.minutes,
            )
        )
        return VaultAutoLockDTO(mode=command.mode, minutes=command.minutes)
