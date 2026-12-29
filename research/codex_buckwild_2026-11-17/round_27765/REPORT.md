# Round 27765 — running-back carries distribution

## Coach review

R27764's quarterback attempt model improved some higher thresholds against a weak normal comparison but worsened the 20+ threshold and showed overconfidence; exposed history without market prices is not a betting edge. Earlier rounds repeatedly reused information and treated status checks as progress. This round fixed one previously untested target and equation before scoring, and reports all prespecified thresholds rather than picking the winners.

The prereg lists six ideas: RB carry dispersion, coach rotation by fatigue, possession and clock, goalie workload by time zone, same-player rushing/receiving dependence, and injury-conditioned target concentration. Only the carry equation was tested. R27760 completed the NHL v2 grade and v3 workload study, R27761 the college live-clock comparison, and alt-line lane R74 the player-line reliability curve and frozen proposed haircut. The as-of coefficient protocol requires 30 distinct slates before fitting; no forward outcome or gate was checked.

## Fixed equation and result

The preregistration and planned look were committed as `43939fe8f` before scoring. The idea-bank RB-carries component sets a coefficient of variation of 0.39. For each eligible RB, both the gamma candidate and normal baseline use that same standard deviation and the mean carries across the previous eight recorded games, requiring at least five. A half-carry continuity correction is applied to each threshold. No coefficient, calibration layer or threshold was fitted or selected after seeing results.

The 2024–25 retrospective test has **1,729 player-games in 543 games** (875 and 854 observations respectively); the 2020–25 weekly files supply earlier history. After eligibility filtering there were no duplicate player/game or player/week rows requiring exclusion. Each threshold uses the same player-games and these thresholds are not independent. The fixed formula was held out from these seasons and features use earlier weeks, but the archives were previously exposed to research and are not an independently blinded test.

| Carries | Metric | Normal | Gamma | Gamma − normal | 95% game-cluster CI | Holm-adjusted p |
|---|---|---:|---:|---:|---|---:|
| 5+ | Brier | 0.127233 | 0.128343 | +0.001110 | [+0.000161, +0.002077] | 0.03999 |
| 5+ | Log loss | 0.397661 | 0.416523 | +0.018862 | [+0.009893, +0.028906] | 0.00240 |
| 10+ | Brier | 0.182977 | 0.182195 | −0.000782 | [−0.001952, +0.000378] | 0.17596 |
| 10+ | Log loss | 0.568770 | 0.559997 | −0.008773 | [−0.013600, −0.004202] | 0.00480 |
| 15+ | Brier | 0.170873 | 0.169092 | −0.001781 | [−0.003047, −0.000435] | 0.02400 |
| 15+ | Log loss | 0.572278 | 0.548525 | −0.023753 | [−0.032363, −0.015784] | 0.00240 |

Lower is better. Holm covers all six registered comparisons, including the statistically supported deterioration at 5+; the 10+ Brier improvement does not survive. The 5,000-draw bootstrap resamples whole games. Percentile intervals are unadjusted and do not separately address players appearing in multiple games or week-level dependence. Bootstrap-sign p-values have finite-draw resolution.

For candidate predictions in **[70%,90%] inclusive**, the 5+ event had 349 observations, mean predicted **81.63%**, observed **65.90%**; 10+ had 586, **81.48%** versus **81.40%**; and 15+ had 98, **75.41%** versus **67.35%**. These are descriptive, correlated, threshold-specific observations. The large lower-threshold gap warns against using this fixed dispersion as a player-line haircut or selecting the favorable threshold after the fact.

The weekly archive conditions on recorded player appearances, not a prospectively frozen roster or verified contract universe. It does not establish injuries, non-participation, void rules, source receipt times or listed market terms. No timestamped Kalshi asks, sizes, fees or actual executions were matched. The model has not been compared to a stronger count model or a market. **No promotion or live wiring.**

## Scoreboard and parlay readiness

NFL RB carry thresholds 5+/10+/15+: gamma log loss **0.416523 / 0.559997 / 0.548525**, versus normal **0.397661 / 0.568770 / 0.572278**; calibration is above. Market log loss and paper ROI at ask are unavailable. No priced 750x+ paper tickets or paper hits were created; model joint probability, fill and actual economics are unavailable. Gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x before fees. This comparison establishes neither EV nor a market edge. Other sports and markets retain their prior scoreboard scope. The shared scoreboard already has unrelated working-tree changes, so this round's exact update is also saved separately for a clean commit.

## Reproduction and custody

`OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_27765/study.py` reproduces the scores from the local CSVs; source hashes and exact results are in `results.json`. Two synthetic tests passed, covering earlier-only history, duplicate-week exclusion, continuity correction, distributions and Holm. No sealed outcomes, live databases, protected processes, real-bet data or placement code were accessed or modified. Disk had approximately 4.2 GB free at reporting, below the 25 GB threshold; this round created no bulky derived files to compress and did not delete files or archive another process's data.
