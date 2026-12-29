# Worker 2 — Period markets scaffolding (1H/2H/Q/F5)

Work in /workspace/master-betting. Local commits only; never push; never place orders; no secrets; no Odds API spend.

## Exclusive edit scope
YOU MAY EDIT/CREATE:
- markets/period_markets.py OR period_markets.py (new)
- models/* ONLY if adding a thin period adapter that returns unsupported/unavailable honestly (prefer new file)
- ui_games.py period panel OR picks_view period badges (minimal)
- app_picks.py ONLY if needed to pass period tags through candidates (keep semantics)
- top_lists.py / daily_top50.py ONLY period market allowlist labeling (do not invent probs)
- tests/test_period_markets.py
- docs/PRODUCT_BRIEF.md period subsection
- research/loop_runs/product_complete_wave2_2026-10-28/W2_SUMMARY.md

DO NOT EDIT: alt50.py, unders_*, paper_leads.py, ui_home.py, dabble_payouts.py, recorder/*, research/live_snipe/*

## Goal
Comprehensive period markets were deferred. Ship scaffolding that:
1. Defines canonical period keys: NFL 1H/2H/Q1-Q4; NBA 1H/2H/Q1-Q4; NHL P1/P2/P3; MLB F5 (deferred season — label DEFERRED).
2. Maps feed market strings when present; otherwise mark unsupported — NEVER invent period probabilities from full-game models without an explicit, tested transform.
3. UI: Games or Picks show period availability chips; empty/unsupported states explicit.
4. Freeze paths may tag period markets when quotes exist; do not publish period lists with fabricated rows.
5. Document what is supported vs deferred in PRODUCT_BRIEF / summary.

Done when: tests pass; honest empties; summary written. Commit your files if git writable.
