"""Endpoint adapter: turns one endpoint profile into one Pydantic AI model.

This is the only module in the core that imports a provider SDK (ADR-0004, ADR-0005 rule 5). It builds exactly
one Claude client from one profile (ADR-0001): no fallback model, no second client, no server-side
`fallbacks`. Profiles use the same shape as config/schema/endpoint.schema.json.

`base_url_override` points the client at the fake server in tests. `request_log` collects every
request the client sends, captured just before the bytes leave the app (the audit hook).

Preflight probes (`probe_token_count`, `probe_streaming_and_tools`) also live here so the rest of the
core never imports a provider SDK.
"""

from __future__ import annotations

from typing import Any

import anthropic
from pydantic_ai.models.anthropic import AnthropicModel, AnthropicModelSettings
from pydantic_ai.providers.anthropic import AnthropicProvider

from .secrets import SecretStores, resolve_api_key

DUMMY_KEY = "test-key-not-real"  # never a real secret; the fake server ignores it


async def dummy_entra_token() -> str:
    """Stands in for MSAL with the Windows broker in tests; the product gets a real Entra ID token."""
    return "test-entra-token"


def _http_client(request_log: list[dict[str, Any]] | None) -> anthropic.DefaultAsyncHttpxClient:
    """The SDK's own HTTP client, plus a request hook that records exactly what is sent."""
    hooks: dict[str, list[Any]] = {}
    if request_log is not None:
        async def capture(request: Any) -> None:
            request_log.append({"method": request.method, "url": str(request.url), "body": request.content})
        hooks["request"] = [capture]
    return anthropic.DefaultAsyncHttpxClient(event_hooks=hooks)


def build_client(profile: dict[str, Any], *, base_url_override: str | None = None,
                 request_log: list[dict[str, Any]] | None = None, api_key: str | None = None,
                 stores: SecretStores | None = None, resolve_secrets: bool = False) -> Any:
    """One official Claude client for the profile's host."""
    provider = profile["provider"]
    connection = profile.get("connection", {})
    request = profile.get("request", {})
    common: dict[str, Any] = {
        "max_retries": request.get("max_retries", 2),       # same endpoint, same model; never a fallback
        "timeout": request.get("timeout_seconds", 300),
        "http_client": _http_client(request_log),
    }
    if base_url_override:
        common["base_url"] = base_url_override
    if api_key is not None:
        key = api_key
    elif resolve_secrets:
        key = resolve_api_key(profile, stores=stores) or DUMMY_KEY
    else:
        key = DUMMY_KEY

    if provider == "anthropic":
        return anthropic.AsyncAnthropic(api_key=key, **common)
    if provider == "gateway":
        return anthropic.AsyncAnthropic(api_key=key, **({"base_url": connection["base_url"]} | common))
    if provider == "foundry":
        target = {} if base_url_override else {"resource": connection["resource"]}
        if profile["auth"]["method"] == "entra_id":  # keyless: a token provider, no API key on the device
            return anthropic.AsyncAnthropicFoundry(azure_ad_token_provider=dummy_entra_token, **target, **common)
        return anthropic.AsyncAnthropicFoundry(api_key=key, **target, **common)
    if provider == "anthropic_aws":
        return anthropic.AsyncAnthropicAWS(aws_region=connection["aws_region"], workspace_id=connection["workspace_id"],
                                           skip_auth=True, **common)
    if provider == "anthropic_google_cloud":
        return anthropic.AsyncAnthropicGoogleCloud(project=connection["project_id"], workspace_id=connection["workspace_id"],
                                                   skip_auth=True, **common)
    if provider == "bedrock":
        return anthropic.AsyncAnthropicBedrockMantle(aws_region=connection["aws_region"], skip_auth=True, **common)
    if provider == "vertex":
        return anthropic.AsyncAnthropicVertex(region=connection["region"], project_id=connection["project_id"],
                                              access_token="test-token-not-real", **common)
    raise ValueError(f"unsupported provider {provider!r}")


def build_model(profile: dict[str, Any], *, base_url_override: str | None = None,
                request_log: list[dict[str, Any]] | None = None,
                api_key: str | None = None, stores: SecretStores | None = None,
                resolve_secrets: bool = False) -> tuple[AnthropicModel, AnthropicModelSettings]:
    """The single model for this endpoint, plus the request settings the profile asks for.

    The tool list and the instructions are cached on every request (decision log row 30): Microsoft's tool
    definitions alone are about 32,000 tokens, and a cached repeat costs about a tenth. `True` means the
    default five-minute lifetime, which each request that reads the cache extends.
    """
    client = build_client(profile, base_url_override=base_url_override, request_log=request_log,
                          api_key=api_key, stores=stores, resolve_secrets=resolve_secrets)
    model = AnthropicModel(profile["model"], provider=AnthropicProvider(anthropic_client=client))
    request = profile.get("request", {})
    settings = AnthropicModelSettings(max_tokens=request.get("max_output_tokens", 64000),
                                      anthropic_thinking={"type": "adaptive"},
                                      anthropic_cache_tool_definitions=True, anthropic_cache_instructions=True)
    if "effort" in request:
        settings["anthropic_effort"] = request["effort"]
    return model, settings


async def probe_token_count(client: Any, model: str) -> int:
    """Preflight step 4: a token-counting request that generates nothing (spec §7)."""
    result = await client.messages.count_tokens(
        model=model,
        messages=[{"role": "user", "content": "ping"}],
    )
    return int(getattr(result, "input_tokens", 0) or 0)


async def probe_streaming_and_tools(client: Any, model: str) -> tuple[bool, bool]:
    """Preflight step 5: a tiny streamed request that offers one harmless tool (spec §7)."""
    tool = {
        "name": "preflight_ping",
        "description": "A harmless preflight probe. Do not call it.",
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
    }
    saw_text = False
    async with client.messages.stream(
        model=model,
        max_tokens=64,
        messages=[{"role": "user", "content": "Reply with the single word ok."}],
        tools=[tool],
    ) as stream:
        async for event in stream:
            kind = getattr(event, "type", None)
            if kind == "content_block_delta" and getattr(getattr(event, "delta", None), "type", None) == "text_delta":
                saw_text = True
        final = await stream.get_final_message()
    # Streaming worked if we saw deltas or a finished message. Tool use is supported when the
    # request with tools was accepted (a 400 would have raised). The model need not call the tool.
    stream_ok = saw_text or bool(getattr(final, "content", None))
    return stream_ok, True
