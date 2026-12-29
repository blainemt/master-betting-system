# FBQ-240 — Player physicality matchup audit (NBA & NCAAB)

**Verdict: NO EDGE**

## Scope and reproducibility
- Verified the derived inputs and NCAAB box/roster parquet schemas; inspected the raw NBA v2 inventory and sample box/roster JSON schemas. No SQLite database was opened; no live data or trading endpoint was used.
- Primary folds: NBA F1 train 2023-24 → test 2024-25; F2 train 2023-24..2024-25 → test 2025-26. NCAAB uses ending-year labels: F1 train 2024 → test 2025; F2 train 2024–25 → test 2026; F3 train 2024–26 → 2026-27 YTD. November 28–29 excluded; fold gid overlap is asserted at zero.
- Models use market-logit base_margin and fixed XGBoost GBDT settings; the monotone variants constrain the oriented physical-mismatch terms upward. Blend model weight is selected on the chronological last 15% of each training fold only.
- NBA market anchor is the existing no-vig market probability in `fs_nba_base.parquet` / FBQ-206; historical `best_po`/`best_pu` are sportsbook ask proxies. NCAAB uses devigged closing spread/total prices and closing sportsbook implied asks.
- Raw NBA v2 inventory is current-season-only: 299 box JSONs, 24 roster snapshot dates (2026-11-25..2026-12-22); a sampled 2026-12-01 team roster contains listed height/weight/position for 18 of 18 listed athletes, but these snapshots do not fill the historical 2023–26 player-prop folds.
- NBA interactions: prior player FTA/FGA × prior opponent foul rate; prior player OREB/min × opponent OREB-allowed proxy; player-height advantage × low opponent blocks/2PA. NCAAB: prior team OREB mismatch × defensive-rebound weakness, plus OREB × opponent foul/2FG-allowed rates.
- Loss and ROI CIs are game- and date-clustered bootstrap intervals (B=1,000). Fee accounting uses cent-rounded taker 0.07 and maker-stress 0.0175 rates. BH and Holm cover every reported paired-loss and selected-ROI test.

## Feature audit and coverage

| Sport | Verified pregame data | Missing / limit |
|---|---|---|
| NBA | Lagged player FTA/FGA available on 71,895/73,146 panel rows (98.3%); derived lagged OREB/min on 71,895 rows; static height and opponent prior-15 team height available on 73,146 and 71,208 rows. Opponent prior foul rate, OREB allowed, and blocks/2PA are already strictly pre-date in FBQ-206. | No shot-zone/rim-attempt share and no missing-center status field; height/weight are roster descriptors, not lineup availability. |
| NCAAB | Prior-only team box proxies cover OREB%, defensive-rebound strength, PF/possession, blocks/2PA, and opponent 2FG% allowed; feature coverage across OOS game rows is 82.9%–83.4%. The game-market panel supplies closing spread/total lines. | Roster coverage is 2025: 84.3% height / 61.2% weight, 2026: 94.9% height / 65.9% weight, 2027: 88.0% height / 59.9% weight; no 2023/24 roster height/weight file exists, so roster size is excluded from all folds. No historical NCAAB player-prop odds exist in the specified sources; evaluation is game spread/total only. |

## Primary OOS model results

Losses are per scored contract row; lower is better. `phys_int` is physical main effects plus causal physicality interactions; `mono_phys_int` constrains the oriented interaction terms.

| Sport | Fold | Model | n | Brier | Log loss | Validation-selected model blend weight |
|---|---|---|---:|---:|---:|---:|
| NBA | F1 | market | 25,016 | 0.244765 | 0.682445 |  |
| NBA | F1 | gbdt_base | 25,016 | 0.244914 | 0.682749 |  |
| NBA | F1 | mono_base | 25,016 | 0.244914 | 0.682749 |  |
| NBA | F1 | gbdt_phys_main | 25,016 | 0.244900 | 0.682723 |  |
| NBA | F1 | mono_phys_main | 25,016 | 0.244900 | 0.682723 |  |
| NBA | F1 | gbdt_phys_int | 25,016 | 0.244967 | 0.682857 |  |
| NBA | F1 | gbdt_phys_int_blend | 25,016 | 0.244960 | 0.682842 | 0.99 |
| NBA | F1 | mono_phys_int | 25,016 | 0.244887 | 0.682695 |  |
| NBA | F1 | mono_phys_int_blend | 25,016 | 0.244887 | 0.682695 | 1.00 |
| NBA | F2 | market | 23,548 | 0.245381 | 0.683807 |  |
| NBA | F2 | gbdt_base | 23,548 | 0.245193 | 0.683424 |  |
| NBA | F2 | mono_base | 23,548 | 0.245193 | 0.683424 |  |
| NBA | F2 | gbdt_phys_main | 23,548 | 0.245165 | 0.683367 |  |
| NBA | F2 | mono_phys_main | 23,548 | 0.245165 | 0.683367 |  |
| NBA | F2 | gbdt_phys_int | 23,548 | 0.245146 | 0.683328 |  |
| NBA | F2 | gbdt_phys_int_blend | 23,548 | 0.245175 | 0.683387 | 0.56 |
| NBA | F2 | mono_phys_int | 23,548 | 0.245161 | 0.683360 |  |
| NBA | F2 | mono_phys_int_blend | 23,548 | 0.245170 | 0.683378 | 0.65 |
| NCAAB | F1 | market | 22,748 | 0.249861 | 0.692870 |  |
| NCAAB | F1 | gbdt_base | 22,748 | 0.249878 | 0.692904 |  |
| NCAAB | F1 | mono_base | 22,748 | 0.249878 | 0.692904 |  |
| NCAAB | F1 | gbdt_phys_main | 22,748 | 0.249970 | 0.693088 |  |
| NCAAB | F1 | mono_phys_main | 22,748 | 0.249970 | 0.693088 |  |
| NCAAB | F1 | gbdt_phys_int | 22,748 | 0.250116 | 0.693381 |  |
| NCAAB | F1 | gbdt_phys_int_blend | 22,748 | 0.249898 | 0.692944 | 0.47 |
| NCAAB | F1 | mono_phys_int | 22,748 | 0.250086 | 0.693321 |  |
| NCAAB | F1 | mono_phys_int_blend | 22,748 | 0.249939 | 0.693026 | 0.68 |
| NCAAB | F2 | market | 22,538 | 0.250014 | 0.693175 |  |
| NCAAB | F2 | gbdt_base | 22,538 | 0.249996 | 0.693139 |  |
| NCAAB | F2 | mono_base | 22,538 | 0.249996 | 0.693139 |  |
| NCAAB | F2 | gbdt_phys_main | 22,538 | 0.249992 | 0.693132 |  |
| NCAAB | F2 | mono_phys_main | 22,538 | 0.249992 | 0.693132 |  |
| NCAAB | F2 | gbdt_phys_int | 22,538 | 0.250185 | 0.693518 |  |
| NCAAB | F2 | gbdt_phys_int_blend | 22,538 | 0.250014 | 0.693175 | 0.00 |
| NCAAB | F2 | mono_phys_int | 22,538 | 0.250261 | 0.693670 |  |
| NCAAB | F2 | mono_phys_int_blend | 22,538 | 0.250027 | 0.693200 | 0.15 |
| NCAAB | F3 | market | 7,320 | 0.249729 | 0.692604 |  |
| NCAAB | F3 | gbdt_base | 7,320 | 0.249759 | 0.692666 |  |
| NCAAB | F3 | mono_base | 7,320 | 0.249759 | 0.692666 |  |
| NCAAB | F3 | gbdt_phys_main | 7,320 | 0.249783 | 0.692714 |  |
| NCAAB | F3 | mono_phys_main | 7,320 | 0.249783 | 0.692714 |  |
| NCAAB | F3 | gbdt_phys_int | 7,320 | 0.249904 | 0.692957 |  |
| NCAAB | F3 | gbdt_phys_int_blend | 7,320 | 0.249739 | 0.692624 | 0.12 |
| NCAAB | F3 | mono_phys_int | 7,320 | 0.249842 | 0.692832 |  |
| NCAAB | F3 | mono_phys_int_blend | 7,320 | 0.249729 | 0.692604 | 0.00 |

### Per-market scores from the pooled training models

| Sport | Fold | Market/stat | n | Market Brier | Physicality Brier | Monotone physicality Brier |
|---|---|---|---:|---:|---:|---:|
| NBA | F1 | ast | 6,241 | 0.244849 | 0.245042 | 0.244931 |
| NBA | F1 | pts | 6,499 | 0.249059 | 0.249289 | 0.249144 |
| NBA | F1 | reb | 6,405 | 0.246300 | 0.246344 | 0.246340 |
| NBA | F1 | tpm | 5,871 | 0.238249 | 0.238602 | 0.238544 |
| NBA | F2 | ast | 5,638 | 0.244618 | 0.244318 | 0.244330 |
| NBA | F2 | pts | 6,286 | 0.249531 | 0.249503 | 0.249556 |
| NBA | F2 | reb | 6,140 | 0.246552 | 0.246170 | 0.246180 |
| NBA | F2 | tpm | 5,484 | 0.240099 | 0.239855 | 0.239839 |
| NCAAB | F1 | spread | 11,374 | 0.249855 | 0.250016 | 0.249918 |
| NCAAB | F1 | total | 11,374 | 0.249867 | 0.250216 | 0.250254 |
| NCAAB | F2 | spread | 11,250 | 0.249997 | 0.249950 | 0.249921 |
| NCAAB | F2 | total | 11,288 | 0.250031 | 0.250419 | 0.250600 |
| NCAAB | F3 | spread | 3,660 | 0.249640 | 0.249645 | 0.249582 |
| NCAAB | F3 | total | 3,660 | 0.249817 | 0.250164 | 0.250101 |

### Paired loss contrasts (estimate = first model − reference; negative favors physicality model)

| Sport | Fold | Group | Contrast | Metric | Cluster | Difference | 95% CI | BH q | Holm p |
|---|---|---|---|---|---|---:|---|---:|---:|
| NBA | F1 | all | gbdt_phys_int_minus_gbdt_phys_main | brier | game | +0.000067 | [-0.000044, +0.000177] | 0.6626 | 1 |
| NBA | F1 | all | gbdt_phys_int_minus_gbdt_phys_main | brier | date | +0.000067 | [-0.000049, +0.000186] | 0.6556 | 1 |
| NBA | F1 | all | gbdt_phys_int_minus_gbdt_phys_main | log_loss | game | +0.000134 | [-0.000081, +0.000369] | 0.6382 | 1 |
| NBA | F1 | all | gbdt_phys_int_minus_gbdt_phys_main | log_loss | date | +0.000134 | [-0.000090, +0.000366] | 0.6314 | 1 |
| NBA | F1 | all | gbdt_phys_int_minus_market | brier | game | +0.000202 | [-0.000096, +0.000471] | 0.6099 | 1 |
| NBA | F1 | all | gbdt_phys_int_minus_market | brier | date | +0.000202 | [-0.000102, +0.000499] | 0.6099 | 1 |
| NBA | F1 | all | gbdt_phys_int_minus_market | log_loss | game | +0.000412 | [-0.000167, +0.001016] | 0.6099 | 1 |
| NBA | F1 | all | gbdt_phys_int_minus_market | log_loss | date | +0.000412 | [-0.000216, +0.001014] | 0.6139 | 1 |
| NBA | F1 | all | mono_phys_int_minus_mono_phys_main | brier | game | -0.000013 | [-0.000086, +0.000053] | 0.8745 | 1 |
| NBA | F1 | all | mono_phys_int_minus_mono_phys_main | brier | date | -0.000013 | [-0.000081, +0.000055] | 0.8947 | 1 |
| NBA | F1 | all | mono_phys_int_minus_mono_phys_main | log_loss | game | -0.000028 | [-0.000166, +0.000120] | 0.883 | 1 |
| NBA | F1 | all | mono_phys_int_minus_mono_phys_main | log_loss | date | -0.000028 | [-0.000174, +0.000111] | 0.8924 | 1 |
| NBA | F1 | all | mono_phys_int_minus_market | brier | game | +0.000122 | [-0.000149, +0.000397] | 0.7641 | 1 |
| NBA | F1 | all | mono_phys_int_minus_market | brier | date | +0.000122 | [-0.000156, +0.000405] | 0.7641 | 1 |
| NBA | F1 | all | mono_phys_int_minus_market | log_loss | game | +0.000250 | [-0.000310, +0.000842] | 0.7641 | 1 |
| NBA | F1 | all | mono_phys_int_minus_market | log_loss | date | +0.000250 | [-0.000323, +0.000812] | 0.7641 | 1 |
| NBA | F1 | all | gbdt_phys_main_minus_gbdt_base | brier | game | -0.000013 | [-0.000092, +0.000067] | 0.8984 | 1 |
| NBA | F1 | all | gbdt_phys_main_minus_gbdt_base | brier | date | -0.000013 | [-0.000095, +0.000071] | 0.8998 | 1 |
| NBA | F1 | all | gbdt_phys_main_minus_gbdt_base | log_loss | game | -0.000026 | [-0.000189, +0.000133] | 0.8984 | 1 |
| NBA | F1 | all | gbdt_phys_main_minus_gbdt_base | log_loss | date | -0.000026 | [-0.000195, +0.000151] | 0.8984 | 1 |
| NBA | F1 | all | mono_phys_main_minus_mono_base | brier | game | -0.000013 | [-0.000092, +0.000064] | 0.877 | 1 |
| NBA | F1 | all | mono_phys_main_minus_mono_base | brier | date | -0.000013 | [-0.000098, +0.000068] | 0.8984 | 1 |
| NBA | F1 | all | mono_phys_main_minus_mono_base | log_loss | game | -0.000026 | [-0.000197, +0.000143] | 0.8984 | 1 |
| NBA | F1 | all | mono_phys_main_minus_mono_base | log_loss | date | -0.000026 | [-0.000199, +0.000153] | 0.903 | 1 |
| NBA | F1 | ast | gbdt_phys_int_minus_gbdt_phys_main | brier | game | +0.000064 | [-0.000079, +0.000214] | 0.7641 | 1 |
| NBA | F1 | ast | gbdt_phys_int_minus_gbdt_phys_main | brier | date | +0.000064 | [-0.000072, +0.000207] | 0.7641 | 1 |
| NBA | F1 | ast | gbdt_phys_int_minus_gbdt_phys_main | log_loss | game | +0.000126 | [-0.000159, +0.000441] | 0.7641 | 1 |
| NBA | F1 | ast | gbdt_phys_int_minus_gbdt_phys_main | log_loss | date | +0.000126 | [-0.000176, +0.000424] | 0.7641 | 1 |
| NBA | F1 | ast | gbdt_phys_int_minus_market | brier | game | +0.000193 | [-0.000297, +0.000629] | 0.7641 | 1 |
| NBA | F1 | ast | gbdt_phys_int_minus_market | brier | date | +0.000193 | [-0.000226, +0.000621] | 0.7641 | 1 |
| NBA | F1 | ast | gbdt_phys_int_minus_market | log_loss | game | +0.000417 | [-0.000589, +0.001469] | 0.7641 | 1 |
| NBA | F1 | ast | gbdt_phys_int_minus_market | log_loss | date | +0.000417 | [-0.000460, +0.001325] | 0.7641 | 1 |
| NBA | F1 | ast | mono_phys_int_minus_mono_phys_main | brier | game | -0.000047 | [-0.000178, +0.000076] | 0.7682 | 1 |
| NBA | F1 | ast | mono_phys_int_minus_mono_phys_main | brier | date | -0.000047 | [-0.000196, +0.000082] | 0.7641 | 1 |
| NBA | F1 | ast | mono_phys_int_minus_mono_phys_main | log_loss | game | -0.000099 | [-0.000381, +0.000176] | 0.7641 | 1 |
| NBA | F1 | ast | mono_phys_int_minus_mono_phys_main | log_loss | date | -0.000099 | [-0.000380, +0.000204] | 0.7945 | 1 |
| NBA | F1 | ast | mono_phys_int_minus_market | brier | game | +0.000081 | [-0.000378, +0.000529] | 0.8998 | 1 |
| NBA | F1 | ast | mono_phys_int_minus_market | brier | date | +0.000081 | [-0.000371, +0.000550] | 0.8947 | 1 |
| NBA | F1 | ast | mono_phys_int_minus_market | log_loss | game | +0.000193 | [-0.000813, +0.001202] | 0.8947 | 1 |
| NBA | F1 | ast | mono_phys_int_minus_market | log_loss | date | +0.000193 | [-0.000785, +0.000990] | 0.8745 | 1 |
| NBA | F1 | pts | gbdt_phys_int_minus_gbdt_phys_main | brier | game | +0.000032 | [-0.000165, +0.000218] | 0.9045 | 1 |
| NBA | F1 | pts | gbdt_phys_int_minus_gbdt_phys_main | brier | date | +0.000032 | [-0.000157, +0.000220] | 0.881 | 1 |
| NBA | F1 | pts | gbdt_phys_int_minus_gbdt_phys_main | log_loss | game | +0.000063 | [-0.000310, +0.000444] | 0.8984 | 1 |
| NBA | F1 | pts | gbdt_phys_int_minus_gbdt_phys_main | log_loss | date | +0.000063 | [-0.000308, +0.000430] | 0.8984 | 1 |
| NBA | F1 | pts | gbdt_phys_int_minus_market | brier | game | +0.000229 | [-0.000347, +0.000810] | 0.7641 | 1 |
| NBA | F1 | pts | gbdt_phys_int_minus_market | brier | date | +0.000229 | [-0.000362, +0.000795] | 0.7641 | 1 |
| NBA | F1 | pts | gbdt_phys_int_minus_market | log_loss | game | +0.000460 | [-0.000716, +0.001608] | 0.7641 | 1 |
| NBA | F1 | pts | gbdt_phys_int_minus_market | log_loss | date | +0.000460 | [-0.000709, +0.001653] | 0.7641 | 1 |
| NBA | F1 | pts | mono_phys_int_minus_mono_phys_main | brier | game | -0.000112 | [-0.000273, +0.000046] | 0.5977 | 1 |
| NBA | F1 | pts | mono_phys_int_minus_mono_phys_main | brier | date | -0.000112 | [-0.000278, +0.000064] | 0.6129 | 1 |
| NBA | F1 | pts | mono_phys_int_minus_mono_phys_main | log_loss | game | -0.000226 | [-0.000533, +0.000092] | 0.6083 | 1 |
| NBA | F1 | pts | mono_phys_int_minus_mono_phys_main | log_loss | date | -0.000226 | [-0.000597, +0.000107] | 0.6099 | 1 |
| NBA | F1 | pts | mono_phys_int_minus_market | brier | game | +0.000085 | [-0.000502, +0.000621] | 0.9051 | 1 |
| NBA | F1 | pts | mono_phys_int_minus_market | brier | date | +0.000085 | [-0.000586, +0.000662] | 0.9051 | 1 |
| NBA | F1 | pts | mono_phys_int_minus_market | log_loss | game | +0.000172 | [-0.000961, +0.001423] | 0.8984 | 1 |
| NBA | F1 | pts | mono_phys_int_minus_market | log_loss | date | +0.000172 | [-0.001156, +0.001312] | 0.9051 | 1 |
| NBA | F1 | reb | gbdt_phys_int_minus_gbdt_phys_main | brier | game | +0.000095 | [-0.000217, +0.000391] | 0.8148 | 1 |
| NBA | F1 | reb | gbdt_phys_int_minus_gbdt_phys_main | brier | date | +0.000095 | [-0.000210, +0.000398] | 0.7825 | 1 |
| NBA | F1 | reb | gbdt_phys_int_minus_gbdt_phys_main | log_loss | game | +0.000192 | [-0.000473, +0.000829] | 0.8635 | 1 |
| NBA | F1 | reb | gbdt_phys_int_minus_gbdt_phys_main | log_loss | date | +0.000192 | [-0.000455, +0.000831] | 0.7903 | 1 |
| NBA | F1 | reb | gbdt_phys_int_minus_market | brier | game | +0.000045 | [-0.000541, +0.000668] | 0.9123 | 1 |
| NBA | F1 | reb | gbdt_phys_int_minus_market | brier | date | +0.000045 | [-0.000580, +0.000728] | 0.9244 | 1 |
| NBA | F1 | reb | gbdt_phys_int_minus_market | log_loss | game | +0.000081 | [-0.001199, +0.001352] | 0.9172 | 1 |
| NBA | F1 | reb | gbdt_phys_int_minus_market | log_loss | date | +0.000081 | [-0.001222, +0.001485] | 0.9272 | 1 |
| NBA | F1 | reb | mono_phys_int_minus_mono_phys_main | brier | game | +0.000091 | [-0.000068, +0.000226] | 0.6283 | 1 |
| NBA | F1 | reb | mono_phys_int_minus_mono_phys_main | brier | date | +0.000091 | [-0.000035, +0.000216] | 0.5775 | 1 |
| NBA | F1 | reb | mono_phys_int_minus_mono_phys_main | log_loss | game | +0.000183 | [-0.000118, +0.000463] | 0.6252 | 1 |
| NBA | F1 | reb | mono_phys_int_minus_mono_phys_main | log_loss | date | +0.000183 | [-0.000068, +0.000468] | 0.5977 | 1 |
| NBA | F1 | reb | mono_phys_int_minus_market | brier | game | +0.000040 | [-0.000469, +0.000516] | 0.9138 | 1 |
| NBA | F1 | reb | mono_phys_int_minus_market | brier | date | +0.000040 | [-0.000472, +0.000540] | 0.9106 | 1 |
| NBA | F1 | reb | mono_phys_int_minus_market | log_loss | game | +0.000072 | [-0.000920, +0.001083] | 0.9079 | 1 |
| NBA | F1 | reb | mono_phys_int_minus_market | log_loss | date | +0.000072 | [-0.000969, +0.001180] | 0.9146 | 1 |
| NBA | F1 | tpm | gbdt_phys_int_minus_gbdt_phys_main | brier | game | +0.000077 | [-0.000082, +0.000237] | 0.7569 | 1 |
| NBA | F1 | tpm | gbdt_phys_int_minus_gbdt_phys_main | brier | date | +0.000077 | [-0.000087, +0.000238] | 0.7641 | 1 |
| NBA | F1 | tpm | gbdt_phys_int_minus_gbdt_phys_main | log_loss | game | +0.000158 | [-0.000198, +0.000491] | 0.7569 | 1 |
| NBA | F1 | tpm | gbdt_phys_int_minus_gbdt_phys_main | log_loss | date | +0.000158 | [-0.000195, +0.000497] | 0.7641 | 1 |
| NBA | F1 | tpm | gbdt_phys_int_minus_market | brier | game | +0.000353 | [-0.000151, +0.000833] | 0.6099 | 1 |
| NBA | F1 | tpm | gbdt_phys_int_minus_market | brier | date | +0.000353 | [-0.000125, +0.000850] | 0.5625 | 1 |
| NBA | F1 | tpm | gbdt_phys_int_minus_market | log_loss | game | +0.000712 | [-0.000287, +0.001753] | 0.5951 | 1 |
| NBA | F1 | tpm | gbdt_phys_int_minus_market | log_loss | date | +0.000712 | [-0.000233, +0.001668] | 0.5908 | 1 |
| NBA | F1 | tpm | mono_phys_int_minus_mono_phys_main | brier | game | +0.000019 | [-0.000100, +0.000134] | 0.8984 | 1 |
| NBA | F1 | tpm | mono_phys_int_minus_mono_phys_main | brier | date | +0.000019 | [-0.000105, +0.000128] | 0.8984 | 1 |
| NBA | F1 | tpm | mono_phys_int_minus_mono_phys_main | log_loss | game | +0.000035 | [-0.000184, +0.000282] | 0.878 | 1 |
| NBA | F1 | tpm | mono_phys_int_minus_mono_phys_main | log_loss | date | +0.000035 | [-0.000210, +0.000279] | 0.9051 | 1 |
| NBA | F1 | tpm | mono_phys_int_minus_market | brier | game | +0.000295 | [-0.000203, +0.000840] | 0.6152 | 1 |
| NBA | F1 | tpm | mono_phys_int_minus_market | brier | date | +0.000295 | [-0.000198, +0.000774] | 0.6283 | 1 |
| NBA | F1 | tpm | mono_phys_int_minus_market | log_loss | game | +0.000590 | [-0.000386, +0.001669] | 0.6561 | 1 |
| NBA | F1 | tpm | mono_phys_int_minus_market | log_loss | date | +0.000590 | [-0.000351, +0.001648] | 0.6382 | 1 |
| NBA | F2 | all | gbdt_phys_int_minus_gbdt_phys_main | brier | game | -0.000019 | [-0.000085, +0.000040] | 0.7866 | 1 |
| NBA | F2 | all | gbdt_phys_int_minus_gbdt_phys_main | brier | date | -0.000019 | [-0.000084, +0.000044] | 0.7903 | 1 |
| NBA | F2 | all | gbdt_phys_int_minus_gbdt_phys_main | log_loss | game | -0.000039 | [-0.000178, +0.000092] | 0.7999 | 1 |
| NBA | F2 | all | gbdt_phys_int_minus_gbdt_phys_main | log_loss | date | -0.000039 | [-0.000156, +0.000080] | 0.8313 | 1 |
| NBA | F2 | all | gbdt_phys_int_minus_market | brier | game | -0.000236 | [-0.000475, +0.000009] | 0.4962 | 1 |
| NBA | F2 | all | gbdt_phys_int_minus_market | brier | date | -0.000236 | [-0.000489, -0.000020] | 0.4451 | 1 |
| NBA | F2 | all | gbdt_phys_int_minus_market | log_loss | game | -0.000479 | [-0.000924, -0.000016] | 0.4451 | 1 |
| NBA | F2 | all | gbdt_phys_int_minus_market | log_loss | date | -0.000479 | [-0.000951, -0.000007] | 0.4637 | 1 |
| NBA | F2 | all | mono_phys_int_minus_mono_phys_main | brier | game | -0.000004 | [-0.000051, +0.000043] | 0.9112 | 1 |
| NBA | F2 | all | mono_phys_int_minus_mono_phys_main | brier | date | -0.000004 | [-0.000053, +0.000043] | 0.9208 | 1 |
| NBA | F2 | all | mono_phys_int_minus_mono_phys_main | log_loss | game | -0.000007 | [-0.000111, +0.000089] | 0.9172 | 1 |
| NBA | F2 | all | mono_phys_int_minus_mono_phys_main | log_loss | date | -0.000007 | [-0.000100, +0.000083] | 0.92 | 1 |
| NBA | F2 | all | mono_phys_int_minus_market | brier | game | -0.000220 | [-0.000459, +0.000022] | 0.4962 | 1 |
| NBA | F2 | all | mono_phys_int_minus_market | brier | date | -0.000220 | [-0.000464, +0.000001] | 0.4646 | 1 |
| NBA | F2 | all | mono_phys_int_minus_market | log_loss | game | -0.000447 | [-0.000922, +0.000068] | 0.5156 | 1 |
| NBA | F2 | all | mono_phys_int_minus_market | log_loss | date | -0.000447 | [-0.000919, +0.000040] | 0.5035 | 1 |
| NBA | F2 | all | gbdt_phys_main_minus_gbdt_base | brier | game | -0.000028 | [-0.000086, +0.000027] | 0.7569 | 1 |
| NBA | F2 | all | gbdt_phys_main_minus_gbdt_base | brier | date | -0.000028 | [-0.000094, +0.000033] | 0.7641 | 1 |
| NBA | F2 | all | gbdt_phys_main_minus_gbdt_base | log_loss | game | -0.000057 | [-0.000174, +0.000064] | 0.7641 | 1 |
| NBA | F2 | all | gbdt_phys_main_minus_gbdt_base | log_loss | date | -0.000057 | [-0.000185, +0.000056] | 0.7551 | 1 |
| NBA | F2 | all | mono_phys_main_minus_mono_base | brier | game | -0.000028 | [-0.000083, +0.000027] | 0.7641 | 1 |
| NBA | F2 | all | mono_phys_main_minus_mono_base | brier | date | -0.000028 | [-0.000092, +0.000032] | 0.7641 | 1 |
| NBA | F2 | all | mono_phys_main_minus_mono_base | log_loss | game | -0.000057 | [-0.000172, +0.000062] | 0.7532 | 1 |
| NBA | F2 | all | mono_phys_main_minus_mono_base | log_loss | date | -0.000057 | [-0.000178, +0.000071] | 0.7641 | 1 |
| NBA | F2 | ast | gbdt_phys_int_minus_gbdt_phys_main | brier | game | +0.000011 | [-0.000091, +0.000108] | 0.9084 | 1 |
| NBA | F2 | ast | gbdt_phys_int_minus_gbdt_phys_main | brier | date | +0.000011 | [-0.000083, +0.000105] | 0.9051 | 1 |
| NBA | F2 | ast | gbdt_phys_int_minus_gbdt_phys_main | log_loss | game | +0.000021 | [-0.000176, +0.000212] | 0.8998 | 1 |
| NBA | F2 | ast | gbdt_phys_int_minus_gbdt_phys_main | log_loss | date | +0.000021 | [-0.000179, +0.000209] | 0.9045 | 1 |
| NBA | F2 | ast | gbdt_phys_int_minus_market | brier | game | -0.000300 | [-0.000680, +0.000091] | 0.5775 | 1 |
| NBA | F2 | ast | gbdt_phys_int_minus_market | brier | date | -0.000300 | [-0.000709, +0.000100] | 0.5775 | 1 |
| NBA | F2 | ast | gbdt_phys_int_minus_market | log_loss | game | -0.000604 | [-0.001428, +0.000183] | 0.5775 | 1 |
| NBA | F2 | ast | gbdt_phys_int_minus_market | log_loss | date | -0.000604 | [-0.001416, +0.000221] | 0.5775 | 1 |
| NBA | F2 | ast | mono_phys_int_minus_mono_phys_main | brier | game | +0.000022 | [-0.000069, +0.000102] | 0.866 | 1 |
| NBA | F2 | ast | mono_phys_int_minus_mono_phys_main | brier | date | +0.000022 | [-0.000063, +0.000106] | 0.8393 | 1 |
| NBA | F2 | ast | mono_phys_int_minus_mono_phys_main | log_loss | game | +0.000043 | [-0.000126, +0.000223] | 0.8755 | 1 |
| NBA | F2 | ast | mono_phys_int_minus_mono_phys_main | log_loss | date | +0.000043 | [-0.000127, +0.000214] | 0.866 | 1 |
| NBA | F2 | ast | mono_phys_int_minus_market | brier | game | -0.000288 | [-0.000711, +0.000136] | 0.6152 | 1 |
| NBA | F2 | ast | mono_phys_int_minus_market | brier | date | -0.000288 | [-0.000719, +0.000152] | 0.6083 | 1 |
| NBA | F2 | ast | mono_phys_int_minus_market | log_loss | game | -0.000583 | [-0.001402, +0.000311] | 0.6152 | 1 |
| NBA | F2 | ast | mono_phys_int_minus_market | log_loss | date | -0.000583 | [-0.001452, +0.000270] | 0.6099 | 1 |
| NBA | F2 | pts | gbdt_phys_int_minus_gbdt_phys_main | brier | game | -0.000119 | [-0.000268, +0.000046] | 0.5625 | 1 |
| NBA | F2 | pts | gbdt_phys_int_minus_gbdt_phys_main | brier | date | -0.000119 | [-0.000282, +0.000038] | 0.5835 | 1 |
| NBA | F2 | pts | gbdt_phys_int_minus_gbdt_phys_main | log_loss | game | -0.000239 | [-0.000521, +0.000059] | 0.5597 | 1 |
| NBA | F2 | pts | gbdt_phys_int_minus_gbdt_phys_main | log_loss | date | -0.000239 | [-0.000537, +0.000068] | 0.5625 | 1 |
| NBA | F2 | pts | gbdt_phys_int_minus_market | brier | game | -0.000028 | [-0.000505, +0.000415] | 0.9628 | 1 |
| NBA | F2 | pts | gbdt_phys_int_minus_market | brier | date | -0.000028 | [-0.000539, +0.000498] | 0.9383 | 1 |
| NBA | F2 | pts | gbdt_phys_int_minus_market | log_loss | game | -0.000048 | [-0.000941, +0.000888] | 0.9084 | 1 |
| NBA | F2 | pts | gbdt_phys_int_minus_market | log_loss | date | -0.000048 | [-0.000970, +0.000888] | 0.9917 | 1 |
| NBA | F2 | pts | mono_phys_int_minus_mono_phys_main | brier | game | -0.000066 | [-0.000163, +0.000035] | 0.626 | 1 |
| NBA | F2 | pts | mono_phys_int_minus_mono_phys_main | brier | date | -0.000066 | [-0.000179, +0.000047] | 0.6283 | 1 |
| NBA | F2 | pts | mono_phys_int_minus_mono_phys_main | log_loss | game | -0.000132 | [-0.000336, +0.000071] | 0.6099 | 1 |
| NBA | F2 | pts | mono_phys_int_minus_mono_phys_main | log_loss | date | -0.000132 | [-0.000357, +0.000097] | 0.6556 | 1 |
| NBA | F2 | pts | mono_phys_int_minus_market | brier | game | +0.000025 | [-0.000381, +0.000464] | 0.913 | 1 |
| NBA | F2 | pts | mono_phys_int_minus_market | brier | date | +0.000025 | [-0.000411, +0.000498] | 0.9438 | 1 |
| NBA | F2 | pts | mono_phys_int_minus_market | log_loss | game | +0.000058 | [-0.000831, +0.000936] | 0.9172 | 1 |
| NBA | F2 | pts | mono_phys_int_minus_market | log_loss | date | +0.000058 | [-0.000768, +0.000917] | 0.9169 | 1 |
| NBA | F2 | reb | gbdt_phys_int_minus_gbdt_phys_main | brier | game | +0.000049 | [-0.000094, +0.000184] | 0.7892 | 1 |
| NBA | F2 | reb | gbdt_phys_int_minus_gbdt_phys_main | brier | date | +0.000049 | [-0.000075, +0.000181] | 0.7825 | 1 |
| NBA | F2 | reb | gbdt_phys_int_minus_gbdt_phys_main | log_loss | game | +0.000098 | [-0.000169, +0.000381] | 0.7825 | 1 |
| NBA | F2 | reb | gbdt_phys_int_minus_gbdt_phys_main | log_loss | date | +0.000098 | [-0.000164, +0.000369] | 0.7667 | 1 |
| NBA | F2 | reb | gbdt_phys_int_minus_market | brier | game | -0.000382 | [-0.000817, +0.000092] | 0.5327 | 1 |
| NBA | F2 | reb | gbdt_phys_int_minus_market | brier | date | -0.000382 | [-0.000823, +0.000063] | 0.5156 | 1 |
| NBA | F2 | reb | gbdt_phys_int_minus_market | log_loss | game | -0.000780 | [-0.001696, +0.000227] | 0.5576 | 1 |
| NBA | F2 | reb | gbdt_phys_int_minus_market | log_loss | date | -0.000780 | [-0.001701, +0.000073] | 0.4962 | 1 |
| NBA | F2 | reb | mono_phys_int_minus_mono_phys_main | brier | game | +0.000058 | [-0.000032, +0.000153] | 0.6418 | 1 |
| NBA | F2 | reb | mono_phys_int_minus_mono_phys_main | brier | date | +0.000058 | [-0.000038, +0.000166] | 0.6506 | 1 |
| NBA | F2 | reb | mono_phys_int_minus_mono_phys_main | log_loss | game | +0.000118 | [-0.000049, +0.000304] | 0.6083 | 1 |
| NBA | F2 | reb | mono_phys_int_minus_mono_phys_main | log_loss | date | +0.000118 | [-0.000075, +0.000334] | 0.6283 | 1 |
| NBA | F2 | reb | mono_phys_int_minus_market | brier | game | -0.000373 | [-0.000809, +0.000014] | 0.4962 | 1 |
| NBA | F2 | reb | mono_phys_int_minus_market | brier | date | -0.000373 | [-0.000803, +0.000032] | 0.4962 | 1 |
| NBA | F2 | reb | mono_phys_int_minus_market | log_loss | game | -0.000760 | [-0.001650, +0.000092] | 0.4997 | 1 |
| NBA | F2 | reb | mono_phys_int_minus_market | log_loss | date | -0.000760 | [-0.001640, +0.000133] | 0.5223 | 1 |
| NBA | F2 | tpm | gbdt_phys_int_minus_gbdt_phys_main | brier | game | -0.000012 | [-0.000109, +0.000102] | 0.9169 | 1 |
| NBA | F2 | tpm | gbdt_phys_int_minus_gbdt_phys_main | brier | date | -0.000012 | [-0.000110, +0.000084] | 0.8993 | 1 |
| NBA | F2 | tpm | gbdt_phys_int_minus_gbdt_phys_main | log_loss | game | -0.000025 | [-0.000258, +0.000208] | 0.9112 | 1 |
| NBA | F2 | tpm | gbdt_phys_int_minus_gbdt_phys_main | log_loss | date | -0.000025 | [-0.000225, +0.000190] | 0.9054 | 1 |
| NBA | F2 | tpm | gbdt_phys_int_minus_market | brier | game | -0.000244 | [-0.000608, +0.000134] | 0.6099 | 1 |
| NBA | F2 | tpm | gbdt_phys_int_minus_market | brier | date | -0.000244 | [-0.000599, +0.000104] | 0.6139 | 1 |
| NBA | F2 | tpm | gbdt_phys_int_minus_market | log_loss | game | -0.000507 | [-0.001319, +0.000236] | 0.6152 | 1 |
| NBA | F2 | tpm | gbdt_phys_int_minus_market | log_loss | date | -0.000507 | [-0.001253, +0.000283] | 0.6161 | 1 |
| NBA | F2 | tpm | mono_phys_int_minus_mono_phys_main | brier | game | -0.000028 | [-0.000116, +0.000061] | 0.8561 | 1 |
| NBA | F2 | tpm | mono_phys_int_minus_mono_phys_main | brier | date | -0.000028 | [-0.000114, +0.000062] | 0.7931 | 1 |
| NBA | F2 | tpm | mono_phys_int_minus_mono_phys_main | log_loss | game | -0.000056 | [-0.000246, +0.000134] | 0.8148 | 1 |
| NBA | F2 | tpm | mono_phys_int_minus_mono_phys_main | log_loss | date | -0.000056 | [-0.000243, +0.000113] | 0.7903 | 1 |
| NBA | F2 | tpm | mono_phys_int_minus_market | brier | game | -0.000260 | [-0.000667, +0.000143] | 0.6283 | 1 |
| NBA | F2 | tpm | mono_phys_int_minus_market | brier | date | -0.000260 | [-0.000684, +0.000125] | 0.6152 | 1 |
| NBA | F2 | tpm | mono_phys_int_minus_market | log_loss | game | -0.000537 | [-0.001407, +0.000302] | 0.626 | 1 |
| NBA | F2 | tpm | mono_phys_int_minus_market | log_loss | date | -0.000537 | [-0.001428, +0.000420] | 0.6425 | 1 |
| NCAAB | F1 | all | gbdt_phys_int_minus_gbdt_phys_main | brier | game | +0.000146 | [-0.000155, +0.000432] | 0.7641 | 1 |
| NCAAB | F1 | all | gbdt_phys_int_minus_gbdt_phys_main | brier | date | +0.000146 | [-0.000164, +0.000433] | 0.7551 | 1 |
| NCAAB | F1 | all | gbdt_phys_int_minus_gbdt_phys_main | log_loss | game | +0.000293 | [-0.000340, +0.000912] | 0.6822 | 1 |
| NCAAB | F1 | all | gbdt_phys_int_minus_gbdt_phys_main | log_loss | date | +0.000293 | [-0.000322, +0.000887] | 0.7641 | 1 |
| NCAAB | F1 | all | gbdt_phys_int_minus_market | brier | game | +0.000255 | [-0.000054, +0.000568] | 0.5253 | 1 |
| NCAAB | F1 | all | gbdt_phys_int_minus_market | brier | date | +0.000255 | [-0.000033, +0.000568] | 0.5156 | 1 |
| NCAAB | F1 | all | gbdt_phys_int_minus_market | log_loss | game | +0.000511 | [-0.000102, +0.001123] | 0.5625 | 1 |
| NCAAB | F1 | all | gbdt_phys_int_minus_market | log_loss | date | +0.000511 | [-0.000069, +0.001174] | 0.5156 | 1 |
| NCAAB | F1 | all | mono_phys_int_minus_mono_phys_main | brier | game | +0.000116 | [-0.000204, +0.000413] | 0.7641 | 1 |
| NCAAB | F1 | all | mono_phys_int_minus_mono_phys_main | brier | date | +0.000116 | [-0.000157, +0.000395] | 0.7641 | 1 |
| NCAAB | F1 | all | mono_phys_int_minus_mono_phys_main | log_loss | game | +0.000233 | [-0.000407, +0.000890] | 0.776 | 1 |
| NCAAB | F1 | all | mono_phys_int_minus_mono_phys_main | log_loss | date | +0.000233 | [-0.000344, +0.000847] | 0.7641 | 1 |
| NCAAB | F1 | all | mono_phys_int_minus_market | brier | game | +0.000225 | [-0.000088, +0.000537] | 0.6083 | 1 |
| NCAAB | F1 | all | mono_phys_int_minus_market | brier | date | +0.000225 | [-0.000077, +0.000555] | 0.585 | 1 |
| NCAAB | F1 | all | mono_phys_int_minus_market | log_loss | game | +0.000451 | [-0.000192, +0.001128] | 0.6083 | 1 |
| NCAAB | F1 | all | mono_phys_int_minus_market | log_loss | date | +0.000451 | [-0.000134, +0.001070] | 0.5775 | 1 |
| NCAAB | F1 | all | gbdt_phys_main_minus_gbdt_base | brier | game | +0.000092 | [+0.000017, +0.000165] | 0.2438 | 1 |
| NCAAB | F1 | all | gbdt_phys_main_minus_gbdt_base | brier | date | +0.000092 | [+0.000027, +0.000153] | 0.1755 | 1 |
| NCAAB | F1 | all | gbdt_phys_main_minus_gbdt_base | log_loss | game | +0.000184 | [+0.000035, +0.000328] | 0.2438 | 1 |
| NCAAB | F1 | all | gbdt_phys_main_minus_gbdt_base | log_loss | date | +0.000184 | [+0.000048, +0.000322] | 0.2633 | 1 |
| NCAAB | F1 | all | mono_phys_main_minus_mono_base | brier | game | +0.000092 | [+0.000014, +0.000162] | 0.3094 | 1 |
| NCAAB | F1 | all | mono_phys_main_minus_mono_base | brier | date | +0.000092 | [+0.000021, +0.000162] | 0.2438 | 1 |
| NCAAB | F1 | all | mono_phys_main_minus_mono_base | log_loss | game | +0.000184 | [+0.000029, +0.000330] | 0.26 | 1 |
| NCAAB | F1 | all | mono_phys_main_minus_mono_base | log_loss | date | +0.000184 | [+0.000041, +0.000315] | 0.2438 | 1 |
| NCAAB | F1 | spread | gbdt_phys_int_minus_gbdt_phys_main | brier | game | -0.000036 | [-0.000391, +0.000347] | 0.9112 | 1 |
| NCAAB | F1 | spread | gbdt_phys_int_minus_gbdt_phys_main | brier | date | -0.000036 | [-0.000386, +0.000353] | 0.9062 | 1 |
| NCAAB | F1 | spread | gbdt_phys_int_minus_gbdt_phys_main | log_loss | game | -0.000073 | [-0.000784, +0.000634] | 0.9098 | 1 |
| NCAAB | F1 | spread | gbdt_phys_int_minus_gbdt_phys_main | log_loss | date | -0.000073 | [-0.000807, +0.000604] | 0.9098 | 1 |
| NCAAB | F1 | spread | gbdt_phys_int_minus_market | brier | game | +0.000162 | [-0.000219, +0.000546] | 0.7641 | 1 |
| NCAAB | F1 | spread | gbdt_phys_int_minus_market | brier | date | +0.000162 | [-0.000204, +0.000555] | 0.7641 | 1 |
| NCAAB | F1 | spread | gbdt_phys_int_minus_market | log_loss | game | +0.000323 | [-0.000379, +0.001019] | 0.7641 | 1 |
| NCAAB | F1 | spread | gbdt_phys_int_minus_market | log_loss | date | +0.000323 | [-0.000408, +0.001050] | 0.7641 | 1 |
| NCAAB | F1 | spread | mono_phys_int_minus_mono_phys_main | brier | game | -0.000135 | [-0.000506, +0.000210] | 0.7641 | 1 |
| NCAAB | F1 | spread | mono_phys_int_minus_mono_phys_main | brier | date | -0.000135 | [-0.000500, +0.000228] | 0.7641 | 1 |
| NCAAB | F1 | spread | mono_phys_int_minus_mono_phys_main | log_loss | game | -0.000270 | [-0.001033, +0.000435] | 0.7641 | 1 |
| NCAAB | F1 | spread | mono_phys_int_minus_mono_phys_main | log_loss | date | -0.000270 | [-0.000993, +0.000452] | 0.7641 | 1 |
| NCAAB | F1 | spread | mono_phys_int_minus_market | brier | game | +0.000063 | [-0.000333, +0.000482] | 0.8924 | 1 |
| NCAAB | F1 | spread | mono_phys_int_minus_market | brier | date | +0.000063 | [-0.000304, +0.000444] | 0.8984 | 1 |
| NCAAB | F1 | spread | mono_phys_int_minus_market | log_loss | game | +0.000127 | [-0.000651, +0.000863] | 0.8984 | 1 |
| NCAAB | F1 | spread | mono_phys_int_minus_market | log_loss | date | +0.000127 | [-0.000630, +0.000864] | 0.8947 | 1 |
| NCAAB | F1 | total | gbdt_phys_int_minus_gbdt_phys_main | brier | game | +0.000328 | [-0.000150, +0.000807] | 0.6099 | 1 |
| NCAAB | F1 | total | gbdt_phys_int_minus_gbdt_phys_main | brier | date | +0.000328 | [-0.000110, +0.000799] | 0.5775 | 1 |
| NCAAB | F1 | total | gbdt_phys_int_minus_gbdt_phys_main | log_loss | game | +0.000659 | [-0.000388, +0.001696] | 0.6283 | 1 |
| NCAAB | F1 | total | gbdt_phys_int_minus_gbdt_phys_main | log_loss | date | +0.000659 | [-0.000272, +0.001556] | 0.5775 | 1 |
| NCAAB | F1 | total | gbdt_phys_int_minus_market | brier | game | +0.000348 | [-0.000152, +0.000886] | 0.6099 | 1 |
| NCAAB | F1 | total | gbdt_phys_int_minus_market | brier | date | +0.000348 | [-0.000107, +0.000816] | 0.5775 | 1 |
| NCAAB | F1 | total | gbdt_phys_int_minus_market | log_loss | game | +0.000699 | [-0.000287, +0.001654] | 0.5908 | 1 |
| NCAAB | F1 | total | gbdt_phys_int_minus_market | log_loss | date | +0.000699 | [-0.000185, +0.001642] | 0.5645 | 1 |
| NCAAB | F1 | total | mono_phys_int_minus_mono_phys_main | brier | game | +0.000366 | [-0.000132, +0.000883] | 0.5775 | 1 |
| NCAAB | F1 | total | mono_phys_int_minus_mono_phys_main | brier | date | +0.000366 | [-0.000059, +0.000841] | 0.5327 | 1 |
| NCAAB | F1 | total | mono_phys_int_minus_mono_phys_main | log_loss | game | +0.000735 | [-0.000248, +0.001795] | 0.5977 | 1 |
| NCAAB | F1 | total | mono_phys_int_minus_mono_phys_main | log_loss | date | +0.000735 | [-0.000227, +0.001694] | 0.5775 | 1 |
| NCAAB | F1 | total | mono_phys_int_minus_market | brier | game | +0.000386 | [-0.000125, +0.000908] | 0.5775 | 1 |
| NCAAB | F1 | total | mono_phys_int_minus_market | brier | date | +0.000386 | [-0.000067, +0.000835] | 0.5281 | 1 |
| NCAAB | F1 | total | mono_phys_int_minus_market | log_loss | game | +0.000775 | [-0.000190, +0.001815] | 0.5576 | 1 |
| NCAAB | F1 | total | mono_phys_int_minus_market | log_loss | date | +0.000775 | [-0.000139, +0.001682] | 0.5156 | 1 |
| NCAAB | F2 | all | gbdt_phys_int_minus_gbdt_phys_main | brier | game | +0.000193 | [-0.000029, +0.000439] | 0.5156 | 1 |
| NCAAB | F2 | all | gbdt_phys_int_minus_gbdt_phys_main | brier | date | +0.000193 | [-0.000065, +0.000423] | 0.5645 | 1 |
| NCAAB | F2 | all | gbdt_phys_int_minus_gbdt_phys_main | log_loss | game | +0.000386 | [-0.000061, +0.000821] | 0.5156 | 1 |
| NCAAB | F2 | all | gbdt_phys_int_minus_gbdt_phys_main | log_loss | date | +0.000386 | [-0.000116, +0.000916] | 0.5625 | 1 |
| NCAAB | F2 | all | gbdt_phys_int_minus_market | brier | game | +0.000171 | [-0.000052, +0.000385] | 0.5775 | 1 |
| NCAAB | F2 | all | gbdt_phys_int_minus_market | brier | date | +0.000171 | [-0.000073, +0.000420] | 0.6099 | 1 |
| NCAAB | F2 | all | gbdt_phys_int_minus_market | log_loss | game | +0.000343 | [-0.000117, +0.000777] | 0.5775 | 1 |
| NCAAB | F2 | all | gbdt_phys_int_minus_market | log_loss | date | +0.000343 | [-0.000146, +0.000855] | 0.6099 | 1 |
| NCAAB | F2 | all | mono_phys_int_minus_mono_phys_main | brier | game | +0.000269 | [+0.000030, +0.000500] | 0.2633 | 1 |
| NCAAB | F2 | all | mono_phys_int_minus_mono_phys_main | brier | date | +0.000269 | [-0.000008, +0.000516] | 0.4962 | 1 |
| NCAAB | F2 | all | mono_phys_int_minus_mono_phys_main | log_loss | game | +0.000538 | [+0.000037, +0.000995] | 0.4546 | 1 |
| NCAAB | F2 | all | mono_phys_int_minus_mono_phys_main | log_loss | date | +0.000538 | [-0.000039, +0.001090] | 0.4962 | 1 |
| NCAAB | F2 | all | mono_phys_int_minus_market | brier | game | +0.000247 | [+0.000005, +0.000488] | 0.4628 | 1 |
| NCAAB | F2 | all | mono_phys_int_minus_market | brier | date | +0.000247 | [-0.000021, +0.000534] | 0.4962 | 1 |
| NCAAB | F2 | all | mono_phys_int_minus_market | log_loss | game | +0.000495 | [-0.000002, +0.000970] | 0.4646 | 1 |
| NCAAB | F2 | all | mono_phys_int_minus_market | log_loss | date | +0.000495 | [-0.000049, +0.001040] | 0.4962 | 1 |
| NCAAB | F2 | all | gbdt_phys_main_minus_gbdt_base | brier | game | -0.000004 | [-0.000040, +0.000033] | 0.9112 | 1 |
| NCAAB | F2 | all | gbdt_phys_main_minus_gbdt_base | brier | date | -0.000004 | [-0.000042, +0.000031] | 0.9045 | 1 |
| NCAAB | F2 | all | gbdt_phys_main_minus_gbdt_base | log_loss | game | -0.000007 | [-0.000080, +0.000061] | 0.9084 | 1 |
| NCAAB | F2 | all | gbdt_phys_main_minus_gbdt_base | log_loss | date | -0.000007 | [-0.000077, +0.000069] | 0.9093 | 1 |
| NCAAB | F2 | all | mono_phys_main_minus_mono_base | brier | game | -0.000004 | [-0.000040, +0.000033] | 0.9084 | 1 |
| NCAAB | F2 | all | mono_phys_main_minus_mono_base | brier | date | -0.000004 | [-0.000038, +0.000032] | 0.9169 | 1 |
| NCAAB | F2 | all | mono_phys_main_minus_mono_base | log_loss | game | -0.000007 | [-0.000080, +0.000070] | 0.9244 | 1 |
| NCAAB | F2 | all | mono_phys_main_minus_mono_base | log_loss | date | -0.000007 | [-0.000082, +0.000069] | 0.9307 | 1 |
| NCAAB | F2 | spread | gbdt_phys_int_minus_gbdt_phys_main | brier | game | +0.000002 | [-0.000315, +0.000312] | 0.9964 | 1 |
| NCAAB | F2 | spread | gbdt_phys_int_minus_gbdt_phys_main | brier | date | +0.000002 | [-0.000299, +0.000296] | 0.9858 | 1 |
| NCAAB | F2 | spread | gbdt_phys_int_minus_gbdt_phys_main | log_loss | game | +0.000005 | [-0.000554, +0.000584] | 0.9885 | 1 |
| NCAAB | F2 | spread | gbdt_phys_int_minus_gbdt_phys_main | log_loss | date | +0.000005 | [-0.000682, +0.000595] | 0.9917 | 1 |
| NCAAB | F2 | spread | gbdt_phys_int_minus_market | brier | game | -0.000047 | [-0.000350, +0.000234] | 0.8984 | 1 |
| NCAAB | F2 | spread | gbdt_phys_int_minus_market | brier | date | -0.000047 | [-0.000349, +0.000236] | 0.8984 | 1 |
| NCAAB | F2 | spread | gbdt_phys_int_minus_market | log_loss | game | -0.000094 | [-0.000676, +0.000526] | 0.8984 | 1 |
| NCAAB | F2 | spread | gbdt_phys_int_minus_market | log_loss | date | -0.000094 | [-0.000772, +0.000539] | 0.8984 | 1 |
| NCAAB | F2 | spread | mono_phys_int_minus_mono_phys_main | brier | game | -0.000026 | [-0.000317, +0.000257] | 0.9123 | 1 |
| NCAAB | F2 | spread | mono_phys_int_minus_mono_phys_main | brier | date | -0.000026 | [-0.000313, +0.000250] | 0.9084 | 1 |
| NCAAB | F2 | spread | mono_phys_int_minus_mono_phys_main | log_loss | game | -0.000052 | [-0.000607, +0.000503] | 0.9054 | 1 |
| NCAAB | F2 | spread | mono_phys_int_minus_mono_phys_main | log_loss | date | -0.000052 | [-0.000614, +0.000518] | 0.9051 | 1 |
| NCAAB | F2 | spread | mono_phys_int_minus_market | brier | game | -0.000076 | [-0.000363, +0.000200] | 0.8313 | 1 |
| NCAAB | F2 | spread | mono_phys_int_minus_market | brier | date | -0.000076 | [-0.000350, +0.000195] | 0.8038 | 1 |
| NCAAB | F2 | spread | mono_phys_int_minus_market | log_loss | game | -0.000151 | [-0.000694, +0.000363] | 0.7999 | 1 |
| NCAAB | F2 | spread | mono_phys_int_minus_market | log_loss | date | -0.000151 | [-0.000752, +0.000456] | 0.8543 | 1 |
| NCAAB | F2 | total | gbdt_phys_int_minus_gbdt_phys_main | brier | game | +0.000382 | [+0.000068, +0.000711] | 0.3849 | 1 |
| NCAAB | F2 | total | gbdt_phys_int_minus_gbdt_phys_main | brier | date | +0.000382 | [+0.000014, +0.000742] | 0.4532 | 1 |
| NCAAB | F2 | total | gbdt_phys_int_minus_gbdt_phys_main | log_loss | game | +0.000765 | [+0.000176, +0.001461] | 0.2438 | 1 |
| NCAAB | F2 | total | gbdt_phys_int_minus_gbdt_phys_main | log_loss | date | +0.000765 | [+0.000006, +0.001500] | 0.4637 | 1 |
| NCAAB | F2 | total | gbdt_phys_int_minus_market | brier | game | +0.000389 | [+0.000061, +0.000703] | 0.2438 | 1 |
| NCAAB | F2 | total | gbdt_phys_int_minus_market | brier | date | +0.000389 | [+0.000051, +0.000783] | 0.3311 | 1 |
| NCAAB | F2 | total | gbdt_phys_int_minus_market | log_loss | game | +0.000778 | [+0.000109, +0.001462] | 0.3723 | 1 |
| NCAAB | F2 | total | gbdt_phys_int_minus_market | log_loss | date | +0.000778 | [+0.000097, +0.001473] | 0.4076 | 1 |
| NCAAB | F2 | total | mono_phys_int_minus_mono_phys_main | brier | game | +0.000563 | [+0.000165, +0.000990] | 0.1755 | 1 |
| NCAAB | F2 | total | mono_phys_int_minus_mono_phys_main | brier | date | +0.000563 | [+0.000105, +0.000992] | 0.2438 | 1 |
| NCAAB | F2 | total | mono_phys_int_minus_mono_phys_main | log_loss | game | +0.001127 | [+0.000375, +0.001961] | 0.1755 | 1 |
| NCAAB | F2 | total | mono_phys_int_minus_mono_phys_main | log_loss | date | +0.001127 | [+0.000264, +0.001961] | 0.26 | 1 |
| NCAAB | F2 | total | mono_phys_int_minus_market | brier | game | +0.000569 | [+0.000172, +0.000977] | 0.1755 | 1 |
| NCAAB | F2 | total | mono_phys_int_minus_market | brier | date | +0.000569 | [+0.000111, +0.000997] | 0.2167 | 1 |
| NCAAB | F2 | total | mono_phys_int_minus_market | log_loss | game | +0.001140 | [+0.000328, +0.001936] | 0.1393 | 1 |
| NCAAB | F2 | total | mono_phys_int_minus_market | log_loss | date | +0.001140 | [+0.000258, +0.002031] | 0.2438 | 1 |
| NCAAB | F3 | all | gbdt_phys_int_minus_gbdt_phys_main | brier | game | +0.000121 | [-0.000163, +0.000408] | 0.7641 | 1 |
| NCAAB | F3 | all | gbdt_phys_int_minus_gbdt_phys_main | brier | date | +0.000121 | [-0.000201, +0.000469] | 0.7825 | 1 |
| NCAAB | F3 | all | gbdt_phys_int_minus_gbdt_phys_main | log_loss | game | +0.000243 | [-0.000317, +0.000818] | 0.7641 | 1 |
| NCAAB | F3 | all | gbdt_phys_int_minus_gbdt_phys_main | log_loss | date | +0.000243 | [-0.000433, +0.000903] | 0.7667 | 1 |
| NCAAB | F3 | all | gbdt_phys_int_minus_market | brier | game | +0.000176 | [-0.000134, +0.000498] | 0.6626 | 1 |
| NCAAB | F3 | all | gbdt_phys_int_minus_market | brier | date | +0.000176 | [-0.000160, +0.000529] | 0.7401 | 1 |
| NCAAB | F3 | all | gbdt_phys_int_minus_market | log_loss | game | +0.000352 | [-0.000273, +0.000972] | 0.6412 | 1 |
| NCAAB | F3 | all | gbdt_phys_int_minus_market | log_loss | date | +0.000352 | [-0.000296, +0.001110] | 0.7202 | 1 |
| NCAAB | F3 | all | mono_phys_int_minus_mono_phys_main | brier | game | +0.000058 | [-0.000289, +0.000408] | 0.8984 | 1 |
| NCAAB | F3 | all | mono_phys_int_minus_mono_phys_main | brier | date | +0.000058 | [-0.000280, +0.000425] | 0.8998 | 1 |
| NCAAB | F3 | all | mono_phys_int_minus_mono_phys_main | log_loss | game | +0.000118 | [-0.000547, +0.000764] | 0.8984 | 1 |
| NCAAB | F3 | all | mono_phys_int_minus_mono_phys_main | log_loss | date | +0.000118 | [-0.000603, +0.000823] | 0.8998 | 1 |
| NCAAB | F3 | all | mono_phys_int_minus_market | brier | game | +0.000113 | [-0.000214, +0.000469] | 0.7931 | 1 |
| NCAAB | F3 | all | mono_phys_int_minus_market | brier | date | +0.000113 | [-0.000272, +0.000501] | 0.866 | 1 |
| NCAAB | F3 | all | mono_phys_int_minus_market | log_loss | game | +0.000227 | [-0.000428, +0.000963] | 0.7825 | 1 |
| NCAAB | F3 | all | mono_phys_int_minus_market | log_loss | date | +0.000227 | [-0.000584, +0.001075] | 0.7983 | 1 |
| NCAAB | F3 | all | gbdt_phys_main_minus_gbdt_base | brier | game | +0.000024 | [-0.000039, +0.000086] | 0.7641 | 1 |
| NCAAB | F3 | all | gbdt_phys_main_minus_gbdt_base | brier | date | +0.000024 | [-0.000045, +0.000086] | 0.7641 | 1 |
| NCAAB | F3 | all | gbdt_phys_main_minus_gbdt_base | log_loss | game | +0.000048 | [-0.000073, +0.000179] | 0.7641 | 1 |
| NCAAB | F3 | all | gbdt_phys_main_minus_gbdt_base | log_loss | date | +0.000048 | [-0.000086, +0.000168] | 0.7641 | 1 |
| NCAAB | F3 | all | mono_phys_main_minus_mono_base | brier | game | +0.000024 | [-0.000036, +0.000086] | 0.7641 | 1 |
| NCAAB | F3 | all | mono_phys_main_minus_mono_base | brier | date | +0.000024 | [-0.000039, +0.000089] | 0.7713 | 1 |
| NCAAB | F3 | all | mono_phys_main_minus_mono_base | log_loss | game | +0.000048 | [-0.000079, +0.000173] | 0.7641 | 1 |
| NCAAB | F3 | all | mono_phys_main_minus_mono_base | log_loss | date | +0.000048 | [-0.000086, +0.000174] | 0.7892 | 1 |
| NCAAB | F3 | spread | gbdt_phys_int_minus_gbdt_phys_main | brier | game | -0.000097 | [-0.000416, +0.000264] | 0.8227 | 1 |
| NCAAB | F3 | spread | gbdt_phys_int_minus_gbdt_phys_main | brier | date | -0.000097 | [-0.000447, +0.000219] | 0.7999 | 1 |
| NCAAB | F3 | spread | gbdt_phys_int_minus_gbdt_phys_main | log_loss | game | -0.000195 | [-0.000877, +0.000498] | 0.8573 | 1 |
| NCAAB | F3 | spread | gbdt_phys_int_minus_gbdt_phys_main | log_loss | date | -0.000195 | [-0.000863, +0.000461] | 0.8148 | 1 |
| NCAAB | F3 | spread | gbdt_phys_int_minus_market | brier | game | +0.000005 | [-0.000387, +0.000434] | 0.997 | 1 |
| NCAAB | F3 | spread | gbdt_phys_int_minus_market | brier | date | +0.000005 | [-0.000410, +0.000404] | 0.9656 | 1 |
| NCAAB | F3 | spread | gbdt_phys_int_minus_market | log_loss | game | +0.000011 | [-0.000816, +0.000790] | 0.969 | 1 |
| NCAAB | F3 | spread | gbdt_phys_int_minus_market | log_loss | date | +0.000011 | [-0.000745, +0.000797] | 0.9662 | 1 |
| NCAAB | F3 | spread | mono_phys_int_minus_mono_phys_main | brier | game | -0.000160 | [-0.000492, +0.000176] | 0.7641 | 1 |
| NCAAB | F3 | spread | mono_phys_int_minus_mono_phys_main | brier | date | -0.000160 | [-0.000497, +0.000161] | 0.7018 | 1 |
| NCAAB | F3 | spread | mono_phys_int_minus_mono_phys_main | log_loss | game | -0.000321 | [-0.001021, +0.000368] | 0.7641 | 1 |
| NCAAB | F3 | spread | mono_phys_int_minus_mono_phys_main | log_loss | date | -0.000321 | [-0.001035, +0.000335] | 0.759 | 1 |
| NCAAB | F3 | spread | mono_phys_int_minus_market | brier | game | -0.000058 | [-0.000511, +0.000376] | 0.9039 | 1 |
| NCAAB | F3 | spread | mono_phys_int_minus_market | brier | date | -0.000058 | [-0.000435, +0.000366] | 0.9045 | 1 |
| NCAAB | F3 | spread | mono_phys_int_minus_market | log_loss | game | -0.000115 | [-0.000934, +0.000750] | 0.9045 | 1 |
| NCAAB | F3 | spread | mono_phys_int_minus_market | log_loss | date | -0.000115 | [-0.000902, +0.000710] | 0.9051 | 1 |
| NCAAB | F3 | total | gbdt_phys_int_minus_gbdt_phys_main | brier | game | +0.000339 | [-0.000113, +0.000800] | 0.5977 | 1 |
| NCAAB | F3 | total | gbdt_phys_int_minus_gbdt_phys_main | brier | date | +0.000339 | [-0.000157, +0.000885] | 0.6152 | 1 |
| NCAAB | F3 | total | gbdt_phys_int_minus_gbdt_phys_main | log_loss | game | +0.000680 | [-0.000188, +0.001577] | 0.5327 | 1 |
| NCAAB | F3 | total | gbdt_phys_int_minus_gbdt_phys_main | log_loss | date | +0.000680 | [-0.000386, +0.001724] | 0.6283 | 1 |
| NCAAB | F3 | total | gbdt_phys_int_minus_market | brier | game | +0.000346 | [-0.000135, +0.000785] | 0.5775 | 1 |
| NCAAB | F3 | total | gbdt_phys_int_minus_market | brier | date | +0.000346 | [-0.000239, +0.000878] | 0.6322 | 1 |
| NCAAB | F3 | total | gbdt_phys_int_minus_market | log_loss | game | +0.000694 | [-0.000159, +0.001694] | 0.5576 | 1 |
| NCAAB | F3 | total | gbdt_phys_int_minus_market | log_loss | date | +0.000694 | [-0.000438, +0.001832] | 0.6161 | 1 |
| NCAAB | F3 | total | mono_phys_int_minus_mono_phys_main | brier | game | +0.000277 | [-0.000291, +0.000852] | 0.7065 | 1 |
| NCAAB | F3 | total | mono_phys_int_minus_mono_phys_main | brier | date | +0.000277 | [-0.000421, +0.000931] | 0.7641 | 1 |
| NCAAB | F3 | total | mono_phys_int_minus_mono_phys_main | log_loss | game | +0.000556 | [-0.000505, +0.001626] | 0.6772 | 1 |
| NCAAB | F3 | total | mono_phys_int_minus_mono_phys_main | log_loss | date | +0.000556 | [-0.000937, +0.001946] | 0.7641 | 1 |
| NCAAB | F3 | total | mono_phys_int_minus_market | brier | game | +0.000284 | [-0.000259, +0.000817] | 0.6626 | 1 |
| NCAAB | F3 | total | mono_phys_int_minus_market | brier | date | +0.000284 | [-0.000406, +0.000963] | 0.7641 | 1 |
| NCAAB | F3 | total | mono_phys_int_minus_market | log_loss | game | +0.000570 | [-0.000587, +0.001631] | 0.709 | 1 |
| NCAAB | F3 | total | mono_phys_int_minus_market | log_loss | date | +0.000570 | [-0.000832, +0.001897] | 0.7667 | 1 |

## Proxy ROI, exact fees, and conformal gate

Historical asks are sportsbook-implied prices, not executable Kalshi quotes. ROI is therefore diagnostic only. The GH-008-style 90% residual lower-bound gate uses train-validation calibration and is not presumed to have coverage without forward confirmation.

| Sport | Fold | Group | Strategy | Fee | Selected | Post-fee ROI | Game 95% CI | Date 95% CI |
|---|---|---|---|---|---:|---:|---|---|
| NBA | F1 | all | gbdt_phys_int | taker | 2,049 | -2.74% | [-6.79%, +1.11%] | [-6.89%, +1.39%] |
| NBA | F1 | all | gbdt_phys_int | maker_stress | 4,322 | -2.36% | [-5.13%, +0.40%] | [-5.25%, +1.02%] |
| NBA | F1 | all | gbdt_phys_int_blend | taker | 1,993 | -2.94% | [-6.83%, +1.20%] | [-7.17%, +1.08%] |
| NBA | F1 | all | gbdt_phys_int_blend | maker_stress | 4,256 | -2.53% | [-5.13%, -0.04%] | [-5.47%, +0.80%] |
| NBA | F1 | all | mono_phys_int | taker | 1,867 | -3.23% | [-7.04%, +0.94%] | [-7.44%, +1.02%] |
| NBA | F1 | all | mono_phys_int | maker_stress | 3,873 | -2.97% | [-5.80%, +0.04%] | [-6.25%, +0.28%] |
| NBA | F1 | all | mono_phys_int_blend | taker | 1,867 | -3.23% | [-7.17%, +0.41%] | [-7.42%, +1.29%] |
| NBA | F1 | all | mono_phys_int_blend | maker_stress | 3,873 | -2.97% | [-5.96%, +0.10%] | [-6.02%, +0.26%] |
| NBA | F1 | all | gh008_conformal_phys_int | taker | 0 | n/a | n/a | n/a |
| NBA | F1 | all | gh008_conformal_phys_int | maker_stress | 0 | n/a | n/a | n/a |
| NBA | F1 | ast | gbdt_phys_int | taker | 417 | -10.46% | [-19.82%, -1.84%] | [-18.77%, -2.64%] |
| NBA | F1 | ast | gbdt_phys_int | maker_stress | 939 | -4.47% | [-9.76%, +1.28%] | [-9.81%, +0.69%] |
| NBA | F1 | ast | mono_phys_int | taker | 362 | -11.38% | [-20.04%, -2.36%] | [-19.25%, -2.79%] |
| NBA | F1 | ast | mono_phys_int | maker_stress | 769 | -5.33% | [-11.47%, +0.97%] | [-11.21%, +0.59%] |
| NBA | F1 | pts | gbdt_phys_int | taker | 557 | -0.55% | [-8.54%, +7.26%] | [-8.32%, +7.02%] |
| NBA | F1 | pts | gbdt_phys_int | maker_stress | 1,196 | -1.25% | [-6.35%, +4.03%] | [-6.88%, +4.65%] |
| NBA | F1 | pts | mono_phys_int | taker | 593 | +0.79% | [-6.67%, +8.42%] | [-6.52%, +8.87%] |
| NBA | F1 | pts | mono_phys_int | maker_stress | 1,222 | -1.41% | [-6.86%, +3.86%] | [-6.74%, +4.34%] |
| NBA | F1 | reb | gbdt_phys_int | taker | 757 | -0.63% | [-6.97%, +6.00%] | [-6.85%, +5.73%] |
| NBA | F1 | reb | gbdt_phys_int | maker_stress | 1,388 | -1.95% | [-6.25%, +2.50%] | [-6.72%, +2.43%] |
| NBA | F1 | reb | mono_phys_int | taker | 613 | -2.80% | [-9.69%, +3.93%] | [-9.53%, +4.31%] |
| NBA | F1 | reb | mono_phys_int | maker_stress | 1,163 | -2.98% | [-8.25%, +2.11%] | [-8.27%, +2.52%] |
| NBA | F1 | tpm | gbdt_phys_int | taker | 318 | -1.38% | [-10.06%, +8.18%] | [-9.91%, +6.33%] |
| NBA | F1 | tpm | gbdt_phys_int | maker_stress | 799 | -2.18% | [-7.93%, +3.81%] | [-7.59%, +3.83%] |
| NBA | F1 | tpm | mono_phys_int | taker | 299 | -1.99% | [-10.77%, +6.95%] | [-10.94%, +6.75%] |
| NBA | F1 | tpm | mono_phys_int | maker_stress | 719 | -2.97% | [-8.80%, +3.19%] | [-8.91%, +3.01%] |
| NBA | F2 | all | gbdt_phys_int | taker | 749 | +4.21% | [-2.00%, +10.25%] | [-3.20%, +11.45%] |
| NBA | F2 | all | gbdt_phys_int | maker_stress | 2,162 | +0.86% | [-3.44%, +4.96%] | [-3.67%, +4.99%] |
| NBA | F2 | all | gbdt_phys_int_blend | taker | 225 | +10.64% | [-0.54%, +22.73%] | [-1.44%, +23.53%] |
| NBA | F2 | all | gbdt_phys_int_blend | maker_stress | 720 | +1.77% | [-4.26%, +8.20%] | [-5.35%, +8.67%] |
| NBA | F2 | all | mono_phys_int | taker | 729 | +0.92% | [-5.44%, +6.76%] | [-5.25%, +6.90%] |
| NBA | F2 | all | mono_phys_int | maker_stress | 2,123 | +0.62% | [-3.24%, +4.78%] | [-3.81%, +4.35%] |
| NBA | F2 | all | mono_phys_int_blend | taker | 283 | +11.64% | [+0.93%, +21.89%] | [+0.01%, +22.99%] |
| NBA | F2 | all | mono_phys_int_blend | maker_stress | 906 | +2.98% | [-2.29%, +8.47%] | [-2.78%, +9.15%] |
| NBA | F2 | all | gh008_conformal_phys_int | taker | 0 | n/a | n/a | n/a |
| NBA | F2 | all | gh008_conformal_phys_int | maker_stress | 0 | n/a | n/a | n/a |
| NBA | F2 | ast | gbdt_phys_int | taker | 139 | -4.83% | [-21.78%, +11.70%] | [-22.00%, +11.15%] |
| NBA | F2 | ast | gbdt_phys_int | maker_stress | 414 | -5.68% | [-15.03%, +4.12%] | [-15.15%, +3.92%] |
| NBA | F2 | ast | mono_phys_int | taker | 164 | -6.50% | [-21.50%, +9.51%] | [-20.36%, +8.66%] |
| NBA | F2 | ast | mono_phys_int | maker_stress | 454 | -5.91% | [-14.79%, +3.05%] | [-15.02%, +2.58%] |
| NBA | F2 | pts | gbdt_phys_int | taker | 171 | +6.76% | [-7.29%, +19.76%] | [-6.78%, +20.33%] |
| NBA | F2 | pts | gbdt_phys_int | maker_stress | 558 | +1.05% | [-6.34%, +9.17%] | [-6.86%, +8.86%] |
| NBA | F2 | pts | mono_phys_int | taker | 112 | +3.55% | [-13.73%, +19.71%] | [-13.55%, +20.77%] |
| NBA | F2 | pts | mono_phys_int | maker_stress | 429 | +1.11% | [-7.98%, +9.43%] | [-7.58%, +10.46%] |
| NBA | F2 | reb | gbdt_phys_int | taker | 265 | +9.60% | [-0.43%, +19.78%] | [-0.85%, +19.91%] |
| NBA | F2 | reb | gbdt_phys_int | maker_stress | 689 | +3.00% | [-3.70%, +10.03%] | [-3.04%, +9.58%] |
| NBA | F2 | reb | mono_phys_int | taker | 244 | +0.21% | [-12.43%, +12.31%] | [-10.11%, +10.95%] |
| NBA | F2 | reb | mono_phys_int | maker_stress | 671 | +3.73% | [-2.84%, +10.75%] | [-2.83%, +10.06%] |
| NBA | F2 | tpm | gbdt_phys_int | taker | 174 | +0.92% | [-12.61%, +13.06%] | [-13.42%, +13.46%] |
| NBA | F2 | tpm | gbdt_phys_int | maker_stress | 501 | +3.08% | [-3.83%, +10.14%] | [-3.93%, +10.71%] |
| NBA | F2 | tpm | mono_phys_int | taker | 209 | +6.04% | [-5.38%, +17.03%] | [-5.17%, +16.84%] |
| NBA | F2 | tpm | mono_phys_int | maker_stress | 569 | +1.82% | [-4.70%, +7.79%] | [-4.53%, +9.05%] |
| NCAAB | F1 | all | gbdt_phys_int | taker | 51 | -13.18% | [-40.94%, +12.00%] | [-39.65%, +13.11%] |
| NCAAB | F1 | all | gbdt_phys_int | maker_stress | 295 | -11.00% | [-21.75%, +0.10%] | [-21.37%, -0.27%] |
| NCAAB | F1 | all | gbdt_phys_int_blend | taker | 0 | n/a | n/a | n/a |
| NCAAB | F1 | all | gbdt_phys_int_blend | maker_stress | 2 | -100.00% | [-100.00%, -100.00%] | [-100.00%, -100.00%] |
| NCAAB | F1 | all | mono_phys_int | taker | 85 | -13.19% | [-33.04%, +7.61%] | [-32.08%, +4.81%] |
| NCAAB | F1 | all | mono_phys_int | maker_stress | 477 | -14.70% | [-22.93%, -5.88%] | [-23.25%, -5.23%] |
| NCAAB | F1 | all | mono_phys_int_blend | taker | 5 | -24.81% | [-100.00%, +53.85%] | [-100.00%, +52.42%] |
| NCAAB | F1 | all | mono_phys_int_blend | maker_stress | 28 | -12.32% | [-45.97%, +22.17%] | [-46.13%, +25.44%] |
| NCAAB | F1 | all | gh008_conformal_phys_int | taker | 0 | n/a | n/a | n/a |
| NCAAB | F1 | all | gh008_conformal_phys_int | maker_stress | 0 | n/a | n/a | n/a |
| NCAAB | F1 | spread | gbdt_phys_int | taker | 34 | -12.94% | [-45.31%, +19.30%] | [-44.97%, +18.11%] |
| NCAAB | F1 | spread | gbdt_phys_int | maker_stress | 149 | -9.21% | [-24.48%, +4.84%] | [-24.02%, +4.22%] |
| NCAAB | F1 | spread | mono_phys_int | taker | 45 | +7.05% | [-17.70%, +31.91%] | [-20.72%, +29.90%] |
| NCAAB | F1 | spread | mono_phys_int | maker_stress | 190 | -13.06% | [-25.08%, -0.36%] | [-25.61%, +0.27%] |
| NCAAB | F1 | total | gbdt_phys_int | taker | 17 | -13.66% | [-56.78%, +29.36%] | [-56.72%, +29.52%] |
| NCAAB | F1 | total | gbdt_phys_int | maker_stress | 146 | -12.83% | [-27.06%, +2.52%] | [-26.91%, +1.95%] |
| NCAAB | F1 | total | mono_phys_int | taker | 40 | -35.76% | [-63.25%, -8.51%] | [-59.11%, -10.74%] |
| NCAAB | F1 | total | mono_phys_int | maker_stress | 287 | -15.79% | [-26.33%, -4.09%] | [-27.15%, -4.63%] |
| NCAAB | F2 | all | gbdt_phys_int | taker | 10 | +11.02% | [-44.93%, +67.58%] | [-44.92%, +67.24%] |
| NCAAB | F2 | all | gbdt_phys_int | maker_stress | 87 | +16.58% | [-3.00%, +34.12%] | [-0.54%, +34.58%] |
| NCAAB | F2 | all | gbdt_phys_int_blend | taker | 0 | n/a | n/a | n/a |
| NCAAB | F2 | all | gbdt_phys_int_blend | maker_stress | 0 | n/a | n/a | n/a |
| NCAAB | F2 | all | mono_phys_int | taker | 23 | +4.44% | [-35.80%, +44.67%] | [-36.15%, +43.04%] |
| NCAAB | F2 | all | mono_phys_int | maker_stress | 262 | -7.69% | [-18.72%, +3.75%] | [-18.82%, +3.83%] |
| NCAAB | F2 | all | mono_phys_int_blend | taker | 0 | n/a | n/a | n/a |
| NCAAB | F2 | all | mono_phys_int_blend | maker_stress | 0 | n/a | n/a | n/a |
| NCAAB | F2 | all | gh008_conformal_phys_int | taker | 0 | n/a | n/a | n/a |
| NCAAB | F2 | all | gh008_conformal_phys_int | maker_stress | 0 | n/a | n/a | n/a |
| NCAAB | F2 | spread | gbdt_phys_int | taker | 10 | +11.02% | [-45.03%, +67.64%] | [-45.10%, +67.64%] |
| NCAAB | F2 | spread | gbdt_phys_int | maker_stress | 58 | +13.32% | [-9.66%, +35.98%] | [-12.00%, +34.68%] |
| NCAAB | F2 | spread | mono_phys_int | taker | 19 | +6.95% | [-32.37%, +46.24%] | [-32.21%, +44.13%] |
| NCAAB | F2 | spread | mono_phys_int | maker_stress | 101 | -5.33% | [-24.04%, +13.05%] | [-24.09%, +12.63%] |
| NCAAB | F2 | total | gbdt_phys_int | taker | 0 | n/a | n/a | n/a |
| NCAAB | F2 | total | gbdt_phys_int | maker_stress | 29 | +23.09% | [-9.17%, +55.38%] | [-9.41%, +53.46%] |
| NCAAB | F2 | total | mono_phys_int | taker | 4 | -7.47% | [-100.00%, +84.67%] | [-100.00%, +84.67%] |
| NCAAB | F2 | total | mono_phys_int | maker_stress | 161 | -9.17% | [-24.28%, +5.03%] | [-25.27%, +6.60%] |
| NCAAB | F3 | all | gbdt_phys_int | taker | 5 | +10.80% | [-63.00%, +84.36%] | [-63.00%, +84.51%] |
| NCAAB | F3 | all | gbdt_phys_int | maker_stress | 33 | -26.04% | [-54.60%, +3.05%] | [-53.08%, +9.08%] |
| NCAAB | F3 | all | gbdt_phys_int_blend | taker | 0 | n/a | n/a | n/a |
| NCAAB | F3 | all | gbdt_phys_int_blend | maker_stress | 0 | n/a | n/a | n/a |
| NCAAB | F3 | all | mono_phys_int | taker | 8 | -30.78% | [-100.00%, +37.57%] | [-81.57%, +37.42%] |
| NCAAB | F3 | all | mono_phys_int | maker_stress | 50 | -21.12% | [-47.39%, +5.08%] | [-42.89%, +5.71%] |
| NCAAB | F3 | all | mono_phys_int_blend | taker | 0 | n/a | n/a | n/a |
| NCAAB | F3 | all | mono_phys_int_blend | maker_stress | 0 | n/a | n/a | n/a |
| NCAAB | F3 | all | gh008_conformal_phys_int | taker | 0 | n/a | n/a | n/a |
| NCAAB | F3 | all | gh008_conformal_phys_int | maker_stress | 0 | n/a | n/a | n/a |
| NCAAB | F3 | spread | gbdt_phys_int | taker | 4 | -7.57% | [-100.00%, +84.86%] | [-100.00%, +84.28%] |
| NCAAB | F3 | spread | gbdt_phys_int | maker_stress | 16 | -17.66% | [-64.71%, +29.23%] | [-62.27%, +37.89%] |
| NCAAB | F3 | spread | mono_phys_int | taker | 7 | -20.71% | [-73.54%, +56.97%] | [-73.52%, +57.25%] |
| NCAAB | F3 | spread | mono_phys_int | maker_stress | 20 | -5.98% | [-44.04%, +31.94%] | [-40.16%, +29.49%] |
| NCAAB | F3 | total | gbdt_phys_int | taker | 1 | +83.89% | [+83.89%, +83.89%] | [+83.89%, +83.89%] |
| NCAAB | F3 | total | gbdt_phys_int | maker_stress | 17 | -33.89% | [-77.97%, +10.40%] | [-75.11%, -0.51%] |
| NCAAB | F3 | total | mono_phys_int | taker | 1 | -100.00% | [-100.00%, -100.00%] | [-100.00%, -100.00%] |
| NCAAB | F3 | total | mono_phys_int | maker_stress | 30 | -31.20% | [-62.56%, +0.17%] | [-63.63%, +2.54%] |

## Forward real-ask check

- `data/real_kalshi_combos.jsonl` read-only audit: 997 Dec 1–22 records, 15,652 embedded legs, 10,810 legs with an ask and outcome; FBQ-240 physicality fields present on 0 legs. A no-refit feature-matched ROI / non-negative forward ask check is **not estimable** from the file.
- NBA raw `data/raw/nba_v2/` is present for the 2026-27 period, but the verified main-line matchup panel has no corresponding 2026-27 market rows; this cannot be treated as an OOS ask score.
- NCAAB 2026-27 game outcomes/box scores extend through Dec 2026, but the matched Dec real-ask feature legs required by FBQ-240 are not present in the combo source.

## Gate assessment and interpretation

- Multiplicity family: 732 test cells; BH q≤0.05: 0; Holm p≤0.05: 0.
- Physicality interaction out-of-sample predictive gate (both F1/F2 vs market and same-feature main-effect baseline): False
- F1/F2 positive post-fee ROI lower-CI plus BH gate: False; Dec real-ask replication: not estimable.
- The edge verdict does not credit sportsbook-implied proxy ROI or NCAAB box-score hit-rate alone. Individual player height/weight remains unavailable for the required NCAAB training fold, and NBA rim-zone / missing-center signals are absent.

## Artifacts and source paths

- `fbq240_run.py` — schema-checked causal feature assembly, model folds, clustered inference, fee, and multiplicity code.
- `fbq240_nba_ncaab_physicality_preds.csv` — compact OOS row-level predictions and physicality features.
- `fbq240_nba_ncaab_physicality_matchups.json` — metrics, fold checks, coverage, fee ROI, CIs, and corrected tests.
- Verified inputs: `fs_nba_base.parquet`, `fbq206_matchup_panel.parquet`, `data/nba_factors/player_features.pkl`, `data/nba_factors/team_games.pkl`, `fs_ncaab_features.parquet`, `fs_gbdt_ncaab_games_features.parquet`, `data/cbb/team_box_2023..2027.parquet`, `data/cbb/closing_lines.parquet`, and `data/real_kalshi_combos.jsonl` (read-only).
