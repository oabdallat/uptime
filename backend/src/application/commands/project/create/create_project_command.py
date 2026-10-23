from __future__ import annotations

from dataclasses import dataclass

from src.application.commands.project.capability_inputs import MonitoringInput, apply_auth
from src.application.common.failure import Failure
from src.application.common.project_mapping import to_project_details_dto
from src.application.dto.project.responses import ProjectDetailsDTO
from src.domain.entities.aggregates.project.project import Project
from src.domain.entities.project_environment import ProjectEnvironment
from src.domain.entities.aggregates.project.project_errors import DuplicateEnvironmentNameError
from src.domain.entities.project_monitoring_profile import ProjectMonitoringProfile
from src.domain.interfaces.i_project_repository import IProjectRepository
from src.i18n.keys import Keys


@dataclass(frozen=True)
class CreateProjectCommand:
    name: str
    description: str | None = None
    icon: str | None = None
    color: str | None = None
    monitoring: MonitoringInput | None = None


class CreateProjectCommandHandler:
    def __init__(self, project_repository: IProjectRepository) -> None:
        self._projects = project_repository

    async def handle(self, command: CreateProjectCommand) -> ProjectDetailsDTO | Failure:
        if await self._projects.exists_by_name(command.name):
            return Failure.conflict(Keys.project.already_exists)

        project = Project.create(
            name=command.name,
            description=command.description,
            icon=command.icon,
            color=command.color,
        )

        if command.monitoring is not None:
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
            project.enable_monitoring(monitoring)

        await self._projects.save(project)
        return to_project_details_dto(project)
