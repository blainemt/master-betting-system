# Worker 5 — Route polish, smoke, box health

## Changes
- `app.py`: `/alt50` now returns HTTP 200 through the existing Alt50 renderer. It preserves sport/date/other filters and forces `list=alt50`, including when a conflicting list parameter is supplied. Existing `/top50?list=alt50` navigation remains valid.
- `scripts/smoke_app.sh`: added `/alt50` and NFL/NHL alias checks. Existing `/placeable` coverage retained. The script still checks local origins only, requires HTTP 200, and starts no workers or feeds.
- `scripts/ensure_running.sh`: retained an explicit operator restart reminder for :8787 after pulling source changes, both in comments and dry-run output. The health watchdog does not reload a healthy process onto new code.
- Home navigation already links to valid Alt50 and Placeable routes; no home change needed.

## Validation
- `python3 -m unittest tests.test_product_smoke tests.test_ui_home tests.test_app_watchdog`: 17 tests passed. Python emitted SQLite ResourceWarnings; no test failures.
- Expanded the existing offline product smoke route tuple in memory with `/alt50`, NFL/NHL aliases, and `/alt50?list=legacy&sport=nba&date=2026-10-28`: all routes returned HTTP 200 through real GET handlers against a disposable database, with network/feed/Odds API calls forbidden. Separate renderer-spy assertions confirmed sport/date preservation and forced Alt50 selection. No test files were modified outside the assigned scope.
- `bash -n scripts/smoke_app.sh scripts/ensure_running.sh`: passed.
- `bash scripts/ensure_running.sh --dry-run`: passed; no watchdog, recorder or Kalshi loop started.
- `git diff --check`: passed.

## Operator follow-up
The read-only probe of `http://127.0.0.1:8787/` returned HTTP 000 / curl exit 7 (no connection). Host service health is not verified from this workspace. After pull, restart the app through the operator's normal service mechanism on :8787, then run `bash scripts/smoke_app.sh http://127.0.0.1:8787`. Running `ensure_running.sh` alone leaves an already healthy process on its current code.

No commit, push, orders, production restart, or feed refresh performed. Existing unrelated workspace changes were retained.
