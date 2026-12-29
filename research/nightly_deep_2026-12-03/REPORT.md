# Nightly deep pass — December 3, 2026 Pacific

No promotion and no rollback. Differences below are candidate or model minus the same-side ask; negative Brier or log loss is better. Log loss clips probabilities to [.001,.999]. Recorded asks are price benchmarks, not proof of an individual-leg fill. All one-date and exposed diagnostics are exploratory; game clustering does not supply date-level replication.

## Grading (Dec 2)

The ledger records **18 tickets**, all settled losses: total all-in cost **$18.9531**, payout **$0**, net **−$18.9531**, realized ticket ROI **−100.00%**. This uses the corrected 8:15 PM entry, not its superseded subtotal. It is combo-fill ROI, not a hypothetical single-leg strategy. [Calculation](ledger_results.json).

The 18 located ticket receipts contain 287 distinct NBA/NHL ticker-sides; 286 have binary native settlement and one Towns market settled scalar and is excluded. The table reapplies the current `cal_prob` mapping after `serve_p_or_none` to saved model p and the recorded selected-side `live_ask`; where a side repeats across receipts the lexicographically first receipt is retained. Some NO `ask_at_place` fields are YES-side asks, so they are not used as NO asks. Exact leg quote timing and the mapping originally issued at that quote are not independently authenticated, and the selected tickets were not preregistered as this performance test. Clusters are games, with 10,000 paired bootstrap draws. [Receipts, labels and results](ticket_results.json).

| Sport / market | Sides / games | Production − ask Brier [game CI] | Production − ask log loss [game CI] |
|---|---:|---:|---:|
| nba / KXNBA3PT | 64 / 8 | -0.00065 [-0.00134, +0.00020] | -0.00159 [-0.00344, +0.00061] |
| nba / KXNBAAST | 80 / 10 | -0.00042 [-0.00097, +0.00031] | -0.00022 [-0.00141, +0.00131] |
| nba / KXNBAPTS | 60 / 8 | +0.00049 [-0.00076, +0.00236] | +0.00109 [-0.00175, +0.00527] |
| nba / KXNBAREB | 56 / 8 | +0.00046 [-0.00101, +0.00225] | +0.00191 [-0.00288, +0.00778] |
| nhl / KXNHLPTS | 26 / 3 | +0.00199 [-0.00230, +0.00327] | +0.00513 [-0.00407, +0.00691] |

The forward tracker imported the pre-tip, filtered Dec 2 YES pools into its seed after the slate; it is a selected diagnostic, not a preregistered prospective test. It contains 146 binary settled rows: 71 NBA rows in two games and 75 CBB rows in 11 games. The `cal_p` in the NBA rows is the tracker's rounded alt-ladder output; CBB `cal_p` is its separate reliability rule, not a promoted `cal_prob` cell. CBB market/team identity has not been independently audited. The following uses the seed's saved p and ask; CIs with only two NBA games are particularly unstable. [Tracker scoring](ticket_results.json).

| Sport / market, tracker rule | Sides / games | Tracker p − ask Brier [game CI] | Tracker p − ask log loss [game CI] |
|---|---:|---:|---:|
| nba / player_assists | 14 / 2 | -0.00643 [-0.00938, -0.00113] | -0.01677 [-0.02627, +0.00032] |
| nba / player_points | 16 / 2 | +0.00507 [+0.00240, +0.00852] | +0.01655 [+0.00835, +0.02709] |
| nba / player_rebounds | 23 / 2 | -0.00222 [-0.00280, -0.00132] | -0.00780 [-0.01049, -0.00361] |
| nba / player_threes | 18 / 2 | +0.00155 [-0.00092, +0.00402] | +0.00484 [-0.00046, +0.01013] |
| ncaab / moneyline | 9 / 9 | -0.01868 [-0.07243, +0.02051] | -0.03537 [-0.16530, +0.06361] |
| ncaab / spread | 20 / 8 | -0.00388 [-0.02877, +0.02100] | -0.00392 [-0.06582, +0.05700] |
| ncaab / total | 46 / 11 | +0.01166 [+0.00815, +0.01603] | +0.04588 [+0.03358, +0.06104] |

The quote-time logger's only located snapshot was at 10:18 PM PT Dec 2 and all 2,182 rows have Dec 3 game dates: it did not capture the Dec 2 slate. The Dec 2 morning `daily_grading` log says **0 frozen legs**, and no separate Dec 2 paper freeze was found in the checked paper path. Absence here does not prove every archive was searched.

Recorder T−60 final-score-derived outcomes are a different population with both sides and multiple strikes, not native settlement receipts or contemporaneously issued reconstructed p. Production NBA/NHL game-line weights are zero, so production−ask and both CIs equal zero by construction. [Recorder details](recorder_results.json).

| Recorder market | Sides / games | Reconstructed − ask Brier [game CI] | Reconstructed − ask log loss [game CI] |
|---|---:|---:|---:|
| nba / SPREAD | 724 / 11 | -0.00466 [-0.02351, +0.01345] | -0.01331 [-0.06766, +0.03271] |
| nba / TOTAL | 638 / 11 | +0.02934 [-0.02244, +0.08731] | +0.09921 [-0.05428, +0.28328] |
| nhl / SPREAD | 24 / 3 | +0.00726 [+0.00410, +0.01059] | +0.01482 [+0.00728, +0.02088] |
| nhl / TOTAL | 54 / 3 | +0.00585 [-0.01787, +0.02160] | +0.01260 [-0.05248, +0.06044] |

## Prereg scoring

The Dec 1 calibration freeze is `fc32a0e91` at 01:09:00 PT Dec 1; the Dec 2 freeze is `acc3dad6c` at 01:30:17 PT Dec 2. We matched earliest post-freeze YES shadow model/ask observations to native binary settlement. The candidate rule is **calculated afterward** from those observations; no independently issued candidate prediction was located, and contract/team identity is not independently audited. These are matching-input sensitivities, not qualifying issued forecasts or evidence of fills. In particular, the 60 Dec 2 games below must not be confused with the separately guarded CBB freeze: round 441 accounted for 54 priced games, accepted 20, and retained 34 exclusions. We do not override those exclusions or claim these 60 are 60 accepted games. [Shadow matching, skips, intervals and multiplicity](cbb_prereg_results.json); [receipts](cbb_prereg_receipts.json.gz).

| Calibration freeze / CBB cell | Sides / games / PT dates | Candidate − ask Brier [game CI] | Candidate − ask log loss [game CI] |
|---|---:|---:|---:|
| 2026-12-01 / spread | 1533 / 111 / 2 | -0.00216 [-0.00310, -0.00131] | -0.01934 [-0.03072, -0.00991] |
| 2026-12-01 / total | 1874 / 111 / 2 | -0.00990 [-0.01640, -0.00444] | -0.07162 [-0.12263, -0.02995] |
| 2026-12-01 / winner | 206 / 111 / 2 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| 2026-12-02 / spread | 773 / 60 / 1 | -0.00039 [-0.00140, +0.00056] | -0.00483 [-0.01553, +0.00148] |
| 2026-12-02 / total | 978 / 60 / 1 | +0.00059 [-0.00107, +0.00222] | +0.00119 [-0.00376, +0.00580] |
| 2026-12-02 / winner | 112 / 60 / 1 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |

College has no defined current alt-ladder production comparator, so ask is the specified comparison. Each cell requires **100 games and 30 dates**. The Dec 1 matched-input sensitivity has 111 games on two dates in each cell; the Dec 2 sensitivity has 60 games on one date in each cell. Independently issued candidate forecasts located: **0** for these matched samples. The game counts are upper bounds before identity/custody exclusions, not qualifying primary counts. The winner candidate has w=0 and is ask-identical.

The Dec 1 set specifies 24 one-sided tests, Holm and a five-set multiplier; the Dec 2 set specifies 24 tests and a six-set multiplier; unobserved tests count p=1. The two-date uncentered percentile resampling yields empirical zero tail frequency for both spread and total endpoints even after those multipliers, but two dates cannot estimate a credible date distribution and the required issuance and 30-date gates fail. The one-date set has no date CI and unavailable tests count p=1. No corrected significance or promotion is claimed from these diagnostic frequencies.

For **Nov 29 v1/v2**, the earlier authenticated Nov 29 paper sample remains NBA high prop **39 sides / 8 games / 1 date** and NFL high prop **85 / 4 / 1**, separately for both sets; no additional qualifying high-bucket primary observations were located. Against both production and ask, Nov 29 v1 NBA Brier −0.00024 [−0.00698, +0.00209] and log loss −0.00054 [−0.02555, +0.00986]; v2 +0.00049 [−0.00507, +0.00396] and +0.00127 [−0.01832, +0.01094]. Both NFL rules give +0.00094 [−0.00255, +0.00339] and +0.00441 [−0.00686, +0.01230]. These are the earlier paper scoring, not newly independent evidence. [Original calculations](../nightly_deep_2026-11-30/score_results.json).

For **Nov 30 v1/v2**, no qualifying unselected primary paper sides were located; neither has an authenticated game-line model/ask pair in the checked sources. The Dec 1 and Dec 2 calibration sets likewise have no qualifying NBA/NHL game, NBA/NFL high-prop, or CFB primary pair located; the Dec 2 forward seed contains zero NBA raw p≥.95 cases. All older game-line cells with only retrospective reconstruction remain unavailable. The four Nov 29/30 sets have 12 one-sided endpoints per set and their frozen set multipliers are respectively 1, 2, 3 and 4; missing tests count p=1. Each has a 100-game / 30-date per-cell gate, and no valid date-cluster significance is available from the one-date paper sample. The older Nov 30/Dec 1 selected-ticket sensitivities remain separate and ineligible; the Dec 2 selected-ticket high-bucket sensitivity contains zero eligible NBA sides. [Ticket sensitivity](prereg_results.json).

For the Nov 29 road-trip × early-tip experiment, Nov 30 goalie rebound × skater share experiment, Dec 1 crew-foul experiment, and Dec 2 tempo-mismatch experiment, **0 independently authenticated post-freeze feature-plus-prediction records** were located in the checked sources. Their forward effects, CIs and Holm results are unavailable, not zero-valued effects. Road-trip uses two Holm endpoints and requires sufficient independent games; goalie, crew and tempo use four tests, with the latter three requiring 100 games / 30 dates. The prior historical experiments remain exposed. This is a scoped archive check, not a repository-wide proof that no receipt exists. No promotion.

## Health/Rollbacks

Latest and prior windows are the most recent seven observed game dates each; date-cluster intervals use 3,000 resamples. Game-line p is reconstructed retrospectively; paper p is a replay of the current mapping on previously frozen selected rows. These are not independently issued fresh live forecasts. College rows are the previous pass's already exposed replay because its original replay parquet is now absent; their data end Nov 27. Warnings are unadjusted for monitoring multiplicity. [Current calculations](analysis_results.json); [previous college replay](../nightly_deep_2026-12-02/analysis_results.json); [earlier-only paper blends](walkforward_results.json).

| Scope / sport / market | Latest sides; date range | Model − ask Brier [date CI] | Model − ask log loss [date CI] | Prior Brier / log loss |
|---|---:|---:|---:|---:|
| paper / nba / prop | 11476; 2026-11-22–2026-11-29 | -0.00017 [-0.00042, +0.00004] | -0.00048 [-0.00112, +0.00005] | +0.00020 / +0.00049 |
| paper / nfl / game | 604; 2026-11-19–2026-11-29 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] | +0.00000 / +0.00000 |
| paper / nfl / prop | 2345; 2026-11-19–2026-11-29 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] | +0.00000 / +0.00000 |
| paper / nhl / prop | 2063; 2026-11-22–2026-11-29 | -0.00052 [-0.00123, +0.00005] | -0.00173 [-0.00359, -0.00022] | +0.00006 / +0.00007 |
| reconstructed / nba / SPREAD | 4012; 2026-11-25–2026-12-02 | +0.01136 [-0.00449, +0.02876] | +0.02906 [-0.00994, +0.07261] | +0.01458 / +0.03404 |
| reconstructed / nba / TOTAL | 3538; 2026-11-25–2026-12-02 | +0.01064 [-0.00724, +0.02307] | +0.02697 [-0.02770, +0.06718] | +0.03004 / +0.08307 |
| reconstructed / nhl / SPREAD | 496; 2026-11-25–2026-12-02 | +0.00600 [-0.00034, +0.01253] | +0.01488 [-0.00220, +0.03070] | +0.00736 / +0.02137 |
| reconstructed / nhl / TOTAL | 1116; 2026-11-25–2026-12-02 | -0.00135 [-0.00373, +0.00205] | -0.00477 [-0.00981, +0.00103] | +0.00131 / +0.00522 |
| college_replay / cbb / spread | 3845; 2026-11-21–2026-11-27 | +0.01070 [+0.00445, +0.01701] | +0.02879 [+0.01162, +0.04496] | +0.01398 / +0.03998 |
| college_replay / cbb / total | 5416; 2026-11-21–2026-11-27 | +0.00513 [+0.00022, +0.00886] | +0.01482 [+0.00298, +0.02446] | +0.00449 / +0.00860 |
| college_replay / cbb / winner | 592; 2026-11-21–2026-11-27 | +0.01670 [+0.00654, +0.02576] | +0.04406 [+0.01721, +0.06830] | +0.00599 / +0.02863 |
| college_replay / cfb / spread | 2268; 2026-11-18–2026-11-27 | +0.00769 [+0.00503, +0.02849] | +0.02308 [+0.01749, +0.06167] | +0.01397 / +0.03326 |
| college_replay / cfb / total | 1577; 2026-11-18–2026-11-27 | +0.00395 [-0.02317, +0.01113] | +0.01229 [-0.05952, +0.03063] | +0.01610 / +0.03798 |
| college_replay / cfb / winner | 154; 2026-11-18–2026-11-27 | +0.01433 [+0.00791, +0.06497] | +0.03544 [+0.01206, +0.17160] | +0.01350 / +0.02738 |

CBB spread/total/winner and CFB spread/winner remain above ask on both date intervals in the **stale exposed replay**, not on a newly certified live cohort. The NFL fitted prop blend remains a warning: 1,098 sides / 3 dates, +0.00235 Brier [+0.00044, +0.00482] and +0.00583 log loss [+0.00193, +0.01246] versus ask; it is not production. The NBA selected-ticket rebound, points and 3-point warnings from Dec 1 do **not** replicate in both Dec 2 ticket intervals; all six intervals span zero. The forward seed's NBA points and CBB total estimates are adverse on both game intervals, but use one date and selected, partly unaudited rows; the two-game NBA intervals are particularly unreliable. NHL reconstructed spread is adverse on both Dec 2 game intervals across just three games; its latest seven-date intervals span zero. NBA reconstructed total improved relative to its prior window; no latest-minus-prior deterioration interval requiring action was found in these game-line cells.

No rollback: no identified independently issued pregame record set proves that an actually promoted mapping degraded on outcomes settling after its Nov 28 promotion. The game-line production rule is ask-identical; the other warnings concern an unfrozen challenger, retrospective reconstruction, or small selected/uncertified samples. NFL/CFB fresh paper model/ask cohorts were not located, and the latest paper data stop Nov 29; this is a coverage limit, not evidence of no deterioration.

## Calibration refits/preregs

The four new game-line candidates and preregistration were committed at 01:15:52 PT, before Dec 3 games, in `391a41d82`. Training is through Dec 2; no same-data promotion. The training reconstruction is exposed. The new fit uses `serve_p_or_none` for **both** tails (p≤.05 or p≥.95 maps to ask), unlike the prior training script's upper-tail-only treatment. Thus NHL total's change reflects both the new date and the corrected lower-tail rule, not a clean incremental effect. [Frozen exact coefficients and hashes](frozen_refits.json); [preregistration](CALIBRATION_PREREG.md).

| New cell | Weight w | Training sides / games |
|---|---:|---:|
| nba / SPREAD | 0.00 | 17515 / 267 |
| nba / TOTAL | 0.00 | 15481 / 267 |
| nhl / SPREAD | 0.03 | 2000 / 250 |
| nhl / TOTAL | 0.82 | 4500 / 250 |

NBA raw p≥.95 and NFL raw p∈[.80,.90) prop refits have exactly the same input population and coefficients as Dec 2, 229 / 48 and 492 / 18 respectively; they are not refrozen. CBB/CFB replay source through Nov 27 has no authenticated new training data located and its prior source parquet is absent; the six Dec 2 candidates remain as previously frozen, rather than being presented as fresh refits. The table below includes their previously saved in-sample buckets for continuity. Bucket boundaries use the before-refit production p for NBA/NFL or ask for college; n, means and observed hit rates refer to the same rows in each bucket. These are training reliabilities, not forward results. [Current buckets](reliability.json), [unchanged prior buckets](../nightly_deep_2026-12-02/reliability.json).

| Cell | Before probability bucket | n | Before mean | Refit mean | Hit rate |
|---|---:|---:|---:|---:|---:|
| cbb / spread (unchanged) | 0.00–0.50 | 10439 | 0.2031 | 0.2034 | 0.1824 |
| cbb / spread (unchanged) | 0.50–0.75 | 2124 | 0.6039 | 0.5983 | 0.5654 |
| cbb / spread (unchanged) | 0.75–0.90 | 741 | 0.8178 | 0.8081 | 0.7908 |
| cbb / spread (unchanged) | 0.90–1.00 | 934 | 0.9542 | 0.9448 | 0.9304 |
| cbb / total (unchanged) | 0.00–0.50 | 9413 | 0.2608 | 0.2614 | 0.2388 |
| cbb / total (unchanged) | 0.50–0.75 | 4318 | 0.6160 | 0.6093 | 0.5994 |
| cbb / total (unchanged) | 0.75–0.90 | 2550 | 0.8221 | 0.8123 | 0.7937 |
| cbb / total (unchanged) | 0.90–1.00 | 2727 | 0.9415 | 0.9302 | 0.9094 |
| cbb / winner (unchanged) | 0.00–0.50 | 970 | 0.2418 | 0.2418 | 0.2619 |
| cbb / winner (unchanged) | 0.50–0.75 | 508 | 0.6024 | 0.6024 | 0.5512 |
| cbb / winner (unchanged) | 0.75–0.90 | 213 | 0.8204 | 0.8204 | 0.7465 |
| cbb / winner (unchanged) | 0.90–1.00 | 325 | 0.9600 | 0.9600 | 0.9785 |
| cfb / spread (unchanged) | 0.00–0.50 | 11063 | 0.2323 | 0.2323 | 0.2302 |
| cfb / spread (unchanged) | 0.50–0.75 | 2516 | 0.6096 | 0.6096 | 0.5910 |
| cfb / spread (unchanged) | 0.75–0.90 | 818 | 0.8094 | 0.8094 | 0.8117 |
| cfb / spread (unchanged) | 0.90–1.00 | 131 | 0.9189 | 0.9189 | 0.8855 |
| cfb / total (unchanged) | 0.00–0.50 | 5331 | 0.2875 | 0.2875 | 0.2782 |
| cfb / total (unchanged) | 0.50–0.75 | 2468 | 0.6015 | 0.6015 | 0.5823 |
| cfb / total (unchanged) | 0.75–0.90 | 1420 | 0.8259 | 0.8259 | 0.8007 |
| cfb / total (unchanged) | 0.90–1.00 | 678 | 0.9250 | 0.9250 | 0.9115 |
| cfb / winner (unchanged) | 0.00–0.50 | 490 | 0.2671 | 0.2671 | 0.2694 |
| cfb / winner (unchanged) | 0.50–0.75 | 283 | 0.6194 | 0.6194 | 0.6078 |
| cfb / winner (unchanged) | 0.75–0.90 | 158 | 0.8168 | 0.8168 | 0.8418 |
| cfb / winner (unchanged) | 0.90–1.00 | 105 | 0.9477 | 0.9477 | 0.9238 |
| nba / SPREAD | 0.00–0.50 | 8626 | 0.2250 | 0.2250 | 0.2215 |
| nba / SPREAD | 0.50–0.75 | 3754 | 0.6217 | 0.6217 | 0.6169 |
| nba / SPREAD | 0.75–0.90 | 2090 | 0.8253 | 0.8253 | 0.8096 |
| nba / SPREAD | 0.90–1.00 | 3045 | 0.9546 | 0.9546 | 0.9323 |
| nba / TOTAL | 0.00–0.50 | 7620 | 0.2335 | 0.2335 | 0.2235 |
| nba / TOTAL | 0.50–0.75 | 3108 | 0.6269 | 0.6269 | 0.6303 |
| nba / TOTAL | 0.75–0.90 | 2557 | 0.8260 | 0.8260 | 0.8092 |
| nba / TOTAL | 0.90–1.00 | 2196 | 0.9341 | 0.9341 | 0.9158 |
| nba / high_prop (unchanged) | 0.00–0.50 | 81 | 0.2907 | 0.2993 | 0.3086 |
| nba / high_prop (unchanged) | 0.50–0.75 | 51 | 0.6165 | 0.5993 | 0.6078 |
| nba / high_prop (unchanged) | 0.75–0.90 | 79 | 0.8410 | 0.8154 | 0.7848 |
| nba / high_prop (unchanged) | 0.90–1.00 | 18 | 0.9000 | 0.8768 | 0.9444 |
| nfl / high_prop (unchanged) | 0.00–0.50 | 31 | 0.3906 | 0.4016 | 0.4516 |
| nfl / high_prop (unchanged) | 0.50–0.75 | 192 | 0.6476 | 0.6431 | 0.6562 |
| nfl / high_prop (unchanged) | 0.75–0.90 | 241 | 0.8300 | 0.8182 | 0.7967 |
| nfl / high_prop (unchanged) | 0.90–1.00 | 28 | 0.9000 | 0.8883 | 0.9286 |
| nhl / SPREAD | 0.00–0.50 | 997 | 0.2497 | 0.2498 | 0.2317 |
| nhl / SPREAD | 0.50–0.75 | 396 | 0.6642 | 0.6638 | 0.6692 |
| nhl / SPREAD | 0.75–0.90 | 543 | 0.8140 | 0.8136 | 0.8232 |
| nhl / SPREAD | 0.90–1.00 | 64 | 0.9219 | 0.9211 | 0.8906 |
| nhl / TOTAL | 0.00–0.50 | 2178 | 0.2013 | 0.1958 | 0.1947 |
| nhl / TOTAL | 0.50–0.75 | 706 | 0.5962 | 0.5878 | 0.5751 |
| nhl / TOTAL | 0.75–0.90 | 805 | 0.8222 | 0.8129 | 0.8062 |
| nhl / TOTAL | 0.90–1.00 | 811 | 0.9630 | 0.9554 | 0.9507 |

The new freeze has four cells × two one-sided production comparisons, Holm within eight tests and a seven-set multiplier, missing p=1, and the same 100-game / 30-date gate with independently issued post-freeze predictions. NBA w=0 candidates are ask-identical and cannot pass as improvements.

## Experiment

Continuity could not be built honestly from the supplied historical rosters. The 2027 continuity CSV has 727 rows and all zero shares, whereas normalizing athlete IDs and matching same-team prior minutes produces nonzero shares for 585 of those 727 teams. The UConn roster lists labelled 2025 and 2026 are identical. Transfer IDs do match different teams, but roster season labels and prequote membership are not authenticated. These checks do not estimate a continuity effect. [Audit](continuity_audit.json).

The fallback `sigma(g)` experiment was preregistered in `36a501b0c` at 01:02:45 PT before scoring. It uses x=1/(1+min(prior home games, prior away games)), prior dates only, and fits squared final-minus-sportsbook-close error as a+b*x on seasons 2024–2026. Season 2027 is the final historical check, and all its Kalshi data had already been exposed. The fixed/variable sigma comparison uses an approximate normal z transformation of the saved v2 probability, one YES contract nearest 50¢ mid per game and market. It does not imply the sportsbook close was known at the time of the Kalshi ask or that the saved model was issued at the ask time. [Preregistration](EXPERIMENT_PREREG.md), [full results](experiment_results.json), [predictions](experiment_predictions.csv).

| Market | Training b, points² [game CI] / games | 2027 descriptive b, points² [game CI] / games |
|---|---:|---:|
| spread | +34.52539 [+17.04338, +52.20741] / 16920 | -9.11222 [-52.94642, +37.64197] / 1184 |
| total | +10.57431 [-24.71996, +48.16775] / 16941 | +14.54452 [-78.67154, +108.34817] / 1184 |

The 2027 coefficient is descriptive, estimated on 2027 outcomes; only 2024–2026 coefficients generate its challenger predictions. Ten prespecified two-sided tests comprise two residual-coefficient tests plus both losses versus fixed model and ask for both markets; date-bootstrap Holm controls that family. Asks and historical data are exposed. Monte Carlo p=0 in the result means zero opposite-sign draws out of 10,000, not a true zero probability.

| Market / comparison | Games / dates | Challenger difference Brier [date CI] | Challenger difference log loss [date CI] | Holm p, Brier / log loss |
|---|---:|---:|---:|---:|
| spread / baseline | 1140 / 27 | -0.00174 [-0.00304, -0.00071] | -0.00528 [-0.00916, -0.00205] | 0.0000 / 0.0000 |
| spread / ask | 1140 / 27 | +0.02732 [+0.01996, +0.03431] | +0.06289 [+0.04662, +0.07911] | 0.0000 / 0.0000 |
| total / baseline | 1145 / 27 | -0.00010 [-0.00020, -0.00003] | -0.00028 [-0.00054, -0.00007] | 0.0000 / 0.0000 |
| total / ask | 1145 / 27 | +0.00732 [+0.00049, +0.01352] | +0.01687 [+0.00186, +0.03110] | 0.1048 / 0.1048 |

For spread, the frozen challenger ≥ ask + $0.04 rule selected 325 hypothetical contracts, 136 wins, with -19.51% ROI after per-contract rounded taker fees. No execution is established.

For total, the frozen challenger ≥ ask + $0.04 rule selected 352 hypothetical contracts, 184 wins, with -0.40% ROI after per-contract rounded taker fees. No execution is established.

The challenger is worse than ask on both markets in the exposed replay; it is not a forward winner and was not promoted. Forward sigma coefficients were separately frozen before Dec 3 play in `ea712c947`. To collect a qualifying case: save hashed timestamped schedules and team IDs and complete prior-game final/settlement receipts; compute and freeze g, the earlier-season a/b and baseline/model version and both probabilities **before** observing the target quote; then capture exact-side ticker, bid, ask, size and receipt time no later than T−60 and before tip. Preserve every candidate, even unselected ones, and native binary settlement receipts. At evaluation select the nearest-midpoint YES ticker per game/market with lexical tie-break and apply the fixed fee rule. Exclude uncertain identities, late/missing inputs, missing quote size, unissued predictions and changed schedules; the full 100-game / 30-date and Holm criteria are in the preregistration. No scheduler was installed.

The shared scoreboard already had another bot's uncommitted changes, so the genuinely new proposed paragraph is isolated in [scoreboard_append.txt](scoreboard_append.txt). The look ledger, negative registry and idea backlog were appended and committed separately. Verification checked 1,440 recorder sides, 720 complementary pairs, 286 binary ticket sides, 3,613 / 1,863 matched CBB sides by freeze, and chronological experiment outputs. `tests/test_alt_ladder.py` and `tests/test_serve_cap.py`: **15 passed**. No bets, RFQs, spend, Firecrawl, pushes, live-daemon changes or database writes were made.

COMMITS: 36a501b0c, 391a41d82, ea712c947, 536787d8f, 09e3a49c5, c9f9e2ed7, a08f5be0d, a95f26e9e

NIGHTLY_SUMMARY: promoted=none; rolled_back=none; flagged=stale CBB spread total winner replay, stale CFB spread winner replay, NFL fitted prop blend, selected forward-seed NBA points and CBB total, NHL reconstructed spread; key_learning=The exposed 2026–27 CBB sigma challenger was 0.02732 Brier worse than Kalshi asks across 1140 spread games; confidence=moderate
