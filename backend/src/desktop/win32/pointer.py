import ctypes
import time
from collections.abc import Callable
from ctypes import wintypes

from src.desktop.win32.constants import SWP_NOACTIVATE, SWP_NOSIZE, SWP_NOZORDER, VK_LBUTTON
from src.desktop.win32.user32 import user32

_POLL_SECONDS = 0.008
_DRAG_GRAB_Y = 18  # px below the top edge where the cursor holds a window pulled out of maximized
_RESTORE_WAIT_SECONDS = 0.6


def _window_rect(hwnd: int) -> wintypes.RECT:
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    return rect


def _cursor_pos() -> wintypes.POINT:
    point = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(point))
    return point


def _left_button_down() -> bool:
    return bool(user32.GetAsyncKeyState(VK_LBUTTON) & 0x8000)


def drag_with_cursor(hwnd: int, was_maximized: bool, restore: Callable[[], None]) -> None:
    rect, cursor = _window_rect(hwnd), _cursor_pos()
    if was_maximized:
        ratio = (cursor.x - rect.left) / max(rect.right - rect.left, 1)
        grab_y = min(cursor.y - rect.top, _DRAG_GRAB_Y)
        restore()
        deadline = time.monotonic() + _RESTORE_WAIT_SECONDS
        previous = None
        while time.monotonic() < deadline:  # wait for the restore (and its animation) to settle
            rect = _window_rect(hwnd)
            size = (rect.right - rect.left, rect.bottom - rect.top)
            if not user32.IsZoomed(hwnd) and size == previous:
                break
            previous = size
            time.sleep(0.02)
        width = rect.right - rect.left
        user32.SetWindowPos(
            hwnd, None, cursor.x - int(width * ratio), cursor.y - grab_y, 0, 0,
            SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE,
        )
        rect = _window_rect(hwnd)

    offset_x, offset_y = cursor.x - rect.left, cursor.y - rect.top
    while _left_button_down():
        cursor = _cursor_pos()
        user32.SetWindowPos(
            hwnd, None, cursor.x - offset_x, cursor.y - offset_y, 0, 0,
            SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE,
        )
        time.sleep(_POLL_SECONDS)


def resize_with_cursor(hwnd: int, edge: str, min_size: tuple[int, int]) -> None:
    rect, start = _window_rect(hwnd), _cursor_pos()
    left, top, right, bottom = rect.left, rect.top, rect.right, rect.bottom
    min_width, min_height = min_size

    while _left_button_down():
        cursor = _cursor_pos()
        dx, dy = cursor.x - start.x, cursor.y - start.y
        new_left, new_top, new_right, new_bottom = left, top, right, bottom
        if "left" in edge:
            new_left = min(left + dx, right - min_width)
        if "right" in edge:
            new_right = max(right + dx, left + min_width)
        if "top" in edge:
            new_top = min(top + dy, bottom - min_height)
        if "bottom" in edge:
            new_bottom = max(bottom + dy, top + min_height)
        user32.SetWindowPos(
            hwnd, None, new_left, new_top, new_right - new_left, new_bottom - new_top,
            SWP_NOZORDER | SWP_NOACTIVATE,
        )
        time.sleep(_POLL_SECONDS)
