from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from src.application.common.credential_support import to_expiring_dto
from src.application.dto.credential.responses import ExpiringCredentialDTO
from src.domain.enums.credential_status_enum import CredentialStatusEnum
from src.domain.interfaces.i_project_repository import IProjectRepository

_NEEDS_ATTENTION = (CredentialStatusEnum.EXPIRING, CredentialStatusEnum.EXPIRED)


@dataclass(frozen=True)
class ListExpiringCredentialsQuery:
    pass


class ListExpiringCredentialsQueryHandler:
    """Every credential, across all projects, that is expiring or already expired, soonest first."""

    def __init__(self, project_repository: IProjectRepository) -> None:
        self._projects = project_repository

    async def handle(self, _: ListExpiringCredentialsQuery) -> list[ExpiringCredentialDTO]:
        now = datetime.now(timezone.utc)
        items: list[ExpiringCredentialDTO] = []
        for project in await self._projects.list_with_monitoring():
            if project.monitoring is None:
                continue
            for environment in project.monitoring.environments:
                for credential in environment.credentials:
                    item = to_expiring_dto(project, environment, credential, now)
                    if item is not None and item.status in _NEEDS_ATTENTION:
                        items.append(item)
        return sorted(items, key=lambda i: i.expires_at)
