from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from src.application.commands.project.capability_inputs import MonitoringInput, apply_auth
from src.application.common.failure import Failure
from src.application.common.project_mapping import to_project_monitoring_profile_dto
from src.application.dto.project.responses import ProjectMonitoringProfileDTO
from src.domain.entities.project_environment import ProjectEnvironment
from src.domain.entities.aggregates.project.project_errors import (
    DuplicateEnvironmentNameError,
    MonitoringAlreadyEnabledError,
)
from src.domain.entities.project_monitoring_profile import ProjectMonitoringProfile
from src.domain.interfaces.i_project_repository import IProjectRepository
from src.i18n.keys import Keys


@dataclass(frozen=True)
class EnableMonitoringCommand:
    project_id: UUID
    monitoring: MonitoringInput


class EnableMonitoringCommandHandler:
    def __init__(self, project_repository: IProjectRepository) -> None:
        self._projects = project_repository

    async def handle(
        self, command: EnableMonitoringCommand
    ) -> ProjectMonitoringProfileDTO | Failure:
        project = await self._projects.get_with_monitoring(command.project_id)
        if project is None:
            return Failure.not_found(Keys.project.not_found)

        monitoring = ProjectMonitoringProfile.create()
        try:
            for environment_input in command.monitoring.environments:
                environment = ProjectEnvironment.create(
                    name=environment_input.name, base_url=environment_input.base_url,
                    is_default=environment_input.is_default, sort_order=environment_input.sort_order,
                )
                if (failure := apply_auth(environment, environment_input.auth)) is not None:
                    return failure
                monitoring.add_environment(environment)
        except DuplicateEnvironmentNameError:
            return Failure.conflict(Keys.project.duplicate_environment_name)

        try:
            project.enable_monitoring(monitoring)
            await self._projects.save(project)
        except MonitoringAlreadyEnabledError:
            return Failure.conflict(Keys.project.monitoring_already_enabled)
        except DuplicateEnvironmentNameError:
            return Failure.conflict(Keys.project.duplicate_environment_name)
        return to_project_monitoring_profile_dto(monitoring)
