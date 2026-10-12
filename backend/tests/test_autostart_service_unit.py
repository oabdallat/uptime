import sys
import uuid

import pytest

from src.infrastructure.services.system.autostart_service import TRAY_FLAG, WindowsAutostartService

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows registry only")

_TEST_KEY_ROOT = r"Software\UptimeTests"


@pytest.fixture
def run_key():
    import winreg

    path = rf"{_TEST_KEY_ROOT}\{uuid.uuid4().hex}"
    yield path
    for p in (path, _TEST_KEY_ROOT):
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, p)
        except OSError:
            pass


def _make(run_key: str, *, available: bool = True) -> WindowsAutostartService:
    return WindowsAutostartService(run_key_path=run_key, value_name="UptimeTest", available=available)


def test_starts_disabled(run_key: str):
    assert _make(run_key).is_enabled() is False


def test_enable_then_disable_round_trip(run_key: str):
    service = _make(run_key)

    service.set_enabled(True)
    assert service.is_enabled() is True

    service.set_enabled(False)
    assert service.is_enabled() is False


def test_enabled_entry_launches_this_executable_in_the_tray(run_key: str):
    import winreg

    _make(run_key).set_enabled(True)

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_key) as key:
        value, _ = winreg.QueryValueEx(key, "UptimeTest")
    assert value == f'"{sys.executable}" {TRAY_FLAG}'


def test_disabling_when_already_off_is_a_no_op(run_key: str):
    service = _make(run_key)
    service.set_enabled(False)  # the key doesn't even exist yet
    assert service.is_enabled() is False


def test_unavailable_service_reports_disabled_even_with_an_entry(run_key: str):
    _make(run_key).set_enabled(True)
    assert _make(run_key, available=False).is_enabled() is False
