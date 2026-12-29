# FBQ-389 — Bimodal Survival/Hazard Minutes Mixture & Skellam/Normal Margin-Coupled ZINB vs Unimodal Gaussian M_rem (FBQ-361 Extension)

**Verdict: NO EDGE** — EDGE=False (executable=False, no real live ask panel), DEPLOYABLE_FIX=False (best_model=None, passing_models=[]). Primary BH+Holm over 144 pre-registered tests; full family 768 tests (384 score + 384 counterfactual ROI cells).

## 1. Empirical bimodality check of remaining minutes (M_rem)

M_rem = full_minutes - q1_minutes on open panel rows (need>=1), Nov 28-29 excluded. Two-component 1D GMM BIC vs one-component GMM (negative delta BIC = 2-component preferred).

| Slice | n | mean | sd | skewness | excess kurtosis | P(M_rem<16) | P(<12) | delta BIC (2 vs 1 comp) | 2-comp means |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| All rows | 54,321 | 20.05 | 6.60 | -0.323 | -0.170 | 0.272 | 0.120 | -1608.0 | 16.5, 24.6 |
| Starters | 35,581 | 22.18 | 5.94 | -0.590 | +0.629 | 0.150 | 0.055 | -2022.6 | 19.6, 24.9 |
| Bench | 18,740 | 16.02 | 5.88 | +0.019 | -0.001 | 0.505 | 0.243 | +30.6 | 13.9, 18.3 |
| Q1 margin>=12 | 10,526 | 19.35 | 6.51 | -0.208 | -0.108 | 0.305 | 0.129 | -66.5 | 16.2, 23.2 |
| Q1 margin>=15 | 5,541 | 19.01 | 6.51 | -0.116 | -0.045 | 0.321 | 0.139 | +12.1 | 16.0, 22.1 |
| Q1 margin<=6 | 28,960 | 20.33 | 6.65 | -0.352 | -0.146 | 0.261 | 0.117 | -1032.0 | 16.5, 24.7 |
| Starters, margin>=12 | 6,896 | 21.22 | 6.08 | -0.384 | +0.326 | 0.193 | 0.065 | -118.0 | 18.7, 23.6 |
| Starters, margin<=6 | 19,015 | 22.50 | 5.92 | -0.648 | +0.817 | 0.137 | 0.055 | -1364.2 | 19.9, 24.9 |

Reading: pooled M_rem is only mildly negatively skewed (skew -0.323, excess kurtosis -0.170, P(M_rem<16)=0.272); the 2-component GMM improves BIC pooled (delta BIC -1608.0) largely by fitting left skew, not a deep cliff. In Q1 blowout15 games the evidence is weaker (skew -0.116, excess kurtosis -0.045, P(M_rem<16)=0.321, delta BIC +12.1 favours 1 component). Close-game rows are also negatively skewed (skew -0.352, P(M_rem<16)=0.261). Starter slices show stronger negative skew (starters skew -0.590, excess kurtosis +0.629). Thus the data support a left tail and mild two-component structure, but not a strong blowout-specific bimodal cliff.

## 2. Data audit

- Panel: `fs_nba_base.parquet` merged with `data/nba_1q/player_q1.pkl` at end-of-Q1 checkpoint; open rows 54,321 (closed need<=0 excluded 1,752); Nov 28-29 rows excluded 615; games 1284, dates 472; stats {'assists': 16914, 'points': 18829, 'rebounds': 18578}; OT games 181 (0.048).
- Remaining minutes mean 20.05 min; blowout12 19.35 vs non-blowout 20.22.
- Team-perspective game features: corr(|dq1_team|, q1_margin)=1.0000; corr(final_margin, signed spread)=0.4451; observed |final margin|>=15 rate=0.330.
- Live quotes: none. All ROI / break-even spread cells are counterfactual vs the NB2_BASE-anchored synthetic ask proxy (haircut 0.95); EDGE=False.

## 3. Walk-forward folds

| Fold | Train | Test | Train n | Test n | Test games | Test dates | gid overlap | date overlap | R_eff |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | ['2023-24'] | ['2024-25'] | 18,271 | 18,518 | 435 | 161 | 0 | 0 | 36.2 |
| F2 | ['2023-24', '2024-25'] | ['2025-26'] | 36,789 | 17,532 | 428 | 159 | 0 | 0 | 36.2 |

Zero gid/date overlap asserted in code; Nov 28-29 excluded from all fitting and evaluation.

## 4. Fitted model diagnostics (train-fold only)

| Fold | sigma_R | blowout p15 train/test (obs) | MoG s_early/s_normal | MoG w_early test | survival mean min test (obs<16) | ZINB alpha / mean pi | blend coef M1/M2 |
|---|---:|---|---:|---:|---|---:|---|
| F1 | 5.461 | 0.339/0.339 (0.313) | 5.20/3.89 | 0.487 | 19.49 (0.249) | 0.201 / 0.056 | 0.009/0.723 |
| F2 | 5.417 | 0.332/0.318 (0.353) | 5.28/3.79 | 0.496 | 19.22 (0.265) | 0.202 / 0.051 | 0.024/0.709 |

## 5. OOS metrics (pooled and key slices)

| Fold | Group | Model | n | Event rate | Mean p | Brier | Log-loss | ECE |
|---|---|---|---:|---:|---:|---:|---:|---:|
| F1 | pooled | NB2_BASE | 18,518 | 0.4662 | 0.4611 | 0.2319 | 0.6634 | 0.0699 |
| F1 | pooled | M0 | 18,518 | 0.4662 | 0.4556 | 0.2161 | 0.6228 | 0.0187 |
| F1 | pooled | M1 | 18,518 | 0.4662 | 0.4482 | 0.2304 | 0.6576 | 0.0593 |
| F1 | pooled | M2 | 18,518 | 0.4662 | 0.4289 | 0.2272 | 0.6491 | 0.0438 |
| F1 | pooled | M3 | 18,518 | 0.4662 | 0.4571 | 0.2260 | 0.6438 | 0.0317 |
| F1 | blowout12 | NB2_BASE | 3,885 | 0.4505 | 0.4616 | 0.2315 | 0.6619 | 0.0751 |
| F1 | blowout12 | M0 | 3,885 | 0.4505 | 0.4370 | 0.2179 | 0.6283 | 0.0268 |
| F1 | blowout12 | M1 | 3,885 | 0.4505 | 0.4372 | 0.2293 | 0.6558 | 0.0690 |
| F1 | blowout12 | M2 | 3,885 | 0.4505 | 0.4278 | 0.2250 | 0.6440 | 0.0532 |
| F1 | blowout12 | M3 | 3,885 | 0.4505 | 0.4550 | 0.2244 | 0.6407 | 0.0456 |
| F1 | blowout15 | NB2_BASE | 1,927 | 0.4463 | 0.4632 | 0.2365 | 0.6725 | 0.0872 |
| F1 | blowout15 | M0 | 1,927 | 0.4463 | 0.4363 | 0.2196 | 0.6332 | 0.0429 |
| F1 | blowout15 | M1 | 1,927 | 0.4463 | 0.4360 | 0.2331 | 0.6660 | 0.0714 |
| F1 | blowout15 | M2 | 1,927 | 0.4463 | 0.4309 | 0.2284 | 0.6529 | 0.0536 |
| F1 | blowout15 | M3 | 1,927 | 0.4463 | 0.4565 | 0.2269 | 0.6469 | 0.0438 |
| F1 | tail_low | NB2_BASE | 2,673 | 0.2462 | 0.1926 | 0.2070 | 0.6343 | 0.1293 |
| F1 | tail_low | M0 | 2,673 | 0.2462 | 0.1920 | 0.1900 | 0.5759 | 0.0542 |
| F1 | tail_low | M1 | 2,673 | 0.2462 | 0.1920 | 0.2037 | 0.6198 | 0.1153 |
| F1 | tail_low | M2 | 2,673 | 0.2462 | 0.1892 | 0.1995 | 0.6068 | 0.1016 |
| F1 | tail_low | M3 | 2,673 | 0.2462 | 0.2610 | 0.1932 | 0.5782 | 0.0625 |
| F1 | tail_high | NB2_BASE | 1,349 | 0.8540 | 0.7936 | 0.1290 | 0.4232 | 0.0641 |
| F1 | tail_high | M0 | 1,349 | 0.8540 | 0.8176 | 0.1238 | 0.4108 | 0.0366 |
| F1 | tail_high | M1 | 1,349 | 0.8540 | 0.7689 | 0.1313 | 0.4292 | 0.0872 |
| F1 | tail_high | M2 | 1,349 | 0.8540 | 0.7471 | 0.1354 | 0.4396 | 0.1086 |
| F1 | tail_high | M3 | 1,349 | 0.8540 | 0.6993 | 0.1484 | 0.4732 | 0.1547 |
| F1 | alt_wing | NB2_BASE | 1,342 | 0.4709 | 0.4102 | 0.2416 | 0.6952 | 0.1094 |
| F1 | alt_wing | M0 | 1,342 | 0.4709 | 0.4532 | 0.2254 | 0.6452 | 0.0641 |
| F1 | alt_wing | M1 | 1,342 | 0.4709 | 0.3988 | 0.2384 | 0.6824 | 0.0993 |
| F1 | alt_wing | M2 | 1,342 | 0.4709 | 0.3949 | 0.2354 | 0.6726 | 0.0895 |
| F1 | alt_wing | M3 | 1,342 | 0.4709 | 0.4274 | 0.2270 | 0.6471 | 0.0453 |
| F2 | pooled | NB2_BASE | 17,532 | 0.4669 | 0.4637 | 0.2280 | 0.6529 | 0.0539 |
| F2 | pooled | M0 | 17,532 | 0.4669 | 0.4695 | 0.2127 | 0.6145 | 0.0238 |
| F2 | pooled | M1 | 17,532 | 0.4669 | 0.4531 | 0.2261 | 0.6466 | 0.0455 |
| F2 | pooled | M2 | 17,532 | 0.4669 | 0.4340 | 0.2242 | 0.6414 | 0.0362 |
| F2 | pooled | M3 | 17,532 | 0.4669 | 0.4649 | 0.2240 | 0.6391 | 0.0262 |
| F2 | blowout12 | NB2_BASE | 2,883 | 0.4603 | 0.4636 | 0.2274 | 0.6510 | 0.0635 |
| F2 | blowout12 | M0 | 2,883 | 0.4603 | 0.4515 | 0.2130 | 0.6160 | 0.0229 |
| F2 | blowout12 | M1 | 2,883 | 0.4603 | 0.4443 | 0.2253 | 0.6446 | 0.0536 |
| F2 | blowout12 | M2 | 2,883 | 0.4603 | 0.4318 | 0.2228 | 0.6384 | 0.0384 |
| F2 | blowout12 | M3 | 2,883 | 0.4603 | 0.4633 | 0.2223 | 0.6352 | 0.0317 |
| F2 | blowout15 | NB2_BASE | 1,308 | 0.4564 | 0.4677 | 0.2310 | 0.6615 | 0.0751 |
| F2 | blowout15 | M0 | 1,308 | 0.4564 | 0.4515 | 0.2180 | 0.6274 | 0.0230 |
| F2 | blowout15 | M1 | 1,308 | 0.4564 | 0.4441 | 0.2280 | 0.6523 | 0.0700 |
| F2 | blowout15 | M2 | 1,308 | 0.4564 | 0.4328 | 0.2261 | 0.6466 | 0.0474 |
| F2 | blowout15 | M3 | 1,308 | 0.4564 | 0.4617 | 0.2239 | 0.6388 | 0.0266 |
| F2 | tail_low | NB2_BASE | 2,120 | 0.2330 | 0.1907 | 0.1986 | 0.6074 | 0.1232 |
| F2 | tail_low | M0 | 2,120 | 0.2330 | 0.2009 | 0.1807 | 0.5503 | 0.0321 |
| F2 | tail_low | M1 | 2,120 | 0.2330 | 0.1955 | 0.1947 | 0.5932 | 0.1148 |
| F2 | tail_low | M2 | 2,120 | 0.2330 | 0.1915 | 0.1905 | 0.5825 | 0.0967 |
| F2 | tail_low | M3 | 2,120 | 0.2330 | 0.2690 | 0.1868 | 0.5629 | 0.0674 |
| F2 | tail_high | NB2_BASE | 1,328 | 0.8584 | 0.8051 | 0.1248 | 0.4120 | 0.0599 |
| F2 | tail_high | M0 | 1,328 | 0.8584 | 0.8223 | 0.1197 | 0.3994 | 0.0361 |
| F2 | tail_high | M1 | 1,328 | 0.8584 | 0.7817 | 0.1270 | 0.4182 | 0.0768 |
| F2 | tail_high | M2 | 1,328 | 0.8584 | 0.7561 | 0.1319 | 0.4317 | 0.1023 |
| F2 | tail_high | M3 | 1,328 | 0.8584 | 0.7132 | 0.1425 | 0.4597 | 0.1458 |
| F2 | alt_wing | NB2_BASE | 1,229 | 0.4858 | 0.4296 | 0.2322 | 0.6673 | 0.0858 |
| F2 | alt_wing | M0 | 1,229 | 0.4858 | 0.4722 | 0.2110 | 0.6104 | 0.0284 |
| F2 | alt_wing | M1 | 1,229 | 0.4858 | 0.4197 | 0.2282 | 0.6544 | 0.0800 |
| F2 | alt_wing | M2 | 1,229 | 0.4858 | 0.4092 | 0.2249 | 0.6449 | 0.0794 |
| F2 | alt_wing | M3 | 1,229 | 0.4858 | 0.4442 | 0.2230 | 0.6374 | 0.0492 |

Tail bins are defined by M0 probability (low: p<0.25, high: p>0.75); alt_wing: |line - mean_stat| >= 3.0. Per-stat and close6 slices are in the JSON `fold_metrics`.

## 6. Primary gate tests: M1/M2/M3 vs M0 (improvement > 0 = model better; negative = model worse)

| Fold | Model | Group | Metric | Cluster | Improvement | 95% CI | p | BH q | Holm p |
|---|---|---|---|---|---:|---|---:|---:|---:|
| F1 | M1 | pooled | brier | game | -0.01431 | [-0.0161, -0.0127] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M1 | pooled | brier | date | -0.01431 | [-0.0160, -0.0127] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M1 | pooled | log_loss | game | -0.03479 | [-0.0391, -0.0307] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M1 | pooled | log_loss | date | -0.03479 | [-0.0388, -0.0306] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M1 | blowout12 | brier | game | -0.01139 | [-0.0149, -0.0082] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M1 | blowout12 | brier | date | -0.01139 | [-0.0150, -0.0080] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M1 | blowout12 | log_loss | game | -0.02752 | [-0.0361, -0.0195] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M1 | blowout12 | log_loss | date | -0.02752 | [-0.0365, -0.0189] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M1 | blowout15 | brier | game | -0.01350 | [-0.0185, -0.0084] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M1 | blowout15 | brier | date | -0.01350 | [-0.0186, -0.0089] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M1 | blowout15 | log_loss | game | -0.03283 | [-0.0453, -0.0198] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M1 | blowout15 | log_loss | date | -0.03283 | [-0.0459, -0.0217] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M1 | tail_low | brier | game | -0.01369 | [-0.0184, -0.0085] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M1 | tail_low | brier | date | -0.01369 | [-0.0190, -0.0079] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M1 | tail_low | log_loss | game | -0.04398 | [-0.0575, -0.0297] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M1 | tail_low | log_loss | date | -0.04398 | [-0.0600, -0.0277] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M1 | tail_high | brier | game | -0.00748 | [-0.0119, -0.0030] | 0.0060 | 0.0070 | 0.2877 |
| F1 | M1 | tail_high | brier | date | -0.00748 | [-0.0121, -0.0029] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M1 | tail_high | log_loss | game | -0.01849 | [-0.0308, -0.0060] | 0.0100 | 0.0112 | 0.2877 |
| F1 | M1 | tail_high | log_loss | date | -0.01849 | [-0.0310, -0.0060] | 0.0040 | 0.0047 | 0.2877 |
| F1 | M1 | alt_wing | brier | game | -0.01297 | [-0.0209, -0.0054] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M1 | alt_wing | brier | date | -0.01297 | [-0.0215, -0.0041] | 0.0040 | 0.0047 | 0.2877 |
| F1 | M1 | alt_wing | log_loss | game | -0.03715 | [-0.0573, -0.0171] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M1 | alt_wing | log_loss | date | -0.03715 | [-0.0608, -0.0141] | 0.0040 | 0.0047 | 0.2877 |
| F1 | M2 | pooled | brier | game | -0.01106 | [-0.0128, -0.0095] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M2 | pooled | brier | date | -0.01106 | [-0.0126, -0.0095] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M2 | pooled | log_loss | game | -0.02625 | [-0.0303, -0.0226] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M2 | pooled | log_loss | date | -0.02625 | [-0.0297, -0.0227] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M2 | blowout12 | brier | game | -0.00707 | [-0.0100, -0.0041] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M2 | blowout12 | brier | date | -0.00707 | [-0.0103, -0.0041] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M2 | blowout12 | log_loss | game | -0.01564 | [-0.0230, -0.0085] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M2 | blowout12 | log_loss | date | -0.01564 | [-0.0238, -0.0082] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M2 | blowout15 | brier | game | -0.00876 | [-0.0132, -0.0043] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M2 | blowout15 | brier | date | -0.00876 | [-0.0131, -0.0047] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M2 | blowout15 | log_loss | game | -0.01971 | [-0.0306, -0.0085] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M2 | blowout15 | log_loss | date | -0.01971 | [-0.0306, -0.0095] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M2 | tail_low | brier | game | -0.00947 | [-0.0135, -0.0051] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M2 | tail_low | brier | date | -0.00947 | [-0.0139, -0.0048] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M2 | tail_low | log_loss | game | -0.03091 | [-0.0434, -0.0178] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M2 | tail_low | log_loss | date | -0.03091 | [-0.0449, -0.0173] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M2 | tail_high | brier | game | -0.01153 | [-0.0162, -0.0065] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M2 | tail_high | brier | date | -0.01153 | [-0.0166, -0.0063] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M2 | tail_high | log_loss | game | -0.02883 | [-0.0416, -0.0164] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M2 | tail_high | log_loss | date | -0.02883 | [-0.0420, -0.0159] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M2 | alt_wing | brier | game | -0.01000 | [-0.0168, -0.0034] | 0.0080 | 0.0091 | 0.2877 |
| F1 | M2 | alt_wing | brier | date | -0.01000 | [-0.0179, -0.0027] | 0.0100 | 0.0112 | 0.2877 |
| F1 | M2 | alt_wing | log_loss | game | -0.02735 | [-0.0439, -0.0104] | 0.0040 | 0.0047 | 0.2877 |
| F1 | M2 | alt_wing | log_loss | date | -0.02735 | [-0.0472, -0.0086] | 0.0040 | 0.0047 | 0.2877 |
| F1 | M3 | pooled | brier | game | -0.00985 | [-0.0115, -0.0083] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M3 | pooled | brier | date | -0.00985 | [-0.0113, -0.0084] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M3 | pooled | log_loss | game | -0.02100 | [-0.0247, -0.0175] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M3 | pooled | log_loss | date | -0.02100 | [-0.0244, -0.0178] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M3 | blowout12 | brier | game | -0.00655 | [-0.0095, -0.0035] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M3 | blowout12 | brier | date | -0.00655 | [-0.0096, -0.0034] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M3 | blowout12 | log_loss | game | -0.01234 | [-0.0191, -0.0051] | 0.0040 | 0.0047 | 0.2877 |
| F1 | M3 | blowout12 | log_loss | date | -0.01234 | [-0.0198, -0.0050] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M3 | blowout15 | brier | game | -0.00732 | [-0.0116, -0.0024] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M3 | blowout15 | brier | date | -0.00732 | [-0.0121, -0.0028] | 0.0060 | 0.0070 | 0.2877 |
| F1 | M3 | blowout15 | log_loss | game | -0.01365 | [-0.0244, -0.0019] | 0.0300 | 0.0320 | 0.2997 |
| F1 | M3 | blowout15 | log_loss | date | -0.01365 | [-0.0254, -0.0026] | 0.0240 | 0.0260 | 0.2877 |
| F1 | M3 | tail_low | brier | game | -0.00313 | [-0.0069, +0.0014] | 0.1459 | 0.1522 | 1.0000 |
| F1 | M3 | tail_low | brier | date | -0.00313 | [-0.0067, +0.0006] | 0.0979 | 0.1029 | 0.7832 |
| F1 | M3 | tail_low | log_loss | game | -0.00238 | [-0.0130, +0.0101] | 0.6953 | 0.7051 | 1.0000 |
| F1 | M3 | tail_low | log_loss | date | -0.00238 | [-0.0121, +0.0080] | 0.6234 | 0.6366 | 1.0000 |
| F1 | M3 | tail_high | brier | game | -0.02454 | [-0.0299, -0.0190] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M3 | tail_high | brier | date | -0.02454 | [-0.0303, -0.0186] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M3 | tail_high | log_loss | game | -0.06250 | [-0.0758, -0.0485] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M3 | tail_high | log_loss | date | -0.06250 | [-0.0769, -0.0473] | 0.0020 | 0.0025 | 0.2877 |
| F1 | M3 | alt_wing | brier | game | -0.00161 | [-0.0068, +0.0041] | 0.5854 | 0.6065 | 1.0000 |
| F1 | M3 | alt_wing | brier | date | -0.00161 | [-0.0077, +0.0045] | 0.6074 | 0.6247 | 1.0000 |
| F1 | M3 | alt_wing | log_loss | game | -0.00190 | [-0.0148, +0.0123] | 0.7952 | 0.7952 | 1.0000 |
| F1 | M3 | alt_wing | log_loss | date | -0.00190 | [-0.0165, +0.0129] | 0.7832 | 0.7887 | 1.0000 |
| F2 | M1 | pooled | brier | game | -0.01340 | [-0.0152, -0.0116] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M1 | pooled | brier | date | -0.01340 | [-0.0152, -0.0115] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M1 | pooled | log_loss | game | -0.03208 | [-0.0365, -0.0279] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M1 | pooled | log_loss | date | -0.03208 | [-0.0363, -0.0279] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M1 | blowout12 | brier | game | -0.01229 | [-0.0157, -0.0091] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M1 | blowout12 | brier | date | -0.01229 | [-0.0158, -0.0089] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M1 | blowout12 | log_loss | game | -0.02857 | [-0.0359, -0.0213] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M1 | blowout12 | log_loss | date | -0.02857 | [-0.0365, -0.0207] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M1 | blowout15 | brier | game | -0.00999 | [-0.0143, -0.0057] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M1 | blowout15 | brier | date | -0.00999 | [-0.0145, -0.0055] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M1 | blowout15 | log_loss | game | -0.02487 | [-0.0352, -0.0142] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M1 | blowout15 | log_loss | date | -0.02487 | [-0.0355, -0.0144] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M1 | tail_low | brier | game | -0.01403 | [-0.0189, -0.0091] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M1 | tail_low | brier | date | -0.01403 | [-0.0194, -0.0086] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M1 | tail_low | log_loss | game | -0.04291 | [-0.0573, -0.0290] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M1 | tail_low | log_loss | date | -0.04291 | [-0.0579, -0.0274] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M1 | tail_high | brier | game | -0.00728 | [-0.0116, -0.0030] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M1 | tail_high | brier | date | -0.00728 | [-0.0113, -0.0034] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M1 | tail_high | log_loss | game | -0.01880 | [-0.0306, -0.0070] | 0.0040 | 0.0047 | 0.2877 |
| F2 | M1 | tail_high | log_loss | date | -0.01880 | [-0.0295, -0.0077] | 0.0040 | 0.0047 | 0.2877 |
| F2 | M1 | alt_wing | brier | game | -0.01716 | [-0.0246, -0.0103] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M1 | alt_wing | brier | date | -0.01716 | [-0.0250, -0.0095] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M1 | alt_wing | log_loss | game | -0.04406 | [-0.0619, -0.0269] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M1 | alt_wing | log_loss | date | -0.04406 | [-0.0626, -0.0264] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M2 | pooled | brier | game | -0.01144 | [-0.0131, -0.0097] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M2 | pooled | brier | date | -0.01144 | [-0.0132, -0.0096] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M2 | pooled | log_loss | game | -0.02692 | [-0.0307, -0.0231] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M2 | pooled | log_loss | date | -0.02692 | [-0.0311, -0.0229] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M2 | blowout12 | brier | game | -0.00982 | [-0.0127, -0.0069] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M2 | blowout12 | brier | date | -0.00982 | [-0.0128, -0.0067] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M2 | blowout12 | log_loss | game | -0.02238 | [-0.0288, -0.0158] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M2 | blowout12 | log_loss | date | -0.02238 | [-0.0290, -0.0153] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M2 | blowout15 | brier | game | -0.00814 | [-0.0120, -0.0042] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M2 | blowout15 | brier | date | -0.00814 | [-0.0123, -0.0040] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M2 | blowout15 | log_loss | game | -0.01921 | [-0.0282, -0.0101] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M2 | blowout15 | log_loss | date | -0.01921 | [-0.0286, -0.0095] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M2 | tail_low | brier | game | -0.00983 | [-0.0139, -0.0055] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M2 | tail_low | brier | date | -0.00983 | [-0.0145, -0.0050] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M2 | tail_low | log_loss | game | -0.03217 | [-0.0445, -0.0197] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M2 | tail_low | log_loss | date | -0.03217 | [-0.0464, -0.0183] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M2 | tail_high | brier | game | -0.01222 | [-0.0169, -0.0075] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M2 | tail_high | brier | date | -0.01222 | [-0.0167, -0.0078] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M2 | tail_high | log_loss | game | -0.03231 | [-0.0449, -0.0201] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M2 | tail_high | log_loss | date | -0.03231 | [-0.0441, -0.0211] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M2 | alt_wing | brier | game | -0.01384 | [-0.0206, -0.0074] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M2 | alt_wing | brier | date | -0.01384 | [-0.0209, -0.0071] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M2 | alt_wing | log_loss | game | -0.03452 | [-0.0500, -0.0190] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M2 | alt_wing | log_loss | date | -0.03452 | [-0.0512, -0.0188] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M3 | pooled | brier | game | -0.01121 | [-0.0129, -0.0096] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M3 | pooled | brier | date | -0.01121 | [-0.0128, -0.0097] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M3 | pooled | log_loss | game | -0.02462 | [-0.0282, -0.0210] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M3 | pooled | log_loss | date | -0.02462 | [-0.0280, -0.0212] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M3 | blowout12 | brier | game | -0.00926 | [-0.0126, -0.0061] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M3 | blowout12 | brier | date | -0.00926 | [-0.0124, -0.0060] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M3 | blowout12 | log_loss | game | -0.01919 | [-0.0269, -0.0121] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M3 | blowout12 | log_loss | date | -0.01919 | [-0.0264, -0.0115] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M3 | blowout15 | brier | game | -0.00595 | [-0.0101, -0.0017] | 0.0120 | 0.0133 | 0.2877 |
| F2 | M3 | blowout15 | brier | date | -0.00595 | [-0.0104, -0.0013] | 0.0120 | 0.0133 | 0.2877 |
| F2 | M3 | blowout15 | log_loss | game | -0.01142 | [-0.0207, -0.0018] | 0.0180 | 0.0196 | 0.2877 |
| F2 | M3 | blowout15 | log_loss | date | -0.01142 | [-0.0216, -0.0006] | 0.0340 | 0.0360 | 0.3057 |
| F2 | M3 | tail_low | brier | game | -0.00612 | [-0.0101, -0.0023] | 0.0040 | 0.0047 | 0.2877 |
| F2 | M3 | tail_low | brier | date | -0.00612 | [-0.0102, -0.0021] | 0.0080 | 0.0091 | 0.2877 |
| F2 | M3 | tail_low | log_loss | game | -0.01255 | [-0.0230, -0.0026] | 0.0160 | 0.0176 | 0.2877 |
| F2 | M3 | tail_low | log_loss | date | -0.01255 | [-0.0233, -0.0017] | 0.0260 | 0.0279 | 0.2877 |
| F2 | M3 | tail_high | brier | game | -0.02282 | [-0.0285, -0.0173] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M3 | tail_high | brier | date | -0.02282 | [-0.0281, -0.0175] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M3 | tail_high | log_loss | game | -0.06035 | [-0.0749, -0.0457] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M3 | tail_high | log_loss | date | -0.06035 | [-0.0747, -0.0464] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M3 | alt_wing | brier | game | -0.01196 | [-0.0171, -0.0072] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M3 | alt_wing | brier | date | -0.01196 | [-0.0176, -0.0063] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M3 | alt_wing | log_loss | game | -0.02701 | [-0.0397, -0.0154] | 0.0020 | 0.0025 | 0.2877 |
| F2 | M3 | alt_wing | log_loss | date | -0.02701 | [-0.0410, -0.0132] | 0.0020 | 0.0025 | 0.2877 |

## 7. Gate verdict

- **EDGE:** passed=False, executable=False. No real live executable ask panel exists. All ROI and break-even-spread numbers are counterfactual vs NB2_BASE with a synthetic haircut ask proxy; EDGE=False.
- **DEPLOYABLE FIX:** passed=False, best_model=None, passing_models=[]. Criteria: At least one of M1/M2/M3 strictly beats FBQ-361 M0 on OOS Brier AND log-loss in BOTH folds (pooled OR in blowout/tail bins), paired game- and date-clustered 95% CI strictly > 0 for improvement (M0 loss - model loss > 0), primary-family BH q<=0.05.
  - M1: pass_both_folds=False, same_group_both_folds=[], F1=None, F2=None
  - M2: pass_both_folds=False, same_group_both_folds=[], F1=None, F2=None
  - M3: pass_both_folds=False, same_group_both_folds=[], F1=None, F2=None

Reading: every M1/M2/M3 vs M0 primary estimate is negative in both folds and all slices (models are significantly WORSE than FBQ-361 M0), so no DEPLOYABLE_FIX model exists. M1/M2/M3 do beat NB2_BASE on pooled Brier and log-loss in both folds (secondary family BH q<=0.05, but not Holm). M0 keeps a large edge because its two-regime NB2 + logistic residual recalibration corrects calibration broadly (pooled ECE 0.019/0.024 vs 0.026-0.059 for M1-M3). The survival hazard pmf over-predicts short remaining minutes (test mean P(R<16) 0.338/0.348 vs observed 0.249/0.265), and M3 degrades the high-probability tail because its EB rate/dispersion shrinkage and blend shift probabilities upward.

## 8. Counterfactual break-even live spread vs NB2_BASE

Break-even spread = best-side gross edge over the NB2_BASE-anchored synthetic ask minus taker ceil fee (probability units). All counterfactual; EDGE=False.

| Fold | Model | Mean BE | Median BE | Frac >0 | Frac >1c | Frac >2c | Frac >3.4c |
|---|---|---:|---:|---:|---:|---:|---:|
| F1 | M0 | +0.0659 | +0.0515 | 0.769 | 0.716 | 0.664 | 0.591 |
| F1 | M1 | -0.0073 | -0.0150 | 0.313 | 0.224 | 0.160 | 0.098 |
| F1 | M2 | +0.0089 | -0.0050 | 0.451 | 0.366 | 0.293 | 0.219 |
| F1 | M3 | +0.0345 | +0.0257 | 0.677 | 0.608 | 0.539 | 0.444 |
| F2 | M0 | +0.0619 | +0.0491 | 0.767 | 0.717 | 0.663 | 0.584 |
| F2 | M1 | -0.0131 | -0.0194 | 0.234 | 0.155 | 0.104 | 0.061 |
| F2 | M2 | +0.0036 | -0.0097 | 0.396 | 0.313 | 0.246 | 0.181 |
| F2 | M3 | +0.0310 | +0.0217 | 0.667 | 0.588 | 0.515 | 0.413 |

## 9. Counterfactual two-sided ROI (vs NB2_BASE synthetic ask)

| Fold | Model | Delta | Fee | Stress | n | Hit rate | Mean cost | ROI | 95% CI (game) | p | BH q (ROI family) |
|---|---|---|---|---|---:|---:|---:|---:|---|---:|---:|
| F1 | M0 | 0.06 | maker_stress | 0.000 | 10,183 | 0.5031 | 0.3940 | +0.2769 | [+0.2548, +0.3001] | 0.0020 | 0.0029 |
| F1 | M0 | 0.06 | maker_stress | 0.020 | 10,183 | 0.5031 | 0.4140 | +0.2152 | [+0.1943, +0.2374] | 0.0020 | 0.0029 |
| F1 | M0 | 0.06 | maker_stress | 0.034 | 10,183 | 0.5031 | 0.4280 | +0.1755 | [+0.1551, +0.1956] | 0.0020 | 0.0029 |
| F1 | M0 | 0.06 | taker | 0.000 | 10,183 | 0.5031 | 0.4029 | +0.2487 | [+0.2262, +0.2704] | 0.0020 | 0.0029 |
| F1 | M0 | 0.06 | taker | 0.020 | 10,183 | 0.5031 | 0.4229 | +0.1897 | [+0.1698, +0.2102] | 0.0020 | 0.0029 |
| F1 | M0 | 0.06 | taker | 0.034 | 10,183 | 0.5031 | 0.4369 | +0.1515 | [+0.1309, +0.1709] | 0.0020 | 0.0029 |
| F1 | M1 | 0.06 | maker_stress | 0.000 | 1,432 | 0.4937 | 0.4686 | +0.0537 | [-0.0019, +0.1064] | 0.0599 | 0.0726 |
| F1 | M1 | 0.06 | maker_stress | 0.020 | 1,432 | 0.4937 | 0.4886 | +0.0106 | [-0.0414, +0.0603] | 0.6813 | 0.7109 |
| F1 | M1 | 0.06 | maker_stress | 0.034 | 1,432 | 0.4937 | 0.5026 | -0.0176 | [-0.0686, +0.0319] | 0.5095 | 0.5420 |
| F1 | M1 | 0.06 | taker | 0.000 | 1,432 | 0.4937 | 0.4781 | +0.0327 | [-0.0212, +0.0821] | 0.2238 | 0.2513 |
| F1 | M1 | 0.06 | taker | 0.020 | 1,432 | 0.4937 | 0.4981 | -0.0088 | [-0.0570, +0.0421] | 0.7253 | 0.7467 |
| F1 | M1 | 0.06 | taker | 0.034 | 1,432 | 0.4937 | 0.5121 | -0.0359 | [-0.0826, +0.0093] | 0.1518 | 0.1767 |
| F1 | M2 | 0.06 | maker_stress | 0.000 | 3,521 | 0.4859 | 0.4047 | +0.2007 | [+0.1568, +0.2438] | 0.0020 | 0.0029 |
| F1 | M2 | 0.06 | maker_stress | 0.020 | 3,521 | 0.4859 | 0.4247 | +0.1442 | [+0.1035, +0.1860] | 0.0020 | 0.0029 |
| F1 | M2 | 0.06 | maker_stress | 0.034 | 3,521 | 0.4859 | 0.4387 | +0.1076 | [+0.0710, +0.1483] | 0.0020 | 0.0029 |
| F1 | M2 | 0.06 | taker | 0.000 | 3,521 | 0.4859 | 0.4141 | +0.1734 | [+0.1306, +0.2179] | 0.0020 | 0.0029 |
| F1 | M2 | 0.06 | taker | 0.020 | 3,521 | 0.4859 | 0.4341 | +0.1193 | [+0.0791, +0.1610] | 0.0020 | 0.0029 |
| F1 | M2 | 0.06 | taker | 0.034 | 3,521 | 0.4859 | 0.4481 | +0.0844 | [+0.0460, +0.1201] | 0.0020 | 0.0029 |
| F1 | M3 | 0.06 | maker_stress | 0.000 | 7,304 | 0.3708 | 0.3119 | +0.1888 | [+0.1533, +0.2288] | 0.0020 | 0.0029 |
| F1 | M3 | 0.06 | maker_stress | 0.020 | 7,304 | 0.3708 | 0.3319 | +0.1172 | [+0.0822, +0.1509] | 0.0020 | 0.0029 |
| F1 | M3 | 0.06 | maker_stress | 0.034 | 7,304 | 0.3708 | 0.3459 | +0.0720 | [+0.0404, +0.1055] | 0.0040 | 0.0056 |
| F1 | M3 | 0.06 | taker | 0.000 | 7,304 | 0.3708 | 0.3202 | +0.1578 | [+0.1230, +0.1905] | 0.0020 | 0.0029 |
| F1 | M3 | 0.06 | taker | 0.020 | 7,304 | 0.3708 | 0.3402 | +0.0897 | [+0.0584, +0.1227] | 0.0020 | 0.0029 |
| F1 | M3 | 0.06 | taker | 0.034 | 7,304 | 0.3708 | 0.3542 | +0.0467 | [+0.0137, +0.0792] | 0.0060 | 0.0082 |
| F2 | M0 | 0.06 | maker_stress | 0.000 | 9,483 | 0.4939 | 0.3877 | +0.2742 | [+0.2497, +0.3001] | 0.0020 | 0.0029 |
| F2 | M0 | 0.06 | maker_stress | 0.020 | 9,483 | 0.4939 | 0.4077 | +0.2117 | [+0.1886, +0.2350] | 0.0020 | 0.0029 |
| F2 | M0 | 0.06 | maker_stress | 0.034 | 9,483 | 0.4939 | 0.4217 | +0.1714 | [+0.1494, +0.1941] | 0.0020 | 0.0029 |
| F2 | M0 | 0.06 | taker | 0.000 | 9,483 | 0.4939 | 0.3966 | +0.2453 | [+0.2221, +0.2694] | 0.0020 | 0.0029 |
| F2 | M0 | 0.06 | taker | 0.020 | 9,483 | 0.4939 | 0.4166 | +0.1856 | [+0.1626, +0.2069] | 0.0020 | 0.0029 |
| F2 | M0 | 0.06 | taker | 0.034 | 9,483 | 0.4939 | 0.4306 | +0.1470 | [+0.1240, +0.1708] | 0.0020 | 0.0029 |
| F2 | M1 | 0.06 | maker_stress | 0.000 | 843 | 0.4686 | 0.4200 | +0.1156 | [+0.0450, +0.1869] | 0.0040 | 0.0056 |
| F2 | M1 | 0.06 | maker_stress | 0.020 | 843 | 0.4686 | 0.4400 | +0.0649 | [-0.0093, +0.1467] | 0.0919 | 0.1096 |
| F2 | M1 | 0.06 | maker_stress | 0.034 | 843 | 0.4686 | 0.4540 | +0.0321 | [-0.0387, +0.1026] | 0.4296 | 0.4660 |
| F2 | M1 | 0.06 | taker | 0.000 | 843 | 0.4686 | 0.4294 | +0.0912 | [+0.0103, +0.1685] | 0.0220 | 0.0280 |
| F2 | M1 | 0.06 | taker | 0.020 | 843 | 0.4686 | 0.4494 | +0.0427 | [-0.0318, +0.1155] | 0.2677 | 0.2954 |
| F2 | M1 | 0.06 | taker | 0.034 | 843 | 0.4686 | 0.4634 | +0.0112 | [-0.0578, +0.0848] | 0.7313 | 0.7508 |
| F2 | M2 | 0.06 | maker_stress | 0.000 | 2,697 | 0.4739 | 0.3794 | +0.2489 | [+0.2053, +0.2948] | 0.0020 | 0.0029 |
| F2 | M2 | 0.06 | maker_stress | 0.020 | 2,697 | 0.4739 | 0.3994 | +0.1864 | [+0.1450, +0.2325] | 0.0020 | 0.0029 |
| F2 | M2 | 0.06 | maker_stress | 0.034 | 2,697 | 0.4739 | 0.4134 | +0.1462 | [+0.1012, +0.1892] | 0.0020 | 0.0029 |
| F2 | M2 | 0.06 | taker | 0.000 | 2,697 | 0.4739 | 0.3888 | +0.2187 | [+0.1724, +0.2657] | 0.0020 | 0.0029 |
| F2 | M2 | 0.06 | taker | 0.020 | 2,697 | 0.4739 | 0.4088 | +0.1591 | [+0.1166, +0.2005] | 0.0020 | 0.0029 |
| F2 | M2 | 0.06 | taker | 0.034 | 2,697 | 0.4739 | 0.4228 | +0.1207 | [+0.0815, +0.1623] | 0.0020 | 0.0029 |
| F2 | M3 | 0.06 | maker_stress | 0.000 | 6,356 | 0.3479 | 0.3030 | +0.1482 | [+0.1077, +0.1848] | 0.0020 | 0.0029 |
| F2 | M3 | 0.06 | maker_stress | 0.020 | 6,356 | 0.3479 | 0.3230 | +0.0771 | [+0.0443, +0.1155] | 0.0020 | 0.0029 |
| F2 | M3 | 0.06 | maker_stress | 0.034 | 6,356 | 0.3479 | 0.3370 | +0.0323 | [-0.0018, +0.0675] | 0.0599 | 0.0726 |
| F2 | M3 | 0.06 | taker | 0.000 | 6,356 | 0.3479 | 0.3113 | +0.1173 | [+0.0797, +0.1554] | 0.0020 | 0.0029 |
| F2 | M3 | 0.06 | taker | 0.020 | 6,356 | 0.3479 | 0.3313 | +0.0499 | [+0.0137, +0.0869] | 0.0120 | 0.0159 |
| F2 | M3 | 0.06 | taker | 0.034 | 6,356 | 0.3479 | 0.3453 | +0.0073 | [-0.0257, +0.0426] | 0.6593 | 0.6899 |

All ROI cells (models, deltas, fee modes, stresses, clusters) are in the JSON `counterfactual_roi.all_cells`. Counterfactual only.

## 10. Multiplicity, F3 and artifacts

- Multiplicity: primary gate family 144 tests, BH<=0.05 136 (model better 0, model worse 136), Holm<=0.05 0, min BH q=0.00254613, min Holm p=0.287712, min raw p=0.001998. Secondary M vs NB2_BASE cells BH<=0.05 model better: 118. Full family 768 tests, BH<=0.05 678, Holm<=0.05 0.
- F3 Dec-2026 zero-refit: status=not_estimable_no_2026_27_q1_market_panel — fs_nba_base has no 2026-27 rows; player_q1 has 2026-27 October Q1 states but no joined Q1 market line panel; zero temporal overlap -> F3 Dec-2026 zero-refit real-ask evaluation not estimable. No live ask panel exists, so EDGE=False by construction.
- Script: `research/freebuff_runs/fbq389_bimodal_survival_hazard_skellam_margin_coupled_nb2_zinb_nba.py`
- JSON: `research/freebuff_runs/fbq389_bimodal_survival_hazard_skellam_margin_coupled_nb2_zinb_nba.json`
- Report: `research/freebuff_runs/fbq389_bimodal_survival_hazard_skellam_margin_coupled_nb2_zinb_nba.md`
- Read-only derived inputs only; no SQLite opened; no bets/APIs/secrets/live processes; no raw prediction dumps retained; no git push.
