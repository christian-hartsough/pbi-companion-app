"""Governance policy for Microsoft's Power BI Modeling MCP server, version 1.0.1.

The classes come from docs/architecture/mcp-tool-surface.md, section 3, drawn from the read-only probe of
the real server (workboard T-15). Each of its tools takes one `request` object whose `operation` is free
text, so this module classifies every operation itself, by tool and name, compared without regard to case.
Anything it doesn't list is refused. Like the checkpoint, it imports nothing provider-specific (ADR-0004).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from companion.governance import Governance

# Tools the model may see. dax_query, trace and security_role only at Tier 2 (brief §8.2). Everything
# else, including transaction_operations (the app's own) and accept_eula (a person's), is never shown.
TIER_1_TOOLS = {
    "calculation_group_operations", "calendar_operations", "column_operations", "connection_operations",
    "culture_operations", "database_operations", "function_operations", "measure_operations", "model_operations",
    "named_expression_operations", "object_translation_operations", "partition_operations",
    "perspective_operations", "query_group_operations", "relationship_operations", "table_operations",
    "user_hierarchy_operations",
}
TIER_2_TOOLS = {"dax_query_operations", "trace_operations", "security_role_operations"}

READ, DATA, WRITE = "read", "data", "write"
BLOCKED_FILES, BLOCKED_CLOUD, APP_ONLY, UNCLASSIFIED = "blocked_files", "blocked_cloud", "app_only", "unclassified"

# Operations, lower-cased. Generic names apply to every tool; the tool-specific sets add to them.
_GENERIC = {
    READ: {"help", "get", "list", "exporttmdl", "exporttmsl"},
    WRITE: {"create", "update", "delete", "rename", "move"},
    BLOCKED_CLOUD: {"refreshwithapi", "checkstatusofrefreshwithapi", "cancelrefreshwithapi"},
}
_SPECIFIC: dict[str, dict[str, set[str]]] = {
    "connection_operations": {
        READ: {"getconnection", "listconnections", "listlocalinstances"},
        APP_ONLY: {"connect", "disconnect"},  # the app picks the model; the AI can't retarget (decision log row 28)
        BLOCKED_FILES: {"connectfolder", "connectbimfile"},
        BLOCKED_CLOUD: {"connectfabric"},
    },
    "database_operations": {
        BLOCKED_FILES: {"importfromtmdlfolder", "exporttotmdlfolder", "importfrombimfile", "exporttobimfile"},
        BLOCKED_CLOUD: {"deploytofabric"},
    },
    "dax_query_operations": {DATA: {"execute", "validate"}, WRITE: {"clearcache"}},
    "trace_operations": {
        DATA: {"start", "stop", "pause", "resume", "clear", "get", "list", "report", "fetch"},
        BLOCKED_FILES: {"exportjson"},
    },
    "model_operations": {DATA: {"getstats"}, WRITE: {"refreshwithxmla"}},  # GetStats is data until vetted
    "table_operations": {READ: {"getschema"}, WRITE: {"createfieldparameter", "markasdatetable", "refreshwithxmla"}},
    "partition_operations": {WRITE: {"refreshwithxmla"}},
    "named_expression_operations": {WRITE: {"createparameter", "updateparameter"}},
    "relationship_operations": {WRITE: {"activate", "deactivate"}},  # Find stays unclassified until vetted
    "perspective_operations": {
        READ: {"listtables", "gettables", "listcolumns", "getcolumns", "listmeasures", "getmeasures",
               "listhierarchies", "gethierarchies"},
        WRITE: {"addtables", "updatetables", "removetables", "addcolumns", "removecolumns", "addmeasures",
                "removemeasures", "addhierarchies", "removehierarchies"},
    },
    "user_hierarchy_operations": {
        READ: {"getcolumns"},
        WRITE: {"addlevels", "removelevels", "updatelevels", "renamelevels", "reorderlevels"},
    },
    "calculation_group_operations": {
        READ: {"getgroup", "listgroups", "getitems", "listitems"},
        WRITE: {"creategroup", "updategroup", "deletegroup", "renamegroup", "createitems", "updateitems",
                "deleteitems", "renameitems", "reorderitems"},
    },
    "security_role_operations": {
        READ: {"getpermissions", "listpermissions", "geteffectivepermissions"},
        WRITE: {"createpermissions", "updatepermissions", "deletepermissions"},
    },
    "culture_operations": {READ: {"getvalidnames", "getvaliddetails", "getdetailsbyname", "getdetailsbylcid"}},
    "calendar_operations": {
        READ: {"getcolumngroups", "listcolumngroups"},
        WRITE: {"createcolumngroups", "updatecolumngroups", "deletecolumngroups"},
    },
}
# The tool-specific class wins over the generic one (trace Get and List return captured events: data).
_ORDER = (APP_ONLY, BLOCKED_FILES, BLOCKED_CLOUD, DATA, WRITE, READ)

REASONS = {
    BLOCKED_FILES: "file import and export through the server is blocked; the app manages project files",
    BLOCKED_CLOUD: "cloud and Fabric operations are blocked in v1; only the local Power BI Desktop model",
    APP_ONLY: "the app manages connections and transactions; work with the model it connected to",
    UNCLASSIFIED: "this operation isn't classified by policy yet, so it is refused",
}

MAX_ROWS = 1000  # the server's own default; the product's cap is still open (brief §4.2)


def operation_of(args: dict[str, Any]) -> str:
    """The operation, lower-cased, from the real server's `request` object ('' if missing)."""
    request = args.get("request") if isinstance(args.get("request"), dict) else {}
    return str(request.get("operation") or "").strip().lower()


def classify(tool: str, args: dict[str, Any]) -> str:
    """The class of one call: read, data, write, app_only, blocked_files, blocked_cloud or unclassified."""
    if tool in {"transaction_operations"}:
        return APP_ONLY
    operation = operation_of(args)
    specific = _SPECIFIC.get(tool, {})
    for cls in _ORDER:
        if operation in specific.get(cls, set()):
            return cls
    for cls in _ORDER:
        if operation in _GENERIC.get(cls, set()):
            return cls
    return UNCLASSIFIED


@dataclass
class PowerBIGovernance(Governance):
    """The checkpoint with Microsoft's server's policy. `pinned_connection` is the connection the app opened."""

    pinned_connection: str | None = None

    def operation_of(self, args: dict[str, Any]) -> Any:
        return operation_of(args) or None

    def visible(self, tool_name: str) -> bool:
        return tool_name in TIER_1_TOOLS or (tool_name in TIER_2_TOOLS and self.egress_tier >= 2)

    def is_write(self, tool_name: str, args: dict[str, Any]) -> bool:
        return classify(tool_name, args) == WRITE

    def guard(self, tool_name: str, args: dict[str, Any]) -> str | None:
        cls = classify(tool_name, args)
        if cls in REASONS:
            return REASONS[cls]
        if cls == DATA and self.egress_tier < 2:
            return "this returns model data, which policy allows only with data access (Tier 2)"
        request = args.get("request") if isinstance(args.get("request"), dict) else {}
        named = request.get("connectionName")
        if named and (self.pinned_connection is None or str(named).lower() != self.pinned_connection.lower()):
            return "only the connection the app opened can be used; leave connectionName out"
        if request.get("impersonation"):
            return "running a query as another user or role is blocked"
        if operation_of(args) == "delete" and request.get("shouldCascadeDelete") is not False:
            # The server's default is true: a plain Delete also removes every dependent object.
            return "deletes must set shouldCascadeDelete to false, so dependent objects are never removed silently"
        options = request.get("options") if isinstance(request.get("options"), dict) else {}
        if options.get("useTransaction") is False or options.get("continueOnError") is True:
            return "a batch must apply all or nothing: useTransaction stays on and continueOnError off"
        if cls == DATA and (request.get("maxRows") or 0) > MAX_ROWS:
            return f"ask for at most {MAX_ROWS} rows"
        return None
