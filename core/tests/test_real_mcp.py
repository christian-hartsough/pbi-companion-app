"""T-29: the whole session under Microsoft's real request shape and Power BI policy.

The window-shell spike's Contoso fake (now `rig/fake_real_mcp.py`) speaks the real wire format: one `request`
object per call. These tests drive the product's `PowerBIGovernance` against that fake — not `RigGovernance` —
so an unclassified operation is refused, a write still waits for approval, and an approved create lands once.
No Microsoft binary; offline only (decision log row 22).
"""

from __future__ import annotations

import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

import pytest
from pydantic_ai import DeferredToolRequests, DeferredToolResults

from companion.agent import build_agent
from companion.endpoint import build_model
from companion.powerbi.policy import PowerBIGovernance, REASONS, UNCLASSIFIED
from companion.session import Session
from rig.fake_anthropic import FakeAnthropic, Turn, text, tool_use
from rig.fake_real_mcp import AUTOCONNECT_NAME
from rig.scenario import BASE_PROFILE, PINNED_REAL_CONNECTION, read_log, real_pbi_toolset, real_rig

pytestmark = pytest.mark.anyio

CREATE = {
    "request": {
        "operation": "Create",
        "definitions": [{
            "name": "Sales by Region",
            "tableName": "Sales",
            "expression": "SUM(Sales[Amount])",
        }],
    },
}
LIST = {"request": {"operation": "List"}}
UNCLASSIFIED_CALL = {"request": {"operation": "Frobnicate"}}


@contextmanager
def powerbi_conversation(tmp_path: Path, *turns: Turn) -> Iterator[tuple[Session, FakeAnthropic, Path]]:
    """A started session: fake Claude, real-shape Power BI fake, Microsoft's policy, the real agent wiring."""
    with FakeAnthropic(*turns) as api:
        log = tmp_path / "pbi-actions.jsonl"
        gov = PowerBIGovernance(pinned_connection=PINNED_REAL_CONNECTION)
        model, settings = build_model(BASE_PROFILE, base_url_override=api.base_url)
        toolset = real_pbi_toolset(log)
        session = Session(build_agent(model, settings, toolset, gov), gov,
                          data_root_path=tmp_path / "data", file_key="contoso-desktop", mcp=toolset)
        session.start(wait_s=60)
        try:
            yield session, api, log
        finally:
            session.close()


def events_until(session: Session, wanted: str, *, timeout_s: float = 30.0) -> list[dict[str, Any]]:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        events = [item["event"] for item in session.outbox.after(0)]
        if any(e["type"] == wanted for e in events):
            return events
        time.sleep(0.02)
    raise AssertionError(f"no {wanted} event within {timeout_s} s")


def waiting_card(session: Session) -> dict[str, Any]:
    events = events_until(session, "RUN_FINISHED")
    outcome = events[-1]["outcome"]
    assert outcome["type"] == "interrupt", events[-1]
    return outcome["interrupts"][0]


def writes(log: Path) -> list[dict[str, Any]]:
    return [e for e in read_log(log) if e.get("kind") == "write"]


def test_session_over_real_wire_format_under_power_bi_policy_up_to_the_write(tmp_path):
    turns = (
        Turn(blocks=[text("I will create it. "), tool_use("toolu_1", "measure_operations", CREATE)],
             stop_reason="tool_use"),
        Turn(blocks=[text("Done.")]),
    )
    with powerbi_conversation(tmp_path, *turns) as (session, api, log):
        assert isinstance(session.gov, PowerBIGovernance)
        assert session.gov.pinned_connection == AUTOCONNECT_NAME
        assert session.send("Create a measure for sales by region") == {"ok": True}
        card = waiting_card(session)
        assert card["metadata"]["args_digest"]
        assert writes(log) == []
        assert session.send("one more thing")["ok"] is False

        assert session.respond(card["id"], True, card["metadata"]["args_digest"]) == {"ok": True}
        assert session.idle.wait(30), "the resumed run did not finish"
        events = [item["event"] for item in session.outbox.after(0)]
        assert "TOOL_CALL_RESULT" in [e["type"] for e in events]
        landed = writes(log)
        assert len(landed) == 1
        assert landed[0]["operation"] == "Create"
        assert landed[0]["tool"] == "measure_operations"
        assert session.gov.audit.all_paired()
        assert [i["seq"] for i in session.outbox.after(0)] == list(range(1, len(session.outbox) + 1))
        assert len(api.message_requests) == 2


def test_scripted_session_propose_approve_write_undo(tmp_path):
    """Delivery plan phase 2 exit: propose → approve → write → undo, with paired audit on disk (T-30)."""
    turns = (
        Turn(blocks=[text("I will create it. "), tool_use("toolu_1", "measure_operations", CREATE)],
             stop_reason="tool_use"),
        Turn(blocks=[text("Done.")]),
    )
    with powerbi_conversation(tmp_path, *turns) as (session, _api, log):
        assert session.send("Create a measure for sales by region") == {"ok": True}
        card = waiting_card(session)
        assert session.respond(card["id"], True, card["metadata"]["args_digest"]) == {"ok": True}
        assert session.idle.wait(30)
        assert len(writes(log)) == 1
        assert session.gov.snapshots, "a durable snapshot must exist before undo"
        change_id = session.gov.snapshots[0]["change_id"]
        assert session.gov.snapshots[0]["undoable"] is True

        # Measure exists after create.
        assert session.undo(change_id) == {"ok": True, "change_id": change_id}
        assert session.gov.snapshot_store.get(change_id, file_key="contoso-desktop")["status"] == "reverted"
        assert any(n["change_id"] == change_id for n in session.summary()["reverted"])
        assert session.gov.audit.all_paired()
        # Audit JSONL survived on disk for this session.
        assert session.gov.audit.path is not None and session.gov.audit.path.exists()
        disk_events = [e for e in session.gov.audit.events if e["event"] in {"decision", "outcome", "undo"}]
        assert any(e.get("event") == "undo" for e in disk_events)
        history_events = [i["event"] for i in session.outbox.after(0)
                          if i["event"].get("type") == "CUSTOM" and i["event"].get("name") == "history_changed"]
        assert history_events
        # Undo again is refused (append-only; already reverted).
        assert session.undo(change_id)["ok"] is False


def test_unclassified_operation_is_refused_before_the_real_shape_server(tmp_path):
    turns = (
        Turn(blocks=[tool_use("toolu_bad", "measure_operations", UNCLASSIFIED_CALL)], stop_reason="tool_use"),
        Turn(blocks=[text("That operation isn't available.")]),
    )
    with powerbi_conversation(tmp_path, *turns) as (session, api, log):
        assert session.send("Frobnicate the measures") == {"ok": True}
        events_until(session, "RUN_FINISHED")
        assert writes(log) == []
        # The guard refused before the fake saw the call: no measure_operations line at all for Frobnicate.
        seen_ops = [e.get("operation") for e in read_log(log) if e.get("tool") == "measure_operations"]
        assert "Frobnicate" not in seen_ops and "frobnicate" not in [str(o).lower() for o in seen_ops if o]
        assert session.gov.audit.status_of("toolu_bad") == "refused"
        assert REASONS[UNCLASSIFIED] in (session.gov.audit.reason_of("toolu_bad") or "")
        # Positive control: the conversation stayed usable and the model got a second turn.
        assert len(api.message_requests) == 2
        assert session.gov.audit.all_paired()


def test_a_metadata_read_on_the_real_shape_runs_without_approval(tmp_path):
    turns = (
        Turn(blocks=[tool_use("toolu_list", "measure_operations", LIST)], stop_reason="tool_use"),
        Turn(blocks=[text("Here are the measures.")]),
    )
    with powerbi_conversation(tmp_path, *turns) as (session, _api, log):
        assert session.send("List the measures") == {"ok": True}
        events = events_until(session, "RUN_FINISHED")
        assert events[-1]["outcome"]["type"] != "interrupt"
        assert writes(log) == []
        listed = [e for e in read_log(log) if e.get("tool") == "measure_operations" and e.get("operation") == "List"]
        assert listed, "the List must reach the real-shape fake (positive control)"
        assert session.gov.audit.status_of("toolu_list") == "ok"


async def test_agent_write_under_power_bi_policy_pauses_then_runs_once(tmp_path):
    async with real_rig(
        tmp_path,
        Turn(blocks=[tool_use("toolu_write", "measure_operations", CREATE)], stop_reason="tool_use"),
        Turn(blocks=[text("Created.")]),
    ) as r:
        first = await r.run("Create Sales by Region")
        assert isinstance(first.output, DeferredToolRequests)
        assert [c.tool_call_id for c in first.output.approvals] == ["toolu_write"]
        assert r.writes() == []
        approval = DeferredToolResults(approvals={"toolu_write": r.gov.ledger.approve("toolu_write")})
        second = await r.run(message_history=first.messages, deferred_tool_results=approval)
        assert second.output == "Created."
        assert len(r.writes()) == 1
        assert r.writes()[0]["operation"] == "Create"
        assert r.gov.audit.all_paired()


async def test_agent_unclassified_under_power_bi_policy_never_reaches_the_server(tmp_path):
    async with real_rig(
        tmp_path,
        Turn(blocks=[tool_use("toolu_bad", "measure_operations", UNCLASSIFIED_CALL)], stop_reason="tool_use"),
        Turn(blocks=[text("Refused.")]),
    ) as r:
        result = await r.run("Try an unknown operation")
        assert result.output == "Refused."
        assert r.writes() == []
        assert r.gov.audit.status_of("toolu_bad") == "refused"
        reason = r.gov.audit.reason_of("toolu_bad") or ""
        assert REASONS[UNCLASSIFIED] in reason
        assert not any(
            str(e.get("operation") or "").lower() == "frobnicate"
            for e in read_log(r.log_path)
        )
