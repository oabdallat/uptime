import base64
import json

import pytest

from src.application.common.data_transfer.envelope import DataFileCodec, DecodedFile
from src.application.common.failure import Failure
from src.application.dto.data_transfer.payload import (
    ExportedEnvironment,
    ExportedMonitoring,
    ExportedProject,
    ExportPayload,
)
from src.i18n.keys import Keys
from src.infrastructure.services.security.export_crypto_service import ExportCryptoService

PASSWORD = "correct horse battery staple"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def codec() -> DataFileCodec:
    return DataFileCodec(crypto=ExportCryptoService(), app_version="9.9.9")


@pytest.fixture
def payload() -> ExportPayload:
    return ExportPayload(
        projects=[
            ExportedProject(
                ref="p1",
                name="Very Secret Project Name",
                monitoring=ExportedMonitoring(
                    environments=[
                        ExportedEnvironment(name="Prod", base_url="https://api.example.com", is_default=True)
                    ]
                ),
            )
        ]
    )


def _tamper(content: str, mutate) -> str:
    data = json.loads(content)
    mutate(data)
    return json.dumps(data)


# region Round trips

@pytest.mark.anyio
async def test_plain_round_trip(codec: DataFileCodec, payload: ExportPayload):
    content = await codec.encode(payload, None)
    result = await codec.decode(content, None)
    assert isinstance(result, DecodedFile)
    assert result.header.encrypted is False
    assert result.payload == payload


@pytest.mark.anyio
async def test_encrypted_round_trip(codec: DataFileCodec, payload: ExportPayload):
    content = await codec.encode(payload, PASSWORD)
    result = await codec.decode(content, PASSWORD)
    assert isinstance(result, DecodedFile)
    assert result.header.encrypted is True
    assert result.header.app_version == "9.9.9"
    assert result.payload == payload


@pytest.mark.anyio
async def test_encrypted_file_leaks_no_payload_content(codec: DataFileCodec, payload: ExportPayload):
    content = await codec.encode(payload, PASSWORD)
    assert "Very Secret Project Name" not in content
    assert "api.example.com" not in content
    assert PASSWORD not in content


@pytest.mark.anyio
async def test_each_export_uses_a_fresh_salt_and_nonce(codec: DataFileCodec, payload: ExportPayload):
    first = json.loads(await codec.encode(payload, PASSWORD))
    second = json.loads(await codec.encode(payload, PASSWORD))
    assert first["kdf"]["salt"] != second["kdf"]["salt"]
    assert first["cipher"]["nonce"] != second["cipher"]["nonce"]
    assert first["ciphertext"] != second["ciphertext"]


@pytest.mark.anyio
async def test_password_is_unicode_normalised(codec: DataFileCodec, payload: ExportPayload):
    composed, decomposed = "pässwörd-für-export", "pässwörd-für-export"
    content = await codec.encode(payload, composed)
    assert isinstance(await codec.decode(content, decomposed), DecodedFile)

# endregion Round trips


# region Wrong password / tampering

@pytest.mark.anyio
async def test_wrong_password_fails(codec: DataFileCodec, payload: ExportPayload):
    content = await codec.encode(payload, PASSWORD)
    result = await codec.decode(content, "not the password at all")
    assert result == Failure(Keys.data_transfer.decryption_failed)


@pytest.mark.anyio
async def test_missing_password_is_reported_distinctly(codec: DataFileCodec, payload: ExportPayload):
    content = await codec.encode(payload, PASSWORD)
    assert await codec.decode(content, None) == Failure(Keys.data_transfer.password_required)


@pytest.mark.anyio
async def test_tampered_ciphertext_fails(codec: DataFileCodec, payload: ExportPayload):
    content = await codec.encode(payload, PASSWORD)

    def flip(data: dict) -> None:
        raw = bytearray(base64.b64decode(data["ciphertext"]))
        raw[0] ^= 0x01
        data["ciphertext"] = base64.b64encode(bytes(raw)).decode()

    assert await codec.decode(_tamper(content, flip), PASSWORD) == Failure(
        Keys.data_transfer.decryption_failed
    )


@pytest.mark.anyio
@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d.update(exportedAt="1999-01-01T00:00:00+00:00"),
        lambda d: d.update(appVersion="0.0.1"),
        lambda d: d["kdf"].update(timeCost=d["kdf"]["timeCost"] + 1),
    ],
    ids=["exportedAt", "appVersion", "kdf-parameters"],
)
async def test_tampered_header_is_authenticated(codec: DataFileCodec, payload: ExportPayload, mutate):
    content = await codec.encode(payload, PASSWORD)
    assert await codec.decode(_tamper(content, mutate), PASSWORD) == Failure(
        Keys.data_transfer.decryption_failed
    )


@pytest.mark.anyio
async def test_tampered_plain_payload_fails_checksum(codec: DataFileCodec, payload: ExportPayload):
    content = await codec.encode(payload, None)
    tampered = _tamper(content, lambda d: d["payload"]["projects"][0].update(name="Changed"))
    assert await codec.decode(tampered, None) == Failure(Keys.data_transfer.invalid_file)

# endregion Wrong password / tampering


# region Hostile / malformed files

@pytest.mark.anyio
@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d["kdf"].update(memoryCostKib=64 * 1024 * 1024),  # 64 GiB
        lambda d: d["kdf"].update(timeCost=10_000),
        lambda d: d["kdf"].update(parallelism=10_000),
        lambda d: d["kdf"].update(name="pbkdf2"),
        lambda d: d["cipher"].update(name="rot13"),
        lambda d: d["cipher"].update(nonce="AAAA"),
        lambda d: d["kdf"].update(salt="!!!not-base64!!!"),
        lambda d: d["kdf"].update(salt="AAAA"),
    ],
    ids=["memory-bomb", "time-bomb", "lanes-bomb", "kdf-name", "cipher-name", "short-nonce", "bad-salt", "short-salt"],
)
async def test_hostile_kdf_or_cipher_parameters_are_rejected_before_any_work(
    codec: DataFileCodec, payload: ExportPayload, mutate
):
    content = await codec.encode(payload, PASSWORD)
    result = await codec.decode(_tamper(content, mutate), PASSWORD)
    assert result == Failure(Keys.data_transfer.invalid_file)


@pytest.mark.anyio
@pytest.mark.parametrize(
    "content",
    ["", "not json", "[]", "null", '{"format": "something-else", "version": 1}', '{"format": "uptime-export"}'],
)
async def test_garbage_is_invalid_file(codec: DataFileCodec, content: str):
    assert await codec.decode(content, None) == Failure(Keys.data_transfer.invalid_file)


@pytest.mark.anyio
async def test_newer_format_version_is_reported_distinctly(codec: DataFileCodec, payload: ExportPayload):
    content = await codec.encode(payload, None)
    assert await codec.decode(_tamper(content, lambda d: d.update(version=99)), None) == Failure(
        Keys.data_transfer.unsupported_version
    )


@pytest.mark.anyio
async def test_deeply_nested_json_does_not_crash(codec: DataFileCodec):
    assert await codec.decode("[" * 100_000, None) == Failure(Keys.data_transfer.invalid_file)


@pytest.mark.anyio
async def test_payload_violating_the_schema_is_rejected(codec: DataFileCodec, payload: ExportPayload):
    content = await codec.encode(payload, None)

    def break_url(data: dict) -> None:
        env = data["payload"]["projects"][0]["monitoring"]["environments"][0]
        env["baseUrl"] = "file:///etc/passwd"
        data["checksum"] = _recompute_checksum(data["payload"])

    assert await codec.decode(_tamper(content, break_url), None) == Failure(
        Keys.data_transfer.invalid_file
    )


def _recompute_checksum(payload: dict) -> str:
    import hashlib

    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "sha256:" + hashlib.sha256(canonical.encode()).hexdigest()


@pytest.mark.anyio
async def test_peek_needs_no_password(codec: DataFileCodec, payload: ExportPayload):
    header = codec.peek(await codec.encode(payload, PASSWORD))
    assert not isinstance(header, Failure)
    assert header.encrypted is True

# endregion Hostile / malformed files
