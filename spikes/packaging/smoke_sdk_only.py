"""Packaged-build smoke test, the official SDKs alone (workboard T-18), for comparison with Pydantic AI.

The other route in T-02: the Anthropic SDK and the official MCP SDK, with our own loop. build_and_measure.py
freezes this into a Windows app the same way, so the size difference is what Pydantic AI adds. Run as that app:
1. One message through the Anthropic SDK, against the fake Claude server running in this same process.
2. If Microsoft's MCP server path is given (--mcp-server) and its license accepted, the official MCP client
   starts it as a separate process with --readonly and lists its tools.
It prints one JSON line and exits 0 if everything ran. `--startup-only` stops after the imports, for timing.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import anthropic
from mcp.client import Client
from mcp.client.stdio import StdioServerParameters

from harness.fake_anthropic import FakeAnthropic, Turn, text


def claude_message() -> dict[str, Any]:
    """One request through the Anthropic SDK, frozen, against the in-process fake."""
    with FakeAnthropic(Turn(blocks=[text("Hello from the fake.")])) as api:
        client = anthropic.Anthropic(base_url=api.base_url, api_key="test-key-not-real", max_retries=0)
        try:
            message = client.messages.create(model="claude-opus-5-5", max_tokens=64,
                                             messages=[{"role": "user", "content": "Hello"}])
        finally:
            client.close()
    return {"ok": message.content[0].text == "Hello from the fake."}


async def list_microsoft_tools(server: Path) -> dict[str, Any]:
    """The official MCP client starts Microsoft's server as a separate process and lists its tools."""
    # The SDK merges these over its own safe default environment, so no secrets from this terminal pass on.
    params = StdioServerParameters(command=str(server), args=["--start", "--readonly"],
                                   env={"PBI_MODELING_MCP_ACCEPT_EULA": "true"})
    async with Client(params) as client:
        listed = await client.list_tools()
    return {"tools": len(listed.tools), "ok": len(listed.tools) > 0}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mcp-server", type=Path, help="Microsoft's server binary, to check the MCP client too")
    parser.add_argument("--startup-only", action="store_true", help="exit after the imports (startup timing)")
    opts = parser.parse_args()
    if opts.startup_only:
        print(json.dumps({"route": "sdk-only", "startup_only": True}))
        return 0
    result: dict[str, Any] = {"route": "sdk-only", "frozen": getattr(sys, "frozen", False)}
    started = time.perf_counter()
    result["claude_message"] = claude_message()
    if opts.mcp_server and os.environ.get("PBI_MODELING_MCP_ACCEPT_EULA", "").lower() == "true":
        result["microsoft_mcp"] = asyncio.run(list_microsoft_tools(opts.mcp_server))
    result["seconds"] = round(time.perf_counter() - started, 2)
    result["ok"] = all(part["ok"] for part in result.values() if isinstance(part, dict))
    print(json.dumps(result))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
