> **STATUS: KILLED — DO NOT LAUNCH (Dec 26 2026 PT).** C5-mid + C1-min v3 has already run and been killed. Archived here in `queue_hold/` for audit trail only; do NOT move to `queue/` or launch on any worker.

# C5-mid + C1-min (v3 Rules — KILLED, DO NOT LAUNCH)

**Status:** KILLED — DO NOT LAUNCH (Dec 26 2026 PT). C5-mid + C1-min v3 already ran and was killed; archived in queue_hold/ for audit trail only. Do NOT move to queue/ or launch on any worker.
**Research only:** No live model changes, no protected live DBs (`master.db`, `pm.db`, `snapshots.db`, `-wal/-shm`, `:8787`), no live bets, no Dabble/Kalshi slip edits. Core 6 sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). Kalshi live parlays keep Protected Picks (`*PROT`) mandatory on YES player props, no NCAAB in Kalshi parlays, plain dollars (never units), auto cash-out locked OFF. Dabble slips always 16 legs. Winners go to single-contract paper testing first; Blaine must approve any live diff.

## Dataset Selection & Start-Time Verification (Verified Dec 26 2026)
- **USE:** `/workspace/master-betting/research/model_continuous/quote_time_log/log/snap_*.parquet` (542 snapshots, `2026-12-03T06:10Z` to `2026-12-27T04:40Z`, 3,119,484 rows, 0 non-pregame, 1,207,082 rows with `model_p = NULL`). Logs **all listed open pregame markets** (both YES and NO sides unconditionally, paired mirror quotes: `max|yes_mid + no_mid - 1| = 0.000000` across all 57,855 final C5 v3 tickers).
- **DO NOT USE for C5-mid:** `/workspace/master-betting/research/forward_tracker/log.jsonl` (model-filtered `max(model_p, cal_p) >= 0.70` watchlist).
- **Scheduled start-time verification (`minutes_to_tip`):** Verified in `snapshot_quote_log.py` lines 265–315: `mtt = (start - now).total_seconds() / 60.0` computed live at capture time `now`. `start = min(kalshi_occurrence - 3h, espn_start)` for NBA/NHL/NFL; `min(kalshi_occurrence - 3h, shadow_start_utc)` for NCAAB. Never backfilled. Final 115,716 rows breakdown: `min(kalshi-3h,espn)` = 77,108; `kalshi_occurrence-3h` = 38,590; `shadow(min with kalshi)` = 18.
- **NCAAB recording check:** `KXNCAAMBGAME`, `KXNCAAMBSPREAD`, `KXNCAAMBTOTAL` remain active in `snapshot_quote_log.py` `SERIES` with **0 NCAAB manifest errors**. Last logged NCAAB snapshot was `20261224T0040Z` (156 rows); Dec 24–27 had no NCAAB games scheduled (holiday break). Monitor first post-break slate (Dec 28+) to confirm continuous logging through Feb 25, 2027.
- **Protected-market filter bug caught:** Filter on `series` containing `PROT` (0 rows in `quote_time_log`), **NOT** substring `PROT` on `ticker`, which falsely drops **29 NHL `KXNHLPTS` tickers** for **Ilya Protas** and **Aliaksei Protas**.
- **Known unlogged series gaps ("the logged series" only):** `KXNBATEAMTOTAL`, NBA PRA, `KXNBAREBPROT`, `KXNBA3PTPROT`, `KXNHLAST`, `KXNHLANYGOAL`, NHL SOG, NFL props, MLB.

## Snapshot, Scope & Filter Rules (v3)
- **Primary T-60 snapshot:** Per `(ticker, side)`, take the quote closest to `minutes_to_tip = 60` inside `[45, 75]` min. **Ties go to the EARLIER `snapshot_ts_utc`.** (Replaces "at or before 60 min, <= 10 min old".)
- **Validity filters:** `pregame == True`, `minutes_to_tip > 0`, `0 < bid <= ask < 1`, **spread `ask - bid <= 0.10`**, no Protected Pick `series`.
- **Sensitivity snapshots (reported only, NEVER used to choose cells):** T-15 (`[5, 25]` min, closest to 15, ties earlier) and T-120 (`[105, 135]` min, closest to 120, ties earlier).
- **Discovery set:** `game_date_pt <= 2026-12-26` ONLY (0 rows from `2026-12-27` in T-60 `[45, 75]`). December has been inspected in prior studies; discovery results are **suggestions only** and can NEVER confirm an edge.
- **Unused buffer:** `2026-12-27` untouched; NEVER fetch or read outcomes for `game_date_pt >= 2026-12-27`.
- **Final single-look test set:** Starts **the day after the chosen cells are written in Jetpost `hgw0pn5hvu`, and no earlier than `2026-12-28`**; ends `2027-02-25`. Same snapshot rule.
- **Early kill check (kill-only):** `2027-01-25`. Stop any chosen cell-side with net profit after ask + fee `<= 0`.
- **Sport/type grid (11 sport×type × 6 midpoint bands = 66 cells / 132 cell-sides):**
  - **NBA (4):** `moneyline`, `spread`, `total`, `prop` (pooled across pts/reb/ast/3pt; stat splits exploratory only).
  - **NHL (4):** `moneyline`, `spread`, `total`, `prop` (`KXNHLPTS` points only).
  - **NCAAB (3):** `moneyline`, `spread`, `total`. (No Kalshi parlays permitted under Blaine's rule.)
  - **NFL excluded** (36 games / 10 dates in T-60).
  - **6 side-midpoint bands:** `<10`, `10-30`, `30-50`, `50-70`, `70-90`, `90+` (`mid = (bid + ask) / 2` on each row's side).
- **Minimum cell size:** **`>= 60 games` AND `>= 12 dates` IN EACH CELL (price band included)** — 50/66 cells (100/132 cell-sides) clear on discovery (`>=60 games` and `>=12 dates`, `quote_time_log`, `ask < 1.0`, `spread <= 0.10`, ties earlier, `game_date_pt <= 2026-12-26`).
- **Settlement rule (v3):** **Score scalar settlements at `settlement_value_dollars` (`settlement_value`).** Exclude ONLY true cancellations/voids, and report their exact count and scalar counts by series.
- **Fee formula:** Exact Kalshi taker fee `0.07 * P * (1 - P)` per contract (using actual fee schedule if a market's schedule differs on that date). Report midpoint error (`y - mid`, in percentage points) separately from YES profit and NO profit after ask + fee (`y - ask - fee`).
- **Weights & clustering:** One player-stat-game counts once (split evenly across its ladder lines); game totals and spreads likewise. Standard errors use the **larger of game-clustered and date-clustered SEs**.
- **Shrinkage & selection:** Fit hierarchical shrinkage (sport, type, band effects) on discovery only. Nominate **at most 5 cell-sides** (with timestamp in Jetpost); if none qualifies, kill C5. **Note:** the 3-date full-listing dropped-event comparison vs Kalshi's full listing must be posted **before any cell is chosen** (does not block discovery).

## C1-min (Inside C5 Entry)
- Pooled recalibration `logit(p) = a + b * logit(mid)` on discovery T-60 rows using **one side per market** (YES and NO share the same outcome).
- Report leave-whole-date-out CV log-loss vs raw `mid`.

## Final Pass Bar (on final set only)
- Net profit after ask + fee `> 0`, `t >= 3.0`, **AND Holm correction** across chosen cell-sides (max 5). Paper single-contract test required before any live/parlay proposal.

## Required Discovery Outputs
1. **All 66 cells** (including "too small"): games, dates, midpoint error, YES & NO profit after ask + fee.
2. **C1-min:** leave-whole-date-out CV log-loss vs raw midpoint (one side per market).
3. **Dropped markets by reason** and **scalar settlements by series**.
4. **Sensitivity:** T-15 (`[5, 25]`) and T-120 (`[105, 135]`), reported only, never used to choose cells.
5. **Chosen cell-sides (max 5)** with timestamp (or C5 killed). **Gated on 3-date full-listing dropped-event audit before freezing choice.**
6. **Multiple-testing ledger:** **1 entry**, **132 cell-sides searched**, plus prior tries in `experiment_log.jsonl` (total 9,621 entries):
   - `FBQ-033`: 68 logged rows in `experiment_log.jsonl` (34 variants cited in report)
   - `FBQ-034`: 189 logged rows in `experiment_log.jsonl` (101 variants cited in report)
   - `FBQ-004`: 24 logged rows
   - `FBQ-040`: 70 logged rows
   (Note: G3 / Pinnacle stays separate, waiting on matched Pinnacle counts; G1/G2 on hold.)

## v3 Settlement & Log-Loss Spec Amendments (Dec 26 2026 PT)
- **Settlement source (mandatory):** Kalshi official `https://api.elections.kalshi.com/trade-api/v2/markets` (`settlement_value_dollars`), read-only for all target tickers. **Never use `forward_tracker/results.jsonl`** (70%+ watchlist).
- **C1-min log-loss rule:** Log-loss uses **binary yes/no results only**; exclude scalar settlements and report the exact count excluded (T-60: 281, T-15: 113, T-120: 431).
- **Per-side minimum:** `>= 60 games AND >= 12 dates` applies **to each side (YES/NO) chosen**, not just the pooled cell (100/132 cell-sides pass at T-60).
- **Fee schedule verified:** All 14 series have `fee_multiplier = 1` (`quadratic` or `quadratic_with_maker_fees`); taker fee `0.07 * P * (1 - P)` applies to every series.
