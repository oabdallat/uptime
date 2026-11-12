from __future__ import annotations

from dataclasses import dataclass

from src.application.dto.server_setup.responses import ServerSetupStatusDTO
from src.application.interfaces.i_server_setup_service import IServerSetupService


@dataclass(frozen=True)
class GetServerSetupStatusQuery:
    pass


class GetServerSetupStatusQueryHandler:
    def __init__(self, setup: IServerSetupService) -> None:
        self._setup = setup

    async def handle(self, _: GetServerSetupStatusQuery) -> ServerSetupStatusDTO:
        return ServerSetupStatusDTO(required=self._setup.is_required())
