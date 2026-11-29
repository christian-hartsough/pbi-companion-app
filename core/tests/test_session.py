"""The session (companion/session.py): the window's whole conversation with the core, over the real wire format.

A scripted fake Claude server speaks the Anthropic wire format, and the rig's fake Power BI server runs as a
separate process. So a message goes in, events come out in the outbox, a change waits for approval, and exactly
what a person approved is what gets written. No window is involved: this is the delivery plan's phase 2 exit
test on the invented-shape fake. The full propose → approve → write → undo path under Microsoft's policy is
`test_scripted_session_propose_approve_write_undo` in test_real_mcp.py (T-30).
"""

from __future__ import annotations

import json
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from companion.agent import build_agent
from companion.endpoint import build_model
from companion.session import Session
from rig.fake_anthropic import FakeAnthropic, Turn, text, tool_use
from rig.fake_policy import RigGovernance
from rig.scenario import BASE_PROFILE, pbi_toolset, read_log

CREATE = {"operation": "create", "name": "Sales by Region", "table": "Sales", "expression": "SUM(Sales[Amount])"}


@contextmanager
def conversation(tmp_path: Path, *turns: Turn) -> Iterator[tuple[Session, FakeAnthropic, Path]]:
    """A started session: fake Claude, fake Power BI server, our governance, the real agent wiring."""
    with FakeAnthropic(*turns) as api:
        log = tmp_path / "pbi-actions.jsonl"
        gov = RigGovernance()
        model, settings = build_model(BASE_PROFILE, base_url_override=api.base_url)
        toolset = pbi_toolset(log)
        session = Session(build_agent(model, settings, toolset, gov), gov,
                          data_root_path=tmp_path / "data", file_key="invented", mcp=toolset)
        session.start(wait_s=60)
        try:
            yield session, api, log
        finally:
            session.close()


def events_until(session: Session, wanted: str, *, timeout_s: float = 30.0) -> list[dict[str, Any]]:
    """Every event so far, once one of type `wanted` has arrived (the window sees the same list)."""
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        events = [item["event"] for item in session.outbox.after(0)]
        if any(e["type"] == wanted for e in events):
            return events
        time.sleep(0.02)
    raise AssertionError(f"no {wanted} event within {timeout_s} s")


def write_turns() -> tuple[Turn, Turn]:
    return (Turn(blocks=[text("I will create it. "), tool_use("toolu_1", "measure_operations", CREATE)], stop_reason="tool_use"),
            Turn(blocks=[text("Done.")]))


def waiting_card(session: Session) -> dict[str, Any]:
    events = events_until(session, "RUN_FINISHED")
    outcome = events[-1]["outcome"]
    assert outcome["type"] == "interrupt", events[-1]
    return outcome["interrupts"][0]


def test_a_scripted_session_runs_end_to_end_up_to_the_write(tmp_path):
    with conversation(tmp_path, *write_turns()) as (session, api, log):
        assert session.send("Create a measure for sales by region") == {"ok": True}
        card = waiting_card(session)
        assert card["metadata"]["args_digest"]
        assert [e for e in read_log(log) if e["kind"] == "write"] == []  # nothing changes before the click
        assert session.send("one more thing")["ok"] is False             # and the window can't talk over the card

        assert session.respond(card["id"], True, card["metadata"]["args_digest"]) == {"ok": True}
        assert session.idle.wait(30), "the resumed run did not finish"  # respond() marks the session busy at once
        events = [item["event"] for item in session.outbox.after(0)]
        assert "TOOL_CALL_RESULT" in [e["type"] for e in events]
        assert len([e for e in read_log(log) if e["kind"] == "write"]) == 1     # exactly one write, as approved
        assert session.gov.audit.all_paired()
        assert [i["seq"] for i in session.outbox.after(0)] == list(range(1, len(session.outbox) + 1))  # numbered, no gaps
        assert len(api.message_requests) == 2  # the tool call, then the closing answer: one endpoint, no retries


def test_the_window_can_answer_only_the_change_that_waits_as_the_card_showed_it(tmp_path):
    with conversation(tmp_path, *write_turns()) as (session, _api, log):
        session.send("Create a measure")
        card = waiting_card(session)
        digest = card["metadata"]["args_digest"]
        session.idle.wait(30)
        assert session.respond("not-the-waiting-card", True, digest)["ok"] is False
        assert session.respond(card["id"], True, "0" * 64)["ok"] is False            # a different change than the card showed
        assert [e for e in read_log(log) if e["kind"] == "write"] == []
        assert session.respond(card["id"], True, digest)["ok"] is True                # the real answer still works
        assert session.respond(card["id"], True, digest)["ok"] is False               # one answer per card
        session.idle.wait(30)
        assert len([e for e in read_log(log) if e["kind"] == "write"]) == 1


def test_a_decline_writes_nothing_and_the_model_hears_why(tmp_path):
    with conversation(tmp_path, *write_turns()) as (session, api, log):
        session.send("Create a measure")
        card = waiting_card(session)
        session.idle.wait(30)
        assert session.respond(card["id"], False, None, "Wrong table, use Returns.")["ok"] is True
        deadline = time.time() + 30
        while len(api.message_requests) < 2 and time.time() < deadline:
            time.sleep(0.02)
        assert "Wrong table, use Returns." in json.dumps(api.message_requests[1].body)  # the model was told your reason
        session.idle.wait(30)
        assert [e for e in read_log(log) if e["kind"] == "write"] == []


def test_a_refused_request_is_reported_and_the_conversation_stays_usable(tmp_path):
    with conversation(tmp_path, Turn(blocks=[text("Hello.")])) as (session, _api, _log):
        assert session.send("   ")["ok"] is False  # an empty message
        assert session.send("Hello")["ok"] is True
        events_until(session, "RUN_FINISHED")
        assert [r["reason"] for r in session.summary()["refused"]] == ["the message is empty"]
        assert session.summary()["audit_paired"] is True


def test_the_outbox_gives_the_same_events_again_for_the_same_cursor(tmp_path):
    with conversation(tmp_path, Turn(blocks=[text("Hello.")])) as (session, _api, _log):
        session.send("Hello")
        events_until(session, "RUN_FINISHED")
        first = session.outbox.after(0)
        assert first and session.outbox.after(0) == first         # nothing is removed by reading
        assert session.outbox.after(len(first)) == []              # a cursor past the end gives nothing, and doesn't wait
