# 2026-11-29: T-30 Bugbot high-severity fixes (B-08–B-11)

- **Outcome:** Four high Bugbot findings from PR #5 fixed offline. Decision log row 52. **135 offline tests** (3 live skipped).
- **Order:** H1 → H2 → H3 → H4 (write integrity before undo contract before cap hardening).

## What changed

| Bug | Fix |
|---|---|
| B-08 | Per-call `before` into `take_snapshot`; production `call_tool` never writes `injected_before` |
| B-09 | Undoable writes start `pending` → `applied` / `failed`; `newer_blocking` skips `failed`; stuck `pending` blocks with a clear reason |
| B-10 | Mark `reverted` only after observed successful reverse (including non-raising error payloads); mark failure → `diverged` + refuse |
| B-11 | Protect in-flight undo targets; defer informational undo snapshot until after `reverted`; evict informational undos before undoable history |

## Checks

```text
python tools/validate_config.py
python tools/check_links.py
python tools/check_test_catalog.py
cd core && python -m pytest   # 135 passed, 3 skipped
```
