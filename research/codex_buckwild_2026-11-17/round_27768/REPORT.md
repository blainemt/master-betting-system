# Round 27768 — kicker scoring joint equation

## Head-coach review

R27767 improved on a weak independence baseline but still substantially underpredicted its joint event, used exposed history and had no matched prices. Prior rounds have repeatedly recycled outcomes or mistaken a status check for progress. This round tests a distinct fixed joint equation and reports its failure plainly. The prereg lists six ideas; the selected one adapts the idea bank's shared kicker/touchdown risk to field goals and extra points.

## Result

The preregistration and planned family look were committed as `04754e5b2` before reading the study outcomes. The event is the same kicker making **at least one field goal and at least two extra points**. Each marginal is a Poisson probability based on the previous eight recorded appearances, minimum five. A Gaussian copula with fixed correlation **−0.15** is compared against multiplying those same marginals. The two 2024–25 seasons contain **1,013 kicker appearances in 539 games**, with 509 and 504 appearances respectively. Prior inputs use earlier player-weeks only. The formula was fixed before these scores, but the historical archive is exposed, not an independently blinded holdout.

| Metric | Independence | Negative copula | Copula − independence | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.248443 | 0.250138 | +0.001695 | [+0.000846, +0.002589] | 0.000400 |
| Log loss | 0.693176 | 0.697449 | +0.004273 | [+0.002341, +0.006269] | 0.000400 |

Lower is better. Both deteriorations survive Holm adjustment across the two predeclared comparisons. The percentile intervals use 5,000 whole-game resamples and are unadjusted; they do not separately account for repeated kickers across games or date-level dependence. The centered bootstrap p-values have finite simulation resolution.

The event happened **53.80%** of the time; independence predicted **48.89%** and the negative copula **47.55%** on average. The marginal field-goal forecast averaged **80.07%** versus **83.61%** observed; the extra-point forecast averaged **61.22%** versus **64.86%** observed. Marginal underprediction can explain part of the joint error: this test does not identify the true dependence or prove that every negative correlation is wrong. The candidate's [70%,90%] band had only **32** observations, averaging **72.31%** predicted versus **71.88%** observed; this is descriptive and too small to establish calibration.

The records condition on a kicker appearing, do not establish pregame lineup, contract availability or DNP/void rules, and cannot authenticate when historical inputs became available. An extra point is an imperfect proxy for a touchdown and the distributions are simple. No timestamped Kalshi asks, sizes, fees or fills were joined, so there is no market score, paper ROI, or evidence of an executable parlay edge. **Do not promote or wire this equation.**

## Scoreboard and custody

Historical NFL kicker FG1+/PAT2+ joint: copula log loss **0.697449**, Brier **0.250138**, versus independence **0.693176 / 0.248443**; hit **53.80%** vs predicted **47.55%**; model-versus-market log loss and ask ROI unavailable. No priced 750x+ paper tickets or paper hits were produced. Model joint ticket probability and fill-adjusted EV are unavailable; gross break-even before costs is 0.1333% at 750x and 0.1000% at 1000x. Other scoreboard scopes retain their prior results.

Reproduce with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_27768/study.py`. Two synthetic tests passed, covering earlier-only history, duplicate exclusion, copula bounds and Holm correction. [results.json](results.json) contains the exact results and input hashes. The forward gate, sealed outcomes, live databases, protected processes, real-bet data and placement code were untouched. Disk was approximately 21 GB free, below 25 GB; this round produced no bulky derived artifacts to compress. The shared scoreboard contained unrelated working-tree changes, so the scoped entry is saved separately and appended without committing those other edits.
