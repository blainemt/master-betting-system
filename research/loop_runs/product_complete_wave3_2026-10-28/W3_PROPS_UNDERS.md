# Worker 3 — Props50 Dabble empty path + Unders readiness honesty

Work in /workspace/master-betting. Never push/orders. Prefer zero Odds API. No invented Dabble quotes.

## Exclusive edit scope
top_lists.py, daily_top50.py (props/unders empty reason paths only), unders_list.py, unders_tracking.py, ui_unders.py, ui_top50.py empty states, scripts/rebuild_freezes.py only if needed for props readiness params, tests/test_unders*.py tests/test_daily_top50.py, docs/FREEZE_PIPELINE.md props/unders sections, research/loop_runs/product_complete_wave3_2026-10-28/W3_SUMMARY.md

DO NOT EDIT: hc_scanner*, paper_bankroll*, ui_games.py, picks_view.py, outside_models/*

## Goals
1. Props50: when Dabble candidate pool/quotes missing, publish empty snapshot with structured reason counts (missing quotes vs model gate vs no events). Markdown matches.
2. Unders: keep gates; improve readiness JSON explaining why 0 rows (overs-only pool, qualification, etc.). UI shows those reasons.
3. Document operator path to populate Dabble captures without fabricating.
4. Tests for empty reason payloads.

Done when: tests pass; summary with today's unders/props readiness counts.
