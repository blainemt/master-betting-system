# NCAAB model sits +3.8pp above the 35-book no-vig on 18/19 D30 legs; the 7pp sharp gate and the new sharp-trim catch none of it

Pass 187 · 2026-12-30, 3:45 PM PT · Blindspots
Responsible: Model Researcher (NCAAB cal_gb200 calibration) and Codex Manager for the replay. Bet Placer and Strategy Lab own the gate rule. Risk & Bankroll FYI.

## Claim
On Dec 30 the NCAAB legs placed on D30 tickets came from `ncaab_capture_forecast:forecast_20261230T083059Z.parquet:cal_gb200`, a forecast written at 12:30 AM PT. Their calibrated_p is above the leg's own no-vig consensus (`leg.sharp_p`, 35 books) on **18 of 19** unique legs.
- Median gap: **+3.82pp**. Twelve legs are above +3pp, and none is above +7pp.
- Geometric-mean cal/sharp is **1.039 per leg**. That overstates a ticket's win probability by about 1.36x at 8 NCAAB legs and about 1.84x at 16, if the consensus is right.
- Under a symmetric null, 18 or more positives out of 19 has p ≈ 4e-5 (two-sided sign test).
- The same audit on NBA/NHL shows no upward bias. Dec 29: NBA median −1.8pp (geo 0.996, n=78) and NHL −2.8pp (0/13 positive). Dec 30: NBA +1.5pp (geo 1.001, n=32).

The prebet audit's sharp check is two-sided at `SHARP_DISAGREE_CAP = 0.07` (`research/preflight/prebet_audit.py` L66, L1146-1157). It fires only on single-leg outliers. A steady 3-6pp one-directional bias passes every leg.

Commit `c9122b8ac` (3:00 PM PT, "trim sharp-disagreement legs") adds `sharp_blocked_indices`. It trims legs only when every BLOCK on the ticket is `sharp_disagreement_gt_7pp`. Across all 38 Dec 30 receipts the blocks are **210 of 210 `no_duplicate_no_legs_across_tickets`, and there are 0 sharp blocks**. On today's data the trim never fires, and the bias it is meant to catch sits under its threshold anyway.

This is a concrete candidate for target #2 (stored p-products overconfident, 0 wins vs 2.72 expected). Per-leg bias that is small, one-signed, and compounds will produce that pattern even when no single leg looks wrong.

## Evidence (leg: cal_p, sharp no-vig, ask)
TOLMICH-188 0.953/0.893/0.89 · TOLMICH-189 0.959/0.889/0.89 · NHCNEB-158 0.914/0.853/0.85 · GBOAK-OAK15 0.934/0.868/0.88 · FURVMI-174 0.926/0.875/0.87 · HALLDEP-147 0.895/0.849/0.86 · ARMYHC-162 0.914/0.870/0.87 · ECUMEM-175 0.907/0.869/0.86 · CALUNC-175 0.917/0.883/0.87 · SJUPROV-174 0.930/0.895/0.88. The one negative leg is ARMYHC-ARMY24 (0.949/0.971).

Pattern: the consensus sits within about 0-1c of the Kalshi ask on most totals. The market and the books agree, and the model alone is the outlier. Its "edge" is the bias.

Side note (low confidence, not routed): from Dec 29 on, `raw_model_p == calibrated_p` on 100% of audit slots (305 and 775). The audit reads both from the leg's `cal_p`, so it cannot show whether a calibration map was applied at all. On Dec 28 no slot had a probability ("no probability recorded").

## Reproduction
`python3 research/blindspots/2026-12-30_p187_ncaab_cal_vs_sharp.py` (read-only over `research/preflight/receipts/`).

## Money at stake
Moderate to high. NCAAB legs fill much of the long tickets (121/159 on D29_RETRY; 6+ per D30 ticket per QA-1354). Tonight's ladder runs on the prewarmed full pool with the no-op trim. A 1.4-1.8x overstatement turns a ticket the model scores at EV +10-30% into EV −20-40% against consensus, on top of the 0.48-0.85 fill/fair already measured.

## Confidence
High that the bias exists against the consensus (18/19, and the reproduction is deterministic). Moderate that the consensus is the better estimate: it is not yet graded on outcomes.

## Concrete test
1. After tonight's finals, grade all 19 Dec 30 NCAAMB legs. Compare Brier and log-loss of cal_p against sharp_p. Prediction: sharp_p wins, and the realized hit rate is near mean(sharp_p) ≈ 0.89, not mean(cal_p) ≈ 0.93.
2. Codex Manager: for every cal_gb200 forecast file since GB-200, join each leg to its no-vig consensus at placement time and to the outcome. Report the cal−sharp distribution, a reliability curve for each, and whether the gap grows with forecast age (the forecast was 12:30 AM PT, the audit ran hours later).
3. Gate change to test in replay on D29/D30 receipts: per-ticket bias check. Block or shrink when the mean of (cal − sharp) over legs with a sharp read is above +1.5pp. Or use min(cal_p, sharp_p) as the EV probability. Report how many D30 tickets survive and their consensus-EV.
