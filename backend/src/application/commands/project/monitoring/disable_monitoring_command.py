from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from src.application.common.failure import Failure
from src.domain.interfaces.i_endpoint_repository import IEndpointRepository
from src.domain.interfaces.i_project_repository import IProjectRepository
from src.i18n.keys import Keys


@dataclass(frozen=True)
class DisableMonitoringCommand:
    project_id: UUID


class DisableMonitoringCommandHandler:
    def __init__(
        self,
        project_repository: IProjectRepository,
        endpoint_repository: IEndpointRepository,
    ) -> None:
        self._projects = project_repository
        self._endpoints = endpoint_repository

    async def handle(self, command: DisableMonitoringCommand) -> None | Failure:
        project = await self._projects.get_with_monitoring(command.project_id)
        if project is None:
            return Failure.not_found(Keys.project.not_found)
        if project.monitoring is None:
            return Failure.not_found(Keys.project.monitoring_not_enabled)

        if await self._endpoints.count_by_project_id(project.id) > 0:
            return Failure.conflict(Keys.project.environment_in_use)

        project.disable_monitoring()
        await self._projects.save(project)
        return None
