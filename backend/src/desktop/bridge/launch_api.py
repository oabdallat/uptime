import os
import threading
import webbrowser
from pathlib import Path
from collections.abc import Callable
from typing import Literal
from urllib.parse import urlparse

import webview

from src.desktop.window.geometry import primary_screen_scale
from src.desktop.window.loading import Theme
from src.desktop.window.session import WindowSession

_EXTERNAL_HOST = "github.com"
_EXTERNAL_REPO_PATH = "/oabdallat/uptime"  # the only place the app links to
_RESIZE_EDGES = frozenset(
    {"left", "right", "top", "bottom", "top-left", "top-right", "bottom-left", "bottom-right"}
)


class LaunchApi:
    def __init__(
        self,
        token: str,
        api_base_url: str,
        data_dir: Path,
        session: WindowSession,
        save_theme: Callable[[Theme], None],
    ) -> None:
        self._save_theme = save_theme
        self._token = token
        self._api_base_url = api_base_url
        self._data_dir = data_dir
        self._session = session

    def get_token(self) -> str:
        return self._token

    def get_api_base_url(self) -> str:
        return self._api_base_url

    def set_theme(self, theme: str) -> bool:
        if theme == "dark":
            self._save_theme("dark")
        elif theme == "light":
            self._save_theme("light")
        else:
            return False
        return True

    def pick_directory(self, start_dir: str | None = None) -> str | None:
        if self._session.window is None:
            return None
        result = self._session.window.create_file_dialog(webview.FileDialog.FOLDER, directory=start_dir or "")
        return result[0] if result else None

    def pick_file(self, start_dir: str | None = None, file_types: list[str] | None = None) -> str | None:
        if self._session.window is None:
            return None
        result = self._session.window.create_file_dialog(
            webview.FileDialog.OPEN, directory=start_dir or "",
            file_types=tuple(file_types or ()), allow_multiple=False,
        )
        return result[0] if result else None

    def pick_files(self, start_dir: str | None = None, file_types: list[str] | None = None) -> list[str] | None:
        if self._session.window is None:
            return None
        result = self._session.window.create_file_dialog(
            webview.FileDialog.OPEN, directory=start_dir or "",
            file_types=tuple(file_types or ()), allow_multiple=True,
        )
        return list(result) if result else None

    def save_file(self, suggested_name: str, content: str) -> Literal["saved", "cancelled", "error"]:
        if self._session.window is None:
            return "error"
        result = self._session.window.create_file_dialog(
            webview.FileDialog.SAVE,
            save_filename=Path(suggested_name).name,
            file_types=("Uptime export (*.uptime)",),
        )
        if not result:
            return "cancelled"
        path = Path(result if isinstance(result, str) else result[0])
        if not path.suffix:
            path = path.with_suffix(".uptime")
        try:
            path.write_text(content, encoding="utf-8")
        except OSError:
            return "error"
        return "saved"

    def open_external(self, url: str) -> bool:
        parsed = urlparse(url)
        if parsed.scheme != "https" or parsed.netloc != _EXTERNAL_HOST:
            return False
        if parsed.path != _EXTERNAL_REPO_PATH and not parsed.path.startswith(_EXTERNAL_REPO_PATH + "/"):
            return False
        return webbrowser.open(url)

    def open_data_folder(self) -> bool:
        if not self._data_dir.exists():
            return False
        os.startfile(self._data_dir)  # noqa: S606 — Windows-only desktop app, fixed local path
        return True

    # region Window chrome (the frontend draws the title bar)

    def window_minimize(self) -> None:
        if self._session.window is not None:
            self._session.window.minimize()

    def window_toggle_maximize(self) -> bool:
        window = self._session.window
        if window is None:
            return False
        if self._session.maximized:
            window.restore()
        else:
            window.maximize()
        return self._session.maximized

    def window_is_maximized(self) -> bool:
        return self._session.maximized

    def window_close(self) -> None:
        if self._session.window is not None:
            self._session.window.destroy()

    def window_begin_drag(self) -> None:
        window = self._session.window
        if self._session.hwnd is None or window is None:
            return
        from src.desktop.win32.pointer import drag_with_cursor  # Windows only

        threading.Thread(
            target=drag_with_cursor,
            args=(self._session.hwnd, self._session.maximized, window.restore),
            daemon=True,
            name="window-drag",
        ).start()

    def window_begin_resize(self, edge: str) -> None:
        if self._session.hwnd is None or self._session.maximized or edge not in _RESIZE_EDGES:
            return
        from src.desktop.win32.pointer import resize_with_cursor  # Windows only

        scale = primary_screen_scale()
        min_width, min_height = self._session.min_size
        threading.Thread(
            target=resize_with_cursor,
            args=(self._session.hwnd, edge, (int(min_width * scale), int(min_height * scale))),
            daemon=True,
            name="window-resize",
        ).start()

    # endregion
