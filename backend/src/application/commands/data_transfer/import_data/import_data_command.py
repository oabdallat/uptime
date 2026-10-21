from __future__ import annotations

from dataclasses import dataclass

from src.application.common.app_configurations import (
    EmailProviderSettings,
    MonitoringSettings,
    NotificationSettings,
)
from src.application.common.data_transfer.envelope import DataFileCodec
from src.application.common.data_transfer.importer import DataImporter, ImportConflictStrategy
from src.application.common.failure import Failure
from src.application.dto.data_transfer.responses import ImportCountsDTO, ImportResultDTO
from src.application.dto.data_transfer.payload import (
    DataCategory,
    ExportedEmailCredentials,
    ExportedSettings,
)
from src.application.interfaces.i_app_configuration_service import IAppConfigurationService
from src.application.interfaces.i_scheduler_service import ISchedulerService
from src.domain.interfaces.i_data_transfer_repository import IDataTransferRepository
from src.i18n.keys import Keys


@dataclass(frozen=True)
class ImportDataCommand:
    content: str
    categories: frozenset[DataCategory]
    conflict_strategy: ImportConflictStrategy = ImportConflictStrategy.SKIP
    password: str | None = None


class ImportDataCommandHandler:
    def __init__(
        self,
        repository: IDataTransferRepository,
        app_configuration_service: IAppConfigurationService,
        scheduler: ISchedulerService,
        codec: DataFileCodec,
    ) -> None:
        self._repo = repository
        self._app_configurations = app_configuration_service
        self._scheduler = scheduler
        self._codec = codec
        self._importer = DataImporter(repository)

    async def handle(self, command: ImportDataCommand) -> ImportResultDTO | Failure:
        if not command.categories:
            return Failure(Keys.data_transfer.nothing_selected)

        decoded = await self._codec.decode(command.content, command.password)
        if isinstance(decoded, Failure):
            return decoded
        payload = decoded.payload

        if any(not payload.has(category) for category in command.categories):
            return Failure(Keys.data_transfer.category_not_in_file)

        if DataCategory.EMAIL_CREDENTIALS in command.categories and not decoded.header.encrypted:
            return Failure(Keys.data_transfer.credentials_require_encrypted_file)

        if DataCategory.CRON_JOBS in command.categories:
            try:
                for job in payload.cron_jobs or []:
                    self._scheduler.validate_trigger(job.trigger_type, job.trigger_config, job.timezone)
            except ValueError:
                return Failure(Keys.cron_job.invalid_trigger_config)

        outcome = await self._importer.apply(payload, set(command.categories), command.conflict_strategy)

        if not await self._repo.commit():
            return Failure.conflict(Keys.data_transfer.import_conflict)

        if outcome.cron_jobs_changed:
            enabled = [c for c in await self._repo.list_cron_jobs() if c.is_enabled]
            self._scheduler.reconcile_cron_jobs(
                [(c.id, c.trigger_type, c.trigger_config, c.timezone) for c in enabled]
            )

        counts = outcome.to_counts()
        if DataCategory.SETTINGS in command.categories and payload.settings is not None:
            await self._apply_settings(payload.settings)
            counts.append(ImportCountsDTO(kind="settings", created=0, updated=1, skipped=0))
        if DataCategory.EMAIL_CREDENTIALS in command.categories and payload.email_credentials is not None:
            await self._apply_email_credentials(payload.email_credentials)
            counts.append(ImportCountsDTO(kind="email_credentials", created=0, updated=1, skipped=0))

        return ImportResultDTO(counts=counts, warnings=outcome.warnings)

    async def _apply_settings(self, exported: ExportedSettings) -> None:
        await self._app_configurations.save_settings(
            MonitoringSettings(
                check_run_retention_days=exported.check_run_retention_days,
                default_endpoint_timeout_seconds=exported.default_endpoint_timeout_seconds,
            )
        )
        await self._app_configurations.save_settings(
            NotificationSettings(
                os_enabled=exported.os_enabled,
                email_enabled=exported.email_enabled,
                email_recipients=list(exported.email_recipients),
                renotify_after_hours=exported.renotify_after_hours,
            )
        )

    async def _apply_email_credentials(self, exported: ExportedEmailCredentials) -> None:
        existing = await self._app_configurations.get_settings(EmailProviderSettings)
        await self._app_configurations.save_settings(
            EmailProviderSettings(
                smtp_host=exported.smtp_host or existing.smtp_host,
                smtp_port=exported.smtp_port,
                smtp_security=exported.smtp_security,
                smtp_username=exported.smtp_username or existing.smtp_username,
                smtp_password=exported.smtp_password or existing.smtp_password,
                sender_email=exported.sender_email or existing.sender_email,
            )
        )
