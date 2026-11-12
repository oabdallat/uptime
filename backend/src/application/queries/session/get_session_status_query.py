from __future__ import annotations

from dataclasses import dataclass

from src.application.dto.session.responses import SessionStatusDTO
from src.application.interfaces.i_session_service import ISessionService


@dataclass(frozen=True)
class GetSessionStatusQuery:
    token: str | None


class GetSessionStatusQueryHandler:
    def __init__(self, session_service: ISessionService) -> None:
        self._sessions = session_service

    async def handle(self, query: GetSessionStatusQuery) -> SessionStatusDTO:
        return SessionStatusDTO(is_authenticated=self._sessions.is_valid(query.token))
