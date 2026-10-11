from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from src.api.dependencies import get_autostart_query, get_set_autostart_command
from src.application.commands.autostart import SetAutostartCommand, SetAutostartCommandHandler
from src.application.common.failure import Failure
from src.application.dto.autostart.requests import SetAutostartRequest
from src.application.dto.autostart.responses import AutostartDTO
from src.application.queries.autostart import GetAutostartQuery, GetAutostartQueryHandler

router = APIRouter(prefix="/autostart", tags=["autostart"])


@router.get("", response_model=AutostartDTO)
async def get_autostart(
    handler: Annotated[GetAutostartQueryHandler, Depends(get_autostart_query)],
) -> AutostartDTO:
    return await handler.handle(GetAutostartQuery())


@router.put("", response_model=AutostartDTO)
async def set_autostart(
    body: SetAutostartRequest,
    handler: Annotated[SetAutostartCommandHandler, Depends(get_set_autostart_command)],
) -> AutostartDTO:
    result = await handler.handle(SetAutostartCommand(enabled=body.enabled))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result
