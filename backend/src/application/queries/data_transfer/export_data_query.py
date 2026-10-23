from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from src.application.common.app_configurations import (
    EmailProviderSettings,
    MonitoringSettings,
    NotificationSettings,
)
from src.application.common.data_transfer.envelope import DataFileCodec
from src.application.common.data_transfer.export_mapping import (
    to_exported_cron_job,
    to_exported_email_credentials,
    to_exported_project,
    to_exported_settings,
)
from src.application.common.failure import Failure
from src.application.dto.data_transfer.responses import ExportFileDTO
from src.application.dto.data_transfer.payload import DataCategory, ExportPayload
from src.application.interfaces.i_app_configuration_service import IAppConfigurationService
from src.domain.entities.aggregates.endpoint.endpoint import Endpoint
from src.domain.interfaces.i_data_transfer_repository import IDataTransferRepository
from src.i18n.keys import Keys


@dataclass(frozen=True)
class ExportDataQuery:
    categories: frozenset[DataCategory]
    password: str | None = None  # `None` -> plain file; otherwise AES-256-GCM encrypted


class ExportDataQueryHandler:
    def __init__(
        self,
        repository: IDataTransferRepository,
        app_configuration_service: IAppConfigurationService,
        codec: DataFileCodec,
    ) -> None:
        self._repo = repository
        self._app_configurations = app_configuration_service
        self._codec = codec

    async def handle(self, query: ExportDataQuery) -> ExportFileDTO | Failure:
        if not query.categories:
            return Failure(Keys.data_transfer.nothing_selected)
        if DataCategory.EMAIL_CREDENTIALS in query.categories and not query.password:
            return Failure(Keys.data_transfer.credentials_require_password)

        payload = ExportPayload()

        if DataCategory.PROJECTS in query.categories:
            projects = await self._repo.list_projects()
            endpoints_by_project: dict[UUID, list[Endpoint]] = defaultdict(list)
            for endpoint in await self._repo.list_endpoints():
                endpoints_by_project[endpoint.project_id].append(endpoint)

            payload.projects = [
                to_exported_project(
                    p, endpoints_by_project[p.id], include_secrets=query.password is not None
                )
                for p in projects
            ]

        if DataCategory.CRON_JOBS in query.categories:
            payload.cron_jobs = [to_exported_cron_job(c) for c in await self._repo.list_cron_jobs()]

        if DataCategory.SETTINGS in query.categories:
            payload.settings = to_exported_settings(
                await self._app_configurations.get_settings(MonitoringSettings),
                await self._app_configurations.get_settings(NotificationSettings),
            )

        if DataCategory.EMAIL_CREDENTIALS in query.categories:
            payload.email_credentials = to_exported_email_credentials(
                await self._app_configurations.get_settings(EmailProviderSettings)
            )

        content = await self._codec.encode(payload, query.password)
        return ExportFileDTO(
            filename=f"uptime-export-{datetime.now():%Y%m%d-%H%M%S}.uptime",
            content=content,
            encrypted=query.password is not None,
        )
