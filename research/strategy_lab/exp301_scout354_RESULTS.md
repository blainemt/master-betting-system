# Exp 301: Scout #354 walk-forward on the 80-85% cal_p floor band (10:02 PM PT Dec 15 2026)

Spec: exp301_scout354_SPEC.md, sha256 c6062d85b4618c82f677a372de2df7e01b5da19d7277e9f35445c981af894766, locked at 10:01 PM PT before any run (file exp301_scout354_SPEC.sha256 also holds the scorer hash). Scorer: exp301_scout354_walkforward.py. Output: exp301_scout354_results.json, run 2026-12-15T22:01:56-08:00. Paper only, read-only on research/forward_tracker/. Claim n=301 (routine-2026-12-15-2200). Unclaimed before this run: #354 had no exp_claims entry.

## Verdict: INCONCLUSIVE by the locked rule. The holdout has n = 0.
The holdout (tips on/after Dec 14 PT) has **0 settled near-tip legs**. The tracker has no quote within 3 h of tip for Dec 14 or Dec 15: the Dec 11-15 outage. Dec 14 has 1,355 live rows, all logged more than 3 h before tip, and 1,219 of them are not in results.jsonl. The newest tracker log row is Dec 15 9:10 PM PT (Dec 16 legs). So the earliest holdout slate is Dec 16. Neither kill nor confirm can fire until the holdout reaches 300 C1 legs. At about 31 C1 legs a slate (346 over 11 slates), that is about 10 slates. The final call is set for the first run on or after Jan 15 2027 PT.

## In-sample replication (Dec 3-13 PT; this overlaps scout #354's discovery sample, so it is NOT out-of-sample)
The leg set reproduces the scout's: 13,877 near-tip settled legs, 11 tip dates. All CIs are 2,000 game-clustered bootstrap resamples (seed 301). "Bonf" is the 99.17% interval for m = 6.

| Cell | Window | n legs | games | dates | estimate | 95% CI | Bonf CI |
|---|---|---|---|---|---|---|---|
| C1 CBB cal 0.80-0.85, cal-mid>=3pp: hit - cal | ALL | 346 | 266 | 11 | -0.1196 | [-0.1693, -0.0704] | [-0.1877, -0.0530] |
| C1 | WF (Dec 6-13) | 237 | 182 | 8 | -0.1135 | [-0.1716, -0.0583] | [-0.1929, -0.0390] |
| C2 same legs: hit - mid | ALL | 346 | 266 | 11 | -0.0039 | [-0.0509, +0.0439] | |
| C2 | WF | 237 | 182 | 8 | +0.0086 | [-0.0478, +0.0623] | |
| C3 all CBB cal 0.80-0.85: Brier(min(cal, mid+0.01)) - Brier(cal) | ALL | 1,157 | 420 | 11 | -0.0083 | [-0.0128, -0.0042] | [-0.0141, -0.0026] |
| C3 | WF | 741 | 271 | 8 | -0.0091 | [-0.0157, -0.0038] | [-0.0176, -0.0013] |
| C4 walk-forward shrink (cal + prior-days delta): Brier - Brier(cal) | WF | 237 | 182 | 8 | -0.0125 | [-0.0268, +0.0013] | [-0.0322, +0.0058] |
| C5 NBA+NHL cal 0.80-0.85 favored: hit - cal | ALL | 92 | 53 | 11 | -0.0440 | [-0.1374, +0.0459] | |
| C6 CBB cal 0.85-0.90 favored: hit - cal | ALL | 241 | 223 | 11 | -0.1205 | [-0.1802, -0.0635] | |

- C1 legs: hit 0.711, mean cal 0.831, mean mid 0.715. Per date, hit - cal was negative on 10 of 11 dates (Dec 3: +0.005 on n=12). Walk-forward deltas from prior days were stable at -0.116 to -0.133.
- Reading: in the 80-85 band, model-favored CBB legs hit at about the Kalshi mid, about 12pp below cal_p. That is larger than the scout's all-band -9.1pp. Rating them at min(cal, mid+0.01) lowers Brier across all CBB 80-85 legs in every window. A fitted shrink from prior days does about as well (C4 CI touches 0). These legs are not +EV at the ask either (scout: hit - ask -2.4pp).
- Strongest counterargument: this is a replication on the same Dec 3-13 legs the scout used to find the effect. The walk-forward split only removes look-ahead in C4's delta, not selection. The scout chose the 3pp threshold, and the 80-85 band is the coach's choice, both after seeing these data. So treat the in-sample CIs as optimistic. Also, 346 legs on 266 games over 11 slates is about one month of one sport's regime.
- Confidence: moderate that model-favored CBB legs in this band hit near the mid, not near cal_p. Unknown whether that holds after Dec 16, because there is no holdout data yet.
- Calibration caveat: pick_log cal_p equals raw model_prob since Nov 30. The tracker rows used here are different: cal_p comes from cbb_rel:* / alt_ladder_v1 calibrators, and cal_p equals model_p on only 0.12% of the 13,877 legs (16 legs). So this result is about the tracker's calibrated p. Real tickets graded from pick_log use the raw model_prob, which is likely at least as overstated (not measured here).

## Note for Model Researcher
On near-tip CBB legs where cal_p is 0.80-0.85 and at least 3pp above the Kalshi mid, cal_p overstates hit rate by 12.0pp (95% CI -16.9 to -7.0, n 346, 266 games, Dec 3-13, in-sample). The mid is unbiased on the same legs (-0.4pp, CI -5.1 to +4.4). This is a sorting (resolution) gap, so a better calibrator won't close it (scout: walk-forward isotonic closed -13% of the gap). It needs CBB features that explain why the market disagrees. Until then, for the 80% leg rule, use min(cal, mid+0.01) on CBB model-favored legs in shadow grading (Brier -0.0083, CI -0.0128 to -0.0042). Out-of-sample confirmation waits on 300 holdout legs from Dec 16 onward. No live change.

m: 6 cells (C1-C6).
