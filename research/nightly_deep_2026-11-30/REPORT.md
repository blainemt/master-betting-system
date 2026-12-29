# Nightly deep pass — November 30, 2026 PT

No promotion or rollback. The November 29 NBA assists replay does not repeat the preceding day's game-cluster warning; the updated reconstructed NBA spread replay remains worse than ask, but its latest-versus-prior interval now spans zero. These are monitoring results, not certified edges. All scores below are loss differences: negative favors the first probability. Asks are recorded prices or ticket estimates, not evidence of fills. Log loss clips probabilities to [0.001, 0.999].

## Grading

We refreshed the exact public market results for all 3,006 tickers in the November 29 paper freeze: 5,262 binary candidate sides (2,348 wins, 2,914 losses) and 112 scalar/void sides; no ticker was missing after retry. The table selects the highest raw-model-p side per ticker, as in the previous calibration study, leaving 2,944 unique tickers. It replays today's `engine.alt_ladder.cal_prob` mapping on saved model p and same-side Kalshi ask; it does not prove those mapped values were issued. Multiple rungs from the same game are dependent. Intervals are 10,000 paired whole-game bootstrap draws (seed 20261130); all games are on one PT date, so a date-cluster interval is not estimable. Some contemporaneous Nov 29 observations qualify for the specific frozen calibrator test below; the broad grading review and its sport-market slices were not preregistered before play and are exposed diagnostics. The original raw NBA/NHL/NFL forecast files were generated on Nov 28, then their p and asks were recorded in the Nov 29 10:59 AM PT freeze. The displayed ask does not establish an executable fill.

| Paper sport / market | Ticker-selected legs / games | Mapping − ask: Brier [95% game CI] / log loss [95% game CI] |
|---|---:|---|
| nba / PROP:player_assists | 365 / 10 | +0.00025 [-0.00088, +0.00138] / +0.00040 [-0.00291, +0.00356] |
| nba / PROP:player_points | 462 / 10 | -0.00028 [-0.00138, +0.00081] / -0.00109 [-0.00465, +0.00227] |
| nba / PROP:player_points_rebounds_assists | 334 / 10 | +0.00070 [-0.00119, +0.00260] / +0.00125 [-0.00386, +0.00650] |
| nba / PROP:player_rebounds | 495 / 10 | +0.00004 [-0.00075, +0.00077] / -0.00000 [-0.00204, +0.00193] |
| nba / PROP:player_threes | 521 / 10 | -0.00004 [-0.00061, +0.00060] / -0.00034 [-0.00185, +0.00133] |
| nfl / PROP:player_pass_yds | 36 / 3 | +0.00000 [+0.00000, +0.00000] / +0.00000 [+0.00000, +0.00000] |
| nfl / PROP:player_reception_yds | 225 / 4 | +0.00000 [+0.00000, +0.00000] / +0.00000 [+0.00000, +0.00000] |
| nfl / PROP:player_receptions | 135 / 4 | +0.00000 [+0.00000, +0.00000] / +0.00000 [+0.00000, +0.00000] |
| nfl / PROP:player_rush_yds | 126 / 4 | +0.00000 [+0.00000, +0.00000] / +0.00000 [+0.00000, +0.00000] |
| nfl / SPREAD | 101 / 4 | +0.00000 [+0.00000, +0.00000] / +0.00000 [+0.00000, +0.00000] |
| nfl / TOTAL | 74 / 4 | +0.00000 [+0.00000, +0.00000] / +0.00000 [+0.00000, +0.00000] |
| nhl / PROP:player_points | 70 / 2 | +0.00028 [-0.00492, +0.00611] / +0.00005 [-0.01374, +0.01551] |

The recorder extract uses both contract sides at T−60, with multiple strikes, and derives binary outcomes from final game scores after applying contract-rule checks; it is not the same cohort as native settlement receipts or the paper legs. The promoted NBA/NHL game mapping equals the recorded ask, so both losses and their game-cluster intervals are exactly zero by construction:
- nba / SPREAD: 658 sides / 10 games; mapping−ask Brier and log loss +0.00000, +0.00000, both CIs [0, 0].
- nba / TOTAL: 580 sides / 10 games; mapping−ask Brier and log loss +0.00000, +0.00000, both CIs [0, 0].
- nhl / SPREAD: 16 sides / 2 games; mapping−ask Brier and log loss +0.00000, +0.00000, both CIs [0, 0].
- nhl / TOTAL: 36 sides / 2 games; mapping−ask Brier and log loss +0.00000, +0.00000, both CIs [0, 0].

A separate exact-side ticket-associated replay uses the committed NBA 750x and NFL NO ticket inventories, identified in the ledger. Its recorded asks may be estimates and its legs overlap the paper cohort; do not add the two cohorts. NFL anytime-TD rows lack a model p and cannot be mapped. See [ticket results](ticket_results.json) for each side and settlement. The two ticket preregistrations explicitly prohibit promotion from this one slate; the NFL prereg requires six slates. Other earlier game-line and college replay preregs were checked in last night's review and do not provide sealed qualifying validation. This is not an exhaustive audit of every historical preregistration in the repository.

| Ticket-associated sport / market | Eligible legs / games | Mapping − ask: Brier [95% game CI] / log loss [95% game CI] |
|---|---:|---|
| nba / KXNBA3PT | 22 / 9 | -0.00121 [-0.00424, +0.00105] / -0.00348 [-0.01233, +0.00297] |
| nba / KXNBAAST | 14 / 8 | +0.00005 [-0.00218, +0.00229] / -0.00024 [-0.00556, +0.00498] |
| nba / KXNBAPTS | 18 / 9 | +0.00043 [-0.00130, +0.00132] / +0.00118 [-0.00306, +0.00342] |
| nba / KXNBAREB | 28 / 9 | +0.00122 [-0.00152, +0.00362] / +0.00320 [-0.00416, +0.00957] |
| nfl / KXNFLPASSYDS | 8 / 7 | +0.00000 [+0.00000, +0.00000] / +0.00000 [+0.00000, +0.00000] |
| nfl / KXNFLRECYDS | 45 / 8 | +0.00000 [+0.00000, +0.00000] / +0.00000 [+0.00000, +0.00000] |
| nfl / KXNFLRSHYDS | 25 / 10 | +0.00000 [+0.00000, +0.00000] / +0.00000 [+0.00000, +0.00000] |

Ticket inventory exclusions: NBA 1 nonbinary or missing; NFL 63 no usable model/ask. [Paper grade receipts](paper_nov29_grades.json.gz), [paper scoring](score_results.json), [recorder results](recorder_results.json), and [verification](verification.json) preserve the inputs and calculations.

## Health/Rollbacks

The following are seven latest observed game dates versus the preceding seven, where available. Paper cells replay the current mapping on ticker-selected sides; NBA/NHL game lines are retrospective expanding date-batched price-free reconstructions scored against recorder asks; college is the already-exposed 2026 replay. These are not newly authenticated prospective forecasts. Bootstrap intervals use 3,000 date resamples, seed 20261129. Independent date resampling supplies latest-minus-prior intervals; the cells are exploratory and not adjusted for the number inspected. The refreshed game-line extraction includes Nov 29; college's existing price/forecast replay stops Nov 27 and cannot be extended from the stored matched price extract, whose latest scheduled start is Nov 28. A Nov 29 CBB shadow file exists but was not matched to the saved price-and-settlement series. A dash means no previous window.

| Scope | Latest n / dates | Latest model − ask Brier [date CI] / LL [date CI] | Prior n; Brier / LL | Latest − prior relative Brier [date CI] / LL [date CI] |
|---|---:|---|---|---|
| college_replay / cbb / spread | 3845 / 2026-11-21–2026-11-27 | +0.01070 [+0.00445, +0.01701] / +0.02879 [+0.01162, +0.04496] | 3553; +0.01398 / +0.03998 | -0.00328 [-0.01486, +0.00650] / -0.01119 [-0.04550, +0.01643] |
| college_replay / cbb / total | 5416 / 2026-11-21–2026-11-27 | +0.00513 [+0.00022, +0.00886] / +0.01482 [+0.00298, +0.02446] | 4774; +0.00449 / +0.00860 | +0.00064 [-0.00731, +0.00892] / +0.00622 [-0.01682, +0.03160] |
| college_replay / cbb / winner | 592 / 2026-11-21–2026-11-27 | +0.01670 [+0.00654, +0.02576] / +0.04406 [+0.01721, +0.06830] | 531; +0.00599 / +0.02863 | +0.01071 [-0.00318, +0.02551] / +0.01543 [-0.01902, +0.05090] |
| college_replay / cfb / spread | 2268 / 2026-11-18–2026-11-27 | +0.00769 [+0.00503, +0.02849] / +0.02308 [+0.01749, +0.06167] | 3404; +0.01397 / +0.03326 | -0.00628 [-0.02496, +0.01992] / -0.01018 [-0.05070, +0.04702] |
| college_replay / cfb / total | 1577 / 2026-11-18–2026-11-27 | +0.00395 [-0.02317, +0.01113] / +0.01229 [-0.05952, +0.03063] | 2261; +0.01610 / +0.03798 | -0.01215 [-0.04122, +0.00006] / -0.02568 [-0.10225, +0.00364] |
| college_replay / cfb / winner | 154 / 2026-11-18–2026-11-27 | +0.01433 [+0.00791, +0.06497] / +0.03544 [+0.01206, +0.17160] | 229; +0.01350 / +0.02738 | +0.00083 [-0.02726, +0.05849] / +0.00806 [-0.05648, +0.16276] |
| paper / nba / prop | 11476 / 2026-11-22–2026-11-29 | -0.00025 [-0.00049, -0.00003] / -0.00080 [-0.00140, -0.00023] | 9206; +0.00016 / +0.00032 | -0.00041 [-0.00078, -0.00009] / -0.00113 [-0.00214, -0.00028] |
| paper / nfl / game | 604 / 2026-11-19–2026-11-29 | +0.00000 [+0.00000, +0.00000] / +0.00000 [+0.00000, +0.00000] | 173; +0.00000 / +0.00000 | — |
| paper / nfl / prop | 2345 / 2026-11-19–2026-11-29 | +0.00000 [+0.00000, +0.00000] / +0.00000 [+0.00000, +0.00000] | 782; +0.00000 / +0.00000 | — |
| paper / nhl / prop | 2063 / 2026-11-22–2026-11-29 | -0.00063 [-0.00129, -0.00006] / -0.00251 [-0.00407, -0.00105] | 2469; +0.00001 / -0.00020 | -0.00063 [-0.00167, +0.00047] / -0.00232 [-0.00531, +0.00097] |
| reconstructed / nba / SPREAD | 3624 / 2026-11-22–2026-11-29 | +0.02132 [+0.00803, +0.03481] / +0.04945 [+0.01295, +0.08518] | 3486; +0.00560 / +0.01348 | +0.01572 [-0.00503, +0.03592] / +0.03596 [-0.02239, +0.09180] |
| reconstructed / nba / TOTAL | 3190 / 2026-11-22–2026-11-29 | +0.01316 [-0.00853, +0.03322] / +0.03150 [-0.03081, +0.09243] | 3074; +0.02005 / +0.05178 | -0.00689 [-0.03074, +0.01822] / -0.02028 [-0.08887, +0.05222] |
| reconstructed / nhl / SPREAD | 456 / 2026-11-22–2026-11-29 | +0.00360 [-0.00210, +0.00889] / +0.00943 [-0.00633, +0.02436] | 488; +0.00485 / +0.01087 | -0.00125 [-0.00998, +0.00772] / -0.00144 [-0.02887, +0.02938] |
| reconstructed / nhl / TOTAL | 1026 / 2026-11-22–2026-11-29 | +0.00018 [-0.00256, +0.00532] / +0.00093 [-0.00549, +0.01465] | 1098; +0.00047 / +0.00006 | -0.00029 [-0.00460, +0.00540] / +0.00087 [-0.00955, +0.01496] |

**Flags:** latest reconstructed NBA spread, CBB spread/total/winner, and CFB spread/winner intervals are above zero versus ask on both losses. The updated NBA spread latest-minus-prior intervals span zero, unlike the previous run. The latest NBA assists mapping−ask intervals above also span zero. The latest CFB total, NBA total, NHL spread and NHL total replay intervals do not exclude zero. These flags concern exposed retrospective or paper diagnostics, not a basis for a production reversal.

The independently recomputed expanding-window paper blend is fit only on earlier observed dates (minimum five), but its current-season evaluation has been exposed. Its latest results against ask are:
- nba / game: no eligible paper folds.
- nba / prop: 11476 sides, 7 dates, Brier -0.00020 [-0.00040, -0.00001], LL -0.00068 [-0.00116, -0.00019].
- nfl / game: 302 sides, 3 dates, Brier +0.00087 [+0.00000, +0.00150], LL +0.00397 [+0.00000, +0.00685].
- nfl / prop: 1098 sides, 3 dates, Brier +0.00235 [+0.00044, +0.00482], LL +0.00583 [+0.00193, +0.01246].
- nhl / game: no eligible paper folds.
- nhl / prop: 2063 sides, 7 dates, Brier -0.00063 [-0.00129, -0.00010], LL -0.00239 [-0.00406, -0.00091].

The fitted NFL prop challenger remains a warning: its date intervals exclude zero above ask, but its three dates are highly concentrated and it is not the deployed NFL rule. NFL production mapping equals ask, so its zeros are arithmetic. No provably post-promotion production mapping has shown the required independent deterioration; the November 29 NBA assists mapping intervals span zero. No rollback. NBA/NHL game-line mapping is ask-only. The active calibration registry has zero operational certificates. Details, date lists, input hashes and prior-window resamples are in [health results](analysis_results.json), [walk-forward results](walkforward_results.json), and [recorder reconstruction](join_manifest.json).

## Calibration refits/preregs

Last night's `CALIBRATION_PREREG.md` was committed Nov 29 01:00:08 PT and its v2 at 01:03:14 PT. We scored each fixed rule on exact ticker-sides whose captured p/ask were observed after the respective commit and before start, and whose games started and settled after commit. The candidate freeze observed the p after the commit, but the underlying model forecast was generated earlier. On the high-prop cells current production equals ask, so candidate−production and candidate−ask are identical. One date cannot provide the preregistered date-cluster CI or primary date-based p-values; game CIs are sensitivity only. Missing tests count as p=1 in the preregistered 12-test Holm family. No claim of corrected significance is possible, and every cell fails the minimum 30 dates / 100 games. The v2 rule set also requires correction for comparing sets. Four NBA/NHL spread/total candidate cells in **each** set have zero eligible independently recorded paper model-probability pairs: the paper builder excluded those game lines. The recorder replay is postgame reconstruction and cannot be substituted.

| Prior frozen set / prop cell | Sides / games / dates | Candidate − production = candidate − ask: Brier [game CI] / LL [game CI] |
|---|---:|---|
| v1 / nba high_prop | 39 / 8 / 1 | -0.00024 [-0.00698, +0.00209] / -0.00054 [-0.02555, +0.00986] |
| v1 / nfl high_prop | 85 / 4 / 1 | +0.00094 [-0.00255, +0.00339] / +0.00441 [-0.00686, +0.01230] |
| v2 / nba high_prop | 39 / 8 / 1 | +0.00049 [-0.00507, +0.00396] / +0.00127 [-0.01832, +0.01094] |
| v2 / nfl high_prop | 85 / 4 / 1 | +0.00094 [-0.00255, +0.00339] / +0.00441 [-0.00686, +0.01230] |

Last night's road-trip × early-tip experiment has no eligible scored forward cases in the checked sources: the refreshed extract contains 10 quoted Nov 29 NBA total games, but none has an own-game record with an update timestamp before the selected quote, and no later away-team schedule event is in the extract. An update timestamp would not by itself prove prequote receipt. No forward feature/prediction custody was identified; no feature is imputed. See [coverage audit](experiment_coverage.json). This is a coverage limit, not a measured null result.

Two new calibration sets were separately committed before Nov 30 games: [first freeze](CALIBRATION_PREREG.md) at 01:08:58 PT and [updated freeze](CALIBRATION_PREREG_V2.md) after the refreshed recorder replay. The first has no new Nov 29 game-line data; the second includes it. Both include November 29 paper prop outcomes. The second set's exact in-sample parameters are:

- nba|SPREAD: w=0.00, 15807 sides / 241 games.
- nba|TOTAL: w=0.00, 13973 sides / 241 games.
- nba|high_prop: intercept=-0.03075245, slope=0.90725169, 229 sides / 48 games.
- nfl|high_prop: intercept=0.01863158, slope=0.93533543, 492 sides / 18 games.
- nhl|SPREAD: w=0.11, 1856 sides / 232 games.
- nhl|TOTAL: w=0.99, 4176 sides / 232 games.

The two NBA game weights equal production's ask-only rule. The NHL and high-prop candidates are not promoted. The newer prereg accounts for all four sets by an additional factor of four across set-level Holm results; all fit inputs, coefficients, timing requirements and independent forward thresholds are frozen in the linked artifacts.

## Experiment

The separate new preregistration [goalie rebound allowance × opposing skater rebound-shot share](EXPERIMENT_PREREG.md) was committed at 01:05:51 PT. It tests the sign in both directions, controls for the main effects and actual pregame ask, requires strictly earlier training dates, and corrects four predeclared paired endpoints against both additive baseline and ask. It is distinct from last night's road-trip experiment and the recent live-clock rounds. The checked Nov 29 paper pool contains zero NHL SOG candidates, and an authenticated prequote goalie-confirmation / prior shot-sequence / exact-side quote cohort was not established. No games starting and settling after this morning's freeze have yet been enrolled. Therefore no chronological native-price test or corrected p-value can honestly be computed here; this is an open forward prereg, not evidence of a winner or a negative result. The source search was limited and does not prove no other archive exists.

Verification recalculated candidate hashes, all binary grades, and frozen-fit source hashes, and checked opposite-side recorder labels. All checks passed. Scripts use single-threaded numerical libraries and low CPU priority. No orders, spending, Firecrawl, pushes, daemon changes, or live database writes were made. The recorder/model scripts opened their own databases read-only.

NIGHTLY_SUMMARY: promoted=none; rolled_back=none; flagged=NBA reconstructed spread, CBB spread total winner replay, CFB spread winner replay, NFL fitted prop blend; key_learning=NBA reconstructed spreads scored +0.02132 Brier and +0.04945 log loss versus ask in the latest seven observed dates, while latest-minus-prior intervals include zero; confidence=moderate
