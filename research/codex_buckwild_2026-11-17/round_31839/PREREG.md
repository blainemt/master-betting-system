# Round 31839 — NHL shared-pace total-goals equation

## Coach review and candidate selection

The Dec 9 quant equation pass ended at an eligibility audit and scored no equation. That is the weak point to fix: the current round must produce one actual paired historical score, not another readiness report. The Dec 9 college clock analysis did score a different target, but lacked possession and an applicable NBA live model. The Dec 8 coefficient fit remains below its 30-distinct-slate gate. Those are not this round's test.

Five equation candidates were considered from the backlog and prior NHL work:

1. **Selected — shared Gamma pace multiplier:** a single latent game-tempo multiplier on both teams' scoring rates, motivated by B-MAT-09's untested shared NHL game simulation. It is testable from the frozen historical box snapshot and yields one fixed equation for total-goals probabilities.
2. Bivariate Poisson with a shared scoring component for home and away goals. This is a different dependence mechanism, but it is not the total-tail equation selected here.
3. A two-state low/high-tempo mixture for game totals. It adds a second mixture parameter and is not needed to test the shared-pace claim.
4. Regulation-tie / overtime hurdle for the final total. Related NHL overtime-total families already have registered looks; this candidate risks overlapping that work.
5. Empty-net scoring hazard conditional on late score and clock. The frozen compact game snapshot has no event-sequence or goalie-pull state suitable for this equation.

Only candidate 1 is tested. This shortlist does not establish global novelty across the large idea bank.

## Hypothesis and fixed equations

Conditional on the prior-only game features already used by the NHL price-free model, a shared latent game-tempo multiplier creates extra variation in final total goals. A Gamma-Poisson mixture may therefore forecast the 5.5 and 6.5 total-goal thresholds better than a single Poisson model. Either result is plausible; no market edge is presumed.

For each game, fit separate home and away Poisson regressions on earlier seasons to obtain rates lambda_H and lambda_A. Estimate one training-only dispersion parameter:

    phi = max(0, sum((T_i - mu_i)^2 - mu_i) / sum(mu_i^2)), where mu_i = lambda_H_i + lambda_A_i.

The candidate assumes G ~ Gamma(shape=1/phi, scale=phi), with mean 1, and conditional independent scores Y_H|G ~ Poisson(G lambda_H) and Y_A|G ~ Poisson(G lambda_A). Thus T=Y_H+Y_A is Negative Binomial with mean mu and variance mu + phi*mu^2. If phi is zero, use the Poisson limit. No dispersion, feature, or threshold tuning is allowed.

The comparator is a direct Poisson regression of final total goals on the same features. Both use StandardScaler followed by PoissonRegressor(alpha=1.0, max_iter=2000). The candidate home/away regressions use the same settings. The model specification and implementation are fixed in study.py before scoring.

## Sample and walk-forward split

- Source: the existing frozen snapshot at research/codex_manager/builds/2026-12-03_nhl_pricefree/games.json.gz; SHA-256 `8cf17df23f0e1a0f8e19f5be857d8ebe9adddde2dde0bb37a644688384de695e`.
- Feature/state implementation: that build's model.py; SHA-256 `f92b468dbf3531d5884f5484396b750e38d980fe076859e89ed0e2cedd864901`.
- Season is the first four digits of the NHL game ID. Seasons 2023, 2024, 2025, and the available 2026 season are test folds. For each fold, fit parameters using only games from earlier seasons. No test-season game outcome enters coefficient or dispersion fitting. Lagged features update only after all games on a date are forecast, so earlier completed test-season games may inform later dates' features.
- Final goals include the score convention in the source snapshot, including overtime and the official shootout adjustment. Targets are over 5.5 (T >= 6) and over 6.5 (T >= 7); each game is one cluster and contributes one observation to each threshold.
- Fail closed if source hashes change, game IDs duplicate, a fold has fewer than 100 training games, or a test forecast is missing or non-finite. Do not fetch new data or use a database/API.

This is a temporal holdout calculation on historical seasons, but those seasons and underlying outcomes were already exposed in the existing NHL price-free report. It is not a virgin validation sample.

## Scoring and decision rule

For each threshold, calculate mean Brier score and natural-log loss for the Gamma-Poisson candidate and direct-Poisson comparator, giving each game equal weight. The effect is candidate minus comparator; negative favors the candidate. Report the score difference and paired 95% percentile interval from 5,000 whole-game bootstrap draws (seed 31839). Calculate two-sided centered-bootstrap p-values, then apply Holm across the four comparisons (two thresholds x two proper scores). Only Holm-adjusted p-values are reported.

A threshold is flagged as surviving this historical score only if both proper-score differences are negative and both Holm-adjusted p-values are at most 0.05. Season-level results are descriptive and are not separate tests. A pass would still not promote a betting model: the data contain no matched Kalshi quotes, executable size, fees, or fills. No market ROI or parlay probability is estimated.

No sealed forward cohort, live database, placement code, or protected process is accessed. No model is wired or promoted.
