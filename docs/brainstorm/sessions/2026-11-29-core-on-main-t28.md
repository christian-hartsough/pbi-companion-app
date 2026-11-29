# 2026-11-29: Core on main; T-28 endpoint profile and preflight

- **Outcome:** `claude/eloquent-cray-s06ng4` fast-forwarded onto `main`. T-28 built on `cursor/t28-endpoint-profile-cc2a`: the core can load an endpoint profile, resolve the key, run preflight, and send real mode instructions. 101 of 101 offline tests pass.

## What landed on main

The previous session's T-12 slice (governance, endpoint adapter, Microsoft's policy and launch, session, prompt caching, 77 tests, headless regression evidence) is now on `main`.

## T-28

| Piece | Where |
|---|---|
| Profile load and resolution (machine policy → user → developer override) | [`core/companion/profile.py`](../../../core/companion/profile.py) |
| Secret refs: `credman:` (Windows Credential Manager), `env:` (personal/dev), injectable stores for tests | [`core/companion/secrets.py`](../../../core/companion/secrets.py) |
| Preflight and capability card (cheap at startup, full on test connection) | [`core/companion/preflight.py`](../../../core/companion/preflight.py) |
| Real instructions: modes, what the model may not do, how approval works | [`core/companion/instructions.py`](../../../core/companion/instructions.py) |

Checked: the three repo checks, and `cd core && python -m pytest` (101 passed, 3 live skipped). Credential Manager itself is not exercised on Linux; tests inject a store. A Windows run of CredRead against a real entry is still for you.

## Next

1. **T-29:** real-shaped fake of Microsoft's server in the rig; session under Microsoft's policy.
2. **T-30:** snapshot/undo store and audit log on disk.
3. **T-31:** app shell (window entry, `run_js` push). Needs T-28 (done) for a real model.
