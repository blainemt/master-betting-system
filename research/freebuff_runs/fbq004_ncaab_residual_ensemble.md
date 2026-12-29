# FBQ-004: NCAAB multi-season residual ensemble & audit of the 113 BH filter survivors

**Research only. Read-only derived data. No DB, recorder, live model, port, or betting API touched. All outputs in `research/freebuff_runs/`.**

## Executive summary

- **BH survivor audit:** ALL 113 fee-ROI survivors at q<=0.05 are **negative** ROI (the most positive is -1.90%). ALL 114 Brier survivors are **model worse than market** (positive Brier diff). None is a positive survivor. No filter in the full 120-row ROI results has a positive point estimate in any season, so no filter has positive fee-adjusted ROI with 95% CI lower bound > 0 in 2024, 2025, 2026, or the 2027 Kalshi forward set.
- **Residual ensemble:** A strict market-anchored LightGBM + CatBoost + L2-logistic ensemble with logit(anchor) offset and out-of-fold recalibration is compared against the market anchor on held-out seasons. On the 2027 Kalshi forward set (n=51,799) it reduces the raw model Brier gap vs the ask from +0.01289 to +0.00087, but every variant (raw, LightGBM, CatBoost, L2 logistic, Platt/isotonic/beta) remains **worse than the ask** and loses after fees: selected fee ROI -3.11% (r -2.41 c, 95% CI game [-3.01,-1.81], date [-3.17,-1.77]). The best recalibrator by training OOF (isotonic) was not the best OOS (Platt +0.00059); recalibration did not transfer cleanly.

## 1. Audit of `fs_ncaab_bh_tests.csv`

- Total tests: 392; q<=0.05 survivors: 339.

| metric | survivors | positive sign | negative sign | direction meaning |
|---|---|---|---|---|
| brier_model_minus_market | 114 | 114 | 0 | brier_model_minus_market: positive = model WORSE than market |
| calibration_gap | 112 | 9 | 103 | calibration_gap = hit - mean_p: positive = underconfident, negative = overconfident |
| roi_after_fee_pct | 113 | 0 | 113 | roi_after_fee_pct: positive = winning after fee; negative = losing |

**ROI survivors:** 113 total; positive point estimate = 0; negative = 113. All negative = True. The least-negative survivor is `kalshi_factor|2027|all_families|disagree=0.03-0.07|roi` at -1.90% (q=0.0117).

**Brier survivors:** 114 total; model worse than market (positive diff) = 114; model beats market (negative diff) = 0. All model-worse = True. The smallest positive gap is `main_factor|2027|all_kinds|disagree=<0.03|brier` at +0.0011.

**Calibration-gap survivors:** 112 total; overconfident (negative gap) = 103; underconfident (positive gap) = 9.

### Cross-season ROI test (all 120 rows in `fs_ncaab_results.json`)

| season | n ROI tests | positive point est. | positive 95% CI lower > 0 | max ROI % |
|---|---|---|---|---|
| 2024 | 21 | 0 | 0 | -3.71 |
| 2025 | 20 | 0 | 0 | -3.84 |
| 2026 | 20 | 0 | 0 | -3.96 |
| 2027 | 59 | 0 | 0 | -1.90 |

Filters common to all four seasons: 20; all negative in every season = True; best value in any season = -2.97%. **Audit verdict:** No filter has positive fee-adjusted ROI (point estimate or 95% CI lower bound > 0) in any season, 2024, 2025, 2026, or the 2027 Kalshi forward set.

## 2. Method

- **Data:** `fs_ncaab_features.parquet` (pre-game only: efficiency-margin proxies `raw_margin`, `raw_total`, `predicted_tempo`, conference/non-conference flags, neutral site, early-season flag, `min_games`, game-day phase, continuity), historical closing lines for 2024-2026 main contracts (de-vig market anchor; offered price includes vig) and `ncaab_legs.parquet` for the 2027 Kalshi forward set (leg ask `a` is both anchor and offered price). Nov 28-29 2026 are excluded everywhere (0 rows present in the Kalshi file; 2027 is never used for fitting).
- **Models:** each predicts residual logit with `logit(anchor)` as an offset: LightGBM (binary, init_score=offset), CatBoost (Logloss, fit with baseline=offset; residual raw score added back to offset) and L2-penalized logistic regression with offset. Ensemble = mean of the three predicted probabilities.
- **Recalibration:** out-of-fold (5-fold by game) ensemble predictions on training seasons only fit Platt, isotonic, and beta calibrators; the calibrator with lowest training OOF Brier is applied to held-out test predictions (selected). All three are also reported OOS.
- **Walk-forward:** train 2024 -> test 2025; train 2024-2025 -> test 2026; train 2024-2026 -> test 2027 Kalshi (pooled Nov 1-Dec 16 and Dec 1-16 FWD separately). No test-season row is used for fitting, tuning, or recalibration.
- **Inference:** 1,000-resample bootstrap 95% CIs clustered by `game_id` and by `date`; paired Brier/log-loss differences vs the market anchor; fee-adjusted return `r = y - a - 0.07*a*(1-a)` per $1 payout contract (cents and ROI% on cost); BH q-values across all reported tests plus per metric family, and Holm as a secondary check.

## 3. Out-of-sample results by season

### 2025 (train seasons [2024], n_train=16290, test n=17171, games=5763, dates=151)

- Recalibrator chosen by training OOF Brier: **iso** (OOF Brier: raw 0.22727, platt 0.22720, iso 0.22620, beta 0.22699).

| predictor | mean p | Brier | log-loss | Brier diff vs anchor [game CI / date CI] | p (game) |
|---|---|---|---|---|---|
| raw_model_p | 0.6363 | 0.23717 | 0.66383 | +0.01131 [+0.00945,+0.01304] / [+0.00948,+0.01334] | 7.9e-34 |
| market_anchor | 0.5658 | 0.22587 | 0.63751 | — | — |
| lgb_offset | 0.5667 | 0.22773 | 0.64125 | +0.00187 [+0.00112,+0.00261] / [+0.00104,+0.00267] | 1.5e-06 |
| catboost_offset | 0.5681 | 0.22626 | 0.63809 | +0.00039 [+0.00004,+0.00076] / [-0.00002,+0.00080] | 0.0479 |
| l2_logistic_offset | 0.5679 | 0.22613 | 0.63772 | +0.00026 [-0.00001,+0.00053] / [-0.00003,+0.00054] | 0.0739 |
| ensemble_raw | 0.5676 | 0.22627 | 0.63808 | +0.00040 [+0.00001,+0.00077] / [+0.00001,+0.00079] | 0.0498 |
| ensemble_platt | 0.5679 | 0.22625 | 0.63821 | +0.00038 [+0.00002,+0.00072] / [+0.00001,+0.00075] | 0.0443 |
| ensemble_iso | 0.5676 | 0.22616 | 0.63788 | +0.00029 [-0.00002,+0.00059] / [-0.00001,+0.00059] | 0.0597 |
| ensemble_beta | 0.5680 | 0.22618 | 0.63779 | +0.00031 [-0.00002,+0.00060] / [-0.00001,+0.00061] | 0.0514 |
| ensemble_selected_recal | 0.5676 | 0.22616 | 0.63788 | +0.00029 [-0.00002,+0.00059] / [-0.00001,+0.00059] | 0.0597 |

**Calibration gaps (hit - mean p)**

| predictor | bucket | n | mean p | hit | gap | gap CI game | gap CI date | p game |
|---|---|---|---|---|---|---|---|---|
| raw_model_p | 0.80-0.90 | 1167 | 0.8469 | 0.8046 | -0.0422 | [-0.0634,-0.0220] | [-0.0675,-0.0173] | 0.000246 |
| raw_model_p | 0.90+ | 889 | 0.9468 | 0.9246 | -0.0222 | [-0.0388,-0.0068] | [-0.0430,-0.0032] | 0.0117 |
| market_anchor | 0.80-0.90 | 952 | 0.8506 | 0.8803 | +0.0296 | [+0.0084,+0.0492] | [+0.0069,+0.0504] | 0.00492 |
| market_anchor | 0.90+ | 718 | 0.9369 | 0.9694 | +0.0325 | [+0.0197,+0.0442] | [+0.0190,+0.0447] | 3.31e-07 |
| ensemble_raw | 0.80-0.90 | 912 | 0.8497 | 0.8586 | +0.0089 | [-0.0141,+0.0303] | [-0.0166,+0.0347] | 0.443 |
| ensemble_raw | 0.90+ | 931 | 0.9400 | 0.9549 | +0.0149 | [+0.0022,+0.0276] | [+0.0018,+0.0277] | 0.0269 |
| ensemble_platt | 0.80-0.90 | 927 | 0.8513 | 0.8727 | +0.0215 | [+0.0008,+0.0433] | [-0.0046,+0.0434] | 0.05 |
| ensemble_platt | 0.90+ | 805 | 0.9374 | 0.9602 | +0.0229 | [+0.0094,+0.0357] | [+0.0090,+0.0364] | 0.000736 |
| ensemble_iso | 0.80-0.90 | 942 | 0.8326 | 0.8567 | +0.0241 | [+0.0014,+0.0471] | [+0.0003,+0.0491] | 0.0346 |
| ensemble_iso | 0.90+ | 931 | 0.9493 | 0.9549 | +0.0056 | [-0.0070,+0.0185] | [-0.0078,+0.0187] | 0.404 |
| ensemble_beta | 0.80-0.90 | 749 | 0.8497 | 0.8692 | +0.0194 | [-0.0052,+0.0432] | [-0.0054,+0.0443] | 0.116 |
| ensemble_beta | 0.90+ | 954 | 0.9468 | 0.9518 | +0.0050 | [-0.0084,+0.0178] | [-0.0090,+0.0188] | 0.466 |
| ensemble_selected_recal | 0.80-0.90 | 942 | 0.8326 | 0.8567 | +0.0241 | [+0.0014,+0.0471] | [+0.0003,+0.0491] | 0.0346 |
| ensemble_selected_recal | 0.90+ | 931 | 0.9493 | 0.9549 | +0.0056 | [-0.0070,+0.0185] | [-0.0078,+0.0187] | 0.404 |

**Fee-adjusted ROI (r = y - a - 0.07*a*(1-a); cents per $1 payout contract; ROI% on cost)**

Note: all-contract/family/side/line-type ROI is identical across predictors because the residual model rescores the same contract set; predictor differences appear in the threshold and value-filter rows.

| predictor | scope | subset | n | games | mean price | mean r (c) | r 95% CI game | r 95% CI date | ROI % | p game |
|---|---|---|---|---|---|---|---|---|---|---|
| ensemble_selected_recal | all | all | 17171 | 5763 | 0.5917 | -3.477 | [-4.294,-2.675] | [-4.322,-2.689] | -5.72 | 1.79e-18 |
| ensemble_selected_recal | family | ML | 5647 | 5647 | 0.7296 | -2.600 | [-3.751,-1.395] | [-3.850,-1.285] | -3.51 | 3.34e-06 |
| ensemble_selected_recal | family | SPREAD | 5762 | 5762 | 0.5240 | -4.460 | [-5.741,-3.205] | [-5.896,-3.010] | -8.24 | 1.27e-11 |
| ensemble_selected_recal | family | TOTAL | 5762 | 5762 | 0.5242 | -3.354 | [-4.607,-2.117] | [-4.648,-2.018] | -6.19 | 3.51e-07 |
| ensemble_selected_recal | side | YES | 11829 | 5445 | 0.6036 | -3.346 | [-4.334,-2.391] | [-4.349,-2.359] | -5.41 | 8.35e-12 |
| ensemble_selected_recal | side | NO | 5342 | 3452 | 0.5654 | -3.766 | [-5.227,-2.276] | [-5.234,-2.363] | -6.47 | 6.71e-07 |
| ensemble_selected_recal | line_type | main | 17171 | 5763 | 0.5917 | -3.477 | [-4.294,-2.675] | [-4.322,-2.689] | -5.72 | 1.79e-18 |
| raw_model_p | threshold | 0.80 | 2056 | 2003 | 0.8676 | -1.824 | [-3.329,-0.400] | [-3.542,-0.174] | -2.08 | 0.0141 |
| market_anchor | threshold | 0.80 | 1670 | 1670 | 0.9293 | -1.521 | [-2.888,-0.302] | [-3.152,+0.107] | -1.63 | 0.0212 |
| ensemble_selected_recal | threshold | 0.80 | 1873 | 1873 | 0.9171 | -1.673 | [-2.939,-0.466] | [-3.213,-0.110] | -1.81 | 0.0117 |
| raw_model_p | threshold | 0.90 | 889 | 889 | 0.9356 | -1.496 | [-3.115,+0.017] | [-3.582,+0.344] | -1.59 | 0.0814 |
| market_anchor | threshold | 0.90 | 718 | 718 | 0.9740 | -0.643 | [-1.913,+0.548] | [-2.019,+0.584] | -0.66 | 0.313 |
| ensemble_selected_recal | threshold | 0.90 | 931 | 931 | 0.9650 | -1.244 | [-2.513,+0.023] | [-2.567,+0.043] | -1.29 | 0.0645 |
| raw_model_p | value | p>cost | 10991 | 5329 | 0.5615 | -3.770 | [-4.802,-2.657] | [-4.772,-2.747] | -6.52 | 1.19e-12 |
| ensemble_selected_recal | value | p>cost | 686 | 669 | 0.5989 | -2.673 | [-6.073,+0.895] | [-6.157,+0.766] | -4.35 | 0.147 |

### 2026 (train seasons [2024, 2025], n_train=33461, test n=16972, games=5748, dates=147)

- Recalibrator chosen by training OOF Brier: **iso** (OOF Brier: raw 0.22645, platt 0.22644, iso 0.22588, beta 0.22636).

| predictor | mean p | Brier | log-loss | Brier diff vs anchor [game CI / date CI] | p (game) |
|---|---|---|---|---|---|
| raw_model_p | 0.6452 | 0.24134 | 0.67443 | +0.01460 [+0.01263,+0.01643] / [+0.01222,+0.01696] | 4.26e-47 |
| market_anchor | 0.5671 | 0.22674 | 0.63955 | — | — |
| lgb_offset | 0.5721 | 0.22773 | 0.64142 | +0.00099 [+0.00044,+0.00159] / [+0.00043,+0.00151] | 0.000817 |
| catboost_offset | 0.5726 | 0.22710 | 0.64017 | +0.00036 [+0.00006,+0.00068] / [+0.00002,+0.00067] | 0.024 |
| l2_logistic_offset | 0.5737 | 0.22687 | 0.63960 | +0.00013 [-0.00010,+0.00037] / [-0.00011,+0.00035] | 0.242 |
| ensemble_raw | 0.5728 | 0.22699 | 0.63987 | +0.00025 [-0.00006,+0.00056] / [-0.00007,+0.00054] | 0.123 |
| ensemble_platt | 0.5727 | 0.22698 | 0.63986 | +0.00024 [-0.00006,+0.00053] / [-0.00007,+0.00052] | 0.13 |
| ensemble_iso | 0.5726 | 0.22688 | 0.63964 | +0.00014 [-0.00010,+0.00040] / [-0.00011,+0.00038] | 0.307 |
| ensemble_beta | 0.5727 | 0.22691 | 0.63965 | +0.00016 [-0.00008,+0.00042] / [-0.00010,+0.00041] | 0.216 |
| ensemble_selected_recal | 0.5726 | 0.22688 | 0.63964 | +0.00014 [-0.00010,+0.00040] / [-0.00011,+0.00038] | 0.307 |

**Calibration gaps (hit - mean p)**

| predictor | bucket | n | mean p | hit | gap | gap CI game | gap CI date | p game |
|---|---|---|---|---|---|---|---|---|
| raw_model_p | 0.80-0.90 | 1277 | 0.8478 | 0.7635 | -0.0843 | [-0.1067,-0.0606] | [-0.1097,-0.0606] | 1.12e-12 |
| raw_model_p | 0.90+ | 1029 | 0.9476 | 0.9028 | -0.0448 | [-0.0645,-0.0274] | [-0.0627,-0.0258] | 9.17e-07 |
| market_anchor | 0.80-0.90 | 909 | 0.8505 | 0.8735 | +0.0230 | [+0.0011,+0.0453] | [+0.0005,+0.0453] | 0.0359 |
| market_anchor | 0.90+ | 751 | 0.9380 | 0.9601 | +0.0220 | [+0.0081,+0.0345] | [+0.0069,+0.0355] | 0.00192 |
| ensemble_raw | 0.80-0.90 | 956 | 0.8496 | 0.8316 | -0.0180 | [-0.0410,+0.0051] | [-0.0412,+0.0047] | 0.134 |
| ensemble_raw | 0.90+ | 985 | 0.9438 | 0.9513 | +0.0074 | [-0.0050,+0.0208] | [-0.0050,+0.0202] | 0.275 |
| ensemble_platt | 0.80-0.90 | 968 | 0.8498 | 0.8399 | -0.0099 | [-0.0321,+0.0127] | [-0.0341,+0.0128] | 0.4 |
| ensemble_platt | 0.90+ | 946 | 0.9433 | 0.9524 | +0.0091 | [-0.0049,+0.0220] | [-0.0031,+0.0219] | 0.185 |
| ensemble_iso | 0.80-0.90 | 853 | 0.8530 | 0.8464 | -0.0065 | [-0.0315,+0.0159] | [-0.0307,+0.0182] | 0.596 |
| ensemble_iso | 0.90+ | 960 | 0.9529 | 0.9521 | -0.0008 | [-0.0147,+0.0122] | [-0.0134,+0.0125] | 0.907 |
| ensemble_beta | 0.80-0.90 | 828 | 0.8498 | 0.8394 | -0.0104 | [-0.0354,+0.0144] | [-0.0377,+0.0150] | 0.412 |
| ensemble_beta | 0.90+ | 1035 | 0.9500 | 0.9478 | -0.0022 | [-0.0146,+0.0103] | [-0.0145,+0.0107] | 0.752 |
| ensemble_selected_recal | 0.80-0.90 | 853 | 0.8530 | 0.8464 | -0.0065 | [-0.0315,+0.0159] | [-0.0307,+0.0182] | 0.596 |
| ensemble_selected_recal | 0.90+ | 960 | 0.9529 | 0.9521 | -0.0008 | [-0.0147,+0.0122] | [-0.0134,+0.0125] | 0.907 |

**Fee-adjusted ROI (r = y - a - 0.07*a*(1-a); cents per $1 payout contract; ROI% on cost)**

Note: all-contract/family/side/line-type ROI is identical across predictors because the residual model rescores the same contract set; predictor differences appear in the threshold and value-filter rows.

| predictor | scope | subset | n | games | mean price | mean r (c) | r 95% CI game | r 95% CI date | ROI % | p game |
|---|---|---|---|---|---|---|---|---|---|---|
| ensemble_selected_recal | all | all | 16972 | 5748 | 0.5925 | -4.349 | [-5.143,-3.569] | [-5.077,-3.602] | -7.15 | 4.79e-27 |
| ensemble_selected_recal | family | ML | 5524 | 5524 | 0.7343 | -3.639 | [-4.775,-2.547] | [-4.641,-2.527] | -4.88 | 1.54e-10 |
| ensemble_selected_recal | family | SPREAD | 5714 | 5714 | 0.5242 | -5.215 | [-6.509,-3.898] | [-6.580,-3.794] | -9.63 | 3.16e-15 |
| ensemble_selected_recal | family | TOTAL | 5734 | 5734 | 0.5241 | -4.169 | [-5.595,-3.007] | [-5.325,-2.956] | -7.70 | 2.74e-10 |
| ensemble_selected_recal | side | YES | 11188 | 5283 | 0.6076 | -4.660 | [-5.698,-3.663] | [-5.530,-3.750] | -7.48 | 1.1e-19 |
| ensemble_selected_recal | side | NO | 5784 | 3602 | 0.5634 | -3.747 | [-5.162,-2.360] | [-5.240,-2.256] | -6.46 | 2.37e-07 |
| ensemble_selected_recal | line_type | main | 16972 | 5748 | 0.5925 | -4.349 | [-5.143,-3.569] | [-5.077,-3.602] | -7.15 | 4.79e-27 |
| raw_model_p | threshold | 0.80 | 2306 | 2215 | 0.8485 | -3.072 | [-4.672,-1.653] | [-4.511,-1.462] | -3.59 | 4.09e-05 |
| market_anchor | threshold | 0.80 | 1660 | 1660 | 0.9256 | -1.765 | [-3.097,-0.516] | [-3.201,-0.482] | -1.90 | 0.00961 |
| ensemble_selected_recal | threshold | 0.80 | 1813 | 1813 | 0.9169 | -1.969 | [-3.199,-0.566] | [-3.556,-0.671] | -2.14 | 0.00394 |
| raw_model_p | threshold | 0.90 | 1029 | 1027 | 0.9160 | -1.816 | [-3.706,-0.116] | [-3.348,-0.184] | -1.97 | 0.0383 |
| market_anchor | threshold | 0.90 | 751 | 751 | 0.9713 | -1.315 | [-2.725,-0.051] | [-2.822,+0.059] | -1.35 | 0.0642 |
| ensemble_selected_recal | threshold | 0.90 | 960 | 960 | 0.9615 | -1.199 | [-2.573,+0.109] | [-2.482,+0.157] | -1.24 | 0.0802 |
| raw_model_p | value | p>cost | 11384 | 5322 | 0.5709 | -4.569 | [-5.610,-3.593] | [-5.585,-3.512] | -7.78 | 1.65e-18 |
| ensemble_selected_recal | value | p>cost | 648 | 642 | 0.7364 | -4.245 | [-7.362,-1.278] | [-7.273,-1.038] | -5.68 | 0.00888 |

### 2027_KALSHI (train seasons [2024, 2025, 2026], n_train=50433, test n=51799, games=1707, dates=43)

- Recalibrator chosen by training OOF Brier: **iso** (OOF Brier: raw 0.22650, platt 0.22650, iso 0.22613, beta 0.22646).

| predictor | mean p | Brier | log-loss | Brier diff vs anchor [game CI / date CI] | p (game) |
|---|---|---|---|---|---|
| raw_model_p | 0.7590 | 0.16820 | 0.50896 | +0.01289 [+0.01056,+0.01511] / [+0.00968,+0.01617] | 2.41e-29 |
| market_anchor | 0.7633 | 0.15531 | 0.47865 | — | — |
| lgb_offset | 0.7781 | 0.15626 | 0.48303 | +0.00095 [+0.00055,+0.00130] / [+0.00064,+0.00125] | 1.69e-07 |
| catboost_offset | 0.7712 | 0.15590 | 0.48008 | +0.00059 [+0.00034,+0.00083] / [+0.00038,+0.00082] | 3.65e-06 |
| l2_logistic_offset | 0.7756 | 0.15602 | 0.48140 | +0.00071 [+0.00048,+0.00094] / [+0.00052,+0.00094] | 9.92e-10 |
| ensemble_raw | 0.7750 | 0.15594 | 0.48101 | +0.00063 [+0.00037,+0.00087] / [+0.00045,+0.00083] | 3.72e-07 |
| ensemble_platt | 0.7743 | 0.15590 | 0.48063 | +0.00059 [+0.00034,+0.00082] / [+0.00042,+0.00079] | 1.07e-06 |
| ensemble_iso | 0.7769 | 0.15617 | 0.48905 | +0.00087 [+0.00058,+0.00112] / [+0.00061,+0.00113] | 1.23e-10 |
| ensemble_beta | 0.7760 | 0.15610 | 0.48480 | +0.00079 [+0.00055,+0.00102] / [+0.00057,+0.00101] | 7.02e-11 |
| ensemble_selected_recal | 0.7769 | 0.15617 | 0.48905 | +0.00087 [+0.00058,+0.00112] / [+0.00061,+0.00113] | 1.23e-10 |

**Calibration gaps (hit - mean p)**

| predictor | bucket | n | mean p | hit | gap | gap CI game | gap CI date | p game |
|---|---|---|---|---|---|---|---|---|
| raw_model_p | 0.80-0.90 | 11265 | 0.8521 | 0.8458 | -0.0063 | [-0.0145,+0.0019] | [-0.0182,+0.0055] | 0.161 |
| raw_model_p | 0.90+ | 11507 | 0.9457 | 0.9245 | -0.0212 | [-0.0294,-0.0139] | [-0.0290,-0.0139] | 1.07e-07 |
| market_anchor | 0.80-0.90 | 8997 | 0.8494 | 0.8292 | -0.0202 | [-0.0293,-0.0112] | [-0.0297,-0.0110] | 1.53e-05 |
| market_anchor | 0.90+ | 17239 | 0.9539 | 0.9331 | -0.0208 | [-0.0268,-0.0152] | [-0.0281,-0.0141] | 5.45e-13 |
| ensemble_raw | 0.80-0.90 | 8816 | 0.8542 | 0.8175 | -0.0367 | [-0.0460,-0.0273] | [-0.0466,-0.0271] | 1.41e-14 |
| ensemble_raw | 0.90+ | 18485 | 0.9583 | 0.9286 | -0.0297 | [-0.0356,-0.0238] | [-0.0374,-0.0229] | 1.78e-24 |
| ensemble_platt | 0.80-0.90 | 8847 | 0.8541 | 0.8185 | -0.0357 | [-0.0452,-0.0261] | [-0.0458,-0.0260] | 1.07e-13 |
| ensemble_platt | 0.90+ | 18364 | 0.9580 | 0.9296 | -0.0284 | [-0.0344,-0.0228] | [-0.0363,-0.0216] | 8.37e-23 |
| ensemble_iso | 0.80-0.90 | 7283 | 0.8498 | 0.8174 | -0.0325 | [-0.0425,-0.0232] | [-0.0437,-0.0214] | 6.29e-11 |
| ensemble_iso | 0.90+ | 19256 | 0.9638 | 0.9262 | -0.0377 | [-0.0438,-0.0318] | [-0.0455,-0.0307] | 2.08e-38 |
| ensemble_beta | 0.80-0.90 | 7842 | 0.8540 | 0.8180 | -0.0360 | [-0.0449,-0.0268] | [-0.0471,-0.0257] | 1.37e-13 |
| ensemble_beta | 0.90+ | 19060 | 0.9628 | 0.9267 | -0.0361 | [-0.0422,-0.0304] | [-0.0438,-0.0295] | 1.88e-35 |
| ensemble_selected_recal | 0.80-0.90 | 7283 | 0.8498 | 0.8174 | -0.0325 | [-0.0425,-0.0232] | [-0.0437,-0.0214] | 6.29e-11 |
| ensemble_selected_recal | 0.90+ | 19256 | 0.9638 | 0.9262 | -0.0377 | [-0.0438,-0.0318] | [-0.0455,-0.0307] | 2.08e-38 |

**Fee-adjusted ROI (r = y - a - 0.07*a*(1-a); cents per $1 payout contract; ROI% on cost)**

Note: all-contract/family/side/line-type ROI is identical across predictors because the residual model rescores the same contract set; predictor differences appear in the threshold and value-filter rows.

| predictor | scope | subset | n | games | mean price | mean r (c) | r 95% CI game | r 95% CI date | ROI % | p game |
|---|---|---|---|---|---|---|---|---|---|---|
| ensemble_selected_recal | all | all | 51799 | 1707 | 0.7633 | -2.407 | [-3.006,-1.807] | [-3.170,-1.771] | -3.11 | 6.11e-15 |
| ensemble_selected_recal | family | ML | 3095 | 1584 | 0.7397 | -2.368 | [-4.440,-0.417] | [-4.319,-0.629] | -3.16 | 0.0184 |
| ensemble_selected_recal | family | SPREAD | 21130 | 1655 | 0.7785 | -2.291 | [-3.138,-1.421] | [-3.149,-1.479] | -2.91 | 7.47e-08 |
| ensemble_selected_recal | family | TOTAL | 27574 | 1660 | 0.7544 | -2.501 | [-3.300,-1.689] | [-3.476,-1.437] | -3.27 | 8.76e-09 |
| ensemble_selected_recal | side | YES | 20082 | 1706 | 0.7358 | -3.191 | [-4.394,-1.878] | [-4.784,-1.609] | -4.27 | 1.26e-06 |
| ensemble_selected_recal | side | NO | 31717 | 1705 | 0.7808 | -1.911 | [-2.779,-1.089] | [-2.828,-0.987] | -2.42 | 2.77e-05 |
| ensemble_selected_recal | line_type | main | 6115 | 1705 | 0.6161 | -2.770 | [-4.245,-1.429] | [-3.996,-1.401] | -4.39 | 0.000137 |
| ensemble_selected_recal | line_type | alt | 45684 | 1706 | 0.7830 | -2.359 | [-2.942,-1.797] | [-3.199,-1.666] | -2.98 | 5.73e-15 |
| raw_model_p | threshold | 0.80 | 22772 | 1697 | 0.9043 | -2.414 | [-3.117,-1.694] | [-3.362,-1.612] | -2.65 | 1.07e-11 |
| market_anchor | threshold | 0.80 | 26236 | 1695 | 0.9180 | -2.561 | [-3.179,-1.963] | [-3.286,-1.902] | -2.77 | 4.54e-17 |
| ensemble_selected_recal | threshold | 0.80 | 26539 | 1696 | 0.9163 | -2.516 | [-3.099,-1.921] | [-3.279,-1.854] | -2.73 | 1.61e-16 |
| raw_model_p | threshold | 0.90 | 11507 | 1682 | 0.9425 | -2.154 | [-2.951,-1.433] | [-2.835,-1.467] | -2.28 | 2.95e-08 |
| market_anchor | threshold | 0.90 | 17239 | 1693 | 0.9539 | -2.378 | [-2.978,-1.817] | [-3.104,-1.721] | -2.49 | 1.38e-16 |
| ensemble_selected_recal | threshold | 0.90 | 19256 | 1693 | 0.9464 | -2.375 | [-2.990,-1.793] | [-3.131,-1.698] | -2.50 | 3.3e-16 |
| raw_model_p | value | p>cost | 20314 | 1648 | 0.6434 | -2.278 | [-3.652,-0.921] | [-3.699,-0.823] | -3.47 | 0.00183 |
| ensemble_selected_recal | value | p>cost | 33775 | 1690 | 0.8199 | -2.366 | [-2.994,-1.712] | [-3.142,-1.657] | -2.86 | 1.65e-12 |

**2027 Kalshi sub-splits (NOV Nov 1-27 vs FWD Dec 1-16)**

| split | n | games | Brier anchor | Brier selected | Brier diff selected-anchor [game CI] | gap 90+ selected | ROI all selected % | ROI ML/SPREAD/TOTAL % |
|---|---|---|---|---|---|---|---|---|
| NOV | 35262 | 1157 | 0.15905 | 0.16005 | +0.00101 [+0.00064,+0.00134] | -0.0420 (n=12892) | -3.57 | ML:-4.67 / SPREAD:-3.63 / TOTAL:-3.41 |
| FWD | 16537 | 550 | 0.14734 | 0.14790 | +0.00057 [+0.00020,+0.00095] | -0.0290 (n=6364) | -2.15 | ML:-0.38 / SPREAD:-1.46 / TOTAL:-2.96 |

**2027 Kalshi ROI by family / main-vs-alt / YES-vs-NO for selected calibrated predictor**

| slice | n | mean price | mean r (c) | r 95% CI game | r 95% CI date | ROI % | p game |
|---|---|---|---|---|---|---|---|
| all:all | 51799 | 0.7633 | -2.407 | [-3.006,-1.807] | [-3.170,-1.771] | -3.11 | 6.11e-15 |
| family:ML | 3095 | 0.7397 | -2.368 | [-4.440,-0.417] | [-4.319,-0.629] | -3.16 | 0.0184 |
| family:SPREAD | 21130 | 0.7785 | -2.291 | [-3.138,-1.421] | [-3.149,-1.479] | -2.91 | 7.47e-08 |
| family:TOTAL | 27574 | 0.7544 | -2.501 | [-3.300,-1.689] | [-3.476,-1.437] | -3.27 | 8.76e-09 |
| side:YES | 20082 | 0.7358 | -3.191 | [-4.394,-1.878] | [-4.784,-1.609] | -4.27 | 1.26e-06 |
| side:NO | 31717 | 0.7808 | -1.911 | [-2.779,-1.089] | [-2.828,-0.987] | -2.42 | 2.77e-05 |
| line_type:main | 6115 | 0.6161 | -2.770 | [-4.245,-1.429] | [-3.996,-1.401] | -4.39 | 0.000137 |
| line_type:alt | 45684 | 0.7830 | -2.359 | [-2.942,-1.797] | [-3.199,-1.666] | -2.98 | 5.73e-15 |

## 4. Multiplicity correction (BH / Holm)

- Total inference tests: 206.
- Tests with BH global q<=0.05 by metric: Brier diff = 14, ROI = 85, calibration gap = 28.
- ROI tests with positive point estimate and both game/date 95% CI lower bounds > 0: **0**.

### All ROI tests on the 2027 Kalshi forward set (selected recalibrated predictor)

| slice | n | mean r (c) | ROI % | r CI game | r CI date | p game | q BH (metric) | q BH (global) |
|---|---|---|---|---|---|---|---|---|
| all:all|ensemble_selected_recal | 51799 | -2.407 | -3.11 | [-3.006,-1.807] | [-3.170,-1.771] | 6.11e-15 | 1.94e-14 | 2.62e-14 |
| family:ML|ensemble_selected_recal | 3095 | -2.368 | -3.16 | [-4.440,-0.417] | [-4.319,-0.629] | 0.0184 | 0.0201 | 0.0277 |
| family:SPREAD|ensemble_selected_recal | 21130 | -2.291 | -2.91 | [-3.138,-1.421] | [-3.149,-1.479] | 7.47e-08 | 1.32e-07 | 1.81e-07 |
| family:TOTAL|ensemble_selected_recal | 27574 | -2.501 | -3.27 | [-3.300,-1.689] | [-3.476,-1.437] | 8.76e-09 | 1.68e-08 | 2.26e-08 |
| side:YES|ensemble_selected_recal | 20082 | -3.191 | -4.27 | [-4.394,-1.878] | [-4.784,-1.609] | 1.26e-06 | 1.82e-06 | 2.53e-06 |
| side:NO|ensemble_selected_recal | 31717 | -1.911 | -2.42 | [-2.779,-1.089] | [-2.828,-0.987] | 2.77e-05 | 3.64e-05 | 5e-05 |
| line_type:main|ensemble_selected_recal | 6115 | -2.770 | -4.39 | [-4.245,-1.429] | [-3.996,-1.401] | 0.000137 | 0.00017 | 0.000237 |
| line_type:alt|ensemble_selected_recal | 45684 | -2.359 | -2.98 | [-2.942,-1.797] | [-3.199,-1.666] | 5.73e-15 | 1.94e-14 | 2.62e-14 |
| threshold:0.80|ensemble_selected_recal | 26539 | -2.516 | -2.73 | [-3.099,-1.921] | [-3.279,-1.854] | 1.61e-16 | 7.8e-16 | 8.73e-16 |
| threshold:0.90|ensemble_selected_recal | 19256 | -2.375 | -2.50 | [-2.990,-1.793] | [-3.131,-1.698] | 3.3e-16 | 1.52e-15 | 1.74e-15 |
| value:p>cost|ensemble_selected_recal | 33775 | -2.366 | -2.86 | [-2.994,-1.712] | [-3.142,-1.657] | 1.65e-12 | 4.75e-12 | 6.08e-12 |
| split:FWD|ensemble_selected_recal | 16537 | -1.686 | -2.15 | [-2.698,-0.675] | [-2.706,-0.891] | 0.00116 | 0.00143 | 0.00195 |
| split:NOV|ensemble_selected_recal | 35262 | -2.746 | -3.57 | [-3.426,-2.023] | [-3.656,-1.895] | 6.44e-13 | 1.98e-12 | 2.5e-12 |

## 5. Counterarguments and confidence

- **Counterargument 1: the dataset already selects model-favoured sides.** Both historical main contracts and Kalshi legs are pre-selected at model p >= 0.50, so ROI tests measure the cost of taking the model side, not the full action space. A residual model can still fail to create value because the anchor is a sharp closing/ask price.
- **Counterargument 2: historical training vs 2027 Kalshi test domain shift.** Training rows are historical main closing-line contracts (de-vig anchor) from 2024-2026; the 2027 test is mostly Kalshi alt rungs with ask anchors and high p. The residual model sees no alt-line or Kalshi-specific patterns in training. This makes the 2027 test a hard out-of-domain test, not a matched-sample comparison.
- **Counterargument 3: feature information is modest and partly model-derived.** `raw_margin`, `raw_total`, `predicted_tempo` are pre-game model outputs; efficiency/tempo signals are already in the model p and therefore mostly in the anchor disagreement. The ensemble may learn calibration shrinkage rather than new information.
- **Counterargument 4: multiple testing.** 113 ROI and 114 Brier BH survivors from the parent study are all in the **negative/losing** direction on both metrics. Survivors are not evidence of edge; they are statistically significant evidence of model-vs-market miscalibration and negative ROI.
- **Confidence:** **high** that the 113 surviving ROI filters are negative, not positive (all point estimates negative, none positive in 120 tests, and the four-season common filters are negative in every season). **Moderate-to-high** that no market-anchored residual ensemble creates positive fee-adjusted ROI on these contracts; low-ish for the exact size of the 2027 Kalshi residual correction because of the domain shift and the fact that Kalshi asks include a spread and fees.
- **What could overturn this:** a different anchor (e.g., executable bid/ask midpoint or a sharper market), or a new feature source not derived from the same model (injury/news/line-movement), or a forward test on a matched Kalshi main+alt sample that shows a residual edge after fees with pre-registered thresholds.

## 6. Verdict

- Any positive fee-adjusted ROI test with both game- and date-clustered 95% CI lower bounds > 0 across all evaluated splits/slices: **False**.
- 2027 Kalshi selected ensemble vs market ask Brier diff: +0.00087 (game CI [+0.00058,+0.00112], date CI [+0.00061,+0.00113], p=1.23e-10).
- 2027 Kalshi selected ensemble all-legs fee ROI: -3.11% (r -2.407 c, game CI [-3.006,-1.807], date CI [-3.170,-1.771]).
- The market anchor (de-vig close / Kalshi ask) is the best Brier and log-loss predictor in every held-out season; the residual ensemble improves on the raw model but never beats the anchor OOS. In 2027 the best recalibrator OOS was Platt (Brier diff +0.00059) and the OOF-selected isotonic was +0.00087; all are worse than the ask.
- **Verdict: NO EDGE.** The parent study's 113 ROI and 114 Brier survivors are negative-result survivors (losing ROI / model worse than market), and the strict market-anchored residual ensemble does not produce a verified positive fee-adjusted edge. The useful output is the negative audit and the calibration/risk characterization, not a betting signal.

## 7. Files produced

- `fbq004_ncaab_residual_ensemble.py` — this analysis script.
- `fbq004_main_contracts.parquet` — cached 2024-2026 main closing-line contracts with features.
- `fbq004_ncaab_residual_ensemble.json` — full numeric results, audit, tests.
- `fbq004_ncaab_residual_ensemble.md` — this report.
- `MASTER_FINDINGS.md` — appended 5-line summary.
