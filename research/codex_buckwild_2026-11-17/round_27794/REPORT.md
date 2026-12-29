# Round 27794 — defensive-back pass-defense recency

## Head-coach review

R27793 beat a simple Poisson baseline, but its high-probability forecasts missed badly and no market was matched. Previous rounds repeatedly confused exposed replays and status checks with independent evidence. This round preregistered one fixed comparison and reports its full losses, including the result that went the wrong way. A substantive individual critique of all earlier reports remains unfinished.

The [preregistration](PREREG.md) considered six ideas and selected the two-game half-life specified in BLAINE_IDEA_BACKLOG B-FORM-01, adapted to defensive-back passes defended. The other ideas were not tested. This is an unpriced historical comparison, not a causal estimate of a hot streak.

## Historical result

The protocol and planned look were committed as `e9ab2d298` before this round read the input outcome rows. Both models use a negative binomial with variance μ + 0.15μ²; the baseline mean weights up to eight prior recorded appearances equally, while the candidate applies a two-appearance half-life. At least five prior appearances are required. Only strictly earlier player-weeks enter each forecast; 2024 and 2025 supply the evaluation outcomes. The test comprises **7,326 player-games, 544 games and 441 players**; 3,616 player-games were in 2024 and 3,710 in 2025. Input hashes and eligible counts match R27793, and no duplicate player/game or player/week rows required removal. The seasons were already exposed, including the same outcome sample in R27793: these are chronological out-of-fit scores, not independently blinded held-out seasons. This is conservatively sample look 2 of 3.

| Threshold | Metric | Equal-weight baseline | Decay model | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 1+ | Brier | .209992 | .216732 | +.006740 | [+.004758, +.008796] | .000800 |
| 1+ | Log loss | .670928 | .695825 | +.024897 | [+.019132, +.030844] | .000800 |
| 2+ | Brier | .070933 | .073182 | +.002249 | [+.001477, +.003037] | .000800 |
| 2+ | Log loss | .278185 | .291944 | +.013760 | [+.008799, +.018823] | .000800 |

Differences are candidate minus baseline; lower is better. All four prespecified comparisons show deterioration with Holm p < .05; none supports the candidate. The 5,000-draw intervals are unadjusted percentile game-cluster intervals. They preserve within-game dependence but do not separately address repeated players or common week effects, and Holm covers this four-test family rather than the wider adaptive research program.

For 1+, the candidate averaged **28.58%** versus **31.16%** observed. Its inclusive 70–90% band contained **165 player-games**, averaging **74.44%** predicted versus **49.70%** observed. For 2+, candidate mean was **8.63%** versus **7.49%** observed, with no predictions in the 70–90% band. These selected, correlated subsets are descriptive. The archive conditions on recorded appearances and does not establish zero-event completeness, pregame participation, provider revision times or contract settlement semantics.

## Economics and custody

No timestamp-matched Kalshi asks, depth, fills or fees were available. Market log loss, ask-based paper ROI, and the joint and fill-adjusted value of a ticket are unknown. No priced 750x+ paper ticket or hit was produced. Gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x, before costs. **No promotion or live wiring.** The [scoreboard entry](SCOREBOARD_ENTRY.md) records the scoped result; the shared scoreboard contains pre-existing unrelated working-tree modifications, so they were not staged.

The [study](study.py) validates committed preregistration and planned ledger record, checks R27793 source hashes and cohort counts, and refuses a repeat score. Two synthetic tests passed for prior-only weighting, duplicate removal, probabilities and Holm adjustment. An initial synthetic run caught missing-value handling in rolling histories; it was fixed before the first outcome score. [Results](results.json) contain source hashes and all scores; the shared ledger records the scored look.

The existing as-of coefficient preregistration remains unfit and unscored under its original 30 distinct slate and input-coverage requirements. No fwd_dec3 gate check, sealed outcomes, live databases, real-bet data, placement code or protected processes were accessed. The broader settled-leg regrade was not performed in this single-item round. Disk is below 25 GB free; this round made no bulky derived files to compress and did not delete or archive other processes' files.
