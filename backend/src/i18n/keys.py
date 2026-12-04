class CommonKeys:
    unexpected_error = "common.unexpected_error"


class ValidationKeys:
    pass


class SessionKeys:
    invalid_credentials = "session.invalid_credentials"
    setup_required      = "session.setup_required"
    required            = "session.required"
    bad_origin          = "session.bad_origin"


class ServerSetupKeys:
    invalid_code         = "server_setup.invalid_code"
    not_required         = "server_setup.not_required"
    database_unreachable = "server_setup.database_unreachable"
    username_taken       = "server_setup.username_taken"
    failed               = "server_setup.failed"


class VaultKeys:
    invalid_launch_token   = "vault.invalid_launch_token"
    locked                 = "vault.locked"
    already_setup          = "vault.already_setup"
    not_protected          = "vault.not_protected"
    incorrect_password     = "vault.incorrect_password"
    weak_password          = "vault.weak_password"
    password_protected     = "vault.password_protected"
    windows_lock_enabled   = "vault.windows_lock_enabled"
    windows_lock_not_enabled = "vault.windows_lock_not_enabled"
    windows_unavailable    = "vault.windows_unavailable"
    windows_denied         = "vault.windows_denied"
    key_unreadable         = "vault.key_unreadable"
    keyring_unavailable    = "vault.keyring_unavailable"


class AutostartKeys:
    unavailable = "autostart.unavailable"
    failed      = "autostart.failed"


class ProjectKeys:
    not_found                  = "projects.not_found"
    already_exists             = "projects.already_exists"
    monitoring_not_enabled     = "projects.monitoring_not_enabled"
    monitoring_already_enabled = "projects.monitoring_already_enabled"
    environment_not_found      = "projects.environment_not_found"
    duplicate_environment_name = "projects.duplicate_environment_name"
    environment_in_use         = "projects.environment_in_use"
    auth_secret_required       = "projects.auth_secret_required"


class CredentialKeys:
    not_found                = "credentials.not_found"
    duplicate_name           = "credentials.duplicate_name"
    expiry_required          = "credentials.expiry_required"
    invalid_certificate      = "credentials.invalid_certificate"
    invalid_secret_name      = "credentials.invalid_secret_name"
    expiry_from_certificate  = "credentials.expiry_from_certificate"
    value_required           = "credentials.value_required"
    no_value                 = "credentials.no_value"
    nothing_to_export        = "credentials.nothing_to_export"
    access_required          = "credentials.access_required"
    verification_failed      = "credentials.verification_failed"
    verification_unavailable = "credentials.verification_unavailable"


class EndpointKeys:
    not_found      = "endpoints.not_found"
    already_exists = "endpoints.already_exists"
    invalid_expected_response = "endpoints.invalid_expected_response"
    auth_secret_required      = "endpoints.auth_secret_required"
    invalid_auth              = "endpoints.invalid_auth"


class CronJobKeys:
    not_found              = "cron_jobs.not_found"
    invalid_trigger_config = "cron_jobs.invalid_trigger_config"
    invalid_scope          = "cron_jobs.invalid_scope"


class CheckRunKeys:
    not_found = "check_runs.not_found"


class DataTransferKeys:
    invalid_file                 = "data_transfer.invalid_file"
    unsupported_version          = "data_transfer.unsupported_version"
    password_required            = "data_transfer.password_required"
    decryption_failed            = "data_transfer.decryption_failed"
    nothing_selected             = "data_transfer.nothing_selected"
    category_not_in_file         = "data_transfer.category_not_in_file"
    credentials_require_password = "data_transfer.credentials_require_password"
    credentials_require_encrypted_file = "data_transfer.credentials_require_encrypted_file"
    import_conflict              = "data_transfer.import_conflict"


class BackupKeys:
    unsupported_database = "backup.unsupported_database"
    invalid_file         = "backup.invalid_file"
    unsupported_version  = "backup.unsupported_version"
    decryption_failed    = "backup.decryption_failed"
    password_required    = "backup.password_required"
    schema_mismatch      = "backup.schema_mismatch"
    newer_schema         = "backup.newer_schema"
    windows_lock = "backup.windows_lock"
    migration_failed     = "backup.migration_failed"
    integrity_failed     = "backup.integrity_failed"
    invalid_path         = "backup.invalid_path"
    file_too_large       = "backup.file_too_large"
    io_failed            = "backup.io_failed"
    restore_failed       = "backup.restore_failed"
    in_progress          = "backup.in_progress"


class SettingsKeys:
    channel_incomplete = "settings.channel_incomplete"


class Keys:
    common      = CommonKeys()
    validation  = ValidationKeys()
    session     = SessionKeys()
    server_setup = ServerSetupKeys()
    vault       = VaultKeys()
    autostart   = AutostartKeys()
    project     = ProjectKeys()
    credential  = CredentialKeys()
    endpoint    = EndpointKeys()
    cron_job    = CronJobKeys()
    check_run   = CheckRunKeys()
    data_transfer = DataTransferKeys()
    backup      = BackupKeys()
    settings    = SettingsKeys()
