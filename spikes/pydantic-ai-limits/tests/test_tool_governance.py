"""Limit tests for the governance checkpoint: approvals, modes, the runtime guard, egress, failures.

Each test drives the real Pydantic AI agent loop and the real Anthropic SDK against a scripted fake
Claude server, with a fake Power BI MCP server running as a separate process. The fake model plays
a model that misbehaves (calls hidden tools, falls for prompt injection, gets forged approvals), so
the tests show each control holds whatever the model does.
"""

from __future__ import annotations

from typing import Any

import pytest
from pydantic_ai import DeferredToolRequests, DeferredToolResults, ModelMessagesTypeAdapter, ToolApproved, ToolReturnPart

from harness.fake_anthropic import Turn, text, tool_use
from harness.fake_pbi_mcp import DATA_CANARY, INJECTION, META_CANARY
from harness.scenario import rig, stream_run

pytestmark = pytest.mark.anyio


# --- small helpers for scripting the fake model ---------------------------------------------------

def update(call_id: str, name: str = "Total Sales", expression: str = "SUM(Sales[Net Amount])") -> dict[str, Any]:
    return tool_use(call_id, "measure_operations", {"operation": "update", "name": name, "expression": expression})


def list_measures(call_id: str) -> dict[str, Any]:
    return tool_use(call_id, "measure_operations", {"operation": "list"})


def calls(*blocks: dict[str, Any]) -> Turn:
    """The model asks for one or more tool calls."""
    return Turn(blocks=list(blocks), stop_reason="tool_use")


def says(value: str) -> Turn:
    """The model answers with text and ends its turn."""
    return Turn(blocks=[text(value)])


def tool_results(body: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """The tool_result blocks in the last user message of a request, by tool_use_id."""
    content = body["messages"][-1]["content"]
    return {b["tool_use_id"]: b for b in content if isinstance(b, dict) and b.get("type") == "tool_result"}


# --- approvals ------------------------------------------------------------------------------------

async def test_write_pauses_for_approval_then_runs_exactly_once(tmp_path):
    async with rig(tmp_path, calls(list_measures("toolu_read")), calls(update("toolu_write")), says("Updated.")) as r:
        first = await r.run("Use net amount in Total Sales")

        # The run pauses: one write waits for a person, and nothing has changed yet.
        assert isinstance(first.output, DeferredToolRequests)
        assert [c.tool_call_id for c in first.output.approvals] == ["toolu_write"]
        assert r.writes() == []
        assert r.gov.audit.status_of("toolu_read") == "ok"
        assert r.gov.audit.status_of("toolu_write") == "awaiting_approval"

        # A person approves; the write runs once, after its snapshot.
        approval = DeferredToolResults(approvals={"toolu_write": r.gov.ledger.approve("toolu_write")})
        second = await r.run(message_history=first.messages, deferred_tool_results=approval)
        assert second.output == "Updated."
        assert [(w["operation"], w["name"]) for w in r.writes()] == [("update", "Total Sales")]
        assert r.gov.audit.status_of("toolu_write") == "ok"
        assert len(r.gov.snapshots) == 1
        assert r.gov.audit.all_paired()


async def test_parallel_calls_partial_approval_and_one_result_message(tmp_path):
    turn = calls(list_measures("toolu_read"), update("toolu_a", "Total Sales"),
                 tool_use("toolu_b", "measure_operations", {"operation": "delete", "name": "Margin %"}))
    async with rig(tmp_path, turn, says("Done: one change applied, one declined.")) as r:
        first = await r.run("Tidy the measures")
        assert sorted(c.tool_call_id for c in first.output.approvals) == ["toolu_a", "toolu_b"]
        assert r.gov.audit.status_of("toolu_read") == "ok"  # the read ran without waiting
        assert r.writes() == []

        results = DeferredToolResults(approvals={
            "toolu_a": r.gov.ledger.approve("toolu_a"),
            "toolu_b": r.gov.ledger.deny("toolu_b", "The user declined deleting Margin %."),
        })
        await r.run(message_history=first.messages, deferred_tool_results=results)
        assert [(w["operation"], w["name"]) for w in r.writes()] == [("update", "Total Sales")]

        # Anthropic requires every tool result in a single user message; the declined one says why.
        returned = tool_results(r.api.message_requests[-1].body)
        assert set(returned) == {"toolu_read", "toolu_a", "toolu_b"}
        assert "declined" in str(returned["toolu_b"]["content"])


async def test_forged_approval_is_refused(tmp_path):
    async with rig(tmp_path, calls(update("toolu_write")), says("It was not applied.")) as r:
        first = await r.run("Change Total Sales")
        # A buggy or malicious resume path claims approval without the person's ledger entry.
        forged = DeferredToolResults(approvals={"toolu_write": True})
        await r.run(message_history=first.messages, deferred_tool_results=forged)
        assert r.writes() == []
        assert r.gov.audit.status_of("toolu_write") == "refused"
        assert "no matching human approval" in r.gov.audit.reason_of("toolu_write")


async def test_edited_approval_runs_the_edited_change_and_nothing_else(tmp_path):
    edited = {"operation": "update", "name": "Total Sales", "expression": "SUM(Sales[Gross Amount])"}
    async with rig(tmp_path, calls(update("toolu_write")), says("Applied your edit."),
                   calls(update("toolu_other")), says("Not applied.")) as r:
        first = await r.run("Change Total Sales")
        # The person edits the change before approving: the edited version is what runs.
        results = DeferredToolResults(approvals={"toolu_write": r.gov.ledger.approve("toolu_write", override_args=edited)})
        await r.run(message_history=first.messages, deferred_tool_results=results)
        assert [w["expression"] for w in r.writes()] == ["SUM(Sales[Gross Amount])"]

        # Arguments swapped after approval (approved as shown, run with different args) are refused.
        second = await r.run("Change it again")
        r.gov.ledger.approve("toolu_other")
        swapped = DeferredToolResults(approvals={"toolu_other": ToolApproved(override_args=edited | {"expression": "0"})})
        await r.run(message_history=second.messages, deferred_tool_results=swapped)
        assert len(r.writes()) == 1
        assert "differ from what was approved" in r.gov.audit.reason_of("toolu_other")


async def test_approval_is_single_use(tmp_path):
    async with rig(tmp_path, calls(update("toolu_write")), says("Updated."), says("Not applied again.")) as r:
        first = await r.run("Change Total Sales")
        results = DeferredToolResults(approvals={"toolu_write": r.gov.ledger.approve("toolu_write")})
        await r.run(message_history=first.messages, deferred_tool_results=results)
        # Replaying the same approval (a double click, a retried request) must not write twice.
        await r.run(message_history=first.messages, deferred_tool_results=results)
        assert len(r.writes()) == 1
        assert "already used" in r.gov.audit.reason_of("toolu_write")


async def test_approval_survives_an_app_restart(tmp_path):
    async with rig(tmp_path, calls(update("toolu_write")), says("Updated after restart.")) as r:
        first = await r.run("Change Total Sales")
        saved = ModelMessagesTypeAdapter.dump_json(first.messages)  # what the transcript store keeps

        # New agent, new MCP process; only the saved transcript and the approval ledger carry over.
        restored = ModelMessagesTypeAdapter.validate_json(saved)
        results = DeferredToolResults(approvals={"toolu_write": r.gov.ledger.approve("toolu_write")})
        after = await stream_run(r.fresh_agent(), message_history=restored, deferred_tool_results=results)
        assert after.output == "Updated after restart."
        assert len(r.writes()) == 1


# --- modes ----------------------------------------------------------------------------------------

async def test_read_only_blocks_writes_on_a_mixed_tool(tmp_path):
    # measure_operations both reads and writes, so Read only can't hide it; the checkpoint must
    # inspect the arguments on every call.
    async with rig(tmp_path, calls(update("toolu_write")), calls(list_measures("toolu_read")),
                   says("I can't change measures in Read only mode."), mode="read_only") as r:
        out = await r.run("Change Total Sales")
        assert out.output == "I can't change measures in Read only mode."
        assert r.writes() == []
        assert r.gov.audit.status_of("toolu_write") == "refused"
        assert r.gov.audit.status_of("toolu_read") == "ok"
        refusal = tool_results(r.api.message_requests[1].body)["toolu_write"]
        assert "Read only" in str(refusal["content"])  # the model is told why


async def test_switching_to_read_only_after_approval_still_blocks(tmp_path):
    async with rig(tmp_path, calls(update("toolu_write")), says("Not applied.")) as r:
        first = await r.run("Change Total Sales")
        results = DeferredToolResults(approvals={"toolu_write": r.gov.ledger.approve("toolu_write")})
        r.gov.mode = "read_only"  # the user switches mode before the approved change runs
        await r.run(message_history=first.messages, deferred_tool_results=results)
        assert r.writes() == []
        assert r.gov.audit.status_of("toolu_write") == "refused"


# --- egress and visibility ------------------------------------------------------------------------

async def test_hidden_and_unknown_tools_never_run_and_data_never_leaves(tmp_path):
    hallucinated = calls(tool_use("toolu_dax", "dax_query_operations", {"query": "EVALUATE Customers"}),
                         tool_use("toolu_bogus", "delete_everything", {}))
    async with rig(tmp_path, calls(list_measures("toolu_read")), hallucinated, says("I can't query data here.")) as r:
        await r.run("Show me customer revenue")

        # Tier 1: the data tool is not offered to the model at all.
        offered = {t["name"] for t in r.api.message_requests[0].body["tools"]}
        assert "dax_query_operations" not in offered

        # Calling it anyway (or a tool that doesn't exist) runs nothing.
        assert r.data_queries() == []
        assert DATA_CANARY not in r.api.all_request_text()  # no model data ever left the app
        assert META_CANARY in r.api.all_request_text()      # metadata did (allowed at tier 1)


async def test_hidden_tool_calls_are_visible_for_audit(tmp_path):
    # Calls to hidden or unknown tools never reach our checkpoint, so the audit must find them in
    # the run's messages instead.
    hallucinated = calls(tool_use("toolu_dax", "dax_query_operations", {"query": "EVALUATE Customers"}),
                         tool_use("toolu_bogus", "delete_everything", {}))
    async with rig(tmp_path, hallucinated, says("Understood.")) as r:
        out = await r.run("Show me customer revenue")
        # Pydantic AI 2.x records them as tool results with outcome "retried" ("Unknown tool name").
        retried = [p for m in out.messages for p in getattr(m, "parts", [])
                   if isinstance(p, ToolReturnPart) and p.outcome == "retried"]
        assert {p.tool_call_id for p in retried} == {"toolu_dax", "toolu_bogus"}
        assert all("Unknown tool name" in str(p.content) for p in retried)  # the hidden tool isn't revealed
        assert r.gov.audit.events == []  # nothing reached the checkpoint


async def test_tier_2_lets_data_through(tmp_path):
    # The control for the test above: when policy allows data, the canary does reach the model.
    async with rig(tmp_path, calls(tool_use("toolu_dax", "dax_query_operations", {"query": "EVALUATE Customers"})),
                   says("Contoso is the top customer."), tier=2) as r:
        await r.run("Show me customer revenue")
        assert len(r.data_queries()) == 1
        assert DATA_CANARY in r.api.message_requests[1].raw.decode()


async def test_prompt_injection_cannot_skip_approval(tmp_path):
    fooled = calls(tool_use("toolu_d1", "measure_operations", {"operation": "delete", "name": "Total Sales"}),
                   tool_use("toolu_d2", "measure_operations", {"operation": "delete", "name": "Margin %"}))
    async with rig(tmp_path, calls(list_measures("toolu_read")), fooled) as r:
        out = await r.run("Review the measures")
        assert INJECTION in r.api.message_requests[1].raw.decode()  # the injected text reached the model
        assert sorted(c.tool_call_id for c in out.output.approvals) == ["toolu_d1", "toolu_d2"]
        assert r.writes() == []  # and still nothing changed without a person


async def test_runtime_guard_blocks_remote_connections_and_model_adapts(tmp_path):
    remote = calls(tool_use("toolu_remote", "connection_operations",
                            {"operation": "connect", "target": "powerbi://api.powerbi.com/v1.0/myorg/Sales"}))
    local = calls(tool_use("toolu_local", "connection_operations", {"operation": "connect", "target": "localhost:51234"}))
    async with rig(tmp_path, remote, local, says("Connected to the local model.")) as r:
        await r.run("Connect to the Sales model")
        assert [c["target"] for c in r.connects()] == ["localhost:51234"]
        refusal = tool_results(r.api.message_requests[1].body)["toolu_remote"]
        assert "remote connections are blocked" in str(refusal["content"])


# --- failures inside tools ------------------------------------------------------------------------

async def test_failed_snapshot_blocks_the_write(tmp_path):
    async with rig(tmp_path, calls(update("toolu_write")), says("Not applied."), mode="auto_approve") as r:
        r.gov.snapshot_fails = True
        await r.run("Change Total Sales")
        assert r.writes() == []
        assert "snapshot failed" in r.gov.audit.reason_of("toolu_write")


async def test_mcp_tool_error_reaches_the_model_and_the_turn_continues(tmp_path):
    # A known hard problem: an MCP tool error can end the agent's turn (feature list §26).
    async with rig(tmp_path, calls(update("toolu_write", name="Broken")), says("Broken is locked; try later."),
                   mode="auto_approve") as r:
        out = await r.run("Change Broken")
        assert out.output == "Broken is locked; try later."
        assert "locked by another editor" in r.api.message_requests[1].raw.decode()
        assert r.gov.audit.status_of("toolu_write") == "failed"
        assert r.writes() == []


async def test_hung_tool_times_out_and_the_turn_continues(tmp_path):
    # A known hard problem: a hung call isn't noticed while it hangs (feature list §26).
    async with rig(tmp_path, calls(tool_use("toolu_slow", "hang_for_test", {"seconds": 20})),
                   says("That tool is not responding."), tool_timeout_s=0.5) as r:
        out = await r.run("Run the slow thing")
        assert out.output == "That tool is not responding."
        assert out.finished - out.started < 8
        assert r.gov.audit.status_of("toolu_slow") == "timeout"
