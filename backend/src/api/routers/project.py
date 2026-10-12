from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.api.dependencies import (
    get_create_project_command,
    get_delete_project_command,
    get_list_projects_query,
    get_project_query,
    get_update_project_command,
)
from src.application.dto.project.requests import CreateProjectRequest, UpdateProjectRequest
from src.api.routers.project_monitoring import to_token_request_input
from src.application.commands.project import (
    CreateProjectCommand,
    CreateProjectCommandHandler,
    DeleteProjectCommand,
    DeleteProjectCommandHandler,
    EnvironmentInput,
    MonitoringInput,
    UpdateProjectCommand,
    UpdateProjectCommandHandler,
)
from src.application.common.failure import Failure
from src.application.dto.paged_response_dto import PagedResponseDTO
from src.application.dto.project.responses import ProjectDetailsDTO, ProjectListItemDTO
from src.application.queries.project import (
    GetProjectQuery,
    GetProjectQueryHandler,
    ListProjectsQuery,
    ListProjectsQueryHandler,
)
from src.domain.interfaces.i_project_repository import ProjectCapability

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=PagedResponseDTO[ProjectListItemDTO])
async def list_projects(
    handler: Annotated[ListProjectsQueryHandler, Depends(get_list_projects_query)],
    page_no: int = Query(default=1, ge=1, alias="pageNo"),
    page_size: int = Query(default=10, ge=1, le=100, alias="pageSize"),
    capability: ProjectCapability | None = Query(default=None),
) -> PagedResponseDTO[ProjectListItemDTO]:
    return await handler.handle(
        ListProjectsQuery(page_no=page_no, page_size=page_size, capability=capability)
    )


@router.post("", response_model=ProjectDetailsDTO, status_code=status.HTTP_201_CREATED)
async def create_project(
    body: CreateProjectRequest,
    handler: Annotated[CreateProjectCommandHandler, Depends(get_create_project_command)],
) -> ProjectDetailsDTO:
    result = await handler.handle(
        CreateProjectCommand(
            name=body.name,
            description=body.description,
            icon=body.icon,
            color=body.color,
            monitoring=(
                MonitoringInput(
                    environments=tuple(
                        EnvironmentInput(
                            name=e.name, base_url=e.base_url,
                            is_default=e.is_default, sort_order=e.sort_order,
                            token_request=to_token_request_input(e.token_request),
                        )
                        for e in body.monitoring.environments
                    ),
                )
                if body.monitoring is not None
                else None
            ),
        )
    )
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.get("/{project_id}", response_model=ProjectDetailsDTO)
async def get_project(
    project_id: UUID,
    handler: Annotated[GetProjectQueryHandler, Depends(get_project_query)],
) -> ProjectDetailsDTO:
    result = await handler.handle(GetProjectQuery(project_id=project_id))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.put("/{project_id}", response_model=ProjectDetailsDTO)
async def update_project(
    project_id: UUID,
    body: UpdateProjectRequest,
    handler: Annotated[UpdateProjectCommandHandler, Depends(get_update_project_command)],
) -> ProjectDetailsDTO:
    result = await handler.handle(
        UpdateProjectCommand(
            project_id=project_id,
            name=body.name,
            description=body.description,
            icon=body.icon,
            color=body.color,
            is_active=body.is_active,
        )
    )
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: UUID,
    handler: Annotated[DeleteProjectCommandHandler, Depends(get_delete_project_command)],
) -> None:
    result = await handler.handle(DeleteProjectCommand(project_id=project_id))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
