from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from src.application.common.credential_support import (
    find_credential,
    find_environment,
    resolve_details,
    to_credential_dto,
)
from src.application.common.failure import Failure
from src.application.dto.credential.responses import CredentialDTO
from src.application.interfaces.i_certificate_inspector import ICertificateInspector
from src.domain.entities.project_credential_errors import DuplicateCredentialNameError
from src.domain.entities.project_credential import ENV_VAR_NAME
from src.domain.enums.credential_kind_enum import CredentialKindEnum
from src.domain.interfaces.i_project_repository import IProjectRepository
from src.i18n.keys import Keys


@dataclass(frozen=True)
class UpdateCredentialCommand:
    project_id: UUID
    environment_id: UUID
    credential_id: UUID
    name: str
    value: str | None  # None keeps the stored value
    expires_at: datetime | None
    notify_days_before: list[int] | None = None
    notes: str | None = None


class UpdateCredentialCommandHandler:
    def __init__(
        self, project_repository: IProjectRepository, inspector: ICertificateInspector
    ) -> None:
        self._projects = project_repository
        self._inspector = inspector

    async def handle(self, command: UpdateCredentialCommand) -> CredentialDTO | Failure:
        found = await find_environment(self._projects, command.project_id, command.environment_id)
        if isinstance(found, Failure):
            return found
        project, environment = found
        credential = find_credential(environment, command.credential_id)
        if isinstance(credential, Failure):
            return credential

        if credential.kind is CredentialKindEnum.SECRET and not ENV_VAR_NAME.fullmatch(command.name):
            return Failure(Keys.credential.invalid_secret_name)

        details = resolve_details(
            kind=credential.kind,
            value=command.value,
            expires_at=command.expires_at,
            inspector=self._inspector,
            existing=credential,
        )
        if isinstance(details, Failure):
            return details

        now = datetime.now(timezone.utc)
        try:
            environment.ensure_credential_name_free(command.name, excluding=credential.id)
            credential.update_details(
                name=command.name,
                notes=command.notes,
                expires_at=details.expires_at,
                notify_days_before=(
                    credential.notify_days_before
                    if command.notify_days_before is None
                    else command.notify_days_before
                ),
                subject=details.subject,
                issuer=details.issuer,
                fingerprint_sha256=details.fingerprint_sha256,
            )
            if command.value:
                credential.rotate(value=command.value, rotated_at=now)
            await self._projects.save(project)
        except DuplicateCredentialNameError:
            return Failure.conflict(Keys.credential.duplicate_name)
        return to_credential_dto(credential, now)
