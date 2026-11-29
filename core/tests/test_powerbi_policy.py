"""The governance policy for Microsoft's real MCP server (companion/powerbi/policy.py), checked offline.

The first test reads the real server's own tool list from the probe report (windows/real-mcp-tools.json,
T-15 step 1), so a new server version that adds an operation fails here once the probe is re-run.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from companion.powerbi.policy import (
    APP_ONLY, BLOCKED_CLOUD, BLOCKED_FILES, DATA, READ, TIER_1_TOOLS, TIER_2_TOOLS, UNCLASSIFIED, WRITE,
    PowerBIGovernance, classify,
)

# The probe report is saved evidence from the Windows machine (spikes/pydantic-ai-limits, T-15 step 1).
REPORT = Path(__file__).resolve().parents[2] / "spikes" / "pydantic-ai-limits" / "windows" / "real-mcp-tools.json"
DELIBERATELY_UNCLASSIFIED = {("relationship_operations", "find")}  # semantics not vetted yet


def call(operation: str, **request: object) -> dict[str, object]:
    return {"request": {"operation": operation, **request}}


def test_every_operation_the_real_server_lists_is_classified():
    tools = json.loads(REPORT.read_text(encoding="utf-8"))["modes"]["readwrite"]["tools"]
    checked, unclassified = 0, []
    for tool in tools:
        listed = tool["parameters"]["properties"]["request"]["properties"]["operation"]["description"]
        operations = [op.strip().rstrip(".") for op in listed.split(",") if op.strip()]
        assert len(operations) >= 4, f"couldn't read the operations of {tool['name']}"  # the parser isn't blind
        for op in operations:
            checked += 1
            if classify(tool["name"], call(op)) == UNCLASSIFIED and (tool["name"], op.lower()) not in DELIBERATELY_UNCLASSIFIED:
                unclassified.append(f"{tool['name']}.{op}")
    assert checked > 150, "too few operations read from the report"  # positive control (rule R-16)
    assert unclassified == []
    names = {tool["name"] for tool in tools}
    assert names <= TIER_1_TOOLS | TIER_2_TOOLS | {"transaction_operations"}, "a new tool needs a decision"


def test_operation_classes_match_the_design_doc():
    expected = {
        ("measure_operations", "List"): READ, ("measure_operations", "ExportTMDL"): READ,
        ("connection_operations", "ListLocalInstances"): READ, ("table_operations", "GetSchema"): READ,
        ("dax_query_operations", "Execute"): DATA, ("trace_operations", "Get"): DATA, ("model_operations", "GetStats"): DATA,
        ("measure_operations", "Create"): WRITE, ("perspective_operations", "AddMeasures"): WRITE,
        ("table_operations", "RefreshWithXMLA"): WRITE, ("dax_query_operations", "ClearCache"): WRITE,
        ("database_operations", "ExportToTmdlFolder"): BLOCKED_FILES, ("trace_operations", "ExportJSON"): BLOCKED_FILES,
        ("connection_operations", "ConnectFabric"): BLOCKED_CLOUD, ("database_operations", "DeployToFabric"): BLOCKED_CLOUD,
        ("table_operations", "RefreshWithAPI"): BLOCKED_CLOUD,
        ("connection_operations", "Connect"): APP_ONLY, ("transaction_operations", "Begin"): APP_ONLY,
        ("relationship_operations", "Find"): UNCLASSIFIED, ("measure_operations", "Frobnicate"): UNCLASSIFIED,
    }
    assert {key: classify(key[0], call(key[1])) for key in expected} == expected
    assert classify("measure_operations", call("cReAtE")) == WRITE  # case doesn't matter
    assert classify("measure_operations", {}) == UNCLASSIFIED  # no operation at all


def test_argument_rules_refuse_unsafe_calls():
    gov = PowerBIGovernance(egress_tier=2, pinned_connection="Desktop-1")
    refused = {
        "delete that cascades by default": call("Delete", references=[{"name": "M"}]),
        "delete that asks to cascade": call("Delete", references=[{"name": "M"}], shouldCascadeDelete=True),
        "batch without a transaction": call("Update", options={"useTransaction": False}),
        "batch that continues on error": call("Update", options={"continueOnError": True}),
        "another connection": call("List", connectionName="Other"),
    }
    for label, args in refused.items():
        assert gov.guard("measure_operations", args), label
    allowed = {
        "delete with cascade off": call("Delete", references=[{"name": "M"}], shouldCascadeDelete=False),
        "the app's own connection": call("List", connectionName="desktop-1"),
        "no connection named": call("List"),
    }
    for label, args in allowed.items():
        assert gov.guard("measure_operations", args) is None, label
    assert gov.guard("dax_query_operations", call("Execute", impersonation={"roles": ["Viewer"]}))
    assert gov.guard("dax_query_operations", call("Execute", maxRows=5000))
    assert gov.guard("dax_query_operations", call("Execute", maxRows=1000)) is None
    assert PowerBIGovernance(egress_tier=1).guard("model_operations", call("GetStats"))  # data needs Tier 2
    assert re.search("blocked", gov.guard("database_operations", call("DeployToFabric")) or "")


def test_tool_visibility_by_tier():
    names = TIER_1_TOOLS | TIER_2_TOOLS | {"transaction_operations", "accept_eula", "anything_new"}
    tier_1 = {n for n in names if PowerBIGovernance(egress_tier=1).visible(n)}
    tier_2 = {n for n in names if PowerBIGovernance(egress_tier=2).visible(n)}
    assert tier_1 == TIER_1_TOOLS and len(tier_1) == 17
    assert tier_2 == TIER_1_TOOLS | TIER_2_TOOLS
    assert not {"transaction_operations", "accept_eula", "anything_new"} & tier_2  # never shown to the model
