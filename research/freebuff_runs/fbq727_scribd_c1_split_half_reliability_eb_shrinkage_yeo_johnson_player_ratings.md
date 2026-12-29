# FBQ-727: SCRIBD-B01/B07 Child -- Split-Half Reliability Empirical-Bayes Shrinkage & Skew-Adjusted Yeo-Johnson Dynamic Player Ratings

Generated: 2026-12-26T19:51:27Z | Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) | B=2000 game/ET-date clustered bootstrap

Research only. Zero live wiring, zero bets/orders/APIs/secrets; zero SQLite opened (derived parquet/pickle/jsonl only). CoS-064: zero `translated_main_fair` rows in claims; NBA historical main = real-vig `consensus_main`; NHL/NFL historical = real-vig `book_contract` (fair != ask); historical NBA alt synthetic rungs excluded from ROI; F3 = real Dec-2026 Kalshi asks/mids; ET `game_date_pt` joins; DNP excluded; Nov 28-29 excluded; exact ceil taker fees; taker-only (no maker claim).

## 1. Objective & Hypothesis
- Test whether strictly causal odd/even-game split-half reliability `r_xx` shrinkage (SCRIBD-B01) and a per-player dynamic rating on Yeo-Johnson skew-adjusted stats fitted with train-only `lambda` (SCRIBD-B07, online EB/Kalman + EWM) beat raw rolling features, `B1_market_close` (F1/F2), and Kalshi mid/asks (F3) on NBA/NHL/NFL player props.
- **Strongest counterargument tested head-on:** reliability shrinkage and YJ dynamic ratings are reparameterizations of raw rolling features that the market already prices, and any apparent gain is overfitting from extra parameters or selection/price-construction artifacts. Tests: market-anchored offset logistic, ablation vs V0 raw rolling on identical rows with paired clustered bootstrap, permuted REL/YJ placebo, controls (`n_prior`, workload, skew), real-vig consensus and real Kalshi asks, exact fees, BH/Holm across all cells, multi-sport F1/F2 + F3 holdout, full F3 coverage gate, and a no-price NCAAB pseudo-line mechanism check.

## 2. Data & Fixed Split
- **NBA historical F1/F2:** `fs_nba_base` real-vig consensus main; source rows=73,146; legs after spread<=0.05 = **143,111** (before 146,292); feature join coverage=1.0000; mean r_xx=0.474, rel_high rate=0.504; by_season={'2023-24': 46612, '2024-25': 49761, '2025-26': 46738}.
- **NHL historical F1/F2:** `fs_parlay_legs` book_contract; legs after spread<=0.05 = **19,307**; fair==ask rate=0.000000; mean r_xx=0.184, rel_high=0.175; by_season={'2023-24': 7202, '2024-25': 5991, '2025-26': 6114}; scopes={'scope_main': 17496, 'scope_alt': 1811, 'scope_low_yes_alt': 287, 'scope_high_no_alt': 414}.
- **NFL historical F1/F2:** `fs_parlay_legs` book_contract; legs after spread<=0.05 = **71,099**; fair==ask rate=0.000000; mean r_xx=0.263, rel_high=0.277; by_season={'2023-24': 17872, '2024-25': 25063, '2025-26': 28164}; scopes={'scope_main': 29645, 'scope_alt': 41454, 'scope_low_yes_alt': 7839, 'scope_high_no_alt': 11404}.
- **NCAAB pseudo-line expanding WF (no price):** `data/cbb/player_box_2023..2027.parquet`; pseudo legs=600,000; expanding folds test 2023-24..2026-27; Nov 28-29 excluded; no NCAAB player-prop prices exist locally -> mechanism/calibration only, zero ROI/EDGE claims.
- **F3 global audit:** quote_time_log files=526, pregame rows=3,050,728, unique legs=68,665, ET dates=25; results.jsonl Dec-2026 rows=31,540 over 24 settled dates; full coverage gate=True; F3 NFL player-prop legs=0, NCAAB player-prop legs=0 (not testable, fail closed).
- **F3 NBA panel:** valid settled sides=26,978 over 17 ET dates; pid match=1.000, played match=1.000, DNP excluded=0, mean r_xx=0.532, rel_high=0.652.
- **F3 NHL panel:** valid settled sides=4,147 over 14 ET dates; DNP excluded=42, mean r_xx=0.254, rel_high=0.257 (per-sport <15 dates if below gate; pooled NBA+NHL reported).

## 3. Causal Mechanism & Features
- **Split-half reliability r_xx (SCRIBD-B01):** for each player and stat, odd/even-game paired correlation + Spearman-Brown on strictly prior-season played games, EB-shrunk toward causal pooled odd/even reliability across players (k0=4). Shrinks raw rolling mean toward player long-run mean: `shrunk = long + r_xx*(rolling - long)`; also provides reliability screen `r_xx>=0.5` and attenuation-corrected `raw_z*sqrt(r_xx)`.
- **Yeo-Johnson dynamic rating (SCRIBD-B07):** `lambda` fitted per stat on strictly prior-season panels (first season uses its own panel); per-game YJ transform; online EB/Kalman posterior mean `(sum_prior_yj + k*m0)/(n+k)` with prior strength `k=(1-ICC)/ICC` from prior-season between/within variance components and prior mean `m0`; plus EWM(0.15)/EWM(0.35) prior state. Residual compares rating to YJ-transformed market line scaled by prior YJ sd.
- **Creative candidates (t2735u):** C1 `c_rel_floor` = reliability-screened raw residual (`raw_z10*1[r_xx>=0.5]`); C2 `c_yj_tail` = YJ tail asymmetry `(YJ(mean10)-YJ(line))/sd_yj`; C3 `c_rel_mom` = reliability-weighted short-vs-long momentum `r_xx*(mean5-mean20)/sd`.
- **Models:** offset logistic anchored at `logit(p_market)`, per sport/market, L2=20; V0_RAW, V1_REL, V2_YJ, V3_REL_YJ, V4_CREATIVE, univariate C1/C2/C3, placebo (permuted REL/YJ features). Paired delta Brier/log-loss vs market and vs V0 raw; gid/ET-date clustered bootstrap B=2000; BH/Holm within family and global BH/Holm across all formal score and ROI cells.

### Empirical reliability / Yeo-Johnson parameters
| sport | stat | n_legs | mean_rxx | median_rxx | rel_high | sd_ratio(shrunk/raw) | corr(raw,shrunk) | corr(raw,YJ) | lambda_latest | rxx_pool_latest |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | pts | 37,642 | 0.518 | 0.539 | 0.715 | 0.964 | 0.820 | 0.375 | 0.367 (2026-27) | 0.990 (2026-27) |
| NBA | reb | 37,217 | 0.465 | 0.492 | 0.333 | 0.940 | 0.810 | 0.433 | 0.213 (2026-27) | 0.979 (2026-27) |
| NBA | ast | 35,087 | 0.501 | 0.553 | 0.677 | 0.971 | 0.828 | 0.381 | -0.065 (2026-27) | 0.987 (2026-27) |
| NBA | tpm | 33,165 | 0.404 | 0.397 | 0.275 | 0.886 | 0.802 | 0.316 | -0.513 (2026-27) | 0.978 (2026-27) |
| NHL | points | 9,929 | 0.153 | 0.000 | 0.158 | 0.835 | 0.828 | 0.237 | -2.417 (2026-27) | 0.923 (2026-27) |
| NHL | sog | 9,378 | 0.216 | 0.085 | 0.193 | 0.818 | 0.692 | 0.315 | -0.005 (2026-27) | 0.946 (2026-27) |
| NFL | rec | 16,609 | 0.281 | 0.126 | 0.286 | 1.029 | 0.936 | 0.356 | -3.302 (2025-26) | 0.979 (2025-26) |
| NFL | rec_yds | 37,074 | 0.233 | 0.026 | 0.260 | 1.024 | 0.925 | 0.231 | 0.026 (2025-26) | 0.972 (2025-26) |
| NFL | rush_yds | 17,416 | 0.309 | 0.167 | 0.304 | 0.998 | 0.972 | 0.486 | 0.228 (2025-26) | 0.978 (2025-26) |
| NCAAB | pts | 150,000 | 0.494 | 0.497 | 0.497 | 0.674 | 0.902 | -0.112 | 0.265 (2026-27) | 0.972 (2026-27) |
| NCAAB | reb | 150,000 | 0.468 | 0.434 | 0.458 | 0.688 | 0.896 | 0.102 | 0.143 (2026-27) | 0.964 (2026-27) |
| NCAAB | ast | 150,000 | 0.376 | 0.288 | 0.350 | 0.764 | 0.883 | 0.326 | -0.530 (2026-27) | 0.965 (2026-27) |
| NCAAB | tpm | 150,000 | 0.282 | 0.169 | 0.225 | 0.851 | 0.906 | 0.510 | -1.511 (2026-27) | 0.950 (2026-27) |

## 4. Historical Walk-Forward F1/F2 vs B1_market_close
Formal historical score cells=384 (pro sports) + NCAAB cells=156; best pro cells by dBrier (lower is better):

| sport | fold | variant | market | scope | n | dates | dBrier | CI_gid | CI_date | dLogLoss | dBrier_vs_raw | qBH_gid | qBH_vs_raw_gid | qBH_global |
|---|---|---|---|---|---:|---:|---:|---|---|---:|---:|---:|---:|---:|
| NHL | F2 | V2_YJ | ALL | HIGH_NO_ALT | 85 | 55 | -0.005764 | [-0.01262, 0.00136] | [-0.01273, 0.00138] | -0.013103 | -0.005942 | 0.509 | 0.514 | 0.259 |
| NHL | F2 | V2_YJ | points | ALT | 58 | 25 | -0.005415 | [-0.00997, -0.00036] | [-0.01001, -0.00006] | -0.012934 | -0.004826 | 0.348 | 0.362 | 0.138 |
| NHL | F2 | V4_CREATIVE | ALL | HIGH_NO_ALT | 85 | 55 | -0.004761 | [-0.01212, 0.00271] | [-0.01211, 0.00252] | -0.010660 | -0.004939 | 0.648 | 0.645 | 0.385 |
| NHL | F2 | V3_REL_YJ | ALL | HIGH_NO_ALT | 85 | 55 | -0.003658 | [-0.01098, 0.00416] | [-0.01089, 0.00359] | -0.008047 | -0.003836 | 0.752 | 0.789 | 0.546 |
| NHL | F2 | V3_REL_YJ | sog | ALT | 273 | 65 | -0.003556 | [-0.00875, 0.00210] | [-0.00893, 0.00169] | -0.007839 | -0.005812 | 0.633 | 0.362 | 0.394 |
| NHL | F2 | V4_CREATIVE | sog | ALT | 273 | 65 | -0.003549 | [-0.00864, 0.00212] | [-0.00870, 0.00177] | -0.007778 | -0.005805 | 0.634 | 0.351 | 0.420 |
| NHL | F2 | V2_YJ | ALL | ALT | 331 | 72 | -0.002947 | [-0.00730, 0.00178] | [-0.00769, 0.00161] | -0.006838 | -0.004704 | 0.665 | 0.362 | 0.449 |
| NHL | F2 | V4_CREATIVE | ALL | ALT | 331 | 72 | -0.002663 | [-0.00711, 0.00188] | [-0.00722, 0.00181] | -0.005966 | -0.004420 | 0.727 | 0.362 | 0.458 |
| NHL | F2 | V3_REL_YJ | ALL | ALT | 331 | 72 | -0.002429 | [-0.00684, 0.00237] | [-0.00690, 0.00213] | -0.005358 | -0.004186 | 0.749 | 0.456 | 0.522 |
| NHL | F2 | V2_YJ | sog | ALT | 273 | 65 | -0.002423 | [-0.00791, 0.00301] | [-0.00774, 0.00325] | -0.005542 | -0.004678 | 0.791 | 0.482 | 0.594 |

- **Primary V0_RAW vs V3_REL_YJ ALL-market/ALL-scope cells:**
  - NBA F1 V0_RAW: n=49,761 dates=161 dBrier=1.46e-05 CI_gid=[-0.00019, 0.00021] dLogLoss=1.87e-05 dBrier_vs_raw=0.00e+00 qBH=0.996 qBH_vs_raw=1.000
  - NBA F1 V3_REL_YJ: n=49,761 dates=161 dBrier=-1.28e-04 CI_gid=[-0.00055, 0.00027] dLogLoss=-2.68e-04 dBrier_vs_raw=-1.43e-04 qBH=0.870 qBH_vs_raw=0.879
  - NBA F1 V4_CREATIVE: n=49,761 dates=161 dBrier=-1.55e-04 CI_gid=[-0.00057, 0.00027] dLogLoss=-3.24e-04 dBrier_vs_raw=-1.70e-04 qBH=0.817 qBH_vs_raw=0.836
  - NBA F2 V0_RAW: n=46,738 dates=159 dBrier=4.64e-05 CI_gid=[-0.00012, 0.00021] dLogLoss=9.29e-05 dBrier_vs_raw=0.00e+00 qBH=0.902 qBH_vs_raw=1.000
  - NBA F2 V3_REL_YJ: n=46,738 dates=159 dBrier=3.94e-04 CI_gid=[-0.00009, 0.00088] dLogLoss=8.14e-04 dBrier_vs_raw=3.47e-04 qBH=0.509 qBH_vs_raw=0.527
  - NBA F2 V4_CREATIVE: n=46,738 dates=159 dBrier=4.36e-04 CI_gid=[-0.00007, 0.00094] dLogLoss=9.00e-04 dBrier_vs_raw=3.89e-04 qBH=0.473 qBH_vs_raw=0.482
  - NHL F1 V0_RAW: n=5,991 dates=95 dBrier=4.29e-04 CI_gid=[0.00000, 0.00087] dLogLoss=9.22e-04 dBrier_vs_raw=0.00e+00 qBH=0.384 qBH_vs_raw=1.000
  - NHL F1 V3_REL_YJ: n=5,991 dates=95 dBrier=1.38e-03 CI_gid=[0.00010, 0.00277] dLogLoss=2.97e-03 dBrier_vs_raw=9.55e-04 qBH=0.333 qBH_vs_raw=0.627
  - NHL F1 V4_CREATIVE: n=5,991 dates=95 dBrier=1.41e-03 CI_gid=[0.00013, 0.00289] dLogLoss=3.02e-03 dBrier_vs_raw=9.86e-04 qBH=0.337 qBH_vs_raw=0.645
  - NHL F2 V0_RAW: n=6,114 dates=91 dBrier=2.16e-04 CI_gid=[-0.00019, 0.00062] dLogLoss=4.65e-04 dBrier_vs_raw=0.00e+00 qBH=0.749 qBH_vs_raw=1.000
  - NHL F2 V3_REL_YJ: n=6,114 dates=91 dBrier=-2.82e-04 CI_gid=[-0.00132, 0.00074] dLogLoss=-5.79e-04 dBrier_vs_raw=-4.98e-04 qBH=0.894 qBH_vs_raw=0.805
  - NHL F2 V4_CREATIVE: n=6,114 dates=91 dBrier=-1.80e-04 CI_gid=[-0.00132, 0.00095] dLogLoss=-3.63e-04 dBrier_vs_raw=-3.96e-04 qBH=0.958 qBH_vs_raw=0.890
  - NFL F1 V0_RAW: n=25,063 dates=49 dBrier=2.65e-04 CI_gid=[-0.00097, 0.00139] dLogLoss=8.65e-04 dBrier_vs_raw=0.00e+00 qBH=0.919 qBH_vs_raw=1.000
  - NFL F1 V3_REL_YJ: n=25,063 dates=49 dBrier=8.91e-04 CI_gid=[-0.00049, 0.00230] dLogLoss=2.00e-03 dBrier_vs_raw=6.26e-04 qBH=0.633 qBH_vs_raw=0.362
  - NFL F1 V4_CREATIVE: n=25,063 dates=49 dBrier=8.65e-04 CI_gid=[-0.00045, 0.00227] dLogLoss=1.95e-03 dBrier_vs_raw=6.01e-04 qBH=0.665 qBH_vs_raw=0.377
  - NFL F2 V0_RAW: n=28,164 dates=48 dBrier=-4.89e-04 CI_gid=[-0.00118, 0.00021] dLogLoss=-9.83e-04 dBrier_vs_raw=0.00e+00 qBH=0.592 qBH_vs_raw=1.000
  - NFL F2 V3_REL_YJ: n=28,164 dates=48 dBrier=1.60e-04 CI_gid=[-0.00093, 0.00124] dLogLoss=3.64e-04 dBrier_vs_raw=6.50e-04 qBH=0.959 qBH_vs_raw=0.464
  - NFL F2 V4_CREATIVE: n=28,164 dates=48 dBrier=5.13e-04 CI_gid=[-0.00079, 0.00178] dLogLoss=1.20e-03 dBrier_vs_raw=1.00e-03 qBH=0.837 qBH_vs_raw=0.362
- **hist_score_pass=False**; passing cells=[].
- Univariate creative arms (ALL market/ALL scope):
  - NBA F1 U_C1_REL_FLOOR: n=49,761 dBrier=1.36e-05 CI_gid=[-0.00001, 0.00004] dBrier_vs_raw=-9.64e-07 qBH=0.745
  - NBA F1 U_C2_YJ_TAIL: n=49,761 dBrier=1.60e-05 CI_gid=[-0.00014, 0.00018] dBrier_vs_raw=1.36e-06 qBH=0.995
  - NBA F1 U_C3_REL_MOM: n=49,761 dBrier=4.39e-05 CI_gid=[-0.00001, 0.00010] dBrier_vs_raw=2.93e-05 qBH=0.593
  - NBA F2 U_C1_REL_FLOOR: n=46,738 dBrier=6.44e-05 CI_gid=[-0.00002, 0.00015] dBrier_vs_raw=1.80e-05 qBH=0.592
  - NBA F2 U_C2_YJ_TAIL: n=46,738 dBrier=3.09e-05 CI_gid=[-0.00009, 0.00016] dBrier_vs_raw=-1.54e-05 qBH=0.905
  - NBA F2 U_C3_REL_MOM: n=46,738 dBrier=8.17e-06 CI_gid=[-0.00002, 0.00004] dBrier_vs_raw=-3.82e-05 qBH=0.894
  - NFL F1 U_C1_REL_FLOOR: n=25,063 dBrier=7.39e-07 CI_gid=[-0.00000, 0.00000] dBrier_vs_raw=-2.64e-04 qBH=0.930
  - NFL F1 U_C2_YJ_TAIL: n=25,063 dBrier=-3.05e-05 CI_gid=[-0.00029, 0.00023] dBrier_vs_raw=-2.95e-04 qBH=0.985
  - NFL F1 U_C3_REL_MOM: n=25,063 dBrier=7.39e-07 CI_gid=[-0.00000, 0.00000] dBrier_vs_raw=-2.64e-04 qBH=0.930
  - NFL F2 U_C1_REL_FLOOR: n=28,164 dBrier=4.71e-04 CI_gid=[-0.00007, 0.00104] dBrier_vs_raw=9.61e-04 qBH=0.498
  - NFL F2 U_C2_YJ_TAIL: n=28,164 dBrier=3.02e-05 CI_gid=[-0.00023, 0.00026] dBrier_vs_raw=5.20e-04 qBH=0.984
  - NFL F2 U_C3_REL_MOM: n=28,164 dBrier=-5.78e-04 CI_gid=[-0.00096, -0.00021] dBrier_vs_raw=-8.85e-05 qBH=0.064
  - NHL F1 U_C1_REL_FLOOR: n=5,991 dBrier=3.31e-06 CI_gid=[0.00000, 0.00001] dBrier_vs_raw=-4.26e-04 qBH=0.128
  - NHL F1 U_C2_YJ_TAIL: n=5,991 dBrier=2.42e-04 CI_gid=[-0.00000, 0.00050] dBrier_vs_raw=-1.87e-04 qBH=0.391
  - NHL F1 U_C3_REL_MOM: n=5,991 dBrier=2.15e-04 CI_gid=[-0.00042, 0.00086] dBrier_vs_raw=-2.14e-04 qBH=0.887
  - NHL F2 U_C1_REL_FLOOR: n=6,114 dBrier=9.24e-05 CI_gid=[-0.00008, 0.00027] dBrier_vs_raw=-1.24e-04 qBH=0.749
  - NHL F2 U_C2_YJ_TAIL: n=6,114 dBrier=-2.88e-05 CI_gid=[-0.00012, 0.00006] dBrier_vs_raw=-2.45e-04 qBH=0.890
  - NHL F2 U_C3_REL_MOM: n=6,114 dBrier=2.56e-04 CI_gid=[-0.00010, 0.00060] dBrier_vs_raw=3.93e-05 qBH=0.628
- Placebo permutation of REL/YJ features (negative control):
  - NBA F1: n=49,761 dBrier=5.69e-04 CI_gid=[0.00031, 0.00082] dBrier_vs_raw=5.55e-04 qBH=0.000
  - NBA F2: n=46,738 dBrier=2.11e-04 CI_gid=[0.00003, 0.00040] dBrier_vs_raw=1.64e-04 qBH=0.333
  - NHL F1: n=5,991 dBrier=4.67e-03 CI_gid=[0.00315, 0.00612] dBrier_vs_raw=4.24e-03 qBH=0.000
  - NHL F2: n=6,114 dBrier=4.99e-04 CI_gid=[-0.00006, 0.00103] dBrier_vs_raw=2.83e-04 qBH=0.462
  - NFL F1: n=25,063 dBrier=3.07e-04 CI_gid=[-0.00083, 0.00146] dBrier_vs_raw=4.28e-05 qBH=0.903
  - NFL F2: n=28,164 dBrier=-3.56e-04 CI_gid=[-0.00105, 0.00035] dBrier_vs_raw=1.33e-04 qBH=0.752
- **Historical ROI on real asks (V3/V4 OOS 2024-25+2025-26, exact ceil taker fee, ask 20-85c):**
  - NBA V3_REL_YJ MAIN_ALL: n=96483, dates=320, hit=0.499, fair=0.499, ask=0.533, ROI=-0.100 CI_date=[-0.1011, -0.0989] qBH=0.000
  - NBA V3_REL_YJ REL_HIGH: n=50659, dates=320, hit=0.499, fair=0.499, ask=0.533, ROI=-0.099 CI_date=[-0.1009, -0.0980] qBH=0.000
  - NBA V3_REL_YJ REL_LOW: n=45824, dates=320, hit=0.499, fair=0.499, ask=0.533, ROI=-0.101 CI_date=[-0.1025, -0.0988] qBH=0.000
  - NBA V3_REL_YJ MODEL_EDGE_5: n=6298, dates=320, hit=0.542, fair=0.523, ask=0.559, ROI=-0.066 CI_date=[-0.0888, -0.0422] qBH=0.000
  - NBA V3_REL_YJ MODEL_EDGE_3: n=16164, dates=320, hit=0.543, fair=0.523, ask=0.558, ROI=-0.061 CI_date=[-0.0755, -0.0458] qBH=0.000
  - NBA V4_CREATIVE MAIN_ALL: n=96483, dates=320, hit=0.499, fair=0.499, ask=0.533, ROI=-0.100 CI_date=[-0.1010, -0.0989] qBH=0.000
  - NBA V4_CREATIVE REL_HIGH: n=50659, dates=320, hit=0.499, fair=0.499, ask=0.533, ROI=-0.099 CI_date=[-0.1009, -0.0981] qBH=0.000
  - NBA V4_CREATIVE REL_LOW: n=45824, dates=320, hit=0.499, fair=0.499, ask=0.533, ROI=-0.101 CI_date=[-0.1024, -0.0987] qBH=0.000
  - NBA V4_CREATIVE MODEL_EDGE_5: n=6357, dates=319, hit=0.542, fair=0.522, ask=0.558, ROI=-0.064 CI_date=[-0.0870, -0.0408] qBH=0.000
  - NBA V4_CREATIVE MODEL_EDGE_3: n=16267, dates=320, hit=0.540, fair=0.521, ask=0.556, ROI=-0.063 CI_date=[-0.0793, -0.0476] qBH=0.000
  - NHL V3_REL_YJ MAIN_ALL: n=11485, dates=186, hit=0.500, fair=0.500, ask=0.533, ROI=-0.095 CI_date=[-0.0985, -0.0905] qBH=0.000
  - NHL V3_REL_YJ ALT_ALL: n=615, dates=144, hit=0.498, fair=0.499, ask=0.532, ROI=-0.123 CI_date=[-0.1513, -0.0948] qBH=0.000
  - NHL V3_REL_YJ LOW_YES_ALT: n=147, dates=100, hit=0.633, fair=0.621, ask=0.663, ROI=-0.073 CI_date=[-0.1927, 0.0336] qBH=0.221
  - NHL V3_REL_YJ HIGH_NO_ALT: n=159, dates=102, hit=0.692, fair=0.630, ask=0.672, ROI=-0.002 CI_date=[-0.1159, 0.1101] qBH=0.995
  - NHL V3_REL_YJ REL_HIGH: n=3387, dates=186, hit=0.500, fair=0.500, ask=0.533, ROI=-0.100 CI_date=[-0.1075, -0.0936] qBH=0.000
  - NHL V3_REL_YJ REL_LOW: n=8713, dates=186, hit=0.500, fair=0.500, ask=0.533, ROI=-0.094 CI_date=[-0.0989, -0.0896] qBH=0.000
  - NHL V3_REL_YJ MODEL_EDGE_5: n=651, dates=179, hit=0.536, fair=0.545, ask=0.581, ROI=-0.103 CI_date=[-0.1677, -0.0430] qBH=0.003
  - NHL V3_REL_YJ MODEL_EDGE_3: n=2219, dates=186, hit=0.547, fair=0.540, ask=0.576, ROI=-0.076 CI_date=[-0.1128, -0.0384] qBH=0.000
  - NHL V4_CREATIVE MAIN_ALL: n=11485, dates=186, hit=0.500, fair=0.500, ask=0.533, ROI=-0.095 CI_date=[-0.0985, -0.0903] qBH=0.000
  - NHL V4_CREATIVE ALT_ALL: n=615, dates=144, hit=0.498, fair=0.499, ask=0.532, ROI=-0.123 CI_date=[-0.1509, -0.0923] qBH=0.000
  - NHL V4_CREATIVE LOW_YES_ALT: n=147, dates=100, hit=0.633, fair=0.621, ask=0.663, ROI=-0.073 CI_date=[-0.1979, 0.0450] qBH=0.279
  - NHL V4_CREATIVE HIGH_NO_ALT: n=159, dates=102, hit=0.692, fair=0.630, ask=0.672, ROI=-0.002 CI_date=[-0.1053, 0.1036] qBH=0.995
  - NHL V4_CREATIVE REL_HIGH: n=3387, dates=186, hit=0.500, fair=0.500, ask=0.533, ROI=-0.100 CI_date=[-0.1075, -0.0934] qBH=0.000
  - NHL V4_CREATIVE REL_LOW: n=8713, dates=186, hit=0.500, fair=0.500, ask=0.533, ROI=-0.094 CI_date=[-0.0989, -0.0893] qBH=0.000
  - NHL V4_CREATIVE MODEL_EDGE_5: n=741, dates=185, hit=0.528, fair=0.536, ask=0.571, ROI=-0.109 CI_date=[-0.1608, -0.0528] qBH=0.000
  - NHL V4_CREATIVE MODEL_EDGE_3: n=2462, dates=186, hit=0.537, fair=0.531, ask=0.566, ROI=-0.079 CI_date=[-0.1151, -0.0422] qBH=0.000
  - NFL V3_REL_YJ MAIN_ALL: n=22218, dates=97, hit=0.500, fair=0.500, ask=0.532, ROI=-0.096 CI_date=[-0.0974, -0.0947] qBH=0.000
  - NFL V3_REL_YJ ALT_ALL: n=30982, dates=97, hit=0.490, fair=0.489, ask=0.522, ROI=-0.098 CI_date=[-0.1017, -0.0935] qBH=0.000
  - NFL V3_REL_YJ LOW_YES_ALT: n=6295, dates=97, hit=0.532, fair=0.525, ask=0.560, ROI=-0.083 CI_date=[-0.1098, -0.0541] qBH=0.000
  - NFL V3_REL_YJ HIGH_NO_ALT: n=8453, dates=97, hit=0.550, fair=0.520, ask=0.555, ROI=-0.043 CI_date=[-0.0702, -0.0162] qBH=0.004
  - NFL V3_REL_YJ REL_HIGH: n=19668, dates=97, hit=0.493, fair=0.494, ask=0.526, ROI=-0.100 CI_date=[-0.1025, -0.0970] qBH=0.000
  - NFL V3_REL_YJ REL_LOW: n=33532, dates=97, hit=0.494, fair=0.493, ask=0.526, ROI=-0.095 CI_date=[-0.0986, -0.0918] qBH=0.000
  - NFL V3_REL_YJ MODEL_EDGE_5: n=4338, dates=96, hit=0.510, fair=0.492, ask=0.524, ROI=-0.061 CI_date=[-0.1061, -0.0171] qBH=0.004
  - NFL V3_REL_YJ MODEL_EDGE_3: n=8989, dates=97, hit=0.512, fair=0.491, ask=0.523, ROI=-0.057 CI_date=[-0.0942, -0.0215] qBH=0.000
  - NFL V4_CREATIVE MAIN_ALL: n=22218, dates=97, hit=0.500, fair=0.500, ask=0.532, ROI=-0.096 CI_date=[-0.0973, -0.0947] qBH=0.000
  - NFL V4_CREATIVE ALT_ALL: n=30982, dates=97, hit=0.490, fair=0.489, ask=0.522, ROI=-0.098 CI_date=[-0.1014, -0.0939] qBH=0.000
  - NFL V4_CREATIVE LOW_YES_ALT: n=6295, dates=97, hit=0.532, fair=0.525, ask=0.560, ROI=-0.083 CI_date=[-0.1101, -0.0541] qBH=0.000
  - NFL V4_CREATIVE HIGH_NO_ALT: n=8453, dates=97, hit=0.550, fair=0.520, ask=0.555, ROI=-0.043 CI_date=[-0.0709, -0.0142] qBH=0.006
  - NFL V4_CREATIVE REL_HIGH: n=19668, dates=97, hit=0.493, fair=0.494, ask=0.526, ROI=-0.100 CI_date=[-0.1027, -0.0969] qBH=0.000
  - NFL V4_CREATIVE REL_LOW: n=33532, dates=97, hit=0.494, fair=0.493, ask=0.526, ROI=-0.095 CI_date=[-0.0986, -0.0919] qBH=0.000
  - NFL V4_CREATIVE MODEL_EDGE_5: n=5100, dates=97, hit=0.508, fair=0.492, ask=0.524, ROI=-0.065 CI_date=[-0.1075, -0.0215] qBH=0.007
  - NFL V4_CREATIVE MODEL_EDGE_3: n=10397, dates=97, hit=0.521, fair=0.492, ask=0.524, ROI=-0.042 CI_date=[-0.0734, -0.0084] qBH=0.015

## 5. NCAAB No-Price Expanding WF (Mechanism Only)
- Pseudo-lines `floor(prior_long_mean)+0.5`; baseline = train-fold base rate per market/side; no market price -> zero ROI/EDGE claims. cbb_mechanism_pass=True (requires F1-F4 all pass vs base rate and vs V0 raw with BH q<=0.05).

| fold | variant | market | scope | n | dates | dBrier | CI_date | dLogLoss | dBrier_vs_raw | qBH_date | qBH_vs_raw |
|---|---|---|---|---:|---:|---:|---|---:|---:|---:|---:|
| F3 | V4_CREATIVE | pts | ALL | 30,000 | 145 | -0.030240 | [-0.03318, -0.02724] | -0.063826 | -0.003604 | 0.000 | 0.000 |
| F3 | V3_REL_YJ | pts | ALL | 30,000 | 145 | -0.029953 | [-0.03292, -0.02692] | -0.063105 | -0.003317 | 0.000 | 0.000 |
| F3 | V2_YJ | pts | ALL | 30,000 | 145 | -0.029939 | [-0.03284, -0.02687] | -0.063064 | -0.003303 | 0.000 | 0.000 |
| F3 | V4_CREATIVE | tpm | ALL | 30,000 | 145 | -0.028423 | [-0.03101, -0.02590] | -0.064616 | -0.003498 | 0.000 | 0.000 |
| F3 | V3_REL_YJ | tpm | ALL | 30,000 | 145 | -0.027091 | [-0.02944, -0.02466] | -0.060346 | -0.002167 | 0.000 | 0.000 |
| F3 | V1_REL | pts | ALL | 30,000 | 145 | -0.026739 | [-0.02937, -0.02400] | -0.055456 | -0.000102 | 0.000 | 0.000 |
| F3 | V2_YJ | tpm | ALL | 30,000 | 145 | -0.026640 | [-0.02908, -0.02418] | -0.059214 | -0.001716 | 0.000 | 0.000 |
| F3 | V0_RAW | pts | ALL | 30,000 | 145 | -0.026636 | [-0.02923, -0.02388] | -0.055260 | 0.000000 | 0.000 | 1.000 |

## 6. F3 Dec-2026 Real Kalshi Asks (Zero-Refit)
- Full global F3 gate=True (25 ET dates, 31,540 Dec-2026 result legs); **f3_score_pass=False, f3_roi_pass=False**.

| sport | variant | scope | n | dates | dBrier_vs_mid | CI_date | CI_gid | dLogLoss_vs_mid | dBrier_vs_raw | qBH_date | qBH_vs_raw | qBH_global |
|---|---|---|---:|---:|---:|---|---|---:|---:|---:|---:|---:|
| NHL | V0_RAW | HIGH_NO_ALT | 275 | 14 | -0.000283 | [-0.00047, -0.00012] | [-0.00065, 0.00005] | -0.001902 | 0.000000 | 0.105 | 1.000 | 0.004 |
| NBA | V1_REL | LOW_YES_ALT | 2,922 | 17 | -0.000229 | [-0.00065, 0.00016] | [-0.00064, 0.00017] | -0.000657 | -0.000091 | 0.541 | 0.855 | 0.490 |
| POOLED_NBA_NHL | V1_REL | LOW_YES_ALT | 2,949 | 18 | -0.000206 | [-0.00063, 0.00019] | [-0.00060, 0.00018] | -0.000594 | -0.000074 | 0.608 | 0.914 | 0.556 |
| NBA | V4_CREATIVE | LOW_YES_ALT | 2,922 | 17 | -0.000200 | [-0.00059, 0.00020] | [-0.00054, 0.00014] | -0.000561 | -0.000062 | 0.618 | 1.000 | 0.594 |
| NBA | V2_YJ | LOW_YES_ALT | 2,922 | 17 | -0.000196 | [-0.00064, 0.00023] | [-0.00061, 0.00023] | -0.000366 | -0.000058 | 0.618 | 1.000 | 0.588 |
| POOLED_NBA_NHL | V4_CREATIVE | LOW_YES_ALT | 2,949 | 18 | -0.000194 | [-0.00060, 0.00023] | [-0.00052, 0.00015] | -0.000553 | -0.000062 | 0.618 | 1.000 | 0.594 |
| POOLED_NBA_NHL | V2_YJ | LOW_YES_ALT | 2,949 | 18 | -0.000193 | [-0.00060, 0.00024] | [-0.00061, 0.00025] | -0.000363 | -0.000061 | 0.618 | 1.000 | 0.594 |
| NBA | V3_REL_YJ | LOW_YES_ALT | 2,922 | 17 | -0.000191 | [-0.00062, 0.00025] | [-0.00061, 0.00024] | -0.000389 | -0.000053 | 0.627 | 1.000 | 0.614 |

- **Primary V3_REL_YJ vs Kalshi mid per sport/scope:**
  - NBA ALL: n=26,978 dates=17 dBrier=2.53e-04 CI_date=[0.00002, 0.00058] dLogLoss=1.08e-03 dBrier_vs_raw=1.90e-04 qBH=0.173
  - NBA MAIN: n=10,400 dates=17 dBrier=4.33e-04 CI_date=[0.00007, 0.00093] dLogLoss=1.36e-03 dBrier_vs_raw=2.21e-04 qBH=0.151
  - NBA ALT: n=16,578 dates=17 dBrier=1.41e-04 CI_date=[-0.00008, 0.00046] dLogLoss=8.96e-04 dBrier_vs_raw=1.72e-04 qBH=0.541
  - NBA LOW_YES_ALT: n=2,922 dates=17 dBrier=-1.91e-04 CI_date=[-0.00062, 0.00025] dLogLoss=-3.89e-04 dBrier_vs_raw=-5.34e-05 qBH=0.627
  - NBA HIGH_NO_ALT: n=5,311 dates=17 dBrier=3.07e-04 CI_date=[0.00001, 0.00074] dLogLoss=1.50e-03 dBrier_vs_raw=2.81e-04 qBH=0.177
  - NBA REL_HIGH: n=17,593 dates=17 dBrier=3.53e-04 CI_date=[0.00006, 0.00072] dLogLoss=1.35e-03 dBrier_vs_raw=2.22e-04 qBH=0.140
  - NBA REL_LOW: n=9,385 dates=17 dBrier=6.53e-05 CI_date=[-0.00037, 0.00057] dLogLoss=5.64e-04 dBrier_vs_raw=1.31e-04 qBH=0.809
  - NHL ALL: n=4,147 dates=14 dBrier=3.41e-04 CI_date=[-0.00071, 0.00144] dLogLoss=1.17e-03 dBrier_vs_raw=3.74e-04 qBH=0.706
  - NHL MAIN: n=3,543 dates=14 dBrier=2.56e-04 CI_date=[-0.00083, 0.00144] dLogLoss=5.11e-04 dBrier_vs_raw=2.62e-04 qBH=0.744
  - NHL ALT: n=604 dates=14 dBrier=8.39e-04 CI_date=[-0.00012, 0.00185] dLogLoss=5.07e-03 dBrier_vs_raw=1.03e-03 qBH=0.267
  - NHL LOW_YES_ALT: n=27 dates=11 dBrier=1.11e-03 CI_date=[-0.00278, 0.00431] dLogLoss=2.75e-03 dBrier_vs_raw=6.19e-04 qBH=0.706
  - NHL HIGH_NO_ALT: n=275 dates=14 dBrier=8.16e-04 CI_date=[-0.00026, 0.00198] dLogLoss=5.36e-03 dBrier_vs_raw=1.10e-03 qBH=0.417
  - NHL REL_HIGH: n=1,064 dates=14 dBrier=4.16e-04 CI_date=[-0.00117, 0.00201] dLogLoss=6.94e-04 dBrier_vs_raw=1.53e-04 qBH=0.740
  - NHL REL_LOW: n=3,083 dates=14 dBrier=3.15e-04 CI_date=[-0.00083, 0.00166] dLogLoss=1.34e-03 dBrier_vs_raw=4.50e-04 qBH=0.740
  - POOLED_NBA_NHL ALL: n=31,125 dates=18 dBrier=2.65e-04 CI_date=[0.00005, 0.00058] dLogLoss=1.09e-03 dBrier_vs_raw=2.15e-04 qBH=0.140
  - POOLED_NBA_NHL MAIN: n=13,943 dates=18 dBrier=3.88e-04 CI_date=[0.00002, 0.00087] dLogLoss=1.15e-03 dBrier_vs_raw=2.31e-04 qBH=0.173
  - POOLED_NBA_NHL ALT: n=17,182 dates=18 dBrier=1.65e-04 CI_date=[-0.00005, 0.00048] dLogLoss=1.04e-03 dBrier_vs_raw=2.02e-04 qBH=0.417
  - POOLED_NBA_NHL LOW_YES_ALT: n=2,949 dates=18 dBrier=-1.80e-04 CI_date=[-0.00061, 0.00022] dLogLoss=-3.60e-04 dBrier_vs_raw=-4.72e-05 qBH=0.636
  - POOLED_NBA_NHL HIGH_NO_ALT: n=5,586 dates=18 dBrier=3.32e-04 CI_date=[0.00005, 0.00075] dLogLoss=1.69e-03 dBrier_vs_raw=3.22e-04 qBH=0.140
  - POOLED_NBA_NHL REL_HIGH: n=18,657 dates=18 dBrier=3.57e-04 CI_date=[0.00007, 0.00075] dLogLoss=1.31e-03 dBrier_vs_raw=2.18e-04 qBH=0.140
  - POOLED_NBA_NHL REL_LOW: n=12,468 dates=18 dBrier=1.27e-04 CI_date=[-0.00028, 0.00062] dLogLoss=7.56e-04 dBrier_vs_raw=2.10e-04 qBH=0.706
- **F3 real-ask ROI cells (exact ceil taker fees, ask 20-85c, B=2000 date-clustered):**
  - NBA V1_REL ALL: n=12956, dates=17, hit=0.535, mid=0.537, ask=0.546, ROI=-0.071 CI_date=[-0.0834, -0.0581] qBH=0.000
  - NBA V1_REL MAIN: n=8651, dates=17, hit=0.518, mid=0.518, ask=0.527, ROI=-0.069 CI_date=[-0.0813, -0.0570] qBH=0.000
  - NBA V1_REL ALT: n=4305, dates=17, hit=0.568, mid=0.574, ask=0.583, ROI=-0.074 CI_date=[-0.0983, -0.0454] qBH=0.000
  - NBA V1_REL LOW_YES_ALT: n=1141, dates=17, hit=0.791, mid=0.787, ask=0.797, ROI=-0.027 CI_date=[-0.0484, -0.0061] qBH=0.012
  - NBA V1_REL HIGH_NO_ALT: n=1484, dates=17, hit=0.781, mid=0.794, ask=0.803, ROI=-0.046 CI_date=[-0.0806, -0.0177] qBH=0.000
  - NBA V1_REL REL_HIGH: n=8604, dates=17, hit=0.532, mid=0.535, ask=0.544, ROI=-0.070 CI_date=[-0.0810, -0.0581] qBH=0.000
  - NBA V1_REL REL_LOW: n=4352, dates=17, hit=0.540, mid=0.540, ask=0.549, ROI=-0.073 CI_date=[-0.0921, -0.0516] qBH=0.000
  - NBA V1_REL MODEL_EDGE_5: n=119, dates=17, hit=0.756, mid=0.754, ask=0.763, ROI=-0.036 CI_date=[-0.1281, 0.0745] qBH=0.564
  - NBA V1_REL MODEL_EDGE_3: n=583, dates=17, hit=0.772, mid=0.753, ask=0.762, ROI=-0.014 CI_date=[-0.0570, 0.0302] qBH=0.564
  - NBA V2_YJ ALL: n=12956, dates=17, hit=0.535, mid=0.537, ask=0.546, ROI=-0.071 CI_date=[-0.0841, -0.0586] qBH=0.000
  - NBA V2_YJ MAIN: n=8651, dates=17, hit=0.518, mid=0.518, ask=0.527, ROI=-0.069 CI_date=[-0.0810, -0.0576] qBH=0.000
  - NBA V2_YJ ALT: n=4305, dates=17, hit=0.568, mid=0.574, ask=0.583, ROI=-0.074 CI_date=[-0.0988, -0.0456] qBH=0.000
  - NBA V2_YJ LOW_YES_ALT: n=1141, dates=17, hit=0.791, mid=0.787, ask=0.797, ROI=-0.027 CI_date=[-0.0496, -0.0079] qBH=0.011
  - NBA V2_YJ HIGH_NO_ALT: n=1484, dates=17, hit=0.781, mid=0.794, ask=0.803, ROI=-0.046 CI_date=[-0.0827, -0.0182] qBH=0.005
  - NBA V2_YJ REL_HIGH: n=8604, dates=17, hit=0.532, mid=0.535, ask=0.544, ROI=-0.070 CI_date=[-0.0806, -0.0589] qBH=0.000
  - NBA V2_YJ REL_LOW: n=4352, dates=17, hit=0.540, mid=0.540, ask=0.549, ROI=-0.073 CI_date=[-0.0925, -0.0513] qBH=0.000
  - NBA V2_YJ MODEL_EDGE_5: n=125, dates=15, hit=0.648, mid=0.704, ask=0.713, ROI=-0.122 CI_date=[-0.2175, -0.0366] qBH=0.011
  - NBA V2_YJ MODEL_EDGE_3: n=1313, dates=17, hit=0.746, mid=0.736, ask=0.745, ROI=-0.023 CI_date=[-0.0567, 0.0042] qBH=0.129
  - NBA V3_REL_YJ ALL: n=12956, dates=17, hit=0.535, mid=0.537, ask=0.546, ROI=-0.071 CI_date=[-0.0841, -0.0573] qBH=0.000
  - NBA V3_REL_YJ MAIN: n=8651, dates=17, hit=0.518, mid=0.518, ask=0.527, ROI=-0.069 CI_date=[-0.0807, -0.0574] qBH=0.000
  - NBA V3_REL_YJ ALT: n=4305, dates=17, hit=0.568, mid=0.574, ask=0.583, ROI=-0.074 CI_date=[-0.0995, -0.0451] qBH=0.000
  - NBA V3_REL_YJ LOW_YES_ALT: n=1141, dates=17, hit=0.791, mid=0.787, ask=0.797, ROI=-0.027 CI_date=[-0.0496, -0.0064] qBH=0.014
  - NBA V3_REL_YJ HIGH_NO_ALT: n=1484, dates=17, hit=0.781, mid=0.794, ask=0.803, ROI=-0.046 CI_date=[-0.0821, -0.0179] qBH=0.005
  - NBA V3_REL_YJ REL_HIGH: n=8604, dates=17, hit=0.532, mid=0.535, ask=0.544, ROI=-0.070 CI_date=[-0.0808, -0.0579] qBH=0.000
  - NBA V3_REL_YJ REL_LOW: n=4352, dates=17, hit=0.540, mid=0.540, ask=0.549, ROI=-0.073 CI_date=[-0.0925, -0.0504] qBH=0.000
  - NBA V3_REL_YJ MODEL_EDGE_5: n=157, dates=16, hit=0.669, mid=0.701, ask=0.710, ROI=-0.093 CI_date=[-0.1817, -0.0178] qBH=0.023
  - NBA V3_REL_YJ MODEL_EDGE_3: n=1375, dates=17, hit=0.735, mid=0.729, ask=0.738, ROI=-0.042 CI_date=[-0.0733, -0.0171] qBH=0.000
  - NBA V4_CREATIVE ALL: n=12956, dates=17, hit=0.535, mid=0.537, ask=0.546, ROI=-0.071 CI_date=[-0.0835, -0.0576] qBH=0.000
  - NBA V4_CREATIVE MAIN: n=8651, dates=17, hit=0.518, mid=0.518, ask=0.527, ROI=-0.069 CI_date=[-0.0814, -0.0575] qBH=0.000
  - NBA V4_CREATIVE ALT: n=4305, dates=17, hit=0.568, mid=0.574, ask=0.583, ROI=-0.074 CI_date=[-0.0990, -0.0456] qBH=0.002
  - NBA V4_CREATIVE LOW_YES_ALT: n=1141, dates=17, hit=0.791, mid=0.787, ask=0.797, ROI=-0.027 CI_date=[-0.0484, -0.0074] qBH=0.019
  - NBA V4_CREATIVE HIGH_NO_ALT: n=1484, dates=17, hit=0.781, mid=0.794, ask=0.803, ROI=-0.046 CI_date=[-0.0820, -0.0179] qBH=0.000
  - NBA V4_CREATIVE REL_HIGH: n=8604, dates=17, hit=0.532, mid=0.535, ask=0.544, ROI=-0.070 CI_date=[-0.0811, -0.0582] qBH=0.000
  - NBA V4_CREATIVE REL_LOW: n=4352, dates=17, hit=0.540, mid=0.540, ask=0.549, ROI=-0.073 CI_date=[-0.0927, -0.0520] qBH=0.000
  - NBA V4_CREATIVE MODEL_EDGE_5: n=134, dates=15, hit=0.687, mid=0.702, ask=0.710, ROI=-0.061 CI_date=[-0.1884, 0.0556] qBH=0.353
  - NBA V4_CREATIVE MODEL_EDGE_3: n=1314, dates=17, hit=0.733, mid=0.728, ask=0.737, ROI=-0.039 CI_date=[-0.0783, -0.0068] qBH=0.025
  - NHL V1_REL ALL: n=1940, dates=14, hit=0.553, mid=0.547, ask=0.555, ROI=-0.066 CI_date=[-0.0966, -0.0312] qBH=0.000
  - NHL V1_REL MAIN: n=1863, dates=14, hit=0.553, mid=0.546, ask=0.555, ROI=-0.065 CI_date=[-0.0980, -0.0269] qBH=0.004
  - NHL V1_REL ALT: n=77, dates=11, hit=0.558, mid=0.557, ask=0.564, ROI=-0.081 CI_date=[-0.2237, 0.0733] qBH=0.344
  - NHL V1_REL REL_HIGH: n=536, dates=14, hit=0.554, mid=0.548, ask=0.558, ROI=-0.064 CI_date=[-0.1301, -0.0049] qBH=0.042
  - NHL V1_REL REL_LOW: n=1404, dates=14, hit=0.553, mid=0.546, ask=0.555, ROI=-0.066 CI_date=[-0.1015, -0.0184] qBH=0.011
  - NHL V2_YJ ALL: n=1940, dates=14, hit=0.553, mid=0.547, ask=0.555, ROI=-0.066 CI_date=[-0.0971, -0.0315] qBH=0.000
  - NHL V2_YJ MAIN: n=1863, dates=14, hit=0.553, mid=0.546, ask=0.555, ROI=-0.065 CI_date=[-0.0981, -0.0261] qBH=0.004
  - NHL V2_YJ ALT: n=77, dates=11, hit=0.558, mid=0.557, ask=0.564, ROI=-0.081 CI_date=[-0.2264, 0.0860] qBH=0.344
  - NHL V2_YJ REL_HIGH: n=536, dates=14, hit=0.554, mid=0.548, ask=0.558, ROI=-0.064 CI_date=[-0.1282, -0.0063] qBH=0.038
  - NHL V2_YJ REL_LOW: n=1404, dates=14, hit=0.553, mid=0.546, ask=0.555, ROI=-0.066 CI_date=[-0.1031, -0.0186] qBH=0.016
  - NHL V2_YJ MODEL_EDGE_3: n=484, dates=14, hit=0.758, mid=0.742, ask=0.751, ROI=-0.019 CI_date=[-0.0762, 0.0271] qBH=0.529
  - NHL V3_REL_YJ ALL: n=1940, dates=14, hit=0.553, mid=0.547, ask=0.555, ROI=-0.066 CI_date=[-0.0964, -0.0308] qBH=0.000
  - NHL V3_REL_YJ MAIN: n=1863, dates=14, hit=0.553, mid=0.546, ask=0.555, ROI=-0.065 CI_date=[-0.0979, -0.0269] qBH=0.000
  - NHL V3_REL_YJ ALT: n=77, dates=11, hit=0.558, mid=0.557, ask=0.564, ROI=-0.081 CI_date=[-0.2267, 0.0780] qBH=0.354
  - NHL V3_REL_YJ REL_HIGH: n=536, dates=14, hit=0.554, mid=0.548, ask=0.558, ROI=-0.064 CI_date=[-0.1277, -0.0065] qBH=0.047
  - NHL V3_REL_YJ REL_LOW: n=1404, dates=14, hit=0.553, mid=0.546, ask=0.555, ROI=-0.066 CI_date=[-0.1028, -0.0161] qBH=0.016
  - NHL V3_REL_YJ MODEL_EDGE_3: n=431, dates=14, hit=0.752, mid=0.736, ask=0.744, ROI=-0.023 CI_date=[-0.0789, 0.0196] qBH=0.365
  - NHL V4_CREATIVE ALL: n=1940, dates=14, hit=0.553, mid=0.547, ask=0.555, ROI=-0.066 CI_date=[-0.0975, -0.0307] qBH=0.000
  - NHL V4_CREATIVE MAIN: n=1863, dates=14, hit=0.553, mid=0.546, ask=0.555, ROI=-0.065 CI_date=[-0.0978, -0.0291] qBH=0.000
  - NHL V4_CREATIVE ALT: n=77, dates=11, hit=0.558, mid=0.557, ask=0.564, ROI=-0.081 CI_date=[-0.2205, 0.0822] qBH=0.354
  - NHL V4_CREATIVE REL_HIGH: n=536, dates=14, hit=0.554, mid=0.548, ask=0.558, ROI=-0.064 CI_date=[-0.1307, -0.0066] qBH=0.040
  - NHL V4_CREATIVE REL_LOW: n=1404, dates=14, hit=0.553, mid=0.546, ask=0.555, ROI=-0.066 CI_date=[-0.1043, -0.0189] qBH=0.008
  - NHL V4_CREATIVE MODEL_EDGE_3: n=483, dates=14, hit=0.774, mid=0.751, ask=0.759, ROI=-0.006 CI_date=[-0.0697, 0.0382] qBH=0.822
  - POOLED_NBA_NHL V1_REL ALL: n=14896, dates=18, hit=0.537, mid=0.538, ask=0.547, ROI=-0.070 CI_date=[-0.0833, -0.0572] qBH=0.000
  - POOLED_NBA_NHL V1_REL MAIN: n=10514, dates=18, hit=0.524, mid=0.523, ask=0.532, ROI=-0.068 CI_date=[-0.0809, -0.0553] qBH=0.000
  - POOLED_NBA_NHL V1_REL ALT: n=4382, dates=18, hit=0.568, mid=0.574, ask=0.583, ROI=-0.074 CI_date=[-0.0995, -0.0477] qBH=0.000
  - POOLED_NBA_NHL V1_REL LOW_YES_ALT: n=1167, dates=18, hit=0.792, mid=0.787, ask=0.796, ROI=-0.025 CI_date=[-0.0466, -0.0047] qBH=0.030
  - POOLED_NBA_NHL V1_REL HIGH_NO_ALT: n=1503, dates=18, hit=0.781, mid=0.794, ask=0.803, ROI=-0.046 CI_date=[-0.0814, -0.0193] qBH=0.002
  - POOLED_NBA_NHL V1_REL REL_HIGH: n=9140, dates=18, hit=0.533, mid=0.536, ask=0.545, ROI=-0.069 CI_date=[-0.0816, -0.0572] qBH=0.000
  - POOLED_NBA_NHL V1_REL REL_LOW: n=5756, dates=18, hit=0.543, mid=0.541, ask=0.550, ROI=-0.071 CI_date=[-0.0878, -0.0504] qBH=0.000
  - POOLED_NBA_NHL V1_REL MODEL_EDGE_5: n=119, dates=17, hit=0.756, mid=0.754, ask=0.763, ROI=-0.036 CI_date=[-0.1262, 0.0772] qBH=0.546
  - POOLED_NBA_NHL V1_REL MODEL_EDGE_3: n=609, dates=18, hit=0.747, mid=0.733, ask=0.742, ROI=-0.028 CI_date=[-0.0749, 0.0138] qBH=0.230
  - POOLED_NBA_NHL V2_YJ ALL: n=14896, dates=18, hit=0.537, mid=0.538, ask=0.547, ROI=-0.070 CI_date=[-0.0822, -0.0566] qBH=0.000
  - POOLED_NBA_NHL V2_YJ MAIN: n=10514, dates=18, hit=0.524, mid=0.523, ask=0.532, ROI=-0.068 CI_date=[-0.0804, -0.0545] qBH=0.000
  - POOLED_NBA_NHL V2_YJ ALT: n=4382, dates=18, hit=0.568, mid=0.574, ask=0.583, ROI=-0.074 CI_date=[-0.0997, -0.0454] qBH=0.000
  - POOLED_NBA_NHL V2_YJ LOW_YES_ALT: n=1167, dates=18, hit=0.792, mid=0.787, ask=0.796, ROI=-0.025 CI_date=[-0.0467, -0.0048] qBH=0.015
  - POOLED_NBA_NHL V2_YJ HIGH_NO_ALT: n=1503, dates=18, hit=0.781, mid=0.794, ask=0.803, ROI=-0.046 CI_date=[-0.0830, -0.0196] qBH=0.000
  - POOLED_NBA_NHL V2_YJ REL_HIGH: n=9140, dates=18, hit=0.533, mid=0.536, ask=0.545, ROI=-0.069 CI_date=[-0.0815, -0.0561] qBH=0.000
  - POOLED_NBA_NHL V2_YJ REL_LOW: n=5756, dates=18, hit=0.543, mid=0.541, ask=0.550, ROI=-0.071 CI_date=[-0.0875, -0.0510] qBH=0.000
  - POOLED_NBA_NHL V2_YJ MODEL_EDGE_5: n=153, dates=18, hit=0.641, mid=0.706, ask=0.715, ROI=-0.131 CI_date=[-0.2114, -0.0565] qBH=0.002
  - POOLED_NBA_NHL V2_YJ MODEL_EDGE_3: n=1797, dates=18, hit=0.750, mid=0.738, ask=0.747, ROI=-0.022 CI_date=[-0.0502, 0.0015] qBH=0.080
  - POOLED_NBA_NHL V3_REL_YJ ALL: n=14896, dates=18, hit=0.537, mid=0.538, ask=0.547, ROI=-0.070 CI_date=[-0.0831, -0.0566] qBH=0.000
  - POOLED_NBA_NHL V3_REL_YJ MAIN: n=10514, dates=18, hit=0.524, mid=0.523, ask=0.532, ROI=-0.068 CI_date=[-0.0816, -0.0559] qBH=0.000
  - POOLED_NBA_NHL V3_REL_YJ ALT: n=4382, dates=18, hit=0.568, mid=0.574, ask=0.583, ROI=-0.074 CI_date=[-0.0977, -0.0469] qBH=0.000
  - POOLED_NBA_NHL V3_REL_YJ LOW_YES_ALT: n=1167, dates=18, hit=0.792, mid=0.787, ask=0.796, ROI=-0.025 CI_date=[-0.0478, -0.0045] qBH=0.024
  - POOLED_NBA_NHL V3_REL_YJ HIGH_NO_ALT: n=1503, dates=18, hit=0.781, mid=0.794, ask=0.803, ROI=-0.046 CI_date=[-0.0812, -0.0182] qBH=0.000
  - POOLED_NBA_NHL V3_REL_YJ REL_HIGH: n=9140, dates=18, hit=0.533, mid=0.536, ask=0.545, ROI=-0.069 CI_date=[-0.0823, -0.0567] qBH=0.000
  - POOLED_NBA_NHL V3_REL_YJ REL_LOW: n=5756, dates=18, hit=0.543, mid=0.541, ask=0.550, ROI=-0.071 CI_date=[-0.0880, -0.0509] qBH=0.000
  - POOLED_NBA_NHL V3_REL_YJ MODEL_EDGE_5: n=185, dates=17, hit=0.676, mid=0.702, ask=0.710, ROI=-0.083 CI_date=[-0.1683, -0.0093] qBH=0.033
  - POOLED_NBA_NHL V3_REL_YJ MODEL_EDGE_3: n=1806, dates=18, hit=0.739, mid=0.731, ask=0.740, ROI=-0.037 CI_date=[-0.0638, -0.0176] qBH=0.000
  - POOLED_NBA_NHL V4_CREATIVE ALL: n=14896, dates=18, hit=0.537, mid=0.538, ask=0.547, ROI=-0.070 CI_date=[-0.0825, -0.0576] qBH=0.000
  - POOLED_NBA_NHL V4_CREATIVE MAIN: n=10514, dates=18, hit=0.524, mid=0.523, ask=0.532, ROI=-0.068 CI_date=[-0.0808, -0.0553] qBH=0.000
  - POOLED_NBA_NHL V4_CREATIVE ALT: n=4382, dates=18, hit=0.568, mid=0.574, ask=0.583, ROI=-0.074 CI_date=[-0.0985, -0.0455] qBH=0.000
  - POOLED_NBA_NHL V4_CREATIVE LOW_YES_ALT: n=1167, dates=18, hit=0.792, mid=0.787, ask=0.796, ROI=-0.025 CI_date=[-0.0464, -0.0040] qBH=0.029
  - POOLED_NBA_NHL V4_CREATIVE HIGH_NO_ALT: n=1503, dates=18, hit=0.781, mid=0.794, ask=0.803, ROI=-0.046 CI_date=[-0.0828, -0.0183] qBH=0.000
  - POOLED_NBA_NHL V4_CREATIVE REL_HIGH: n=9140, dates=18, hit=0.533, mid=0.536, ask=0.545, ROI=-0.069 CI_date=[-0.0815, -0.0569] qBH=0.000
  - POOLED_NBA_NHL V4_CREATIVE REL_LOW: n=5756, dates=18, hit=0.543, mid=0.541, ask=0.550, ROI=-0.071 CI_date=[-0.0878, -0.0511] qBH=0.000
  - POOLED_NBA_NHL V4_CREATIVE MODEL_EDGE_5: n=172, dates=17, hit=0.692, mid=0.705, ask=0.714, ROI=-0.058 CI_date=[-0.1665, 0.0485] qBH=0.314
  - POOLED_NBA_NHL V4_CREATIVE MODEL_EDGE_3: n=1797, dates=18, hit=0.744, mid=0.734, ask=0.743, ROI=-0.030 CI_date=[-0.0590, -0.0076] qBH=0.010

## 7. Gates, Verdict & Strongest Counterargument
- Gates: hist_score_pass=False, ncaab_mechanism_pass=True, f3_score_pass=False, f3_roi_pass=False, f3_15_et_date_gate=True, f3_full_coverage_gate=True.
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Fail-closed rule: any gate fail or CI crossing 0 yields NO EDGE.
- Counterargument evidence: V3/V4 vs V0 raw paired cells are in the tables; permuted REL/YJ placebo cells show no comparable gain; BH/Holm (family + global) corrections are applied across all formal cells; NCAAB no-price check is reported separately and cannot promote; tests use real-vig/real Kalshi prices with exact fees and market-anchored offset.

## 8. Verification & Limitations
- Frozen evaluator: ran=True, rc=0, n=31125, brier_model=0.135627, brier_market=0.135492, brier_skill_vs_market=-0.001000; blind_recompute={'rc': 0, 'result': 'REPRO_OK_NO_EDGE'}.
- Per-(player,season) split-half reliability is estimated from strictly prior-season played games and EB-shrunk toward causal pooled odd/even reliability; within-season reliability updates are not used.
- Yeo-Johnson lambda is fitted on strictly prior-season panels (first season uses its own panel); online EB/Kalman and EWM ratings use only prior played games.
- NCAAB player_box has no local player-prop prices (no NCAAB player props in odds_hist/fs_parlay_legs/F3 quote_time_log); NCAAB is a pseudo-line no-price mechanism check and cannot certify ROI/EDGE.
- NBA historical alt rungs are synthetic normal translations and are excluded from all ROI/EDGE claims; NHL/NFL historical alt rungs use real-vig book_contract asks/fairs gated separately.
- Historical Kalshi mid unavailable locally; F1/F2 dual-baseline uses B1_market_close (NBA consensus_main nv_over; NHL/NFL book_contract fair), F3 uses real Kalshi mid/asks.
- NFL F3 quote_time_log contains no player-prop markets; NHL F3 only points series (no SOG) and per-sport settled ET dates may be below 15 (pooled NBA+NHL reported).
- Taker-only analysis: no maker-priced ROI/EDGE claim -> maker_fill_simulator not invoked.

## 9. Artifacts
- Script: `research/freebuff_runs/fbq727_scribd_c1_split_half_reliability_eb_shrinkage_yeo_johnson_player_ratings.py`
- Metrics JSON: `research/freebuff_runs/fbq727_scribd_c1_split_half_reliability_eb_shrinkage_yeo_johnson_player_ratings.json`
- Report: `research/freebuff_runs/fbq727_scribd_c1_split_half_reliability_eb_shrinkage_yeo_johnson_player_ratings.md`
- Per-row OOS preds: deleted per disk hygiene (non-EDGE); regenerated on request by script (non-EDGE disk hygiene; script regenerates on request).
- Multiplicity: {'total_formal_score_cells': 645, 'total_roi_cells': 145, 'hist_cells': 384, 'ncaab_cells': 156, 'f3_score_cells': 105, 'hist_roi_cells': 42, 'f3_roi_cells': 103}
