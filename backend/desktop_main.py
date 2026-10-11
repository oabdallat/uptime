from __future__ import annotations

import asyncio
import ctypes
import json
import os
import socket
import sys
import threading
import time
import urllib.request
from ctypes import wintypes
from pathlib import Path
from collections.abc import Callable
from typing import TYPE_CHECKING, Literal

import pystray
import uvicorn
import webview
from PIL import Image, ImageDraw, ImageOps

if TYPE_CHECKING:
    from webview import Window

_PORT_RETRY_COUNT = 5
_READY_TIMEOUT_SECONDS = 15.0


_DESIGN_SIZE = (1320, 860)
_MIN_SIZE = (1024, 640)
_SCREEN_FILL = (0.9, 0.85)
_SPI_GETWORKAREA = 0x0030


def _fit_window_to_screen() -> tuple[tuple[int, int], tuple[int, int]]:
    width, height = _DESIGN_SIZE
    try:
        screen = webview.screens[0]  # primary monitor
    except Exception:
        return _DESIGN_SIZE, _MIN_SIZE
    width = min(width, int(screen.width * _SCREEN_FILL[0]))
    height = min(height, int(screen.height * _SCREEN_FILL[1]))
    return (width, height), (min(_MIN_SIZE[0], width), min(_MIN_SIZE[1], height))


def _center_in_work_area(window: Window) -> None:
    try:
        work = wintypes.RECT()
        ctypes.windll.user32.SystemParametersInfoW(_SPI_GETWORKAREA, 0, ctypes.byref(work), 0)
        scale = webview.screens[0].scale
        x = work.left / scale + ((work.right - work.left) / scale - window.width) / 2
        y = work.top / scale + ((work.bottom - work.top) / scale - window.height) / 2
        window.move(int(x), int(y))
    except Exception:
        return


class LaunchApi:
    def __init__(self, token: str, api_base_url: str, data_dir: Path) -> None:
        self._token = token
        self._api_base_url = api_base_url
        self._data_dir = data_dir
        self._window: Window | None = None

    def get_token(self) -> str:
        return self._token

    def get_api_base_url(self) -> str:
        return self._api_base_url

    def pick_directory(self, start_dir: str | None = None) -> str | None:
        if self._window is None:
            return None
        result = self._window.create_file_dialog(webview.FileDialog.FOLDER, directory=start_dir or "")
        return result[0] if result else None

    def pick_file(self, start_dir: str | None = None, file_types: list[str] | None = None) -> str | None:
        if self._window is None:
            return None
        result = self._window.create_file_dialog(
            webview.FileDialog.OPEN, directory=start_dir or "",
            file_types=tuple(file_types or ()), allow_multiple=False,
        )
        return result[0] if result else None

    def pick_files(self, start_dir: str | None = None, file_types: list[str] | None = None) -> list[str] | None:
        if self._window is None:
            return None
        result = self._window.create_file_dialog(
            webview.FileDialog.OPEN, directory=start_dir or "",
            file_types=tuple(file_types or ()), allow_multiple=True,
        )
        return list(result) if result else None

    def save_file(self, suggested_name: str, content: str) -> Literal["saved", "cancelled", "error"]:
        if self._window is None:
            return "error"
        result = self._window.create_file_dialog(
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

    def open_data_folder(self) -> bool:
        if not self._data_dir.exists():
            return False
        os.startfile(self._data_dir)  # noqa: S606 — Windows-only desktop app, fixed local path
        return True


def _find_open_port(host: str, start_port: int) -> int:
    for port in range(start_port, start_port + _PORT_RETRY_COUNT + 1):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            if sock.connect_ex((host, port)) != 0:
                return port
    raise RuntimeError(f"No open port found near {start_port}")


def _start_api_server(host: str, port: int) -> uvicorn.Server:
    from src.api.app import app

    config = uvicorn.Config(app, host=host, port=port, log_level="info")
    server = uvicorn.Server(config)

    thread = threading.Thread(target=server.run, daemon=True, name="uvicorn")
    thread.start()
    return server


def _wait_until_ready(host: str, port: int, timeout_seconds: float = _READY_TIMEOUT_SECONDS) -> None:
    deadline = time.monotonic() + timeout_seconds
    url = f"http://{host}:{port}/health"
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0):  # noqa: S310 — localhost only
                return
        except Exception as exc:  # noqa: BLE001 — retry regardless of cause
            last_error = exc
            time.sleep(0.2)
    raise RuntimeError(f"Backend did not become ready in time: {last_error}")


def _call_api(method: str, base_url: str, token: str, path: str, timeout: float) -> dict | None:
    request = urllib.request.Request(  # noqa: S310 — localhost only
        f"{base_url}/api/v1{path}",
        data=b"{}" if method == "POST" else None,
        headers={"X-Launch-Token": token, "Content-Type": "application/json"},
        method=method,
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
            return json.load(response)
    except Exception:  # noqa: BLE001 — the caller treats "no answer" as "not done"
        return None


def _is_setup_completed(base_url: str, token: str) -> bool:
    request = urllib.request.Request(  # noqa: S310 — localhost only
        f"{base_url}/api/v1/setup", headers={"X-Launch-Token": token}
    )
    try:
        with urllib.request.urlopen(request, timeout=3.0) as response:  # noqa: S310
            return bool(json.load(response).get("isCompleted"))
    except Exception:  # noqa: BLE001 — can't tell, so show the window rather than hide it
        return False


_WM_NULL = 0x0000
_WM_RBUTTONUP = 0x0205
_TPM_RIGHTALIGN = 0x0008
_TPM_BOTTOMALIGN = 0x0020
_TPM_RETURNCMD = 0x0100


_APP_MODE_ALLOW_DARK = 1  # PreferredAppMode: follow the system's "app mode" setting
_UXTHEME_SET_PREFERRED_APP_MODE = 135
_UXTHEME_FLUSH_MENU_THEMES = 136


def _apply_menu_theme() -> None:
    try:
        uxtheme = ctypes.WinDLL("uxtheme")
        set_preferred_app_mode = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_int)(
            (_UXTHEME_SET_PREFERRED_APP_MODE, uxtheme)
        )
        flush_menu_themes = ctypes.WINFUNCTYPE(None)((_UXTHEME_FLUSH_MENU_THEMES, uxtheme))
        set_preferred_app_mode(_APP_MODE_ALLOW_DARK)
        flush_menu_themes()
    except (OSError, AttributeError):
        return


def _track_popup_menu(owner: int, hmenu: int) -> int:
    user32 = ctypes.WinDLL("user32")
    kernel32 = ctypes.WinDLL("kernel32")
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.c_void_p)
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.AttachThreadInput.argtypes = (wintypes.DWORD, wintypes.DWORD, wintypes.BOOL)
    user32.SetForegroundWindow.argtypes = (wintypes.HWND,)
    user32.TrackPopupMenuEx.argtypes = (
        wintypes.HMENU, wintypes.UINT, wintypes.INT, wintypes.INT, wintypes.HWND, ctypes.c_void_p,
    )
    user32.TrackPopupMenuEx.restype = ctypes.c_int
    user32.PostMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
    kernel32.GetCurrentThreadId.restype = wintypes.DWORD

    foreground = user32.GetForegroundWindow()
    this_thread = kernel32.GetCurrentThreadId()
    foreground_thread = user32.GetWindowThreadProcessId(foreground, None) if foreground else 0
    attached = bool(
        foreground_thread
        and foreground_thread != this_thread
        and user32.AttachThreadInput(this_thread, foreground_thread, True)
    )
    try:
        user32.SetForegroundWindow(owner)
    finally:
        if attached:
            user32.AttachThreadInput(this_thread, foreground_thread, False)

    point = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(point))
    index = user32.TrackPopupMenuEx(
        hmenu, _TPM_RIGHTALIGN | _TPM_BOTTOMALIGN | _TPM_RETURNCMD, point.x, point.y, owner, None,
    )
    user32.PostMessageW(owner, _WM_NULL, 0, 0)
    return index


_TRAY_IMAGE_SIZE = 256
_DRAW_SCALE = 4  # draw big, then shrink, so the edges stay clean at 16 px
_LOCK_AMBER = (245, 158, 11, 255)
_LOCK_OUTLINE = (30, 41, 59, 255)


def _load_tray_image(icon_path: Path) -> Image.Image:
    if icon_path.exists():
        return Image.open(icon_path).convert("RGBA").resize((_TRAY_IMAGE_SIZE, _TRAY_IMAGE_SIZE))
    return Image.new("RGBA", (_TRAY_IMAGE_SIZE, _TRAY_IMAGE_SIZE), (37, 99, 235, 255))


def _as_locked(image: Image.Image) -> Image.Image:
    size = image.width * _DRAW_SCALE
    big = image.resize((size, size), Image.Resampling.LANCZOS)
    red, green, blue, alpha = big.split()
    grey = ImageOps.grayscale(Image.merge("RGB", (red, green, blue))).point(lambda v: int(v * 0.55 + 90))
    canvas = Image.merge("RGBA", (grey, grey, grey, alpha.point(lambda v: int(v * 0.75))))

    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    cx, cy, unit = size * 0.5, size * 0.47, size * 0.034
    body = (cx - 5 * unit, cy - 0.2 * unit, cx + 5 * unit, cy + 7 * unit)
    shackle = (cx - 3.2 * unit, cy - 6.4 * unit, cx + 3.2 * unit, cy + 2.2 * unit)
    stroke = int(1.5 * unit)
    halo = 0.9 * unit
    draw.rounded_rectangle(
        (body[0] - halo, body[1] - halo, body[2] + halo, body[3] + halo),
        radius=unit + halo,
        fill=_LOCK_OUTLINE,
    )
    draw.arc(
        (shackle[0] - halo, shackle[1] - halo, shackle[2] + halo, shackle[3] + halo),
        180, 360, fill=_LOCK_OUTLINE, width=int(stroke + 2 * halo),
    )
    draw.arc(shackle, 180, 360, fill=_LOCK_AMBER, width=stroke)
    draw.rectangle((shackle[0], cy - 2.2 * unit, shackle[0] + stroke, cy), fill=_LOCK_AMBER)
    draw.rectangle((shackle[2] - stroke, cy - 2.2 * unit, shackle[2], cy), fill=_LOCK_AMBER)
    draw.rounded_rectangle(body, radius=unit, fill=_LOCK_AMBER)
    draw.ellipse((cx - 0.9 * unit, cy + 2 * unit, cx + 0.9 * unit, cy + 3.8 * unit), fill=_LOCK_OUTLINE)
    draw.rectangle((cx - 0.45 * unit, cy + 3 * unit, cx + 0.45 * unit, cy + 5.2 * unit), fill=_LOCK_OUTLINE)

    locked = Image.alpha_composite(canvas, layer)
    return locked.resize(image.size, Image.Resampling.LANCZOS)


class _TrayIcon(pystray.Icon):
    def _on_notify(self, wparam: int, lparam: int) -> None:
        if lparam == _WM_RBUTTONUP:
            self._update_menu()  # lock/unlock entries depend on the vault's state right now
        if not (lparam == _WM_RBUTTONUP and self._menu_handle):
            super()._on_notify(wparam, lparam)
            return

        from src.shared.logger import logger

        hmenu, descriptors = self._menu_handle
        _apply_menu_theme()
        index = _track_popup_menu(self._menu_hwnd, hmenu)
        logger.debug("Tray menu closed with selection {index}", index=index)
        if index > 0:
            try:
                descriptors[index - 1](self)
            except Exception:
                logger.exception("Tray menu action {index} failed", index=index)


class _WindowHost:
    def __init__(self, title: str, url: str, launch_api: LaunchApi) -> None:
        self._title = title
        self._url = url
        self._launch_api = launch_api
        self._lock = threading.Lock()
        self._window: Window | None = None
        self._open_requested = threading.Event()
        self._silent_lock = False
        self.quitting = threading.Event()

    @property
    def is_window_open(self) -> bool:
        with self._lock:
            return self._window is not None

    @property
    def is_lock_silent(self) -> bool:
        return self._silent_lock

    def create_window(self) -> None:
        (width, height), min_size = _fit_window_to_screen()
        window = webview.create_window(
            self._title,
            url=self._url,
            js_api=self._launch_api,
            width=width,
            height=height,
            min_size=min_size,
        )
        if window is None:
            raise RuntimeError("webview.create_window() failed to create a window, use build_desktop.py")
        window.events.shown += lambda: _center_in_work_area(window)
        window.events.closed += self._on_closed
        self._launch_api._window = window
        with self._lock:
            self._window = window

    def _on_closed(self) -> None:
        with self._lock:
            self._window = None
        self._launch_api._window = None

    def show(self) -> None:
        with self._lock:
            window = self._window
        if window is not None:
            window.show()
        else:
            self._open_requested.set()

    def wait_until_reopen_requested(self) -> None:
        while not self._open_requested.wait(0.5):  # short waits keep Ctrl+C responsive in dev
            pass
        self._open_requested.clear()

    def lock_vault_for_window_close(self) -> None:
        from src.infrastructure.tasks.vault_auto_lock_executor import lock_vault_on_window_close
        from src.shared.logger import logger

        self._silent_lock = True
        try:
            asyncio.run(lock_vault_on_window_close())
        except Exception:
            logger.exception("Could not apply the lock-on-window-close policy")
        finally:
            self._silent_lock = False

    def quit(self) -> None:
        self.quitting.set()
        self._open_requested.set()  # wake the main loop if no window is open
        with self._lock:
            window = self._window
        if window is not None:
            window.destroy()


_TRAY_TITLE = "Uptime"
_TRAY_TITLE_LOCKED = "Uptime — locked"


def _announce_locked(icon: pystray.Icon) -> None:
    icon.notify(
        "Open Uptime and unlock it to resume checks that use stored credentials and email notifications. Choose Unlock from the tray menu.",
        "Uptime is locked",
    )


def _build_tray_icon(
    host: _WindowHost,
    server: uvicorn.Server,
    image: Image.Image,
    is_locked: Callable[[], bool],
    can_lock: Callable[[], bool],
    unlock: Callable[[], None],
    lock: Callable[[], None],
) -> pystray.Icon:

    def _show(_icon: pystray.Icon, _item: pystray.MenuItem) -> None:
        host.show()

    def _quit(icon: pystray.Icon, _item: pystray.MenuItem) -> None:
        icon.stop()
        server.should_exit = True
        host.quit()

    def _unlock(_icon: pystray.Icon, _item: pystray.MenuItem) -> None:
        threading.Thread(target=unlock, daemon=True, name="tray-unlock").start()

    def _lock(_icon: pystray.Icon, _item: pystray.MenuItem) -> None:
        threading.Thread(target=lock, daemon=True, name="tray-lock").start()

    menu = pystray.Menu(
        pystray.MenuItem("Open Uptime", _show, default=True),
        pystray.MenuItem("Unlock", _unlock, visible=lambda _item: is_locked()),
        pystray.MenuItem("Lock", _lock, visible=lambda _item: not is_locked() and can_lock()),
        pystray.MenuItem("Quit", _quit),
    )
    return _TrayIcon("uptime", image, _TRAY_TITLE, menu)


def main() -> None:
    from src.application.common.constants.path import (
        BACKEND_DIR,
        DATA_DIR,
        FRONTEND_DIST_DIR,
        LOCAL_STATE_DIR,
    )
    from src.infrastructure.services.security.key_holder import key_holder
    from src.infrastructure.services.security.launch_token import get_launch_token
    from src.infrastructure.services.system.autostart_service import TRAY_FLAG
    from src.infrastructure.services.system.os_notifier import register_os_notification_sink
    from src.shared.configuration import get_config
    from src.shared.logger import logger

    config = get_config()
    host = config.network.host
    port = _find_open_port(host, config.network.port)

    server = _start_api_server(host, port)
    _wait_until_ready(host, port)
    logger.info("API server ready on {host}:{port}", host=host, port=port)

    index_path = FRONTEND_DIST_DIR / "index.html"
    if not index_path.exists():
        raise RuntimeError(
            f"Frontend build not found at {index_path} — run .scripts/build_desktop.py first"
        )

    icon_path = BACKEND_DIR / "assets" / "icon.ico"
    app_base_url = f"http://{host}:{port}"
    launch_api = LaunchApi(token=get_launch_token(), api_base_url=f"{app_base_url}/api/v1", data_dir=DATA_DIR)

    host = _WindowHost(config.general.name, f"{app_base_url}/", launch_api)

    def _unlock_from_tray() -> None:
        token = launch_api.get_token()
        status = _call_api("GET", app_base_url, token, "/vault/status", 3.0)
        if status is None or status.get("unlockMethod") != "windows":
            host.show()
            return
        if _call_api("POST", app_base_url, token, "/vault/unlock/windows", 300.0) is None:
            tray_icon.notify("Windows could not confirm it is you, so Uptime is still locked.", "Uptime")

    def _can_lock() -> bool:
        status = _call_api("GET", app_base_url, launch_api.get_token(), "/vault/status", 1.0)
        return bool(status and status.get("isProtected"))

    def _lock_from_tray() -> None:
        _call_api("POST", app_base_url, launch_api.get_token(), "/vault/lock", 5.0)

    tray_image = _load_tray_image(icon_path)
    locked_tray_image = _as_locked(tray_image)
    tray_icon = _build_tray_icon(
        host,
        server,
        tray_image,
        lambda: not key_holder.is_unlocked(),
        _can_lock,
        _unlock_from_tray,
        _lock_from_tray,
    )

    tray_requested = TRAY_FLAG in sys.argv[1:]
    setup_completed = _is_setup_completed(app_base_url, launch_api.get_token()) if tray_requested else None
    start_in_tray = tray_requested and bool(setup_completed)
    logger.info(
        "Starting {mode} (tray flag: {flag}, setup completed: {setup})",
        mode="in the tray" if start_in_tray else "with the window",
        flag=tray_requested,
        setup=setup_completed,
    )

    def _on_vault_lock_state(is_unlocked: bool) -> None:
        tray_icon.title = _TRAY_TITLE if is_unlocked else _TRAY_TITLE_LOCKED
        tray_icon.icon = tray_image if is_unlocked else locked_tray_image
        tray_icon.update_menu()

        if not is_unlocked and not host.is_window_open and not host.is_lock_silent:
            _announce_locked(tray_icon)

    def _on_tray_ready(icon: pystray.Icon) -> None:
        icon.visible = True
        register_os_notification_sink(lambda title, message: icon.notify(message, title))
        if not key_holder.is_unlocked():
            icon.title = _TRAY_TITLE_LOCKED
            icon.icon = locked_tray_image
            if start_in_tray:
                _announce_locked(icon)

    key_holder.add_listener(_on_vault_lock_state)
    threading.Thread(
        target=tray_icon.run, kwargs={"setup": _on_tray_ready}, daemon=True, name="tray-icon"
    ).start()

    if not start_in_tray:
        host.show()

    webview_storage = LOCAL_STATE_DIR / "webview"
    while True:
        host.wait_until_reopen_requested()  # idle in the tray until the window is wanted or we quit
        if host.quitting.is_set():
            break
        host.create_window()
        webview.start(
            icon=str(icon_path) if icon_path.exists() else None,
            private_mode=False,
            storage_path=str(webview_storage),
        )
        if not host.quitting.is_set():
            host.lock_vault_for_window_close()

    tray_icon.stop()
    server.should_exit = True
    logger.info("Desktop app shut down")


if __name__ == "__main__":
    main()
