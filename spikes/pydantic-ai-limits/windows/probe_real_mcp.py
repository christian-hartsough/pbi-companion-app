"""T-15, step 1: start Microsoft's real Power BI Modeling MCP server through Pydantic AI and record what it offers.

Read-only: it calls no tool, connects to no Power BI model and contacts no AI provider. For each of the
server's two modes (--readonly, and the default read-write) it:
1. starts the pinned server binary over stdio, through Pydantic AI's MCP client (MCPToolset);
2. records the server's name, version, capabilities and any instructions it sends;
3. lets a stand-in "model" receive the tool list Pydantic AI would offer a real AI, and records each
   tool's name, description, argument schema and hints (read-only, destructive);
4. writes it all to real-mcp-tools.json and prints a summary, including what --readonly changes.

It starts Microsoft's binary directly, the way Microsoft's npm launcher does, but without the launcher's
fallback of downloading a missing piece from npm at run time (brief §12: no first-run download).

Before running it, read Microsoft's license for the server: https://go.microsoft.com/fwlink/?LinkId=2381247
If you accept it, set PBI_MODELING_MCP_ACCEPT_EULA=true in your terminal. That counts for one process
only and saves nothing. Microsoft's README also says the server may send usage data to Microsoft, and it
documents no way to turn that off.

Usage, from this folder (full steps: the spike README, "Windows checks"):
    npm install --prefix .mcp-server @microsoft/powerbi-modeling-mcp@1.0.1
    ..\\.venv\\Scripts\\python probe_real_mcp.py
"""

from __future__ import annotations

import asyncio
import dataclasses
import json
import os
import platform
import sys
import time
from pathlib import Path
from typing import Any

from fastmcp.client.transports import StdioTransport
from pydantic_ai import Agent, ModelResponse, TextPart
from pydantic_ai.mcp import MCPToolset
from pydantic_ai.models.function import AgentInfo, FunctionModel

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent.parent / "core"))  # the Python core: `companion`

from companion.powerbi.server import (  # noqa: E402  (the pinned version, binary lookup and environment are the core's)
    EULA_URL, SERVER_PACKAGE, SERVER_VERSION, ServerVersionMismatch,
)
from companion.powerbi.server import find_server_binary as core_find_server_binary  # noqa: E402
from companion.powerbi.server import server_environment  # noqa: E402,F401  (the person set the license variable: main checks)

NODE_MODULES = HERE / ".mcp-server" / "node_modules"
OUTPUT = HERE / "real-mcp-tools.json"

# The server's two modes, from Microsoft's README: --readonly blocks writes; read-write is the default.
MODES = {"readonly": ["--start", "--readonly"], "readwrite": ["--start"]}

# A flag seen in common launch commands. --skip-confirmation isn't in the 1.0.1 README, so the server
# may refuse it; the probe records whether it still starts, instead of failing. The app never uses it (row 29).
UNDOCUMENTED_FLAGS = ["--start", "--skip-confirmation"]

# A cold start of the server (and a first antivirus scan of its binary) can take a while.
START_TIMEOUT_S = 120


def find_server_binary(node_modules: Path = NODE_MODULES) -> Path:
    """The pinned binary under this folder's install. A wrong version stops the probe, as it always has."""
    try:
        return core_find_server_binary(node_modules)
    except ServerVersionMismatch as error:
        raise SystemExit(f"{error}.") from error


def jsonable(value: Any) -> Any:
    """Turn MCP and Pydantic AI objects into plain JSON values for the report."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if hasattr(value, "model_dump"):  # Pydantic models (MCP SDK types)
        return value.model_dump(mode="json", by_alias=True, exclude_none=True)
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return jsonable(dataclasses.asdict(value))
    if isinstance(value, dict):
        return {str(key): jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [jsonable(item) for item in value]
    return repr(value)


async def probe_mode(transport: Any) -> dict[str, Any]:
    """Start the server behind `transport`, record what it reports, and list the tools offered to an AI.

    A FunctionModel stands in for the AI: it records the tool definitions it is handed and replies
    "done", so no tool is called and no AI provider is contacted.
    """
    offered: list[Any] = []

    def stand_in_model(messages: list[Any], info: AgentInfo) -> ModelResponse:
        offered.extend(info.function_tools)
        return ModelResponse(parts=[TextPart("done")])

    # include_instructions stays at its default (False): the server's own text never reaches a prompt.
    toolset = MCPToolset(transport)
    started = time.perf_counter()
    async with toolset:
        startup_seconds = round(time.perf_counter() - started, 2)
        try:
            server_info = jsonable(toolset.server_info)
        except AttributeError:  # the server sent no implementation info
            server_info = None
        server = {"info": server_info, "capabilities": jsonable(toolset.capabilities),
                  "instructions": toolset.instructions}
        await Agent(FunctionModel(stand_in_model), toolsets=[toolset]).run("List your tools.")

    tools = [
        {
            "name": tool.name,
            "description": (tool.description or "").strip(),
            "annotations": (tool.metadata or {}).get("annotations"),  # readOnlyHint, destructiveHint, ...
            "parameters": tool.parameters_json_schema,
            "return_schema": getattr(tool, "return_schema", None),
        }
        for tool in offered
    ]
    return {"startup_seconds": startup_seconds, "server": server, "tool_count": len(tools), "tools": tools}


def compare_modes(readonly: dict[str, Any], readwrite: dict[str, Any]) -> dict[str, list[str]]:
    """What --readonly changes in the tool list: hidden tools, changed arguments, changed descriptions."""
    ro = {tool["name"]: tool for tool in readonly["tools"]}
    rw = {tool["name"]: tool for tool in readwrite["tools"]}
    shared = ro.keys() & rw.keys()
    return {
        "only_in_readwrite": sorted(rw.keys() - ro.keys()),
        "only_in_readonly": sorted(ro.keys() - rw.keys()),
        "arguments_differ": sorted(name for name in shared if ro[name]["parameters"] != rw[name]["parameters"]),
        "descriptions_differ": sorted(name for name in shared if ro[name]["description"] != rw[name]["description"]),
    }


def hints(tool: dict[str, Any]) -> str:
    """The tool's read-only and destructive hints, for the printed summary."""
    annotations = tool.get("annotations") or {}
    flags = [label for key, label in (("readOnlyHint", "read-only"), ("destructiveHint", "destructive"))
             if annotations.get(key)]
    return f"  [{', '.join(flags)}]" if flags else ""


def main() -> int:
    if os.environ.get("PBI_MODELING_MCP_ACCEPT_EULA", "").lower() != "true":
        print(f"Read the server's license first: {EULA_URL}")
        print('If you accept it, run:  $env:PBI_MODELING_MCP_ACCEPT_EULA = "true"   then run this script again.')
        return 2
    try:
        binary = find_server_binary()
    except FileNotFoundError:
        print(f"Install the pinned server first:  npm install --prefix .mcp-server {SERVER_PACKAGE}@{SERVER_VERSION}")
        return 2

    env = server_environment()

    def run(args: list[str]) -> dict[str, Any]:
        # keep_alive=False: the server process stops when this connection closes.
        transport = StdioTransport(command=str(binary), args=args, env=env, keep_alive=False)
        return asyncio.run(asyncio.wait_for(probe_mode(transport), START_TIMEOUT_S))

    modes: dict[str, Any] = {}
    for mode, args in MODES.items():  # the documented modes must work, so a failure here stops the probe
        print(f"Starting the server in {mode} mode...")
        modes[mode] = run(args)

    print("Starting the server with the undocumented flag...")
    try:
        extra = run(UNDOCUMENTED_FLAGS)
        undocumented = {"args": UNDOCUMENTED_FLAGS, "started": True, "tool_count": extra["tool_count"],
                        "same_tools_as_readwrite": not any(compare_modes(extra, modes["readwrite"]).values())}
    except Exception as error:  # an unknown flag may make the server exit: record it, don't fail
        undocumented = {"args": UNDOCUMENTED_FLAGS, "started": False, "error": f"{type(error).__name__}: {error}"[:500]}

    report = {
        "server": f"{SERVER_PACKAGE}@{SERVER_VERSION}",
        "binary": binary.name,
        "platform": platform.platform(),
        "python": platform.python_version(),
        "modes": modes,
        "readonly_vs_readwrite": compare_modes(modes["readonly"], modes["readwrite"]),
        "undocumented_flag": undocumented,
    }
    OUTPUT.write_text(json.dumps(report, indent=2), encoding="utf-8")

    readwrite = modes["readwrite"]
    info = readwrite["server"]["info"] or {}
    print(f"\nServer reports: {info.get('name', '(no name)')} {info.get('version', '')}".rstrip())
    print(f"Instructions sent by the server: {'yes' if readwrite['server']['instructions'] else 'none'}")
    for mode in MODES:
        print(f"{mode}: {modes[mode]['tool_count']} tools, started in {modes[mode]['startup_seconds']} s")
    print("\nTools in read-write mode:")
    for tool in readwrite["tools"]:
        params = ", ".join(sorted((tool["parameters"] or {}).get("properties", {})))
        print(f"  - {tool['name']}({params}){hints(tool)}")
    changes = report["readonly_vs_readwrite"]
    print("\nWhat --readonly changes in the tool list:")
    if any(changes.values()):
        for what, names in changes.items():
            if names:
                print(f"  {what.replace('_', ' ')}: {', '.join(names)}")
    else:
        print("  nothing: the same tools and arguments, so read-only must be enforced when a tool is called")
    if undocumented["started"]:
        print(f"\nWith the undocumented flag ({' '.join(UNDOCUMENTED_FLAGS)}): started, {undocumented['tool_count']} tools")
    else:
        print(f"\nWith the undocumented flag ({' '.join(UNDOCUMENTED_FLAGS)}): did not start ({undocumented['error'][:120]})")
    print(f"\nSaved {OUTPUT.name}. It holds Microsoft's tool descriptions only, no model data.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
