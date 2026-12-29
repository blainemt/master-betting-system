# Round 27803 — teammate tackle-under joint probability

## Head-coach review

R27802 improved a historical kickoff-return distribution against a simple baseline, but its 70–90% forecasts were overconfident and there were no matched prices. Earlier rounds too often recycled exposed data, weak controls or status checks as progress. The [preregistration](PREREG.md) lists six ideas and fixes just the same-team under correlation comparison. An individual substantive critique of all prior rounds remains unfinished.

## Result

**The fixed positive-dependence equation did not meet the improvement criterion.** On 1,070 team-game pairs from 544 NFL games, independent marginal under probabilities had Brier 0.174156 and log loss 0.531558; the candidate had Brier 0.174501 and log loss 0.530353. Both game-clustered intervals include zero, and both Holm-adjusted p-values are 0.9318.

| Metric | Independent | Positive dependence | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.174156 | 0.174501 | +0.000344 | [−0.000595, +0.001313] | 0.9318 |
| Log loss | 0.531558 | 0.530353 | −0.001205 | [−0.004513, +0.002030] | 0.9318 |

The two linebackers are selected by the highest prior tackle means among players recorded for each team-game. Each marginal is the smoothed frequency of fewer than six total tackles over up to eight prior appearances, minimum five. The candidate applies a fixed positive FGM dependence coefficient of 0.5; it does not estimate the true correlation. It predicted a joint hit rate of **27.53%**, compared with **25.70%** observed and **25.66%** under independence. The 70–90% candidate band contained only 36 pairs, predicted 74.92% and hit 63.89%; this is descriptive and too small to establish reliability.

The 2024 and 2025 pairs number 529 and 541, respectively, with 193 distinct players. The 4,873 eligible player-games, 544 games and 296 players exactly match R27792's cohort and source hashes. This was the **third and final look on the overlapping linebacker sample** after R27772 and R27792; it is closed. Earlier weeks of the evaluation seasons can enter later predictions, and the archive has been exposed. These are prior-only historical scores, not independent blind validation. The bootstrap resamples entire games 5,000 times; intervals are unadjusted percentiles and p-values are centered and Holm-adjusted across the two registered metrics. It does not separately handle repeated players or common week shocks, nor the wider adaptive search.

Recorded appearances are retrospective and do not establish pregame availability, participation, contract settlement or void rules. No timestamped Kalshi asks, fees, depth or fills were joined, so market log loss, paper ROI and executable correlation value are unavailable. The test does not establish a 750x–1000x ticket edge, and no model is promoted or wired live.

## Custody and checks

The [protocol](PREREG.md) and planned look were committed as `1cd850e6b` before reading the study outcomes. [Study code](study.py) checks that commit, prior source hashes and exact player/game identities before scoring and refuses a second score; [results](results.json) and the scored ledger entry preserve the result. Three synthetic unit tests passed, covering strictly prior history, duplicate exclusion, pair selection, probability arithmetic and Holm adjustment.

The prior A1/A3/A4 as-of coefficient preregistration remains unfit and unscored under its original 30-slate and coverage gates. The fwd_dec3 gate was not checked; no sealed outcomes, live database, real-bet data, placement code or protected process was accessed. The shared scoreboard contains pre-existing unrelated edits; the [scoped scoreboard entry](SCOREBOARD_ENTRY.md) preserves this round's contribution. No priced 750x+ paper tickets were built or settled; joint payout and fill-adjusted EV are unavailable. Fair gross break-even before costs is 0.1333% at 750x and 0.1000% at 1000x. Free disk was approximately 21 GiB, below the requested 25 GiB threshold; this round made no bulky derived files to compress and deleted nothing. The broader regrade and individual review of every previous round were not performed in this single-item round.
