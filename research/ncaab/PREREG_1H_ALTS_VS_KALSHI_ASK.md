# PREREG: First-Half (1H) Markets & Alt Lines vs Real Kalshi Asks

Frozen: **2026-12-22 ~9:57 PM PT** (America/Los_Angeles), **before** inspecting any 1H outcomes, Brier scores, asks, or returns.
Paper only. No bets. No live-DB or live-recorder changes. Read-only on `data/cbb/` and `research/ncaab/capture/`. Writes only under `research/ncaab/h1_look/`.

## Context & sample (metadata only, inspected prior to freeze)

From `research/ncaab/capture/settled_last_pretip.parquet` joined to `data/cbb/games.parquet` and latest pre-tip forecast snapshots (`research/ncaab/capture/forecasts/forecast_*.parquet`, `forecast_created_at < start_utc`):

| Series | All settled (games / PT days) | Fresh `lag_min <= 60` + pre-tip forecast (games / PT days) | Clean PT dates |
|---|---:|---:|---|
| `KXNCAAMB1H` (3-way: home / away / TIE) | 1,302 (434 / 22) | 1,086 (362 / 18) | Dec 1–13, 16–18, 21–22 |
| `KXNCAAMB1HSPREAD` (1H spread alt ladder) | 2,795 (215 / 18) | 2,470 (190 / 17) | Dec 1–13, 16, 18, 21–22 |
| `KXNCAAMB1HTOTAL` (1H total alt ladder) | 2,795 (215 / 18) | 2,470 (190 / 17) | Dec 1–13, 16, 18, 21–22 |

All three series clear the 14-PT-date threshold on fresh (`lag_min <= 60`) pre-tip Kalshi asks.
`KXNCAAMBTEAMTOTAL` currently has 13 PT days (89 games) and is NOT scored in this prereg.

## Primary official baseline (already frozen in `data/cbb/production_calibration.json`)

Training seasons 2024–2026 (`n = 18,835`), zero 2027 data:
- `mean_h1_margin = -0.106079 + 0.800882 * raw_margin`, `sd_h1_margin` = 10.692 (early) / 9.355 (regular)
- `mean_h1_total = -1.286513 + 0.484582 * raw_total`, `sd_h1_total` = 11.465 (early) / 10.058 (regular)
- `KXNCAAMB1H` 3-way probabilities read directly from the pre-tip snapshot: `p_home_h1_win`, `p_away_h1_win`, `p_h1_tie` (ties allowed in 1H!).
- `KXNCAAMB1HSPREAD` probability: `gt_probability(side * mean_h1_margin, sd_h1_margin, strike, no_ties=False)` where `side = +1` for home team ticker and `-1` for away team ticker.
- `KXNCAAMB1HTOTAL` probability: `gt_probability(mean_h1_total, sd_h1_total, strike, no_ties=False)`.

## Hypotheses

1. **H0 (Baseline model vs real Kalshi yes ask)** on `1H`, `1HSPREAD`, `1HTOTAL`:
   - Test official pre-tip model vs `ya` (real Kalshi yes ask) on all fresh contracts and, for `1HSPREAD`/`1HTOTAL`, on the **alt subset** `|strike - game_median_strike| >= 2.0` pts.
   - Expectation: consistent with full-game results, the official model likely loses to the ask on all three markets, with `1HTOTAL` closest.

2. **H1 (`coaching_pace` on `1HTOTAL`) — primary factor look**:
   - Reuse the exact leak-free `coaching_pace` feature from `research/ncaab/coaching_pace_look/factor_frame_ext.parquet` (last-5 prior boxed games, home mean tempo + away mean tempo, >=2 prior per side).
   - Fit ONE isolated OLS strictly on seasons 2024–2026 finals with non-null `home_h1`, `away_h1`, `raw_total`, `coaching_pace`:
     `actual_h1_total = a + b * raw_total + c * coaching_pace`
   - OOS on 2027 fresh `KXNCAAMB1HTOTAL`: `adj_mean_h1_total = a + b * fc_raw_total + c * coaching_pace`; residual SD kept equal to official `sd_h1_total` (not refit).
   - **Declared sign:** `c > 0` (faster combined prior tempo -> higher 1H total -> higher P(over)).
   - Score vs `ya` (primary), vs official 1H model (`d_brier_off`, `d_ll_off`), on the alt subset `|strike - median| >= 2.0`, and as a vs-actuals slope of `coaching_pace` on `actual_h1_total - mean_h1_total`.

3. **H2 (Secondary exploratory factor looks — multiple-comparison caution)**:
   - `coaching_foul_tendency` on `1HTOTAL` (same 2024–2026 OLS, declared sign `c > 0`).
   - `fatigue_rest` on `1HSPREAD` (same 2024–2026 OLS on `actual_h1_margin = a + b * raw_margin + c * fatigue_rest`, keeping official `sd_h1_margin`; no sign assumed given full-game rest sign reversal).
   - `form_l3` on `1HSPREAD` and `1HTOTAL` (same 2024–2026 OLS).

4. **H3 (Descriptive fee-adjusted return by side)**:
   - Report mean fee-adjusted contract return `r = (y - a - 0.07*a*(1-a))*100` (cents per $1-payout contract) for YES (`ya`) and NO (`1 - yb`) on `1H`, `1HSPREAD`, `1HTOTAL`, restricting to `0.01 <= a <= 0.99`. Descriptive context only; verdicts use proper scoring rules.

## Inference & Verdict Rule

- Sign convention: `candidate - benchmark` (**negative = candidate better**).
- 95% confidence intervals via game-clustered bootstrap (`2,000` draws, seed `20261222`).
- Primary sample: fresh pre-tip asks (`lag_min <= 60`) with pre-tip forecast and finite `ya`. Sensitivities reported: (a) `0.01 < ya < 0.99` (drop pinned extremes), (b) all pre-tip asks (incl. stale quotes `lag_min > 60`).
- **PASS**: `n_days >= 14` AND `d_brier_ask.hi < 0` AND `d_ll_ask.hi < 0` (for H1/H2 factors, also `d_brier_off.hi < 0`).
- **FAIL**: `n_days >= 14` AND `d_brier_ask.lo > 0`.
- **OPEN**: `n_days >= 14` and neither PASS nor FAIL.
- **NOT TRIGGERED**: `n_days < 14`.

No promotion or trading action follows from this paper study.
