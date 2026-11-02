from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.api.dependencies import (
    get_create_endpoint_command,
    get_delete_endpoint_command,
    get_endpoint_query,
    get_list_endpoint_check_history_query,
    get_list_endpoints_query,
    get_run_checks_command,
    get_update_endpoint_command,
)
from src.application.dto.endpoint.requests import CreateEndpointRequest, UpdateEndpointRequest
from src.application.commands.check_run import RunChecksCommand, RunChecksCommandHandler
from src.application.commands.endpoint import (
    CreateEndpointCommand,
    CreateEndpointCommandHandler,
    DeleteEndpointCommand,
    DeleteEndpointCommandHandler,
    UpdateEndpointCommand,
    UpdateEndpointCommandHandler,
)
from src.application.common.failure import Failure
from src.application.dto.check_run.responses import CheckRunDetailsDTO, EndpointCheckResultDTO
from src.application.dto.endpoint.responses import EndpointDetailsDTO, EndpointListItemDTO
from src.application.dto.paged_response_dto import PagedResponseDTO
from src.application.queries.endpoint import (
    GetEndpointQuery,
    GetEndpointQueryHandler,
    ListEndpointCheckHistoryQuery,
    ListEndpointCheckHistoryQueryHandler,
    ListEndpointsQuery,
    ListEndpointsQueryHandler,
)

router = APIRouter(prefix="/endpoints", tags=["endpoints"])


@router.get("", response_model=PagedResponseDTO[EndpointListItemDTO])
async def list_endpoints(
    handler: Annotated[ListEndpointsQueryHandler, Depends(get_list_endpoints_query)],
    page_no: int = Query(default=1, ge=1, alias="pageNo"),
    page_size: int = Query(default=10, ge=1, le=100, alias="pageSize"),
    project_id: UUID | None = Query(default=None, alias="projectId"),
) -> PagedResponseDTO[EndpointListItemDTO]:
    return await handler.handle(
        ListEndpointsQuery(page_no=page_no, page_size=page_size, project_id=project_id)
    )


@router.post("", response_model=EndpointDetailsDTO, status_code=status.HTTP_201_CREATED)
async def create_endpoint(
    body: CreateEndpointRequest,
    handler: Annotated[CreateEndpointCommandHandler, Depends(get_create_endpoint_command)],
) -> EndpointDetailsDTO:
    result = await handler.handle(
        CreateEndpointCommand(
            project_id=body.project_id,
            environment_id=body.environment_id,
            name=body.name,
            method=body.method,
            path=body.path,
            base_url_override=body.base_url_override,
            headers=body.headers,
            query_params=body.query_params,
            disabled_headers=body.disabled_headers,
            disabled_query_params=body.disabled_query_params,
            body=body.body,
            encrypt_request_data=body.encrypt_request_data,
            auth_mode=body.auth_mode,
            auth=body.auth,
            timeout_seconds=body.timeout_seconds,
            verify_ssl=body.verify_ssl,
            expected_status=body.expected_status,
            match_mode=body.match_mode,
            expected_response=body.expected_response,
        )
    )
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.get("/{endpoint_id}", response_model=EndpointDetailsDTO)
async def get_endpoint(
    endpoint_id: UUID,
    handler: Annotated[GetEndpointQueryHandler, Depends(get_endpoint_query)],
) -> EndpointDetailsDTO:
    result = await handler.handle(GetEndpointQuery(endpoint_id=endpoint_id))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.put("/{endpoint_id}", response_model=EndpointDetailsDTO)
async def update_endpoint(
    endpoint_id: UUID,
    body: UpdateEndpointRequest,
    handler: Annotated[UpdateEndpointCommandHandler, Depends(get_update_endpoint_command)],
) -> EndpointDetailsDTO:
    result = await handler.handle(
        UpdateEndpointCommand(
            endpoint_id=endpoint_id,
            name=body.name,
            method=body.method,
            path=body.path,
            base_url_override=body.base_url_override,
            headers=body.headers,
            query_params=body.query_params,
            disabled_headers=body.disabled_headers,
            disabled_query_params=body.disabled_query_params,
            body=body.body,
            encrypt_request_data=body.encrypt_request_data,
            auth_mode=body.auth_mode,
            auth=body.auth,
            timeout_seconds=body.timeout_seconds,
            verify_ssl=body.verify_ssl,
            expected_status=body.expected_status,
            match_mode=body.match_mode,
            expected_response=body.expected_response,
            is_active=body.is_active,
        )
    )
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.post("/{endpoint_id}/test-now", response_model=CheckRunDetailsDTO)
async def test_endpoint_now(
    endpoint_id: UUID,
    handler: Annotated[RunChecksCommandHandler, Depends(get_run_checks_command)],
) -> CheckRunDetailsDTO:
    result = await handler.handle(RunChecksCommand(cron_job_id=None, endpoint_ids=(endpoint_id,)))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.get("/{endpoint_id}/history", response_model=list[EndpointCheckResultDTO])
async def get_endpoint_check_history(
    endpoint_id: UUID,
    handler: Annotated[
        ListEndpointCheckHistoryQueryHandler, Depends(get_list_endpoint_check_history_query)
    ],
    limit: int = Query(default=20, ge=1, le=100),
) -> list[EndpointCheckResultDTO]:
    result = await handler.handle(ListEndpointCheckHistoryQuery(endpoint_id=endpoint_id, limit=limit))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.delete("/{endpoint_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_endpoint(
    endpoint_id: UUID,
    handler: Annotated[DeleteEndpointCommandHandler, Depends(get_delete_endpoint_command)],
) -> None:
    result = await handler.handle(DeleteEndpointCommand(endpoint_id=endpoint_id))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
