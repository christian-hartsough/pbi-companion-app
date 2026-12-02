# Session: T-35 Code mockup structure (ice-cyan)

- **Date:** 2026-12-01 (America/New_York)
- **Workboard:** T-35

## What landed

Scaffold of the owner Code-stage mockup, keeping the Rune ice-cyan palette (not the mock’s purple):

1. **Left dock:** mascot avatar on assistant turns; in-message action cards; Suggestions for you; composer attach/model/context tools + send icon.
2. **Formula shell:** cyan-tinted header with kind badge; vertical tool rail; AI actions row under the editor.
3. **Inspector (owner refs, ice-cyan):** Results (cards + delta + filter/timing), Performance (bars + engine breakdown), Documentation (business/technical/usage), History (last edits + revert stub + open History stage). Dependencies / Standards / Tests remain stubs.
4. **Right dock:** Calculation context + Related stubs for the open calc.
5. **Band:** icons beside each stage tab.

## Evidence

Project store (structure screenshots; inspect panel verified locally by owner):

- `media/workbench-code-mockup-v1.png`
- `media/workbench-code-mockup-dock-v1.png`
- Refs: `media/code-inspect-*-ref.png`

## Stack

Branched from `cursor/rune-dock-header-compact-d208` (#17). Merge after #17 or rebase onto `main` once #17 lands.

## Out of scope

- Real AI action wiring beyond demo chat prompts
- Live evaluation / engine diagnostics
- Purple or dark theme from the inspect refs

## Windows local launch (owner)

```text
git fetch origin
git checkout cursor/code-mockup-structure-d208
cd interface && npm ci && npm run build && cd ..
PYTHONPATH=core:. python -m shell.workbench --demo
```

Then Launch session → exit Expand / open Code → use the bottom inspector tabs.
