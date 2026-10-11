from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from src.application.common.failure import Failure
from src.domain.interfaces.i_project_repository import IProjectRepository
from src.i18n.keys import Keys


@dataclass(frozen=True)
class DeleteProjectCommand:
    project_id: UUID


class DeleteProjectCommandHandler:
    def __init__(self, project_repository: IProjectRepository) -> None:
        self._projects = project_repository

    async def handle(self, command: DeleteProjectCommand) -> None | Failure:
        project = await self._projects.get_by_id(command.project_id)
        if project is None:
            return Failure.not_found(Keys.project.not_found)

        project.soft_delete()
        await self._projects.save(project)
        return None
