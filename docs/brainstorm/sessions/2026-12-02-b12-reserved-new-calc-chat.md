# B-12 — Reserve AI / suggestion chips from New Calc names

**Date:** 2026-12-02 (America/New_York)  
**Workboard:** B-12 (follow-up to T-35 / PR #18 Bugbot medium)

## What

While New Calc is open, dock suggestion chips and Code AI action prompts flow through `sendChatMessage`. `isReservedNewCalcChat` only skipped takeover starters, so phrases like “Explain this Sales Amount measure” and “Improve this formula” matched the bare-name regex and became the calculation name.

## Fix

- `CHAT_SUGGESTION_PROMPTS` and `CODE_AI_ACTION_PROMPTS` constants (suggestions stay synced with HTML `data-suggestion`).
- `reservedNewCalcChatPrompts()` also reads live `[data-suggestion]`, `[data-ai-action]`, and `[data-chat-action]` chips.
- Formula toolbelt AI stems (`Optimize this DAX…`, etc.) reserved too.
- Shell policy asserts every HTML suggestion appears in the reserved set.

## Checks

Repo validators + `cd shell && python -m pytest shell/tests/test_chat_page_policy.py -q` (this change).
