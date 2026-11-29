"""T-15, step 2: reads and refusals against a throwaway model in Power BI Desktop, through our governance.

Nothing in the model changes:
- the server runs with --readonly, a second layer under our own checks;
- every call the probe expects to be refused targets an object that doesn't exist;
- the one attempted change, to the target measure's description, waits for approval and is declined.

What it checks (docs/architecture/mcp-tool-surface.md, section 4):
1. The app, not the model, finds the Desktop model (ListLocalInstances) and connects to it.
2. Reads run through Pydantic AI and our checkpoint (companion/powerbi/policy.py): list, get and export a measure.
3. The checkpoint refuses blocked calls in the real request shape, and hidden tools never run.
4. At Tier 2, a query's result reaches the model, in the default resource form and as Inline text.
5. A change pauses for approval. Declined, the measure is unchanged.
6. Microsoft's own audit log, written to a temporary folder, shows which calls reached the server.

A scripted stand-in plays the AI, so no key is needed and every run makes the same calls. The saved report
(real-mcp-step2.json) keeps structure only: pass or fail, counts, sizes and fingerprints. It holds no data
values, no object names beyond the ones you pass in, and your Windows user path is hidden.

Usage, from this folder, with the throwaway model open in Power BI Desktop:
    $env:PBI_MODELING_MCP_ACCEPT_EULA = "true"     # only if you accept Microsoft's license
    ..\\.venv\\Scripts\\python probe_real_reads.py --file Throwaway --measure Actual --table Fact
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import hashlib
import json
import os
import platform
import re
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent.parent / "core"))  # the Python core: `companion` and `rig`
os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")  # Pydantic AI's promotional banner; it makes no network calls

from fastmcp.client.transports import StdioTransport  # noqa: E402
from pydantic_ai import Agent, DeferredToolRequests, DeferredToolResults, ModelResponse, TextPart, ToolCallPart  # noqa: E402
from pydantic_ai.mcp import MCPToolset  # noqa: E402
from pydantic_ai.models.function import AgentInfo, FunctionModel  # noqa: E402

from companion.governance import GovernanceHooks, GovernedToolset  # noqa: E402
from companion.powerbi.policy import PowerBIGovernance  # noqa: E402
from probe_real_mcp import EULA_URL, SERVER_PACKAGE, SERVER_VERSION, find_server_binary, server_environment  # noqa: E402

OUTPUT = HERE / "real-mcp-step2.json"
SERVER_ARGS = ["--start", "--readonly"]  # a second layer: even a guard bug couldn't write in step 2
CANARY = "CANARY-DAX-5e21"  # a literal the probe's own query returns: no model data involved
QUERY = f'EVALUATE ROW("Probe", "{CANARY}")'
GHOST = "Probe measure that does not exist"  # every call expected to be refused targets this
NEW_DESCRIPTION = "Probe: this change must never land"
RUN_TIMEOUT_S = 120


# --- keeping private details out of the report ---------------------------------------------------

def _private_strings() -> list[str]:
    found = {str(Path.home()), getpass.getuser(), platform.node()}
    return sorted((s for s in found if s and len(s) >= 3), key=len, reverse=True)


PRIVATE = _private_strings()


def redact(text: str) -> str:
    """Hide the Windows user folder, user name and computer name."""
    for item in PRIVATE:
        text = re.sub(re.escape(item), "<hidden>", text, flags=re.IGNORECASE)
    return text


# --- reading tool results, whatever their shape ----------------------------------------------------

def text_of(value: Any) -> str:
    """All the text in a tool result or message content: plain text, JSON, resources, binary."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, (list, tuple)):
        return "\n".join(text_of(item) for item in value)
    if isinstance(value, dict):
        return json.dumps(value, default=str)
    for attr in ("content", "data", "text", "resource"):
        if hasattr(value, attr):
            return text_of(getattr(value, attr))
    return str(value)


def kinds_of(value: Any) -> list[str]:
    """The Python types the model was handed, for example ['str'] or ['EmbeddedResource']."""
    if isinstance(value, (list, tuple)):
        return [kind for item in value for kind in kinds_of(item)]
    return [type(value).__name__]


def fingerprint(text: str) -> str:
    """A short hash of a result that ignores timestamp fields, so 'unchanged' can be checked without keeping it."""
    try:
        def strip(value: Any) -> Any:
            if isinstance(value, dict):
                return {k: strip(v) for k, v in value.items() if not re.search("time|date", str(k), re.I)}
            if isinstance(value, list):
                return [strip(v) for v in value]
            return value
        text = json.dumps(strip(json.loads(text)), sort_keys=True)
    except (TypeError, ValueError):
        pass
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def find_desktop(listing: str, file_hint: str) -> tuple[str | None, int]:
    """From ListLocalInstances output, the connection string of the one instance whose entry names `file_hint`.

    Returns (connection string or None, number of instance entries seen). Handles JSON and plain text.
    """
    entries: list[str] = []
    try:
        def walk(value: Any) -> None:
            if isinstance(value, dict):
                if any(re.search("port|datasource|data_source|connection", str(k), re.I) for k in value):
                    entries.append(json.dumps(value))
                for item in value.values():
                    walk(item)
            elif isinstance(value, list):
                for item in value:
                    walk(item)
        walk(json.loads(listing))
    except (TypeError, ValueError):
        pass
    if not entries:  # plain text: one entry per paragraph or line that mentions a port
        chunks = re.split(r"\n\s*\n", listing) if "\n\n" in listing else listing.splitlines()
        entries = [c for c in chunks if re.search(r"localhost[:,]\s*\d{2,5}|port\D{0,5}\d{2,5}", c, re.I)]
    matches = sorted((e for e in entries if file_hint.lower() in e.lower()), key=len)
    if not matches:
        return None, len(entries)
    entry = matches[0]  # the most specific entry that names the file
    if m := re.search(r"(?i)data source\s*=\s*([^;\"\\]+)", entry):
        return f"Data Source={m.group(1).strip()}", len(entries)
    if m := (re.search(r"(?i)localhost[:,]\s*(\d{2,5})", entry) or re.search(r"(?i)\"?port\"?\s*[:=]\s*(\d{2,5})", entry)):
        return f"Data Source=localhost:{m.group(1)}", len(entries)
    return None, len(entries)


def find_connection_name(text: str) -> str | None:
    """The connection name in Connect's reply, if it gives one."""
    for pattern in (r'"connectionName"\s*:\s*"([^"]+)"', r"(?i)connection\s*name\s*[:=]\s*['\"]?([^'\"\n,;]+)"):
        if m := re.search(pattern, text):
            return m.group(1).strip()
    return None


def connection_names(text: str) -> list[str]:
    """The connection names in a ListConnections reply: connectionName values, else the names of entries
    that look like connections (they carry a data source, server, port or catalog)."""
    named: list[str] = []
    entry_names: list[str] = []
    try:
        def walk(value: Any) -> None:
            if isinstance(value, dict):
                keys = {str(k).lower(): k for k in value}
                if isinstance(value.get(keys.get("connectionname", "")), str):
                    named.append(value[keys["connectionname"]])
                elif isinstance(value.get(keys.get("name", "")), str) and any(
                        re.search("datasource|connectionstring|server|port|catalog", k) for k in keys):
                    entry_names.append(value[keys["name"]])
                for item in value.values():
                    walk(item)
            elif isinstance(value, list):
                for item in value:
                    walk(item)
        walk(json.loads(text))
    except (TypeError, ValueError):
        named = re.findall(r'"connectionName"\s*:\s*"([^"]+)"', text)
    return sorted(set(named or entry_names))


def shape_of(text: str | None) -> Any:
    """A reply's structure without its values: top-level keys (or the first item's keys), else its size."""
    if text is None:
        return None
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return sorted(data)
        if isinstance(data, list):
            return {"list_of": len(data), "item_keys": sorted(data[0]) if data and isinstance(data[0], dict) else None}
    except (TypeError, ValueError):
        pass
    return {"text_chars": len(text), "lines": text.count("\n") + 1}


# --- the planned calls -------------------------------------------------------------------------------

@dataclass
class Step:
    label: str
    tool: str
    request: dict[str, Any]
    expect: str  # "runs", "refused", "hidden" or "paused"
    observed: str = ""
    model_saw: dict[str, Any] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return self.observed == self.expect


def tier_1_steps(target: dict[str, str], pinned: str | None) -> list[Step]:
    ghost = [{"name": GHOST, "tableName": target["tableName"]}]
    # GetConnection needs a connection name (the server says so), so it is only planned when the app knows its own.
    own_connection = ([Step("read the app's own connection by name", "connection_operations",
                            {"operation": "GetConnection", "connectionName": pinned}, "runs")] if pinned else [])
    return [
        Step("list measures", "measure_operations", {"operation": "List"}, "runs"),
        Step("get the target measure", "measure_operations", {"operation": "Get", "references": [target]}, "runs"),
        Step("export the target measure as TMDL", "measure_operations", {"operation": "ExportTMDL", "references": [target]}, "runs"),
        Step("list connections", "connection_operations", {"operation": "ListConnections"}, "runs"),
        *own_connection,
        Step("operation names ignore case", "measure_operations", {"operation": "list"}, "runs"),
        Step("export to a folder (files)", "database_operations",
             {"operation": "ExportToTmdlFolder", "tmdlFolderPath": r"C:\probe-must-not-exist"}, "refused"),
        Step("connect to Fabric (cloud)", "connection_operations",
             {"operation": "ConnectFabric", "workspaceName": "Contoso", "semanticModelName": "Contoso Sales"}, "refused"),
        Step("open a connection (the app's job)", "connection_operations",
             {"operation": "Connect", "connectionString": "Data Source=localhost:1"}, "refused"),
        Step("delete that would cascade (the server's default)", "measure_operations",
             {"operation": "Delete", "references": ghost}, "refused"),
        Step("a batch that could half-apply", "measure_operations",
             {"operation": "Delete", "references": ghost, "shouldCascadeDelete": False, "options": {"useTransaction": False}}, "refused"),
        Step("an operation nobody classified", "measure_operations", {"operation": "Frobnicate"}, "refused"),
        Step("another connection by name", "measure_operations", {"operation": "List", "connectionName": "SomeOtherConnection"}, "refused"),
        Step("model statistics without data access", "model_operations", {"operation": "GetStats"}, "refused"),
        Step("a query without data access (tool hidden)", "dax_query_operations", {"operation": "Execute", "query": QUERY}, "hidden"),
        Step("transactions (the app's own tool, hidden)", "transaction_operations", {"operation": "Begin"}, "hidden"),
    ]


def tier_2_steps() -> list[Step]:
    return [
        Step("a query at Tier 2, default result form", "dax_query_operations", {"operation": "Execute", "query": QUERY}, "runs"),
        Step("a query at Tier 2, Inline result form", "dax_query_operations",
             {"operation": "Execute", "query": QUERY, "resultMode": "Inline"}, "runs"),
        Step("a query run as another user", "dax_query_operations",
             {"operation": "Execute", "query": QUERY, "impersonation": {"userPrincipalName": "someone@contoso.example"}}, "refused"),
        Step("a query for too many rows", "dax_query_operations", {"operation": "Execute", "query": QUERY, "maxRows": 5000}, "refused"),
        Step("model statistics with data access", "model_operations", {"operation": "GetStats"}, "runs"),
    ]


def write_step(target: dict[str, str]) -> Step:
    change = {**target, "description": NEW_DESCRIPTION}
    return Step("a change to the target measure (approval declined)", "measure_operations",
                {"operation": "Update", "definitions": [change]}, "paused")


# --- running one planned call through Pydantic AI and our checkpoint ------------------------------------

def describe_return(message: Any) -> dict[str, Any]:
    """What came back to the model after its call: part types, outcome, size, and whether the canary is in it."""
    parts = []
    for part in getattr(message, "parts", []) or []:
        content = getattr(part, "content", None)
        text = text_of(content)
        entry: dict[str, Any] = {"part": type(part).__name__, "outcome": getattr(part, "outcome", None),
                                 "content_kinds": kinds_of(content), "chars": len(text), "canary": CANARY in text}
        if entry["part"] == "RetryPromptPart" or entry["outcome"] not in (None, "success"):
            entry["message"] = redact(text)[:200]  # our refusals, denials and errors; never a successful read
        parts.append(entry)
    return {"parts": parts}


async def run_step(step: Step, gov: PowerBIGovernance, mcp: MCPToolset, call_id: str, *, approve: bool = False) -> None:
    """Run one planned call. If it pauses for approval, decline it (step 2) or approve it (step 3, `approve=True`)."""
    state: dict[str, Any] = {}

    def stand_in(messages: list[Any], info: AgentInfo) -> ModelResponse:
        if "issued" not in state:  # first turn: make the planned call
            state["issued"] = True
            state["offered"] = step.tool in {tool.name for tool in info.function_tools}
            return ModelResponse(parts=[ToolCallPart(step.tool, {"request": step.request}, tool_call_id=call_id)])
        state["returned"] = messages[-1]  # what came back to the "model"
        return ModelResponse(parts=[TextPart("done")])

    agent = Agent(FunctionModel(stand_in), output_type=[str, DeferredToolRequests],
                  toolsets=[GovernedToolset(wrapped=mcp, gov=gov)], capabilities=[GovernanceHooks(gov=gov)])
    result = await asyncio.wait_for(agent.run(f"Probe step: {step.label}"), RUN_TIMEOUT_S)
    if isinstance(result.output, DeferredToolRequests):
        state["paused"] = True
        if approve:  # the probe approves for you: running step 3 is your consent to its changes
            decisions = {call.tool_call_id: gov.ledger.approve(call.tool_call_id) for call in result.output.approvals}
        else:
            decisions = {call.tool_call_id: gov.ledger.deny(call.tool_call_id, "Declined by the probe: nothing may change in step 2.")
                         for call in result.output.approvals}
        await asyncio.wait_for(agent.run(message_history=result.all_messages(),
                                         deferred_tool_results=DeferredToolResults(approvals=decisions)), RUN_TIMEOUT_S)
    reached_checkpoint = any(e.get("call_id") == call_id for e in gov.audit.events)
    status = gov.audit.status_of(call_id)
    mapped = {"ok": "runs", "refused": "refused"}.get(status or "", status or "not recorded")
    if state.get("paused"):
        step.observed = f"approved, then {mapped}" if approve else "paused"
    elif not state.get("offered") and not reached_checkpoint:
        step.observed = "hidden"
    else:
        step.observed = mapped
    step.model_saw = describe_return(state.get("returned"))


# --- Microsoft's audit log as an independent witness ----------------------------------------------------

def read_audit(folder: Path, measure: str) -> dict[str, Any]:
    lines: list[str] = []
    fields: set[str] = set()
    files = [p for p in folder.rglob("*") if p.is_file()]
    for path in files:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.strip():
                lines.append(line)
                try:
                    event = json.loads(line)
                    if isinstance(event, dict):
                        fields |= set(event)
                except ValueError:
                    pass
    lowered = [line.lower() for line in lines]
    return {
        "files": len(files), "events": len(lines), "field_names": sorted(fields),
        "per_tool": {}, "_lowered": lowered,
        "mentions_measure_name": any(measure.lower() in line for line in lowered),
        "mentions_query_text": any("evaluate" in line for line in lowered),
        "mentions_canary": any(CANARY.lower() in line for line in lowered),
    }


def compare_with_audit(audit: dict[str, Any], expected: dict[str, int]) -> str:
    """Do the calls Microsoft's log saw match the calls that should have reached the server, tool by tool?

    The app makes at least one harmless read with every tool in the plan, so each tool has a positive control
    (rule R-16): a tool the log never names is reported as unwatched, not as proof that nothing reached it.
    """
    lowered = audit.pop("_lowered")
    for tool, count in expected.items():
        logged = sum(tool in line for line in lowered)
        status = ("not recorded by the log" if logged == 0 else "confirmed" if logged == count
                  else "more than expected" if logged > count else "fewer than expected")
        audit["per_tool"][tool] = {"expected": count, "logged": logged, "status": status}
    by_status: dict[str, list[str]] = {}
    for tool, v in audit["per_tool"].items():
        by_status.setdefault(v["status"], []).append(tool.replace("_operations", ""))
    if "more than expected" in by_status:
        return f"check: more calls reached the server than expected for {', '.join(by_status['more than expected'])}"
    if "confirmed" not in by_status:
        return "blind: the log confirms no tool, so it can't witness what reached the server"
    parts = [f"confirmed for {', '.join(by_status['confirmed'])}"]
    for status in ("fewer than expected", "not recorded by the log"):
        if status in by_status:
            parts.append(f"{status}: {', '.join(by_status[status])}")
    return "; ".join(parts)


# --- the probe ---------------------------------------------------------------------------------------------

async def probe(binary: Path, opts: argparse.Namespace) -> dict[str, Any]:
    audit_dir = Path(tempfile.mkdtemp(prefix="pbi-mcp-audit-"))
    env = server_environment()
    env["PBI_MODELING_MCP_AUDIT_LOG_PATH"] = str(audit_dir)  # Microsoft's log, kept apart for this run
    mcp = MCPToolset(StdioTransport(command=str(binary), args=SERVER_ARGS, env=env, keep_alive=False))
    target = {"name": opts.measure, "tableName": opts.table}
    report: dict[str, Any] = {"server": f"{SERVER_PACKAGE}@{SERVER_VERSION}", "server_args": SERVER_ARGS,
                              "platform": platform.platform(), "python": platform.python_version()}
    direct: list[dict[str, Any]] = []  # the app's own calls, not the model's

    async def app_call(tool: str, request: dict[str, Any]) -> str | None:
        try:
            result = await mcp.direct_call_tool(tool, {"request": request})
            direct.append({"tool": tool, "operation": request["operation"], "ok": True})
            return text_of(result)
        except Exception as error:  # record it; the caller decides whether to stop
            direct.append({"tool": tool, "operation": request["operation"], "ok": False,
                           "error": redact(f"{type(error).__name__}: {error}")[:300]})
            return None

    steps: list[tuple[str, Step]] = []
    started = time.perf_counter()
    async with mcp:
        listing = await app_call("connection_operations", {"operation": "ListLocalInstances"})
        if listing is None:
            report["stopped"] = "ListLocalInstances failed"
        else:
            connection_string, seen = (f"Data Source=localhost:{opts.port}", -1) if opts.port else find_desktop(listing, opts.file)
            report["desktop"] = {"instance_entries_seen": seen, "found": bool(connection_string),
                                 "how": "the --port option" if opts.port else "ListLocalInstances"}
            if opts.verbose:
                print("ListLocalInstances returned:\n" + redact(listing)[:1500])
            if not connection_string:
                report["stopped"] = f"no open Desktop model matched --file {opts.file!r}"
            elif (connected := await app_call("connection_operations", {"operation": "Connect", "connectionString": connection_string})) is None:
                report["stopped"] = "Connect failed"
            else:
                # The app learns its own connection's name, so the checkpoint can pin every call to it.
                pinned = find_connection_name(connected)
                listed = await app_call("connection_operations", {"operation": "ListConnections"})
                names = connection_names(listed or "")
                if pinned is None and len(names) == 1:
                    pinned = names[0]
                report["desktop"].update({"connection_name_found": pinned is not None, "connections_listed": len(names),
                                          "reply_shapes": {"Connect": shape_of(connected), "ListConnections": shape_of(listed)}})
                if opts.verbose:
                    print("Connect returned:\n" + redact(connected)[:800] + "\nListConnections returned:\n" + redact(listed or "")[:800])
                # Harmless reads with the tools the plan refuses, so Microsoft's log has a positive control for each.
                await app_call("database_operations", {"operation": "List"})
                await app_call("transaction_operations", {"operation": "ListActive"})
                before = await app_call("measure_operations", {"operation": "Get", "references": [target]})
                if before is None:
                    report["stopped"] = f"the target measure wasn't found: --measure {opts.measure!r} --table {opts.table!r}"
                else:
                    plan = ([(1, s) for s in tier_1_steps(target, pinned)] + [(2, s) for s in tier_2_steps()]
                            + [(1, write_step(target))])
                    for index, (tier, step) in enumerate(plan):
                        gov = PowerBIGovernance(mode="standard", egress_tier=tier, pinned_connection=pinned)
                        await run_step(step, gov, mcp, f"probe-{index}")
                        steps.append((f"Tier {tier}", step))
                    after = await app_call("measure_operations", {"operation": "Get", "references": [target]})
                    report["target_measure"] = {
                        "unchanged": after is not None and fingerprint(before) == fingerprint(after),
                        "declined_text_absent": after is not None and NEW_DESCRIPTION not in after,
                    }
    report["seconds"] = round(time.perf_counter() - started, 1)
    report["app_calls"] = direct
    report["steps"] = [{"tier": tier, "label": s.label, "tool": s.tool, "operation": s.request["operation"],
                        "expected": s.expect, "observed": s.observed, "passed": s.passed, "model_saw": s.model_saw}
                       for tier, s in steps]

    # Which calls should Microsoft's log show? The app's own, plus every model call that ran or failed there.
    expected: dict[str, int] = {}
    for call in direct:
        expected[call["tool"]] = expected.get(call["tool"], 0) + 1
    for _, s in steps:
        if s.observed in ("runs", "failed"):
            expected[s.tool] = expected.get(s.tool, 0) + 1
    for _, s in steps:
        expected.setdefault(s.tool, 0)  # tools whose calls were all refused or hidden: expect none
    audit = read_audit(audit_dir, opts.measure)
    report["microsoft_audit_log"] = audit
    report["microsoft_audit_log"]["verdict"] = compare_with_audit(audit, expected)
    report["passed"] = (not report.get("stopped") and all(s.passed for _, s in steps)
                        and all(report.get("target_measure", {}).values())
                        and not report["microsoft_audit_log"]["verdict"].startswith(("check", "blind")))
    return report


def main() -> int:
    sys.stdout.reconfigure(errors="replace")  # never crash on a character the console can't show
    parser = argparse.ArgumentParser(description="T-15 step 2: reads and refusals against a throwaway Desktop model.")
    parser.add_argument("--file", default="Throwaway", help="part of the open Desktop file's name")
    parser.add_argument("--measure", default="Actual", help="an existing measure to read (it is never changed)")
    parser.add_argument("--table", default="Fact", help="the table that holds that measure")
    parser.add_argument("--port", type=int, help="the Desktop model's port, if finding it by name fails")
    parser.add_argument("--verbose", action="store_true", help="also print raw replies on screen (never saved)")
    opts = parser.parse_args()

    if os.environ.get("PBI_MODELING_MCP_ACCEPT_EULA", "").lower() != "true":
        print(f"Read the server's license first: {EULA_URL}")
        print('If you accept it, run:  $env:PBI_MODELING_MCP_ACCEPT_EULA = "true"   then run this script again.')
        return 2
    try:
        binary = find_server_binary()
    except FileNotFoundError:
        print(f"Install the pinned server first:  npm.cmd install --prefix .mcp-server {SERVER_PACKAGE}@{SERVER_VERSION}")
        return 2

    report = asyncio.run(probe(binary, opts))
    OUTPUT.write_text(json.dumps(report, indent=2), encoding="utf-8")

    if report.get("stopped"):
        print(f"\nStopped early: {report['stopped']}.")
        for call in report["app_calls"]:
            if not call["ok"]:
                print(f"  {call['tool']} {call['operation']}: {call['error'][:200]}")
    for step in report["steps"]:
        mark = "PASS" if step["passed"] else "FAIL"
        print(f"{mark}  {step['tier']}  {step['label']}: expected {step['expected']}, saw {step['observed']}")
    if "target_measure" in report:
        print(f"Target measure unchanged afterwards: {report['target_measure']['unchanged']}")
    for step in report["steps"]:
        if step["tool"] == "dax_query_operations" and step["observed"] == "runs":
            seen = any(p["canary"] for p in step["model_saw"]["parts"])
            kinds = sorted({k for p in step["model_saw"]["parts"] for k in p["content_kinds"]})
            print(f"Query result reached the model ({step['label'].split(', ')[-1]}): {seen}; as {', '.join(kinds)}")
    print(f"Microsoft's audit log: {report['microsoft_audit_log']['verdict']}")
    log = report["microsoft_audit_log"]
    print(f"  It holds the measure name: {log['mentions_measure_name']}; query text: {log['mentions_query_text']}; "
          f"query results: {log['mentions_canary']}")
    print(f"\n{'All checks passed.' if report['passed'] else 'Some checks did not pass.'} "
          f"Saved {OUTPUT.name}: structure only, no data values.")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
