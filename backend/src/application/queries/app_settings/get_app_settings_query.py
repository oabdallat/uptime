from __future__ import annotations

from dataclasses import dataclass

from src.application.common.app_settings_mapping import load_app_settings_dto
from src.application.dto.app_settings.responses import AppSettingsDTO
from src.application.interfaces.i_app_configuration_service import IAppConfigurationService


@dataclass(frozen=True)
class GetAppSettingsQuery:
    pass


class GetAppSettingsQueryHandler:
    def __init__(self, app_configuration_service: IAppConfigurationService) -> None:
        self._app_configurations = app_configuration_service

    async def handle(self, _: GetAppSettingsQuery) -> AppSettingsDTO:
        return await load_app_settings_dto(self._app_configurations)
