# Round 27781 — opposing-center rebound unders

## Head-coach review

R27780's copula improved one score, but its receiver marginal was miscalibrated and there were no prices. Past rounds too often recycled samples, used weak baselines or substituted status updates for progress. This round tests one registered equation, reports calibration and avoids claiming a market edge. An individual critique of every earlier round remains unfinished. The [preregistration](PREREG.md) lists six candidates and selects only the opposing-center joint.

## Historical test

The preregistration and planned look were committed as `a4e7ee14c` before this study scored outcomes. The idea bank suggests opposing center rebound-pair dependence conditioned on combined three-point volume. This study tests a narrower fixed positive Gaussian copula (rho 0.15) without that conditioning; the bank did not specify this coefficient. The event is both selected centers recording at most nine rebounds. Each side's marginal is a smoothed proportion of the player's prior ten recorded appearances, minimum five; the center with the highest prior mean minutes is selected for each team. The baseline multiplies those same marginals. No coefficient or threshold was fit to the evaluation outcomes.

The evaluation comprises **2,001 games**: 1,013 in season 2024 and 988 in season 2025, spanning October 22, 2024–April 12, 2026. Season 2023 provides earlier history; later player appearances in the evaluation seasons can use earlier evaluation dates. There were no eligible duplicate player-game or player-date rows. The reciprocal-mapping and pairing step excluded 763 eligible player rows where a valid opposite side was not represented; the game sample is therefore selected. Details and the input hash are in [results.json](results.json).

| Metric | Independence | Copula | Copula − independence | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.209981 | 0.209532 | −0.000449 | [−0.001066, +0.000155] | 0.1524 |
| Log loss | 0.609322 | 0.607496 | −0.001826 | [−0.003534, −0.000137] | 0.0716 |

**Neither comparison survives** the two-test Holm correction. The intervals are unadjusted percentiles from 5,000 game resamples, with one pair per game; the log-loss interval excludes zero but its Holm-adjusted p-value does not meet the prespecified criterion. Clustering does not separately account for repeated players, teams or dates. Positive dependence is an assumption and the difference could reflect marginal calibration as well as dependence.

The joint occurred **813/2,001 times (40.63%)**, versus **38.25%** predicted by independence and **39.70%** by the copula. The first side's marginal averaged **61.49%** versus **62.77%** observed; the second averaged **62.16%** versus **64.27%** observed. For 186 candidate predictions in the inclusive 70–90% band, mean p was **77.95%** and observed rate **80.65%**; that descriptive subset is selected and not a separate inferential test.

The archive was previously researched, so these evaluation seasons were not independently blinded. The sample conditions on a recorded appearance, uses retrospective position labels and does not establish pregame availability, settlement terms, or when the data were received. No contemporaneous Kalshi asks, depth, fees or fills were joined. Market log loss, paper ROI and executable value are unavailable. **No promotion or live wiring.**

## Custody and checks

[Study code](study.py), [results](results.json), the planned and scored look records, and [scoreboard entry](SCOREBOARD_ENTRY.md) preserve the design and result. Two synthetic tests passed for the copula bounds, prior-only history, reciprocal pairing and duplicate removal. Reproduce with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_27781/study.py`; source hash is recorded because the source is not frozen by this round. The existing as-of A1/A3/A4 coefficient preregistration remains unfit and unscored, with its 30-slate and coverage gates intact. No fwd_dec3 gate check, sealed outcome, live database, real-bet data, protected process or placement code was accessed.

No priced 750x+ paper ticket or paper hit was produced; joint ticket probability and fill-adjusted ROI remain unavailable. Gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x before costs. The shared scoreboard already has unrelated changes; this round's entry is appended and separately preserved without staging those changes. The filesystem is below 25 GB free; this round created no bulky finished derived files to compress, so no other workers' files were altered and nothing was deleted.
