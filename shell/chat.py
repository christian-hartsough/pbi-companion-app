"""Chat window entry: open the product chat page first, start Session behind it, push events with run_js.

T-31 / ADR-0006. Page reaches Python only through expose() (row 36). Addresses have no query string (B-03).
"""

from __future__ import annotations

import time

T0 = time.perf_counter()

import argparse  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import sys  # noqa: E402
import tempfile  # noqa: E402
import threading  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Any, Callable  # noqa: E402

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")

HERE = Path(__file__).resolve().parent
CORE = HERE.parent / "core"
if str(CORE) not in sys.path:
    sys.path.insert(0, str(CORE))
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))

from shell.demo import DemoSession  # noqa: E402
from shell.navigation import install_navigation_guard  # noqa: E402
from shell.paths import interface_dist  # noqa: E402
from shell.pusher import Pusher  # noqa: E402
from shell.reporter import Reporter  # noqa: E402


class ChatApp:
    """Window state: the session, ready/finished signals, and what the page has reported."""

    def __init__(self, session: Any, reporter: Reporter) -> None:
        self.session = session
        self.reporter = reporter
        self.ready_event = threading.Event()
        self.finished = threading.Event()
        self.ready_at: float | None = None
        self.page_info: dict[str, Any] = {}
        self.page_stats: dict[str, Any] | None = None
        self.marks: dict[str, float] = {}
        self.closed = False
        self.session_start_s: float | None = None


def page_functions(app: ChatApp) -> list[Callable[..., Any]]:
    """The only calls the page can make. Plain functions for window.expose(); no js_api object (row 36)."""
    session = app.session

    def ready(info: dict[str, Any]) -> bool:
        app.page_info = info if isinstance(info, dict) else {}
        app.ready_at = time.perf_counter()
        app.ready_event.set()
        return True

    def ping() -> int:
        return 1

    def send(text: str) -> dict[str, Any]:
        return session.send(text)

    def respond(interrupt_id: str, approved: bool, digest: str | None, reason: str | None = None) -> dict[str, Any]:
        return session.respond(str(interrupt_id), approved, digest, reason)

    def undo(change_id: str, force_drift: bool = False) -> dict[str, Any]:
        """Thin bridge to Session.undo for Desktop confirmation until History UI (phase 4)."""
        return session.undo(str(change_id), force_drift=bool(force_drift))

    def _history_store():
        from companion.governance.audit import data_root
        from companion.governance.history_store import HistoryStore

        root = getattr(session.gov.audit, "root", None) or data_root()
        return HistoryStore(root)

    def history_load(file_key: str = "") -> dict[str, Any]:
        """Load the durable Change Log for a connected file (empty → Contoso seed in UI)."""
        key = str(file_key or getattr(session, "file_key", None) or "default")
        store = _history_store()
        changes = store.load(key)
        return {
            "ok": True,
            "file_key": key,
            "changes": changes,
            "empty": len(changes) == 0,
            "path": str(store.path_for(key)),
            "max_per_file": store.max_per_file,
        }

    def history_save(file_key: str, changes: list | None = None) -> dict[str, Any]:
        """Replace the durable Change Log for a connected file (capped per file)."""
        key = str(file_key or getattr(session, "file_key", None) or "default")
        payload = changes if isinstance(changes, list) else []
        return _history_store().save(key, payload)

    def _canvas_store():
        from companion.governance.audit import data_root
        from companion.governance.canvas_store import CanvasDesignStore

        root = getattr(session.gov.audit, "root", None) or data_root()
        return CanvasDesignStore(root)

    def canvas_load(file_key: str = "") -> dict[str, Any]:
        """Load the durable Canvas design + versions for a connected file (empty → UI seed)."""
        key = str(file_key or getattr(session, "file_key", None) or "default")
        store = _canvas_store()
        spec = store.load_design(key)
        versions = store.load_versions(key)
        return {
            "ok": True,
            "file_key": key,
            "empty": spec is None,
            "spec": spec,
            "versions": versions,
            "path": str(store.design_path(key)),
            "image_generation": {
                "available": False,
                "reason": "No image-generation provider is configured on this endpoint yet.",
            },
        }

    def canvas_save(file_key: str, payload: dict | None = None) -> dict[str, Any]:
        """Persist Canvas design spec and optional version index for a connected file."""
        key = str(file_key or getattr(session, "file_key", None) or "default")
        body = payload if isinstance(payload, dict) else {}
        store = _canvas_store()
        result: dict[str, Any] = {"ok": True, "file_key": key}
        if "spec" in body and isinstance(body["spec"], dict):
            saved = store.save_design(key, body["spec"], meta=body.get("meta") if isinstance(body.get("meta"), dict) else {})
            result["design"] = saved
        if "versions" in body and isinstance(body["versions"], list):
            result["versions"] = store.save_versions(key, body["versions"])
        if "design" not in result and "versions" not in result:
            return {"ok": False, "reason": "payload requires spec and/or versions", "file_key": key}
        return result

    def image_generation_capabilities() -> dict[str, Any]:
        """Gate Generate/Regenerate until a real image provider adapter exists (ADR-0004)."""
        return {
            "available": False,
            "supports_edit": False,
            "supports_cancel": False,
            "reason": "No image-generation provider is configured on this endpoint yet.",
            "provider": None,
            "model": None,
        }

    def mark(name: str):
        name = str(name)[:20]
        if name not in app.marks:
            app.marks[name] = round(time.perf_counter() - T0, 2)
            app.reporter.emit(name.upper(), {"at_s": app.marks[name]})
        return True

    def finish(stats: dict[str, Any]) -> bool:
        app.page_stats = stats if isinstance(stats, dict) else {"unexpected": str(stats)[:200]}
        app.finished.set()
        return True

    def efficiency_dashboard() -> dict[str, Any]:
        """Health → AI Efficiency payload (metadata only)."""
        try:
            return session.efficiency.dashboard()
        except Exception:
            return {"empty": True, "empty_message": "No usage recorded yet. AI requests will appear here."}

    def session_usage_summary() -> dict[str, Any]:
        try:
            return session.efficiency.session_cost_label()
        except Exception:
            return {"visible": True, "empty": True, "empty_label": "Session: —"}

    def message_usage(operation_id: str) -> dict[str, Any]:
        try:
            return session.efficiency.message_footer(str(operation_id))
        except Exception:
            return {"collapsed": {"visible": True, "calculated_cost_label": "Pricing unavailable"}}

    def efficiency_settings(patch: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            eff = session.efficiency
            if isinstance(patch, dict):
                if "show_usage_details" in patch:
                    eff.show_usage_details = bool(patch["show_usage_details"])
                if "show_session_cost" in patch:
                    eff.show_session_cost = bool(patch["show_session_cost"])
            return {
                "show_usage_details": eff.show_usage_details,
                "show_session_cost": eff.show_session_cost,
            }
        except Exception:
            return {"show_usage_details": True, "show_session_cost": True}

    def record_tool_invocation(payload: dict[str, Any]) -> dict[str, Any]:
        """Ingest formula toolbelt `rune:tool-invocation` payloads into the usage ledger (PR #20 shape)."""
        try:
            row = session.efficiency.ingest_tool_invocation(payload if isinstance(payload, dict) else {})
            return {"ok": True, "recorded": row is not None, "event_id": (row or {}).get("event_id")}
        except Exception:
            return {"ok": False, "recorded": False}

    def model_health_dashboard() -> dict[str, Any]:
        """Health → Model Health payload (local metadata audit; never an AI request)."""
        try:
            return session.model_health.dashboard()
        except Exception:
            return {
                "title": "Model Health",
                "empty": True,
                "empty_message": "Model health is unavailable right now.",
            }

    def model_health_export(report_type: str = "executive", fmt: str = "markdown") -> dict[str, Any]:
        """Local Markdown/JSON export from the completed Model Health audit snapshot."""
        try:
            return session.model_health.export(str(report_type), str(fmt))
        except Exception as exc:
            return {"ok": False, "error": str(exc)[:200]}

    return [
        ready, ping, send, respond, undo, history_load, history_save,
        canvas_load, canvas_save, image_generation_capabilities,
        mark, finish,
        efficiency_dashboard, session_usage_summary, message_usage,
        efficiency_settings, record_tool_invocation,
        model_health_dashboard, model_health_export,
    ]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="PBI Companion chat window (T-31).")
    parser.add_argument("--demo", action="store_true", help="offline stand-in Claude + Contoso fake (no key)")
    parser.add_argument("--profile", type=Path, help="endpoint profile JSON/JSONC (real Claude; needs a key)")
    parser.add_argument(
        "--pbi",
        choices=["fake", "real"],
        default=None,
        help="Power BI backend with --profile: live Desktop via Microsoft's pinned MCP (default when "
             "--profile is set; needs PBI_MODELING_MCP_ACCEPT_EULA=true + Desktop), or Contoso fake "
             "(--pbi fake, offline/CI opt-out). --demo always uses Contoso.",
    )
    parser.add_argument("--file", default="Contoso Sales",
                        help="text in the Desktop window title for Connect (with --pbi real); "
                             "optional when the launch list discovers open models")
    parser.add_argument("--port", type=int, default=None,
                        help="Desktop Analysis Services port; skips ListLocalInstances when set")
    parser.add_argument("--mcp-node-modules", type=Path, default=None,
                        help="node_modules that holds the pinned @microsoft/powerbi-modeling-mcp platform "
                             "package (default: $PBI_MCP_NODE_MODULES or .mcp-server/node_modules)")
    parser.add_argument("--data-root", type=Path,
                        help="durable audit/snapshot root (default: %%LOCALAPPDATA%%/PBICompanion)")
    parser.add_argument("--file-key", default="default",
                        help="binds snapshots to one Desktop model; with --pbi real, defaults to a slug of --file")
    parser.add_argument("--page", choices=["normal", "strict"], default="strict",
                        help="both product pages ship ADR-0006 CSP; strict is the default")
    parser.add_argument("--auto", action="store_true", help="page runs a two-turn conversation by itself")
    parser.add_argument("--words", type=int, default=400, help="words per streamed reply in --demo")
    parser.add_argument("--rate", type=float, default=50.0, help="words a second in --demo")
    parser.add_argument("--timeout", type=float, default=150.0, help="seconds to wait for the page to finish")
    parser.add_argument("--end-hold", type=float, default=2.0, help="seconds to keep running after DONE")
    parser.add_argument("--report", type=Path, help="file for READY / STREAMING / DONE / RESULT lines")
    opts = parser.parse_args(argv)
    # Live-only product path (T-42 / decision log): --profile implies real Power BI unless
    # --pbi fake opts out. --demo (or no profile) stays Contoso fake.
    if opts.demo or opts.profile is None:
        opts.pbi = "fake"
    elif opts.pbi is None:
        opts.pbi = "real"
    return opts


def require_real_pbi_ready(opts: argparse.Namespace) -> str | None:
    """Return a clear user-facing error when --pbi real cannot start (EULA), else None.

    Does not start Microsoft's binary (row 22). Only checks the person-accepted license env.
    """
    if getattr(opts, "demo", False) or getattr(opts, "pbi", "fake") != "real":
        return None
    from companion.powerbi.server import EULA_URL, LICENSE_VARIABLE

    if os.environ.get(LICENSE_VARIABLE, "").lower() != "true":
        return (
            f"--profile runs against live Power BI Desktop (default --pbi real). "
            f"Read Microsoft's license first: {EULA_URL}. If you accept it, set "
            f"{LICENSE_VARIABLE}=true in this shell before starting. "
            f"The app never accepts it for you. Use --pbi fake for Contoso offline, or --demo."
        )
    return None


def page_url(opts: argparse.Namespace) -> str:
    """Plain file:// address with no query string or fragment (B-03)."""
    folder = interface_dist() / "chat"
    name = "strict.html" if opts.page == "strict" else "index.html"
    return (folder / name).as_uri()


def page_config(opts: argparse.Namespace) -> dict[str, Any]:
    return {"auto": opts.auto, "page": opts.page}


def build_session(opts: argparse.Namespace) -> Any:
    from companion.governance.audit import data_root
    from shell.pbi_backend import build_pbi_backend

    log_dir = Path(tempfile.mkdtemp(prefix="companion-shell-"))
    log_path = log_dir / "pbi-actions.jsonl"
    root = data_root(opts.data_root)
    file_hint = str(getattr(opts, "file", None) or "Contoso Sales")
    file_key = str(opts.file_key or "default")
    if opts.demo or opts.profile is None:
        # Offline demo always uses the invent-shape Contoso fake (no Microsoft binary).
        return DemoSession(log_path, words=opts.words, rate=opts.rate, markdown=True,
                           data_root_path=root, file_key=file_key)
    # Real Claude from the profile (T-28). Power BI: --profile defaults to live Desktop
    # (--pbi real); --pbi fake opts out to Contoso (T-42). Never start that binary in the cloud.
    from companion.agent import build_agent
    from companion.endpoint import build_model
    from companion.profile import load_profile
    from companion.session import Session

    profile = load_profile(opts.profile)
    model, settings = build_model(profile, resolve_secrets=True)
    backend = build_pbi_backend(
        getattr(opts, "pbi", "real"),
        log_path=log_path,
        file_hint=file_hint,
        port=getattr(opts, "port", None),
        file_key=file_key,
        node_modules=getattr(opts, "mcp_node_modules", None),
    )
    return Session(build_agent(model, settings, backend.toolset, backend.gov), backend.gov,
                   data_root_path=root, file_key=backend.file_key, mcp=backend.toolset,
                   connection_holder=backend.holder)


def drive(app: ChatApp, window: Any, opts: argparse.Namespace, result: dict[str, Any],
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
        pusher = Pusher(window, app.session.outbox, receiver="window.chatBridge.receive")
        pusher.start()
        window.run_js(f"window.chatPage.configure({json.dumps(page_config(opts))})")
        if opts.auto:
            if not app.finished.wait(opts.timeout):
                result["error"] = "the page never finished"
                try:
                    app.page_stats = window.evaluate_js("window.chatPage.collectStats()")
                except Exception as error:
                    result["page_stats_error"] = str(error)[:200]
            if app.closed:
                result["closed_by_you"] = True
            else:
                app.reporter.emit("DONE", {})
                time.sleep(opts.end_hold)
            result["page_stats"] = app.page_stats
            result["marks_s"] = app.marks
        else:
            app.finished.wait()  # until the window closes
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
    opts = parse_args(argv)
    dist = interface_dist() / "chat"
    if not (dist / "custom.js").exists():
        print("Chat pages aren't built yet: in interface/, run  npm ci  then  npm run build")
        return 2
    if not opts.demo and opts.profile is None:
        opts.demo = True  # default to offline demo until a profile is supplied
        opts.pbi = "fake"

    eula_error = require_real_pbi_ready(opts)
    if eula_error:
        print(eula_error)
        return 2

    reporter = Reporter(opts.report)
    # Window first: create the session object without starting MCP, open the window, then start behind it.
    session = build_session(opts)
    app = ChatApp(session, reporter)

    import webview  # imported late so --help stays fast and packaging can measure import cost separately

    size = (900, 700) if opts.auto else (1000, 800)
    window = webview.create_window("PBI Companion", url=page_url(opts), width=size[0], height=size[1],
                                   text_select=True)
    window.expose(*page_functions(app))
    install_navigation_guard(window)  # block leftover <a> clicks / window.open (ADR-0006)
    shown: dict[str, float] = {}
    window.events.shown += lambda: shown.setdefault("at", time.perf_counter())

    def on_closed() -> None:
        app.closed = True
        app.finished.set()

    window.events.closed += on_closed
    result: dict[str, Any] = {"page": opts.page, "auto": opts.auto, "demo": bool(opts.demo),
                              "frozen": getattr(sys, "frozen", False)}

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
