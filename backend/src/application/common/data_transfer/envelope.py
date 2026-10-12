from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import json
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from pydantic.alias_generators import to_camel

from src.application.common.failure import Failure
from src.application.dto.data_transfer.payload import ExportPayload
from src.application.interfaces.i_export_crypto_service import (
    IExportCryptoService,
    KdfSpec,
    SealedData,
)
from src.i18n.keys import Keys

FORMAT_NAME = "uptime-export"
FORMAT_VERSION = 1

# Policy for files we write. Argon2id, 64 MiB / 3 passes / 4 lanes — above the
# OWASP minimums, and quick enough (< 1 s) not to annoy on a desktop.
KDF_TIME_COST = 3
KDF_MEMORY_COST_KIB = 65_536
KDF_PARALLELISM = 4
SALT_LEN = 16
NONCE_LEN = 12

MIN_EXPORT_PASSWORD_LENGTH = 8

_STRICT = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="forbid")


# region Envelope models

class KdfParams(BaseModel):
    model_config = _STRICT

    name: Literal["argon2id"]
    # Upper bounds are a DoS guard for hostile files, not a recommendation.
    time_cost: int = Field(ge=1, le=10)
    memory_cost_kib: int = Field(ge=8_192, le=524_288)
    parallelism: int = Field(ge=1, le=16)
    salt: str = Field(max_length=256)


class CipherParams(BaseModel):
    model_config = _STRICT

    name: Literal["aes-256-gcm"]
    nonce: str = Field(max_length=64)


class EncryptedEnvelope(BaseModel):
    model_config = _STRICT

    format: Literal["uptime-export"]
    version: int
    encrypted: Literal[True]
    exported_at: str = Field(max_length=64)
    app_version: str = Field(max_length=32)
    kdf: KdfParams
    cipher: CipherParams
    ciphertext: str


class PlainEnvelope(BaseModel):
    model_config = _STRICT

    format: Literal["uptime-export"]
    version: int
    encrypted: Literal[False]
    exported_at: str = Field(max_length=64)
    app_version: str = Field(max_length=32)
    checksum: str = Field(max_length=128)
    payload: dict[str, Any]

# endregion Envelope models


@dataclass(frozen=True)
class FileHeader:
    encrypted: bool
    exported_at: str
    app_version: str


@dataclass(frozen=True)
class DecodedFile:
    header: FileHeader
    payload: ExportPayload


class DataFileCodec:
    def __init__(self, crypto: IExportCryptoService, app_version: str) -> None:
        self._crypto = crypto
        self._app_version = app_version[:32]

    # region Encode

    async def encode(self, payload: ExportPayload, password: str | None) -> str:
        data = payload.model_dump(mode="json", by_alias=True)
        exported_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

        if password is None:
            envelope = {
                "format": FORMAT_NAME,
                "version": FORMAT_VERSION,
                "encrypted": False,
                "exportedAt": exported_at,
                "appVersion": self._app_version,
                "checksum": _checksum(data),
                "payload": data,
            }
            return json.dumps(envelope, ensure_ascii=False, indent=2)

        kdf = KdfParams(
            name="argon2id",
            time_cost=KDF_TIME_COST,
            memory_cost_kib=KDF_MEMORY_COST_KIB,
            parallelism=KDF_PARALLELISM,
            salt=_b64(secrets.token_bytes(SALT_LEN)),
        )
        aad = _aad(FORMAT_VERSION, exported_at, self._app_version, kdf)
        # Argon2 is deliberately slow and memory-hungry — keep it off the event loop.
        sealed = await asyncio.to_thread(
            self._crypto.encrypt, _canonical(data), password, _to_spec(kdf), aad
        )
        envelope = {
            "format": FORMAT_NAME,
            "version": FORMAT_VERSION,
            "encrypted": True,
            "exportedAt": exported_at,
            "appVersion": self._app_version,
            "kdf": kdf.model_dump(by_alias=True),
            "cipher": {"name": "aes-256-gcm", "nonce": _b64(sealed.nonce)},
            "ciphertext": _b64(sealed.ciphertext),
        }
        return json.dumps(envelope, ensure_ascii=False, indent=2)

    # endregion Encode

    # region Decode

    def peek(self, content: str) -> FileHeader | Failure:
        """Validates the envelope only — no password needed, no decryption."""
        envelope = _parse_envelope(content)
        if isinstance(envelope, Failure):
            return envelope
        return FileHeader(envelope.encrypted, envelope.exported_at, envelope.app_version)

    async def decode(self, content: str, password: str | None) -> DecodedFile | Failure:
        envelope = _parse_envelope(content)
        if isinstance(envelope, Failure):
            return envelope
        header = FileHeader(envelope.encrypted, envelope.exported_at, envelope.app_version)

        if isinstance(envelope, PlainEnvelope):
            if envelope.checksum != _checksum(envelope.payload):
                return Failure(Keys.data_transfer.invalid_file)
            data: Any = envelope.payload
        else:
            if not password:
                return Failure(Keys.data_transfer.password_required)
            sealed = _sealed_from(envelope)
            if sealed is None:
                return Failure(Keys.data_transfer.invalid_file)
            aad = _aad(envelope.version, envelope.exported_at, envelope.app_version, envelope.kdf)
            plaintext = await asyncio.to_thread(
                self._crypto.decrypt, sealed, password, _to_spec(envelope.kdf), aad
            )
            if plaintext is None:
                return Failure(Keys.data_transfer.decryption_failed)
            try:
                data = json.loads(plaintext)
            except (ValueError, RecursionError):
                return Failure(Keys.data_transfer.invalid_file)

        try:
            payload = ExportPayload.model_validate(data)
        except ValidationError:
            return Failure(Keys.data_transfer.invalid_file)
        return DecodedFile(header=header, payload=payload)

    # endregion Decode


# region Helpers

def _parse_envelope(content: str) -> PlainEnvelope | EncryptedEnvelope | Failure:
    try:
        raw = json.loads(content)
    except (ValueError, RecursionError):
        return Failure(Keys.data_transfer.invalid_file)
    if not isinstance(raw, dict) or raw.get("format") != FORMAT_NAME:
        return Failure(Keys.data_transfer.invalid_file)

    version = raw.get("version")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        return Failure(Keys.data_transfer.invalid_file)
    if version > FORMAT_VERSION:
        return Failure(Keys.data_transfer.unsupported_version)

    try:
        if raw.get("encrypted") is True:
            return EncryptedEnvelope.model_validate(raw)
        return PlainEnvelope.model_validate(raw)
    except ValidationError:
        return Failure(Keys.data_transfer.invalid_file)


def _sealed_from(envelope: EncryptedEnvelope) -> SealedData | None:
    try:
        nonce = base64.b64decode(envelope.cipher.nonce, validate=True)
        ciphertext = base64.b64decode(envelope.ciphertext, validate=True)
        salt = _salt(envelope.kdf)
    except (binascii.Error, ValueError):
        return None
    if len(nonce) != NONCE_LEN or not (SALT_LEN <= len(salt) <= 64):
        return None
    return SealedData(nonce=nonce, ciphertext=ciphertext)


def _salt(kdf: KdfParams) -> bytes:
    return base64.b64decode(kdf.salt, validate=True)


def _to_spec(kdf: KdfParams) -> KdfSpec:
    return KdfSpec(
        time_cost=kdf.time_cost,
        memory_cost_kib=kdf.memory_cost_kib,
        parallelism=kdf.parallelism,
        salt=_salt(kdf),
    )


def _aad(version: int, exported_at: str, app_version: str, kdf: KdfParams) -> bytes:
    return _canonical(
        {
            "format": FORMAT_NAME,
            "version": version,
            "exportedAt": exported_at,
            "appVersion": app_version,
            "kdf": kdf.model_dump(by_alias=True),
        }
    )


def _canonical(data: Any) -> bytes:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _checksum(payload: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(payload)).hexdigest()


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")

# endregion Helpers
