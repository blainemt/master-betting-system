# FBQ-317 — Exact Crossover Bankroll & Two-Phase Escape Architecture ($10->$100->$1M) under $1 Integer Stakes

**Verdict: EDGE** — EDGE=True (2472 cells), strict clustered EDGE=True (2472 cells), DEPLOYABLE_FIX=True (694 cells).

## Design summary
- Bankrolls B0 [10.0, 15.0, 20.0, 30.0, 40.0, 60.0, 80.0, 100.0], caps [50.0, 250.0, 1000.0], fees taker+maker, N=5000 paired date-resampled paths, horizons [365, 730]d.
- Streams: parametric e in {0,1,2,3,5}pp on market fair + EMP296_NFL / EMP299_SHOOT (banded train lift) / EMPHC80 (fair 0.80-0.90; NHL-only >=0.80 legs near-absent in test folds, see fold_meta).
- Policies: P1 flat $1 singles; P2 rollover N=3/4/5 (+25% profit-lock); P3 shooting-NO $1 clusters; P4 $1 10-50x staggered + SLQ-017 hedge (cash>=5); P5 P2_roll4->0.50x Kelly at <redacted>/<redacted>/$75/$100; REF_A025/A050 pure Phase-2 Kelly. $1-integer minimum friction in Kelly (forced $1 when f>0).
- Folds F1 (2023-24->2024-25) / F2 (2023-24+2024-25->2025-26), Nov 28-29 excluded, zero gid overlap=True; paths resample test dates (paired), leg outcomes Gaussian-copula with train rho_date (F1=0.0283, F2=0.0000); P3 joint via train rho_game/EMP299 lift.

## Fold summary
| Fold | Test dates | Test legs | Distinct gids | rho_date | rho_game | NHL fair>=0.80 legs | Brier iso | Brier fair |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | 198 | 291562 | 6408 | 0.0283 | 0.1690 | 6 | 0.19537 | 0.19536 |
| F2 | 196 | 283594 | 6360 | 0.0000 | 0.1684 | 0 | 0.19648 | 0.19647 |

## Exact crossover bankroll B_crit (taker, cap $250, max horizon)

Smallest swept B0 meeting criterion in BOTH folds (null = not reached within $10..$100).
| Stream | REF_A050 growth>0+CI+BH | REF_A050 growth>0 (point) | REF_A050 P(escape$100)>=0.5 | REF_A025 growth>0 (point) |
|---|---|---|---|---|
| e0.00 | None | None | 100.0 | None |
| e0.01 | None | None | 100.0 | None |
| e0.02 | 60.0 | 60.0 | 60.0 | 60.0 |
| e0.03 | 20.0 | 20.0 | 20.0 | 30.0 |
| e0.05 | 40.0 | 40.0 | 20.0 | 60.0 |
| EMP296_NFL | None | None | 100.0 | None |
| EMP299_SHOOT | 40.0 | 40.0 | 80.0 | 60.0 |
| EMPHC80 | None | None | 100.0 | None |

## Headline cells (taker, cap $250, max horizon): B0=$10 vs $100

| Fold | Stream | Variant | B0 | Mean logW (95% CI) | P(ruin) | P(esc$100) | P($10k) | P($100k) | P($1M) | q_abs | q_dom vs REF050 |
|---|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | e0.02 | P1_flat1 | $10 | -10.4932 [-10.7177,-10.3005] | 0.675 | 0.006 | 0.0000 | 0.0000 | 0.0000 | 0 | 7.14e-76 |
| F1 | e0.02 | P1_flat1 | $100 | +0.0174 [+0.0094,+0.0252] | 0.000 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 1.2e-05 | 0 |
| F1 | e0.02 | P2_roll4 | $10 | -0.5396 [-0.6229,-0.4532] | 0.034 | 0.000 | 0.0000 | 0.0000 | 0.0000 | 9.72e-35 | 0 |
| F1 | e0.02 | P2_roll4 | $100 | +0.0399 [+0.0377,+0.0421] | 0.000 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 6.98e-224 | 0 |
| F1 | e0.02 | P3_shootNO | $10 | -12.5016 [-12.6949,-12.2921] | 0.796 | 0.036 | 0.0000 | 0.0000 | 0.0000 | 0 | 4.49e-151 |
| F1 | e0.02 | P3_shootNO | $100 | -0.2314 [-0.2898,-0.1749] | 0.012 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 4.08e-15 | 3.7e-92 |
| F1 | e0.02 | P4_stagHedge | $10 | -12.9288 [-13.1079,-12.7345] | 0.820 | 0.046 | 0.0000 | 0.0000 | 0.0000 | 0 | 1.69e-253 |
| F1 | e0.02 | P4_stagHedge | $100 | -0.3080 [-0.3732,-0.2485] | 0.016 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 2.4e-20 | 1.35e-98 |
| F1 | e0.02 | P5_sw50 | $10 | -0.5396 [-0.6229,-0.4532] | 0.034 | 0.000 | 0.0000 | 0.0000 | 0.0000 | 9.72e-35 | 0 |
| F1 | e0.02 | P5_sw50 | $100 | +0.3868 [+0.3745,+0.4007] | 0.000 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0.777 |
| F1 | e0.02 | REF_A050 | $10 | -8.3537 [-8.5758,-8.1299] | 0.556 | 0.019 | 0.0000 | 0.0000 | 0.0000 | 0 | NA |
| F1 | e0.02 | REF_A050 | $100 | +0.3853 [+0.3705,+0.3996] | 0.000 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 0 | NA |
| F1 | e0.05 | P1_flat1 | $10 | -8.2023 [-8.4640,-7.9340] | 0.564 | 0.190 | 0.0000 | 0.0000 | 0.0000 | 0 | 7.72e-06 |
| F1 | e0.05 | P1_flat1 | $100 | +0.3728 [+0.3602,+0.3841] | 0.000 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |
| F1 | e0.05 | P2_roll4 | $10 | +1.0600 [+1.0350,+1.0839] | 0.002 | 0.000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |
| F1 | e0.05 | P2_roll4 | $100 | +0.1980 [+0.1959,+0.2000] | 0.000 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |
| F1 | e0.05 | P3_shootNO | $10 | -5.3904 [-5.6510,-5.1134] | 0.421 | 0.446 | 0.0000 | 0.0000 | 0.0000 | 0 | 3.61e-28 |
| F1 | e0.05 | P3_shootNO | $100 | +0.6501 [+0.6428,+0.6573] | 0.000 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |
| F1 | e0.05 | P4_stagHedge | $10 | -11.2520 [-11.4862,-11.0312] | 0.746 | 0.254 | 0.0000 | 0.0000 | 0.0000 | 0 | 2.33e-127 |
| F1 | e0.05 | P4_stagHedge | $100 | +0.4357 [+0.3453,+0.5222] | 0.027 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 3.56e-22 | 0 |
| F1 | e0.05 | P5_sw50 | $10 | +1.0614 [+1.0364,+1.0852] | 0.002 | 0.001 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |
| F1 | e0.05 | P5_sw50 | $100 | +2.3013 [+2.2637,+2.3387] | 0.000 | 1.000 | 0.0624 | 0.0000 | 0.0000 | 0 | 0.0362 |
| F1 | e0.05 | REF_A050 | $10 | -7.5079 [-7.7590,-7.2166] | 0.561 | 0.411 | 0.0028 | 0.0000 | 0.0000 | 0 | NA |
| F1 | e0.05 | REF_A050 | $100 | +2.3306 [+2.2834,+2.3771] | 0.002 | 1.000 | 0.0626 | 0.0000 | 0.0000 | 0 | NA |
| F1 | EMP299_SHOOT | P1_flat1 | $10 | -10.1878 [-10.4073,-9.9429] | 0.653 | 0.000 | 0.0000 | 0.0000 | 0.0000 | 0 | 4.24e-55 |
| F1 | EMP299_SHOOT | P1_flat1 | $100 | -0.0007 [-0.0073,+0.0060] | 0.000 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 0.991 | 0 |
| F1 | EMP299_SHOOT | P2_roll4 | $10 | -2.5706 [-2.6942,-2.4543] | 0.097 | 0.000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |
| F1 | EMP299_SHOOT | P2_roll4 | $100 | -0.0865 [-0.0894,-0.0839] | 0.000 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |
| F1 | EMP299_SHOOT | P3_shootNO | $10 | -0.2713 [-0.4696,-0.0628] | 0.170 | 0.824 | 0.0000 | 0.0000 | 0.0000 | 0.00904 | 0 |
| F1 | EMP299_SHOOT | P3_shootNO | $100 | +1.0398 [+1.0350,+1.0447] | 0.000 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0.0103 |
| F1 | EMP299_SHOOT | P4_stagHedge | $10 | -14.9058 [-15.0245,-14.7700] | 0.934 | 0.066 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |
| F1 | EMP299_SHOOT | P4_stagHedge | $100 | -5.4728 [-5.7077,-5.2372] | 0.300 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |
| F1 | EMP299_SHOOT | P5_sw50 | $10 | -2.5706 [-2.6942,-2.4543] | 0.097 | 0.000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |
| F1 | EMP299_SHOOT | P5_sw50 | $100 | +1.0005 [+0.9849,+1.0163] | 0.000 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0.0555 |
| F1 | EMP299_SHOOT | REF_A050 | $10 | -8.0941 [-8.3351,-7.8348] | 0.553 | 0.143 | 0.0000 | 0.0000 | 0.0000 | 0 | NA |
| F1 | EMP299_SHOOT | REF_A050 | $100 | +1.0134 [+0.9919,+1.0306] | 0.001 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 0 | NA |
| F2 | e0.02 | P1_flat1 | $10 | -7.6269 [-7.8721,-7.3989] | 0.492 | 0.000 | 0.0000 | 0.0000 | 0.0000 | 0 | 1.06e-173 |
| F2 | e0.02 | P1_flat1 | $100 | +0.0040 [+0.0001,+0.0082] | 0.000 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 0.0682 | 0 |
| F2 | e0.02 | P2_roll4 | $10 | -0.5887 [-0.6860,-0.5054] | 0.038 | 0.000 | 0.0000 | 0.0000 | 0.0000 | 5.6e-38 | 4.1e-212 |
| F2 | e0.02 | P2_roll4 | $100 | +0.0387 [+0.0364,+0.0411] | 0.000 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 1.42e-209 | 0 |
| F2 | e0.02 | P3_shootNO | $10 | -12.6722 [-12.8701,-12.4660] | 0.805 | 0.031 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |
| F2 | e0.02 | P3_shootNO | $100 | -0.3396 [-0.4074,-0.2759] | 0.016 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 4.52e-24 | 2.59e-103 |
| F2 | e0.02 | P4_stagHedge | $10 | -11.7238 [-11.9216,-11.5062] | 0.744 | 0.004 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |
| F2 | e0.02 | P4_stagHedge | $100 | -0.0470 [-0.0564,-0.0383] | 0.000 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 1.03e-21 | 0 |
| F2 | e0.02 | P5_sw50 | $10 | -0.5887 [-0.6860,-0.5054] | 0.038 | 0.000 | 0.0000 | 0.0000 | 0.0000 | 5.6e-38 | 4.1e-212 |
| F2 | e0.02 | P5_sw50 | $100 | +0.3957 [+0.3829,+0.4086] | 0.000 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0.0137 |
| F2 | e0.02 | REF_A050 | $10 | -4.0148 [-4.2423,-3.8005] | 0.294 | 0.002 | 0.0000 | 0.0000 | 0.0000 | 1.54e-287 | NA |
| F2 | e0.02 | REF_A050 | $100 | +0.3966 [+0.3840,+0.4095] | 0.000 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 0 | NA |
| F2 | e0.05 | P1_flat1 | $10 | -10.1220 [-10.3575,-9.8794] | 0.668 | 0.136 | 0.0000 | 0.0000 | 0.0000 | 0 | 0.000107 |
| F2 | e0.05 | P1_flat1 | $100 | +0.2021 [+0.1695,+0.2300] | 0.003 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 7.88e-37 | 0 |
| F2 | e0.05 | P2_roll4 | $10 | +1.1463 [+1.1262,+1.1643] | 0.001 | 0.000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |
| F2 | e0.05 | P2_roll4 | $100 | +0.2117 [+0.2098,+0.2136] | 0.000 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |
| F2 | e0.05 | P3_shootNO | $10 | -5.5276 [-5.7798,-5.2779] | 0.427 | 0.421 | 0.0000 | 0.0000 | 0.0000 | 0 | 7.62e-106 |
| F2 | e0.05 | P3_shootNO | $100 | +0.6116 [+0.6041,+0.6187] | 0.000 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |
| F2 | e0.05 | P4_stagHedge | $10 | -13.5253 [-13.7068,-13.3357] | 0.863 | 0.146 | 0.0000 | 0.0000 | 0.0000 | 0 | 3.9e-177 |
| F2 | e0.05 | P4_stagHedge | $100 | -2.1837 [-2.3778,-2.0015] | 0.147 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 5.56e-115 | 0 |
| F2 | e0.05 | P5_sw50 | $10 | +1.1489 [+1.1289,+1.1677] | 0.001 | 0.002 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |
| F2 | e0.05 | P5_sw50 | $100 | +2.0265 [+1.9921,+2.0593] | 0.000 | 1.000 | 0.0222 | 0.0000 | 0.0000 | 0 | 0.365 |
| F2 | e0.05 | REF_A050 | $10 | -9.5351 [-9.7787,-9.2827] | 0.662 | 0.320 | 0.0008 | 0.0000 | 0.0000 | 0 | NA |
| F2 | e0.05 | REF_A050 | $100 | +2.0116 [+1.9664,+2.0537] | 0.003 | 1.000 | 0.0226 | 0.0000 | 0.0000 | 0 | NA |
| F2 | EMP299_SHOOT | P1_flat1 | $10 | -10.7452 [-10.9424,-10.5476] | 0.672 | 0.000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |
| F2 | EMP299_SHOOT | P1_flat1 | $100 | -0.0879 [-0.0919,-0.0837] | 0.000 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |
| F2 | EMP299_SHOOT | P2_roll4 | $10 | -2.5496 [-2.6749,-2.4190] | 0.101 | 0.000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |
| F2 | EMP299_SHOOT | P2_roll4 | $100 | -0.0773 [-0.0798,-0.0747] | 0.000 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |
| F2 | EMP299_SHOOT | P3_shootNO | $10 | +1.6213 [+1.4719,+1.7672] | 0.083 | 0.917 | 0.0000 | 0.0000 | 0.0000 | 4.8e-102 | 4.69e-74 |
| F2 | EMP299_SHOOT | P3_shootNO | $100 | +1.2267 [+1.2226,+1.2301] | 0.000 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |
| F2 | EMP299_SHOOT | P4_stagHedge | $10 | -15.7166 [-15.7881,-15.6404] | 0.977 | 0.003 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |
| F2 | EMP299_SHOOT | P4_stagHedge | $100 | -4.8553 [-5.0662,-4.6474] | 0.236 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |
| F2 | EMP299_SHOOT | P5_sw50 | $10 | -2.5496 [-2.6749,-2.4190] | 0.101 | 0.000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0 |
| F2 | EMP299_SHOOT | P5_sw50 | $100 | +0.2657 [+0.2586,+0.2734] | 0.000 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0.000142 |
| F2 | EMP299_SHOOT | REF_A050 | $10 | +0.2434 [+0.2373,+0.2501] | 0.000 | 0.000 | 0.0000 | 0.0000 | 0.0000 | 0 | NA |
| F2 | EMP299_SHOOT | REF_A050 | $100 | +0.2676 [+0.2608,+0.2750] | 0.000 | 1.000 | 0.0000 | 0.0000 | 0.0000 | 0 | NA |

## B0 sweep for REF_A050 (taker, cap $250, max horizon, F1/F2 mean log growth)

| Stream | B0=$10 | B0=$15 | B0=$20 | B0=$30 | B0=$40 | B0=$60 | B0=$80 | B0=$100 |
|---|---|---|---|---|---|---|---|---|
| e0.00 | +0.00/+0.00 | +0.00/+0.00 | +0.00/+0.00 | +0.00/+0.00 | +0.00/+0.00 | +0.00/+0.00 | +0.00/+0.00 | +0.00/+0.00 |
| e0.01 | +0.00/+0.00 | +0.00/+0.00 | +0.00/+0.00 | +0.00/+0.00 | +0.00/+0.00 | +0.00/+0.00 | +0.00/+0.00 | +0.00/+0.00 |
| e0.02 | -8.35/-4.01 | -5.88/-1.73 | -3.87/-0.56 | -1.24/+0.19 | -0.24/+0.30 | +0.30/+0.36 | +0.37/+0.38 | +0.39/+0.40 |
| e0.03 | -3.78/-0.44 | -1.10/+0.82 | +0.42/+1.29 | +1.31/+1.52 | +1.56/+1.60 | +1.67/+1.65 | +1.70/+1.68 | +1.71/+1.69 |
| e0.05 | -7.51/-9.54 | -4.80/-7.17 | -2.78/-5.16 | -0.03/-1.76 | +1.34/+0.27 | +2.10/+1.59 | +2.27/+1.92 | +2.33/+2.01 |
| EMP296_NFL | -10.53/+0.00 | -8.34/+0.00 | -6.27/+0.00 | -3.36/+0.00 | -1.52/+0.00 | -0.19/+0.00 | -0.01/+0.00 | +0.00/+0.00 |
| EMP299_SHOOT | -8.09/+0.24 | -5.26/+0.25 | -3.23/+0.26 | -0.63/+0.26 | +0.41/+0.26 | +0.93/+0.27 | +1.00/+0.27 | +1.01/+0.27 |
| EMPHC80 | +0.00/+0.00 | +0.00/+0.00 | +0.00/+0.00 | +0.00/+0.00 | +0.00/+0.00 | +0.00/+0.00 | +0.00/+0.00 | +0.00/+0.00 |

## Multiplicity & gates
- Absolute family: 18432 tests; BH<=0.05 15422; Holm<=0.05 15118.
- Dominance vs REF_A050 family: 16896 tests; BH<=0.05 14303; Holm<=0.05 13773.
- EDGE cells 2472; strict clustered 2472; DEPLOYABLE FIX 694; verdict **EDGE**.

## F3 Dec-2026 zero-refit real-ask sanity check
```json
{
  "status": "ok",
  "season": "2026-27-Dec",
  "n_rows": 20437,
  "n_dates": 16,
  "date_range": [
    "2026-12-01",
    "2026-12-16"
  ],
  "n_gids": 644,
  "mean_fair": 0.7599319815635681,
  "mean_ask": 0.7599319815635681,
  "mean_p_hat_zero_refit": 0.7574408650398254,
  "hit_rate": 0.753192738660273,
  "brier_p_hat": 0.16349557042121887,
  "brier_fair": 0.1634030044078827,
  "mean_net_roi_taker_at_e0_fair": -0.022360012355742767,
  "mean_net_roi_maker_at_e0_fair": -0.013731777296446434,
  "mean_break_even_prob_edge_taker_fair": 0.015681362235161728,
  "nhl80c_forward": {
    "n": 329,
    "hit_rate": 0.8844984802431611,
    "mean_fair": 0.878936231136322
  },
  "note": "Zero-refit F2 (2023-24+2024-25) isotonic on Dec-2026 real-ask forward legs; descriptive sanity only."
}
```

## Interpretation
- Parametric streams are scenarios (p_true shifted by e); empirical streams use train-only isotonic recalibration (walk-forward), so their edge is whatever survives on test-fold prices — near-zero marginal edge is the expected honest result on proxy consensus prices, while EMP299_P3 carries the banded train-only shooting lift.
- B_crit is read off the REF_A050 sweep (growth-significant definition primary; point/escape definitions alongside). Phase-1 policies are forced-action $1 escape attempts; Phase-2 Kelly is EV-gated but subject to the $1-integer minimum friction.
- Date-resampled paths repeat the test-fold calendar distribution; 730d paths are horizon stress paths, not new seasons. Leg outcomes use a Gaussian copula with train rho_date; P3 joint outcomes use train rho_game (parametric) or banded lift (EMP299).

## Limitations
- Daily pools are capped (U=16 slots; <=4 Kelly legs/day) preserving price/opportunity distribution, not every daily leg. P3 bundles restricted to NBA same-player NO pts+tpm[+reb/ast] at main lines only (alt_dist=0, train/test consistent; alt-line NO legs would be near-certain and non-comparable to the train lift bundles). P4 hedge uses pre-trade p of final leg (staggered-tip approximation).
- EMPHC80 pools all sports with fair in [0.80,0.90] because NHL-only fair>=0.80 test legs are near-absent (see fold_meta); NHL-80c is reported as coverage + F3 forward hit check, not as a standalone F1/F2 stream.
- Ticket ROI clustered CIs are stream-conditional expected ROI (p_true/cost-1) over selected tradable tickets, clustered by date and gid; they gate the strict EDGE variant only.
- No SQLite opened; only derived parquet inputs read. No bets/APIs/secrets/git push.
- Artifacts: `fbq317_exact_crossover_bankroll_two_phase_10_to_1m_escape_plan.py/.json/.md`.
