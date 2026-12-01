"""Workbench window: Rune band (= chat) + stages Code/Canvas/Model/Health/History/Standards.

T-34 scaffold (row 58). Reuses the chat session and expose surface; the page adds
window.workbench / window.runeWorkbench for human and agent stage switches.
Standalone chat (`python -m shell`) and editor (`python -m shell.editor`) stay.
"""

from __future__ import annotations

import json
import sys
import threading
import time
from typing import Any

from shell.chat import (
    ChatApp,
    build_session,
    page_config,
    page_functions,
    parse_args,
)
from shell.navigation import install_navigation_guard
from shell.paths import interface_dist
from shell.reporter import Reporter

T0 = time.perf_counter()


def page_url(opts: Any) -> str:
    """Plain file:// address with no query string or fragment (B-03)."""
    folder = interface_dist() / "workbench"
    name = "strict.html" if opts.page == "strict" else "index.html"
    return (folder / name).as_uri()


def drive(app: ChatApp, window: Any, opts: Any, result: dict[str, Any],
          shown: dict[str, float]) -> None:
    try:
        if not app.ready_event.wait(60):
            result["error"] = "the page never reported ready"
            try:
                result["page_address_seen"] = window.get_current_url()
            except Exception as error:
                result["page_address_error"] = str(error)[:200]
            return
        assert app.ready_at is not None
        result["shown_s"] = round(shown.get("at", app.ready_at) - T0, 2)
        result["ready_s"] = round(app.ready_at - T0, 2)
        if app.session_start_s is not None:
            result["session_start_s"] = app.session_start_s
        result["page_info"] = app.page_info
        app.reporter.emit("READY", {"ready_s": result["ready_s"]})
        window.run_js(
            f"window.workbench && window.workbench.configure({json.dumps(page_config(opts))})"
        )
        if opts.auto:
            if not app.finished.wait(opts.timeout):
                result["error"] = "the page never finished"
            if app.closed:
                result["closed_by_you"] = True
            else:
                app.reporter.emit("DONE", {})
                time.sleep(opts.end_hold)
            result["page_stats"] = app.page_stats
            result["marks_s"] = app.marks
        else:
            app.finished.wait()
            result["closed_by_you"] = app.closed
    except Exception as error:
        result["error"] = f"{type(error).__name__}: {error}"[:300]
    finally:
        app.session.close()
        if hasattr(app.session, "summary"):
            result["core"] = app.session.summary()
        app.reporter.emit("RESULT", result)
        if not app.closed and opts.auto:
            window.destroy()


def main(argv: list[str] | None = None) -> int:
    opts = parse_args(argv)
    dist = interface_dist() / "workbench"
    if not (dist / "workbench.js").exists():
        print("Workbench pages aren't built yet: in interface/, run  npm ci  then  npm run build")
        return 2
    if not opts.demo and opts.profile is None:
        opts.demo = True

    reporter = Reporter(opts.report)
    session = build_session(opts)
    app = ChatApp(session, reporter)

    import webview

    size = (1000, 720) if opts.auto else (1100, 820)
    window = webview.create_window(
        "Rune — PBI Companion",
        url=page_url(opts),
        width=size[0],
        height=size[1],
        text_select=True,
    )
    window.expose(*page_functions(app))
    install_navigation_guard(window)
    shown: dict[str, float] = {}
    window.events.shown += lambda: shown.setdefault("at", time.perf_counter())

    def on_closed() -> None:
        app.closed = True
        app.finished.set()

    window.events.closed += on_closed
    result: dict[str, Any] = {
        "page": opts.page,
        "auto": opts.auto,
        "demo": bool(opts.demo),
        "ui": "workbench",
        "frozen": getattr(sys, "frozen", False),
    }

    def start_core() -> None:
        started = time.perf_counter()
        session.start()
        app.session_start_s = round(time.perf_counter() - started, 2)

    def after_start() -> None:
        threading.Thread(target=start_core, name="session-start", daemon=True).start()
        drive(app, window, opts, result, shown)

    webview.start(func=after_start, http_server=False, private_mode=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
