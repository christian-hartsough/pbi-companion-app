"""Workbench window: launch entry → Rune band (= chat + takeover) atop workflow stages.

T-35 launch scaffold + T-34 chrome (rows 58–60). Menu: Standards → Model → Code →
History → Canvas → Health. Splash only when load ≥ 5s; greeting lists open projects
(demo stand-ins until Desktop discovery is wired).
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
    page_functions,
    parse_args,
)
from shell.navigation import install_navigation_guard
from shell.paths import interface_dist
from shell.pusher import Pusher
from shell.reporter import Reporter

T0 = time.perf_counter()

# Contoso-only stand-ins (R-11). Replace via list_open_projects when Desktop enumeration lands.
DEMO_OPEN_PROJECTS: list[dict[str, str]] = [
    {
        "id": "contoso-sales",
        "name": "Contoso Sales",
        "path": r"C:\Users\Contoso\Documents\Contoso Sales.pbip",
        "source": "demo",
    },
    {
        "id": "throwaway-model",
        "name": "Throwaway Model",
        "path": r"C:\Users\Contoso\Documents\Throwaway Model.pbip",
        "source": "demo",
    },
]


def page_url(opts: Any) -> str:
    """Plain file:// address with no query string or fragment (B-03)."""
    folder = interface_dist() / "workbench"
    name = "strict.html" if opts.page == "strict" else "index.html"
    return (folder / name).as_uri()


def workbench_page_config(opts: Any) -> dict[str, Any]:
    """Settings pushed after ready — includes launch/demo project list."""
    cfg: dict[str, Any] = {
        "auto": bool(opts.auto),
        "page": opts.page,
        "demo": bool(getattr(opts, "demo", False) or opts.profile is None),
        "openProjects": list(DEMO_OPEN_PROJECTS),
    }
    if getattr(opts, "force_splash", False):
        # Keep the ≥5s rule: delay readiness so the hover splash actually appears.
        cfg["readyDelayMs"] = 5500
        cfg["splashThresholdMs"] = 5000
    if opts.auto:
        cfg["skipLaunch"] = True
    return cfg


def workbench_functions(app: ChatApp, opts: Any) -> list[Any]:
    """Chat expose surface plus the open-project discovery hook (demo for now)."""
    base = page_functions(app)

    def list_open_projects() -> list[dict[str, str]]:
        """Hook for real Desktop open-PBIP enumeration later.

        Today returns Contoso demo stand-ins so the greeting list works offline.
        """
        # TODO(T-35 follow-up): enumerate Power BI Desktop open projects on Windows.
        _ = opts  # reserved for file hints / real discovery options
        return list(DEMO_OPEN_PROJECTS)

    return [*base, list_open_projects]


def parse_workbench_args(argv: list[str] | None = None) -> Any:
    """Reuse chat flags; add launch-demo helpers for splash screenshots."""
    # parse_args builds its own parser; extend via a second pass for workbench-only flags.
    import argparse

    # First parse known chat args (ignore unknown so we can add ours).
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--force-splash", action="store_true",
                     help="delay ready past 5s so the launch splash appears (demo/screenshot)")
    known, remaining = pre.parse_known_args(argv)
    opts = parse_args(remaining)
    opts.force_splash = bool(known.force_splash)
    return opts


def drive(app: ChatApp, window: Any, opts: Any, result: dict[str, Any],
          shown: dict[str, float]) -> None:
    pusher: Pusher | None = None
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
        # Push AG-UI + RUNE_USAGE events into the workbench chat bridge (same contract as chat page).
        pusher = Pusher(window, app.session.outbox, receiver="window.chatBridge.receive")
        pusher.start()
        window.run_js(
            "window.workbench && window.workbench.configure("
            + json.dumps(workbench_page_config(opts))
            + ")"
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
        if pusher is not None:
            pusher.stop.set()
            result["push"] = pusher.summary()
        app.session.close()
        if hasattr(app.session, "summary"):
            result["core"] = app.session.summary()
        app.reporter.emit("RESULT", result)
        if not app.closed and opts.auto:
            window.destroy()


def main(argv: list[str] | None = None) -> int:
    opts = parse_workbench_args(argv)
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
    window.expose(*workbench_functions(app, opts))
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
        "force_splash": bool(getattr(opts, "force_splash", False)),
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
