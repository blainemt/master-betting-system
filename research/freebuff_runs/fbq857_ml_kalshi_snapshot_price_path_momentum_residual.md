# FBQ-857: Kalshi Pregame Price-Path Momentum Residual over the Last Ask

Research only. Read-only derived parquets/JSON; no SQLite opened. No bets/RFQs/trading API calls, no recorder/live model/daemon changes, no git commit/push. All new files are inside `research/freebuff_runs/`. Heavy model fits, bootstrap loops, ROI grid and feature sweeps ran in Agent37 Tier 2 cloud sandboxes; local Python built compact inputs, ran frozen_evaluator/blind_recompute checks and formatted this report.

Generated: 2026-12-28T02:07:24Z

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## 0. Strongest counterargument first

- Efficient pregame prices are near-martingales: snapshot-to-snapshot ask drifts are tiny (mostly 0c or 1c) and the exact taker fee is about 1.3-2.0c per contract on mid-priced games, so any path predictability must be larger than the fee plus 1c spread before a taker ROI can exist. The residual model gain over the Kalshi mid is ΔBrier=-0.000387 / Δlogloss=-0.001228 on the fixed test split (p_used=0.945 Brier, 0.923 logloss), far too small vs the fee.
- Primary predeclared fee-adjusted taker cell `PRIMARY_MOM_NONZERO_D1` on real Kalshi asks (spread<=0.05, exact fee): n=104 bets over 9 ET dates / 73 games, ROI post-fee=0.0237 (pre-fee=0.0594), date-clustered 95% CI [-0.1998, 0.2624], game-clustered 95% CI [-0.1706, 0.2213], price-matched placebo ROI -0.0447; it fails the n>=50 / >=15 ET-date / CI>0 / BH+Holm gates.
- Structural gate limit: the fixed test window 2026-12-13..2026-12-26 has at most 14 calendar ET dates (and the snapshot file has near-tip anchors on 10 ET dates: 2026-12-13, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-24, 2026-12-25, 2026-12-26); the >=15 ET-date EDGE gate cannot be met by this fixed split. No OOS model beats Kalshi mid or last ask after global BH/Holm, so the verdict is NO EDGE.
- Confidence: high for NO EDGE on OOS fee-adjusted taker ROI and on residual path accuracy in this Dec-2026 game sample; moderate for the feature-discovery nulls because pro-league candidate coverage is 31% of panel rows (NCAAB has no score/box tables locally).


## 1. Verified data, guardrails and fixed split

| input (read-only derived) | verified rows / note |
|---|---|
| `kalshi_pregame_snapshots.parquet` | 3,028,906 rows; cols snapshot_id, sport, series, ticker, game_start_utc, minutes_to_tip, pregame, side, bid, ask, market_status |
| `book_game_snapshots_dec.parquet` | 1,515,041 rows; cols sport, snapshot_ts, event_id, commence_time, home_team, away_team, bookmaker, market, outcome, point, price, lead_h |
| `sharp_event_odds.parquet` | 5,442,994 rows; Pinnacle rows=0; audit only |
| `research/forward_tracker/results.jsonl` | 31,540 lines; game tickers: KXNCAAMBGAME=440, NBA/NHL/NFL=0 |
| `nba_games` / `nhl_games` / `nfl_games` | 3,904 / 4,547 / 1,127 rows |
| `nba_box_player_games` / `nhl_box_player_games` | 6,579 / 17,712 rows; feature discovery only |

- **F3 guardrail audit:** full multi-date `quote_time_log` + `results.jsonl` Dec-2026 coverage: 3220287 pregame rows, 72966 tickers, settled 30964 legs / 938 games / 20 ET dates; gate (15+ dates, 23k+ legs) = True. F3 is PASS as an audit; no F3 claim is made here because the study panel is the verified `kalshi_pregame_snapshots` game-winner series (no single-date `real_kalshi_combos.jsonl` used).
- **Panel audit:** raw snapshot rows=3,028,906; 4 game series rows=149,196 / 2,184 tickers / 1,092 events; paired yes/no quotes=68,701 (2,006 tickers; 178 tickers had only locked 0.01/1.00 quotes); anchor (0<mtt<=60) tickers=1,689 across 20 ET dates; cross-team opponent feature coverage=1688/1688.
- **Outcomes:** NCAAB by ticker join to `results.jsonl` (440 finalized KXNCAAMBGAME tickers in file, 369 matched to anchor tickers; the opposite team ticker of the same event gets the binary complement). NBA/NHL/NFL graded from verified score tables on ET slate_date (no NBA/NHL/NFL game tickers exist in `results.jsonl`; audited above). Graded rows=1260 of 1688 panel rows; ungraded=428 (mostly NCAAB games without a tracked ticker in results.jsonl and events whose anchor is absent).
- **Tradeable panel (graded, yes & no spread<=0.05, 0<ask<1):** rows=1260 (train 760, test 500 / 250 games / 10 ET dates); spread-excluded graded rows=0; anchor with <2 snapshots=8. Test dates: 2026-12-13, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-24, 2026-12-25, 2026-12-26.
- **Split:** train ET slate_date 2026-12-03..2026-12-12; test 2026-12-13..2026-12-26, expanding by ET date (each test date fit on all strictly earlier dates); zero game overlap by construction; no Nov 28-29 fitting. Prior-season Kalshi game paths do not exist in the verified inputs, so no prior-season Kalshi walk-forward is possible; prior games in nba/nhl/nfl tables are used only to build strictly-causal candidate features.
- **Guardrails:** exact taker fee `ceil(0.07*p*(1-p)*100)/100`; real Kalshi asks only; spread<=0.05; DNP excluded by game markets; `translated_main_fair` used=0; no maker-ROI claim (no maker sim invoked; shadow data absent); B1_market_close = real-vig book consensus close (book_game_snapshots_dec h2h, per-book devig sumimp>1.02, median over >=2 books with median overround>1.02; coverage 430 rows all / 272 test rows).

## 2. Calibration of last ask, Kalshi mid, B1 close and residual models (test fixed)

| model | n | hit | mean_p | Brier | logloss | ECE10 |
|---|---|---|---|---|---|---|
| ask_last | 500 | 0.5000 | 0.5054 | 0.17192 | 0.50339 | 0.03934 |
| kalshi_mid | 500 | 0.5000 | 0.5003 | 0.17191 | 0.50335 | 0.03280 |
| b1_market_close | 216 | 0.5000 | 0.5000 | 0.18572 | 0.54750 | 0.03782 |
| ask_calibrated | 500 | 0.5000 | 0.4998 | 0.17283 | 0.50540 | 0.04236 |
| mid_calibrated | 500 | 0.5000 | 0.4997 | 0.17286 | 0.50547 | 0.04248 |
| RESID_PATH | 500 | 0.5000 | 0.5034 | 0.17152 | 0.50212 | 0.03251 |
| RESID_DRIFT | 500 | 0.5000 | 0.4992 | 0.17156 | 0.50273 | 0.02974 |
| RESID_REV | 500 | 0.5000 | 0.4991 | 0.17188 | 0.50417 | 0.03143 |
| LGBM_RESID | 500 | 0.5000 | 0.4964 | 0.17192 | 0.50628 | 0.04983 |
- Naive bet-YES-every-row at the last ask (test fixed, exact taker fee): ROI post-fee -0.0439 (pre-fee -0.0106).

**Paired OOS deltas vs last ask, Kalshi mid and B1_market_close (negative = model better; game- and ET-date-clustered; global BH/Holm):**

| subset | model | baseline | metric | n | Δ | CI date | CI game | p_used | q_BH | Holm |
|---|---|---|---|---|---|---|---|---|---|---|
| test_fixed | ask_calibrated | ask_last | brier | 500 | 0.000910 | [-0.00070, 0.00292] | [-0.00085, 0.00288] | 0.351 | 1.000 | 1.000 |
| test_fixed | ask_calibrated | ask_last | logloss | 500 | 0.002010 | [-0.00289, 0.00988] | [-0.00368, 0.00840] | 0.558 | 1.000 | 1.000 |
| test_fixed | ask_calibrated | kalshi_mid | brier | 500 | 0.000916 | [-0.00056, 0.00297] | [-0.00091, 0.00289] | 0.353 | 1.000 | 1.000 |
| test_fixed | ask_calibrated | kalshi_mid | logloss | 500 | 0.002054 | [-0.00277, 0.00918] | [-0.00369, 0.00883] | 0.551 | 1.000 | 1.000 |
| test_fixed | ask_calibrated | b1_market_close | brier | 216 | -0.004188 | [-0.03285, 0.01591] | [-0.02847, 0.01731] | 0.745 | 1.000 | 1.000 |
| test_fixed | ask_calibrated | b1_market_close | logloss | 216 | -0.016568 | [-0.09785, 0.05105] | [-0.10098, 0.05827] | 0.700 | 1.000 | 1.000 |
| test_fixed | RESID_PATH | ask_last | brier | 500 | -0.000393 | [-0.01333, 0.00909] | [-0.00820, 0.00833] | 0.945 | 1.000 | 1.000 |
| test_fixed | RESID_PATH | ask_last | logloss | 500 | -0.001272 | [-0.02713, 0.02097] | [-0.01893, 0.01604] | 0.920 | 1.000 | 1.000 |
| test_fixed | RESID_PATH | kalshi_mid | brier | 500 | -0.000387 | [-0.01158, 0.00897] | [-0.00831, 0.00776] | 0.945 | 1.000 | 1.000 |
| test_fixed | RESID_PATH | kalshi_mid | logloss | 500 | -0.001228 | [-0.02691, 0.01957] | [-0.01892, 0.01730] | 0.923 | 1.000 | 1.000 |
| test_fixed | RESID_PATH | b1_market_close | brier | 216 | -0.003946 | [-0.03316, 0.02560] | [-0.03029, 0.02155] | 0.814 | 1.000 | 1.000 |
| test_fixed | RESID_PATH | b1_market_close | logloss | 216 | -0.016015 | [-0.11730, 0.07180] | [-0.09923, 0.05922] | 0.750 | 1.000 | 1.000 |
| test_fixed | RESID_DRIFT | ask_last | brier | 500 | -0.000352 | [-0.01011, 0.00681] | [-0.00710, 0.00631] | 0.937 | 1.000 | 1.000 |
| test_fixed | RESID_DRIFT | ask_last | logloss | 500 | -0.000667 | [-0.02162, 0.01763] | [-0.01679, 0.01677] | 0.948 | 1.000 | 1.000 |
| test_fixed | RESID_DRIFT | kalshi_mid | brier | 500 | -0.000346 | [-0.01028, 0.00703] | [-0.00667, 0.00641] | 0.938 | 1.000 | 1.000 |
| test_fixed | RESID_DRIFT | kalshi_mid | logloss | 500 | -0.000623 | [-0.02578, 0.01693] | [-0.01669, 0.01536] | 0.951 | 1.000 | 1.000 |
| test_fixed | RESID_DRIFT | b1_market_close | brier | 216 | -0.001769 | [-0.03648, 0.02542] | [-0.02806, 0.02249] | 0.913 | 1.000 | 1.000 |
| test_fixed | RESID_DRIFT | b1_market_close | logloss | 216 | -0.010125 | [-0.10282, 0.07515] | [-0.09386, 0.06743] | 0.838 | 1.000 | 1.000 |
| test_fixed | RESID_REV | ask_last | brier | 500 | -0.000033 | [-0.00467, 0.00568] | [-0.00432, 0.00458] | 0.990 | 1.000 | 1.000 |
| test_fixed | RESID_REV | ask_last | logloss | 500 | 0.000780 | [-0.01029, 0.01369] | [-0.00974, 0.01102] | 0.906 | 1.000 | 1.000 |
| test_fixed | RESID_REV | kalshi_mid | brier | 500 | -0.000027 | [-0.00479, 0.00576] | [-0.00422, 0.00391] | 0.992 | 1.000 | 1.000 |
| test_fixed | RESID_REV | kalshi_mid | logloss | 500 | 0.000823 | [-0.00983, 0.01378] | [-0.01048, 0.01288] | 0.901 | 1.000 | 1.000 |
| test_fixed | RESID_REV | b1_market_close | brier | 216 | -0.003115 | [-0.03160, 0.01812] | [-0.02568, 0.01847] | 0.816 | 1.000 | 1.000 |
| test_fixed | RESID_REV | b1_market_close | logloss | 216 | -0.013057 | [-0.10028, 0.05000] | [-0.09074, 0.05891] | 0.759 | 1.000 | 1.000 |
| test_fixed | LGBM_RESID | ask_last | brier | 500 | -0.000002 | [-0.00588, 0.00410] | [-0.00916, 0.00861] | 1.000 | 1.000 | 1.000 |
| test_fixed | LGBM_RESID | ask_last | logloss | 500 | 0.002887 | [-0.01152, 0.01292] | [-0.01933, 0.02433] | 0.796 | 1.000 | 1.000 |
| test_fixed | LGBM_RESID | kalshi_mid | brier | 500 | 0.000004 | [-0.00656, 0.00414] | [-0.00969, 0.00927] | 0.999 | 1.000 | 1.000 |
| test_fixed | LGBM_RESID | kalshi_mid | logloss | 500 | 0.002931 | [-0.01155, 0.01282] | [-0.01834, 0.02404] | 0.793 | 1.000 | 1.000 |
| test_fixed | LGBM_RESID | b1_market_close | brier | 216 | -0.012214 | [-0.04196, 0.00816] | [-0.03932, 0.01312] | 0.386 | 1.000 | 1.000 |
| test_fixed | LGBM_RESID | b1_market_close | logloss | 216 | -0.036802 | [-0.12086, 0.03267] | [-0.12086, 0.04095] | 0.405 | 1.000 | 1.000 |
| test_fixed | PLACEBO_PATH | kalshi_mid | brier | 500 | -0.000387 | [-0.01438, 0.00719] | [-0.01281, 0.01145] | 0.951 | 1.000 | 1.000 |
| test_fixed | PLACEBO_PATH | kalshi_mid | logloss | 500 | -0.000782 | [-0.02577, 0.01516] | [-0.02834, 0.02802] | 0.958 | 1.000 | 1.000 |
| test_expanding | ask_calibrated | ask_last | brier | 500 | 0.000829 | [-0.00061, 0.00268] | [-0.00081, 0.00248] | 0.360 | 1.000 | 1.000 |
| test_expanding | ask_calibrated | ask_last | logloss | 500 | 0.002098 | [-0.00222, 0.00841] | [-0.00319, 0.00809] | 0.489 | 1.000 | 1.000 |
| test_expanding | ask_calibrated | kalshi_mid | brier | 500 | 0.000835 | [-0.00057, 0.00266] | [-0.00063, 0.00250] | 0.361 | 1.000 | 1.000 |
| test_expanding | ask_calibrated | kalshi_mid | logloss | 500 | 0.002142 | [-0.00227, 0.00810] | [-0.00328, 0.00845] | 0.482 | 1.000 | 1.000 |
| test_expanding | ask_calibrated | b1_market_close | brier | 216 | -0.004338 | [-0.03040, 0.01539] | [-0.02769, 0.01944] | 0.736 | 1.000 | 1.000 |
| test_expanding | ask_calibrated | b1_market_close | logloss | 216 | -0.016147 | [-0.10670, 0.05136] | [-0.09796, 0.06140] | 0.707 | 1.000 | 1.000 |
| test_expanding | RESID_PATH | ask_last | brier | 500 | 0.004437 | [-0.00513, 0.01547] | [-0.00483, 0.01559] | 0.444 | 1.000 | 1.000 |
| test_expanding | RESID_PATH | ask_last | logloss | 500 | 0.012971 | [-0.00778, 0.03841] | [-0.00820, 0.03637] | 0.326 | 1.000 | 1.000 |
| test_expanding | RESID_PATH | kalshi_mid | brier | 500 | 0.004443 | [-0.00519, 0.01579] | [-0.00469, 0.01388] | 0.443 | 1.000 | 1.000 |
| test_expanding | RESID_PATH | kalshi_mid | logloss | 500 | 0.013015 | [-0.00619, 0.03895] | [-0.00862, 0.03880] | 0.325 | 1.000 | 1.000 |
| test_expanding | RESID_PATH | b1_market_close | brier | 216 | -0.000245 | [-0.03410, 0.03103] | [-0.02683, 0.02639] | 0.989 | 1.000 | 1.000 |
| test_expanding | RESID_PATH | b1_market_close | logloss | 216 | -0.001013 | [-0.09634, 0.09576] | [-0.09096, 0.07501] | 0.985 | 1.000 | 1.000 |
| test_expanding | RESID_DRIFT | ask_last | brier | 500 | 0.004075 | [-0.00465, 0.01323] | [-0.00382, 0.01288] | 0.393 | 1.000 | 1.000 |
| test_expanding | RESID_DRIFT | ask_last | logloss | 500 | 0.013102 | [-0.00723, 0.03746] | [-0.00669, 0.03580] | 0.264 | 1.000 | 1.000 |
| test_expanding | RESID_DRIFT | kalshi_mid | brier | 500 | 0.004081 | [-0.00528, 0.01309] | [-0.00364, 0.01282] | 0.393 | 1.000 | 1.000 |
| test_expanding | RESID_DRIFT | kalshi_mid | logloss | 500 | 0.013146 | [-0.00765, 0.03591] | [-0.00595, 0.03475] | 0.263 | 1.000 | 1.000 |
| test_expanding | RESID_DRIFT | b1_market_close | brier | 216 | 0.001341 | [-0.03266, 0.03241] | [-0.02263, 0.02658] | 0.939 | 1.000 | 1.000 |
| test_expanding | RESID_DRIFT | b1_market_close | logloss | 216 | 0.004544 | [-0.10287, 0.09962] | [-0.08662, 0.08224] | 0.932 | 1.000 | 1.000 |
| test_expanding | RESID_REV | ask_last | brier | 500 | 0.000242 | [-0.00439, 0.00627] | [-0.00407, 0.00481] | 0.930 | 1.000 | 1.000 |
| test_expanding | RESID_REV | ask_last | logloss | 500 | 0.001611 | [-0.00938, 0.01789] | [-0.00911, 0.01238] | 0.809 | 1.000 | 1.000 |
| test_expanding | RESID_REV | kalshi_mid | brier | 500 | 0.000248 | [-0.00436, 0.00554] | [-0.00430, 0.00495] | 0.928 | 1.000 | 1.000 |
| test_expanding | RESID_REV | kalshi_mid | logloss | 500 | 0.001655 | [-0.00945, 0.01650] | [-0.00903, 0.01226] | 0.805 | 1.000 | 1.000 |
| test_expanding | RESID_REV | b1_market_close | brier | 216 | -0.002742 | [-0.03025, 0.01765] | [-0.02686, 0.02164] | 0.840 | 1.000 | 1.000 |
| test_expanding | RESID_REV | b1_market_close | logloss | 216 | -0.012050 | [-0.10367, 0.05111] | [-0.09186, 0.06137] | 0.779 | 1.000 | 1.000 |
| test_expanding | LGBM_RESID | ask_last | brier | 500 | 0.003724 | [0.00043, 0.00667] | [-0.00565, 0.01329] | 0.420 | 1.000 | 1.000 |
| test_expanding | LGBM_RESID | ask_last | logloss | 500 | 0.013151 | [0.00417, 0.02155] | [-0.00823, 0.03452] | 0.238 | 1.000 | 1.000 |
| test_expanding | LGBM_RESID | kalshi_mid | brier | 500 | 0.003730 | [0.00029, 0.00678] | [-0.00527, 0.01259] | 0.420 | 1.000 | 1.000 |
| test_expanding | LGBM_RESID | kalshi_mid | logloss | 500 | 0.013195 | [0.00516, 0.02142] | [-0.00921, 0.03590] | 0.237 | 1.000 | 1.000 |
| test_expanding | LGBM_RESID | b1_market_close | brier | 216 | -0.005898 | [-0.03335, 0.01727] | [-0.03345, 0.02195] | 0.676 | 1.000 | 1.000 |
| test_expanding | LGBM_RESID | b1_market_close | logloss | 216 | -0.016132 | [-0.10778, 0.05936] | [-0.09922, 0.06346] | 0.722 | 1.000 | 1.000 |
| test_expanding | PLACEBO_PATH | kalshi_mid | brier | 500 | 0.005258 | [0.00067, 0.01248] | [-0.00364, 0.01475] | 0.269 | 1.000 | 1.000 |
| test_expanding | PLACEBO_PATH | kalshi_mid | logloss | 500 | 0.016073 | [-0.00107, 0.04892] | [-0.01091, 0.04525] | 0.248 | 1.000 | 1.000 |

## 3. Fee-adjusted taker ROI by drift decile vs price-matched placebo

Definition: at the anchor, momentum cells bet YES if the signal > 0 and NO if < 0 (reversal = opposite); decile cuts come from nonzero train signal values only and are applied to test rows. Price-matched placebo samples one eligible test row per bet from the same side and 5c price bin. Dollar ROI = sum(profit)/sum(ask), exact taker fee.

| cell | n | dates | games | hit | avg ask | ROI | ROI pre | CI date | CI game | placebo | real-placebo | p_used | q_BH | Holm |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| drift_mid_1_dec1_mom|test_fixed | 13 | 8 | 13 | 0.538 | 0.558 | -0.0716 | -0.0358 | [-0.3696, 0.3121] | [-0.5035, 0.3309] | -0.0563 | -0.0153 | 0.484 | 1.000 | 1.000 |
| drift_mid_1_dec4_mom|test_fixed | 33 | 7 | 33 | 0.606 | 0.538 | 0.0941 | 0.1274 | [-0.1464, 0.3426] | [-0.2148, 0.3746] | -0.0400 | 0.1341 | 0.911 | 1.000 | 1.000 |
| drift_mid_1_dec5_mom|test_fixed | 7 | 4 | 7 | 0.143 | 0.469 | -0.7348 | -0.6951 | [-1.0458, -0.0034] | [-1.0496, -0.2326] | -0.1741 | -0.5606 | 0.020 | 0.332 | 1.000 |
| drift_mid_1_dec6_mom|test_fixed | 15 | 7 | 15 | 0.467 | 0.453 | -0.0103 | 0.0294 | [-0.4274, 0.5994] | [-0.5021, 0.4815] | -0.0197 | 0.0094 | 0.725 | 1.000 | 1.000 |
| drift_mid_1_dec10_mom|test_fixed | 36 | 8 | 36 | 0.639 | 0.546 | 0.1337 | 0.1693 | [-0.1950, 0.4492] | [-0.1424, 0.4022] | -0.0642 | 0.1979 | 0.677 | 1.000 | 1.000 |
| drift_mid_1_dec1_rev|test_fixed | 13 | 8 | 13 | 0.462 | 0.452 | -0.0221 | 0.0221 | [-0.4694, 0.4743] | [-0.5372, 0.4890] | -0.0123 | -0.0098 | 0.895 | 1.000 | 1.000 |
| drift_mid_1_dec10_rev|test_fixed | 36 | 8 | 36 | 0.361 | 0.464 | -0.2630 | -0.2211 | [-0.6130, 0.1372] | [-0.5894, 0.0641] | -0.0391 | -0.2239 | 0.207 | 1.000 | 1.000 |
| PRIMARY_DRIFT_DECILE_MOM_EXTREME | 49 | 8 | 38 | 0.612 | 0.550 | 0.0784 | 0.1140 | [-0.2130, 0.3744] | [-0.1773, 0.3437] | -0.0463 | 0.1246 | 0.893 | 1.000 | 1.000 |
| PRIMARY_MOM_NONZERO_D1 | 104 | 9 | 73 | 0.558 | 0.526 | 0.0237 | 0.0594 | [-0.1998, 0.2624] | [-0.1706, 0.2213] | -0.0447 | 0.0685 | 0.716 | 1.000 | 1.000 |
| drift_mid_3_dec1_mom|test_fixed | 37 | 9 | 37 | 0.514 | 0.549 | -0.1018 | -0.0654 | [-0.3517, 0.1378] | [-0.3674, 0.1736] | -0.0482 | -0.0536 | 0.456 | 1.000 | 1.000 |
| drift_mid_3_dec4_mom|test_fixed | 42 | 7 | 42 | 0.548 | 0.505 | 0.0514 | 0.0844 | [-0.1527, 0.2604] | [-0.2035, 0.2946] | -0.0340 | 0.0854 | 0.720 | 1.000 | 1.000 |
| drift_mid_3_dec5_mom|test_fixed | 17 | 7 | 16 | 0.294 | 0.499 | -0.4493 | -0.4104 | [-0.8374, 0.0992] | [-0.9086, 0.0081] | -0.0988 | -0.3505 | 0.052 | 0.522 | 1.000 |
| drift_mid_3_dec6_mom|test_fixed | 11 | 7 | 11 | 0.182 | 0.294 | -0.4334 | -0.3808 | [-1.0648, 0.2501] | [-1.0638, 0.4111] | 0.1054 | -0.5388 | 0.050 | 0.522 | 1.000 |
| drift_mid_3_dec9_mom|test_fixed | 48 | 8 | 47 | 0.562 | 0.514 | 0.0579 | 0.0936 | [-0.1486, 0.2376] | [-0.1866, 0.3003] | -0.0497 | 0.1076 | 0.591 | 1.000 | 1.000 |
| drift_mid_3_dec10_mom|test_fixed | 29 | 9 | 29 | 0.517 | 0.570 | -0.1276 | -0.0926 | [-0.4197, 0.1691] | [-0.4482, 0.1749] | -0.0478 | -0.0799 | 0.326 | 1.000 | 1.000 |
| drift_mid_3_dec1_rev|test_fixed | 37 | 9 | 37 | 0.486 | 0.461 | 0.0123 | 0.0557 | [-0.2647, 0.3098] | [-0.3226, 0.3331] | -0.0303 | 0.0426 | 0.954 | 1.000 | 1.000 |
| drift_mid_3_dec10_rev|test_fixed | 29 | 9 | 29 | 0.483 | 0.440 | 0.0517 | 0.0972 | [-0.3052, 0.4595] | [-0.3493, 0.4833] | -0.0298 | 0.0815 | 0.878 | 1.000 | 1.000 |
| total_drift_dec1_mom|test_fixed | 27 | 8 | 27 | 0.667 | 0.582 | 0.1107 | 0.1450 | [-0.3062, 0.5388] | [-0.1968, 0.4207] | -0.0765 | 0.1872 | 0.485 | 1.000 | 1.000 |
| total_drift_dec2_mom|test_fixed | 31 | 8 | 31 | 0.548 | 0.494 | 0.0718 | 0.1104 | [-0.1647, 0.3503] | [-0.2239, 0.3417] | -0.0697 | 0.1415 | 0.614 | 1.000 | 1.000 |
| total_drift_dec3_mom|test_fixed | 36 | 8 | 36 | 0.444 | 0.578 | -0.2620 | -0.2308 | [-0.4250, -0.0893] | [-0.4985, -0.0261] | -0.0627 | -0.1993 | 0.016 | 0.326 | 1.000 |
| total_drift_dec4_mom|test_fixed | 54 | 8 | 53 | 0.556 | 0.530 | 0.0171 | 0.0490 | [-0.1851, 0.1840] | [-0.2099, 0.2401] | -0.0465 | 0.0636 | 0.968 | 1.000 | 1.000 |
| total_drift_dec5_mom|test_fixed | 36 | 7 | 33 | 0.472 | 0.598 | -0.2351 | -0.2100 | [-0.3275, -0.0612] | [-0.4760, -0.0315] | -0.0058 | -0.2293 | 0.009 | 0.326 | 1.000 |
| total_drift_dec6_mom|test_fixed | 23 | 6 | 23 | 0.348 | 0.441 | -0.2453 | -0.2118 | [-0.4584, 0.1777] | [-0.5872, -0.0034] | -0.0238 | -0.2215 | 0.010 | 0.326 | 1.000 |
| total_drift_dec7_mom|test_fixed | 50 | 8 | 50 | 0.560 | 0.565 | -0.0375 | -0.0085 | [-0.2878, 0.1110] | [-0.2378, 0.1740] | -0.0293 | -0.0082 | 0.971 | 1.000 | 1.000 |
| total_drift_dec8_mom|test_fixed | 44 | 8 | 44 | 0.705 | 0.662 | 0.0381 | 0.0642 | [-0.1133, 0.1474] | [-0.1471, 0.2202] | -0.0395 | 0.0776 | 0.885 | 1.000 | 1.000 |
| total_drift_dec9_mom|test_fixed | 37 | 8 | 37 | 0.486 | 0.507 | -0.0773 | -0.0400 | [-0.2784, 0.1923] | [-0.3581, 0.2070] | -0.0697 | -0.0076 | 0.356 | 1.000 | 1.000 |
| total_drift_dec10_mom|test_fixed | 26 | 8 | 26 | 0.654 | 0.576 | 0.1001 | 0.1348 | [-0.3420, 0.5029] | [-0.1935, 0.4021] | -0.0567 | 0.1568 | 0.687 | 1.000 | 1.000 |
| RESID_PATH_edge_gt_0.00|test_fixed | 240 | 10 | 151 | 0.575 | 0.510 | 0.0900 | 0.1275 | [-0.0428, 0.2097] | [-0.0571, 0.2191] | -0.0470 | 0.1370 | 0.139 | 1.000 | 1.000 |
| RESID_PATH_edge_gt_0.01|test_fixed | 193 | 10 | 127 | 0.565 | 0.508 | 0.0728 | 0.1107 | [-0.0660, 0.2064] | [-0.0853, 0.2359] | -0.0439 | 0.1167 | 0.344 | 1.000 | 1.000 |
| RESID_PATH_edge_gt_0.02|test_fixed | 162 | 10 | 107 | 0.556 | 0.508 | 0.0555 | 0.0936 | [-0.1203, 0.2024] | [-0.1281, 0.2420] | -0.0435 | 0.0990 | 0.573 | 1.000 | 1.000 |
| RESID_DRIFT_edge_gt_0.00|test_fixed | 220 | 10 | 133 | 0.559 | 0.522 | 0.0340 | 0.0701 | [-0.1242, 0.1767] | [-0.1193, 0.1735] | -0.0509 | 0.0849 | 0.859 | 1.000 | 1.000 |
| RESID_DRIFT_edge_gt_0.01|test_fixed | 182 | 10 | 114 | 0.555 | 0.511 | 0.0481 | 0.0858 | [-0.1474, 0.2370] | [-0.1147, 0.2089] | -0.0537 | 0.1018 | 0.844 | 1.000 | 1.000 |
| RESID_DRIFT_edge_gt_0.02|test_fixed | 137 | 9 | 90 | 0.569 | 0.499 | 0.1010 | 0.1404 | [-0.1260, 0.3284] | [-0.0762, 0.2825] | -0.0715 | 0.1726 | 0.598 | 1.000 | 1.000 |
| LGBM_RESID_edge_gt_0.00|test_fixed | 405 | 10 | 238 | 0.491 | 0.460 | 0.0312 | 0.0683 | [-0.0331, 0.1040] | [-0.0720, 0.1284] | -0.0415 | 0.0728 | 0.152 | 1.000 | 1.000 |
| LGBM_RESID_edge_gt_0.01|test_fixed | 349 | 10 | 220 | 0.524 | 0.481 | 0.0547 | 0.0910 | [-0.0084, 0.1316] | [-0.0491, 0.1633] | -0.0378 | 0.0925 | 0.498 | 1.000 | 1.000 |
| LGBM_RESID_edge_gt_0.02|test_fixed | 286 | 10 | 194 | 0.559 | 0.489 | 0.1065 | 0.1433 | [0.0394, 0.1842] | [-0.0057, 0.2201] | -0.0298 | 0.1363 | 0.655 | 1.000 | 1.000 |
**Drift decile detail (drift_mid_1 momentum, test fixed, train-decile thresholds):**
| direction | decile | n | dates | hit | avg ask | ROI | CI date lo | CI game lo | placebo | p_used |
|---|---|---|---|---|---|---|---|---|---|---|
| momentum | 1 | 13 | 8 | 0.538 | 0.558 | -0.0716 | -0.3696 | -0.5035 | -0.0563 | 0.484 |
| momentum | 4 | 33 | 7 | 0.606 | 0.538 | 0.0941 | -0.1464 | -0.2148 | -0.0400 | 0.911 |
| momentum | 5 | 7 | 4 | 0.143 | 0.469 | -0.7348 | -1.0458 | -1.0496 | -0.1741 | 0.020 |
| momentum | 6 | 15 | 7 | 0.467 | 0.453 | -0.0103 | -0.4274 | -0.5021 | -0.0197 | 0.725 |
| momentum | 10 | 36 | 8 | 0.639 | 0.546 | 0.1337 | -0.1950 | -0.1424 | -0.0642 | 0.677 |
| reversal | 1 | 13 | 8 | 0.462 | 0.452 | -0.0221 | -0.4694 | -0.5372 | -0.0123 | 0.895 |
| reversal | 10 | 36 | 8 | 0.361 | 0.464 | -0.2630 | -0.6130 | -0.5894 | -0.0391 | 0.207 |

## 4. Feature discovery: new candidate variables, strict WF OOS

| feature | cov rows | train n | test n | beta/sd | fixed ΔBrier | p | q_BH | Holm | fixed ΔLL | exp ΔBrier | p | q_BH | Holm | placebo ΔBrier |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| cand_rest_diff | 522 | 272 | 250 | 0.1090 | -0.002705 | 0.678 | 1.000 | 1.000 | -0.009628 | 0.002083 | 0.658 | 1.000 | 1.000 | -0.004351 |
| cand_congestion_diff | 522 | 272 | 250 | -0.1356 | -0.004399 | 0.412 | 1.000 | 1.000 | -0.012723 | 0.000166 | 0.961 | 1.000 | 1.000 | -0.005190 |
| cand_luck_form_diff | 522 | 272 | 250 | -0.0099 | -0.005484 | 0.103 | 0.939 | 1.000 | -0.014958 | -0.001094 | 0.780 | 1.000 | 1.000 | 0.012375 |
| cand_rotation_share_diff | 454 | 242 | 212 | -0.0194 | -0.011152 | 0.015 | 0.326 | 1.000 | -0.031775 | -0.003501 | 0.337 | 1.000 | 1.000 | -0.010626 |
| cand_shot_diet_diff | 454 | 242 | 212 | 0.2706 | -0.001168 | 0.867 | 1.000 | 1.000 | -0.006193 | 0.000960 | 0.856 | 1.000 | 1.000 | 0.004305 |
| cand_pace_diff | 522 | 272 | 250 | 0.0214 | -0.004877 | 0.166 | 1.000 | 1.000 | -0.013853 | -0.002565 | 0.462 | 1.000 | 1.000 | -0.006247 |
| cand_path_vol | 1258 | 760 | 498 | -0.0050 | -0.000392 | 0.262 | 1.000 | 1.000 | -0.001047 | -0.000249 | 0.328 | 1.000 | 1.000 | -0.000294 |
| cand_quote_cadence | 1260 | 760 | 500 | 0.0020 | -0.000393 | 0.246 | 1.000 | 1.000 | -0.001051 | -0.000264 | 0.306 | 1.000 | 1.000 | -0.000392 |
Each candidate adds one standardized variable to calibrated logit(mid) (ridge l2=5) fit on earlier ET dates only; fixed = train 12-03..12-12 test 12-13..12-26; expanding = refit per ET test date; placebo = game-block permuted candidate (fixed fit); q_BH/Holm are global across all 182 ledger cells. Box/game candidates cover NBA/NHL/NFL only (cand_path_vol and cand_quote_cadence cover all sports).

## 5. Multiplicity and pass/fail gate

- Ledger: 182 cells (182 with p-values) across families {'roi_selection': 70, 'feature': 32, 'brier_sport_vs_mid': 16, 'brier_test_fixed_vs_ask_last': 10, 'brier_test_fixed_vs_kalshi_mid': 10, 'brier_test_fixed_vs_b1': 10, 'brier_test_expanding_vs_ask_last': 10, 'brier_test_expanding_vs_kalshi_mid': 10, 'brier_test_expanding_vs_b1': 10, 'placebo_path_test_fixed_vs_mid': 2, 'placebo_path_test_expanding_vs_mid': 2}; global BH q<=0.05=0 (beneficial 0, harmful 0); Holm<=0.05=0; beneficial under both BH and Holm=0.
- Primary predeclared ROI gate checks on `PRIMARY_MOM_NONZERO_D1`: roi_positive=True, ci_date_lo_gt0=False, ci_game_lo_gt0=False, n_ge_50=True, dates_ge_15=False, bh_q_le_05=False, holm_le_05=False, beats_ask_brier=True, beats_mid_brier=True, beats_b1_brier=True, beats_ask_logloss=True, beats_mid_logloss=True, beats_b1_logloss=True; all=False.
- Calibration/process win after global BH and Holm: False. Any ROI cell passes all EDGE gates: False.
- EDGE requires OOS fee-adjusted ROI >0 at real asks with game- and ET-date-clustered 95% CI lower bound >0, BH q<=0.05 and Holm, n>=50 bets over >=15 ET dates, and the model beats B1_market_close and Kalshi mid on Brier/log-loss. The fixed test window has only 10 ET dates with near-tip quotes (max 14 calendar ET dates), so the >=15 ET-date gate is structurally impossible on the fixed split. Verdict: **NO EDGE**.
- **Frozen evaluator / blind recompute:** frozen_evaluator on the primary model's chosen-side OOS test table (real Kalshi ask, taker fee) reported {"n": 500, "hit_rate": 0.59, "brier": 0.17152379788431954, "log_loss": 0.5021222664196024, "brier_model": 0.17152379788431954, "brier_market": 0.1713992, "brier_skill_vs_market": -0.000726945541866808, "roi_pre_fee": 0.11103470489336763, "roi_post_fee": 0.0709387578012874, "roi_post_fee_boot95_cluster": [-0.04811652274257207, 0.21767874820299296], "p_value_roi_post_fee_le0": 0.15806988352745424, "cluster_col": "game_id", "n_clusters": 250}; blind_recompute result=REPRO_OK_NO_EDGE (reproduction_ok=True, brier_skill_vs_market=-0.000726945541866808, n_recomputed=500).

## 6. Artifacts and hygiene

- Report: `/workspace/master-betting/research/freebuff_runs/fbq857_ml_kalshi_snapshot_price_path_momentum_residual.md`; metrics JSON: `/workspace/master-betting/research/freebuff_runs/fbq857_ml_kalshi_snapshot_price_path_momentum_residual.json`; script: `/workspace/master-betting/research/freebuff_runs/fbq857_ml_kalshi_snapshot_price_path_momentum_residual.py`. No `_preds.csv` is kept because the verdict is NO EDGE; transient OOS prediction tables used for frozen_evaluator/blind_recompute were deleted. All intermediate panels/agent37 outputs/worker files are removed from `research/freebuff_runs/fbq857_work/`; shared input parquets and other studies untouched; no existing study report overwritten; MASTER_FINDINGS append-only.
