"""WebView must stay on the app's own file:// pages (ADR-0006)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from shell.navigation import GUARD_JS, install_navigation_guard, is_allowed_page_url


def test_is_allowed_page_url_accepts_only_file_urls_under_dist(tmp_path: Path):
    root = tmp_path / "interface" / "dist" / "chat"
    root.mkdir(parents=True)
    page = root / "index.html"
    page.write_text("<html></html>", encoding="utf-8")
    allowed = [root]
    assert is_allowed_page_url(page.as_uri(), allowed)
    assert not is_allowed_page_url("https://evil.example/phish", allowed)
    assert not is_allowed_page_url("http://evil.example/phish", allowed)
    assert not is_allowed_page_url("about:blank", allowed)
    outsider = tmp_path / "other.html"
    outsider.write_text("x", encoding="utf-8")
    assert not is_allowed_page_url(outsider.as_uri(), allowed)


def test_is_allowed_page_url_rejects_empty_and_non_file():
    assert not is_allowed_page_url("", [Path("/tmp")])
    assert not is_allowed_page_url("C:\\Windows\\System32", [Path("/tmp")])


def test_install_navigation_guard_injects_on_loaded():
    scripts: list[str] = []

    class FakeEvents:
        def __init__(self) -> None:
            self.loaded_handlers = []

        def __iadd__(self, handler):  # unused; events.loaded += uses Event
            return self

    class FakeLoaded:
        def __init__(self) -> None:
            self.handlers = []

        def __iadd__(self, handler):
            self.handlers.append(handler)
            return self

    window = SimpleNamespace(
        events=SimpleNamespace(loaded=FakeLoaded()),
        evaluate_js=lambda script: scripts.append(script),
    )
    install_navigation_guard(window)
    assert len(window.events.loaded.handlers) == 1
    window.events.loaded.handlers[0]()
    assert scripts and "preventDefault" in scripts[0]
    assert "__companionNavGuard" in GUARD_JS
    assert "window.open" in GUARD_JS
