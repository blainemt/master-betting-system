# Round 27801 — returner joint-opportunity equation

## Coach review

R27800 showed a historical improvement for a fixed punt-return distribution, but that result had no market prices and came from exposed data. Earlier rounds have repeatedly recycled observations and confused predictive comparisons with executable edges. This round preregistered six ideas and tested only the shared return-opportunity equation; a substantive individual review of every previous report remains unfinished.

## Result

**Neither comparison survives the preregistered Holm correction.** On 1,171 player appearances in 532 games across the 2022 and 2023 regular seasons, a fixed negative-dependence equation gave slightly lower loss than independent marginals, but the game-clustered intervals include zero. The sample contains 91 players and overlaps R27800; this is its second conservative recorded look. It remains subject to the three-look family and sample caps.

The test event was a player recording at least one punt return **and** at least one kickoff return. The independent baseline multiplies smoothed event rates from the previous eight recorded appearances, requiring five. The candidate applies a fixed FGM dependence adjustment with theta −0.5 to those same marginals. Earlier seasons and earlier weeks supply each forecast; target-week records do not. This is an illustrative assumed dependence, not an estimate of a real correlation, and it does not test the idea bank's proposed blowout mechanism. The source seasons have been exposed in earlier research, so the scores are chronological out-of-fit, not an untouched blind validation.

| Metric | Independence | Fixed dependence | Candidate − baseline | 95% game-cluster interval | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.136892 | 0.136811 | −0.000081 | [−0.000941, +0.000845] | 0.8578 |
| Log loss | 0.419684 | 0.418442 | −0.001242 | [−0.004028, +0.001690] | 0.7954 |

Lower loss is better. Intervals are unadjusted percentiles from 5,000 game resamples; p-values are centered bootstrap tests, Holm-adjusted across the two registered metrics. Resampling games does not separately account for repeated players or shared weeks. The candidate's mean joint probability was 21.71%, versus 23.35% for independence and 20.75% observed. Only three forecasts fell in the 70–90% candidate band (mean 74.39%, zero hits): far too few for a meaningful reliability conclusion.

The input had 74,045 rows, 3,427 invalid or missing records, and no duplicate player/game or player/week records after validity filtering; 69,447 valid records fell outside evaluation or failed history/eligibility requirements. Missing return counts were excluded rather than treated as zero. Recorded appearance is not evidence of pregame roster availability, and the timing or correction history of the source was not authenticated. Actual prices, fees, depth, fill and settlement terms were not joined. Therefore market loss, paper ROI, priced joint EV and any betting edge are **unavailable**. No model or coefficient is promoted or wired live.

## Custody and remaining work

The [preregistration](PREREG.md) and planned look were committed as `5d4cdffc4` before reading selected outcomes. [Study code](study.py), [results](results.json), and the scored ledger record preserve the fixed design, source hashes and outcome. Three synthetic tests passed for prior-only inputs, missing data, duplicates and probability bounds. The script prevents a second score of this registration.

The existing as-of A1/A3/A4 coefficient preregistration remains unfit and unscored under its original 30-slate and coverage requirements; this report does not change or retire it. The fwd_dec3 gate was not checked. No sealed outcomes, live databases, real-bet data, placement code or protected processes were accessed. No priced 750x+ paper ticket or hit was produced; before fees, fair gross break-even probabilities are 0.1333% at 750x and 0.1000% at 1000x. This study does not establish joint EV. The shared scoreboard has unrelated existing edits, so the [scoped scoreboard entry](SCOREBOARD_ENTRY.md) records this result without overwriting them. Free disk was below 25 GB; this round created no bulky derived files of its own to compress, and no files were deleted.
