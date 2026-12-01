# 2026-11-30: T-27 public landing draft

- **Outcome:** Root [README](../../../README.md) rewritten for public readers: what it is, honest status after Windows Desktop confirmation ([#13](https://github.com/christian-hartsough/pbi-companion-app/pull/13)), how to run offline, screenshot placeholders, and an owner-choice note on publish venue. Decision log row 56. No product code change.
- **Workboard:** T-27 Done for the landing slice; polished screenshots and publish-venue choice remain owner follow-ons.

## What landed

| Piece | Detail |
|---|---|
| Status table | Core / window / Desktop minimum product path (Throwaway write/undo/drift) / explicitly not done |
| Offline run | `interface` build + `PYTHONPATH=core python -m shell --demo`; checks listed |
| Screenshots | Placeholders under `docs/media/screenshots/`; README says after UI polish |
| Going public | History rewrite already done on this private repo; flip-this-repo vs fresh-public-repo left open |

## Not claimed

- Polished UI screenshots or a finished product
- Full confirmation-plan matrix beyond the minimum slice already recorded
- A decision on which GitHub repo becomes the public home

## Checks

```text
python tools/validate_config.py
python tools/check_links.py
python tools/check_test_catalog.py
```
