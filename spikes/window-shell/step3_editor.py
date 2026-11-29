"""T-04, step 3: the Monaco DAX editor in a pywebview window, with autocomplete fed from the live model.

measure_step3.py runs this from source. The window loads web3/index.html (or strict.html) through a plain file://
address. Monaco comes from web3/dist, built by editor/build.mjs.

A thread of its own starts the model's MCP server, connects to the model and reads its names (metadata.py), then
pushes them to the page as an AG-UI STATE_SNAPSHOT event (decision log row 38). The app makes these reads itself,
and only metadata reads are allowed; the AI isn't involved in step 3.

Refresh from model reads twice: once on the same connection, then after reconnecting. Both counts are recorded,
and the page gets the second. The first Windows run's refreshes never saw a measure added in Desktop (B-04).
- --source real: Microsoft's server, as installed for T-15 (pinned 1.0.1), started with --start --readonly. It
  connects to the Power BI Desktop model whose entry names --file. You must accept Microsoft's license first.
- --source fake: the Contoso stand-in in Microsoft's request shape (`core/rig/fake_real_mcp.py`, T-29), for offline checks.

As in step 2, the page reaches Python only through plain exposed functions (decision log row 36), and gets its
settings with run_js once it reports ready (B-03: no query string in a file address). Lines in the --report file:
READY, CATALOG (the model's names reached the page), DONE (everything still runs, for the port check), RESULT.
"""

import time

T0 = time.perf_counter()  # as early as possible: everything after this counts toward startup

import argparse  # noqa: E402
import asyncio  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import sys  # noqa: E402
import tempfile  # noqa: E402
import threading  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Any, Callable  # noqa: E402

import webview  # noqa: E402

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
HERE = Path(__file__).resolve().parent
WEB = HERE / "web3"

import metadata as md  # noqa: E402  (puts the limit suite and T-15's helpers on the path)
from ag_ui.core import StateSnapshotEvent  # noqa: E402
from fastmcp.client.transports import StdioTransport  # noqa: E402
from pydantic_ai.mcp import MCPToolset  # noqa: E402

from chat_core import Outbox  # noqa: E402
from step1_window import Reporter  # noqa: E402
from step2_chat import Pusher  # noqa: E402

REAL_SERVER_ARGS = ["--start", "--readonly"]  # documented flags only (decision log row 29); read-only as a second layer


def server_transport(source: str) -> StdioTransport:
    """The model's MCP server: Microsoft's, as installed for T-15, or the offline stand-in."""
    if source == "real":
        from probe_real_mcp import find_server_binary, server_environment  # T-15's launcher helpers
        env = server_environment()  # this terminal's environment minus secrets, with the license flag
        env["PBI_MODELING_MCP_AUDIT_LOG_PATH"] = tempfile.mkdtemp(prefix="pbi-mcp-audit-")  # Microsoft's log, kept apart
        return StdioTransport(command=str(find_server_binary()), args=REAL_SERVER_ARGS, env=env, keep_alive=False)
    fake = HERE.parent.parent / "core" / "rig" / "fake_real_mcp.py"  # promoted from this spike (T-29)
    return StdioTransport(command=sys.executable, args=[str(fake)], env=dict(os.environ))


class EditorCore:
    """The model reader, on its own thread with its own asyncio loop: start, connect, read, push; again on refresh."""

    def __init__(self, source: str, file_hint: str, port: int | None = None) -> None:
        self.source, self.file_hint, self.port = source, file_hint, port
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
            toolset = MCPToolset(server_transport(self.source))
            async with toolset:  # one server process for the whole session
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
        except Exception as error:  # the page shows it, and the report keeps it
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
        """Read on the same connection, then reconnect and read again: the counts show which one sees edits."""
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


class App:
    def __init__(self, opts: argparse.Namespace) -> None:
        self.opts = opts
        self.core = EditorCore(opts.source, opts.file, opts.port)
        self.reporter = Reporter(opts.report)
        self.ready_event, self.finished = threading.Event(), threading.Event()
        self.ready_at: float | None = None
        self.page_info: dict[str, Any] = {}
        self.page_stats: dict[str, Any] | None = None
        self.marks: dict[str, float] = {}
        self.closed = False


def page_functions(app: App) -> list[Callable[..., Any]]:
    """The only calls the page can make: plain functions for window.expose(), with no js_api object (row 36)."""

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
    parser = argparse.ArgumentParser(description="T-04 step 3: the Monaco DAX editor, fed from the live model.")
    parser.add_argument("--source", choices=["real", "fake"], default="fake")
    parser.add_argument("--file", default="Contoso Sales", help="text in the Desktop model's entry, e.g. its file name")
    parser.add_argument("--port", type=int, help="the Desktop model's port, if ListLocalInstances can't find it")
    parser.add_argument("--page", choices=["normal", "strict"], default="normal")
    parser.add_argument("--auto", action="store_true", help="the page runs the autocomplete checks by itself")
    parser.add_argument("--timeout", type=float, default=180.0, help="seconds to wait for the page to finish")
    parser.add_argument("--end-hold", type=float, default=2.0, help="seconds to keep running after DONE")
    parser.add_argument("--report", type=Path, help="file to write READY, CATALOG, DONE and RESULT lines to")
    return parser.parse_args(argv)


def page_url(opts: argparse.Namespace) -> str:
    """A plain file:// address, with no query string (B-03)."""
    return (WEB / ("strict.html" if opts.page == "strict" else "index.html")).as_uri()


def page_config(opts: argparse.Namespace) -> dict[str, Any]:
    return {"auto": opts.auto, "page": opts.page, "source": opts.source}


def first_result(opts: argparse.Namespace) -> dict[str, Any]:
    return {"source": opts.source, "page": opts.page, "auto": opts.auto, "frozen": getattr(sys, "frozen", False)}


def drive(app: App, window: Any, result: dict[str, Any], shown: dict[str, float]) -> None:
    """The run, on its own thread once the window is up. `window` needs run_js, evaluate_js and destroy."""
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
    except Exception as error:
        result["error"] = f"{type(error).__name__}: {error}"[:300]
    finally:
        if pusher is not None:
            pusher.stop.set()
            result["push"] = pusher.summary()
        app.core.close()
        result["core"] = app.core.summary
        app.reporter.emit("RESULT", result)
        if not app.closed:
            window.destroy()


def main() -> int:
    opts = parse_args()
    if not (WEB / "dist" / "editor.js").exists():
        print("Monaco isn't built yet: in the editor folder, run  npm ci  then  npm run build")
        return 2
    app = App(opts)
    app.core.start()  # its own thread: the window opens while the server starts and the names are read
    size = (980, 700) if opts.auto else (1100, 800)
    window = webview.create_window("Window shell spike, step 3", url=page_url(opts), width=size[0], height=size[1],
                                   text_select=True)
    window.expose(*page_functions(app))
    shown: dict[str, float] = {}
    window.events.shown += lambda: shown.setdefault("at", time.perf_counter())

    def on_closed() -> None:
        app.closed = True
        app.finished.set()

    window.events.closed += on_closed
    result = first_result(opts)
    webview.start(func=lambda: drive(app, window, result, shown), http_server=False, private_mode=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
