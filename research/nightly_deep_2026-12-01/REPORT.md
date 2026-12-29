# Nightly deep pass — December 1, 2026 Pacific

No promotion or rollback. The new referee experiment is a negative exposed diagnostic, not a certified betting result. The standard Nov 30 paper freeze was not found, and individual leg quote timestamps for the two real tickets could not be authenticated to the prior calibration preregs' standard. Those gaps materially limit this pass. Loss differences are first probability minus ask: negative is better. Log loss clips to [.001,.999].

## Grading

`data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-30/` does not exist, and the checked paper and research paths did not reveal a substitute frozen candidate set. The `daily_grading_2026-11-30` run happened that morning; its `frozen_grade.log` says **0 legs**, so it is not a grade of the Nov 30 evening slate. Its iteration step also timed out (rc 124). No Nov 30 paper sample, NFL/college paper legs, or corresponding broad paper market table can be claimed from these sources.

The two Nov 30 real NBA parlays are in `data/real_bets/` and the ledger. The public market-status query returned binary results for all 44 unique ticket sides across three games; the 14-leg ticket is a subset of the 44-leg ticket. The following replays **current** `engine.alt_ladder.cal_prob` on the saved model probabilities and same-side recorded asks; these mapped values were not the uncalibrated probabilities actually shown in the tickets. The receipt was committed before tip, but its individual leg quote observation times and contemporaneous mapping issuance are not independently established. This is an exploratory selected-ticket replay, not a preregistered test or a set of single-leg fills. Ten thousand paired game-cluster bootstrap draws; three games is very weak support and all games are one date.

| NBA prop market | Unique sides / games | Mapping − ask Brier [95% game CI] | Mapping − ask log loss [95% game CI] |
|---|---:|---:|---:|
| 3-point | 14 / 3 | +0.000002 [−0.000216, +0.000371] | +0.000228 [−0.001085, +0.002168] |
| assists | 4 / 3 | −0.000106 [−0.000358, 0] | −0.000206 [−0.001121, +0.000149] |
| points | 7 / 3 | +0.000040 [−0.001249, +0.001103] | +0.000300 [−0.003803, +0.003736] |
| rebounds | 19 / 3 | +0.000294 [+0.000148, +0.000384] | +0.001231 [+0.000761, +0.001631] |

Rebounds is a **three-game exploratory warning**, not a validated degradation or a standalone rollback test. Same-game rungs are dependent and these market slices were not multiplicity-adjusted. See [ticket receipts and calculations](ticket_results.json).

The ledger records both A14 and BIG44 as losing: stakes all-in $2.4972 and $1.2448, returns $0, total $3.7420, realized **−100% ROI on all-in cost**. These are combo fills, not 44 separate single-leg fills; their quoted leg asks are benchmarks, not paid leg prices, so leg-level realized ROI cannot be recovered. The later $0.9726 NFL combo is for Dec 6–7 and was still open in the ledger; it is not included in the Nov 30 settled ROI. No independently verified complete inventory of earlier multi-day real tickets was available in this pass.

The updated recorder grade derives results from final scores after rule checks and uses actual T−60 side asks, multiple strikes and both sides. It is a separate retrospective cohort, not native settlement receipts or issued model forecasts. Current NBA/NHL game-line production mapping equals ask, so the differences and game CIs are exactly zero by construction:

| Recorder game market | Sides / games | Production − ask Brier / log loss |
|---|---:|---:|
| NBA spread | 458 / 7 | 0 / 0 |
| NBA total | 406 / 7 | 0 / 0 |
| NHL spread | 48 / 6 | 0 / 0 |
| NHL total | 108 / 6 | 0 / 0 |

[Recorder results](recorder_results.json) include the raw reconstructed model vs ask and 10,000 game-cluster intervals. All 1,020 Nov 30 rows passed T−60 timing and paired YES/NO result checks, but that verifies quote timing and score-based labels, not independent model-probability issuance. NHL reconstructed totals Brier was +0.00658 [+0.00025, +0.01289] over six games; its log-loss interval spans zero. Flag this single-score, one-date exploratory result rather than interpreting it as live-mapping deterioration.

## Prereg scoring

The Nov 29 v1/v2 calibration rules were committed at 01:00:08 / 01:03:14 PT on Nov 29; the Nov 30 v1/v2 rules at 01:08:58 / 01:11:36 PT on Nov 30. We retained the prior pass's authenticated Nov 29 paper evaluation for the two Nov 29 sets. For all four sets, no additional qualifying Nov 30 **primary paper** cases could be scored in the checked sources. Absence of a local freeze does not prove no other archive exists. Four NBA/NHL spread/total cells in each set have no authenticated post-freeze model-and-ask pair in the located paper source; postgame reconstructions do not qualify. NFL high-prop has no located qualifying Nov 30 paper pairs either.

For the prior authenticated Nov 29 paper sample, production equals ask in the high buckets, so candidate−production = candidate−ask. Results below reproduce [the previous scoring](../nightly_deep_2026-11-30/score_results.json), not independent new evidence; both Nov 29 sets receive all Nov 29 eligible cases. One observed date means date-cluster CI and date-based p-values are unavailable.

| Set / bucket | Sides / games | Brier difference [game CI] | Log-loss difference [game CI] |
|---|---:|---:|---:|
| Nov 29 v1 / NBA high prop | 39 / 8 | −0.00024 [−0.00698, +0.00209] | −0.00054 [−0.02555, +0.00986] |
| Nov 29 v2 / NBA high prop | 39 / 8 | +0.00049 [−0.00507, +0.00396] | +0.00127 [−0.01832, +0.01094] |
| Nov 29 v1 and v2 / NFL high prop, each | 85 / 4 | +0.00094 [−0.00255, +0.00339] | +0.00441 [−0.00686, +0.01230] |

For completeness, the nine NBA high-prop sides from the Nov 30 real-ticket receipts give an **ineligible sensitivity**: v1 Nov 29 candidate−production/ask Brier −0.00149 [−0.01399, +0.00219], LL −0.02071 [−0.15359, +0.01751]; Nov 29 v2 −0.00116 [−0.01031, +0.00153], LL −0.01637 [−0.11755, +0.01271]; either Nov 30 set −0.00138 [−0.01363, +0.00224], LL −0.01995 [−0.15035, +0.01765]. These ticket sides are separate from the primary paper cohort, and the missing precise leg quote timestamps and immutable mapping custody mean they do not satisfy the specified admission rule. [Scoring code and full cells](prereg_results.json).

All four calibration sets require at least 30 dates and 100 games **per cell**, both loss intervals below zero and 12-test within-set Holm correction; the Nov 29 v2, Nov 30 v1 and Nov 30 v2 also require their respective two-, three- and four-set correction. Missing tests count as p=1. The available authenticated data fall far short and primary date-based corrected p-values cannot be estimated. No promotion. The unavailability of a correction is not a p-value of zero or a successful test.

The Nov 29 road-trip × early-tip and Nov 30 goalie rebound × skater shot-share experiments require before-quote feature and prediction receipts; none were established for newly settled games in the checked extracts. Neither can be assigned a numerical forward effect, CI, or Holm result from a reconstructed market row. They remain open coverage failures, not measured nulls. Broader archives were not exhaustively searched.

## Health/Rollbacks

The updated analysis reuses last night's reconstruction, recorder, paper-blend and college-replay methods. Latest windows are the seven most recent **observed** dates; prior windows are the preceding seven when available. Date-cluster 95% intervals use 3,000 paired draws, with independent resampling for latest-minus-prior. Numbers below are model−ask; current production paper mapping is replayed rather than demonstrated issued. Reconstructed game and college forecasts are exposed, retrospective diagnostics, not sealed OOS. Results are unadjusted across monitored cells; intervals should be read as warnings, not certification. [Full health results](analysis_results.json) include prior-window intervals and hashes; [walk-forward results](walkforward_results.json) include date lists and earlier-only fitted weights.

| Scope / sport / market | Latest n; date coverage | Brier [date CI] | Log loss [date CI] | Prior Brier / LL |
|---|---|---|---|---|
| Paper NBA props | 11,476; Nov 22–29 | −0.00025 [−0.00049, −0.00003] | −0.00080 [−0.00140, −0.00023] | +0.00016 / +0.00032 |
| Paper NHL props | 2,063; Nov 22–29 | −0.00063 [−0.00129, −0.00006] | −0.00251 [−0.00407, −0.00105] | +0.00001 / −0.00020 |
| Paper NFL props | 2,345; Nov 19–29 | 0 [0, 0] | 0 [0, 0] | 0 / 0 |
| Paper NFL game | 604; Nov 19–29 | 0 [0, 0] | 0 [0, 0] | 0 / 0 |
| Reconstructed NBA spread | 3,620; Nov 23–30 | +0.01675 [−0.00135, +0.03317] | +0.03855 [−0.00829, +0.08181] | +0.00448 / +0.00950 |
| Reconstructed NBA total | 3,190; Nov 23–30 | +0.00606 [−0.01119, +0.01912] | +0.01144 [−0.03643, +0.04715] | +0.03037 / +0.08222 |
| Reconstructed NHL spread | 464; Nov 23–30 | +0.00203 [−0.00423, +0.00737] | +0.00553 [−0.01030, +0.02003] | +0.00638 / +0.01527 |
| Reconstructed NHL total | 1,044; Nov 23–30 | +0.00085 [−0.00216, +0.00663] | +0.00096 [−0.00545, +0.01420] | +0.00004 / +0.00175 |
| CBB replay spread | 3,845; Nov 21–27 | +0.01070 [+0.00445, +0.01701] | +0.02879 [+0.01162, +0.04496] | +0.01398 / +0.03998 |
| CBB replay total | 5,416; Nov 21–27 | +0.00513 [+0.00022, +0.00886] | +0.01482 [+0.00298, +0.02446] | +0.00449 / +0.00860 |
| CBB replay winner | 592; Nov 21–27 | +0.01670 [+0.00654, +0.02576] | +0.04406 [+0.01721, +0.06830] | +0.00599 / +0.02863 |
| CFB replay spread | 2,268; Nov 18–27 | +0.00769 [+0.00503, +0.02849] | +0.02308 [+0.01749, +0.06167] | +0.01397 / +0.03326 |
| CFB replay total | 1,577; Nov 18–27 | +0.00395 [−0.02317, +0.01113] | +0.01229 [−0.05952, +0.03063] | +0.01610 / +0.03798 |
| CFB replay winner | 154; Nov 18–27 | +0.01433 [+0.00791, +0.06497] | +0.03544 [+0.01206, +0.17160] | +0.01350 / +0.02738 |

The NBA spread's latest-minus-prior Brier is +0.01226 [−0.01251, +0.03593] and LL +0.02905 [−0.03752, +0.09215]; neither its latest-vs-ask nor change-from-prior interval now excludes zero. NBA reconstructed total **improved** vs its prior window: Brier −0.02432 [−0.04546, −0.00621], LL −0.07078 [−0.12972, −0.01954]. CBB spread/total/winner and CFB spread/winner remain above ask on both date intervals, on the old exposed college replay. The newest matched college replay ends Nov 27, so these cannot establish Nov 30 college health. The latest ticker-selected paper data stop Nov 29; the NFL production zeros reflect ask fallback, not predictive skill. An earlier-only fitted NFL prop blend scored +0.00235 [+0.00044, +0.00482] Brier and +0.00583 [+0.00193, +0.01246] LL versus ask, 1,098 sides on just three dates; it is not the deployed NFL rule. NBA/NHL game paper folds were unavailable.

The registry and prior college/game-line evaluators were reviewed as source context; no fresh independently issued Nov 30 college/NFL forecast and exact ask cohort was established. Active registry `current.json` points to `honest-selected-20261105-v3`; the previous operational certificate audit found zero certificates. No rollback: the significant warnings above involve exposed replays, an unfrozen challenger, an unvalidated one-day sample, or mapped values replayed after the fact; none establishes independently issued post-promotion live-mapping deterioration under the requested gate.

## Calibration refits/preregs

[December 1 calibration prereg](CALIBRATION_PREREG.md) and [exact frozen fits](frozen_refits.json) were committed at 01:09:00 PT, before Dec 1 games. No evaluation or promotion uses their training outcomes. Refreshed NBA/NHL game weights use recorder prices through Nov 30; prop training still ends Nov 29, and college training ends Nov 27. The latter is included because locally available, but college has no existing `cal_prob` production cell.

| Cell | Fixed candidate | Training sides / games |
|---|---|---:|
| NBA spread / total | w = 0.00 / 0.00 | 16,265 / 248; 14,379 / 248 |
| NHL spread / total | w = 0.12 / 0.94 | 1,904 / 238; 4,284 / 238 |
| NBA raw p ≥ .95 prop | intercept −0.03075245, slope 0.90725169 | 229 / 48 |
| NFL raw p .80–.90 prop | intercept +0.01863158, slope 0.93533543 | 492 / 18 |
| CBB spread / total / winner | w = .05 / .19 / .00 | 14,238 / 1,140; 19,008 / 1,145; 2,016 / 1,034 |
| CFB spread / total / winner | w = .00 / .00 / .00 | 14,528 / 819; 9,897 / 831; 1,036 / 660 |

`w` blends capped model p toward same-side ask; the prop coefficients transform logit(ask). The prereg fixes 24 within-set score tests, Holm, five-set correction, minimum 100 games and 30 dates, authenticated prospective observations and post-freeze settlement. Identical ask-only rules cannot demonstrate an improvement. The refit script and JSON include source hashes and limitations.

## Experiment

The [CBB official crew foul-tendency prereg](EXPERIMENT_PREREG.md) was committed at 01:03:58 PT **before** scoring. Before registration the local coverage check found 985 cached official crews among 2,101 distinct priced CBB total replay games. After excluding incomplete boxes and requiring at least three prior observed games for each official, 508 games across 20 dates remained. The coefficient is for a 10-foul increase in prior crew tendency, controlling for logit of recorded ask. Training contains 183 games / 10 dates; the later chronological evaluation has 325 games / 10 dates, with coefficients refit only on earlier dates. Crew assignments came from retrospective summaries, so prequote availability is unproved and this is an exposed diagnostic. Historical candle offers are actual recorded Kalshi asks but have no size or fill proof and starts come from retrospectively retrieved schedules.

The initial in-sample coefficient is +0.285 [−0.602, +1.130] with a game-bootstrap 95% CI; the descriptive later-outcome fit is −0.239 [−1.132, +0.560]. The latter is fit on later results to describe association, not a prospective prediction. Expanding prior-only coefficients range from +0.285 to −0.245. Against the baseline model without the crew factor, later candidate−baseline Brier is +0.00065 [−0.00025, +0.00162] and LL +0.00131 [−0.00053, +0.00318] by game. Against ask, later Brier is +0.00349 [−0.00117, +0.00814] and LL +0.00701 [−0.00247, +0.01633] by game. The four two-sided date-bootstrap Holm-adjusted p-values are 0.0288–0.0294 **in the direction of worse loss**, not the direction required for promotion; only ten dates and game-cluster intervals include zero. The fixed candidate ≥ ask + 4¢ rule selected 6 hypothetical YES contracts, 3 hits, estimated ROI +3.81% after rounded per-contract taker fees; no fill is claimed and six bets cannot establish profitability. See [coefficient, intervals, corrected tests and selections](experiment_results.json) and [predictions](experiment_predictions.csv). Zero independently authenticated future cases were located; no promotion.

Verification checked 1,020 new recorder sides, 510 complementary pairs, pregame quote timing, ask-only production mapping, ticket deduplication and fit/prediction consistency. `tests/test_alt_ladder.py`: 10 passed. No bets, RFQs, spend, Firecrawl, pushes, live-daemon changes, or live database writes. The scoreboard and idea backlog updates were committed using an isolated index to avoid staging concurrent edits; the other bots' working changes were preserved.

COMMITS: 3046a796a, fc32a0e91, 717f37a71, b63280ab4

NIGHTLY_SUMMARY: promoted=none; rolled_back=none; flagged=CBB spread total winner replay, CFB spread winner replay, NFL fitted prop blend, NBA ticket rebounds, NHL reconstructed total Brier; key_learning=The exposed 325-game CBB referee challenger scored +0.00349 Brier and +0.00701 log loss versus recorded asks; confidence=moderate
