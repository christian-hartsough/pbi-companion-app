"""DAX editor window: Monaco page first, metadata reads on a background thread, push via run_js.

Promoted from spikes/window-shell/step3_editor.py (T-31). Reads are app-owned metadata only (row 28).
"""

from __future__ import annotations

import time

T0 = time.perf_counter()

import argparse  # noqa: E402
import asyncio  # noqa: E402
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

from ag_ui.core import StateSnapshotEvent  # noqa: E402
from fastmcp.client.transports import StdioTransport  # noqa: E402
from pydantic_ai.mcp import MCPToolset  # noqa: E402

from shell import metadata as md  # noqa: E402
from shell.navigation import install_navigation_guard  # noqa: E402
from shell.paths import interface_dist  # noqa: E402
from shell.pusher import Pusher  # noqa: E402
from shell.reporter import Reporter  # noqa: E402
from companion.session import Outbox  # noqa: E402

def server_transport(source: str, *, node_modules: Path | None = None) -> StdioTransport:
    """Fake Contoso (offline) or Microsoft's pinned binary via companion.powerbi.server (product path)."""
    if source == "real":
        from companion.powerbi.server import find_server_binary, server_environment, server_transport as mcp_transport
        from shell.pbi_backend import resolve_node_modules

        env = server_environment()
        env["PBI_MODELING_MCP_AUDIT_LOG_PATH"] = tempfile.mkdtemp(prefix="pbi-mcp-audit-")
        binary = find_server_binary(resolve_node_modules(node_modules))
        return mcp_transport(binary, read_only=True, env=env)
    fake = CORE / "rig" / "fake_real_mcp.py"
    return StdioTransport(command=sys.executable, args=[str(fake)], env=dict(os.environ))


class EditorCore:
    """Model reader on its own thread: start, connect, read, push; again on refresh."""

    def __init__(self, source: str, file_hint: str, port: int | None = None,
                 node_modules: Path | None = None) -> None:
        self.source, self.file_hint, self.port = source, file_hint, port
        self.node_modules = node_modules
        self.outbox = Outbox()
        self.summary: dict[str, Any] = {"source": source, "reads": [], "refreshes": []}
        self.reader: md.AppReader | None = None
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._serve, name="editor-core", daemon=True)
        self._wake: asyncio.Event | None = None
        self._stopping = False

    def start(self) -> None:
        self._thread.start()

    def refresh(self) -> None:
        if self._wake is not None:
            self._loop.call_soon_threadsafe(self._wake.set)

    def close(self, wait_s: float = 15.0) -> None:
        self._stopping = True
        self.refresh()
        if self._thread.is_alive():
            self._thread.join(wait_s)

    def _serve(self) -> None:
        asyncio.set_event_loop(self._loop)
        try:
            self._loop.run_until_complete(self._lifetime())
        finally:
            self._loop.close()

    def _error(self, message: str) -> None:
        self.summary["error"] = message[:300]
        self.outbox.put({"type": "RUN_ERROR", "message": message[:300], "timestamp": int(time.time() * 1000)})

    async def _lifetime(self) -> None:
        self._wake = asyncio.Event()
        started = time.perf_counter()
        try:
            toolset = MCPToolset(server_transport(self.source, node_modules=self.node_modules))
            async with toolset:
                self.summary["server_start_s"] = round(time.perf_counter() - started, 2)
                self.reader = md.AppReader(call=lambda tool, args: toolset.direct_call_tool(tool, args))
                found = await md.connect_to_desktop(self.reader, self.file_hint, self.port)
                self.summary["desktop"] = found
                if found.get("found"):
                    self._push(await self._read())
                else:
                    self._error(f"No open Power BI Desktop model matched --file {self.file_hint!r}.")
                while True:
                    await self._wake.wait()
                    self._wake.clear()
                    if self._stopping:
                        break
                    if found.get("found"):
                        await self._refresh()
        except Exception as error:
            self._error(f"{type(error).__name__}: {error}")
        finally:
            if self.reader is not None:
                self.summary["app_reads"] = self.reader.log
                self.summary["reply_outlines"] = self.reader.outlines

    async def _read(self) -> md.Catalog:
        assert self.reader is not None
        started = time.perf_counter()
        catalog = await md.read_catalog(self.reader)
        self.summary["reads"].append({"seconds": round(time.perf_counter() - started, 2), "counts": catalog.counts(),
                                      "columns_reported": catalog.columns_reported, "full_pages": catalog.full_pages})
        return catalog

    async def _refresh(self) -> None:
        assert self.reader is not None
        same = await self._read()
        started = time.perf_counter()
        found = await md.reconnect(self.reader, self.file_hint, self.port)
        entry: dict[str, Any] = {"same_connection": same.counts(), "reconnect_s": round(time.perf_counter() - started, 2),
                                 "pinned_again": bool(found.get("pinned"))}
        fresh = await self._read() if found.get("found") else same
        entry["after_reconnect"] = fresh.counts()
        self.summary["refreshes"].append(entry)
        self._push(fresh)

    def _push(self, catalog: md.Catalog) -> None:
        event = StateSnapshotEvent(snapshot={"modelCatalog": catalog.for_page(), "source": self.source},
                                   timestamp=int(time.time() * 1000))
        self.outbox.put(event.model_dump(mode="json", by_alias=True, exclude_none=True))


class EditorApp:
    def __init__(self, opts: argparse.Namespace) -> None:
        self.opts = opts
        self.core = EditorCore(opts.source, opts.file, opts.port,
                               node_modules=getattr(opts, "mcp_node_modules", None))
        self.reporter = Reporter(opts.report)
        self.ready_event, self.finished = threading.Event(), threading.Event()
        self.ready_at: float | None = None
        self.page_info: dict[str, Any] = {}
        self.page_stats: dict[str, Any] | None = None
        self.marks: dict[str, float] = {}
        self.closed = False


def page_functions(app: EditorApp) -> list[Callable[..., Any]]:
    def ready(info: dict[str, Any]) -> bool:
        app.page_info = info if isinstance(info, dict) else {}
        app.ready_at = time.perf_counter()
        app.ready_event.set()
        return True

    def ping() -> int:
        return 1

    def mark(name: str) -> bool:
        name = str(name)[:20]
        if name not in app.marks:
            app.marks[name] = round(time.perf_counter() - T0, 2)
            app.reporter.emit(name.upper(), {"at_s": app.marks[name]})
        return True

    def refresh() -> bool:
        app.core.refresh()
        return True

    def finish(stats: dict[str, Any]) -> bool:
        app.page_stats = stats if isinstance(stats, dict) else {"unexpected": str(stats)[:200]}
        app.finished.set()
        return True

    return [ready, ping, mark, refresh, finish]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="PBI Companion DAX editor (T-31).")
    parser.add_argument("--source", choices=["real", "fake"], default="fake")
    parser.add_argument("--file", default="Contoso Sales", help="text in the Desktop model's entry")
    parser.add_argument("--port", type=int, help="Desktop model port, if ListLocalInstances can't find it")
    parser.add_argument("--mcp-node-modules", type=Path, default=None,
                        help="node_modules with the pinned platform package (same as chat --mcp-node-modules)")
    parser.add_argument("--page", choices=["normal", "strict"], default="strict",
                        help="both product pages ship ADR-0006 CSP; strict is the default")
    parser.add_argument("--auto", action="store_true", help="page runs autocomplete checks by itself")
    parser.add_argument("--timeout", type=float, default=180.0)
    parser.add_argument("--end-hold", type=float, default=2.0)
    parser.add_argument("--report", type=Path)
    return parser.parse_args(argv)


def page_url(opts: argparse.Namespace) -> str:
    folder = interface_dist() / "editor"
    return (folder / ("strict.html" if opts.page == "strict" else "index.html")).as_uri()


def page_config(opts: argparse.Namespace) -> dict[str, Any]:
    return {"auto": opts.auto, "page": opts.page, "source": opts.source}


def drive(app: EditorApp, window: Any, result: dict[str, Any], shown: dict[str, float]) -> None:
    opts = app.opts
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
        result["page_info"] = app.page_info
        app.reporter.emit("READY", {"ready_s": result["ready_s"]})
        pusher = Pusher(window, app.core.outbox, receiver="window.editorTest.receive")
        pusher.start()
        window.run_js(f"window.editorTest.configure({json.dumps(page_config(opts))})")
        if opts.auto:
            if not app.finished.wait(opts.timeout):
                result["error"] = "the page never finished"
                try:
                    app.page_stats = window.evaluate_js("window.editorTest.collectStats()")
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
            app.finished.wait()
            result["closed_by_you"] = app.closed
    except Exception as error:
        result["error"] = f"{type(error).__name__}: {error}"[:300]
    finally:
        if pusher is not None:
            pusher.stop.set()
            result["push"] = pusher.summary()
        app.core.close()
        result["core"] = app.core.summary
        app.reporter.emit("RESULT", result)
        if not app.closed and opts.auto:
            window.destroy()


def main(argv: list[str] | None = None) -> int:
    opts = parse_args(argv)
    if not (interface_dist() / "editor" / "editor.js").exists():
        print("Editor pages aren't built yet: in interface/, run  npm ci  then  npm run build")
        return 2
    app = EditorApp(opts)
    app.core.start()

    import webview

    size = (980, 700) if opts.auto else (1100, 800)
    window = webview.create_window("PBI Companion — DAX", url=page_url(opts), width=size[0], height=size[1],
                                   text_select=True)
    window.expose(*page_functions(app))
    install_navigation_guard(window)
    shown: dict[str, float] = {}
    window.events.shown += lambda: shown.setdefault("at", time.perf_counter())

    def on_closed() -> None:
        app.closed = True
        app.finished.set()

    window.events.closed += on_closed
    result: dict[str, Any] = {"source": opts.source, "page": opts.page, "auto": opts.auto,
                              "frozen": getattr(sys, "frozen", False)}
    webview.start(func=lambda: drive(app, window, result, shown), http_server=False, private_mode=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
