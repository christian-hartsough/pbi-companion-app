"""Workbench window: launch entry → Rune band (= chat + takeover) atop workflow stages.

T-35 launch scaffold + T-34 chrome (rows 58–60). T-42: live-only Desktop discovery when
`--profile` (default `--pbi real`); Contoso stand-ins only for `--demo` / `--pbi fake`.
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
    require_real_pbi_ready,
)
from shell.discovery import DEMO_OPEN_PROJECTS, demo_discovery_result
from shell.live_model import (
    connect_session_to_project,
    list_open_projects_for_session,
    model_inventory_for_session,
)
from shell.navigation import install_navigation_guard
from shell.paths import interface_dist
from shell.pusher import Pusher
from shell.reporter import Reporter

T0 = time.perf_counter()


def pbi_mode_for(opts: Any) -> str:
    """demo | fake | live — drives launch list + Model/Code data source."""
    if bool(getattr(opts, "demo", False)) or opts.profile is None:
        return "demo"
    if getattr(opts, "pbi", "real") == "fake":
        return "fake"
    return "live"


def page_url(opts: Any) -> str:
    """Plain file:// address with no query string or fragment (B-03)."""
    folder = interface_dist() / "workbench"
    name = "strict.html" if opts.page == "strict" else "index.html"
    return (folder / name).as_uri()


def workbench_page_config(opts: Any) -> dict[str, Any]:
    """Settings pushed after ready — demo seeds Contoso; live starts empty until discovery."""
    mode = pbi_mode_for(opts)
    demo = mode == "demo"
    cfg: dict[str, Any] = {
        "auto": bool(opts.auto),
        "page": opts.page,
        "demo": demo,
        "pbiMode": mode,
        "openProjects": list(DEMO_OPEN_PROJECTS) if mode in ("demo", "fake") else [],
    }
    if mode == "demo":
        cfg["discoveryHint"] = demo_discovery_result().message
    elif mode == "fake":
        cfg["discoveryHint"] = "Fake Desktop list (Contoso offline)."
    else:
        cfg["discoveryHint"] = "Discovering models open in Power BI Desktop…"
    if getattr(opts, "force_splash", False):
        # Keep the ≥5s rule: delay readiness so the hover splash actually appears.
        cfg["readyDelayMs"] = 5500
        cfg["splashThresholdMs"] = 5000
    if opts.auto:
        cfg["skipLaunch"] = True
    return cfg


def workbench_functions(app: ChatApp, opts: Any) -> list[Any]:
    """Chat expose surface plus live Desktop discovery / inventory hooks."""
    base = page_functions(app)
    mode = pbi_mode_for(opts)
    discovery_mode = "demo" if mode == "demo" else ("fake" if mode == "fake" else "live")

    def list_open_projects() -> dict[str, Any]:
        """Discover open Desktop models (or Contoso stand-ins in demo/fake).

        Returns a DiscoveryResult dict: ok, mode, projects, empty, message, error.
        """
        if mode == "demo":
            return demo_discovery_result().as_dict()
        return list_open_projects_for_session(app.session, mode=discovery_mode)

    def connect_open_project(project: dict[str, Any] | None = None) -> dict[str, Any]:
        """Connect / reconnect ConnectionHolder to the launch pick (live/fake only)."""
        if mode == "demo":
            return {"ok": True, "demo": True}
        row = project if isinstance(project, dict) else {}
        name = str(row.get("name") or getattr(opts, "file", None) or "").strip()
        port_raw = row.get("port")
        port = int(port_raw) if port_raw not in (None, "") else getattr(opts, "port", None)
        connection_string = row.get("connection_string") or row.get("connectionString")
        return connect_session_to_project(
            app.session,
            file_hint=name or str(getattr(opts, "file", "Contoso Sales")),
            port=port if isinstance(port, int) else None,
            connection_string=str(connection_string) if connection_string else None,
        )

    def get_model_inventory() -> dict[str, Any]:
        """Tables / relationships / calcs for Model + Code stages."""
        return model_inventory_for_session(app.session, mode=discovery_mode)

    return [*base, list_open_projects, connect_open_project, get_model_inventory]


def parse_workbench_args(argv: list[str] | None = None) -> Any:
    """Reuse chat flags; add launch-demo helpers for splash screenshots."""
    import argparse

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
        opts.pbi = "fake"

    eula_error = require_real_pbi_ready(opts)
    if eula_error:
        print(eula_error)
        return 2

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
        "auto": bool(opts.auto),
        "demo": bool(opts.demo),
        "pbi": getattr(opts, "pbi", "fake"),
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
