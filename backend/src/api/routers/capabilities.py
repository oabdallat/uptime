from typing import Annotated

from fastapi import APIRouter, Depends

from src.api.dependencies import get_capabilities_query
from src.application.dto.runtime.responses import CapabilitiesDTO
from src.application.queries.runtime import GetCapabilitiesQuery, GetCapabilitiesQueryHandler

router = APIRouter(prefix="/capabilities", tags=["capabilities"])


@router.get("", response_model=CapabilitiesDTO)
async def get_capabilities(
    handler: Annotated[GetCapabilitiesQueryHandler, Depends(get_capabilities_query)],
) -> CapabilitiesDTO:
    return await handler.handle(GetCapabilitiesQuery())
