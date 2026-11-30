# 2026-11-29: T-25 reconnect policy

- **Outcome:** Decided and wired offline. Reconnect before every **snapshot**, **undo**, and **impact** read (decision log row 54). One `ConnectionHolder` in `core/companion/powerbi/connection.py`; checkpoint and `Session.undo` call `ensure_fresh`. **13 offline tests** in `test_connection.py` (including Bugbot fail-closed / rebind coverage). Live Desktop freshness proof remains Windows.
- **Workboard:** T-25 → Done (repo/CI). Desktop confirmation plan §5.5 still needs a Windows run.

## Why this policy

| Candidate | Verdict |
|---|---|
| Before every AI turn | Rejected for v1: ~0.15–0.17 s each turn without guaranteeing honesty at the three gates that write or reverse |
| Before every approval card | Covered for T-22 by the **impact** reason when impact lists are built |
| Before applying an approved change | Covered by **snapshot** (pre-write read already goes through the holder) |
| When Desktop reports a change | No reliable product signal yet |
| Before snapshot / undo / impact | **Chosen** — conservative default from the T-30 prep notes |

## What landed

| Piece | Role |
|---|---|
| `connection.py` | Connect / Disconnect / reconnect / `ensure_fresh` |
| `Governance.connection_holder` | Checkpoint calls `ensure_fresh("snapshot")` before pre-change reads |
| `Session.undo` | Calls `ensure_fresh("undo")` before drift fetches |
| `shell/chat.py` `build_session` | Wires a Contoso holder (real MCP binary still Windows) |
| `fake_real_mcp.py` | Create/Update/Delete persist into MEASURES so reconnect sees app writes (Desktop-like) |

## Left (Desktop-only)

- Edit in Desktop → app sees it after the chosen reconnect point (confirmation plan §5.5).
- Approved apply does not silently overwrite a newer Desktop edit the app never read.
- Real Microsoft MCP binary + WebView2 product path.
