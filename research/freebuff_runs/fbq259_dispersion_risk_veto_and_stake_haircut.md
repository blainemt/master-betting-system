# FBQ-259 - Cross-book dispersion as a continuous stake-haircut & risk-veto scaler

## Hypothesis
FBQ-225 showed high cross-book dispersion signals elevated market uncertainty / noisy pricing, not an exploitable contrarian flip. This study tests the purely defensive use: hard abstention veto on top-decile/quintile dispersion legs, or a continuous Bayesian Kelly stake haircut `w_i = 1 / (1 + c * (disp_i / (p_i*(1-p_i)))^2)`, on conformally gated legs across NBA, NHL, NFL.

## Data and method
- Read-only sources: `fs_nba_base.parquet`, `fs_nhl_dataset.parquet`, `fs_nfl_dataset.parquet` (listed; the derived parlay scored/contracts panels supply the alt-line panels exactly as in FBQ-225), and `data/odds_hist.db` opened only with URI `?mode=ro`.
- Panel rebuilt as in FBQ-225: one row per (sport, gid, player, market, line) high-probability side; pools p>=0.80 and p>=0.90.
- Conformal/epistemic gate: Venn-Abers IVAP width fitted strictly on train seasons; test legs kept when `va_width <= train q80`; finite cross-book `std_p` required.
- Dispersion from `odds_hist` `prop_lines`: no-vig implied probabilities per book at the player main line, latest snapshot per book-line, overround filter -0.05..0.5; `std_p`, `iqr_p`, `range_p` computed across books.
- Policies tuned strictly on training folds: BASELINE unit stake on all gated legs; VETO10/VETO20/VETO30 abstain above train-fold dispersion quantile (top 10/20/30%); SCALER `w_i = 1/(1+c*(disp_i/(p_i*(1-p_i)))^2)` with `c` chosen by training-fold log-wealth (grid [0.0, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 50.0, 100.0, 200.0, 500.0], 2% bankroll per leg).
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. Nov 28-29 excluded; zero `gid` overlap asserted.
- Fees: taker `ceil(0.07*p*(1-p)*100)/100`, maker `ceil(0.0175*p*(1-p)*100)/100`; ROI = sum(stake*net)/sum(stake*cost). CIs: paired date- and gid-clustered bootstrap (B=1000), Sharpe delta date-clustered. Multiplicity: BH and Holm across all policy cells/metrics/clusters.

## Gate fit and dispersion coverage
| sport | pool | fold | n_train | n_test | VA q80 | train gated | test gated | mean std_p | mean iqr_p | mean range_p | mean books |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | 0.80 | F1 | 163098 | 179020 | 0.02543 | 148435 | 154150 | 0.02884 | 0.02510 | 0.07182 | 5.33238 |
| NBA | 0.80 | F2 | 342118 | 167291 | 0.02044 | 302585 | 142628 | 0.04723 | 0.02932 | 0.12672 | 6.11566 |
| NHL | 0.80 | F1 | 603 | 68 | 0.08182 | 555 | 39 | 0.04696 | 0.03186 | 0.10236 | 4.43590 |
| NHL | 0.80 | F2 | 671 | 68 | 0.09807 | 656 | 64 | 0.04142 | 0.03324 | 0.07656 | 3.23438 |
| NFL | 0.80 | F1 | 1836 | 1742 | 0.07592 | 1688 | 1567 | 0.05161 | 0.01877 | 0.14013 | 6.20676 |
| NFL | 0.80 | F2 | 3578 | 1527 | 0.04514 | 3167 | 1345 | 0.02731 | 0.02177 | 0.07233 | 6.60297 |
| NBA | 0.90 | F1 | 122414 | 134976 | 0.03659 | 111539 | 118502 | 0.02829 | 0.02503 | 0.06879 | 5.12888 |
| NBA | 0.90 | F2 | 257390 | 125232 | 0.03856 | 228744 | 109528 | 0.04503 | 0.02964 | 0.11751 | 5.97941 |
| NHL | 0.90 | F1 | 234 | 2 | 0.89080 | 234 | 2 | 0.00315 | 0.00317 | 0.00739 | 4.00000 |
| NHL | 0.90 | F2 | 236 | 3 | 0.88068 | 236 | 3 | 0.00304 | 0.00293 | 0.00587 | 3.00000 |
| NFL | 0.90 | F1 | 730 | 637 | 0.18201 | 624 | 519 | 0.05111 | 0.01689 | 0.13919 | 6.29480 |
| NFL | 0.90 | F2 | 1367 | 538 | 0.04212 | 1101 | 426 | 0.02299 | 0.01809 | 0.06231 | 6.64554 |

## Tuned parameters (strictly training folds)
| tag | pool | fold | policy | parameter |
|---|---|---|---|---|
| NBA | 0.80 | F1 | VETO10 | threshold=0.08528 (top 10%) |
| NBA | 0.80 | F1 | VETO20 | threshold=0.06894 (top 20%) |
| NBA | 0.80 | F1 | VETO30 | threshold=0.05206 (top 30%) |
| NBA | 0.80 | F1 | SCALER | c=500.0 (train LW=-4.079) |
| NHL | 0.80 | F1 | VETO10 | threshold=0.19237 (top 10%) |
| NHL | 0.80 | F1 | VETO20 | threshold=0.18690 (top 20%) |
| NHL | 0.80 | F1 | VETO30 | threshold=0.18119 (top 30%) |
| NHL | 0.80 | F1 | SCALER | c=50.0 (train LW=-0.116) |
| NFL | 0.80 | F1 | VETO10 | threshold=0.14891 (top 10%) |
| NFL | 0.80 | F1 | VETO20 | threshold=0.13532 (top 20%) |
| NFL | 0.80 | F1 | VETO30 | threshold=0.12152 (top 30%) |
| NFL | 0.80 | F1 | SCALER | c=50.0 (train LW=0.109) |
| POOLED | 0.80 | F1 | VETO10 | threshold=0.08659 (top 10%) |
| POOLED | 0.80 | F1 | VETO20 | threshold=0.07004 (top 20%) |
| POOLED | 0.80 | F1 | VETO30 | threshold=0.05330 (top 30%) |
| POOLED | 0.80 | F1 | SCALER | c=500.0 (train LW=-4.170) |
| NBA | 0.80 | F2 | VETO10 | threshold=0.08026 (top 10%) |
| NBA | 0.80 | F2 | VETO20 | threshold=0.06099 (top 20%) |
| NBA | 0.80 | F2 | VETO30 | threshold=0.03771 (top 30%) |
| NBA | 0.80 | F2 | SCALER | c=500.0 (train LW=-6.270) |
| NHL | 0.80 | F2 | VETO10 | threshold=0.19193 (top 10%) |
| NHL | 0.80 | F2 | VETO20 | threshold=0.18508 (top 20%) |
| NHL | 0.80 | F2 | VETO30 | threshold=0.17845 (top 30%) |
| NHL | 0.80 | F2 | SCALER | c=500.0 (train LW=-0.147) |
| NFL | 0.80 | F2 | VETO10 | threshold=0.13689 (top 10%) |
| NFL | 0.80 | F2 | VETO20 | threshold=0.11401 (top 20%) |
| NFL | 0.80 | F2 | VETO30 | threshold=0.09910 (top 30%) |
| NFL | 0.80 | F2 | SCALER | c=500.0 (train LW=-0.229) |
| POOLED | 0.80 | F2 | VETO10 | threshold=0.08128 (top 10%) |
| POOLED | 0.80 | F2 | VETO20 | threshold=0.06186 (top 20%) |
| POOLED | 0.80 | F2 | VETO30 | threshold=0.03885 (top 30%) |
| POOLED | 0.80 | F2 | SCALER | c=500.0 (train LW=-6.647) |
| NBA | 0.90 | F1 | VETO10 | threshold=0.08340 (top 10%) |
| NBA | 0.90 | F1 | VETO20 | threshold=0.06477 (top 20%) |
| NBA | 0.90 | F1 | VETO30 | threshold=0.04323 (top 30%) |
| NBA | 0.90 | F1 | SCALER | c=500.0 (train LW=-1.521) |
| NHL | 0.90 | F1 | VETO10 | threshold=0.18917 (top 10%) |
| NHL | 0.90 | F1 | VETO20 | threshold=0.18221 (top 20%) |
| NHL | 0.90 | F1 | VETO30 | threshold=0.17559 (top 30%) |
| NHL | 0.90 | F1 | SCALER | c=0.0 (train LW=-0.073) |
| NFL | 0.90 | F1 | VETO10 | threshold=0.15018 (top 10%) |
| NFL | 0.90 | F1 | VETO20 | threshold=0.13820 (top 20%) |
| NFL | 0.90 | F1 | VETO30 | threshold=0.12562 (top 30%) |
| NFL | 0.90 | F1 | SCALER | c=10.0 (train LW=0.054) |
| POOLED | 0.90 | F1 | VETO10 | threshold=0.08421 (top 10%) |
| POOLED | 0.90 | F1 | VETO20 | threshold=0.06554 (top 20%) |
| POOLED | 0.90 | F1 | VETO30 | threshold=0.04431 (top 30%) |
| POOLED | 0.90 | F1 | SCALER | c=500.0 (train LW=-1.594) |
| NBA | 0.90 | F2 | VETO10 | threshold=0.07944 (top 10%) |
| NBA | 0.90 | F2 | VETO20 | threshold=0.05844 (top 20%) |
| NBA | 0.90 | F2 | VETO30 | threshold=0.03035 (top 30%) |
| NBA | 0.90 | F2 | SCALER | c=500.0 (train LW=-2.418) |
| NHL | 0.90 | F2 | VETO10 | threshold=0.18916 (top 10%) |
| NHL | 0.90 | F2 | VETO20 | threshold=0.18191 (top 20%) |
| NHL | 0.90 | F2 | VETO30 | threshold=0.17541 (top 30%) |
| NHL | 0.90 | F2 | SCALER | c=500.0 (train LW=-0.105) |
| NFL | 0.90 | F2 | VETO10 | threshold=0.14010 (top 10%) |
| NFL | 0.90 | F2 | VETO20 | threshold=0.12014 (top 20%) |
| NFL | 0.90 | F2 | VETO30 | threshold=0.10129 (top 30%) |
| NFL | 0.90 | F2 | SCALER | c=10.0 (train LW=0.508) |
| POOLED | 0.90 | F2 | VETO10 | threshold=0.08002 (top 10%) |
| POOLED | 0.90 | F2 | VETO20 | threshold=0.05898 (top 20%) |
| POOLED | 0.90 | F2 | VETO30 | threshold=0.03091 (top 30%) |
| POOLED | 0.90 | F2 | SCALER | c=500.0 (train LW=-2.380) |

## Policy results (pool 0.80)
| tag | fold | policy | n_active | Brier | tail-bust>=90% | taker ROI% | maker ROI% | Sharpe | max DD | log-wealth | dROI% date CI | dSharpe date CI | dTB-bust date CI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | F1 | BASELINE | 154150 | 0.0745 | 0.0477 | -1.698 | -1.494 | -16.030 | 0.0170 | -54.83 | None | None | None |
| NBA | F1 | VETO10 | 146010 | 0.0759 | 0.0487 | -1.692 | -1.482 | -15.706 | 0.0169 | -51.81 | -0.018..+0.028 | -0.252..+0.919 | -0.001..-0.001 |
| NBA | F1 | VETO20 | 136104 | 0.0752 | 0.0482 | -1.642 | -1.432 | -14.970 | 0.0164 | -46.74 | +0.010..+0.101 | -0.097..+2.284 | -0.001..-0.000 |
| NBA | F1 | VETO30 | 124942 | 0.0736 | 0.0466 | -1.552 | -1.345 | -12.344 | 0.0155 | -40.41 | +0.082..+0.214 | +2.133..+5.279 | +0.000..+0.002 |
| NBA | F1 | SCALER | 154150 | 0.0745 | 0.0477 | -1.149 | -0.692 | -3.618 | 0.0119 | -2.19 | +0.195..+0.886 | +9.866..+15.161 | +0.000..+0.000 |
| NHL | F1 | BASELINE | 39 | 0.3288 | 1.0000 | -14.402 | -13.141 | -1.427 | 0.2147 | -0.11 | None | None | None |
| NHL | F1 | VETO10 | 39 | 0.3288 | 1.0000 | -14.402 | -13.141 | -1.427 | 0.2147 | -0.11 | +0.000..+0.000 | +0.000..+0.000 | +0.000..+0.000 |
| NHL | F1 | VETO20 | 39 | 0.3288 | 1.0000 | -14.402 | -13.141 | -1.427 | 0.2147 | -0.11 | +0.000..+0.000 | +0.000..+0.000 | +0.000..+0.000 |
| NHL | F1 | VETO30 | 39 | 0.3288 | 1.0000 | -14.402 | -13.141 | -1.427 | 0.2147 | -0.11 | +0.000..+0.000 | +0.000..+0.000 | +0.000..+0.000 |
| NHL | F1 | SCALER | 39 | 0.3288 | 1.0000 | -25.213 | -24.111 | -1.292 | 0.2613 | -0.10 | -21.544..-0.889 | -0.099..+0.633 | +0.000..+0.000 |
| NFL | F1 | BASELINE | 1567 | 0.3289 | 0.3667 | -8.632 | -7.244 | -0.808 | 0.1199 | -2.58 | None | None | None |
| NFL | F1 | VETO10 | 1560 | 0.3284 | 0.3669 | -8.441 | -7.049 | -0.788 | 0.1181 | -2.52 | -0.045..+0.425 | -0.025..+0.092 | -0.002..+0.002 |
| NFL | F1 | VETO20 | 1552 | 0.3281 | 0.3664 | -8.285 | -6.887 | -1.006 | 0.1176 | -2.46 | -0.037..+0.697 | -0.763..+0.155 | -0.003..+0.004 |
| NFL | F1 | VETO30 | 1521 | 0.3312 | 0.3689 | -8.624 | -7.225 | -0.883 | 0.1201 | -2.52 | -0.569..+0.564 | -0.746..+0.594 | -0.008..+0.003 |
| NFL | F1 | SCALER | 1567 | 0.3289 | 0.3667 | -4.578 | -2.874 | 2.599 | 0.1159 | -0.47 | -0.274..+8.194 | +0.441..+7.522 | +0.000..+0.000 |
| POOLED | F1 | BASELINE | 155756 | 0.0771 | 0.0492 | -1.749 | -1.536 | -1.948 | 0.0176 | -57.52 | None | None | None |
| POOLED | F1 | VETO10 | 147584 | 0.0780 | 0.0499 | -1.726 | -1.509 | -1.911 | 0.0174 | -53.86 | -0.002..+0.046 | -1.681..+2.016 | -0.001..-0.000 |
| POOLED | F1 | VETO20 | 137746 | 0.0773 | 0.0494 | -1.669 | -1.453 | -1.704 | 0.0168 | -48.38 | +0.033..+0.126 | -1.863..+2.702 | -0.001..+0.000 |
| POOLED | F1 | VETO30 | 126428 | 0.0756 | 0.0479 | -1.567 | -1.354 | -0.073 | 0.0158 | -41.48 | +0.116..+0.250 | -0.339..+4.747 | +0.001..+0.002 |
| POOLED | F1 | SCALER | 155756 | 0.0771 | 0.0492 | -1.214 | -0.742 | 1.220 | 0.0125 | -2.45 | +0.182..+0.890 | +1.356..+5.915 | +0.000..+0.000 |
| NBA | F2 | BASELINE | 142628 | 0.0759 | 0.0486 | -1.561 | -1.348 | -11.466 | 0.0156 | -46.63 | None | None | None |
| NBA | F2 | VETO10 | 121370 | 0.0786 | 0.0507 | -1.590 | -1.365 | -10.856 | 0.0159 | -40.55 | -0.082..+0.023 | -1.390..+2.709 | -0.003..-0.002 |
| NBA | F2 | VETO20 | 86985 | 0.0659 | 0.0419 | -1.686 | -1.521 | -11.534 | 0.0169 | -30.69 | -0.253..-0.005 | -2.411..+2.931 | +0.006..+0.008 |
| NBA | F2 | VETO30 | 61549 | 0.0550 | 0.0339 | -1.498 | -1.362 | -9.530 | 0.0153 | -18.94 | -0.100..+0.231 | -0.749..+5.193 | +0.013..+0.016 |
| NBA | F2 | SCALER | 142628 | 0.0759 | 0.0486 | -2.228 | -1.828 | -4.050 | 0.0229 | -2.61 | -1.180..-0.127 | +5.142..+11.005 | +0.000..+0.000 |
| NHL | F2 | BASELINE | 64 | 0.1979 | 0.3333 | +5.014 | +6.505 | 1.312 | 0.0424 | 0.06 | None | None | None |
| NHL | F2 | VETO10 | 54 | 0.2161 | 0.3333 | +2.246 | +3.715 | 0.064 | 0.0635 | 0.02 | -5.986..+0.439 | -3.380..+0.801 | +0.000..+0.000 |
| NHL | F2 | VETO20 | 54 | 0.2161 | 0.3333 | +2.246 | +3.715 | 0.064 | 0.0635 | 0.02 | -5.986..+0.439 | -3.380..+0.801 | +0.000..+0.000 |
| NHL | F2 | VETO30 | 54 | 0.2161 | 0.3333 | +2.246 | +3.715 | 0.064 | 0.0635 | 0.02 | -5.986..+0.439 | -3.380..+0.801 | +0.000..+0.000 |
| NHL | F2 | SCALER | 64 | 0.1979 | 0.3333 | -2.994 | -1.610 | -0.166 | 0.0972 | -0.02 | -14.230..-1.383 | -3.354..-0.283 | +0.000..+0.000 |
| NFL | F2 | BASELINE | 1345 | 0.3898 | 0.4754 | -10.271 | -8.671 | -2.926 | 0.1027 | -3.08 | None | None | None |
| NFL | F2 | VETO10 | 1334 | 0.3920 | 0.4787 | -10.469 | -8.866 | -2.863 | 0.1047 | -3.09 | -0.339..-0.029 | -0.075..+0.312 | -0.005..-0.001 |
| NFL | F2 | VETO20 | 1313 | 0.3923 | 0.4806 | -10.283 | -8.672 | -2.855 | 0.1029 | -3.00 | -0.362..+0.357 | -0.194..+0.427 | -0.008..-0.002 |
| NFL | F2 | VETO30 | 1275 | 0.3954 | 0.4871 | -10.561 | -8.948 | -3.019 | 0.1056 | -2.96 | -0.745..+0.215 | -0.569..+0.443 | -0.016..-0.007 |
| NFL | F2 | SCALER | 1345 | 0.3898 | 0.4754 | -15.946 | -14.414 | -3.886 | 0.1595 | -0.54 | -10.502..-0.725 | -3.950..+2.098 | +0.000..+0.000 |
| POOLED | F2 | BASELINE | 144037 | 0.0789 | 0.0505 | -1.609 | -1.387 | -0.794 | 0.0161 | -49.65 | None | None | None |
| POOLED | F2 | VETO10 | 123894 | 0.0820 | 0.0530 | -1.640 | -1.405 | -0.577 | 0.0164 | -43.72 | -0.078..+0.021 | -0.140..+0.734 | -0.003..-0.002 |
| POOLED | F2 | VETO20 | 89699 | 0.0708 | 0.0449 | -1.733 | -1.553 | -0.665 | 0.0174 | -33.47 | -0.246..+0.007 | -0.320..+0.646 | +0.004..+0.007 |
| POOLED | F2 | VETO30 | 63207 | 0.0616 | 0.0380 | -1.608 | -1.454 | -0.543 | 0.0163 | -21.88 | -0.172..+0.170 | -0.276..+0.897 | +0.011..+0.014 |
| POOLED | F2 | SCALER | 144037 | 0.0789 | 0.0505 | -2.478 | -2.050 | -1.503 | 0.0255 | -3.16 | -1.386..-0.314 | -2.388..+1.230 | +0.000..+0.000 |

## Policy results (pool 0.90, tail-bust primary)
| tag | fold | policy | n_active | Brier | tail-bust>=90% | taker ROI% | Sharpe | max DD | log-wealth | dROI% date CI | dSharpe date CI | dTB-bust date CI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | F1 | BASELINE | 118502 | 0.0363 | 0.0383 | -1.719 | -20.136 | 0.0172 | -41.57 | None | None | None |
| NBA | F1 | VETO10 | 110639 | 0.0369 | 0.0390 | -1.710 | -18.718 | 0.0171 | -38.64 | -0.014..+0.030 | +0.572..+2.689 | -0.001..-0.000 |
| NBA | F1 | VETO20 | 101978 | 0.0363 | 0.0384 | -1.670 | -17.141 | 0.0167 | -34.74 | +0.013..+0.082 | +1.472..+5.480 | -0.000..+0.000 |
| NBA | F1 | VETO30 | 91888 | 0.0351 | 0.0371 | -1.661 | -16.646 | 0.0166 | -31.11 | +0.007..+0.114 | +1.669..+6.027 | +0.001..+0.002 |
| NBA | F1 | SCALER | 118502 | 0.0363 | 0.0383 | -2.004 | -5.420 | 0.0202 | -0.99 | -0.713..+0.098 | +11.263..+19.148 | +0.000..+0.000 |
| NHL | F1 | BASELINE | 2 | 0.8694 | 1.0000 | -100.000 | 0.000 | 1.0000 | -0.04 | None | None | None |
| NHL | F1 | VETO10 | 2 | 0.8694 | 1.0000 | -100.000 | 0.000 | 1.0000 | -0.04 | +0.000..+0.000 | +0.000..+0.000 | +0.000..+0.000 |
| NHL | F1 | VETO20 | 2 | 0.8694 | 1.0000 | -100.000 | 0.000 | 1.0000 | -0.04 | +0.000..+0.000 | +0.000..+0.000 | +0.000..+0.000 |
| NHL | F1 | VETO30 | 2 | 0.8694 | 1.0000 | -100.000 | 0.000 | 1.0000 | -0.04 | +0.000..+0.000 | +0.000..+0.000 | +0.000..+0.000 |
| NHL | F1 | SCALER | 2 | 0.8694 | 1.0000 | -100.000 | 0.000 | 1.0000 | -0.04 | +0.000..+0.000 | +0.000..+0.000 | +0.000..+0.000 |
| NFL | F1 | BASELINE | 519 | 0.3350 | 0.3661 | -1.154 | 0.343 | 0.0930 | 0.13 | None | None | None |
| NFL | F1 | VETO10 | 517 | 0.3347 | 0.3656 | -0.956 | 0.364 | 0.0939 | 0.14 | -0.067..+0.468 | -0.018..+0.100 | -0.001..+0.002 |
| NFL | F1 | VETO20 | 517 | 0.3347 | 0.3656 | -0.956 | 0.364 | 0.0939 | 0.14 | -0.067..+0.468 | -0.018..+0.100 | -0.001..+0.002 |
| NFL | F1 | VETO30 | 511 | 0.3337 | 0.3640 | -0.541 | 0.624 | 0.0917 | 0.17 | +0.019..+1.228 | -0.064..+0.790 | -0.001..+0.006 |
| NFL | F1 | SCALER | 519 | 0.3350 | 0.3661 | +16.609 | 4.363 | 0.0702 | 0.46 | +10.861..+24.447 | +0.793..+9.091 | +0.000..+0.000 |
| POOLED | F1 | BASELINE | 119023 | 0.0376 | 0.0397 | -1.718 | -3.236 | 0.0173 | -41.48 | None | None | None |
| POOLED | F1 | VETO10 | 111241 | 0.0381 | 0.0402 | -1.718 | -1.994 | 0.0173 | -38.90 | -0.019..+0.019 | +0.006..+2.559 | -0.001..-0.000 |
| POOLED | F1 | VETO20 | 102601 | 0.0373 | 0.0395 | -1.662 | -2.531 | 0.0167 | -34.64 | +0.021..+0.090 | -0.611..+2.123 | -0.000..+0.001 |
| POOLED | F1 | VETO30 | 92578 | 0.0361 | 0.0382 | -1.645 | -0.734 | 0.0166 | -30.85 | +0.018..+0.131 | +0.566..+4.631 | +0.001..+0.002 |
| POOLED | F1 | SCALER | 119023 | 0.0376 | 0.0397 | -1.884 | -0.032 | 0.0197 | -0.90 | -0.581..+0.257 | +1.167..+5.898 | +0.000..+0.000 |
| NBA | F2 | BASELINE | 109528 | 0.0369 | 0.0389 | -1.670 | -18.221 | 0.0167 | -37.10 | None | None | None |
| NBA | F2 | VETO10 | 90975 | 0.0383 | 0.0404 | -1.717 | -15.259 | 0.0172 | -31.72 | -0.096..-0.001 | +1.356..+4.535 | -0.002..-0.001 |
| NBA | F2 | VETO20 | 68950 | 0.0312 | 0.0327 | -1.595 | -13.568 | 0.0160 | -22.06 | -0.016..+0.170 | +2.735..+6.901 | +0.005..+0.007 |
| NBA | F2 | VETO30 | 50658 | 0.0256 | 0.0268 | -1.510 | -13.012 | 0.0153 | -15.20 | +0.050..+0.272 | +2.683..+7.761 | +0.011..+0.013 |
| NBA | F2 | SCALER | 109528 | 0.0369 | 0.0389 | -2.113 | -4.304 | 0.0217 | -0.65 | -0.984..+0.118 | +11.191..+17.201 | +0.000..+0.000 |
| NHL | F2 | BASELINE | 3 | 0.2928 | 0.3333 | -8.291 | -1.734 | 0.3304 | -0.01 | None | None | None |
| NHL | F2 | VETO10 | 3 | 0.2928 | 0.3333 | -8.291 | -1.734 | 0.3304 | -0.01 | +0.000..+0.000 | +0.000..+0.000 | +0.000..+0.000 |
| NHL | F2 | VETO20 | 3 | 0.2928 | 0.3333 | -8.291 | -1.734 | 0.3304 | -0.01 | +0.000..+0.000 | +0.000..+0.000 | +0.000..+0.000 |
| NHL | F2 | VETO30 | 3 | 0.2928 | 0.3333 | -8.291 | -1.734 | 0.3304 | -0.01 | +0.000..+0.000 | +0.000..+0.000 | +0.000..+0.000 |
| NHL | F2 | SCALER | 3 | 0.2928 | 0.3333 | -19.857 | -1.734 | 0.4132 | -0.01 | -17.046..+0.000 | -0.000..+0.000 | +0.000..+0.000 |
| NFL | F2 | BASELINE | 426 | 0.4414 | 0.4742 | -6.822 | 1.017 | 0.1312 | -0.68 | None | None | None |
| NFL | F2 | VETO10 | 424 | 0.4435 | 0.4764 | -6.997 | 1.084 | 0.1330 | -0.69 | -0.353..-0.035 | -0.039..+0.248 | -0.004..-0.001 |
| NFL | F2 | VETO20 | 420 | 0.4477 | 0.4810 | -7.680 | 0.966 | 0.1367 | -0.74 | -1.273..-0.416 | -0.436..+0.255 | -0.010..-0.004 |
| NFL | F2 | VETO30 | 406 | 0.4542 | 0.4877 | -8.089 | 0.556 | 0.1362 | -0.74 | -2.101..-0.502 | -1.627..+0.282 | -0.019..-0.009 |
| NFL | F2 | SCALER | 426 | 0.4414 | 0.4742 | -4.881 | -0.786 | 0.1518 | -0.15 | -4.152..+8.437 | -4.797..+0.763 | +0.000..+0.000 |
| POOLED | F2 | BASELINE | 109957 | 0.0385 | 0.0406 | -1.682 | -0.610 | 0.0170 | -37.79 | None | None | None |
| POOLED | F2 | VETO10 | 91887 | 0.0401 | 0.0424 | -1.726 | -0.596 | 0.0174 | -32.51 | -0.090..+0.004 | -0.335..+0.407 | -0.002..-0.001 |
| POOLED | F2 | VETO20 | 69909 | 0.0336 | 0.0353 | -1.601 | -0.514 | 0.0163 | -22.74 | -0.027..+0.172 | -0.267..+0.510 | +0.004..+0.006 |
| POOLED | F2 | VETO30 | 51162 | 0.0286 | 0.0301 | -1.523 | -0.316 | 0.0158 | -15.73 | +0.029..+0.274 | -0.127..+0.829 | +0.009..+0.012 |
| POOLED | F2 | SCALER | 109957 | 0.0385 | 0.0406 | -2.097 | -0.246 | 0.0223 | -0.64 | -0.955..+0.160 | -1.602..+2.397 | +0.000..+0.000 |

## Multiplicity and gates
- Tests in BH/Holm family: 448; BH q<=0.05: 137; Holm q<=0.05: 0; min BH q=0.003891760413499544; min Holm q=0.44755244755244755.
- DEPLOYABLE FIX gate: True; cells: [{'tag': 'NBA', 'pool': 0.9, 'policy': 'VETO20'}, {'tag': 'NBA', 'pool': 0.9, 'policy': 'VETO30'}]
- EDGE gate: True; cells: [{'tag': 'NBA', 'pool': 0.9, 'policy': 'VETO30'}]
- Frozen evaluator headline cell NBA|pool0.9|F2|VETO30: n=50658, hit=0.9731730427573138, brier=0.025574226557625535, one-contract post-fee ROI=-0.015097255686316754.
- Blind recompute: PROMOTE_OK (split CLEAN).

## Verdict
**EDGE**

- Gate-passing EDGE cell: NBA pool 0.90 VETO30. Absolute fee-adjusted taker ROI stays negative in both folds (F1 -1.66%, F2 -1.51%) while improving over baseline by date-clustered CI>0; Holm correction yields no q<=0.05 tests, so this is a small defensive improvement, not a profitable edge.

## Limitations
- Historical asks are stored market-implied price proxies, not executable Kalshi asks.
- Cross-book dispersion is attached from the player's main-line odds_hist quotes to alt-rung legs; dispersion is not re-quoted per alt line.
- Pinnacle/Circa are absent; dispersion uses all available books in odds_hist.
- NHL/NFL test-fold samples are small; wide CIs are expected.
- Log-wealth uses a fixed 2% bankroll-per-leg accounting convention; ROI/Sharpe are stake-ratio scale invariant.
- No raw prediction dumps are retained; the frozen-evaluator temporary cell file was deleted after recomputation.
