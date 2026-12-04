import sys
from pathlib import Path
from typing import Any, cast

import pytest

from src.infrastructure.services.system.autostart_service import TRAY_FLAG

if sys.platform == "win32":
    pytest.skip("Linux desktop support", allow_module_level=True)


class _Keyring:
    def __init__(self) -> None:
        self.entries: dict = {}

    def get_password(self, service: str, user: str) -> str | None:
        return self.entries.get((service, user))

    def set_password(self, service: str, user: str, value: str) -> None:
        self.entries[(service, user)] = value


class _DeadKeyring(_Keyring):
    def get_password(self, service: str, user: str) -> str | None:
        raise RuntimeError("locked")  # not keyring.errors: keyring is not installed on Windows, where ty runs


def _protector(keyring: Any):
    from src.infrastructure.services.security.secret_service_key_protector import SecretServiceKeyProtector

    return SecretServiceKeyProtector(keyring)


def test_the_keyring_key_is_created_once_and_reused():
    keyring = _Keyring()
    first = _protector(keyring).protect(b"one")
    second = _protector(keyring).protect(b"two")

    assert len(keyring.entries) == 1
    assert _protector(keyring).unprotect(first) == b"one"
    assert _protector(keyring).unprotect(second) == b"two"


def test_data_from_another_keyring_cannot_be_opened_and_no_key_is_made():
    sealed = _protector(_Keyring()).protect(b"secret")
    empty = _Keyring()

    assert _protector(empty).unprotect(sealed) is None
    assert empty.entries == {}


def test_a_locked_keyring_raises_instead_of_looking_like_another_account():
    with pytest.raises(OSError):
        _protector(_DeadKeyring()).unprotect("anything")


def _autostart(tmp_path: Path, **kwargs):
    from src.infrastructure.services.system.linux_autostart_service import LinuxAutostartService

    return LinuxAutostartService(
        entry_path=tmp_path / "autostart" / "uptime.desktop", marker_path=tmp_path / "marker", available=True, **kwargs
    )


def test_autostart_writes_and_removes_the_desktop_entry(tmp_path: Path):
    service = _autostart(tmp_path, flatpak=False)

    service.set_enabled(True)
    assert service.is_enabled()
    assert TRAY_FLAG in (tmp_path / "autostart" / "uptime.desktop").read_text()

    service.set_enabled(False)
    assert not service.is_enabled()


def test_flatpak_autostart_goes_through_the_portal_and_a_refusal_changes_nothing(tmp_path: Path):
    asked: list[bool] = []
    granted = _autostart(tmp_path, flatpak=True, portal=lambda on: asked.append(on) or True)
    granted.set_enabled(True)
    assert granted.is_enabled() and asked == [True]

    with pytest.raises(OSError):
        _autostart(tmp_path, flatpak=True, portal=lambda _: False).set_enabled(False)
    assert granted.is_enabled()


def test_a_second_launch_asks_the_first_to_show(tmp_path: Path):
    import threading

    from src.desktop.linux.single_instance import SingleInstance

    first, shown = SingleInstance(tmp_path), threading.Event()
    assert first.acquire()
    first.on_second_launch(shown.set)

    assert not SingleInstance(tmp_path).acquire()
    assert shown.wait(2)


@pytest.mark.anyio
async def test_a_locked_keyring_leaves_the_vault_locked_instead_of_stopping_startup():
    from src.application.commands.vault import BootstrapVaultCommand, BootstrapVaultCommandHandler
    from src.infrastructure.services.security.vault_crypto_service import VaultCryptoService

    saved: list = []

    class _NoVault:
        async def get(self):
            return None

        async def save(self, vault):
            saved.append(vault)

    handler = BootstrapVaultCommandHandler(_NoVault(), VaultCryptoService(_protector(_DeadKeyring())))
    await handler.handle(BootstrapVaultCommand())

    assert saved == []


def test_the_port_can_be_taken_again_right_after_a_connection_closed():
    import socket

    from src.desktop.server import bind_open_socket

    first = bind_open_socket("127.0.0.1", 47310)
    port = first.getsockname()[1]
    client = socket.create_connection(("127.0.0.1", port))
    accepted, _ = first.accept()
    accepted.close()  # the server closes first, leaving the port in TIME_WAIT
    client.close()
    first.close()

    second = bind_open_socket("127.0.0.1", port)
    assert second.getsockname()[1] == port
    second.close()


def test_a_close_hides_again_once_a_cancelled_log_out_has_passed(monkeypatch: pytest.MonkeyPatch):
    from src.desktop.linux import window as module

    now = [1000.0]
    monkeypatch.setattr(module.time, "monotonic", lambda: now[0])
    hidden: list[bool] = []
    host = module.LinuxWindow(cast(Any, None), cast(Any, None), lambda: True, lambda: None)
    monkeypatch.setattr(host, "_hide", lambda: hidden.append(True))

    host.session_is_ending()
    assert host.on_closing() is None

    host.quitting.clear()
    now[0] += module.SESSION_END_SECONDS + 1
    assert host.on_closing() is False and hidden == [True]
