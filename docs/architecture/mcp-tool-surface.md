# Microsoft's MCP server: its tools, and how we govern them

- **Source:** the read-only probe of `@microsoft/powerbi-modeling-mcp` 1.0.1, run on Windows on 2026-11-28. The raw report is [`real-mcp-tools.json`](../../spikes/pydantic-ai-limits/windows/real-mcp-tools.json); this is workboard T-15, step 1.
- **Status:** decided for v1 (decision log rows 26 to 30); the classes can still be refined. The classification is checked against the real tool list (step 1), real reads and refusals (step 2) and real governed writes (step 3), all on Windows on 2026-11-28.
- **Code:** the classification is implemented in [`core/companion/powerbi/policy.py`](../../core/companion/powerbi/policy.py) and checked offline by [`core/tests/test_powerbi_policy.py`](../../core/tests/test_powerbi_policy.py). That test reads the probe report, so every operation the server lists must have a class. [`windows/probe_real_reads.py`](../../spikes/pydantic-ai-limits/windows/probe_real_reads.py) runs it against the real server (step 2). Offline product-path sessions use the Contoso fake in this request shape ([`core/rig/fake_real_mcp.py`](../../core/rig/fake_real_mcp.py), T-29) under the same policy.

## 1. What the server reports

- **Identity and startup:** it calls itself `powerbi-authoring-local`, version 1.0.1. It starts in about 1.2 to 1.5 seconds.
- **21 tools, one per object type.** Each takes a single `request` object.
  - `request.operation` is free text: the valid values are listed only in the description.
  - No tool declares an output schema.
- **Tool hints are per tool, not per operation.**
  - 18 tools are marked destructive.
  - `connection_operations`, `dax_query_operations` and `trace_operations` are marked read-only. Yet the second returns data, and the third records query activity.
- **`--readonly` doesn't change the tool list.** Both modes have the same 21 tools, with the same arguments and descriptions. It blocks writes when a tool is called, with a clear message (step 3).
- **The undocumented `--skip-confirmation` flag still starts the server,** with the same 21 tools. The 1.0.1 README doesn't list it, and step 3 saw no difference with it. **The product starts the server with documented flags only** (decision log row 29).
- **There's no `accept_eula` tool** in the list once the license is accepted through the environment variable.
- **Its own instructions** (340 characters) tell the AI to connect first, and not to combine this server with Microsoft's hosted one.
  - They also point at Fabric and at files on disk, which v1 blocks.
  - Pydantic AI leaves server instructions out of the prompt by default. We keep that default, and our own instructions cover connecting.
- **The tool definitions are large: 31,835 tokens per request at Tier 1** (17 tools), 35,278 at Tier 2 (20) and 35,549 for all 21. These were measured with Claude's token counter on Claude Opus 5.5 on 2026-11-28 (T-19, [`real-mcp-token-count.json`](../../spikes/pydantic-ai-limits/windows/real-mcp-token-count.json)).
  - About 286 of those tokens are the API's own tool preamble.
  - The heaviest tools are `table_operations` (3,817), `user_hierarchy_operations` (2,633), `perspective_operations` (2,559) and `partition_operations` (2,368).
  - **Pydantic AI sends the definitions unchanged,** so the cost is the same on either model-layer route.
  - **What that costs at Claude Opus 5.5 prices** (input $4 per million tokens; 5-minute cache writes 1.25 times that; cache reads $0.20 per million; per the Claude API reference, prices cached 2026-11-03):
    - uncached, about $0.13 per request for the Tier 1 definitions alone;
    - cached, about $0.16 for the first request of a session, then about $0.006 per request. A ten-request turn drops from about $1.27 to about $0.22.
  - **The tool list is cached on every request** (decision log row 30). Pydantic AI marks it when `anthropic_cache_tool_definitions` is on.
  - Further cuts are workboard T-20: trimming server-filled fields, or loading heavy tools on demand.
- **Capabilities:** tools, prompts, resources and logging. Tools, prompts and resources can each change while the server runs (`list_changed`).

## 2. What the tool list means for governance

1. **We classify every operation ourselves.** Classification goes by tool and operation name, compared without regard to case. The tool hints are too coarse to use.
2. **Unknown operations are refused** until classified (decision log row 26). A new server version can add operations, so "deny by default" applies to operations as well as tools. Each one is categorized and controlled on purpose before the AI can use it.
3. **Batches.** Every write takes a list of items, so one call can change many objects. The approval card must show every item. The approval ledger already ties an approval to the exact arguments.
4. **Cascade deletes.** `shouldCascadeDelete` on measure, column, table and hierarchy deletes also removes dependent objects, and **it defaults to true**. A plain Delete therefore cascades. What happens instead (decision log rows 27 and 31):
   - **What only exists for the deleted object goes with it,** and the approval card lists it for information. Examples: a relationship on a deleted column, a hierarchy level, a sort-by setting, a perspective or translation entry.
   - **Calculations that reference it are never deleted automatically:** measures, calculated columns and tables, calculation items, security filters.
     - The card lists each one with a checkbox. Checked ones are deleted explicitly; unchecked ones are kept and flagged as needing a fix.
     - In Power BI, deleting a column usually breaks the measures that use it rather than deleting them.
   - **Until T-22 shows what the server's own cascade removes,** every Delete carries `shouldCascadeDelete: false`, and the guard refuses one that doesn't.
     - If the server's cascade only removes what exists solely for the object, the app can use it.
     - If it also removes calculations, the app deletes the solely-dependent objects itself, each one shown.
   - **Every delete says what it will indirectly break** (decision log row 32). When the AI proposes deleting something that other calculations use, the approval card lists everything that references it and will stop working. It's a notice, so you know before you approve. It also names the report pages whose visuals use the object, from the PBIP's report definition (decision log row 33).
   - **T-22 also works out how to list both kinds before approval.** This is metadata the app reads for its own card; it isn't sent to the model. One candidate is the engine's calculation-dependency view (`$SYSTEM.DISCOVER_CALC_DEPENDENCY`), queried by the app itself rather than the AI [to verify].
5. **The implicit connection.** If `connectionName` is left out, the server "uses the last connection". The guard pins every call to the session's Desktop connection.
6. **Transactions.** Batches run in a transaction by default (`options.useTransaction` defaults to true). The guard refuses calls that turn it off or set `continueOnError`, so an approved batch applies all or nothing. `transaction_operations` stays with the app, not the model (decision log row 28).
7. **Query results.**
   - A query returns up to 1,000 rows by default, and 100,000 at most.
   - Results come back as an MCP resource unless `resultMode` is `Inline`. Step 2 showed that both forms reach the model as text, so the egress checks see the data either way.
   - `impersonation` runs a query as another user.

## 3. Operation classes (draft)

**Which tools are offered.** At Tier 1 the model gets 17 tools; `transaction_operations` stays with the app (decision log row 28). `dax_query_operations`, `trace_operations` and `security_role_operations` are offered only at Tier 2 ([brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates)). Within the offered tools, every operation falls into one class:

| Class | Operations | Rule |
|---|---|---|
| **Read: metadata** | Help, Get, List, ExportTMDL, ExportTMSL, and the tool-specific Get and List variants (for example GetSchema, ListTables, GetItems, GetPermissions, GetValidNames, GetColumnGroups); GetConnection, ListConnections, ListLocalInstances | Runs without approval |
| **Read: data** | `dax_query_operations` Execute and Validate; every `trace_operations` operation except ExportJSON; `model_operations` GetStats, until vetted | Tier 2 only; rows capped |
| **Write** | Create, Update, Delete, Rename, Move, and every Add, Remove, Update, Rename and Reorder variant; Activate, Deactivate, MarkAsDateTable, CreateFieldParameter, CreateParameter, UpdateParameter; RefreshWithXMLA; `dax_query_operations` ClearCache | Needs approval; refused in read-only mode |
| **Blocked in v1: files** | `database_operations` ImportFromTmdlFolder, ExportToTmdlFolder, ImportFromBimFile, ExportToBimFile; `connection_operations` ConnectFolder, ConnectBimFile; `trace_operations` ExportJSON | Never reaches the server ([brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates)) |
| **Blocked in v1: cloud** | `connection_operations` ConnectFabric; `database_operations` DeployToFabric; RefreshWithAPI, CheckStatusOfRefreshWithAPI, CancelRefreshWithAPI | Never reaches the server ([ADR-0003](../adr/0003-deployment-tiers-and-file-storage.md)) |
| **Blocked in v1: arguments** | A Delete without `shouldCascadeDelete: false`; `useTransaction: false` or `continueOnError: true`; `impersonation` on queries; a `connectionName` other than the app's; more than 1,000 rows | Refused, with a reason the model can act on |
| **App only** | `connection_operations` Connect and Disconnect, so the app picks the model and the AI can't point at another one; all of `transaction_operations` | Refused or hidden (decision log row 28) |
| **Unclassified** | Anything else, including `relationship_operations` Find until vetted | Refused (decision log row 26) |

## 4. What step 2 showed (2026-11-28, on Windows)

Run against a throwaway PBIP project open in Power BI Desktop, with the server in `--readonly`. The raw report is [`real-mcp-step2.json`](../../spikes/pydantic-ai-limits/windows/real-mcp-step2.json); the run took 2.4 seconds.

- **Every safety check passed.**
  - All 9 blocked calls were refused before the server saw them, and the 2 hidden tools never ran.
  - The change waited for approval, and once declined it never reached the server.
  - The measure was unchanged afterwards.
- **The app found and connected to the model.**
  - ListLocalInstances found the open file.
  - Connect worked with `Data Source=localhost:<port>`.
  - Operation names are case-insensitive on the server too.
- **GetConnection needs a connection name, and Connect's reply doesn't give one.** The app takes its name from ListConnections and pins every call to it. This was the first run's one miss (20 of 21): the probe's own expectation was wrong, not the checkpoint. **The rerun passed 22 of 22:** the name came from ListConnections, every call was pinned to it, and reading the app's own connection by name worked.
- **The server's errors are usable by the model.** It said: "Missing required parameters needed for GetConnection operation: ConnectionName. Please call the Help operation to understand correct usage of the tool." That reached the model as a retry prompt, so the model can correct itself.
- **Query results reached the model in both forms:** the default resource form as a string, `Inline` as parsed JSON.
- **Microsoft's audit log:**
  - It recorded every measure, model, query and database call that ran: 6 of 6, 1 of 1, 2 of 2 and 1 of 1. The rerun gave each tool a harmless read as a positive control. It recorded no connection or transaction calls.
  - Its records follow the Microsoft 365 audit shape: `CreationTime`, `Operation`, `OperationProperties`, `ObjectType`, `ResultStatus`, `Workload` and others.
  - In this run they held no object names, no query text and no results. Writes are not yet seen.

## 5. What step 3 showed (2026-11-28, on Windows)

Run with [`windows/probe_real_writes.py`](../../spikes/pydantic-ai-limits/windows/probe_real_writes.py) against the throwaway PBIP project. There were five server sessions and a final read-only check, taking 14.5 seconds. The raw report is [`real-mcp-step3.json`](../../spikes/pydantic-ai-limits/windows/real-mcp-step3.json).

- **Every check passed.** The protected measure is unchanged and no probe measure remains.
- **Approved writes land, and approved deletes remove them,** in every read-write session.
- **`--readonly` is a real second layer.** An approved Create was refused at call time: "Operation 'Create' is not permitted: The MCP Server is currently running in read-only mode. To perform this operation, user must explicitly start the MCP Server in read-write mode."
- **No confirmation from the server.** In none of the five sessions did Microsoft's server ask its own "are you sure?": not without `--skip-confirmation`, not with a client that could answer, and not with one that couldn't. Writes went through in all of them.
  - The README's "confirmation prompt (once per database)" didn't appear.
  - It's open whether 1.0.1 never asks this kind of client, or remembered a confirmation from earlier use on this machine. Its settings file is `%LOCALAPPDATA%\Microsoft\powerbi-authoring-mcp\config.json`.
  - Either way, **our approval is the only confirmation before a write.** That is the design anyway.
- **MCP protocol:** the server negotiates 2025-11-25. That version still lets a server ask the client questions; this one just didn't.
- **Batches are all or nothing.**
  - A two-item Create with one bad item reported "Created 0 of 2 measures", and neither measure exists.
  - The first item's own result still said "Successfully created" before the rollback. Approval cards and audit records must use the summary, not per-item messages.
- **Updates are partial.** An Update naming only the description kept the expression, so the app can send just the fields that change.
- **Microsoft's audit log, including writes:** 38 records.
  - Every record is a `ReadByPowerBIMCP` or `ModifiedByPowerBIMCP` event on the `Model`, with a result status. Its properties are `ApplicationName`, `MCPTool` and `MCPOperation`.
  - It held no object names, no table names and no DAX text, so it's operational metadata only (class C5).

## 6. What the editor's reads showed (T-04 step 3, 2026-11-28, on Windows)

The DAX editor's app-side reads ran against the throwaway model, with `--readonly`, metadata reads only.
Two runs: the first, and a hands-on rerun. The reports keep key names and list lengths only, never values.
- **Replies** for List / Connect-family calls are `{"operation", "message", "data"}`. In `data`:
  - **ListLocalInstances:** `connectionString`, `parentProcessName`, `parentWindowTitle`, `port`, `processId`, `startTime`.
  - **ListConnections:** `connectionName`, `connectedAt`, `databaseName`, `serverName`, `sessionId`, `hasTrace`, `hasTransaction`, `isCloudConnection`, `isOffline`.
  - **Tables:** `name`, `columnCount`, `measureCount`, `partitionCount`, `storageMode`. The rerun's first item had `measureCount`, and the first run's didn't.
  - **Columns and measures (List):** grouped by table, `[{"tableName", "columns": [...]}]` and `[{"tableName", "measures": [...]}]`. Column items carry `name`, `dataType`, `formatString`, `summarizeBy` and two indexing settings; measure items carry `name`, sometimes `formatString`.
- **Measure Get (server 1.0.1)** does not use top-level `data`. It returns `results: [{data: {tableName, name, expression, formatString, ...}}]` (and IsError when the measure is missing). Pre-change snapshot and undo drift reads must parse `results[].data`, not only Contoso-style `data: [...]`.
- **The first parser kept only the largest group** (workboard B-05): 8 of 44 columns and 15 of 16 measures, with no table names. The app now lists each table on its own (`filter.tableNames`). All 44 columns arrived, matching the tables' own column counts.
- **Confirmed: the server answers from its own copy of the model, taken when it connected** (workboard B-04).
  - You added a measure in Desktop and clicked Refresh. The app's existing connection still read 16 measures; a new connection, opened 0.17 s later, read 17.
  - A reconnect takes 0.15 to 0.17 s, and re-reading this model's names takes 0.03 to 0.12 s more.
  - In the first run, the stale copy and the largest-group parser together hid the new measure through eight refreshes.
  - **Why it matters for governance** (workboard T-25, **decided** decision log row 54):
    - an approval card's "what this will break" list, and the AI's own reads, can miss edits you made in Desktop;
    - a change approved against a stale view can overwrite an edit you made in Desktop since.
  - **Policy:** the app reconnects before every snapshot, undo, and impact read (`ConnectionHolder.ensure_fresh`). Live Desktop proof of that freshness is still Windows.

## 7. Still open

2. Whether a remembered confirmation explains the missing prompt (read the keys of `config.json`).
3. The packaged Windows build: size and antivirus behavior (workboard T-15).
