import json
from pathlib import Path

from src.desktop.window.state_store import SavedWindow, WindowStateStore

_MIN_SIZE = (1024, 640)


def _store(path: Path, on_screen: bool = True) -> WindowStateStore:
    return WindowStateStore(path, _MIN_SIZE, lambda _x, _y: on_screen)


def _write(path: Path, **state: object) -> None:
    path.write_text(json.dumps(state), encoding="utf-8")


def test_load_returns_none_when_there_is_no_file(tmp_path: Path):
    assert _store(tmp_path / "window.json").load(None) is None


def test_load_returns_none_for_a_corrupt_file(tmp_path: Path):
    path = tmp_path / "window.json"
    path.write_text("{not json", encoding="utf-8")

    assert _store(path).load(None) is None


def test_load_reads_size_position_and_maximized(tmp_path: Path):
    path = tmp_path / "window.json"
    _write(path, width=1200, height=800, x=40, y=30, maximized=True)

    assert _store(path).load(None) == SavedWindow(size=(1200, 800), position=(40, 30), maximized=True)


def test_load_keeps_the_size_between_the_minimum_and_the_screen(tmp_path: Path):
    path = tmp_path / "window.json"
    _write(path, width=300, height=200)
    assert _store(path).load(None) == SavedWindow(size=_MIN_SIZE, position=None, maximized=False)

    _write(path, width=2000, height=1500)
    saved = _store(path).load((1536, 864))
    assert saved is not None and saved.size == (1536, 864)


def test_load_drops_a_position_that_is_no_longer_on_a_screen(tmp_path: Path):
    path = tmp_path / "window.json"
    _write(path, width=1200, height=800, x=3000, y=40)

    saved = _store(path, on_screen=False).load(None)

    assert saved is not None and saved.position is None


def test_load_checks_the_title_bar_point_not_the_corner(tmp_path: Path):
    path = tmp_path / "window.json"
    _write(path, width=1200, height=800, x=10, y=20)
    seen: list[tuple[int, int]] = []
    store = WindowStateStore(path, _MIN_SIZE, lambda x, y: seen.append((x, y)) or True)

    store.load(None)

    assert seen == [(110, 36)]


def test_load_only_treats_a_real_true_as_maximized(tmp_path: Path):
    path = tmp_path / "window.json"
    _write(path, width=1200, height=800, maximized="yes")

    saved = _store(path).load(None)

    assert saved is not None and saved.maximized is False


def test_save_writes_everything_that_is_known(tmp_path: Path):
    path = tmp_path / "window.json"

    _store(path).save((1100, 700), (12, 34), True)

    assert json.loads(path.read_text(encoding="utf-8")) == {
        "width": 1100, "height": 700, "x": 12, "y": 34, "maximized": True,
    }


def test_save_keeps_the_old_values_for_what_is_unknown(tmp_path: Path):
    path = tmp_path / "window.json"
    _write(path, width=1100, height=700, x=12, y=34, maximized=False)

    _store(path).save(None, None, True)

    assert json.loads(path.read_text(encoding="utf-8")) == {
        "width": 1100, "height": 700, "x": 12, "y": 34, "maximized": True,
    }


def test_save_writes_nothing_until_a_size_is_known(tmp_path: Path):
    path = tmp_path / "window.json"

    _store(path).save(None, (12, 34), False)

    assert not path.exists()


def test_theme_is_none_until_saved_and_survives_a_window_save(tmp_path: Path):
    path = tmp_path / "window.json"
    store = _store(path)
    assert store.load_theme() is None

    store.save_theme("dark")
    store.save((1200, 800), (40, 30), False)  # saving the window must not drop the theme

    assert store.load_theme() == "dark"
    assert store.load(None) == SavedWindow(size=(1200, 800), position=(40, 30), maximized=False)


def test_load_theme_ignores_unknown_values(tmp_path: Path):
    path = tmp_path / "window.json"
    _write(path, theme="solarized")

    assert _store(path).load_theme() is None


def test_loading_page_carries_the_saved_theme():
    from src.desktop.window.loading import build_error_html, build_loading_html

    assert 'data-theme="dark"' in build_loading_html("dark")
    assert 'data-theme="light"' in build_error_html("light")
    assert "data-theme" not in build_loading_html(None).split("<style>")[0]
