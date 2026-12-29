# FBQ-307 Heterogeneous C-Vine / D-Vine Pair-Copula for Mixed-Direction Parlays

## Hypothesis
A heterogeneous pair-copula decomposition (C-Vine star / D-Vine path) assigning each parlay edge its own best-fitting bivariate copula (Clayton, Gumbel, Gaussian, Frank), selected on train folds by AIC with shrinkage toward independence, outperforms independence, an empirical-shrinkage Gaussian copula, a single-family Clayton/Gumbel copula, and an empirical-lift baseline on OOS joint log-loss, Brier, calibration, and fee-adjusted ticket ROI for K=3,4,5 mixed-direction NBA parlays.

## Data
Read-only inputs: `fs_nba_base.parquet` (NBA player-stat-game lines, no-vig over probabilities, outcomes); `fs_nhl_dataset.parquet` (NHL outcomes; the derived file carries no marginal prop prices, so NBA is the primary panel); `data/real_kalshi_combos.jsonl` (descriptive haircut distribution only, read-only). Nov 28-29 excluded. No SQLite is opened, no live APIs called, no secrets read or written.

## Folds
F1: train 2023-24 -> test 2024-25. F2: train 2023-24+2024-25 -> test 2025-26. Strict chronological walk-forward; zero gid overlap between train and test asserted; all statistics computed strictly from prior dates.

## Models
1) Independence prod(p_i); 2) Empirical-shrinkage Gaussian copula (per-edge rho moment-matched, correlation matrix shrunk toward identity); 3) Single-family Clayton/Gumbel (best by train BIC); 4) Heterogeneous C-Vine (star) / D-Vine (path) pair-copula, per-edge family selection by train AIC with shrinkage toward independence, joint hit-probability by deterministic Monte Carlo simulation; 5) Direct empirical lift lookup (train bin, shrinkage toward independence).

## Descriptive haircut (`data/real_kalshi_combos.jsonl`, read-only)
n=459 median=0.004699999999999999 mean=0.028899835965499075 q10=0.001 q90=0.06739999999999997. Tested haircuts H in [0.7705, 0.85, 0.966].

## Results (OOS, pooled across folds)
| Fold | Struct | K | Model | n | log-loss | dLL vs market | Brier | ECE | cal slope |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | A | 3 | independence | 67 | 0.54189 | +0.00000 | 0.17919 | 0.07502 | 0.298 |
| F1 | A | 3 | gaussian_shrink | 67 | 0.54198 | +0.00010 | 0.17919 | 0.05993 | 0.304 |
| F1 | A | 3 | single_family | 67 | 0.54566 | +0.00377 | 0.18041 | 0.03775 | 0.334 |
| F1 | A | 3 | vine_D | 67 | 0.55238 | +0.01049 | 0.18315 | 0.05012 | 0.244 |
| F1 | A | 3 | vine_C | 67 | 0.55238 | +0.01049 | 0.18315 | 0.05012 | 0.244 |
| F1 | A | 3 | empirical_lift | 67 | 0.53617 | -0.00572 | 0.17717 | 0.04855 | 0.401 |
| F1 | A | 4 | independence | 67 | 0.44068 | +0.00000 | 0.13550 | 0.01440 | 0.223 |
| F1 | A | 4 | gaussian_shrink | 67 | 0.44016 | -0.00052 | 0.13535 | 0.00821 | 0.231 |
| F1 | A | 4 | single_family | 67 | 0.45231 | +0.01163 | 0.13902 | 0.06313 | 0.282 |
| F1 | A | 4 | vine_D | 67 | 0.44301 | +0.00234 | 0.13616 | 0.02736 | 0.217 |
| F1 | A | 4 | vine_C | 67 | 0.44301 | +0.00234 | 0.13616 | 0.02736 | 0.217 |
| F1 | A | 4 | empirical_lift | 67 | 0.43030 | -0.01038 | 0.13355 | 0.03810 | 0.127 |
| F1 | A | 5 | independence | 66 | 0.32885 | +0.00000 | 0.09292 | 0.01542 | 0.260 |
| F1 | A | 5 | gaussian_shrink | 66 | 0.32836 | -0.00049 | 0.09278 | 0.00944 | 0.269 |
| F1 | A | 5 | single_family | 66 | 0.32970 | +0.00086 | 0.09276 | 0.03411 | 0.294 |
| F1 | A | 5 | vine_D | 66 | 0.33515 | +0.00631 | 0.09382 | 0.05934 | 0.310 |
| F1 | A | 5 | vine_C | 66 | 0.33515 | +0.00631 | 0.09382 | 0.05934 | 0.310 |
| F1 | A | 5 | empirical_lift | 66 | 0.32228 | -0.00656 | 0.09337 | 0.01739 | 0.071 |
| F1 | B | 4 | independence | 92 | 0.54292 | +0.00000 | 0.17806 | 0.06247 | 0.199 |
| F1 | B | 4 | gaussian_shrink | 92 | 0.54084 | -0.00208 | 0.17744 | 0.06057 | 0.203 |
| F1 | B | 4 | single_family | 92 | 0.53380 | -0.00912 | 0.17515 | 0.02949 | 0.240 |
| F1 | B | 4 | vine_D | 92 | 0.53687 | -0.00605 | 0.17623 | 0.03225 | 0.162 |
| F1 | B | 4 | vine_C | 92 | 0.53687 | -0.00605 | 0.17623 | 0.03225 | 0.162 |
| F1 | B | 4 | empirical_lift | 92 | 0.55454 | +0.01162 | 0.18171 | 0.09300 | -0.243 |
| F1 | B | 5 | independence | 58 | 0.40309 | +0.00000 | 0.11957 | 0.03533 | 0.068 |
| F1 | B | 5 | gaussian_shrink | 58 | 0.40138 | -0.00171 | 0.11923 | 0.04967 | 0.072 |
| F1 | B | 5 | single_family | 58 | 0.40577 | +0.00268 | 0.12043 | 0.03726 | 0.085 |
| F1 | B | 5 | vine_D | 58 | 0.41733 | +0.01424 | 0.12403 | 0.07083 | 0.085 |
| F1 | B | 5 | vine_C | 58 | 0.41733 | +0.01424 | 0.12403 | 0.07083 | 0.085 |
| F1 | B | 5 | empirical_lift | 58 | 0.43971 | +0.03662 | 0.12768 | 0.08475 | -0.211 |
| F1 | C | 3 | independence | 42 | 0.67903 | +0.00000 | 0.23786 | 0.12649 | 0.226 |
| F1 | C | 3 | gaussian_shrink | 42 | 0.67149 | -0.00754 | 0.23535 | 0.11615 | 0.236 |
| F1 | C | 3 | single_family | 42 | 0.63681 | -0.04222 | 0.22233 | 0.02222 | 0.285 |
| F1 | C | 3 | vine_D | 42 | 0.64956 | -0.02947 | 0.22745 | 0.07222 | 0.057 |
| F1 | C | 3 | vine_C | 42 | 0.64956 | -0.02947 | 0.22745 | 0.07222 | 0.057 |
| F1 | C | 3 | empirical_lift | 42 | 0.65150 | -0.02753 | 0.22822 | 0.04523 | -0.219 |
| F1 | C | 4 | independence | 42 | 0.57489 | +0.00000 | 0.18894 | 0.09784 | 0.489 |
| F1 | C | 4 | gaussian_shrink | 42 | 0.56795 | -0.00694 | 0.18714 | 0.09822 | 0.508 |
| F1 | C | 4 | single_family | 42 | 0.54369 | -0.03120 | 0.17968 | 0.02494 | 0.605 |
| F1 | C | 4 | vine_D | 42 | 0.55500 | -0.01989 | 0.18345 | 0.07341 | 0.429 |
| F1 | C | 4 | vine_C | 42 | 0.55500 | -0.01989 | 0.18345 | 0.07341 | 0.429 |
| F1 | C | 4 | empirical_lift | 42 | 0.55898 | -0.01591 | 0.18392 | 0.05194 | 0.023 |
| F1 | C | 5 | independence | 42 | 0.52220 | +0.00000 | 0.16199 | 0.10244 | 0.577 |
| F1 | C | 5 | gaussian_shrink | 42 | 0.51263 | -0.00957 | 0.16020 | 0.10122 | 0.592 |
| F1 | C | 5 | single_family | 42 | 0.48790 | -0.03430 | 0.15465 | 0.06547 | 0.677 |
| F1 | C | 5 | vine_D | 42 | 0.48649 | -0.03571 | 0.15412 | 0.06210 | 0.422 |
| F1 | C | 5 | vine_C | 42 | 0.48649 | -0.03571 | 0.15412 | 0.06210 | 0.422 |
| F1 | C | 5 | empirical_lift | 42 | 0.55648 | +0.03428 | 0.16671 | 0.13080 | -0.144 |
| F2 | A | 3 | independence | 67 | 0.63662 | +0.00000 | 0.22060 | 0.08296 | 0.271 |
| F2 | A | 3 | gaussian_shrink | 67 | 0.63516 | -0.00147 | 0.22008 | 0.07971 | 0.274 |
| F2 | A | 3 | single_family | 67 | 0.62880 | -0.00783 | 0.21775 | 0.06352 | 0.283 |
| F2 | A | 3 | vine_D | 67 | 0.62316 | -0.01347 | 0.21564 | 0.03197 | 0.193 |
| F2 | A | 3 | vine_C | 67 | 0.62316 | -0.01347 | 0.21564 | 0.03197 | 0.193 |
| F2 | A | 3 | empirical_lift | 67 | 0.63673 | +0.00011 | 0.21986 | 0.08710 | 0.019 |
| F2 | A | 4 | independence | 67 | 0.44556 | +0.00000 | 0.13719 | 0.02585 | 0.171 |
| F2 | A | 4 | gaussian_shrink | 67 | 0.44494 | -0.00062 | 0.13702 | 0.02103 | 0.174 |
| F2 | A | 4 | single_family | 67 | 0.44639 | +0.00083 | 0.13741 | 0.02555 | 0.190 |
| F2 | A | 4 | vine_D | 67 | 0.44284 | -0.00272 | 0.13632 | 0.01443 | 0.291 |
| F2 | A | 4 | vine_C | 67 | 0.44284 | -0.00272 | 0.13632 | 0.01443 | 0.291 |
| F2 | A | 4 | empirical_lift | 67 | 0.41476 | -0.03080 | 0.12903 | 0.03280 | 0.215 |
| F2 | A | 5 | independence | 66 | 0.44092 | +0.00000 | 0.13181 | 0.07947 | 0.262 |
| F2 | A | 5 | gaussian_shrink | 66 | 0.43758 | -0.00334 | 0.13122 | 0.05877 | 0.270 |
| F2 | A | 5 | single_family | 66 | 0.42794 | -0.01298 | 0.12936 | 0.09174 | 0.283 |
| F2 | A | 5 | vine_D | 66 | 0.41847 | -0.02245 | 0.12698 | 0.01768 | 0.234 |
| F2 | A | 5 | vine_C | 66 | 0.41847 | -0.02245 | 0.12698 | 0.01768 | 0.234 |
| F2 | A | 5 | empirical_lift | 66 | 0.38144 | -0.05948 | 0.12099 | 0.07812 | 0.128 |
| F2 | B | 4 | independence | 101 | 0.49297 | +0.00000 | 0.15725 | 0.03693 | 0.475 |
| F2 | B | 4 | gaussian_shrink | 101 | 0.49169 | -0.00128 | 0.15685 | 0.03137 | 0.490 |
| F2 | B | 4 | single_family | 101 | 0.49012 | -0.00286 | 0.15614 | 0.01064 | 0.619 |
| F2 | B | 4 | vine_D | 101 | 0.49021 | -0.00276 | 0.15623 | 0.03333 | 0.556 |
| F2 | B | 4 | vine_C | 101 | 0.49021 | -0.00276 | 0.15623 | 0.03333 | 0.556 |
| F2 | B | 4 | empirical_lift | 101 | 0.51019 | +0.01722 | 0.16188 | 0.08667 | -0.146 |
| F2 | B | 5 | independence | 49 | 0.57576 | +0.00000 | 0.18500 | 0.11738 | 0.730 |
| F2 | B | 5 | gaussian_shrink | 49 | 0.56804 | -0.00772 | 0.18335 | 0.11044 | 0.765 |
| F2 | B | 5 | single_family | 49 | 0.54199 | -0.03378 | 0.17698 | 0.07607 | 0.966 |
| F2 | B | 5 | vine_D | 49 | 0.52748 | -0.04828 | 0.17243 | 0.07772 | 0.406 |
| F2 | B | 5 | vine_C | 49 | 0.52594 | -0.04982 | 0.17193 | 0.03044 | 0.330 |
| F2 | B | 5 | empirical_lift | 49 | 0.59154 | +0.01577 | 0.18827 | 0.08380 | -1.437 |
| F2 | C | 3 | independence | 33 | 0.44004 | +0.00000 | 0.13323 | 0.06685 | 0.031 |
| F2 | C | 3 | gaussian_shrink | 33 | 0.44410 | +0.00406 | 0.13464 | 0.11320 | 0.030 |
| F2 | C | 3 | single_family | 33 | 0.51137 | +0.07133 | 0.16210 | 0.18243 | 0.038 |
| F2 | C | 3 | vine_D | 33 | 0.46636 | +0.02631 | 0.14302 | 0.11793 | -0.163 |
| F2 | C | 3 | vine_C | 33 | 0.46636 | +0.02631 | 0.14302 | 0.11793 | -0.163 |
| F2 | C | 3 | empirical_lift | 33 | 0.50561 | +0.06557 | 0.15952 | 0.16165 | -0.866 |
| F2 | C | 4 | independence | 33 | 0.32490 | +0.00000 | 0.08738 | 0.05410 | -0.280 |
| F2 | C | 4 | gaussian_shrink | 33 | 0.32939 | +0.00449 | 0.08864 | 0.06429 | -0.294 |
| F2 | C | 4 | single_family | 33 | 0.37695 | +0.05205 | 0.10421 | 0.16416 | -0.347 |
| F2 | C | 4 | vine_D | 33 | 0.34036 | +0.01546 | 0.09189 | 0.07702 | -0.359 |
| F2 | C | 4 | vine_C | 33 | 0.34036 | +0.01546 | 0.09189 | 0.07702 | -0.359 |
| F2 | C | 4 | empirical_lift | 33 | 0.38655 | +0.06165 | 0.10889 | 0.13309 | -0.103 |
| F2 | C | 5 | independence | 33 | 0.16592 | +0.00000 | 0.03335 | 0.05980 | -0.037 |
| F2 | C | 5 | gaussian_shrink | 33 | 0.17262 | +0.00670 | 0.03453 | 0.06860 | -0.046 |
| F2 | C | 5 | single_family | 33 | 0.22516 | +0.05924 | 0.04660 | 0.12910 | -0.043 |
| F2 | C | 5 | vine_D | 33 | 0.20633 | +0.04041 | 0.04173 | 0.10657 | -0.158 |
| F2 | C | 5 | vine_C | 33 | 0.20633 | +0.04041 | 0.04173 | 0.10657 | -0.158 |
| F2 | C | 5 | empirical_lift | 33 | 0.21571 | +0.04979 | 0.04651 | 0.11566 | 0.001 |

## Fee-adjusted ticket ROI (proxy ask = independence product; bet if p_model > ask/H + exact fee)
| Fold | Struct | K | Model | H | fee | n_sel | ROI post-fee | BH q |
|---|---|---|---|---:|---|---:|---:|---:|---:|
| F1 | A | 3 | independence | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | A | 3 | independence | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F1 | A | 3 | independence | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F1 | A | 3 | independence | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F1 | A | 3 | independence | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F1 | A | 3 | independence | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F1 | A | 3 | gaussian_shrink | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | A | 3 | gaussian_shrink | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F1 | A | 3 | gaussian_shrink | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F1 | A | 3 | gaussian_shrink | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F1 | A | 3 | gaussian_shrink | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F1 | A | 3 | gaussian_shrink | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F1 | A | 3 | single_family | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | A | 3 | single_family | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F1 | A | 3 | single_family | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F1 | A | 3 | single_family | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F1 | A | 3 | single_family | 0.9660 | taker | 66 | -5.4383% | 1.0000 |
| F1 | A | 3 | single_family | 0.9660 | maker | 67 | -3.8969% | 1.0000 |
| F1 | A | 3 | vine_D | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | A | 3 | vine_D | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F1 | A | 3 | vine_D | 0.8500 | taker | 16 | -44.1907% | 1.0000 |
| F1 | A | 3 | vine_D | 0.8500 | maker | 35 | -24.9974% | 1.0000 |
| F1 | A | 3 | vine_D | 0.9660 | taker | 62 | -17.4080% | 1.0000 |
| F1 | A | 3 | vine_D | 0.9660 | maker | 67 | -3.8969% | 1.0000 |
| F1 | A | 3 | vine_C | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | A | 3 | vine_C | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F1 | A | 3 | vine_C | 0.8500 | taker | 16 | -44.1907% | 1.0000 |
| F1 | A | 3 | vine_C | 0.8500 | maker | 35 | -24.9974% | 1.0000 |
| F1 | A | 3 | vine_C | 0.9660 | taker | 62 | -17.4080% | 1.0000 |
| F1 | A | 3 | vine_C | 0.9660 | maker | 67 | -3.8969% | 1.0000 |
| F1 | A | 3 | empirical_lift | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | A | 3 | empirical_lift | 0.7705 | maker | 6 | +44.0130% | 1.0000 |
| F1 | A | 3 | empirical_lift | 0.8500 | taker | 22 | +32.1662% | 1.0000 |
| F1 | A | 3 | empirical_lift | 0.8500 | maker | 27 | +11.6653% | 1.0000 |
| F1 | A | 3 | empirical_lift | 0.9660 | taker | 35 | +16.4580% | 1.0000 |
| F1 | A | 3 | empirical_lift | 0.9660 | maker | 40 | +26.5620% | 1.0000 |
| F1 | A | 4 | independence | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | A | 4 | independence | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F1 | A | 4 | independence | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F1 | A | 4 | independence | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F1 | A | 4 | independence | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F1 | A | 4 | independence | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F1 | A | 4 | gaussian_shrink | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | A | 4 | gaussian_shrink | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F1 | A | 4 | gaussian_shrink | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F1 | A | 4 | gaussian_shrink | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F1 | A | 4 | gaussian_shrink | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F1 | A | 4 | gaussian_shrink | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F1 | A | 4 | single_family | 0.7705 | taker | 64 | -0.0526% | 1.0000 |
| F1 | A | 4 | single_family | 0.7705 | maker | 64 | +0.6516% | 1.0000 |
| F1 | A | 4 | single_family | 0.8500 | taker | 67 | +1.8018% | 1.0000 |
| F1 | A | 4 | single_family | 0.8500 | maker | 67 | +2.7527% | 1.0000 |
| F1 | A | 4 | single_family | 0.9660 | taker | 67 | +1.8018% | 1.0000 |
| F1 | A | 4 | single_family | 0.9660 | maker | 67 | +2.7527% | 1.0000 |
| F1 | A | 4 | vine_D | 0.7705 | taker | 1 | -100.0000% | 1.0000 |
| F1 | A | 4 | vine_D | 0.7705 | maker | 1 | -100.0000% | 1.0000 |
| F1 | A | 4 | vine_D | 0.8500 | taker | 28 | +23.6056% | 1.0000 |
| F1 | A | 4 | vine_D | 0.8500 | maker | 28 | +23.6056% | 1.0000 |
| F1 | A | 4 | vine_D | 0.9660 | taker | 61 | +14.8258% | 1.0000 |
| F1 | A | 4 | vine_D | 0.9660 | maker | 66 | +4.7030% | 1.0000 |
| F1 | A | 4 | vine_C | 0.7705 | taker | 1 | -100.0000% | 1.0000 |
| F1 | A | 4 | vine_C | 0.7705 | maker | 1 | -100.0000% | 1.0000 |
| F1 | A | 4 | vine_C | 0.8500 | taker | 28 | +23.6056% | 1.0000 |
| F1 | A | 4 | vine_C | 0.8500 | maker | 28 | +23.6056% | 1.0000 |
| F1 | A | 4 | vine_C | 0.9660 | taker | 61 | +14.8258% | 1.0000 |
| F1 | A | 4 | vine_C | 0.9660 | maker | 66 | +4.7030% | 1.0000 |
| F1 | A | 4 | empirical_lift | 0.7705 | taker | 36 | +58.4827% | 1.0000 |
| F1 | A | 4 | empirical_lift | 0.7705 | maker | 36 | +58.4827% | 1.0000 |
| F1 | A | 4 | empirical_lift | 0.8500 | taker | 42 | +34.3193% | 1.0000 |
| F1 | A | 4 | empirical_lift | 0.8500 | maker | 44 | +26.7963% | 1.0000 |
| F1 | A | 4 | empirical_lift | 0.9660 | taker | 48 | +16.1815% | 1.0000 |
| F1 | A | 4 | empirical_lift | 0.9660 | maker | 51 | +8.8512% | 1.0000 |
| F1 | A | 5 | independence | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | A | 5 | independence | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F1 | A | 5 | independence | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F1 | A | 5 | independence | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F1 | A | 5 | independence | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F1 | A | 5 | independence | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F1 | A | 5 | gaussian_shrink | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | A | 5 | gaussian_shrink | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F1 | A | 5 | gaussian_shrink | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F1 | A | 5 | gaussian_shrink | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F1 | A | 5 | gaussian_shrink | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F1 | A | 5 | gaussian_shrink | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F1 | A | 5 | single_family | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | A | 5 | single_family | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F1 | A | 5 | single_family | 0.8500 | taker | 64 | -4.8424% | 1.0000 |
| F1 | A | 5 | single_family | 0.8500 | maker | 64 | -4.8424% | 1.0000 |
| F1 | A | 5 | single_family | 0.9660 | taker | 66 | +4.7909% | 1.0000 |
| F1 | A | 5 | single_family | 0.9660 | maker | 66 | +4.9480% | 1.0000 |
| F1 | A | 5 | vine_D | 0.7705 | taker | 66 | +4.7909% | 1.0000 |
| F1 | A | 5 | vine_D | 0.7705 | maker | 66 | +4.9480% | 1.0000 |
| F1 | A | 5 | vine_D | 0.8500 | taker | 66 | +4.7909% | 1.0000 |
| F1 | A | 5 | vine_D | 0.8500 | maker | 66 | +4.9480% | 1.0000 |
| F1 | A | 5 | vine_D | 0.9660 | taker | 66 | +4.7909% | 1.0000 |
| F1 | A | 5 | vine_D | 0.9660 | maker | 66 | +4.9480% | 1.0000 |
| F1 | A | 5 | vine_C | 0.7705 | taker | 66 | +4.7909% | 1.0000 |
| F1 | A | 5 | vine_C | 0.7705 | maker | 66 | +4.9480% | 1.0000 |
| F1 | A | 5 | vine_C | 0.8500 | taker | 66 | +4.7909% | 1.0000 |
| F1 | A | 5 | vine_C | 0.8500 | maker | 66 | +4.9480% | 1.0000 |
| F1 | A | 5 | vine_C | 0.9660 | taker | 66 | +4.7909% | 1.0000 |
| F1 | A | 5 | vine_C | 0.9660 | maker | 66 | +4.9480% | 1.0000 |
| F1 | A | 5 | empirical_lift | 0.7705 | taker | 27 | +9.0561% | 1.0000 |
| F1 | A | 5 | empirical_lift | 0.7705 | maker | 27 | +9.0561% | 1.0000 |
| F1 | A | 5 | empirical_lift | 0.8500 | taker | 36 | +10.2449% | 1.0000 |
| F1 | A | 5 | empirical_lift | 0.8500 | maker | 36 | +10.2449% | 1.0000 |
| F1 | A | 5 | empirical_lift | 0.9660 | taker | 39 | +25.9849% | 1.0000 |
| F1 | A | 5 | empirical_lift | 0.9660 | maker | 39 | +25.9849% | 1.0000 |
| F1 | B | 4 | independence | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | B | 4 | independence | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F1 | B | 4 | independence | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F1 | B | 4 | independence | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F1 | B | 4 | independence | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F1 | B | 4 | independence | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F1 | B | 4 | gaussian_shrink | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | B | 4 | gaussian_shrink | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F1 | B | 4 | gaussian_shrink | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F1 | B | 4 | gaussian_shrink | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F1 | B | 4 | gaussian_shrink | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F1 | B | 4 | gaussian_shrink | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F1 | B | 4 | single_family | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | B | 4 | single_family | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F1 | B | 4 | single_family | 0.8500 | taker | 54 | +25.3552% | 1.0000 |
| F1 | B | 4 | single_family | 0.8500 | maker | 56 | +20.2912% | 1.0000 |
| F1 | B | 4 | single_family | 0.9660 | taker | 92 | +22.3689% | 1.0000 |
| F1 | B | 4 | single_family | 0.9660 | maker | 92 | +25.1399% | 1.0000 |
| F1 | B | 4 | vine_D | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | B | 4 | vine_D | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F1 | B | 4 | vine_D | 0.8500 | taker | 21 | -11.0853% | 1.0000 |
| F1 | B | 4 | vine_D | 0.8500 | maker | 22 | -15.8739% | 1.0000 |
| F1 | B | 4 | vine_D | 0.9660 | taker | 70 | +13.5130% | 1.0000 |
| F1 | B | 4 | vine_D | 0.9660 | maker | 87 | +21.4920% | 1.0000 |
| F1 | B | 4 | vine_C | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | B | 4 | vine_C | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F1 | B | 4 | vine_C | 0.8500 | taker | 21 | -11.0853% | 1.0000 |
| F1 | B | 4 | vine_C | 0.8500 | maker | 22 | -15.8739% | 1.0000 |
| F1 | B | 4 | vine_C | 0.9660 | taker | 70 | +13.5130% | 1.0000 |
| F1 | B | 4 | vine_C | 0.9660 | maker | 87 | +21.4920% | 1.0000 |
| F1 | B | 4 | empirical_lift | 0.7705 | taker | 20 | -100.0000% | 1.0000 |
| F1 | B | 4 | empirical_lift | 0.7705 | maker | 20 | -100.0000% | 1.0000 |
| F1 | B | 4 | empirical_lift | 0.8500 | taker | 27 | -27.7449% | 1.0000 |
| F1 | B | 4 | empirical_lift | 0.8500 | maker | 27 | -27.7449% | 1.0000 |
| F1 | B | 4 | empirical_lift | 0.9660 | taker | 51 | +33.6514% | 1.0000 |
| F1 | B | 4 | empirical_lift | 0.9660 | maker | 51 | +33.6514% | 1.0000 |
| F1 | B | 5 | independence | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | B | 5 | independence | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F1 | B | 5 | independence | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F1 | B | 5 | independence | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F1 | B | 5 | independence | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F1 | B | 5 | independence | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F1 | B | 5 | gaussian_shrink | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | B | 5 | gaussian_shrink | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F1 | B | 5 | gaussian_shrink | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F1 | B | 5 | gaussian_shrink | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F1 | B | 5 | gaussian_shrink | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F1 | B | 5 | gaussian_shrink | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F1 | B | 5 | single_family | 0.7705 | taker | 54 | +21.8139% | 1.0000 |
| F1 | B | 5 | single_family | 0.7705 | maker | 54 | +21.8139% | 1.0000 |
| F1 | B | 5 | single_family | 0.8500 | taker | 56 | +15.6926% | 1.0000 |
| F1 | B | 5 | single_family | 0.8500 | maker | 58 | +9.0075% | 1.0000 |
| F1 | B | 5 | single_family | 0.9660 | taker | 58 | +8.7113% | 1.0000 |
| F1 | B | 5 | single_family | 0.9660 | maker | 58 | +9.0075% | 1.0000 |
| F1 | B | 5 | vine_D | 0.7705 | taker | 58 | +8.7113% | 1.0000 |
| F1 | B | 5 | vine_D | 0.7705 | maker | 58 | +9.0075% | 1.0000 |
| F1 | B | 5 | vine_D | 0.8500 | taker | 58 | +8.7113% | 1.0000 |
| F1 | B | 5 | vine_D | 0.8500 | maker | 58 | +9.0075% | 1.0000 |
| F1 | B | 5 | vine_D | 0.9660 | taker | 58 | +8.7113% | 1.0000 |
| F1 | B | 5 | vine_D | 0.9660 | maker | 58 | +9.0075% | 1.0000 |
| F1 | B | 5 | vine_C | 0.7705 | taker | 58 | +8.7113% | 1.0000 |
| F1 | B | 5 | vine_C | 0.7705 | maker | 58 | +9.0075% | 1.0000 |
| F1 | B | 5 | vine_C | 0.8500 | taker | 58 | +8.7113% | 1.0000 |
| F1 | B | 5 | vine_C | 0.8500 | maker | 58 | +9.0075% | 1.0000 |
| F1 | B | 5 | vine_C | 0.9660 | taker | 58 | +8.7113% | 1.0000 |
| F1 | B | 5 | vine_C | 0.9660 | maker | 58 | +9.0075% | 1.0000 |
| F1 | B | 5 | empirical_lift | 0.7705 | taker | 22 | -13.7873% | 1.0000 |
| F1 | B | 5 | empirical_lift | 0.7705 | maker | 22 | -13.7873% | 1.0000 |
| F1 | B | 5 | empirical_lift | 0.8500 | taker | 23 | -17.8885% | 1.0000 |
| F1 | B | 5 | empirical_lift | 0.8500 | maker | 23 | -17.8885% | 1.0000 |
| F1 | B | 5 | empirical_lift | 0.9660 | taker | 23 | -17.8885% | 1.0000 |
| F1 | B | 5 | empirical_lift | 0.9660 | maker | 23 | -17.8885% | 1.0000 |
| F1 | C | 3 | independence | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | C | 3 | independence | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F1 | C | 3 | independence | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F1 | C | 3 | independence | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F1 | C | 3 | independence | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F1 | C | 3 | independence | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F1 | C | 3 | gaussian_shrink | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | C | 3 | gaussian_shrink | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F1 | C | 3 | gaussian_shrink | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F1 | C | 3 | gaussian_shrink | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F1 | C | 3 | gaussian_shrink | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F1 | C | 3 | gaussian_shrink | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F1 | C | 3 | single_family | 0.7705 | taker | 42 | +46.9450% | 1.0000 |
| F1 | C | 3 | single_family | 0.7705 | maker | 42 | +53.7216% | 1.0000 |
| F1 | C | 3 | single_family | 0.8500 | taker | 42 | +46.9450% | 1.0000 |
| F1 | C | 3 | single_family | 0.8500 | maker | 42 | +53.7216% | 1.0000 |
| F1 | C | 3 | single_family | 0.9660 | taker | 42 | +46.9450% | 1.0000 |
| F1 | C | 3 | single_family | 0.9660 | maker | 42 | +53.7216% | 1.0000 |
| F1 | C | 3 | vine_D | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | C | 3 | vine_D | 0.7705 | maker | 1 | -100.0000% | 1.0000 |
| F1 | C | 3 | vine_D | 0.8500 | taker | 16 | +15.7337% | 1.0000 |
| F1 | C | 3 | vine_D | 0.8500 | maker | 36 | +56.0401% | 1.0000 |
| F1 | C | 3 | vine_D | 0.9660 | taker | 42 | +46.9450% | 1.0000 |
| F1 | C | 3 | vine_D | 0.9660 | maker | 42 | +53.7216% | 1.0000 |
| F1 | C | 3 | vine_C | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | C | 3 | vine_C | 0.7705 | maker | 1 | -100.0000% | 1.0000 |
| F1 | C | 3 | vine_C | 0.8500 | taker | 16 | +15.7337% | 1.0000 |
| F1 | C | 3 | vine_C | 0.8500 | maker | 36 | +56.0401% | 1.0000 |
| F1 | C | 3 | vine_C | 0.9660 | taker | 42 | +46.9450% | 1.0000 |
| F1 | C | 3 | vine_C | 0.9660 | maker | 42 | +53.7216% | 1.0000 |
| F1 | C | 3 | empirical_lift | 0.7705 | taker | 29 | +21.0622% | 1.0000 |
| F1 | C | 3 | empirical_lift | 0.7705 | maker | 34 | +34.5450% | 1.0000 |
| F1 | C | 3 | empirical_lift | 0.8500 | taker | 34 | +28.6595% | 1.0000 |
| F1 | C | 3 | empirical_lift | 0.8500 | maker | 34 | +34.5450% | 1.0000 |
| F1 | C | 3 | empirical_lift | 0.9660 | taker | 38 | +50.2436% | 1.0000 |
| F1 | C | 3 | empirical_lift | 0.9660 | maker | 41 | +58.1217% | 1.0000 |
| F1 | C | 4 | independence | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | C | 4 | independence | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F1 | C | 4 | independence | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F1 | C | 4 | independence | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F1 | C | 4 | independence | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F1 | C | 4 | independence | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F1 | C | 4 | gaussian_shrink | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | C | 4 | gaussian_shrink | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F1 | C | 4 | gaussian_shrink | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F1 | C | 4 | gaussian_shrink | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F1 | C | 4 | gaussian_shrink | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F1 | C | 4 | gaussian_shrink | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F1 | C | 4 | single_family | 0.7705 | taker | 41 | +63.7157% | 1.0000 |
| F1 | C | 4 | single_family | 0.7705 | maker | 42 | +58.4654% | 1.0000 |
| F1 | C | 4 | single_family | 0.8500 | taker | 42 | +58.2146% | 1.0000 |
| F1 | C | 4 | single_family | 0.8500 | maker | 42 | +58.4654% | 1.0000 |
| F1 | C | 4 | single_family | 0.9660 | taker | 42 | +58.2146% | 1.0000 |
| F1 | C | 4 | single_family | 0.9660 | maker | 42 | +58.4654% | 1.0000 |
| F1 | C | 4 | vine_D | 0.7705 | taker | 1 | -100.0000% | 1.0000 |
| F1 | C | 4 | vine_D | 0.7705 | maker | 1 | -100.0000% | 1.0000 |
| F1 | C | 4 | vine_D | 0.8500 | taker | 9 | +106.4658% | 1.0000 |
| F1 | C | 4 | vine_D | 0.8500 | maker | 9 | +107.8966% | 1.0000 |
| F1 | C | 4 | vine_D | 0.9660 | taker | 33 | +80.7002% | 1.0000 |
| F1 | C | 4 | vine_D | 0.9660 | maker | 33 | +81.0637% | 1.0000 |
| F1 | C | 4 | vine_C | 0.7705 | taker | 1 | -100.0000% | 1.0000 |
| F1 | C | 4 | vine_C | 0.7705 | maker | 1 | -100.0000% | 1.0000 |
| F1 | C | 4 | vine_C | 0.8500 | taker | 9 | +106.4658% | 1.0000 |
| F1 | C | 4 | vine_C | 0.8500 | maker | 9 | +107.8966% | 1.0000 |
| F1 | C | 4 | vine_C | 0.9660 | taker | 33 | +80.7002% | 1.0000 |
| F1 | C | 4 | vine_C | 0.9660 | maker | 33 | +81.0637% | 1.0000 |
| F1 | C | 4 | empirical_lift | 0.7705 | taker | 33 | +60.5152% | 1.0000 |
| F1 | C | 4 | empirical_lift | 0.7705 | maker | 33 | +60.5152% | 1.0000 |
| F1 | C | 4 | empirical_lift | 0.8500 | taker | 35 | +51.7395% | 1.0000 |
| F1 | C | 4 | empirical_lift | 0.8500 | maker | 35 | +51.7395% | 1.0000 |
| F1 | C | 4 | empirical_lift | 0.9660 | taker | 38 | +56.8665% | 1.0000 |
| F1 | C | 4 | empirical_lift | 0.9660 | maker | 38 | +56.8665% | 1.0000 |
| F1 | C | 5 | independence | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | C | 5 | independence | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F1 | C | 5 | independence | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F1 | C | 5 | independence | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F1 | C | 5 | independence | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F1 | C | 5 | independence | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F1 | C | 5 | gaussian_shrink | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F1 | C | 5 | gaussian_shrink | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F1 | C | 5 | gaussian_shrink | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F1 | C | 5 | gaussian_shrink | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F1 | C | 5 | gaussian_shrink | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F1 | C | 5 | gaussian_shrink | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F1 | C | 5 | single_family | 0.7705 | taker | 41 | +100.9196% | 1.0000 |
| F1 | C | 5 | single_family | 0.7705 | maker | 41 | +100.9196% | 1.0000 |
| F1 | C | 5 | single_family | 0.8500 | taker | 42 | +94.2936% | 1.0000 |
| F1 | C | 5 | single_family | 0.8500 | maker | 42 | +94.2936% | 1.0000 |
| F1 | C | 5 | single_family | 0.9660 | taker | 42 | +94.2936% | 1.0000 |
| F1 | C | 5 | single_family | 0.9660 | maker | 42 | +94.2936% | 1.0000 |
| F1 | C | 5 | vine_D | 0.7705 | taker | 39 | +109.6970% | 1.0000 |
| F1 | C | 5 | vine_D | 0.7705 | maker | 39 | +109.6970% | 1.0000 |
| F1 | C | 5 | vine_D | 0.8500 | taker | 42 | +94.2936% | 1.0000 |
| F1 | C | 5 | vine_D | 0.8500 | maker | 42 | +94.2936% | 1.0000 |
| F1 | C | 5 | vine_D | 0.9660 | taker | 42 | +94.2936% | 1.0000 |
| F1 | C | 5 | vine_D | 0.9660 | maker | 42 | +94.2936% | 1.0000 |
| F1 | C | 5 | vine_C | 0.7705 | taker | 39 | +109.6970% | 1.0000 |
| F1 | C | 5 | vine_C | 0.7705 | maker | 39 | +109.6970% | 1.0000 |
| F1 | C | 5 | vine_C | 0.8500 | taker | 42 | +94.2936% | 1.0000 |
| F1 | C | 5 | vine_C | 0.8500 | maker | 42 | +94.2936% | 1.0000 |
| F1 | C | 5 | vine_C | 0.9660 | taker | 42 | +94.2936% | 1.0000 |
| F1 | C | 5 | vine_C | 0.9660 | maker | 42 | +94.2936% | 1.0000 |
| F1 | C | 5 | empirical_lift | 0.7705 | taker | 12 | -13.5943% | 1.0000 |
| F1 | C | 5 | empirical_lift | 0.7705 | maker | 12 | -13.5943% | 1.0000 |
| F1 | C | 5 | empirical_lift | 0.8500 | taker | 22 | -50.8727% | 1.0000 |
| F1 | C | 5 | empirical_lift | 0.8500 | maker | 22 | -50.8727% | 1.0000 |
| F1 | C | 5 | empirical_lift | 0.9660 | taker | 27 | +20.3640% | 1.0000 |
| F1 | C | 5 | empirical_lift | 0.9660 | maker | 27 | +20.3640% | 1.0000 |
| F2 | A | 3 | independence | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 3 | independence | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 3 | independence | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 3 | independence | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 3 | independence | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 3 | independence | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 3 | gaussian_shrink | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 3 | gaussian_shrink | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 3 | gaussian_shrink | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 3 | gaussian_shrink | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 3 | gaussian_shrink | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 3 | gaussian_shrink | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 3 | single_family | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 3 | single_family | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 3 | single_family | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 3 | single_family | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 3 | single_family | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 3 | single_family | 0.9660 | maker | 65 | +29.0812% | 1.0000 |
| F2 | A | 3 | vine_D | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 3 | vine_D | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 3 | vine_D | 0.8500 | taker | 13 | +32.6735% | 1.0000 |
| F2 | A | 3 | vine_D | 0.8500 | maker | 36 | +35.3005% | 1.0000 |
| F2 | A | 3 | vine_D | 0.9660 | taker | 66 | +21.4363% | 1.0000 |
| F2 | A | 3 | vine_D | 0.9660 | maker | 67 | +30.3406% | 1.0000 |
| F2 | A | 3 | vine_C | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 3 | vine_C | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 3 | vine_C | 0.8500 | taker | 13 | +32.6735% | 1.0000 |
| F2 | A | 3 | vine_C | 0.8500 | maker | 36 | +35.3005% | 1.0000 |
| F2 | A | 3 | vine_C | 0.9660 | taker | 66 | +21.4363% | 1.0000 |
| F2 | A | 3 | vine_C | 0.9660 | maker | 67 | +30.3406% | 1.0000 |
| F2 | A | 3 | empirical_lift | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 3 | empirical_lift | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 3 | empirical_lift | 0.8500 | taker | 10 | -19.8111% | 1.0000 |
| F2 | A | 3 | empirical_lift | 0.8500 | maker | 15 | +10.7931% | 1.0000 |
| F2 | A | 3 | empirical_lift | 0.9660 | taker | 42 | +32.5713% | 1.0000 |
| F2 | A | 3 | empirical_lift | 0.9660 | maker | 45 | +28.9585% | 1.0000 |
| F2 | A | 4 | independence | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 4 | independence | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 4 | independence | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 4 | independence | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 4 | independence | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 4 | independence | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 4 | gaussian_shrink | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 4 | gaussian_shrink | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 4 | gaussian_shrink | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 4 | gaussian_shrink | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 4 | gaussian_shrink | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 4 | gaussian_shrink | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 4 | single_family | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 4 | single_family | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 4 | single_family | 0.8500 | taker | 61 | +19.7886% | 1.0000 |
| F2 | A | 4 | single_family | 0.8500 | maker | 67 | +6.1625% | 1.0000 |
| F2 | A | 4 | single_family | 0.9660 | taker | 67 | +5.5513% | 1.0000 |
| F2 | A | 4 | single_family | 0.9660 | maker | 67 | +6.1625% | 1.0000 |
| F2 | A | 4 | vine_D | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 4 | vine_D | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 4 | vine_D | 0.8500 | taker | 33 | +42.4537% | 1.0000 |
| F2 | A | 4 | vine_D | 0.8500 | maker | 33 | +42.7442% | 1.0000 |
| F2 | A | 4 | vine_D | 0.9660 | taker | 64 | +11.5654% | 1.0000 |
| F2 | A | 4 | vine_D | 0.9660 | maker | 66 | +7.4366% | 1.0000 |
| F2 | A | 4 | vine_C | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 4 | vine_C | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 4 | vine_C | 0.8500 | taker | 33 | +42.4537% | 1.0000 |
| F2 | A | 4 | vine_C | 0.8500 | maker | 33 | +42.7442% | 1.0000 |
| F2 | A | 4 | vine_C | 0.9660 | taker | 64 | +11.5654% | 1.0000 |
| F2 | A | 4 | vine_C | 0.9660 | maker | 66 | +7.4366% | 1.0000 |
| F2 | A | 4 | empirical_lift | 0.7705 | taker | 35 | +62.2494% | 1.0000 |
| F2 | A | 4 | empirical_lift | 0.7705 | maker | 35 | +62.2494% | 1.0000 |
| F2 | A | 4 | empirical_lift | 0.8500 | taker | 39 | +60.4644% | 1.0000 |
| F2 | A | 4 | empirical_lift | 0.8500 | maker | 39 | +60.4644% | 1.0000 |
| F2 | A | 4 | empirical_lift | 0.9660 | taker | 47 | +48.7320% | 1.0000 |
| F2 | A | 4 | empirical_lift | 0.9660 | maker | 47 | +48.9334% | 1.0000 |
| F2 | A | 5 | independence | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 5 | independence | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 5 | independence | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 5 | independence | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 5 | independence | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 5 | independence | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 5 | gaussian_shrink | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 5 | gaussian_shrink | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 5 | gaussian_shrink | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 5 | gaussian_shrink | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 5 | gaussian_shrink | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 5 | gaussian_shrink | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 5 | single_family | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 5 | single_family | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 5 | single_family | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F2 | A | 5 | single_family | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F2 | A | 5 | single_family | 0.9660 | taker | 66 | +54.4945% | 1.0000 |
| F2 | A | 5 | single_family | 0.9660 | maker | 66 | +54.4945% | 1.0000 |
| F2 | A | 5 | vine_D | 0.7705 | taker | 66 | +54.4945% | 1.0000 |
| F2 | A | 5 | vine_D | 0.7705 | maker | 66 | +54.4945% | 1.0000 |
| F2 | A | 5 | vine_D | 0.8500 | taker | 66 | +54.4945% | 1.0000 |
| F2 | A | 5 | vine_D | 0.8500 | maker | 66 | +54.4945% | 1.0000 |
| F2 | A | 5 | vine_D | 0.9660 | taker | 66 | +54.4945% | 1.0000 |
| F2 | A | 5 | vine_D | 0.9660 | maker | 66 | +54.4945% | 1.0000 |
| F2 | A | 5 | vine_C | 0.7705 | taker | 66 | +54.4945% | 1.0000 |
| F2 | A | 5 | vine_C | 0.7705 | maker | 66 | +54.4945% | 1.0000 |
| F2 | A | 5 | vine_C | 0.8500 | taker | 66 | +54.4945% | 1.0000 |
| F2 | A | 5 | vine_C | 0.8500 | maker | 66 | +54.4945% | 1.0000 |
| F2 | A | 5 | vine_C | 0.9660 | taker | 66 | +54.4945% | 1.0000 |
| F2 | A | 5 | vine_C | 0.9660 | maker | 66 | +54.4945% | 1.0000 |
| F2 | A | 5 | empirical_lift | 0.7705 | taker | 31 | +190.1778% | 1.0000 |
| F2 | A | 5 | empirical_lift | 0.7705 | maker | 31 | +190.1778% | 1.0000 |
| F2 | A | 5 | empirical_lift | 0.8500 | taker | 33 | +200.6127% | 1.0000 |
| F2 | A | 5 | empirical_lift | 0.8500 | maker | 33 | +200.6127% | 1.0000 |
| F2 | A | 5 | empirical_lift | 0.9660 | taker | 43 | +130.0694% | 1.0000 |
| F2 | A | 5 | empirical_lift | 0.9660 | maker | 43 | +130.0694% | 1.0000 |
| F2 | B | 4 | independence | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | B | 4 | independence | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | B | 4 | independence | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F2 | B | 4 | independence | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F2 | B | 4 | independence | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F2 | B | 4 | independence | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F2 | B | 4 | gaussian_shrink | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | B | 4 | gaussian_shrink | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | B | 4 | gaussian_shrink | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F2 | B | 4 | gaussian_shrink | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F2 | B | 4 | gaussian_shrink | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F2 | B | 4 | gaussian_shrink | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F2 | B | 4 | single_family | 0.7705 | taker | 6 | +141.3425% | 1.0000 |
| F2 | B | 4 | single_family | 0.7705 | maker | 6 | +141.3425% | 1.0000 |
| F2 | B | 4 | single_family | 0.8500 | taker | 74 | +17.0105% | 1.0000 |
| F2 | B | 4 | single_family | 0.8500 | maker | 96 | +5.3131% | 1.0000 |
| F2 | B | 4 | single_family | 0.9660 | taker | 101 | +13.9588% | 1.0000 |
| F2 | B | 4 | single_family | 0.9660 | maker | 101 | +15.7394% | 1.0000 |
| F2 | B | 4 | vine_D | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | B | 4 | vine_D | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | B | 4 | vine_D | 0.8500 | taker | 28 | +14.5128% | 1.0000 |
| F2 | B | 4 | vine_D | 0.8500 | maker | 28 | +14.7756% | 1.0000 |
| F2 | B | 4 | vine_D | 0.9660 | taker | 89 | +12.9583% | 1.0000 |
| F2 | B | 4 | vine_D | 0.9660 | maker | 100 | +11.6253% | 1.0000 |
| F2 | B | 4 | vine_C | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | B | 4 | vine_C | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | B | 4 | vine_C | 0.8500 | taker | 28 | +14.5128% | 1.0000 |
| F2 | B | 4 | vine_C | 0.8500 | maker | 28 | +14.7756% | 1.0000 |
| F2 | B | 4 | vine_C | 0.9660 | taker | 89 | +12.9583% | 1.0000 |
| F2 | B | 4 | vine_C | 0.9660 | maker | 100 | +11.6253% | 1.0000 |
| F2 | B | 4 | empirical_lift | 0.7705 | taker | 32 | -7.9371% | 1.0000 |
| F2 | B | 4 | empirical_lift | 0.7705 | maker | 32 | -7.7673% | 1.0000 |
| F2 | B | 4 | empirical_lift | 0.8500 | taker | 63 | +13.7612% | 1.0000 |
| F2 | B | 4 | empirical_lift | 0.8500 | maker | 68 | +13.5343% | 1.0000 |
| F2 | B | 4 | empirical_lift | 0.9660 | taker | 83 | -1.3664% | 1.0000 |
| F2 | B | 4 | empirical_lift | 0.9660 | maker | 86 | -4.1790% | 1.0000 |
| F2 | B | 5 | independence | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | B | 5 | independence | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | B | 5 | independence | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F2 | B | 5 | independence | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F2 | B | 5 | independence | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F2 | B | 5 | independence | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F2 | B | 5 | gaussian_shrink | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | B | 5 | gaussian_shrink | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | B | 5 | gaussian_shrink | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F2 | B | 5 | gaussian_shrink | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F2 | B | 5 | gaussian_shrink | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F2 | B | 5 | gaussian_shrink | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F2 | B | 5 | single_family | 0.7705 | taker | 20 | -3.8949% | 1.0000 |
| F2 | B | 5 | single_family | 0.7705 | maker | 20 | -3.8949% | 1.0000 |
| F2 | B | 5 | single_family | 0.8500 | taker | 49 | +91.6858% | 1.0000 |
| F2 | B | 5 | single_family | 0.8500 | maker | 49 | +91.6858% | 1.0000 |
| F2 | B | 5 | single_family | 0.9660 | taker | 49 | +91.6858% | 1.0000 |
| F2 | B | 5 | single_family | 0.9660 | maker | 49 | +91.6858% | 1.0000 |
| F2 | B | 5 | vine_D | 0.7705 | taker | 49 | +91.6858% | 1.0000 |
| F2 | B | 5 | vine_D | 0.7705 | maker | 49 | +91.6858% | 1.0000 |
| F2 | B | 5 | vine_D | 0.8500 | taker | 49 | +91.6858% | 1.0000 |
| F2 | B | 5 | vine_D | 0.8500 | maker | 49 | +91.6858% | 1.0000 |
| F2 | B | 5 | vine_D | 0.9660 | taker | 49 | +91.6858% | 1.0000 |
| F2 | B | 5 | vine_D | 0.9660 | maker | 49 | +91.6858% | 1.0000 |
| F2 | B | 5 | vine_C | 0.7705 | taker | 49 | +91.6858% | 1.0000 |
| F2 | B | 5 | vine_C | 0.7705 | maker | 49 | +91.6858% | 1.0000 |
| F2 | B | 5 | vine_C | 0.8500 | taker | 49 | +91.6858% | 1.0000 |
| F2 | B | 5 | vine_C | 0.8500 | maker | 49 | +91.6858% | 1.0000 |
| F2 | B | 5 | vine_C | 0.9660 | taker | 49 | +91.6858% | 1.0000 |
| F2 | B | 5 | vine_C | 0.9660 | maker | 49 | +91.6858% | 1.0000 |
| F2 | B | 5 | empirical_lift | 0.7705 | taker | 22 | -13.4887% | 1.0000 |
| F2 | B | 5 | empirical_lift | 0.7705 | maker | 22 | -13.4887% | 1.0000 |
| F2 | B | 5 | empirical_lift | 0.8500 | taker | 31 | +18.0645% | 1.0000 |
| F2 | B | 5 | empirical_lift | 0.8500 | maker | 31 | +18.0645% | 1.0000 |
| F2 | B | 5 | empirical_lift | 0.9660 | taker | 37 | +20.0184% | 1.0000 |
| F2 | B | 5 | empirical_lift | 0.9660 | maker | 37 | +20.0184% | 1.0000 |
| F2 | C | 3 | independence | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | C | 3 | independence | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | C | 3 | independence | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F2 | C | 3 | independence | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F2 | C | 3 | independence | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F2 | C | 3 | independence | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F2 | C | 3 | gaussian_shrink | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | C | 3 | gaussian_shrink | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | C | 3 | gaussian_shrink | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F2 | C | 3 | gaussian_shrink | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F2 | C | 3 | gaussian_shrink | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F2 | C | 3 | gaussian_shrink | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F2 | C | 3 | single_family | 0.7705 | taker | 33 | -36.4366% | 1.0000 |
| F2 | C | 3 | single_family | 0.7705 | maker | 33 | -33.6532% | 1.0000 |
| F2 | C | 3 | single_family | 0.8500 | taker | 33 | -36.4366% | 1.0000 |
| F2 | C | 3 | single_family | 0.8500 | maker | 33 | -33.6532% | 1.0000 |
| F2 | C | 3 | single_family | 0.9660 | taker | 33 | -36.4366% | 1.0000 |
| F2 | C | 3 | single_family | 0.9660 | maker | 33 | -33.6532% | 1.0000 |
| F2 | C | 3 | vine_D | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | C | 3 | vine_D | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | C | 3 | vine_D | 0.8500 | taker | 10 | -55.0395% | 1.0000 |
| F2 | C | 3 | vine_D | 0.8500 | maker | 21 | -34.0284% | 1.0000 |
| F2 | C | 3 | vine_D | 0.9660 | taker | 33 | -36.4366% | 1.0000 |
| F2 | C | 3 | vine_D | 0.9660 | maker | 33 | -33.6532% | 1.0000 |
| F2 | C | 3 | vine_C | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | C | 3 | vine_C | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | C | 3 | vine_C | 0.8500 | taker | 10 | -55.0395% | 1.0000 |
| F2 | C | 3 | vine_C | 0.8500 | maker | 21 | -34.0284% | 1.0000 |
| F2 | C | 3 | vine_C | 0.9660 | taker | 33 | -36.4366% | 1.0000 |
| F2 | C | 3 | vine_C | 0.9660 | maker | 33 | -33.6532% | 1.0000 |
| F2 | C | 3 | empirical_lift | 0.7705 | taker | 24 | -64.0676% | 1.0000 |
| F2 | C | 3 | empirical_lift | 0.7705 | maker | 27 | -49.9813% | 1.0000 |
| F2 | C | 3 | empirical_lift | 0.8500 | taker | 29 | -41.1141% | 1.0000 |
| F2 | C | 3 | empirical_lift | 0.8500 | maker | 29 | -38.4881% | 1.0000 |
| F2 | C | 3 | empirical_lift | 0.9660 | taker | 32 | -34.1124% | 1.0000 |
| F2 | C | 3 | empirical_lift | 0.9660 | maker | 32 | -31.2117% | 1.0000 |
| F2 | C | 4 | independence | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | C | 4 | independence | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | C | 4 | independence | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F2 | C | 4 | independence | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F2 | C | 4 | independence | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F2 | C | 4 | independence | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F2 | C | 4 | gaussian_shrink | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | C | 4 | gaussian_shrink | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | C | 4 | gaussian_shrink | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F2 | C | 4 | gaussian_shrink | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F2 | C | 4 | gaussian_shrink | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F2 | C | 4 | gaussian_shrink | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F2 | C | 4 | single_family | 0.7705 | taker | 33 | -41.6939% | 1.0000 |
| F2 | C | 4 | single_family | 0.7705 | maker | 33 | -41.3520% | 1.0000 |
| F2 | C | 4 | single_family | 0.8500 | taker | 33 | -41.6939% | 1.0000 |
| F2 | C | 4 | single_family | 0.8500 | maker | 33 | -41.3520% | 1.0000 |
| F2 | C | 4 | single_family | 0.9660 | taker | 33 | -41.6939% | 1.0000 |
| F2 | C | 4 | single_family | 0.9660 | maker | 33 | -41.3520% | 1.0000 |
| F2 | C | 4 | vine_D | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | C | 4 | vine_D | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | C | 4 | vine_D | 0.8500 | taker | 5 | -100.0000% | 1.0000 |
| F2 | C | 4 | vine_D | 0.8500 | maker | 5 | -100.0000% | 1.0000 |
| F2 | C | 4 | vine_D | 0.9660 | taker | 24 | -46.4721% | 1.0000 |
| F2 | C | 4 | vine_D | 0.9660 | maker | 25 | -48.8711% | 1.0000 |
| F2 | C | 4 | vine_C | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | C | 4 | vine_C | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | C | 4 | vine_C | 0.8500 | taker | 5 | -100.0000% | 1.0000 |
| F2 | C | 4 | vine_C | 0.8500 | maker | 5 | -100.0000% | 1.0000 |
| F2 | C | 4 | vine_C | 0.9660 | taker | 24 | -46.4721% | 1.0000 |
| F2 | C | 4 | vine_C | 0.9660 | maker | 25 | -48.8711% | 1.0000 |
| F2 | C | 4 | empirical_lift | 0.7705 | taker | 20 | -39.1238% | 1.0000 |
| F2 | C | 4 | empirical_lift | 0.7705 | maker | 20 | -38.7509% | 1.0000 |
| F2 | C | 4 | empirical_lift | 0.8500 | taker | 27 | -53.1189% | 1.0000 |
| F2 | C | 4 | empirical_lift | 0.8500 | maker | 27 | -52.8981% | 1.0000 |
| F2 | C | 4 | empirical_lift | 0.9660 | taker | 31 | -37.4613% | 1.0000 |
| F2 | C | 4 | empirical_lift | 0.9660 | maker | 31 | -37.1995% | 1.0000 |
| F2 | C | 5 | independence | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | C | 5 | independence | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | C | 5 | independence | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F2 | C | 5 | independence | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F2 | C | 5 | independence | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F2 | C | 5 | independence | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F2 | C | 5 | gaussian_shrink | 0.7705 | taker | 0 | +0.0000% | 1.0000 |
| F2 | C | 5 | gaussian_shrink | 0.7705 | maker | 0 | +0.0000% | 1.0000 |
| F2 | C | 5 | gaussian_shrink | 0.8500 | taker | 0 | +0.0000% | 1.0000 |
| F2 | C | 5 | gaussian_shrink | 0.8500 | maker | 0 | +0.0000% | 1.0000 |
| F2 | C | 5 | gaussian_shrink | 0.9660 | taker | 0 | +0.0000% | 1.0000 |
| F2 | C | 5 | gaussian_shrink | 0.9660 | maker | 0 | +0.0000% | 1.0000 |
| F2 | C | 5 | single_family | 0.7705 | taker | 33 | -69.7294% | 1.0000 |
| F2 | C | 5 | single_family | 0.7705 | maker | 33 | -69.7294% | 1.0000 |
| F2 | C | 5 | single_family | 0.8500 | taker | 33 | -69.7294% | 1.0000 |
| F2 | C | 5 | single_family | 0.8500 | maker | 33 | -69.7294% | 1.0000 |
| F2 | C | 5 | single_family | 0.9660 | taker | 33 | -69.7294% | 1.0000 |
| F2 | C | 5 | single_family | 0.9660 | maker | 33 | -69.7294% | 1.0000 |
| F2 | C | 5 | vine_D | 0.7705 | taker | 26 | -60.7049% | 1.0000 |
| F2 | C | 5 | vine_D | 0.7705 | maker | 26 | -60.7049% | 1.0000 |
| F2 | C | 5 | vine_D | 0.8500 | taker | 30 | -66.1283% | 1.0000 |
| F2 | C | 5 | vine_D | 0.8500 | maker | 30 | -66.1283% | 1.0000 |
| F2 | C | 5 | vine_D | 0.9660 | taker | 33 | -69.7294% | 1.0000 |
| F2 | C | 5 | vine_D | 0.9660 | maker | 33 | -69.7294% | 1.0000 |
| F2 | C | 5 | vine_C | 0.7705 | taker | 26 | -60.7049% | 1.0000 |
| F2 | C | 5 | vine_C | 0.7705 | maker | 26 | -60.7049% | 1.0000 |
| F2 | C | 5 | vine_C | 0.8500 | taker | 30 | -66.1283% | 1.0000 |
| F2 | C | 5 | vine_C | 0.8500 | maker | 30 | -66.1283% | 1.0000 |
| F2 | C | 5 | vine_C | 0.9660 | taker | 33 | -69.7294% | 1.0000 |
| F2 | C | 5 | vine_C | 0.9660 | maker | 33 | -69.7294% | 1.0000 |
| F2 | C | 5 | empirical_lift | 0.7705 | taker | 18 | -49.2869% | 1.0000 |
| F2 | C | 5 | empirical_lift | 0.7705 | maker | 18 | -49.2869% | 1.0000 |
| F2 | C | 5 | empirical_lift | 0.8500 | taker | 22 | -57.5124% | 1.0000 |
| F2 | C | 5 | empirical_lift | 0.8500 | maker | 22 | -57.5124% | 1.0000 |
| F2 | C | 5 | empirical_lift | 0.9660 | taker | 27 | -64.0373% | 1.0000 |
| F2 | C | 5 | empirical_lift | 0.9660 | maker | 27 | -64.0373% | 1.0000 |

## Multiplicity
BH and Holm applied to the full family of 672 tested cells (all fold x struct x K x model x H x fee). min BH q=1.0, min Holm p=1.0.

## Pass/fail gates
EDGE: positive post-fee ROI in both F1 and F2 with date- and gid-clustered 95% CI above zero and BH q <= 0.05. DEPLOYABLE FIX: statistically significant OOS log-loss/Brier improvement over the independence baseline across both folds with BH q <= 0.05. Otherwise NO EDGE.

## Limitations
Combination ask is a proxy (independence product); no observed multi-leg Kalshi asks in the historical panel, so ROI is a translated-price calculation. `data/real_kalshi_combos.jsonl` is Dec-2026 with no matching outcomes in the NBA derived file, so F3 zero-refit forward is not executable. Vine joint probability is estimated by deterministic Monte Carlo simulation.

## 5-line summary
1. OOS metric: 96 fold x struct x K x model cells evaluated on walk-forward F1 (2023-24 -> 2024-25) and F2 (2023-24+2024-25 -> 2025-26); B=1000 clustered bootstrap draws.
2. 95% CI: date- and gid-clustered percentile bootstrap on post-fee ROI and log-loss delta; BH + Holm over the full 672-cell family.
3. Mechanism: heterogeneous vine pair-copula with per-edge Clayton/Gumbel/Gaussian/Frank selection versus independence, Gaussian, single-family, and empirical-lift baselines; exact Kalshi taker fee ceil(0.07 p (1-p))/100 and maker stress ceil(0.0175 p (1-p))/100.
4. Verdict: reported per-cell in the results table; EDGE requires positive post-fee ROI in both F1 and F2 with both clustered 95% CIs above zero and BH q <= 0.05; DEPLOYABLE FIX requires significant OOS log-loss/Brier improvement over baseline across both folds with BH q <= 0.05; otherwise NO EDGE.
5. Artifacts: `fbq307_heterogeneous_cvine_dvine_pair_copula_mixed_direction_parlays.py`, `.json`, `.md`, and `fbq307_heterogeneous_cvine_dvine_pair_copula_mixed_direction_parlays_preds.csv`.
