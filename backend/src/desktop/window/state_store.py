"""Remembers the window's size, position and maximized state between runs (`window.json`)."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from src.desktop.window.loading import Theme

GRAB_OFFSET = (100, 16)


@dataclass(frozen=True)
class SavedWindow:
    size: tuple[int, int]
    position: tuple[int, int] | None
    maximized: bool


class WindowStateStore:
    def __init__(
        self,
        path: Path,
        min_size: tuple[int, int],
        is_on_screen: Callable[[int, int], bool],
    ) -> None:
        self._path = path
        self._min_size = min_size
        self._is_on_screen = is_on_screen

    def load(self, screen_limit: tuple[int, int] | None) -> SavedWindow | None:
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            width = max(int(data["width"]), self._min_size[0])
            height = max(int(data["height"]), self._min_size[1])
        except (OSError, ValueError, KeyError, TypeError):
            return None
        if screen_limit:  # the screen may be smaller than last time (monitor change)
            width, height = min(width, screen_limit[0]), min(height, screen_limit[1])
        return SavedWindow(
            size=(width, height),
            position=self._read_position(data),
            maximized=data.get("maximized") is True,
        )

    def save(
        self,
        size: tuple[int, int] | None,
        position: tuple[int, int] | None,
        maximized: bool,
    ) -> None:
        try:
            state = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            state = {}
        if size:
            state["width"], state["height"] = size
        if position:
            state["x"], state["y"] = position
        state["maximized"] = maximized
        if "width" not in state:  # nothing worth remembering yet
            return
        try:
            self._path.write_text(json.dumps(state), encoding="utf-8")
        except OSError:
            pass

    def load_theme(self) -> Theme | None:
        try:
            theme = json.loads(self._path.read_text(encoding="utf-8")).get("theme")
        except (OSError, ValueError, AttributeError):
            return None
        return theme if theme in ("dark", "light") else None

    def save_theme(self, theme: Theme) -> None:
        try:
            state = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            state = {}
        if not isinstance(state, dict) or state.get("theme") == theme:
            return
        state["theme"] = theme
        try:
            self._path.write_text(json.dumps(state), encoding="utf-8")
        except OSError:
            pass

    def _read_position(self, data: dict) -> tuple[int, int] | None:
        try:
            x, y = int(data["x"]), int(data["y"])
        except (KeyError, ValueError, TypeError):
            return None
        if self._is_on_screen(x + GRAB_OFFSET[0], y + GRAB_OFFSET[1]):  # a monitor may be gone
            return (x, y)
        return None
