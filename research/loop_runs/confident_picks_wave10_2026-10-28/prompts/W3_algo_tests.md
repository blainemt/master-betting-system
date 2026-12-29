# Worker 3 — Algorithm tests: backtest parlay_rules + cal89 by market + 89∩90 feasibility

Repo: /workspace/master-betting. Local commits only for research/tests; never push; no orders.

## Exclusive write scope
- research/cal89/* (new backtest/feasibility scripts + markdown/json reports)
- tests/test_cal89*.py, tests/test_parlay_rules.py (additions)
- research/loop_runs/confident_picks_wave10_2026-10-28/W3_SUMMARY.md
- research/loop_runs/confident_picks_wave10_2026-10-28/ALGO_FEASIBILITY.md

Do NOT change production thresholds in engine/parlay_rules.py.

## Goals
1. Backtest current parlay_rules.admit (read-only reconstruction) on all graded nights available in master.db / pick logs. Report hit rates for: model≥89 alone; ask≤90 alone; joint 89∩90∩gap15; with starter/participation.
2. Calibration by market: NBA props YES, NHL points unders, game ML/spread/total if graded, live vs pregame.
3. Explicit document: is 89∩90 **structurally infeasible** for NBA props under current model+calibration? What would Blaine need to change (e.g. 87% model floor, 92¢ ask, gap 20, allow projected NHL, etc.) — counterfactuals only, do not apply.
4. Reproducible CLI: `python3 -m research.cal89....`
5. Commit: `Wave10 W3: parlay_rules backtest + 89∩90 feasibility`

## Done when
ALGO_FEASIBILITY.md states READY / NOT-READY / INFEASIBLE-WITHOUT-RULE-CHANGE with numbers Blaine can act on.
