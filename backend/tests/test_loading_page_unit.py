import pytest

from src.desktop.window.loading import build_error_html, build_loading_html


@pytest.mark.parametrize("build", [build_loading_html, build_error_html])
def test_the_pages_shown_before_the_app_have_a_handle_to_move_the_window(build):
    html = build("dark")

    assert 'class="drag"' in html
    assert "window_begin_drag" in html


def test_the_error_page_keeps_its_close_button():
    assert "window_close" in build_error_html(None)
