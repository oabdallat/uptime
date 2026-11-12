from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Literal
from uuid import UUID

from src.application.commands.project.capability_inputs import apply_auth
from src.application.dto.auth.requests import AuthFields, auth_parts
from src.domain.common.auth_config import MissingAuthSecretError, merge_auth_config
from src.domain.enums.auth_type_enum import AuthTypeEnum
from src.domain.enums.endpoint_auth_mode_enum import EndpointAuthModeEnum
from src.application.dto.data_transfer.responses import (
    ImportCountsDTO,
    ImportItemSummaryDTO,
    ImportWarningDTO,
)
from src.application.dto.data_transfer.payload import (
    DataCategory,
    ExportedCronJob,
    ExportedEndpoint,
    ExportedMonitoring,
    ExportedProject,
    ExportPayload,
)
from src.domain.entities.aggregates.cron_job.cron_job import CronJob
from src.domain.entities.aggregates.cron_job.cron_job_errors import (
    InvalidCronJobScopeError,
    InvalidCronTriggerConfigError,
)
from src.domain.entities.aggregates.endpoint.endpoint import Endpoint
from src.domain.entities.aggregates.project.project import Project
from src.domain.entities.project_environment import ProjectEnvironment
from src.domain.entities.project_monitoring_profile import ProjectMonitoringProfile
from src.domain.enums.cron_job_scope_enum import CronJobScopeEnum
from src.domain.interfaces.i_data_transfer_repository import IDataTransferRepository

Outcome = Literal["created", "updated", "skipped"]
_KIND_ORDER = ("projects", "environments", "endpoints", "cron_jobs", "settings", "email_credentials")

WARNING_ENDPOINT_ENVIRONMENT_MISSING = "endpoint_environment_missing"
WARNING_ENVIRONMENT_AUTH_INVALID = "environment_auth_invalid"
WARNING_ENDPOINT_AUTH_INVALID = "endpoint_auth_invalid"
WARNING_CRON_JOB_INVALID = "cron_job_invalid"
WARNING_CRON_JOB_PROJECT_MISSING = "cron_job_project_missing"
WARNING_CRON_JOB_ENDPOINTS_MISSING = "cron_job_endpoints_missing"
WARNING_CRON_JOB_ENDPOINTS_PARTIAL = "cron_job_endpoints_partial"


class ImportConflictStrategy(str, Enum):
    SKIP = "skip"
    OVERWRITE = "overwrite"


@dataclass
class ImportOutcome:
    _tally: dict[str, dict[str, int]] = field(default_factory=dict)
    warnings: list[ImportWarningDTO] = field(default_factory=list)
    cron_jobs_changed: bool = False

    def count(self, kind: str, outcome: Outcome) -> None:
        self._tally.setdefault(kind, {"created": 0, "updated": 0, "skipped": 0})[outcome] += 1

    def warn(self, code: str, item: str) -> None:
        self.warnings.append(ImportWarningDTO(code=code, item=item))

    def to_counts(self) -> list[ImportCountsDTO]:
        return [
            ImportCountsDTO(kind=kind, **self._tally[kind]) for kind in _KIND_ORDER if kind in self._tally
        ]


class DataImporter:
    def __init__(self, repository: IDataTransferRepository) -> None:
        self._repo = repository

    # region Preview

    async def preview(self, payload: ExportPayload) -> list[ImportItemSummaryDTO]:
        items: list[ImportItemSummaryDTO] = []
        if payload.projects is not None:
            existing = {p.name for p in await self._repo.list_projects()}
            items.append(
                ImportItemSummaryDTO(
                    category=DataCategory.PROJECTS,
                    count=len(payload.projects),
                    detail_count=sum(len(p.endpoints) for p in payload.projects),
                    existing_count=sum(1 for p in payload.projects if p.name in existing),
                )
            )
        if payload.cron_jobs is not None:
            existing = {c.name for c in await self._repo.list_cron_jobs()}
            items.append(
                ImportItemSummaryDTO(
                    category=DataCategory.CRON_JOBS,
                    count=len(payload.cron_jobs),
                    detail_count=0,
                    existing_count=sum(1 for c in payload.cron_jobs if c.name in existing),
                )
            )
        for category in (DataCategory.SETTINGS, DataCategory.EMAIL_CREDENTIALS):
            if payload.has(category):
                items.append(
                    ImportItemSummaryDTO(category=category, count=1, detail_count=0, existing_count=0)
                )
        return items

    # endregion Preview

    # region Apply

    async def apply(
        self,
        payload: ExportPayload,
        categories: set[DataCategory],
        strategy: ImportConflictStrategy,
    ) -> ImportOutcome:
        outcome = ImportOutcome()
        overwrite = strategy is ImportConflictStrategy.OVERWRITE

        all_projects = await self._repo.list_projects(include_deleted=True)
        project_by_name = {p.name: p for p in all_projects}
        project_by_ref = {str(p.id): p for p in all_projects if not p.is_deleted}
        endpoint_by_ref = {str(e.id): e for e in await self._repo.list_endpoints()}

        if DataCategory.PROJECTS in categories and payload.projects:
            await self._apply_projects(
                payload.projects, overwrite, outcome, project_by_name, project_by_ref, endpoint_by_ref
            )
        if DataCategory.CRON_JOBS in categories and payload.cron_jobs:
            await self._apply_cron_jobs(
                payload.cron_jobs, overwrite, outcome, project_by_ref, endpoint_by_ref
            )
        return outcome

    # endregion Apply

    # region Projects

    async def _apply_projects(
        self,
        exported_projects: list[ExportedProject],
        overwrite: bool,
        outcome: ImportOutcome,
        project_by_name: dict[str, Project],
        project_by_ref: dict[str, Project],
        endpoint_by_ref: dict[str, Endpoint],
    ) -> None:
        # Pass 1 — projects and environments.
        resolved: list[tuple[ExportedProject, Project, bool]] = []
        for exported in exported_projects:
            project, replace = self._merge_project(exported, overwrite, outcome, project_by_name)
            project_by_ref[exported.ref] = project
            resolved.append((exported, project, replace))
        await self._repo.flush()

        # Pass 2 — endpoints.
        existing_endpoints: dict[tuple[UUID, UUID, str], list[Endpoint]] = defaultdict(list)
        for endpoint in endpoint_by_ref.values():
            existing_endpoints[(endpoint.project_id, endpoint.environment_id, endpoint.name)].append(endpoint)

        for exported, project, replace in resolved:
            environments = {e.name: e for e in (project.monitoring.environments if project.monitoring else [])}
            for exported_endpoint in exported.endpoints:
                environment = environments.get(exported_endpoint.environment)
                if environment is None:
                    outcome.warn(WARNING_ENDPOINT_ENVIRONMENT_MISSING, f"{project.name} / {exported_endpoint.name}")
                    continue
                endpoint = self._merge_endpoint(
                    exported_endpoint, project, environment, replace, outcome, existing_endpoints
                )
                endpoint_by_ref[exported_endpoint.ref] = endpoint
        await self._repo.flush()

    def _merge_project(
        self,
        exported: ExportedProject,
        overwrite: bool,
        outcome: ImportOutcome,
        project_by_name: dict[str, Project],
    ) -> tuple[Project, bool]:
        """Returns the project and whether its existing children should be overwritten."""
        existing = project_by_name.get(exported.name)

        if existing is None:
            project = Project.create(
                name=exported.name, description=exported.description,
                icon=exported.icon, color=exported.color,
            )
            if not exported.is_active:
                project.deactivate()
            self._repo.add(project)
            project_by_name[exported.name] = project
            outcome.count("projects", "created")
            self._merge_environments(project, exported.monitoring, False, outcome)
            return project, False

        # A soft-deleted project still owns its (unique) name — bring it back.
        revived = existing.is_deleted
        if revived:
            existing.restore()
        replace = overwrite or revived
        if replace:
            existing.update_details(
                name=exported.name, description=exported.description,
                icon=exported.icon, color=exported.color,
            )
            if exported.is_active:
                existing.activate()
            else:
                existing.deactivate()
        outcome.count("projects", "created" if revived else "updated" if replace else "skipped")
        self._merge_environments(existing, exported.monitoring, replace, outcome)
        return existing, replace

    def _merge_environments(
        self,
        project: Project,
        monitoring: ExportedMonitoring | None,
        replace: bool,
        outcome: ImportOutcome,
    ) -> None:
        if monitoring is None:
            return
        profile = project.monitoring
        if profile is None:
            profile = ProjectMonitoringProfile.create()
            project.enable_monitoring(profile)

        by_name = {e.name: e for e in profile.environments}
        for exported in monitoring.environments:
            existing = by_name.get(exported.name)
            if existing is None:
                # Never let an *added* environment steal the default from one that's already there.
                takes_default = exported.is_default and not any(e.is_default for e in profile.environments)
                environment = ProjectEnvironment.create(
                    name=exported.name, base_url=exported.base_url,
                    is_default=takes_default, sort_order=exported.sort_order,
                )
                self._apply_environment_auth(project, environment, exported.auth, outcome)
                profile.add_environment(environment)
                outcome.count("environments", "created")
            elif replace:
                profile.update_environment(
                    existing.id, name=exported.name, base_url=exported.base_url,
                    is_default=exported.is_default, sort_order=exported.sort_order,
                )
                self._apply_environment_auth(project, existing, exported.auth, outcome)
                outcome.count("environments", "updated")
            else:
                outcome.count("environments", "skipped")

    def _apply_environment_auth(
        self, project: Project, environment: ProjectEnvironment, auth: AuthFields, outcome: ImportOutcome
    ) -> None:
        if apply_auth(environment, auth) is not None:
            outcome.warn(WARNING_ENVIRONMENT_AUTH_INVALID, f"{project.name} / {environment.name}")

    def _endpoint_auth(
        self,
        exported: ExportedEndpoint,
        project: Project,
        outcome: ImportOutcome,
        existing: Endpoint | None = None,
    ) -> dict[str, Any]:
        auth_type, auth_config = auth_parts(exported.auth)
        old_type, old_config = (
            (existing.auth_type, existing.auth_config) if existing is not None else (AuthTypeEnum.NONE, {})
        )
        try:
            merge_auth_config(old_type, old_config, auth_type, auth_config)
        except MissingAuthSecretError:
            outcome.warn(WARNING_ENDPOINT_AUTH_INVALID, f"{project.name} / {exported.name}")
            return {"auth_mode": EndpointAuthModeEnum.NONE, "auth_type": AuthTypeEnum.NONE, "auth_config": {}}
        return {"auth_mode": exported.auth_mode, "auth_type": auth_type, "auth_config": auth_config}

    def _merge_endpoint(
        self,
        exported: ExportedEndpoint,
        project: Project,
        environment: ProjectEnvironment,
        replace: bool,
        outcome: ImportOutcome,
        existing_endpoints: dict[tuple[UUID, UUID, str], list[Endpoint]],
    ) -> Endpoint:
        candidates = existing_endpoints.get((project.id, environment.id, exported.name))
        existing = candidates.pop(0) if candidates else None
        if existing is None:
            endpoint = Endpoint.create(
                project_id=project.id, environment_id=environment.id, name=exported.name,
                method=exported.method, path=exported.path,
                base_url_override=exported.base_url_override, headers=exported.headers,
                query_params=exported.query_params, body=exported.body,
                disabled_headers=exported.disabled_headers,
                disabled_query_params=exported.disabled_query_params,
                encrypt_request_data=exported.encrypt_request_data, **self._endpoint_auth(exported, project, outcome),
                timeout_seconds=exported.timeout_seconds, verify_ssl=exported.verify_ssl,
                expected_status=exported.expected_status, match_mode=exported.match_mode,
                expected_response=exported.expected_response,
            )
            if not exported.is_active:
                endpoint.deactivate()
            self._repo.add(endpoint)
            outcome.count("endpoints", "created")
            return endpoint

        if replace:
            # A file that points the endpoint at another host must bring its own secret: the stored
            # one would otherwise be sent to that host.
            moved = exported.base_url_override != existing.base_url_override
            existing.update_details(
                name=exported.name, method=exported.method, path=exported.path,
                base_url_override=exported.base_url_override,
                headers=exported.headers, query_params=exported.query_params, body=exported.body,
                disabled_headers=exported.disabled_headers,
                disabled_query_params=exported.disabled_query_params,
                encrypt_request_data=exported.encrypt_request_data, **self._endpoint_auth(exported, project, outcome, None if moved else existing),
                timeout_seconds=exported.timeout_seconds, verify_ssl=exported.verify_ssl,
                expected_status=exported.expected_status, match_mode=exported.match_mode,
                expected_response=exported.expected_response,
            )
            if exported.is_active:
                existing.activate()
            else:
                existing.deactivate()
            outcome.count("endpoints", "updated")
        else:
            outcome.count("endpoints", "skipped")
        return existing

    # endregion Projects

    # region Cron jobs

    async def _apply_cron_jobs(
        self,
        exported_jobs: list[ExportedCronJob],
        overwrite: bool,
        outcome: ImportOutcome,
        project_by_ref: dict[str, Project],
        endpoint_by_ref: dict[str, Endpoint],
    ) -> None:
        existing_by_name: dict[str, list[CronJob]] = defaultdict(list)
        for cron_job in await self._repo.list_cron_jobs():
            existing_by_name[cron_job.name].append(cron_job)

        for exported in exported_jobs:
            project_id: UUID | None = None
            endpoints: list[Endpoint] = []

            if exported.scope_type == CronJobScopeEnum.PROJECT:
                project = project_by_ref.get(exported.project_ref or "")
                if project is None:
                    outcome.warn(WARNING_CRON_JOB_PROJECT_MISSING, exported.name)
                    outcome.count("cron_jobs", "skipped")
                    continue
                project_id = project.id
            elif exported.scope_type == CronJobScopeEnum.ENDPOINTS:
                endpoints = [endpoint_by_ref[r] for r in exported.endpoint_refs if r in endpoint_by_ref]
                if not endpoints:
                    outcome.warn(WARNING_CRON_JOB_ENDPOINTS_MISSING, exported.name)
                    outcome.count("cron_jobs", "skipped")
                    continue
                if len(endpoints) < len(exported.endpoint_refs):
                    outcome.warn(WARNING_CRON_JOB_ENDPOINTS_PARTIAL, exported.name)

            candidates = existing_by_name.get(exported.name)
            existing = candidates.pop(0) if candidates else None

            try:
                if existing is None:
                    cron_job = CronJob.create(
                        name=exported.name, trigger_type=exported.trigger_type,
                        trigger_config=exported.trigger_config, timezone=exported.timezone,
                        scope_type=exported.scope_type, project_id=project_id, endpoints=endpoints,
                    )
                    if not exported.is_enabled:
                        cron_job.disable()
                    self._repo.add(cron_job)
                    outcome.count("cron_jobs", "created")
                elif overwrite:
                    existing.update_schedule(
                        name=exported.name, trigger_type=exported.trigger_type,
                        trigger_config=exported.trigger_config, timezone=exported.timezone,
                    )
                    existing.update_scope(
                        scope_type=exported.scope_type, project_id=project_id, endpoints=endpoints
                    )
                    if exported.is_enabled:
                        existing.enable()
                    else:
                        existing.disable()
                    outcome.count("cron_jobs", "updated")
                else:
                    outcome.count("cron_jobs", "skipped")
                    continue
            except (InvalidCronTriggerConfigError, InvalidCronJobScopeError):
                outcome.warn(WARNING_CRON_JOB_INVALID, exported.name)
                outcome.count("cron_jobs", "skipped")
                continue
            outcome.cron_jobs_changed = True

    # endregion Cron jobs
