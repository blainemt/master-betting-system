# Target 2 — Kalshi RFQ Correlation-Haircut Model

Generated 2026-12-28T10:33:22.451926+00:00. Research only; read-only inputs (receipts + real_kalshi_combos).

**Definition:** `y = log(p_fill / product(real leg side asks))`. Positive y = the fill price is above the product of real single-leg asks (the RFQ buyer pays a correlation drag / payout haircut relative to independent legs). `retention = exp(y)`; `<1` means the booked payout multiple is below the independent product multiple.

## Sample

| receipt_json_files | combo_docs | fills_kept | drops | days | day_min | day_max | K_min | K_max | n_prot |
|---|---|---|---|---|---|---|---|---|---|
| 567 | 409 | 245 | {'missing_price_or_ask': 154, 'duplicate_fill': 1, 'bad_day': 3, 'nov2829_excluded': 6} | 17 | 2026-10-28 | 2026-12-27 | 2 | 129 | 80 |

## Pooled regressions (robust SE; day-cluster SE where dates cluster)

### M1_core (n=245, R²=0.305, day clusters=17)

| term | beta | se_hc1 | t_hc1 | p_hc1 | se_cluster_day | t_cluster_day | p_cluster_day |
|---|---|---|---|---|---|---|---|
| intercept | -2.4942 | 0.5073 | -4.9166 | 0.0000 | 0.7017 | -3.5546 | 0.0026 |
| logK | 0.6517 | 0.1207 | 5.3983 | 0.0000 | 0.1667 | 3.9108 | 0.0012 |
| same_game_pair_share | 1.2097 | 0.3832 | 3.1571 | 0.0018 | 0.4194 | 2.8843 | 0.0108 |
| cross_sport_pair_share | 0.6664 | 0.1398 | 4.7669 | 0.0000 | 0.2275 | 2.9288 | 0.0098 |
| log_mean_ask | -2.7154 | 0.5749 | -4.7233 | 0.0000 | 0.8944 | -3.0362 | 0.0079 |

### M2_prot (n=245, R²=0.307, day clusters=17)

| term | beta | se_hc1 | t_hc1 | p_hc1 | se_cluster_day | t_cluster_day | p_cluster_day |
|---|---|---|---|---|---|---|---|
| intercept | -2.4746 | 0.5069 | -4.8816 | 0.0000 | 0.6949 | -3.5610 | 0.0026 |
| logK | 0.6353 | 0.1207 | 5.2623 | 0.0000 | 0.1663 | 3.8193 | 0.0015 |
| same_game_pair_share | 1.1762 | 0.3970 | 2.9625 | 0.0034 | 0.4139 | 2.8417 | 0.0118 |
| cross_sport_pair_share | 0.6606 | 0.1372 | 4.8137 | 0.0000 | 0.2153 | 3.0681 | 0.0074 |
| log_mean_ask | -2.8115 | 0.5654 | -4.9723 | 0.0000 | 0.9354 | -3.0057 | 0.0084 |
| is_prot | 0.0869 | 0.0966 | 0.8988 | 0.3696 | 0.1193 | 0.7282 | 0.4770 |

### M3_full (n=245, R²=0.322, day clusters=17)

| term | beta | se_hc1 | t_hc1 | p_hc1 | se_cluster_day | t_cluster_day | p_cluster_day |
|---|---|---|---|---|---|---|---|
| intercept | -2.4518 | 0.5105 | -4.8030 | 0.0000 | 0.6965 | -3.5201 | 0.0028 |
| logK | 0.6266 | 0.1134 | 5.5269 | 0.0000 | 0.1538 | 4.0730 | 0.0009 |
| same_game_pair_share | 1.7973 | 0.5153 | 3.4879 | 0.0006 | 0.6955 | 2.5841 | 0.0200 |
| cross_sport_pair_share | 0.6419 | 0.1514 | 4.2385 | 0.0000 | 0.2379 | 2.6975 | 0.0159 |
| log_mean_ask | -2.8410 | 0.5380 | -5.2805 | 0.0000 | 0.9324 | -3.0470 | 0.0077 |
| is_prot | 0.0815 | 0.0961 | 0.8487 | 0.3969 | 0.1059 | 0.7703 | 0.4523 |
| prop_share | 0.0130 | 0.1302 | 0.1001 | 0.9204 | 0.2226 | 0.0585 | 0.9540 |
| same_team_pair_share | -2.3533 | 0.9531 | -2.4690 | 0.0143 | 1.4771 | -1.5932 | 0.1307 |

### M4_full_modal (n=245, R²=0.330, day clusters=17)

| term | beta | se_hc1 | t_hc1 | p_hc1 | se_cluster_day | t_cluster_day | p_cluster_day |
|---|---|---|---|---|---|---|---|
| intercept | -2.8880 | 0.4810 | -6.0035 | 0.0000 | 0.6962 | -4.1485 | 0.0008 |
| logK | 0.7100 | 0.1096 | 6.4800 | 0.0000 | 0.1579 | 4.4956 | 0.0004 |
| modal_game_share | 1.5763 | 0.4013 | 3.9282 | 0.0001 | 0.5254 | 3.0003 | 0.0085 |
| cross_sport_pair_share | 0.5452 | 0.1613 | 3.3801 | 0.0008 | 0.2493 | 2.1867 | 0.0440 |
| log_mean_ask | -3.0852 | 0.5317 | -5.8026 | 0.0000 | 0.9484 | -3.2530 | 0.0050 |
| is_prot | 0.0718 | 0.0962 | 0.7467 | 0.4560 | 0.1113 | 0.6455 | 0.5277 |
| prop_share | 0.0420 | 0.1260 | 0.3335 | 0.7391 | 0.2143 | 0.1960 | 0.8470 |
| same_team_pair_share | -2.4918 | 0.9524 | -2.6163 | 0.0095 | 1.4842 | -1.6789 | 0.1126 |

### M3_sensitivity_Kle60 (n=202, R²=0.384, day clusters=17)

| term | beta | se_hc1 | t_hc1 | p_hc1 | se_cluster_day | p_cluster_day |
|---|---|---|---|---|---|---|
| intercept | -1.6487 | 0.4108 | -4.0135 | 0.0001 | 0.4498 | 0.0021 |
| logK | 0.3995 | 0.0906 | 4.4095 | 0.0000 | 0.0978 | 0.0009 |
| same_game_pair_share | 1.8818 | 0.4869 | 3.8651 | 0.0002 | 0.6306 | 0.0088 |
| cross_sport_pair_share | 0.5952 | 0.1261 | 4.7194 | 0.0000 | 0.1861 | 0.0056 |
| log_mean_ask | -2.4437 | 0.4870 | -5.0183 | 0.0000 | 0.8310 | 0.0096 |
| is_prot | -0.0016 | 0.0628 | -0.0261 | 0.9792 | 0.0753 | 0.9829 |
| prop_share | -0.0296 | 0.1090 | -0.2719 | 0.7860 | 0.1394 | 0.8343 |
| same_team_pair_share | -1.4749 | 0.9839 | -1.4990 | 0.1355 | 1.4946 | 0.3384 |

## Stratified haircut by leg count, correlation type, PROT, sport and prop mix

### By K_bucket

| group | n | mean_K | median_K | mean_logK | mean_y | median_y | mean_retention | median_retention | median_per_leg_ratio | mean_same_game_pair_share | mean_mean_leg_ask | t_vs_zero | p_vs_zero |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2-10 | 11 | 7.3636 | 8.0000 | 1.9248 | 0.0208 | -0.0066 | 1.0267 | 0.9934 | 0.9989 | 0.1514 | 0.8465 | 0.6533 | 0.5283 |
| 11-25 | 66 | 18.5303 | 19.0000 | 2.8972 | 0.3704 | 0.3322 | 1.6171 | 1.3941 | 1.0201 | 0.1099 | 0.7790 | 7.1250 | 0.0000 |
| 26-50 | 104 | 37.7212 | 37.0000 | 3.6148 | 0.5484 | 0.3684 | 2.5366 | 1.4454 | 1.0101 | 0.1561 | 0.8698 | 8.4438 | 0.0000 |
| 51-80 | 44 | 62.4545 | 61.0000 | 4.1265 | 0.5623 | 0.4128 | 3.4730 | 1.5112 | 1.0065 | 0.0908 | 0.9053 | 4.9964 | 0.0000 |
| 81+ | 20 | 104.5500 | 101.0000 | 4.6399 | 1.4340 | 1.1223 | 10.4328 | 3.0798 | 1.0118 | 0.1112 | 0.9262 | 5.0741 | 0.0001 |

### By prot

| group | n | mean_K | median_K | mean_logK | mean_y | median_y | mean_retention | median_retention | median_per_leg_ratio | mean_same_game_pair_share | mean_mean_leg_ask | t_vs_zero | p_vs_zero |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| PROT | 80 | 57.2250 | 49.5000 | 3.8837 | 0.6951 | 0.4711 | 4.3101 | 1.6027 | 1.0102 | 0.1464 | 0.8984 | 7.1141 | 0.0000 |
| non-PROT | 165 | 33.2606 | 32.0000 | 3.3454 | 0.4820 | 0.3347 | 2.4151 | 1.3976 | 1.0100 | 0.1192 | 0.8343 | 9.5257 | 0.0000 |

### By same_game

| group | n | mean_K | median_K | mean_logK | mean_y | median_y | mean_retention | median_retention | median_per_leg_ratio | mean_same_game_pair_share | mean_mean_leg_ask | t_vs_zero | p_vs_zero |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| cross_game | 244 | 41.1148 | 36.0000 | 3.5212 | 0.5528 | 0.3626 | 3.0410 | 1.4370 | 1.0102 | 0.1265 | 0.8550 | 11.7172 | 0.0000 |

### By sport

| group | n | mean_K | median_K | mean_logK | mean_y | median_y | mean_retention | median_retention | median_per_leg_ratio | mean_same_game_pair_share | mean_mean_leg_ask | t_vs_zero | p_vs_zero |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| CBB | 18 | 30.4444 | 31.5000 | 3.2358 | 0.1539 | 0.0766 | 1.2129 | 1.0822 | 1.0016 | 0.0185 | 0.8469 | 2.3275 | 0.0325 |
| NBA | 144 | 45.4028 | 38.5000 | 3.5989 | 0.5419 | 0.3179 | 3.3745 | 1.3742 | 1.0073 | 0.1588 | 0.8699 | 8.3335 | 0.0000 |
| NFL | 6 | 41.6667 | 45.0000 | 3.6587 | 0.6051 | 0.6668 | 1.8636 | 1.9524 | 1.0141 | 0.2722 | 0.8459 | 6.9719 | 0.0009 |
| NHL | 43 | 27.0930 | 22.0000 | 3.2020 | 0.8078 | 0.6038 | 2.9815 | 1.8291 | 1.0243 | 0.0784 | 0.7948 | 7.8602 | 0.0000 |
| UNK | 30 | 49.4333 | 47.0000 | 3.8161 | 0.4827 | 0.2964 | 2.9933 | 1.3479 | 1.0075 | 0.1055 | 0.8954 | 3.3914 | 0.0020 |

### By prop_family

| group | n | mean_K | median_K | mean_logK | mean_y | median_y | mean_retention | median_retention | median_per_leg_ratio | mean_same_game_pair_share | mean_mean_leg_ask | t_vs_zero | p_vs_zero |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| assists | 10 | 43.1000 | 19.0000 | 3.3914 | 0.3966 | 0.4009 | 1.6013 | 1.4940 | 1.0193 | 0.1101 | 0.7903 | 3.1278 | 0.0122 |
| game_line | 52 | 36.4808 | 34.5000 | 3.4399 | 0.5653 | 0.3127 | 3.6099 | 1.3672 | 1.0084 | 0.1141 | 0.8481 | 4.7827 | 0.0000 |
| other_prop | 31 | 48.0968 | 47.0000 | 3.7762 | 0.5072 | 0.3610 | 3.0098 | 1.4347 | 1.0081 | 0.1176 | 0.8838 | 3.6193 | 0.0011 |
| points | 60 | 28.7500 | 26.5000 | 3.2487 | 0.6001 | 0.5170 | 2.1319 | 1.6772 | 1.0205 | 0.1153 | 0.8106 | 9.4263 | 0.0000 |
| rebounds | 72 | 51.0000 | 42.5000 | 3.6852 | 0.4835 | 0.1883 | 3.2349 | 1.2074 | 1.0038 | 0.1405 | 0.8962 | 5.1078 | 0.0000 |
| receiving | 7 | 45.8571 | 45.0000 | 3.8199 | 0.7889 | 0.5991 | 2.6600 | 1.8204 | 1.0134 | 0.3087 | 0.8815 | 3.5722 | 0.0118 |
| threes | 10 | 44.5000 | 49.0000 | 3.6050 | 0.7984 | 0.3935 | 6.1352 | 1.4857 | 1.0088 | 0.1324 | 0.8364 | 2.2711 | 0.0493 |

### By prop_share

| group | n | mean_K | median_K | mean_logK | mean_y | median_y | mean_retention | median_retention | median_per_leg_ratio | mean_same_game_pair_share | mean_mean_leg_ask | t_vs_zero | p_vs_zero |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all_game_lines | 8 | 18.3750 | 20.0000 | 2.6637 | 0.0402 | -0.0518 | 1.1247 | 0.9497 | 0.9975 | 0.0123 | 0.8137 | 0.3030 | 0.7707 |
| all_props | 111 | 39.4595 | 35.0000 | 3.4510 | 0.3949 | 0.2561 | 2.0486 | 1.2919 | 1.0058 | 0.1485 | 0.8530 | 7.3281 | 0.0000 |
| mixed | 126 | 43.9603 | 37.5000 | 3.6374 | 0.7221 | 0.4962 | 4.0231 | 1.6425 | 1.0134 | 0.1174 | 0.8599 | 9.7079 | 0.0000 |

## By day

| day | n | median_K | median_y | mean_prot | median_retention |
|---|---|---|---|---|---|
| 2026-10-28 | 3 | 42.0000 | 0.4885 | 0.0000 | 1.6298 |
| 2026-12-01 | 6 | 7.0000 | 0.1612 | 0.0000 | 1.1902 |
| 2026-12-02 | 9 | 14.0000 | 0.2784 | 0.0000 | 1.3210 |
| 2026-12-03 | 30 | 26.5000 | 0.5861 | 0.2333 | 1.7973 |
| 2026-12-04 | 7 | 31.0000 | 0.3109 | 0.0000 | 1.3646 |
| 2026-12-08 | 16 | 37.5000 | 0.2634 | 0.0000 | 1.3080 |
| 2026-12-10 | 6 | 50.0000 | 0.0235 | 0.0000 | 1.0240 |
| 2026-12-11 | 18 | 41.0000 | 0.4692 | 0.0000 | 1.6006 |
| 2026-12-12 | 6 | 49.5000 | -0.0086 | 0.0000 | 0.9917 |
| 2026-12-16 | 22 | 49.0000 | 0.4055 | 0.0000 | 1.5001 |
| 2026-12-17 | 14 | 17.0000 | 0.4250 | 0.0000 | 1.5329 |
| 2026-12-23 | 16 | 54.0000 | 0.3656 | 1.0000 | 1.4448 |
| 2026-12-25 | 27 | 33.0000 | 0.5702 | 0.5556 | 1.7686 |
| 2026-12-26 | 34 | 33.0000 | 0.1408 | 0.4118 | 1.1513 |
| 2026-12-27 | 28 | 72.5000 | 0.3130 | 1.0000 | 1.3678 |

## Settled outcomes

| n_settled_matched | n_hits | hit_rate | mean_p_fill | median_p_fill | mean_prod_ask | mean_y | note |
|---|---|---|---|---|---|---|---|
| 203 | 3 | 0.0148 | 0.0299 | 0.0078 | 0.0268 | 0.5813 | Settled result matched from real_kalshi_combos ticket_result; fills are selected long-shot combos so hit rates are 0/low. |

## Caveats

- Fills come from real receipts / real_kalshi_combos; not random RFQ requests (selected by strategy/target multiple), so coefficients describe the booked fill mix, not a causal pricing rule.
- Leg asks are recorded side-specific real asks at quote time from receipts; synthetic translated_main_fair rows are not used.
- p_fill is the real fill or ticket yes-price; fees are excluded from the numerator (use all-in fee separately for ROI work).
- Very high-K tickets (K>60) dominate raw log ratios; K<=60 sensitivity is reported.
- Descriptive research only; no EDGE/ROI claim, no maker-ROI claim.
