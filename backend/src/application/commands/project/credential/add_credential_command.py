from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from src.application.common.credential_support import (
    find_environment,
    resolve_details,
    to_credential_dto,
)
from src.application.common.failure import Failure
from src.application.dto.credential.responses import CredentialDTO
from src.application.interfaces.i_certificate_inspector import ICertificateInspector
from src.domain.entities.project_credential_errors import DuplicateCredentialNameError
from src.domain.entities.project_credential import ProjectCredential
from src.domain.enums.credential_kind_enum import CredentialKindEnum
from src.domain.interfaces.i_project_repository import IProjectRepository
from src.i18n.keys import Keys


@dataclass(frozen=True)
class AddCredentialCommand:
    project_id: UUID
    environment_id: UUID
    kind: CredentialKindEnum
    name: str
    value: str | None
    expires_at: datetime | None
    notify_days_before: list[int] | None = None
    notes: str | None = None


class AddCredentialCommandHandler:
    def __init__(
        self, project_repository: IProjectRepository, inspector: ICertificateInspector
    ) -> None:
        self._projects = project_repository
        self._inspector = inspector

    async def handle(self, command: AddCredentialCommand) -> CredentialDTO | Failure:
        found = await find_environment(self._projects, command.project_id, command.environment_id)
        if isinstance(found, Failure):
            return found
        project, environment = found

        details = resolve_details(
            kind=command.kind,
            value=command.value,
            expires_at=command.expires_at,
            inspector=self._inspector,
        )
        if isinstance(details, Failure):
            return details

        credential = ProjectCredential.create(
            kind=command.kind,
            name=command.name,
            value=command.value,
            expires_at=details.expires_at,
            notify_days_before=command.notify_days_before,
            notes=command.notes,
            subject=details.subject,
            issuer=details.issuer,
            fingerprint_sha256=details.fingerprint_sha256,
        )
        try:
            environment.add_credential(credential)
            await self._projects.save(project)
        except DuplicateCredentialNameError:
            return Failure.conflict(Keys.credential.duplicate_name)
        return to_credential_dto(credential, datetime.now(timezone.utc))
