"""The session: the core's command and event API (decision log rows 36 and 38).

One conversation, as the window sees it. The window can do two things, and both come in as plain calls:
- `send(text)`: start a run with a message;
- `respond(interrupt_id, approved, digest_shown, reason)`: answer the approval card for a change that is waiting.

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
from typing import Any

from ag_ui.core import ResumeEntry, RunAgentInput, UserMessage
from pydantic_ai import Agent
from pydantic_ai.ui.ag_ui import AGUIAdapter

from .governance import Governance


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


class Session:
    """One conversation: the agent, our governance, the history (kept here, not in the window) and the waiting change.

    `send` and `respond` are called from the window's threads. They check the request, then hand the run to the
    core's own thread and return at once. The window sees what happens through the outbox.
    """

    def __init__(self, agent: Agent[None, Any], gov: Governance, *, thread_id: str = "chat") -> None:
        self.agent = agent
        self.gov = gov
        self.thread_id = thread_id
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
                self.start_s = round(time.perf_counter() - started, 2)
                self._started.set()
                await self._stop.wait()
        except BaseException as error:  # reported to whoever waits on start
            self._start_error = error
            self._started.set()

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

    # Running ----------------------------------------------------------------------------------------------------

    async def _run(self, *, message: str | None = None, resume: list[ResumeEntry] | None = None) -> None:
        try:
            self.runs += 1
            messages = [UserMessage(id=f"user-{self.runs}", role="user", content=message)] if message else []
            run_input = RunAgentInput(thread_id=self.thread_id, run_id=f"run-{self.runs}", state={}, messages=messages,
                                      tools=[], context=[], forwarded_props={}, resume=resume)
            adapter = AGUIAdapter(agent=self.agent, run_input=run_input, manage_message_history="server")

            def keep(result: Any) -> None:
                self.history[:] = result.all_messages()

            async for event in adapter.run_stream(message_history=list(self.history), on_complete=keep):
                data = event.model_dump(mode="json", by_alias=True, exclude_none=True)
                self._note(data)
                self.outbox.put(data)
        except Exception as error:  # the window shows it; the conversation stays usable
            self.outbox.put({"type": "RUN_ERROR", "message": f"{type(error).__name__}: {error}"[:300],
                             "timestamp": int(time.time() * 1000)})
        finally:
            with self._lock:
                self.busy = False
                self.idle.set()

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
        return {
            "start_s": self.start_s,
            "events_made": len(self.outbox),
            "runs": self.runs,
            "calls": {call_id: self.gov.audit.status_of(call_id) for call_id in self._calls},
            "audit_paired": self.gov.audit.all_paired(),
            "refused": self.refusals,
        }
