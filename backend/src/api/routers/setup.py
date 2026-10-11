from typing import Annotated

from fastapi import APIRouter, Depends

from src.api.dependencies import get_complete_setup_command, get_setup_status_query
from src.application.commands.setup import CompleteSetupCommand, CompleteSetupCommandHandler
from src.application.dto.setup.responses import SetupStatusDTO
from src.application.queries.setup import GetSetupStatusQuery, GetSetupStatusQueryHandler

router = APIRouter(prefix="/setup", tags=["setup"])


@router.get("", response_model=SetupStatusDTO)
async def get_status(
    handler: Annotated[GetSetupStatusQueryHandler, Depends(get_setup_status_query)],
) -> SetupStatusDTO:
    return await handler.handle(GetSetupStatusQuery())


@router.post("/complete", response_model=SetupStatusDTO)
async def complete(
    handler: Annotated[CompleteSetupCommandHandler, Depends(get_complete_setup_command)],
) -> SetupStatusDTO:
    return await handler.handle(CompleteSetupCommand())
