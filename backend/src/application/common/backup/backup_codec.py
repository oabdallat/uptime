from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import json
import secrets
import struct
import zlib
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from pydantic.alias_generators import to_camel

from src.application.common.data_transfer.envelope import (
    KDF_MEMORY_COST_KIB,
    KDF_PARALLELISM,
    KDF_TIME_COST,
    NONCE_LEN,
    SALT_LEN,
    KdfParams,
)
from src.application.common.failure import Failure
from src.application.interfaces.i_export_crypto_service import (
    IExportCryptoService,
    KdfSpec,
    SealedData,
)
from src.i18n.keys import Keys

MAGIC = b"UPTIMEBK"
FORMAT_NAME = "uptime-backup"
FORMAT_VERSION = 1
FILE_EXTENSION = ".uptimebackup"

MIN_BACKUP_PASSWORD_LENGTH = 8

MAX_HEADER_BYTES = 4096
MAX_MANIFEST_BYTES = 64 * 1024
MAX_DB_BYTES = 1024 * 1024 * 1024
MAX_BACKUP_FILE_BYTES = MAX_DB_BYTES + 1024 * 1024

_PREFIX_LEN = len(MAGIC) + 4
_STRICT = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="forbid")


# region Models

class BackupHeader(BaseModel):
    model_config = _STRICT

    format: Literal["uptime-backup"]
    version: int
    created_at: str = Field(max_length=64)
    app_version: str = Field(max_length=32)
    kdf: KdfParams | None = None
    cipher: Literal["aes-256-gcm", "none"]

    @model_validator(mode="after")
    def _kdf_matches_cipher(self) -> "BackupHeader":
        if (self.cipher == "none") != (self.kdf is None):
            raise ValueError("kdf must be present exactly when the backup is encrypted")
        return self

    @property
    def encrypted(self) -> bool:
        return self.cipher != "none"


class BackupCounts(BaseModel):
    model_config = _STRICT

    projects: int = Field(ge=0)
    endpoints: int = Field(ge=0)
    cron_jobs: int = Field(ge=0)
    check_runs: int = Field(ge=0)


class BackupManifest(BaseModel):
    model_config = _STRICT

    created_at: str = Field(max_length=64)
    app_version: str = Field(max_length=32)
    schema_signature: str = Field(max_length=128)
    schema_revision: str | None = Field(default=None, max_length=64)
    db_bytes: int = Field(ge=0, le=MAX_DB_BYTES)
    db_sha256: str = Field(max_length=64)
    counts: BackupCounts
    vault_protected: bool
    vault_dek: str | None = Field(default=None, max_length=256)


@dataclass(frozen=True)
class BackupInfo:
    created_at: str
    app_version: str
    schema_signature: str
    schema_revision: str | None
    counts: BackupCounts
    vault_protected: bool
    vault_dek: str | None


@dataclass(frozen=True)
class BackupContents:
    manifest: BackupManifest
    db_bytes: bytes

# endregion Models


class BackupCodec:
    def __init__(self, crypto: IExportCryptoService) -> None:
        self._crypto = crypto

    # region Seal

    async def seal(self, info: BackupInfo, db_bytes: bytes, password: str | None) -> bytes:
        # An unencrypted file must not carry the vault's raw data key.
        manifest = BackupManifest(
            created_at=info.created_at,
            app_version=info.app_version[:32],
            schema_signature=info.schema_signature,
            schema_revision=info.schema_revision,
            db_bytes=len(db_bytes),
            db_sha256=hashlib.sha256(db_bytes).hexdigest(),
            counts=info.counts,
            vault_protected=info.vault_protected,
            vault_dek=info.vault_dek if password else None,
        )
        plaintext = await asyncio.to_thread(
            _pack_payload, manifest.model_dump_json(by_alias=True).encode("utf-8"), db_bytes
        )

        salt = secrets.token_bytes(SALT_LEN)
        spec = KdfSpec(
            time_cost=KDF_TIME_COST,
            memory_cost_kib=KDF_MEMORY_COST_KIB,
            parallelism=KDF_PARALLELISM,
            salt=salt,
        )
        header = BackupHeader(
            format="uptime-backup",
            version=FORMAT_VERSION,
            created_at=info.created_at,
            app_version=info.app_version[:32],
            kdf=KdfParams(
                name="argon2id",
                time_cost=KDF_TIME_COST,
                memory_cost_kib=KDF_MEMORY_COST_KIB,
                parallelism=KDF_PARALLELISM,
                salt=base64.b64encode(salt).decode("ascii"),
            )
            if password
            else None,
            cipher="aes-256-gcm" if password else "none",
        )
        header_json = header.model_dump_json(by_alias=True, exclude_none=True).encode("utf-8")
        prefix = MAGIC + struct.pack(">I", len(header_json)) + header_json
        if not password:
            return prefix + plaintext

        sealed = await asyncio.to_thread(self._crypto.encrypt, plaintext, password, spec, prefix)
        return prefix + sealed.nonce + sealed.ciphertext

    # endregion Seal

    # region Open

    def peek(self, blob: bytes) -> BackupHeader | Failure:
        parsed = _parse_header(blob)
        return parsed if isinstance(parsed, Failure) else parsed[0]

    async def open(self, blob: bytes, password: str | None) -> BackupContents | Failure:
        parsed = _parse_header(blob)
        if isinstance(parsed, Failure):
            return parsed
        header, prefix = parsed

        body = blob[len(prefix):]
        if not header.encrypted:
            return await asyncio.to_thread(_unpack_payload, body)

        if not password:
            return Failure(Keys.backup.password_required)
        if len(body) <= NONCE_LEN or header.kdf is None:
            return Failure(Keys.backup.invalid_file)
        spec = _spec_or_none(header.kdf)
        if spec is None:
            return Failure(Keys.backup.invalid_file)

        sealed = SealedData(nonce=body[:NONCE_LEN], ciphertext=body[NONCE_LEN:])
        plaintext = await asyncio.to_thread(self._crypto.decrypt, sealed, password, spec, prefix)
        if plaintext is None:
            return Failure(Keys.backup.decryption_failed)
        return await asyncio.to_thread(_unpack_payload, plaintext)

    # endregion Open


# region Helpers

def _pack_payload(manifest_json: bytes, db_bytes: bytes) -> bytes:
    return struct.pack(">I", len(manifest_json)) + manifest_json + zlib.compress(db_bytes, 6)


def _unpack_payload(plaintext: bytes) -> BackupContents | Failure:
    if len(plaintext) < 4:
        return Failure(Keys.backup.invalid_file)
    (manifest_len,) = struct.unpack(">I", plaintext[:4])
    if manifest_len > MAX_MANIFEST_BYTES or 4 + manifest_len > len(plaintext):
        return Failure(Keys.backup.invalid_file)
    try:
        manifest = BackupManifest.model_validate_json(plaintext[4 : 4 + manifest_len])
    except ValidationError:
        return Failure(Keys.backup.invalid_file)

    decompressor = zlib.decompressobj()
    try:
        db_bytes = decompressor.decompress(plaintext[4 + manifest_len :], manifest.db_bytes + 1)
    except zlib.error:
        return Failure(Keys.backup.invalid_file)
    if (
        len(db_bytes) != manifest.db_bytes
        or decompressor.unconsumed_tail
        or not decompressor.eof
        or hashlib.sha256(db_bytes).hexdigest() != manifest.db_sha256
    ):
        return Failure(Keys.backup.invalid_file)
    return BackupContents(manifest=manifest, db_bytes=db_bytes)


def _parse_header(blob: bytes) -> tuple[BackupHeader, bytes] | Failure:
    if len(blob) < _PREFIX_LEN or not blob.startswith(MAGIC):
        return Failure(Keys.backup.invalid_file)
    (header_len,) = struct.unpack(">I", blob[len(MAGIC) : _PREFIX_LEN])
    if header_len > MAX_HEADER_BYTES or _PREFIX_LEN + header_len >= len(blob):
        return Failure(Keys.backup.invalid_file)
    prefix = blob[: _PREFIX_LEN + header_len]
    try:
        raw: Any = json.loads(prefix[_PREFIX_LEN:])
    except (ValueError, RecursionError):
        return Failure(Keys.backup.invalid_file)
    if not isinstance(raw, dict) or raw.get("format") != FORMAT_NAME:
        return Failure(Keys.backup.invalid_file)
    version = raw.get("version")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        return Failure(Keys.backup.invalid_file)
    if version > FORMAT_VERSION:
        return Failure(Keys.backup.unsupported_version)
    try:
        return BackupHeader.model_validate(raw), prefix
    except ValidationError:
        return Failure(Keys.backup.invalid_file)


def _spec_or_none(kdf: KdfParams) -> KdfSpec | None:
    try:
        salt = base64.b64decode(kdf.salt, validate=True)
    except (binascii.Error, ValueError):
        return None
    if not (SALT_LEN <= len(salt) <= 64):
        return None
    return KdfSpec(
        time_cost=kdf.time_cost,
        memory_cost_kib=kdf.memory_cost_kib,
        parallelism=kdf.parallelism,
        salt=salt,
    )


# endregion Helpers
