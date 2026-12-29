# Exp 317 Spec — IDEA-380 + V-380a + V-381a: Soft-Book vs Exchange Reverse-Arb Veto + Early-Entry Rollover Filter

**Owner:** Strategy Lab (claimed Exp 317)  
**Date:** 2026-12-23  
**Mode:** PAPER ONLY, strict read-only offline backtest on shadow_quotes.db?mode=ro + forward_tracker/results.jsonl + quote_time_log/log/snap_*.parquet. Zero live orders, zero live DB touches.

## Part 1 — IDEA-380: FanDuel vs Kalshi Reverse-Arb NO Fade & YES Veto
- Exact Exp 313 causal matching on shadow_quotes.db?mode=ro + results.jsonl (book_ts <= kalshi_ts, staleness <= 600s, IS <= 2026-12-13, OOS >= 2026-12-14, scalar/void_scalar excluded, IS-only 1-param power de-vig p_fd_devig = p_fd_raw ** alpha).
- Formal OOS cells (B=2,000 game-clustered & date-clustered 95% CIs, BH + Holm across full 16-cell family):
  - R01: FanDuel all NBA props, p_fd_devig - kalshi_yes_ask >= +3c -> Buy Kalshi NO Taker
  - R02: FanDuel all NBA props, p_fd_devig - kalshi_yes_ask >= +5c -> Buy Kalshi NO Taker
  - R03: FanDuel KXNBAPTS, p_fd_devig - kalshi_yes_ask >= +3c -> Buy Kalshi NO Taker
  - R04: FanDuel KXNBAPTS, p_fd_devig - kalshi_yes_ask >= +5c -> Buy Kalshi NO Taker
  - R05: FanDuel all NBA props, >= +3c (entry lead>=30m, spread>=2c) -> Passive NO Maker (no_bid+1c, filled)
  - R06: FanDuel KXNBAPTS, >= +3c (entry lead>=30m, spread>=2c) -> Passive NO Maker (no_bid+1c, filled)
  - R07: YES Veto diff (flagged >= +3c vs unflagged < +3c), FanDuel all NBA props, all asks (YES Taker)
  - R08: YES Veto diff (flagged >= +3c vs unflagged < +3c), FanDuel all NBA props, yes_ask >= 0.80 (YES Taker)
  - R09: YES Veto diff (flagged >= +3c vs unflagged < +3c), FanDuel KXNBAPTS, all asks (YES Taker)
  - R10: YES Veto diff (flagged >= +3c vs unflagged < +3c), FanDuel KXNBAPTS, yes_ask >= 0.80 (YES Taker)

## Part 2 — V-380a: DraftKings / BetMGM Inventory & Reverse-Divergence Check
- Inventory of book_quotes in shadow_quotes.db: fanduel, pinnacle, draftkings (343,900 rows: NBA/NHL game lines spread/total/ml ONLY — 0 one-way milestone/player-prop ladders), fanduel_fc, BetMGM = 0 rows.
- Formal OOS cells on matched DraftKings NBA/NHL game lines (2-way devigged p_dk_devig - kalshi_yes_ask >= +3c):
  - R11: DraftKings NBA/NHL game lines, >= +3c -> Buy Kalshi NO Taker
  - R12: DraftKings NBA/NHL game lines, YES Veto diff (flagged >= +3c vs unflagged < +3c, YES Taker)

## Part 3 — V-381a: Pair Exp 309 2-Wave Same-Night Maker Rollover with Exp 312 H3 Early-Entry (>=90m) Non-Widened-Spread Filter (delta_spread <= 0c)
- Dataset: Dec 3–22, 2026 settled NBA & NHL legs in research/model_continuous/quote_time_log/log/snap_*.parquet (exact Exp 309 universe, scalar/void excluded, spread <= 8c).
- Filter H3: ticker-side has a pregame quote at minutes_to_tip >= 90 AND delta_spread = (late_spread - early_spread) <= 0c (spread did not widen from >=90m to close).
- Formal cells (date-clustered 95% CIs, B=2,000):
  - R13: 2-wave same-night maker rollover (50–92c all, 100% fill exact maker ROI) — H3-filtered vs unfiltered baseline diff
  - R14: 2-wave same-night maker rollover (80–92c band, 100% fill exact maker ROI) — H3-filtered vs unfiltered baseline diff
  - R15: 2-wave same-night maker rollover (50–92c all, H3-filtered, 100% fill exact maker ROI) vs 0
  - R16: 2-wave same-night maker rollover (80–92c band, H3-filtered, 100% fill exact maker ROI) vs 0
