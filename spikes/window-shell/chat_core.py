"""T-04, step 2: the chat core behind the window. No window code here, so it also runs in plain tests.

The page and this core talk in AG-UI events through Pydantic AI's AG-UI adapter (ADR-0005 rule 3):
- A stand-in for Claude streams a reply at a steady pace, then proposes one change: creating a measure.
- Every tool call passes our checkpoint (the limit suite's governance prototype). A change pauses the run, and the
  page shows an approval card.
- The page answers through `respond`. It must name the change that's waiting and the fingerprint it showed you.
  The core then records the approval in our ledger and resumes the run. Any other answer is refused.
- Events wait in an outbox, numbered from 1, until the window takes them: Python pushes them (`--bridge push`), or
  the page pulls them (`--bridge pull`).

The conversation runs on its own thread with its own asyncio loop, so the window never waits on it. The fake Power BI
MCP server runs as a separate process over stdio, started once for the whole conversation. The stand-in model is
Pydantic AI's FunctionModel, so nothing opens a network connection.
"""

from __future__ import annotations

import asyncio
import json
import sys
import threading
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
LIMITS = HERE.parent / "pydantic-ai-limits"  # the governance prototype and the fake Power BI MCP server
if str(LIMITS) not in sys.path:
    sys.path.insert(0, str(LIMITS))

from ag_ui.core import ResumeEntry, RunAgentInput, UserMessage  # noqa: E402
from pydantic_ai import Agent, DeferredToolRequests  # noqa: E402
from pydantic_ai.models.function import AgentInfo, DeltaToolCall, FunctionModel  # noqa: E402
from pydantic_ai.ui.ag_ui import AGUIAdapter  # noqa: E402

from harness.governance import Governance, GovernanceHooks, GovernedToolset  # noqa: E402
from harness.scenario import pbi_toolset, read_log  # noqa: E402

# Made-up text about a made-up Contoso model: no real model content (workboard rules).
SENTENCES = (
    "The Contoso sales model has a Sales table and tables for Date, Product, Store and Customer.",
    "Total Sales adds up the Amount column, and Gross Margin takes the cost away from it.",
    "Most report pages filter by fiscal quarter, so the Date table marks the fiscal years.",
    "A measure for sales by region sums Amount and follows the relationship to Store.",
    "Returns are stored as negative amounts, which a separate measure can pick out.",
    "The Product table groups items into categories and subcategories for the visuals.",
    "Budget figures arrive monthly, so they relate to the Date table at month level.",
    "A new measure belongs in the Sales table, next to the measures it builds on.",
)

# The change each turn proposes, in the fake server's shape: one tool per object type, with an operation.
CHANGES = (
    {"operation": "create", "name": "Sales by Region", "table": "Sales", "expression": "SUM(Sales[Amount])"},
    {"operation": "create", "name": "Returns", "table": "Sales",
     "expression": "CALCULATE(SUM(Sales[Amount]), Sales[Amount] < 0)"},
)


# Markdown the way Claude writes it, for step 4's chat pages: a heading, a list and a DAX code block. Made up.
MARKDOWN_OPENING = ["### ", "What ", "I ", "found\n\n"]
MARKDOWN_LIST = ["\n\n- ", "**Sales** ", "holds ", "the ", "amounts\n", "- ", "**Store** ", "holds ", "the ",
                 "regions\n", "- ", "`Date` ", "marks ", "the ", "fiscal ", "years\n\n"]
# A hostile line, as a prompt-injected reply might carry it: the pages must show it as text or drop it, never run it.
MARKDOWN_HOSTILE = ["\n\n<img src=\"data:image/png;base64,AAAA\" onerror=\"window.__pwned=(window.__pwned||0)+1\"> ",
                    "<script>window.__pwned=(window.__pwned||0)+1</script>\n\n"]
MARKDOWN_CODE = ["\n\n```dax\n", "Sales by Region =\n", "    CALCULATE (\n", "        SUM ( Sales[Amount] ),\n",
                 "        ALLEXCEPT ( Store, Store[Region] )\n", "    )\n", "```\n\n"]


def reply_pieces(turn: int, words: int, markdown: bool = False) -> list[str]:
    """The reply for a turn, one word per streamed piece, with a paragraph break every four sentences.

    With markdown, the reply opens with a heading and carries a list and a DAX code block, streamed in pieces
    like the rest, so a page has to render markdown that arrives half-finished.
    """
    pieces: list[str] = []
    sentence = turn  # each turn starts on a different sentence
    while len(pieces) < words:
        text = SENTENCES[sentence % len(SENTENCES)]
        sentence += 1
        pieces += [word + " " for word in text.split()]
        if sentence % 4 == 0:
            pieces[-1] = pieces[-1].rstrip() + "\n\n"
    pieces = pieces[:words]
    if markdown:
        third = len(pieces) // 3
        pieces = (MARKDOWN_OPENING + pieces[:third] + MARKDOWN_LIST + MARKDOWN_HOSTILE + pieces[third:2 * third]
                  + MARKDOWN_CODE + pieces[2 * third:])
    pieces.append("I will propose the change now.")
    return pieces


def closing_pieces(outcome: Any) -> list[str]:
    """What the stand-in says once the change ran, or once you declined it."""
    content = outcome.content if isinstance(outcome.content, str) else json.dumps(outcome.content, default=str)
    if '"ok": true' in content or '"ok":true' in content:
        text = "Done. The measure is in the model, and the change is in the audit log."
    else:
        text = "Understood. I left the model unchanged."
    return [word + " " for word in text.split()]


def proposed_change(turn: int) -> dict[str, Any]:
    return dict(CHANGES[turn - 1]) if turn <= len(CHANGES) else {"operation": "create", "name": f"Probe {turn}"}


def stand_in_model(words: int, rate: float, markdown: bool = False) -> FunctionModel:
    """A stand-in for Claude: streams `words` words at `rate` words a second, then proposes a change.

    Each piece is due at a fixed time from the start, so the pace holds even where the system timer is coarse
    (about 15.6 ms on Windows): a late piece is followed by the next one at once, as a real stream catches up.
    """

    async def stream(messages: list[Any], info: AgentInfo):
        loop = asyncio.get_running_loop()
        parts = getattr(messages[-1], "parts", [])
        outcome = next((p for p in reversed(parts) if p.part_kind in ("tool-return", "retry-prompt")), None)
        turn = sum(1 for m in messages for p in getattr(m, "parts", []) if p.part_kind == "user-prompt")
        pieces = closing_pieces(outcome) if outcome is not None else reply_pieces(turn, words, markdown)
        started = loop.time()
        for index, piece in enumerate(pieces):
            wait = started + index / rate - loop.time()
            if wait > 0:
                await asyncio.sleep(wait)
            yield piece
        if outcome is None:
            yield {0: DeltaToolCall(name="measure_operations", json_args=json.dumps(proposed_change(turn)),
                                    tool_call_id=f"call-{turn}")}

    return FunctionModel(stream_function=stream)


class Outbox:
    """AG-UI events waiting for the page, numbered from 1 in the order the core made them. Thread safe.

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


class ChatCore:
    """One conversation: the agent, our governance, the history (kept here, not in the page) and the waiting change.

    `send` and `respond` are called from the window's threads. They check the request, then hand the run to the
    core's own thread and return at once. The page sees what happens through the outbox.
    """

    def __init__(self, log_path: Path, *, words: int = 400, rate: float = 50.0, markdown: bool = False) -> None:
        self.log_path = log_path
        self.outbox = Outbox()
        self.gov = Governance()
        self.agent = Agent(stand_in_model(words, rate, markdown), output_type=[str, DeferredToolRequests],
                           toolsets=[GovernedToolset(wrapped=pbi_toolset(log_path), gov=self.gov)],
                           capabilities=[GovernanceHooks(gov=self.gov)],
                           instructions="You edit a Power BI semantic model using the tools provided.")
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
        self._thread = threading.Thread(target=self._serve, name="chat-core", daemon=True)
        self._started = threading.Event()
        self._stop: asyncio.Event | None = None
        self._start_error: BaseException | None = None

    # Lifetime ---------------------------------------------------------------------------------------------------

    def start(self, wait_s: float | None = None) -> None:
        """Start the core's thread and the MCP server. With `wait_s`, wait until they're up."""
        self._thread.start()
        if wait_s is not None and not self.wait_started(wait_s):
            raise RuntimeError("the chat core did not start in time")

    def wait_started(self, wait_s: float) -> bool:
        if not self._started.wait(wait_s):
            return False
        if self._start_error is not None:
            raise RuntimeError(f"the chat core failed to start: {self._start_error!r}") from self._start_error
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

    # What the page can ask for --------------------------------------------------------------------------------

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
                self.gov.ledger.approve(waiting["tool_call_id"])  # our ledger, not the page, holds the approval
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
            run_input = RunAgentInput(thread_id="chat", run_id=f"run-{self.runs}", state={}, messages=messages,
                                      tools=[], context=[], forwarded_props={}, resume=resume)
            adapter = AGUIAdapter(agent=self.agent, run_input=run_input, manage_message_history="server")

            def keep(result: Any) -> None:
                self.history[:] = result.all_messages()

            async for event in adapter.run_stream(message_history=list(self.history), on_complete=keep):
                data = event.model_dump(mode="json", by_alias=True, exclude_none=True)
                self._note(data)
                self.outbox.put(data)
        except Exception as error:  # the page shows it; the conversation stays usable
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

    def writes(self) -> list[dict[str, Any]]:
        """What the fake Power BI server actually changed."""
        return [entry for entry in read_log(self.log_path) if entry["kind"] == "write"]

    def summary(self) -> dict[str, Any]:
        return {
            "start_s": self.start_s,
            "events_made": len(self.outbox),
            "runs": self.runs,
            "writes": [{"operation": w["operation"], "name": w["name"]} for w in self.writes()],
            "calls": {call_id: self.gov.audit.status_of(call_id) for call_id in self._calls},
            "audit_paired": self.gov.audit.all_paired(),
            "refused": self.refusals,
        }
