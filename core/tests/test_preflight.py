"""T-28: preflight and the capability card (endpoint spec §7).

Runs against the fake Claude server so the suite stays offline. Required capabilities are streaming
and tool use; a missing one makes the endpoint Unavailable, never a second host.
"""

from __future__ import annotations

import pytest

from companion.preflight import run_preflight
from companion.secrets import SecretStores
from rig.fake_anthropic import Turn, text
from rig.scenario import BASE_PROFILE

pytestmark = pytest.mark.anyio

STORES = SecretStores(env={"ANTHROPIC_API_KEY": "sk-test-not-real"})


async def test_preflight_reports_not_configured_when_there_is_no_profile():
    card = await run_preflight(None)
    assert card.state == "not_configured"
    assert "Plug in" in card.message


async def test_preflight_rejects_an_invalid_profile():
    card = await run_preflight({"display_name": "broken"})  # missing required fields
    assert card.state == "unavailable"
    assert card.failure_class == "config_invalid"
    assert "schema" in card.steps_run


async def test_preflight_blocks_a_profile_the_policy_forbids():
    policy = {
        "schema_version": 1,
        "allow_user_endpoint": True,
        "max_egress_tier": 1,
        "user_endpoint_rules": {"allowed_providers": ["foundry"]},
    }
    card = await run_preflight(BASE_PROFILE, policy=policy, stores=STORES)
    assert card.state == "blocked"
    assert card.failure_class == "policy_blocked"


async def test_preflight_fails_when_the_secret_is_missing():
    card = await run_preflight(BASE_PROFILE, stores=SecretStores(env={}))
    assert card.state == "unavailable"
    assert card.failure_class == "auth_failed"
    assert "credential" in card.steps_run


async def test_cheap_preflight_reaches_the_endpoint_through_token_count(tmp_path):
    from rig.fake_anthropic import FakeAnthropic

    with FakeAnthropic() as api:  # count_tokens needs no scripted turn
        card = await run_preflight(
            BASE_PROFILE,
            stores=STORES,
            base_url_override=api.base_url,
            cheap=True,
        )
    assert card.state == "ready"
    assert card.capabilities.get("reachable") is True
    assert "reachable" in card.steps_run
    assert "streaming_tools" not in card.steps_run  # cheap form stops at step 4
    assert len(api.message_requests) == 0  # token count is not a message request
    assert any(r.path.rstrip("/").endswith("count_tokens") for r in api.requests)


async def test_full_preflight_checks_streaming_and_tools(tmp_path):
    from rig.fake_anthropic import FakeAnthropic

    with FakeAnthropic(Turn(blocks=[text("ok")])) as api:
        card = await run_preflight(
            BASE_PROFILE,
            stores=STORES,
            base_url_override=api.base_url,
            cheap=False,
        )
    assert card.state == "ready_with_limits"
    assert card.capabilities["streaming"] is True
    assert card.capabilities["tool_use"] is True
    assert card.capabilities["prompt_caching"] is True
    assert any("image" in limit.lower() for limit in card.limits)
    assert "streaming_tools" in card.steps_run
    assert len(api.message_requests) == 1  # the tiny streamed probe


async def test_preflight_reports_when_the_endpoint_cannot_be_reached():
    # Connection refused on a closed port: no second host is tried (ADR-0001).
    card = await run_preflight(
        {**BASE_PROFILE, "request": {**BASE_PROFILE["request"], "max_retries": 0}},
        stores=STORES,
        base_url_override="http://127.0.0.1:9",
        cheap=True,
    )
    assert card.state == "unavailable"
    assert card.failure_class in {"network", "timeout", "unavailable", "request_rejected"}
    assert "reachable" in card.steps_run
