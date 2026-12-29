# PREREG: OT-Mixture Total Distribution & Spread Heteroskedasticity vs Real Kalshi Alt-Line Asks

- **Frozen:** 2026-12-23, ~8:00 PM PT (UTC-8), **before** fitting mixture parameters or evaluating any model on 2027 actuals or Kalshi asks.
- **Scope:** Research / paper only. No bets, no live changes, no touching protected live processes/DBs, no Kalshi API calls.
- **Seals strictly respected:**
  - `KXNCAAMBTEAMTOTAL` **excluded** (13 settled PT dates < 14).
  - `coaching_pace` sealed look **untouched**.
  - 4 known `neutral=True` home/away-flipped games (`401921688`, `401917677`, `401911216`, `401909692`) **excluded**.

## Motivation

`research/ncaab/cos065_ncaab_fattail_spec/REPORT.md` (Dec 23 2026) uncovered two structural distributional facts that neither `h1_calib` (1H has no OT) nor `market_anchored_factors` (mean shifts only) tested:
1. **Total kurtosis is almost entirely overtime:** 2024–2026 finals show `5.30%` OT (`7.74%` at `|DK spread| <= 3` vs `1.63%` at `|DK spread| > 16`), adding `+20.22` extra pts, producing `skew = +0.314`, `ex_kurt = +0.575`, `P(> +3 SD) = 0.53%` (4.1x Gaussian, 26x vs `< -3 SD` at `0.02%`), whereas regulation-only totals have `ex_kurt = +0.063`.
2. **Low-floor alt OVER (`YES`) excess busts & margin heteroskedasticity:** Clean D1 `KXNCAAMBTOTAL yes` (`ask >= 0.80`) busted `11.96%` vs `10.17%` implied (`-3.19%` ceil-fee ROI), and `|spread| > 16` has margin residual SD `12.07` vs `10.90` at `|spread| <= 3`.

**Question:** Does replacing the symmetric Gaussian with an **exact-mean two-component OT mixture** on full-game totals (plus `|spread|`-heteroskedastic regulation/margin SDs) improve (a) OOS 2027 actuals NLL and (b) market-anchored Kalshi ladder Brier/LogLoss, and (c) reveal any mispriced tail pocket on **real Kalshi YES and NO asks** (especially close-game high-cap alt Unders/Overs and big-spread low-floor alt Overs/Fades)?

## Frozen Data & Strict Chronological Split

- **Train (all parameters fit strictly here):** `data/cbb/games.parquet` (`final == True`, `season in [2024, 2025, 2026]`) inner-joined to `data/cbb/closing_lines.parquet` (`game_id`, `home_spread`, `total`). `is_ot = (periods > regulation_periods)` (rows with null `periods` or `regulation_periods` dropped and counted). `early_lt5 = (min_games < 5)` computed strictly chronologically from prior finals within season (same definition as `research/cbb/`).
- **Eval A (Actuals OOS):** `season == 2027` finals inner-joined to `closing_lines.parquet`.
- **Eval B (Real Pre-Tip Kalshi Asks):** `research/ncaab/ask_gap_diagnosis/fresh_contracts.parquet` (`lag_min <= 60`, `two_sided == True`, `0 < ya < 1`, `0 < na < 1`), joined to `game_market_implied.parquet` (`mkt_total`, `mkt_margin`), **excluding** `KXNCAAMBTEAMTOTAL`, **excluding** the 4 flipped neutral games, and **excluding** non-D1 / missing-conference stub games (`home_conference` or `away_conference` missing/empty) from the primary sample (also report full unfiltered sensitivity).
- **Exact-mean convention:** To isolate **distributional shape** from any intercept/mean bias between 2024–2026 and 2027 or Kalshi, every model anchored to mean `mu` enforces `E[X] == mu` identically.

## Models (Parameters Fit Strictly on 2024–2026 Finals)

Sign convention for all comparisons: **candidate minus benchmark (negative = better)**.

### Full-game totals (`mu_T` = DK `close_total` in Eval A; `mkt_total` in Eval B)
- **T_G (Gaussian baseline):** `Total ~ N(mu_T, sd_T)` where `sd_T` is the 2024–2026 overall residual SD of `(total - close_total)`.
- **T_OT (Exact-mean 2-component OT mixture):**
  - `p_OT(s) = sigmoid(a0 + a1 * |s|)` fit by MLE on 2024–2026 `is_ot` (`s` = closing spread in Train/Eval A, `mkt_margin` in Eval B).
  - `delta_OT = E[total - close_total | OT] - E[total - close_total | reg]`, `sd_reg = SD(total - close_total | reg)`, `sd_OT = SD(total - close_total | OT)` fit on 2024–2026.
  - Component means: `mu_reg = mu_T - p_OT(s) * delta_OT`, `mu_OT = mu_reg + delta_OT` (exact mean `mu_T`).
  - `P(Total > k)` evaluated with integer continuity correction `floor(k) + 0.5`: `(1 - p_OT) * (1 - Phi((k' - mu_reg)/sd_reg)) + p_OT * (1 - Phi((k' - mu_OT)/sd_OT))`.
- **T_OTH (Exact-mean OT mixture + `|spread|`-heteroskedastic `sd_reg`):**
  - Same `p_OT(s)`, `delta_OT`, `sd_OT`.
  - `log(sd_reg) = b0 + b1 * early_lt5 + b2 * |s|` fit by Gaussian MLE on 2024–2026 regulation residuals (zero-mean shifted by `e_reg - E[e_reg]`).

### Full-game margins (`mu_M` = `-home_spread` in Eval A; `mkt_margin` in Eval B)
- **M_G (Gaussian baseline):** `Margin ~ N(mu_M, sd_M)` where `sd_M` is 2024–2026 residual SD of `(margin - (-home_spread))`.
- **M_HET (Heteroskedastic Gaussian):** `log(sd_M) = c0 + c1 * early_lt5 + c2 * |s|` fit by Gaussian MLE on 2024–2026 residuals.

### Standalone diagnostic (secondary, not promotion)
- Re-score `T_OT` and `T_OTH` anchored to **Kalshi ladder-implied mean** vs **raw official model mean** (`mean_total`) and estimate the **Kalshi-mid-implied `p_OT`** (by fitting a single scalar multiplier `alpha` on `p_OT(s)` to minimize Brier vs Kalshi `mid` on `KXNCAAMBTOTAL`) to test directly whether Kalshi already prices the OT right tail (`alpha ≈ 1`) or ignores it (`alpha ≈ 0`).

## Declared Primary Hypotheses (6 tests, BH-FDR controlled)

Inference on Eval B uses **game-clustered percentile bootstrap (`B = 2,000`, seed `20261223`)** and also reports **PT-date-clustered 95% CIs**. Exact taker fee = `0.07 * ask * (1 - ask)`; ceil-to-cent fee = `ceil(0.07 * ask * (1 - ask) * 100) / 100`.

- **H1 (Actuals OOS shape):** `T_OT - T_G` mean NLL on 2027 finals (DK-close anchored). Expected `< 0`.
- **H2 (Actuals OOS hetero):** `T_OTH - T_OT` mean NLL on 2027 finals (DK-close anchored). Expected `< 0`.
- **H3 (Kalshi anchor shape):** `T_OT - T_G` `dBrier` and `dLL` on clean D1 `KXNCAAMBTOTAL` anchored to `mkt_total`. Expected `< 0`.
- **H4 (Kalshi anchor hetero):** `T_OTH - T_G` `dBrier` and `dLL` on clean D1 `KXNCAAMBTOTAL` anchored to `mkt_total`. Expected `< 0`.
- **H5 (Kalshi real-ask tail pockets, descriptive + ROI gate):** Market-anchored `T_OT` edge `>= 0.02` vs **real** `ya` (YES) and **real** `na` (NO) separately, reporting taker & ceil-fee ROI in:
  - `close_high_over` (`|mkt_margin| <= 6`, `strike >= mkt_total + 4`, YES)
  - `close_high_under` (`|mkt_margin| <= 6`, `strike >= mkt_total + 4`, NO)
  - `big_low_over` (`|mkt_margin| >= 12`, `strike <= mkt_total - 8`, YES)
  - `big_low_under` (`|mkt_margin| >= 12`, `strike <= mkt_total - 8`, NO)
  - Plus all `T_OT` `edge >= 0.02` YES and NO overall.
- **H6 (Spread hetero actuals + Kalshi anchor):** `M_HET - M_G` mean NLL on 2027 finals AND `dBrier`/`dLL` on clean D1 `KXNCAAMBSPREAD` anchored to `mkt_margin`.

## Verdict Rules

- **PASS_SHAPE (H1–H4, H6):** 95% CI upper bound `< 0` on `dNLL` (Eval A) or both `dBrier` and `dLL` (Eval B), surviving BH-FDR across the 6 primary tests (`q < 0.05`).
- **PASS_EDGE (H5):** `n >= 100` contracts, `>= 10` PT dates, AND 95% game-clustered CI lower bound `> 0` on **ceil-fee ROI** against real Kalshi asks (`ya` or `na`).
- **KILL:** 95% CI lower bound `> 0` (hurts) OR spans 0 with point estimate `>= -0.0001` (no usable effect).
- **OPEN:** Suggestive negative point estimate with CI spanning 0 or `n` below gate.
- Also report whether **Gaussian vs OT-mixture** is already priced by Kalshi (`alpha_implied` with game-clustered CI).
