from typing import Annotated

from fastapi import APIRouter, Depends, Header, Response, status

from src.api.common import unwrap_result
from src.api.dependencies import (
    get_credential_access_status_query,
    get_grant_credential_access_command,
    get_revoke_credential_access_command,
)
from src.api.security import CREDENTIAL_GRANT_HEADER
from src.application.commands.credential_access import (
    GrantCredentialAccessCommand,
    GrantCredentialAccessCommandHandler,
    RevokeCredentialAccessCommand,
    RevokeCredentialAccessCommandHandler,
)
from src.application.dto.credential.requests import CredentialAccessRequest
from src.application.dto.credential.responses import (
    CredentialAccessGrantDTO,
    CredentialAccessStatusDTO,
)
from src.application.queries.credential_access import (
    GetCredentialAccessStatusQuery,
    GetCredentialAccessStatusQueryHandler,
)

router = APIRouter(prefix="/credential-access", tags=["credentials"])

GrantHeader = Annotated[str | None, Header(alias=CREDENTIAL_GRANT_HEADER)]


@router.get("", response_model=CredentialAccessStatusDTO)
async def get_credential_access_status(
    handler: Annotated[
        GetCredentialAccessStatusQueryHandler, Depends(get_credential_access_status_query)
    ],
    grant: GrantHeader = None,
) -> CredentialAccessStatusDTO:
    """How the owner is asked to verify, and whether the grant they hold is still good."""
    return await handler.handle(GetCredentialAccessStatusQuery(token=grant))


@router.post("", response_model=CredentialAccessGrantDTO, status_code=status.HTTP_201_CREATED)
async def grant_credential_access(
    body: CredentialAccessRequest,
    response: Response,
    handler: Annotated[
        GrantCredentialAccessCommandHandler, Depends(get_grant_credential_access_command)
    ],
) -> CredentialAccessGrantDTO:
    response.headers["Cache-Control"] = "no-store"
    return unwrap_result(await handler.handle(GrantCredentialAccessCommand(password=body.password)))


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_credential_access(
    handler: Annotated[
        RevokeCredentialAccessCommandHandler, Depends(get_revoke_credential_access_command)
    ],
    grant: GrantHeader = None,
) -> None:
    await handler.handle(RevokeCredentialAccessCommand(token=grant))
