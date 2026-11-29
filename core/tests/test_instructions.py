"""T-28: the real instructions for the model (modes, what it may not do, how approval works)."""

from __future__ import annotations

import pytest

from companion.instructions import instructions_for
from rig.fake_anthropic import Turn, text
from rig.scenario import rig

pytestmark = pytest.mark.anyio


def test_instructions_name_the_mode_and_the_approval_rule():
    standard = instructions_for(mode="standard", egress_tier=1)
    assert "Current mode: Standard" in standard
    assert "approval card" in standard.lower()
    assert "shouldCascadeDelete" in standard
    assert "Connect" in standard  # told not to manage connections
    assert "metadata only" in standard.lower()


def test_read_only_and_auto_approve_instructions_differ():
    read_only = instructions_for(mode="read_only", egress_tier=1)
    auto = instructions_for(mode="auto_approve", egress_tier=2)
    assert "Current mode: Read only" in read_only
    assert "do not propose writes" in read_only.lower() or "Do not propose writes" in read_only
    assert "Current mode: Auto-approve" in auto
    assert "Full Model Access" in auto
    # Shared prefix stays stable for prompt caching (row 30).
    assert read_only.split("Current mode:")[0] == auto.split("Current mode:")[0]


def test_unknown_mode_is_refused():
    with pytest.raises(ValueError, match="unknown mode"):
        instructions_for(mode="trusted")  # type: ignore[arg-type]


async def test_build_agent_sends_mode_instructions_on_the_wire(tmp_path):
    async with rig(tmp_path, Turn(blocks=[text("Hi.")]), mode="read_only") as r:
        await r.run("Hello")
        body = r.api.message_requests[0].body
        system = body.get("system")
        # system may be a string or a list of text blocks
        if isinstance(system, list):
            text_blob = " ".join(block.get("text", "") for block in system)
        else:
            text_blob = str(system or "")
        assert "Current mode: Read only" in text_blob
        assert "approval card" in text_blob.lower() or "Read only" in text_blob
