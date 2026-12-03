"""The session: the core's command and event API (decision log rows 36 and 38).

One conversation, as the window sees it. The window can do three things, and all come in as plain calls:
- `send(text)`: start a run with a message;
- `respond(interrupt_id, approved, digest_shown, reason)`: answer the approval card for a change that is waiting;
- `undo(change_id, force_drift=False)`: reverse an applied change (newer-first, drift check, append-only history).

Everything that happens comes back as AG-UI events, which wait in an `Outbox`, numbered from 1, until the window
takes them. The core pushes them (row 38); the window never has to ask.

The rules that keep the window from approving by itself (row 36):
- an answer must name the change that is waiting, and carry the fingerprint the card showed;
- a second answer to the same card is refused;
- the approval is recorded in our own ledger, by the core, not by anything the window sent.

The conversation runs on its own thread with its own asyncio loop, so the window never waits on it. The agent is
supplied by the caller: the app wires the real model and Microsoft's server; the tests wire fakes. This module
imports nothing provider-specific (ADR-0004).
"""

from __future__ import annotations

import asyncio
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from ag_ui.core import ResumeEntry, RunAgentInput, UserMessage
from pydantic_ai import Agent
from pydantic_ai.ui.ag_ui import AGUIAdapter

from .efficiency import EfficiencyService
from .governance import AuditLog, Governance, undo as apply_undo
from .governance.checkpoint import mcp_result_failed, measure_dicts_from_get_reply
from .governance.undo import SnapshotReader
from .health import ModelHealthService


class Outbox:
    """AG-UI events waiting for the window, numbered from 1 in the order the core made them. Thread safe.

    Nothing is removed, so asking again with the same cursor gives the same events: a lost answer loses nothing.
    """

    def __init__(self) -> None:
        self._items: list[dict[str, Any]] = []
        self._changed = threading.Condition()

    def put(self, event: dict[str, Any]) -> None:
        with self._changed:
            self._items.append({"seq": len(self._items) + 1, "event": event})
            self._changed.notify_all()

    def after(self, cursor: int, wait_s: float = 0.0) -> list[dict[str, Any]]:
        """Every event numbered above `cursor`, waiting up to `wait_s` seconds for one to arrive."""
        cursor = max(0, int(cursor))
        with self._changed:
            self._changed.wait_for(lambda: len(self._items) > cursor, timeout=wait_s)
            return self._items[cursor:]

    def __len__(self) -> int:
        with self._changed:
            return len(self._items)


class _MemoryMeasureReader:
    """SnapshotReader backed by a pre-fetched map (safe to use on the session loop)."""

    def __init__(self, measures: dict[tuple[str, str], dict[str, Any] | None]) -> None:
        self._measures = measures

    def get_measure(self, table: str, name: str) -> dict[str, Any] | None:
        return self._measures.get((table, name))


class _PendingExecutor:
    """Collects the reverse call so Session can await it on the event loop."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def apply(self, tool: str, args: dict[str, Any]) -> None:
        self.calls.append((tool, args))


class Session:
    """One conversation: the agent, our governance, the history (kept here, not in the window) and the waiting change.

    `send`, `respond` and `undo` are called from the window's threads. They check the request, then hand work to the
    core's own thread and return at once (or with a plain result). The window sees what happens through the outbox.
    """

    def __init__(self, agent: Agent[None, Any], gov: Governance, *, thread_id: str = "chat",
                 data_root_path: Path | str | None = None, file_key: str = "default",
                 session_id: str | None = None, mcp: Any = None,
                 redaction: str = "metadata", connection_holder: Any = None,
                 efficiency: EfficiencyService | None = None,
                 model_health: ModelHealthService | None = None,
                 llm_provider: str | None = None, llm_model: str | None = None) -> None:
        self.agent = agent
        self.gov = gov
        self.thread_id = thread_id
        self.session_id = session_id or str(uuid.uuid4())
        self.file_key = file_key
        self.mcp = mcp  # raw MCPToolset for app-authored Get / undo writes
        # T-25: one holder for Connect / reconnect (row 28 + row 54). Prefer explicit arg, else gov's.
        self.connection_holder = connection_holder if connection_holder is not None else getattr(
            gov, "connection_holder", None)
        if self.connection_holder is not None and getattr(gov, "connection_holder", None) is None:
            gov.connection_holder = self.connection_holder
        self.outbox = Outbox()
        self.history: list[Any] = []
        self.waiting: dict[str, Any] | None = None  # the change the last run paused on, as the card shows it
        self.busy = False
        self.runs = 0
        self.refusals: list[dict[str, str]] = []  # requests the core turned away, for the report
        self.idle = threading.Event()
        self.idle.set()
        self.start_s: float | None = None  # how long the core and the MCP server took to start
        self._calls: dict[str, dict[str, str]] = {}  # tool call ID -> tool name and argument text, from the stream
        self._lock = threading.Lock()
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._serve, name="session", daemon=True)
        self._started = threading.Event()
        self._stop: asyncio.Event | None = None
        self._start_error: BaseException | None = None
        self._connect_error: str | None = None  # soft Connect miss; MCP stays up for retry (Bugbot)
        self._reverted: list[dict[str, Any]] = []  # append-only history notes for undos

        root = Path(data_root_path) if data_root_path is not None else None
        # Wire durable audit + snapshots when a root is given (tests inject tmp_path).
        if root is not None:
            root.mkdir(parents=True, exist_ok=True)
            if not isinstance(gov.audit, AuditLog) or gov.audit.root is None:
                gov.audit = AuditLog(session_id=self.session_id, root=root, redaction=redaction)  # type: ignore[arg-type]
            else:
                gov.audit.session_id = self.session_id
                gov.audit.root = root
            gov.file_key = file_key
            if gov.snapshot_store is None:
                gov.configure_store(root, file_key=file_key)
        else:
            gov.audit.session_id = self.session_id

        # AI Efficiency Phase 1: usage ledger (metadata only). Failures never break chat.
        self.efficiency = efficiency or EfficiencyService(
            session_id=self.session_id,
            data_root=root,
            provider=llm_provider,
            model=llm_model,
        )
        # Model Health: local Contoso/demo audit snapshot (never triggers an AI request).
        self.model_health = model_health or ModelHealthService(
            session_id=self.session_id,
            project_id=file_key or "contoso-sales",
            demo_mode=True,
        )

    # Lifetime ---------------------------------------------------------------------------------------------------

    def start(self, wait_s: float | None = None) -> None:
        """Start the core's thread and the MCP server. With `wait_s`, wait until they're up."""
        self._thread.start()
        if wait_s is not None and not self.wait_started(wait_s):
            raise RuntimeError("the session did not start in time")

    def wait_started(self, wait_s: float) -> bool:
        if not self._started.wait(wait_s):
            return False
        if self._start_error is not None:
            raise RuntimeError(f"the session failed to start: {self._start_error!r}") from self._start_error
        return True

    def close(self, wait_s: float = 15.0) -> None:
        """Stop the MCP server and the core's thread."""
        if self._stop is not None:
            self._loop.call_soon_threadsafe(self._stop.set)
        if self._thread.is_alive():
            self._thread.join(wait_s)

    def _serve(self) -> None:
        asyncio.set_event_loop(self._loop)
        try:
            self._loop.run_until_complete(self._lifetime())
        finally:
            self._loop.close()

    async def _lifetime(self) -> None:
        self._stop = asyncio.Event()
        started = time.perf_counter()
        try:
            async with self.agent:  # starts the MCP server once, for the whole conversation
                # App-managed Connect (row 28): when the holder has no pin yet (real Microsoft server),
                # try once before the window can send. Contoso fake pre-pins / autoconnects, so it skips.
                # A miss must not tear down the MCP child — Desktop may open later; send retries Connect.
                if self.connection_holder is not None and self.connection_holder.pinned is None:
                    await self._ensure_desktop_connection()
                self.start_s = round(time.perf_counter() - started, 2)
                self._started.set()
                await self._stop.wait()
        except BaseException as error:  # reported to whoever waits on start
            self._start_error = error
            self._started.set()

    async def _ensure_desktop_connection(self) -> str | None:
        """Connect when the holder has no pin. Returns a refusal reason, or None when pinned.

        Soft on miss: leave the MCP server running so the person can open Desktop and try again.
        """
        holder = self.connection_holder
        if holder is None or holder.pinned is not None:
            self._connect_error = None
            return None
        try:
            found = await holder.connect()
        except Exception as error:  # MCP/tool failure: soft refuse, keep the child process
            reason = f"could not connect to Power BI Desktop: {type(error).__name__}: {error}"[:200]
            self._connect_error = reason
            return reason
        if found.get("pinned"):
            self._connect_error = None
            return None
        reason = (f"no open Power BI Desktop model matched {holder.file_hint!r}; "
                  "open the model and try again")
        self._connect_error = reason
        # Do not post RUN_ERROR: the chat page treats that as a failed run and clears busy,
        # which can re-enable the composer while send is still blocked in Connect (Bugbot).
        return reason

    def _require_desktop_connection(self) -> str | None:
        """Sync wrapper: retry Connect if still unpinned. Refusal reason or None (never raises)."""
        if self.connection_holder is None or self.connection_holder.pinned is not None:
            return None
        try:
            future = asyncio.run_coroutine_threadsafe(self._ensure_desktop_connection(), self._loop)
            return future.result(30)
        except Exception as error:  # timeout or MCP exception → plain refusal (Bugbot)
            reason = f"could not connect to Power BI Desktop: {type(error).__name__}: {error}"[:200]
            self._connect_error = reason
            return reason

    # What the window can ask for -------------------------------------------------------------------------------

    def send(self, text: str) -> dict[str, Any]:
        """Start a run with your message, unless a run is going or a change is waiting for your answer."""
        text = str(text or "").strip()
        try:
            started = self.wait_started(30)
        except RuntimeError as error:
            return self._refuse("send", str(error)[:200])
        if not started:
            return self._refuse("send", "the core is still starting")
        if reason := self._require_desktop_connection():
            return self._refuse("send", reason)
        with self._lock:
            if self.busy:
                return self._refuse("send", "a reply is still running")
            if self.waiting is not None:
                return self._refuse("send", "answer the waiting change first")
            if not text:
                return self._refuse("send", "the message is empty")
            self.busy = True
            self.idle.clear()
        asyncio.run_coroutine_threadsafe(self._run(message=text), self._loop)
        return {"ok": True}

    def respond(self, interrupt_id: str, approved: bool, digest_shown: str | None,
                reason: str | None = None) -> dict[str, Any]:
        """Your answer on the approval card: only for the change that's waiting, and only as the card showed it."""
        if not self.idle.wait(5):  # the run that paused may still be finishing
            return self._refuse("respond", "a reply is still running")
        with self._lock:
            waiting = self.waiting
            if self.busy:
                return self._refuse("respond", "a reply is still running")
            if waiting is None or interrupt_id != waiting["interrupt_id"]:
                return self._refuse("respond", "no change is waiting for that answer")
            if approved is True and digest_shown != waiting["digest"]:
                return self._refuse("respond", "the change on the card is not the change waiting")
            self.waiting = None  # one answer per card
            self.busy = True
            self.idle.clear()
            if approved is True:
                self.gov.ledger.approve(waiting["tool_call_id"])  # our ledger, not the window, holds the approval
            payload: dict[str, Any] = {"approved": approved is True}
            if reason and approved is not True:
                payload["reason"] = str(reason)[:200]
            entry = ResumeEntry(interrupt_id=interrupt_id, status="resolved", payload=payload)
        asyncio.run_coroutine_threadsafe(self._run(resume=[entry]), self._loop)
        return {"ok": True}

    def undo(self, change_id: str, *, force_drift: bool = False) -> dict[str, Any]:
        """Reverse an applied change. Plain values only (row 36). Never rewrites history — appends Reverted."""
        try:
            started = self.wait_started(30)
        except RuntimeError as error:
            return self._refuse("undo", str(error)[:200])
        if not started:
            return self._refuse("undo", "the core is still starting")
        if not self.idle.wait(5):
            return self._refuse("undo", "a reply is still running")
        with self._lock:
            if self.busy:
                return self._refuse("undo", "a reply is still running")
            if self.waiting is not None:
                return self._refuse("undo", "answer the waiting change first")
            if self.gov.mode == "read_only":
                return self._refuse("undo", "Read only mode is on, so undo is disabled")
            self.busy = True
            self.idle.clear()
        future = asyncio.run_coroutine_threadsafe(
            self._undo(change_id, force_drift=force_drift), self._loop)

        def _clear_busy(_fut: Any) -> None:
            with self._lock:
                self.busy = False
                self.idle.set()

        try:
            return future.result(timeout=60)
        except TimeoutError:
            # Keep busy until _undo finishes so a follow-up send/undo cannot overlap the MCP write.
            future.add_done_callback(_clear_busy)
            return self._refuse("undo", "undo timed out; still finishing")
        except Exception as error:
            return self._refuse("undo", str(error)[:200])
        finally:
            if future.done():
                _clear_busy(future)

    # Running ----------------------------------------------------------------------------------------------------

    async def _run(self, *, message: str | None = None, resume: list[ResumeEntry] | None = None) -> None:
        operation_id = f"run-{self.runs + 1}"
        message_id = f"user-{self.runs + 1}" if message else None
        started = time.perf_counter()
        run_status = "succeeded"
        try:
            self.runs += 1
            operation_id = f"run-{self.runs}"
            message_id = f"user-{self.runs}" if message else message_id
            messages = [UserMessage(id=f"user-{self.runs}", role="user", content=message)] if message else []
            run_input = RunAgentInput(thread_id=self.thread_id, run_id=operation_id, state={}, messages=messages,
                                      tools=[], context=[], forwarded_props={}, resume=resume)
            # include_usage when the installed AG-UI adapter supports it (ag-ui-protocol >= 1.0).
            try:
                adapter = AGUIAdapter(agent=self.agent, run_input=run_input, manage_message_history="server",
                                      include_usage=True)
            except TypeError:
                adapter = AGUIAdapter(agent=self.agent, run_input=run_input, manage_message_history="server")

            def keep(result: Any) -> None:
                self.history[:] = result.all_messages()
                try:
                    rows = self.efficiency.record_from_run_result(
                        result,
                        operation_id=operation_id,
                        message_id=message_id,
                        status=run_status,  # type: ignore[arg-type]
                        stage=None,
                        started_s=started,
                    )
                    footer = self.efficiency.message_footer(operation_id)
                    session_cost = self.efficiency.session_cost_label()
                    self.outbox.put({
                        "type": "RUNE_USAGE",
                        "operationId": operation_id,
                        "messageId": message_id,
                        "records": len(rows),
                        "footer": footer,
                        "sessionCost": session_cost,
                        "timestamp": int(time.time() * 1000),
                    })
                except Exception:
                    pass  # telemetry must not break the conversation

            async for event in adapter.run_stream(message_history=list(self.history), on_complete=keep):
                data = event.model_dump(mode="json", by_alias=True, exclude_none=True)
                self._note(data)
                self.outbox.put(data)
        except Exception as error:  # the window shows it; the conversation stays usable
            run_status = "failed"
            try:
                self.efficiency.record_api_attempt(
                    operation_id=operation_id,
                    message_id=message_id,
                    status="failed",
                    action="chat",
                    latency_ms=round((time.perf_counter() - started) * 1000, 1),
                )
            except Exception:
                pass
            self.outbox.put({"type": "RUN_ERROR", "message": f"{type(error).__name__}: {error}"[:300],
                             "timestamp": int(time.time() * 1000)})
        finally:
            with self._lock:
                self.busy = False
                self.idle.set()

    async def _async_get_measure(self, table: str, name: str) -> dict[str, Any] | None:
        if self.mcp is None:
            if self.gov.reader is not None:
                return self.gov.reader.get_measure(table, name)
            return None
        try:
            # Same pin as post-reconnect writes: omit-name Get can return empty after ensure_fresh.
            get_request: dict[str, Any] = {
                "operation": "Get",
                "references": [{"tableName": table, "name": name}],
            }
            pinned = getattr(self.connection_holder, "pinned", None) if self.connection_holder else None
            if pinned:
                get_request["connectionName"] = pinned
            result = await self.mcp.direct_call_tool("measure_operations", {"request": get_request})
            items = measure_dicts_from_get_reply(result)
            if items:
                item = items[0]
                return {"table": table, "name": name, "expression": item.get("expression"),
                        "formatString": item.get("formatString")}
            if isinstance(result, dict) and ("data" in result or "results" in result):
                return None
        except Exception:
            pass
        try:
            result = await self.mcp.direct_call_tool(
                "measure_operations", {"operation": "get", "name": name, "table": table})
            if isinstance(result, dict) and result.get("expression") is not None:
                return {"table": result.get("table") or table, "name": name,
                        "expression": result.get("expression")}
        except Exception:
            return None
        return None

    def _undo_outcome(self, call_id: str, *, status: str, reason: str = "", started: float) -> None:
        self.gov.audit.add(event="outcome", call_id=call_id, tool="undo", operation="undo",
                           status=status, reason=reason,
                           duration_ms=round((time.perf_counter() - started) * 1000, 1))

    async def _undo(self, change_id: str, *, force_drift: bool) -> dict[str, Any]:
        store = self.gov.snapshot_store
        if store is None:
            change = next((s for s in self.gov.snapshots if s.get("change_id") == change_id), None)
            changes = list(self.gov.snapshots)
        else:
            try:
                change = store.require(change_id, file_key=self.file_key)
            except KeyError:
                return self._refuse("undo", "change not found for this file")
            changes = [c for c in store.list(self.file_key) if c.get("kind") != "status"]

        call_id = f"undo-{change_id}"
        started = time.perf_counter()
        self.gov.audit.add(event="decision", call_id=call_id, tool="undo", operation="undo",
                           mode=self.gov.mode, tier=self.gov.egress_tier, approved_flag=True,
                           change_id=change_id)

        if change is None:
            self._undo_outcome(call_id, status="refused", reason="change not found", started=started)
            return self._refuse("undo", "change not found for this file")

        # T-25: fresh model copy before drift reads (row 54). Fail closed if reconnect drops the pin.
        if self.connection_holder is not None:
            try:
                await self.connection_holder.ensure_fresh("undo")
            except Exception as exc:
                self._undo_outcome(call_id, status="refused",
                                   reason=f"reconnect failed: {exc}"[:200], started=started)
                return self._refuse("undo", "reconnect failed before undo; model view is not current")

        # Prefetch measure state so drift checks stay sync-safe on this running loop.
        fetched: dict[tuple[str, str], dict[str, Any] | None] = {}
        for target in change.get("targets") or []:
            table, name = str(target.get("table") or ""), str(target.get("name") or "")
            fetched[(table, name)] = await self._async_get_measure(table, name)
        reader: SnapshotReader = self.gov.reader or _MemoryMeasureReader(fetched)
        executor = _PendingExecutor()

        # Validate first — do not reverse or write an undo snapshot until allowed.
        result = apply_undo(change, changes=changes, reader=reader, executor=executor,
                            force_drift=force_drift, file_key=self.file_key)
        if not result.get("ok"):
            self._undo_outcome(call_id, status="refused", reason=result.get("reason", ""), started=started)
            refused = {"ok": False, "reason": result.get("reason", "")}
            if result.get("needs_force_drift"):
                refused["needs_force_drift"] = True
            self.refusals.append({"request": "undo", "reason": refused["reason"]})
            return refused

        if executor.calls and self.mcp is None:
            self._undo_outcome(call_id, status="refused", reason="no MCP toolset wired for undo", started=started)
            return self._refuse("undo", "no MCP toolset wired for undo")

        # Measure recipes today are a single reverse MCP call; keep that invariant (B-10).
        if len(executor.calls) > 1:
            self._undo_outcome(call_id, status="refused",
                               reason="multi-step reverse is not supported", started=started)
            return self._refuse("undo", "multi-step reverse is not supported")

        # Fail closed before reverse if taking an undo snapshot would evict this target (B-11).
        if store is not None:
            victims = store.would_evict(self.file_key, protect={change_id}, adding=1)
            if change_id in victims:
                self._undo_outcome(call_id, status="refused",
                                   reason="snapshot store at capacity", started=started)
                return self._refuse("undo", "snapshot store at capacity")
            store.protect(change_id)

        reverse_ok = False
        try:
            for tool, args in executor.calls:
                mcp_result = await self.mcp.direct_call_tool(tool, args)
                if reason := mcp_result_failed(mcp_result):
                    self._undo_outcome(call_id, status="failed", reason=reason, started=started)
                    return self._refuse("undo", f"reverse write failed: {reason}")
            reverse_ok = True
        except Exception as exc:
            self._undo_outcome(call_id, status="failed", reason=str(exc)[:200], started=started)
            return self._refuse("undo", f"reverse write failed: {exc}"[:200])
        finally:
            if store is not None and not reverse_ok:
                store.unprotect(change_id)

        # Mark reverted only after every reverse call was observed successful (B-10).
        try:
            if store is not None:
                store.mark(change_id, status="reverted", file_key=self.file_key)
            for item in self.gov.snapshots:
                if item.get("change_id") == change_id:
                    item["status"] = "reverted"
        except Exception as exc:
            self.gov.audit.add(event="undo", call_id=call_id, tool="undo", operation="undo",
                               status="diverged", change_id=change_id,
                               reason="store update failed after reverse")
            self._undo_outcome(call_id, status="failed",
                               reason="store update failed after reverse", started=started)
            return self._refuse(
                "undo",
                "the model may already be reverted; refresh History or contact support "
                f"(store update failed: {exc})"[:200],
            )
        finally:
            if store is not None:
                store.unprotect(change_id)

        # Informational undo-of-undo snapshot only after the original is safely reverted (B-11).
        try:
            if self.gov.snapshot_fails:
                raise RuntimeError("snapshot store unavailable")
            reverse = (change.get("reverse_plan") or {})
            if store is not None and reverse.get("args"):
                store.take(
                    tool=str(reverse.get("tool") or change.get("tool")),
                    operation="undo",
                    args=dict(reverse.get("args") or {}),
                    call_id=call_id,
                    before=[],
                    reverse_plan={},
                    targets=list(change.get("targets") or []),
                    undoable=False,
                    reason="snapshot of an undo; not itself one-click undoable",
                    status="applied",
                    file_key=self.file_key,
                )
        except Exception:
            # Original is already reverted; a missing informational row must not fail the undo.
            pass

        note = {"kind": "reverted", "change_id": change_id, "at": time.time(),
                "description": f"Reverted: {change.get('tool')} {change.get('operation')}"}
        self._reverted.append(note)
        self.gov.audit.add(event="undo", call_id=call_id, tool="undo", operation="undo",
                           status="ok", change_id=change_id)
        self._undo_outcome(call_id, status="ok", started=started)

        # Minimal custom event so T-31 History can refresh (AG-UI-friendly outbox shape).
        self.outbox.put({
            "type": "CUSTOM",
            "name": "history_changed",
            "value": {"change_id": change_id, "status": "reverted", "note": note["description"]},
            "timestamp": int(time.time() * 1000),
        })
        return {"ok": True, "change_id": change_id}

    def _note(self, event: dict[str, Any]) -> None:
        """Keep what the approval card shows: the proposed call, and the pause that waits on it."""
        kind = event.get("type")
        if kind == "TOOL_CALL_START":
            self._calls[event["toolCallId"]] = {"tool": event["toolCallName"], "args": ""}
        elif kind == "TOOL_CALL_ARGS" and event.get("toolCallId") in self._calls:
            self._calls[event["toolCallId"]]["args"] += event.get("delta", "")
        elif kind == "RUN_FINISHED" and (event.get("outcome") or {}).get("type") == "interrupt":
            interrupt = event["outcome"]["interrupts"][0]
            call = self._calls.get(interrupt["toolCallId"], {})
            self.waiting = {"interrupt_id": interrupt["id"], "tool_call_id": interrupt["toolCallId"],
                            "tool": call.get("tool"), "args": call.get("args"),
                            "digest": (interrupt.get("metadata") or {}).get("args_digest")}

    # Reporting --------------------------------------------------------------------------------------------------

    def _refuse(self, request: str, reason: str) -> dict[str, Any]:
        self.refusals.append({"request": request, "reason": reason})
        return {"ok": False, "reason": reason}

    def summary(self) -> dict[str, Any]:
        efficiency: dict[str, Any] = {}
        try:
            efficiency = self.efficiency.aggregate_session()
        except Exception:
            efficiency = {"error": "unavailable"}
        return {
            "start_s": self.start_s,
            "session_id": self.session_id,
            "file_key": self.file_key,
            "events_made": len(self.outbox),
            "runs": self.runs,
            "calls": {call_id: self.gov.audit.status_of(call_id) for call_id in self._calls},
            "audit_paired": self.gov.audit.all_paired(),
            "refused": self.refusals,
            "reverted": list(self._reverted),
            "efficiency": efficiency,
        }
