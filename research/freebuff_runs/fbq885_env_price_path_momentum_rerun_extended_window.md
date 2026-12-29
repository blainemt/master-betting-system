# FBQ-885: Rigor Rerun of FBQ-857 — Kalshi Pregame Price-Path Momentum Residual on the Extended 12-11..12-26 Window

Research only. Read-only derived parquets/JSON; no SQLite opened. No bets/RFQs/trading API calls, no recorder/live model/daemon changes, no git commit/push. All new files are inside `research/freebuff_runs/`. Heavy model fits, bootstrap loops, ROI grid and feature sweeps ran in Agent37 Tier 2 cloud sandboxes; local Python built compact inputs, ran frozen_evaluator/blind_recompute checks and formatted this report.

Generated: 2026-12-28T18:08:59Z

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## 0. Strongest counterargument first

- Efficient pregame prices are near-martingales: snapshot-to-snapshot ask drifts are tiny (mostly 0c or 1c) and the exact taker fee is about 1.3-2.0c per contract on mid-priced games, so any path predictability must be larger than the fee plus 1c spread before a taker ROI can exist. The residual model gain over the Kalshi mid is ΔBrier=0.008422 / Δlogloss=0.023079 on the fixed test split (p_used=0.104 Brier, 0.062 logloss), far too small vs the fee.
- Primary predeclared fee-adjusted taker cell `PRIMARY_MOM_NONZERO_D1` on real Kalshi asks (spread<=0.05, exact fee): n=139 bets over 11 ET dates / 98 games, ROI post-fee=0.0290 (pre-fee=0.0658), date-clustered 95% CI [-0.1568, 0.2047], game-clustered 95% CI [-0.1517, 0.2068], price-matched placebo ROI -0.0627; it fails the n>=50 / >=15 ET-date / CI>0 / BH+Holm gates.
- Structural gate limit: the extended fixed test window 2026-12-11..2026-12-26 has at most 16 calendar ET dates (and the verified snapshot file has near-tip anchors on 12 ET dates: 2026-12-11, 2026-12-12, 2026-12-13, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-24, 2026-12-25, 2026-12-26). The verified score tables end on 2026-12-26, so the extension adds only 2 near-tip ET dates vs FBQ-857's 10; the >=15 ET-date EDGE gate remains unreachable on verified data. No OOS model beats Kalshi mid or last ask after global BH/Holm, so the verdict is NO EDGE.
- Confidence: high for NO EDGE on OOS fee-adjusted taker ROI and on residual path accuracy in this Dec-2026 game sample; moderate for the feature-discovery nulls because pro-league box/game candidate coverage is about 31% of panel rows (NCAAB has no score/box tables locally) and the two newest candidates cover path microstructure (all sports) and NBA injuries only.


## 1. Verified data, guardrails and fixed split

| input (read-only derived) | verified rows / note |
|---|---|
| `kalshi_pregame_snapshots.parquet` | 3,028,906 rows; cols snapshot_id, sport, series, ticker, game_start_utc, minutes_to_tip, pregame, side, bid, ask, market_status |
| `book_game_snapshots_dec.parquet` | 1,515,041 rows; cols sport, snapshot_ts, event_id, commence_time, home_team, away_team, bookmaker, market, outcome, point, price, lead_h |
| `sharp_event_odds.parquet` | 5,442,994 rows; Pinnacle rows=0; audit only |
| `research/forward_tracker/results.jsonl` | 34,399 lines; game tickers: KXNCAAMBGAME=440, NBA/NHL/NFL=0 |
| `nba_games` / `nhl_games` / `nfl_games` | 3,904 / 4,547 / 1,127 rows |
| `nba_box_player_games` / `nhl_box_player_games` | 6,579 / 17,712 rows; feature discovery only |
| `nba_injury_snapshots` | 14,430 rows; feature discovery only (causal pregame availability) |

- **F3 guardrail audit:** full multi-date `quote_time_log` + `results.jsonl` Dec-2026 coverage: 3256286 pregame rows, 74717 tickers, settled 33736 legs / 976 games / 22 ET dates; gate (15+ dates, 23k+ legs) = True. F3 is PASS as an audit; no F3 claim is made here because the study panel is the verified `kalshi_pregame_snapshots` game-winner series (no single-date `real_kalshi_combos.jsonl` used).
- **Panel audit:** raw snapshot rows=3,028,906; 4 game series rows=149,196 / 2,184 tickers / 1,092 events; paired yes/no quotes=68,701 (2,006 tickers; 178 tickers had only locked 0.01/1.00 quotes); anchor (0<mtt<=60) tickers=1,689 across 20 ET dates; cross-team opponent feature coverage=1688/1688.
- **Outcomes:** NCAAB by ticker join to `results.jsonl` (440 finalized KXNCAAMBGAME tickers in file, 369 matched to anchor tickers; the opposite team ticker of the same event gets the binary complement). NBA/NHL/NFL graded from verified score tables on ET slate_date (no NBA/NHL/NFL game tickers exist in `results.jsonl`; audited above). Graded rows=1260 of 1688 panel rows; ungraded=428 (mostly NCAAB games without a tracked ticker in results.jsonl and events whose anchor is absent).
- **Tradeable panel (graded, yes & no spread<=0.05, 0<ask<1):** rows=1260 (train 578, test 682 / 341 games / 12 ET dates); spread-excluded graded rows=0; anchor with <2 snapshots=8. Test dates: 2026-12-11, 2026-12-12, 2026-12-13, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-24, 2026-12-25, 2026-12-26.
- **Split:** train ET slate_date 2026-12-03..2026-12-10; test 2026-12-11..2026-12-26, expanding by ET date (each test date fit on all strictly earlier dates); zero game overlap by construction; no Nov 28-29 fitting. Prior-season Kalshi game paths do not exist in the verified inputs, so no prior-season Kalshi walk-forward is possible; prior games in nba/nhl/nfl tables are used only to build strictly-causal candidate features.
- **Guardrails:** exact taker fee `ceil(0.07*p*(1-p)*100)/100`; real Kalshi asks only; spread<=0.05; DNP excluded by game markets; `translated_main_fair` used=0; no maker-ROI claim (no maker sim invoked; shadow data absent); B1_market_close = real-vig book consensus close (book_game_snapshots_dec h2h, per-book devig sumimp>1.02, median over >=2 books with median overround>1.02; coverage 430 rows all / 306 test rows).

## 2. Calibration of last ask, Kalshi mid, B1 close and residual models (test fixed)

| model | n | hit | mean_p | Brier | logloss | ECE10 |
|---|---|---|---|---|---|---|
| ask_last | 682 | 0.5000 | 0.5055 | 0.16420 | 0.48393 | 0.04720 |
| kalshi_mid | 682 | 0.5000 | 0.5005 | 0.16419 | 0.48390 | 0.03834 |
| b1_market_close | 250 | 0.5000 | 0.5000 | 0.19166 | 0.56147 | 0.04422 |
| ask_calibrated | 682 | 0.5000 | 0.5002 | 0.16423 | 0.48344 | 0.04077 |
| mid_calibrated | 682 | 0.5000 | 0.4999 | 0.16425 | 0.48348 | 0.04283 |
| RESID_PATH | 682 | 0.5000 | 0.5014 | 0.17261 | 0.50698 | 0.03700 |
| RESID_DRIFT | 682 | 0.5000 | 0.4983 | 0.16858 | 0.49434 | 0.04087 |
| RESID_REV | 682 | 0.5000 | 0.4989 | 0.16397 | 0.48363 | 0.03360 |
| LGBM_RESID | 682 | 0.5000 | 0.4997 | 0.16880 | 0.49972 | 0.06165 |
- Naive bet-YES-every-row at the last ask (test fixed, exact taker fee): ROI post-fee -0.0439 (pre-fee -0.0109).

**Paired OOS deltas vs last ask, Kalshi mid and B1_market_close (negative = model better; game- and ET-date-clustered; global BH/Holm):**

| subset | model | baseline | metric | n | Δ | CI date | CI game | p_used | q_BH | Holm |
|---|---|---|---|---|---|---|---|---|---|---|
| test_fixed | ask_calibrated | ask_last | brier | 682 | 0.000030 | [-0.00038, 0.00062] | [-0.00046, 0.00053] | 0.913 | 0.969 | 1.000 |
| test_fixed | ask_calibrated | ask_last | logloss | 682 | -0.000492 | [-0.00194, 0.00193] | [-0.00210, 0.00124] | 0.620 | 0.969 | 1.000 |
| test_fixed | ask_calibrated | kalshi_mid | brier | 682 | 0.000035 | [-0.00041, 0.00067] | [-0.00046, 0.00054] | 0.903 | 0.969 | 1.000 |
| test_fixed | ask_calibrated | kalshi_mid | logloss | 682 | -0.000466 | [-0.00197, 0.00203] | [-0.00212, 0.00122] | 0.648 | 0.969 | 1.000 |
| test_fixed | ask_calibrated | b1_market_close | brier | 250 | -0.004019 | [-0.02458, 0.01285] | [-0.02458, 0.01470] | 0.709 | 0.969 | 1.000 |
| test_fixed | ask_calibrated | b1_market_close | logloss | 250 | -0.015502 | [-0.08174, 0.03912] | [-0.08364, 0.04793] | 0.661 | 0.969 | 1.000 |
| test_fixed | RESID_PATH | ask_last | brier | 682 | 0.008417 | [-0.00299, 0.01665] | [0.00061, 0.01772] | 0.105 | 0.695 | 1.000 |
| test_fixed | RESID_PATH | ask_last | logloss | 682 | 0.023053 | [-0.00603, 0.04209] | [0.00114, 0.04689] | 0.063 | 0.695 | 1.000 |
| test_fixed | RESID_PATH | kalshi_mid | brier | 682 | 0.008422 | [-0.00272, 0.01666] | [0.00022, 0.01708] | 0.104 | 0.695 | 1.000 |
| test_fixed | RESID_PATH | kalshi_mid | logloss | 682 | 0.023079 | [-0.00385, 0.04221] | [0.00127, 0.04708] | 0.062 | 0.695 | 1.000 |
| test_fixed | RESID_PATH | b1_market_close | brier | 250 | 0.013778 | [-0.01743, 0.04348] | [-0.01129, 0.03870] | 0.395 | 0.969 | 1.000 |
| test_fixed | RESID_PATH | b1_market_close | logloss | 250 | 0.027117 | [-0.06620, 0.10369] | [-0.05041, 0.09724] | 0.551 | 0.969 | 1.000 |
| test_fixed | RESID_DRIFT | ask_last | brier | 682 | 0.004382 | [-0.00514, 0.01315] | [-0.00306, 0.01240] | 0.336 | 0.969 | 1.000 |
| test_fixed | RESID_DRIFT | ask_last | logloss | 682 | 0.010410 | [-0.01284, 0.03072] | [-0.00761, 0.03068] | 0.328 | 0.969 | 1.000 |
| test_fixed | RESID_DRIFT | kalshi_mid | brier | 682 | 0.004387 | [-0.00518, 0.01228] | [-0.00244, 0.01260] | 0.335 | 0.969 | 1.000 |
| test_fixed | RESID_DRIFT | kalshi_mid | logloss | 682 | 0.010437 | [-0.01277, 0.02997] | [-0.00656, 0.03042] | 0.326 | 0.969 | 1.000 |
| test_fixed | RESID_DRIFT | b1_market_close | brier | 250 | 0.008436 | [-0.02052, 0.03542] | [-0.01857, 0.03305] | 0.581 | 0.969 | 1.000 |
| test_fixed | RESID_DRIFT | b1_market_close | logloss | 250 | 0.011714 | [-0.06914, 0.08523] | [-0.06655, 0.07572] | 0.787 | 0.969 | 1.000 |
| test_fixed | RESID_REV | ask_last | brier | 682 | -0.000224 | [-0.00392, 0.00426] | [-0.00393, 0.00338] | 0.909 | 0.969 | 1.000 |
| test_fixed | RESID_REV | ask_last | logloss | 682 | -0.000299 | [-0.00760, 0.01056] | [-0.00807, 0.00804] | 0.949 | 0.969 | 1.000 |
| test_fixed | RESID_REV | kalshi_mid | brier | 682 | -0.000219 | [-0.00361, 0.00424] | [-0.00385, 0.00344] | 0.911 | 0.969 | 1.000 |
| test_fixed | RESID_REV | kalshi_mid | logloss | 682 | -0.000272 | [-0.00808, 0.01050] | [-0.00864, 0.00781] | 0.954 | 0.969 | 1.000 |
| test_fixed | RESID_REV | b1_market_close | brier | 250 | -0.002643 | [-0.02620, 0.01385] | [-0.02179, 0.01811] | 0.816 | 0.969 | 1.000 |
| test_fixed | RESID_REV | b1_market_close | logloss | 250 | -0.011242 | [-0.08569, 0.04297] | [-0.07684, 0.04719] | 0.756 | 0.969 | 1.000 |
| test_fixed | LGBM_RESID | ask_last | brier | 682 | 0.004607 | [-0.00222, 0.00880] | [-0.00198, 0.01148] | 0.220 | 0.866 | 1.000 |
| test_fixed | LGBM_RESID | ask_last | logloss | 682 | 0.015795 | [-0.00146, 0.02667] | [-0.00177, 0.03355] | 0.095 | 0.695 | 1.000 |
| test_fixed | LGBM_RESID | kalshi_mid | brier | 682 | 0.004612 | [-0.00170, 0.00890] | [-0.00263, 0.01163] | 0.219 | 0.866 | 1.000 |
| test_fixed | LGBM_RESID | kalshi_mid | logloss | 682 | 0.015821 | [0.00073, 0.02690] | [-0.00327, 0.03308] | 0.095 | 0.695 | 1.000 |
| test_fixed | LGBM_RESID | b1_market_close | brier | 250 | 0.000769 | [-0.02440, 0.01890] | [-0.02238, 0.02286] | 0.949 | 0.969 | 1.000 |
| test_fixed | LGBM_RESID | b1_market_close | logloss | 250 | -0.004127 | [-0.07985, 0.04787] | [-0.06789, 0.06123] | 0.911 | 0.969 | 1.000 |
| test_fixed | PLACEBO_PATH | kalshi_mid | brier | 682 | 0.002880 | [-0.00335, 0.00888] | [-0.00278, 0.00840] | 0.356 | 0.969 | 1.000 |
| test_fixed | PLACEBO_PATH | kalshi_mid | logloss | 682 | 0.005963 | [-0.00890, 0.02603] | [-0.00645, 0.01881] | 0.457 | 0.969 | 1.000 |
| test_expanding | ask_calibrated | ask_last | brier | 682 | 0.000433 | [-0.00060, 0.00199] | [-0.00083, 0.00164] | 0.542 | 0.969 | 1.000 |
| test_expanding | ask_calibrated | ask_last | logloss | 682 | 0.000619 | [-0.00271, 0.00617] | [-0.00340, 0.00521] | 0.797 | 0.969 | 1.000 |
| test_expanding | ask_calibrated | kalshi_mid | brier | 682 | 0.000438 | [-0.00057, 0.00209] | [-0.00075, 0.00167] | 0.542 | 0.969 | 1.000 |
| test_expanding | ask_calibrated | kalshi_mid | logloss | 682 | 0.000646 | [-0.00286, 0.00651] | [-0.00326, 0.00517] | 0.791 | 0.969 | 1.000 |
| test_expanding | ask_calibrated | b1_market_close | brier | 250 | -0.003747 | [-0.02511, 0.01218] | [-0.02502, 0.01493] | 0.732 | 0.969 | 1.000 |
| test_expanding | ask_calibrated | b1_market_close | logloss | 250 | -0.013990 | [-0.09316, 0.04412] | [-0.08245, 0.05415] | 0.702 | 0.969 | 1.000 |
| test_expanding | RESID_PATH | ask_last | brier | 682 | 0.006463 | [-0.00262, 0.01485] | [-0.00025, 0.01464] | 0.172 | 0.773 | 1.000 |
| test_expanding | RESID_PATH | ask_last | logloss | 682 | 0.016782 | [-0.00274, 0.03546] | [-0.00205, 0.03804] | 0.121 | 0.695 | 1.000 |
| test_expanding | RESID_PATH | kalshi_mid | brier | 682 | 0.006468 | [-0.00270, 0.01444] | [-0.00076, 0.01401] | 0.171 | 0.773 | 1.000 |
| test_expanding | RESID_PATH | kalshi_mid | logloss | 682 | 0.016809 | [-0.00156, 0.03574] | [-0.00212, 0.03728] | 0.120 | 0.695 | 1.000 |
| test_expanding | RESID_PATH | b1_market_close | brier | 250 | 0.005918 | [-0.02416, 0.03383] | [-0.01817, 0.03196] | 0.707 | 0.969 | 1.000 |
| test_expanding | RESID_PATH | b1_market_close | logloss | 250 | 0.014684 | [-0.08055, 0.09723] | [-0.06890, 0.08574] | 0.755 | 0.969 | 1.000 |
| test_expanding | RESID_DRIFT | ask_last | brier | 682 | 0.004449 | [-0.00191, 0.01173] | [-0.00207, 0.01144] | 0.207 | 0.863 | 1.000 |
| test_expanding | RESID_DRIFT | ask_last | logloss | 682 | 0.012113 | [-0.00128, 0.03086] | [-0.00400, 0.02928] | 0.164 | 0.773 | 1.000 |
| test_expanding | RESID_DRIFT | kalshi_mid | brier | 682 | 0.004454 | [-0.00234, 0.01106] | [-0.00162, 0.01127] | 0.206 | 0.863 | 1.000 |
| test_expanding | RESID_DRIFT | kalshi_mid | logloss | 682 | 0.012139 | [-0.00283, 0.03079] | [-0.00338, 0.02872] | 0.164 | 0.773 | 1.000 |
| test_expanding | RESID_DRIFT | b1_market_close | brier | 250 | 0.002547 | [-0.02437, 0.03003] | [-0.02086, 0.02610] | 0.865 | 0.969 | 1.000 |
| test_expanding | RESID_DRIFT | b1_market_close | logloss | 250 | 0.006869 | [-0.08301, 0.08215] | [-0.06580, 0.08083] | 0.880 | 0.969 | 1.000 |
| test_expanding | RESID_REV | ask_last | brier | 682 | 0.000011 | [-0.00340, 0.00420] | [-0.00328, 0.00358] | 0.995 | 0.995 | 1.000 |
| test_expanding | RESID_REV | ask_last | logloss | 682 | 0.000411 | [-0.00763, 0.01154] | [-0.00792, 0.00953] | 0.933 | 0.969 | 1.000 |
| test_expanding | RESID_REV | kalshi_mid | brier | 682 | 0.000017 | [-0.00322, 0.00427] | [-0.00351, 0.00384] | 0.993 | 0.995 | 1.000 |
| test_expanding | RESID_REV | kalshi_mid | logloss | 682 | 0.000438 | [-0.00755, 0.01182] | [-0.00754, 0.00922] | 0.929 | 0.969 | 1.000 |
| test_expanding | RESID_REV | b1_market_close | brier | 250 | -0.002229 | [-0.02424, 0.01489] | [-0.02154, 0.01866] | 0.847 | 0.969 | 1.000 |
| test_expanding | RESID_REV | b1_market_close | logloss | 250 | -0.010127 | [-0.08450, 0.04325] | [-0.08021, 0.05086] | 0.782 | 0.969 | 1.000 |
| test_expanding | LGBM_RESID | ask_last | brier | 682 | 0.001575 | [-0.00401, 0.00481] | [-0.00554, 0.00876] | 0.670 | 0.969 | 1.000 |
| test_expanding | LGBM_RESID | ask_last | logloss | 682 | 0.007642 | [-0.00457, 0.01557] | [-0.01066, 0.02600] | 0.396 | 0.969 | 1.000 |
| test_expanding | LGBM_RESID | kalshi_mid | brier | 682 | 0.001580 | [-0.00431, 0.00468] | [-0.00633, 0.00872] | 0.669 | 0.969 | 1.000 |
| test_expanding | LGBM_RESID | kalshi_mid | logloss | 682 | 0.007668 | [-0.00510, 0.01641] | [-0.01030, 0.02473] | 0.394 | 0.969 | 1.000 |
| test_expanding | LGBM_RESID | b1_market_close | brier | 250 | -0.006099 | [-0.02904, 0.01372] | [-0.02911, 0.01766] | 0.609 | 0.969 | 1.000 |
| test_expanding | LGBM_RESID | b1_market_close | logloss | 250 | -0.014971 | [-0.09641, 0.04550] | [-0.08681, 0.05533] | 0.692 | 0.969 | 1.000 |
| test_expanding | PLACEBO_PATH | kalshi_mid | brier | 682 | 0.003581 | [-0.00183, 0.00810] | [-0.00190, 0.00906] | 0.200 | 0.863 | 1.000 |
| test_expanding | PLACEBO_PATH | kalshi_mid | logloss | 682 | 0.009043 | [-0.00407, 0.02031] | [-0.00492, 0.02214] | 0.169 | 0.773 | 1.000 |

## 3. Fee-adjusted taker ROI by drift decile vs price-matched placebo

Definition: at the anchor, momentum cells bet YES if the signal > 0 and NO if < 0 (reversal = opposite); decile cuts come from nonzero train signal values only and are applied to test rows. Price-matched placebo samples one eligible test row per bet from the same side and 5c price bin. Dollar ROI = sum(profit)/sum(ask), exact taker fee.

| cell | n | dates | games | hit | avg ask | ROI | ROI pre | CI date | CI game | placebo | real-placebo | p_used | q_BH | Holm |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| drift_mid_1_dec1_mom|test_fixed | 15 | 9 | 15 | 0.533 | 0.555 | -0.0745 | -0.0385 | [-0.3572, 0.2577] | [-0.4662, 0.3583] | -0.0879 | 0.0134 | 0.536 | 0.969 | 1.000 |
| drift_mid_1_dec5_mom|test_fixed | 51 | 10 | 51 | 0.549 | 0.521 | 0.0192 | 0.0546 | [-0.2117, 0.1775] | [-0.2240, 0.2570] | -0.0661 | 0.0854 | 0.526 | 0.969 | 1.000 |
| drift_mid_1_dec6_mom|test_fixed | 21 | 9 | 21 | 0.476 | 0.442 | 0.0377 | 0.0776 | [-0.3878, 0.5355] | [-0.3792, 0.4576] | -0.0265 | 0.0642 | 0.658 | 0.969 | 1.000 |
| drift_mid_1_dec10_mom|test_fixed | 52 | 10 | 52 | 0.577 | 0.522 | 0.0674 | 0.1046 | [-0.2055, 0.3692] | [-0.1802, 0.2821] | -0.0742 | 0.1416 | 0.919 | 0.969 | 1.000 |
| drift_mid_1_dec1_rev|test_fixed | 15 | 9 | 15 | 0.467 | 0.455 | -0.0190 | 0.0249 | [-0.4157, 0.4149] | [-0.5724, 0.4855] | 0.0314 | -0.0504 | 0.948 | 0.969 | 1.000 |
| drift_mid_1_dec10_rev|test_fixed | 52 | 10 | 52 | 0.423 | 0.488 | -0.1723 | -0.1325 | [-0.5025, 0.1278] | [-0.4074, 0.0891] | -0.0345 | -0.1378 | 0.236 | 0.882 | 1.000 |
| PRIMARY_DRIFT_DECILE_MOM_EXTREME | 67 | 10 | 54 | 0.567 | 0.530 | 0.0341 | 0.0710 | [-0.2218, 0.2903] | [-0.2325, 0.2635] | -0.0653 | 0.0994 | 0.910 | 0.969 | 1.000 |
| PRIMARY_MOM_NONZERO_D1 | 139 | 11 | 98 | 0.547 | 0.513 | 0.0290 | 0.0658 | [-0.1568, 0.2047] | [-0.1517, 0.2068] | -0.0627 | 0.0917 | 0.610 | 0.969 | 1.000 |
| drift_mid_3_dec1_mom|test_fixed | 44 | 11 | 44 | 0.455 | 0.532 | -0.1828 | -0.1457 | [-0.4698, 0.0390] | [-0.4307, 0.0616] | -0.0542 | -0.1287 | 0.173 | 0.773 | 1.000 |
| drift_mid_3_dec4_mom|test_fixed | 54 | 8 | 54 | 0.611 | 0.516 | 0.1523 | 0.1853 | [-0.0958, 0.3546] | [-0.0448, 0.3685] | -0.0327 | 0.1850 | 0.771 | 0.969 | 1.000 |
| drift_mid_3_dec5_mom|test_fixed | 23 | 9 | 22 | 0.348 | 0.502 | -0.3455 | -0.3074 | [-0.7517, 0.0422] | [-0.7065, 0.0106] | -0.1323 | -0.2132 | 0.022 | 0.352 | 1.000 |
| drift_mid_3_dec6_mom|test_fixed | 15 | 8 | 15 | 0.333 | 0.363 | -0.1268 | -0.0809 | [-0.8180, 0.3005] | [-0.7223, 0.4656] | 0.0379 | -0.1647 | 0.244 | 0.882 | 1.000 |
| drift_mid_3_dec9_mom|test_fixed | 66 | 10 | 65 | 0.545 | 0.513 | 0.0287 | 0.0641 | [-0.1559, 0.2592] | [-0.1580, 0.2291] | -0.0690 | 0.0976 | 0.861 | 0.969 | 1.000 |
| drift_mid_3_dec10_mom|test_fixed | 35 | 11 | 35 | 0.457 | 0.557 | -0.2146 | -0.1786 | [-0.5051, 0.0367] | [-0.4817, 0.0624] | -0.0508 | -0.1638 | 0.090 | 0.695 | 1.000 |
| drift_mid_3_dec1_rev|test_fixed | 44 | 11 | 44 | 0.545 | 0.478 | 0.0988 | 0.1401 | [-0.1551, 0.3687] | [-0.1690, 0.3657] | -0.0330 | 0.1318 | 0.661 | 0.969 | 1.000 |
| drift_mid_3_dec10_rev|test_fixed | 35 | 11 | 35 | 0.543 | 0.453 | 0.1531 | 0.1972 | [-0.1615, 0.4959] | [-0.1945, 0.4781] | -0.0568 | 0.2099 | 0.535 | 0.969 | 1.000 |
| total_drift_dec1_mom|test_fixed | 44 | 10 | 44 | 0.682 | 0.608 | 0.0897 | 0.1207 | [-0.1563, 0.4223] | [-0.1163, 0.3093] | -0.0396 | 0.1292 | 0.465 | 0.969 | 1.000 |
| total_drift_dec2_mom|test_fixed | 44 | 10 | 44 | 0.568 | 0.508 | 0.0819 | 0.1191 | [-0.1652, 0.2819] | [-0.1714, 0.3206] | -0.0168 | 0.0987 | 0.911 | 0.969 | 1.000 |
| total_drift_dec3_mom|test_fixed | 57 | 10 | 57 | 0.491 | 0.589 | -0.1955 | -0.1657 | [-0.3401, -0.0837] | [-0.3859, -0.0276] | -0.0446 | -0.1509 | 0.002 | 0.085 | 0.335 |
| total_drift_dec4_mom|test_fixed | 70 | 10 | 69 | 0.529 | 0.504 | 0.0159 | 0.0485 | [-0.1586, 0.1531] | [-0.1726, 0.2202] | -0.0419 | 0.0577 | 0.839 | 0.969 | 1.000 |
| total_drift_dec5_mom|test_fixed | 51 | 9 | 48 | 0.451 | 0.588 | -0.2586 | -0.2326 | [-0.3580, -0.1428] | [-0.4430, -0.0728] | -0.0250 | -0.2336 | 0.001 | 0.085 | 0.225 |
| total_drift_dec6_mom|test_fixed | 43 | 8 | 41 | 0.395 | 0.436 | -0.1275 | -0.0933 | [-0.4135, 0.0707] | [-0.3518, 0.0639] | -0.0403 | -0.0872 | 0.012 | 0.217 | 1.000 |
| total_drift_dec7_mom|test_fixed | 79 | 10 | 79 | 0.595 | 0.598 | -0.0330 | -0.0059 | [-0.2103, 0.0990] | [-0.1866, 0.1155] | -0.0355 | 0.0025 | 0.832 | 0.969 | 1.000 |
| total_drift_dec8_mom|test_fixed | 41 | 9 | 41 | 0.659 | 0.656 | -0.0205 | 0.0045 | [-0.2426, 0.1050] | [-0.2106, 0.1396] | -0.0159 | -0.0045 | 0.403 | 0.969 | 1.000 |
| total_drift_dec9_mom|test_fixed | 57 | 10 | 57 | 0.526 | 0.510 | -0.0058 | 0.0316 | [-0.2158, 0.1629] | [-0.2409, 0.2079] | -0.0380 | 0.0321 | 0.563 | 0.969 | 1.000 |
| total_drift_dec10_mom|test_fixed | 44 | 10 | 44 | 0.659 | 0.612 | 0.0460 | 0.0765 | [-0.2043, 0.3770] | [-0.1532, 0.2428] | -0.0333 | 0.0793 | 0.836 | 0.969 | 1.000 |
| RESID_PATH_edge_gt_0.00|test_fixed | 332 | 12 | 206 | 0.575 | 0.533 | 0.0439 | 0.0789 | [-0.0497, 0.1703] | [-0.0705, 0.1574] | -0.0380 | 0.0819 | 0.541 | 0.969 | 1.000 |
| RESID_PATH_edge_gt_0.01|test_fixed | 274 | 11 | 178 | 0.569 | 0.526 | 0.0467 | 0.0827 | [-0.0427, 0.1625] | [-0.0835, 0.1775] | -0.0358 | 0.0825 | 0.744 | 0.969 | 1.000 |
| RESID_PATH_edge_gt_0.02|test_fixed | 237 | 11 | 160 | 0.557 | 0.515 | 0.0436 | 0.0809 | [-0.0743, 0.1963] | [-0.0869, 0.1792] | -0.0309 | 0.0746 | 0.694 | 0.969 | 1.000 |
| RESID_DRIFT_edge_gt_0.00|test_fixed | 329 | 12 | 200 | 0.568 | 0.532 | 0.0341 | 0.0692 | [-0.0638, 0.1554] | [-0.0805, 0.1504] | -0.0323 | 0.0664 | 0.902 | 0.969 | 1.000 |
| RESID_DRIFT_edge_gt_0.01|test_fixed | 277 | 12 | 171 | 0.563 | 0.528 | 0.0316 | 0.0674 | [-0.1039, 0.1831] | [-0.0987, 0.1598] | -0.0384 | 0.0700 | 0.961 | 0.971 | 1.000 |
| RESID_DRIFT_edge_gt_0.02|test_fixed | 222 | 11 | 143 | 0.577 | 0.521 | 0.0689 | 0.1056 | [-0.0550, 0.2420] | [-0.0840, 0.2054] | -0.0369 | 0.1058 | 0.527 | 0.969 | 1.000 |
| LGBM_RESID_edge_gt_0.00|test_fixed | 569 | 12 | 332 | 0.448 | 0.425 | 0.0157 | 0.0551 | [-0.0608, 0.0951] | [-0.0691, 0.0987] | -0.0518 | 0.0676 | 0.004 | 0.117 | 0.793 |
| LGBM_RESID_edge_gt_0.01|test_fixed | 504 | 12 | 312 | 0.460 | 0.434 | 0.0223 | 0.0612 | [-0.0355, 0.0984] | [-0.0645, 0.1087] | -0.0546 | 0.0769 | 0.003 | 0.105 | 0.515 |
| LGBM_RESID_edge_gt_0.02|test_fixed | 457 | 12 | 291 | 0.466 | 0.440 | 0.0214 | 0.0602 | [-0.0341, 0.0927] | [-0.0775, 0.1080] | -0.0547 | 0.0761 | 0.009 | 0.217 | 1.000 |
**Drift decile detail (drift_mid_1 momentum, test fixed, train-decile thresholds):**
| direction | decile | n | dates | hit | avg ask | ROI | CI date lo | CI game lo | placebo | p_used |
|---|---|---|---|---|---|---|---|---|---|---|
| momentum | 1 | 15 | 9 | 0.533 | 0.555 | -0.0745 | -0.3572 | -0.4662 | -0.0879 | 0.536 |
| momentum | 5 | 51 | 10 | 0.549 | 0.521 | 0.0192 | -0.2117 | -0.2240 | -0.0661 | 0.526 |
| momentum | 6 | 21 | 9 | 0.476 | 0.442 | 0.0377 | -0.3878 | -0.3792 | -0.0265 | 0.658 |
| momentum | 10 | 52 | 10 | 0.577 | 0.522 | 0.0674 | -0.2055 | -0.1802 | -0.0742 | 0.919 |
| reversal | 1 | 15 | 9 | 0.467 | 0.455 | -0.0190 | -0.4157 | -0.5724 | 0.0314 | 0.948 |
| reversal | 10 | 52 | 10 | 0.423 | 0.488 | -0.1723 | -0.5025 | -0.4074 | -0.0345 | 0.236 |

## 4. Feature discovery: new candidate variables, strict WF OOS

| feature | cov rows | train n | test n | beta/sd | fixed ΔBrier | p | q_BH | Holm | fixed ΔLL | exp ΔBrier | p | q_BH | Holm | placebo ΔBrier |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| cand_rest_diff | 522 | 220 | 302 | -0.0139 | -0.004309 | 0.160 | 0.773 | 1.000 | -0.011163 | 0.001800 | 0.640 | 0.969 | 1.000 | -0.002097 |
| cand_congestion_diff | 522 | 220 | 302 | -0.1769 | -0.001974 | 0.716 | 0.969 | 1.000 | -0.006330 | 0.001121 | 0.708 | 0.969 | 1.000 | 0.010155 |
| cand_luck_form_diff | 522 | 220 | 302 | -0.2784 | 0.008453 | 0.423 | 0.969 | 1.000 | 0.018698 | 0.006553 | 0.412 | 0.969 | 1.000 | -0.003771 |
| cand_rotation_share_diff | 454 | 190 | 264 | 0.1162 | -0.003996 | 0.542 | 0.969 | 1.000 | -0.011305 | -0.001722 | 0.579 | 0.969 | 1.000 | -0.011491 |
| cand_shot_diet_diff | 454 | 190 | 264 | 0.3252 | 0.001406 | 0.851 | 0.969 | 1.000 | 0.001105 | 0.001554 | 0.771 | 0.969 | 1.000 | -0.005219 |
| cand_pace_diff | 522 | 220 | 302 | 0.1154 | -0.000531 | 0.901 | 0.969 | 1.000 | -0.003548 | -0.001198 | 0.688 | 0.969 | 1.000 | -0.001688 |
| cand_path_vol | 1258 | 578 | 680 | 0.0051 | -0.000057 | 0.856 | 0.969 | 1.000 | 0.000482 | -0.000049 | 0.836 | 0.969 | 1.000 | -0.000008 |
| cand_quote_cadence | 1260 | 578 | 682 | 0.0026 | -0.000061 | 0.847 | 0.969 | 1.000 | 0.000485 | -0.000062 | 0.795 | 0.969 | 1.000 | -0.000060 |
| cand_path_curvature | 1258 | 578 | 680 | -0.1646 | 0.005002 | 0.072 | 0.695 | 1.000 | 0.011836 | 0.002152 | 0.122 | 0.695 | 1.000 | -0.000135 |
| cand_injury_availability_diff | 192 | 56 | 136 | -0.0494 | 0.006769 | 0.093 | 0.695 | 1.000 | 0.014684 | 0.003370 | 0.483 | 0.969 | 1.000 | 0.009478 |
Each candidate adds one standardized variable to calibrated logit(mid) (ridge l2=5) fit on earlier ET dates only; fixed = train 12-03..12-10 test 12-11..12-26; expanding = refit per ET test date; placebo = game-block permuted candidate (fixed fit); q_BH/Holm are global across all 188 ledger cells. Box/game candidates cover NBA/NHL/NFL only (cand_path_vol, cand_path_curvature and cand_quote_cadence cover all sports; cand_injury_availability_diff covers NBA only).

## 5. Multiplicity and pass/fail gate

- Ledger: 188 cells (188 with p-values) across families {'roi_selection': 68, 'feature': 40, 'brier_sport_vs_mid': 16, 'brier_test_fixed_vs_ask_last': 10, 'brier_test_fixed_vs_kalshi_mid': 10, 'brier_test_fixed_vs_b1': 10, 'brier_test_expanding_vs_ask_last': 10, 'brier_test_expanding_vs_kalshi_mid': 10, 'brier_test_expanding_vs_b1': 10, 'placebo_path_test_fixed_vs_mid': 2, 'placebo_path_test_expanding_vs_mid': 2}; global BH q<=0.05=0 (beneficial 0, harmful 0); Holm<=0.05=0; beneficial under both BH and Holm=0.
- Primary predeclared ROI gate checks on `PRIMARY_MOM_NONZERO_D1`: roi_positive=True, ci_date_lo_gt0=False, ci_game_lo_gt0=False, n_ge_50=True, dates_ge_15=False, bh_q_le_05=False, holm_le_05=False, beats_ask_brier=False, beats_mid_brier=False, beats_b1_brier=False, beats_ask_logloss=False, beats_mid_logloss=False, beats_b1_logloss=False; all=False.
- Calibration/process win after global BH and Holm: False. Any ROI cell passes all EDGE gates: False.
- EDGE requires OOS fee-adjusted ROI >0 at real asks with game- and ET-date-clustered 95% CI lower bound >0, BH q<=0.05 and Holm, n>=50 bets over >=15 ET dates, and the model beats B1_market_close and Kalshi mid on Brier/log-loss. The extended fixed test window 12-11..12-26 has only 12 ET dates with near-tip quotes (max 16 calendar ET dates), so the >=15 ET-date gate is still structurally impossible on verified data. Verdict: **NO EDGE**.
- **Frozen evaluator / blind recompute:** frozen_evaluator on the primary model's chosen-side OOS test table (real Kalshi ask, taker fee) reported {"n": 682, "hit_rate": 0.5615835777126099, "brier": 0.17261371708903123, "log_loss": 0.5069800926422376, "brier_model": 0.17261371708903123, "brier_market": 0.1639611436950147, "brier_skill_vs_market": -0.0527720970897303, "roi_pre_fee": 0.012754665206032152, "roi_post_fee": -0.02399575843529006, "roi_post_fee_boot95_cluster": [-0.12934779437547747, 0.08485222433345913], "p_value_roi_post_fee_le0": 0.6955074875207987, "cluster_col": "game_id", "n_clusters": 341}; blind_recompute result=REPRO_OK_NO_EDGE (reproduction_ok=True, brier_skill_vs_market=-0.0527720970897303, n_recomputed=682).

## 6. Why it missed and next branches

- Why it missed: path drift over prior snapshots is near-zero and does not carry incremental information beyond the last ask or Kalshi mid; RESID_PATH widened Brier/logloss vs both baselines (dBrier=+0.008422 vs mid, +0.008417 vs ask), the primary momentum cell had a positive point ROI (+0.0290 post-fee) but a date-clustered CI spanning zero ([-0.1568, 0.2047]), and no cell survived global BH/Holm (0 of 188). The extended window still has only 12 near-tip ET dates, below the 15-date gate.
- Next branch 1: expand the near-tip anchor panel to earlier Kalshi game-winner dates (prior seasons or full Dec-2026 pre-game archive) to reach >=15 ET test dates with >=50 bets per cell before retesting momentum/reversal.
- Next branch 2: move from game-winner path momentum to microstructure/late-information venues (NCAAB team-total/spread tickers or book-vs-Kalshi divergence) where fee-adjusted edge can exceed the 1-2c taker fee, with the same price-matched placebo and real-vig consensus baselines.

## 7. Artifacts and hygiene

- Report: `/workspace/master-betting/research/freebuff_runs/fbq885_env_price_path_momentum_rerun_extended_window.md`; metrics JSON: `/workspace/master-betting/research/freebuff_runs/fbq885_env_price_path_momentum_rerun_extended_window.json`; script: `/workspace/master-betting/research/freebuff_runs/fbq885_env_price_path_momentum_rerun_extended_window.py`. No `_preds.csv` is kept because the verdict is NO EDGE; transient OOS prediction tables used for frozen_evaluator/blind_recompute were deleted. All intermediate panels/agent37 outputs/worker files are removed from `research/freebuff_runs/fbq885_work/`; shared input parquets and other studies untouched; no existing study report overwritten; MASTER_FINDINGS append-only.
