from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from src.application.common.failure import Failure
from src.application.dto.credential.responses import CredentialDTO, ExpiringCredentialDTO
from src.application.interfaces.i_certificate_inspector import ICertificateInspector
from src.domain.entities.aggregates.project.project import Project
from src.domain.entities.project_credential import ProjectCredential
from src.domain.entities.project_environment import ProjectEnvironment
from src.domain.enums.credential_kind_enum import CredentialKindEnum
from src.domain.interfaces.i_project_repository import IProjectRepository
from src.i18n.keys import Keys

# region Lookup


async def find_environment(
    projects: IProjectRepository, project_id: UUID, environment_id: UUID
) -> tuple[Project, ProjectEnvironment] | Failure:
    project = await projects.get_with_monitoring(project_id)
    if project is None:
        return Failure.not_found(Keys.project.not_found)
    if project.monitoring is None:
        return Failure.not_found(Keys.project.monitoring_not_enabled)
    environment = next((e for e in project.monitoring.environments if e.id == environment_id), None)
    if environment is None:
        return Failure.not_found(Keys.project.environment_not_found)
    return project, environment


def find_credential(
    environment: ProjectEnvironment, credential_id: UUID
) -> ProjectCredential | Failure:
    credential = next((c for c in environment.credentials if c.id == credential_id), None)
    return credential if credential is not None else Failure.not_found(Keys.credential.not_found)


# endregion Lookup

# region Mapping


def to_credential_dto(credential: ProjectCredential, now: datetime) -> CredentialDTO:
    return CredentialDTO(
        id=credential.id,
        environment_id=credential.environment_id,
        kind=credential.kind,
        name=credential.name,
        notes=credential.notes,
        has_value=credential.has_value,
        expires_at=credential.expires_at,
        days_left=credential.days_left(now),
        status=credential.status(now),
        rotated_at=credential.rotated_at,
        subject=credential.subject,
        issuer=credential.issuer,
        fingerprint_sha256=credential.fingerprint_sha256,
        notify_days_before=list(credential.notify_days_before),
        created_at=credential.created_at,
    )


def to_expiring_dto(
    project: Project, environment: ProjectEnvironment, credential: ProjectCredential, now: datetime
) -> ExpiringCredentialDTO | None:
    """The reminder/dashboard row for a credential, or None when it has no expiry."""
    days = credential.days_left(now)
    if days is None or credential.expires_at is None:
        return None
    return ExpiringCredentialDTO(
        project_id=project.id,
        project_name=project.name,
        environment_id=environment.id,
        environment_name=environment.name,
        credential_id=credential.id,
        name=credential.name,
        kind=credential.kind,
        expires_at=credential.expires_at,
        days_left=days,
        status=credential.status(now),
    )


# endregion Mapping

# region Certificate details


@dataclass(frozen=True)
class CredentialDetails:
    expires_at: datetime | None
    subject: str | None
    issuer: str | None
    fingerprint_sha256: str | None


def resolve_details(
    *,
    kind: CredentialKindEnum,
    value: str | None,
    expires_at: datetime | None,
    inspector: ICertificateInspector,
    existing: ProjectCredential | None = None,
) -> CredentialDetails | Failure:
    """Works out the expiry and certificate facts. A pasted PEM certificate is authoritative:
    its own expiry replaces whatever date was typed."""
    if kind is CredentialKindEnum.SECRET:
        return CredentialDetails(None, None, None, None)

    if value and "-----BEGIN" in value:
        info = inspector.inspect_pem(value)
        if info is None:
            return Failure(Keys.credential.invalid_certificate)
        return CredentialDetails(info.not_after, info.subject, info.issuer, info.fingerprint_sha256)

    if not value and existing is not None:
        # The stored certificate is unchanged. When its expiry was read from the PEM it stays
        # authoritative; a typed date only matters for a certificate tracked by date alone.
        if existing.fingerprint_sha256 is not None:
            if (
                expires_at is not None
                and existing.expires_at is not None
                and abs(expires_at - existing.expires_at) >= timedelta(days=1)
            ):
                return Failure(Keys.credential.expiry_from_certificate)
            return CredentialDetails(
                existing.expires_at, existing.subject, existing.issuer, existing.fingerprint_sha256
            )
        keep = expires_at or existing.expires_at
        if keep is None:
            return Failure(Keys.credential.expiry_required)
        return CredentialDetails(keep, None, None, None)

    # A date only, or text that is not a PEM certificate: nothing is known about the certificate itself.
    if expires_at is None:
        return Failure(Keys.credential.expiry_required)
    return CredentialDetails(expires_at, None, None, None)


# endregion Certificate details

# region .env file

_SAFE_UNQUOTED = re.compile(r"[A-Za-z0-9_@%+=:,./-]+")  # use fullmatch: `$` lets a trailing newline through
_FILE_NAME_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")


def format_env_value(value: str) -> str:
    """Quotes a value so common .env parsers read back exactly what was stored.

    Plain values stay bare. Anything else goes in single quotes, which every mainstream parser reads
    literally, unless it holds a quote or a line break; those use double quotes with escapes.
    """
    if value and _SAFE_UNQUOTED.fullmatch(value):
        return value
    if "'" not in value and "\n" not in value and "\r" not in value:
        return f"'{value}'"
    # `$` and backticks stay as they are: python-dotenv and docker compose would read `\$` back
    # with its backslash. (A shell `source` of such a value would expand them.)
    escaped = (
        value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r")
    )
    return f'"{escaped}"'


def format_env_file(
    *, project_name: str, environment_name: str, secrets: list[tuple[str, str]], exported_at: datetime
) -> str:
    header = [
        f"# {_one_line(project_name)} / {_one_line(environment_name)}",
        f"# Exported from Uptime on {exported_at:%Y-%m-%d %H:%M} UTC. Keep this file out of version control.",
        "",
    ]
    body = [f"{name}={format_env_value(value)}" for name, value in secrets]
    return "\n".join([*header, *body]) + "\n"


def env_file_name(environment_name: str) -> str:
    stem = _FILE_NAME_UNSAFE.sub("-", environment_name).strip("-.") or "environment"
    return f"{stem.lower()}.env"


def _one_line(text: str) -> str:
    return " ".join(text.split())


# endregion .env file
