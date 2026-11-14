from __future__ import annotations

from dataclasses import dataclass

from src.application.common.failure import Failure
from src.application.dto.credential.responses import CredentialAccessGrantDTO
from src.application.interfaces.i_credential_access_grants import ICredentialAccessGrants
from src.application.interfaces.i_identity_verifier import IIdentityVerifier
from src.shared.logger import logger


@dataclass(frozen=True)
class GrantCredentialAccessCommand:
    password: str | None = None


class GrantCredentialAccessCommandHandler:
    """Re-checks the owner and, if that passes, issues a short-lived grant for viewing or changing secrets."""

    def __init__(self, verifier: IIdentityVerifier, grants: ICredentialAccessGrants) -> None:
        self._verifier = verifier
        self._grants = grants

    async def handle(
        self, command: GrantCredentialAccessCommand
    ) -> CredentialAccessGrantDTO | Failure:
        failure = await self._verifier.verify(command.password)
        if failure is not None:
            logger.warning("Secret access was refused: {code}", code=failure.code)
            return failure
        grant = self._grants.issue()
        return CredentialAccessGrantDTO(token=grant.token, expires_at=grant.expires_at)
