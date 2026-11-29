"""Demo Session keeps Session send/respond guarantees at the window boundary (T-31)."""

from __future__ import annotations

import time
from pathlib import Path

from shell.demo import DemoSession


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
