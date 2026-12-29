# PREREG: Conference-Mean Prior (pg8_conf) vs Sportsbook Closes & Real Pre-Tip Kalshi Asks

**Date:** 2026-12-23, ~3:50 PM PT (America/Los_Angeles)
**Status:** Preregistered **before** writing or running `run_study.py` or inspecting any `pg8_conf` vs close / Kalshi-ask outcomes.
**Trigger:** Codex Manager `f26cbaaf0` (`research/codex_manager/ncaab_sigma_prior/REPORT.md`, 3:32 PM PT) found `pg8_conf` (conference-mean prior, `prior_games=8`) passed all actuals tests (`2026-27 MAE 11.5312 -> 11.0107`, `ΔMAE -0.5205 [-0.7600, -0.2891]`, `min_games<5 -0.8898`, replicated in all 3 LOSO folds 2024–2026), **but ran zero sportsbook-close and zero Kalshi-ask checks**.
**Scope:** Paper / research only. Zero bets, zero live edits, zero protected DB reads, read-only on `data/cbb/` and `research/ncaab/`.

## Exact Feature & Frozen Fit

- Reuse `RatingEngineCopy` verbatim from `research/codex_manager/ncaab_sigma_prior/run_tests.py` with `BASE_CONFIG`:
  - `pg8_global`: `use_conf_prior=False` (baseline)
  - `pg8_conf`: `use_conf_prior=True` (team prior regresses toward prior-season conference mean when `>=5` conference teams have `>=8` prior games; otherwise global 0)
- **Verification checks required before interpreting results:**
  1. `pg8_global` matches `data/cbb/features.parquet` (`max |raw_margin diff| < 1e-9`).
  2. `pg8_conf` 2026-27 holdout MAE reproduces `f26cbaaf0` (`11.0107` ± `0.01`).
- **Affine 2-group normal calibrators** (strictly fit on **2024–2026** final box-valid games, `n=18,822`; zero Dec 2026 or Kalshi fitting):
  - `margin = a + b * raw_margin`, with separate residual SDs for `min_games < 5` (`early`) and `min_games >= 5` (`regular`).
  - `total = a + b * raw_total`, same early/regular SDs.
  - Define `delta_conf = mu_conf - mu_global` (calibrated means) and `delta_conf_total = mu_conf_total - mu_global_total`.

## Tests (Pre-Declared)

### Test A — Sportsbook Close Anchoring & Residual (2024–2026 Fit -> 2026–27 Holdout)
- Data: `data/cbb/closing_lines.parquet` joined to `games.parquet` (explicit closing `home_spread` and `total`; check sign `corr(margin, -home_spread) > 0`).
- Report:
  1. **Gap to market close:** `MAE(mu_conf - (-home_spread)) - MAE(mu_global - (-home_spread))` on 2026–27 (all, `min_games < 5`, `min_games >= 5`, clean post-Dec-2) with date-clustered bootstrap 95% CI (`B=2,000`, `seed=20261223`).
  2. **Residual slope vs close:** Fit on 2024–2026:
     - Official-anchored: `margin = a + b * mu_global + c_off * delta_conf`
     - Market-anchored: `margin = a + b * (-home_spread) + c_mkt * delta_conf`
     - Same pair for `total` (secondary).
     - Report `% priced = 1 - c_mkt / c_off`, OLS/CR1 95% CI, date-clustered bootstrap CI on 2026–27 OOS `ΔRMSE` and `ΔMAE` (adding `c_mkt * delta_conf` to the 2024–2026 close-only predictor).

### Test B — Real Pre-Tip Kalshi Asks (`fresh_contracts.parquet`, Dec 1–22, 18 PT Dates)
- Data: `research/ncaab/ask_gap_diagnosis/fresh_contracts.parquet`, `lag_min <= 60`, two-sided books (`0 < yb < ya < 1`), exact Kalshi taker fee `0.07 * ya * (1 - ya)`.
- Primary markets: `KXNCAAMBGAME` (`no_ties=True`) and `KXNCAAMBSPREAD` (`no_ties=False`).
- Secondary market: `KXNCAAMBTOTAL` (`no_ties=False`).
- Probability models compared (zero fitting on Dec 2026 Kalshi outcomes):
  1. `pg8_global` (2024–2026 affine 2-group normal)
  2. `pg8_conf` (2024–2026 affine 2-group normal)
  3. `official_fc` (frozen `p_model` in `fresh_contracts.parquet`)
  4. `mkt_anchor` (real-time Kalshi ladder `mu_kalshi_loo` for `SPREAD`/`TOTAL`; for `GAME`, `mu_kalshi` from `SPREAD` ladder on the same game, falling back only when spread ladder has >=3 two-sided strikes with `0.03 < mid < 0.97`; report exact matched `n`)
  5. `mkt_plus_conf` (`mu_kalshi + c_mkt * delta_conf`, using `c_mkt` frozen strictly from 2024–2026 Test A)
  6. `kalshi_ask` (`ya`, fee-free reference) and `kalshi_mid` (`(ya+yb)/2`)
- Metrics (game-clustered bootstrap `B=2,000`, `seed=20261223`, candidate minus benchmark so negative Brier/LL is better):
  - `pg8_conf - pg8_global` (`ΔBrier`, `ΔLL`)
  - `pg8_conf - kalshi_ask` (`ΔBrier`, `ΔLL`)
  - `mkt_plus_conf - mkt_anchor` (`ΔBrier`, `ΔLL`)
  - Executable taker ROI at exact fee `0.07*ya*(1-ya)` for edge thresholds `>= +0.02` and `>= 0.00` over `ya + fee`, plus `p >= 0.80` floor legs comparing `Rule A` (`pg8_conf` vs `pg8_global`) and `Rule B/C` (with `mkt_anchor`).
  - Slices: `all`, `min_games < 5`, `min_games >= 5` (report exact counts; flag low `n`).

## Decision / Kill Rules

1. **`PASS_MODEL`** (better internal model, NOT necessarily profitable vs ask): `pg8_conf - pg8_global` `ΔBrier` 95% CI strictly `< 0` on `KXNCAAMBGAME` OR `KXNCAAMBSPREAD`, AND 2026–27 `MAE(mu_conf - (-home_spread)) - MAE(mu_global - (-home_spread))` 95% CI strictly `< 0`.
2. **`PASS_RESIDUAL`** (adds info beyond market price): `c_mkt` 95% CI excludes 0 with 2026–27 OOS `ΔRMSE < 0` (same sign as train), AND `mkt_plus_conf - mkt_anchor` `ΔBrier` 95% CI strictly `< 0` on a primary Kalshi market. Otherwise `MARKET_PRICED` / `KILL`.
3. **`PASS_ASK`** (standalone executable edge): `pg8_conf - kalshi_ask` `ΔBrier` 95% CI strictly `< 0` AND taker ROI (`edge >= +0.02`, exact fee) 95% CI strictly `> 0` on a primary Kalshi market. Otherwise `NO_EDGE`.
4. **Hard rule:** Do NOT modify `research/cbb/model.py`, live calibrators, or any production file regardless of outcome; shadow/research recommendation only.
