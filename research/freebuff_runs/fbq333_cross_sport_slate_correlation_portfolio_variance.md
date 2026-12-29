# FBQ-333 — Cross-Sport Same-Date Residual Correlation Audit (NBA x NHL x NFL) & Multi-Sport Portfolio Variance / Small-Bankroll Ruin Reduction ($10-$100)

**Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False); seed=3332026, B=1000, generated=2026-12-23T08:45:41.

## 0. Data audit & protocol
- Inputs read-only: `research/freebuff_runs/fs_parlay_legs.parquet`, `research/freebuff_runs/fs_parlay_forward_legs.parquet`, `data/real_kalshi_combos.jsonl (read-only)`; SQLite opened: False.
- Excluded dates (mm-dd) 11-28 and 11-29: 9193 rows. Three-sport rows before dedupe: 881685; after dedupe: 748514 ({'NBA': 697682, 'NHL': 10051, 'NFL': 40781}).
- **Mirror duplication artifact:** NHL and NFL contain exact YES/NO mirrors with complementary fair and hit; pooling both sides forces per-date residual sums to zero and biases same-date correlation toward 0. Dedupe removes this artifact. Before dedupe, both-side keys: NBA=73146, NHL=10051 / 10051, NFL=40781 / 40781.
- Dedupe rule: one row per (gid, player_key, market, line); prefer side=YES when a mirrored YES/NO pair exists.
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 Dec-2026 zero-refit sanity.
  - F1: gid overlap=0, date overlap=0, n_test_legs=259060, n_test_dates=190.
  - F2: gid overlap=0, date overlap=0, n_test_legs=249722, n_test_dates=188.

## 1. Same-date outcome residual correlation (e = hit - fair)

Estimator: ANOVA pair covariance over same-date leg pairs, normalized by residual variance. Within-sport is cross-game (same gid pairs excluded); cross-sport pairs are inherently cross-game. 95% CIs: B=1000 date-clustered and gid-clustered bootstrap.

| Season | Quantity | Point | Date-clustered 95% CI | Gid-clustered 95% CI |
|---|---|---:|---|---|
| 2023-24 | NBA | +0.00150 | [-0.0008, +0.0148] | [+0.0016, +0.0032] |
| 2023-24 | NHL | +0.02356 | [-0.0149, +0.2403] | [+0.0193, +0.0590] |
| 2023-24 | NFL | +0.00567 | [-0.0054, +0.1448] | [+0.0047, +0.0201] |
| 2023-24 | NBA-NHL | +0.00251 | [-0.0211, +0.0382] | [-0.0019, +0.0073] |
| 2023-24 | NBA-NFL | -0.00027 | [-0.0178, +0.0159] | [-0.0042, +0.0036] |
| 2023-24 | NHL-NFL | +0.00066 | [-0.0810, +0.0618] | [-0.0260, +0.0304] |
| 2023-24 | mean_within_minus_mean_cross | +0.00928 | [-0.0051, +0.0985] | [+0.0039, +0.0282] |
| 2024-25 | NBA | +0.00139 | [-0.0007, +0.0105] | [+0.0017, +0.0030] |
| 2024-25 | NHL | +0.02521 | [-0.0180, +0.2290] | [+0.0221, +0.0681] |
| 2024-25 | NFL | +0.00906 | [-0.0054, +0.1706] | [+0.0065, +0.0254] |
| 2024-25 | NBA-NHL | +0.00193 | [-0.0214, +0.0216] | [-0.0025, +0.0061] |
| 2024-25 | NBA-NFL | +0.00069 | [-0.0194, +0.0060] | [-0.0024, +0.0035] |
| 2024-25 | NHL-NFL | +0.01464 | [-0.0657, +0.0787] | [-0.0116, +0.0481] |
| 2024-25 | mean_within_minus_mean_cross | +0.00613 | [-0.0074, +0.1128] | [+0.0018, +0.0251] |
| 2025-26 | NBA | +0.00103 | [-0.0006, +0.0123] | [+0.0013, +0.0027] |
| 2025-26 | NHL | +0.02137 | [-0.0159, +0.2039] | [+0.0179, +0.0614] |
| 2025-26 | NFL | +0.00559 | [-0.0042, +0.1368] | [+0.0051, +0.0186] |
| 2025-26 | NBA-NHL | +0.00138 | [-0.0295, +0.0219] | [-0.0023, +0.0050] |
| 2025-26 | NBA-NFL | +0.00122 | [-0.0035, +0.0314] | [-0.0019, +0.0048] |
| 2025-26 | NHL-NFL | +0.00189 | [-0.1123, +0.0437] | [-0.0202, +0.0231] |
| 2025-26 | mean_within_minus_mean_cross | +0.00783 | [-0.0063, +0.1388] | [+0.0054, +0.0258] |

Key pairwise tests (within mean minus cross), date-clustered:
- 2024-25 NBA vs NHL: +0.01136 CI_date=[-0.0089, +0.1169] p_date=0.7317; p_gid=0.001
- 2024-25 NBA vs NFL: +0.00454 CI_date=[-0.0029, +0.1121] p_date=0.5517; p_gid=0.001
- 2024-25 NHL vs NFL: +0.00249 CI_date=[-0.0108, +0.1734] p_date=0.5556; p_gid=0.414
- 2025-26 NBA vs NHL: +0.00982 CI_date=[-0.0079, +0.1206] p_date=0.8354; p_gid=0.001
- 2025-26 NBA vs NFL: +0.00210 CI_date=[-0.0033, +0.0984] p_date=0.7143; p_gid=0.018
- 2025-26 NHL vs NFL: +0.01158 CI_date=[-0.0101, +0.2614] p_date=0.7059; p_gid=0.066

## 2. Cross-sport K=2/K=3 bundles vs same-sport cross-game bundles

Bundle stats at H=0.7705 (least-markup ticket comparisons use the same H). Prices: fill = clip(prod_ask/H, 0.001, 0.999), taker fee `ceil(0.07*p*(1-p)*100)/100`, maker stress `ceil(0.0175*p*(1-p)*100)/100`.

### F1 test season 2024-25

| Type | n | dates | mean prod_fair | mean hit | calib gap | lift | ROI taker | ROI maker | var(resid) | excess var | q95 abs resid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| cross_K2_NBA_NFL | 870 | 29 | 0.3781 | 0.3575 | -0.0206 | 0.9455 | -0.3434 | -0.3303 | 0.21322 | -0.01411 | 0.6830 |
| cross_K2_NBA_NHL | 2460 | 82 | 0.3790 | 0.3638 | -0.0151 | 0.9600 | -0.3286 | -0.3150 | 0.20972 | -0.01869 | 0.6831 |
| cross_K2_NHL_NFL | 540 | 18 | 0.2372 | 0.2222 | -0.0150 | 0.9367 | -0.3924 | -0.3752 | 0.16205 | -0.01793 | 0.7742 |
| cross_K3_NBA2_NFL | 658 | 22 | 0.2920 | 0.2599 | -0.0321 | 0.8901 | -0.4025 | -0.3883 | 0.17449 | -0.02290 | 0.7403 |
| cross_K3_NBA2_NHL | 1915 | 64 | 0.2977 | 0.2794 | -0.0183 | 0.9384 | -0.3525 | -0.3358 | 0.18589 | -0.01799 | 0.7370 |
| cross_K3_NFL2_NBA | 420 | 14 | 0.1849 | 0.1810 | -0.0039 | 0.9787 | -0.3818 | -0.3637 | 0.13724 | -0.01057 | 0.7828 |
| cross_K3_NFL2_NHL | 240 | 8 | 0.1193 | 0.1500 | +0.0307 | 1.2576 | -0.2772 | -0.2576 | 0.11605 | +0.01332 | 0.7854 |
| cross_K3_all3 | 420 | 14 | 0.1878 | 0.1952 | +0.0075 | 1.0398 | -0.3530 | -0.3309 | 0.14362 | -0.00287 | 0.7610 |
| same_K2_NBA | 4019 | 134 | 0.6085 | 0.6031 | -0.0053 | 0.9912 | -0.2480 | -0.2414 | 0.20079 | -0.00609 | 0.7043 |
| same_K2_NFL | 690 | 23 | 0.2377 | 0.2043 | -0.0333 | 0.8597 | -0.4494 | -0.4343 | 0.14919 | -0.02964 | 0.7316 |
| same_K3_NBA | 2454 | 90 | 0.4664 | 0.4658 | -0.0006 | 0.9986 | -0.2686 | -0.2569 | 0.21107 | -0.01044 | 0.6959 |
| same_K3_NFL | 540 | 18 | 0.1162 | 0.1222 | +0.0060 | 1.0516 | -0.3587 | -0.3423 | 0.10433 | +0.00163 | 0.7382 |

Cross-sport minus same-sport paired date-cluster comparisons (date-bootstrap 95% CI):

| Comparison | Metric | Diff | 95% CI | p | dates |
|---|---|---:|---|---:|---:|
| cross_K2_NBA_NHL_minus_same_K2_NBA|mean_resid | | -0.00978 | [-0.0433, +0.0204] | 0.546 | 64 |
| cross_K2_NBA_NHL_minus_same_K2_NBA|mean_roi_taker | | -0.07755 | [-0.1397, -0.0163] | 0.008 | 64 |
| cross_K2_NBA_NHL_minus_same_K2_NBA|var_resid | | +0.01128 | [-0.0027, +0.0252] | 0.116 | 64 |
| cross_K2_NBA_NHL_minus_same_K2_NBA|excess_var | | -0.01328 | [-0.0257, -0.0010] | 0.042 | 64 |
| cross_K2_NBA_NFL_minus_same_K2_NBA|mean_resid | | -0.04014 | [-0.0966, +0.0251] | 0.214 | 22 |
| cross_K2_NBA_NFL_minus_same_K2_NBA|mean_roi_taker | | -0.13267 | [-0.2298, -0.0203] | 0.014 | 22 |
| cross_K2_NBA_NFL_minus_same_K2_NBA|var_resid | | +0.01963 | [-0.0010, +0.0381] | 0.064 | 22 |
| cross_K2_NBA_NFL_minus_same_K2_NBA|excess_var | | +0.00112 | [-0.0127, +0.0157] | 0.908 | 22 |
| cross_K2_NBA_NFL_minus_same_K2_NFL|mean_resid | | -0.00074 | [-0.0764, +0.0628] | 0.962 | 14 |
| cross_K2_NBA_NFL_minus_same_K2_NFL|mean_roi_taker | | +0.07090 | [-0.0968, +0.2240] | 0.412 | 14 |
| cross_K2_NBA_NFL_minus_same_K2_NFL|var_resid | | +0.05701 | [+0.0278, +0.0900] | 0.001 | 14 |
| cross_K2_NBA_NFL_minus_same_K2_NFL|excess_var | | +0.01145 | [-0.0193, +0.0423] | 0.486 | 14 |
| cross_K2_NHL_NFL_minus_same_K2_NFL|mean_resid | | +0.04130 | [-0.0437, +0.1228] | 0.326 | 8 |
| cross_K2_NHL_NFL_minus_same_K2_NFL|mean_roi_taker | | +0.11961 | [-0.1122, +0.3317] | 0.296 | 8 |
| cross_K2_NHL_NFL_minus_same_K2_NFL|var_resid | | +0.02238 | [-0.0118, +0.0575] | 0.238 | 8 |
| cross_K2_NHL_NFL_minus_same_K2_NFL|excess_var | | +0.02198 | [-0.0134, +0.0599] | 0.22 | 8 |
| cross_K3_all3_minus_same_K3_NBA|mean_resid | | +0.05475 | [+0.0183, +0.0912] | 0.001 | 4 |
| cross_K3_all3_minus_same_K3_NBA|mean_roi_taker | | +0.03980 | [-0.0917, +0.2137] | 0.646 | 4 |
| cross_K3_all3_minus_same_K3_NBA|var_resid | | -0.06669 | [-0.1032, -0.0302] | 0.001 | 4 |
| cross_K3_all3_minus_same_K3_NBA|excess_var | | +0.03400 | [+0.0073, +0.0607] | 0.001 | 4 |

### F2 test season 2025-26

| Type | n | dates | mean prod_fair | mean hit | calib gap | lift | ROI taker | ROI maker | var(resid) | excess var | q95 abs resid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| cross_K2_NBA_NFL | 840 | 28 | 0.3810 | 0.3381 | -0.0429 | 0.8873 | -0.3892 | -0.3774 | 0.20762 | -0.02102 | 0.6736 |
| cross_K2_NBA_NHL | 2370 | 79 | 0.3804 | 0.3570 | -0.0234 | 0.9384 | -0.3555 | -0.3429 | 0.20428 | -0.02210 | 0.6779 |
| cross_K2_NHL_NFL | 510 | 17 | 0.2422 | 0.2078 | -0.0344 | 0.8580 | -0.4658 | -0.4513 | 0.15191 | -0.02720 | 0.7260 |
| cross_K3_NBA2_NFL | 718 | 24 | 0.2950 | 0.3078 | +0.0128 | 1.0435 | -0.2951 | -0.2778 | 0.19697 | -0.00341 | 0.7413 |
| cross_K3_NBA2_NHL | 2215 | 74 | 0.2936 | 0.2718 | -0.0218 | 0.9258 | -0.3793 | -0.3634 | 0.17762 | -0.01853 | 0.7312 |
| cross_K3_NFL2_NBA | 449 | 15 | 0.1883 | 0.1893 | +0.0010 | 1.0052 | -0.3786 | -0.3581 | 0.14309 | -0.00776 | 0.7101 |
| cross_K3_NFL2_NHL | 270 | 9 | 0.1216 | 0.0926 | -0.0291 | 0.7612 | -0.5479 | -0.5355 | 0.08147 | -0.02547 | 0.6481 |
| cross_K3_all3 | 420 | 14 | 0.1905 | 0.1810 | -0.0095 | 0.9499 | -0.4116 | -0.3921 | 0.13376 | -0.01803 | 0.7247 |
| same_K2_NBA | 4166 | 139 | 0.6049 | 0.5972 | -0.0076 | 0.9874 | -0.2484 | -0.2416 | 0.20580 | -0.00622 | 0.7045 |
| same_K2_NFL | 720 | 24 | 0.2479 | 0.2083 | -0.0395 | 0.8405 | -0.4559 | -0.4410 | 0.15754 | -0.02900 | 0.7495 |
| same_K3_NBA | 2448 | 89 | 0.4715 | 0.4641 | -0.0074 | 0.9843 | -0.2891 | -0.2782 | 0.21002 | -0.00627 | 0.6753 |
| same_K3_NFL | 540 | 18 | 0.1228 | 0.1259 | +0.0031 | 1.0253 | -0.4126 | -0.3896 | 0.10704 | +0.00006 | 0.7951 |

Cross-sport minus same-sport paired date-cluster comparisons (date-bootstrap 95% CI):

| Comparison | Metric | Diff | 95% CI | p | dates |
|---|---|---:|---|---:|---:|
| cross_K2_NBA_NHL_minus_same_K2_NBA|mean_resid | | -0.00195 | [-0.0380, +0.0302] | 0.904 | 74 |
| cross_K2_NBA_NHL_minus_same_K2_NBA|mean_roi_taker | | -0.08672 | [-0.1457, -0.0331] | 0.001 | 74 |
| cross_K2_NBA_NHL_minus_same_K2_NBA|var_resid | | -0.00577 | [-0.0166, +0.0044] | 0.256 | 74 |
| cross_K2_NBA_NHL_minus_same_K2_NBA|excess_var | | -0.02099 | [-0.0317, -0.0105] | 0.001 | 74 |
| cross_K2_NBA_NFL_minus_same_K2_NBA|mean_resid | | -0.05470 | [-0.1015, -0.0067] | 0.024 | 24 |
| cross_K2_NBA_NFL_minus_same_K2_NBA|mean_roi_taker | | -0.17166 | [-0.2455, -0.1001] | 0.001 | 24 |
| cross_K2_NBA_NFL_minus_same_K2_NBA|var_resid | | -0.00056 | [-0.0131, +0.0124] | 0.984 | 24 |
| cross_K2_NBA_NFL_minus_same_K2_NBA|excess_var | | -0.00243 | [-0.0166, +0.0110] | 0.686 | 24 |
| cross_K2_NBA_NFL_minus_same_K2_NFL|mean_resid | | -0.00454 | [-0.0473, +0.0346] | 0.86 | 15 |
| cross_K2_NBA_NFL_minus_same_K2_NFL|mean_roi_taker | | +0.08199 | [-0.0203, +0.1827] | 0.1 | 15 |
| cross_K2_NBA_NFL_minus_same_K2_NFL|var_resid | | +0.05864 | [+0.0351, +0.0828] | 0.001 | 15 |
| cross_K2_NBA_NFL_minus_same_K2_NFL|excess_var | | +0.01135 | [-0.0081, +0.0327] | 0.27 | 15 |
| cross_K2_NHL_NFL_minus_same_K2_NFL|mean_resid | | +0.00370 | [-0.0774, +0.0830] | 0.934 | 9 |
| cross_K2_NHL_NFL_minus_same_K2_NFL|mean_roi_taker | | -0.00316 | [-0.2077, +0.1933] | 0.982 | 9 |
| cross_K2_NHL_NFL_minus_same_K2_NFL|var_resid | | -0.00417 | [-0.0530, +0.0412] | 0.824 | 9 |
| cross_K2_NHL_NFL_minus_same_K2_NFL|excess_var | | -0.00053 | [-0.0488, +0.0476] | 0.952 | 9 |
| cross_K3_all3_minus_same_K3_NBA|mean_resid | | +0.00881 | [-0.0851, +0.1163] | 0.95 | 10 |
| cross_K3_all3_minus_same_K3_NBA|mean_roi_taker | | -0.11282 | [-0.3901, +0.2466] | 0.532 | 10 |
| cross_K3_all3_minus_same_K3_NBA|var_resid | | -0.07788 | [-0.1313, -0.0231] | 0.004 | 10 |
| cross_K3_all3_minus_same_K3_NBA|excess_var | | -0.00962 | [-0.0526, +0.0366] | 0.674 | 10 |

### F3 Dec-2026 zero-refit sanity (NBA x NHL only; no NFL forward data)
- Rows=7609, dates=13, range=['2026-12-01', '2026-12-16'], sports={'NBA': 7168, 'NHL': 441, 'NFL': 0}.
  - NBA: +0.00120, date CI [-0.0035, +0.0063], gid CI [+0.0002, +0.0044].
  - NHL: -0.00093, date CI [-0.0348, +0.0094], gid CI [-0.0061, +0.0751].
  - NBA-NHL: -0.00006, date CI [-0.0024, +0.0059], gid CI [-0.0189, +0.0109].
- cross K=2 NBA-NHL bundles: n=180, dates=6, mean hit=0.6667, mean prod_fair=0.6585, ROI taker=-0.2100, maker=-0.2049.

## 3. Kalshi RFQ haircut H audit (`real_kalshi_combos.jsonl`, read-only)
- Usable combo fills: 68 of 1679 jsonl lines. Definition: H = product(side leg ask prices) / combo fill price; HIGHER H = combo fill cheaper than product of leg asks (better for buyer); LOWER H = buyer pays more than product of leg asks (worse).
- Cross-sport: n=40, median legs=34.0, H_median=0.4545, H_mean=0.4460, IQR=[0.2164, 0.6311].
- Single-sport: n=26, median legs=21.5, H_median=0.8570, H_mean=1.0300, IQR=[0.5991, 0.9953].
- Cross minus single mean H: -0.5840, 95% CI [-1.1736, -0.2054], p=0.001 (n_cross=40, n_single=26).
- K=2/K=3 usable combo fills: n=0; cross n=0, single n=0.
- Note: Only combo fills with referenced legs files are usable. K=2/K=3 real fills are extremely sparse; the cross-vs-single H comparison is across all available leg counts and is descriptive. With H = prod_ask / fill_price, a HIGHER H means the combo fill is CHEAPER than the product of leg asks (better for buyer); H>1 better than H<1.

## 4. Exact $1-integer-contract small-bankroll portfolio simulation

Daily risk fraction f=0.25; B0 in [10.0, 25.0, 50.0, 100.0]; exact integer contracts with $1 minimum ticket stake; taker fee and H=0.7705; paired overlapping dates (NBA+NHL); B=1000 date-resampled paths per fold. Strategies: single_NBA = least-markup same-sport K=2 NBA bundle; cross_riskparity = equal stake split across available cross-sport K=2 pair bundles; cross_kelly = 0.25x fractional Kelly using model prod_fair vs fee-inclusive cost.

### F1 (2024-25): 64 paired dates 2024-10-23 .. 2025-04-13

| B0 | Strategy | P(ruin<$1) | P($100) | mean log-wealth | median terminal $ | mean Sharpe |
|---:|---|---:|---:|---:|---:|---:|
| 10 | single_NBA | 0.000 | 0.000 | -0.9966 | 3.64 | -4.686 |
| 10 | cross_riskparity | 0.000 | 0.000 | -0.9951 | 3.73 | -3.512 |
| 10 | cross_kelly | 0.000 | 0.000 | +0.0000 | 10.00 | +0.000 |
| 25 | single_NBA | 0.000 | 0.000 | -1.7111 | 4.02 | -5.828 |
| 25 | cross_riskparity | 0.000 | 0.000 | -1.8957 | 3.74 | -4.923 |
| 25 | cross_kelly | 0.000 | 0.000 | +0.0000 | 25.00 | +0.000 |
| 50 | single_NBA | 0.000 | 0.000 | -2.0190 | 6.34 | -6.105 |
| 50 | cross_riskparity | 0.000 | 0.000 | -2.5637 | 3.83 | -5.765 |
| 50 | cross_kelly | 0.000 | 0.000 | +0.0000 | 50.00 | +0.000 |
| 100 | single_NBA | 0.000 | 0.000 | -2.1848 | 10.85 | -6.250 |
| 100 | cross_riskparity | 0.000 | 0.000 | -3.2178 | 3.90 | -6.532 |
| 100 | cross_kelly | 0.000 | 1.000 | +0.0000 | 100.00 | +0.000 |

Paired bootstrap differences vs single_NBA (same date draws):

| B0 | Comparison | Metric | Diff | 95% CI | p |
|---:|---|---|---:|---|---:|
| 10 | cross_riskparity_minus_single_NBA | p_ruin | +0.0000 | [+0.0000, +0.0000] | 1 |
| 10 | cross_riskparity_minus_single_NBA | mean_log_wealth | +0.0015 | [-0.3412, +0.2676] | 0.896 |
| 10 | cross_riskparity_minus_single_NBA | mean_sharpe | +1.1744 | [+0.2272, +2.3599] | 0.018 |
| 10 | cross_riskparity_minus_single_NBA | p_100 | +0.0000 | [+0.0000, +0.0000] | 1 |
| 10 | cross_kelly_minus_single_NBA | p_ruin | +0.0000 | [+0.0000, +0.0000] | 1 |
| 10 | cross_kelly_minus_single_NBA | mean_log_wealth | +0.9966 | [+0.6574, +1.1093] | 0.001 |
| 10 | cross_kelly_minus_single_NBA | mean_sharpe | +4.6861 | [+4.0543, +4.9078] | 0.001 |
| 10 | cross_kelly_minus_single_NBA | p_100 | +0.0000 | [+0.0000, +0.0000] | 1 |
| 25 | cross_riskparity_minus_single_NBA | p_ruin | +0.0000 | [+0.0000, +0.0000] | 1 |
| 25 | cross_riskparity_minus_single_NBA | mean_log_wealth | -0.1847 | [-1.0063, +0.3251] | 0.69 |
| 25 | cross_riskparity_minus_single_NBA | mean_sharpe | +0.9048 | [-0.9535, +2.4144] | 0.282 |
| 25 | cross_riskparity_minus_single_NBA | p_100 | +0.0000 | [+0.0000, +0.0000] | 1 |
| 25 | cross_kelly_minus_single_NBA | p_ruin | +0.0000 | [+0.0000, +0.0000] | 1 |
| 25 | cross_kelly_minus_single_NBA | mean_log_wealth | +1.7111 | [+0.9071, +2.1021] | 0.001 |
| 25 | cross_kelly_minus_single_NBA | mean_sharpe | +5.8281 | [+4.0701, +6.5662] | 0.001 |
| 25 | cross_kelly_minus_single_NBA | p_100 | +0.0000 | [+0.0000, +0.0000] | 1 |
| 50 | cross_riskparity_minus_single_NBA | p_ruin | +0.0000 | [+0.0000, +0.0000] | 1 |
| 50 | cross_riskparity_minus_single_NBA | mean_log_wealth | -0.5447 | [-1.5878, +0.2445] | 0.28 |
| 50 | cross_riskparity_minus_single_NBA | mean_sharpe | +0.3405 | [-1.7712, +2.0846] | 0.69 |
| 50 | cross_riskparity_minus_single_NBA | p_100 | +0.0000 | [+0.0000, +0.0000] | 1 |
| 50 | cross_kelly_minus_single_NBA | p_ruin | +0.0000 | [+0.0000, +0.0000] | 1 |
| 50 | cross_kelly_minus_single_NBA | mean_log_wealth | +2.0190 | [+0.9310, +2.7433] | 0.001 |
| 50 | cross_kelly_minus_single_NBA | mean_sharpe | +6.1054 | [+4.0765, +7.3308] | 0.001 |
| 50 | cross_kelly_minus_single_NBA | p_100 | +0.0000 | [+0.0000, +0.0000] | 1 |
| 100 | cross_riskparity_minus_single_NBA | p_ruin | +0.0000 | [+0.0000, +0.0000] | 1 |
| 100 | cross_riskparity_minus_single_NBA | mean_log_wealth | -1.0331 | [-2.2667, +0.1022] | 0.086 |
| 100 | cross_riskparity_minus_single_NBA | mean_sharpe | -0.2818 | [-2.6109, +2.0707] | 0.81 |
| 100 | cross_riskparity_minus_single_NBA | p_100 | +0.0000 | [+0.0000, +0.0000] | 1 |
| 100 | cross_kelly_minus_single_NBA | p_ruin | +0.0000 | [+0.0000, +0.0000] | 1 |
| 100 | cross_kelly_minus_single_NBA | mean_log_wealth | +2.1848 | [+0.9635, +3.3001] | 0.001 |
| 100 | cross_kelly_minus_single_NBA | mean_sharpe | +6.2499 | [+4.0808, +8.1277] | 0.001 |
| 100 | cross_kelly_minus_single_NBA | p_100 | +1.0000 | [+1.0000, +1.0000] | 0.001 |

### F2 (2025-26): 74 paired dates 2025-10-22 .. 2026-04-12

| B0 | Strategy | P(ruin<$1) | P($100) | mean log-wealth | median terminal $ | mean Sharpe |
|---:|---|---:|---:|---:|---:|---:|
| 10 | single_NBA | 0.000 | 0.000 | -1.0157 | 3.64 | -4.363 |
| 10 | cross_riskparity | 0.000 | 0.000 | -0.9854 | 3.73 | -3.115 |
| 10 | cross_kelly | 0.000 | 0.000 | +0.0000 | 10.00 | +0.000 |
| 25 | single_NBA | 0.000 | 0.000 | -1.8661 | 3.75 | -5.652 |
| 25 | cross_riskparity | 0.000 | 0.000 | -1.8832 | 3.77 | -4.535 |
| 25 | cross_kelly | 0.000 | 0.000 | +0.0000 | 25.00 | +0.000 |
| 50 | single_NBA | 0.000 | 0.000 | -2.3125 | 4.43 | -6.140 |
| 50 | cross_riskparity | 0.000 | 0.000 | -2.5704 | 3.80 | -5.412 |
| 50 | cross_kelly | 0.000 | 0.000 | +0.0000 | 50.00 | +0.000 |
| 100 | single_NBA | 0.000 | 0.000 | -2.6024 | 6.83 | -6.433 |
| 100 | cross_riskparity | 0.000 | 0.000 | -3.2486 | 3.83 | -6.162 |
| 100 | cross_kelly | 0.000 | 1.000 | +0.0000 | 100.00 | +0.000 |

Paired bootstrap differences vs single_NBA (same date draws):

| B0 | Comparison | Metric | Diff | 95% CI | p |
|---:|---|---|---:|---|---:|
| 10 | cross_riskparity_minus_single_NBA | p_ruin | +0.0000 | [+0.0000, +0.0000] | 1 |
| 10 | cross_riskparity_minus_single_NBA | mean_log_wealth | +0.0302 | [-0.2033, +0.3731] | 0.858 |
| 10 | cross_riskparity_minus_single_NBA | mean_sharpe | +1.2474 | [+0.2533, +2.6394] | 0.006 |
| 10 | cross_riskparity_minus_single_NBA | p_100 | +0.0000 | [+0.0000, +0.0000] | 1 |
| 10 | cross_kelly_minus_single_NBA | p_ruin | +0.0000 | [+0.0000, +0.0000] | 1 |
| 10 | cross_kelly_minus_single_NBA | mean_log_wealth | +1.0157 | [+0.9460, +1.1231] | 0.001 |
| 10 | cross_kelly_minus_single_NBA | mean_sharpe | +4.3625 | [+4.2180, +4.5728] | 0.001 |
| 10 | cross_kelly_minus_single_NBA | p_100 | +0.0000 | [+0.0000, +0.0000] | 1 |
| 25 | cross_riskparity_minus_single_NBA | p_ruin | +0.0000 | [+0.0000, +0.0000] | 1 |
| 25 | cross_riskparity_minus_single_NBA | mean_log_wealth | -0.0171 | [-0.6108, +0.4460] | 0.99 |
| 25 | cross_riskparity_minus_single_NBA | mean_sharpe | +1.1170 | [-0.1791, +2.5270] | 0.074 |
| 25 | cross_riskparity_minus_single_NBA | p_100 | +0.0000 | [+0.0000, +0.0000] | 1 |
| 25 | cross_kelly_minus_single_NBA | p_ruin | +0.0000 | [+0.0000, +0.0000] | 1 |
| 25 | cross_kelly_minus_single_NBA | mean_log_wealth | +1.8661 | [+1.2791, +2.1021] | 0.001 |
| 25 | cross_kelly_minus_single_NBA | mean_sharpe | +5.6523 | [+4.6614, +6.0732] | 0.001 |
| 25 | cross_kelly_minus_single_NBA | p_100 | +0.0000 | [+0.0000, +0.0000] | 1 |
| 50 | cross_riskparity_minus_single_NBA | p_ruin | +0.0000 | [+0.0000, +0.0000] | 1 |
| 50 | cross_riskparity_minus_single_NBA | mean_log_wealth | -0.2579 | [-1.1706, +0.3166] | 0.616 |
| 50 | cross_riskparity_minus_single_NBA | mean_sharpe | +0.7276 | [-0.9173, +2.2248] | 0.354 |
| 50 | cross_riskparity_minus_single_NBA | p_100 | +0.0000 | [+0.0000, +0.0000] | 1 |
| 50 | cross_kelly_minus_single_NBA | p_ruin | +0.0000 | [+0.0000, +0.0000] | 1 |
| 50 | cross_kelly_minus_single_NBA | mean_log_wealth | +2.3125 | [+1.4199, +2.7775] | 0.001 |
| 50 | cross_kelly_minus_single_NBA | mean_sharpe | +6.1397 | [+4.7083, +6.7970] | 0.001 |
| 50 | cross_kelly_minus_single_NBA | p_100 | +0.0000 | [+0.0000, +0.0000] | 1 |
| 100 | cross_riskparity_minus_single_NBA | p_ruin | +0.0000 | [+0.0000, +0.0000] | 1 |
| 100 | cross_riskparity_minus_single_NBA | mean_log_wealth | -0.6463 | [-1.7732, +0.2704] | 0.246 |
| 100 | cross_riskparity_minus_single_NBA | mean_sharpe | +0.2706 | [-1.6702, +2.1299] | 0.79 |
| 100 | cross_riskparity_minus_single_NBA | p_100 | +0.0000 | [+0.0000, +0.0000] | 1 |
| 100 | cross_kelly_minus_single_NBA | p_ruin | +0.0000 | [+0.0000, +0.0000] | 1 |
| 100 | cross_kelly_minus_single_NBA | mean_log_wealth | +2.6024 | [+1.5068, +3.4111] | 0.001 |
| 100 | cross_kelly_minus_single_NBA | mean_sharpe | +6.4330 | [+4.7295, +7.7338] | 0.001 |
| 100 | cross_kelly_minus_single_NBA | p_100 | +1.0000 | [+1.0000, +1.0000] | 0.001 |

## 5. Multiplicity & gate verdicts
- Full-family tests=113, BH q<=0.05=35, Holm p<=0.05=0, min BH q=0.003897, min Holm p=0.113.
- H1 within>cross both folds: F1=False, F2=False => False.
- Cross strategy positive mean log-wealth both folds: False.
- **EDGE=False** (H1 (within-sport > cross-sport same-date residual correlation, BH q<=0.05, both F1 & F2) AND a cross-sport portfolio strategy has positive mean log-wealth in both folds.).
- **DEPLOYABLE_FIX=False** (cross risk-parity beats single-NBA on P(ruin) (lower, CI upper<0) or Sharpe (higher, CI lower>0) with mean log-wealth diff >=0 and BH q<=0.05, in both F1 & F2.); per-fold=[False, True].

## 6. Limitations & safety
- NHL/NFL parquet rows include mirrored YES/NO legs; dedupe keeps one side per (gid, player_key, market, line) preferring YES.
- fs_parlay ask prices are book/translated proxies; real Kalshi RFQ H is audited separately from real_kalshi_combos.jsonl.
- Real Kalshi combos with usable leg files are mostly large-leg baskets; K=2/K=3 cross-sport H is sparse.
- F3 Dec-2026 forward data has NBA and NHL only (no NFL), so F3 is a descriptive NBA x NHL sanity check.
- All sports show negative model edge vs fee-inclusive ask on average, so log-wealth is negative for fixed-stake strategies; Kelly cross-sport correctly declines to trade.
- Portfolio simulation bootstraps paired dates within each test season with B=1000 paths and reuses the sampled bundle tickets per date.
- Read-only research only: no SQLite opened, no bets/Trading APIs, no secrets read, no live processes touched, no raw prediction dumps written.

Artifacts: `fbq333_cross_sport_slate_correlation_portfolio_variance.py`, `.json`, `.md`.
