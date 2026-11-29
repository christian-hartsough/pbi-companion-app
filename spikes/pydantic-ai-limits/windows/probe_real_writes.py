"""T-15, step 3: governed writes against a throwaway model in Power BI Desktop.

Run it only on a throwaway model. It makes real changes, and undoes them:
- it creates a probe measure, edits its description and deletes it, each after an approval;
- it sends a two-item batch whose second item is bad, to check that nothing from it applies;
- it tries an approved change on a server started with --readonly.
The measure you name with --measure is only read: it is fingerprinted at the start and checked at the end.

Changes go into Desktop's in-memory model. They reach your PBIP files only if you save in Desktop, so if
anything is left over, close Desktop without saving.

What it finds out (docs/architecture/mcp-tool-surface.md, section 5):
1. An approved write lands, and an approved delete removes it again.
2. What a write returns under --readonly.
3. Whether the server asks its own "are you sure?" (an MCP elicitation) before writing: with and without
   --skip-confirmation, with a client that can answer and one that can't, and again in a later session.
4. Whether an Update that names only the description keeps the other fields.
5. Whether a batch with one bad item applies nothing.
6. Whether Microsoft's audit log holds object names once writes happen.

A scripted stand-in plays the AI, and the probe approves each change for you: running it is your consent to
these changes. The report (real-mcp-step3.json) keeps structure only, as in step 2.

Usage, from this folder, with the throwaway model open in Power BI Desktop:
    $env:PBI_MODELING_MCP_ACCEPT_EULA = "true"     # only if you accept Microsoft's license
    ..\\.venv\\Scripts\\python probe_real_writes.py --file Throwaway --measure Actual --table Fact
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import platform
import re
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent.parent / "core"))  # the Python core: `companion` and `rig`
os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")

from fastmcp.client.elicitation import ElicitResult  # noqa: E402
from fastmcp.client.transports import StdioTransport  # noqa: E402
from pydantic_ai.mcp import MCPToolset  # noqa: E402

from companion.powerbi.policy import PowerBIGovernance  # noqa: E402
from probe_real_mcp import EULA_URL, SERVER_PACKAGE, SERVER_VERSION, find_server_binary, server_environment  # noqa: E402
from probe_real_reads import (  # noqa: E402
    Step, connection_names, find_connection_name, find_desktop, fingerprint, redact, run_step, text_of,
)

OUTPUT = HERE / "real-mcp-step3.json"
COPY = "Actual (probe copy)"
BATCH_GOOD = "Probe batch item 1"
BATCH_BAD = "Probe batch item 2"
GHOST_TABLE = "Probe table that does not exist"  # makes the batch's second item fail
CREATED_NOTE = "Created by the T-15 probe and deleted again before it finishes"
UPDATED_NOTE = "Edited by the T-15 probe"
PROBE_NAMES = (COPY, BATCH_GOOD, BATCH_BAD)
DEFAULT_EXPRESSION = 'CALCULATE ( [Amount], Scenario[ScenarioDescription] = "Actual" )'

# Each session is a fresh server process: (name, server arguments, can the client answer the server's questions?)
SESSIONS = [
    ("readonly", ["--start", "--readonly"], False),
    ("read-write, client can't answer", ["--start"], False),
    ("read-write, client answers", ["--start"], True),
    ("read-write with --skip-confirmation", ["--start", "--skip-confirmation"], True),
    ("read-write again", ["--start"], True),  # does the server ask again, or did it remember an earlier answer?
]
EXTRAS_SESSION = "read-write, client answers"  # where the description edit and the bad batch run


def answering(prompts: list[dict[str, Any]], context: dict[str, str]) -> Any:
    """An elicitation handler: record what the server asks, then accept with the most affirmative answer."""
    async def handler(message: str, response_type: Any, params: Any, request_context: Any) -> Any:
        schema = getattr(params, "requested_schema", None) or {}
        fields = schema.get("properties") or {}
        prompts.append({"during": context.get("step", ""), "message": redact(str(message))[:300],
                        "fields": {key: {"type": spec.get("type"), "options": spec.get("enum")} for key, spec in fields.items()}})
        content: dict[str, Any] = {}
        for key, spec in fields.items():
            if spec.get("enum"):
                yes = [o for o in spec["enum"] if re.search(r"yes|accept|confirm|ok|proceed|apply|continue", str(o), re.I)]
                content[key] = (yes or spec["enum"])[0]
            elif spec.get("type") == "boolean":
                content[key] = True
            elif spec.get("type") in ("integer", "number"):
                content[key] = 1
            else:
                content[key] = "yes"
        return ElicitResult(action="accept", content=content or None)
    return handler


def field_values(text: str | None, key: str) -> list[str]:
    """Every string value stored under `key` (any case) in a JSON reply."""
    found: list[str] = []
    try:
        def walk(value: Any) -> None:
            if isinstance(value, dict):
                for k, v in value.items():
                    if str(k).lower() == key.lower() and isinstance(v, str):
                        found.append(v)
                    walk(v)
            elif isinstance(value, list):
                for item in value:
                    walk(item)
        walk(json.loads(text or ""))
    except (TypeError, ValueError):
        pass
    return found


def squash(text: str) -> str:
    return re.sub(r"\s+", "", text)


async def run_session(name: str, args: list[str], answers: bool, binary: Path, env: dict[str, str],
                      opts: argparse.Namespace, shared: dict[str, Any]) -> dict[str, Any]:
    prompts: list[dict[str, Any]] = []
    context: dict[str, str] = {}
    mcp = MCPToolset(StdioTransport(command=str(binary), args=args, env=env, keep_alive=False),
                     elicitation_handler=answering(prompts, context) if answers else None)
    session: dict[str, Any] = {"name": name, "server_args": args, "client_answers_questions": answers,
                               "steps": [], "checks": {}, "findings": {}, "app_errors": []}

    async def app(tool: str, request: dict[str, Any]) -> str | None:
        try:
            return text_of(await mcp.direct_call_tool(tool, {"request": request}))
        except Exception as error:
            session["app_errors"].append(redact(f"{tool} {request['operation']}: {type(error).__name__}: {error}")[:300])
            return None

    async def get_quiet(measure: str) -> str | None:  # an absence check: "not found" is the expected answer
        try:
            reply = await mcp.direct_call_tool("measure_operations", {"request": {
                "operation": "Get", "references": [{"name": measure, "tableName": opts.table}]}})
            return text_of(reply)
        except Exception:
            return None

    async with mcp:
        # The MCP version decides how a server can ask the client a question: before 2026-07-28 it sends a
        # request over the same connection; from 2026-07-28 that back-channel is gone.
        session["protocol_version"] = getattr(getattr(mcp, "client", None), "protocol_version", None)
        listing = await app("connection_operations", {"operation": "ListLocalInstances"})
        connection = f"Data Source=localhost:{opts.port}" if opts.port else find_desktop(listing or "", opts.file)[0]
        connected = await app("connection_operations", {"operation": "Connect", "connectionString": connection}) if connection else None
        if connected is None:
            session["stopped"] = "couldn't find or connect to the Desktop model"
            return session
        pinned = find_connection_name(connected)
        if pinned is None:
            names = connection_names(await app("connection_operations", {"operation": "ListConnections"}) or "")
            pinned = names[0] if len(names) == 1 else None

        if "target_before" not in shared:  # the first session fingerprints the measure that must not change
            before = await app("measure_operations", {"operation": "Get", "references": [{"name": opts.measure, "tableName": opts.table}]})
            if before is None:
                session["stopped"] = f"the measure to protect wasn't found: --measure {opts.measure!r} --table {opts.table!r}"
                return session
            shared["target_before"] = fingerprint(before)

        async def governed(label: str, request: dict[str, Any], expect: str | None) -> Step:
            """One call from the stand-in model, through our checkpoint, approved by the probe."""
            step = Step(label, "measure_operations", request, expect or "")
            context["step"] = label
            gov = PowerBIGovernance(mode="standard", egress_tier=1, pinned_connection=pinned)
            await run_step(step, gov, mcp, f"s{len(shared['sessions'])}-{len(session['steps'])}", approve=True)
            context["step"] = ""
            session["steps"].append({"label": label, "operation": request["operation"], "expected": expect,
                                     "observed": step.observed, "passed": None if expect is None else step.passed,
                                     "model_saw": step.model_saw})
            return step

        table = opts.table
        create = {"operation": "Create", "definitions": [
            {"name": COPY, "tableName": table, "expression": opts.expression, "description": CREATED_NOTE}]}
        delete = {"operation": "Delete", "references": [{"name": COPY, "tableName": table}], "shouldCascadeDelete": False}

        if "--readonly" in args:
            await governed("an approved change, on a read-only server", create, "approved, then failed")
            session["checks"]["nothing was created"] = await get_quiet(COPY) is None
        else:
            if await get_quiet(COPY) is not None:  # left over from an interrupted run: remove it first
                await app("measure_operations", delete)
                session["findings"]["removed a leftover probe measure first"] = True
            # A client that can't answer the server's questions: what happens is the finding, not a pass or fail.
            await governed("create the probe measure (approved)", create, "approved, then runs" if answers else None)
            exists = await get_quiet(COPY) is not None
            session["findings"]["the probe measure exists after the approved create"] = exists
            if answers:
                session["checks"]["the approved create landed"] = exists
            if exists and name == EXTRAS_SESSION:
                update = {"operation": "Update", "definitions": [{"name": COPY, "tableName": table, "description": UPDATED_NOTE}]}
                await governed("edit only its description (approved)", update, "approved, then runs")
                after = await get_quiet(COPY)
                session["checks"]["the description changed"] = UPDATED_NOTE in field_values(after, "description")
                expressions = field_values(after, "expression")
                session["findings"]["an Update naming only the description kept the expression"] = (
                    any(squash(e) == squash(opts.expression) for e in expressions) if expressions else None)
                batch = {"operation": "Create", "definitions": [
                    {"name": BATCH_GOOD, "tableName": table, "expression": "1"},
                    {"name": BATCH_BAD, "tableName": GHOST_TABLE, "expression": "1"}]}
                await governed("a two-item batch whose second item is bad (approved)", batch, "approved, then failed")
                session["checks"]["nothing from the bad batch applied"] = (
                    await get_quiet(BATCH_GOOD) is None and await get_quiet(BATCH_BAD) is None)
            if exists:
                await governed("delete the probe measure (approved)", delete, "approved, then runs" if answers else None)
            left = [n for n in PROBE_NAMES if await get_quiet(n) is not None]
            for leftover in left:  # never leave probe objects behind
                await app("measure_operations", {"operation": "Delete", "references": [{"name": leftover, "tableName": table}],
                                                 "shouldCascadeDelete": False})
            session["checks"]["no probe measure was left behind"] = not left
    session["server_asked"] = prompts
    return session


async def final_check(binary: Path, env: dict[str, str], opts: argparse.Namespace, shared: dict[str, Any]) -> dict[str, Any]:
    """A fresh read-only session: the protected measure is unchanged and no probe measure remains."""
    mcp = MCPToolset(StdioTransport(command=str(binary), args=["--start", "--readonly"], env=env, keep_alive=False))
    result: dict[str, Any] = {}
    async with mcp:
        listing = text_of(await mcp.direct_call_tool("connection_operations", {"request": {"operation": "ListLocalInstances"}}))
        connection = f"Data Source=localhost:{opts.port}" if opts.port else find_desktop(listing, opts.file)[0]
        await mcp.direct_call_tool("connection_operations", {"request": {"operation": "Connect", "connectionString": connection}})

        async def get_quiet(measure: str) -> str | None:
            try:
                return text_of(await mcp.direct_call_tool("measure_operations", {"request": {
                    "operation": "Get", "references": [{"name": measure, "tableName": opts.table}]}}))
            except Exception:
                return None
        target = await get_quiet(opts.measure)
        result["the protected measure is unchanged"] = target is not None and fingerprint(target) == shared.get("target_before")
        result["no probe measure remains"] = all([await get_quiet(n) is None for n in PROBE_NAMES])
    return result


def summarize_audit(folder: Path, opts: argparse.Namespace) -> dict[str, Any]:
    """Microsoft's audit records, reduced to structure: operation, object type, status and property names."""
    events: list[dict[str, Any]] = []
    lowered: list[str] = []
    for path in sorted(p for p in folder.rglob("*") if p.is_file()):
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.strip():
                continue
            lowered.append(line.lower())
            try:
                event = json.loads(line)
            except ValueError:
                continue
            props = event.get("OperationProperties")
            names = (sorted({str(p.get("Name")) for p in props if isinstance(p, dict)}) if isinstance(props, list)
                     else sorted(props) if isinstance(props, dict) else [])
            events.append({"Operation": str(event.get("Operation"))[:60], "ObjectType": str(event.get("ObjectType"))[:40],
                           "ResultStatus": str(event.get("ResultStatus"))[:40], "property_names": names})
    text = "\n".join(lowered)

    def mentions(name: str) -> bool:
        return re.search(rf"(?<![a-z0-9]){re.escape(name.lower())}(?![a-z0-9])", text) is not None
    return {"events": events, "mentions": {
        "probe measure names": any(mentions(n) for n in PROBE_NAMES),
        "the protected measure's name": mentions(opts.measure),
        "the table name": mentions(opts.table),
        "DAX expression text": "calculate" in text,
    }}


async def probe(binary: Path, opts: argparse.Namespace) -> dict[str, Any]:
    audit_dir = Path(tempfile.mkdtemp(prefix="pbi-mcp-audit-"))
    env = server_environment()
    env["PBI_MODELING_MCP_AUDIT_LOG_PATH"] = str(audit_dir)
    shared: dict[str, Any] = {"sessions": []}
    started = time.perf_counter()
    for name, args, answers in SESSIONS:
        print(f"Session: {name}...")
        session = await run_session(name, args, answers, binary, env, opts, shared)
        shared["sessions"].append(session)
        if session.get("stopped"):
            break
    final = await final_check(binary, env, opts, shared) if "target_before" in shared else {}
    sessions = shared["sessions"]
    passed = (all(not s.get("stopped") for s in sessions) and len(sessions) == len(SESSIONS)
              and all(v for s in sessions for v in s["checks"].values())
              and all(st["passed"] is not False for s in sessions for st in s["steps"])
              and bool(final) and all(final.values()))
    return {"server": f"{SERVER_PACKAGE}@{SERVER_VERSION}", "platform": platform.platform(),
            "python": platform.python_version(), "seconds": round(time.perf_counter() - started, 1),
            "sessions": sessions, "final_check": final, "microsoft_audit_log": summarize_audit(audit_dir, opts),
            "passed": passed}


def main() -> int:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description="T-15 step 3: governed writes against a throwaway Desktop model.")
    parser.add_argument("--file", default="Throwaway", help="part of the open Desktop file's name")
    parser.add_argument("--measure", default="Actual", help="an existing measure that must not change (only read)")
    parser.add_argument("--table", default="Fact", help="the table that holds it; the probe measure goes there too")
    parser.add_argument("--expression", default=DEFAULT_EXPRESSION, help="the probe measure's DAX expression")
    parser.add_argument("--port", type=int, help="the Desktop model's port, if finding it by name fails")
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

    for session in report["sessions"]:
        print(f"\n== {session['name']} ({' '.join(session['server_args'])})")
        if session.get("stopped"):
            print(f"  Stopped: {session['stopped']}. {' | '.join(session['app_errors'][:2])}")
        for step in session["steps"]:
            mark = {True: "PASS", False: "FAIL", None: "NOTE"}[step["passed"]]
            print(f"  {mark}  {step['label']}: saw {step['observed']}"
                  + (f" (expected {step['expected']})" if step["passed"] is False else ""))
            for part in step["model_saw"].get("parts", []):
                if part.get("message") and step["passed"] is not True:
                    print(f"        the model was told: {part['message'][:160]}")
        for label, ok in session["checks"].items():
            print(f"  {'PASS' if ok else 'FAIL'}  {label}")
        for label, value in session["findings"].items():
            print(f"  NOTE  {label}: {value}")
        print(f"  NOTE  MCP protocol version: {session.get('protocol_version')}")
        asked = session.get("server_asked", [])
        if session["client_answers_questions"]:
            print(f"  NOTE  the server asked {len(asked)} question(s)" + (f": {asked[0]['message'][:120]!r}" if asked else ""))
    print("\n== final check (fresh read-only session)")
    for label, ok in report["final_check"].items():
        print(f"  {'PASS' if ok else 'FAIL'}  {label}")
    mentions = report["microsoft_audit_log"]["mentions"]
    print(f"Microsoft's audit log: {len(report['microsoft_audit_log']['events'])} records; it names "
          + ", ".join(f"{k}: {v}" for k, v in mentions.items()))
    print(f"\n{'All checks passed.' if report['passed'] else 'Some checks did not pass.'} "
          f"Saved {OUTPUT.name}: structure only. If Desktop asks to save when you close it, choose Don't Save.")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
