# 00_FBQ-C2_STEP2_NOV04_DEC26_RESTING_LIMIT
done_file: c2_step2_resting_limit.md

PRIORITY: CoS-065 / Front-of-queue Step 2 execution authorized by Claude ruling m_BRvl4H1bQwQ0gQ1R after Step 1 cleared ALL stop gates (STOP=NO: 9,350 strict interior side fills, 359 games, 50 dates, trade-level prices confirmed, $0 maker fee confirmed).

## Hard Guardrails (NON-NEGOTIABLE)
- **Research only:** NO live orders, NO logger applied, NO Protected-leg changes, NO live model code edits.
- **No protected DBs:** Do NOT open `master.db`, `pm.db`, `snapshots.db`, `-wal/-shm`, or `:8787`.
- **No settlements / no results:** Immediately drop `result`, `settlement_value`, `settlement_ts`, `expiration_value` in memory before persisting any file. Use ONLY pregame prices/trades/quotes.
- **Dec 27+ strictly CLOSED:** Only ET slate dates `2026-11-04` through `2026-12-26` inclusive. Do NOT read any market, candle, trade, or schedule row from `2026-12-27` onward.
- **Regular NBA player props ONLY:** `KXNBAPTS`, `KXNBAREB`, `KXNBAAST`, `KXNBA3PT`, `KXNBASTL`, `KXNBABLK`, `KXNBAPRA`, `KXNBAPR`, `KXNBAPA`, `KXNBARA`. NO `*PROT`, NO combos/MVE.
- **No GH-014 pregame rerun.**
- **No second version:** If a side (YES or NO) is **Killed** or **Parked**, do NOT retry it on Nov 4–Dec 26 with a different offset, order time, spread range, or cancel rule.

## Reuse Verified Step 1 Helpers
Reuse the public-API rate-limiter, cutoff handling (`market_settled_ts=2026-11-14T00:00:00Z`, `trades_created_ts=2026-11-14T00:00:00Z`), `_fp`/`_dollars` vs plain schema parsing, and ESPN scheduled tip fetcher from `/workspace/master-betting/research/freebuff_runs/c2_step1_nov04_dec26_counts_spec.py`.
**Important consistency note:** Use **1-min candle two-sided quote at T-60m on EVERY date including Dec 3–26** (do NOT mix `quote_time_log` snapshots with candles for the primary run), and use a consistent scheduled start-time rule throughout (ESPN tip; explicitly flag `26DEC16LALMIN` where discovery was 1,020s earlier than ESPN as a minor sensitivity check only).

## Frozen Step 2 Spec (Pre-Registered Before Any Price-Outcome Look)
- **Question:** After our resting limit order fills, is the market's last two-sided pregame midpoint better or worse than what we paid?
- **Order:**
  - **10 contracts** resting at the bid, placed **60 minutes before scheduled start (T-60m)**, never moved or cancelled early, expires at scheduled start.
  - **YES:** limit price = `yes_bid_0` (1-min candle two-sided quote at T-60m, closest bar within ±120s).
  - **NO:** mirror image, limit price = `100¢ - yes_ask_0`.
  - Starting spread filter: **2¢ to 10¢ inclusive** (`0 < yes_bid_0 < yes_ask_0 < 100¢`).
- **Fills (public trades API — `/trade-api/v2/markets/trades` & `/trade-api/v2/historical/trades`, fully paginated):**
  - Include ONLY trades strictly after order placement (T-60m) and strictly before scheduled start.
  - **Exclude block trades** (`is_block_trade == true` dropped). Report count of block trades dropped.
  - **Harsh fill:** cumulative **>= 10 contracts** traded **strictly through** our price (`yes_price < yes_bid_0` for YES; `yes_price > yes_ask_0` for NO).
  - **Generous fill:** cumulative **>= 10 contracts** traded **at or through** our price (`yes_price <= yes_bid_0` for YES; `yes_price >= yes_ask_0` for NO), as if first in the queue.
  - Record exact fill timestamp (first trade timestamp where cumulative eligible volume reaches >= 10 contracts).
  - Report any tickers where trade pagination hit a cap.
- **Score (in cents, for the side held):**
  - `score_cents = closing_mid_side - entry_price_side - maker_fee_cents`
  - `closing_mid_side` = last two-sided quote midpoint (`(bid + ask) / 2` for YES; `100 - (bid + ask) / 2` for NO) from 1-min candles strictly **after the fill** and strictly **before scheduled start**.
  - **Primary maker fee:** `$0` (`0.0¢`, verified live `fee_type="quadratic"`, `fee_multiplier=1`, 0 historical fee changes on all regular NBA prop series).
  - **Stress check 1 (maker fee):** `0.0175 * P * (1 - P)` (report both unrounded and cent-rounded).
  - **Stress check 2 (no quote after fill):** NEVER drop silently (market can go quiet on injury news). Report exact count of filled markets (and PSGs) with no two-sided quote after fill before start, and rerun scoring those as a **total loss** (`-entry_price_side`).
- **Weighting & standard errors:**
  - **Primary unit:** One player-stat-game (`game_key, series, player`) counts once (average across strikes within the same PSG if multiple strikes fill).
  - Report strike-level (market-level) sensitivity separately.
  - Cluster standard errors by **game** and by **date** separately; **use the larger SE** for `t`-stat.
- **YES and NO judged separately.**

## Decision Table (Per Side Independently)
| Result | Decision |
|---|---|
| Fewer than 1,000 harsh fills (report both PSG and market counts; gate uses primary PSG unit, explicitly flag if market vs PSG differs) | **Too small to say** |
| Generous case mean `<= 0` | **Killed** (even first in queue doesn't pay) |
| Harsh case mean `> 0` with `t >= 3.0` AND stays `> 0` in BOTH stress checks (0.0175 fee & no-quote=total-loss) | **Write forward test on new games** (no live orders) |
| Anything else | **Parked** (history can't show queue position) |

## Required Descriptive Splits (Description ONLY — Cannot Rescue a Failed Side)
- **PTS+REB** (`KXNBAPTS`, `KXNBAREB`) side-by-side with **AST+3PT** (`KXNBAAST`, `KXNBA3PT`) and remaining regular series (`KXNBASTL`, `KXNBABLK`, `KXNBAPRA`).
- Spread bucket: `2¢`, `3–4¢`, `5–10¢`.
- Entry price bucket: `<20¢`, `20–40¢`, `40–60¢`, `60–80¢`, `>80¢`.
- Date regime: `Nov 4–13` (historical), `Nov 14–Dec 2` (live pre-log), `Dec 3–26` (`quote_time_log` era).
- Explicit caveat: these dates were studied before — history can **kill** C2, never confirm it.

## Required Multiple-Testing Ledger Entry
Append to `/workspace/master-betting/research/freebuff_runs/experiment_log.jsonl` (append-only, never truncate/overwrite existing lines) **one logical ledger entry with two tests (YES, NO)**, citing:
- Earlier related test: `GH-014` (`gh014_kalshi_maker_fill_hazard.py`, pooled pregame+in-game `KXNBAPTS`/`KXNBAREB`/`KXNBA1H` at $0 maker fee + game-winner series at 0.0175; naive `through|d1c` prop subgroup: F1 `-4.70%`, F2 `-6.71%`; `touch|d1c`: F1 `-2.49%`, F2 `-4.86%`; overlapping dates through Dec 17, 2026).
- Related quote-crossing sim: `GH-023` / `FBQ-450` (1,260 fills, `-2.13 pp` adverse selection, `-0.97%` ROI at bid).
- Also related: `XRES-029`, `SLQ-026`, `FBQ-034`, `FBQ-570`, `FBQ-479`.

## Outputs
1. `/workspace/master-betting/research/freebuff_runs/c2_step2_resting_limit.py`
2. `/workspace/master-betting/research/freebuff_runs/c2_step2_resting_limit.json`
3. `/workspace/master-betting/research/freebuff_runs/c2_step2_resting_limit.md` (MUST be written last so `done_file` fires only after completion)
4. Copy all three (`.py`, `.json`, `.md`) to `/workspace/master-betting/research/claude_architect/`.
5. Verify script contains zero references to protected DBs, settlement values, or Dec 27+ rows before finishing.
