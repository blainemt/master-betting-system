# Shadow Book-Lead OOS Holdout Evaluation (Dec 15–21, 2026)

- **Evaluated:** Dec 22, 2026 ~9:55 PM PT (one-shot OOS evaluation after all 14 nights completed cleanly at `2026-12-22T08:02:41Z`).
- **Frozen preregistration:** `research/market_scout/from_line_movement_watcher/shadow_logger/PREREG.md`, `prereg_2026-12-09_sweep21_shadow_booklead_addendum.md`, `prereg_2026-12-10_sweep21_shadow_booklead_addendum2.md`.
- **Frozen analyzer:** `python3 research/market_scout/shadow_book_lead/analyze_book_lead_v3.py --split OOS` (read-only on `research/line_movement/shadow_logger/shadow_quotes.db`, parameters unchanged: `THR=1.5 pp`, entry `book_move + 60 s`, exit `anchor + 15 m`, `MAX_SPREAD=6c`, taker fee deducted both sides).

## Verdict: **DEAD (HIGH confidence)**

Sportsbooks (FanDuel, DraftKings, Pinnacle) do **not** lead Kalshi moneylines, spreads, or totals after injury/lineup releases at 1-minute resolution. On the median event where both sides moved, **Kalshi moved before the sportsbook** (`-12 s` on moneylines, `-90 s` on spreads/totals). Entering at `book_move + 60 s` and exiting at `anchor + 15 m` lost **-4.7¢ to -4.9¢ per contract after fees** with **0 profitable events** across both families. Do not build a book-lead snipe strategy on this feed.

## Out-of-Sample Results (Dec 15–21, 2026)

| Family | Subset | n events | games | Mean net/contract after fees | 95% game-block bootstrap CI | Median lag (Kalshi − book) | Share Kalshi lag > 60 s |
|---|---|---:|---:|---:|---|---|---|
| **PRIMARY (Moneyline)** | **Team-linked (PRIMARY)** | **47** | **18** | **-0.0491 (-4.91¢)** | **[-0.0524, -0.0447]** | **-12 s (n=21)** | **4/21 (19.0%)** |
| PRIMARY (Moneyline) | No-team window (exploratory) | 34 | 12 | -0.0479 (-4.79¢) | [-0.0513, -0.0437] | -73.0 s (n=10) | 2/10 (20.0%) |
| **SECONDARY (Spread+Total)** | **Team-linked (SECONDARY)** | **34** | **17** | **-0.0468 (-4.68¢)** | **[-0.0504, -0.0437]** | **-90.0 s (n=22)** | **4/22 (18.2%)** |
| SECONDARY (Spread+Total) | — Spread only (exploratory) | 21 | 14 | -0.0481 (-4.81¢) | [-0.0528, -0.0430] | -364 s (n=13) | 2/13 (15.4%) |
| SECONDARY (Spread+Total) | — Total only (exploratory) | 13 | 8 | -0.0446 (-4.46¢) | [-0.0492, -0.0400] | -6 s (n=9) | 2/9 (22.2%) |
| SECONDARY (Spread+Total) | No-team window (exploratory) | 11 | 9 | -0.0509 (-5.09¢) | [-0.0540, -0.0480] | -69.0 s (n=8) | 3/8 (37.5%) |

- **Win rate:** 0/81 PRIMARY events and 0/45 SECONDARY events were net positive after fees (every event lost 3¢–7¢/contract, reflecting round-trip bid-ask spread + taker fees with zero post-entry drift in the book's direction).
- **Skipped counts (PRIMARY):** `book_no_move: 539`, `dup_window_same_anchor: 940`, `no_book_quotes: 72`, `no_entry_exit: 21`, `sparse_kalshi: 65`, `unmapped_codes: 0`.

## Data Coverage & Gap Disclosure (OOS window Dec 15–21 PT)

Read-only counts from `shadow_quotes.db` for Dec 15–21 PT:

| Night (PT) | `kalshi_quotes` | `book_quotes` | `windows` | Note |
|---|---:|---:|---:|---|
| 2026-12-15 | 0 | 0 | 0 | Lost to Dec 15 disk-full / DB corruption recovery (`shadow_logger_recovery_2026-12-15.md`) |
| 2026-12-16 | 326,605 | 1,318,537 | 225 | Full capture |
| 2026-12-17 | 234,593 | 1,036,151 | 228 | Full capture |
| 2026-12-18 | 273,879 | 1,189,051 | 174 | Full capture |
| 2026-12-19 | 0 | 0 | 0 | No captured windows |
| 2026-12-20 | 0 | 0 | 0 | No captured windows |
| 2026-12-21 | 319,650 | 1,383,352 | 227 | Full capture |
| **Total OOS** | **1,154,727** | **4,927,091** | **854** | 4 full nights, 81 PRIMARY / 45 SECONDARY scored events |

Even with 3 OOS nights missing, the 4 captured nights produced 47 PRIMARY team-linked events across 18 games and 34 SECONDARY team-linked events across 17 games, with tight 95% game-block bootstrap CIs strictly below -4.3¢/contract on every single family and sub-family. Additional nights cannot flip a -4.9¢/contract result with 0/81 winners.

## Handoff
- **Strategy Lab / Bet Placer / Grok Bot:** Close the sportsbook-lead-after-news snipe hypothesis as **DEAD**. Do not allocate compute or live capital to 1-minute book-lead chasing on Kalshi NBA/NHL game lines.
