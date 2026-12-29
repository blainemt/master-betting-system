# Preregistered Spec: FBQ-382 Full-Dec-2026 F3 Audit & Multi-Snapshot Resting-Bid Maker Fill Adversity (`AP-2026-12-23-1615`)

- **Date:** 2026-12-23 (America/Los_Angeles)
- **Owner:** Strategy Lab (read-only offline research; 0 live wiring; no live DBs touched)
- **Read-Only Data Sources:**
  - `research/freebuff_runs/fs_parlay_legs.parquet` & `fs_nba_base.parquet`
  - `data/nba_factors/player_features.pkl`, `team_games.pkl`, `data/raw/nba_box/*.json`
  - `data/real_kalshi_combos.jsonl` (reconciliation of `FBQ-382` F3 bug)
  - `research/model_continuous/quote_time_log/log/snap_*.parquet` (455 snapshots, Dec 3–23, 2026)
  - `research/forward_tracker/results.jsonl` (28,643 settled Kalshi markets; binary `yes`/`no` only; `scalar`/`void_scalar` DNP strictly excluded)
  - `research/line_movement/shadow_logger/shadow_quotes.db?mode=ro` (read-only URI; high-frequency Kalshi quotes across 9 NBA nights, median 189 pre-tip snaps/ticker)
- **Forbidden Sources (strictly untouched):** `master.db`, `pm.db`, `snapshots.db`, any `-wal`/`-shm` file, live daemons/recorders.

## 1. Part 1 — FBQ-382 F3 Join-Gap Forensic Audit & Multi-Date Dec-2026 Re-Evaluation
1. Document exact root causes of `FBQ-382` (`91f723ab8`) matching only 1 date (`2026-12-21`, 3 games, `n=202`):
   - Root Cause 1: `f363.parse_box_all` at `91f723ab8` truncated UTC ESPN timestamps (`str(d['date'])[:10]`) instead of converting to ET (`America/New_York`), shifting evening games to `slate_date + 1`.
   - Root Cause 2: `f363.build_f3_primary` filtered `placed_at.startswith('2026-12')`, silently dropping all Dec 3–16 combo rows whose `placed_at` field is empty.
   - Root Cause 3: `FBQ-382` only read placed combo tickets (`data/real_kalshi_combos.jsonl`) rather than the full Dec-2026 Kalshi real-ask panel (`quote_time_log` + `results.jsonl`).
2. Re-run `FBQ-382` zero-refit (`catboost_oblivious|bce|raw` headline winner and `logistic_l2|asym_ev|beta` best F3 Brier variant) on:
   - **Primary Panel (`F3_QTL`):** Full Dec-2026 `quote_time_log` × `results.jsonl` settled binary NBA single-stat props (`KXNBAPTS`, `KXNBAREB`, `KXNBAAST`, `KXNBA3PT`), ET `slate_date`, pregame, `spread <= 0.05`, DNP excluded (both `results.jsonl == 'scalar'` and `nba_box dnp==1 / min<=0`). One canonical decision-time snapshot per `(ticker, side)`: earliest pre-tip liquid snapshot with `minutes_to_tip >= 30` (fallback: earliest liquid pre-tip snapshot).
   - **Diagnostic Panel (`F3_COMBO_FIXED`):** `data/real_kalshi_combos.jsonl` with ET date join + `slate_date` filter (fixing both Bug 1 and Bug 2).
3. **Formal Family A (`10` tests):** For each of the 2 models on `F3_QTL`:
   - `dBrier` vs `mid` (one-sided test `dBrier < 0`) [2 tests]
   - Taker ROI exact fee (`0.07*p*(1-p)`), Taker ROI ceil fee (`ceil(0.07*p*(1-p)*100)/100`), Naive Maker `bid+1c` ROI exact fee (`0.0175*p*(1-p)`), Naive Maker `bid+1c` ROI ceil fee (`ceil(0.0175*p*(1-p)*100)/100`) (one-sided `ROI > 0`) [8 tests].

## 2. Part 2 — Multi-Snapshot Resting-Bid Maker Fill & Adverse-Selection Simulator
- **Decision Time `t0`:** First pre-tip liquid snapshot (`spread_0 <= 0.05`, `0.01 <= bid_0 < ask_0 <= 0.99`) that has at least 1 subsequent pre-tip snapshot `t > t0` before `tip_ts`.
- **Three Resting-Bid Levels:**
  1. `L1_bid0`: `p_rest = bid_0` (join top of book)
  2. `L2_bid_plus1`: `p_rest = min(bid_0 + 0.01, ask_0 - 0.01)` (improve top of book by 1c, capped inside ask)
  3. `L3_ask_minus1`: `p_rest = max(bid_0, ask_0 - 0.01)` (penny inside ask)
- **Primary Fill Rule:** Resting bid fills iff `min_{t0 < t < tip_ts} ask_t <= p_rest` (strict ask crossing).
- **Sensitivity Fill Rules (diagnostic):** (i) `min ask_t <= p_rest + 0.01` (queue-priority / 1c touch) and (ii) `min mid_t <= p_rest`.
- **Five Strategy Buckets:**
  1. `FBQ382_CB_RAW`: `FBQ-382` zero-refit `catboost_oblivious|bce|raw` selected legs (`p_model > p_rest + fee_maker_ceil(p_rest)`) on NBA single-stat props.
  2. `FBQ356_LGBM_ENS`: `FBQ-356` zero-refit F3 common-feature residual `lgbm_bce` + `nn_bce` ensemble (temperature-calibrated on 2023–26 train seasons, `p_model > p_rest + fee_maker_ceil(p_rest)`) on NBA+NHL props.
  3. `SLQ024_MID_NO_T3`: `SLQ-024` (`FBQ-308`) shooting-coupled NO legs (`pts`/`tpm`/`reb`/`ast` NO, `0.45 <= ask_0 <= 0.65`, `T3_high` causal prior 3PM-share tercile).
  4. `SLQ024_MID_NO_ALL`: `SLQ-024` (`FBQ-310`) all `pts`/`tpm` NO legs in `0.45 <= ask_0 <= 0.65`.
  5. `MARKET_BENCH_HIGH80`: All liquid NBA/NHL prop legs with `ask_0 >= 0.80` (high-probability lock benchmark).
- **Two Multi-Snapshot Panels:**
  - **Family B1 (Primary — `shadow_quotes.db?mode=ro`):** High-frequency pre-tip Kalshi quote paths (median 189 snaps/ticker, 9 NBA nights, `n_days < 14` explicitly flagged `TOO SHORT`). `5 strategies × 3 bid levels × 2 tests (fill_cond_maker_roi_ceil > 0, Delta_AS < 0) = 30` formal tests.
  - **Family B2 (Secondary — `quote_time_log`):** 15-date (`n_days >= 14`) coarser multi-snapshot pre-tip paths. `5 strategies × 3 bid levels × 2 tests = 30` formal tests.

## 3. Statistical & Promotion Gates
- **Total Formal Cell Count:** `N_cells = 10 + 30 + 30 = 70` formal hypothesis tests.
- **Bootstrap:** `B = 2,000` cluster-bootstrap replicates clustered separately by `gid` (game) and by ET `slate_date`.
- **Multiplicity:** Benjamini-Hochberg FDR (`q`) and Holm-Bonferroni (`p_holm`) computed across all `N_cells = 70` formal tests (using max of game-clustered and date-clustered one-sided `p_raw`).
- **Promotion Gate (`PROMOTE_SPEC`):** Requires `n_days >= 14`, `n_filled >= 100`, fill-conditional maker ROI (ceil fee) > 0 with BOTH game-clustered and date-clustered 95% CI lower bound > 0, and BH `q <= 0.05`. Otherwise `CONDITIONAL` or `DO_NOT_PROMOTE`.
