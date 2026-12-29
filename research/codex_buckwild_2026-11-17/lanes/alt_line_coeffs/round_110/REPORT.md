# Round 110 — individual NBA alt-point terms

## Head-coach review

Round 109 produced a real interaction result, but its training labels could overlap the first evaluation game. That is not clean out-of-sample evidence. This round drills the individual factors with a two-day boundary embargo. The accessible history is short and exposed, so the result is exploratory and cannot establish a betting edge.

## Results

**No tested term survived.** From the same previously exposed early-season sample as round 109, the study used 540 training threshold events from 21 games before October 30 UTC, skipped October 30–31 for training, and evaluated 3,744 threshold events across 90 games on November 1–13 UTC. This is one October-to-November fold, not a multi-season validation. Each 10+ or 20+ points threshold is a manufactured event from a recorded appearance; its NO is the exact complement and is not independent.

The values are candidate minus the unchanged base probability; negative means improvement. Intervals are unadjusted 95% whole-game bootstrap intervals; p-values are Holm-adjusted across all eight prespecified family-by-metric tests, including two unavailable families.

| Term | Metric | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|
| Back-to-back | Log loss | −0.000031 | [−0.000251, +0.000169] | 1.000 |
| Back-to-back | Brier | −0.000010 | [−0.000081, +0.000057] | 1.000 |
| Recent form | Log loss | +0.000287 | [−0.000313, +0.000872] | 1.000 |
| Recent form | Brier | +0.000174 | [−0.000024, +0.000370] | 0.701 |

The baseline log loss was 0.390901 and Brier 0.123891. The back-to-back coefficient was **+0.0336** on the logit scale, with a 95% training-game-bootstrap interval **[−0.4245, +0.5414]** (482 of 500 fits). The recent-form coefficient was **−0.3851**, interval **[−0.7021, −0.0790]** (500 fits). These conditional training estimates are not causal effects or validation results. In particular, the form coefficient's training interval excluding zero does not make it an out-of-sample success: the held-out score differences do not survive correction and point toward worse scores.

The opponent-points-allowed proxy had only **11 training games**, below the preregistered 20-game minimum, so it was not fitted or scored. It is a pace-confounded aggregation of recorded player points, not position-specific defense. The selected source has no timestamped coaching history, so the coaching coefficient was unavailable. Their four untestable comparisons remained in the Holm family as p=1. The requested complete four-family, multi-fold historical analysis therefore remains unfinished; do not lower gates or reuse a closed sample to manufacture a result.

## Practical limits and custody

All 171 selected game boxes were present; 732 DNP or invalid entries were excluded. The lag and embargo reduce the specific game-in-progress error in round 109, but retrospective boxes do not authenticate original receipt times or later stat corrections. Results condition on appearances and do not establish pregame lineups, void rules or actual traded thresholds. Whole-game intervals do not separately address recurring players, teams, dates, estimation uncertainty or the broader adaptive search. The short 21-game training sample makes coefficient estimates fragile. There are no matched asks or fills: market log loss, fee-adjusted paper ROI, one-cent stress, and parlay EV are unknown. No change is promoted or wired live.

The [protocol](PREREG.md) was committed as `7d4a4f54e`, and the exploratory look was registered before any selected outcome boxes were read. The [scorer](study.py) and [synthetic checks](test_study.py) were committed as `791c2baf6` before the one scoring run. Three tests passed for lagged-feature isolation, fitting and Holm arithmetic, complementary probabilities, and seeded game resampling. [Results and source hashes](results.json) record the counts and coefficients. This is sample look 2 of 3, not a new independent sample. The shared look ledger had unrelated uncommitted edits; the two round-110 records were appended and left in place without committing others' edits.

The as-of forward fit, fwd_dec3 gate, sealed cohorts, live databases, real-bet files, placement code and protected processes were not accessed. No 750x+ paper ticket was built or graded in this round. The next useful drill is a separately eligible, timestamp-defensible coaching and matchup source with enough training games, followed by a preregistered multi-fold study; respect both family and sample caps and the existing forward gates.
