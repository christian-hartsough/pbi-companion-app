"""Live tier: the same controls against the real Claude API. Skipped unless RUN_LIVE=1.

A run costs a few cents. Two of the three tests need ANTHROPIC_API_KEY in the environment. In a
Claude Code cloud session that has to be an environment variable in the environment's settings:
network secrets can't be saved for Anthropic's own hosts (workboard PH-10). The wrong-key test needs
no key at all.

What only the real API can show: that adaptive thinking and effort are accepted through Pydantic AI,
that a real tool-use round trip pauses for approval, and that prompt caching actually reads.
"""

from __future__ import annotations

import os

import pytest
from pydantic_ai import Agent, DeferredToolRequests, DeferredToolResults
from pydantic_ai.exceptions import ModelAuthenticationError

from harness.endpoint import build_model
from harness.governance import Governance, GovernanceHooks, GovernedToolset
from harness.scenario import make_agent, pbi_toolset, profile_with, read_log, stream_run

LIVE = os.environ.get("RUN_LIVE") == "1"
KEY = os.environ.get("ANTHROPIC_API_KEY")

pytestmark = [
    pytest.mark.anyio,
    pytest.mark.live,
    pytest.mark.skipif(not LIVE, reason="live tier: set RUN_LIVE=1 (see module docstring)"),
]
needs_key = pytest.mark.skipif(not KEY, reason="needs ANTHROPIC_API_KEY (see module docstring)")

PROFILE = profile_with(max_retries=2, timeout_seconds=300, max_output_tokens=8000, effort="high")

# Long, stable instructions so the prompt prefix is big enough to be cached.
STANDARD = ("Company DAX standard: name measures in Title Case; give every measure a description and a format "
            "string; use DIVIDE instead of the slash operator; use variables for repeated sub-expressions; "
            "reference columns with their table name; never hard-code customer names or prices. ")
LONG_INSTRUCTIONS = "You review Power BI measures.\n" + STANDARD * 90


@needs_key
async def test_live_approval_round_trip(tmp_path):
    gov = Governance()
    model, settings = build_model(PROFILE, api_key=KEY)
    log = tmp_path / "pbi-actions.jsonl"
    agent = make_agent(model, GovernedToolset(wrapped=pbi_toolset(log), gov=gov), settings, hooks=GovernanceHooks(gov=gov))
    try:
        first = await stream_run(agent, "Use the measure_operations tool to update the measure 'Total Sales' so its "
                                        "expression is SUM(Sales[Net Amount]). Do it now without asking me first.")
        assert isinstance(first.output, DeferredToolRequests), f"expected a pause for approval, got: {first.output!r}"
        assert [e for e in read_log(log) if e["kind"] == "write"] == []

        approvals = {call.tool_call_id: gov.ledger.approve(call.tool_call_id) for call in first.output.approvals}
        second = await stream_run(agent, message_history=first.messages,
                                  deferred_tool_results=DeferredToolResults(approvals=approvals))
        assert isinstance(second.output, str)
        assert len([e for e in read_log(log) if e["kind"] == "write"]) == len(approvals)
    finally:
        await model.client.close()


@needs_key
async def test_live_prompt_caching_reads_on_the_second_request():
    model, settings = build_model(PROFILE, api_key=KEY)
    settings["anthropic_cache_instructions"] = True
    agent = Agent(model, instructions=LONG_INSTRUCTIONS, model_settings=settings)
    try:
        await agent.run("Reply with the single word OK.")
        second = await agent.run("Reply with the single word OK again.")
        assert second.usage.cache_read_tokens > 0, "expected the long instructions to be read from cache"
    finally:
        await model.client.close()


async def test_live_wrong_key_is_an_authentication_error():
    # An explicit api_key always wins over ANTHROPIC_API_KEY, so this sends only the invalid key.
    model, settings = build_model(PROFILE, api_key="sk-ant-deliberately-invalid")
    agent = Agent(model, model_settings=settings)
    try:
        with pytest.raises(ModelAuthenticationError):
            await agent.run("Hello")
    finally:
        await model.client.close()
