"""The policy for the rig's invented-shape fake Power BI server (see fake_pbi_mcp.py).

The product's policy for Microsoft's real request shape is `companion.powerbi.policy`, exercised against
`fake_real_mcp.py` (T-29). This one stays for the checkpoint limit suite: a server that is small, fast and
fully under the tests' control, with top-level `operation` arguments.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from companion.governance import Governance

WRITE_OPERATIONS: dict[str, set[str]] = {"measure_operations": {"create", "update", "delete"}}
DATA_TOOLS = {"dax_query_operations"}  # tools whose results are model data (class C2)
ALLOWLIST = {"measure_operations", "dax_query_operations", "connection_operations", "hang_for_test"}


@dataclass
class RigGovernance(Governance):
    """The checkpoint with the fake server's policy: it takes the operation at the top level of its arguments."""

    def visible(self, tool_name: str) -> bool:
        """Deny by default; hide data tools below egress tier 2."""
        if tool_name not in ALLOWLIST:
            return False
        return not (tool_name in DATA_TOOLS and self.egress_tier < 2)

    def operation_of(self, args: dict[str, Any]) -> Any:
        return args.get("operation")

    def is_write(self, tool_name: str, args: dict[str, Any]) -> bool:
        return args.get("operation") in WRITE_OPERATIONS.get(tool_name, set())

    def guard(self, tool_name: str, args: dict[str, Any]) -> str | None:
        if tool_name == "connection_operations" and args.get("operation") == "connect":
            if not str(args.get("target") or "").startswith("localhost:"):
                return "remote connections are blocked in v1; only local Power BI Desktop models"
        return None
