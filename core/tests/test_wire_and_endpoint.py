"""Limit tests for the endpoint and the wire: what leaves the app, how failures surface, and no fallback.

These run the real Anthropic SDK and Pydantic AI against the scripted fake Claude server, which
records every request it receives. The fake can fail in every way the endpoint spec (§9) lists.
"""

from __future__ import annotations

import asyncio
import json
import socket
import sys
from asyncio import proactor_events, selector_events  # both loop families, imported on every platform
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from pydantic_ai import CancellationToken, PartDeltaEvent, PartStartEvent
from pydantic_ai.exceptions import (
    ContentFilterError,
    IncompleteToolCall,
    ModelAuthenticationError,
    ModelConnectionError,
    ModelNotFoundError,
    ModelOverloadedError,
    ModelQuotaExceededError,
    ModelRateLimitError,
    ModelRequestRejectedError,
    ModelTimeoutError,
    OutputTokenLimitExceeded,
    RunCancelled,
    UnexpectedModelBehavior,
)

from rig.fake_anthropic import Turn, text, tool_use
from rig.scenario import BASE_PROFILE, profile_with, rig

pytestmark = pytest.mark.anyio

REPO_ROOT = Path(__file__).resolve().parents[2]
UPDATE_ARGS = {"operation": "update", "name": "Total Sales", "expression": "SUM(Sales[Net Amount])"}


def says(value: str, **turn: Any) -> Turn:
    return Turn(blocks=[text(value)], **turn)


def request_id_of(exc: BaseException) -> str | None:
    """The provider's request ID for an error, wherever Pydantic AI keeps it."""
    headers = getattr(exc, "headers", None) or {}
    if headers.get("request-id"):
        return headers["request-id"]
    cause = exc.__cause__
    return getattr(cause, "request_id", None) or (getattr(getattr(cause, "response", None), "headers", {}) or {}).get("request-id")


# --- what leaves the app --------------------------------------------------------------------------

def test_the_test_profile_is_valid_under_our_endpoint_contract():
    schema = json.loads((REPO_ROOT / "config/schema/endpoint.schema.json").read_text(encoding="utf-8"))
    assert list(Draft202012Validator(schema).iter_errors(BASE_PROFILE)) == []


async def test_request_settings_on_the_wire_and_exact_audit_capture(tmp_path):
    async with rig(tmp_path, says("Hi.")) as r:
        await r.run("Hello")
        request = r.api.message_requests[0]
        body = request.body
        assert body["model"] == "claude-opus-5-5"                 # sent verbatim, never substituted
        assert body["stream"] is True                              # every request is streamed
        assert body["max_tokens"] == 64000
        assert body["thinking"] == {"type": "adaptive"}
        assert body.get("output_config", {}).get("effort") == "high"
        assert "fallbacks" not in body                             # no server-side model fallback
        assert not {"temperature", "top_p", "top_k"} & body.keys()
        assert "server-side-fallback" not in request.headers.get("anthropic-beta", "")

        # Our audit hook saw exactly what the server received, request for request.
        assert len(r.sent) == len(r.api.requests)
        assert [json.loads(s["body"]) for s in r.sent] == [rec.body for rec in r.api.requests]


def _recording(sock_connect: Any, seen: list[tuple[str, Any]]) -> Any:
    """Wrap an event loop's sock_connect so every asyncio connection is recorded before it is made."""
    async def recording_sock_connect(self: Any, sock: Any, address: Any) -> Any:
        seen.append(("connect", address))
        return await sock_connect(self, sock, address)
    return recording_sock_connect


async def test_no_network_connections_except_the_endpoint(tmp_path, monkeypatch):
    seen: list[tuple[str, Any]] = []

    def watch(event: str, args: tuple[Any, ...]) -> None:
        if event == "socket.connect":          # blocking sockets, and asyncio's selector loop (Linux, macOS)
            seen.append(("connect", args[1]))
        elif event == "socket.getaddrinfo":    # name lookups, on every platform
            seen.append(("lookup", args[0]))

    sys.addaudithook(watch)  # process-wide and permanent; only this test reads `seen`
    # asyncio's default loop on Windows (the proactor) connects through ConnectEx, which raises no audit
    # event, so the hook alone saw nothing there (workboard PH-13). Recording sock_connect on both loop
    # families makes every asyncio connection visible on every platform. The equality check below is the
    # positive control: if the watcher ever goes blind again, the endpoint is missing and the test fails.
    for loop_class in (selector_events.BaseSelectorEventLoop, proactor_events.BaseProactorEventLoop):
        monkeypatch.setattr(loop_class, "sock_connect", _recording(loop_class.sock_connect, seen))
    async with rig(tmp_path, Turn(blocks=[tool_use("toolu_1", "measure_operations", {"operation": "list"})],
                                  stop_reason="tool_use"), says("Listed.")) as r:
        port = int(r.api.base_url.rsplit(":", 1)[1])
        seen.clear()
        await r.run("List the measures")
    connects = {address for kind, address in seen if kind == "connect"}
    lookups = {host for kind, host in seen if kind == "lookup"}
    assert connects == {("127.0.0.1", port)}                       # only the configured endpoint
    assert lookups <= {"127.0.0.1", "localhost", None}             # no telemetry or update hosts


# --- retries: bounded, same endpoint and model, never on client errors ------------------------------

@pytest.mark.parametrize(("status", "expected"), [
    (400, ModelRequestRejectedError),
    (401, ModelAuthenticationError),
    (403, ModelRequestRejectedError),
    (404, ModelNotFoundError),
])
async def test_client_errors_are_not_retried(tmp_path, status, expected):
    async with rig(tmp_path, Turn(status=status), profile=profile_with(max_retries=2)) as r:
        with pytest.raises(expected):
            await r.run("Hello")
        assert len(r.api.message_requests) == 1


# --- out of credit or over a spend limit: its own error, so the user is told what to fix -------------

# The exact message the real API sent for an account with no credit (live run on Windows, 2026-11-27).
CREDIT_TOO_LOW = ("Your credit balance is too low to access the Anthropic API. "
                  "Please go to Plans & Billing to upgrade or purchase credits.")


@pytest.mark.parametrize(("status", "error_type", "message"), [
    (400, "invalid_request_error", CREDIT_TOO_LOW),    # what the real API sends: a 400 known only by its message
    (402, "billing_error", "scripted billing error"),  # the documented billing error type
])
async def test_out_of_credit_is_a_quota_error_and_is_not_retried(tmp_path, status, error_type, message):
    turn = Turn(status=status, error_type=error_type, error_message=message)
    async with rig(tmp_path, turn, profile=profile_with(max_retries=2)) as r:
        with pytest.raises(ModelQuotaExceededError):
            await r.run("Hello")
        assert len(r.api.message_requests) == 1  # one request: retrying can't fix a billing problem


async def test_spend_cap_is_a_quota_error_after_the_usual_rate_limit_retries(tmp_path):
    # The monthly spend cap arrives as a 429 rate_limit_error. The SDK retries every 429 (bounded, same
    # endpoint and model) before Pydantic AI names it a quota error. This pins that library default.
    cap = Turn(status=429, error_message="scripted spend cap", headers={"retry-after-ms": "1"},
               error_details={"error_code": "enforced_spend_limit_reached"})
    async with rig(tmp_path, cap, cap, cap, profile=profile_with(max_retries=2)) as r:
        with pytest.raises(ModelQuotaExceededError):
            await r.run("Hello")
        assert len(r.api.message_requests) == 3  # the first try plus two retries, then it stops


async def test_overload_retries_are_bounded_and_stay_on_the_same_model(tmp_path):
    overloaded = Turn(status=529, headers={"retry-after-ms": "10"})
    async with rig(tmp_path, overloaded, overloaded, overloaded, profile=profile_with(max_retries=2)) as r:
        with pytest.raises(ModelOverloadedError):
            await r.run("Hello")
        attempts = r.api.message_requests
        assert len(attempts) == 3                                   # 1 + max_retries, then stop
        assert {a.body["model"] for a in attempts} == {"claude-opus-5-5"}
        assert {a.path for a in attempts} == {attempts[0].path}


async def test_transient_failure_then_success(tmp_path):
    async with rig(tmp_path, Turn(status=500, headers={"retry-after-ms": "10"}), says("Recovered."),
                   profile=profile_with(max_retries=1)) as r:
        out = await r.run("Hello")
        assert out.output == "Recovered."
        assert len(r.api.message_requests) == 2


async def test_rate_limit_detail_reaches_us(tmp_path):
    limited = Turn(status=429, headers={"retry-after": "7"})
    async with rig(tmp_path, limited, profile=profile_with(max_retries=0)) as r:
        with pytest.raises(ModelRateLimitError) as caught:
            await r.run("Hello")
        assert caught.value.retry_after == 7
        assert (request_id_of(caught.value) or "").startswith("req_fake_")
        assert len(r.api.message_requests) == 1


# --- stop reasons and broken responses --------------------------------------------------------------

async def test_refusal_is_reported_and_never_rerouted(tmp_path):
    refusal = says("", stop_reason="refusal",
                   stop_details={"type": "refusal", "category": "cyber", "explanation": "Declined for safety."})
    async with rig(tmp_path, refusal) as r:
        with pytest.raises(ContentFilterError) as caught:
            await r.run("Hello")
        assert "Declined for safety." in str(caught.value)
        assert len(r.api.message_requests) == 1                     # no second model, no re-ask
        assert "fallbacks" not in r.api.message_requests[0].body


CUT_OFF = Turn(blocks=[tool_use("toolu_cut", "measure_operations",
                                 raw_json='{"operation": "update", "name": "Total Sales", "expression": "SUM(Sales[Amou')],
                stop_reason="max_tokens")


async def test_truncated_tool_call_never_runs_and_the_run_stops(tmp_path):
    # The stream hits max_tokens halfway through the tool's arguments. Auto-approve mode, so nothing
    # but the library and our hooks stands between a cut-off call and a write.
    async with rig(tmp_path, CUT_OFF, says("(should not be asked)"), mode="auto_approve") as r:
        with pytest.raises(OutputTokenLimitExceeded):   # our hook: stop and offer Continue (spec §9)
            await r.run("Change Total Sales")
        assert r.writes() == []
        assert len(r.api.message_requests) == 1


async def test_library_default_re_asks_after_a_cut_off_tool_call(tmp_path):
    # Pins Pydantic AI's own default, so an upgrade that changes it is noticed: without our hook it
    # reports the cut-off arguments to the model as invalid JSON and asks again (same model), and
    # raises IncompleteToolCall only once the retry budget is spent. The call still never runs.
    async with rig(tmp_path, CUT_OFF, says("Let me try that again."), mode="auto_approve", hooks=False) as r:
        out = await r.run("Change Total Sales")
        assert out.output == "Let me try that again."
        assert len(r.api.message_requests) == 2
        assert "Invalid JSON" in r.api.message_requests[1].raw.decode()
        assert r.writes() == []
    async with rig(tmp_path, CUT_OFF, CUT_OFF, mode="auto_approve", hooks=False,
                   retries={"tools": 1, "output": 1}) as r:
        with pytest.raises(IncompleteToolCall):
            await r.run("Change Total Sales")
        assert r.writes() == []


async def test_malformed_tool_arguments_never_run(tmp_path):
    malformed = Turn(blocks=[tool_use("toolu_bad", "measure_operations", raw_json='{"operation": "update", "name": }')],
                     stop_reason="tool_use")
    fixed = Turn(blocks=[tool_use("toolu_good", "measure_operations", UPDATE_ARGS)], stop_reason="tool_use")
    async with rig(tmp_path, malformed, fixed, says("Updated."), mode="auto_approve") as r:
        await r.run("Change Total Sales")
        assert [w["expression"] for w in r.writes()] == ["SUM(Sales[Net Amount])"]  # only the valid call ran
        assert r.gov.audit.status_of("toolu_bad") is None             # it never reached the checkpoint...
        rejected = [e for e in r.gov.audit.events if e["event"] == "rejected_before_checkpoint"]
        assert [e["call_id"] for e in rejected] == ["toolu_bad"]     # ...but the audit still records it


async def test_repeated_malformed_arguments_stop_after_the_retry_budget(tmp_path):
    malformed = Turn(blocks=[tool_use("toolu_bad", "measure_operations", raw_json='{"operation": }')], stop_reason="tool_use")
    async with rig(tmp_path, malformed, malformed, malformed, malformed, mode="auto_approve",
                   retries={"tools": 1, "output": 1}) as r:
        with pytest.raises(UnexpectedModelBehavior):
            await r.run("Change Total Sales")
        assert len(r.api.message_requests) == 2                     # the first try plus one retry
        assert r.writes() == []


async def test_connection_cut_mid_tool_call_never_runs(tmp_path):
    cut = Turn(blocks=[tool_use("toolu_cut", "measure_operations", UPDATE_ARGS)], stop_reason="tool_use",
               drop_after_event=3)  # after the first slice of the tool's arguments
    async with rig(tmp_path, cut, mode="auto_approve", profile=profile_with(max_retries=2)) as r:
        with pytest.raises(ModelConnectionError):
            await r.run("Change Total Sales")
        assert r.writes() == []
        assert len(r.api.message_requests) == 1                     # a broken stream is not replayed


# --- the user's controls over a running turn -----------------------------------------------------------

async def test_cancel_stops_a_stalled_stream_quickly(tmp_path):
    stalled = says("This answer never finishes.", stall_after_event=0, stall_s=10)
    async with rig(tmp_path, stalled) as r:
        token = CancellationToken()
        stamps: dict[str, float] = {}

        async def cancel_once_streaming() -> None:
            # Wait until the request has reached the endpoint and the stream is open, then cancel.
            while not r.api.message_requests:
                await asyncio.sleep(0.05)
            await asyncio.sleep(0.3)
            stamps["cancelled"] = asyncio.get_running_loop().time()
            token.cancel()

        canceller = asyncio.create_task(cancel_once_streaming())
        with pytest.raises(RunCancelled):
            await r.run("Hello", cancellation_token=token)
        await canceller
        assert asyncio.get_running_loop().time() - stamps["cancelled"] < 2   # stops promptly after the click
        assert len(r.api.message_requests) == 1


async def test_stalled_endpoint_times_out(tmp_path):
    # The profile schema's minimum timeout is 10 s; 1 s here keeps the test fast.
    async with rig(tmp_path, says("Too late.", stall_before_s=6),
                   profile=profile_with(timeout_seconds=1, max_retries=0)) as r:
        started = asyncio.get_running_loop().time()
        with pytest.raises(ModelTimeoutError):
            await r.run("Hello")
        assert asyncio.get_running_loop().time() - started < 4
        assert len(r.api.message_requests) == 1


# --- what the app can show the user ------------------------------------------------------------------

async def test_usage_including_cache_tokens_is_reported(tmp_path):
    usage = {"input_tokens": 50, "output_tokens": 9, "cache_read_input_tokens": 1000, "cache_creation_input_tokens": 200}
    async with rig(tmp_path, says("OK.", usage=usage)) as r:
        out = await r.run("Hello")
        reported = out.result.usage  # a property in Pydantic AI 2.x (it was a method in 1.x)
        assert reported.cache_read_tokens == 1000
        assert reported.cache_write_tokens == 200
        assert reported.output_tokens == 9


async def test_every_request_caches_the_tool_list_and_the_instructions(tmp_path):
    # Decision log row 30: Microsoft's tool definitions are about 32,000 tokens, so every request marks them cached.
    async with rig(tmp_path, says("OK."), says("OK again.")) as r:
        await r.run("Hello")
        first = json.loads(r.sent[0]["body"])
        tools, system = first["tools"], first["system"]
        assert tools, "the request carried no tool list, so there was nothing to check"  # positive control (rule R-16)
        five_minutes = {"type": "ephemeral", "ttl": "5m"}
        assert tools[-1]["cache_control"] == five_minutes   # the last tool marks the end of the cached tool list
        assert system[-1]["cache_control"] == five_minutes  # and the instructions are cached with it
        assert [t for t in tools[:-1] if "cache_control" in t] == []  # one marker covers the list


async def test_events_stream_as_they_arrive(tmp_path):
    slow_answer = says("Here is a long answer that arrives in many small pieces. " * 6, delay_between_events_s=0.05)
    async with rig(tmp_path, slow_answer) as r:
        out = await r.run("Hello")
        text_events = [at for at, event in out.events if isinstance(event, (PartStartEvent, PartDeltaEvent))]
        assert text_events, "no streamed text events"
        # The first text reaches the app long before the response finishes.
        assert text_events[0] - out.started < (out.finished - out.started) / 2
