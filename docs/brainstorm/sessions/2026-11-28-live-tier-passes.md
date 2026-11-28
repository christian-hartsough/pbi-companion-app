# 2026-11-28: The live tier passes on Windows

- **Outcome:** workboard T-14 is done: no wall in Pydantic AI, offline or live. The [test catalog](../../testing/README.md) has every result.

## What ran

| Suite | Where | Result |
|---|---|---|
| Offline | Cloud session (Linux) | 49 of 49 |
| Offline | Windows machine | 46 of 46. The first run found the blind network watcher (B-02), fixed on 2026-11-27. The three quota cases came after this run. |
| Live, against the real Claude API | Windows machine | 3 of 3, once the test account had API credit |

## What the live run proved

- Real Claude accepts adaptive thinking and effort through Pydantic AI.
- A write the model chose to make paused for approval, didn't run before it, then ran exactly once.
- Prompt caching reads on the second request.
- A wrong key is reported as a sign-in failure.
- Out of credit is its own failure class, now pinned offline. The spec's failure table has a `quota_exhausted` row.

## Next

1. **T-15:** the read-only probe of Microsoft's real MCP server ([Windows checks](../../../spikes/pydantic-ai-limits/README.md#windows-checks), step 3). It needs the user's decision on Microsoft's license; [D-24](../open-questions.md#d-24) covers the usage data it may send.
2. **T-02:** once T-15 passes, record the model-layer ADR and amend ADR-0004.

## T-15, step 1: Microsoft's real server

The probe ran on Windows. Full findings and a draft operation classification are in [Microsoft's MCP server: its tools, and how we govern them](../../architecture/mcp-tool-surface.md).

- **The server:** 21 tools in both modes. `--readonly` changes nothing in the list, and the POC's `--skip-confirmation` still starts it.
- **Operations are free text** in one `request` object per tool, so the guard classifies every operation itself. Unknown operations are refused [Proposed].
- **Things to govern** that the fake didn't show:
  - batch writes;
  - cascade deletes;
  - an implicit "last connection";
  - transactions;
  - query impersonation;
  - results returned as resources, with an `Inline` option.
- **Size:** the tool definitions come to about 91,000 characters, roughly 20,000 to 30,000 tokens per request. Prompt caching matters.
- **Pushing from Windows:** the push was rejected once because I had pushed in between (PH-16). Commit steps now end with `git pull --rebase`, then `git push`.
