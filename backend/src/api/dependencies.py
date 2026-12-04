import sys
from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from src.application.commands.app_settings import (
    SendTestChannelCommandHandler,
    SendTestEmailCommandHandler,
    SetChannelSettingsCommandHandler,
    SetEmailSettingsCommandHandler,
    UpdateMonitoringSettingsCommandHandler,
    UpdateNotificationSettingsCommandHandler,
)
from src.application.commands.check_run import RunChecksCommandHandler
from src.application.commands.backup import CreateBackupCommandHandler, RestoreBackupCommandHandler
from src.application.commands.data_transfer import ImportDataCommandHandler
from src.application.commands.http_test import TryHttpRequestCommandHandler
from src.application.commands.cron_job import (
    CreateCronJobCommandHandler,
    DeleteCronJobCommandHandler,
    SetCronJobEnabledCommandHandler,
    UpdateCronJobCommandHandler,
)
from src.application.commands.endpoint import (
    CreateEndpointCommandHandler,
    DeleteEndpointCommandHandler,
    UpdateEndpointCommandHandler,
)
from src.application.commands.credential_access import (
    GrantCredentialAccessCommandHandler,
    RevokeCredentialAccessCommandHandler,
)
from src.application.commands.project.credential import (
    AddCredentialCommandHandler,
    RemoveCredentialCommandHandler,
    UpdateCredentialCommandHandler,
)
from src.application.interfaces.i_certificate_inspector import ICertificateInspector
from src.application.interfaces.i_credential_access_grants import ICredentialAccessGrants
from src.application.interfaces.i_identity_verifier import IIdentityVerifier
from src.application.queries.credential_access import GetCredentialAccessStatusQueryHandler
from src.application.queries.project.credential import (
    ExportEnvironmentSecretsQueryHandler,
    ListEnvironmentCredentialsQueryHandler,
    ListExpiringCredentialsQueryHandler,
    RevealCredentialQueryHandler,
)
from src.infrastructure.services.security.certificate_inspector import CryptographyCertificateInspector
from src.infrastructure.services.security.credential_access_grants import credential_access_grants
from src.infrastructure.services.security.identity_verifiers import (
    DesktopOwnerVerifier,
    ServerAdminVerifier,
)
from src.application.commands.project import (
    AddProjectEnvironmentCommandHandler,
    CreateProjectCommandHandler,
    DeleteProjectCommandHandler,
    DisableMonitoringCommandHandler,
    EnableMonitoringCommandHandler,
    RemoveProjectEnvironmentCommandHandler,
    UpdateProjectCommandHandler,
    UpdateProjectEnvironmentCommandHandler,
)
from src.application.commands.autostart import SetAutostartCommandHandler
from src.application.commands.server_setup import CompleteServerSetupCommandHandler, TestDatabaseCommandHandler
from src.application.commands.session import LoginCommandHandler, LogoutCommandHandler
from src.application.commands.setup import CompleteSetupCommandHandler
from src.application.commands.vault import (
    ChangeVaultPasswordCommandHandler,
    LockVaultCommandHandler,
    RemoveVaultPasswordCommandHandler,
    SetVaultAutoLockCommandHandler,
    SetVaultPasswordCommandHandler,
    UnlockVaultCommandHandler,
    UnlockVaultWithWindowsCommandHandler,
    DisableWindowsLockCommandHandler,
    EnableWindowsLockCommandHandler,
)
from src.application.interfaces.i_app_configuration_service import IAppConfigurationService
from src.application.interfaces.i_autostart_service import IAutostartService
from src.application.common.backup.backup_codec import BackupCodec
from src.application.common.data_transfer.envelope import DataFileCodec
from src.application.interfaces.i_cryptography_service import ICryptographyService
from src.application.interfaces.i_backup_service import IBackupService, IRuntimeReloader
from src.application.interfaces.i_export_crypto_service import IExportCryptoService
from src.application.interfaces.i_auth_service import IAuthService
from src.application.interfaces.i_http_checker_service import IHttpCheckerService
from src.application.interfaces.i_channel_sender import IChannelSender
from src.application.interfaces.i_email_test_service import IEmailTestService
from src.application.interfaces.i_http_test_service import IHttpTestService
from src.application.interfaces.i_scheduler_service import ISchedulerService
from src.application.interfaces.i_password_hasher import IPasswordHasher
from src.application.interfaces.i_server_setup_service import IServerSetupService
from src.application.interfaces.i_session_service import ISessionService
from src.application.interfaces.i_vault_crypto_service import IVaultCryptoService
from src.application.interfaces.i_windows_verifier import IWindowsVerifier
from src.application.queries.app_settings import GetAppSettingsQueryHandler
from src.application.queries.check_run import GetCheckRunQueryHandler, ListCheckRunsQueryHandler
from src.application.queries.dashboard import GetDashboardSummaryQueryHandler
from src.application.queries.backup import InspectBackupQueryHandler
from src.application.queries.data_transfer import (
    ExportDataQueryHandler,
    GetDataSummaryQueryHandler,
    InspectImportQueryHandler,
)
from src.application.queries.cron_job import GetCronJobQueryHandler, ListCronJobsQueryHandler
from src.application.queries.endpoint import (
    GetEndpointQueryHandler,
    ListEndpointCheckHistoryQueryHandler,
    ListEndpointsQueryHandler,
)
from src.application.queries.project import GetProjectQueryHandler, ListProjectsQueryHandler
from src.application.queries.autostart import GetAutostartQueryHandler
from src.application.queries.runtime import GetCapabilitiesQueryHandler
from src.application.queries.server_setup import GetServerSetupStatusQueryHandler
from src.application.queries.session import GetSessionStatusQueryHandler
from src.application.queries.setup import GetSetupStatusQueryHandler
from src.application.queries.vault import (
    GetVaultAutoLockQueryHandler,
    GetVaultStatusQueryHandler,
    GetWindowsLockQueryHandler,
)
from src.domain.interfaces.i_app_configuration_repository import IAppConfigurationRepository
from src.domain.interfaces.i_app_vault_repository import IAppVaultRepository
from src.domain.interfaces.i_check_run_repository import ICheckRunRepository
from src.domain.interfaces.i_cron_job_repository import ICronJobRepository
from src.domain.interfaces.i_data_transfer_repository import IDataTransferRepository
from src.domain.interfaces.i_endpoint_check_result_repository import IEndpointCheckResultRepository
from src.domain.interfaces.i_endpoint_repository import IEndpointRepository
from src.domain.interfaces.i_project_repository import IProjectRepository
from src.application.common.constants.path import DATA_DIR
from src.infrastructure.database import core as db_core
from src.infrastructure.database.core import DATABASE_PATH, DbSession
from src.infrastructure.database.migrations import get_migrator
from src.infrastructure.repositories.app_configuration_repository import SQLAppConfigurationRepository
from src.infrastructure.repositories.app_vault_repository import SQLAppVaultRepository
from src.infrastructure.repositories.check_run_repository import SQLCheckRunRepository
from src.infrastructure.repositories.cron_job_repository import SQLCronJobRepository
from src.infrastructure.repositories.data_transfer_repository import SQLDataTransferRepository
from src.infrastructure.services.app_configuration_service import AppConfigurationService
from src.infrastructure.repositories.endpoint_check_result_repository import (
    SQLEndpointCheckResultRepository,
)
from src.infrastructure.repositories.endpoint_repository import SQLEndpointRepository
from src.infrastructure.repositories.project_repository import SQLProjectRepository
from src.infrastructure.services.scheduler.apscheduler_service import APSchedulerService
from src.infrastructure.services.security.cryptography_service import CryptographyService
from src.infrastructure.services.backup.runtime_reloader import RuntimeReloader
from src.infrastructure.services.backup.sqlite_backup_service import SqliteBackupService
from src.infrastructure.services.security.export_crypto_service import ExportCryptoService
from src.infrastructure.services.monitoring.auth_service import AuthService
from src.infrastructure.services.monitoring.http_checker_service import HttpCheckerService
from src.infrastructure.services.monitoring.http_test_service import HttpTestService
from src.infrastructure.services.monitoring.channel_sender import ChannelSender
from src.infrastructure.services.monitoring.smtp_email_test_service import SmtpEmailTestService
from src.domain.interfaces.i_app_user_repository import IAppUserRepository
from src.infrastructure.repositories.app_user_repository import SQLAppUserRepository
from src.infrastructure.services.security.password_hasher import Argon2PasswordHasher
from src.infrastructure.services.security.session_service import SessionService
from src.infrastructure.services.server_setup.server_setup_service import ServerSetupService
from src.infrastructure.services.security.vault_crypto_service import VaultCryptoService
from src.infrastructure.services.security.windows_hello_verifier import WindowsHelloVerifier
from src.infrastructure.services.system.autostart_service import WindowsAutostartService
from src.infrastructure.services.system.linux_autostart_service import LinuxAutostartService
from src.shared.app_mode import get_app_mode, is_server
from src.shared.configuration import get_config


# region Repositories
def get_app_user_repository(db: DbSession) -> IAppUserRepository:
    return SQLAppUserRepository(db)


def get_app_vault_repository(db: DbSession) -> IAppVaultRepository:
    return SQLAppVaultRepository(db)


def get_project_repository(db: DbSession) -> IProjectRepository:
    return SQLProjectRepository(db)


def get_endpoint_repository(db: DbSession) -> IEndpointRepository:
    return SQLEndpointRepository(db)


def get_cron_job_repository(db: DbSession) -> ICronJobRepository:
    return SQLCronJobRepository(db)


def get_check_run_repository(db: DbSession) -> ICheckRunRepository:
    return SQLCheckRunRepository(db)


def get_endpoint_check_result_repository(db: DbSession) -> IEndpointCheckResultRepository:
    return SQLEndpointCheckResultRepository(db)


def get_app_configuration_repository(db: DbSession) -> IAppConfigurationRepository:
    return SQLAppConfigurationRepository(db)


def get_data_transfer_repository(db: DbSession) -> IDataTransferRepository:
    return SQLDataTransferRepository(db)


# endregion Repositories


# region Services
def get_autostart_service() -> IAutostartService:
    if sys.platform == "win32":
        return WindowsAutostartService()
    return LinuxAutostartService()


def get_session_service() -> ISessionService:
    return SessionService()


def get_password_hasher() -> IPasswordHasher:
    return Argon2PasswordHasher()


def get_server_setup_service(
    hasher: Annotated[IPasswordHasher, Depends(get_password_hasher)],
) -> IServerSetupService:
    return ServerSetupService(hasher=hasher)


def get_vault_crypto_service() -> IVaultCryptoService:
    return VaultCryptoService()


def get_cryptography_service() -> ICryptographyService:
    return CryptographyService()


def get_export_crypto_service() -> IExportCryptoService:
    return ExportCryptoService()


def get_data_file_codec(
    crypto: Annotated[IExportCryptoService, Depends(get_export_crypto_service)],
) -> DataFileCodec:
    return DataFileCodec(crypto=crypto, app_version=get_config().general.version)


def get_backup_service(
    crypto: Annotated[IExportCryptoService, Depends(get_export_crypto_service)],
) -> IBackupService:
    return SqliteBackupService(
        db_path=DATABASE_PATH,
        safety_dir=DATA_DIR / "backups",
        codec=BackupCodec(crypto),
        migrator=get_migrator(),
        app_version=get_config().general.version,
        dispose_engine=lambda: db_core.engine.dispose(),
    )


def get_app_configuration_service(
    app_configuration_repo: Annotated[
        IAppConfigurationRepository, Depends(get_app_configuration_repository)
    ],
    crypto: Annotated[ICryptographyService, Depends(get_cryptography_service)],
) -> IAppConfigurationService:
    return AppConfigurationService(repository=app_configuration_repo, cryptography=crypto)


@lru_cache(maxsize=1)
def _get_auth_service() -> AuthService:
    return AuthService(crypto=CryptographyService())


@lru_cache(maxsize=1)
def _get_http_checker_service() -> HttpCheckerService:
    return HttpCheckerService(crypto=CryptographyService(), auth=_get_auth_service())


def get_http_checker_service() -> IHttpCheckerService:
    return _get_http_checker_service()


def get_auth_service() -> IAuthService:
    return _get_auth_service()


def get_http_test_service() -> IHttpTestService:
    return HttpTestService()


def get_channel_sender() -> IChannelSender:
    return ChannelSender()


def get_email_test_service() -> IEmailTestService:
    return SmtpEmailTestService()


@lru_cache(maxsize=1)
def get_scheduler_service() -> ISchedulerService:
    config = get_config().scheduler
    return APSchedulerService(
        misfire_grace_time_seconds=config.misfire_grace_time_seconds,
        jobstore_url=None if db_core.settings.is_sqlite else db_core.sync_url(),
    )


def get_runtime_reloader(
    scheduler: Annotated[ISchedulerService, Depends(get_scheduler_service)],
    vault_crypto: Annotated[IVaultCryptoService, Depends(get_vault_crypto_service)],
) -> IRuntimeReloader:
    return RuntimeReloader(scheduler=scheduler, vault_crypto=vault_crypto)


# endregion Services


# region Command Handlers
def get_set_vault_password_command(
    vault_repo: Annotated[IAppVaultRepository, Depends(get_app_vault_repository)],
    crypto: Annotated[IVaultCryptoService, Depends(get_vault_crypto_service)],
) -> SetVaultPasswordCommandHandler:
    return SetVaultPasswordCommandHandler(vault_repository=vault_repo, crypto=crypto)


def get_change_vault_password_command(
    vault_repo: Annotated[IAppVaultRepository, Depends(get_app_vault_repository)],
    crypto: Annotated[IVaultCryptoService, Depends(get_vault_crypto_service)],
) -> ChangeVaultPasswordCommandHandler:
    return ChangeVaultPasswordCommandHandler(vault_repository=vault_repo, crypto=crypto)


def get_remove_vault_password_command(
    vault_repo: Annotated[IAppVaultRepository, Depends(get_app_vault_repository)],
    crypto: Annotated[IVaultCryptoService, Depends(get_vault_crypto_service)],
) -> RemoveVaultPasswordCommandHandler:
    return RemoveVaultPasswordCommandHandler(vault_repository=vault_repo, crypto=crypto)


def get_unlock_vault_command(
    vault_repo: Annotated[IAppVaultRepository, Depends(get_app_vault_repository)],
    crypto: Annotated[IVaultCryptoService, Depends(get_vault_crypto_service)],
) -> UnlockVaultCommandHandler:
    return UnlockVaultCommandHandler(vault_repository=vault_repo, crypto=crypto)


def get_login_command(
    users: Annotated[IAppUserRepository, Depends(get_app_user_repository)],
    hasher: Annotated[IPasswordHasher, Depends(get_password_hasher)],
    session_service: Annotated[ISessionService, Depends(get_session_service)],
    setup: Annotated[IServerSetupService, Depends(get_server_setup_service)],
) -> LoginCommandHandler:
    return LoginCommandHandler(users=users, hasher=hasher, sessions=session_service, setup=setup)


def get_test_database_command(
    setup: Annotated[IServerSetupService, Depends(get_server_setup_service)],
) -> TestDatabaseCommandHandler:
    return TestDatabaseCommandHandler(setup=setup)


def get_complete_server_setup_command(
    setup: Annotated[IServerSetupService, Depends(get_server_setup_service)],
    session_service: Annotated[ISessionService, Depends(get_session_service)],
) -> CompleteServerSetupCommandHandler:
    return CompleteServerSetupCommandHandler(setup=setup, sessions=session_service)


def get_credential_access_grants() -> ICredentialAccessGrants:
    return credential_access_grants


def get_logout_command(
    session_service: Annotated[ISessionService, Depends(get_session_service)],
    grants: Annotated[ICredentialAccessGrants, Depends(get_credential_access_grants)],
) -> LogoutCommandHandler:
    return LogoutCommandHandler(session_service=session_service, grants=grants)


def get_windows_verifier() -> IWindowsVerifier:
    return WindowsHelloVerifier()


def get_unlock_vault_with_windows_command(
    vault_repo: Annotated[IAppVaultRepository, Depends(get_app_vault_repository)],
    crypto: Annotated[IVaultCryptoService, Depends(get_vault_crypto_service)],
    verifier: Annotated[IWindowsVerifier, Depends(get_windows_verifier)],
) -> UnlockVaultWithWindowsCommandHandler:
    return UnlockVaultWithWindowsCommandHandler(
        vault_repository=vault_repo, crypto=crypto, verifier=verifier
    )


def get_enable_windows_lock_command(
    vault_repo: Annotated[IAppVaultRepository, Depends(get_app_vault_repository)],
    verifier: Annotated[IWindowsVerifier, Depends(get_windows_verifier)],
) -> EnableWindowsLockCommandHandler:
    return EnableWindowsLockCommandHandler(vault_repository=vault_repo, verifier=verifier)


def get_disable_windows_lock_command(
    vault_repo: Annotated[IAppVaultRepository, Depends(get_app_vault_repository)],
    verifier: Annotated[IWindowsVerifier, Depends(get_windows_verifier)],
) -> DisableWindowsLockCommandHandler:
    return DisableWindowsLockCommandHandler(vault_repository=vault_repo, verifier=verifier)


def get_lock_vault_command(
    vault_repo: Annotated[IAppVaultRepository, Depends(get_app_vault_repository)],
) -> LockVaultCommandHandler:
    return LockVaultCommandHandler(vault_repository=vault_repo)


def get_set_vault_auto_lock_command(
    app_configuration_service: Annotated[
        IAppConfigurationService, Depends(get_app_configuration_service)
    ],
) -> SetVaultAutoLockCommandHandler:
    return SetVaultAutoLockCommandHandler(app_configuration_service=app_configuration_service)


def get_set_autostart_command(
    autostart_service: Annotated[IAutostartService, Depends(get_autostart_service)],
) -> SetAutostartCommandHandler:
    return SetAutostartCommandHandler(autostart_service=autostart_service)


def get_complete_setup_command(
    app_configuration_service: Annotated[
        IAppConfigurationService, Depends(get_app_configuration_service)
    ],
) -> CompleteSetupCommandHandler:
    return CompleteSetupCommandHandler(app_configuration_service=app_configuration_service)


# region Project Command Handlers
def get_create_project_command(
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
) -> CreateProjectCommandHandler:
    return CreateProjectCommandHandler(project_repository=project_repo)


def get_update_project_command(
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
) -> UpdateProjectCommandHandler:
    return UpdateProjectCommandHandler(project_repository=project_repo)


def get_enable_monitoring_command(
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
) -> EnableMonitoringCommandHandler:
    return EnableMonitoringCommandHandler(project_repository=project_repo)


def get_disable_monitoring_command(
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
    endpoint_repo: Annotated[IEndpointRepository, Depends(get_endpoint_repository)],
) -> DisableMonitoringCommandHandler:
    return DisableMonitoringCommandHandler(
        project_repository=project_repo, endpoint_repository=endpoint_repo
    )


def get_add_project_environment_command(
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
) -> AddProjectEnvironmentCommandHandler:
    return AddProjectEnvironmentCommandHandler(project_repository=project_repo)


def get_update_project_environment_command(
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
) -> UpdateProjectEnvironmentCommandHandler:
    return UpdateProjectEnvironmentCommandHandler(project_repository=project_repo)


def get_remove_project_environment_command(
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
    endpoint_repo: Annotated[IEndpointRepository, Depends(get_endpoint_repository)],
) -> RemoveProjectEnvironmentCommandHandler:
    return RemoveProjectEnvironmentCommandHandler(
        project_repository=project_repo, endpoint_repository=endpoint_repo
    )


def get_delete_project_command(
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
) -> DeleteProjectCommandHandler:
    return DeleteProjectCommandHandler(project_repository=project_repo)


# endregion Project Command Handlers

# region Credential Handlers
def get_certificate_inspector() -> ICertificateInspector:
    return CryptographyCertificateInspector()


def get_identity_verifier(
    vault_repo: Annotated[IAppVaultRepository, Depends(get_app_vault_repository)],
    crypto: Annotated[IVaultCryptoService, Depends(get_vault_crypto_service)],
    windows: Annotated[IWindowsVerifier, Depends(get_windows_verifier)],
    users: Annotated[IAppUserRepository, Depends(get_app_user_repository)],
    hasher: Annotated[IPasswordHasher, Depends(get_password_hasher)],
) -> IIdentityVerifier:
    """How the owner re-proves who they are is the one place the two deployments differ here."""
    if is_server():
        return ServerAdminVerifier(users=users, hasher=hasher)
    return DesktopOwnerVerifier(vaults=vault_repo, crypto=crypto, windows=windows)


def get_grant_credential_access_command(
    verifier: Annotated[IIdentityVerifier, Depends(get_identity_verifier)],
    grants: Annotated[ICredentialAccessGrants, Depends(get_credential_access_grants)],
) -> GrantCredentialAccessCommandHandler:
    return GrantCredentialAccessCommandHandler(verifier=verifier, grants=grants)


def get_revoke_credential_access_command(
    grants: Annotated[ICredentialAccessGrants, Depends(get_credential_access_grants)],
) -> RevokeCredentialAccessCommandHandler:
    return RevokeCredentialAccessCommandHandler(grants=grants)


def get_credential_access_status_query(
    verifier: Annotated[IIdentityVerifier, Depends(get_identity_verifier)],
    grants: Annotated[ICredentialAccessGrants, Depends(get_credential_access_grants)],
) -> GetCredentialAccessStatusQueryHandler:
    return GetCredentialAccessStatusQueryHandler(verifier=verifier, grants=grants)


def get_add_credential_command(
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
    inspector: Annotated[ICertificateInspector, Depends(get_certificate_inspector)],
) -> AddCredentialCommandHandler:
    return AddCredentialCommandHandler(project_repository=project_repo, inspector=inspector)


def get_update_credential_command(
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
    inspector: Annotated[ICertificateInspector, Depends(get_certificate_inspector)],
) -> UpdateCredentialCommandHandler:
    return UpdateCredentialCommandHandler(project_repository=project_repo, inspector=inspector)


def get_remove_credential_command(
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
) -> RemoveCredentialCommandHandler:
    return RemoveCredentialCommandHandler(project_repository=project_repo)


def get_list_environment_credentials_query(
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
) -> ListEnvironmentCredentialsQueryHandler:
    return ListEnvironmentCredentialsQueryHandler(project_repository=project_repo)


def get_list_expiring_credentials_query(
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
) -> ListExpiringCredentialsQueryHandler:
    return ListExpiringCredentialsQueryHandler(project_repository=project_repo)


def get_reveal_credential_query(
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
) -> RevealCredentialQueryHandler:
    return RevealCredentialQueryHandler(project_repository=project_repo)


def get_export_environment_secrets_query(
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
) -> ExportEnvironmentSecretsQueryHandler:
    return ExportEnvironmentSecretsQueryHandler(project_repository=project_repo)


# endregion Credential Handlers

# region Endpoint Command Handlers
def get_create_endpoint_command(
    endpoint_repo: Annotated[IEndpointRepository, Depends(get_endpoint_repository)],
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
) -> CreateEndpointCommandHandler:
    return CreateEndpointCommandHandler(
        endpoint_repository=endpoint_repo, project_repository=project_repo
    )


def get_update_endpoint_command(
    endpoint_repo: Annotated[IEndpointRepository, Depends(get_endpoint_repository)],
) -> UpdateEndpointCommandHandler:
    return UpdateEndpointCommandHandler(endpoint_repository=endpoint_repo)


def get_delete_endpoint_command(
    endpoint_repo: Annotated[IEndpointRepository, Depends(get_endpoint_repository)],
    cron_job_repo: Annotated[ICronJobRepository, Depends(get_cron_job_repository)],
) -> DeleteEndpointCommandHandler:
    return DeleteEndpointCommandHandler(endpoint_repository=endpoint_repo, cron_job_repository=cron_job_repo)


# endregion Endpoint Command Handlers

# region CronJob Command Handlers
def get_create_cron_job_command(
    cron_job_repo: Annotated[ICronJobRepository, Depends(get_cron_job_repository)],
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
    endpoint_repo: Annotated[IEndpointRepository, Depends(get_endpoint_repository)],
    scheduler: Annotated[ISchedulerService, Depends(get_scheduler_service)],
) -> CreateCronJobCommandHandler:
    return CreateCronJobCommandHandler(
        cron_job_repository=cron_job_repo,
        project_repository=project_repo,
        endpoint_repository=endpoint_repo,
        scheduler=scheduler,
    )


def get_update_cron_job_command(
    cron_job_repo: Annotated[ICronJobRepository, Depends(get_cron_job_repository)],
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
    endpoint_repo: Annotated[IEndpointRepository, Depends(get_endpoint_repository)],
    scheduler: Annotated[ISchedulerService, Depends(get_scheduler_service)],
) -> UpdateCronJobCommandHandler:
    return UpdateCronJobCommandHandler(
        cron_job_repository=cron_job_repo,
        project_repository=project_repo,
        endpoint_repository=endpoint_repo,
        scheduler=scheduler,
    )


def get_set_cron_job_enabled_command(
    cron_job_repo: Annotated[ICronJobRepository, Depends(get_cron_job_repository)],
    scheduler: Annotated[ISchedulerService, Depends(get_scheduler_service)],
) -> SetCronJobEnabledCommandHandler:
    return SetCronJobEnabledCommandHandler(cron_job_repository=cron_job_repo, scheduler=scheduler)


def get_delete_cron_job_command(
    cron_job_repo: Annotated[ICronJobRepository, Depends(get_cron_job_repository)],
    scheduler: Annotated[ISchedulerService, Depends(get_scheduler_service)],
) -> DeleteCronJobCommandHandler:
    return DeleteCronJobCommandHandler(cron_job_repository=cron_job_repo, scheduler=scheduler)


# endregion CronJob Command Handlers

# region CheckRun Command Handlers
def get_run_checks_command(
    cron_job_repo: Annotated[ICronJobRepository, Depends(get_cron_job_repository)],
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
    endpoint_repo: Annotated[IEndpointRepository, Depends(get_endpoint_repository)],
    check_run_repo: Annotated[ICheckRunRepository, Depends(get_check_run_repository)],
    checker: Annotated[IHttpCheckerService, Depends(get_http_checker_service)],
) -> RunChecksCommandHandler:
    return RunChecksCommandHandler(
        cron_job_repository=cron_job_repo,
        project_repository=project_repo,
        endpoint_repository=endpoint_repo,
        check_run_repository=check_run_repo,
        checker=checker,
    )


# endregion CheckRun Command Handlers

# region Http Test Command Handlers
def get_try_http_request_command(
    http_test: Annotated[IHttpTestService, Depends(get_http_test_service)],
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
    auth_service: Annotated[IAuthService, Depends(get_auth_service)],
) -> TryHttpRequestCommandHandler:
    return TryHttpRequestCommandHandler(
        http_test_service=http_test, project_repository=project_repo, auth_service=auth_service
    )


# endregion Http Test Command Handlers

# region AppSettings Command Handlers
def get_update_monitoring_settings_command(
    app_configuration_service: Annotated[
        IAppConfigurationService, Depends(get_app_configuration_service)
    ],
) -> UpdateMonitoringSettingsCommandHandler:
    return UpdateMonitoringSettingsCommandHandler(app_configuration_service=app_configuration_service)


def get_update_notification_settings_command(
    app_configuration_service: Annotated[
        IAppConfigurationService, Depends(get_app_configuration_service)
    ],
) -> UpdateNotificationSettingsCommandHandler:
    return UpdateNotificationSettingsCommandHandler(
        app_configuration_service=app_configuration_service
    )


def get_set_email_settings_command(
    app_configuration_service: Annotated[
        IAppConfigurationService, Depends(get_app_configuration_service)
    ],
) -> SetEmailSettingsCommandHandler:
    return SetEmailSettingsCommandHandler(app_configuration_service=app_configuration_service)


def get_send_test_email_command(
    app_configuration_service: Annotated[
        IAppConfigurationService, Depends(get_app_configuration_service)
    ],
    email_test_service: Annotated[IEmailTestService, Depends(get_email_test_service)],
) -> SendTestEmailCommandHandler:
    return SendTestEmailCommandHandler(
        app_configuration_service=app_configuration_service, email_test_service=email_test_service
    )


def get_set_channel_settings_command(
    app_configuration_service: Annotated[
        IAppConfigurationService, Depends(get_app_configuration_service)
    ],
) -> SetChannelSettingsCommandHandler:
    return SetChannelSettingsCommandHandler(app_configuration_service=app_configuration_service)


def get_send_test_channel_command(
    app_configuration_service: Annotated[
        IAppConfigurationService, Depends(get_app_configuration_service)
    ],
    channel_sender: Annotated[IChannelSender, Depends(get_channel_sender)],
) -> SendTestChannelCommandHandler:
    return SendTestChannelCommandHandler(
        app_configuration_service=app_configuration_service, channel_sender=channel_sender
    )


# endregion AppSettings Command Handlers

# region DataTransfer Command Handlers
def get_import_data_command(
    repo: Annotated[IDataTransferRepository, Depends(get_data_transfer_repository)],
    app_configuration_service: Annotated[
        IAppConfigurationService, Depends(get_app_configuration_service)
    ],
    scheduler: Annotated[ISchedulerService, Depends(get_scheduler_service)],
    codec: Annotated[DataFileCodec, Depends(get_data_file_codec)],
) -> ImportDataCommandHandler:
    return ImportDataCommandHandler(
        repository=repo,
        app_configuration_service=app_configuration_service,
        scheduler=scheduler,
        codec=codec,
    )


# endregion DataTransfer Command Handlers

# region Backup Handlers
def get_create_backup_command(
    backup_service: Annotated[IBackupService, Depends(get_backup_service)],
) -> CreateBackupCommandHandler:
    return CreateBackupCommandHandler(backup_service=backup_service)


def get_restore_backup_command(
    backup_service: Annotated[IBackupService, Depends(get_backup_service)],
    runtime_reloader: Annotated[IRuntimeReloader, Depends(get_runtime_reloader)],
) -> RestoreBackupCommandHandler:
    return RestoreBackupCommandHandler(backup_service=backup_service, runtime_reloader=runtime_reloader)


def get_inspect_backup_query(
    backup_service: Annotated[IBackupService, Depends(get_backup_service)],
) -> InspectBackupQueryHandler:
    return InspectBackupQueryHandler(backup_service=backup_service)


# endregion Backup Handlers

# region Query Handlers
def get_vault_status_query(
    vault_repo: Annotated[IAppVaultRepository, Depends(get_app_vault_repository)],
) -> GetVaultStatusQueryHandler:
    return GetVaultStatusQueryHandler(vault_repository=vault_repo)


def get_windows_lock_query(
    verifier: Annotated[IWindowsVerifier, Depends(get_windows_verifier)],
) -> GetWindowsLockQueryHandler:
    return GetWindowsLockQueryHandler(verifier=verifier)


def get_vault_auto_lock_query(
    app_configuration_service: Annotated[
        IAppConfigurationService, Depends(get_app_configuration_service)
    ],
) -> GetVaultAutoLockQueryHandler:
    return GetVaultAutoLockQueryHandler(app_configuration_service=app_configuration_service)


def get_autostart_query(
    autostart_service: Annotated[IAutostartService, Depends(get_autostart_service)],
) -> GetAutostartQueryHandler:
    return GetAutostartQueryHandler(autostart_service=autostart_service)


def get_setup_status_query(
    app_configuration_service: Annotated[
        IAppConfigurationService, Depends(get_app_configuration_service)
    ],
) -> GetSetupStatusQueryHandler:
    return GetSetupStatusQueryHandler(app_configuration_service=app_configuration_service)


def get_project_query(
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
) -> GetProjectQueryHandler:
    return GetProjectQueryHandler(project_repository=project_repo)


def get_list_projects_query(
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
    endpoint_repo: Annotated[IEndpointRepository, Depends(get_endpoint_repository)],
) -> ListProjectsQueryHandler:
    return ListProjectsQueryHandler(project_repository=project_repo, endpoint_repository=endpoint_repo)


def get_endpoint_query(
    endpoint_repo: Annotated[IEndpointRepository, Depends(get_endpoint_repository)],
) -> GetEndpointQueryHandler:
    return GetEndpointQueryHandler(endpoint_repository=endpoint_repo)


def get_list_endpoints_query(
    endpoint_repo: Annotated[IEndpointRepository, Depends(get_endpoint_repository)],
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
) -> ListEndpointsQueryHandler:
    return ListEndpointsQueryHandler(endpoint_repository=endpoint_repo, project_repository=project_repo)


def get_list_endpoint_check_history_query(
    endpoint_repo: Annotated[IEndpointRepository, Depends(get_endpoint_repository)],
    check_result_repo: Annotated[
        IEndpointCheckResultRepository, Depends(get_endpoint_check_result_repository)
    ],
) -> ListEndpointCheckHistoryQueryHandler:
    return ListEndpointCheckHistoryQueryHandler(
        endpoint_repository=endpoint_repo, check_result_repository=check_result_repo
    )


def get_cron_job_query(
    cron_job_repo: Annotated[ICronJobRepository, Depends(get_cron_job_repository)],
    scheduler: Annotated[ISchedulerService, Depends(get_scheduler_service)],
) -> GetCronJobQueryHandler:
    return GetCronJobQueryHandler(cron_job_repository=cron_job_repo, scheduler=scheduler)


def get_list_cron_jobs_query(
    cron_job_repo: Annotated[ICronJobRepository, Depends(get_cron_job_repository)],
    scheduler: Annotated[ISchedulerService, Depends(get_scheduler_service)],
) -> ListCronJobsQueryHandler:
    return ListCronJobsQueryHandler(cron_job_repository=cron_job_repo, scheduler=scheduler)


def get_check_run_query(
    check_run_repo: Annotated[ICheckRunRepository, Depends(get_check_run_repository)],
) -> GetCheckRunQueryHandler:
    return GetCheckRunQueryHandler(check_run_repository=check_run_repo)


def get_list_check_runs_query(
    check_run_repo: Annotated[ICheckRunRepository, Depends(get_check_run_repository)],
) -> ListCheckRunsQueryHandler:
    return ListCheckRunsQueryHandler(check_run_repository=check_run_repo)


def get_app_settings_query(
    app_configuration_service: Annotated[
        IAppConfigurationService, Depends(get_app_configuration_service)
    ],
) -> GetAppSettingsQueryHandler:
    return GetAppSettingsQueryHandler(app_configuration_service=app_configuration_service)


def get_dashboard_summary_query(
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
    endpoint_repo: Annotated[IEndpointRepository, Depends(get_endpoint_repository)],
    cron_job_repo: Annotated[ICronJobRepository, Depends(get_cron_job_repository)],
    check_run_repo: Annotated[ICheckRunRepository, Depends(get_check_run_repository)],
    check_result_repo: Annotated[
        IEndpointCheckResultRepository, Depends(get_endpoint_check_result_repository)
    ],
) -> GetDashboardSummaryQueryHandler:
    return GetDashboardSummaryQueryHandler(
        project_repository=project_repo,
        endpoint_repository=endpoint_repo,
        cron_job_repository=cron_job_repo,
        check_run_repository=check_run_repo,
        check_result_repository=check_result_repo,
    )


def get_data_summary_query(
    repo: Annotated[IDataTransferRepository, Depends(get_data_transfer_repository)],
    app_configuration_service: Annotated[
        IAppConfigurationService, Depends(get_app_configuration_service)
    ],
) -> GetDataSummaryQueryHandler:
    return GetDataSummaryQueryHandler(
        repository=repo, app_configuration_service=app_configuration_service
    )


def get_export_data_query(
    repo: Annotated[IDataTransferRepository, Depends(get_data_transfer_repository)],
    app_configuration_service: Annotated[
        IAppConfigurationService, Depends(get_app_configuration_service)
    ],
    codec: Annotated[DataFileCodec, Depends(get_data_file_codec)],
) -> ExportDataQueryHandler:
    return ExportDataQueryHandler(
        repository=repo, app_configuration_service=app_configuration_service, codec=codec
    )


def get_inspect_import_query(
    repo: Annotated[IDataTransferRepository, Depends(get_data_transfer_repository)],
    codec: Annotated[DataFileCodec, Depends(get_data_file_codec)],
) -> InspectImportQueryHandler:
    return InspectImportQueryHandler(repository=repo, codec=codec)


# endregion Query Handlers


def get_session_status_query(
    session_service: Annotated[ISessionService, Depends(get_session_service)],
) -> GetSessionStatusQueryHandler:
    return GetSessionStatusQueryHandler(session_service=session_service)


def get_server_setup_status_query(
    setup: Annotated[IServerSetupService, Depends(get_server_setup_service)],
) -> GetServerSetupStatusQueryHandler:
    return GetServerSetupStatusQueryHandler(setup=setup)


def get_capabilities_query(
    setup: Annotated[IServerSetupService, Depends(get_server_setup_service)],
) -> GetCapabilitiesQueryHandler:
    return GetCapabilitiesQueryHandler(mode=get_app_mode(), setup=setup)
