from __future__ import annotations

from dataclasses import dataclass

from src.application.common.app_configurations import CHANNELS
from src.application.common.app_configurations.channel_settings import merge_channel_settings
from src.application.common.notification_text import TEST_MESSAGE
from src.application.dto.app_settings.responses import ChannelTestResultDTO
from src.application.interfaces.i_app_configuration_service import IAppConfigurationService
from src.application.interfaces.i_channel_sender import IChannelSender
from src.domain.enums.notification_channel_enum import NotificationChannelEnum


@dataclass(frozen=True)
class SendTestChannelCommand:
    kind: NotificationChannelEnum
    fields: dict[str, str | None]


class SendTestChannelCommandHandler:
    def __init__(self, app_configuration_service: IAppConfigurationService, channel_sender: IChannelSender) -> None:
        self._app_configurations = app_configuration_service
        self._sender = channel_sender

    async def handle(self, command: SendTestChannelCommand) -> ChannelTestResultDTO:
        stored = await self._app_configurations.get_settings(CHANNELS[command.kind].settings_type)
        settings = merge_channel_settings(command.kind, stored, True, command.fields)
        title, body = TEST_MESSAGE
        result = await self._sender.send(settings, title, body)
        return ChannelTestResultDTO(success=result.success, error_code=result.error_code, detail=result.detail)
