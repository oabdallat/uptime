from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.api.dependencies import (
    get_create_cron_job_command,
    get_cron_job_query,
    get_delete_cron_job_command,
    get_list_cron_jobs_query,
    get_run_checks_command,
    get_set_cron_job_enabled_command,
    get_update_cron_job_command,
)
from src.application.dto.cron_job.requests import CreateCronJobRequest, UpdateCronJobRequest
from src.application.commands.check_run import RunChecksCommand, RunChecksCommandHandler
from src.application.commands.cron_job import (
    CreateCronJobCommand,
    CreateCronJobCommandHandler,
    DeleteCronJobCommand,
    DeleteCronJobCommandHandler,
    SetCronJobEnabledCommand,
    SetCronJobEnabledCommandHandler,
    UpdateCronJobCommand,
    UpdateCronJobCommandHandler,
)
from src.application.common.failure import Failure
from src.application.dto.check_run.responses import CheckRunDetailsDTO
from src.application.dto.cron_job.responses import CronJobDetailsDTO, CronJobListItemDTO
from src.application.dto.paged_response_dto import PagedResponseDTO
from src.application.queries.cron_job import (
    GetCronJobQuery,
    GetCronJobQueryHandler,
    ListCronJobsQuery,
    ListCronJobsQueryHandler,
)

router = APIRouter(prefix="/cron-jobs", tags=["cron-jobs"])


@router.get("", response_model=PagedResponseDTO[CronJobListItemDTO])
async def list_cron_jobs(
    handler: Annotated[ListCronJobsQueryHandler, Depends(get_list_cron_jobs_query)],
    page_no: int = Query(default=1, ge=1, alias="pageNo"),
    page_size: int = Query(default=10, ge=1, le=100, alias="pageSize"),
) -> PagedResponseDTO[CronJobListItemDTO]:
    return await handler.handle(ListCronJobsQuery(page_no=page_no, page_size=page_size))


@router.post("", response_model=CronJobDetailsDTO, status_code=status.HTTP_201_CREATED)
async def create_cron_job(
    body: CreateCronJobRequest,
    handler: Annotated[CreateCronJobCommandHandler, Depends(get_create_cron_job_command)],
) -> CronJobDetailsDTO:
    result = await handler.handle(
        CreateCronJobCommand(
            name=body.name,
            trigger_type=body.trigger_type,
            trigger_config=body.trigger_config,
            timezone=body.timezone,
            scope_type=body.scope_type,
            project_id=body.project_id,
            endpoint_ids=tuple(body.endpoint_ids),
        )
    )
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.get("/{cron_job_id}", response_model=CronJobDetailsDTO)
async def get_cron_job(
    cron_job_id: UUID,
    handler: Annotated[GetCronJobQueryHandler, Depends(get_cron_job_query)],
) -> CronJobDetailsDTO:
    result = await handler.handle(GetCronJobQuery(cron_job_id=cron_job_id))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.put("/{cron_job_id}", response_model=CronJobDetailsDTO)
async def update_cron_job(
    cron_job_id: UUID,
    body: UpdateCronJobRequest,
    handler: Annotated[UpdateCronJobCommandHandler, Depends(get_update_cron_job_command)],
) -> CronJobDetailsDTO:
    result = await handler.handle(
        UpdateCronJobCommand(
            cron_job_id=cron_job_id,
            name=body.name,
            trigger_type=body.trigger_type,
            trigger_config=body.trigger_config,
            timezone=body.timezone,
            scope_type=body.scope_type,
            project_id=body.project_id,
            endpoint_ids=tuple(body.endpoint_ids),
        )
    )
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.post("/{cron_job_id}/enable", response_model=CronJobDetailsDTO)
async def enable_cron_job(
    cron_job_id: UUID,
    handler: Annotated[SetCronJobEnabledCommandHandler, Depends(get_set_cron_job_enabled_command)],
) -> CronJobDetailsDTO:
    result = await handler.handle(SetCronJobEnabledCommand(cron_job_id=cron_job_id, is_enabled=True))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.post("/{cron_job_id}/disable", response_model=CronJobDetailsDTO)
async def disable_cron_job(
    cron_job_id: UUID,
    handler: Annotated[SetCronJobEnabledCommandHandler, Depends(get_set_cron_job_enabled_command)],
) -> CronJobDetailsDTO:
    result = await handler.handle(SetCronJobEnabledCommand(cron_job_id=cron_job_id, is_enabled=False))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.post("/{cron_job_id}/run-now", response_model=CheckRunDetailsDTO)
async def run_cron_job_now(
    cron_job_id: UUID,
    handler: Annotated[RunChecksCommandHandler, Depends(get_run_checks_command)],
) -> CheckRunDetailsDTO:
    result = await handler.handle(RunChecksCommand(cron_job_id=cron_job_id))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.delete("/{cron_job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_cron_job(
    cron_job_id: UUID,
    handler: Annotated[DeleteCronJobCommandHandler, Depends(get_delete_cron_job_command)],
) -> None:
    result = await handler.handle(DeleteCronJobCommand(cron_job_id=cron_job_id))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
