# C2 Step 1 — Full Nov 4–Dec 26, 2026 Counts-Only Spec (Regular NBA Props, Resting Limit Orders)

**Status:** Queued for Freebuff / Agent37 / Claude Code (lightweight API sweep; **counts only — NO results, NO settlements, NO Dec 27+**)
**Triggered by:** Jetpost note `hgw0pn5hvu`, Claude message `m_aCJPXlvNbZjkKa1I` (2026-12-27 01:08 AM PT)
**Research only:** No live orders, no Protected-leg changes, no quote logger applied.

## Scope & Strict Guardrails
- **Dates:** **2026-11-04 through 2026-12-26** (ET/PT slate dates). **2026-12-27 onward stays strictly closed.**
- **Series (regular NBA player props ONLY, NO `*PROT`, NO combos/MVE):**
  `KXNBAPTS`, `KXNBAREB`, `KXNBAAST`, `KXNBA3PT`, `KXNBASTL`, `KXNBABLK`, `KXNBAPRA`, `KXNBAPR`, `KXNBAPA`, `KXNBARA`
- **Protected DBs stay closed:** Do NOT open `master.db`, `pm.db`, `snapshots.db`, `-wal/-shm`, or `:8787`.
- **No results/settlements:** Immediately drop `result`, `settlement_value`, `settlement_ts` from any `/markets` or `/historical/markets` response in memory before persisting.
- **Public API endpoints (verified live 2026-12-27):**
  - Cutoff: `GET /trade-api/v2/historical/cutoff` -> `market_settled_ts = 2026-11-14T00:00:00Z`, `trades_created_ts = 2026-11-14T00:00:00Z`.
  - Live batch 1-min candles (markets settled >= 2026-11-14): `GET /trade-api/v2/markets/candlesticks?market_tickers=...&start_ts=...&end_ts=...&period_interval=1`
    - Schema: `volume_fp`, `open_interest_fp`, `price.{open,high,low,close,mean,previous}_dollars`, `yes_bid.{open,high,low,close}_dollars`, `yes_ask.{open,high,low,close}_dollars`.
  - Historical single-market 1-min candles (markets settled < 2026-11-14): `GET /trade-api/v2/historical/markets/{ticker}/candlesticks?start_ts=...&end_ts=...&period_interval=1`
    - **Schema caveat:** NO `_fp` / `_dollars` suffixes (`volume`, `open_interest`, `price.{open,high,low,close,mean,previous}`, `yes_bid.*`, `yes_ask.*`).
    - Historical batch `/historical/markets/candlesticks` returns 404 — loop single-ticker for Nov 4–13!
  - Public tick-level trades (live & historical): `GET /trade-api/v2/markets/trades` and `GET /trade-api/v2/historical/trades` (fields: `trade_id`, `ticker`, `count_fp`, `yes_price_dollars`, `no_price_dollars`, `taker_book_side`, `taker_outcome_side`, `taker_side`, `is_block_trade`, `created_time`).
- **Scheduled start times for Nov 4–Dec 2:** Pull from ESPN public scoreboard API (`site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=YYYYMMDD`, keeping ONLY game id, teams, scheduled tip UTC timestamp; ignore scores/outcomes!). For Dec 3–26, reuse `discovery_quotes_le_2026_12_26.parquet` (`min(kalshi-3h, espn)`) AND cross-check against `yes_bid.close_dollars` / `yes_ask.close_dollars` at T-60m candle!

## Exact Counts Required
1. For every regular NBA prop market on Nov 4–Dec 26 with a **two-sided quote at T-60m** (`0 < yes_bid < yes_ask < 1`) and **spread in [2¢, 10¢]**:
   - Count unique **markets (tickers)**, **player-stat-games** (`game_key, series, player`), **games**, and **dates**.
2. Strict fill counts between T-60m and scheduled tip:
   - **YES side:** trade strictly below `yes_bid_0` (`price.low < yes_bid_0` on `volume > 0` 1-min candles; confirm boundary-minute-only cases via `/trades`).
   - **NO side:** trade strictly above `yes_ask_0` (`price.high > yes_ask_0`, i.e., NO trade strictly below `1 - yes_ask_0`).
   - Report both `strict_interior` and `strict_incl_entry_bar`, plus `at_or_below_bid` / `at_or_above_ask` for sensitivity, AND volume-filtered counts (`vol >= 10`, `vol >= 50`), AND non-block-trade-only counts (`is_block_trade == false`) on a `/trades` sample.
   - Report splits by date-regime (Nov 4–13 historical vs Nov 14–Dec 2 live-pre-log vs Dec 3–26 `quote_time_log`), by spread bucket (`2¢`, `3–4¢`, `5–10¢`), and by series.
3. **Stop gates:** STOP if no trade-level price data (already passed — verified), OR `< 1,500` fills, OR `< 60` games, OR `< 20` dates.

## Verified Fee Schedule (Live API, 2026-12-27)
- Regular NBA player prop series (`KXNBAPTS`, `KXNBAREB`, `KXNBAAST`, `KXNBA3PT`, `KXNBASTL`, `KXNBABLK`, `KXNBAPRA`, `KXNBAPR`, `KXNBAPA`, `KXNBARA`, and `KXNBAPTSPROT`): **`fee_type = "quadratic"`, `fee_multiplier = 1` -> $0 maker fee** (taker fee only: `ceil(0.07 * C * p * (1-p) * 100) / 100`).
- Historical fee changes (`GET /series/fee_changes?show_historical=true`): zero entries for NBA player prop series (only `KXNBAGAME`, `KXNBASPREAD`, `KXNBATOTAL`, `KXNBAMVP`, `KXNBACOY`, `KXNBAROY`, `KXWNBA`, `KXWNBAGAME` are `quadratic_with_maker_fees`).
- **Discrepancy flag:** `research/freebuff_runs/fbq667_work/maker_fill_simulator.py` defaults to `FEE_MAKER_RATE = 0.0175`, which overstates maker fees on standard NBA player prop series! Use `0.0` for C2 regular NBA props (keep `0.0175` only as a stress sensitivity).

## Prior Overlapping Studies to Cite
- `XRES-029` (`xres029_pregame_maker_vs_taker_thin_prop_books.md`, Dec 24): NO EDGE (quote-crossing proxy `min future ask <= L`, not trade prints).
- `SLQ-026` (`slq026_maker_vs_taker_adverse_selection_queue_fill_toxicity_audit.md`, Dec 24): CONDITIONAL, loses to taker in 6/6 sleeves at empirical toxicity.
- `FBQ-034` (`fbq034_fee_drag_price_band_maker.md`, Dec 16): NO EDGE (fee drag study; confirms standard-series maker = $0).
- `FBQ-570` (`fbq570_strat_inverse_steam_toxic_flow_maker_shield.md`, Dec 25): NO EDGE (sharp-steam maker cancel/widen shield).
- `FBQ-479` (`fbq479_xres032_c1_tight_spread_midband_maker_rollover_vs_wide_abstention.py`): tight-spread mid-band maker rollover (used `0.0175` maker fee).
