from __future__ import annotations

from src.application.common.auth_mapping import to_auth_dto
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
    return ProjectEnvironmentDTO(
        id=environment.id, name=environment.name, base_url=environment.base_url,
        is_default=environment.is_default, sort_order=environment.sort_order,
        auth=to_auth_dto(environment),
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
