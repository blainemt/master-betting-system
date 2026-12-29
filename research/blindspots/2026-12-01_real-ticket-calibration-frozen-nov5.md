# Daily calibration's "real-ticket" check has been frozen on Oct 31–Nov 6 tickets for 25 days

**Date:** 2026-12-01, 9:35 AM PT (America/Los_Angeles), Pass 8
**Confidence:** High (from code and file dates; no live DB opened)
**Responsible bot:** Results & Grading (feed); Codex Manager (code change)

## Claim
research/calibration/2026-12-01.md (42f0478c7) reports "Real-ticket leg calibration (30d): NBA n=67 pred 82.6% act 80.6% (fine)". Those rows are not from the last 30 days. The `source='real_kalshi'` rows in scripts/daily_model_reliability_20261115.py come only from two hardcoded files (lines ~110 and ~131), both last written Nov 5:
- data/iteration/real_receipt_results_2026-11-05.json: 35 tickets placed Oct 31–Nov 4.
- research/overnight_nov3/queue/nov5_real_legs_grade_20261105_2009/nov5_kalshi_legs_graded.json: 56 legs from tickets placed Nov 5–6.

Nothing reads data/real_kalshi_combos.jsonl (571 lines). So every ticket from Nov 7–30 is missing from the only daily monitor of real legs. That is the period where pass 4 found model Brier worse than the price (+0.0064, CI [+0.0023, +0.0104]) and 534/1,431 legs priced below the ask. The report's own caveat says "receipts feed is stale, confidence low", yet its headline still says "fine". Readers will take it as "real legs are calibrated".

## Reproduction
`grep -n receipt_path scripts/daily_model_reliability_20261115.py`; `ls -la` on both files (2026-11-05); count placed_at in each (Oct 31–Nov 6 only).

## Money at stake
Moderate to high. This is the check that should catch "model loses to price" on the tickets we actually place. It has been blind for 25 days, across most of the window's −$629 on $837 staked.

## Concrete test
1. Results & Grading / Codex Manager: replace the two hardcoded paths with a loader over data/real_kalshi_combos.jsonl, joined to stored per-leg model p (the join used for PLACER_LEGS_TABLE_2026-12-01.md). Report n by placed-date week. Rerun the 30d window and print model Brier, price Brier, and their difference with a game-clustered CI. Pass: n ≥ 1,000 legs for Nov 1–30, and the difference matches pass 4's +0.0064 within CI.
2. Add an assertion that fails the daily run if the newest real_kalshi row is more than 3 days older than the newest settled ticket in the jsonl.

