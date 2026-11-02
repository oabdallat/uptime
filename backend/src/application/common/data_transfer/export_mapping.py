from __future__ import annotations

from src.application.common.auth_mapping import to_auth_fields
from src.application.common.app_configurations import (
    EmailProviderSettings,
    MonitoringSettings,
    NotificationSettings,
)
from src.application.dto.data_transfer.payload import (
    ExportedCronJob,
    ExportedEmailCredentials,
    ExportedEndpoint,
    ExportedEnvironment,
    ExportedMonitoring,
    ExportedProject,
    ExportedSettings,
)
from src.domain.entities.aggregates.cron_job.cron_job import CronJob
from src.domain.entities.aggregates.endpoint.endpoint import Endpoint
from src.domain.entities.aggregates.project.project import Project
from src.domain.entities.project_environment import ProjectEnvironment
from src.domain.enums.endpoint_auth_mode_enum import EndpointAuthModeEnum


def to_exported_project(
    project: Project, endpoints: list[Endpoint], *, include_secrets: bool
) -> ExportedProject:
    environments = sorted(
        project.monitoring.environments if project.monitoring else [], key=lambda e: e.sort_order
    )
    environment_names = {e.id: e.name for e in environments}
    return ExportedProject(
        ref=str(project.id),
        name=project.name,
        description=project.description,
        icon=project.icon,
        color=project.color,
        is_active=project.is_active,
        monitoring=(
            ExportedMonitoring(
                environments=[_to_exported_environment(e, include_secrets) for e in environments]
            )
            if project.monitoring is not None
            else None
        ),
        endpoints=[
            _to_exported_endpoint(e, environment_names[e.environment_id], include_secrets)
            for e in sorted(endpoints, key=lambda e: (environment_names.get(e.environment_id, ""), e.name))
            if e.environment_id in environment_names
        ],
    )


def _to_exported_environment(
    environment: ProjectEnvironment, include_secrets: bool
) -> ExportedEnvironment:
    return ExportedEnvironment(
        name=environment.name,
        base_url=environment.base_url,
        is_default=environment.is_default,
        sort_order=environment.sort_order,
        auth=to_auth_fields(environment, include_secrets=include_secrets),
    )


def _to_exported_endpoint(
    endpoint: Endpoint, environment_name: str, include_secrets: bool
) -> ExportedEndpoint:
    return ExportedEndpoint(
        ref=str(endpoint.id),
        environment=environment_name,
        name=endpoint.name,
        method=endpoint.method,
        path=endpoint.path,
        base_url_override=endpoint.base_url_override,
        headers=_str_map(endpoint.headers),
        query_params=_str_map(endpoint.query_params),
        disabled_headers=_str_map(endpoint.disabled_headers),
        disabled_query_params=_str_map(endpoint.disabled_query_params),
        body=endpoint.body,
        encrypt_request_data=endpoint.encrypt_request_data,
        auth_mode=endpoint.auth_mode,
        auth=(
            to_auth_fields(endpoint, include_secrets=include_secrets)
            if endpoint.auth_mode is EndpointAuthModeEnum.CUSTOM
            else None
        ),
        timeout_seconds=endpoint.timeout_seconds,
        verify_ssl=endpoint.verify_ssl,
        expected_status=endpoint.expected_status,
        match_mode=endpoint.match_mode,
        expected_response=endpoint.expected_response,
        is_active=endpoint.is_active,
    )


def to_exported_cron_job(cron_job: CronJob) -> ExportedCronJob:
    return ExportedCronJob(
        name=cron_job.name,
        trigger_type=cron_job.trigger_type,
        trigger_config=cron_job.trigger_config,
        timezone=cron_job.timezone,
        scope_type=cron_job.scope_type,
        project_ref=str(cron_job.project_id) if cron_job.project_id else None,
        endpoint_refs=[str(e.id) for e in cron_job.endpoints],
        is_enabled=cron_job.is_enabled,
    )


def to_exported_settings(
    monitoring: MonitoringSettings, notifications: NotificationSettings
) -> ExportedSettings:
    return ExportedSettings(
        os_enabled=notifications.os_enabled,
        email_enabled=notifications.email_enabled,
        email_recipients=list(notifications.email_recipients),
        renotify_after_hours=notifications.renotify_after_hours,
        check_run_retention_days=monitoring.check_run_retention_days,
        default_endpoint_timeout_seconds=monitoring.default_endpoint_timeout_seconds,
    )


def to_exported_email_credentials(email: EmailProviderSettings) -> ExportedEmailCredentials | None:
    if not email.has_credentials:
        return None
    return ExportedEmailCredentials(
        smtp_host=email.smtp_host,
        smtp_port=email.smtp_port,
        smtp_security=email.smtp_security,
        smtp_username=email.smtp_username,
        smtp_password=email.smtp_password,
        sender_email=email.sender_email,
    )


def _str_map(values: dict) -> dict[str, str]:
    return {str(k): str(v) for k, v in (values or {}).items()}
