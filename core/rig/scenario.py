"""Wires the fake Claude server, the fake Power BI MCP server and the governance layer
into one Pydantic AI agent, the way the product is wired.

`rig()` yields a `Rig` whose `run()` streams one agent run (the app streams every request) and
returns the result together with the events, timestamped as they arrived.
"""

from __future__ import annotations

import json
import os
import sys
import time
from contextlib import asynccontextmanager
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, AsyncIterator

from fastmcp.client.transports import StdioTransport
from pydantic_ai import Agent, AgentRunResultEvent
from pydantic_ai.mcp import MCPToolset

from companion.agent import build_agent, make_agent  # noqa: F401  (tests import make_agent from here)
from companion.endpoint import build_model
from companion.governance import Governance, GovernedToolset
from companion.powerbi.policy import PowerBIGovernance

from .fake_anthropic import FakeAnthropic, Turn
from .fake_policy import RigGovernance
from .fake_real_mcp import AUTOCONNECT_NAME

FAKE_MCP_SCRIPT = Path(__file__).with_name("fake_pbi_mcp.py")
FAKE_REAL_MCP_SCRIPT = Path(__file__).with_name("fake_real_mcp.py")
# Connection the real-shape fake opens when FAKE_REAL_MCP_AUTOCONNECT=1 (app-managed; decision log row 28).
PINNED_REAL_CONNECTION = AUTOCONNECT_NAME

# A personal Claude API profile in the shape of config/schema/endpoint.schema.json.
BASE_PROFILE: dict[str, Any] = {
    "schema_version": 1,
    "display_name": "Limit tests",
    "profile": "personal",
    "provider": "anthropic",
    "model": "claude-opus-5-5",
    "auth": {"method": "api_key", "secret_ref": "env:ANTHROPIC_API_KEY"},
    "request": {"timeout_seconds": 30, "max_retries": 0, "max_output_tokens": 64000, "effort": "high"},
    "model_substitution": "never",
}


def profile_with(**request: Any) -> dict[str, Any]:
    """The base profile with some request settings changed."""
    result = deepcopy(BASE_PROFILE)
    result["request"].update(request)
    return result


def pbi_toolset(log_path: Path) -> MCPToolset:
    """The invented-shape fake Power BI MCP server, launched over stdio as a separate process, like Microsoft's."""
    transport = StdioTransport(command=sys.executable, args=[str(FAKE_MCP_SCRIPT)],
                               env={**os.environ, "PBI_FAKE_LOG": str(log_path)})
    return MCPToolset(transport)


def real_pbi_toolset(log_path: Path, *, autoconnect: bool = True) -> MCPToolset:
    """Microsoft's request-shape fake (T-29): one `request` object per call, Contoso model, optional app connect."""
    env = {**os.environ, "FAKE_REAL_MCP_LOG": str(log_path)}
    if autoconnect:
        env["FAKE_REAL_MCP_AUTOCONNECT"] = "1"
    transport = StdioTransport(command=sys.executable, args=[str(FAKE_REAL_MCP_SCRIPT)], env=env)
    return MCPToolset(transport)


@dataclass
class RunOutcome:
    """What one streamed run produced."""

    result: Any
    events: list[tuple[float, Any]] = field(default_factory=list)
    started: float = 0.0
    finished: float = 0.0

    @property
    def output(self) -> Any:
        return self.result.output

    @property
    def messages(self) -> list[Any]:
        return self.result.all_messages()


async def stream_run(agent: Agent[None, Any], prompt: str | None = None, **kwargs: Any) -> RunOutcome:
    """Run the agent with streaming, collecting events as they arrive."""
    outcome = RunOutcome(result=None, started=time.perf_counter())
    # In Pydantic AI 2.x this is an async context manager; leaving it cancels and drains the run.
    async with agent.run_stream_events(prompt, **kwargs) as events:
        async for event in events:
            outcome.events.append((time.perf_counter(), event))
            if isinstance(event, AgentRunResultEvent):
                outcome.result = event.result
    outcome.finished = time.perf_counter()
    return outcome


def read_log(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


@dataclass
class Rig:
    api: FakeAnthropic
    gov: Governance
    agent: Agent[None, Any]
    log_path: Path
    sent: list[dict[str, Any]]  # requests captured by our audit hook as they left the app
    profile: dict[str, Any]
    extra_models: list[Any] = field(default_factory=list)  # models made by fresh_agent(), closed at the end

    def writes(self) -> list[dict[str, Any]]:
        return [e for e in read_log(self.log_path) if e.get("kind") == "write"]

    def data_queries(self) -> list[dict[str, Any]]:
        return [e for e in read_log(self.log_path) if e.get("kind") == "data"]

    def connects(self) -> list[dict[str, Any]]:
        return [e for e in read_log(self.log_path) if e.get("kind") == "connect"]

    async def run(self, prompt: str | None = None, **kwargs: Any) -> RunOutcome:
        return await stream_run(self.agent, prompt, **kwargs)

    def fresh_agent(self) -> Agent[None, Any]:
        """A new agent and a new MCP process, sharing only the governance state: an app restart."""
        model, settings = build_model(self.profile, base_url_override=self.api.base_url, request_log=self.sent)
        self.extra_models.append(model)
        toolset = real_pbi_toolset(self.log_path) if isinstance(self.gov, PowerBIGovernance) else pbi_toolset(self.log_path)
        return build_agent(model, settings, toolset, self.gov)


@asynccontextmanager
async def rig(tmp_path: Path, *turns: Turn, mode: str = "standard", tier: int = 1, tool_timeout_s: float = 30.0,
              profile: dict[str, Any] | None = None, hooks: bool = True, **agent_kwargs: Any) -> AsyncIterator[Rig]:
    """The invented-shape fake under RigGovernance (checkpoint limit tests)."""
    async with _rig(tmp_path, *turns, mode=mode, tier=tier, tool_timeout_s=tool_timeout_s, profile=profile,
                    hooks=hooks, policy="rig", **agent_kwargs) as current:
        yield current


@asynccontextmanager
async def real_rig(tmp_path: Path, *turns: Turn, mode: str = "standard", tier: int = 1,
                   tool_timeout_s: float = 30.0, profile: dict[str, Any] | None = None,
                   hooks: bool = True, **agent_kwargs: Any) -> AsyncIterator[Rig]:
    """Microsoft's request-shape fake under PowerBIGovernance (T-29 product path)."""
    async with _rig(tmp_path, *turns, mode=mode, tier=tier, tool_timeout_s=tool_timeout_s, profile=profile,
                    hooks=hooks, policy="powerbi", **agent_kwargs) as current:
        yield current


@asynccontextmanager
async def _rig(tmp_path: Path, *turns: Turn, mode: str = "standard", tier: int = 1, tool_timeout_s: float = 30.0,
               profile: dict[str, Any] | None = None, hooks: bool = True, policy: str = "rig",
               **agent_kwargs: Any) -> AsyncIterator[Rig]:
    with FakeAnthropic(*turns) as api:
        if policy == "powerbi":
            gov: Governance = PowerBIGovernance(
                mode=mode, egress_tier=tier, tool_timeout_s=tool_timeout_s,  # type: ignore[arg-type]
                pinned_connection=PINNED_REAL_CONNECTION,
            )
            toolset = real_pbi_toolset(tmp_path / "pbi-actions.jsonl")
        else:
            gov = RigGovernance(mode=mode, egress_tier=tier, tool_timeout_s=tool_timeout_s)  # type: ignore[arg-type]
            toolset = pbi_toolset(tmp_path / "pbi-actions.jsonl")
        log_path = tmp_path / "pbi-actions.jsonl"
        sent: list[dict[str, Any]] = []
        chosen = profile or BASE_PROFILE
        model, settings = build_model(chosen, base_url_override=api.base_url, request_log=sent)
        if hooks:
            agent = build_agent(model, settings, toolset, gov, **agent_kwargs)
        else:  # one test needs the checkpoint without the run-level hooks, to show what the hooks add
            agent = make_agent(model, GovernedToolset(wrapped=toolset, gov=gov), settings, **agent_kwargs)
        current = Rig(api=api, gov=gov, agent=agent, log_path=log_path, sent=sent, profile=chosen)
        try:
            yield current
        finally:
            for used in (model, *current.extra_models):
                await used.client.close()  # release HTTP connections
