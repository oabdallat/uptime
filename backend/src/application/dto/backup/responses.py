from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class BackupFileDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    path: str
    filename: str
    size_bytes: int
    created_at: str


class BackupCountsDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    projects: int
    endpoints: int
    cron_jobs: int
    check_runs: int


class BackupPreviewDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    encrypted: bool
    requires_password: bool
    created_at: str
    app_version: str
    size_bytes: int
    counts: BackupCountsDTO | None
    vault_protected: bool | None
    will_upgrade: bool


class RestoreResultDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    requires_unlock: bool
    safety_backup_path: str | None
