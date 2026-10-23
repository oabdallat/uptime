from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID

from src.application.commands.project.capability_inputs import apply_auth
from src.application.common.failure import Failure
from src.application.common.project_mapping import to_project_environment_dto
from src.application.dto.auth.requests import AuthFields, NoAuthFields
from src.application.dto.project.responses import ProjectEnvironmentDTO
from src.domain.entities.aggregates.project.project_errors import (
    DuplicateEnvironmentNameError,
    EnvironmentNotFoundError,
)
from src.domain.interfaces.i_project_repository import IProjectRepository
from src.i18n.keys import Keys


@dataclass(frozen=True)
class UpdateProjectEnvironmentCommand:
    project_id: UUID
    environment_id: UUID
    name: str
    base_url: str
    is_default: bool
    sort_order: int
    auth: AuthFields = field(default_factory=NoAuthFields)


class UpdateProjectEnvironmentCommandHandler:
    def __init__(self, project_repository: IProjectRepository) -> None:
        self._projects = project_repository

    async def handle(
        self, command: UpdateProjectEnvironmentCommand
    ) -> ProjectEnvironmentDTO | Failure:
        project = await self._projects.get_with_monitoring(command.project_id)
        if project is None:
            return Failure.not_found(Keys.project.not_found)
        if project.monitoring is None:
            return Failure.not_found(Keys.project.monitoring_not_enabled)

        try:
            environment = project.monitoring.update_environment(
                command.environment_id,
                name=command.name,
                base_url=command.base_url,
                is_default=command.is_default,
                sort_order=command.sort_order,
            )
            if (failure := apply_auth(environment, command.auth)) is not None:
                return failure
            await self._projects.save(project)
        except EnvironmentNotFoundError:
            return Failure.not_found(Keys.project.environment_not_found)
        except DuplicateEnvironmentNameError:
            return Failure.conflict(Keys.project.duplicate_environment_name)

        return to_project_environment_dto(environment)
