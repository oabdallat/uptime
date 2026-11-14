from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status

from src.api.common import unwrap_result
from src.api.dependencies import (
    get_add_credential_command,
    get_export_environment_secrets_query,
    get_list_environment_credentials_query,
    get_list_expiring_credentials_query,
    get_remove_credential_command,
    get_reveal_credential_query,
    get_update_credential_command,
)
from src.api.security import require_credential_access
from src.application.commands.project.credential import (
    AddCredentialCommand,
    AddCredentialCommandHandler,
    RemoveCredentialCommand,
    RemoveCredentialCommandHandler,
    UpdateCredentialCommand,
    UpdateCredentialCommandHandler,
)
from src.application.dto.credential.requests import CreateCredentialRequest, UpdateCredentialRequest
from src.application.dto.credential.responses import (
    CredentialDTO,
    CredentialValueDTO,
    ExpiringCredentialDTO,
)
from src.application.queries.project.credential import (
    ExportEnvironmentSecretsQuery,
    ExportEnvironmentSecretsQueryHandler,
    ListEnvironmentCredentialsQuery,
    ListEnvironmentCredentialsQueryHandler,
    ListExpiringCredentialsQuery,
    ListExpiringCredentialsQueryHandler,
    RevealCredentialQuery,
    RevealCredentialQueryHandler,
)

router = APIRouter(tags=["credentials"])

_BASE = "/projects/{project_id}/monitoring/environments/{environment_id}/credentials"

# Reading a value, or changing one, needs a fresh credential-access grant (see credential_access.py).
_STEP_UP = [Depends(require_credential_access)]
_NO_STORE = {"Cache-Control": "no-store"}


# region Metadata (no secret values, no step-up)

@router.get("/credentials/expiring", response_model=list[ExpiringCredentialDTO])
async def list_expiring_credentials(
    handler: Annotated[
        ListExpiringCredentialsQueryHandler, Depends(get_list_expiring_credentials_query)
    ],
) -> list[ExpiringCredentialDTO]:
    return await handler.handle(ListExpiringCredentialsQuery())


@router.get(_BASE, response_model=list[CredentialDTO])
async def list_environment_credentials(
    project_id: UUID,
    environment_id: UUID,
    handler: Annotated[
        ListEnvironmentCredentialsQueryHandler, Depends(get_list_environment_credentials_query)
    ],
) -> list[CredentialDTO]:
    return unwrap_result(
        await handler.handle(
            ListEnvironmentCredentialsQuery(project_id=project_id, environment_id=environment_id)
        )
    )


# endregion Metadata

# region Values and changes (step-up required)

@router.post(
    _BASE, response_model=CredentialDTO, status_code=status.HTTP_201_CREATED, dependencies=_STEP_UP
)
async def add_credential(
    project_id: UUID,
    environment_id: UUID,
    body: CreateCredentialRequest,
    handler: Annotated[AddCredentialCommandHandler, Depends(get_add_credential_command)],
) -> CredentialDTO:
    return unwrap_result(
        await handler.handle(
            AddCredentialCommand(
                project_id=project_id,
                environment_id=environment_id,
                kind=body.kind,
                name=body.name,
                value=body.value,
                expires_at=body.expires_at,
                notify_days_before=body.notify_days_before,
                notes=body.notes,
            )
        )
    )


@router.put(_BASE + "/{credential_id}", response_model=CredentialDTO, dependencies=_STEP_UP)
async def update_credential(
    project_id: UUID,
    environment_id: UUID,
    credential_id: UUID,
    body: UpdateCredentialRequest,
    handler: Annotated[UpdateCredentialCommandHandler, Depends(get_update_credential_command)],
) -> CredentialDTO:
    return unwrap_result(
        await handler.handle(
            UpdateCredentialCommand(
                project_id=project_id,
                environment_id=environment_id,
                credential_id=credential_id,
                name=body.name,
                value=body.value,
                expires_at=body.expires_at,
                notify_days_before=body.notify_days_before,
                notes=body.notes,
            )
        )
    )


@router.delete(
    _BASE + "/{credential_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=_STEP_UP
)
async def remove_credential(
    project_id: UUID,
    environment_id: UUID,
    credential_id: UUID,
    handler: Annotated[RemoveCredentialCommandHandler, Depends(get_remove_credential_command)],
) -> None:
    unwrap_result(
        await handler.handle(
            RemoveCredentialCommand(
                project_id=project_id, environment_id=environment_id, credential_id=credential_id
            )
        )
    )


# POST rather than GET so a value never lands in a URL, a log line or a browser's history.
@router.post(
    _BASE + "/{credential_id}/reveal", response_model=CredentialValueDTO, dependencies=_STEP_UP
)
async def reveal_credential(
    project_id: UUID,
    environment_id: UUID,
    credential_id: UUID,
    response: Response,
    handler: Annotated[RevealCredentialQueryHandler, Depends(get_reveal_credential_query)],
) -> CredentialValueDTO:
    response.headers.update(_NO_STORE)
    return unwrap_result(
        await handler.handle(
            RevealCredentialQuery(
                project_id=project_id, environment_id=environment_id, credential_id=credential_id
            )
        )
    )


@router.post(_BASE + "/export-env", response_class=Response, dependencies=_STEP_UP)
async def export_environment_secrets(
    project_id: UUID,
    environment_id: UUID,
    handler: Annotated[
        ExportEnvironmentSecretsQueryHandler, Depends(get_export_environment_secrets_query)
    ],
) -> Response:
    file = unwrap_result(
        await handler.handle(
            ExportEnvironmentSecretsQuery(project_id=project_id, environment_id=environment_id)
        )
    )
    return Response(
        content=file.content,
        media_type="text/plain; charset=utf-8",
        headers={
            **_NO_STORE,
            "Content-Disposition": f'attachment; filename="{file.file_name}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


# endregion Values and changes
