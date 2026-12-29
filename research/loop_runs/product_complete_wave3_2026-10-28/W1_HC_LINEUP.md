# Worker 1 — HC scanner lineup admission + paper combos that actually populate

Work in /workspace/master-betting. Local commits if writable else leave files. Never push. Never place Kalshi orders. No Odds API.

## Exclusive edit scope
hc_scanner.py, ui_hc_scanner.py, tests/test_hc_scanner.py, engine/parlay_rules.py ONLY if needed for a paper-mode lineup flag, research/loop_runs/product_complete_wave3_2026-10-28/W1_SUMMARY.md, docs/RUNBOOK.md HC section only.

DO NOT EDIT: alt50.py, recorder/*, app.py (route already exists), unders_*, ui_games.py

## Problem
Today's scan admitted 0/300 legs: all failed "confirmed lineup missing". Freeze rows already carry `pregame_starter`, `in_lineup` fields. Paper HC scan should treat those as confirmation when present and True; when absent, keep failing closed (honest). Do not invent starters. Do not weaken Model≥89 / ask≤90¢ / gap≤15.

Also prefer listing top failure reasons and any admitted 2–5 leg paper tickets for date 2026-10-28 in SUMMARY. If still empty after fix, document exact remaining gates with counts.

Done when: tests pass; optional live scan against master.db shows improved admission OR documented irreducible empties; summary written.
