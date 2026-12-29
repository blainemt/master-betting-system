# W5 — Home, navigation, empty states and operator docs

Completed 2026-10-28. Local work only; no push, orders, credentials, paid refreshes or live-process restarts.

- Home now flags zero-row freezes as needing explanation, distinguishes missing upcoming freezes from missing model/market inputs, and directs empty slates to stored health. Backoff guidance explicitly says to wait.
- Top50 legacy, Props50, All100 and Alt50 empty views include stored exclusions/empty reasons when available, freeze_status health and its next command. Status reads honor isolated master/snapshot paths with bounded SQLite waits. Filtered-out boards explain filters and Dabble requirements; MLB remains explicitly deferred.
- Desktop Status added with a minimal app.py page() edit. Mobile More already contained Status, Unders, Calibration and Paper; regression checks cover both menus and the retained evidence banner.
- Smoke script explicitly requests /top50?list=alt50 in addition to existing routes.
- RUNBOOK has one daily-loop section: start → refresh → rebuild → grade → read pages. README links there and to the implemented/deferred appendix. Isolated smoke example explicitly sets MB_DB.
- PRODUCT_BRIEF appendix defines daily analytics completeness without profitability claims and lists deferred bankroll paths, full outside-model integration, MLB, comprehensive periods and validated joint/exposure work.

Validation:

- `SCHEDULER=0 RECORDER=0 python3 -m pytest -q tests/test_ui_home.py tests/test_status_page.py tests/test_app_watchdog.py tests/test_daily_view_performance.py tests/test_live_ui.py`: 39 passed, 4 subtests passed.
- `bash scripts/smoke_app.sh http://127.0.0.1:8788`: all 14 requests HTTP 200, including /, /picks, /top50?list=alt50, /games, /unders, /calibration, /paper and /status. Ran against a temporary SQLite backup with SCHEDULER=0, RECORDER=0 and KALSHI_REFRESH_LOOP=0; terminated only that isolated child afterward.
- Shell syntax and scoped git diff whitespace checks passed.

No edits to ensure_running.sh, watchdog, freeze-loop sections or freeze-policy runbook sections; no W1 overlap. Existing unrelated worker changes were left intact. Source/feed availability, calibration evidence and eligibility gates still limit populated boards; a 200 response is availability evidence only.

Commit limitation: attempted scoped git add/local commit, but this environment mounts `.git` read-only (`Unable to create .../.git/index.lock: Read-only file system`). Changes and this summary are saved in the working tree; no commit was created. A writable Git index is required to finish the requested local commit.
