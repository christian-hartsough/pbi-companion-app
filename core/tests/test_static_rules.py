"""The structural rules: provider isolation (ADR-0004, ADR-0005 rule 5) and no fallback (ADR-0001).

Static checks read the core's source; the parity test runs the same governance with a model that
is not Claude at all, to show the checkpoint doesn't depend on the Claude adapter.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from pydantic_ai import DeferredToolRequests, DeferredToolResults, ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import FunctionModel

from companion.governance import GovernanceHooks, GovernedToolset
from rig.fake_policy import RigGovernance
from rig.scenario import make_agent, pbi_toolset, read_log

CORE = Path(__file__).resolve().parents[1]
SOURCE = [*sorted((CORE / "companion").rglob("*.py")), *sorted((CORE / "rig").glob("*.py"))]  # what ships, and the rig
PROVIDER_MODULES = ("anthropic", "openai", "pydantic_ai.models.anthropic", "pydantic_ai.models.openai", "pydantic_ai.providers")


def imported(path: Path) -> tuple[set[str], set[str]]:
    """Module paths and imported names in one source file."""
    modules: set[str] = set()
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
            names.update(alias.name for alias in node.names)
    return modules, names


def uses_extra_body(path: Path) -> bool:
    """True if the code passes `extra_body` as a keyword, a dict key, or a settings subscript."""
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.keyword) and node.arg == "extra_body":
            return True
        if isinstance(node, ast.Dict) and any(isinstance(k, ast.Constant) and k.value == "extra_body" for k in node.keys):
            return True
        if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant) and node.slice.value == "extra_body":
            return True
    return False


def test_only_the_endpoint_adapter_imports_a_provider_sdk():
    offenders = set()
    for path in SOURCE:
        modules, _ = imported(path)
        if any(m == p or m.startswith(p + ".") for m in modules for p in PROVIDER_MODULES):
            offenders.add(path.relative_to(CORE).as_posix())
    assert SOURCE and offenders == {"companion/endpoint.py"}  # a non-empty scan: the check isn't blind (rule R-16)


def test_no_fallback_feature_is_used_anywhere():
    for path in [*SOURCE, *Path(__file__).parent.glob("*.py")]:
        modules, names = imported(path)
        assert not {"FallbackModel", "ModelFallback", "RetryOnModelErrors"} & names, path.name
        assert not any("fallback" in m for m in modules), path.name
        # extra_body is the only way Pydantic AI would send Anthropic's server-side `fallbacks`.
        assert not uses_extra_body(path), path.name


@pytest.mark.anyio
async def test_governance_works_unchanged_with_a_non_claude_model(tmp_path):
    # A scripted, provider-neutral model stands in for "the ChatGPT version later" (ADR-0004).
    script = iter([
        ModelResponse(parts=[ToolCallPart("measure_operations",
                                          {"operation": "update", "name": "Total Sales", "expression": "1"},
                                          tool_call_id="call_fn_1")]),
        ModelResponse(parts=[TextPart("Updated.")]),
    ])
    gov = RigGovernance()
    log = tmp_path / "pbi-actions.jsonl"
    agent = make_agent(FunctionModel(lambda messages, info: next(script)),
                       GovernedToolset(wrapped=pbi_toolset(log), gov=gov), hooks=GovernanceHooks(gov=gov))

    first = await agent.run("Change Total Sales")
    assert isinstance(first.output, DeferredToolRequests)
    assert [e for e in read_log(log) if e["kind"] == "write"] == []

    approval = DeferredToolResults(approvals={"call_fn_1": gov.ledger.approve("call_fn_1")})
    second = await agent.run(message_history=first.all_messages(), deferred_tool_results=approval)
    assert second.output == "Updated."
    assert len([e for e in read_log(log) if e["kind"] == "write"]) == 1
