# Round 27766 — receiving-yard dispersion

## Head-coach review

R27765 beat a weak normal comparator at some carry thresholds but badly overstated the chance of 5+ carries. Historical scores without market prices are not a betting edge. Earlier rounds repeatedly reused exposed samples or reported gate status as progress. The drill is one registered, fixed comparison, report the failures as well as improvements, and require genuinely forward priced evidence before promotion.

The prereg considered six hypotheses: receiving-yard dispersion, fatigue by coaching rotation, scoring-run decay by clock, same-player rushing/receiving dependence, uncertain starting goalies and rest, and injury-related target concentration. Only the first was tested. R27760 completed the requested NHL grade and historical v3 test, R27761 the college clock comparison, and alt-line lane R74 the player-line reliability curve and frozen haircut; the as-of coefficient protocol requires 30 distinct captured slates. This round did not check the forward gate or access sealed outcomes.

## Fixed equation and results

Registration was committed as `93c39d7f8` before scoring. The idea bank's fixed receiving-yard component uses a standard deviation of 0.64 times the mean. Gamma and normal share that mean and standard deviation. The mean is the previous eight recorded games, requiring five; test seasons 2024–25 are excluded from equation selection and each forecast uses only earlier player-weeks. For each integer threshold, both distributions use a half-yard continuity boundary. Negative actual receiving yards were retained. No calibration or model coefficient was fitted.

The historical sample comprises **6,677 player-games in 544 games**: 3,370 in 2024 and 3,307 in 2025. All three thresholds use the same appearances and are correlated. There were no duplicate player/game or player/week rows after the fixed initial eligibility filter. Six raw weekly files from 2020–25 supplied previous observations. This archive was previously exposed to research and is not an independently blinded cohort.

| Receiving yards | Metric | Normal | Gamma | Gamma − normal | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 20+ | Brier | 0.211646 | 0.206131 | −0.005515 | [−0.006660, −0.004411] | 0.00240 |
| 20+ | Log loss | 0.613457 | 0.602640 | −0.010817 | [−0.013837, −0.007860] | 0.00240 |
| 40+ | Brier | 0.179781 | 0.175810 | −0.003971 | [−0.005090, −0.002879] | 0.00240 |
| 40+ | Log loss | 0.602567 | 0.560689 | −0.041878 | [−0.047860, −0.035882] | 0.00240 |
| 60+ | Brier | 0.122158 | 0.119384 | −0.002774 | [−0.003738, −0.001838] | 0.00240 |
| 60+ | Log loss | 0.430061 | 0.403308 | −0.026753 | [−0.031744, −0.022007] | 0.00240 |

All six comparisons survive Holm across the six prespecified tests. Lower loss is better. The 5,000-draw bootstrap resamples whole games; percentile intervals are unadjusted and do not account for repeated players or shared-week shocks. The bootstrap-sign p-values have finite-draw resolution. The favorable results compare two weak fixed distributions with the same estimated mean and dispersion; they do not show that 0.64 is optimal or that gamma beats a stronger model.

Among gamma predictions in **[70%,90%] inclusive**, the 20+ threshold had **2,019** observations, mean prediction **81.05%**, hit rate **74.05%**; 40+ had **625**, **77.07%** vs **74.88%**; and 60+ had **52**, **73.07%** vs **75.00%**. These are descriptive, correlated subsets. The large 20+ gap is a warning against treating better loss as calibrated or using a haircut selected on these data.

Weekly files condition on a recorded player appearance, not a prospectively frozen contract universe. The study does not verify inactives, injuries, void rules, source receipt times, listed rungs, timestamped Kalshi asks, sizes or fees. No market loss, paper ROI, tradable edge or joint parlay value can be inferred. **No promotion or live wiring.**

## Scoreboard and custody

NFL receiving-yard thresholds 20+/40+/60+: gamma log loss **0.602640 / 0.560689 / 0.403308**, versus normal **0.613457 / 0.602567 / 0.430061**; model-vs-market log loss and ROI at ask unavailable. No priced 750x+ paper tickets or hits were built or graded. Model joint chance, actual fill and paper EV are unavailable; gross 750x/1000x break-even is 0.1333%/0.1000% before costs. Other scoreboard scopes are unchanged.

Reproduce with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_27766/study.py`; two synthetic tests cover prior-only means, duplicate exclusion, negative yards, distributions and Holm. Source hashes and full numbers are in `results.json`. No live DB, real-bet data, sealed outcomes, placement code or protected process was touched. Available disk was about 21 GB, below 25 GB; this round created no bulky derived files to compress. The shared scoreboard already had unrelated working-tree changes; the round entry is also saved separately so the commit includes only this round's addition.
