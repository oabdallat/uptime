from __future__ import annotations

from dataclasses import dataclass

from src.application.common.app_configurations import CHANNELS
from src.application.common.app_configurations.channel_settings import merge_channel_settings
from src.application.common.app_settings_mapping import load_app_settings_dto
from src.application.common.failure import Failure
from src.application.dto.app_settings.responses import AppSettingsDTO
from src.application.interfaces.i_app_configuration_service import IAppConfigurationService
from src.domain.enums.notification_channel_enum import NotificationChannelEnum
from src.i18n.keys import Keys


@dataclass(frozen=True)
class SetChannelSettingsCommand:
    kind: NotificationChannelEnum
    enabled: bool
    fields: dict[str, str | None]


class SetChannelSettingsCommandHandler:
    def __init__(self, app_configuration_service: IAppConfigurationService) -> None:
        self._app_configurations = app_configuration_service

    async def handle(self, command: SetChannelSettingsCommand) -> AppSettingsDTO | Failure:
        stored = await self._app_configurations.get_settings(CHANNELS[command.kind].settings_type)
        settings = merge_channel_settings(command.kind, stored, command.enabled, command.fields)
        if settings.enabled and not settings.is_configured:
            return Failure(Keys.settings.channel_incomplete)
        await self._app_configurations.save_settings(settings)
        return await load_app_settings_dto(self._app_configurations)
