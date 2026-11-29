"""Approvals through Pydantic AI's AG-UI adapter, with our checkpoint and approval ledger (T-04, ADR-0005 rule 3).

The window will talk to the core in AG-UI events: an approval is an AG-UI interrupt, and the answer comes back as a
resume entry. These tests show that the adapter's flow and our ledger together keep the guarantees the limit suite
already proves for direct runs. A change runs only after the app records your approval, exactly once, with exactly
the arguments you approved. A stand-in model streams the text, and the fake Power BI MCP server runs as a separate
process, as everywhere in this suite.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest
from ag_ui.core import ResumeEntry, RunAgentInput, UserMessage
from pydantic_ai import Agent, DeferredToolRequests
from pydantic_ai.models.function import AgentInfo, DeltaToolCall, FunctionModel
from pydantic_ai.ui.ag_ui import AGUIAdapter

from companion.governance import GovernanceHooks, GovernedToolset
from rig.fake_policy import RigGovernance
from rig.scenario import pbi_toolset, read_log

pytestmark = pytest.mark.anyio
WRITE = {"operation": "create", "name": "Probe"}


async def scripted(messages: list[Any], info: AgentInfo):
    """Stream a sentence, then propose one write. After any tool outcome, stream a closing sentence."""
    if any(type(p).__name__ == "ToolReturnPart" for p in getattr(messages[-1], "parts", [])):
        yield "Done."
        return
    for word in "I will create the measure now.".split():
        yield word + " "
        await asyncio.sleep(0)
    yield {0: DeltaToolCall(name="measure_operations", json_args=json.dumps(WRITE), tool_call_id="call-1")}


class Session:
    """One conversation: the agent, our governance, the history kept on the server, and the fake server's log."""

    def __init__(self, log: Path) -> None:
        self.log, self.gov, self.history = log, RigGovernance(), []
        self.agent = Agent(FunctionModel(stream_function=scripted), output_type=[str, DeferredToolRequests],
                           toolsets=[GovernedToolset(wrapped=pbi_toolset(log), gov=self.gov)],
                           capabilities=[GovernanceHooks(gov=self.gov)])

    async def run(self, *, message: str | None = None, resume: list[ResumeEntry] | None = None) -> list[dict[str, Any]]:
        messages = [UserMessage(id=f"u{len(self.history)}", role="user", content=message)] if message else []
        run_input = RunAgentInput(thread_id="t", run_id=f"r{len(self.history)}", state={}, messages=messages,
                                  tools=[], context=[], forwarded_props={}, resume=resume)
        adapter = AGUIAdapter(agent=self.agent, run_input=run_input, manage_message_history="server")

        def keep(result: Any) -> None:
            self.history[:] = result.all_messages()

        return [event.model_dump(mode="json", by_alias=True, exclude_none=True)
                async for event in adapter.run_stream(message_history=list(self.history), on_complete=keep)]

    def writes(self) -> list[dict[str, Any]]:
        return [e for e in read_log(self.log) if e["kind"] == "write"]


def interrupt_of(events: list[dict[str, Any]]) -> dict[str, Any]:
    outcome = events[-1].get("outcome") or {}
    assert events[-1]["type"] == "RUN_FINISHED" and outcome.get("type") == "interrupt", events[-1]
    return outcome["interrupts"][0]


def approve(interrupt: dict[str, Any], **payload: Any) -> list[ResumeEntry]:
    return [ResumeEntry(interrupt_id=interrupt["id"], status="resolved", payload={"approved": True, **payload})]


async def test_ag_ui_write_ends_the_run_with_an_approval_interrupt(tmp_path):
    session = Session(tmp_path / "log.jsonl")
    events = await session.run(message="Create the measure")
    interrupt = interrupt_of(events)
    assert interrupt["toolCallId"] == "call-1" and interrupt["reason"] == "tool_call"
    assert interrupt["responseSchema"]["required"] == ["approved"]
    assert interrupt["metadata"]["args_digest"]  # our checkpoint's fingerprint of the exact arguments
    assert [e["type"] for e in events].count("TEXT_MESSAGE_CONTENT") >= 3  # the text streamed in pieces
    assert session.writes() == []


async def test_ag_ui_approved_resume_runs_the_write_exactly_once(tmp_path):
    session = Session(tmp_path / "log.jsonl")
    interrupt = interrupt_of(await session.run(message="Create the measure"))
    session.gov.ledger.approve(interrupt["toolCallId"])  # the app records your click
    events = await session.run(resume=approve(interrupt))
    assert "TOOL_CALL_RESULT" in [e["type"] for e in events]
    assert len(session.writes()) == 1


async def test_ag_ui_replayed_approval_never_writes_twice(tmp_path):
    session = Session(tmp_path / "log.jsonl")
    interrupt = interrupt_of(await session.run(message="Create the measure"))
    session.gov.ledger.approve(interrupt["toolCallId"])
    await session.run(resume=approve(interrupt))
    replay = await session.run(resume=approve(interrupt))  # a double click, or a retried request
    assert "TOOL_CALL_RESULT" not in [e["type"] for e in replay]
    assert len(session.writes()) == 1


async def test_ag_ui_declined_approval_never_writes(tmp_path):
    session = Session(tmp_path / "log.jsonl")
    interrupt = interrupt_of(await session.run(message="Create the measure"))
    events = await session.run(resume=[ResumeEntry(interrupt_id=interrupt["id"], status="resolved",
                                                   payload={"approved": False, "reason": "Not now"})])
    assert session.writes() == []
    assert "Not now" in json.dumps([e for e in events if e["type"] == "TOOL_CALL_RESULT"])  # the model is told why


async def test_ag_ui_approval_the_app_never_recorded_is_refused(tmp_path):
    # A resume that says "approved" without the app recording your approval: our ledger refuses it.
    session = Session(tmp_path / "log.jsonl")
    interrupt = interrupt_of(await session.run(message="Create the measure"))
    await session.run(resume=approve(interrupt))
    assert session.writes() == []
    assert session.gov.audit.status_of(interrupt["toolCallId"]) == "refused"


async def test_ag_ui_approve_with_edits_runs_only_the_edit_you_approved(tmp_path):
    edited = {"operation": "create", "name": "Probe (edited)"}
    session = Session(tmp_path / "log.jsonl")
    interrupt = interrupt_of(await session.run(message="Create the measure"))
    session.gov.ledger.approve(interrupt["toolCallId"], override_args=edited)  # your edit, recorded by the app
    await session.run(resume=approve(interrupt, editedArgs=edited))
    assert [w["name"] for w in session.writes()] == ["Probe (edited)"]

    other = Session(tmp_path / "other.jsonl")  # an edit in the resume that the app never recorded is refused
    interrupt = interrupt_of(await other.run(message="Create the measure"))
    other.gov.ledger.approve(interrupt["toolCallId"])
    await other.run(resume=approve(interrupt, editedArgs=edited))
    assert other.writes() == []
    assert "differ" in other.gov.audit.reason_of(interrupt["toolCallId"])  # refused, and for that reason


async def test_ag_ui_approval_for_a_call_the_model_never_made_is_rejected(tmp_path):
    session = Session(tmp_path / "log.jsonl")
    interrupt_of(await session.run(message="Create the measure"))
    forged = [ResumeEntry(interrupt_id="int-call-999", status="resolved", payload={"approved": True})]
    events = await session.run(resume=forged)
    assert "TOOL_CALL_RESULT" not in [e["type"] for e in events]
    assert session.writes() == []
    errors = [e for e in events if e["type"] == "RUN_ERROR"]  # actively rejected, not silently ignored
    assert errors and "not waiting on" in errors[0]["message"]
