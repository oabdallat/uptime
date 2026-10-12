from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status

from src.api.common import unwrap_result
from src.api.dependencies import (
    get_add_project_environment_command,
    get_disable_monitoring_command,
    get_enable_monitoring_command,
    get_remove_project_environment_command,
    get_update_project_environment_command,
)
from src.application.dto.project.requests import (
    AddProjectEnvironmentRequest,
    EnableMonitoringRequest,
    RefreshRequestFields,
    TokenRequestFields,
    UpdateProjectEnvironmentRequest,
)
from src.application.commands.project import (
    AddProjectEnvironmentCommand,
    AddProjectEnvironmentCommandHandler,
    DisableMonitoringCommand,
    DisableMonitoringCommandHandler,
    EnableMonitoringCommand,
    EnableMonitoringCommandHandler,
    EnvironmentInput,
    MonitoringInput,
    RefreshRequestInput,
    RemoveProjectEnvironmentCommand,
    RemoveProjectEnvironmentCommandHandler,
    TokenRequestInput,
    UpdateProjectEnvironmentCommand,
    UpdateProjectEnvironmentCommandHandler,
)
from src.application.dto.project.responses import ProjectEnvironmentDTO, ProjectMonitoringProfileDTO

router = APIRouter(prefix="/projects", tags=["projects"])


def to_refresh_request_input(fields: RefreshRequestFields | None) -> RefreshRequestInput | None:
    if fields is None:
        return None
    return RefreshRequestInput(
        method=fields.method,
        path=fields.path,
        headers=fields.headers,
        query_params=fields.query_params,
        body=fields.body,
    )


def to_token_request_input(fields: TokenRequestFields | None) -> TokenRequestInput | None:
    if fields is None:
        return None
    return TokenRequestInput(
        method=fields.method,
        path=fields.path,
        headers=fields.headers,
        query_params=fields.query_params,
        body=fields.body,
        access_field=fields.access_field,
        refresh_field=fields.refresh_field,
        refresh_request=to_refresh_request_input(fields.refresh_request),
    )


# region Capability

@router.post(
    "/{project_id}/monitoring",
    response_model=ProjectMonitoringProfileDTO,
    status_code=status.HTTP_201_CREATED,
)
async def enable_monitoring(
    project_id: UUID,
    body: EnableMonitoringRequest,
    handler: Annotated[EnableMonitoringCommandHandler, Depends(get_enable_monitoring_command)],
) -> ProjectMonitoringProfileDTO:
    return unwrap_result(
        await handler.handle(
            EnableMonitoringCommand(
                project_id=project_id,
                monitoring=MonitoringInput(
                    environments=tuple(
                        EnvironmentInput(
                            name=e.name, base_url=e.base_url,
                            is_default=e.is_default, sort_order=e.sort_order,
                            token_request=to_token_request_input(e.token_request),
                        )
                        for e in body.environments
                    ),
                ),
            )
        )
    )


@router.delete("/{project_id}/monitoring", status_code=status.HTTP_204_NO_CONTENT)
async def disable_monitoring(
    project_id: UUID,
    handler: Annotated[DisableMonitoringCommandHandler, Depends(get_disable_monitoring_command)],
) -> None:
    unwrap_result(await handler.handle(DisableMonitoringCommand(project_id=project_id)))

# endregion Capability


# region Environments

@router.post(
    "/{project_id}/monitoring/environments",
    response_model=ProjectEnvironmentDTO,
    status_code=status.HTTP_201_CREATED,
)
async def add_project_environment(
    project_id: UUID,
    body: AddProjectEnvironmentRequest,
    handler: Annotated[
        AddProjectEnvironmentCommandHandler, Depends(get_add_project_environment_command)
    ],
) -> ProjectEnvironmentDTO:
    return unwrap_result(
        await handler.handle(
            AddProjectEnvironmentCommand(
                project_id=project_id, name=body.name, base_url=body.base_url,
                is_default=body.is_default, sort_order=body.sort_order,
                token_request=to_token_request_input(body.token_request),
            )
        )
    )


@router.put(
    "/{project_id}/monitoring/environments/{environment_id}",
    response_model=ProjectEnvironmentDTO,
)
async def update_project_environment(
    project_id: UUID,
    environment_id: UUID,
    body: UpdateProjectEnvironmentRequest,
    handler: Annotated[
        UpdateProjectEnvironmentCommandHandler, Depends(get_update_project_environment_command)
    ],
) -> ProjectEnvironmentDTO:
    return unwrap_result(
        await handler.handle(
            UpdateProjectEnvironmentCommand(
                project_id=project_id, environment_id=environment_id, name=body.name,
                base_url=body.base_url, is_default=body.is_default, sort_order=body.sort_order,
                token_request=to_token_request_input(body.token_request),
            )
        )
    )


@router.delete(
    "/{project_id}/monitoring/environments/{environment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_project_environment(
    project_id: UUID,
    environment_id: UUID,
    handler: Annotated[
        RemoveProjectEnvironmentCommandHandler, Depends(get_remove_project_environment_command)
    ],
) -> None:
    unwrap_result(
        await handler.handle(
            RemoveProjectEnvironmentCommand(
                project_id=project_id, environment_id=environment_id
            )
        )
    )

# endregion Environments
