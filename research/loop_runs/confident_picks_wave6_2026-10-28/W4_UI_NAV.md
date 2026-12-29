# Worker 4 — Surface placeable + cal89 on app; smoke routes; HC uses placeable

Work in /workspace/master-betting. No commit. Never kill :8787 carelessly; prefer not restarting if avoidable.

## Exclusive scope
- app.py (routes/nav), ui_hc_scanner.py, ui_evidence.py, ui_status.py, ui_home.py, new ui_placeable.py
- tests/test_product_smoke.py, scripts/smoke_app.sh
- research/loop_runs/confident_picks_wave6_2026-10-28/W4_SUMMARY.md

## Goals
1. /placeable page (or Status panel) showing list:placeable snapshot + near-miss if W1 wrote it; honest empty.
2. Evidence/calibration page shows cal89 key lines from research/cal89 JSON if present.
3. HC already reads placeable — verify + show "scanned placeable N".
4. Smoke all routes 200 including new ones.
5. Empty-state honesty: NFL/NHL Alt50, Unders, HC.

Done: pytest smoke; summary; no commit.
