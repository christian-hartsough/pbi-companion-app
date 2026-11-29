# 2026-11-29: T-29 real-shape MCP fake in the rig

- **Outcome:** T-29 done. The window-shell spike's Contoso fake (`fake_real_mcp.py`) moved into `core/rig/` and gained measure Create / Update / Delete in Microsoft's request shape. A scripted session and agent path run under `PowerBIGovernance`, not only `RigGovernance`. Decision log row 48. **106 offline tests** (3 live skipped).

## What landed

| Piece | Role |
|---|---|
| `core/rig/fake_real_mcp.py` | Contoso model; one `request` object per call; autoconnect for the app-managed connection |
| `rig.scenario.real_rig` / `real_pbi_toolset` | Wire the product policy to that fake |
| `core/tests/test_real_mcp.py` | Session e2e write + approval; unclassified refused before the server; metadata List without approval; matching agent cases |

The spike README stays as the historical record; step 3 offline tests launch the fake from its new home. No second copy of the product fake.

## Left

- **T-30:** snapshot / undo store and audit log on disk.
- **T-31:** app shell and window push.
