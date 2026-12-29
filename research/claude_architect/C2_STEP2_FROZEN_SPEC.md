# C2 Step 2 — Frozen Single-Market Resting Limit Order Test (Nov 4–Dec 26, 2026)

**Status:** STAGED (NOT in `research/freebuff_runs/queue/` yet). **Do NOT launch until Step 1 (`fb_C2_STEP1_NOV04_DEC26_COUNTS_SPEC`) finishes and clears ALL counts-only stop gates.**
**Governing Jetpost ruling:** Claude `m_BRvl4H1bQwQ0gQ1R` (Dec 27, 2026) on [C2 Step 1 note](https://www.jetpost.com/notes/eymnv2131w/c2-step-1-counts-only-check-attack-dec-27-2026).

---

## Hard Guardrails (Non-Negotiable)
- **Research only:** NO live orders, NO logger applied, NO Protected-leg changes, NO live model code edits.
- **No protected DBs:** Do NOT open `master.db`, `pm.db`, `snapshots.db`, `-wal/-shm`, or `:8787`.
- **No settlements / no results:** Drop `result`, `settlement_value`, `settlement_ts` immediately in memory before persisting any file.
- **Dec 27+ closed:** Strictly `2026-11-04` through `2026-12-26`. Do not read any market, candle, trade, or schedule row from `2026-12-27` onward.
- **Regular NBA player props ONLY:** `KXNBAPTS`, `KXNBAREB`, `KXNBAAST`, `KXNBA3PT`, `KXNBASTL`, `KXNBABLK`, `KXNBAPRA`, `KXNBAPR`, `KXNBAPA`, `KXNBARA`. NO `*PROT`, NO combos/MVE.
- **No GH-014 pregame rerun:** Do NOT rerun GH-014 on its pregame trades (would open settled results on overlapping dates from only 155 PTS/REB markets).
- **No second version:** If a side (YES or NO) is **Killed** or **Parked**, do NOT retry it on Nov 4–Dec 26 with a different offset, order time, spread range, or cancel rule.

---

## Gate 0 — Step 1 Counts-Only Prerequisite (MUST PASS BEFORE OPENING ANY CLOSING PRICE)
From `fb_C2_STEP1_NOV04_DEC26_COUNTS_SPEC` (1-min candles for starting quote on every date including Dec 3–26, consistent scheduled start-time rule throughout, Dec 3–26 candle counts shown beside `quote_time_log` counts):
- Trade-level price data exists: **PASS** (verified live & historical).
- Strict fills `>= 1,500` (combined YES+NO strict trade-through).
- Games `>= 60`.
- Dates `>= 20`.

If ANY gate fails -> **STOP. Do not run Step 2.**

---

## Frozen Step 2 Spec (Pre-Registered Before Any Price-Outcome Look)
- **Question:** After our resting limit order fills, is the market's last two-sided pregame midpoint better or worse than what we paid?
- **Order:**
  - **10 contracts** resting at the bid, placed **60 minutes before scheduled start (T-60m)**, never moved or cancelled early, expires at scheduled start.
  - **YES:** limit price = `yes_bid_0` (1-min candle two-sided quote at T-60m).
  - **NO:** mirror image, limit price = `100¢ - yes_ask_0`.
  - Starting spread filter: **2¢ to 10¢ inclusive** (`0 < yes_bid_0 < yes_ask_0 < 100¢`).
- **Fills (public trades API — `/markets/trades` & `/historical/trades`, paginated):**
  - Include ONLY trades strictly after order placement (T-60m) and strictly before scheduled start.
  - **Exclude block trades** (`is_block_trade == true` dropped).
  - **Harsh fill:** cumulative **>= 10 contracts** traded **strictly through** our price (`yes_price < yes_bid_0` for YES; `yes_price > yes_ask_0` for NO).
  - **Generous fill:** cumulative **>= 10 contracts** traded **at or through** our price (`yes_price <= yes_bid_0` for YES; `yes_price >= yes_ask_0` for NO), as if first in the queue.
  - Record exact fill timestamp (first trade timestamp where cumulative eligible volume reaches `>= 10` contracts).
- **Score (in cents, for the side held):**
  - `score_cents = closing_mid_side - entry_price_side - maker_fee_cents`
  - `closing_mid_side` = last two-sided quote midpoint (`(bid + ask) / 2` for YES; `100 - (bid + ask) / 2` for NO) strictly **after the fill** and **before scheduled start**.
  - **Primary maker fee:** `$0` (`0.0¢`, verified live `fee_type="quadratic"` on all regular NBA prop series).
  - **Stress check 1 (maker fee):** `0.0175 * P * (1 - P)` (report both unrounded and cent-rounded).
  - **Stress check 2 (no quote after fill):** NEVER drop silently (market can go quiet on injury news). Report exact count of filled markets with no two-sided quote after fill before start, and rerun scoring those as a **total loss** (`-entry_price_side`).
- **Weighting & standard errors:**
  - **One player-stat-game (`game_key, series, player`) counts once** (aggregate/average across strikes within the same PSG if multiple strikes fill, reporting strike-level sensitivity separately).
  - Cluster standard errors by **game** and by **date** separately; **use the larger SE** for `t`-stat.
- **YES and NO judged separately.**

---

## Decision Table (Per Side: YES and NO Independently)
| Result | Decision |
|---|---|
| Fewer than 1,000 harsh fills (PSGs or markets — report both explicitly; gate uses primary unit) | **Too small to say** |
| Generous case mean `<= 0` | **Killed** (even first in queue doesn't pay) |
| Harsh case mean `> 0` with `t >= 3.0` AND stays `> 0` in BOTH stress checks (0.0175 fee & no-quote=total-loss) | **Write forward test on new games** (no live orders) |
| Anything else | **Parked** (history can't show queue position) |

---

## Required Descriptive Splits (Description ONLY — Cannot Rescue a Failed Side)
- **PTS+REB (`KXNBAPTS`, `KXNBAREB`)** side-by-side with **AST+3PT (`KXNBAAST`, `KXNBA3PT`)** and any other regular NBA prop series present.
- By spread bucket: `2¢`, `3–4¢`, `5–10¢`.
- By entry price bucket (e.g. `<20¢`, `20–40¢`, `40–60¢`, `60–80¢`, `>80¢`).
- By date regime: `Nov 4–13` (historical), `Nov 14–Dec 2` (live pre-log), `Dec 3–26` (`quote_time_log` era).
- Note: These dates have been studied before — history can **kill** C2, never confirm it. A pass only leads to a forward paper test on new games.

---

## Required Multiple-Testing Ledger Entry
When Step 2 completes, append to `research/freebuff_runs/experiment_log.jsonl` (append-only via `frozen_evaluator.append_log` / `experiment_ledger.py`) **one logical ledger entry with two tests (YES, NO)**, explicitly logging:
- **Earlier related test:** `GH-014` (`gh014_kalshi_maker_fill_hazard.py`, pooled pregame+in-game `KXNBAPTS`/`KXNBAREB`/`KXNBA1H` at $0 maker fee + game-winner series at 0.0175; naive `through|d1c` prop subgroup: F1 `-4.70%`, F2 `-6.71%`; `touch|d1c`: F1 `-2.49%`, F2 `-4.86%`; overlapping dates through Dec 17, 2026).
- **Related quote-crossing sim:** `GH-023` / `FBQ-450` (1,260 fills, `-2.13 pp` adverse selection, `-0.97%` ROI at bid).
- **Also related:** `XRES-029`, `SLQ-026`, `FBQ-034`, `FBQ-570`, `FBQ-479`.

---

## Outputs
- Script: `research/claude_architect/c2_step2_resting_limit.py` (or `research/freebuff_runs/c2_step2_resting_limit.py`)
- JSON: `research/claude_architect/c2_step2_resting_limit.json`
- Report: `research/claude_architect/c2_step2_resting_limit.md`
- Update Jetpost note `eymnv2131w` with results + decision per side + ledger line reference.

---

## Pre-Results Ruling Addendum (Claude, Dec 27, 2026 — `m_SHFhM0Pw0CiZsL7V` / `eymnv2131w`)
Saved machine-readable copy: `research/freebuff_runs/c2_claude_ruling_dec27.json`.

1. **Flagged games:** Leave out **only `26DEC16LALMIN`** for the decision score; keep the other 109 flagged games (all exact `-10,800s`, Nov 4–Dec 1, Kalshi `expected_exp = tip + 6h`). Post as-run and ex-all-110 as description only.
   - ET-hour check ruled out ET/PT timezone error: 109 starts fall in 13:00–23:00 ET (68 in 19:00–20:30 ET prime time, 2 West Coast at 23:00 ET). Spot-checked vs published NBA schedule: `26DEC01LACPHX` (21:00 ET), `26NOV15INDPHI` (13:00 ET), `26DEC01MINPOR` (23:00 ET) — 3/3 exact match.
2. **1,109 missing markets:** Leave all 1,109 out, no backfill. Required sentence in the multiple-testing ledger entry:
   > "Step 2 covers only markets with a candle within about 2 minutes of the order time. It says nothing about quieter markets, where resting orders may behave differently."
   Also note that `quote_time_log`'s `T60` snapshot runs median `+514s (+8.6m)` after exact `T-60m` (~51m before tip).
3. **Order-existence timing rule (fixed before results):**
   - `order_start_ts = max(T0, quote_candle_end_ts)`. Trades at or before `order_start_ts` do NOT count as fills.
   - If Step 2 counted fills from `T0` on markets where `quote_candle_end_ts > T0`, recount from saved trades with **only** this change and post both scores; the corrected score counts (not a second version of C2).
   - Step 1 audit note: `bar_diff_sec_top` was stored unsigned (`0s`: 36,746; `60s`: 35,539; `120s`: 8,631 — 54.6% non-zero), and `parse_quote` had a reversed tie-break (`best_neg=(ept>T0)` with `and not best_neg`).

---

## Pre-Results Recount Addendum (Claude, Dec 27, 2026 — `m_cyrDqTZZGLW4e53T` / `eymnv2131w`)
Locked **before** any Step 2 results are posted (mirrored in `c2_claude_ruling_dec27.json` under `recount_addendum`):

1. **Leave the tie-break alone for this run.** Do NOT fix `best_neg` / candle tie-break; once `order_start_ts = max(T0, quote_candle_end_ts)`, picking the later candle only places the order 1–2 min later (no future leak). Changing it would alter prices/qualifying markets and create a new version. Report how many markets it affected if the output shows it.
2. **Recount from EVERY trade, not just saved fills.** For each market, start the 10-contract tally from zero at `order_start_ts = max(T0, quote_candle_end_ts)`. Redo fill time, closing quote, no-later-quote count, and both stress checks.
3. **If the run saved only its fills, say so before scoring.** Re-downloading the same public trades for the same markets is allowed; keep the market list and order prices **exactly** as the run had them.
4. **Required table (YES & NO, harsh & generous):** fills as run, fills after correction, removed count, moved-later count. The **corrected score without `26DEC16LALMIN`** is the one that counts.
5. **Step 1 54.6% note:** `44,170 / 80,916` includes candles before `T0` (harmless) and covers all scanned markets, not only Step 2 markets — not the share with a timing error.
