from __future__ import annotations

import sys
from dataclasses import dataclass

from src.application.dto.runtime.responses import CapabilitiesDTO
from src.application.interfaces.i_server_setup_service import IServerSetupService
from src.shared.app_mode import AppMode


@dataclass(frozen=True)
class GetCapabilitiesQuery:
    pass


class GetCapabilitiesQueryHandler:
    def __init__(self, mode: AppMode, setup: IServerSetupService) -> None:
        self._mode = mode
        self._setup = setup

    async def handle(self, _: GetCapabilitiesQuery) -> CapabilitiesDTO:
        is_desktop = self._mode is AppMode.DESKTOP
        return CapabilitiesDTO(
            mode=self._mode.value,
            setup_required=self._setup.is_required(),
            database="postgresql" if self._setup.database_kind() == "postgresql" else "sqlite",
            backups=self._setup.database_kind() == "sqlite",
            login_required=not is_desktop,
            windows_lock=is_desktop and sys.platform == "win32",
            os_notifications=is_desktop,
            autostart=is_desktop,
            native_file_access=is_desktop,
        )
