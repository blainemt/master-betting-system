# ESS-002: Kalshi period markets vs sharp-derived fair

**Verdict: NO DATA.** Multi-season period-market data does not exist on either side. No walk-forward evaluation, taker ROI, maker-quote ROI, or `test_preds.csv` was produced.

Date: 2026-12-17. Scope: read-only inventory of `data/odds_hist.db` (opened with `file:/workspace/master-betting/data/odds_hist.db?mode=ro`) and public keyless Kalshi GETs (`/series/<S>`, `/markets?series_ticker=<S>&status=settled`). No positions, orders, or writes outside `research/freebuff_runs/`.

## 1. Inventory: `data/odds_hist.db`

Tables (4):

| Table | Rows | Contents |
|---|---:|---|
| events | 7,275 | `sport, event_id, commence_time, home, away` |
| prop_lines | 689,912 | `sport, event_id, commence_time, home, away, snapshot_ts, book, market, player, line, over_price, under_price` |
| ledger | 4,120 | API request ledger |
| runs | 20 | run metadata |

`prop_lines.market` has only 9 player-prop markets. **Zero** rows have period markets (1Q/1H/1P/half/quarter) or full-game spread/total/moneyline markets.

| Sport | Season | Events | Prop rows | Distinct games in prop_lines | Markets |
|---|---|---:|---:|---:|---|
| NFL | 2023-24 | 457 | 43,818 | 173 | player_reception_yds, player_receptions, player_rush_yds |
| NFL | 2024-25 | 281 | 36,372 | 193 | same 3 |
| NFL | 2025-26 | 272 | 64,502 | 195 | same 3 |
| NBA | 2023-24 | 1,215 | 183,546 | 423 | player_assists, player_points, player_rebounds, player_threes |
| NBA | 2024-25 | 1,227 | 139,887 | 439 | same 4 |
| NBA | 2025-26 | 1,190 | 156,959 | 436 | same 4 |
| NHL | 2023-24 | 981 | 17,504 | 105 | player_points, player_shots_on_goal |
| NHL | 2024-25 | 776 | 14,504 | 96 | same 2 |
| NHL | 2025-26 | 777 | 17,523 | 92 | same 2 |
| NHL | 2026-27 | 99 | 15,297 | 96 | same 2 |

No NCAAB rows. No sharp period lines and no sharp full-game closing lines in this DB. The ledger shows only player-prop endpoints (`player_*`) and a December 2026 `spreads,totals` fetch, not stored period lines.

## 2. Inventory: Kalshi period series

Public `/markets?status=settled` counts (pulled 2026-12-17; saved in `ess002_kalshi_series_inventory.json`):

| Series | Title | Settled markets | Events | First close | Last close |
|---|---|---:|---:|---|---|
| KXNBA1Q | NBA 1st Quarter Winner | 1,188 | 396 | 2026-10-20 | 2026-12-17 |
| KXNBA1QSPREAD | NBA 1st Quarter Spread | 5,148 | 396 | 2026-10-20 | 2026-12-17 |
| KXNBA1QTOTAL | NBA 1st Quarter Total | 5,148 | 396 | 2026-10-20 | 2026-12-17 |
| KXNBA1H | NBA 1st Half Winner | 1,314 | 438 | 2026-10-10 | 2026-12-17 |
| KXNBA1HSPREAD | NBA 1st Half Spread | 8,028 | 438 | 2026-10-10 | 2026-12-17 |
| KXNBA1HTOTAL | NBA 1st Half Total | 7,986 | 438 | 2026-10-10 | 2026-12-17 |
| KXNBA2Q | NBA 2nd Quarter Winner | 1,188 | 396 | 2026-10-20 | 2026-12-17 |
| KXNBA2H | NBA 2nd Half Winner | 1,188 | 396 | 2026-10-20 | 2026-12-17 |
| KXNHL1P | NHL 1st Period Winner | 1,446 | 482 | 2026-10-10 | 2026-12-17 |
| KXNHL1PSPREAD | NHL 1st Period Spread | 1,239 | 482 | 2026-10-10 | 2026-12-17 |
| KXNHL1PTOTAL | NHL 1st Period Total | 2,495 | 482 | 2026-10-10 | 2026-12-17 |
| KXNCAAMB1H | NCAAB 1st Half Winner | 2,640 | 880 | 2026-11-01 | 2026-12-17 |
| KXNCAAMB1HSPREAD | NCAAB 1st Half Spread | 4,053 | 302 | 2026-11-01 | 2026-12-17 |
| KXNCAAMB1HTOTAL | NCAAB 1st Half Total | 4,403 | 308 | 2026-11-01 | 2026-12-17 |
| KXNFL1H | NFL 1st Half Winner | 429 | 143 | 2026-10-11 | 2026-12-15 |
| KXNFL1Q | NFL 1st Quarter Winner | 429 | 143 | 2026-10-11 | 2026-12-15 |
| KXNFL1HSPREAD | NFL 1st Half Spread | 2,528 | 143 | 2026-10-11 | 2026-12-15 |
| KXNFL1HTOTAL | NFL 1st Half Total | 1,976 | 143 | 2026-10-11 | 2026-12-15 |
| KXNFL1QSPREAD | NFL 1st Quarter Spread | 1,570 | 143 | 2026-10-11 | 2026-12-15 |
| KXNFL1QTOTAL | NFL 1st Quarter Total | 1,432 | 143 | 2026-10-11 | 2026-12-15 |

All listed series have `fee_type=quadratic`, maker rate 0. Series that do not exist (HTTP 404): `KXNHLL1P`, `KXNCAAMB1Q`.

**Coverage: only the 2026-27 season** (Oct 9 / Oct 20 / Nov 1 2026 through Dec 17 2026). Zero settled markets in 2023-24, 2024-25, or 2025-26. NBA 1Q/1H starts in the 2026-27 regular season, so no 2023-24 to 2025-26 Kalshi prices exist for train or test folds.

## 3. Existing derived period datasets

- `research/edge_breakthrough_dec16/periods_dataset.parquet`: 63,807 rows, game dates 2026-11-06 to 2026-12-15 (39 ticket dates), NBA + NHL only. This is a single-season partial window, not usable as a primary multi-season test.
- `research/strategy_lab/exp54_ncaab_1h_tt_last.parquet`: 8,051 rows, starts 2026-11-01, single 2026-27 window.
- `research/freebuff_runs/fs_ncaab_features.parquet`: has `home_h1`/`away_h1` for seasons 2023-2027 (period box scores), but no matching sharp period/full-game lines or Kalshi prices for train seasons.
- `research/freebuff_runs/fs_nba_base.parquet`: 73,943 player-prop rows, seasons 2023-24 to 2025-26, no period scores and no game lines.
- `research/line_movement/kalshi_lag/E3_results.md`: prior snapshot study found no visible lag and stale-window net edge -1.1c IS / -1.6c OOS (props).

## 4. Why the gate cannot run

The required primary folds are:

1. train 2023-24 -> test 2024-25
2. train 2023-24..2024-25 -> test 2025-26
3. 2026-27 YTD (only where data exists)

Folds 1 and 2 have **0** Kalshi period markets and **0** sharp period/full-game lines in `odds_hist.db`. The only existing Kalshi period data is a partial 2026-27 window (Oct 2026 onward), so the walk-forward requirement (n >= 50 per test fold, multiple seasons, zero gid overlap) cannot be met. Per the brief, a 17-day or partial-season window is not substituted as primary. No `ess002_test_preds.csv`, no `frozen_evaluator.py` run, and no `blind_recompute.py` promote check were produced because no valid OOS rows exist.

## 5. Capture spec needed to run ESS-002

To make the study testable, capture both sides over at least 3 full seasons (2023-24, 2024-25, 2025-26) with zero-overlap walk-forward folds.

**Kalshi public market data (keyless GETs):**

- Series (period): `KXNBA1Q`, `KXNBA1QSPREAD`, `KXNBA1QTOTAL`, `KXNBA1H`, `KXNBA1HSPREAD`, `KXNBA1HTOTAL`, `KXNHL1P`, `KXNHL1PSPREAD`, `KXNHL1PTOTAL`, `KXNCAAMB1H`, `KXNCAAMB1HSPREAD`, `KXNCAAMB1HTOTAL`, `KXNFL1Q`, `KXNFL1QSPREAD`, `KXNFL1QTOTAL`, `KXNFL1H`, `KXNFL1HSPREAD`, `KXNFL1HTOTAL`.
- Series (game lines for fair-value comparison): `KXNBAGAME`, `KXNBASPREAD`, `KXNBATOTAL`, `KXNHLGAME`, `KXNHLSPREAD`, `KXNHLTOTAL`, `KXNFLGAME`, `KXNFLSPREAD`, `KXNFLTOTAL`, `KXNCAAMBGAME`, `KXNCAAMBSPREAD`, `KXNCAAMBTOTAL`.
- Cadence: `/markets` snapshots every 60 s from T-24h to event start (at minimum 5-minute grid), plus complete `/markets/trades` tape per market for the maker fill model and `candlesticks` for closing prices.
- Fields per snapshot: `captured_at_utc`, `series_ticker`, `event_ticker`, `ticker`, `market_type` (winner/spread/total), `period` (1Q/1H/1P/2Q/2H), `strike`/`floor_strike`, `yes_side`/`no_side`, `yes_bid`, `yes_ask`, `yes_bid_size`, `yes_ask_size`, `no_bid`, `no_ask`, `last_price`, `volume`, `open_interest`, `event_start_time`, `close_time`, `settled_ts`, `result` (yes/no), `fee_type`.
- Trade fields: `trade_id`, `ticker`, `price`, `count`, `taker_side`, `created_time`, `yes_price`.

**Sharp side (existing feed, not yet stored for period/game lines):**

- Full-game closing lines per event from sharp books (Pinnacle primary, consensus secondary): `event_id`/`gid`, `sport`, `commence_time`, `home`, `away`, `book`, `snapshot_ts_utc`, `spread_home`, `spread_away`, `total`, `moneyline_home`, `moneyline_away`, `is_closing`.
- Period lines if the feed carries them (1Q/1H/1P spread and total) so the period share model can be validated against sharp period prices.
- A single `gid` key that joins sharp events, Kalshi `event_ticker`, and final/period box scores.

**Outcomes:**

- `gid`, `season`, `game_date`, `sport`, `home_score`, `away_score`, `home_q1`, `away_q1`, `home_h1`, `away_h1`, `home_p1`, `away_p1` (as applicable).

**Storage:** write to a new derived parquet under `research/freebuff_runs/` (never mutate existing DBs). Target minimum: 3 full seasons of period snapshots + trades; then rerun this brief with the same fixed walk-forward folds.
