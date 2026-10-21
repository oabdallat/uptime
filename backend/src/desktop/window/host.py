from __future__ import annotations

import json
import threading
from typing import TYPE_CHECKING, Any

import webview

from src.desktop.server import BackendBoot
from src.desktop.win32.window_frame import enable_native_window_animations
from src.desktop.window.geometry import (
    center_in_work_area,
    fit_window_to_screen,
    primary_screen_size,
)
from src.desktop.window.loading import build_error_html, build_loading_html
from src.desktop.window.session import WindowSession
from src.desktop.window.state_store import WindowStateStore

if TYPE_CHECKING:
    from webview import Window

_OFFSCREEN = -10000  # minimized windows report a position near -32000


def _native_form(window: Window) -> Any:
    form = window.native  # the WinForms Form, set once the GUI has created the window
    if form is None:
        raise RuntimeError("The native window is not created yet")
    return form


class WindowHost:
    def __init__(
        self,
        title: str,
        url: str,
        js_api: object,
        session: WindowSession,
        store: WindowStateStore,
        boot: BackendBoot,
    ) -> None:
        self._boot = boot
        self._boot_pending = False
        self._title = title
        self._url = url
        self._js_api = js_api
        self._session = session
        self._store = store
        self._last_size: tuple[int, int] | None = None
        self._last_position: tuple[int, int] | None = None
        self._previous_position: tuple[int, int] | None = None
        self._restore_maximized = False
        self._has_saved_position = False
        self._lock = threading.Lock()
        self._open_requested = threading.Event()
        self._silent_lock = False
        self._user_resize_enabled = False
        self._window_proc: Any = None  # keeps the subclass callback alive (even past `closed`: the window is still tearing down)
        self.quitting = threading.Event()

    @property
    def is_window_open(self) -> bool:
        with self._lock:
            return self._session.window is not None

    @property
    def is_lock_silent(self) -> bool:
        return self._silent_lock

    # region Creating the window

    def create_window(self) -> None:
        (width, height), min_size = fit_window_to_screen()
        saved = self._store.load(primary_screen_size())
        position = saved.position if saved else None
        if saved:
            width, height = saved.size
            min_size = (min(min_size[0], width), min(min_size[1], height))
        self._has_saved_position = position is not None
        self._restore_maximized = saved.maximized if saved else False
        self._last_size = None
        self._last_position = None
        self._previous_position = None
        self._user_resize_enabled = False
        self._boot_pending = not self._boot.ready.is_set()
        app_ready = self._boot.ready.is_set() and not self._boot.failed
        theme = self._store.load_theme()
        window = webview.create_window(
            self._title,
            url=self._url if app_ready else None,
            html=None if app_ready else (build_error_html(theme) if self._boot.failed else build_loading_html(theme)),
            js_api=self._js_api,
            width=width,
            height=height,
            x=position[0] if position else None,
            y=position[1] if position else None,
            min_size=min_size,
            frameless=True,  # the title bar and resize edges are drawn by the frontend
            easy_drag=False,  # dragging is `window_begin_drag`, started by the frontend's title bar
        )
        if window is None:
            raise RuntimeError("webview.create_window() failed to create a window, use build_desktop.py")
        window.events.shown += lambda: self._on_shown(window)
        window.events.resized += self._on_resized
        window.events.moved += self._on_moved
        window.events.closed += self._on_closed
        window.events.maximized += self._on_maximized
        window.events.restored += self._on_restored
        self._session.maximized = False
        self._session.min_size = min_size
        with self._lock:
            self._session.window = window

    # endregion

    # region Window events

    def _swap_in_app(self, window: Window) -> None:
        self._boot.ready.wait()
        if self._session.window is not window:
            return  # closed while booting
        if self._boot.failed:
            window.load_html(build_error_html(self._store.load_theme()))
        else:
            window.evaluate_js(f"location.replace({json.dumps(self._url)})")

    def _on_shown(self, window: Window) -> None:
        if self._boot_pending:
            self._boot_pending = False
            threading.Thread(target=self._swap_in_app, args=(window,), daemon=True, name="swap-in-app").start()
        if not self._has_saved_position:
            center_in_work_area(window)
        try:
            hwnd = int(_native_form(window).Handle.ToInt64())
            self._session.hwnd = hwnd
            self._window_proc = enable_native_window_animations(hwnd)
        except Exception:
            self._session.hwnd = None
        self._user_resize_enabled = True  # moves/resizes before this are our own layout, not the user's
        self._last_size = (window.width, window.height)  # so a plain move or maximize is saved with a size too
        if self._restore_maximized:
            window.maximize()  # after the frame hook, so the taskbar stays visible

    def _on_resized(self, width: int, height: int) -> None:
        if self._session.window is None or not self._user_resize_enabled:
            return
        if self._session.maximized:  # keep the last normal size, not the maximized one
            return
        self._last_size = (width, height)

    def _on_maximized(self) -> None:
        self._session.maximized = True
        self._last_position = self._previous_position

    def _on_restored(self) -> None:
        self._session.maximized = False

    def _on_moved(self, x: int, y: int) -> None:
        if not self._user_resize_enabled or self._session.maximized or x < _OFFSCREEN:
            return  # a maximized or minimized window's position is not where it lives
        self._previous_position, self._last_position = self._last_position, (x, y)

    def _on_closed(self) -> None:
        self._store.save(self._last_size, self._last_position, self._session.maximized)
        with self._lock:
            self._session.window = None
        self._session.hwnd = None

    # endregion

    # region Open / lock / quit

    def show(self) -> None:
        with self._lock:
            window = self._session.window
        if window is not None:
            window.show()
        else:
            self._open_requested.set()

    def wait_until_reopen_requested(self) -> None:
        while not self._open_requested.wait(0.5):  # short waits keep Ctrl+C responsive in dev
            pass
        self._open_requested.clear()

    def lock_vault_for_window_close(self) -> None:
        from src.infrastructure.database.core import run_in_isolated_loop
        from src.infrastructure.tasks.vault_auto_lock_executor import lock_vault_on_window_close
        from src.shared.logger import logger

        self._silent_lock = True
        try:
            run_in_isolated_loop(lock_vault_on_window_close)
        except Exception:
            logger.exception("Could not apply the lock-on-window-close policy")
        finally:
            self._silent_lock = False

    def quit(self) -> None:
        self.quitting.set()
        self._open_requested.set()  # wake the main loop if no window is open
        with self._lock:
            window = self._session.window
        if window is not None:
            window.destroy()

    # endregion
