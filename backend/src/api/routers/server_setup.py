from typing import Annotated

from src.i18n.keys import Keys
from fastapi import APIRouter, Depends, HTTPException, Request, Response

from src.api.dependencies import (
    get_complete_server_setup_command,
    get_server_setup_status_query,
    get_test_database_command,
)
from src.api.security import CSRF_HEADER, CSRF_VALUE, set_session_cookie
from src.application.commands.server_setup import (
    CompleteServerSetupCommand,
    CompleteServerSetupCommandHandler,
    TestDatabaseCommand,
    TestDatabaseCommandHandler,
)
from src.application.common.failure import Failure
from src.application.dto.server_setup.requests import CompleteSetupRequest, TestDatabaseRequest
from src.application.dto.server_setup.responses import DatabaseTestResultDTO, ServerSetupStatusDTO
from src.application.dto.session.responses import SessionStatusDTO
from src.application.queries.server_setup import GetServerSetupStatusQuery, GetServerSetupStatusQueryHandler

router = APIRouter(prefix="/server-setup", tags=["server-setup"])


def _require_csrf(request: Request) -> None:
    if request.headers.get(CSRF_HEADER) != CSRF_VALUE:
        raise HTTPException(status_code=403, detail=Keys.session.bad_origin)


@router.get("", response_model=ServerSetupStatusDTO)
async def get_status(
    handler: Annotated[GetServerSetupStatusQueryHandler, Depends(get_server_setup_status_query)],
) -> ServerSetupStatusDTO:
    return await handler.handle(GetServerSetupStatusQuery())


@router.post("/test-database", response_model=DatabaseTestResultDTO, dependencies=[Depends(_require_csrf)])
async def test_database(
    body: TestDatabaseRequest,
    handler: Annotated[TestDatabaseCommandHandler, Depends(get_test_database_command)],
) -> DatabaseTestResultDTO:
    result = await handler.handle(TestDatabaseCommand(setup_code=body.setup_code, database=body.database))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.post("", response_model=SessionStatusDTO, status_code=201, dependencies=[Depends(_require_csrf)])
async def complete(
    body: CompleteSetupRequest,
    response: Response,
    handler: Annotated[CompleteServerSetupCommandHandler, Depends(get_complete_server_setup_command)],
) -> SessionStatusDTO:
    result = await handler.handle(
        CompleteServerSetupCommand(
            setup_code=body.setup_code, database=body.database, username=body.username, password=body.password
        )
    )
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    set_session_cookie(response, result)
    return SessionStatusDTO(is_authenticated=True)
