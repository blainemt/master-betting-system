# SLQ-021 - Cross-book dispersion and thin-book vetoes for multi-leg parlay and staggered round-robin construction

## Bottom line
- **Verdict: NO EDGE / NO DEPLOYABLE FIX.** No real-vig cell improves ROI in both F1 and F2 with date- and game-clustered CIs above zero; the entire real-vig grid has zero BH q<=0.05 (min q=0.097) and zero Holm q<=0.05; F3 has only 13 gated dates (<14) and no Dec-2026 dispersion coverage; translated_main_fair (zero-vig proxy) is non-executable and banned from EDGE claims.
- Confidence: moderate-high for no demonstrated real-vig edge under this protocol; low power to rule out small effects in the thin real-vig sample.
- Primary real-vig universe (separate, never mixed with translated_main_fair): `consensus_main` NBA + `book_contract` NFL/NHL. Real-vig covered p>=0.80: 7,790 rows; p>=0.90: 2,038 rows across TRAIN/F1/F2. Zero-vig `translated_main_fair` is non-executable (`ask==fair`) and is used only as a mechanism diagnostic.

## Data, guardrails, and coverage
- Inputs: `fs_parlay_legs.parquet`, `fbq258_work/gated_legs.parquet`, `fs_parlay_part_nba_2023-24_scored.parquet`, `fs_parlay_scored_nfl.parquet`, `fs_parlay_scored_nhl.parquet`, `fs_parlay_forward_legs.parquet`, `rfq_fills.csv`; `data/odds_hist.db` was opened read-only (`mode=ro`) during panel construction. No `master.db`, bets, APIs, secrets, or git writes.
- Dispersion: per player-date-market main line from `odds_hist` no-vig implied probabilities (latest snapshot per book-line, overround filter); `std_p` attached to all legs of that player-date-market on ET slate date. Coverage = finite `std_p`, `n_books`, `hit`, `ask in (0,1)`.
- **Calibration warning:** `p_prior` is a score, not calibrated on real-vig: covered real-vig mean `p_prior` is 0.86-0.94 while realized `hit` is only 0.53-0.66. On zero-vig rows `ask==fair` and hit matches ask/fair by construction. Pools p>=0.80 / p>=0.90 are parent-protocol cuts, not 80%/90% win probabilities.

| universe | pool | fold | raw n | covered n | coverage | mean p | hit | ask | fair | std_p med | books med |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| REALVIG | 0.80 | F1_2024-25 | 2937 | 2577 | 87.7% | 0.864 | 0.579 | 0.614 | 0.574 | 0.0102 | 4 |
| REALVIG | 0.80 | F2_2025-26 | 2553 | 2029 | 79.5% | 0.861 | 0.535 | 0.565 | 0.530 | 0.0096 | 4 |
| REALVIG | 0.80 | TRAIN_2023-24 | 3337 | 3184 | 95.4% | 0.873 | 0.660 | 0.676 | 0.632 | 0.0079 | 5 |
| ZEROVIG | 0.80 | F1_2024-25 | 109390 | 103487 | 94.6% | 0.907 | 0.881 | 0.885 | 0.885 | 0.0131 | 5 |
| ZEROVIG | 0.80 | F2_2025-26 | 105108 | 98873 | 94.1% | 0.907 | 0.883 | 0.884 | 0.884 | 0.0116 | 6 |
| ZEROVIG | 0.80 | TRAIN_2023-24 | 96304 | 91014 | 94.5% | 0.907 | 0.876 | 0.884 | 0.884 | 0.0097 | 7 |
| REALVIG | 0.90 | F1_2024-25 | 747 | 633 | 84.7% | 0.939 | 0.622 | 0.620 | 0.579 | 0.0102 | 4 |
| REALVIG | 0.90 | F2_2025-26 | 583 | 426 | 73.1% | 0.943 | 0.528 | 0.555 | 0.521 | 0.0086 | 4 |
| REALVIG | 0.90 | TRAIN_2023-24 | 1003 | 979 | 97.6% | 0.940 | 0.717 | 0.717 | 0.671 | 0.0070 | 4 |
| ZEROVIG | 0.90 | F1_2024-25 | 61573 | 58003 | 94.2% | 0.951 | 0.920 | 0.929 | 0.929 | 0.0133 | 5 |
| ZEROVIG | 0.90 | F2_2025-26 | 58973 | 55259 | 93.7% | 0.951 | 0.924 | 0.930 | 0.930 | 0.0118 | 6 |
| ZEROVIG | 0.90 | TRAIN_2023-24 | 53905 | 50866 | 94.4% | 0.951 | 0.913 | 0.926 | 0.926 | 0.0097 | 7 |

Real-vig p>=0.80 coverage by sport/fold:
| fold | sport | raw n | covered n | coverage | mean p | hit | ask |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F1_2024-25 | NBA | 1251 | 992 | 79.3% | 0.859 | 0.576 | 0.594 |
| F1_2024-25 | NFL | 1610 | 1517 | 94.2% | 0.869 | 0.579 | 0.624 |
| F1_2024-25 | NHL | 76 | 68 | 89.5% | 0.837 | 0.632 | 0.668 |
| F2_2025-26 | NBA | 884 | 728 | 82.4% | 0.851 | 0.573 | 0.578 |
| F2_2025-26 | NFL | 1598 | 1233 | 77.2% | 0.867 | 0.500 | 0.550 |
| F2_2025-26 | NHL | 71 | 68 | 95.8% | 0.840 | 0.750 | 0.692 |
| TRAIN_2023-24 | NBA | 1070 | 989 | 92.4% | 0.865 | 0.575 | 0.574 |
| TRAIN_2023-24 | NFL | 1649 | 1595 | 96.7% | 0.874 | 0.652 | 0.681 |
| TRAIN_2023-24 | NHL | 618 | 600 | 97.1% | 0.882 | 0.818 | 0.832 |

## Protocol (frozen)
- Pools: `p_prior >= 0.80` and `>= 0.90` (within `[0.80,0.99]`). Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26. Nov 28-29 excluded; no F3 refit.
- Gates compared on the matched finite-dispersion universe: `BASELINE_NO_VETO`; `VETO30_STD` (keep `std_p <= train-fold q70`); `LIQUID_ONLY` (`n_books >= 5`); `STD_VETO30_AND_LIQUID` (both). Thresholds fit only on same-universe train rows.
- 16 primary architectures: independent-game distinct-gid parlays K=2..5 under `IND_RFQ` (ticket cost = prod(ask)/H(K), all-in empirical RFQ haircut) and `IND_DECOMP` (ticket cost = prod(ask+fee_taker(ask))), plus staggered all-combination `RR_C2`/`RR_C3` over ask-gap deltas `{0, 0.641c, 1.5c, 3.0c}`. Exact per-date mean ROI via DP elementary-symmetric coefficients and power sums, verified against brute force.
- Fees: taker `ceil(0.07*p*(1-p)*100 - 1e-12)/100`; maker sensitivity `ceil(0.0175*p*(1-p)*100 - 1e-12)/100`. Maker cells are labeled sensitivity only and not deployable.
- Metrics: daily slate ROI (equal-weight tickets), 0 on inactive dates (no bet); active-date ROI; Sharpe `mean/std*sqrt(D)`; log-wealth at 10% bankroll per slate; maxDD. Paired date-clustered and game-clustered bootstraps B=1000. Random-drop null matches each gate's eligible leg count per date (R=500 real-vig, R=100 proxy). BH+Holm across the full tested real-vig grid (9 metric-cluster families, including maker cells).
- RFQ haircut H(K): K=H2: H=0.982554 (exact n_legs=2 median fill_fair_a, n=1), K=H3: H=0.967992 (nearest 2<=n_legs<=4 median (0.982554,0.953430), n=2), K=H4: H=0.953430 (exact n_legs=4 median fill_fair_a, n=1), K=H5: H=0.953430 (extrapolated: no K=5 fills; carry K=4, n=0). Sensitivity grid H in {0.85, 0.90, 0.9534, 0.9680, 0.9825}.

## Gate fit and nonstationarity
| tag | pool | fold | train n | test n | dates | q70 train | test std med | VETO30 drop | LIQUID drop | BOTH drop | med N/date |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| REALVIG_NBA | 0.80 | F1_2024-25 | 989 | 992 | 152 | 0.0128 | 0.0117 | 45.3% | 65.0% | 84.4% | 5.0 |
| REALVIG_NBA | 0.80 | F2_2025-26 | 1981 | 728 | 140 | 0.0150 | 0.0119 | 32.8% | 48.2% | 65.9% | 3.5 |
| REALVIG_NBA | 0.90 | F1_2024-25 | 249 | 205 | 76 | 0.0123 | 0.0126 | 50.7% | 72.7% | 88.3% | 2.0 |
| REALVIG_NBA | 0.90 | F2_2025-26 | 454 | 104 | 48 | 0.0150 | 0.0111 | 26.0% | 52.9% | 66.3% | 1.0 |
| REALVIG_NFL | 0.80 | F1_2024-25 | 1595 | 1517 | 49 | 0.0142 | 0.0097 | 28.5% | 54.4% | 68.2% | 15.0 |
| REALVIG_NFL | 0.80 | F2_2025-26 | 3112 | 1233 | 47 | 0.0140 | 0.0087 | 23.4% | 56.2% | 67.0% | 14.0 |
| REALVIG_NFL | 0.90 | F1_2024-25 | 499 | 426 | 41 | 0.0142 | 0.0093 | 29.6% | 58.7% | 71.1% | 7.0 |
| REALVIG_NFL | 0.90 | F2_2025-26 | 925 | 319 | 36 | 0.0142 | 0.0083 | 19.4% | 59.9% | 67.7% | 6.0 |
| REALVIG_NHL | 0.80 | F1_2024-25 | 600 | 68 | 46 | 0.0055 | 0.0060 | 54.4% | 82.4% | 92.6% | 1.0 |
| REALVIG_NHL | 0.80 | F2_2025-26 | 668 | 68 | 55 | 0.0057 | 0.0040 | 27.9% | 91.2% | 94.1% | 1.0 |
| REALVIG_NHL | 0.90 | F1_2024-25 | 231 | 2 | 2 | 0.0049 | 0.0031 | 0.0% | 100.0% | 100.0% | 1.0 |
| REALVIG_NHL | 0.90 | F2_2025-26 | 233 | 3 | 3 | 0.0049 | 0.0030 | 0.0% | 100.0% | 100.0% | 1.0 |
| REALVIG_POOLED | 0.80 | F1_2024-25 | 3184 | 2577 | 180 | 0.0126 | 0.0102 | 38.6% | 59.3% | 77.3% | 8.0 |
| REALVIG_POOLED | 0.80 | F2_2025-26 | 5761 | 2029 | 172 | 0.0135 | 0.0096 | 31.0% | 54.5% | 70.8% | 5.0 |
| REALVIG_POOLED | 0.90 | F1_2024-25 | 979 | 633 | 110 | 0.0122 | 0.0102 | 41.4% | 63.3% | 79.9% | 3.0 |
| REALVIG_POOLED | 0.90 | F2_2025-26 | 1612 | 426 | 81 | 0.0132 | 0.0086 | 26.1% | 58.5% | 71.1% | 3.0 |
| ZEROVIG_PROXY_NBA | 0.80 | F1_2024-25 | 91014 | 103487 | 161 | 0.0135 | 0.0131 | 48.1% | 37.7% | 70.7% | 662.0 |
| ZEROVIG_PROXY_NBA | 0.80 | F2_2025-26 | 194501 | 98873 | 159 | 0.0154 | 0.0116 | 28.0% | 27.1% | 47.9% | 642.0 |
| ZEROVIG_PROXY_NBA | 0.90 | F1_2024-25 | 50866 | 58003 | 161 | 0.0135 | 0.0133 | 48.8% | 36.8% | 71.1% | 372.0 |
| ZEROVIG_PROXY_NBA | 0.90 | F2_2025-26 | 108869 | 55259 | 159 | 0.0155 | 0.0118 | 28.4% | 25.8% | 47.3% | 358.0 |

Train dispersion is lower than test dispersion in several folds, so VETO30 drops more than 30% out-of-sample (F1 pooled 38.6%, NBA 45.3%; F2 pooled 30.9%, NBA 32.8%). `LIQUID_ONLY` drops 55-65% of real-vig legs because test-fold median `n_books` is only 3-4. This is a real-vig breadth constraint, not a software artifact.

## Primary real-vig results (F1/F2, 16 primary architectures)
Aggregate across the 16 primary architectures for REALVIG_POOLED and REALVIG_NBA (full per-cell grid is in JSON):
| tag | pool | fold | gate | estimable/16 | mean dROI | median dROI | # dROI>0 | mean dSharpe | mean dLogW | base act | gate act | # date CI>0 | # game CI>0 | min BH q(ROI) | # null p<=.05 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| REALVIG_NBA | 0.80 | F1_2024-25 | LIQUID_ONLY | 14 | +0.0283 | +0.0329 | 10 | +0.4444 | +0.5092 | 0.58 | 0.30 | 0 | 0 | +0.4894 | 0 |
| REALVIG_NBA | 0.80 | F1_2024-25 | STD_VETO30_AND_LIQUID | 12 | +0.0435 | +0.0349 | 12 | -0.4280 | +0.8798 | 0.66 | 0.15 | 0 | 0 | +0.4325 | 0 |
| REALVIG_NBA | 0.80 | F1_2024-25 | VETO30_STD | 16 | -0.0170 | -0.0144 | 7 | -0.3390 | -0.2554 | 0.51 | 0.41 | 0 | 0 | +0.7727 | 0 |
| REALVIG_NBA | 0.80 | F2_2025-26 | LIQUID_ONLY | 14 | +0.0043 | -0.0052 | 6 | +0.1775 | +0.1275 | 0.52 | 0.33 | 0 | 2 | +0.4766 | 0 |
| REALVIG_NBA | 0.80 | F2_2025-26 | STD_VETO30_AND_LIQUID | 14 | -0.0062 | -0.0093 | 6 | +0.0222 | +0.1562 | 0.52 | 0.24 | 1 | 2 | +0.3204 | 0 |
| REALVIG_NBA | 0.80 | F2_2025-26 | VETO30_STD | 14 | -0.0521 | -0.0487 | 4 | -0.8753 | -0.5666 | 0.52 | 0.42 | 0 | 0 | +0.6299 | 0 |
| REALVIG_NBA | 0.90 | F1_2024-25 | LIQUID_ONLY | 10 | -0.0532 | -0.0002 | 5 | -0.0257 | -0.2037 | 0.43 | 0.12 | 0 | 0 | +0.4766 | 4 |
| REALVIG_NBA | 0.90 | F1_2024-25 | STD_VETO30_AND_LIQUID | 10 | -0.0927 | -0.0714 | 2 | -0.8102 | -0.4173 | 0.43 | 0.02 | 0 | 0 | +0.7173 | 0 |
| REALVIG_NBA | 0.90 | F1_2024-25 | VETO30_STD | 12 | -0.0877 | -0.0851 | 4 | -0.7787 | -0.4747 | 0.37 | 0.17 | 0 | 0 | +0.7748 | 0 |
| REALVIG_NBA | 0.90 | F2_2025-26 | LIQUID_ONLY | 10 | +0.0612 | +0.0410 | 8 | +0.0069 | +0.3573 | 0.36 | 0.18 | 4 | 4 | +0.1975 | 0 |
| REALVIG_NBA | 0.90 | F2_2025-26 | STD_VETO30_AND_LIQUID | 10 | +0.0468 | +0.0399 | 8 | -0.4716 | +0.3158 | 0.36 | 0.12 | 0 | 0 | +0.5073 | 0 |
| REALVIG_NBA | 0.90 | F2_2025-26 | VETO30_STD | 12 | +0.0346 | +0.0435 | 10 | +0.2145 | +0.2041 | 0.31 | 0.22 | 0 | 2 | +0.4802 | 0 |
| REALVIG_POOLED | 0.80 | F1_2024-25 | LIQUID_ONLY | 16 | -0.0175 | -0.0229 | 5 | -0.8177 | -0.2187 | 0.62 | 0.39 | 0 | 0 | +0.6947 | 0 |
| REALVIG_POOLED | 0.80 | F1_2024-25 | STD_VETO30_AND_LIQUID | 16 | +0.0399 | +0.0401 | 13 | +0.1147 | +0.8762 | 0.62 | 0.23 | 0 | 2 | +0.3835 | 0 |
| REALVIG_POOLED | 0.80 | F1_2024-25 | VETO30_STD | 16 | +0.0141 | +0.0163 | 10 | +0.4696 | +0.1546 | 0.62 | 0.53 | 0 | 0 | +0.5843 | 0 |
| REALVIG_POOLED | 0.80 | F2_2025-26 | LIQUID_ONLY | 16 | +0.0506 | +0.0495 | 14 | +0.6481 | +0.8438 | 0.56 | 0.38 | 1 | 5 | +0.2821 | 0 |
| REALVIG_POOLED | 0.80 | F2_2025-26 | STD_VETO30_AND_LIQUID | 16 | +0.0522 | +0.0360 | 14 | +0.6380 | +0.9571 | 0.56 | 0.27 | 0 | 1 | +0.3835 | 0 |
| REALVIG_POOLED | 0.80 | F2_2025-26 | VETO30_STD | 16 | +0.0088 | +0.0049 | 11 | +0.1598 | +0.1664 | 0.56 | 0.48 | 0 | 2 | +0.3886 | 0 |
| REALVIG_POOLED | 0.90 | F1_2024-25 | LIQUID_ONLY | 16 | -0.0760 | -0.0205 | 4 | -0.6964 | -0.5741 | 0.42 | 0.21 | 0 | 0 | +0.7657 | 0 |
| REALVIG_POOLED | 0.90 | F1_2024-25 | STD_VETO30_AND_LIQUID | 16 | -0.0723 | -0.0477 | 6 | -0.6973 | -0.4609 | 0.42 | 0.12 | 0 | 0 | +0.5992 | 0 |
| REALVIG_POOLED | 0.90 | F1_2024-25 | VETO30_STD | 16 | -0.0514 | -0.0358 | 1 | -0.4914 | -0.4027 | 0.42 | 0.29 | 0 | 0 | +0.8584 | 4 |
| REALVIG_POOLED | 0.90 | F2_2025-26 | LIQUID_ONLY | 16 | +0.0236 | +0.0286 | 10 | +0.1560 | +0.3062 | 0.40 | 0.23 | 0 | 1 | +0.4766 | 0 |
| REALVIG_POOLED | 0.90 | F2_2025-26 | STD_VETO30_AND_LIQUID | 16 | +0.0381 | +0.0418 | 12 | +0.3032 | +0.4405 | 0.40 | 0.16 | 2 | 3 | +0.2267 | 0 |
| REALVIG_POOLED | 0.90 | F2_2025-26 | VETO30_STD | 16 | +0.0433 | +0.0616 | 14 | +0.5660 | +0.3999 | 0.40 | 0.31 | 3 | 4 | +0.2267 | 1 |

### Near-candidates (any both-fold positive date ROI, game ROI, or logW)
There are **zero** real-vig cells with both date- and game-clustered ROI CI lower bounds above zero in both folds, and **zero** cells with grid BH q<=0.05. The cells closest to a signal are below (all fail at least CI, null, breadth, or multiplicity):
| tag | pool | gate | arch | F1 dROI | F2 dROI | F1 date lo | F2 date lo | F1 game lo | F2 game lo | F1 BH q | F2 BH q | F1 null p | F2 null p | F1 base ROI | F2 base ROI | F1 gate ROI | F2 gate ROI | F1 base act | F2 base act | F1 gate act | F2 gate act |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| REALVIG_POOLED | 0.80 | STD_VETO30_AND_LIQUID | RR_C3_D3p0c | +0.105 | +0.146 | -0.003 | -0.004 | +0.022 | +0.012 | +0.383 | +0.383 | +0.920 | +0.132 | -0.230 | -0.127 | -0.125 | +0.019 | 0.82 | 0.72 | 0.25 | 0.31 |
| REALVIG_NFL | 0.80 | STD_VETO30_AND_LIQUID | IND_RFQ_K2 | +0.054 | +0.119 | -0.016 | -0.038 | +0.014 | +0.017 | +0.477 | +0.494 | +0.130 | +0.046 | -0.045 | -0.101 | +0.009 | +0.018 | 0.45 | 0.51 | 0.41 | 0.43 |
| REALVIG_NFL | 0.80 | STD_VETO30_AND_LIQUID | IND_DECOMP_K2 | +0.054 | +0.117 | -0.011 | -0.031 | +0.016 | +0.021 | +0.456 | +0.487 | +0.126 | +0.046 | -0.064 | -0.122 | -0.010 | -0.004 | 0.45 | 0.51 | 0.41 | 0.43 |

### Breadth / active-rate collapse (REALVIG_POOLED and REALVIG_NBA)
| tag | pool | fold | gate | base ROI | gate ROI | dROI | base act | gate act | base med N | gate med N | gate mean tickets (active) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| REALVIG_POOLED | 0.80 | F1_2024-25 | VETO30_STD | -0.1406 | -0.0933 | 0.0473 | 0.82 | 0.67 | 8.0 | 4.0 | 3,288 |
| REALVIG_POOLED | 0.80 | F1_2024-25 | LIQUID_ONLY | -0.1406 | -0.1767 | -0.0361 | 0.82 | 0.48 | 8.0 | 2.0 | 1,604 |
| REALVIG_POOLED | 0.80 | F1_2024-25 | STD_VETO30_AND_LIQUID | -0.1406 | -0.1085 | 0.0320 | 0.82 | 0.25 | 8.0 | 1.0 | 893 |
| REALVIG_POOLED | 0.80 | F2_2025-26 | VETO30_STD | -0.0330 | -0.0319 | 0.0012 | 0.72 | 0.60 | 5.0 | 3.0 | 3,017 |
| REALVIG_POOLED | 0.80 | F2_2025-26 | LIQUID_ONLY | -0.0330 | 0.0558 | 0.0888 | 0.72 | 0.48 | 5.0 | 2.0 | 752 |
| REALVIG_POOLED | 0.80 | F2_2025-26 | STD_VETO30_AND_LIQUID | -0.0330 | 0.0729 | 0.1059 | 0.72 | 0.31 | 5.0 | 1.0 | 424 |
| REALVIG_POOLED | 0.90 | F1_2024-25 | VETO30_STD | 0.2932 | 0.1469 | -0.1463 | 0.53 | 0.32 | 3.0 | 1.0 | 265 |
| REALVIG_POOLED | 0.90 | F1_2024-25 | LIQUID_ONLY | 0.2932 | 0.0015 | -0.2917 | 0.53 | 0.26 | 3.0 | 1.0 | 105 |
| REALVIG_POOLED | 0.90 | F1_2024-25 | STD_VETO30_AND_LIQUID | 0.2932 | 0.0020 | -0.2912 | 0.53 | 0.14 | 3.0 | 0.0 | 58 |
| REALVIG_POOLED | 0.90 | F2_2025-26 | VETO30_STD | -0.0031 | 0.0536 | 0.0567 | 0.52 | 0.37 | 3.0 | 1.0 | 381 |
| REALVIG_POOLED | 0.90 | F2_2025-26 | LIQUID_ONLY | -0.0031 | -0.0611 | -0.0580 | 0.52 | 0.25 | 3.0 | 1.0 | 80 |
| REALVIG_POOLED | 0.90 | F2_2025-26 | STD_VETO30_AND_LIQUID | -0.0031 | -0.0156 | -0.0125 | 0.52 | 0.20 | 3.0 | 0.0 | 54 |
| REALVIG_NBA | 0.80 | F1_2024-25 | VETO30_STD | -0.1446 | -0.1694 | -0.0248 | 0.72 | 0.55 | 5.0 | 3.0 | 40 |
| REALVIG_NBA | 0.80 | F1_2024-25 | LIQUID_ONLY | -0.1446 | -0.1079 | 0.0367 | 0.72 | 0.33 | 5.0 | 2.0 | 24 |
| REALVIG_NBA | 0.80 | F1_2024-25 | STD_VETO30_AND_LIQUID | -0.1446 | -0.1083 | 0.0363 | 0.72 | 0.12 | 5.0 | 1.0 | 5 |
| REALVIG_NBA | 0.80 | F2_2025-26 | VETO30_STD | 0.0859 | -0.0665 | -0.1523 | 0.61 | 0.49 | 3.5 | 2.0 | 66 |
| REALVIG_NBA | 0.80 | F2_2025-26 | LIQUID_ONLY | 0.0859 | 0.0499 | -0.0360 | 0.61 | 0.37 | 3.5 | 2.0 | 49 |
| REALVIG_NBA | 0.80 | F2_2025-26 | STD_VETO30_AND_LIQUID | 0.0859 | -0.0192 | -0.1050 | 0.61 | 0.22 | 3.5 | 1.0 | 24 |
| REALVIG_NBA | 0.90 | F1_2024-25 | VETO30_STD | 0.2361 | 0.0091 | -0.2270 | 0.34 | 0.11 | 2.0 | 1.0 | 13 |
| REALVIG_NBA | 0.90 | F1_2024-25 | LIQUID_ONLY | 0.2361 | 0.0198 | -0.2163 | 0.34 | 0.11 | 2.0 | 0.0 | 4 |
| REALVIG_NBA | 0.90 | F1_2024-25 | STD_VETO30_AND_LIQUID | 0.2361 | 0.0042 | -0.2319 | 0.34 | 0.01 | 2.0 | 0.0 | 4 |
| REALVIG_NBA | 0.90 | F2_2025-26 | VETO30_STD | -0.0996 | -0.0037 | 0.0959 | 0.31 | 0.15 | 1.0 | 1.0 | 14 |
| REALVIG_NBA | 0.90 | F2_2025-26 | LIQUID_ONLY | -0.0996 | -0.0797 | 0.0199 | 0.31 | 0.10 | 1.0 | 1.0 | 2 |
| REALVIG_NBA | 0.90 | F2_2025-26 | STD_VETO30_AND_LIQUID | -0.0996 | -0.0833 | 0.0163 | 0.31 | 0.08 | 1.0 | 0.0 | 2 |

`n_books>=5` cuts active-date coverage roughly in half or worse in pooled/NBA real-vig (e.g., pooled p80 F1 RR_C3 baseline 91% -> LIQUID 65%, BOTH 39%; NBA p80 F1 baseline 70% -> LIQUID 32%, BOTH 19%; p90 NBA baseline 45% -> BOTH 3%). K=4/K=5 and all 16-arch mean rates are lower still (see JSON).

### Risk / Sharpe / log-wealth / maxDD
- Both-fold risk-CI candidates: Sharpe CI lower>0 both folds = 0; logW CI lower>0 both folds = 1; maxDD improved both folds = 159 of 268 pairs, but after requiring breadth (gate act >= 0.8*base act and >=0.25 both folds) the joint risk-CI+breadth count is 0.
- No real-vig risk metric reaches grid BH q<=0.05 in either fold (min BH q for Sharpe/LogW date = 0.1975). Large positive dSharpe/dLogW in F2 NFL/pooled is offset by F1 CI crossing zero and/or breadth collapse.

## Multiplicity
| universe | metric | tests | min p | min BH q | BH q<=.05 | min Holm q | Holm q<=.05 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| REALVIG | LogW_date | 670 | 0.005994 | 0.1975 | 0 | 1 | 0 |
| REALVIG | LogW_game | 670 | 0.000999 | 0.09716 | 0 | 1 | 0 |
| REALVIG | LogW_null | 670 | 0.001996 | 0.103 | 0 | 1 | 0 |
| REALVIG | ROI_date | 670 | 0.005994 | 0.1975 | 0 | 1 | 0 |
| REALVIG | ROI_game | 670 | 0.000999 | 0.09716 | 0 | 1 | 0 |
| REALVIG | ROI_null | 670 | 0.001996 | 0.103 | 0 | 1 | 0 |
| REALVIG | Sharpe_date | 670 | 0.005994 | 0.1975 | 0 | 1 | 0 |
| REALVIG | Sharpe_game | 670 | 0.000999 | 0.09716 | 0 | 1 | 0 |
| REALVIG | Sharpe_null | 670 | 0.001996 | 0.103 | 0 | 1 | 0 |
| ZEROVIG | LogW_date | 240 | 0.007992 | 0.05679 | 0 | 1 | 0 |
| ZEROVIG | LogW_game | 240 | 0.000999 | 0.008991 | 20 | 1 | 0 |
| ZEROVIG | LogW_null | 240 | 0.009901 | 0.05694 | 0 | 1 | 0 |
| ZEROVIG | ROI_date | 240 | 0.006993 | 0.0512 | 0 | 1 | 0 |
| ZEROVIG | ROI_game | 240 | 0.000999 | 0.008991 | 20 | 1 | 0 |
| ZEROVIG | ROI_null | 240 | 0.009901 | 0.05694 | 0 | 1 | 0 |
| ZEROVIG | Sharpe_date | 240 | 0.000999 | 0.008991 | 93 | 1 | 0 |
| ZEROVIG | Sharpe_game | 240 | 0.000999 | 0.008991 | 153 | 1 | 0 |
| ZEROVIG | Sharpe_null | 240 | 0.009901 | 0.05694 | 0 | 1 | 0 |

Across the full REALVIG grid (6030 tests) min BH q=0.0972 and min Holm q=1.0000; 0 tests pass q<=0.05. Across the ZEROVIG proxy grid (2160 tests) 286 tests pass BH q<=0.05 (mostly Sharpe/ROI_game), but 0 pass Holm; these proxy rows are non-executable and barred from EDGE claims.

## Zero-vig `translated_main_fair` proxy (diagnostic only, NOT EDGE)
This universe has `ask==fair` by construction (no vig) and is non-executable. It is useful for mechanism/power diagnostics only. Aggregate across 16 primary architectures:
| pool | fold | gate | estimable/16 | mean dROI | median dROI | # dROI>0 | mean dSharpe | mean dLogW | base act | gate act | min BH q(ROI) | # null p<=.05 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.80 | F1_2024-25 | LIQUID_ONLY | 16 | +0.0012 | +0.0018 | 10 | +2.3677 | +0.0178 | 0.71 | 0.70 | 0.2869 | 0 |
| 0.80 | F1_2024-25 | STD_VETO30_AND_LIQUID | 16 | -0.0014 | +0.0005 | 8 | +4.7061 | -0.0284 | 0.71 | 0.70 | 0.7920 | 0 |
| 0.80 | F1_2024-25 | VETO30_STD | 16 | -0.0056 | -0.0053 | 0 | +2.4375 | -0.0937 | 0.71 | 0.71 | 1.0000 | 0 |
| 0.80 | F2_2025-26 | LIQUID_ONLY | 16 | -0.0047 | -0.0050 | 0 | +0.0732 | -0.0763 | 0.71 | 0.70 | 1.0000 | 0 |
| 0.80 | F2_2025-26 | STD_VETO30_AND_LIQUID | 16 | -0.0031 | -0.0042 | 1 | +1.3052 | -0.0525 | 0.71 | 0.70 | 0.9216 | 0 |
| 0.80 | F2_2025-26 | VETO30_STD | 16 | +0.0024 | +0.0023 | 14 | +1.2264 | +0.0377 | 0.71 | 0.71 | 0.0700 | 6 |
| 0.90 | F1_2024-25 | LIQUID_ONLY | 16 | +0.0051 | +0.0058 | 14 | +3.2625 | +0.0810 | 0.71 | 0.70 | 0.0512 | 10 |
| 0.90 | F1_2024-25 | STD_VETO30_AND_LIQUID | 16 | -0.0028 | -0.0010 | 0 | +5.4194 | -0.0520 | 0.71 | 0.70 | 0.9298 | 0 |
| 0.90 | F1_2024-25 | VETO30_STD | 16 | -0.0109 | -0.0110 | 0 | +1.8761 | -0.1803 | 0.71 | 0.71 | 1.0000 | 0 |
| 0.90 | F2_2025-26 | LIQUID_ONLY | 16 | -0.0005 | -0.0001 | 6 | +1.2034 | -0.0085 | 0.71 | 0.70 | 0.7059 | 0 |
| 0.90 | F2_2025-26 | STD_VETO30_AND_LIQUID | 16 | +0.0009 | +0.0011 | 14 | +2.6569 | +0.0120 | 0.71 | 0.70 | 0.5564 | 0 |
| 0.90 | F2_2025-26 | VETO30_STD | 16 | +0.0027 | +0.0027 | 14 | +1.8622 | +0.0429 | 0.71 | 0.71 | 0.0782 | 2 |

Selected proxy cells (non-executable):
| fold | gate | arch | base ROI | gate ROI | dROI | date ROI CI lo | BH q(ROI) | dSharpe | Sharpe CI lo | BH q(Sharpe) | dLogW | null p(ROI) | gate act | mean tickets |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F1_2024-25 | LIQUID_ONLY | IND_RFQ_K2 | -0.0299 | -0.0253 | +0.0045 | -0.0001 | 0.1296 | +2.2439 | 1.1040 | 0.0090 | +0.0727 | 0.0297 | 0.83 | 2.52e+04 |
| F1_2024-25 | LIQUID_ONLY | IND_DECOMP_K2 | -0.0344 | -0.0295 | +0.0049 | 0.0003 | 0.0873 | +2.4390 | 1.3124 | 0.0090 | +0.0791 | 0.0297 | 0.83 | 2.52e+04 |
| F1_2024-25 | LIQUID_ONLY | RR_C3_D0 | -0.0636 | -0.0535 | +0.0102 | 0.0019 | 0.0512 | +3.8926 | 2.5696 | 0.0090 | +0.1617 | 0.0198 | 0.99 | 3.192e+06 |
| F1_2024-25 | LIQUID_ONLY | RR_C3_D3p0c | -0.1374 | -0.1277 | +0.0098 | 0.0019 | 0.0568 | +7.3304 | 5.1573 | 0.0090 | +0.1567 | 0.0099 | 0.99 | 3.192e+06 |
| F2_2025-26 | LIQUID_ONLY | IND_RFQ_K2 | -0.0247 | -0.0252 | -0.0005 | -0.0048 | 0.9973 | +0.5858 | -0.4985 | 0.4004 | -0.0081 | 0.7921 | 0.86 | 2.984e+04 |
| F2_2025-26 | LIQUID_ONLY | IND_DECOMP_K2 | -0.0296 | -0.0296 | -0.0001 | -0.0043 | 0.9403 | +0.8272 | -0.2396 | 0.2604 | -0.0014 | 0.7228 | 0.86 | 2.984e+04 |
| F2_2025-26 | LIQUID_ONLY | RR_C3_D0 | -0.0488 | -0.0489 | -0.0001 | -0.0081 | 0.9298 | +1.0711 | -0.1208 | 0.1720 | -0.0029 | 0.6931 | 0.99 | 4.286e+06 |
| F2_2025-26 | LIQUID_ONLY | RR_C3_D3p0c | -0.1233 | -0.1227 | +0.0006 | -0.0073 | 0.8709 | +3.1378 | 0.6112 | 0.0512 | +0.0078 | 0.6634 | 0.99 | 4.286e+06 |

Proxy mechanism: LIQUID_ONLY sharply reduces the magnitude of the negative baseline Sharpe (baseline daily Sharpe is -5 to -26 because all-date ROI is negative and variance is low); F1 p90 LIQUID_ONLY RR_C3 shows +1.0c all-date ROI and F2 ~0, with 0/96 both-fold positive date-ROI CI pairs. Proxy Sharpe date/game BH q<=0.05 occurs, but it is negative-to-less-negative on a non-executable `ask=fair` pool, and ticket counts are 10^7-10^10/day (not deployable).

## Maker sensitivity (NOT DEPLOYABLE)
SENSITIVITY ONLY - NOT DEPLOYABLE / NOT AN EDGE CLAIM without shadow_quotes.db fill-conditional adverse-selection simulation.
- Real-vig IND_MAKER minus IND_DECOMP all-date ROI: n=122, mean=+0.0083, median=+0.0077. Zero-vig mean=+0.0020. Fee rounding makes maker and taker fees identical for many high-p legs, so the difference is small (~0.8% mean) and does not change the verdict.

## RFQ haircut H sensitivity (selected IND_RFQ cells)
| tag | pool | fold | gate | arch | H used | H=0.8500 | H=0.9000 | H=0.9534 | H=0.9680 | H=0.9826 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| REALVIG_POOLED | 0.80 | F2_2025-26 | VETO30_STD | IND_RFQ_K3 | 0.9680 | -0.0468 | -0.0331 | -0.0185 | -0.0145 | -0.0106 |
| REALVIG_POOLED | 0.80 | F2_2025-26 | LIQUID_ONLY | IND_RFQ_K2 | 0.9826 | -0.0522 | -0.0309 | -0.0083 | -0.0021 | +0.0041 |
| REALVIG_POOLED | 0.90 | F2_2025-26 | VETO30_STD | IND_RFQ_K5 | 0.9534 | -0.0343 | -0.0313 | -0.0280 | -0.0271 | -0.0262 |
| REALVIG_NFL | 0.80 | F2_2025-26 | VETO30_STD | IND_RFQ_K2 | 0.9826 | -0.1192 | -0.0962 | -0.0716 | -0.0649 | -0.0582 |

## F3 Dec-2026 check
- Raw `fs_parlay_forward_legs.parquet` Dec-2026: 24,064 legs over 16 dates (2026-12-01..2026-12-16); price_source={'kalshi_ask': 24064}; sports={'NCAAB': 16294, 'NBA': 7280, 'NHL': 490}. Coverage guardrail (15+ dates, 23k+ legs) = True.
- Gated F3 `p>=0.80`: 4,812 legs over 13 dates ({'NBA': 4567, 'NHL': 245}) -> **TOO_SHORT=True** (<14 dates). Dispersion available=False because odds_hist.db ends 2026-10-21 NHL / 2026-04-12 NBA; no 2026-12 dispersion; 13 test dates < 14 minimum. All F3 gates are NOT_ESTIMABLE.
| arch | active | ROI all | ROI active | Sharpe | logW | maxDD | mean tickets active |
| --- | --- | --- | --- | --- | --- | --- | --- |
| IND_RFQ_K2 | 1.00 | -0.0413 | -0.0413 | -2.6016 | -0.0540 | +0.0549 | 92,523 |
| IND_RFQ_K3 | 0.92 | -0.0590 | -0.0639 | -2.4046 | -0.0774 | +0.0773 | 21,271,814 |
| IND_DECOMP_K2 | 1.00 | -0.0478 | -0.0478 | -3.0505 | -0.0625 | +0.0625 | 92,523 |
| IND_DECOMP_K3 | 0.92 | -0.0626 | -0.0679 | -2.5730 | -0.0822 | +0.0817 | 21,271,814 |
| RR_C2_D0 | 1.00 | -0.0472 | -0.0472 | -3.0364 | -0.0617 | +0.0616 | 106,732 |
| RR_C3_D0 | 1.00 | -0.0702 | -0.0702 | -3.0564 | -0.0920 | +0.0906 | 27,538,807 |
| RR_C3_D3p0c | 1.00 | -0.1542 | -0.1542 | -7.4414 | -0.2024 | +0.1832 | 27,538,807 |
| IND_MAKER_K2 | 1.00 | -0.0458 | -0.0458 | -2.9084 | -0.0599 | +0.0601 | 92,523 |
- F3 baseline-only ROIs are negative across all architectures (e.g., IND_RFQ_K2 -4.1%, RR_C2_D0 -4.7%, RR_C3_D3p0c -15.4%); F3 cannot rescue or contradict an EDGE because it is too short and lacks dispersion. Ticket counts are enormous for C(N,3) at N~370/day.

## Strongest counterargument
The best-looking real-vig cell is `REALVIG_POOLED | pool 0.80 | STD_VETO30_AND_LIQUID | RR_C3_D3p0c`. Only cell with both-fold positive ROI, game-clustered ROI CI>0, and date-clustered logW CI>0: dROI F1=+10.51%, F2=+14.62%, but F1 baseline->gate active-date rate collapses 82.2%->25.0% (median eligible legs 8->1), date-clustered ROI CI lower is slightly below zero in both folds (-0.29c, -0.38c), F1 beats the leg-count-matched random-drop null at only p=0.920 (worse than random thinning), F2 null p=0.132, grid BH q=0.383, and active-date ROI in F1 is -50.1% vs baseline -28.0% (the all-date improvement is mostly not betting). Also, zero-vig proxy LIQUID_ONLY shows a large negative-to-less-negative Sharpe improvement, but it is non-executable and has no consistent positive ROI.
This is exactly the pattern that would fool an all-date ROI screen: the gate skips 70-75% of dates (no-bet 0), so the all-date mean improves even though active-date ROI is worse in F1, F1 loses to a random leg-count-matched subset, and the sample is too thin for date-CI significance after multiplicity.

## Limitations
- Real-vig sample is thin: p>=0.90 test folds have 205/104 NBA rows (F1/F2) and only 2/3 NHL rows; daily eligible N median is 3-8 for pooled p>=0.80 and smaller for p>=0.90, so power is low and many K=4/K=5 and combined-veto cells are inactive or degenerate.
- p_prior is badly overconfident on real-vig rows (mean p ~0.86-0.94 vs realized hit ~0.53-0.66); pools are parent-protocol score cuts, not 80%/90% probability events. This is a data/model calibration finding, not a claim that high-p_prior legs are likely to win at that rate.
- Thresholds were fit strictly on train seasons; train 2023-24 dispersion is lower than test dispersion (e.g., REALVIG_POOLED p80 train median std 0.0079 vs F1 0.0102), so nominal VETO30 drops 39% (pooled) / 45% (NBA) in F1 and 31%/33% in F2. This nonstationarity weakens the 'top 30%' interpretation.
- Coverage drops under the matched finite-dispersion universe: real-vig p80 coverage is 88% (F1 88%, F2 79%, TRAIN 95%); real-vig p90 F1/F2 85%/73%. NBA F2 p90 is 71% covered. Missing dispersion is not random across sports/folds.
- All-date ROI with 0 on inactive dates can improve merely by not betting; we also report active-date ROI, active rate, median eligible N, and a leg-count-matched random-drop null. In the headline near-candidate, active-date ROI in F1 is worse than baseline.
- Round-robin C(N,2)/C(N,3) over all combinations is operationally infeasible at large N: zero-vig proxy has median N ~350-650 => 10^7-10^10 tickets/day, and even gated F3 p>=0.80 (4812 legs/13 dates) averages ~10^7 C(N,3) tickets/day. Real-vig pooled N is small (median 5-8) so ticket counts are manageable there, but eligible slates are thin.
- RFQ haircut H(K) is empirically identified only for K=2 (n=1) and K=4 (n=1); K=3 is their median and K=5 has no fill. Sensitivity across H in {0.85,0.90,0.9534,0.9680,0.9825} can flip RFQ ROI sign (e.g., pooled p80 F2 LIQUID IND_RFQ_K2 ranges -5.2% to +0.4%).
- Maker-priced cells use maker fee stress only as a construction sensitivity and are NOT deployable claims; fill-conditional adverse selection (shadow_quotes.db min ask<=L at bid, bid+1c) was not simulated and no maker EDGE is asserted.
- F3 is TOO_SHORT (13 gated dates <14) and has no cross-book dispersion (odds_hist ends 2026-10-21 NHL / 2026-04-12 NBA); F3 baseline-only ROIs are negative. Raw forward Dec-2026 coverage is 24,064 legs/16 dates, but it includes NCAAB and cannot substitute for real-vig dispersion gates.
- Cross-book dispersion is attached from the player's main-line odds_hist quotes to all alt-rung legs of that player-date-market; alt-rung dispersion is not directly observed. Pinnacle/Circa are absent. This matches parent FBQ-259 design but may misstate per-alt-rung uncertainty.
- Bootstrap CIs use B=1000; cache null R=500 real-vig / R=100 zero-vig gives minimum null p=0.002/0.0099. Grid BH/Holm includes all 9 metric-cluster families and maker cells (6,030 real-vig tests), which is strict; family-wise q are also reported in tests.
- No EDGE claim is made from translated_main_fair (zero-vig proxy). Any future maker/often-quoted claim requires shadow_quotes.db fill-conditional adverse-selection simulation.

## Artifacts
- `research/freebuff_runs/slq021_work/engine.py`
- `research/freebuff_runs/slq021_work/explore_disp.py`
- `research/freebuff_runs/slq021_work/check_join.py`
- `research/freebuff_runs/slq021_work/disp_main.parquet`
- `research/freebuff_runs/slq021_work/disp_line.parquet`
- `research/freebuff_runs/slq021_work/panel.parquet`
- `research/freebuff_runs/slq021_build_panel.py`
- `research/freebuff_runs/slq021_analyze.py`
- `research/freebuff_runs/slq021_report.py`

## 5-line verified summary
1. SLQ-021 tested 4 gates x 16 primary architectures (K=2..5 independent-game RFQ/decomposition parlays and C(N,2)/C(N,3) staggered RR over 4 ask-gap deltas) on REALVIG + non-executable ZEROVIG_PROXY + F3; folds F1/F2 train-only q70 fits; B=1000 date/game clustered bootstraps; R=500/100 leg-count-matched nulls; BH+Holm over the full grid.
2. Verdict: NO EDGE / NO DEPLOYABLE FIX. Real-vig estimable pairs 268; both-fold date ROI CI>0 = 0; both-fold date&game ROI CI>0 = 0; min grid BH q=0.0972; min Holm q=1.0000; 0 real-vig tests q<=0.05.
3. Real-vig p>=0.90 test samples are tiny (NBA 205/104 rows F1/F2; NHL 2/3) and train-to-test dispersion shift makes nominal VETO30 drop 31-51%; LIQUID_ONLY drops 55-65% of executable legs; active rates collapse under combined gates. F3 has 24,064 raw Dec legs/16 dates but gated p>=0.80 has 4,812 legs/13 dates -> TOO_SHORT and dispersion NOT_ESTIMABLE.
4. Zero-vig translated_main_fair proxy shows a negative-to-less-negative Sharpe improvement for LIQUID_ONLY (non-executable ask=fair, 10^7-10^10 tickets/day) but no consistent both-fold ROI edge (0/96 date-ROI CI pairs); it is barred from EDGE. Maker sensitivity is NOT DEPLOYABLE.
5. Strongest counterargument: REALVIG_POOLED p80 STD_VETO30_AND_LIQUID RR_C3_D3p0c has F1/F2 dROI +10.5%/+14.6% and game ROI CI>0, but breadth collapses 82%->25% and 72%->31%, F1 date CI lo -0.29c, F1 null p=0.920 (worse than random thinning), BH q=0.383; active-date F1 ROI is -50.1% vs -28.0% baseline. Artifacts: JSON + MD + slq021_analyze.py/report.py + work parquets.
