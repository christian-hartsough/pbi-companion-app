# Session: T-35 Code mockup structure (ice-cyan)

- **Date:** 2026-12-01 (America/New_York)
- **Workboard:** T-35

## What landed

Scaffold of the owner Code-stage mockup, keeping the Rune ice-cyan palette (not the mock’s purple):

1. **Left dock:** mascot avatar on assistant turns; in-message action cards; Suggestions for you; composer attach/model/context tools + send icon.
2. **Formula shell:** cyan-tinted header with kind badge; vertical tool rail; AI actions row under the editor.
3. **Inspector:** Results / DAX Info / Dependencies / Performance tabs; copy on Current Result.
4. **Right dock:** Calculation context + Related stubs for the open calc.
5. **Band:** icons beside each stage tab.

## Evidence

Project store:

- `media/workbench-code-mockup-v1.png`
- `media/workbench-code-mockup-dock-v1.png`

## Stack

Branched from `cursor/rune-dock-header-compact-d208` (#17). Merge after #17 or rebase onto `main` once #17 lands.

## Out of scope

- Real AI action wiring beyond demo chat prompts
- Live DAX Info / Dependencies / Performance data
- Purple theme from the mock
