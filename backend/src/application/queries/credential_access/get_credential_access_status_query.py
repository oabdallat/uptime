from __future__ import annotations

from dataclasses import dataclass

from src.application.dto.credential.responses import CredentialAccessStatusDTO
from src.application.interfaces.i_credential_access_grants import ICredentialAccessGrants
from src.application.interfaces.i_identity_verifier import IIdentityVerifier


@dataclass(frozen=True)
class GetCredentialAccessStatusQuery:
    token: str | None


class GetCredentialAccessStatusQueryHandler:
    def __init__(self, verifier: IIdentityVerifier, grants: ICredentialAccessGrants) -> None:
        self._verifier = verifier
        self._grants = grants

    async def handle(self, query: GetCredentialAccessStatusQuery) -> CredentialAccessStatusDTO:
        expires_at = self._grants.expires_at(query.token)
        return CredentialAccessStatusDTO(
            method=await self._verifier.method(),
            is_granted=expires_at is not None,
            expires_at=expires_at,
        )
