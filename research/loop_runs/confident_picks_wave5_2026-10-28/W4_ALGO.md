# Worker 4 — Algorithm testing toward confident picks (NO rule relaxation to "force" wins)

Work ONLY in /workspace/master-betting. Local commits OK. NEVER push/orders. Prefer free ESPN/local DBs; Odds API only if credits clearly above 10k floor AND needed — prefer offline graded picks in master.db.

## Exclusive edit scope
- scripts/model_reliability.py, new scripts/cal89_report.py / scripts/parlay_rules_backtest.py / research/cal89/*
- ui_evidence.py / calibration pages if extending existing evidence UI
- tests for the new reports
- research/loop_runs/confident_picks_wave5_2026-10-28/W4_SUMMARY.md
- data/iteration/*.md or research/cal89 results JSON/MD (write reports, don't fabricate grades)

DO NOT change production model weights to chase in-sample; do NOT promote v2 if OOS fails; do NOT edit parlay_rules thresholds.

## Goals
1. **Held-out / forward grading**: summarize graded pick-log & list grades for Model% buckets especially ≥0.89, and for the joint filter (≥0.89 AND ask≤0.90 AND gap≤0.15 AND starter when prop). Report n, hit rate, Wilson CI.
2. **parlay_rules backtest**: on nights with graded legs, simulate which 2–4 leg paper combos would have been admitted; report joint hit vs independent estimate; never invent outcomes.
3. **history_n / shrink**: where freeze rows have history_n, check whether higher history_n improves calibration in ≥89 bucket; write GO/NO-GO/NOT-YET.
4. **Live estimator**: use research/model_v2 and live_snipe graded artifacts; report live ≥89 hit rate vs pregame; flag heuristic risk.
5. Surface key numbers on existing calibration/evidence UI if there's a clean hook; else report files are enough.

## Done when
reports written with real counts; tests for report parsers/pure functions; local commit; explicit READY or NOT-READY for confident live picks with reasons.
