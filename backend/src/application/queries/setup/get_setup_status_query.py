from __future__ import annotations

from dataclasses import dataclass

from src.application.common.app_configurations.setup_settings import SetupSettings
from src.application.dto.setup.responses import SetupStatusDTO
from src.application.interfaces.i_app_configuration_service import IAppConfigurationService


@dataclass(frozen=True)
class GetSetupStatusQuery:
    pass


class GetSetupStatusQueryHandler:
    def __init__(self, app_configuration_service: IAppConfigurationService) -> None:
        self._app_configurations = app_configuration_service

    async def handle(self, _: GetSetupStatusQuery) -> SetupStatusDTO:
        settings = await self._app_configurations.get_settings(SetupSettings)
        return SetupStatusDTO(is_completed=settings.setup_completed)
