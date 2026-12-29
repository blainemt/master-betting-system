# Round 119 — exploratory NBA alt-point coefficients

## Head-coach review

Round 118 improved only Brier against a weak college baseline, missed its log-loss significance criterion, and used bootstrap seeds different from the preregistration. Its sample is closed. This round used a distinct earlier NBA player-appearance sample, followed the registered seeds and tested each term against the same baseline. A small unpriced improvement is still not a market edge.

## Verdict: NEEDS_FORWARD_DATA

Recent scoring form improved both proper scores after the eight-comparison Holm adjustment. Back-to-back and the opponent scoring-allowed proxy did not. Coaching could not be estimated because a dated historical coaching source was not established. The exposed encoded 2023 season supplied **39,136 manufactured 10+ and 20+ points events from 958 games**, in five monthly evaluation folds, December 2023 through April 2024. November provided initial training, and was not scored. Each month was fit on earlier games with the registered two-calendar-day boundary. The season had been used as initialization for earlier studies; it is not a blind holdout. This counts as a second identified look in the existing NBA alt-point coefficient families, not a reset of their caps.

Candidate minus baseline is below; negative favors the candidate. The intervals are unadjusted 95% whole-game bootstrap intervals; p-values are Holm-adjusted across all eight planned term-by-score comparisons, including unavailable coaching as p=1.

| Term | Log-loss difference [95% game CI] | Holm p | Brier difference [95% game CI] | Holm p |
|---|---:|---:|---:|---:|
| Back-to-back | +0.000032 [−0.000004, +0.000068] | 0.449 | +0.000006 [−0.000007, +0.000019] | 1.000 |
| EWM3 form | **−0.000320 [−0.000390, −0.000250]** | **0.0016** | **−0.000117 [−0.000141, −0.000093]** | **0.0016** |
| Opponent allowed proxy | +0.000023 [−0.000030, +0.000074] | 1.000 | +0.000017 [−0.000002, +0.000036] | 0.439 |
| Coaching | unavailable | — | unavailable | — |

The common baseline log loss was **0.391102** and Brier **0.124344**; the form candidate scored **0.390782** and **0.124227**. Last-fold training coefficients on the logit scale were **−0.0112** for back-to-back (95% training-game-bootstrap CI **[−0.0753, +0.0334]**), **+0.1719** for form (**[+0.1383, +0.2059]**) and **+0.0132** for matchup (**[−0.0310, +0.0547]**). Each interval had 200 successful refits. Coefficients are ridge-shrunk, conditional associations, not causal or direct probability-point effects. [Results](results.json) provide all folds and counts.

## Limits and custody

The retrospective source cannot authenticate pregame receipt, corrections, lineups, actual contracts or complete game participation. The back-to-back flag uses recorded team appearances as a calendar proxy. Opponent allowed sums the recorded players' points, which may omit players and combines defense, pace and opponent strength. The normal baseline is simple; predictions condition on an appearance. YES and NO are exact complements and count as one event, not independent tests. Whole-game score intervals condition on fitted predictions and do not address all repeated players, teams, dates, fit uncertainty or the broader adaptive search.

There are no matched Kalshi asks, fees, fills or verified settlement rules, so market log loss, price stress, paper ROI and 750x+ ticket EV are unknown. No ticket was built or graded and no model was promoted or wired live. A next test needs a genuinely independent, timestamped and priced forward cohort with a stronger baseline and verified coaching information; do not reopen a closed sample or bypass its gate.

The [protocol](PREREG.md) was committed as `d129bc9be`, and the planned exploratory look was appended to the shared ledger before historical outcomes were opened. The [scorer](study.py), [synthetic tests](test_study.py), and local planned record were committed as `46fbf0d4a` before the single scoring run. Four synthetic tests passed for target and previous-day isolation, game mapping/date conflicts, fit and Holm arithmetic, monthly boundary, and complementary probabilities. They are software checks rather than proof of historical availability. The [look records](LOOK_RECORDS.jsonl) preserve the planned and scored entries; the shared ledger also contains unrelated uncommitted work, which was preserved. No forward gate, sealed cohort, live database, real-bet file, placement code or protected process was accessed. There is no new market scoreboard result.
