from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from src.application.common.failure import Failure
from src.application.common.project_mapping import to_project_details_dto
from src.application.dto.project.responses import ProjectDetailsDTO
from src.domain.interfaces.i_project_repository import IProjectRepository
from src.i18n.keys import Keys


@dataclass(frozen=True)
class UpdateProjectCommand:
    project_id: UUID
    name: str
    description: str | None
    icon: str | None
    color: str | None
    is_active: bool


class UpdateProjectCommandHandler:
    def __init__(self, project_repository: IProjectRepository) -> None:
        self._projects = project_repository

    async def handle(self, command: UpdateProjectCommand) -> ProjectDetailsDTO | Failure:
        project = await self._projects.get_with_monitoring(command.project_id)
        if project is None:
            return Failure.not_found(Keys.project.not_found)

        if await self._projects.exists_by_name(command.name, exclude_id=command.project_id):
            return Failure.conflict(Keys.project.already_exists)

        project.update_details(
            name=command.name,
            description=command.description,
            icon=command.icon,
            color=command.color,
        )
        if command.is_active:
            project.activate()
        else:
            project.deactivate()

        await self._projects.save(project)
        return to_project_details_dto(project)
