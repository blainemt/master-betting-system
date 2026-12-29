The strongest counterargument is decisive: teammate target concentration does not measure shared routes or the joint outcome of two receivers. These selected ticket sides were already studied, and the candidate was worse than the recorded Kalshi ask on both scores. **Verdict: do not promote; confidence: high in the independently checked arithmetic, unknown about the original shared-route hypothesis or any future edge.**

The [protocol](PREREG.md) was committed as `8b3b0af0a` before feature extraction and scoring. As a narrow related diagnostic of the open receiver-overlap idea, we measured how concentrated the other players' targets were in each team's three prior games, controlling for the target player's prior share and short-rest measures. This is a team-target competition proxy, not a route or joint-probability measurement. Prior data receipt times, original prequote availability, and the ticket ask's individual observation time, size and fill are unverified.

Of **73** previously matched receiving-yard and reception sides, **16** were excluded because at least one required prior target value was invalid or missing. The remaining **57** reused exposed real-Kalshi model-versus-recorded-ask-versus-settlement comparisons cover **13 games and 5 game dates**: **54 receiving-yard and 3 reception sides**, with **52 hits**. No game fold failed. The concentration measure ranged from **0.13303 to 0.25849**. These sides overlap round 199 and are not new independent evidence.

The two fixed regularized logistic models used leave-one-game-out folds; other games used for fitting could occur later than the held-out game, making this an exposed retrospective diagnostic, not chronological OOS. Lower scores are better:

| Forecast | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model | 0.80195 | 0.10471 | 0.38730 |
| Recorded Kalshi ask | 0.90754 | 0.06441 | 0.23957 |
| Additive comparator | 0.90850 | 0.08700 | 0.35187 |
| Candidate with concentration | 0.90851 | 0.08699 | 0.35183 |

Candidate minus additive was **−0.00000510 Brier** and **−0.00003860 log loss**, with game-clustered 95% intervals **[−0.00000913, −0.00000146]** and **[−0.00007916, −0.00000940]**. The maximum individual probability change was **0.00013566**. Candidate minus ask was **+0.02259 Brier** and **+0.11226 log loss**, with intervals **[−0.00117, +0.06999]** and **[−0.01632, +0.34717]**. Recorded model minus ask was **+0.04030 Brier** and **+0.14773 log loss**, with intervals **[+0.01634, +0.06783]** and **[+0.03159, +0.25979]**. The descriptive intervals resample games with fitted predictions fixed; they omit refitting, date dependence, selection, repeated ticket rungs and multiple testing. They do not establish a reliable effect or executable value.

[Analysis](analyze.py), [rows with prior-team target counts](rows.jsonl), and [results with input hashes](results.json) retain the calculation. An independent [verification](verify.py) reconstructed inclusion and concentrations, refitted the folds, and checked scores and bootstrap intervals; its [output](verification.json) records the checks. It does not independently authenticate the original ticket receipts, settlements or historical source availability.

CURRENT 6 remains OPEN / WAITING: the grade file SHA-256 is `5c9318ba835c830c894798a75aa2a7e9d1d66c23bfd9964041904247800f15f1`, unchanged from round 192, so it was not rescored. CURRENT 9 remains OPEN / WAITING: checked local filename patterns did not identify the owned unioned historical-tier ledger. CURRENT 4 remains BLOCKED under the newer queue directive. The required printed reliability and frozen clock-paper reports already exist. No November 29 live-ticket settlements were opened for this test. No bets, orders, RFQs, spending, Firecrawl, live-database writes, production changes or promotions occurred.

Next, leave the original joint-route hypothesis open. It needs authenticated prior routes and prequote availability, receiver-pair outcomes and timed, sized joint asks on a separately frozen later cohort, with fees and game/date dependence accounted for. Do not treat this proxy as proof of shared routes or market value.

VERDICT_SUMMARY: DONE with 57 reused exposed real-Kalshi model-versus-ask comparisons across 13 games and 5 game dates, 0 new held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
