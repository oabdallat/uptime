from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from src.api.dependencies import get_check_run_query, get_list_check_runs_query
from src.application.common.failure import Failure
from src.application.dto.check_run.responses import CheckRunDetailsDTO, CheckRunListItemDTO
from src.application.dto.paged_response_dto import PagedResponseDTO
from src.application.queries.check_run import (
    GetCheckRunQuery,
    GetCheckRunQueryHandler,
    ListCheckRunsQuery,
    ListCheckRunsQueryHandler,
)

router = APIRouter(prefix="/check-runs", tags=["check-runs"])


@router.get("", response_model=PagedResponseDTO[CheckRunListItemDTO])
async def list_check_runs(
    handler: Annotated[ListCheckRunsQueryHandler, Depends(get_list_check_runs_query)],
    page_no: int = Query(default=1, ge=1, alias="pageNo"),
    page_size: int = Query(default=10, ge=1, le=100, alias="pageSize"),
    cron_job_id: UUID | None = Query(default=None, alias="cronJobId"),
) -> PagedResponseDTO[CheckRunListItemDTO]:
    return await handler.handle(
        ListCheckRunsQuery(page_no=page_no, page_size=page_size, cron_job_id=cron_job_id)
    )


@router.get("/{check_run_id}", response_model=CheckRunDetailsDTO)
async def get_check_run(
    check_run_id: UUID,
    handler: Annotated[GetCheckRunQueryHandler, Depends(get_check_run_query)],
) -> CheckRunDetailsDTO:
    result = await handler.handle(GetCheckRunQuery(check_run_id=check_run_id))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result
