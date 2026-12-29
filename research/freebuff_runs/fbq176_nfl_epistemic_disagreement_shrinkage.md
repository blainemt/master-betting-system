# FBQ-176: NFL multi-family disagreement shrinkage follow-up to FBQ-161

**Study:** FBQ-176 | **Pillar:** models_features | **Parent study:** FBQ-161 | **Date:** 2026-12-21 | **Verdict:** DEPLOYABLE FIX

## 1. Hypothesis

FBQ-161 found NFL disagreement shrinkage (`p_side - k*sigma_ens > ask + fee`) improved post-fee proxy ROI monotonically in k (pooled k20 0.1476) while NBA stayed negative. FBQ-176 tests whether that NFL effect holds on refit ensembles across walk-forward folds and is not an artifact of proxy pricing or selection, and whether disagreement shrinkage improves the proper score (Brier and log-loss) of the ensemble probability forecast itself versus the frozen unshrunk FBQ-161 baseline.

## 2. Data

- **NFL panel:** `fs_nfl_contracts_features.parquet`, 41038 rows, 561 games, 145 dates (2023-09-07 to 2026-01-04); seasons {'2023': 12629, '2024': 13825, '2025': 14584}; hit rate 0.4796; mean market p 0.4872; 87 leak-free features. All asks are sportsbook/consensus implied-probability PROXIES (`1/over_decimal`, `1/under_decimal`).
- Excluded dates 2026-11-28 and 2026-11-29 from all fitting and evaluation.
- NFL leakage exclusion: only strictly lagged (`*_last`, `*_ewm5`, `*_ewm10`, `*_ma3`, `*_prior`) and pregame context columns; no same-game snap/target/route/air-yard columns or actuals.
- **Real-ask NFL rows available locally:** 0. `fs_parlay_forward_legs.parquet` sports = {'NCAAB': 51051, 'NBA': 7280, 'NHL': 1483} (no NFL); `fs_parlay_scored_nfl.parquet` `price_source` all `book_contract`. Proxy vs real labels therefore cannot be compared; the real-ask label check is not possible with local data.

## 3. Folds

Strict season-by-season walk-forward, zero gid overlap, earliest 70% of train dates fit the four families and latest 30% fit a single intercept-only calibrator. Hyperparameters and shrinkage variants fixed before test-season scoring.

- **NFL F1:** train ['2023'] -> test 2024; n_train=12629, n_fit=10174, n_cal=2455, n_test=13825; cut=2023-12-07; best cal family=cat; train median sigma=0.1341; test mean sigma=0.1362; shared gids=0.
- **NFL F2:** train ['2023', '2024'] -> test 2025; n_train=26454, n_fit=18971, n_cal=7483, n_test=14584; cut=2024-10-28; best cal family=xgb; train median sigma=0.1259; test mean sigma=0.1292; shared gids=0.
- **NFL F3:** train 2023..2025 -> test 2026-27 is NOT available locally (no 2026-27 NFL rows in any local panel); reported as missing/INCONCLUSIVE for that fold.

## 4. Proper-score results (over event; paired delta = challenger - baseline, negative = challenger better)

| Slice | Variant | Brier | Log-loss | dBrier (chal - base; gid CI, date CI) | dLogLoss (chal - base; gid CI, date CI) | BH q (gid,date brier/logloss) |
|---|---|---|---|---|---|---|
| F1 | B_ens | 0.2503 | 0.6973 | NA | NA | NA |
| F1 | C_shr_mkt_k05 | 0.2485 | 0.6928 | -0.00180 [-0.00209, -0.00154], [-0.00206, -0.00153] | -0.00445 [-0.00513, -0.00382], [-0.00508, -0.00378] | 0.0024, 0.0024 / 0.0024, 0.0024 |
| F1 | C_shr_mkt_k10 | 0.2468 | 0.6888 | -0.00347 [-0.00405, -0.00295], [-0.00398, -0.00293] | -0.00851 [-0.00988, -0.00726], [-0.00976, -0.00717] | 0.0024, 0.0024 / 0.0024, 0.0024 |
| F1 | C_shr_mkt_k20 | 0.2439 | 0.6819 | -0.00636 [-0.00756, -0.00532], [-0.00740, -0.00523] | -0.01539 [-0.01814, -0.01294], [-0.01788, -0.01275] | 0.0024, 0.0024 / 0.0024, 0.0024 |
| F1 | C_shr_half_k05 | 0.2488 | 0.6934 | -0.00147 [-0.00172, -0.00126], [-0.00170, -0.00123] | -0.00384 [-0.00449, -0.00329], [-0.00444, -0.00323] | 0.0024, 0.0024 / 0.0024, 0.0024 |
| F1 | C_shr_half_k10 | 0.2476 | 0.6903 | -0.00268 [-0.00315, -0.00228], [-0.00311, -0.00222] | -0.00695 [-0.00819, -0.00593], [-0.00808, -0.00580] | 0.0024, 0.0024 / 0.0024, 0.0024 |
| F1 | C_shr_half_k20 | 0.2458 | 0.6857 | -0.00453 [-0.00539, -0.00381], [-0.00530, -0.00371] | -0.01163 [-0.01382, -0.00977], [-0.01359, -0.00953] | 0.0024, 0.0024 / 0.0024, 0.0024 |
| F1 | market | 0.2413 | 0.6752 | NA | NA | NA |
| F2 | B_ens | 0.2505 | 0.6950 | NA | NA | NA |
| F2 | C_shr_mkt_k05 | 0.2491 | 0.6917 | -0.00142 [-0.00169, -0.00115], [-0.00168, -0.00118] | -0.00333 [-0.00398, -0.00269], [-0.00394, -0.00278] | 0.0024, 0.0024 / 0.0024, 0.0024 |
| F2 | C_shr_mkt_k10 | 0.2478 | 0.6887 | -0.00272 [-0.00326, -0.00218], [-0.00324, -0.00224] | -0.00632 [-0.00762, -0.00505], [-0.00754, -0.00523] | 0.0024, 0.0024 / 0.0024, 0.0024 |
| F2 | C_shr_mkt_k20 | 0.2456 | 0.6838 | -0.00493 [-0.00602, -0.00382], [-0.00597, -0.00400] | -0.01127 [-0.01382, -0.00875], [-0.01362, -0.00916] | 0.0024, 0.0024 / 0.0024, 0.0024 |
| F2 | C_shr_half_k05 | 0.2493 | 0.6921 | -0.00125 [-0.00151, -0.00101], [-0.00148, -0.00105] | -0.00298 [-0.00359, -0.00240], [-0.00351, -0.00249] | 0.0024, 0.0024 / 0.0024, 0.0024 |
| F2 | C_shr_half_k10 | 0.2482 | 0.6897 | -0.00227 [-0.00274, -0.00182], [-0.00269, -0.00188] | -0.00535 [-0.00650, -0.00427], [-0.00636, -0.00444] | 0.0024, 0.0024 / 0.0024, 0.0024 |
| F2 | C_shr_half_k20 | 0.2467 | 0.6862 | -0.00380 [-0.00464, -0.00299], [-0.00455, -0.00310] | -0.00885 [-0.01085, -0.00695], [-0.01063, -0.00726] | 0.0024, 0.0024 / 0.0024, 0.0024 |
| F2 | market | 0.2477 | 0.6885 | NA | NA | NA |
| pooled | B_ens | 0.2504 | 0.6961 | NA | NA | NA |
| pooled | C_shr_mkt_k05 | 0.2488 | 0.6923 | -0.00161 [-0.00181, -0.00142], [-0.00179, -0.00141] | -0.00388 [-0.00435, -0.00342], [-0.00432, -0.00342] | 0.0024, 0.0024 / 0.0024, 0.0024 |
| pooled | C_shr_mkt_k10 | 0.2473 | 0.6887 | -0.00309 [-0.00349, -0.00271], [-0.00345, -0.00269] | -0.00739 [-0.00833, -0.00647], [-0.00828, -0.00647] | 0.0024, 0.0024 / 0.0024, 0.0024 |
| pooled | C_shr_mkt_k20 | 0.2448 | 0.6829 | -0.00563 [-0.00644, -0.00487], [-0.00634, -0.00484] | -0.01327 [-0.01516, -0.01145], [-0.01505, -0.01143] | 0.0024, 0.0024 / 0.0024, 0.0024 |
| pooled | C_shr_half_k05 | 0.2491 | 0.6927 | -0.00136 [-0.00153, -0.00119], [-0.00152, -0.00119] | -0.00340 [-0.00382, -0.00299], [-0.00382, -0.00298] | 0.0024, 0.0024 / 0.0024, 0.0024 |
| pooled | C_shr_half_k10 | 0.2479 | 0.6900 | -0.00247 [-0.00278, -0.00215], [-0.00277, -0.00216] | -0.00613 [-0.00692, -0.00536], [-0.00693, -0.00535] | 0.0024, 0.0024 / 0.0024, 0.0024 |
| pooled | C_shr_half_k20 | 0.2463 | 0.6859 | -0.00415 [-0.00471, -0.00359], [-0.00470, -0.00360] | -0.01020 [-0.01157, -0.00882], [-0.01162, -0.00882] | 0.0024, 0.0024 / 0.0024, 0.0024 |
| pooled | market | 0.2446 | 0.6820 | NA | NA | NA |

## 5. ROI rules (post-fee, proxy asks; pooled and per fold)

| Slice | Rule | n | Hit | Mean ask | ROI | gid 95% CI | date 95% CI | delta vs k0 gid CI | delta vs k0 date CI |
|---|---|---|---|---|---|---|---|---|---|
| F1 | R_ens_k00 | 10380 | 0.5442 | 0.5340 | -0.0176 | [-0.0507, 0.0186] | [-0.0492, 0.0165] | [NA, NA] | [NA, NA] |
| F1 | R_ens_k05 | 6430 | 0.5613 | 0.5357 | 0.0102 | [-0.0345, 0.0531] | [-0.0275, 0.0512] | [0.0071, 0.0491] | [0.0078, 0.0478] |
| F1 | R_ens_k10 | 3982 | 0.5834 | 0.5389 | 0.0440 | [-0.0065, 0.0971] | [-0.0101, 0.1037] | [0.0256, 0.0975] | [0.0263, 0.1030] |
| F1 | R_ens_k20 | 1704 | 0.6491 | 0.5410 | 0.1572 | [0.0751, 0.2335] | [0.0701, 0.2423] | [0.1033, 0.2376] | [0.1012, 0.2476] |
| F1 | R_lowdis | 5585 | 0.5810 | 0.5537 | 0.0131 | [-0.0282, 0.0569] | [-0.0273, 0.0603] | [0.0040, 0.0564] | [0.0058, 0.0585] |
| F2 | R_ens_k00 | 11045 | 0.5573 | 0.5327 | 0.0082 | [-0.0217, 0.0378] | [-0.0186, 0.0342] | [NA, NA] | [NA, NA] |
| F2 | R_ens_k05 | 6760 | 0.5794 | 0.5335 | 0.0468 | [0.0078, 0.0857] | [0.0112, 0.0785] | [0.0141, 0.0624] | [0.0185, 0.0567] |
| F2 | R_ens_k10 | 4057 | 0.6059 | 0.5338 | 0.0941 | [0.0438, 0.1465] | [0.0449, 0.1405] | [0.0491, 0.1251] | [0.0450, 0.1220] |
| F2 | R_ens_k20 | 1586 | 0.6721 | 0.5343 | 0.2125 | [0.1394, 0.2869] | [0.1298, 0.2724] | [0.1355, 0.2669] | [0.1268, 0.2621] |
| F2 | R_lowdis | 5444 | 0.5911 | 0.5369 | 0.0615 | [0.0193, 0.1024] | [0.0137, 0.1020] | [0.0220, 0.0828] | [0.0203, 0.0837] |
| pooled | R_ens_k00 | 21425 | 0.5509 | 0.5334 | -0.0043 | [-0.0272, 0.0190] | [-0.0255, 0.0173] | [NA, NA] | [NA, NA] |
| pooled | R_ens_k05 | 13190 | 0.5706 | 0.5346 | 0.0289 | [0.0003, 0.0576] | [0.0009, 0.0564] | [0.0167, 0.0490] | [0.0188, 0.0475] |
| pooled | R_ens_k10 | 8039 | 0.5947 | 0.5363 | 0.0692 | [0.0326, 0.1080] | [0.0307, 0.1051] | [0.0470, 0.1002] | [0.0472, 0.1004] |
| pooled | R_ens_k20 | 3290 | 0.6602 | 0.5378 | 0.1837 | [0.1300, 0.2346] | [0.1231, 0.2375] | [0.1406, 0.2327] | [0.1373, 0.2340] |
| pooled | R_lowdis | 11029 | 0.5860 | 0.5454 | 0.0366 | [0.0104, 0.0664] | [0.0046, 0.0690] | [0.0231, 0.0616] | [0.0189, 0.0612] |

## 6. Stability of ROI rules pooled OOS (by week, market, price band)

| Dimension | Cell | n rows | n sel k00 | ROI k00 | n sel k10 | ROI k10 | n sel k20 | ROI k20 |
|---|---|---|---|---|---|---|---|---|
| stability | week_1_6 | 9981 | 7415 | 0.0017 | 2879 | 0.0695 | 1223 | 0.2107 |
| stability | week_7_12 | 9275 | 6979 | -0.0148 | 2687 | 0.0845 | 1171 | 0.1992 |
| stability | week_13_18 | 9153 | 7031 | -0.0002 | 2473 | 0.0522 | 896 | 0.1266 |
| stability | market_player_reception_yds | 14671 | 11110 | -0.0108 | 4028 | 0.0632 | 1570 | 0.1742 |
| stability | market_player_receptions | 6634 | 4870 | 0.0085 | 1719 | 0.0860 | 690 | 0.1869 |
| stability | market_player_rush_yds | 7104 | 5445 | -0.0025 | 2292 | 0.0668 | 1030 | 0.1960 |
| stability | ask_lt050 | 3717 | 2691 | 0.0090 | 890 | 0.1330 | 347 | 0.3257 |
| stability | ask_050_060 | 21834 | 16714 | -0.0057 | 6385 | 0.0653 | 2615 | 0.1860 |
| stability | ask_ge060 | 2858 | 2020 | -0.0058 | 764 | 0.0481 | 328 | 0.0744 |

## 7. 2026-27 YTD / Dec 2026 real-ask forward check

Forward panel `fs_parlay_forward_legs.parquet (2026-27 NBA/NCAAB/NHL real Kalshi asks)` has sports {'NCAAB': 51051, 'NBA': 7280, 'NHL': 1483} and **0 NFL rows**. No 2026-27 NFL feature panel exists locally, so the F3 / 2026-27 YTD test and the Dec 1-16 2026 real-ask sanity check cannot be run for NFL. Proxy vs real labels cannot be compared.

## 8. Multiplicity

BH and Holm over 126 tests (all probability paired deltas x metric x cluster x slices + all ROI rules + paired ROI deltas x slices): min p=0.0010, min BH q=0.0024, min Holm p=0.1259, BH-significant=114, Holm-significant=0.

## 9. Verdict

**DEPLOYABLE FIX.** Deployable-fix gate passing challengers: C_shr_mkt_k05, C_shr_mkt_k10, C_shr_mkt_k20, C_shr_half_k05, C_shr_half_k10, C_shr_half_k20. EDGE gate: impossible (all asks are proxies and zero NFL real-ask rows exist locally). Blind recompute (NFL_pooled_C_shr_mkt_k10): PROMOTE_OK.

## 10. Why it worked or failed

- C_shr_mkt_k05: F1 pass=True, F2 pass=True, pooled pass=True.
- C_shr_mkt_k10: F1 pass=True, F2 pass=True, pooled pass=True.
- C_shr_mkt_k20: F1 pass=True, F2 pass=True, pooled pass=True.
- C_shr_half_k05: F1 pass=True, F2 pass=True, pooled pass=True.
- C_shr_half_k10: F1 pass=True, F2 pass=True, pooled pass=True.
- C_shr_half_k20: F1 pass=True, F2 pass=True, pooled pass=True.
- Pooled ROI by rule: R_ens_k00=-0.0043, R_ens_k05=0.0289, R_ens_k10=0.0692, R_ens_k20=0.1837, R_lowdis=0.0366.
- Forward/NFL real-ask: 0 rows; proxy-only labels.

## 11. Why it missed / Next hypothesis:

Why it missed: not applicable to the proper-score gate — all six preregistered shrinkage challengers improved Brier and log-loss in F1, F2 and pooled with both clustered CIs entirely below 0 and BH q <= 0.05. What is missing is executable evidence: NFL has zero real-ask rows locally, so proxy ROI cannot earn EDGE, and the F3 2026-27 fold cannot be run.

Next hypothesis: test an NFL-specific shrinkage calibrated in an inner walk-forward loop and check whether the proper-score gain and the proxy ROI shrinkage effect survive on real Kalshi NFL asks once such a panel is collected.

## 12. Limitations

- Historical NFL asks are sportsbook/consensus implied-probability proxies, not executable Kalshi asks.
- No 2026-27 NFL rows locally; F3 and Dec 2026 real-ask check for NFL cannot run.
- The residual-over-market-logit MLP family is an approximation (no native offset).

## 13. Five-line summary

1. OOS metric: headline NFL pooled primary challenger `C_shr_mkt_k10` Brier=0.24732, log-loss=0.68875, n=28409; baseline `B_ens` Brier=0.25041, log-loss=0.69613.
2. 95% CI pooled paired delta: Brier gid [-0.00349, -0.00271], date [-0.00345, -0.00269]; log-loss gid [-0.00833, -0.00647], date [-0.00828, -0.00647].
3. Mechanism: four leak-free calibrated model families produce sigma_ens; disagreement shrinks the ensemble logit toward the market or toward 0.5, and also filters abstention before ask+fee.
4. Verdict: DEPLOYABLE FIX; all asks are proxies, no NFL real-ask rows locally; blind recompute PROMOTE_OK.
5. Artifacts: `fbq176_nfl_epistemic_disagreement_shrinkage.py`, `fbq176_nfl_epistemic_disagreement_shrinkage.json`, `fbq176_nfl_epistemic_disagreement_shrinkage.md`, and `fbq176_nfl_epistemic_disagreement_shrinkage_preds.csv`; compact eval JSONs in `fbq176_work/eval/`.
