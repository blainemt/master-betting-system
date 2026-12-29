# Head coach: a better story is not a better prediction

Round 94's rink adjustment for shots did not pass; it had no verified price or pregame roster. This round tested a different scorer question—player hits and blocks—and built a reusable official NHL boxscore extract. The later sample missed the registered 100-game minimum by one game, and no same-direction adjustment cleared its accuracy gate. Next, build complete historical game coverage and pregame roster custody, then freeze a genuinely prospective price test. Do not tune these exposed examples or call the rink effect a betting edge.

## Verdict: NEEDS_FORWARD_DATA; no promotion

The [plan](PREREG.md) was committed as `60adacacc` before the new boxscore collection. Official NHL boxscores returned all **600 sampled regular-season games**: 120 per season from 2021–22 to 2025–26, with **21,592 skater appearances** and no collection errors. The model uses past sampled player games and a shrunken visiting-team-adjusted rink factor. It predicts only skaters who actually appeared, which is hindsight; it is not ready for real pregame picks. The building labels may cover multiple names for a venue, and a venue association is not proof of who scored a play.

Evaluation after the fixed eligibility filter: **1,900 visiting appearances in 113 games** in 2024–25 and **1,651 in 99 games** in 2025–26. Gain below is baseline log loss minus adjusted log loss: positive is better. Intervals resample entire games.

| Stat and floor, normal factor | 2024–25 gain | 2025–26 gain [95% game interval] | BY q in 2025–26 |
|---|---:|---:|---:|
| 1+ hits | −0.001607 | −0.004291 [−0.009851, +0.001428] | 1.000 |
| 2+ hits | −0.003492 | −0.005900 [−0.013413, +0.001523] | 1.000 |
| 1+ blocked shots | +0.000371 | +0.002052 [−0.000707, +0.004893] | 1.000 |
| 2+ blocked shots | +0.002219 | +0.000041 [−0.003549, +0.003840] | 1.000 |

The same-sign block point estimates were positive in both seasons, but every later interval includes zero. The reversed factors also failed to produce a qualifying improvement: all four later-season reverse point estimates were negative. Two reverse-factor comparisons showed adjusted q below 0.10, but these were evidence of **worse** prediction, not an advantage. Sixteen comparisons ran; BH and BY used the registered family of 24, including eight unavailable priced comparisons assigned p=1. This does not correct for the much larger adaptive research history. The [full results](results.json) include all directions, rates and Brier scores. An [independent arithmetic reconstruction](verification.json) matched all 16 point estimates and counts using the same source, but did not independently audit the NHL source or bootstrap.

For 2025–26 1+ hits, actual / baseline / adjusted rates were **57.00% / 62.43% / 61.80%**, and baseline / adjusted log loss **0.616274 / 0.620566**. For 1+ blocks, they were **49.55% / 51.78% / 52.09%**, and log loss **0.634938 / 0.632887**. The latter improvement is uncertain. This historical validation season has been exposed elsewhere; the current 2026–27 historical holdout remains sealed. Team, rink, date, roster and shared-training dependence may not be captured fully by game resampling. Confidence is **high** that the fixed rule did not meet its registered gate; confidence in any market edge is **unknown**.

No independent pregame model forecast was linked to a sized exact-side Kalshi ask and settlement. Model-versus-ask accuracy, actual fill, fee-adjusted ROI and +1¢ stress are **unknown**. These data were not promoted or wired into the model or shadow table.

## Existing forward paper tests

The [local read-only refresh](results/STATUS.md) and [counts](forward_counts.json), at 3:24 PM PT, show **zero internal grades** for the requested tests. This is an incomplete grading record, not proof games have not finished. W1 late: NFL **0/3**, college **0/13**; W1e: **0/3**, **0/19**; W1a2: **0/2**, **0/13**; W1m: **0/49 rungs in 3 games**, **0/212 in 13 games**. Each sport needs at least 40 eligible windy games and the original other conditions. NBA scorekeeper S1L: **0/3,480 rungs in 33 games**; S1P: **0/26 picks in 15 games**, with 150 eligible legs required. N1b: **0 signals and 0 recorded 30-minute follow-ups**, versus 100 signals required. The saved generic price movement is not verified CLV.

Older, overlapping settlement matches in [round 94](../round_94/REPORT.md) reported W1 late NFL 2/2 and college 9/13, and S1L 2,611 rungs / 25 games with model / midpoint log loss **0.460480 / 0.460415**. S1P had 10 wins in 23 picks / 12 games, with saved-ask fee-proxy ROI **−10.70% [−38.67%, +25.30%]** and **−12.57%** under +1¢ stress. Those matches have unresolved eligibility or execution checks, overlap earlier reports, and are not a new result. Midpoint is not an executable ask. No mature forward-test verdict is warranted.

## Parlay readiness and next work

This round built **0** paper 750x+ combinations, collected **0** maker prices and settled **0/0**. Day-wide counts, joint probabilities, payout haircuts and EV are unknown. A gross 750x payout needs a **0.133333%** hit chance to break even before fees; 1000x needs **0.100000%**. Newly independently graded 75–<85% / 85–<95% model legs: **0 / 0**. See the [scoreboard entry](SCOREBOARD_ENTRY.md) for sport and market detail.

Next: resolve the existing grading and settlement custody, acquire complete dated NHL histories with authenticated pregame participation, and test a new rule before future games. Goalie page receipts still need independently verified goalie, team, announcement time and sized same-side quote; do not repeat an unverified page-count audit. [Five ranked ideas and an open claim](IDEAS_AND_CLAIM.md) are local handoffs because shared catalog/playbook edits are outside this round's write scope.

Firecrawl used **0 credits** in this round. The live balance was **56,456** at 3:24 PM PT, above the 15,000 floor; concurrent use may change it. The off-feed collector was alive and untouched. No bets, orders, RFQs, exchange tickets or pushes; no protected pool or sealed historical holdout was opened. No frozen test or live system was altered.
