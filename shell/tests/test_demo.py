"""Demo Session keeps Session send/respond/undo guarantees at the window boundary (T-31)."""

from __future__ import annotations

import time
from pathlib import Path

from shell.chat import ChatApp, page_functions
from shell.demo import DemoSession
from shell.reporter import Reporter


def events_until(session: DemoSession, wanted: str, *, timeout_s: float = 30.0) -> list[dict]:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        items = session.outbox.after(0)
        events = [item["event"] for item in items]
        if any(e["type"] == wanted for e in events):
            return events
        time.sleep(0.02)
    raise AssertionError(f"no {wanted} within {timeout_s}s")


def test_shell_demo_session_numbers_events_and_pauses_on_a_change(tmp_path: Path):
    session = DemoSession(tmp_path / "log.jsonl", words=8, rate=2000, markdown=True)
    session.start(wait_s=60)
    try:
        assert session.send("Add a Contoso sales measure") == {"ok": True}
        events = events_until(session, "RUN_FINISHED")
        assert [i["seq"] for i in session.outbox.after(0)] == list(range(1, len(session.outbox) + 1))
        outcome = events[-1]["outcome"]
        assert outcome["type"] == "interrupt"
        card = outcome["interrupts"][0]
        assert card["metadata"]["args_digest"]
        assert session.writes() == []
        assert session.send("another")["ok"] is False
        assert session.respond(card["id"], True, card["metadata"]["args_digest"]) == {"ok": True}
        assert session.idle.wait(30)
        assert len(session.writes()) == 1
        # Second answer to the same card is refused
        assert session.respond(card["id"], True, card["metadata"]["args_digest"])["ok"] is False
    finally:
        session.close()


def test_shell_demo_propose_approve_write_undo_through_expose(tmp_path: Path):
    """Desktop-confirmation path offline: expose undo after an approved write (History UI is phase 4)."""
    session = DemoSession(tmp_path / "log.jsonl", words=8, rate=2000, markdown=False,
                          data_root_path=tmp_path / "data", file_key="demo-undo")
    session.start(wait_s=60)
    try:
        assert session.send("Add a Contoso sales measure") == {"ok": True}
        events = events_until(session, "RUN_FINISHED")
        card = events[-1]["outcome"]["interrupts"][0]
        assert session.respond(card["id"], True, card["metadata"]["args_digest"]) == {"ok": True}
        assert session.idle.wait(30)
        assert len(session.writes()) == 1
        assert session.gov.snapshots, "durable snapshot required before undo"
        change_id = session.gov.snapshots[0]["change_id"]
        assert session.gov.snapshots[0]["undoable"] is True

        functions = {f.__name__: f for f in page_functions(ChatApp(session, Reporter(None)))}
        assert functions["undo"](change_id) == {"ok": True, "change_id": change_id}
        assert session.gov.snapshot_store.get(change_id, file_key="demo-undo")["status"] == "reverted"
        history = [i["event"] for i in session.outbox.after(0)
                   if i["event"].get("type") == "CUSTOM" and i["event"].get("name") == "history_changed"]
        assert history
        # Second undo of the same change is refused (append-only).
        assert functions["undo"](change_id)["ok"] is False
    finally:
        session.close()
