from __future__ import annotations

from dataclasses import dataclass

from src.application.common.app_configurations.security_settings import SecuritySettings
from src.application.dto.vault.responses import VaultAutoLockDTO
from src.application.interfaces.i_app_configuration_service import IAppConfigurationService


@dataclass(frozen=True)
class GetVaultAutoLockQuery:
    pass


class GetVaultAutoLockQueryHandler:
    def __init__(self, app_configuration_service: IAppConfigurationService) -> None:
        self._app_configurations = app_configuration_service

    async def handle(self, _: GetVaultAutoLockQuery) -> VaultAutoLockDTO:
        settings = await self._app_configurations.get_settings(SecuritySettings)
        return VaultAutoLockDTO(
            mode=settings.vault_auto_lock_mode, minutes=settings.vault_auto_lock_minutes
        )
