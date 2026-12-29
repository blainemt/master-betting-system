# Round 27777 — same-player reception and yardage lower tail

## Head-coach review

R27776's fixed goalie copula worsened both loss scores, while miscalibrated marginals and retrospectively known starters limited the lesson about dependence. Older rounds also repeatedly recycled exposed data and reported gate status instead of progress. A substantive individual critique of every earlier report remains unfinished. This round preregistered six ideas and selected the lower-tail equation in the idea bank; only that equation was tested.

## Registered historical result

The question is whether a fixed Clayton copula improves on independent probabilities for **at most two receptions and fewer than 40 receiving yards by the same NFL player**. The equations use the R27767 fixed reception and yardage marginals calculated from the player's preceding eight recorded appearances, minimum five. The coefficient theta=1 was fixed before this comparison; it was not estimated. The preregistration and look were committed as `9f7a72676` before this study accessed outcomes. The comparison counts conservatively as the **second look** on R27767's same-player copula family and exposed sample.

The 2024–25 historical evaluation contains **6,677 recorded player-games in 544 games**: 3,370 player-games in 2024 and 3,307 in 2025. Forecast inputs use earlier player-weeks, including earlier weeks in evaluation seasons. These seasons and underlying marginals were already exposed in prior work; they were held out from this particular fixed equation, not independently blinded. Recorded participation does not establish whether a player or market was knowable before kickoff.

| Metric | Independence | Clayton | Difference | 95% game-cluster CI | Holm-adjusted p |
|---|---:|---:|---:|---|---:|
| Brier | 0.206764 | 0.199826 | −0.006937 | [−0.008080, −0.005817] | 0.000400 |
| Log loss | 0.610570 | 0.585445 | −0.025125 | [−0.029680, −0.020740] | 0.000400 |

Differences are candidate minus baseline; lower is better. Both comparisons survive the two-test Holm correction. The 95% percentile intervals are unadjusted and resample whole games 5,000 times; they do not account separately for repeated players or week-level shocks. Bootstrap p-values have finite-draw resolution.

The joint occurred **3,285/6,677 times (49.20%)**, versus **42.10%** predicted by independence and **46.24%** by Clayton. Receptions-under averaged **51.81% predicted vs 51.62% observed**; yardage-under averaged **70.73% vs 68.10%**. Among 1,293 candidate forecasts in the inclusive 70–90% band, the mean was **79.69% vs 76.72%** observed; this descriptive subset shares games and players. The lower joint error does not establish a correct dependence coefficient: the components are mechanically related, their marginals are imperfect, and independence is a weak comparator.

The historical box scores do not establish pregame availability, timestamped source receipt, listed contract terms or void rules. No matched Kalshi single-leg or combo prices, fees, size or fills were available. **Market log loss, paper ROI and executable ticket EV are unknown; no promotion or live wiring.** A separately registered prospective priced evaluation is required before claiming an edge.

## Custody and scoreboard

[Preregistration](PREREG.md), [study](study.py), [results and source hashes](results.json), and planned and scored ledger entries preserve the fixed comparison. The [scoped scoreboard entry](SCOREBOARD_ENTRY.md) is also appended to the working scoreboard; unrelated existing scoreboard changes are not staged. No 750x+ priced paper ticket or paper hit was created; ticket joint chance, fill and paper ROI are unavailable. Gross fair chances before costs are 0.1333% at 750x and 0.1000% at 1000x.

The A1/A3/A4 as-of coefficient prereg is formally reported but unscored; its existing 30-distinct-slate and coverage requirements remain in force. No fwd_dec3 gate, sealed outcomes, live databases, real-bet data, protected processes or placement code were accessed.

Reproduce with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_27777/study.py`; three synthetic tests passed for the Clayton formula and bounds, prior-only player histories, Holm adjustment and deterministic resampling. The script pins the reused R27767 preparation code to its scored revision. Disk was about 4.3 GB free, below the requested 25 GB trigger; this round created no bulky derived files of its own to compress, and no files were deleted.
