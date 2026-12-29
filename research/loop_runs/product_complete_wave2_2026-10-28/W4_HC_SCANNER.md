# Worker 4 — High-confidence paper combo scanner (89% rules)

Work in /workspace/master-betting. Local commits only; never push; NEVER place/accept/cancel Kalshi orders.

## Exclusive edit scope
YOU MAY EDIT/CREATE:
- hc_scanner.py (new) — build 2–5 leg paper combos from frozen picks/Alt50 under engine.parlay_rules (Model%≥89, ask≤90¢, gap≤15pt)
- ui_hc_scanner.py or section on Home/Picks
- app.py minimal route /hc or /picks?hc=1
- tests/test_hc_scanner.py
- research/loop_runs/product_complete_wave2_2026-10-28/W4_SUMMARY.md
- docs/RUNBOOK.md short section on paper HC scan

DO NOT EDIT: recorder/*, research/live_snipe/freshness accept paths (read only), alt50 core ranking (read), unders_*

## Rules (locked)
- Every leg Model % ≥ 0.89 AND price ≤ 0.90 AND model-market gap ≤ 0.15
- Prefer high joint hit chance over huge payout; show tradeoff table
- Paper tickets only — record as paper:hc_scan if logging; do not call Kalshi accept APIs
- Use frozen list snapshots / pick_log; if insufficient legs, empty state with rule failures counts
- Show payout estimate at $10 stake for Kalshi-style decimal and Dabble tables via dabble_payouts when size matches

Done when: scanner returns honest empty or paper combos; tests with fixtures; no network orders; summary written.
