# Microsoft's MCP server: its tools, and how we govern them

- **Source:** the read-only probe of `@microsoft/powerbi-modeling-mcp` 1.0.1, run on Windows on 2026-11-28. The raw report is [`real-mcp-tools.json`](../../spikes/pydantic-ai-limits/windows/real-mcp-tools.json); this is workboard T-15, step 1.
- **Status:** draft. The classification below is checked against the real tool list, but not yet against real calls. That is T-15 steps 2 and 3.
- **Code:** the classification is implemented in [`harness/real_surface.py`](../../spikes/pydantic-ai-limits/harness/real_surface.py) and checked offline by [`tests/test_real_surface_policy.py`](../../spikes/pydantic-ai-limits/tests/test_real_surface_policy.py). That test reads the probe report, so every operation the server lists must have a class. [`windows/probe_real_reads.py`](../../spikes/pydantic-ai-limits/windows/probe_real_reads.py) runs it against the real server (step 2).

## 1. What the server reports

- **Identity and startup:** it calls itself `powerbi-authoring-local`, version 1.0.1. It starts in about 1.2 to 1.5 seconds.
- **21 tools, one per object type.** Each takes a single `request` object.
  - `request.operation` is free text: the valid values are listed only in the description.
  - No tool declares an output schema.
- **Tool hints are per tool, not per operation.**
  - 18 tools are marked destructive.
  - `connection_operations`, `dax_query_operations` and `trace_operations` are marked read-only. Yet the second returns data, and the third records query activity.
- **`--readonly` doesn't change the tool list.** Both modes have the same 21 tools, with the same arguments and descriptions. If it blocks writes, it does so when a tool is called (step 3).
- **The POC's `--skip-confirmation` flag still starts the server,** with the same 21 tools. The 1.0.1 README doesn't list it, so whether it still does anything is open (step 3).
- **There's no `accept_eula` tool** in the list once the license is accepted through the environment variable.
- **Its own instructions** (340 characters) tell the AI to connect first, and not to combine this server with Microsoft's hosted one.
  - They also point at Fabric and at files on disk, which v1 blocks.
  - Pydantic AI leaves server instructions out of the prompt by default. We keep that default, and our own instructions cover connecting.
- **The tool definitions are large.** They come to about 91,000 characters for all 21 tools, roughly 20,000 to 30,000 tokens, sent with every request.
  - The 18 tools allowed at Tier 1 come to about 82,000 characters.
  - Prompt caching keeps the repeat cost down.
  - Trimming the fields the server fills in itself (`lineageTag`, `state`, `errorMessage`, `modifiedTime`) out of the write schemas could cut more. Measure the real token count before deciding.
- **Capabilities:** tools, prompts, resources and logging. Tools, prompts and resources can each change while the server runs (`list_changed`).

## 2. What the tool list means for governance

1. **We classify every operation ourselves.** Classification goes by tool and operation name, compared without regard to case. The tool hints are too coarse to use.
2. **Unknown operations are refused** until classified [Proposed]. A new server version can add operations, so "deny by default" applies to operations as well as tools.
3. **Batches.** Every write takes a list of items, so one call can change many objects. The approval card must show every item. The approval ledger already ties an approval to the exact arguments.
4. **Cascade deletes.** `shouldCascadeDelete` on measure, column, table and hierarchy deletes also removes dependent objects, and **it defaults to true**. A plain Delete therefore cascades. The guard refuses any Delete that doesn't set it to false, until the approval card can show what would go with it [Proposed].
5. **The implicit connection.** If `connectionName` is left out, the server "uses the last connection". The guard pins every call to the session's Desktop connection.
6. **Transactions.** Batches run in a transaction by default (`options.useTransaction` defaults to true). The guard refuses calls that turn it off or set `continueOnError`, so an approved batch applies all or nothing. `transaction_operations` stays with the app, not the model [Proposed; to vet in step 3].
7. **Query results.**
   - A query returns up to 1,000 rows by default, and 100,000 at most.
   - Results come back as an MCP resource unless `resultMode` is `Inline`. Forcing `Inline` would keep data in text, where the egress checks can see it [to vet in step 2].
   - `impersonation` runs a query as another user.

## 3. Operation classes (draft)

**Which tools are offered.** At Tier 1 the model gets 17 tools. The POC allowed 18; `transaction_operations` now stays with the app [Proposed]. `dax_query_operations`, `trace_operations` and `security_role_operations` are offered only at Tier 2 ([brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates-poc)). Within the offered tools, every operation falls into one class:

| Class | Operations | Rule |
|---|---|---|
| **Read: metadata** | Help, Get, List, ExportTMDL, ExportTMSL, and the tool-specific Get and List variants (for example GetSchema, ListTables, GetItems, GetPermissions, GetValidNames, GetColumnGroups); GetConnection, ListConnections, ListLocalInstances | Runs without approval |
| **Read: data** | `dax_query_operations` Execute and Validate; every `trace_operations` operation except ExportJSON; `model_operations` GetStats, until vetted | Tier 2 only; rows capped |
| **Write** | Create, Update, Delete, Rename, Move, and every Add, Remove, Update, Rename and Reorder variant; Activate, Deactivate, MarkAsDateTable, CreateFieldParameter, CreateParameter, UpdateParameter; RefreshWithXMLA; `dax_query_operations` ClearCache | Needs approval; refused in read-only mode |
| **Blocked in v1: files** | `database_operations` ImportFromTmdlFolder, ExportToTmdlFolder, ImportFromBimFile, ExportToBimFile; `connection_operations` ConnectFolder, ConnectBimFile; `trace_operations` ExportJSON | Never reaches the server ([brief §8.2](../enterprise/enterprise-readiness-brief.md#82-code-enforced-gates-poc)) |
| **Blocked in v1: cloud** | `connection_operations` ConnectFabric; `database_operations` DeployToFabric; RefreshWithAPI, CheckStatusOfRefreshWithAPI, CancelRefreshWithAPI | Never reaches the server ([ADR-0003](../adr/0003-deployment-tiers-and-file-storage.md)) |
| **Blocked in v1: arguments** | A Delete without `shouldCascadeDelete: false`; `useTransaction: false` or `continueOnError: true`; `impersonation` on queries; a `connectionName` other than the app's; more than 1,000 rows | Refused, with a reason the model can act on |
| **App only** | `connection_operations` Connect and Disconnect, so the app picks the model and the AI can't point at another one; all of `transaction_operations` | Refused or hidden [Proposed] |
| **Unclassified** | Anything else, including `relationship_operations` Find until vetted | Refused [Proposed] |

## 4. What steps 2 and 3 must show

1. Connecting to a throwaway model in Desktop with ListLocalInstances and Connect.
2. Reads: listing and exporting measures; a query at Tier 2; how a resource result reaches the model through Pydantic AI, and what `Inline` changes.
3. The guard refusing blocked operations in the real request shape, before the server sees them.
4. A write pausing for approval. Declined, nothing changes; approved, the change lands exactly once.
5. What a write returns under `--readonly`.
6. The server's own write confirmation, with and without `--skip-confirmation`, and whether it arrives as an MCP elicitation.
7. Whether an approved batch can be made all or nothing.
8. The real token count of the tool definitions.
