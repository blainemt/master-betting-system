# PREREGISTRATION — IDEA-370 (NBA Spread-Dependent Sigma) & V-370b (NBA Total Sigma)

- **Date**: 2026-12-17 (PT)
- **Author**: Model Researcher
- **Status**: Preregistered before any model fitting or residual inspection on 2023-24, 2024-25, or 2025-26.
- **Prior inspection disclosure**: Scout #394 already inspected 290 games of the 2026-27 NBA season and observed spread residual SDs of 15.22 (`|spread| <= 4.5`), 14.13 (`5-8.5`), and 13.04 (`>= 9`), with an F-test `p ~= 0.16`. Because 2026-27 was already peeked at, **2026-27 YTD is strictly secondary / non-confirmatory**. All confirmatory pass/kill decisions rest exclusively on full-season walk-forward folds H1 (2024-25) and H2 (2025-26).

---

## 1. Data Provenance, Timing Caveats & Coverage

### Historical Regular Seasons (2023-24, 2024-25, 2025-26)
- **Source**: ESPN public APIs (`site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard` for regular-season completed games with `season.type == 2` and NBA team IDs `<= 30`; `sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/{id}/competitions/{id}/odds` for pregame odds).
- **Live/model exclusion**: All providers with `live`, `accuscore`, or `numberfire` in the provider name are strictly excluded.
- **Provider priority**: DraftKings > ESPN BET > Caesars (NJ/CO/TN) > MGM/BetMGM > FanDuel > other pregame books.
- **Timing caveat (close vs open)**: On 5/5 sampled 2025-26 games cross-checked against ESPN summary `pickcenter`, the Core API `spread` and `overUnder` match `pointSpread.home.close.line` and `total.over.close.line` identically (and differ from `open.line` when lines moved). Thus ESPN Core API stores the provider's archived closing pregame line. Provider shifted across seasons as ESPN changed its official odds partner:
  - **2023-24** (`2023-10-24` to `2024-04-14`): 1,231 games (1,230 regular season + 1 NBA Cup championship), **1,231 with odds (100.0%)** — 1,229 DraftKings, 2 ESPN BET. (1 pick'em `home_spread == 0.0`).
  - **2024-25** (`2024-10-22` to `2025-04-13`): 1,231 games, **1,230 with odds (99.9%)** — 1,230 ESPN BET (1 game missing odds: `401704726`, 2024-11-04 UTAH@CHI).
  - **2025-26** (`2025-10-21` to `2026-04-12`): 1,231 games, **1,231 with odds (100.0%)** — 978 DraftKings, 253 ESPN BET.
- **Raw file**: `data_raw/nba_espn_2023_2026.csv` (3,693 rows, 3,692 with complete spread & total; 0 sign mismatches against `details`).

### Secondary YTD Season (2026-27)
- **Source**: Read-only `data/game_lines.db` (`sport='NBA'`, `season=2026`), latest DraftKings pre-tip snapshot (`ORDER BY is_close DESC, fetched_at DESC`).
- **Coverage**: 384 completed games with both spread and total (`2026-10-21` to `2026-12-17`); 47 explicitly flagged `is_close=1`, 337 latest pre-tip capture.
- **Overlap check**: 0 ESPN `event_id` overlap between historical seasons and 2026-27 (asserted in `score.py`).

---

## 2. Walk-Forward Folds

| Fold | Train Seasons | Train N | Test Season | Test N | Role |
|---|---|---:|---|---:|---|
| **H1** | 2023-24 | 1,231 | 2024-25 | 1,230 | Primary confirmatory |
| **H2** | 2023-24 + 2024-25 | 2,461 | 2025-26 | 1,231 | Primary confirmatory |
| **Secondary** | 2023-24 + 2024-25 + 2025-26 | 3,692 | 2026-27 YTD | 384 | Secondary (previously inspected) |

Zero `event_id` overlap between train and test is enforced by assertion on every fold.

---

## 3. Primary Experiment: IDEA-370 (NBA Spread Residual SD)

### Target & Covariates
- Let `home_spread` be the closing home point spread (negative when home is favored, positive when away is favored).
- Favorite margin:
  - If `home_spread <= 0`: `fav_margin = home_score - away_score` (includes the single pick'em in 2023-24).
  - If `home_spread > 0`: `fav_margin = away_score - home_score`.
- `abs_spread = |home_spread|`, `total = closing over/under`.
- Spread residual: `r_i = fav_margin_i - abs_spread_i`.

### Models (Identical Mean Term: Fixed `mu = 0`)
1. **Baseline (Constant-SD Gaussian)**:
   - `r_i ~ Normal(0, sigma_0^2)`
   - MLE on train: `sigma_0 = sqrt(mean(r_i^2))`.
2. **Heteroskedastic Gaussian**:
   - `r_i ~ Normal(0, sigma_i^2)` where `log(sigma_i) = b0 + b1 * abs_spread_i + b2 * total_i`.
   - Fitted by exact Gaussian MLE (minimizing negative log-likelihood via BFGS with analytic gradient).
   - Standard errors `se(b0), se(b1), se(b2)` computed from the inverse observed Fisher information (exact analytic Hessian of the negative log-likelihood at the MLE), with Wald `t_1 = b1 / se(b1)`.

*(Sensitivity check, non-gating: also verify whether using a shared fitted mean `mu_hat = mean(r_train)` in both models materially alters any fold result.)*

### Primary Metric: Brier Score on Synthetic Alt-Spread Rungs (`p >= 0.80`)
- Cushion grid: half-integer cushions `k in {8.5, 9.5, 10.5, 11.5, 12.5, 13.5, 14.5}` (half-integers avoid integer pushes).
- Two sides per game and cushion `k`:
  - **Favorite-side rung**: `y_fav(i, k) = 1(fav_margin_i > abs_spread_i - k) = 1(r_i > -k)`, predicted probability `p_fav(i, k) = Phi(k / sigma_i)`.
  - **Dog-side rung**: `y_dog(i, k) = 1(dog_margin_i > -(abs_spread_i + k)) = 1(r_i < k)`, predicted probability `p_dog(i, k) = Phi(k / sigma_i)`.
- **Primary pooled `p >= 0.80` Brier**: mean squared error `mean((p - y)^2)` across all `(game, side, k)` where `k in {8.5, 9.5, 10.5, 11.5, 12.5, 13.5, 14.5}` AND training baseline `p_0(k) = Phi(k / sigma_0) >= 0.80`.
- Explicit reporting: report pooled (`fav + dog`), favorite-side alone, dog-side alone, and every individual rung `k = 8.5, 9.5, 10.5, 11.5, 12.5, 13.5, 14.5`.
- Difference convention: `delta_brier = Brier_hetero - Brier_const` (negative = heteroskedastic model is better).

### Secondary Metrics
1. **Out-of-sample Gaussian log-likelihood** on continuous residual `r_i`: total `LL_hetero - LL_const` and mean per-game `delta_LL`, with game-clustered 95% bootstrap CI.
2. **Calibration by predicted probability band**: `[0.70, 0.80)`, `[0.80, 0.85)`, `[0.85, 0.90)`, `[0.90, 0.95)`, `[0.95, 1.00]` for both baseline and heteroskedastic models.

### Uncertainty & Decision Rule
- **Uncertainty**: Game-clustered nonparametric bootstrap with **2,000 draws**, fixed `seed = 20261217`. Resample test games with replacement so all sides/rungs of a game are drawn together. 95% CI = `[2.5%, 97.5%]` quantiles.
- **PASS**:
  1. `Brier_hetero - Brier_const < 0` with 95% game-clustered bootstrap CI strictly excluding 0 (`CI_hi < 0`) in **BOTH H1 and H2**, AND
  2. `b1 < 0` with `|t| > 2` in **BOTH H1 and H2** training fits.
- **KILL**: Otherwise.

---

## 4. Secondary Experiment: V-370b (NBA Total Residual SD)

Run under the same folds (H1, H2, 2026-27 YTD secondary) and bootstrap (`B = 2000`, `seed = 20261217`):
- Residual: `u_i = (home_score_i + away_score_i) - total_i`.
- Baseline: `u_i ~ Normal(0, sigma_t0^2)`.
- Heteroskedastic: `u_i ~ Normal(0, sigma_ti^2)` with `log(sigma_ti) = c0 + c1 * abs_spread_i + c2 * total_i`.
- Synthetic total cushions: `k in {10.5, 12.5, 14.5, 16.5, 18.5, 20.5, 22.5, 24.5}`, both sides:
  - Under cushion: `1(actual_total < total + k) = 1(u_i < k)`, `p = Phi(k / sigma_ti)`.
  - Over cushion: `1(actual_total > total - k) = 1(u_i > -k)`, `p = Phi(k / sigma_ti)`.
- Scored on pooled rungs with training baseline `p_0(k) = Phi(k / sigma_t0) >= 0.80`, plus OOS Gaussian log-likelihood.
- Same OOS bar (Brier CI excluding 0 in both H1 and H2) applied as secondary evaluation.

## 5. Skipped Variant: V-370a (NCAAB)
- Skipped because `data/game_lines.db` contains only 2026-27 CBB (`n = 891`, starting `2026-11-29`) and multi-season historical NCAAB closing lines are not trivially available locally.
