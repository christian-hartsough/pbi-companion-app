"""Preflight and the capability card (endpoint spec §7).

Runs on save, on Test connection, and in a cheap form at startup (steps 1 to 4). Steps 5 and 6 run
once per profile change. Required capabilities are streaming and tool use; if either fails the
endpoint is Unavailable. There is never a path to a second endpoint.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Literal

from .endpoint import build_client, probe_streaming_and_tools, probe_token_count
from .profile import ProfileError, profile_allowed_by_policy, validate_profile
from .secrets import SecretError, SecretStores, resolve_api_key

PreflightState = Literal["ready", "ready_with_limits", "unavailable", "blocked", "not_configured"]


@dataclass
class CapabilityCard:
    """What Settings and the endpoint status show after a preflight."""

    state: PreflightState
    display_name: str = ""
    provider: str = ""
    model: str = ""
    auth_method: str = ""
    source: str = ""
    capabilities: dict[str, bool] = field(default_factory=dict)
    limits: list[str] = field(default_factory=list)  # missing optional capabilities, with reasons
    failure_class: str | None = None
    message: str = ""
    duration_ms: float = 0.0
    steps_run: list[str] = field(default_factory=list)


def _card_from_profile(profile: dict[str, Any], *, source: str = "") -> CapabilityCard:
    auth = profile.get("auth") or {}
    return CapabilityCard(
        state="unavailable",
        display_name=str(profile.get("display_name", "")),
        provider=str(profile.get("provider", "")),
        model=str(profile.get("model", "")),
        auth_method=str(auth.get("method", "")),
        source=source,
    )


async def run_preflight(
    profile: dict[str, Any] | None,
    *,
    policy: dict[str, Any] | None = None,
    source: str = "",
    stores: SecretStores | None = None,
    base_url_override: str | None = None,
    api_key: str | None = None,
    cheap: bool = False,
) -> CapabilityCard:
    """Run the preflight. `cheap=True` stops after step 4 (startup). Never contacts a second host."""
    started = time.perf_counter()
    if profile is None:
        card = CapabilityCard(state="not_configured", message="Plug in an endpoint to turn AI features on.")
        card.duration_ms = round((time.perf_counter() - started) * 1000, 1)
        return card

    card = _card_from_profile(profile, source=source)

    # 1. Profile is valid against the schema.
    try:
        validate_profile(profile)
    except ProfileError as exc:
        card.state = "unavailable"
        card.failure_class = "config_invalid"
        card.message = str(exc)
        card.steps_run.append("schema")
        card.duration_ms = round((time.perf_counter() - started) * 1000, 1)
        return card
    card.steps_run.append("schema")

    # 2. Allowed by policy.
    if policy is not None:
        if reason := profile_allowed_by_policy(profile, policy):
            card.state = "blocked"
            card.failure_class = "policy_blocked"
            card.message = reason
            card.steps_run.append("policy")
            card.duration_ms = round((time.perf_counter() - started) * 1000, 1)
            return card
        max_tier = policy.get("max_egress_tier")
        if max_tier == 0:
            card.state = "blocked"
            card.failure_class = "policy_blocked"
            card.message = "your organization has turned AI features off on this device"
            card.steps_run.append("policy")
            card.duration_ms = round((time.perf_counter() - started) * 1000, 1)
            return card
    card.steps_run.append("policy")

    # 3. Credential resolvable.
    try:
        key = api_key if api_key is not None else resolve_api_key(profile, stores=stores)
    except SecretError as exc:
        card.state = "unavailable"
        card.failure_class = "auth_failed"
        card.message = str(exc)
        card.steps_run.append("credential")
        card.duration_ms = round((time.perf_counter() - started) * 1000, 1)
        return card
    card.steps_run.append("credential")

    # 4. Reachable, authorized, model exists: a token-count request that generates nothing.
    client = build_client(profile, base_url_override=base_url_override, api_key=key)
    try:
        try:
            await probe_token_count(client, profile["model"])
        except Exception as exc:  # classified below; the card never shows a stack trace
            card.state = "unavailable"
            card.failure_class, card.message = _classify_probe_error(exc, profile["model"])
            card.steps_run.append("reachable")
            card.duration_ms = round((time.perf_counter() - started) * 1000, 1)
            return card
        card.steps_run.append("reachable")

        if cheap:
            card.state = "ready"
            card.message = "Endpoint reached. Full capability checks run when you test the connection."
            card.capabilities = {"reachable": True}
            card.duration_ms = round((time.perf_counter() - started) * 1000, 1)
            return card

        # 5. Streaming and tool use (required).
        try:
            stream_ok, tools_ok = await probe_streaming_and_tools(client, profile["model"])
        except Exception as exc:
            card.state = "unavailable"
            card.failure_class, card.message = _classify_probe_error(exc, profile["model"])
            card.steps_run.append("streaming_tools")
            card.duration_ms = round((time.perf_counter() - started) * 1000, 1)
            return card
        card.steps_run.append("streaming_tools")
        card.capabilities["streaming"] = stream_ok
        card.capabilities["tool_use"] = tools_ok
        if not stream_ok or not tools_ok:
            missing = [name for name, ok in (("streaming", stream_ok), ("tool use", tools_ok)) if not ok]
            card.state = "unavailable"
            card.failure_class = "request_rejected"
            card.message = f"this endpoint is missing required capabilities: {', '.join(missing)}"
            card.duration_ms = round((time.perf_counter() - started) * 1000, 1)
            return card

        # 6. Optional: prompt caching is decided on (row 30); we mark it available on Claude hosts.
        # Image input is reported as unknown until a dedicated probe exists.
        card.capabilities["prompt_caching"] = True
        card.capabilities["image_input"] = False
        card.limits.append(
            "Studio screenshot review needs image input; this endpoint has not been checked for images yet."
        )
        card.state = "ready_with_limits"
        card.message = "Endpoint ready, with limits."
        card.duration_ms = round((time.perf_counter() - started) * 1000, 1)
        return card
    finally:
        await client.close()


def _classify_probe_error(exc: BaseException, model: str) -> tuple[str, str]:
    """Map a probe failure to a failure class and a short user message (spec §9)."""
    name = type(exc).__name__
    text = str(exc).lower()
    status = getattr(exc, "status_code", None) or getattr(getattr(exc, "response", None), "status_code", None)
    if status == 401 or "authentication" in name.lower() or "unauthorized" in text:
        return "auth_failed", "Sign-in to the endpoint failed."
    if status == 403 or "permission" in text:
        return "permission_denied", f"This account can't use {model} on this endpoint."
    if status == 404 or "not_found" in text or "not found" in text:
        return "not_found", "Model or endpoint not found."
    if status == 429 or "rate" in text:
        return "rate_limited", "The endpoint is busy."
    if status in {400, 402} and ("credit" in text or "billing" in text or "quota" in text):
        return "quota_exhausted", "This endpoint is out of credit or over its spend limit."
    if status is not None and status >= 500:
        return "unavailable", "The endpoint is unavailable right now."
    if "timeout" in name.lower() or "timeout" in text:
        return "timeout", "The endpoint timed out."
    if "connect" in text or "network" in text or "resolve" in text:
        return "network", "Can't reach the endpoint."
    return "request_rejected", f"The endpoint rejected the check: {type(exc).__name__}."
