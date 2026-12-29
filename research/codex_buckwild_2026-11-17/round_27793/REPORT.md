# R27793 — defensive-back passes-defended distribution

## Head-coach review

R27792 improved a historical linebacker prediction against a simple baseline but had no market prices and used already-exposed seasons. Previous rounds have also repeated gate status, reused outcomes and treated weak controls as progress; an individual critique of every previous round is still unfinished. This round fixes a different player-statistic comparison in advance, scores it once, and keeps an independent priced forward test as a prerequisite for any promotion. The preregistration considered six hypotheses and selected only the defensive-back count equation from IDEAS_BANK's heteroscedastic prop-distribution idea.

## Registered historical result

The [preregistration](PREREG.md) and planned ledger entry were committed as `b676a5f72` before 2024–25 target outcomes were loaded. For each qualifying recorded defensive back, the mean of the preceding eight recorded regular-season appearances, requiring five, feeds both a Poisson model and a negative binomial with variance μ + 0.15μ². Forecasts use only prior player-weeks. The two prespecified thresholds are at least one and at least two instances of the source field `def_pass_defended`.

The evaluation includes **7,326 player-games**, **441 players**, and **544 games**: 3,616 observations in 2024 and 3,710 in 2025. The seasons were held out from specification and each forecast uses only earlier appearances; the archive was previously exposed, so this is not a blinded prospective test. No duplicate player/game or player/week rows remained after eligibility filtering.

| Threshold | Metric | Poisson | Negative binomial | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 1+ | Brier | 0.211278 | 0.209992 | −0.001287 | [−0.001594, −0.000983] | 0.000800 |
| 1+ | Log loss | 0.673594 | 0.670928 | −0.002666 | [−0.003343, −0.001997] | 0.000800 |
| 2+ | Brier | 0.071043 | 0.070933 | −0.000110 | [−0.000174, −0.000045] | 0.000800 |
| 2+ | Log loss | 0.279285 | 0.278185 | −0.001100 | [−0.001492, −0.000704] | 0.000800 |

Differences are candidate minus baseline; lower is better. All four meet the local Holm-adjusted criterion. The unadjusted percentile intervals and centered p-values use 5,000 resamples of whole games. Game clustering preserves within-game dependence but does not separately account for repeated players, teams or common week shocks. Holm covers the four declared comparisons, not the wider adaptive research program. The dispersion was fixed, not optimized; Poisson with the same rolling mean is a simple control.

Calibration remains a concern. For 1+, mean candidate probability was **29.45%** against **31.16%** observed. Within its 70–90% band, 77 player-games averaged **73.39%** versus **58.44%** hits. For 2+, mean forecast was **8.40%** against **7.49%** hits, and the 70–90% band was empty. These correlated, selected observations are descriptive, not separate significance tests. Source rows condition on recorded appearances; zero-event appearances may be missing. The field's exact provider semantics and revision timing, pregame availability and any contract settlement rules were not independently authenticated.

## Pricing, custody and checks

There were no matched timestamped Kalshi asks, market scores, fees, depth or fills, so paper ROI and executable edge are unknown. No priced 750x+ ticket, joint probability or paper hit was produced. Gross fair break-even at 750x/1000x is 0.1333%/0.1000% before costs; this result does not establish a positive EV. **No model promotion or live wiring.**

The [study](study.py) validates the committed preregistration and ledger entry before reading inputs and refuses a repeat after scoring. Two synthetic tests passed for prior-only history, duplicate removal, probabilities and Holm correction. [Results](results.json) preserve source hashes and all scores; the shared ledger records the one scored look. The shared scoreboard already contains unrelated working-tree changes; this round's entry is recorded separately and appended without staging those changes. The broader requested individual review of all past rounds and consolidation of all settled real/paper legs were not completed in this single-item round.

No fwd_dec3 gate check, sealed outcomes, live databases, real-bet data, protected processes or placement code were accessed. Disk was below 25 GB free; no bulky derived files were created by this round to compress, and no other process's files were deleted or archived.
