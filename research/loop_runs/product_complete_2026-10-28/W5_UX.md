# Worker 5 — Home/nav/empty states, server resilience, docs (OWN files only)

Work in /workspace/master-betting. Local commits only; never push; no orders; no secrets.

## Exclusive edit scope
YOU MAY EDIT: ui_home.py, ui_top50.py, static/app.css, static/app.js, scripts/app_watchdog.py, scripts/smoke_app.sh, scripts/ensure_running.sh (health bits only — coordinate: W1 owns freeze loop bits; only touch health-check/restart sections if needed and note overlap), docs/RUNBOOK.md (non-freeze sections), docs/PRODUCT_BRIEF.md (add "implemented vs deferred" appendix only), README.md (operator links), tests/test_ui_home.py, tests/test_smoke*.py, research/loop_runs/product_complete_2026-10-28/W5_SUMMARY.md
Minimal app.py nav/page() edits allowed if needed for evidence strip / More menu consistency.

DO NOT EDIT: alt50.py, daily_top50.py, unders_list.py, app_picks.py, picks_view.py, ui_games.py, research/live_snipe/*, dabble_payouts.py, ui_evidence.py, edge_log.py, models/*

## Already done
Home cockpit with boards + freeze health; watchdog restart; many empty-state guides; nav items for calibration/paper/unders/status.

## Goals
1. Polish empty states across Home + Top50/Alt50 tabs: always say WHY empty (backoff, no Dabble, no pregame freeze, gates) with next command from freeze_status when relevant.
2. Ensure mobile More sheet + desktop nav include Status, Unders, Calibration, Paper; evidence strip remains.
3. Smoke: scripts/smoke_app.sh hits /, /picks, /top50?list=alt50, /games, /unders, /calibration, /paper, /status and expects 200.
4. README + RUNBOOK: single "daily loop" section (start → refresh → rebuild → grade → read pages). No process-doc churn beyond that.
5. PRODUCT_BRIEF: short appendix listing implemented surfaces vs deferred (bankroll path distributions, outside-model full integration, MLB next season, etc.) so "product-complete" for daily use is explicit without claiming unproven edge.
6. Tests + commits + W5_SUMMARY.md.

Done when: smoke 200s; nav/empties polished; docs state completeness honestly.
