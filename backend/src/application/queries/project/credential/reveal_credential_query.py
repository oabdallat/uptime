from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from src.application.common.credential_support import find_credential, find_environment
from src.application.common.failure import Failure
from src.application.dto.credential.responses import CredentialValueDTO
from src.domain.interfaces.i_project_repository import IProjectRepository
from src.i18n.keys import Keys
from src.shared.logger import logger


@dataclass(frozen=True)
class RevealCredentialQuery:
    project_id: UUID
    environment_id: UUID
    credential_id: UUID


class RevealCredentialQueryHandler:
    def __init__(self, project_repository: IProjectRepository) -> None:
        self._projects = project_repository

    async def handle(self, query: RevealCredentialQuery) -> CredentialValueDTO | Failure:
        found = await find_environment(self._projects, query.project_id, query.environment_id)
        if isinstance(found, Failure):
            return found
        credential = find_credential(found[1], query.credential_id)
        if isinstance(credential, Failure):
            return credential
        value = credential.value
        if value is None:
            return Failure.not_found(Keys.credential.no_value)
        logger.info(
            "Credential revealed: {id} ({kind})", id=credential.id, kind=credential.kind.value
        )
        return CredentialValueDTO(value=value)
