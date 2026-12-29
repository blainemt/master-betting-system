# FBQ-848: Kalshi-vs-Pinnacle level divergence by liquidity regime (spread width, minutes_to_tip)

**Status:** COMPLETE. Research only. No SQLite opened. No bets, RFQs, trading API calls, live model/daemon edits, or git commit/push. All new files are inside `research/freebuff_runs/`. Heavy joins/evaluation ran on Agent37 Tier 2 (final batch `161b6e2006eb4c3da63a8cd04ef768ff`, job 50.5 s, runtime 290 s, est. $0.00127); local work was light summary/report generation only.

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## Verdict and strongest counterargument first

- **Strongest counterargument first:** the hypothesis cannot be tested in the thin regime with Pinnacle because the Pinnacle-matched Kalshi game markets are almost all liquid. In the settled Pinnacle side panel, spread buckets are 1-2c = 5,346 obs, 2-3c = 1,144, 3-4c = 26, and 6c+ = 2; **thin (ask-bid >= 4c) has only 2 settled side observations from 1 ticker, 1 game, 1 date** (and 0 in 4-6c). The `spread <= 0.05` guardrail therefore excludes almost nothing and the thin-regime leg of the hypothesis is **INCONCLUSIVE by absence of data**, not supported.
- **Liquid regime result (test 2026-12-13..2026-12-26, entry panel, 704 settled side-observations / 352 tickers / 116 games / 11 ET dates):** Pinnacle-implied fair is **not** more accurate than Kalshi mid. Brier: Pinnacle 0.234715 vs Kalshi mid 0.228201 (delta +0.006514, p_used=0.162, date CI [-0.00003, +0.01568], game CI [-0.00005, +0.01528]); log-loss: 0.661297 vs 0.644684 (delta +0.016613, p_used=0.172). Against B1_market_close (Kalshi last-pregame mid): Brier 0.230246 (delta +0.004469, p=0.416), log-loss 0.648807 (delta +0.012490, p=0.360). No OOS Brier/log-loss win against either baseline.
- **Fee-adjusted taker ROI following Pinnacle divergence (real Kalshi asks, spread<=0.05, exact taker fee):** primary predeclared OOS cell (`div >= 2c`, test) has n=19 bets over 7 ET dates, dollar ROI +32.47% (pre-fee +38.61%), but date-clustered 95% CI [-25.57%, +109.07%], game-clustered CI [-47.30%, +108.95%], p_used=0.959, q_BH=0.963, Holm=1.0; price-matched placebo ROI +15.85% (n=16), real-minus-placebo +16.62%. It fails n>=50, >=15 ET dates, CI>0, BH and Holm. The wider `div >= 1c` test cell has n=100 bets / 11 ET dates, ROI +18.14% (pre-fee +23.72%), date CI [-3.5%, +38.8%], game CI [-14.9%, +48.0%], p=0.605, q_BH=0.791, Holm=1.0, placebo ROI +10.32%. No ROI cell survives multiplicity.
- **Multiplicity:** 254 checks logged (219 with a p-value; Brier/log-loss bucket cells, ROI cells, 4 new-feature WF cells, and the no-Pinnacle consensus secondary); **0 cells pass BH q<=0.05 and 0 pass Holm**. The smallest BH q is 0.394 (train-only NBA Brier cell, not OOS).
- **Duration / gate structure:** the fixed test window 2026-12-13..2026-12-26 has 14 calendar ET dates and 11 ET dates with settled Pinnacle entry observations, below the 15-ET-date gate; under the fixed split the EDGE gate cannot be met. With no multiplicity-significant OOS calibration/process win either, the correct verdict is **NO EDGE**, not DEPLOYABLE FIX.
- **Confidence:** high for NO EDGE on OOS fee-adjusted ROI and on Pinnacle-vs-Kalshi-mid accuracy in liquid game markets in this Dec-2026 sample; low/INCONCLUSIVE for the thin-regime comparison because thin Pinnacle-matched rows are absent.

## Data audit (verified before use)

| Input (read-only, researched-derived) | Verified shape | Columns / note |
|---|---|---|
| `research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet` | 3,028,906 rows | 11 cols: snapshot_id, sport, series, ticker, game_start_utc, minutes_to_tip, pregame, side, bid, ask, market_status |
| `.../book_game_snapshots_dec.parquet` | 1,515,041 rows | loaded 11 cols: sport, snapshot_ts, event_id, commence_time, home_team, away_team, bookmaker, market, outcome, point, price (file also has `lead_h`) |
| `.../sharp_event_odds.parquet` | 5,442,994 rows | 13 cols; **Pinnacle rows = 0**; books: betmgm, betonlineag, betrivers, bovada, circasports, draftkings, fanatics, fanduel, lowvig, mybookieag, williamhill_us |
| `research/forward_tracker/results.jsonl` | 31,540 lines (verified with wc) | finalized yes/no outcomes used where present |
| `.../nba_games.parquet` / `nhl_games.parquet` / `nfl_games.parquet` | 3,904 / 4,547 / 1,127 rows | scores and dates (ET slate date from `start_utc` when present, else date column) |
| `.../nba_box_player_games.parquet` / `nhl_box_player_games.parquet` | 6,579 / 17,712 rows | new feature discovery only (minutes, starter, tpm, pts, sog, team_score, position) |

**Join / panel audit:**
- Kalshi rows after pregame/cutoff filter: 3,028,906 rows, 68,103 unique tickers; paired yes/no snapshot quotes: 1,478,777. Event matching to `book_game_snapshots_dec` (same joins as W3-D27/FBQ-847 definition): matched game tickers to book events = 10,525; matched book events = 281 (NBA 81, NFL 21, NHL 76, NCAAB 103) of 796 book events <= cutoff.
- Book de-vig rows = 1,319,072; consensus rows = 163,436; Pinnacle-covered consensus rows = 43,844; book events with consensus snapshots = 256.
- Synchronized Kalshi-Pinnacle snapshot panel (|dt| <= 10 min): 8,022 ticker-snapshots with Pinnacle/consensus/Circa; **3,806 with Pinnacle** across **710 tickers**, **210 events**, **21 ET dates** (2026-12-03..2026-12-26).
- Side-level Pinnacle rows: 7,612 (settled 6,518) / 710 tickers / 219 games / 21 ET dates. Entry panel (latest synchronized Pinnacle snapshot per ticker): 710 tickers, 1,420 sides, 1,226 settled; OOS test entry: 704 settled sides / 352 tickers / 116 games / 11 ET dates.
- Grading coverage: 9,051 of 10,525 matched game tickers graded (NBA/NFL/NHL from score tables; NCAAB game/spread/total from results.jsonl where finalized).

**Pinnacle snapshot rows by sport x market:**

| sport | market | ticker-snapshots |
|---|---|---|
| NBA | moneyline | 842 |
| NBA | spread | 233 |
| NBA | total | 100 |
| NCAAB | moneyline | 584 |
| NCAAB | spread | 72 |
| NCAAB | total | 130 |
| NFL | moneyline | 144 |
| NFL | spread | 42 |
| NFL | total | 34 |
| NHL | moneyline | 898 |
| NHL | spread | 449 |
| NHL | total | 278 |

**Guardrails and fixed split (CoS-064 / CoS-108):**
- Fixed split by ET slate_date: train 2026-12-03..2026-12-12; test 2026-12-13..2026-12-26; no Nov 28-29 fitting; zero game overlap by date/ticker construction (game_id includes event date).
- All timestamps converted to America/New_York ET slate_date (`game_start_utc`, `commence_time`, `start_utc`) before any date join; no raw UTC `[:10]` slicing on box-score/JSON timestamps; box dates are ET game-date fields and were cross-checked against ET-converted `start_utc` where present.
- CoS-064 Guardrail 1: real Kalshi asks only; exact taker fee `ceil(0.07*p*(1-p)*100)/100`; `spread <= 0.05` gate for every ROI cell; no `translated_main_fair` / synthetic `fair == ask` rows used (translated_main_fair rows used = 0); DNP not applicable to game-level markets.
- CoS-064 Guardrail 2: F3 `quote_time_log` is NOT used for this study (560 daily parquet files exist but the primary panel is `kalshi_pregame_snapshots` + `book_game_snapshots_dec` Pinnacle); no F3 claim is made; F3 status is N/A / INCONCLUSIVE for this report. No single-date `real_kalshi_combos.jsonl` used.
- CoS-064 Guardrail 3: no maker-ROI claim is made; all ROI is taker at real Kalshi asks. `shadow_quotes.db` / `shadow_sim.parquet` not needed and not touched.
- Pinnacle is absent from `sharp_event_odds.parquet` (verified 0 rows); the primary Pinnacle test therefore uses `book_game_snapshots_dec.parquet` (`bookmaker == 'pinnacle'`). A secondary consensus check (all-book median, **not Pinnacle**) is reported separately and labelled.

## Results

### 1. Brier / log-loss by liquidity bucket: Pinnacle fair vs Kalshi mid

Δ = Brier(Pinnacle fair) − Brier(Kalshi mid); negative means Pinnacle is better. `q_BH`/`Holm` are multiplicity-adjusted across all tested cells; `placebo ΔBrier` is the game-block-permuted Pinnacle fair at matched dates/sports/markets (price-matched placebo).

| cell | n obs | tickers | games | dates | Brier pin | Brier mid | ΔBrier | Δ CI date | p_used | q_BH | Holm | placebo ΔBrier |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pin_overall_all | 6518 | 613 | 192 | 21 | 0.228642 | 0.224160 | 0.004482 | [+0.0006, +0.0098] | 0.1051 | 0.4598 | 1 | 0.012496 |
| pin_overall_train | 3006 | 261 | 76 | 10 | 0.218340 | 0.217998 | 0.000341 | [-0.0004, +0.0011] | 0.4265 | 0.6929 | 1 | 0.015360 |
| pin_overall_test | 3512 | 352 | 116 | 11 | 0.237460 | 0.229434 | 0.008026 | [+0.0014, +0.0175] | 0.1067 | 0.4598 | 1 | 0.010045 |
| pin_regime_liquid_all | 6490 | 611 | 192 | 21 | 0.228483 | 0.224148 | 0.004336 | [+0.0005, +0.0095] | 0.1085 | 0.4598 | 1 | 0.012434 |
| pin_regime_liquid_test | 3500 | 352 | 116 | 11 | 0.237263 | 0.229502 | 0.007761 | [+0.0013, +0.0170] | 0.1155 | 0.4598 | 1 | 0.009910 |
| pin_regime_thin_far60_all | 2 | 1 | 1 | 1 | 0.261593 | 0.193600 | 0.067993 | — | — | — | — | — |
| pin_regime_thin_far60_test | 2 | 1 | 1 | 1 | 0.261593 | 0.193600 | 0.067993 | — | — | — | — | — |
| pin_regime_thin_far180_all | 2 | 1 | 1 | 1 | 0.261593 | 0.193600 | 0.067993 | — | — | — | — | — |
| pin_regime_thin_any_all | 2 | 1 | 1 | 1 | 0.261593 | 0.193600 | 0.067993 | — | — | — | — | — |

**Spread buckets (all / test):**

| spread bucket | subset | n | tickers | games | dates | Brier pin | Brier mid | ΔBrier | p_used | q_BH | Holm | placebo Δ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1-2c | all | 5346 | 594 | 192 | 21 | 0.228223 | 0.223803 | 0.004420 | 0.1268 | 0.4638 | 1 | 0.013244 |
| 1-2c | test | 2988 | 342 | 116 | 11 | 0.233969 | 0.226250 | 0.007720 | 0.137 | 0.4684 | 1 | 0.010978 |
| 2-3c | all | 1144 | 248 | 117 | 21 | 0.229701 | 0.225758 | 0.003943 | 0.1199 | 0.4606 | 1 | 0.008650 |
| 2-3c | test | 512 | 122 | 63 | 11 | 0.256485 | 0.248484 | 0.008001 | 0.1455 | 0.4684 | 1 | 0.003680 |
| 3-4c | all | 26 | 10 | 10 | 8 | 0.265677 | 0.229533 | 0.036144 | 0.1906 | 0.5498 | 1 | 0.024345 |
| 3-4c | test | 10 | 5 | 5 | 4 | 0.301515 | 0.212585 | 0.088930 | 0.1983 | 0.5498 | 1 | — |
| 6c+ | all | 2 | 1 | 1 | 1 | 0.261593 | 0.193600 | 0.067993 | — | — | — | — |
| 6c+ | test | 2 | 1 | 1 | 1 | 0.261593 | 0.193600 | 0.067993 | — | — | — | — |

**Minutes-to-tip buckets (all / test):**

| time bucket | subset | n | tickers | games | dates | Brier pin | Brier mid | ΔBrier | p_used | q_BH | Holm | placebo Δ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0-30m | all | 180 | 90 | 30 | 15 | 0.212807 | 0.214258 | -0.001450 | 0.4155 | 0.6929 | 1 | -0.006402 |
| 0-30m | test | 72 | 36 | 13 | 7 | 0.189776 | 0.190033 | -0.000256 | 0.8707 | 0.8952 | 1 | 0.003210 |
| 30-60m | all | 418 | 179 | 72 | 16 | 0.235526 | 0.233760 | 0.001766 | 0.4651 | 0.6929 | 1 | 0.016509 |
| 30-60m | test | 268 | 112 | 49 | 8 | 0.240975 | 0.238151 | 0.002824 | 0.4468 | 0.6929 | 1 | 0.016320 |
| 60-180m | all | 1470 | 387 | 139 | 19 | 0.229367 | 0.222187 | 0.007179 | 0.07708 | 0.4598 | 1 | 0.009924 |
| 60-180m | test | 884 | 216 | 86 | 9 | 0.237990 | 0.226701 | 0.011289 | 0.09405 | 0.4598 | 1 | 0.009374 |
| 180-360m | all | 958 | 254 | 94 | 16 | 0.229779 | 0.221292 | 0.008487 | 0.1 | 0.4598 | 1 | 0.020517 |
| 180-360m | test | 572 | 148 | 60 | 9 | 0.229409 | 0.215775 | 0.013634 | 0.1178 | 0.4606 | 1 | 0.025306 |
| 360m+ | all | 3492 | 426 | 138 | 19 | 0.228017 | 0.225138 | 0.002879 | 0.2543 | 0.584 | 1 | 0.011873 |
| 360m+ | test | 1716 | 212 | 74 | 10 | 0.241322 | 0.235686 | 0.005636 | 0.2744 | 0.595 | 1 | 0.004611 |

**By sport (all / test):**

| sport | subset | n | tickers | games | dates | Brier pin | Brier mid | ΔBrier | p_used | q_BH | Holm | placebo Δ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | all | 2350 | 250 | 72 | 19 | 0.224648 | 0.224223 | 0.000426 | 0.4784 | 0.7067 | 1 | 0.011579 |
| NBA | test | 1222 | 150 | 41 | 10 | 0.237303 | 0.237972 | -0.000669 | 0.5127 | 0.7165 | 1 | 0.009875 |
| NFL | all | 440 | 53 | 17 | 9 | 0.216048 | 0.216703 | -0.000655 | 0.7689 | 0.8377 | 1 | 0.007633 |
| NFL | test | 272 | 35 | 11 | 6 | 0.187777 | 0.186823 | 0.000954 | 0.6297 | 0.795 | 1 | 0.017354 |
| NHL | all | 3250 | 268 | 73 | 19 | 0.235671 | 0.236149 | -0.000479 | 0.2389 | 0.5837 | 1 | 0.006690 |
| NHL | test | 1540 | 125 | 34 | 9 | 0.254238 | 0.255089 | -0.000852 | 0.2807 | 0.6027 | 1 | -0.006915 |
| NCAAB | all | 478 | 42 | 30 | 6 | 0.212077 | 0.149196 | 0.062881 | 0.07578 | 0.4598 | 1 | 0.060964 |
| NCAAB | test | 478 | 42 | 30 | 6 | 0.212077 | 0.149196 | 0.062881 | 0.07578 | 0.4598 | 1 | 0.060964 |

**Cross spread x time (all dates, cells with >=20 settled obs):**

| cross cell | n | tickers | games | dates | ΔBrier | p_used | q_BH | Holm | placebo Δ |
|---|---|---|---|---|---|---|---|---|---|
| pin_cross_1-2c_0-30m | 174 | 87 | 30 | 15 | -0.001411 | 0.4326 | 0.6929 | 1 | -0.006597 |
| pin_cross_1-2c_30-60m | 408 | 175 | 71 | 16 | 0.000561 | 0.7903 | 0.8484 | 1 | 0.015102 |
| pin_cross_1-2c_60-180m | 1370 | 376 | 139 | 19 | 0.006648 | 0.06594 | 0.4598 | 1 | 0.008293 |
| pin_cross_1-2c_180-360m | 882 | 242 | 93 | 16 | 0.007457 | 0.1555 | 0.4731 | 1 | 0.020765 |
| pin_cross_1-2c_360m+ | 2512 | 386 | 132 | 18 | 0.003168 | 0.2891 | 0.6053 | 1 | 0.014375 |
| pin_cross_2-3c_60-180m | 100 | 38 | 28 | 14 | 0.014460 | 0.2298 | 0.5837 | 1 | 0.032260 |
| pin_cross_2-3c_180-360m | 72 | 24 | 21 | 11 | 0.008769 | 0.3332 | 0.6408 | 1 | 0.006143 |
| pin_cross_2-3c_360m+ | 956 | 209 | 95 | 19 | 0.002029 | 0.1981 | 0.5498 | 1 | 0.005746 |
| pin_cross_3-4c_360m+ | 22 | 8 | 8 | 7 | 0.000837 | 0.5827 | 0.7781 | 1 | -0.012051 |

**OOS gate baselines (entry panel, test, settled with Pinnacle+mid+close mid, n=704):**

| model | Brier | log-loss |
|---|---|---|
| Pinnacle-implied fair | 0.234715 | 0.661297 |
| Kalshi mid (contemporaneous) | 0.228201 | 0.644684 |
| B1_market_close (Kalshi last pregame mid) | 0.230246 | 0.648807 |

- Pinnacle fair − Kalshi mid: Brier delta 0.006514 (p_used=0.1619, date CI [-0.0000, +0.0157], game CI [-0.0001, +0.0153]); log-loss delta 0.016613 (p=0.1717).
- Pinnacle fair − B1_market_close: Brier delta 0.004469 (p=0.416); log-loss delta 0.012490 (p=0.3605).

### 2. Fee-adjusted taker ROI following Pinnacle divergence (real asks, spread <= 0.05, exact taker fee)

Entry = latest synchronized Kalshi snapshot with a Pinnacle quote per ticker. Bet the Pinnacle-favored side when `|fair_yes - mid_yes| >= threshold`; ask = real Kalshi yes/no ask; fee = `ceil(0.07*p*(1-p)*100)/100`; ROI in dollars = total profit / total capital; CIs are cluster-bootstrap 95% (ET date and game); placebo = same rule on game-block-permuted Pinnacle fair.

| cell | div thr | n bets | games | dates | hit | avg ask | avg spread | ROI pre-fee | ROI post-fee | CI date | CI game | p_used | q_BH | Holm | placebo n | placebo ROI | real−placebo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| roi_div1c_spread5_all | 1c | 152 | 100 | 21 | 0.3684 | 0.3507 | 0.0107 | +5.1% | -0.4% | [-23.5%, +21.0%] | [-26.6%, +24.5%] | 0.7237 | 0.8255 | 1 | 138 | +0.2% | -0.6% |
| roi_div1c_spread5_train | 1c | 52 | 32 | 10 | 0.2885 | 0.3877 | 0.0106 | -25.6% | -30.8% | [-63.1%, +2.8%] | [-62.8%, +8.0%] | 0.1519 | 0.4684 | 1 | 45 | -18.5% | -12.3% |
| roi_div1c_spread5_test | 1c | 100 | 68 | 11 | 0.4100 | 0.3314 | 0.0107 | +23.7% | +18.1% | [-3.5%, +38.8%] | [-14.9%, +48.0%] | 0.6049 | 0.7906 | 1 | 93 | +10.3% | +7.8% |
| roi_div2c_spread5_all | 2c | 27 | 21 | 11 | 0.4444 | 0.2841 | 0.0115 | +56.5% | +50.3% | [+1.5%, +107.3%] | [-20.4%, +116.3%] | 0.5202 | 0.7165 | 1 | 22 | +48.8% | +1.5% |
| roi_div2c_spread5_train | 2c | 8 | 5 | 4 | 0.6250 | 0.3275 | 0.0100 | +90.8% | +84.7% | [-16.9%, +129.4%] | [-61.8%, +214.3%] | 0.3791 | 0.6682 | 1 | 6 | +128.2% | -43.5% |
| roi_div2c_spread5_test | 2c | 19 | 16 | 7 | 0.3684 | 0.2658 | 0.0121 | +38.6% | +32.5% | [-25.6%, +109.1%] | [-47.3%, +109.0%] | 0.9589 | 0.9633 | 1 | 16 | +15.9% | +16.6% |
| roi_div3c_spread5_all | 3c | 16 | 12 | 8 | 0.3750 | 0.2263 | 0.0119 | +65.7% | +58.6% | [-48.8%, +183.1%] | [-60.1%, +169.3%] | 0.6925 | 0.811 | 1 | 14 | +18.5% | +40.1% |
| roi_div3c_spread5_train | 3c | 3 | 2 | 2 | 1.0000 | 0.2967 | 0.0100 | +237.1% | +230.3% | [+108.5%, +366.7%] | [+108.5%, +366.7%] | 0.2471 | 0.5837 | 1 | 2 | +366.7% | -136.3% |
| roi_div3c_spread5_test | 3c | 13 | 10 | 6 | 0.2308 | 0.2100 | 0.0123 | +9.9% | +2.6% | [-107.4%, +116.3%] | [-108.1%, +124.5%] | 0.6075 | 0.7906 | 1 | 12 | -34.3% | +36.9% |

**Regime cells (test, div thresholds):** thin (spread >= 4c, mtt >= 60 / >= 180) has no qualifying entry bets after the spread<=0.05 gate; liquid (spread<=2c) is identical to overall for div 1c/2c because no qualifying bet had spread > 2c in those cells. See metrics JSON for all 62 ROI cells.

**By sport (test, div >= 2c) and by spread bucket (test, div >= 2c):**

| cell | div thr | n bets | games | dates | ROI post-fee | CI date | CI game | p_used | q_BH | Holm | placebo ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|
| roi_div2c_NBA_test | 2c | 4 | 3 | 3 | +101.4% | [-104.4%, +263.0%] | [-104.4%, +263.0%] | 0.3409 | 0.6408 | 1 | +101.4% |
| roi_div2c_NHL_test | 2c | 1 | 1 | 1 | +250.0% | — | — | — | — | — | +250.0% |
| roi_div2c_NCAAB_test | 2c | 14 | 12 | 5 | -16.0% | [-107.2%, +45.2%] | [-106.0%, +58.8%] | 0.07193 | 0.4598 | 1 | -64.1% |
| roi_div2c_sb1-2c_test | 2c | 15 | 14 | 7 | +34.7% | [-27.4%, +125.0%] | [-51.9%, +120.3%] | 0.7764 | 0.8417 | 1 | +25.5% |
| roi_div2c_sb2-3c_test | 2c | 4 | 4 | 2 | +20.3% | [-109.1%, +41.2%] | [-116.7%, +83.0%] | 0.3216 | 0.6403 | 1 | -110.3% |

### 3. Feature discovery: 4 new candidate variables (strict expanding WF OOS + BH/Holm)

New features built from local box/game tables (trailing-only, strictly before slate_date): `rest_days_diff` (schedule/fatigue; backed team rest days minus opponent), `rotation_share_diff` (coach/rotation microstructure: NBA trailing-5 starter minutes share, NHL top-6 skater minutes share), `margin_form_diff` (opportunity quality/hidden luck: trailing-5 avg margin minus prior 15-game avg margin), `shot_diet_diff` (scheme/shot-diet geometry: NBA 3PM share of points, NHL team shooting pct). Tested on entry side rows for moneyline/spread (sport NBA/NHL/NFL), 518 OOS test observations, expanding WF by ET date (test 2026-12-13..2026-12-26); placebo permutes the feature across game blocks within sport x date. Δ = feature model minus base (mid + Pinnacle fair logistic calibration); negative is better.

| feature | spec | test n | coverage | ΔBrier | CI date | p_Brier | q_BH | Holm | Δlogloss | p_LL | placebo ΔBrier | train coef | p coef (game) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| rest_days_diff | additive | 518 | 1.000 | 0.00064 | [-0.0051, +0.0067] | 0.8602 | 0.8929 | 1 | 0.00411 | 0.7412 | 0.00150 | 0.272 | 0.3391 |
| rest_days_diff | interaction_fair | 518 | 1.000 | 0.00000 | [-0.0000, +0.0000] | 0.524 | 0.7173 | 1 | 0.00000 | 0.668 | 0.00009 | -0.000 | 0.6041 |
| rotation_share_diff | additive | 518 | 0.884 | -0.01144 | [-0.0228, +0.0017] | 0.1397 | 0.4684 | 1 | -0.01997 | 0.2902 | 0.00279 | -0.185 | 0.4995 |
| rotation_share_diff | interaction_fair | 518 | 0.884 | 0.00000 | [-0.0000, +0.0000] | 0.5071 | 0.7165 | 1 | 0.00000 | 0.5147 | 0.00008 | -0.000 | 0.2988 |
| margin_form_diff | additive | 518 | 1.000 | -0.00528 | [-0.0149, +0.0064] | 0.4625 | 0.6929 | 1 | -0.00351 | 0.8419 | 0.00491 | 0.410 | 0.1054 |
| margin_form_diff | interaction_fair | 518 | 1.000 | 0.00000 | [+0.0000, +0.0000] | 0.3351 | 0.6408 | 1 | 0.00000 | 0.3814 | 0.00004 | 0.000 | 0.6666 |
| shot_diet_diff | additive | 518 | 0.884 | 0.00573 | [-0.0030, +0.0163] | 0.4916 | 0.7089 | 1 | 0.01630 | 0.4216 | 0.00094 | 0.553 | 0.01551 |
| shot_diet_diff | interaction_fair | 518 | 0.884 | 0.00000 | [-0.0000, +0.0000] | 0.4459 | 0.6929 | 1 | 0.00000 | 0.6912 | -0.00000 | 0.000 | 0.3712 |

- None of the 8 feature WF cells is significant after BH/Holm (all q_BH >= 0.47, Holm = 1.0). `shot_diet_diff` had a positive train coefficient (0.553, game p=0.016) but OOS ΔBrier = +0.00573 (p=0.49, placebo +0.00094), i.e. it degrades OOS calibration. `rotation_share_diff` additive shows the best OOS point delta (−0.01144 Brier, p=0.14, q_BH=0.47) with placebo +0.00279, but it is not multiplicity-significant and does not beat the placebo in a significant way. The `interaction_fair` specification collapsed numerically to a near-zero coefficient/delta on these rows; only the additive specification is informative.

### 4. Secondary consensus check (NO Pinnacle; all-book median from book_game_snapshots_dec)

This is a robustness check only: `sharp_event_odds.parquet` contains no Pinnacle rows, and the secondary panel uses the all-book median consensus (n_books>=3) on `book_game_snapshots_dec`. It is **not** a Pinnacle result and is not used for the EDGE claim.

| cell | n | dates | Brier consensus | Brier Kalshi mid | ΔBrier | p_used | q_BH | Holm |
|---|---|---|---|---|---|---|---|---|
| cons_overall_all | 12068 | 21 | 0.225293 | 0.218756 | 0.006537 | 0.04322 | 0.4598 | 1 |
| cons_overall_test | 6706 | 11 | 0.225295 | 0.214666 | 0.010629 | 0.06482 | 0.4598 | 1 |
| cons_regime_liquid_all | 11236 | 21 | 0.223970 | 0.217018 | 0.006952 | 0.03099 | 0.4598 | 1 |
| cons_regime_liquid_test | 6240 | 11 | 0.224543 | 0.213239 | 0.011304 | 0.04867 | 0.4598 | 1 |
| cons_regime_thin_any_all | 398 | 14 | 0.241407 | 0.247730 | -0.006322 | 0.6771 | 0.8103 | 1 |
| cons_regime_thin_far60_test | 250 | 8 | 0.234475 | 0.242682 | -0.008207 | 0.7465 | 0.8287 | 1 |

- Consensus (no Pinnacle) shows the same qualitative pattern: worse than Kalshi mid overall/liquid (test ΔBrier +0.01063, p=0.065, q_BH=0.460, Holm=1.0), while thin consensus cells are noisy (test thin_far60 n=250, Δ=-0.0082, p=0.75). No consensus cell passes BH/Holm.

### 5. Multiplicity ledger

- Total logged checks: 254 (219 with usable p-values); BH q<=0.05: 0; Holm<=0.05: 0.
- Smallest BH q = 0.394 (`pin_sport_NBA_train|brier`, p=0.0094, train not OOS); smallest Holm-adjusted p = 1.0. Therefore no calibration/process win survives multiple testing at alpha 0.05.

## Pass/Fail Gate checklist

| Gate requirement | Observed | Pass? |
|---|---|---|
| OOS fee-adjusted ROI at real asks > 0 | Primary predeclared div>=2c test cell ROI +32.5% (n=19, 7 dates) | Point estimate positive, but CI includes 0 |
| Game- and ET-date-clustered 95% CI lower bound > 0 | date CI [-25.6%, +109.1%]; game CI [-47.3%, +109.0%] | **FAIL** |
| BH q <= 0.05 and Holm | q_BH=0.9633, Holm=1; 0/219 cells pass | **FAIL** |
| n >= 50 bets over >= 15 ET dates | n=19 over 7 ET dates (fixed test window has 14 calendar dates; 11 with settled Pinnacle entry obs) | **FAIL** |
| Model beats B1_market_close and Kalshi mid on Brier/log-loss | OOS test Brier Pinnacle 0.234715 vs mid 0.228201 vs close 0.230246; log-loss 0.661297 vs 0.644684 vs 0.648807 | **FAIL** (Pinnacle slightly worse) |
| Compare every cell to price-matched placebo | Brier cells carry placebo Δ; 60/62 ROI cells carry placebo ROI (2 tiny train cells had no qualifying permuted bet); placebo is similar/worse | Done |

**Verdict: NO EDGE.** Reason: no OOS Brier/log-loss win vs both Kalshi mid and B1_market_close, no positive fee-adjusted ROI gate with CI>0/BH/Holm/n>=50/>=15 dates, no multiplicity-significant calibration/process win to cap at DEPLOYABLE FIX. Strongest counterargument remains that the thin-regime hypothesis is untestable here (2 settled thin Pinnacle observations); that makes the thin branch INCONCLUSIVE, not positive.

## Limitations
- Pinnacle exists only in `book_game_snapshots_dec` game-level h2h/spreads/totals; no Pinnacle props/alternate lines. `sharp_event_odds` has 0 Pinnacle rows. Only 210 events / 710 tickers had a synchronized Pinnacle quote within |dt| <= 10 min and a gradeable outcome.
- Repeated Kalshi snapshots per ticker are clustered by game and ET date; primary ROI uses one entry snapshot per ticker, while the bucket Brier panel uses all synchronized snapshots (clustered).
- Thin regime (spread >= 4c, far from tip) is almost absent in the Pinnacle-matched panel: only 2 settled side observations (1 ticker/1 game/1 date), so that branch cannot be resolved with these data.
- Fixed test window 2026-12-13..2026-12-26 has 14 calendar ET dates and 11 ET dates with settled Pinnacle entry observations, below the 15-ET-date gate; no EDGE verdict is structurally possible under the fixed split.
- No maker-ROI claim; no live execution, fees/slippage beyond exact taker fee; no bets placed.

## Files, compute, and hygiene
- Script: `research/freebuff_runs/fbq848_env_thin_vs_liquid_kalshi_vs_pinnacle_divergence.py`
- Metrics JSON: `research/freebuff_runs/fbq848_env_thin_vs_liquid_kalshi_vs_pinnacle_divergence.json`
- Report: `research/freebuff_runs/fbq848_env_thin_vs_liquid_kalshi_vs_pinnacle_divergence.md`
- OOS predictions CSV: NOT kept because verdict is NO EDGE (kept only for EDGE or DEPLOYABLE FIX per instructions).
- Compute: Agent37 Tier 2 batch `161b6e2006eb4c3da63a8cd04ef768ff` (job 50.5 s; runtime 290 s; est. cost $0.00127; memory 8 GB, 4 vCPU); a failed first batch (`d93d6b6eb4314089801c09dc39d24a14`, 12 s) was a log() signature bug fixed before the successful run. Local work: report/JSON assembly only.
- Disk hygiene: no `_preds.csv` / prediction parquet dumps were created or kept; work copies under `fbq848_work/` were removed after collecting the compact result JSON. Shared input parquets untouched.
- Read-only policy respected: no SQLite DB opened at all (derived parquet/json only); no recorders/daemons/live models touched; no secrets printed; no bets/APIs; no git commit/push.
