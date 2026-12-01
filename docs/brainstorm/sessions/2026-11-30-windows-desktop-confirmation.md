# 2026-11-30: Windows Desktop product confirmation

- **Outcome:** Minimum phase-3-honest product path on Windows: product shell + live Claude + `--pbi real` against throwaway **Throwaway**, approved Update of Contoso-style measure **Fact[Test Value 2]**, `Session.undo` restored prior expression, and undo **refused with drift** after Desktop was edited underneath. Catalog run-log updated. **No secrets** in notes (profile stayed `env:ANTHROPIC_API_KEY`).
- **Workboard:** Desktop confirmation evidence (after T-33 / T-32 / T-25 wiring). Not a new product feature ID.
- **Fixes that unblocked Approve:** [#11](https://github.com/christian-hartsough/pbi-companion-app/pull/11) pin post-reconnect Get `connectionName`; [#12](https://github.com/christian-hartsough/pbi-companion-app/pull/12) parse Microsoft Get `results[].data` for snapshots. Both on `main` before the successful write/undo/drift slice (`a2061b5`).

## What ran (Windows)

| Step | Result |
|---|---|
| Prep | `main` pulled through `#12`; `interface` build; shell venv; MCP `@microsoft/powerbi-modeling-mcp@1.0.1` under repo `.mcp-server\`; Desktop open titled **Throwaway**; owner set `PBI_MODELING_MCP_ACCEPT_EULA` (app never sets it — row 23) |
| Product window | `python -m shell --demo` → **PBI Companion**, `READY` ~10 s |
| Live Claude (fake PBI) | `--profile` + `env:ANTHROPIC_API_KEY` → window up, `READY` ~9 s |
| Real MCP | `--pbi real --file Throwaway --mcp-node-modules .mcp-server\node_modules` → Connect pinned `PBIDesktop-Throwaway-…`; metadata List/Get OK; Anthropic stream OK |
| Approve Update | Chat proposed Update **Fact[Test Value 2]**; Approve with matching digest → snapshot + write landed (expression **5 → 7**); durable snapshot under `%LOCALAPPDATA%\PBICompanion` / `file_key=throwaway` |
| Undo | `Session.undo` on that change → `ok: true`; Desktop Get expression back to **5**; snapshot status `reverted` |
| Drift | Owner set Desktop expression to **6**; undo of a still-`applied` overlapping update with `force_drift=False` → `ok: false`, reason measure expression drifted, `needs_force_drift: true` |

Undo used a short Python harness against the same data root (Companion expose has `undo`, but no external DevTools/CDP on this machine). History UI still phase 4.

## Before #11 / #12

Approve Update **Fact[Test Value 2]** fail-closed as measure-not-found after reconnect snapshot Get. Root causes (both required): Get omitted fresh `connectionName` after `ensure_fresh` (#11); real Microsoft Get nests the measure under `results[].data`, which Contoso offline never exercised (#12). Chat List/Get still looked fine because the model sees the full JSON.

## Not claimed this session

- Strict no-port / navigation-guard re-measure on product WebView2
- Reject-path card, wrong-key smoke, newer-first undo blocking, full T-25 “edit in Desktop then app sees after reconnect” matrix (§5.5 of the confirmation plan)
- Credential Manager `credman:` (used `env:` only)
- Create measure / delete impact / second confirm (T-22 / T-23)

## Left

- Optional: finish remaining confirmation-plan checkboxes when next at the PC
- T-27 public landing / screenshots can use this evidence for “the app runs” wording
- History / Undo UI (phase 4) still open; expose `undo` remains the thin surface
