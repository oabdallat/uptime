import sys

from src.application.common.constants.path import IS_PACKAGED
from src.application.interfaces.i_autostart_service import IAutostartService

if sys.platform == "win32":
    import winreg

TRAY_FLAG = "--tray"

RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE_NAME = "Uptime"


class WindowsAutostartService(IAutostartService):
    def __init__(
        self,
        *,
        run_key_path: str = RUN_KEY_PATH,
        value_name: str = RUN_VALUE_NAME,
        available: bool = sys.platform == "win32" and IS_PACKAGED,
    ) -> None:
        self._run_key_path = run_key_path
        self._value_name = value_name
        self._available = available

    def is_available(self) -> bool:
        return self._available

    def is_enabled(self) -> bool:
        if not self._available:
            return False
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self._run_key_path) as key:
                winreg.QueryValueEx(key, self._value_name)
        except FileNotFoundError:
            return False
        return True

    def set_enabled(self, enabled: bool) -> None:
        if enabled:
            command = f'"{sys.executable}" {TRAY_FLAG}'
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, self._run_key_path) as key:
                winreg.SetValueEx(key, self._value_name, 0, winreg.REG_SZ, command)
            return
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, self._run_key_path, 0, winreg.KEY_SET_VALUE
            ) as key:
                winreg.DeleteValue(key, self._value_name)
        except FileNotFoundError:
            pass  # already off
