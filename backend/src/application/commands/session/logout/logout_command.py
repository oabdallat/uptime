from __future__ import annotations

from dataclasses import dataclass

from src.application.interfaces.i_session_service import ISessionService


@dataclass(frozen=True)
class LogoutCommand:
    pass


class LogoutCommandHandler:
    def __init__(self, session_service: ISessionService) -> None:
        self._sessions = session_service

    async def handle(self, _: LogoutCommand) -> None:
        self._sessions.revoke_all()
