from uuid import UUID

from src.application.commands.check_run.run.run_checks_command import (
    RunChecksCommand,
    RunChecksCommandHandler,
)
from src.application.commands.notification import (
    NotifyEndpointFailuresCommand,
    NotifyEndpointFailuresCommandHandler,
)
from src.application.common.failure import Failure
from src.domain.enums.check_result_status_enum import CheckResultStatusEnum
from src.infrastructure.database import core as db_core
from src.infrastructure.repositories.check_run_repository import SQLCheckRunRepository
from src.infrastructure.repositories.cron_job_repository import SQLCronJobRepository
from src.infrastructure.repositories.endpoint_repository import SQLEndpointRepository
from src.infrastructure.repositories.project_repository import SQLProjectRepository
from src.infrastructure.repositories.app_configuration_repository import SQLAppConfigurationRepository
from src.infrastructure.services.app_configuration_service import AppConfigurationService
from src.infrastructure.services.security.cryptography_service import CryptographyService
from src.infrastructure.services.monitoring.http_checker_service import HttpCheckerService
from src.infrastructure.services.monitoring.channel_sender import ChannelSender
from src.infrastructure.services.monitoring.smtp_email_service import SmtpEmailService
from src.infrastructure.services.system.os_notifier import OsNotifier
from src.shared.logger import logger

_FAILED_STATUSES = (CheckResultStatusEnum.CORRUPTED, CheckResultStatusEnum.UNREACHABLE)


def execute_cron_job(cron_job_id: str) -> None:
    try:
        db_core.run_in_isolated_loop(lambda: _execute_cron_job_async(cron_job_id))
    except Exception:
        logger.exception("Cron job {id} execution raised unexpectedly", id=cron_job_id)


async def _execute_cron_job_async(cron_job_id: str) -> None:
    async with db_core.open_session() as db:
        handler = RunChecksCommandHandler(
            cron_job_repository=SQLCronJobRepository(db),
            project_repository=SQLProjectRepository(db),
            endpoint_repository=SQLEndpointRepository(db),
            check_run_repository=SQLCheckRunRepository(db),
            checker=HttpCheckerService(crypto=CryptographyService()),
        )
        result = await handler.handle(RunChecksCommand(cron_job_id=UUID(cron_job_id)))
        if isinstance(result, Failure):
            logger.warning(
                "Cron job {id} run failed: {code}", id=cron_job_id, code=result.code
            )
            return
        logger.info(
            "Cron job {id} run complete — {total} checked, {corrupted} corrupted",
            id=cron_job_id,
            total=result.total_count,
            corrupted=result.corrupted_count,
        )

        failed_ids = tuple(r.endpoint_id for r in result.results if r.status in _FAILED_STATUSES)
        if failed_ids:
            await NotifyEndpointFailuresCommandHandler(
                endpoint_repository=SQLEndpointRepository(db),
                project_repository=SQLProjectRepository(db),
                app_configuration_service=AppConfigurationService(
                    repository=SQLAppConfigurationRepository(db), cryptography=CryptographyService()
                ),
                os_notifier=OsNotifier(),
                email_service_factory=SmtpEmailService,
                channel_sender=ChannelSender(),
            ).handle(NotifyEndpointFailuresCommand(endpoint_ids=failed_ids))
