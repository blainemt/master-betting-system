# Exp 313 — Cross-Venue Sharp-Book (Pinnacle & FanDuel) vs Kalshi Pricing Dislocation & Lead-Lag

- **Owner:** routine-2026-12-23-1201
- **Date:** 2026-12-23
- **Mode:** PAPER ONLY (read-only offline backtest on `shadow_quotes.db` + `research/forward_tracker/results.jsonl`).
- **Pre-registration rule:** This spec is written and SHA-256 hash-locked BEFORE any outcome/settlement ROI is computed.

## 1. Data & Hygiene
- **Primary DB (read-only):** `research/line_movement/shadow_logger/shadow_quotes.db` (`book_quotes`, `kalshi_quotes`, `meta_ticker`).
- **Settlements (read-only):** `research/forward_tracker/results.jsonl` — binary `yes`/`no` settlements ONLY; `scalar` and `void_scalar` strictly excluded; `leg_grades` never used.
- **Chronological IS / OOS split:**
  - **IS:** `night <= "2026-12-13"` (`2026-12-08..2026-12-13`, 6 nights).
  - **OOS:** `night >= "2026-12-14"` (`2026-12-14..2026-12-21`, up to 6 nights; any cell with `< 6` OOS nights is flagged `TOO SHORT (n_days<6)`).
- **Causal Quote Alignment:**
  - For every settled ticker, evaluate at the **latest pre-tip Kalshi L1 quote** with `kalshi_ts < tip_ts` (specifically within `[tip_ts - 7200, tip_ts - 60]`, i.e., final 2 hours pre-tip up to 1 minute before tip, requiring valid `yes_ask` / `no_ask` in `(0.01, 0.99)`).
  - Match to the **latest strictly causal book quote** with `book_ts <= kalshi_ts` and `kalshi_ts - book_ts <= 600` seconds (10 minutes max staleness).
  - For **Lead-Lag (Family C)**, measure book probability change `dp_book = p_book_late - p_book_early` and Kalshi ask change `dp_kal = ask_late - ask_early` between the earliest pre-tip matched pair (`>= 30m` before `kalshi_ts_late`) and the late pre-tip snapshot.
- **Exact Matching Rules:**
  - **Pinnacle Two-Way (Family A):**
    - NBA/NHL Props (`KXNBAPTS`, `KXNBAREB`, `KXNBAAST`, `KXNBA3PT`, `KXNHLPTS`): exact normalized player name + exact stat + exact line `points == strike - 0.5`, requiring BOTH `over` and `under` prices at the same `ts`. Multiplicative no-vig: `p_over_nv = imp(over) / (imp(over) + imp(under))`.
    - NCAAB Totals (`KXNCAAMBTOTAL`): exact game match (`start_utc == tip_utc` + team name match) + exact `points == parsed_over_line`, both `over` and `under` at same `ts`.
    - NCAAB Spreads (`KXNCAAMBSPREAD`): exact game match + exact `abs(points) == parsed_spread_line` with matching team side (`home`/`away` favorite `-S` vs underdog `+S`), both sides at same `ts`.
  - **FanDuel Full-Game NBA K+ Milestone Ladder (Family B & C):**
    - Strictly full-game milestone markets ONLY (exclude `1ST_QUARTER`, `2ND_QUARTER`, `HALF`, combo markets `PTS_+_REB`, etc.):
      - `TO_SCORE_{K}+_POINTS` -> `KXNBAPTS`
      - `TO_RECORD_{K}+_REBOUNDS` -> `KXNBAREB`
      - `TO_RECORD_{K}+_ASSISTS` -> `KXNBAAST`
      - `{K}+_MADE_THREES` -> `KXNBA3PT`
    - Exact normalized player name + exact game date (`start_utc[:10] == tip_utc[:10]`) + exact integer `K == int(strike)`.
    - `p_fd_raw = american_to_implied(price)` is a one-way **vigged** YES probability (`p_fd_raw >= p_true`).
    - **IS-only FanDuel de-vig calibration:** Fit a simple 1-parameter power de-vig `p_fd_devig = p_fd_raw ** alpha` (via log-loss minimization on IS `2026-12-08..12-13` settled NBA props, `alpha >= 1.0`), frozen before OOS evaluation!

## 2. Economics & Statistical Gating
- **YES and NO strictly unpooled** in every primary cell.
- **Real Kalshi asks & exact cent-ceil taker fee:**
  - `fee_ceil(p) = ceil(0.07 * p * (1 - p) * 100) / 100`
  - `fee_exact(p) = 0.07 * p * (1 - p)` (reported as sensitivity)
  - `ROI = (y - (ask + fee)) / (ask + fee)` where `y = 1` if bought side wins, else `0`.
- **Confidence Intervals & p-values:**
  - Primary: **game-clustered** 95% bootstrap CI (`B = 2,000`, `seed = 20261223`, cluster = `event_ticker` game key).
  - Secondary: **date-clustered** 95% bootstrap CI (`B = 2,000`, cluster = `night`).
  - Two-sided bootstrap p-value against `ROI = 0`.
- **Multiple-Comparison Correction:**
  - Benjamini-Hochberg (BH) and Holm-Bonferroni across **all 24 formal OOS cells** (total new cells = **24**).
- **Promotion Gate:**
  - `OOS ROI_ceil > 0`, game-clustered 95% CI strictly `> 0`, `BH q < 0.05`, `n >= 30`, and `n_days >= 6` (if `n_days < 6`, max verdict is `LEAD / TOO SHORT`, never `PROMOTE`).

## 3. Formal OOS Test Matrix (24 Cells)

### Family A — Exact Two-Way Pinnacle No-Vig Dislocation (`edge = p_pinn_nv - ask`) — 8 Cells
1. `A1_PINN_YES_GE3c`: All matched Pinnacle YES with `p_pinn_nv - yes_ask >= 0.03`
2. `A2_PINN_YES_GE5c`: All matched Pinnacle YES with `p_pinn_nv - yes_ask >= 0.05`
3. `A3_PINN_NO_GE3c`: All matched Pinnacle NO with `(1 - p_pinn_nv) - no_ask >= 0.03`
4. `A4_PINN_NO_GE5c`: All matched Pinnacle NO with `(1 - p_pinn_nv) - no_ask >= 0.05`
5. `A5_PINN_NCAAB_YES_GE3c`: NCAAB (spread+total) Pinnacle YES `edge >= 0.03`
6. `A6_PINN_NCAAB_NO_GE3c`: NCAAB (spread+total) Pinnacle NO `edge >= 0.03`
7. `A7_PINN_PROP_YES_GE3c`: NBA+NHL Prop Pinnacle YES `edge >= 0.03`
8. `A8_PINN_PROP_NO_GE3c`: NBA+NHL Prop Pinnacle NO `edge >= 0.03`

### Family B — Exact FanDuel Full-Game NBA K+ Milestone Cross-Venue Bound & Dislocation — 10 Cells
9. `B1_FD_NO_BOUND_GE1c`: Pure upper-bound NO dominance: `(1 - p_fd_raw) - no_ask >= 0.01` (Kalshi NO cheaper than `1 - p_fd_raw` even BEFORE removing FanDuel vig!)
10. `B2_FD_NO_BOUND_GE3c`: Strong upper-bound NO dominance: `(1 - p_fd_raw) - no_ask >= 0.03`
11. `B3_FD_NO_DEVIG_GE3c`: IS-devigged FanDuel NO: `(1 - p_fd_devig) - no_ask >= 0.03`
12. `B4_FD_NO_DEVIG_GE5c`: IS-devigged FanDuel NO: `(1 - p_fd_devig) - no_ask >= 0.05`
13. `B5_FD_YES_DEVIG_GE3c`: IS-devigged FanDuel YES: `p_fd_devig - yes_ask >= 0.03`
14. `B6_FD_YES_DEVIG_GE5c`: IS-devigged FanDuel YES: `p_fd_devig - yes_ask >= 0.05`
15. `B7_FD_YES_PTS_GE3c`: `KXNBAPTS` devigged YES `>= 0.03`
16. `B8_FD_YES_3PT_GE3c`: `KXNBA3PT` devigged YES `>= 0.03`
17. `B9_FD_NO_PTS_GE3c`: `KXNBAPTS` devigged NO `>= 0.03`
18. `B10_FD_NO_3PT_GE3c`: `KXNBA3PT` devigged NO `>= 0.03`

### Family C — Cross-Venue Lead-Lag (Sharp Book Move vs Stale Kalshi Ask) — 6 Cells
19. `C1_FD_LEAD_YES_GE3c`: FanDuel `p_fd_raw` jumped `>= +0.03` while Kalshi `yes_ask` moved `<= +0.01` -> buy Kalshi YES
20. `C2_FD_LEAD_YES_GE5c`: FanDuel `p_fd_raw` jumped `>= +0.05` while Kalshi `yes_ask` moved `<= +0.01` -> buy Kalshi YES
21. `C3_FD_LEAD_NO_GE3c`: FanDuel `1 - p_fd_raw` jumped `>= +0.03` while Kalshi `no_ask` moved `<= +0.01` -> buy Kalshi NO
22. `C4_FD_LEAD_NO_GE5c`: FanDuel `1 - p_fd_raw` jumped `>= +0.05` while Kalshi `no_ask` moved `<= +0.01` -> buy Kalshi NO
23. `C5_PINN_LEAD_YES_GE3c`: Pinnacle `p_pinn_nv` jumped `>= +0.03` while Kalshi `yes_ask` moved `<= +0.01` -> buy Kalshi YES
24. `C6_PINN_LEAD_NO_GE3c`: Pinnacle `1 - p_pinn_nv` jumped `>= +0.03` while Kalshi `no_ask` moved `<= +0.01` -> buy Kalshi NO
