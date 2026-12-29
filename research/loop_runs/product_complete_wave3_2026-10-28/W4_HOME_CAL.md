# Worker 4 — Home links + calibration/CLV/paper dashboard gaps

Work in /workspace/master-betting. Never push/orders/Odds API.

## Exclusive edit scope
ui_home.py, ui_evidence.py, paper_leads.py (render only), static/app.css/app.js only for home/evidence polish, tests/test_ui_home.py tests/test_ui_evidence*.py, research/loop_runs/product_complete_wave3_2026-10-28/W4_SUMMARY.md, docs/PRODUCT_BRIEF.md home subsection.

DO NOT EDIT: alt50.py, hc_scanner core, period_markets.py, outside_models/*, recorder/*

## Goals
1. Home quick links: High-confidence paper scan (/hc), PAPER Bankroll (/bankroll), Alt50, Status.
2. Calibration page: ensure 89% reliability table, unders markets, and honest empty buckets render; fix any gaps left from prior waves.
3. Paper/CLV: surface early_season_spreads / paper angle status from existing JSON; no invented GO.
4. Keep performance: home <1.5s, no candidates() calls.
5. Preserve required test literals.

Done when: tests pass; smoke notes in summary.
