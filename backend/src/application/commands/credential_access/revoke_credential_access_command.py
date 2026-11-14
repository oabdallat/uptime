from __future__ import annotations

from dataclasses import dataclass

from src.application.interfaces.i_credential_access_grants import ICredentialAccessGrants


@dataclass(frozen=True)
class RevokeCredentialAccessCommand:
    token: str | None


class RevokeCredentialAccessCommandHandler:
    def __init__(self, grants: ICredentialAccessGrants) -> None:
        self._grants = grants

    async def handle(self, command: RevokeCredentialAccessCommand) -> None:
        self._grants.revoke(command.token)
