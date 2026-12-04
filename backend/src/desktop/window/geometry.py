from __future__ import annotations

from typing import TYPE_CHECKING

import webview


if TYPE_CHECKING:
    from webview import Window

DESIGN_SIZE = (1320, 860)
MIN_SIZE = (1024, 640)
_SCREEN_FILL = (0.9, 0.85)


def primary_screen_size() -> tuple[int, int] | None:
    try:
        screen = webview.screens[0]
    except Exception:
        return None
    return screen.width, screen.height


def primary_screen_scale() -> float:
    try:
        return webview.screens[0].scale
    except Exception:
        return 1.0


def fit_window_to_screen() -> tuple[tuple[int, int], tuple[int, int]]:
    width, height = DESIGN_SIZE
    screen = primary_screen_size()
    if screen is None:
        return DESIGN_SIZE, MIN_SIZE
    width = min(width, int(screen[0] * _SCREEN_FILL[0]))
    height = min(height, int(screen[1] * _SCREEN_FILL[1]))
    return (width, height), (min(MIN_SIZE[0], width), min(MIN_SIZE[1], height))


def is_on_a_screen(x: int, y: int) -> bool:
    try:
        return any(
            s.x <= x < s.x + s.width and s.y <= y < s.y + s.height for s in webview.screens
        )
    except Exception:
        return False


def center_in_work_area(window: Window) -> None:
    from src.desktop.win32.screen import work_area  # Windows only

    try:
        left, top, right, bottom = work_area()
        scale = webview.screens[0].scale
        x = left / scale + ((right - left) / scale - window.width) / 2
        y = top / scale + ((bottom - top) / scale - window.height) / 2
        window.move(int(x), int(y))
    except Exception:
        return
