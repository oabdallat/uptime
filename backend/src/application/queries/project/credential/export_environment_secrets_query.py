from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from src.application.common.credential_support import (
    env_file_name,
    find_environment,
    format_env_file,
)
from src.application.common.failure import Failure
from src.application.dto.credential.responses import EnvFileDTO
from src.domain.enums.credential_kind_enum import CredentialKindEnum
from src.domain.interfaces.i_project_repository import IProjectRepository
from src.i18n.keys import Keys
from src.shared.logger import logger


@dataclass(frozen=True)
class ExportEnvironmentSecretsQuery:
    project_id: UUID
    environment_id: UUID


class ExportEnvironmentSecretsQueryHandler:
    """Builds a `.env` file from an environment's secrets. Certificates are not variables, so they stay out."""

    def __init__(self, project_repository: IProjectRepository) -> None:
        self._projects = project_repository

    async def handle(self, query: ExportEnvironmentSecretsQuery) -> EnvFileDTO | Failure:
        found = await find_environment(self._projects, query.project_id, query.environment_id)
        if isinstance(found, Failure):
            return found
        project, environment = found

        secrets = [
            (c.name, value)
            for c in environment.credentials
            if c.kind is CredentialKindEnum.SECRET and (value := c.value) is not None
        ]
        if not secrets:
            return Failure.not_found(Keys.credential.nothing_to_export)

        logger.info(
            "Secrets exported as .env: {count} from environment {id}",
            count=len(secrets),
            id=environment.id,
        )
        return EnvFileDTO(
            file_name=env_file_name(environment.name),
            content=format_env_file(
                project_name=project.name,
                environment_name=environment.name,
                secrets=secrets,
                exported_at=datetime.now(timezone.utc),
            ),
            count=len(secrets),
        )
