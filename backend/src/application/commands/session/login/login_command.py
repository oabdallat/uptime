from __future__ import annotations

import asyncio

from dataclasses import dataclass

from src.application.common.failure import Failure
from src.application.interfaces.i_password_hasher import IPasswordHasher
from src.application.interfaces.i_server_setup_service import IServerSetupService
from src.application.interfaces.i_session_service import ISessionService
from src.domain.interfaces.i_app_user_repository import IAppUserRepository
from src.i18n.keys import Keys
from src.infrastructure.services.security.unlock_throttle import login_throttle


@dataclass(frozen=True)
class LoginCommand:
    username: str
    password: str


@dataclass(frozen=True)
class SessionToken:
    value: str


class LoginCommandHandler:
    def __init__(
        self,
        users: IAppUserRepository,
        hasher: IPasswordHasher,
        sessions: ISessionService,
        setup: IServerSetupService,
    ) -> None:
        self._users = users
        self._hasher = hasher
        self._sessions = sessions
        self._setup = setup

    async def handle(self, command: LoginCommand) -> SessionToken | Failure:
        if self._setup.is_required():
            return Failure.conflict(Keys.session.setup_required)

        async with login_throttle.attempt() as attempt:
            user = await self._users.get_by_username(command.username)
            # Argon2 is deliberately slow; keep it off the event loop.
            if not await asyncio.to_thread(
                self._hasher.verify, user.password_hash if user else None, command.password
            ):
                attempt.failed()
                return Failure.unauthorized(Keys.session.invalid_credentials)
            attempt.succeeded()

        return SessionToken(value=self._sessions.issue_token())
