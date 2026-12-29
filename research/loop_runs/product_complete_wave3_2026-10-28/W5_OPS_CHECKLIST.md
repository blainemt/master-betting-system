# Worker 5 — Ops completeness checklist + freeze loop health + nav polish

Work in /workspace/master-betting. Never push/orders.

## Exclusive edit scope
scripts/ensure_running.sh, scripts/app_watchdog.py, scripts/smoke_app.sh (add /bankroll /hc /outside), scripts/freeze_status.py, docs/RUNBOOK.md daily loop, docs/PRODUCT_BRIEF.md implemented-vs-deferred update, README.md short pointer, tests/test_app_watchdog.py if needed, research/loop_runs/product_complete_wave3_2026-10-28/W5_SUMMARY.md + PRODUCT_COMPLETE_CHECKLIST.md

DO NOT EDIT: model code, alt50 ranking, picks_view ticket literals, outside_models package

## Goals
1. smoke_app.sh includes /bankroll /hc /outside /status.
2. Write PRODUCT_COMPLETE_CHECKLIST.md: every philosophy item → Implemented / Partial / Deferred+blocked-on with evidence paths.
3. Verify kalshi_refresh_loop supervised; if ensure_running gap, fix.
4. Update PRODUCT_BRIEF deferred list to reflect wave2/3 progress honestly (period scaffolding Partial, bankroll Implemented paper, joint Partial UNVALIDATED, HC scanner Implemented paper, MLB still Deferred).

Done when: checklist written; smoke script updated; summary written.
