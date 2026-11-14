from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from src.application.common.credential_support import find_credential, find_environment
from src.application.common.failure import Failure
from src.domain.interfaces.i_project_repository import IProjectRepository


@dataclass(frozen=True)
class RemoveCredentialCommand:
    project_id: UUID
    environment_id: UUID
    credential_id: UUID


class RemoveCredentialCommandHandler:
    def __init__(self, project_repository: IProjectRepository) -> None:
        self._projects = project_repository

    async def handle(self, command: RemoveCredentialCommand) -> None | Failure:
        found = await find_environment(self._projects, command.project_id, command.environment_id)
        if isinstance(found, Failure):
            return found
        project, environment = found
        credential = find_credential(environment, command.credential_id)
        if isinstance(credential, Failure):
            return credential
        environment.remove_credential(credential)
        await self._projects.save(project)
        return None
