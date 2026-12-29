# Exp 15: IDEA-2026-11-29-35, NHL de-vig calibration layer (RESEARCH ONLY; live model untouched)

- Script: `exp15_idea35_nhl_calib.py`. Results: `exp15_idea35_results.json`.
- Forward prereg: `PREREG_IDEA35_NHL_FORWARD.md`.

## Verdict: NOT SUPPORTED on the available data (moderate confidence that selection beats the ask: no). The forward test is preregistered. The recalibration itself (a > 1) looks real (moderate).

**Strongest counterargument first.** Nov 21–27 is the same split that produced a = 1.19. Nothing here is new confirmation of a > 1. The refit on data through Nov 27 (a = 1.266, CI [1.114, 1.418]) also uses the test half, so it adds no independent evidence either.

On the selection idea itself, the frozen layer barely produces any legs:
- With a = 1.1908 and c = −0.1406, **no** Nov 21–27 favourite has fitted p − raw ask ≥ 2 pts.
- Only 70 legs clear ≥ 1 pt. Their hit − ask is **+0.50 pts with CI [−5.62, +6.54]** (34 games).
- The median edge is −2.33 pts. The 95th percentile is +0.58 pts and the maximum is +1.44 pts.
- The calibration gain is too small to clear the price you actually pay.

## Consistency check against Exp 13 (passes)
Test log losses match Exp 13 NHL exactly:

| price | log loss |
|---|---|
| fitted_p (= Exp 13 devig_fit) | 0.56447 |
| raw de-vig | 0.56754 |
| raw ask | 0.56653 |

- fitted − raw de-vig = −0.00307, game CI [−0.00522, −0.00072], night CI [−0.00554, −0.00133].
- fitted − raw ask = −0.00206, game CI [−0.00533, +0.00123], night CI [−0.00361, +0.00035]. **The CI includes 0.**

## Buckets, test half Nov 21–27 (favourites, n=1,524, 50 games, 6 nights)
| bucket (fitted p − raw ask) | n (games) | hit | mean ask | hit − ask [game CI] | night CI | mean half-spread |
|---|---|---|---|---|---|---|
| all favourites | 1,524 (50) | .6804 | .7021 | −2.16 [−4.57, +0.35] | [−3.67, +0.45] | 1.48¢ |
| ≥ 1 pt (top bucket) | 70 (34) | .8857 | .8807 | **+0.50 [−5.62, +6.54]** | [−5.57, +5.48] | 0.50¢ |
| ≥ 2 pts | 0 | | | | | |
| ≥ 3 pts | 0 | | | | | |
| < 1 pt (complement) | 1,454 (50) | .6706 | .6935 | −2.29 [−4.72, +0.24] | [−3.90, +0.50] | 1.53¢ |
| > 0 (descriptive only, not in the spec) | 160 (44) | .8938 | .8634 | +3.03 [−1.25, +7.20] | [+0.59, +6.03] | 0.76¢ |

The same "> 0" bucket in the train half (in-sample, ≤ Nov 20) is −1.00 [−5.14, +3.05], n=324. In-sample, the ≥ 1 pt bucket is −0.92 [−7.14, +5.16], n=98. The legs that clear are mostly near the .85–.90 ask cap, where the half-spread is about 0.5¢.

## Refit for the forward test
| fit | a | cluster SE | a 95% CI | c | notes |
|---|---|---|---|---|---|
| NHL ≤ Nov 27 | 1.2661 | 0.0775 | [1.1143, 1.4180] | −0.1877 | z vs 1 = 3.44; n=3,676, 122 games, 16 nights |
| NHL ≤ Nov 20 (reproduces Exp 13) | 1.1908 | 0.1059 | [0.9832, 1.3985] | −0.1406 | includes 1.0 |

Legs per night that would clear each bucket (counts only, in-sample, not scored):
- Refit, ≥ 1 pt: 447 (27.9 per night).
- Refit, ≥ 2 pts: 162 (10.1 per night).
- Nov 20 freeze, ≥ 1 pt: 168 (10.5 per night).

## Effect on real bet construction
**None.** The live model is unchanged and the layer is not applied. Forward scoring will start once NHL leg grades for Nov 28 onward exist.

**Flag:** the paper trial ends Dec 5. That leaves at most 8 NHL nights (Nov 28–Dec 5). The forward bar of ≥ 10 nights cannot be met unless the paper trial, or an equivalent snapshot-and-grade process, continues.
