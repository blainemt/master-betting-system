> **STATUS: KILLED — DO NOT LAUNCH (Dec 26 2026 PT).** C5-mid + C1-min v3 has already run and been killed. Archived here in `queue_hold/` for audit trail only; do NOT move to `queue/` or launch on any worker.

# C5-mid + C1-min (v3 Rules — KILLED, DO NOT LAUNCH)

**Status:** KILLED — DO NOT LAUNCH (Dec 26 2026 PT). C5-mid + C1-min v3 already ran and was killed; archived in queue_hold/ for audit trail only. Do NOT move to queue/ or launch on any worker.
**Research only:** No live model changes, no protected live DBs (`master.db`, `pm.db`, `snapshots.db`, `-wal/-shm`, `:8787`), no live bets, no Dabble/Kalshi slip edits. Discovery results are suggestions only (December data has been examined previously). Winning ideas require single-contract paper testing and Blaine's explicit approval before any live change.

## Data Source (Verified Dec 26 2026)
- **PRIMARY & ONLY quote source for C5:** `/workspace/master-betting/research/model_continuous/quote_time_log/log/snap_*.parquet` (542 append-only snapshots through `20261227T0440Z`, `3,119,484` rows, `100%` pregame, `0` rows with `game_date_pt >= 2026-12-27` in T-60 `[45, 75]`).
- **DO NOT USE `forward_tracker/log.jsonl`** (model-filtered `--min-p 0.70` watchlist).
- **DO NOT USE `forward_tracker/results.jsonl` as the sole settlement source** — verified Dec 26 2026 that it contains **0 NBA/NHL/NFL game-line settlements** and only ~32%–69% of NCAAB/props (selection-biased toward the `>= 0.70` watchlist).
- **Settlement source for C5 discovery:** Fetch read-only Kalshi public market settlement fields (`status`, `result`, `settlement_value`, `expiration_value`) for **ALL `57,855` T-60 `<= 2026-12-26` markets** (never fetch or read outcomes for `game_date_pt >= 2026-12-27`). Score `scalar` results at `settlement_value`. Drop only true cancellations (or scalar/void rows lacking `settlement_value`), reporting exact counts by series and drop reason.
- **Unlogged series caveat:** `quote_time_log` misses NBA team totals (`KXNBATEAMTOTAL`), NBA PRA, `KXNBAREBPROT`, `KXNBA3PTPROT`, NHL assists (`KXNHLAST`), NHL anytime goals (`KXNHLANYGOAL`), NHL SOG, NFL props, and MLB. Describe all results as **"the logged series"**.
- **Pre-choice listing check (owed before choosing any cell, does not block discovery):** Compare **3 dates** against Kalshi's public market list (read-only) to verify whether `quote_time_log` captured every open market in its own series (`manifest.jsonl` stores `n_kalshi_markets_fetched` and gap-series counts, not per-logged-series open counts).

## Frozen v3 Rules
- **Start times (verified saved at capture):** `snapshot_quote_log.py` (lines 266–322, append-only) computes `game_start_utc` and `minutes_to_tip` at capture time from `now` and `min(kalshi_occurrence-3h, espn.start)` (NBA/NHL/NFL) or `min(kalshi_occurrence-3h, shadow.start_utc)` (NCAAB). Verified across 542 snapshots (`<= 2026-12-26`): `0/132` NBA, `0/144` NHL, `0/39` NFL games changed `game_start_utc`; `8/779` NCAAB games changed (`2` inside T-60 `[45, 75]`: `5` kalshi→shadow refinement, `3` kalshi occurrence updates at capture).
- **T-60 snapshot:** `pregame == True`, valid paired quotes (`0 < bid <= ask < 1`), **closest to `minutes_to_tip = 60` inside `[45, 75]` min**, **ties go to the EARLIER quote** (`snapshot_ts_utc ASC, snapshot_id ASC`).
- **Spread filter:** `ask - bid <= 0.10` (10 cents or less).
- **Protected markets:** Exclude Protected series (`series LIKE '%PROT%'` — **never** substring-match `ticker LIKE '%PROT%'`, which falsely drops NHL players Aliaksei Protas and Ilya Protas, 29 `KXNHLPTS` tickers / 992 rows). Currently `0` Protected series rows in `quote_time_log`.
- **One player-stat-game counts once:** For props, keep one line per `(game_key, series, player, side)` (closest to `mid = 0.50`, tie: lower line, ticker ASC) in primary inference.
- **Settlement:** Binary `yes`/`no` scored `1`/`0`; **scalar settlements scored at `settlement_value`**. Drop only true cancellations (with exact count + series breakdown).
- **Grid (max 66 cells / 132 cell-sides):**
  - **NBA** (4 types): `moneyline`, `spread`, `total`, **`prop_pooled`** (PTS+REB+AST+3PT combined; stat splits are exploratory only and cannot be chosen).
  - **NHL** (4 types): `moneyline`, `spread`, `total`, `prop_points`.
  - **NCAAB** (3 types): `moneyline`, `spread`, `total` *(note: NCAAB cannot enter Kalshi parlays under Blaine's standing rule)*.
  - **NFL excluded** (`36g / 10d` at T-60 `[45, 75]`, below minimum).
  - **6 price bands (on `mid`, symmetric):** `b00_10: (0, 0.10)`, `b10_30: [0.10, 0.30)`, `b30_50: [0.30, 0.50)`, `b50_70: [0.50, 0.70)`, `b70_90: [0.70, 0.90)`, `b90_100: [0.90, 1.00)`.
- **Minimum cell size:** `>= 60 games` AND `>= 12 dates` **in each cell, price band included**.
- **Error clustering:** Use the **larger** of game-clustered and date-clustered SE.
- **Midpoint vs ask:** Always report midpoint error (`y - mid`, log-loss vs raw `mid`) separately from net profit after ask + exact Kalshi taker fee (`ceil(7 * ask * (1 - ask)) / 100`).
- **Sensitivity checks (reported, NEVER used to choose cells):** **T-15m `[5, 25]`** and **T-120m `[100, 140]`** (same v3 rules, ties earlier, `spread <= 0.10`).
- **Discovery set:** `game_date_pt <= 2026-12-26` ONLY.
- **Final single-look test set:** Starts **the day after chosen cells are written in Jetpost note `hgw0pn5hvu`, and no earlier than `2026-12-28`**. Ends `2027-02-25`, scored once on `2027-02-26`. Same v3 snapshot rule.
- **Early kill check (kill-only):** `2027-01-25`. Stop any chosen cell-side with net profit after ask + fee `<= 0`.
- **Chosen cell-sides & pass bar:** Nominate **at most 5** cell-sides with a timestamp. If none qualifies, C5 is killed. Final pass bar (final set only): net profit after ask + fee `> 0`, `t >= 3.0`, **AND Holm correction** across the chosen cell-sides (max 5).

## Required Discovery Outputs
1. **All 66 cells / 132 cell-sides** (including those marked "too small"): games, dates, midpoint error, YES & NO net profit after ask + fee.
2. **C1-min:** `logit(p) = a + b * logit(mid)` pooled across NBA, NCAAB, NHL, leave-whole-date-out CV log-loss vs raw `mid`. **One side only** (YES and NO of a market share the same outcome).
3. **Post-settlement filter waterfall**, dropped markets by reason, and scalar settlements by series.
4. **3-date listing check** vs Kalshi public market list (read-only) posted before any cell is chosen.
5. **Sensitivity tables:** T-15m `[5, 25]` and T-120m `[100, 140]` (reference only).
6. **Chosen cell-sides (max 5)** with timestamp, or explicit **KILLED** verdict.
7. **Multiple-testing ledger entry:** 1 entry covering `132` cell-sides searched, plus prior tries `FBQ-033` and `FBQ-034`.
