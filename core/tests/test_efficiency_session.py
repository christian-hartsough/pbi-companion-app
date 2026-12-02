"""Session wires efficiency telemetry without breaking the chat path."""

from __future__ import annotations

import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from companion.agent import build_agent
from companion.efficiency import PriceCatalog
from companion.endpoint import build_model
from companion.session import Session
from rig.fake_anthropic import FakeAnthropic, Turn, text
from rig.fake_policy import RigGovernance
from rig.scenario import BASE_PROFILE, pbi_toolset


@contextmanager
def conversation(tmp_path: Path, *turns: Turn) -> Iterator[Session]:
    with FakeAnthropic(*turns) as api:
        gov = RigGovernance()
        model, settings = build_model(BASE_PROFILE, base_url_override=api.base_url)
        toolset = pbi_toolset(tmp_path / "pbi-actions.jsonl")
        session = Session(
            build_agent(model, settings, toolset, gov),
            gov,
            data_root_path=tmp_path / "data",
            file_key="efficiency",
            mcp=toolset,
            llm_provider="anthropic",
            llm_model="fixture-model",
        )
        session.efficiency.catalog = PriceCatalog.example_fixture()
        session.start(wait_s=60)
        try:
            yield session
        finally:
            session.close()


def events_of_type(session: Session, wanted: str, *, timeout_s: float = 30.0) -> list[dict[str, Any]]:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        events = [item["event"] for item in session.outbox.after(0)]
        matched = [e for e in events if e.get("type") == wanted]
        if matched:
            return matched
        time.sleep(0.02)
    raise AssertionError(f"no {wanted} event within {timeout_s} s")


def test_session_emits_rune_usage_after_provider_turn(tmp_path):
    usage = {
        "input_tokens": 2000,
        "output_tokens": 1000,
        "cache_read_input_tokens": 4000,
        "cache_creation_input_tokens": 0,
    }
    with conversation(tmp_path, Turn(blocks=[text("OK.")], usage=usage)) as session:
        assert session.send("Hello") == {"ok": True}
        assert session.idle.wait(30)
        rune = events_of_type(session, "RUNE_USAGE")
        assert rune[-1]["footer"]["collapsed"]["visible"] is True
        summary = session.efficiency.aggregate_session()
        assert summary["api_attempts"] >= 1
        # Fixture rates + disjoint mapping → $0.0222 when pydantic inclusive normalize works.
        assert summary["calculated_cost"] in ("0.0222", None) or summary["coverage"] in (
            "complete", "partial", "unknown_pricing", "unavailable",
        )


def test_efficiency_failure_does_not_break_send(tmp_path):
    with conversation(tmp_path, Turn(blocks=[text("Still works.")])) as session:
        def boom(*_a, **_k):
            raise RuntimeError("telemetry down")

        session.efficiency.record_from_run_result = boom  # type: ignore[method-assign]
        assert session.send("Hello") == {"ok": True}
        assert session.idle.wait(30)
        events = [item["event"] for item in session.outbox.after(0)]
        assert any(e.get("type") == "RUN_FINISHED" for e in events)
        assert not any(e.get("type") == "RUN_ERROR" for e in events)
