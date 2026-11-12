from typing import Annotated

from src.i18n.keys import Keys
from fastapi import APIRouter, Depends, HTTPException, Request, Response

from src.api.dependencies import get_login_command, get_logout_command, get_session_status_query
from src.api.security import CSRF_HEADER, CSRF_VALUE, SESSION_COOKIE, require_session, set_session_cookie
from src.application.commands.session import (
    LoginCommand,
    LoginCommandHandler,
    LogoutCommand,
    LogoutCommandHandler,
)
from src.application.common.failure import Failure
from src.application.dto.session.requests import LoginRequest
from src.application.dto.session.responses import SessionStatusDTO
from src.application.queries.session import GetSessionStatusQuery, GetSessionStatusQueryHandler

router = APIRouter(prefix="/session", tags=["session"])


@router.get("", response_model=SessionStatusDTO)
async def get_status(
    request: Request,
    handler: Annotated[GetSessionStatusQueryHandler, Depends(get_session_status_query)],
) -> SessionStatusDTO:
    return await handler.handle(GetSessionStatusQuery(token=request.cookies.get(SESSION_COOKIE)))


@router.post("", response_model=SessionStatusDTO, status_code=201)
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    handler: Annotated[LoginCommandHandler, Depends(get_login_command)],
) -> SessionStatusDTO:
    if request.headers.get(CSRF_HEADER) != CSRF_VALUE:
        raise HTTPException(status_code=403, detail=Keys.session.bad_origin)
    result = await handler.handle(LoginCommand(username=body.username, password=body.password))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)

    set_session_cookie(response, result.value)
    return SessionStatusDTO(is_authenticated=True)


@router.delete("", response_model=SessionStatusDTO, dependencies=[Depends(require_session)])
async def logout(
    response: Response,
    handler: Annotated[LogoutCommandHandler, Depends(get_logout_command)],
) -> SessionStatusDTO:
    await handler.handle(LogoutCommand())
    response.delete_cookie(SESSION_COOKIE, path="/")
    return SessionStatusDTO(is_authenticated=False)
