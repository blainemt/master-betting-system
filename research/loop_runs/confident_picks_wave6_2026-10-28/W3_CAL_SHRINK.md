# Worker 3 — Deeper calibration, Platt/shrink, history_n validation

Work in /workspace/master-betting. NEVER push/orders/weight promotion without OOS pass. No commit.

## Exclusive scope
- scripts/cal89_report.py, scripts/model_reliability.py, scripts/model_prob_platt_wf.py
- research/cal89/*, data/iteration reports
- tests
- research/loop_runs/confident_picks_wave6_2026-10-28/W3_SUMMARY.md

## Goals
1. Bucket calibration curve for model_prob vs outcome at 0.05 steps; focus 0.80–1.00.
2. Test whether simple shrink toward ask (or Platt on earlier dates → later) improves ≥0.89 bucket calibration on held-out slate dates. Commit-ready report only; do NOT flip production default unless multi-day OOS clearly wins (and even then only behind a flag).
3. history_n: join any available grades; GO/NO-GO/NOT-YET.
4. Explicit recommendation: what would make joint filter produce legs without relaxing 89/90 — e.g. better alt strikes, live only, game lines.

Done: reports + tests; READY/NOT-READY update; no commit.
