from __future__ import annotations

from src.application.dto.project.responses import (
    ProjectDetailsDTO,
    ProjectEnvironmentDTO,
    ProjectListItemDTO,
    ProjectMonitoringProfileDTO,
)
from src.domain.entities.aggregates.project.project import Project
from src.domain.entities.project_environment import ProjectEnvironment
from src.domain.entities.project_monitoring_profile import ProjectMonitoringProfile


def to_project_environment_dto(environment: ProjectEnvironment) -> ProjectEnvironmentDTO:
    login, refresh = environment.token_request, environment.refresh_request
    return ProjectEnvironmentDTO(
        id=environment.id, name=environment.name, base_url=environment.base_url,
        is_default=environment.is_default, sort_order=environment.sort_order,
        has_token_request=environment.has_token_request,
        token_request_method=login.method if login else None,
        token_request_path=login.path if login else None,
        token_request_headers=login.headers if login else {},
        token_request_query_params=login.query_params if login else {},
        token_request_body=login.body if login else None,
        token_access_field=environment.token_access_field,
        token_refresh_field=environment.token_refresh_field,
        has_refresh_request=environment.has_refresh_request,
        refresh_request_method=refresh.method if refresh else None,
        refresh_request_path=refresh.path if refresh else None,
        refresh_request_headers=refresh.headers if refresh else {},
        refresh_request_query_params=refresh.query_params if refresh else {},
        refresh_request_body=refresh.body if refresh else None,
        has_cached_token=environment.cached_access_token_encrypted is not None,
    )


def to_project_monitoring_profile_dto(
    monitoring: ProjectMonitoringProfile,
) -> ProjectMonitoringProfileDTO:
    return ProjectMonitoringProfileDTO(
        environments=[to_project_environment_dto(e) for e in monitoring.environments],
    )


def to_project_details_dto(project: Project) -> ProjectDetailsDTO:
    return ProjectDetailsDTO(
        id=project.id,
        name=project.name,
        description=project.description,
        icon=project.icon,
        color=project.color,
        is_active=project.is_active,
        monitoring=(
            to_project_monitoring_profile_dto(project.monitoring)
            if project.monitoring is not None
            else None
        ),
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


def to_project_list_item_dto(project: Project, *, endpoint_count: int) -> ProjectListItemDTO:
    return ProjectListItemDTO(
        id=project.id,
        name=project.name,
        description=project.description,
        icon=project.icon,
        color=project.color,
        is_active=project.is_active,
        has_monitoring=project.has_monitoring,
        endpoint_count=endpoint_count,
        created_at=project.created_at,
    )
