"""An unprotected vault's key is sealed to where the app runs: a Windows account, or a server's secret."""

import sys

import pytest

from src.infrastructure.services.security.dpapi_key_protector import DpapiKeyProtector
from src.infrastructure.services.security.server_key_protector import ServerKeyProtector
from src.infrastructure.services.security.server_secret import SECRET_ENV, _load_secret
from src.infrastructure.services.security.vault_crypto_service import (
    VaultCryptoService,
    create_machine_key_protector,
)


@pytest.fixture
def server_secret(monkeypatch: pytest.MonkeyPatch):
    def use(value: str) -> None:
        monkeypatch.setenv(SECRET_ENV, value)
        _load_secret.cache_clear()

    yield use
    monkeypatch.undo()
    _load_secret.cache_clear()


@pytest.mark.skipif(sys.platform != "win32", reason="DPAPI is Windows only")
def test_desktop_seals_to_the_windows_account():
    assert isinstance(create_machine_key_protector(), DpapiKeyProtector)


@pytest.mark.skipif(sys.platform == "win32", reason="the keyring protector is for Linux")
def test_linux_desktop_seals_with_the_system_keyring():
    from src.infrastructure.services.security.secret_service_key_protector import SecretServiceKeyProtector

    assert isinstance(create_machine_key_protector(), SecretServiceKeyProtector)


def test_server_seals_with_its_own_secret(server_mode: None):
    assert isinstance(create_machine_key_protector(), ServerKeyProtector)


def test_server_key_round_trips(server_secret):
    server_secret("a" * 40)
    protector = ServerKeyProtector()

    assert protector.unprotect(protector.protect(b"the data key")) == b"the data key"


def test_a_different_server_secret_cannot_open_it(server_secret):
    server_secret("a" * 40)
    sealed = ServerKeyProtector().protect(b"the data key")

    server_secret("b" * 40)

    assert ServerKeyProtector().unprotect(sealed) is None


def test_server_key_rejects_garbage(server_secret):
    server_secret("a" * 40)

    assert ServerKeyProtector().unprotect("not a fernet token") is None


def test_server_has_no_legacy_keyfile_to_migrate(server_secret):
    server_secret("a" * 40)
    crypto = VaultCryptoService(ServerKeyProtector())

    assert ServerKeyProtector().legacy_keyfile_paths == ()
    assert crypto.migrate_legacy_keyfile_dek("anything") is None


def test_crypto_service_uses_the_protector_it_is_given(server_secret):
    server_secret("a" * 40)
    crypto = VaultCryptoService(ServerKeyProtector())

    sealed = crypto.protect_with_machine_key(b"dek")

    assert crypto.unprotect_with_machine_key(sealed) == b"dek"
    assert crypto.unprotect_with_machine_key(crypto.make_machine_key_check()) == b"uptime-vault-check-v1"


def test_a_server_secret_that_is_too_short_is_refused(server_secret):
    server_secret("too short")

    with pytest.raises(RuntimeError):
        ServerKeyProtector().protect(b"x")
