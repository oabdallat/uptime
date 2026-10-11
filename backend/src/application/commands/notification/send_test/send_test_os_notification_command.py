from __future__ import annotations

from dataclasses import dataclass

from src.application.dto.app_settings.responses import OsTestResultDTO
from src.application.interfaces.i_os_notifier import IOsNotifier


@dataclass(frozen=True)
class SendTestOsNotificationCommand:
    pass


class SendTestOsNotificationCommandHandler:
    def __init__(self, os_notifier: IOsNotifier) -> None:
        self._os = os_notifier

    async def handle(self, _: SendTestOsNotificationCommand) -> OsTestResultDTO:
        shown = await self._os.notify("Uptime", "Notifications are working.")
        return OsTestResultDTO(success=shown)
