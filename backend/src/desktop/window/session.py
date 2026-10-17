from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from src.desktop.window.geometry import MIN_SIZE

if TYPE_CHECKING:
    from webview import Window


@dataclass
class WindowSession:
    window: Window | None = None
    hwnd: int | None = None
    maximized: bool = False
    min_size: tuple[int, int] = MIN_SIZE
