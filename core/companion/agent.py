"""The agent: one model, one governed toolset, and the hooks that stop what the checkpoint can't see.

This is where the model layer is wired (ADR-0005). The app and the test rig both build their agent here, so the
code the tests exercise is the code that ships.
"""

from __future__ import annotations

from typing import Any

from pydantic_ai import Agent, DeferredToolRequests

from .governance import Governance, GovernanceHooks, GovernedToolset

# A placeholder: the real instructions (modes, what the model may not do, how to ask for approval) come later.
INSTRUCTIONS = "You edit a Power BI semantic model using the tools provided."


def make_agent(model: Any, toolset: Any, settings: Any = None, *, hooks: Any = None, **kwargs: Any) -> Agent[None, Any]:
    """One agent, one model, one toolset. Output is text, or a pause for approval."""
    return Agent(model, output_type=[str, DeferredToolRequests], toolsets=[toolset], model_settings=settings,
                 capabilities=[hooks] if hooks is not None else None, instructions=INSTRUCTIONS, **kwargs)


def build_agent(model: Any, settings: Any, mcp_toolset: Any, gov: Governance, **kwargs: Any) -> Agent[None, Any]:
    """The governed agent: every tool call from `mcp_toolset` passes the checkpoint, and the hooks are on."""
    return make_agent(model, GovernedToolset(wrapped=mcp_toolset, gov=gov), settings,
                      hooks=GovernanceHooks(gov=gov), **kwargs)
