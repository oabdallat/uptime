from __future__ import annotations

from dataclasses import dataclass

from src.application.common.app_configurations import (
    CHANNELS,
    EmailProviderSettings,
    MonitoringSettings,
    NotificationSettings,
    SecuritySettings,
    SetupSettings,
)
from src.application.common.typed_settings import SettingsDataclass, dehydrate, group_name_for
from src.domain.entities.aggregates.app_configuration.app_configuration import AppConfiguration
from src.domain.entities.configuration_setting import ConfigurationSetting
from src.domain.interfaces.i_app_configuration_repository import IAppConfigurationRepository
from src.shared.logger import logger

_SETTINGS_GROUPS: tuple[type[SettingsDataclass], ...] = (
    MonitoringSettings,
    NotificationSettings,
    EmailProviderSettings,
    SecuritySettings,
    SetupSettings,
    *(spec.settings_type for spec in CHANNELS.values()),
)


@dataclass(frozen=True)
class BootstrapAppSettingsCommand:
    pass


class BootstrapAppSettingsCommandHandler:
    def __init__(self, app_configuration_repository: IAppConfigurationRepository) -> None:
        self._app_configurations = app_configuration_repository

    async def handle(self, _: BootstrapAppSettingsCommand) -> None:
        for settings_type in _SETTINGS_GROUPS:
            await self._seed(settings_type)

    async def _seed(self, settings_type: type[SettingsDataclass]) -> None:
        group_name = group_name_for(settings_type)
        if await self._app_configurations.get_by_group_name(group_name) is not None:
            return

        settings = [
            ConfigurationSetting(name=name, value=value)
            for name, value in dehydrate(settings_type()).items()
        ]
        await self._app_configurations.save(
            AppConfiguration.create(group_name=group_name, settings=settings)
        )
        logger.info("AppConfiguration group '{group}' initialized (defaults)", group=group_name)
