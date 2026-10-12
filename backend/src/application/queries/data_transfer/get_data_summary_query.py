from __future__ import annotations

from dataclasses import dataclass

from src.application.common.app_configurations import EmailProviderSettings
from src.application.dto.data_transfer.responses import DataSummaryDTO
from src.application.interfaces.i_app_configuration_service import IAppConfigurationService
from src.domain.interfaces.i_data_transfer_repository import IDataTransferRepository


@dataclass(frozen=True)
class GetDataSummaryQuery:
    pass


class GetDataSummaryQueryHandler:
    def __init__(
        self,
        repository: IDataTransferRepository,
        app_configuration_service: IAppConfigurationService,
    ) -> None:
        self._repo = repository
        self._app_configurations = app_configuration_service

    async def handle(self, _: GetDataSummaryQuery) -> DataSummaryDTO:
        projects = await self._repo.list_projects()
        project_ids = {p.id for p in projects}
        endpoints = [e for e in await self._repo.list_endpoints() if e.project_id in project_ids]
        cron_jobs = await self._repo.list_cron_jobs()
        email = await self._app_configurations.get_settings(EmailProviderSettings)
        return DataSummaryDTO(
            projects=len(projects),
            environments=sum(len(p.monitoring.environments) for p in projects if p.monitoring),
            endpoints=len(endpoints),
            cron_jobs=len(cron_jobs),
            has_email_credentials=email.has_credentials,
        )
