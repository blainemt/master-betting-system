# PREREG — MR-90 / CoS-106: independent check of the FBQ-769 NFL key-number fix

Committed BEFORE any scoring in this directory. Written 2026-12-26 evening PT by Model Researcher.

## Question
FBQ-769 (`research/freebuff_runs/fbq769_prob_skellam_key_number_margin_regimes.md`) labels NFL key-number H1 a DEPLOYABLE FIX (KEY_GAUSS). Ship or reject.

## Already seen before this prereg (disclosed)
- The FBQ-769 report tables: F1/F2 KEY_GAUSS beats B1_MARKET_GAUSS on synthetic alt-line grids (dBrier -0.00498 / -0.00620); F3 KEY_GAUSS Brier 0.2291 vs Kalshi mid 0.1545; F3 ROI -2.06%; CFB dBrier -0.00021 (CI spans 0).
- Code read: `load_nfl_games` sets `home_margin_anchor = -spread_line`. In `data/raw/nfl_games.csv` (nflverse) spread_line correlates -0.948 with home_moneyline and +0.477 with home margin, i.e. positive spread_line = home favored, so the anchor sign looks inverted. Not yet scored.
- The NO_MODEL_P ticket audit (separate item) was run before this prereg; it does not score FBQ-769.

## Data
- NFL REG games 2023, 2024, 2025 from `data/raw/nfl_games.csv`, scored games with spread_line and total_line, Nov 28-29 excluded (same as FBQ-769).
- Real Kalshi NFL spread quotes: the quote_time_log parquet panel, series KXNFLSPREAD, same filters as FBQ-769 `load_nfl_f3_quotes` (pregame, ask_valid, 5-240 min to tip, nearest 30 min, spread <= 0.05, settled through Dec 25 2026).

## Checks (fixed in advance)
1. Anchor sign: residual SD of home_margin - spread_line vs home_margin + spread_line on 2023-2025. Sign bug confirmed if SD(margin - spread_line) < SD(margin + spread_line) and the FBQ-769 fitted bias is large (|bias| > 3).
2. Reproduce FBQ-769 NFL F1 (train 2023 -> test 2024) and F2 (train 2023-24 -> test 2025) alt-line Brier for B1_MARKET_GAUSS and KEY_GAUSS as coded (anchor = -spread_line).
3. Sign-corrected rerun: same folds, same models, anchor = +spread_line. Report KEY_GAUSS vs corrected B1_MARKET_GAUSS.
4. Real-price test: on the KXNFLSPREAD F3 quotes, Brier and log-loss of (a) Kalshi mid, (b) FBQ-769 KEY_GAUSS as coded, (c) sign-corrected B1_MARKET_GAUSS, (d) sign-corrected KEY_GAUSS (theta fit on 2023-2025 REG only). Also fee-adjusted taker ROI at the ask.
5. Clustered bootstrap B=2000 by game (gid) and by date, seed 20261226, percentile 95% CI.

## Decision rule (fixed in advance)
SHIP only if ALL hold:
- KEY_GAUSS (sign-corrected if the sign bug is confirmed) beats the sign-corrected market-Gaussian baseline on Brier in BOTH F1 and F2 with gid-clustered 95% CI upper < 0;
- AND on real Kalshi F3 quotes it beats the Kalshi mid on Brier with gid-clustered 95% CI upper < 0;
- AND CFB does not contradict it.
Otherwise REJECT for live/shadow wiring. A model that beats only a broken or synthetic baseline and loses to the Kalshi mid is not an out-of-sample winner against real Kalshi prices.
No live wiring, no gate changes, no bets.
