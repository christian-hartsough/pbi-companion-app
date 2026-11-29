"""Packaged-build smoke test, the Pydantic AI route (workboard T-18).

build_and_measure.py freezes this into a Windows app. Run as that app, it proves the packaged runtime works:
1. A governed turn through Pydantic AI and the Anthropic SDK, against the fake Claude server running in this
   same process. A write the model proposes pauses for approval, then runs exactly once after it.
2. If Microsoft's MCP server path is given (--mcp-server) and its license accepted, Pydantic AI's MCP client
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

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")

from fastmcp.client.transports import StdioTransport  # noqa: E402
from pydantic_ai import Agent, DeferredToolRequests, DeferredToolResults, FunctionToolset, ModelResponse, TextPart  # noqa: E402
from pydantic_ai.mcp import MCPToolset  # noqa: E402
from pydantic_ai.models.function import AgentInfo, FunctionModel  # noqa: E402

from companion.endpoint import build_model  # noqa: E402
from companion.governance import GovernedToolset  # noqa: E402
from rig.fake_anthropic import FakeAnthropic, Turn, text, tool_use  # noqa: E402
from rig.fake_policy import RigGovernance  # noqa: E402

# The same profile shape the limit tests use; the fake server ignores the key.
PROFILE: dict[str, Any] = {
    "schema_version": 1, "display_name": "Packaging smoke test", "profile": "personal", "provider": "anthropic",
    "model": "claude-opus-5-5", "auth": {"method": "api_key", "secret_ref": "env:ANTHROPIC_API_KEY"},
    "request": {"timeout_seconds": 30, "max_retries": 0, "max_output_tokens": 4000, "effort": "high"},
    "model_substitution": "never",
}
SECRET_MARKERS = ("KEY", "SECRET", "TOKEN", "PASSWORD", "CREDENTIAL")


async def governed_turn() -> dict[str, Any]:
    """The core loop, frozen: the model proposes a write, it waits for approval, then runs once."""
    writes: list[str] = []
    toolset = FunctionToolset()

    @toolset.tool_plain
    def measure_operations(operation: str, name: str) -> str:
        """Read or change measures. operation: list, get, create, update or delete."""
        writes.append(f"{operation} {name}")
        return f"{operation} {name}: done"

    scripted = [Turn(blocks=[tool_use("toolu_1", "measure_operations", {"operation": "create", "name": "Probe"})],
                     stop_reason="tool_use"),
                Turn(blocks=[text("Created.")])]
    with FakeAnthropic(*scripted) as api:
        model, settings = build_model(PROFILE, base_url_override=api.base_url, api_key="test-key-not-real")
        gov = RigGovernance()
        agent = Agent(model, output_type=[str, DeferredToolRequests], model_settings=settings,
                      toolsets=[GovernedToolset(wrapped=toolset, gov=gov)])
        try:
            first = await agent.run("Create the measure Probe.")
            paused = isinstance(first.output, DeferredToolRequests)
            before_approval = len(writes)
            approvals = {c.tool_call_id: gov.ledger.approve(c.tool_call_id) for c in first.output.approvals} if paused else {}
            second = await agent.run(message_history=first.all_messages(),
                                     deferred_tool_results=DeferredToolResults(approvals=approvals))
        finally:
            await model.client.close()
    return {"paused_for_approval": paused, "writes_before_approval": before_approval,
            "writes_after_approval": len(writes), "final_text": second.output == "Created.",
            "ok": paused and before_approval == 0 and len(writes) == 1 and second.output == "Created."}


async def list_microsoft_tools(server: Path) -> dict[str, Any]:
    """Pydantic AI's MCP client starts Microsoft's server as a separate process and lists its tools."""
    offered: list[Any] = []

    def stand_in(messages: list[Any], info: AgentInfo) -> ModelResponse:
        offered.extend(info.function_tools)
        return ModelResponse(parts=[TextPart("done")])

    env = {k: v for k, v in os.environ.items() if not any(m in k.upper() for m in SECRET_MARKERS)}
    env["PBI_MODELING_MCP_ACCEPT_EULA"] = "true"  # the caller checked that you accepted it
    toolset = MCPToolset(StdioTransport(command=str(server), args=["--start", "--readonly"], env=env, keep_alive=False))
    await Agent(FunctionModel(stand_in), toolsets=[toolset]).run("List your tools.")
    return {"tools": len(offered), "ok": len(offered) > 0}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mcp-server", type=Path, help="Microsoft's server binary, to check the MCP client too")
    parser.add_argument("--startup-only", action="store_true", help="exit after the imports (startup timing)")
    opts = parser.parse_args()
    if opts.startup_only:
        print(json.dumps({"route": "pydantic-ai", "startup_only": True}))
        return 0
    result: dict[str, Any] = {"route": "pydantic-ai", "frozen": getattr(sys, "frozen", False)}
    started = time.perf_counter()
    result["governed_turn"] = asyncio.run(governed_turn())
    if opts.mcp_server and os.environ.get("PBI_MODELING_MCP_ACCEPT_EULA", "").lower() == "true":
        result["microsoft_mcp"] = asyncio.run(list_microsoft_tools(opts.mcp_server))
    result["seconds"] = round(time.perf_counter() - started, 2)
    result["ok"] = all(part["ok"] for part in result.values() if isinstance(part, dict))
    print(json.dumps(result))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
