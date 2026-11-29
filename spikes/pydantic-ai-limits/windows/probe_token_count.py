"""T-19: what Microsoft's tool definitions cost per request, measured with Claude's own token counter.

It reads the real tool list from real-mcp-tools.json (T-15 step 1), so neither the server nor Desktop needs to
run. For the tools the model sees at Tier 1 (17) and Tier 2 (20), and for all 21, it counts:
- the definitions as Microsoft writes them, which is what our own loop on the official SDK would send;
- the definitions as Pydantic AI actually sends them, captured from a request it makes to the fake Claude server;
- each tool's own share, as the difference its removal makes, to show which tools are heavy.

Token counting is free and has its own rate limit, separate from normal requests. It uses no prompt caching.
Counts are estimates and can include a few tokens the API adds itself, which aren't billed (Anthropic's token
counting docs, read 2026-11-28). The key is used only for those counts.

Usage, from this folder, with the key typed at a masked prompt (spike README, "Windows checks"):
    ..\\.venv\\Scripts\\python probe_token_count.py
"""

from __future__ import annotations

import asyncio
import json
import os
import platform
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent.parent / "core"))  # the Python core: `companion` and `rig`
os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")

from pydantic_ai import Agent  # noqa: E402
from pydantic_ai.tools import ToolDefinition  # noqa: E402
from pydantic_ai.toolsets import ExternalToolset  # noqa: E402

from companion.endpoint import build_client, build_model  # noqa: E402  (the only module that imports the SDK)
from rig.fake_anthropic import FakeAnthropic, Turn, text  # noqa: E402
from companion.powerbi.policy import TIER_1_TOOLS, TIER_2_TOOLS  # noqa: E402

TOOL_LIST = HERE / "real-mcp-tools.json"
OUTPUT = HERE / "real-mcp-token-count.json"
PROFILE: dict[str, Any] = {
    "schema_version": 1, "display_name": "Token count", "profile": "personal", "provider": "anthropic",
    "model": "claude-opus-5-5", "auth": {"method": "api_key", "secret_ref": "env:ANTHROPIC_API_KEY"},
    "request": {"timeout_seconds": 60, "max_retries": 2, "max_output_tokens": 4000, "effort": "high"},
    "model_substitution": "never",
}
MESSAGES = [{"role": "user", "content": "Hello"}]


def microsoft_tools() -> list[dict[str, Any]]:
    """The 21 tools exactly as Microsoft's server offered them in read-write mode."""
    return json.loads(TOOL_LIST.read_text(encoding="utf-8"))["modes"]["readwrite"]["tools"]


def as_sent_by_sdk(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The tool parameter our own loop would send: name, description and schema, unchanged."""
    return [{"name": t["name"], "description": t["description"], "input_schema": t["parameters"]} for t in tools]


async def as_sent_by_pydantic_ai(tools: list[dict[str, Any]], *, cache_tools: bool = False) -> list[dict[str, Any]]:
    """The tool parameter Pydantic AI really sends, captured from one request to the in-process fake server."""
    definitions = [ToolDefinition(name=t["name"], description=t["description"], parameters_json_schema=t["parameters"])
                   for t in tools]
    with FakeAnthropic(Turn(blocks=[text("OK")])) as api:
        model, settings = build_model(PROFILE, base_url_override=api.base_url, api_key="test-key-not-real")
        if cache_tools:
            settings["anthropic_cache_tool_definitions"] = True
        try:
            await Agent(model, model_settings=settings, toolsets=[ExternalToolset(definitions)]).run("Hello")
        finally:
            await model.client.close()
        return api.message_requests[0].body.get("tools", [])


async def count(client: Any, tools: list[dict[str, Any]] | None = None) -> int:
    kwargs: dict[str, Any] = {"model": PROFILE["model"], "messages": MESSAGES}
    if tools:
        kwargs["tools"] = tools
    return (await client.messages.count_tokens(**kwargs)).input_tokens


def compare(sdk: list[dict[str, Any]], pyd: list[dict[str, Any]]) -> dict[str, Any]:
    """How Pydantic AI's tool parameter differs from Microsoft's own definitions, by structure."""
    by_name = {t["name"]: t for t in pyd}
    return {
        "keys_sdk": sorted({k for t in sdk for k in t}),
        "keys_pydantic_ai": sorted({k for t in pyd for k in t}),
        "schemas_changed": sorted(t["name"] for t in sdk if by_name.get(t["name"], {}).get("input_schema") != t["input_schema"]),
        "descriptions_changed": sorted(t["name"] for t in sdk if by_name.get(t["name"], {}).get("description") != t["description"]),
    }


async def measure(api_key: str) -> dict[str, Any]:
    all_tools = microsoft_tools()
    sets = {
        "tier_1": [t for t in all_tools if t["name"] in TIER_1_TOOLS],
        "tier_2": [t for t in all_tools if t["name"] in TIER_1_TOOLS | TIER_2_TOOLS],
        "all_21": all_tools,
    }
    client = build_client(PROFILE, api_key=api_key)
    try:
        baseline = await count(client)
        report: dict[str, Any] = {"model": PROFILE["model"], "platform": platform.platform(),
                                  "baseline_tokens": baseline, "sets": {}}
        for name, chosen in sets.items():
            sdk = as_sent_by_sdk(chosen)
            pyd = await as_sent_by_pydantic_ai(chosen)
            report["sets"][name] = {
                "tools": len(chosen),
                "sdk_tokens": await count(client, sdk) - baseline,
                "pydantic_ai_tokens": await count(client, pyd) - baseline,
                "chars": len(json.dumps(sdk)),
            }
            if name == "all_21":
                report["pydantic_ai_vs_sdk"] = compare(sdk, pyd)
        # Each tool's own share: what removing it from the full set saves. The rest is the API's fixed tool preamble.
        full_sdk = as_sent_by_sdk(all_tools)
        full = report["sets"]["all_21"]["sdk_tokens"] + baseline
        shares = []
        for tool in full_sdk:
            without = [t for t in full_sdk if t["name"] != tool["name"]]
            shares.append({"tool": tool["name"], "tokens": full - await count(client, without)})
        report["per_tool"] = sorted(shares, key=lambda s: -s["tokens"])
        report["fixed_tool_preamble_tokens"] = report["sets"]["all_21"]["sdk_tokens"] - sum(s["tokens"] for s in shares)
        cached = await as_sent_by_pydantic_ai(sets["tier_1"], cache_tools=True)
        report["pydantic_ai_cache_marks_last_tool"] = bool(cached) and "cache_control" in cached[-1]
    finally:
        await client.close()
    return report


def main() -> int:
    sys.stdout.reconfigure(errors="replace")
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        print('Set the key first, at a masked prompt:  $env:ANTHROPIC_API_KEY = '
              '[System.Net.NetworkCredential]::new("", (Read-Host "Claude API key" -AsSecureString)).Password')
        return 2
    report = asyncio.run(measure(key))
    OUTPUT.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"Model {report['model']}; a bare request is {report['baseline_tokens']} tokens.\n")
    print("Tool set            Tools   Official SDK   Pydantic AI   (definition characters)")
    for name, s in report["sets"].items():
        print(f"{name:18} {s['tools']:>6} {s['sdk_tokens']:>14,} {s['pydantic_ai_tokens']:>13,}   ({s['chars']:,})")
    print(f"\nThe API's own tool preamble: about {report['fixed_tool_preamble_tokens']:,} tokens.")
    print("Heaviest tools: " + ", ".join(f"{s['tool'].replace('_operations', '')} {s['tokens']:,}" for s in report["per_tool"][:5]))
    diff = report["pydantic_ai_vs_sdk"]
    print(f"Pydantic AI changed {len(diff['schemas_changed'])} schemas and {len(diff['descriptions_changed'])} descriptions; "
          f"tool keys it sends: {', '.join(diff['keys_pydantic_ai'])}")
    print(f"Pydantic AI marks the tool list for caching when asked: {report['pydantic_ai_cache_marks_last_tool']}")
    print(f"\nSaved {OUTPUT.name}. It holds token counts only.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
