from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from src.application.common.credential_support import find_environment, to_credential_dto
from src.application.common.failure import Failure
from src.application.dto.credential.responses import CredentialDTO
from src.domain.interfaces.i_project_repository import IProjectRepository


@dataclass(frozen=True)
class ListEnvironmentCredentialsQuery:
    project_id: UUID
    environment_id: UUID


class ListEnvironmentCredentialsQueryHandler:
    def __init__(self, project_repository: IProjectRepository) -> None:
        self._projects = project_repository

    async def handle(
        self, query: ListEnvironmentCredentialsQuery
    ) -> list[CredentialDTO] | Failure:
        found = await find_environment(self._projects, query.project_id, query.environment_id)
        if isinstance(found, Failure):
            return found
        now = datetime.now(timezone.utc)
        return [to_credential_dto(c, now) for c in found[1].credentials]
