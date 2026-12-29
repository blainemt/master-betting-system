# Modeling-methods round M1 — pre-registration (2026-10-21)

Written and committed **before any outcome below is computed**. Scope: test modeling methods not yet tried in this repo
(checked research/NEGATIVE_RESULTS.md, research/projection/, research/edge_lab/ R1/R2/games), with the focus on
**selective prediction**: does restricting to a model's highest-confidence slice produce a subset that hits above the
implied probability at real (median-book) prices? Literature basis: research/library/MODELING_METHODS.md.

## Data (fixed, zero Odds API spend)
- Contracts, closing-proxy prices and outcomes: `data/projection_cache/<sport>_<market>_scored.pkl` (built by
  models/projection_v4 from data/odds_hist.db; latest valid two-sided pregame quote per book; pushes excluded;
  `market_p` = median of independently no-vigged quotes; `over_decimal`/`under_decimal` = median-book decimal price).
- Player-game training panel: `data/projection_cache/<sport>_<market>_predictions.pkl` (lagged features only).
- Markets (9): NBA points, rebounds, assists, threes; NHL points, SOG; NFL receptions, receiving yards, rushing yards.
- Seasons: T = 2023-24 (NFL 2023), S = 2024-25 (NFL 2024), P = 2025-26 (NFL 2025), F = NHL 2026-27 to date (fresh).
- Caveat carried forward: S and P were examined by v2/v3/v4 and are **not blind**; F is fresh but small.

## Walk-forward rule
Every fitted quantity (coefficients, boosting models, dispersion, conformal quantiles, selection cutoffs) for test season
X uses only rows from seasons strictly earlier than X. Score S with fits on T; score P and F with fits on T+S.
Row-level inputs from v4 (`mu`, `alpha`, `sigma`, `o_*`, `r_*`, `nb`, `C2`) are themselves expanding as-of fits and are
used as given. No tuning on P or F. Hyperparameters fixed below.

## Probability models (3 bases)
- **B0 = C2** (existing v4 market-anchored logistic; reference base for selection only, not a new method).
- **B1 = MAB, market-anchored heteroscedastic Bayesian ("line as prior", mean space).** Invert the market: for counts,
  mu_mkt solves P_NB(X>line | mu, alpha_row) = market_p (bisection); for yard markets mu_mkt = line + sigma_row·Φ⁻¹(market_p).
  Posterior mean mu_post = mu_mkt + w(x)·(mu_model − mu_mkt) + b, with w(x) = sigmoid(θ·x), x = [1, log1p(prior
  appearances proxy = opp_ewm10>0 count unavailable → use log1p(rate_den)), |role_change|, missed_previous,
  component spread (std of the 9 o×r component means / sigma_row), log(books)]. θ, b fit by maximum Bernoulli
  likelihood of y with p = P(X>line | mu_post, alpha_row or sigma_row) on earlier seasons (L-BFGS, L2 penalty 1.0 on θ
  except intercept). Output p_B1.
- **B2 = DGB, distributional gradient boosting (LightGBMLSS-style two-stage, market-free).** Stage 1 LightGBM mean of
  the stat (Poisson objective for counts, L2 for yards) on the player-game panel with lagged features only (all panel
  columns except identifiers, outcome and current-game columns: stat, opportunity, starter, points/rebounds/assists/
  threes/sog/targets/carries/receptions/yards, rate_raw, snap/pp current values). Stage 2 LightGBM (gamma objective) on
  squared Pearson-type residual (y−m)² from 5-fold out-of-fold stage-1 predictions → variance v(x). Counts: NB with
  alpha(x) = max(1e-4,(v−m)/m²); yards: Normal(m, sqrt(v)). Push-conditional P(over). Fixed params: 400 trees, lr .03,
  num_leaves 31, min_data_in_leaf 50, feature_fraction .8, bagging .8/1, seed 20261021, 2 threads.

## Confidence scores for selective prediction (4)
For base b with probability p_b and side s = over if p_b>.5 else under (p_b,s = side probability; m_s = market_p side;
d_s = median decimal price of side s):
- **Q1 conformal**: normalized split-conformal on the stat. Nonconformity r = |y − mu_b|/sd_b on earlier-season
  scored modal rows (B0 uses v4 mu/sigma_row; B1 mu_post/sd; B2 m/sqrt(v)). Conformal confidence = largest 1−α such that
  the two-sided interval mu_b ± q_{1−α}·sd_b excludes the line (on side s); i.e. 1 − (conformal p-value of the line).
- **Q2 ensemble agreement**: components = the 9 o×r NB/Normal probabilities (v4 columns o_{ewma3,ridge,xgb} ×
  r_{ewma,ridge,xgb}, row alpha/sigma) plus p_B1 and p_B2. Score = median component edge (p_comp,s − 1/d_s) divided by
  (component std + .01) if all components choose side s, else −∞.
- **Q3 sharpness**: |p_b − .5| (model's own distribution far from the line).
- **Q4 model–market agreement**: requires market_p and p_b on the same side and p_b,s ≥ m_s; score = m_s (the
  "most likely to hit" ranking used for big parlays, with the model confirming).
Every selected bet also needs model EV > 0 at the median price: p_b,s·d_s > 1.
Slices: top 5%, 10%, 25% by score, using **cutoffs fixed from earlier-season modal rows** of the same market (score
quantiles), so realized coverage on the test season may differ. One bet per player-market-game at the modal strike.

## Metrics and inference
- Bets: flat $100 at the median-book decimal price of the chosen side; ROI, hit rate, mean implied (1/d_s), hit − implied.
  Best-price ROI reported as secondary only.
- Proper scores (B1, B2 on all strikes): log loss and Brier vs market_p; Δ = market loss − model loss.
- Inference: **game-clustered** bootstrap (resample event_id), 5,000 draws, seed 20261021; 95% percentile CIs;
  one-sided p = share of draws ≤ 0.
- Family: 3 bases × 4 scores × 3 slices × 9 markets = 324 selective tests + 2 models × 9 markets = 18 log-loss tests;
  Benjamini–Hochberg across all 342 on season P.

## GO criteria (all required, season P)
Selective test: N ≥ 200 bets, ROI 95% CI lower bound > 0 at median price, BH q < 0.05, hit − implied > 0, and same
sign (ROI > 0) on season S. Log-loss test: Δlogloss CI lower > 0, q < 0.05, Δ > 0 on S. F is reported separately
(descriptive; a survivor must not be negative on F if F has ≥ 50 bets).

## Descriptive (no decision)
Risk–coverage curves (ROI and hit − implied by coverage decile of each score); reliability of Q4-selected legs in the
70–95% band (for the 10/12/16-leg parlay use case); reliability of B1/B2 overall.

## Consequences
Survivor → versioned model `methods_m1_<base>_<score>_<slice>` + paper angle `paper:m1_<market>_<base>_<score>`,
frozen pregame and graded with CLV; it feeds the Top 50 ranking only if it improves out of sample on P and is not
negative on F. Failures → research/NEGATIVE_RESULTS.md. Nothing is shipped as a live (non-paper) pick.
