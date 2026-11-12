from __future__ import annotations

from dataclasses import dataclass

from src.application.common.failure import Failure
from src.application.dto.server_setup.requests import DatabaseChoiceRequest
from src.application.dto.server_setup.responses import DatabaseTestResultDTO
from src.application.interfaces.i_server_setup_service import IServerSetupService
from src.application.interfaces.i_session_service import ISessionService
from src.i18n.keys import Keys
from src.infrastructure.services.security.unlock_throttle import login_throttle


@dataclass(frozen=True)
class TestDatabaseCommand:
    __test__ = False  # not a pytest class

    setup_code: str
    database: DatabaseChoiceRequest


@dataclass(frozen=True)
class CompleteServerSetupCommand:
    setup_code: str
    database: DatabaseChoiceRequest
    username: str
    password: str


async def _check_code(setup: IServerSetupService, code: str) -> Failure | None:
    if not setup.is_required():
        return Failure.conflict(Keys.server_setup.not_required)
    async with login_throttle.attempt() as attempt:  # the code is guessable only by brute force
        if not setup.verify_code(code):
            attempt.failed()
            return Failure.forbidden(Keys.server_setup.invalid_code)
        attempt.succeeded()
    return None


class TestDatabaseCommandHandler:
    __test__ = False

    def __init__(self, setup: IServerSetupService) -> None:
        self._setup = setup

    async def handle(self, command: TestDatabaseCommand) -> DatabaseTestResultDTO | Failure:
        if (failure := await _check_code(self._setup, command.setup_code)) is not None:
            return failure
        error = await self._setup.test_database(command.database)
        return DatabaseTestResultDTO(ok=error is None, message=error)


class CompleteServerSetupCommandHandler:
    def __init__(self, setup: IServerSetupService, sessions: ISessionService) -> None:
        self._setup = setup
        self._sessions = sessions

    async def handle(self, command: CompleteServerSetupCommand) -> str | Failure:
        """Returns a session token, so the person who set the server up is signed in straight away."""
        if (failure := await _check_code(self._setup, command.setup_code)) is not None:
            return failure
        error = await self._setup.complete(command.database, command.username, command.password)
        if error is not None:
            return Failure.conflict(error)
        return self._sessions.issue_token()
