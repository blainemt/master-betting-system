# Exp 312 — Hash-Locked Pre-Registration Spec
**Title:** Kalshi L1 Orderbook Microstructure: Depth Imbalance (OBI), Passive Maker-vs-Taker Execution Asymmetry (Adverse-Selection Audit), and Pre-Tip Spread Compression
**Owner:** routine-2026-12-23-0954
**Date:** 2026-12-23 PT
**Mode:** PAPER ONLY, read-only offline backtest on `shadow_quotes.db` + `forward_tracker/results.jsonl`.

## Data & Sample Construction
- Universe: All tickers in `research/line_movement/shadow_logger/shadow_quotes.db` (`meta_ticker`) with binary `yes`/`no` Kalshi settlement in `research/forward_tracker/results.jsonl` (`scalar` and `void_scalar` excluded).
- Chronological Split:
  - **IS (Exploration):** nights `2026-12-08` .. `2026-12-13` (6 nights).
  - **OOS (Locked Holdout):** nights `2026-12-14` .. `2026-12-21` (6 nights).
- No YES/NO pooling: YES and NO arms are evaluated in strictly separate cells; no cell ever pools YES and NO of the same ticker/rung.
- Entry snapshot (`T_entry`): Closest pre-tip quote to `tip_ts - 3600s` (60m pre-tip) within `[900s, 10800s]` (15m..180m pre-tip) having `0.15 <= side_ask <= 0.90`, `yes_bid > 0`, `yes_ask > yes_bid`, `yes_bid_size + yes_ask_size > 0`.
- Fees (Kalshi exact & cent-ceil):
  - Taker: `fee_taker_exact = 0.07 * p * (1 - p)`, `fee_taker_ceil = ceil(fee_taker_exact * 100) / 100`.
  - Maker: `fee_maker_exact = 0.0175 * p * (1 - p)`, `fee_maker_ceil = ceil(fee_maker_exact * 100) / 100`.
  - Return per contract: `roi = (y - p - fee) / (p + fee)` (primary metric: cent-ceil fee-adjusted ROI).

## Formal OOS Hypothesis Family (BH & Holm corrected across all formal OOS cells)
### Family 1 — Orderbook Depth Imbalance (OBI)
- `OBI_YES = (yes_bid_size - yes_ask_size) / (yes_bid_size + yes_ask_size)`; `OBI_NO = -OBI_YES`.
- Cells (YES and NO separately; 8 formal OOS cells):
  1. `H1_YES_OBI_HIGH`: YES `OBI_YES >= +0.50` absolute taker ceil ROI vs 0.
  2. `H1_YES_OBI_DIFF`: YES `OBI_YES >= +0.50` minus `OBI_YES <= -0.50` (matched on `series + 5c ask bin` diff in `y - ask`).
  3. `H1_NO_OBI_HIGH`: NO `OBI_NO >= +0.50` absolute taker ceil ROI vs 0.
  4. `H1_NO_OBI_DIFF`: NO `OBI_NO >= +0.50` minus `OBI_NO <= -0.50` (matched on `series + 5c ask bin` diff in `y - ask`).
  5. `H1_YES_OBI_HIGH_NCAAB`: NCAAB lines YES `OBI_YES >= +0.50` taker ceil ROI vs 0.
  6. `H1_YES_OBI_HIGH_NBA`: NBA props YES `OBI_YES >= +0.50` taker ceil ROI vs 0.
  7. `H1_NO_OBI_HIGH_NCAAB`: NCAAB lines NO `OBI_NO >= +0.50` taker ceil ROI vs 0.
  8. `H1_NO_OBI_HIGH_NBA`: NBA props NO `OBI_NO >= +0.50` taker ceil ROI vs 0.

### Family 2 — Passive Maker-vs-Taker Execution Asymmetry & Adverse-Selection Audit
- Universe: Tickers with `T_entry` in `[1800s, 10800s]` (30m..180m pre-tip) and `spread = yes_ask - yes_bid >= 0.02`.
- Passive Maker Limit Rules:
  - `M_BID1`: post buy at `side_bid + 0.01` (strictly `< side_ask`).
  - `M_MID`: post buy at `floor((side_bid + side_ask)/2 * 100)/100` (strictly `< side_ask`, `>= side_bid`).
- Conservative Fill Rule (subsequent pre-tip snapshots `t_entry < t <= tip_ts - 60`):
  - For YES buy at `limit_p`: FILLED iff `yes_ask <= limit_p` OR (`last_price < limit_p` AND `volume > vol_entry`).
  - For NO buy at `limit_p` (equivalent to YES sell at `1 - limit_p`): FILLED iff `(1 - yes_bid) <= limit_p` (i.e. `yes_bid >= 1 - limit_p`) OR (`last_price > 1 - limit_p` AND `volume > vol_entry`).
  - Strict trade-through sensitivity: `yes_ask < limit_p` (YES) / `yes_bid > 1 - limit_p` (NO).
- Cells (YES and NO separately; 12 formal OOS cells):
  9. `H2_YES_MBID1_ROI`: YES M_BID1 filled maker ceil ROI vs 0.
  10. `H2_YES_MBID1_VS_TAKER`: YES M_BID1 filled maker ceil ROI minus all-entry taker ceil ROI.
  11. `H2_YES_MBID1_ADVSEL`: YES M_BID1 adverse selection `(hit - ask_entry)_filled - (hit - ask_entry)_unfilled`.
  12. `H2_YES_MMID_ROI`: YES M_MID filled maker ceil ROI vs 0.
  13. `H2_NO_MBID1_ROI`: NO M_BID1 filled maker ceil ROI vs 0.
  14. `H2_NO_MBID1_VS_TAKER`: NO M_BID1 filled maker ceil ROI minus all-entry taker ceil ROI.
  15. `H2_NO_MBID1_ADVSEL`: NO M_BID1 adverse selection `(hit - ask_entry)_filled - (hit - ask_entry)_unfilled`.
  16. `H2_NO_MMID_ROI`: NO M_MID filled maker ceil ROI vs 0.
  17. `H2_YES_MBID1_WIDE3C`: YES M_BID1 (`spread >= 3c`) filled maker ceil ROI vs 0.
  18. `H2_NO_MBID1_WIDE3C`: NO M_BID1 (`spread >= 3c`) filled maker ceil ROI vs 0.
  19. `H2_YES_MBID1_NCAAB`: NCAAB lines YES M_BID1 filled maker ceil ROI vs 0.
  20. `H2_YES_MBID1_NBA`: NBA props YES M_BID1 filled maker ceil ROI vs 0.

### Family 3 — Pre-Tip Spread Compression / Entry Timing
- Universe: Tickers with both an early quote (`lead >= 5400s`, 90m+ pre-tip) and a late quote (`60s <= lead <= 900s`, 1m..15m pre-tip).
- Cells (4 formal OOS cells):
  21. `H3_YES_LATE_MINUS_EARLY`: Paired diff `ROI_taker_ceil(late) - ROI_taker_ceil(early)` on YES.
  22. `H3_NO_LATE_MINUS_EARLY`: Paired diff `ROI_taker_ceil(late) - ROI_taker_ceil(early)` on NO.
  23. `H3_YES_LATE_ROI`: YES late-entry (`<=15m`) taker ceil ROI vs 0.
  24. `H3_NO_LATE_ROI`: NO late-entry (`<=15m`) taker ceil ROI vs 0.

## Promotion / Kill Gates
- Total formal OOS cells = **24** (added to `m`).
- Bootstrap: 2,000 resamples clustered by `event_ticker` (game-level, primary) AND by `night` (date-level, reported alongside).
- Promotion requires: OOS `n >= 100`, `>= 6` OOS nights, positive fee-adjusted ROI, game-clustered 95% CI strictly `> 0`, AND BH `q < 0.05` (Holm reported alongside).
- Any IS lead with positive ROI and `p < 0.05` triggers an automatic sensitivity spec curve (V-308a).
