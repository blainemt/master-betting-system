# GH-023: Mixed discrete-marginal canonical-vine copula for cross-stat & heterogeneous parlay joint pricing

**Verdict: NO EDGE** (EDGE=False; formal tests=508, BH q<=0.05=55, Holm<=0.05=0; date-clustered B=2000 bootstrap).

## Method
- Discrete count marginals (Poisson / NB / ZINB) calibrated on training-season historical count moments (`var_mean` dispersion index, `prior_zero`, `prior_n`) and real-vig main-line fair probabilities; discrete atoms respected via randomized PIT when fitting pair-copulas.
- Canonical-vine (C-vine) pair-copulas: independence, Gaussian, Frank, Clayton (lower tail), 180-degree survival Clayton (upper tail). Tree-1 fitted by exact Bernoulli composite likelihood P(Y_i=1,Y_j=1)=C(p_i,p_j;theta); trees>=2 by randomized-PIT composite log-density with finite-sample shrinkage. Central node chosen greedily by training tree-1 |rho|; exact nested conditional importance sampling with Sobol QMC (256 draws) evaluates d-dimensional joint CDF with h-functions only.
- Benchmarks: product-of-marginals (INDEP), equicorrelation bivariate Gaussian (BIVGAUSS), full Gaussian C-vine (GAUSS_CVINE), count-marginal mixed C-vine (MIXED_CVINE_CNT), training empirical joint-hit deciles (EMPIRICAL).
- Walk-forward OOS: F1 2023-24->2024-25, F2 2023-24..24-25->2025-26, F3 2023-24..25-26->Dec-2026; real-vig `consensus_main` / `book_contract` / `book_game_contract` and real Kalshi asks only; zero translated_main_fair rows; Nov 28-29 excluded; exact ceil fee ceil(0.07*p*(1-p)); RFQ cut 1.0854.

## Data & F3 coverage gate
- quote_time_log: 2,989,318 rows / 65,583 unique legs / 24 ET dates (2026-12-03 00:00:00..2026-12-26 00:00:00); results.jsonl finalized=30,425; F3 pool=53,206 legs / 18 ET dates; coverage_gate=True.
- banned translated_main_fair rows=0; same-player cross-stat 4-leg NBA groups abundant in training & F3.

## OOS joint-hit calibration (all folds, sports, families)
| Model | n | hit rate | mean pred | Brier | log-loss | ECE10 | dBrier vs INDEP (95% CI) | dLL vs INDEP |
|---|---:|---:|---:|---:|---:|---:|---|---|
| INDEP | 19,103 | 0.17024 | 0.13681 | 0.11617 | 0.38343 | 0.03352 | 0.00000 [0.00000, 0.00000] | 0.00000 [0.00000, 0.00000] |
| BIVGAUSS | 19,103 | 0.17024 | 0.15451 | 0.11517 | 0.37797 | 0.01582 | -0.00100 [-0.00124, -0.00076] | -0.00546 [-0.00699, -0.00405] |
| GAUSS_CVINE | 19,103 | 0.17024 | 0.17660 | 0.11414 | 0.37533 | 0.01257 | -0.00203 [-0.00276, -0.00134] | -0.00810 [-0.01109, -0.00545] |
| MIXED_CVINE | 19,103 | 0.17024 | 0.17822 | 0.11422 | 0.37559 | 0.01370 | -0.00195 [-0.00271, -0.00123] | -0.00785 [-0.01090, -0.00512] |
| MIXED_CVINE_CNT | 19,103 | 0.17024 | 0.18517 | 0.11431 | 0.37600 | 0.01949 | -0.00186 [-0.00271, -0.00103] | -0.00743 [-0.01066, -0.00449] |
| EMPIRICAL | 19,103 | 0.17024 | 0.14129 | 0.13209 | 0.42836 | 0.03471 | 0.01592 [0.00766, 0.02399] | 0.04492 [0.02310, 0.06551] |

- Best Brier contrast vs INDEP: `F1|NFL|cross_stat|MIXED_CVINE_CNT|brier_vs_indep` = -0.02066 [-0.03274, -0.00771], p=0.00100, BH q=0.01410.
- Multiplicity: 508 formal tests, BH q<=0.05 = 55, Holm<=0.05 = 0, min BH q=0.00907, min Holm p=0.25387.

## F3 Dec-2026 real-ask RFQ EV & fractional Kelly (top cells)
| Cell | n sel | ROI post-fee | 95% CI (date cluster) | p(ROI<=0) | pred edge | frac Kelly | logW Kelly | logW flat |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| NBA|f3_cross_stat|MIXED_CVINE | 232 | 0.1705 | [-0.11769, 0.40269] | 0.12444 | 0.0192 | 0.0058 | 0.5856 | 0.0881 |
| NBA|f3_same_game_3|MIXED_CVINE | 108 | -0.5027 | [-0.81775, -0.19357] | 0.99950 | 0.0082 | 0.0023 | -0.0827 | -0.2526 |
| NCAAB|f3_same_game_3|MIXED_CVINE | 118 | -0.5737 | [-0.74109, -0.35628] | 1.00000 | 0.0275 | 0.0092 | -0.6779 | -0.4332 |
| NBA|f3_cross_stat|INDEP | 0 | n/a | n/a | n/a | -0.0532 | n/a | n/a | n/a |
| NBA|f3_same_game_3|INDEP | 0 | n/a | n/a | n/a | -0.0591 | n/a | n/a | n/a |
| NCAAB|f3_same_game_3|INDEP | 0 | n/a | n/a | n/a | -0.0623 | n/a | n/a | n/a |
| NHL|f3_same_game_3|MIXED_CVINE | 0 | n/a | n/a | n/a | -0.0082 | n/a | n/a | n/a |
| NHL|f3_same_game_3|INDEP | 0 | n/a | n/a | n/a | -0.0121 | n/a | n/a | n/a |

## Dabble 16-leg / hedge architectures (Nov 28-29 excluded)
| K | n | hit rate | Brier INDEP | Brier MIXED | dBrier (95% CI) | EV$ INDEP | EV$ MIXED |
|---:|---:|---:|---:|---:|---|---:|---:|
| 2 | 12 | 0.4167 | 0.18911 | 0.19107 | 0.00196 [-0.00134, 0.00869] | -0.5514 | -0.5488 |
| 3 | 12 | 0.2500 | 0.18579 | 0.18552 | -0.00027 [-0.00180, 0.00200] | -0.7011 | -0.6980 |
| 4 | 12 | 0.2500 | 0.19397 | 0.19317 | -0.00080 [-0.00270, 0.00164] | -0.7978 | -0.7935 |
| 5 | 12 | 0.0833 | 0.07970 | 0.07982 | 0.00012 [-0.00151, 0.00122] | -0.8610 | -0.8572 |
| 16 | 12 | 0.0000 | 0.00002 | 0.00002 | 0.00000 [0.00000, 0.00001] | -0.9970 | -0.9967 |

## Diagnostics (Autocurator-style fidelity/coverage & maker adverse selection)
- Correlation-structure fidelity (F3 same-player pairs): {"INDEP": {"n_cells": 10, "mean_abs_pair_error": 0.024022, "max_abs_pair_error": 0.071965}, "GAUSS_CVINE": {"n_cells": 9, "mean_abs_pair_error": 0.014896, "max_abs_pair_error": 0.049194}, "MIXED_CVINE": {"n_cells": 9, "mean_abs_pair_error": 0.015129, "max_abs_pair_error": 0.051288}}
- Coverage / calibration-bin diagnostics: {"INDEP": {"capture_top80pct_mass": 0.52214, "calibration_bins_within_002": 1}, "BIVGAUSS": {"capture_top80pct_mass": 0.52214, "calibration_bins_within_002": 3}, "GAUSS_CVINE": {"capture_top80pct_mass": 0.52153, "calibration_bins_within_002": 6}, "MIXED_CVINE": {"capture_top80pct_mass": 0.52245, "calibration_bins_within_002": 4}, "MIXED_CVINE_CNT": {"capture_top80pct_mass": 0.52091, "calibration_bins_within_002": 2}, "EMPIRICAL": {"capture_top80pct_mass": 0.46986, "calibration_bins_within_002": 3}}
- Count-marginal alt-rung OOS check: {"n": 18494, "brier_mkt": 0.125211, "brier_count": 0.125353, "ll_mkt": 0.403562, "ll_count": 0.404683}
- Tree-1 pair-copula family counts (pooled across FIT_CACHE cells): {"indep": 20, "gauss": 102, "frank": 3, "clayton": 13, "rotclayton": 9}; higher-tree counts: {"indep": 15, "gauss": 41, "frank": 16, "clayton": 0, "rotclayton": 0}
- Maker fill-conditional adverse-selection diagnostic (diagnostic only, NO maker ROI/EDGE claim): {"bid": {"n_fills": 1260, "shadow_dates": 10, "e_y_given_fill": 0.526984126984127, "e_y_all": 0.5056562218440285, "adverse_selection_pp": -2.1327905140098524}, "bid_plus_1c": {"n_fills": 6686, "shadow_dates": 10, "e_y_given_fill": 0.5023930601256357, "e_y_all": 0.5056562218440285, "adverse_selection_pp": 0.3263161718392804}}

## Frozen evaluator / blind recompute
- frozen_evaluator primary F3 joint panel: {"n": 4942, "hit_rate": 0.25859975718332656, "log_loss": 0.3562358520524649, "ece_10bin": 0.02147512058075913, "brier_model": 0.1152972162540211, "brier_market": 0.11486212622420418, "roi_post_fee": -0.13598563589983556}
- blind_recompute: PROMOTE_OK

## Why it missed / next hypothesis
- Why it missed: correlation lift from the mixed C-vine is too small relative to the real Kalshi ask + RFQ cut (1.0854) + exact ceil fee; date-clustered CIs and BH/Holm correction eliminate apparent gains. Marginal calibration at main lines is already near market fair (Poisson/NB/ZINB shape adds little), and higher-tree conditional dependence is weakly identified from binary threshold outcomes.
- Next hypothesis: obtain raw player-game count box scores across multiple seasons to fit NB/ZINB marginals and conditional copulas on true counts (not threshold hits), and test tail dependence only on executable maker/RFQ quotes after adverse-selection haircut.

## Guardrails
- No SQLite opened; no live wiring/API/orders/bets/secrets; zero translated_main_fair rows; ET slate dates; full F3 15+ ET date / 23k+ leg coverage; Nov 28-29 excluded; date-clustered bootstrap CIs + BH/Holm; strict chronological walk-forward; all artifacts under research/freebuff_runs/.
