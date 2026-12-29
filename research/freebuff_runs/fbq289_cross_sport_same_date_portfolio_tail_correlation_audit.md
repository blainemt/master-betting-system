# FBQ-289: Cross-Sport Same-Date Portfolio Tail Co-Movement Audit

Generated (UTC): 2026-12-23T12:11:17Z  |  Seed: 2892026  |  Bootstrap B=1000, Permutation B=1000, Co-crash perm B=5000

## Verdict: **NO EDGE**

NO EDGE: no same-date cross-game/cross-sport cell reached train-fold VIF>1.15 with permutation p<=0.05 and BH q<=0.05 in both F1 and F2. Test-fold descriptive VIF passes exist (e.g., within:NFL:highprob), but the train-fold VIF gate is the protocol gate and does not pass in both folds after BH.

## 1. Data, split and method verification

- Inputs (derived parquet only, no SQLite opened): `research/freebuff_runs/fs_parlay_legs.parquet`, `research/freebuff_runs/fs_parlay_scored_nhl.parquet`, `research/freebuff_runs/fs_parlay_scored_ncaab.parquet`, `research/freebuff_runs/fs_parlay_scored_nfl.parquet`
- `p_hat`: NCAAB `f_p_model` (identical to scored `p_prior`); NBA/NFL/NHL `prior_over_prob` formula, verified identical to scored `p_prior` (mean abs diff 0.0, corr 1.0).
- Nov 28-29 rows removed: all dates with month-day 11-28 or 11-29.
- Residual: `z_i = (hit_i - p_hat_i) / sqrt(p_hat_i (1 - p_hat_i))`, centered within sport for covariance estimation.
- Same-date correlation tests use permutation nulls that shuffle date labels within sport (B>=1000); CIs are both date-clustered and game-clustered percentile bootstraps (B>=1000).
- Multiplicity: Benjamini-Hochberg and Holm corrections within each test family.

| Sport | Rows | Dates | Games | Seasons | High-prob rows (p>=0.80) | Hit rate | Mean p_hat |
|---|---:|---:|---:|---|---:|---:|---:|
| NBA | 770828 | 472 | 1284 | 2023-24,2024-25,2025-26 | 349113 | 0.7479 | 0.7401 |
| NHL | 20102 | 288 | 290 | 2023-24,2024-25,2025-26 | 769 | 0.5000 | 0.5000 |
| NCAAB | 67332 | 294 | 11334 | 2024-25,2025-26 | 4303 | 0.5000 | 0.5000 |
| NFL | 81562 | 143 | 558 | 2023-24,2024-25,2025-26 | 5514 | 0.5000 | 0.5000 |

| Fold | Train seasons | Test season | Active sports (train available) | Train legs | Test legs | gid overlap | Chronological |
|---|---|---|---|---:|---:|---:|---|
| F1 | 2023-24 | 2024-25 | NBA,NFL,NHL | 280924 | 334552 | 0 | True |
| F2 | 2023-24,2024-25 | 2025-26 | NBA,NCAAB,NFL,NHL | 615476 | 324348 | 0 | True |

Note: NCAAB has no 2023-24 rows in the specified inputs, so NCAAB is absent from F1 training and from F1 cells; NCAAB is evaluated in F2 (train 2023-24..2024-25, test 2025-26).

## 2. Same-date correlation / VIF audit (highprob universe)

### Train-fold fitted cells

| Fold | Cell | n games/dates | rho | rho 95% CI (date) | VIF | VIF 95% CI (date) | VIF 95% CI (game) | perm p | BH q | Holm q |
|---|---|---:|---:|---|---:|---|---|---:|---:|---:|
| F1 | within:NBA | 396/143 | -0.0000 | [-0.0004, 0.0013] | 0.9970 | [0.6833, 1.7408] | [1.4357, 13.7588] | 0.2857 | 1.0000 | 1.0000 |
| F1 | within:NFL | 172/45 | 0.0355 | [0.0218, 0.2334] | 3.9010 | [1.4001, 6.3345] | [2.1481, 18.7880] | 0.0130 | 0.0924 | 0.7273 |
| F1 | within:NHL | 97/95 | 0.2605 | [-0.0238, 0.9719] | 1.0452 | [0.9914, 1.1642] | [1.6212, 4.6542] | 0.0859 | 0.4999 | 1.0000 |
| F2 | within:NBA | 831/304 | 0.0024 | [-0.0002, 0.0059] | 2.9899 | [0.8483, 5.7482] | [2.3936, 17.0073] | 0.0020 | 0.0213 | 0.1179 |
| F2 | within:NCAAB | 1981/135 | 0.0200 | [0.0018, 0.0433] | 1.5154 | [1.0443, 2.0336] | [1.8751, 3.3739] | 0.0040 | 0.0365 | 0.2318 |
| F2 | within:NFL | 361/94 | 0.0668 | [0.0298, 0.1372] | 6.5725 | [2.0301, 10.4490] | [3.6090, 22.0238] | 0.0010 | 0.0128 | 0.0639 |
| F2 | within:NHL | 144/142 | 0.3059 | [0.0036, 0.9758] | 1.0476 | [1.0000, 1.1659] | [1.7306, 4.0982] | 0.0360 | 0.2302 | 1.0000 |
| F1 | cross:NBA-NFL | /22 | -0.0049 | [-0.0218, 0.0089] | 0.5622 | [NA, NA] | [-0.6583, 1.1921] | 0.8372 | 1.0000 | 1.0000 |
| F1 | cross:NBA-NHL | /75 | -0.0025 | [-0.0065, 0.0029] | 0.9977 | [NA, NA] | [0.9900, 1.0029] | 0.8382 | 1.0000 | 1.0000 |
| F1 | cross:NFL-NHL | /18 | 0.0617 | [-0.0576, 0.3346] | 1.0019 | [NA, NA] | [0.9961, 1.0072] | 0.3487 | 1.0000 | 1.0000 |
| F2 | cross:NBA-NCAAB | /126 | -0.0014 | [-0.0045, 0.0013] | 0.9967 | [NA, NA] | [0.9876, 1.0052] | 0.8112 | 1.0000 | 1.0000 |
| F2 | cross:NBA-NFL | /51 | -0.0018 | [-0.0061, 0.0081] | 0.8633 | [NA, NA] | [0.2706, 1.2442] | 0.8601 | 1.0000 | 1.0000 |
| F2 | cross:NBA-NHL | /113 | -0.0032 | [-0.0078, 0.0017] | 0.9977 | [NA, NA] | [0.9926, 1.0022] | 0.8941 | 1.0000 | 1.0000 |
| F2 | cross:NCAAB-NFL | /23 | -0.0042 | [-0.0374, 0.0852] | 0.9992 | [NA, NA] | [0.9844, 1.0070] | 0.9341 | 1.0000 | 1.0000 |
| F2 | cross:NCAAB-NHL | /29 | 0.0358 | [-0.0726, 0.0825] | 1.1788 | [NA, NA] | [0.6264, 2.0518] | 0.2118 | 1.0000 | 1.0000 |
| F2 | cross:NFL-NHL | /28 | 0.0024 | [-0.1771, 0.2396] | 1.0001 | [NA, NA] | [0.9954, 1.0045] | 0.5544 | 1.0000 | 1.0000 |

### OOS test-fold cells (descriptive validation)

| Fold | Cell | n games/dates | rho | VIF | perm p | BH q |
|---|---|---:|---:|---:|---:|---:|
| F1 | within:NBA | 161 | 0.0043 | 4.8227 | 0.0010 | 0.0128 |
| F1 | within:NFL | 49 | 0.0900 | 8.6452 | 0.0010 | 0.0128 |
| F1 | within:NHL | 47 | NA | 1.0000 | 1.0000 | 1.0000 |
| F2 | within:NBA | 159 | -0.0004 | 0.6558 | 0.9910 | 1.0000 |
| F2 | within:NCAAB | 138 | 0.0054 | 1.1487 | 0.1429 | 0.7619 |
| F2 | within:NFL | 48 | 0.0866 | 12.6336 | 0.0010 | 0.0128 |
| F2 | within:NHL | 56 | NA | 1.0000 | 1.0000 | 1.0000 |
| F1 | cross:NBA-NFL | 29 | 0.0031 | 1.1324 | 0.5255 | 1.0000 |
| F1 | cross:NBA-NHL | 38 | -0.0059 | 0.9987 | 0.6863 | 1.0000 |
| F1 | cross:NFL-NHL | 10 | -0.6106 | 0.9971 | 0.8831 | 1.0000 |
| F2 | cross:NBA-NCAAB | 127 | -0.0015 | 0.9937 | 0.8092 | 1.0000 |
| F2 | cross:NBA-NFL | 28 | 0.0001 | 1.0017 | 0.5754 | 1.0000 |
| F2 | cross:NBA-NHL | 51 | -0.0022 | 0.9995 | 0.5784 | 1.0000 |
| F2 | cross:NCAAB-NFL | 24 | 0.0186 | 1.0009 | 0.2258 | 1.0000 |
| F2 | cross:NCAAB-NHL | 39 | 0.0166 | 1.0422 | 0.3267 | 1.0000 |
| F2 | cross:NFL-NHL | 9 | 0.0671 | 1.0002 | 0.7942 | 1.0000 |

## 2. Same-date correlation / VIF audit (full universe)

### Train-fold fitted cells

| Fold | Cell | n games/dates | rho | rho 95% CI (date) | VIF | VIF 95% CI (date) | VIF 95% CI (game) | perm p | BH q | Holm q |
|---|---|---:|---:|---|---:|---|---|---:|---:|---:|
| F1 | within:NBA | 421/152 | -0.0000 | [-0.0002, 0.0006] | 0.9324 | [0.6426, 1.6627] | [1.3237, 12.2236] | 0.3916 | 1.0000 | 1.0000 |
| F1 | within:NFL | 173/46 | 0.0000 | [0.0000, 0.0000] | 1.0000 | [1.0000, 1.0000] | [1.0000, 1.0000] | 1.0000 | 1.0000 | 1.0000 |
| F1 | within:NHL | 104/102 | -0.0000 | [-0.0000, -0.0000] | 1.0000 | [1.0000, 1.0000] | [1.0000, 1.0000] | 1.0000 | 1.0000 | 1.0000 |
| F2 | within:NBA | 856/313 | 0.0010 | [-0.0001, 0.0027] | 2.7257 | [0.7563, 5.2821] | [2.2186, 15.5481] | 0.0050 | 0.0400 | 0.2847 |
| F2 | within:NCAAB | 5688/149 | 0.0000 | [-0.0000, 0.0000] | 1.0000 | [1.0000, 1.0000] | [1.0000, 1.0000] | 1.0000 | 1.0000 | 1.0000 |
| F2 | within:NFL | 363/95 | 0.0000 | [0.0000, 0.0000] | 1.0000 | [1.0000, 1.0000] | [1.0000, 1.0000] | 1.0000 | 1.0000 | 1.0000 |
| F2 | within:NHL | 199/197 | -0.0000 | [-0.0000, -0.0000] | 1.0000 | [1.0000, 1.0000] | [1.0000, 1.0000] | 1.0000 | 1.0000 | 1.0000 |
| F1 | cross:NBA-NFL | /24 | 0.0000 | [-0.0000, 0.0000] | 1.0000 | [NA, NA] | [1.0000, 1.0000] | 0.5295 | 1.0000 | 1.0000 |
| F1 | cross:NBA-NHL | /84 | 0.0000 | [-0.0000, 0.0000] | 1.0000 | [NA, NA] | [1.0000, 1.0000] | 1.0000 | 1.0000 | 1.0000 |
| F1 | cross:NFL-NHL | /19 | 0.0000 | [0.0000, 0.0000] | 1.0000 | [NA, NA] | [1.0000, 1.0000] | 1.0000 | 1.0000 | 1.0000 |
| F2 | cross:NBA-NCAAB | /139 | -0.0000 | [-0.0000, 0.0000] | 1.0000 | [NA, NA] | [1.0000, 1.0000] | 0.5115 | 1.0000 | 1.0000 |
| F2 | cross:NBA-NFL | /53 | 0.0000 | [-0.0000, 0.0000] | 1.0000 | [NA, NA] | [1.0000, 1.0000] | 0.8022 | 1.0000 | 1.0000 |
| F2 | cross:NBA-NHL | /166 | 0.0000 | [-0.0000, 0.0000] | 1.0000 | [NA, NA] | [1.0000, 1.0000] | 1.0000 | 1.0000 | 1.0000 |
| F2 | cross:NCAAB-NFL | /24 | -0.0000 | [-0.0000, 0.0000] | 1.0000 | [NA, NA] | [1.0000, 1.0000] | 1.0000 | 1.0000 | 1.0000 |
| F2 | cross:NCAAB-NHL | /71 | -0.0000 | [-0.0000, 0.0000] | 1.0000 | [NA, NA] | [1.0000, 1.0000] | 1.0000 | 1.0000 | 1.0000 |
| F2 | cross:NFL-NHL | /37 | -0.0000 | [-0.0000, 0.0000] | 1.0000 | [NA, NA] | [1.0000, 1.0000] | 1.0000 | 1.0000 | 1.0000 |

### OOS test-fold cells (descriptive validation)

| Fold | Cell | n games/dates | rho | VIF | perm p | BH q |
|---|---|---:|---:|---:|---:|---:|
| F1 | within:NBA | 161 | 0.0018 | 4.3740 | 0.0010 | 0.0128 |
| F1 | within:NFL | 49 | 0.0000 | 1.0000 | 1.0000 | 1.0000 |
| F1 | within:NHL | 95 | NA | 1.0000 | 1.0000 | 1.0000 |
| F2 | within:NBA | 159 | -0.0001 | 0.8324 | 0.9351 | 1.0000 |
| F2 | within:NCAAB | 145 | -0.0000 | 1.0000 | 1.0000 | 1.0000 |
| F2 | within:NFL | 48 | 0.0000 | 1.0000 | 1.0000 | 1.0000 |
| F2 | within:NHL | 91 | NA | 1.0000 | 1.0000 | 1.0000 |
| F1 | cross:NBA-NFL | 29 | -0.0000 | 1.0000 | 0.9411 | 1.0000 |
| F1 | cross:NBA-NHL | 82 | 0.0000 | 1.0000 | 1.0000 | 1.0000 |
| F1 | cross:NFL-NHL | 18 | -0.0000 | 1.0000 | 1.0000 | 1.0000 |
| F2 | cross:NBA-NCAAB | 134 | -0.0000 | 1.0000 | 0.7862 | 1.0000 |
| F2 | cross:NBA-NFL | 28 | 0.0000 | 1.0000 | 0.7123 | 1.0000 |
| F2 | cross:NBA-NHL | 79 | 0.0000 | 1.0000 | 1.0000 | 1.0000 |
| F2 | cross:NCAAB-NFL | 24 | -0.0000 | 1.0000 | 1.0000 | 1.0000 |
| F2 | cross:NCAAB-NHL | 67 | -0.0000 | 1.0000 | 1.0000 | 1.0000 |
| F2 | cross:NFL-NHL | 17 | 0.0000 | 1.0000 | 1.0000 | 1.0000 |

## 3. Pooled overall VIF (all active sports on date)

| Fold | Set | Universe | n legs | VIF_all | 95% CI (date) | VIF_dollar | perm p (cross-preserving) | BH q | Holm q |
|---|---|---|---:|---:|---|---:|---:|---:|---:|
| F1 | train | highprob | 114247 | 6.2503 | [1.5194, 11.9777] | 5.6102 | 0.7602 | 0.9161 | 1.0000 |
| F1 | train | full | 280924 | 1.0414 | [0.2530, 2.4390] | 5.1921 | 0.7103 | 0.9161 | 1.0000 |
| F1 | test | highprob | 123703 | 10.7582 | [1.6576, 24.4335] | 4.9709 | 0.2657 | 0.9161 | 1.0000 |
| F1 | test | full | 300652 | 1.5460 | [0.1645, 4.5316] | 4.3757 | 0.9161 | 0.9161 | 1.0000 |
| F2 | train | highprob | 239984 | 8.6976 | [2.7402, 17.6320] | 5.2989 | 0.5055 | 0.9161 | 1.0000 |
| F2 | train | full | 615476 | 1.3170 | [0.2832, 3.2060] | 4.8507 | 0.5225 | 0.9161 | 1.0000 |
| F2 | test | highprob | 119715 | 12.5575 | [1.1086, 34.1430] | 4.1586 | 0.4216 | 0.9161 | 1.0000 |
| F2 | test | full | 324348 | 0.5558 | [0.0835, 1.4836] | 4.5123 | 0.8182 | 0.9161 | 1.0000 |

## 4. Lower-tail co-crash probabilities (test-fold dates, train q10 thresholds)

| Fold | Universe | Pair | Shared dates | P(A<q10) | P(B<q10) | Observed co-crash | Indep expected | Lift | Perm p | BH q | Holm q |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | highprob | NBA-NFL | 29 | 0.0345 | 0.1724 | 0.0000 | 0.0059 | 0.0000 | 1.0000 | 1.0000 | 1.0000 |
| F1 | highprob | NBA-NHL | 38 | 0.1579 | 0.4737 | 0.0789 | 0.0748 | 1.0556 | 0.6049 | 1.0000 | 1.0000 |
| F1 | highprob | NFL-NHL | 10 | 0.2000 | 0.7000 | 0.1000 | 0.1400 | 0.7143 | 0.9344 | 1.0000 | 1.0000 |
| F1 | full | NBA-NFL | 29 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | NA | 1.0000 | 1.0000 | 1.0000 |
| F1 | full | NBA-NHL | 82 | 0.0122 | 0.0000 | 0.0000 | 0.0000 | NA | 1.0000 | 1.0000 | 1.0000 |
| F1 | full | NFL-NHL | 18 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | NA | 1.0000 | 1.0000 | 1.0000 |
| F2 | highprob | NBA-NCAAB | 127 | 0.0394 | 0.1024 | 0.0000 | 0.0040 | 0.0000 | 1.0000 | 1.0000 | 1.0000 |
| F2 | highprob | NBA-NFL | 28 | 0.1071 | 0.4286 | 0.0357 | 0.0459 | 0.7778 | 0.8238 | 1.0000 | 1.0000 |
| F2 | highprob | NBA-NHL | 51 | 0.0784 | 0.0000 | 0.0000 | 0.0000 | NA | 1.0000 | 1.0000 | 1.0000 |
| F2 | highprob | NCAAB-NFL | 24 | 0.1667 | 0.5000 | 0.1250 | 0.0833 | 1.5000 | 0.2901 | 1.0000 | 1.0000 |
| F2 | highprob | NCAAB-NHL | 39 | 0.1026 | 0.0000 | 0.0000 | 0.0000 | NA | 1.0000 | 1.0000 | 1.0000 |
| F2 | highprob | NFL-NHL | 9 | NA | NA | NA | NA | NA | NA | NA | NA | <!-- too_few_shared_dates -->
| F2 | full | NBA-NCAAB | 134 | 0.0672 | 0.0000 | 0.0000 | 0.0000 | NA | 1.0000 | 1.0000 | 1.0000 |
| F2 | full | NBA-NFL | 28 | 0.1071 | 0.0000 | 0.0000 | 0.0000 | NA | 1.0000 | 1.0000 | 1.0000 |
| F2 | full | NBA-NHL | 79 | 0.0380 | 0.0000 | 0.0000 | 0.0000 | NA | 1.0000 | 1.0000 | 1.0000 |
| F2 | full | NCAAB-NFL | 24 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | NA | 1.0000 | 1.0000 | 1.0000 |
| F2 | full | NCAAB-NHL | 67 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | NA | 1.0000 | 1.0000 | 1.0000 |
| F2 | full | NFL-NHL | 17 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | NA | 1.0000 | 1.0000 | 1.0000 |

## 5. Train-fitted VIF Kelly haircut: OOS simulation

Kelly: fractional lambda=0.25, per-leg cap=0.05, slate cap=0.50; adjusted stakes = unadjusted * min(1, 1/VIF_train). Fees: exact Kalshi taker (primary), maker stress test. Max drawdown 95th percentile from paired date-cluster bootstrap (B>=1000).

| Fold | Universe | Fee | VIF_train | Scaler | Unadj logW | Adj logW | dLogW 95% CI | Unadj Sharpe | Adj Sharpe | dSharpe | DD95 unadj | DD95 adj | DD95 cut (rel) | Sharpe not lost | Ruin unadj | Ruin adj | p dLogW | p DD cut |
|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|
| F1 | highprob | taker | 6.2503 | 0.1600 | -2.1525 | -0.3140 | [0.7448, 2.9927] | -3.496 | -3.496 | -0.000 | 0.9657 | 0.3928 | 59.3311% | True | 0.993 | 0.000 | 0.0010 | 0.0010 |
| F1 | highprob | maker | 6.2503 | 0.1600 | -1.5132 | -0.2125 | [0.2521, 2.4554] | -2.329 | -2.329 | 0.000 | 0.9352 | 0.3319 | 64.5140% | True | 0.935 | 0.000 | 0.0110 | 0.0010 |
| F1 | full | taker | 1.0414 | 0.9602 | -5.1600 | -4.9390 | [0.1529, 0.2899] | -7.442 | -7.442 | 0.000 | 0.9985 | 0.9980 | 0.0484% | True | 1.000 | 1.000 | 0.0010 | 0.0010 |
| F1 | full | maker | 1.0414 | 0.9602 | -4.2824 | -4.0971 | [0.1219, 0.2579] | -6.065 | -6.065 | 0.000 | 0.9965 | 0.9955 | 0.0971% | True | 1.000 | 1.000 | 0.0010 | 0.0010 |
| F2 | highprob | taker | 8.6976 | 0.1150 | -1.7656 | -0.1793 | [0.4211, 2.8028] | -2.662 | -2.662 | 0.000 | 0.9530 | 0.2766 | 70.9767% | True | 0.969 | 0.000 | 0.0010 | 0.0010 |
| F2 | highprob | maker | 8.6976 | 0.1150 | -1.0884 | -0.1012 | [-0.1439, 2.0907] | -1.454 | -1.454 | -0.000 | 0.8957 | 0.2081 | 76.7690% | True | 0.787 | 0.000 | 0.0440 | 0.0010 |
| F2 | full | taker | 1.3170 | 0.7593 | -4.6078 | -3.4519 | [0.8685, 1.4586] | -8.184 | -8.184 | 0.000 | 0.9965 | 0.9856 | 1.0923% | True | 1.000 | 1.000 | 0.0010 | 0.0010 |
| F2 | full | maker | 1.3170 | 0.7593 | -3.5130 | -2.6268 | [0.5986, 1.1798] | -6.305 | -6.305 | 0.000 | 0.9892 | 0.9662 | 2.3184% | True | 1.000 | 1.000 | 0.0010 | 0.0010 |

Notes: haircut scaler is 1/VIF_train for the pooled all-sport standardized-residual VIF on the same universe. If VIF_train <= 1, scaler is capped at 1. The raw prior model probability is overconfident in NFL/NHL (e.g., NFL high-prob bin p_hat~0.89 vs realized hit~0.59), so the unadjusted raw-p Kelly baseline has negative Sharpe; its log-wealth/DD 'improvement' from scaling down is mainly de-risking a negative-EV baseline, not evidence of a deployable edge. The protocol gate is therefore decided by the train-fold VIF significance condition, which fails in both folds after BH.

## 6. Multiplicity and gate details

- Registered p-value families: correlation cells=64, overall cells=8, co-crash cells=17, Kelly haircut comparisons=16.
- BH = Benjamini-Hochberg, Holm = family-wise step-down; both within each family.
- Correlation gate passes (train folds): 0
- Correlation gate passes (test folds): 1
  - {'universe': 'highprob', 'kind': 'within_sport', 'cell': 'within:NFL', 'F1_vif': 8.64518517, 'F2_vif': 12.63362658, 'F1_p': 0.000999, 'F2_p': 0.000999, 'F1_q_bh': 0.01278721, 'F2_q_bh': 0.01278721}
- Haircut gate: {'highprob': {'per_fold': {'F1': True, 'F2': True}, 'both_folds_pass': True}, 'full': {'per_fold': {'F1': True, 'F2': True}, 'both_folds_pass': True}}
- Gate thresholds: {'vif_gt': 1.15, 'p_le': 0.05, 'bh_q_le': 0.05, 'dd_cut_rel_ge': 0.15, 'sharpe_loss_tol': 0.01}

## 7. Limitations and disk hygiene

- Historical asks are book/consensus proxies, not executable Kalshi asks; F3 Dec-2026 is not in the specified parquet inputs and was not used.
- NCAAB has no 2023-24 training rows, so it appears only in F2.
- No SQLite database was opened; no bets, RFQs, trading APIs, recorder processes, live models or secrets were touched.
- No raw prediction dumps were written; only this markdown report, its JSON metrics, and the script remain.
