# 2026-11-29: Shell undo expose + durable data root (T-32)

- **Outcome:** Chat expose list gains `undo`. `build_session` wires durable `data_root` / `file_key` and `mcp` so `Session.undo` can reverse writes. Decision log row 53. **31 shell offline tests** on Linux (no WebView2 / Desktop claim).
- **Workboard:** T-32 (Desktop confirmation prep after T-30 / T-31).

## What landed

| Piece | Role |
|---|---|
| `shell/chat.py` `page_functions` | Adds `undo(change_id, force_drift=False)` → `Session.undo` |
| `shell/chat.py` `build_session` | `--data-root` / `--file-key`; passes `mcp=` toolset |
| `shell/demo.py` | Same data-root / file-key / mcp wiring for `--demo` |
| `core/rig/fake_pbi_mcp.py` | Invent-shape create/update/delete persist in `MEASURES` so drift checks work offline |
| Shell tests | Expose set includes `undo`; propose → approve → write → undo through expose; build_session data root |

## Left (desktop-only or later)

- Product path still uses Contoso fake for Power BI until a Windows session wires Microsoft's binary.
- WebView2, Credential Manager, live Claude, real Desktop undo/drift — Windows only.
- History / Undo UI remains phase 4; this expose is the thin confirmation surface.
- T-25 reconnect policy decided and wired offline (row 54); live freshness proof still Windows.
