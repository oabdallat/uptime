from __future__ import annotations

import asyncio
from dataclasses import dataclass

from src.application.common.failure import Failure
from src.application.dto.autostart.responses import AutostartDTO
from src.application.interfaces.i_autostart_service import IAutostartService
from src.i18n.keys import Keys
from src.shared.logger import logger


@dataclass(frozen=True)
class SetAutostartCommand:
    enabled: bool


class SetAutostartCommandHandler:
    def __init__(self, autostart_service: IAutostartService) -> None:
        self._autostart = autostart_service

    async def handle(self, command: SetAutostartCommand) -> AutostartDTO | Failure:
        if not self._autostart.is_available():
            return Failure.conflict(Keys.autostart.unavailable)

        try:
            await asyncio.to_thread(self._autostart.set_enabled, command.enabled)  # the portal can block
        except OSError as error:
            logger.warning("Could not update the start-at-sign-in entry: {error}", error=error)
            return Failure(Keys.autostart.failed, http_status=500)

        return AutostartDTO(is_available=True, is_enabled=self._autostart.is_enabled())
