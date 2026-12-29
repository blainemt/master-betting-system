# C2 Step 1 — Full Nov 4–Dec 26, 2026 Counts-Only Spec (Regular NBA Props, Resting Limit Orders)

**Generated:** 2026-12-27T10:16:33+00:00 | **Runtime:** 1225.6s | **Mode:** counts-only (no results, no settlements, no PnL) | **Dates:** 2026-11-04..2026-12-26

**Research only.** No live orders, no Protected-leg changes, no quote logger applied. No protected DB (`master.db`, `pm.db`, `snapshots.db`, `-wal`/`-shm`) or port 8787 was opened. All `/markets` responses were reduced in memory to a whitelist; `result`, `settlement_value`, `settlement_ts` and `expiration_value` were never stored. Dates after 2026-12-26 were excluded.

## 1. Bottom line (counts only — no ROI/EDGE claim)

| Count | Value |
|---|---:|
| Regular NBA prop markets in metadata (Nov 4–Dec 26) | 107,851 |
| Markets with two-sided T-60m quote, spread 2–10¢ (universe) | 42,274 |
| Player-stat-games (game_key, series, player) in universe | 20,759 |
| Games in universe | 359 |
| Dates in universe | 50 |

| Strict fill measure (1-min candles, volume > 0) | YES | NO | Either | Total side fills |
|---|---:|---:|---:|---:|
| Strict interior (bars fully inside T-60m..tip) | 3,964 | 5,386 | 8,776 | 9,350 |
| Strict incl. entry/tip boundary bar | 3,968 | 5,391 | 8,781 | 9,359 |
| Boundary-bar-only (strict_incl minus strict_interior) | 4 | 5 | n/a | n/a |
| Sensitivity: at/below bid (YES) / at/above ask (NO), interior | 7,087 | 12,002 | n/a | n/a |
| Sensitivity: at/below bid / at/above ask, incl. boundary bar | 7,100 | 12,034 | n/a | n/a |
| Strict interior, volume ≥ 10 | 2,978 | 4,641 | n/a | n/a |
| Strict interior, volume ≥ 50 | 2,136 | 3,608 | n/a | n/a |
| Strict incl. boundary bar, volume ≥ 10 | 2,980 | 4,645 | n/a | n/a |
| Strict incl. boundary bar, volume ≥ 50 | 2,139 | 3,611 | n/a | n/a |
| Markets with ≥1 strict interior side fill (YES / NO / either) | 3,964 | 5,386 | 8,776 | n/a |
| Games / dates with ≥1 strict interior fill | n/a | n/a | 359 / 50 | n/a |

Stop gates: trade_price_data_present=True, fills_ge_1500=True, fill_games_ge_60=True, fill_dates_ge_20=True, universe_games_ge_60=True, universe_dates_ge_20=True -> **STOP=NO**

## 2. Data, endpoints, coverage and method

- **Series (regular NBA props only; no *PROT, no combos/MVE):** `KXNBAPTS`, `KXNBAREB`, `KXNBAAST`, `KXNBA3PT`, `KXNBASTL`, `KXNBABLK`, `KXNBAPRA`, `KXNBAPR`, `KXNBAPA`, `KXNBARA`.
- **Market metadata:** public `GET /trade-api/v2/markets?series_ticker=...&status=settled&min_close_ts=...&max_close_ts=...&limit=1000` with cursor pagination. Only ticker/event/player/line/strike fields were kept.
- **Cutoff (verified live):** `market_settled_ts=2026-11-14T00:00:00Z`, `trades_created_ts=2026-11-14T00:00:00Z`.
- **1-min candles:** `GET /trade-api/v2/markets/candlesticks?market_tickers=...&start_ts=...&end_ts=...&period_interval=1` (live batch; handles `_fp`/`_dollars` schema) and `GET /trade-api/v2/historical/markets/{ticker}/candlesticks` (plain schema) as validation/fallback. The historical batch endpoint returns 404; live batch was validated identical to historical single-market candles on pre-cutoff tickers.
- **Trades:** `GET /trade-api/v2/markets/trades` and `/historical/trades` (trade-level prices, `is_block_trade`, `count_fp`).
- **Scheduled tip:** ESPN public scoreboard `?dates=YYYYMMDD` (game id, teams, tip UTC only; scores/outcomes discarded) for Nov 4–Dec 2; for Dec 3–26 `discovery_quotes_le_2026_12_26.parquet` (`min(kalshi-3h, espn)`), cross-checked against ESPN tip. For dates where quote_time_log had no snapshots (2026-12-14/15/19/20), ESPN tip is used.
- **T-60m quote:** Dec 3–26 logged series reuse the T60 discovery snapshot quote (closest snapshot in 45–75 min to tip; `snapshot_ts_utc` is the quote time). All other markets (Nov 4–Dec 2 all series; Dec 3–26 STL/BLK/PRA; missing snapshot dates) use the `yes_bid.close` / `yes_ask.close` of the 1-min candle at T-60m. A market qualifies only if `0 < yes_bid < yes_ask < 1` and `2¢ ≤ ask − bid ≤ 10¢`.
- **Fill definitions:** candles with `volume > 0` between quote time and scheduled tip. YES strict fill = `price.low < yes_bid_0`; NO strict fill = `price.high > yes_ask_0` (NO trade strictly below `1 − yes_ask_0`). `strict_interior` = bars with start ≥ quote time and end ≤ tip; `strict_incl_entry_bar` = all bars overlapping the window (includes the minute bar containing a non-minute-aligned snapshot and any boundary tip bar). Sensitivity `at_or_below_bid` / `at_or_above_ask` uses ≤ / ≥. Volume filters sum volume of qualifying bars (`vol ≥ 10`, `vol ≥ 50`).

### Coverage and cross-checks

| Check | Result |
|---|---|
| ESPN dates queried / with games / games | 53 / 50 / 359 |
| Discovery T60 yes rows (4 logged series) | 23457 rows, 23457 tickers, 18 dates |
| Events | 359 with tips; 0 unmatched; sources {'espn_scoreboard': 242, 'discovery_quote_time_log': 117} |
| Event-date vs ET slate-date mismatches | 0 |
| Discovery vs ESPN tip (Dec 3–26) | n=117, exact=116, ≤60s=116, max=1020s |
| Discovery snapshot quote vs T-60m candle quote | {'candle_quote_missing': 3534, 'exact_both': 12984, 'within_1c_both': 5319, 'gt_1c_mismatch': 1620} |
| Qualification agreement (discovery vs candle) | {'neither': 10195, 'candle_only': 1951, 'discovery_only': 1761, 'both_qualify': 6016} |
| Canonical quote source counts | {'quote_time_log_discovery': 8886, 't60_candle': 33388} |
| Candle quote qualifying (all markets, sensitivity) | 41,355 |
| Historical single vs live batch candle validation | identical 10/10 |

## 3. Universe counts

### 3.1 By date regime

| Regime | Markets | PSG | Games | Dates |
|---|---:|---:|---:|---:|
| nov04_13_historical | 11,110 | 4,912 | 76 | 10 |
| nov14_dec02_live_pre_log | 15,828 | 8,005 | 139 | 18 |
| dec03_26_quote_time_log | 15,336 | 7,842 | 144 | 22 |

### 3.2 By spread bucket

| Spread | Markets | PSG | Games | Dates |
|---|---:|---:|---:|---:|
| 2c | 18,539 | 13,156 | 359 | 50 |
| 3-4c | 15,772 | 11,086 | 359 | 50 |
| 5-10c | 7,963 | 5,530 | 328 | 48 |

### 3.3 By series

| Series | Markets | PSG | Games | Dates |
|---|---:|---:|---:|---:|
| KXNBAPTS | 6,804 | 3,583 | 359 | 50 |
| KXNBAREB | 8,192 | 3,768 | 359 | 50 |
| KXNBAAST | 6,156 | 3,263 | 358 | 50 |
| KXNBA3PT | 8,748 | 3,531 | 358 | 50 |
| KXNBASTL | 4,286 | 2,373 | 357 | 50 |
| KXNBABLK | 1,658 | 1,019 | 344 | 50 |
| KXNBAPRA | 6,430 | 3,222 | 357 | 50 |
| KXNBAPR | 0 | 0 | 0 | 0 |
| KXNBAPA | 0 | 0 | 0 | 0 |
| KXNBARA | 0 | 0 | 0 | 0 |

## 4. Strict fill counts

### 4.1 By date regime

| Regime | Universe mkt | YES strict in | NO strict in | YES strict all | NO strict all | Either in | Total side in | YES vol≥10 | NO vol≥10 | YES vol≥50 | NO vol≥50 | Fill games | Fill dates |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| nov04_13_historical | 11,110 | 866 | 1,611 | 866 | 1,611 | 2,311 | 2,477 | 606 | 1,378 | 422 | 1,022 | 76 | 10 |
| nov14_dec02_live_pre_log | 15,828 | 1,679 | 1,855 | 1,679 | 1,855 | 3,301 | 3,534 | 1,268 | 1,622 | 902 | 1,279 | 139 | 18 |
| dec03_26_quote_time_log | 15,336 | 1,419 | 1,920 | 1,423 | 1,925 | 3,164 | 3,339 | 1,104 | 1,641 | 812 | 1,307 | 144 | 22 |

### 4.2 By spread bucket

| Spread | Universe mkt | YES strict in | NO strict in | YES strict all | NO strict all | Either in | Total side in | YES vol≥10 | NO vol≥10 | YES vol≥50 | NO vol≥50 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2c | 18,539 | 2,319 | 2,678 | 2,321 | 2,683 | 4,636 | 4,997 | 1,779 | 2,363 | 1,307 | 1,909 |
| 3-4c | 15,772 | 1,331 | 1,921 | 1,332 | 1,921 | 3,079 | 3,252 | 974 | 1,640 | 677 | 1,258 |
| 5-10c | 7,963 | 314 | 787 | 315 | 787 | 1,061 | 1,101 | 225 | 638 | 152 | 441 |

### 4.3 By series

| Series | Universe mkt | YES strict in | NO strict in | YES strict all | NO strict all | Either in | Total side in | YES vol≥10 | NO vol≥10 | YES vol≥50 | NO vol≥50 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| KXNBAPTS | 6,804 | 996 | 1,488 | 997 | 1,491 | 2,288 | 2,484 | 775 | 1,322 | 588 | 1,095 |
| KXNBAREB | 8,192 | 743 | 744 | 744 | 744 | 1,418 | 1,487 | 522 | 632 | 346 | 491 |
| KXNBAAST | 6,156 | 443 | 760 | 444 | 761 | 1,134 | 1,203 | 312 | 630 | 235 | 484 |
| KXNBA3PT | 8,748 | 532 | 1,044 | 533 | 1,045 | 1,509 | 1,576 | 403 | 923 | 280 | 714 |
| KXNBASTL | 4,286 | 281 | 191 | 281 | 191 | 459 | 472 | 221 | 140 | 158 | 97 |
| KXNBABLK | 1,658 | 145 | 162 | 145 | 162 | 290 | 307 | 103 | 138 | 68 | 81 |
| KXNBAPRA | 6,430 | 824 | 997 | 824 | 997 | 1,678 | 1,821 | 642 | 856 | 461 | 646 |
| KXNBAPR | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| KXNBAPA | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| KXNBARA | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

### 4.4 Sensitivity / boundary-only counts (overall)

| Measure | YES | NO |
|---|---:|---:|
| at_or_below_bid / at_or_above_ask (interior) | 7,087 | 12,002 |
| at_or_below_bid / at_or_above_ask (incl. boundary bar) | 7,100 | 12,034 |
| boundary-bar-only strict fills | 4 | 5 |
| both sides strict interior (same market) | 574 | n/a |

### 4.5 Per-date table

| Date | Universe | YES in | NO in | Either in | Total side in |
|---|---:|---:|---:|---:|---:|
| 2026-11-04 | 1,985 | 116 | 369 | 449 | 485 |
| 2026-11-05 | 240 | 23 | 49 | 66 | 72 |
| 2026-11-06 | 1,338 | 69 | 218 | 268 | 287 |
| 2026-11-07 | 1,098 | 83 | 136 | 200 | 219 |
| 2026-11-08 | 1,022 | 72 | 138 | 201 | 210 |
| 2026-11-09 | 1,260 | 112 | 185 | 275 | 297 |
| 2026-11-10 | 1,023 | 88 | 134 | 206 | 222 |
| 2026-11-11 | 1,572 | 164 | 212 | 351 | 376 |
| 2026-11-12 | 428 | 38 | 40 | 77 | 78 |
| 2026-11-13 | 1,144 | 101 | 130 | 218 | 231 |
| 2026-11-14 | 626 | 56 | 95 | 141 | 151 |
| 2026-11-15 | 1,162 | 86 | 137 | 211 | 223 |
| 2026-11-16 | 883 | 109 | 88 | 191 | 197 |
| 2026-11-17 | 308 | 30 | 62 | 80 | 92 |
| 2026-11-18 | 1,578 | 153 | 203 | 333 | 356 |
| 2026-11-19 | 498 | 76 | 87 | 149 | 163 |
| 2026-11-20 | 822 | 95 | 60 | 146 | 155 |
| 2026-11-21 | 519 | 71 | 84 | 146 | 155 |
| 2026-11-22 | 603 | 95 | 104 | 179 | 199 |
| 2026-11-23 | 1,186 | 132 | 111 | 231 | 243 |
| 2026-11-24 | 205 | 45 | 40 | 75 | 85 |
| 2026-11-25 | 1,176 | 112 | 112 | 212 | 224 |
| 2026-11-27 | 1,671 | 202 | 158 | 328 | 360 |
| 2026-11-28 | 625 | 76 | 116 | 176 | 192 |
| 2026-11-29 | 1,377 | 91 | 96 | 179 | 187 |
| 2026-11-30 | 524 | 57 | 79 | 131 | 136 |
| 2026-12-01 | 795 | 63 | 109 | 166 | 172 |
| 2026-12-02 | 1,270 | 130 | 114 | 227 | 244 |
| 2026-12-03 | 361 | 33 | 27 | 58 | 60 |
| 2026-12-04 | 177 | 6 | 20 | 26 | 26 |
| 2026-12-05 | 115 | 5 | 13 | 18 | 18 |
| 2026-12-06 | 557 | 46 | 72 | 117 | 118 |
| 2026-12-07 | 450 | 35 | 45 | 76 | 80 |
| 2026-12-08 | 225 | 26 | 53 | 72 | 79 |
| 2026-12-10 | 984 | 57 | 57 | 112 | 114 |
| 2026-12-11 | 47 | 7 | 13 | 17 | 20 |
| 2026-12-12 | 681 | 55 | 37 | 90 | 92 |
| 2026-12-13 | 516 | 49 | 72 | 115 | 121 |
| 2026-12-14 | 1,309 | 115 | 170 | 274 | 285 |
| 2026-12-15 | 121 | 40 | 30 | 57 | 70 |
| 2026-12-16 | 1,627 | 136 | 190 | 313 | 326 |
| 2026-12-17 | 237 | 32 | 34 | 60 | 66 |
| 2026-12-18 | 1,382 | 135 | 180 | 293 | 315 |
| 2026-12-19 | 447 | 35 | 47 | 79 | 82 |
| 2026-12-20 | 926 | 104 | 109 | 205 | 213 |
| 2026-12-21 | 1,175 | 111 | 125 | 223 | 236 |
| 2026-12-22 | 382 | 40 | 77 | 107 | 117 |
| 2026-12-23 | 2,137 | 172 | 273 | 430 | 445 |
| 2026-12-25 | 535 | 67 | 95 | 151 | 162 |
| 2026-12-26 | 945 | 113 | 181 | 271 | 294 |

## 5. Stop gates

| Gate | Value | Threshold | Pass |
|---|---:|---:|---|
| trade_price_data_present | 1 | 1 | True |
| total_strict_interior_side_fills | 9,350 | 1500 | True |
| games_with_strict_fill | 359 | 60 | True |
| dates_with_strict_fill | 50 | 20 | True |

**STOP = NO** (trade-level price data confirmed present: True)

## 6. Trade-tape validation

### 6.1 Boundary-minute-only cases confirmed via /trades

- Boundary-only cases: 9; checked: 9 (capped=False); tickers with any trades returned: 9.
- Summary: {'yes_cases_checked': 4, 'yes_confirmed_any_strict_trade': 4, 'yes_confirmed_nonblock_trade': 4, 'yes_confirmed_boundary_minute_only': 4, 'no_cases_checked': 5, 'no_confirmed_any_strict_trade': 5, 'no_confirmed_nonblock_trade': 5, 'no_confirmed_boundary_minute_only': 5}
- Strict trade instances: 24 (non-block 24, block 0); fractional-cent trades: 0.

### 6.2 Non-block-trade-only counts on /trades sample

- Deterministic stratified sample: n=400 (seed=20261227); tickers with trades: 207; trades returned: 2252 (non-block 2073, block 0); pages capped: 0.
- Sample strict trade instances (all): {'no': 1116, 'yes': 598}; non-block: {'no': 1116, 'yes': 598}; block: {}.
- Sample candle strict counts: {'strict_in_closed_window_bar': {'yes': 39, 'no': 51}, 'strict_incl_entry_bar': {'yes': 39, 'no': 51}}.
- Block trades observed in sample: 0. Non-block-only and all-trade counts coincide on this sample.

| Window | Side | Candle vs trade (all) | Candle vs trade (non-block) |
|---|---|---|---|
| all_window | yes | {'candle_0_trade_0': 361, 'candle_1_trade_1': 39} | {'candle_0_trade_0': 361, 'candle_1_trade_1': 39} |
| all_window | no | {'candle_0_trade_0': 349, 'candle_1_trade_1': 47, 'candle_1_trade_0': 4} | {'candle_0_trade_0': 349, 'candle_1_trade_1': 47, 'candle_1_trade_0': 4} |
| interior | yes | {'candle_0_trade_0': 361, 'candle_1_trade_1': 39} | {'candle_0_trade_0': 361, 'candle_1_trade_1': 39} |
| interior | no | {'candle_0_trade_0': 349, 'candle_1_trade_1': 47, 'candle_1_trade_0': 4} | {'candle_0_trade_0': 349, 'candle_1_trade_1': 47, 'candle_1_trade_0': 4} |

_Confusion keys: `candle_{0/1}_trade_{0/1}` count sampled tickers; 1 = strict fill detected, 0 = not detected._

## 7. Fee schedule and discrepancy flag

| Series | fee_type | fee_multiplier | historical_fee_changes |
|---|---|---|---:|
| KXNBAPTS | quadratic | 1 | 0 |
| KXNBAREB | quadratic | 1 | 0 |
| KXNBAAST | quadratic | 1 | 0 |
| KXNBA3PT | quadratic | 1 | 0 |
| KXNBASTL | quadratic | 1 | 0 |
| KXNBABLK | quadratic | 1 | 0 |
| KXNBAPRA | quadratic | 1 | 0 |
| KXNBAPR | quadratic | 1 | 0 |
| KXNBAPA | quadratic | 1 | 0 |
| KXNBARA | quadratic | 1 | 0 |

- Regular NBA player prop series are quadratic with fee_multiplier 1 → **$0 maker fee**; only taker fees apply (`ceil(0.07 * C * p * (1-p) * 100)/100`). Zero historical fee changes were returned for these series.
- **Discrepancy flag:** `research/freebuff_runs/fbq667_work/maker_fill_simulator.py` defaults to `FEE_MAKER_RATE = 0.0175`, which overstates maker fees on standard NBA player prop series. For C2 regular NBA props, use **0.0** maker fee; keep `0.0175` only as a stress sensitivity.

## 8. Prior overlapping studies cited

| Study | Finding | Relevance |
|---|---|---|
| XRES-029 (`xres029_pregame_maker_vs_taker_thin_prop_books.md`, Dec 24) | NO EDGE | Quote-crossing proxy `min future ask <= L`, not trade prints |
| SLQ-026 (`slq026_maker_vs_taker_adverse_selection_queue_fill_toxicity_audit.md`, Dec 24) | CONDITIONAL; loses to taker in 6/6 sleeves at empirical toxicity | Adverse-selection audit |
| FBQ-034 (`fbq034_fee_drag_price_band_maker.md`, Dec 16) | NO EDGE | Fee drag; confirms standard-series maker = $0 |
| FBQ-570 (`fbq570_strat_inverse_steam_toxic_flow_maker_shield.md`, Dec 25) | NO EDGE | Sharp-steam maker cancel/widen shield |
| FBQ-479 (`fbq479_xres032_c1_tight_spread_midband_maker_rollover_vs_wide_abstention.py`) | Tight-spread mid-band maker rollover | Used 0.0175 maker fee (overstated for these series) |

## 9. Caveats and limits

- **Counts only.** No outcomes, settlements, PnL, ROI or EDGE are computed or claimed. Step 2 settlement evaluation is outside this spec.
- **T-60m quote not always exact 60m:** Dec 3–26 discovery snapshots are the nearest quote in [45, 75] minutes to tip; the cross-check reports agreement with the exact T-60m candle close. Non-snapshot dates use the T-60m candle close directly.
- **Coverage gap in quote_time_log:** the quote log has Dec 3–26 snapshots for 18 of 22 game dates; 2026-12-14, 12-15, 12-19 and 12-20 games use T-60m candle quotes instead.
- **1-min candles are OHLC bars, not trade prints.** Strict fills from candle low/high can include trades outside the exact quote time within the entry minute (reported separately as `strict_incl_entry_bar`). All 9 boundary-only cases were confirmed against `/trades` as boundary-minute-only non-block strict trades; non-block-only counts are from a deterministic 400-market `/trades` sample, not the full universe.
- **Trade sample validation:** on the 400-market `/trades` sample, all returned trades had `is_block_trade=false` (2,252 trades, 0 block trades), so non-block-only and all-trade strict counts coincide in this sample and block-trade sensitivity could not be measured. Candle vs trade confusion: YES 39/39 candle fills had strict trade prints (0 false positives, 0 false negatives); NO 47/51 matched, with 4 candle NO fills having no strict trade print in the window.
- **T-60m candle bar selection:** the closest 1-min bar within ±120s of T-60m was used: among 80,916 markets with a quote bar, 36,746 were exact at T-60m, 35,539 one minute away, and 8,631 two minutes away.
- **Discovery snapshot timing:** discovery snapshots follow a ~20–30 min cadence inside [45,75] min before tip, not exact T-60m. Against the T-60m candle quote: exact both sides 12,984/23,457 (55.3%), within 1¢ 5,319 (22.7%), >1¢ mismatch 1,620 (6.9%), and 3,534 (15.1%) had no candle quote at T-60m (usually market opened after T-60m). Using the T-60m candle quote for all markets instead of discovery would yield 41,355 qualifying markets vs 42,274 canonical.
- **Start-time discrepancy:** 116/117 Dec 3–26 events matched ESPN exactly or within 60s; one event (`26DEC16LALMIN`) had the discovery `min(kalshi-3h,espn)` start 1,020s (17 min) earlier than ESPN. Per spec the discovery start was used for that event.
- **Block-trade sample size:** 0 block trades were returned in the 400-market `/trades` sample and in the 9 boundary-only tickers, so block-trade-excluded counts equal all-trade counts in those checks.
- Candle volume filters (`vol ≥ 10`, `vol ≥ 50`) sum volume in bars that individually breach the resting limit; they are not per-print fill-size filters.
- `KXNBAPR`, `KXNBAPA`, `KXNBARA` returned zero settled markets for Nov 4–Dec 26; all counts for those series are zero.
- Public unauthenticated APIs; rate limiting/retries used. Counts may change if the API backfills historical candles or trades.

_Outputs: c2_step1_nov04_dec26_counts_spec.json, c2_step1_nov04_dec26_counts_spec.md. Script: c2_step1_nov04_dec26_counts_spec.py._
