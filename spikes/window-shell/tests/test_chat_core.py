"""The chat core behind the step 2 window (T-04), tested without a window.

The page can only send a message and answer the approval card. These tests show the core keeps the approval
guarantees at that boundary. A change runs once, only after an answer for the change that's waiting, with the
fingerprint the card showed. They also show events reach the page whole and in order. The fake Power BI MCP server
runs as a separate process, as in the limit suite.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest

from chat_core import ChatCore, Outbox


@pytest.fixture
def core(tmp_path: Path):
    started = ChatCore(tmp_path / "log.jsonl", words=12, rate=2000)  # fast: a few milliseconds of streaming
    started.start(wait_s=60)
    yield started
    started.close()


def finished(core: ChatCore) -> None:
    assert core.idle.wait(30), "the run did not finish"


def types(core: ChatCore, after: int = 0) -> list[str]:
    return [item["event"]["type"] for item in core.outbox.after(after)]


def test_chat_core_numbers_events_in_order_and_pauses_on_the_change(core):
    assert core.send("Add a measure")["ok"]
    finished(core)
    items = core.outbox.after(0)
    assert [item["seq"] for item in items] == list(range(1, len(items) + 1))  # numbered from 1, no gaps
    assert items[0]["event"]["type"] == "RUN_STARTED"
    assert types(core).count("TEXT_MESSAGE_CONTENT") >= 12  # the reply streamed in pieces
    assert items[-1]["event"]["type"] == "RUN_FINISHED"
    assert items[-1]["event"]["outcome"]["type"] == "interrupt"  # paused for your answer
    assert core.waiting and core.waiting["tool"] == "measure_operations" and len(core.waiting["digest"]) == 64
    assert core.writes() == []


def test_chat_core_approval_writes_once_and_a_second_answer_is_refused(core):
    core.send("Add a measure")
    finished(core)
    waiting = dict(core.waiting)
    assert core.respond(waiting["interrupt_id"], True, waiting["digest"])["ok"]
    finished(core)
    assert [w["name"] for w in core.writes()] == ["Sales by Region"]
    again = core.respond(waiting["interrupt_id"], True, waiting["digest"])  # a double click, or a replayed call
    assert again == {"ok": False, "reason": "no change is waiting for that answer"}
    finished(core)
    assert len(core.writes()) == 1


def test_chat_core_refuses_approval_of_a_change_the_card_did_not_show(core):
    core.send("Add a measure")
    finished(core)
    waiting = dict(core.waiting)
    refused = core.respond(waiting["interrupt_id"], True, "0" * 64)
    assert refused == {"ok": False, "reason": "the change on the card is not the change waiting"}
    assert core.writes() == [] and core.waiting == waiting  # nothing ran, and the card can still be answered
    assert core.respond(waiting["interrupt_id"], True, waiting["digest"])["ok"]  # the right answer still works
    finished(core)
    assert len(core.writes()) == 1


def test_chat_core_decline_writes_nothing_and_the_model_hears_why(core):
    core.send("Add a measure")
    finished(core)
    seen = len(core.outbox)
    assert core.respond(core.waiting["interrupt_id"], False, None, "Not this one")["ok"]
    finished(core)
    results = [item["event"] for item in core.outbox.after(seen) if item["event"]["type"] == "TOOL_CALL_RESULT"]
    assert results and "Not this one" in results[0]["content"]
    assert core.writes() == []
    assert core.send("Add another measure")["ok"]  # the conversation carries on
    finished(core)


def test_chat_core_refuses_a_new_message_while_a_change_waits(core):
    core.send("Add a measure")
    finished(core)
    assert core.send("Something else") == {"ok": False, "reason": "answer the waiting change first"}
    core.respond(core.waiting["interrupt_id"], False, None, "No")
    finished(core)
    assert core.send("Something else")["ok"]  # once answered, messages are accepted again
    finished(core)


def test_outbox_waits_for_new_events_and_gives_the_same_ones_again():
    outbox = Outbox()
    for name in ("a", "b", "c"):
        outbox.put({"type": name})
    assert [item["event"]["type"] for item in outbox.after(1)] == ["b", "c"]
    assert outbox.after(1) == outbox.after(1)  # asking again loses nothing
    started = time.perf_counter()
    assert outbox.after(3, wait_s=0.1) == []  # nothing new: it waited, then gave up
    assert time.perf_counter() - started >= 0.09
    threading.Timer(0.05, outbox.put, args=[{"type": "d"}]).start()
    started = time.perf_counter()
    assert [item["seq"] for item in outbox.after(3, wait_s=5)] == [4]  # woke as soon as one arrived
    assert time.perf_counter() - started < 2


def test_stand_in_model_streams_at_the_set_pace(tmp_path):
    paced = ChatCore(tmp_path / "log.jsonl", words=40, rate=200)  # 40 words at 200 a second: about 0.2 s
    paced.start(wait_s=60)
    try:
        paced.send("Add a measure")
        finished(paced)
        stamps = [item["event"]["timestamp"] for item in paced.outbox.after(0)
                  if item["event"]["type"] == "TEXT_MESSAGE_CONTENT"]
        spread_s = (stamps[-1] - stamps[0]) / 1000
        assert 0.15 <= spread_s <= 1.5, spread_s
    finally:
        paced.close()


def test_markdown_stand_in_carries_a_code_block_a_list_and_the_hostile_line():
    # Step 4's pages are judged on drawing this markdown and never running the hostile line. If the stand-in lost
    # either, those checks would pass by having nothing to check (PH-19).
    from chat_core import reply_pieces

    text = "".join(reply_pieces(1, 60, markdown=True))
    assert "```dax\n" in text and text.count("\n- ") >= 3 and text.startswith("### ")
    assert 'onerror="' in text and "<script>" in text
    assert "```" not in "".join(reply_pieces(1, 60))  # step 2's plain stand-in is unchanged
