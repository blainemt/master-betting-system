# FBQ-235 — Direct Fee-Adjusted EV & Brier-Plus-ROI Surrogate Objective on NFL & NBA Alt Rungs

**Verdict: NO EDGE**

## Hypothesis
A regularized residual-over-market-logit model trained directly with a smooth differentiable fee-adjusted EV surrogate loss `sum_i sigmoid(beta*s_i)*(y_i - ask_i - fee_i) - lambda*||theta||^2` (and a profit-to-variance / Sharpe surrogate) beats two-stage log-loss GBDT selection on OOS post-fee ROI, Sharpe and Brier across NBA and NFL alt rungs.

## Data and fixed walk-forward split
- Sources: `fs_nba_base.parquet` (NBA alt rung YES 1..6), `fs_nfl_dataset.parquet` and `fs_nfl_contracts_features.parquet` (NFL alt_dir high/low over contracts). No SQLite opened.
- Panel rows: 264954 ({'NBA': 240472, 'NFL': 24482}); seasons {'2024-25': 91529, '2025-26': 89066, '2023-24': 84359}; dates 2023-09-07..2026-04-12; Nov 28-29 excluded.
- F1: train 2023-24 -> test 2024-25; F2: train 2023-24..2024-25 -> test 2025-26; zero gid overlap in both.
- F3 (secondary real-ask forward 2026-27): skipped: allowed sources contain no auditable 2026-27 real-ask alt-rung panel (fs_nba_base seasons end 2025-26; fs_nfl_contracts_features seasons end 2025).

## Method
- Base offset: market logit `m = logit(p_market)`; residual f(x;theta) predicted by linear, regularized MLP (8 hidden units), or gradient-boosted trees with a custom EV gradient.
- Exact Kalshi taker fee per contract: `ceil(0.07*p*(1-p)*100)/100`; cost = `ask + fee`; profit per $1 face = `y - cost`.
- Direct EV objective: maximize `mean_i[sigmoid(beta*(p_i-cost_i))*(y_i-cost_i)] - lambda/2 ||theta||^2`. Sharpe surrogate replaces `(y-cost)` with `(y-cost)/max(cost*(1-cost),0.05)`.
- Tuning: inner chronological 80/20 split of each training fold selects `beta` in {15,40} and `lambda` (grid per model family); baselines tune a post-fee selection margin on the same inner validation split.
- Baselines (two-stage log-loss): logistic, MLP and GBDT trained with log-loss, then thresholded at `p_model > ask + fee + margin`.
- Evaluation: date-clustered and gid-clustered bootstrap CIs (B=1000); BH and Holm multiplicity correction across all tests. POOLED scope concatenates per-sport OOS selections; models are trained per sport.

## Fold diagnostics
| Fold | Scope | n_train | n_test | Train dates | Test dates | gid overlap |
|---|---|---:|---:|---|---|---:|
| F1 | NBA | 76556 | 83454 | 2023-10-24..2024-04-14 | 2024-10-22..2025-04-13 | 0 |
| F1 | NFL | 7803 | 8075 | 2023-09-07..2024-01-07 | 2024-09-05..2025-01-05 | 0 |
| F2 | NBA | 160010 | 80462 | 2023-10-24..2025-04-13 | 2025-10-21..2026-04-12 | 0 |
| F2 | NFL | 15878 | 8604 | 2023-09-07..2025-01-05 | 2025-09-04..2026-01-04 | 0 |

## OOS post-fee ROI and Sharpe (POOLED NBA+NFL alt rungs)
| Fold | Variant | n_sel | Hit | ROI post-fee | Date CI | Gid CI | Sharpe | q_BH(ROI) | ΔROI vs GBDT | ΔSharpe vs GBDT |
|---|---|---:|---:|---:|---|---|---:|---:|---:|---:|
| F1 | direct_ev_linear | 27378 | 0.8041 | +3.85% | [+2.91%, +4.84%] | [+2.96%, +4.80%] | 5.3785 | 0.0033 | -3.47% | 0.5342 |
| F1 | direct_ev_mlp | 17676 | 0.7960 | +4.62% | [+3.31%, +5.81%] | [+3.50%, +5.84%] | 6.1511 | 0.0033 | -2.70% | 1.3067 |
| F1 | direct_ev_gbdt | 26541 | 0.7604 | +3.89% | [+2.70%, +5.12%] | [+2.69%, +5.12%] | 4.7115 | 0.0033 | -3.43% | -0.1329 |
| F1 | direct_sharpe_linear | 29744 | 0.7893 | +4.14% | [+3.23%, +5.05%] | [+3.20%, +5.05%] | 5.2203 | 0.0033 | -3.18% | 0.3760 |
| F1 | direct_sharpe_mlp | 29707 | 0.7925 | +4.37% | [+3.43%, +5.30%] | [+3.45%, +5.25%] | 6.5392 | 0.0033 | -2.94% | 1.6949 |
| F1 | direct_sharpe_gbdt | 26541 | 0.7604 | +3.89% | [+2.70%, +5.12%] | [+2.69%, +5.12%] | 4.7115 | 0.0033 | -3.43% | -0.1329 |
| F1 | baseline_logistic | 14502 | 0.7183 | +6.50% | [+4.77%, +8.38%] | [+4.76%, +8.26%] | 7.7886 | 0.0033 | NA | NA |
| F1 | baseline_mlp | 1517 | 0.5148 | +6.14% | [-2.93%, +15.11%] | [-2.23%, +14.29%] | 1.7440 | 0.1929 | NA | NA |
| F1 | baseline_gbdt | 3326 | 0.5514 | +7.32% | [+2.16%, +12.37%] | [+2.80%, +12.20%] | 4.8443 | 0.0177 | NA | NA |
| F2 | direct_ev_linear | 36597 | 0.7940 | +2.62% | [+1.81%, +3.47%] | [+1.82%, +3.47%] | 3.0401 | 0.0033 | -8.78% | -4.0948 |
| F2 | direct_ev_mlp | 26121 | 0.7964 | +3.21% | [+2.26%, +4.11%] | [+2.28%, +4.20%] | 2.6134 | 0.0033 | -8.19% | -4.5215 |
| F2 | direct_ev_gbdt | 29424 | 0.7674 | +4.36% | [+3.02%, +5.56%] | [+3.34%, +5.50%] | 6.9315 | 0.0033 | -7.04% | -0.2034 |
| F2 | direct_sharpe_linear | 37975 | 0.7811 | +2.53% | [+1.71%, +3.46%] | [+1.77%, +3.41%] | 4.4396 | 0.0033 | -8.87% | -2.6953 |
| F2 | direct_sharpe_mlp | 37174 | 0.7843 | +2.84% | [+1.99%, +3.78%] | [+2.07%, +3.71%] | 6.1905 | 0.0033 | -8.56% | -0.9444 |
| F2 | direct_sharpe_gbdt | 29424 | 0.7674 | +4.36% | [+3.02%, +5.56%] | [+3.34%, +5.50%] | 6.9315 | 0.0033 | -7.04% | -0.2034 |
| F2 | baseline_logistic | 9673 | 0.6965 | +6.24% | [+4.00%, +8.30%] | [+3.85%, +8.76%] | 4.7579 | 0.0033 | NA | NA |
| F2 | baseline_mlp | 1409 | 0.5316 | +2.18% | [-6.64%, +10.22%] | [-6.09%, +10.58%] | -0.0776 | 0.5876 | NA | NA |
| F2 | baseline_gbdt | 750 | 0.7840 | +11.40% | [+5.63%, +16.79%] | [+5.58%, +16.42%] | 7.1349 | 0.0033 | NA | NA |

## OOS Brier (all test alt rungs) and delta vs market/GBDT
| Fold | Scope | Variant | n_test | Brier model | Brier market | ΔBrier vs mkt | ΔBrier vs GBDT | q_BH(ΔBrier mkt) |
|---|---|---|---:|---:|---:|---:|---:|---:|
| F1 | NBA | direct_ev_linear | 83454 | 0.1627 | 0.1606 | 0.0021 | 0.0044 | 1.0000 |
| F1 | NBA | direct_ev_mlp | 83454 | 0.1603 | 0.1606 | -0.0003 | 0.0020 | 0.4212 |
| F1 | NBA | direct_ev_gbdt | 83454 | 0.1589 | 0.1606 | -0.0017 | 0.0006 | 0.0033 |
| F1 | NBA | direct_sharpe_linear | 83454 | 0.1735 | 0.1606 | 0.0129 | 0.0152 | 1.0000 |
| F1 | NBA | direct_sharpe_mlp | 83454 | 0.1748 | 0.1606 | 0.0142 | 0.0165 | 1.0000 |
| F1 | NBA | direct_sharpe_gbdt | 83454 | 0.1589 | 0.1606 | -0.0017 | 0.0006 | 0.0033 |
| F1 | NBA | baseline_logistic | 83454 | 0.1593 | 0.1606 | -0.0013 | NA | 0.0033 |
| F1 | NBA | baseline_mlp | 83454 | 0.1603 | 0.1606 | -0.0003 | NA | 0.0033 |
| F1 | NBA | baseline_gbdt | 83454 | 0.1583 | 0.1606 | -0.0023 | NA | 0.0033 |
| F1 | NFL | direct_ev_linear | 8075 | 0.2356 | 0.2377 | -0.0021 | 0.0028 | 0.2885 |
| F1 | NFL | direct_ev_mlp | 8075 | 0.2335 | 0.2377 | -0.0041 | 0.0007 | 0.0063 |
| F1 | NFL | direct_ev_gbdt | 8075 | 0.2355 | 0.2377 | -0.0022 | 0.0026 | 0.0063 |
| F1 | NFL | direct_sharpe_linear | 8075 | 0.2333 | 0.2377 | -0.0044 | 0.0005 | 0.0033 |
| F1 | NFL | direct_sharpe_mlp | 8075 | 0.2411 | 0.2377 | 0.0034 | 0.0082 | 1.0000 |
| F1 | NFL | direct_sharpe_gbdt | 8075 | 0.2355 | 0.2377 | -0.0022 | 0.0026 | 0.0063 |
| F1 | NFL | baseline_logistic | 8075 | 0.2304 | 0.2377 | -0.0072 | NA | 0.0033 |
| F1 | NFL | baseline_mlp | 8075 | 0.2357 | 0.2377 | -0.0019 | NA | 0.0033 |
| F1 | NFL | baseline_gbdt | 8075 | 0.2328 | 0.2377 | -0.0048 | NA | 0.0033 |
| F1 | POOLED | direct_ev_linear | 91529 | 0.1691 | 0.1674 | 0.0017 | 0.0043 | 1.0000 |
| F1 | POOLED | direct_ev_mlp | 91529 | 0.1668 | 0.1674 | -0.0006 | 0.0019 | 0.0604 |
| F1 | POOLED | direct_ev_gbdt | 91529 | 0.1656 | 0.1674 | -0.0018 | 0.0007 | 0.0033 |
| F1 | POOLED | direct_sharpe_linear | 91529 | 0.1788 | 0.1674 | 0.0114 | 0.0139 | 1.0000 |
| F1 | POOLED | direct_sharpe_mlp | 91529 | 0.1807 | 0.1674 | 0.0133 | 0.0158 | 1.0000 |
| F1 | POOLED | direct_sharpe_gbdt | 91529 | 0.1656 | 0.1674 | -0.0018 | 0.0007 | 0.0033 |
| F1 | POOLED | baseline_logistic | 91529 | 0.1655 | 0.1674 | -0.0018 | NA | 0.0033 |
| F1 | POOLED | baseline_mlp | 91529 | 0.1670 | 0.1674 | -0.0004 | NA | 0.0033 |
| F1 | POOLED | baseline_gbdt | 91529 | 0.1649 | 0.1674 | -0.0025 | NA | 0.0033 |
| F2 | NBA | direct_ev_linear | 80462 | 0.1614 | 0.1608 | 0.0006 | 0.0037 | 1.0000 |
| F2 | NBA | direct_ev_mlp | 80462 | 0.1599 | 0.1608 | -0.0009 | 0.0022 | 0.0033 |
| F2 | NBA | direct_ev_gbdt | 80462 | 0.1586 | 0.1608 | -0.0023 | 0.0009 | 0.0033 |
| F2 | NBA | direct_sharpe_linear | 80462 | 0.1720 | 0.1608 | 0.0112 | 0.0143 | 1.0000 |
| F2 | NBA | direct_sharpe_mlp | 80462 | 0.1719 | 0.1608 | 0.0111 | 0.0142 | 1.0000 |
| F2 | NBA | direct_sharpe_gbdt | 80462 | 0.1586 | 0.1608 | -0.0023 | 0.0009 | 0.0033 |
| F2 | NBA | baseline_logistic | 80462 | 0.1590 | 0.1608 | -0.0019 | NA | 0.0033 |
| F2 | NBA | baseline_mlp | 80462 | 0.1606 | 0.1608 | -0.0002 | NA | 0.0033 |
| F2 | NBA | baseline_gbdt | 80462 | 0.1577 | 0.1608 | -0.0031 | NA | 0.0033 |
| F2 | NFL | direct_ev_linear | 8604 | 0.2433 | 0.2482 | -0.0049 | 0.0030 | 0.0033 |
| F2 | NFL | direct_ev_mlp | 8604 | 0.2431 | 0.2482 | -0.0050 | 0.0028 | 0.0033 |
| F2 | NFL | direct_ev_gbdt | 8604 | 0.2437 | 0.2482 | -0.0044 | 0.0034 | 0.0033 |
| F2 | NFL | direct_sharpe_linear | 8604 | 0.2497 | 0.2482 | 0.0016 | 0.0094 | 1.0000 |
| F2 | NFL | direct_sharpe_mlp | 8604 | 0.2478 | 0.2482 | -0.0004 | 0.0075 | 0.7623 |
| F2 | NFL | direct_sharpe_gbdt | 8604 | 0.2437 | 0.2482 | -0.0044 | 0.0034 | 0.0033 |
| F2 | NFL | baseline_logistic | 8604 | 0.2405 | 0.2482 | -0.0077 | NA | 0.0033 |
| F2 | NFL | baseline_mlp | 8604 | 0.2463 | 0.2482 | -0.0019 | NA | 0.0033 |
| F2 | NFL | baseline_gbdt | 8604 | 0.2403 | 0.2482 | -0.0079 | NA | 0.0033 |
| F2 | POOLED | direct_ev_linear | 89066 | 0.1693 | 0.1693 | 0.0000 | 0.0036 | 0.9231 |
| F2 | POOLED | direct_ev_mlp | 89066 | 0.1679 | 0.1693 | -0.0013 | 0.0023 | 0.0033 |
| F2 | POOLED | direct_ev_gbdt | 89066 | 0.1668 | 0.1693 | -0.0025 | 0.0011 | 0.0033 |
| F2 | POOLED | direct_sharpe_linear | 89066 | 0.1795 | 0.1693 | 0.0103 | 0.0138 | 1.0000 |
| F2 | POOLED | direct_sharpe_mlp | 89066 | 0.1792 | 0.1693 | 0.0100 | 0.0136 | 1.0000 |
| F2 | POOLED | direct_sharpe_gbdt | 89066 | 0.1668 | 0.1693 | -0.0025 | 0.0011 | 0.0033 |
| F2 | POOLED | baseline_logistic | 89066 | 0.1668 | 0.1693 | -0.0024 | NA | 0.0033 |
| F2 | POOLED | baseline_mlp | 89066 | 0.1689 | 0.1693 | -0.0004 | NA | 0.0033 |
| F2 | POOLED | baseline_gbdt | 89066 | 0.1657 | 0.1693 | -0.0036 | NA | 0.0033 |

## Per-sport OOS post-fee ROI (direct vs two-stage GBDT)
| Fold | Scope | Variant | n_sel | ROI post-fee | Date CI | Sharpe |
|---|---|---|---:|---:|---|---:|
| F1 | NBA | direct_ev_linear | 24245 | +3.40% | [+2.56%, +4.23%] | 5.7425 |
| F1 | NBA | direct_ev_mlp | 14522 | +3.93% | [+2.85%, +5.05%] | 5.9226 |
| F1 | NBA | direct_ev_gbdt | 23101 | +4.01% | [+2.82%, +5.15%] | 6.5354 |
| F1 | NBA | direct_sharpe_linear | 26465 | +3.87% | [+3.03%, +4.70%] | 7.4804 |
| F1 | NBA | direct_sharpe_mlp | 26189 | +3.94% | [+3.14%, +4.74%] | 7.8233 |
| F1 | NBA | direct_sharpe_gbdt | 23101 | +4.01% | [+2.82%, +5.15%] | 6.5354 |
| F1 | NBA | baseline_gbdt | 286 | +19.33% | [+12.02%, +25.50%] | 4.8343 |
| F1 | NFL | direct_ev_linear | 3133 | +9.50% | [+3.43%, +15.59%] | 3.5583 |
| F1 | NFL | direct_ev_mlp | 3154 | +9.84% | [+4.15%, +15.25%] | 5.0299 |
| F1 | NFL | direct_ev_gbdt | 3440 | +2.59% | [-3.16%, +8.06%] | 0.7002 |
| F1 | NFL | direct_sharpe_linear | 3279 | +7.62% | [+1.58%, +13.73%] | 4.4766 |
| F1 | NFL | direct_sharpe_mlp | 3518 | +9.44% | [+4.01%, +14.80%] | 5.2180 |
| F1 | NFL | direct_sharpe_gbdt | 3440 | +2.59% | [-3.16%, +8.06%] | 0.7002 |
| F1 | NFL | baseline_gbdt | 3040 | +5.65% | [-0.10%, +11.84%] | 4.1351 |
| F2 | NBA | direct_ev_linear | 32478 | +2.73% | [+1.84%, +3.67%] | 8.1161 |
| F2 | NBA | direct_ev_mlp | 22342 | +3.28% | [+2.30%, +4.21%] | 9.1918 |
| F2 | NBA | direct_ev_gbdt | 25566 | +4.46% | [+3.22%, +5.73%] | 9.0827 |
| F2 | NBA | direct_sharpe_linear | 33492 | +2.54% | [+1.66%, +3.47%] | 7.3525 |
| F2 | NBA | direct_sharpe_mlp | 32774 | +2.79% | [+1.92%, +3.74%] | 8.0300 |
| F2 | NBA | direct_sharpe_gbdt | 25566 | +4.46% | [+3.22%, +5.73%] | 9.0827 |
| F2 | NBA | baseline_gbdt | 648 | +13.89% | [+9.06%, +18.83%] | 8.2666 |
| F2 | NFL | direct_ev_linear | 4119 | +1.32% | [-2.36%, +4.90%] | 0.6568 |
| F2 | NFL | direct_ev_mlp | 3779 | +2.57% | [-1.43%, +6.21%] | -0.3425 |
| F2 | NFL | direct_ev_gbdt | 3858 | +3.41% | [-0.81%, +7.62%] | 3.7146 |
| F2 | NFL | direct_sharpe_linear | 4483 | +2.44% | [-1.18%, +6.14%] | 2.3591 |
| F2 | NFL | direct_sharpe_mlp | 4400 | +3.49% | [-0.14%, +7.39%] | 2.9963 |
| F2 | NFL | direct_sharpe_gbdt | 3858 | +3.41% | [-0.81%, +7.62%] | 3.7146 |
| F2 | NFL | baseline_gbdt | 102 | -11.03% | [-29.35%, +12.53%] | -1.0239 |

## Tuned hyperparameters (inner chronological validation)
| Fold | Scope | Variant | beta | lambda | margin | val_score |
|---|---|---|---:|---:|---:|---:|
| F1 | NBA | direct_ev_linear | 40.0000 | 0.0200 | NA | 0.0036 |
| F1 | NBA | direct_ev_mlp | 40.0000 | 0.0200 | NA | 0.0014 |
| F1 | NBA | direct_ev_gbdt | 40.0000 | 0.0500 | NA | -0.0005 |
| F1 | NBA | direct_sharpe_linear | 40.0000 | 0.0200 | NA | 0.0303 |
| F1 | NBA | direct_sharpe_mlp | 40.0000 | 0.0200 | NA | 0.0296 |
| F1 | NBA | direct_sharpe_gbdt | 40.0000 | 0.0500 | NA | -0.0128 |
| F1 | NBA | baseline_logistic | NA | NA | 0.0300 | NA |
| F1 | NBA | baseline_mlp | NA | NA | 0.0000 | NA |
| F1 | NBA | baseline_gbdt | NA | NA | 0.0800 | NA |
| F1 | NFL | direct_ev_linear | 40.0000 | 0.0200 | NA | -0.0034 |
| F1 | NFL | direct_ev_mlp | 40.0000 | 0.0200 | NA | -0.0034 |
| F1 | NFL | direct_ev_gbdt | 40.0000 | 0.0500 | NA | 0.0031 |
| F1 | NFL | direct_sharpe_linear | 40.0000 | 0.2000 | NA | -0.0101 |
| F1 | NFL | direct_sharpe_mlp | 40.0000 | 0.0200 | NA | 0.0283 |
| F1 | NFL | direct_sharpe_gbdt | 40.0000 | 0.0500 | NA | 0.0156 |
| F1 | NFL | baseline_logistic | NA | NA | 0.0000 | NA |
| F1 | NFL | baseline_mlp | NA | NA | 0.0000 | NA |
| F1 | NFL | baseline_gbdt | NA | NA | 0.0100 | NA |
| F2 | NBA | direct_ev_linear | 40.0000 | 0.0200 | NA | 0.0057 |
| F2 | NBA | direct_ev_mlp | 40.0000 | 0.0200 | NA | 0.0031 |
| F2 | NBA | direct_ev_gbdt | 40.0000 | 0.0500 | NA | 0.0042 |
| F2 | NBA | direct_sharpe_linear | 40.0000 | 0.0200 | NA | 0.0595 |
| F2 | NBA | direct_sharpe_mlp | 40.0000 | 0.0200 | NA | 0.0602 |
| F2 | NBA | direct_sharpe_gbdt | 40.0000 | 0.0500 | NA | 0.0250 |
| F2 | NBA | baseline_logistic | NA | NA | 0.0500 | NA |
| F2 | NBA | baseline_mlp | NA | NA | 0.0000 | NA |
| F2 | NBA | baseline_gbdt | NA | NA | 0.0800 | NA |
| F2 | NFL | direct_ev_linear | 40.0000 | 0.0200 | NA | 0.0230 |
| F2 | NFL | direct_ev_mlp | 40.0000 | 0.0200 | NA | 0.0226 |
| F2 | NFL | direct_ev_gbdt | 40.0000 | 0.0500 | NA | 0.0173 |
| F2 | NFL | direct_sharpe_linear | 40.0000 | 0.0200 | NA | 0.1149 |
| F2 | NFL | direct_sharpe_mlp | 40.0000 | 0.0200 | NA | 0.1196 |
| F2 | NFL | direct_sharpe_gbdt | 40.0000 | 0.0500 | NA | 0.0743 |
| F2 | NFL | baseline_logistic | NA | NA | 0.0300 | NA |
| F2 | NFL | baseline_mlp | NA | NA | 0.0000 | NA |
| F2 | NFL | baseline_gbdt | NA | NA | 0.1200 | NA |

## Multiplicity and gates
- Tests logged: 216 across folds/scopes/variants; BH q<=0.05: 74; Holm q<=0.05: 0; min p=0.0010; min BH q=0.0033; min Holm q=0.2158.
- EDGE gate (positive post-fee ROI with date CI>0 in BOTH F1/F2, BH q<=0.05, and beats two-stage log-loss GBDT selection): **False** (variants: []).
- DEPLOYABLE FIX gate (strictly improves ROI and Sharpe in both folds vs GBDT): **False** (variants: []).
- Headline variant: `direct_ev_gbdt`; final verdict: **NO EDGE**.

## Frozen evaluator / blind recompute
- frozen_evaluator `pooled_direct_ev_gbdt_f1`: status=logged, n=26541, hit=0.7604, brier=0.1613, roi_post_fee=+3.89%, cluster_ci=[0.027673680681540316, 0.04993941899256504].
- frozen_evaluator `pooled_direct_ev_gbdt_f2`: status=logged, n=29424, hit=0.7674, brier=0.1605, roi_post_fee=+4.36%, cluster_ci=[0.0323272097880247, 0.05441760539588087].
- blind_recompute F1: PROMOTE_OK (rc=0).
- blind_recompute F2: PROMOTE_OK (rc=0).

## Mechanism / interpretation
- Direct fee-adjusted EV training focuses the residual on the bet/no-bet boundary near `ask + fee`; the sigmoid gate suppresses rows whose model edge is negative and lets only positive-edge rows move the residual, while L2 shrinkage keeps the residual near the market logit.
- If the direct models still do not beat the log-loss GBDT threshold baseline on OOS ROI/Sharpe in both folds, the market ask+vig already dominates the available player/game features at the post-fee boundary, and changing the training loss only reshuffles which unprofitable rows are selected.

## Limitations
- Historical asks are book-implied/no-vig proxy prices, not verified executable Kalshi asks; all ROI uses the exact taker fee formula on those proxy prices.
- NBA panel uses YES alt rungs 1..6 (same rung family as FBQ-199); NFL panel uses over contracts on high/low alt lines from `fs_nfl_contracts_features.parquet`.
- No F3 2026-27 real-ask alt-rung panel exists in the allowed sources.
- All intermediate prediction CSVs were deleted after frozen_evaluator/blind_recompute; only compact eval JSONs, report and script remain.

## Artifacts
- `fbq235_direct_fee_adjusted_ev_loss.py`
- `fbq235_direct_fee_adjusted_ev_loss.json`
- `fbq235_direct_fee_adjusted_ev_loss.md`
- `fbq235_work/eval/` (compact frozen-evaluator eval JSONs)
