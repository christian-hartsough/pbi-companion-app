"""T-04, step 1: a bare pywebview window, measured (decision log row 35: pywebview first).

measure_step1.py runs this from source and as a packaged app. It opens one WebView2 window, then writes JSON lines
to the --report file:
- READY, once the page is up and connected to Python. The measuring script checks for listening ports at that point.
- RESULT, at the end: how long the window took to show and be ready, and how quickly the JavaScript-to-Python
  bridge answered. With --with-core it also gives the model layer's load time.

The two pages:
- --page inline: the page is passed as one HTML string, with no files and no server.
- --page file: the page loads from web/index.html through a file:// address, the way a bundled interface would.
pywebview starts its own local web server only for relative paths (its webview/util.py, version 6.2.1;
workboard PH-06), so neither mode should open a port.

--with-core: once the window is ready, the model layer loads on a background thread. That's Pydantic AI, the
Anthropic SDK, the MCP client and our governance. It shows whether the window can open first and stay responsive.
"""

import time

T0 = time.perf_counter()  # as early as possible: everything after this counts toward startup

import argparse  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import sys  # noqa: E402
import threading  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Any  # noqa: E402

import webview  # noqa: E402

HERE = Path(__file__).resolve().parent
CORE = HERE.parent.parent / "core"  # the Python core: governance, endpoint adapter and the Power BI policy
os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")


def resource_dir() -> Path:
    """Where bundled files live: next to this script, or inside a PyInstaller build (sys._MEIPASS)."""
    return Path(getattr(sys, "_MEIPASS", HERE))


WEB = resource_dir() / "web"


class Reporter:
    """Appends JSON lines to the report file the measuring script watches."""

    def __init__(self, path: Path | None) -> None:
        self.path = path

    def emit(self, kind: str, payload: dict[str, Any]) -> None:
        line = f"{kind} {json.dumps(payload)}\n"
        if self.path:
            with self.path.open("a", encoding="utf-8") as out:
                out.write(line)
        elif sys.stdout:  # a windowed build has no console
            sys.stdout.write(line)
            sys.stdout.flush()


class Api:
    """What the page can call (window.pywebview.api). pywebview runs each call on its own thread."""

    def __init__(self) -> None:
        self.phase = "idle"  # ping answers carry it, so the page can group round trips by phase
        self.ready_at: float | None = None
        self.page_info: dict[str, Any] = {}
        self.ready_event = threading.Event()

    def ready(self, info: dict[str, Any]) -> bool:
        self.ready_at = time.perf_counter()
        self.page_info = info
        self.ready_event.set()
        return True

    def ping(self) -> str:
        return self.phase


def inline_page() -> str:
    """The same page as web/index.html, with its stylesheet and script inlined: one HTML string."""
    html = (WEB / "index.html").read_text(encoding="utf-8")
    css = (WEB / "style.css").read_text(encoding="utf-8")
    js = (WEB / "app.js").read_text(encoding="utf-8")
    html = html.replace('<link rel="stylesheet" href="style.css">', f"<style>{css}</style>")
    return html.replace('<script src="app.js"></script>', f"<script>{js}</script>")


def load_core() -> dict[str, Any]:
    """Import the model layer the way the app will: Pydantic AI, the Anthropic SDK, the MCP client, our governance."""
    if not getattr(sys, "frozen", False):
        sys.path.insert(0, str(CORE))
    started = time.perf_counter()
    import pydantic_ai  # noqa: F401
    from pydantic_ai.mcp import MCPToolset  # noqa: F401

    from companion.endpoint import build_model  # noqa: F401
    from companion.governance import GovernedToolset  # noqa: F401
    from companion.powerbi.policy import PowerBIGovernance  # noqa: F401
    return {"core_import_s": round(time.perf_counter() - started, 2)}


def main() -> int:
    parser = argparse.ArgumentParser(description="T-04 step 1: a bare pywebview window, measured.")
    parser.add_argument("--page", choices=["inline", "file"], default="inline")
    parser.add_argument("--with-core", action="store_true", help="load the model layer once the window is ready")
    parser.add_argument("--hold", type=float, default=3.0, help="seconds to keep measuring before closing")
    parser.add_argument("--report", type=Path, help="file to write READY and RESULT lines to")
    opts = parser.parse_args()
    reporter = Reporter(opts.report)
    api = Api()
    shown: dict[str, float] = {}

    if opts.page == "inline":
        window = webview.create_window("Window shell spike", html=inline_page(), js_api=api, width=640, height=360)
    else:
        window = webview.create_window("Window shell spike", url=(WEB / "index.html").as_uri(), js_api=api,
                                       width=640, height=360)
    window.events.shown += lambda: shown.setdefault("at", time.perf_counter())
    result: dict[str, Any] = {"page": opts.page, "with_core": opts.with_core, "frozen": getattr(sys, "frozen", False)}

    def driver() -> None:
        """Runs on its own thread once the window's event loop has started."""
        try:
            if not api.ready_event.wait(60):
                result["error"] = "the page never reported ready"
                return
            assert api.ready_at is not None
            result["shown_s"] = round(shown.get("at", api.ready_at) - T0, 2)
            result["ready_s"] = round(api.ready_at - T0, 2)
            reporter.emit("READY", {"ready_s": result["ready_s"]})
            time.sleep(1.0)  # a second of idle pings first, as the baseline
            if opts.with_core:
                api.phase = "core_loading"
                result.update(load_core())
                api.phase = "after_core"
            time.sleep(opts.hold)
            try:
                result["page_stats"] = window.evaluate_js("window.collectStats()")
            except Exception as error:  # report it rather than crash the measurement
                result["page_stats_error"] = str(error)[:200]
        except Exception as error:
            result["error"] = f"{type(error).__name__}: {error}"[:300]
        finally:
            reporter.emit("RESULT", result)
            window.destroy()

    webview.start(func=driver, http_server=False, private_mode=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
