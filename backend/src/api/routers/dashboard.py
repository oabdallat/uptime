from typing import Annotated

from fastapi import APIRouter, Depends

from src.api.dependencies import get_dashboard_summary_query
from src.application.dto.dashboard.responses import DashboardSummaryDTO
from src.application.queries.dashboard import GetDashboardSummaryQuery, GetDashboardSummaryQueryHandler

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardSummaryDTO)
async def get_dashboard_summary(
    handler: Annotated[GetDashboardSummaryQueryHandler, Depends(get_dashboard_summary_query)],
) -> DashboardSummaryDTO:
    return await handler.handle(GetDashboardSummaryQuery())
