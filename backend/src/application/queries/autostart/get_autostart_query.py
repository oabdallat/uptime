from __future__ import annotations

from dataclasses import dataclass

from src.application.dto.autostart.responses import AutostartDTO
from src.application.interfaces.i_autostart_service import IAutostartService


@dataclass(frozen=True)
class GetAutostartQuery:
    pass


class GetAutostartQueryHandler:
    def __init__(self, autostart_service: IAutostartService) -> None:
        self._autostart = autostart_service

    async def handle(self, _: GetAutostartQuery) -> AutostartDTO:
        return AutostartDTO(
            is_available=self._autostart.is_available(), is_enabled=self._autostart.is_enabled()
        )
