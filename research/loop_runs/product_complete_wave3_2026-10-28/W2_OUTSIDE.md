# Worker 2 — Outside models forward collector hardening + Outside page

Work in /workspace/master-betting. Never push/orders/Odds API. Network OK only for public Sam/Sasser boards (urllib, polite throttle). Never paywalled Sam /props/.

## Exclusive edit scope
outside_models/* (existing package), ui_outside.py, cappers.py Outside section only, tests/test_outside_models.py or tests/test_ui_outside*.py, data/iteration/outside_models.json regen if offline-capable, research/loop_runs/product_complete_wave3_2026-10-28/W2_SUMMARY.md, docs/PRODUCT_BRIEF.md outside subsection.

DO NOT EDIT: hc_scanner*, paper_bankroll*, period_markets*, alt50.py, recorder/*

## Goals
1. Ensure collector.run is idempotent, throttled, stores raw under data/raw/outside_models/, freezes capper_picks with honest first-seen timestamps.
2. Outside page: show latest collector status, NO-GO banner (already), disagreement vs our frozen spreads when both exist; empty states when no overlap.
3. Do not claim GO; historical remains NO-GO per PREREG.
4. Tests offline with fixtures; no Odds API.

Done when: tests pass; summary written.
