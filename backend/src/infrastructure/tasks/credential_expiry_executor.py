from src.application.commands.notification import (
    NotifyExpiringCredentialsCommand,
    NotifyExpiringCredentialsCommandHandler,
)
from src.infrastructure.database import core as db_core
from src.infrastructure.repositories.app_configuration_repository import SQLAppConfigurationRepository
from src.infrastructure.repositories.project_repository import SQLProjectRepository
from src.infrastructure.services.app_configuration_service import AppConfigurationService
from src.infrastructure.services.monitoring.channel_sender import ChannelSender
from src.infrastructure.services.monitoring.smtp_email_service import SmtpEmailService
from src.infrastructure.services.security.cryptography_service import CryptographyService
from src.infrastructure.services.system.os_notifier import OsNotifier
from src.shared.logger import logger


def run_credential_expiry_sweep() -> None:
    """Hourly. A reminder is sent once per threshold, so running often only means it is never missed,
    even when the desktop app was closed at the usual time."""
    try:
        db_core.run_in_isolated_loop(notify_expiring_credentials)
    except Exception:
        logger.exception("Credential expiry sweep failed unexpectedly")


async def notify_expiring_credentials() -> int:
    async with db_core.open_session() as db:
        return await NotifyExpiringCredentialsCommandHandler(
            project_repository=SQLProjectRepository(db),
            app_configuration_service=AppConfigurationService(
                repository=SQLAppConfigurationRepository(db), cryptography=CryptographyService()
            ),
            os_notifier=OsNotifier(),
            email_service_factory=SmtpEmailService,
            channel_sender=ChannelSender(),
        ).handle(NotifyExpiringCredentialsCommand())
