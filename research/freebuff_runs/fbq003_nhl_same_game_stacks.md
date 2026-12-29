# FBQ-003: Multi-season NHL same-game all-NO stack correlation and RFQ markup survival

**Date:** 2026-12-16  
**Scope:** Research only. Read-only derived files (`fs_nhl_dataset.parquet`, `fs_nhl_contracts_features.parquet`, `corr_rfq_concentration.csv`) and `odds_hist.db` was inspected read-only only for schema; no data were written to any database. All new outputs are in `research/freebuff_runs/fbq003_*`.

## Bottom line and confidence

**Verdict: NO EDGE after realistic maker markup, with a caveat that the underlying exposed-data same-game all-NO correlation is real and is much stronger than the earlier pair-only view suggested.**

- **Positive same-game NO correlation:** **high confidence.** Pooled OOS 2024-25 to 2026-27 same-game all-NO `k=20` lifts observed joint hit rate by **1.514x** over the independent product of calibrated marginal NO probabilities (date-clustered 95% CI [1.433, 1.596], game-clustered [1.433, 1.594], BH/Holm-adjusted p for the k-family = 0.003/0.012). The lift is stable in sign and size across the three fully held-out seasons (k=20: 1.548, 1.489, 1.536).
- **Magnitude and structure attribution:** **medium confidence.** The effect is mostly an accumulation of many small, same-team pair correlations: opponents are independent (lift 0.998 [0.993, 1.003]), same-player points+assists pairs are strongly correlated (1.070 [1.066, 1.074]), and same-team linemate/PP1 pair proxies are only +0.3% to +1.1% and do not individually survive BH/Holm correction. High-exposure (top-6/PP1 proxy) stacks have higher lift at equal k=8 (1.114 vs 1.077 for bottom-6/D), and low-total games have about 5-10% higher lift at k=12-20 than high-total games. Team-concentrated stacks (>=75% one team) have modestly higher lift than balanced stacks at k>=12.
- **Net OOS EV after RFQ markup:** **high confidence conditional on the fitted empirical surface, medium confidence overall because of extrapolation.** The empirical RFQ concentration surface implies mean markup 2.47x-57.9x for 2/3-game stacks targeting 50x-1000x. The exact break-even markup ceiling is only **1.23x-2.96x (model)** or **1.35x-6.13x (empirical, with wide CIs)**. Every surface and stress scenario has negative fee-adjusted ROI with date-clustered 95% CIs excluding zero. The best cell is 3-game 50x: surface markup 2.47x vs empirical break-even ceiling 1.35x [1.00, 1.73]; realized surface ROI **-45.4%** (CI [-59.4%, -28.8%]).

## Counterarguments (read first)

1. **The markup surface is extrapolated, associational, and mixed-sport.** `corr_rfq_concentration.csv` has 133 usable fills from 13 slate dates (after filtering and excluding Nov 28-29 2026), all sports and multiple rule regimes. It only observes `conc_max_game <= 16`. A 2-game stack targeting 50x needs about 17 legs per game, and 250x-1000x needs 24-30 legs per game, beyond the data. A 3-game 500x-1000x stack also exceeds 16 legs per game. The surface also includes a `log(posted_mult)` coefficient, so applying it to fixed payout targets is a model extrapolation; it is an association, not a causal price schedule.
2. **Synthetic lines and player universe.** All skater legs were constructed by choosing, per player and stat, the alt line whose model NO probability falls in [0.80, 0.96] (closest to 0.90). Points lines 0.5/1.5/2.5/3.5 and assists lines 0.5/1.5/2.5 are therefore not actual quoted Kalshi lines. Real prop menus concentrate on top-6/PP1 skaters, and real tickets may include both points and assists for the same player (same-player pair lift +7.0%, which primary stacks and EV tickets exclude by enforcing at most one leg per player).
3. **Pair-level linemate/teammate evidence is weak after multiplicity.** Individual same-team top-6F pairs lift 1.0107 (p=0.082; BH=0.137) and same-team other-high pairs lift 1.0079 (p=0.050; BH=0.125); neither survives BH/Holm at 0.05 in the pooled pair family. The stack lift is a many-pair compounding effect (~190 pairs in a k=20 stack), not evidence of one strong line-level dependence.
4. **Joint-hit models are directionally right but not perfectly calibrated.** Gaussian-copula and Beta-binomial models beat independence OOS on Brier and log-loss, but they still underpredict high-k joint hit rates. At k=3-20 overall, copula-structured mean predicted hit is 0.373-0.387 vs observed 0.387-0.394. In 2-game EV tickets, model lift understates empirical lift (e.g. 250x: model 2.14x vs empirical 2.97x). The break-even ceilings use both model and empirical lifts, and the conclusion is unchanged even when using the empirical upper CI.
5. **Marginal calibration drift in 2023-24 H2.** The 2023-24 H2 burn-in model overpredicted selected points NO hit (0.8977 vs observed 0.8849), which mechanically depresses its early k=3-5 lifts (0.986/0.989). Formal OOS calibration metrics therefore start with 2024-25. In 2026-27, `close_tot` is missing for 397 of 545 games, so the total-bucket split for that season is effectively early-season only.
6. **No leg-level market edge is modeled.** The base fair price assumes posted fair equals product of model marginal NO probabilities. Any independent leg-selection edge or ask mispricing could change absolute EV; it was not part of this study.

## Data and validation discipline

- Seasons: 2023-24 H2 (burn-in OOS: fit on 2023-10-11 to 2023-12-31, score 2024-01-01 to 2024-04-18), 2024-25, 2025-26, and 2026-27 through 2026-12-15 (includes Dec 2026 forward data).
- Games / rows: 2023-24 H2 740 games, 2024-25 1,312, 2025-26 1,312, 2026-27 545 (total 3,909 games; 161,297 skater-games before removing `n_prior==0`).
- Marginal models: L2 logistic regression (`C=1.0`, pre-declared) on 20 prior-only features per stat/threshold, with 3-fold date-grouped out-of-fold Platt calibration on training seasons only. For 2024-25 the model uses 2023-24 only; 2025-26 uses 2023-24 and 2024-25; 2026-27 uses 2023-24 through 2025-26. Nov 28-29 2026 is excluded from all fitting (including the RFQ surface fit); those dates are not in the prior training seasons.
- Selected-leg marginal calibration is close OOS: 2024-25 points 0.8979 predicted vs 0.8988 observed; assists 0.8849 vs 0.8849; 2025-26 points 0.8989 vs 0.8948, assists 0.8834 vs 0.8836; 2026-27 points 0.9027 vs 0.8999, assists 0.8788 vs 0.8770. The 2023-24 H2 points gap is 1.29 pp.
- Pair and stack unit: one-game, one leg per player for stacks (random points/assists slot if both eligible); pair analysis includes both stats and separates same-player pairs.
- Clustering and inference: game-clustered and date-clustered percentile bootstraps (1,000 draws for main pair/stack cells; 800-1,000 draws for pooled tests and EV dates; 500 draws for EV-by-season and break-even empirical CIs). BH and Holm adjustments are reported for the planned test families.
- Fee formula: fee-adjusted profit per contract = `y - a - 0.07*a*(1-a)`, where `a` is the pre-fee fill price expressed as probability per $1 payout. ROI divides by all-in cost `a + 0.07*a*(1-a)`.
- Exposure proxy (prior-only): top-6 forwards by within-team prior TOI or top-5 skaters by within-team prior PP share as the PP1 proxy. True line combinations are not in the allowed inputs; linemate = same-team top-6F pair proxy.

## 1. Pairwise decomposition (pooled OOS 2024-25 to 2026-27)

Date-clustered 95% bootstrap CIs; pooled over 3,169 games and 5.4M pairs.

| Pair structure | Pairs | Games | Obs joint | Independent product | Lift | 95% CI (date) | p | BH | Holm |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| Same player (points+assists) | 73,791 | 3,169 | 0.8509 | 0.7952 | 1.0700 | [1.0658, 1.0741] | 0.0025 | 0.012 | 0.012 |
| Same team, both top-6F (linemate proxy) | 24,525 | 2,824 | 0.8232 | 0.8145 | 1.0107 | [0.9986, 1.0237] | 0.082 | 0.137 | 0.247 |
| Same team, other high (PP1/other) | 225,775 | 3,169 | 0.8273 | 0.8208 | 1.0079 | [1.0000, 1.0153] | 0.050 | 0.125 | 0.200 |
| Same team, other (bottom-6/D) | 2,283,859 | 3,169 | 0.7939 | 0.7912 | 1.0034 | [0.9982, 1.0088] | 0.180 | 0.225 | 0.360 |
| Opponent | 2,685,191 | 3,169 | 0.7923 | 0.7942 | 0.9976 | [0.9925, 1.0028] | 0.419 | 0.419 | 0.419 |

Season-by-season pair lifts are noisy and mixed for teammate cells: same-team other-high was -2.6% in 2023-24 H2, +1.75% in 2024-25, -0.4% in 2025-26, +1.19% in 2026-27; same-team top-6F was -2.2%, +0.85%, +0.98%, +1.86%. Opponent lift was 0.981, 1.000, 0.996, 0.995 across the four seasons. Same-player lift was consistently +5.7% to +7.3%.

## 2. Same-game all-NO k-leg stacks vs independent product

Random k-subsets of eligible players within each game; observed joint hit rate / mean independent product. Pooled OOS 2024-25 to 2026-27, date-clustered CI:

| k | Stacks | Obs joint | Independent product | Lift | 95% CI (date) | 95% CI (game) | p | BH | Holm |
|---:|---:|---:|---:|---:|---|---|---:|---:|---:|
| 3 | 110,915 | 0.7089 | 0.7061 | 1.0039 | [0.9957, 1.0127] | [0.9951, 1.0119] | 0.398 | 0.398 | 0.398 |
| 5 | 110,915 | 0.5694 | 0.5602 | 1.0165 | [1.0033, 1.0292] | [1.0031, 1.0296] | 0.012 | 0.014 | 0.024 |
| 8 | 110,915 | 0.4193 | 0.3954 | 1.0603 | [1.0405, 1.0833] | [1.0386, 1.0830] | 0.002 | 0.003 | 0.012 |
| 12 | 110,915 | 0.2892 | 0.2484 | 1.1639 | [1.1268, 1.1952] | [1.1311, 1.2008] | 0.002 | 0.003 | 0.012 |
| 16 | 110,915 | 0.2038 | 0.1565 | 1.3026 | [1.2494, 1.3547] | [1.2490, 1.3616] | 0.002 | 0.003 | 0.012 |
| 20 | 110,915 | 0.1487 | 0.0982 | 1.5136 | [1.4325, 1.5963] | [1.4332, 1.5940] | 0.002 | 0.003 | 0.012 |

Season-by-season OOS (date-clustered 95% CIs; the 24-test family has BH/Holm adjustment):

| Season | k=3 | k=5 | k=8 | k=12 | k=16 | k=20 |
|---|---:|---:|---:|---:|---:|---:|
| 2023-24 H2 (burn-in) | 0.986 [0.969, 1.002] | 0.989 [0.964, 1.014] | 1.008 [0.967, 1.049] | 1.082 [1.014, 1.147] | 1.169 [1.074, 1.271] | 1.335 [1.190, 1.481] |
| 2024-25 | 1.013 [0.998, 1.026] | 1.032 [1.011, 1.054] | 1.086 [1.051, 1.124] | 1.174 [1.117, 1.230] | 1.327 [1.242, 1.410] | 1.548 [1.422, 1.683] |
| 2025-26 | 1.002 [0.989, 1.014] | 1.018 [0.997, 1.039] | 1.059 [1.029, 1.092] | 1.154 [1.101, 1.210] | 1.282 [1.205, 1.360] | 1.489 [1.368, 1.608] |
| 2026-27 | 0.992 [0.973, 1.012] | 1.013 [0.982, 1.046] | 1.053 [1.005, 1.104] | 1.136 [1.056, 1.219] | 1.299 [1.171, 1.429] | 1.536 [1.329, 1.764] |

Reading: k<=5 is close to independence (lift 1.004-1.017), while k>=8 has clear, stable exposed-data uplift that grows with k and is pooled/BH significant. The 2023-24 H2 lower k=3-5 values follow from the 1.3 pp marginal NO overprediction noted above; the three later OOS seasons are well calibrated and stable at k=12-20.

## 3. Structural decomposition of excess correlation

### 3.1 Same-team concentration vs balanced (pooled OOS, date-clustered)

| k | Balanced (<75% one team) lift [CI] | Same-team high concentration (>=75%) lift [CI] | Low-total (<=5.5) lift [CI] | High-total (>=6.5) lift [CI] |
|---:|---|---|---|---|
| 12 | 1.162 [1.128, 1.197] | 1.193 [1.142, 1.241] | 1.202 [1.147, 1.259] | 1.138 [1.091, 1.187] |
| 16 | 1.300 [1.242, 1.352] | 1.452 [1.327, 1.572] | 1.355 [1.266, 1.450] | 1.264 [1.186, 1.341] |
| 20 | 1.513 [1.434, 1.588] | 1.649 [1.148, 2.197] | 1.593 [1.456, 1.733] | 1.449 [1.337, 1.561] |

Season-level patterns agree in direction: concentrated stacks have more same-team pairs and higher lift; low-total games have modestly higher lift than high-total games in 2024-25 and 2025-26 (e.g., k=16: 1.359 vs 1.326; 1.362 vs 1.220; 2026-27 early-only totals: 1.759 vs 1.077, but only 148 games with totals). High-concentration k=20 cells are sparse (pooled n=227, CI [1.15, 2.20]).

### 3.2 Top-6/PP1 vs bottom-6/defensemen (homogeneous stacks, pooled OOS)

| Pool | k=3 | k=5 | k=8 | k=12 | k=16 | k=20 |
|---|---:|---:|---:|---:|---:|---:|
| High exposure only (top-6F or PP1 proxy) | 1.005 [0.994, 1.016] | 1.036 [1.017, 1.055] | 1.114 [1.084, 1.144] | n/a (~10 high skaters/game) | n/a | n/a |
| Low exposure only (bottom-6/D) | 1.007 [0.997, 1.015] | 1.020 [1.006, 1.035] | 1.077 [1.052, 1.101] | 1.189 [1.149, 1.234] | 1.381 [1.309, 1.449] | 1.643 [1.534, 1.757] |

High-exposure legs have stronger per-k dependence at equal k (k=8: 1.114 vs 1.077; difference ~3.5%), but the high-skater pool is too small (about 10 per game) to build k>=12 same-game stacks from high-exposure players only. Low-exposure stacks still compound to 1.64x at k=20, showing that team scoring environment affects bottom-six and defensemen too. Linemate/PP1-specific pair signals are not separately significant after BH/Holm; the stack effect comes from the many same-team pairs.

## 4. OOS joint-hit calibration: Gaussian copula and Beta-binomial

Models were fit on prior scored seasons only and evaluated on 18,000 held-out stacks per season (3,000 per k) with date-clustered bootstrap differences vs independence.

| Test season | Train seasons | Copula const rho | Structured rho params [b0,b1,b2,b3,b4] | Beta-binomial s (rho-equiv) |
|---|---|---:|---|---|
| 2024-25 | 2023-24 H2 | 0.0235 | [0.0306, 0.0773, -0.0500 (bound), 0.0134, -0.0158] | 85.57 (0.0116) |
| 2025-26 | 2023-24 H2 + 2024-25 | 0.0451 | [0.0083, 0.1155, 0.1744, 0.0394, 0.0413] | 62.26 (0.0158) |
| 2026-27 | 2023-24 H2 + 2024-25 + 2025-26 | 0.0585 | [0.0336, 0.1251, -0.0167, 0.0439, 0.0212] | 58.31 (0.0169) |

Structured rho = b0 + b1*(same_team_pair_share-0.5) + b2*both_high_pair_share + b3*low_total + b4*high_total, clipped to [1e-5, 0.60]. The rho constant drifts upward as more training seasons are added; structured parameters are unstable and hit the lower bound in 2024-25, so prefer constant/structured as a small improvement, not a precise structural law.

| Test season | Model | Mean pred | Obs hit | Brier | Log-loss | ECE | dBrier vs indep [95% CI] | dLogloss vs indep [95% CI] |
|---|---|---:|---:|---:|---:|---:|---|---|
| 2024-25 | Independence | 0.3599 | 0.3938 | 0.19783 | 0.58349 | 0.0361 | - | - |
| 2024-25 | Copula struct | 0.3735 | 0.3938 | 0.19683 | 0.57970 | 0.0233 | -0.00100 [-0.00147, -0.00058], p=.002 | -0.00379 [-0.00546, -0.00233] |
| 2024-25 | Beta-binomial | 0.3796 | 0.3938 | 0.19663 | 0.57901 | 0.0212 | -0.00119 [-0.00179, -0.00066], p=.002 | -0.00447 [-0.00646, -0.00268] |
| 2025-26 | Independence | 0.3614 | 0.3933 | 0.19678 | 0.57993 | 0.0323 | - | - |
| 2025-26 | Copula struct | 0.3875 | 0.3933 | 0.19551 | 0.57561 | 0.0097 | -0.00127 [-0.00207, -0.00049], p=.004 | -0.00431 [-0.00692, -0.00181] |
| 2025-26 | Beta-binomial | 0.3872 | 0.3933 | 0.19553 | 0.57566 | 0.0094 | -0.00125 [-0.00204, -0.00047] | -0.00427 [-0.00680, -0.00182] |
| 2026-27 | Independence | 0.3604 | 0.3873 | 0.19689 | 0.58061 | 0.0307 | - | - |
| 2026-27 | Copula struct | 0.3795 | 0.3873 | 0.19578 | 0.57643 | 0.0143 | -0.00111 [-0.00192, -0.00029], p=.004 | -0.00418 [-0.00705, -0.00150] |
| 2026-27 | Beta-binomial | 0.3877 | 0.3873 | 0.19581 | 0.57651 | 0.0127 | -0.00108 [-0.00216, +0.000010], p=.054 | -0.00411 [-0.00777, -0.00063] |

Reliability curve summary: independence ECE 0.030-0.036; copula-structured ECE 0.010-0.023; Beta-binomial 0.009-0.021. All models still underpredict the mean stack hit rate by 0.4-2.0 pp; low predicted-probability bins (0.05-0.20) are underpredicted most (e.g., 2024-25 0.05-0.10 bin: mean pred 0.089 vs observed 0.141 for copula const; 0.10-0.15: 0.124 vs 0.158). So the direction is validated OOS and proper scores improve significantly, but tail calibration is not exact. Per-k Brier/log-loss tables are in `fbq003_copula_oos.csv`.

## 5. Empirical RFQ concentration markup surface

Fit on `corr_rfq_concentration.csv` after filters (`credible=True`, `fill_fair_a>0`, `conc_n>=2`, exclude Nov 28-29 2026): **n=133 fills, 13 slate dates**; median pre-fee fill/fair 0.672 (median markup 1.49x); max observed `conc_max_game=16`. Primary OLS on `log(fill_fair_prefee)` with slate-date clustered SE (R^2=0.621):

| Variable | Coef | SE (date-cluster) | p |
|---|---:|---:|---:|
| Intercept | +0.564 | 0.614 | 0.377 |
| `conc_max_game` (legs in most-loaded game) | **-0.1246** | 0.0194 | 3.3e-5 |
| `conc_pair_share` | -0.322 | 0.628 | 0.617 |
| `log(n_legs)` | +0.319 | 0.191 | 0.120 |
| `log(posted_mult)` | -0.331 | 0.134 | 0.030 |
| `post_rule` (Dec 9 requote rule) | +0.241 | 0.192 | 0.233 |

Interpretation: each extra leg in the most-loaded game lowers fill/fair pre-fee by about 11.7% (markup multiplies by ~1.13), all else equal. Higher posted multiples have lower fill/fair (bigger markup). `conc_pair_share` adds nothing significant once `conc_max_game` is present (the two are correlated). The max-only model `M_max_prefee` gives nearly identical coefficients (`conc_max_game` -0.1298, SE 0.0182, R^2 0.620). Predictions use `post_rule=1` (current post-rule environment) and clip fill/fair to [0.003, 1.5]. Stress scenarios multiply markup by 1.25x, 1.50x, 2.00x (i.e., divide fill/fair by the stress factor).

## 6. OOS EV for 2-game and 3-game all-NO stacks targeting 50x-1000x

Simulation: 406 dates (2-game) / 382 dates (3-game) across 2024-25 to 2026-27; 6 tickets per date per cell; legs drawn round-robin across G games to match target posted multiple (one leg per player; both points and assists eligible), then the concentration markup surface is applied. Base posted price is the model independent product; `a = p_ind * markup_surface * stress`; fee = 0.07*a*(1-a); expected profit uses prior-trained structured copula P_hat; realized profit uses held-out game outcomes y.

Break-even markup ceiling `m_max` solves `mean(P) - m*mean(a0) - 0.07*m*mean(a0) - 0.07*m^2*mean(a0^2) = 0`; break-even fill/fair floor = 1/m_max. (Model uses P_hat; empirical uses observed OOS hit rate; CI is date-cluster bootstrap of the empirical ceiling.)

| G | Target | Legs | Max legs/game | Actual mult | Fill/fair surface | Markup surface | Break-even m (model) | Break-even m empirical [95% CI] | Break-even fill floor model/emp | Exp ROI surface [CI] | Realized ROI surface [CI] |
|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---|
| 2 | 50x | 33.3 | 16.9 | 50.0x | 0.196 | 5.19x | 1.392x | 1.439x [1.122, 1.747] | 0.719 / 0.695 | -73.0% [-73.4, -72.7] | -72.1% [-78.1, -65.6] |
| 2 | 250x | 47.1 | 23.8 | 249.9x | 0.055 | 18.76x | 2.002x | 2.777x [1.627, 3.881] | 0.500 / 0.360 | -89.3% [-89.5, -89.0] | -85.1% [-90.8, -79.4] |
| 2 | 500x | 53.0 | 26.8 | 500.4x | 0.031 | 32.98x | 2.414x | 4.986x [3.067, 7.097] | 0.414 / 0.201 | -92.6% [-92.8, -92.4] | -84.8% [-90.7, -77.8] |
| 2 | 1000x | 58.8 | 29.7 | 1000.4x | 0.018 | 57.89x | 2.960x | 6.131x [3.065, 9.784] | 0.338 / 0.163 | -94.9% [-95.0, -94.7] | -89.4% [-94.7, -83.3] |
| 3 | 50x | 33.4 | 11.5 | 50.0x | 0.408 | 2.47x | 1.228x | 1.346x [0.999, 1.735] | 0.814 / 0.743 | -50.2% [-50.6, -49.7] | -45.4% [-59.4, -28.8] |
| 3 | 250x | 47.1 | 16.0 | 250.4x | 0.151 | 6.70x | 1.594x | 1.529x [0.713, 2.345] | 0.627 / 0.654 | -76.1% [-76.5, -75.7] | -77.1% [-87.8, -63.6] |
| 3 | 500x | 53.0 | 18.0 | 499.9x | 0.098 | 10.39x | 1.829x | 3.257x [1.425, 5.294] | 0.547 / 0.307 | -82.4% [-82.8, -82.0] | -68.6% [-84.4, -47.1] |
| 3 | 1000x | 58.9 | 20.0 | 1000.8x | 0.063 | 16.16x | 2.129x | 4.889x [2.037, 8.150] | 0.470 / 0.205 | -86.8% [-87.1, -86.5] | -69.7% [-87.4, -49.3] |

**Exact break-even markup ceiling:** the model ceiling is **1.23x-2.96x**; the empirical ceiling is **1.35x-6.13x** (point estimates). Even the upper 95% CI of the empirical break-even ceiling (max 9.78x for 2-game 1000x), is far below the surface markup in each cell (5.19x, 18.76x, 32.98x, 57.89x, 2.47x, 6.70x, 10.39x, 16.16x). In other words, the surface markup exceeds the break-even ceiling by at least 1.8x in the best cell (3-game 50x: 2.47 vs 1.35) and by 6x-18x at larger targets.

Stress scenarios realized fee-adjusted ROI (all negative; expected ROI similarly negative):

| G | Target | Surface | 1.25x markup | 1.50x markup | 2.00x markup |
|---:|---:|---:|---:|---:|---:|
| 2 | 50x | -72.1% | -77.6% | -81.3% | -86.0% |
| 2 | 250x | -85.1% | -88.1% | -90.1% | -92.5% |
| 2 | 500x | -84.8% | -87.8% | -89.9% | -92.4% |
| 2 | 1000x | -89.4% | -91.5% | -92.9% | -94.7% |
| 3 | 50x | -45.4% | -56.3% | -63.5% | -72.6% |
| 3 | 250x | -77.1% | -81.7% | -84.7% | -88.5% |
| 3 | 500x | -68.6% | -74.9% | -79.1% | -84.3% |
| 3 | 1000x | -69.7% | -75.8% | -79.8% | -84.8% |

Season breakdown (surface, realized ROI; all date-clustered 95% CIs exclude zero): 3-game 50x is -40.7% 2024-25, -49.0% 2025-26, -48.2% 2026-27; 2-game 50x is -71.4%, -70.3%, -77.6%. Larger targets are -75% to -100%.

### Exposed-data counterfactual: if you could buy at the independent product price

At base price = independent product (no markup), the correlation uplift does show positive expected EV (before markup). Fee-adjusted expected ROI at independence price, model/empirical:
- 2-game: 50x +39.1% / +43.8% (realized CI [13.1%, 76.3%]); 250x +100.2% / +177.5% [81.7%, 292.5%]; 500x +141.4% / +398.3% [187.4%, 627.6%]; 1000x +196.0% / +512.9% [206.5%, 860.1%].
- 3-game: 50x +22.8% / +34.6% (CI [-2.4%, 77.3%]); 250x +59.4% / +52.9% [-28.6%, 144.8%]; 500x +82.9% / +225.6% [62.7%, 430.0%]; 1000x +112.9% / +388.8% [144.1%, 714.9%].

So the exposed correlation uplift is large enough to look attractive only when the ticket can be bought at (or near) the independent product-of-legs price. The empirical maker markup is several times larger than the break-even ceiling and removes all of it.

## 7. Multiplicity, what worked, what failed

**Multiplicity:** Pooled stack k-family (6 tests): k=3 p=0.398 (BH 0.398, Holm 0.398); k=5 p=0.012 (BH 0.014, Holm 0.024); k=8-20 p=0.002 (BH 0.003, Holm 0.012). Seasonal 24-test family: k>=8 cells survive BH (q=0.004) and Holm (q=0.048) in 2024-25, 2025-26, 2026-27; 2023-24 H2 k=12/20 survive at q=0.18/0.048 Holm due fewer games and marginal drift. Pair pooled family: same-player survives BH/Holm (0.012); teammate/linemate cells do not (BH 0.125-0.225).

**What worked:**
- Same-game all-NO correlation is real in exposed outcomes and stable season-by-season OOS from k=8 upward; k=20 lift 1.51x [1.43, 1.60].
- Decomposition is consistent: opponents ~1.00; same-player +7.0%; top-6/PP1 high-exposure stacks have stronger per-k lift than bottom-6/D at k=8; low-total games have modestly higher lift than high-total; team concentration raises k>=12 lift.
- Gaussian-copula and Beta-binomial joint models improve OOS Brier by ~0.001 and log-loss by ~0.004 with date-clustered CIs excluding zero in all three OOS seasons, and cut ECE by roughly half to two-thirds.

**What failed:**
- Team/linemate pair effects are too small/noisy to survive multiplicity on their own; the stack effect is a compounding many-pair result, not a strong line-level signal.
- The joint models still under-calibrate high-k tails and under-predict high-k ticket lift (copula structured model lift 2.14-3.17x vs empirical 2.97-6.56x on 2-game tickets), and structured rho parameters are unstable across training windows.
- Most importantly, after the empirical RFQ concentration markup (2.47x-57.9x), no 2-game or 3-game all-NO stack at 50x-1000x has positive OOS fee-adjusted EV, even before stress multipliers. Realized ROI is negative in every cell and every OOS season; every date-clustered 95% CI excludes zero.

**Confidence statement:** High confidence that same-game all-NO correlation exists and compounds with k; medium confidence in its exact structural attribution; high confidence that observed maker concentration markup eliminates the edge under the empirical surface, with medium overall confidence because high-max-game markup predictions are extrapolated beyond the observed range and the synthetic line universe differs from real Kalshi tickers.

## 8. Recommendation / next extrapolation hook

Do not use same-game all-NO stack correlation as a standalone trading edge at observed RFQ fills. If these stacks are priced or built for other reasons, credit correlation only in the exposed model probability (e.g., roughly 1.5x at k=20), require pre-fee fill/fair at or above the break-even floor (model floor 0.81 for 3-game 50x, falling to 0.34-0.55 at larger targets), and treat the observed surface (0.41 at 3-game 50x, 0.20 at 2-game 50x) as far below break-even.

Next hook: replace synthetic p-range lines with actual Kalshi/odds ask quotes and ticker coverage; collect RFQ fills with `conc_max_game >= 18` and all-NHL same-game tickets to measure the markup surface outside the current extrapolation; test whether same-player points+assists pairs (pair lift +7.0%) and mixed one-per-player construction change break-even enough to matter; and validate the copula high-k tail with more seasons/real lines.

## Output files

Main report and JSON: `fbq003_nhl_same_game_stacks.md`, `fbq003_nhl_same_game_stacks.json`. Supporting outputs: `fbq003_legs.parquet`, `fbq003_marginal_calibration.csv`, `fbq003_marginal_reliability.csv`, `fbq003_marginal_model_meta.json`, `fbq003_pair_stats.csv`, `fbq003_pair_pooled_oos.csv`, `fbq003_stack_stats.csv`, `fbq003_stack_pooled_oos.csv`, `fbq003_exposure_stack_stats.csv`, `fbq003_copula_oos.csv`, `fbq003_copula_fit.json`, `fbq003_joint_reliability.csv`, `fbq003_markup_surface.json`, `fbq003_markup_surface_coefs.csv`, `fbq003_ev_summary.csv`, `fbq003_breakeven.csv`, `fbq003_ev_tickets.csv`, `fbq003_ev_by_season.csv`, `fbq003_naive_roi.csv`. Scripts: `fbq003_nhl_same_game_stacks.py`, `fbq003_supplement.py`, `fbq003_pooled_stack.py`, `fbq003_write_summary.py`.
