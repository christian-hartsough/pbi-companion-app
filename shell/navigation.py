"""Keep the WebView on the app's own file:// pages (ADR-0006).

pywebview 6.2.1 does not expose a portable "cancel this navigation" hook on WebView2: its Edge
NavigationStarting handler never sets Cancel. So the shell:
1. allows only file:// URLs under the built interface/dist roots (pure check for tests and future hooks);
2. on page load, injects a click/window.open guard so a leftover <a href> cannot leave the page.

Chat markdown also refuses to emit anchors (interface/chat/src/markdown.ts). Defense in depth.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

GUARD_JS = """
(function () {
  if (window.__companionNavGuard) { return; }
  window.__companionNavGuard = true;
  document.addEventListener('click', function (event) {
    var target = event.target;
    var anchor = target && target.closest ? target.closest('a[href]') : null;
    if (anchor) {
      event.preventDefault();
      event.stopPropagation();
    }
  }, true);
  window.open = function () { return null; };
})();
"""


def is_allowed_page_url(url: str, allowed_roots: list[Path]) -> bool:
    """True only for file:// URLs whose path sits under one of the allowed interface dist roots."""
    if not url:
        return False
    parsed = urlparse(url)
    if parsed.scheme != "file":
        return False
    # file:///C:/... on Windows; file:///home/... on Linux. Strip the leading slash carefully.
    path_text = unquote(parsed.path)
    if len(path_text) >= 3 and path_text[0] == "/" and path_text[2] == ":":
        path_text = path_text[1:]  # /C:/... → C:/...
    try:
        path = Path(path_text).resolve()
    except OSError:
        return False
    for root in allowed_roots:
        try:
            path.relative_to(root.resolve())
            return True
        except ValueError:
            continue
    return False


def install_navigation_guard(window: Any) -> None:
    """Inject the in-page click/open guard whenever the window finishes loading a document."""

    def on_loaded() -> None:
        try:
            window.evaluate_js(GUARD_JS)
        except Exception:
            try:
                window.run_js(GUARD_JS)
            except Exception:
                pass

    window.events.loaded += on_loaded
