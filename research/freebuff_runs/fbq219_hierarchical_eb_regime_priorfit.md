# FBQ-219 — Hierarchical Empirical-Bayes regime-conditioned prior-fit calibration (fixing Late-season drift)

Generated: 2026-12-22T20:38:22. Study: FBQ-219. Verdict: **NO EDGE**.

## 1. Hypothesis and scope

FBQ-188 established zero-refit CatBoost/XGB/LGBM prior-fit transfer as a large win (F2 CatBoost dBrier -0.006745 vs raw, 90%+ ECE 0.0019). FBQ-202 showed frozen CatBoost bias shifting to -0.004668 in Late season (F2) while a global online exponential-decay scalar intercept failed (dBrier +0.000016, HL60). This study tests whether a hierarchical Empirical-Bayes partial-pooling recalibrator conditioned on (season_phase x stat_type x price_bucket x spread_regime) isolates the late-season regime and beats frozen prior-fit pooled and Late in both F1 and F2.

## 2. Data and fixed walk-forward split

- Panel: `fs_parlay_legs.parquet` (NBA/NHL/NFL, FBQ-188 scope) with scored `p_prior`; NBA 2024-25/2025-26 rebuilt FBQ-174 `prior_over` (2023-24 rebuild vs scored mean abs diff +0.005461). `fs_nba_base.parquet`/`fs_nhl_dataset.parquet`/`fs_nfl_dataset.parquet` inventoried; their pregame features are carried in the leg panel `f_*` columns, so no join was needed. No SQLite opened.
- Slice: `0.80 <= p_prior <= 0.99`, finite hit. Month-day Nov 28-29 excluded in every year. Historical asks are sportsbook/consensus proxies; F3 forward asks are real Kalshi asks.
- Regime cells: `season_phase` = Early/Mid/Late by sport-season date span quartiles (FBQ-202 convention; F3 mapped onto prior-season span shifted +1y). `stat_type` = sport|market. `price_bucket` = ask bucket (<70, 70-80, 80-85, 85-90, 90-95, 95+). `spread_regime` = sport-calibrated pregame |spread|: NBA `f_blowout` Close<5/Mod<10/Blowout>=10; NFL `f_abs_spread` <3.5/<7/>=7; NHL |logit(f_close_ml)| <0.3/<0.7/>=0.7.
- Recalibrators are fit on **date-blocked 5-fold cross-fitted (OOF) prior-fit logits inside the train fold only** (leak-free: each OOF block's prior-fit model never saw that block's dates/games). Final frozen models are trained on all train rows and applied zero-refit to the test season, then recalibrated. Fitting recalibration on in-sample train logits would overstate frozen sharpness and is avoided.

| Fold | Train rows | Test rows | Test 90%+ (p_prior) | Test by sport | Train window | Test window |
|---|---|---|---|---|---|---|
| F1 | 99641 | 112327 | 62320 | NBA=110641, NFL=1610, NHL=76 | 2023-09-07 to 2024-04-16 | 2024-09-05 to 2025-04-13 |
| F2 | 211968 | 107661 | 59556 | NBA=105992, NFL=1598, NHL=71 | 2023-09-07 to 2025-04-13 | 2025-09-04 to 2026-04-12 |
| F3 | 319629 | 5055 | 1878 | NBA=4567, NHL=488 | 2023-09-07 to 2026-04-12 | 2026-11-11 to 2026-12-16 |

## 3. Frozen prior-fit reproduction and Early/Mid/Late bias (FBQ-188/202 check)

| Fold | Variant | n | Brier | LogLoss | ECE | bias (mean p - y) | dBrier vs raw |
|---|---|---|---|---|---|---|---|
| F1 | V0_RAW_PRIOR | 112327 | 0.1096 | 0.3776 | 0.0343 | +0.034329 | +0.000000 |
| F2 | V0_RAW_PRIOR | 107661 | 0.1073 | 0.3703 | 0.0312 | +0.031243 | +0.000000 |
| F3 | V0_RAW_PRIOR | 5055 | 0.1075 | 0.3674 | 0.0086 | +0.008623 | +0.000000 |
| F1 | V1_FROZEN_CAT | 112327 | 0.1028 | 0.3450 | 0.0063 | +0.001330 | -0.006798 |
| F2 | V1_FROZEN_CAT | 107661 | 0.1006 | 0.3393 | 0.0020 | -0.000456 | -0.006759 |
| F3 | V1_FROZEN_CAT | 5055 | 0.1083 | 0.3720 | 0.0088 | +0.004739 | +0.000826 |
| F1 | V1b_FROZEN_XGB | 112327 | 0.1028 | 0.3448 | 0.0039 | +0.001794 | -0.006780 |
| F2 | V1b_FROZEN_XGB | 107661 | 0.1008 | 0.3396 | 0.0008 | -0.000458 | -0.006563 |
| F3 | V1b_FROZEN_XGB | 5055 | 0.1087 | 0.3749 | 0.0123 | +0.007995 | +0.001182 |
| F1 | V1c_FROZEN_LGBM | 112327 | 0.1034 | 0.3466 | 0.0052 | +0.002643 | -0.006205 |
| F2 | V1c_FROZEN_LGBM | 107661 | 0.1011 | 0.3407 | 0.0027 | -0.000158 | -0.006180 |
| F3 | V1c_FROZEN_LGBM | 5055 | 0.1087 | 0.3748 | 0.0121 | +0.003894 | +0.001235 |
| F1 | V1d_FROZEN_ENS | 112327 | 0.1028 | 0.3447 | 0.0057 | +0.002404 | -0.006807 |
| F2 | V1d_FROZEN_ENS | 107661 | 0.1007 | 0.3394 | 0.0014 | -0.000074 | -0.006647 |
| F3 | V1d_FROZEN_ENS | 5055 | 0.1085 | 0.3736 | 0.0095 | +0.005753 | +0.001041 |

Phase bias of raw prior and frozen CatBoost (mean p - mean y):

| Fold | Variant | Early bias (n) | Mid bias (n) | Late bias (n) | Late Brier |
|---|---|---|---|---|---|
| F1 | V0_RAW_PRIOR | +0.038298 (27733) | +0.028608 (53433) | +0.040606 (31161) | 0.1145 |
| F1 | V1_FROZEN_CAT | +0.004321 (27733) | -0.000262 (53433) | +0.001399 (31161) | 0.1059 |
| F2 | V0_RAW_PRIOR | +0.036778 (28206) | +0.030407 (51864) | +0.027155 (27591) | 0.1044 |
| F2 | V1_FROZEN_CAT | +0.001065 (28206) | +0.000995 (51864) | -0.004741 (27591) | 0.0991 |
| F3 | V0_RAW_PRIOR | +0.013902 (550) | +0.007978 (4505) | NA | NA |
| F3 | V1_FROZEN_CAT | +0.001870 (550) | +0.005089 (4505) | NA | NA |

FBQ-202 (incl. small NCAAB slice, different feature set) reported frozen CAT F2 bias +0.001562 Early / +0.001661 Mid / -0.004668 Late; this NBA/NHL/NFL-only reproduction is the comparable FBQ-188-scope number.

## 4. Hierarchical EB design and diagnostics

Per cell c, Platt on frozen logit z: `logit(p_cal) = a_c*z + b_c`. Cell sampling covariance = inverse Fisher information at the cell MLE. Between-cell variances (tau_a^2, tau_b^2) per hierarchy level by DerSimonian-Laird moments. EB posterior combines cell precision with a Gaussian prior centred on the parent-level EB estimate: global -> stat -> {stat x price, phase x stat} -> phase x stat x price -> full. Test rows use the deepest level with train n>=100 and >=15 per class. `V3_CELL_PLATT_CAT` is the same chain with no shrinkage; `V2_GLOBAL_PLATT_CAT` is level-0 only; `V5_HIER_EB_CAT_COARSE` stops at phase x stat.

| Fold | Base | Global (a,b) on OOF | Level | tau2 slope | tau2 intercept | n cells (level) | n full cells | Test rows by deepest level used |
|---|---|---|---|---|---|---|---|---|
| F1 | CAT | 0.902, 0.167 | stat | 0.0354 | 0.0404 | 8 | 182 |  |
| F1 | CAT | 0.902, 0.167 | stat_price | 0.1676 | 0.1285 | 32 | 182 |  |
| F1 | CAT | 0.902, 0.167 | phase_stat | 0.0426 | 0.0721 | 23 | 182 |  |
| F1 | CAT | 0.902, 0.167 | phase_stat_price | 0.1688 | 0.1700 | 72 | 182 |  |
| F1 | CAT | 0.902, 0.167 | full | 0.1597 | 0.1863 | 182 | 182 | full=104746, phase_stat_price=6094, phase_stat=1388, stat_price=69, global=25, stat=5 |
| F1 | ENS | 0.885, 0.199 | stat | 0.0281 | 0.0340 | 8 | 182 |  |
| F1 | ENS | 0.885, 0.199 | stat_price | 0.1385 | 0.1033 | 32 | 182 |  |
| F1 | ENS | 0.885, 0.199 | phase_stat | 0.0352 | 0.0682 | 23 | 182 |  |
| F1 | ENS | 0.885, 0.199 | phase_stat_price | 0.1273 | 0.1140 | 72 | 182 |  |
| F1 | ENS | 0.885, 0.199 | full | 0.1265 | 0.1379 | 182 | 182 | full=104746, phase_stat_price=6094, phase_stat=1388, stat_price=69, global=25, stat=5 |
| F2 | CAT | 0.986, 0.018 | stat | 0.0117 | 0.0160 | 8 | 210 |  |
| F2 | CAT | 0.986, 0.018 | stat_price | 0.1341 | 0.1056 | 35 | 210 |  |
| F2 | CAT | 0.986, 0.018 | phase_stat | 0.0116 | 0.0239 | 24 | 210 |  |
| F2 | CAT | 0.986, 0.018 | phase_stat_price | 0.1124 | 0.1031 | 82 | 210 |  |
| F2 | CAT | 0.986, 0.018 | full | 0.1094 | 0.1258 | 210 | 210 | full=106204, phase_stat_price=1190, phase_stat=261, global=6 |
| F2 | ENS | 0.977, 0.027 | stat | 0.0067 | 0.0083 | 8 | 210 |  |
| F2 | ENS | 0.977, 0.027 | stat_price | 0.0897 | 0.0694 | 35 | 210 |  |
| F2 | ENS | 0.977, 0.027 | phase_stat | 0.0073 | 0.0178 | 24 | 210 |  |
| F2 | ENS | 0.977, 0.027 | phase_stat_price | 0.0728 | 0.0672 | 82 | 210 |  |
| F2 | ENS | 0.977, 0.027 | full | 0.0813 | 0.0976 | 210 | 210 | full=106204, phase_stat_price=1190, phase_stat=261, global=6 |
| F3 | CAT | 1.008, -0.017 | stat | 0.0056 | 0.0090 | 8 | 224 |  |
| F3 | CAT | 1.008, -0.017 | stat_price | 0.0920 | 0.0957 | 36 | 224 |  |
| F3 | CAT | 1.008, -0.017 | phase_stat | 0.0066 | 0.0108 | 24 | 224 |  |
| F3 | CAT | 1.008, -0.017 | phase_stat_price | 0.0878 | 0.0871 | 84 | 224 |  |
| F3 | CAT | 1.008, -0.017 | full | 0.0776 | 0.0917 | 224 | 224 | phase_stat_price=4567, phase_stat=381, global=107 |

## 5. OOS proper scores vs frozen CatBoost (primary gate: pooled + Late, F1 & F2)

Paired deltas are challenger minus frozen CAT (negative better). Date-clustered 95% CI (B=1000); gid CIs in JSON.

| Variant | Fold | Slice | n | Brier (frozen) | dBrier | dBrier date CI | dLL | dLL date CI | ECE (frozen) | bias |
|---|---|---|---|---|---|---|---|---|---|---|
| V2_GLOBAL_PLATT_CAT | F1 | pooled | 112327 | 0.1029 (0.1028) | +0.000091 | [+0.000020, +0.000168] | +0.000590 | [+0.000392, +0.000804] | 0.0104 (0.0063) | +0.001101 |
| V2_GLOBAL_PLATT_CAT | F1 | Late | 31161 | 0.1060 (0.1059) | +0.000125 | [-0.000063, +0.000324] | +0.000723 | [+0.000238, +0.001200] | 0.0123 (0.0091) | +0.001634 |
| V2_GLOBAL_PLATT_CAT | F2 | pooled | 107661 | 0.1006 (0.1006) | +0.000000 | [-0.000008, +0.000007] | +0.000031 | [-0.000003, +0.000063] | 0.0021 (0.0020) | -0.001094 |
| V2_GLOBAL_PLATT_CAT | F2 | Late | 27591 | 0.0991 (0.0991) | -0.000011 | [-0.000026, +0.000003] | -0.000003 | [-0.000078, +0.000066] | 0.0054 (0.0048) | -0.005368 |
| V2_GLOBAL_PLATT_CAT | F3 | pooled | 5055 | 0.1083 (0.1083) | -0.000002 | [-0.000017, +0.000010] | +0.000014 | [-0.000042, +0.000060] | 0.0089 (0.0088) | +0.004576 |
| V2_GLOBAL_PLATT_CAT | F3 | Late | failed | | | | | | | |
| V3_CELL_PLATT_CAT | F1 | pooled | 112327 | 0.1035 (0.1028) | +0.000729 | [+0.000465, +0.000986] | +0.002424 | [+0.001631, +0.003177] | 0.0019 (0.0063) | -0.000233 |
| V3_CELL_PLATT_CAT | F1 | Late | 31161 | 0.1069 (0.1059) | +0.001055 | [+0.000385, +0.001638] | +0.003734 | [+0.002095, +0.005415] | 0.0091 (0.0091) | -0.003938 |
| V3_CELL_PLATT_CAT | F2 | pooled | 107661 | 0.1009 (0.1006) | +0.000355 | [+0.000198, +0.000516] | +0.000974 | [+0.000521, +0.001415] | 0.0026 (0.0020) | -0.001078 |
| V3_CELL_PLATT_CAT | F2 | Late | 27591 | 0.0994 (0.0991) | +0.000278 | [-0.000067, +0.000621] | +0.001245 | [+0.000383, +0.002152] | 0.0078 (0.0048) | -0.005704 |
| V3_CELL_PLATT_CAT | F3 | pooled | 5055 | 0.1086 (0.1083) | +0.000301 | [+0.000091, +0.000696] | +0.001462 | [+0.000466, +0.002978] | 0.0118 (0.0088) | +0.002982 |
| V3_CELL_PLATT_CAT | F3 | Late | failed | | | | | | | |
| V4_HIER_EB_CAT | F1 | pooled | 112327 | 0.1032 (0.1028) | +0.000395 | [+0.000158, +0.000602] | +0.001497 | [+0.000837, +0.002183] | 0.0019 (0.0063) | -0.000962 |
| V4_HIER_EB_CAT | F1 | Late | 31161 | 0.1068 (0.1059) | +0.000879 | [+0.000268, +0.001434] | +0.003393 | [+0.001735, +0.004931] | 0.0078 (0.0091) | -0.005103 |
| V4_HIER_EB_CAT | F2 | pooled | 107661 | 0.1007 (0.1006) | +0.000188 | [+0.000060, +0.000320] | +0.000451 | [+0.000106, +0.000831] | 0.0022 (0.0020) | -0.001462 |
| V4_HIER_EB_CAT | F2 | Late | 27591 | 0.0992 (0.0991) | +0.000041 | [-0.000179, +0.000242] | +0.000397 | [-0.000157, +0.000955] | 0.0068 (0.0048) | -0.006679 |
| V4_HIER_EB_CAT | F3 | pooled | 5055 | 0.1085 (0.1083) | +0.000123 | [-0.000010, +0.000294] | +0.000684 | [+0.000068, +0.001497] | 0.0106 (0.0088) | +0.003896 |
| V4_HIER_EB_CAT | F3 | Late | failed | | | | | | | |
| V5_HIER_EB_CAT_COARSE | F1 | pooled | 112327 | 0.1031 (0.1028) | +0.000267 | [+0.000095, +0.000444] | +0.000945 | [+0.000478, +0.001404] | 0.0051 (0.0063) | +0.000980 |
| V5_HIER_EB_CAT_COARSE | F1 | Late | 31161 | 0.1066 (0.1059) | +0.000725 | [+0.000179, +0.001254] | +0.002571 | [+0.001204, +0.003824] | 0.0161 (0.0091) | -0.001071 |
| V5_HIER_EB_CAT_COARSE | F2 | pooled | 107661 | 0.1006 (0.1006) | +0.000055 | [-0.000008, +0.000128] | +0.000108 | [-0.000121, +0.000330] | 0.0017 (0.0020) | -0.000991 |
| V5_HIER_EB_CAT_COARSE | F2 | Late | 27591 | 0.0991 (0.0991) | -0.000061 | [-0.000155, +0.000035] | -0.000037 | [-0.000333, +0.000238] | 0.0061 (0.0048) | -0.006084 |
| V5_HIER_EB_CAT_COARSE | F3 | pooled | 5055 | 0.1085 (0.1083) | +0.000149 | [+0.000010, +0.000359] | +0.000741 | [+0.000175, +0.001472] | 0.0120 (0.0088) | +0.004155 |
| V5_HIER_EB_CAT_COARSE | F3 | Late | failed | | | | | | | |
| V7_ONLINE_CAT_HL30 | F1 | pooled | 112327 | 0.1028 (0.1028) | +0.000043 | [-0.000023, +0.000110] | +0.000155 | [-0.000038, +0.000356] | 0.0053 (0.0063) | -0.000431 |
| V7_ONLINE_CAT_HL30 | F1 | Late | 31161 | 0.1060 (0.1059) | +0.000075 | [-0.000064, +0.000213] | +0.000173 | [-0.000119, +0.000460] | 0.0084 (0.0091) | +0.000901 |
| V7_ONLINE_CAT_HL30 | F2 | pooled | 107661 | 0.1006 (0.1006) | +0.000070 | [+0.000014, +0.000130] | +0.000211 | [+0.000067, +0.000357] | 0.0022 (0.0020) | -0.001376 |
| V7_ONLINE_CAT_HL30 | F2 | Late | 27591 | 0.0992 (0.0991) | +0.000057 | [-0.000005, +0.000134] | +0.000154 | [+0.000002, +0.000348] | 0.0058 (0.0048) | -0.005750 |
| V7_ONLINE_CAT_HL30 | F3 | pooled | 5055 | 0.1088 (0.1083) | +0.000508 | [+0.000101, +0.001205] | +0.002308 | [+0.000577, +0.005372] | 0.0085 (0.0088) | +0.005582 |
| V7_ONLINE_CAT_HL30 | F3 | Late | failed | | | | | | | |
| V8_ONLINE_CAT_HL60 | F1 | pooled | 112327 | 0.1028 (0.1028) | +0.000025 | [-0.000026, +0.000082] | +0.000083 | [-0.000039, +0.000208] | 0.0060 (0.0063) | -0.000262 |
| V8_ONLINE_CAT_HL60 | F1 | Late | 31161 | 0.1059 (0.1059) | +0.000059 | [-0.000068, +0.000193] | +0.000128 | [-0.000116, +0.000382] | 0.0089 (0.0091) | +0.000835 |
| V8_ONLINE_CAT_HL60 | F2 | pooled | 107661 | 0.1006 (0.1006) | +0.000029 | [-0.000012, +0.000070] | +0.000086 | [-0.000009, +0.000181] | 0.0026 (0.0020) | -0.000857 |
| V8_ONLINE_CAT_HL60 | F2 | Late | 27591 | 0.0992 (0.0991) | +0.000030 | [-0.000014, +0.000089] | +0.000076 | [-0.000042, +0.000205] | 0.0053 (0.0048) | -0.005295 |
| V8_ONLINE_CAT_HL60 | F3 | pooled | 5055 | 0.1086 (0.1083) | +0.000243 | [-0.000011, +0.000717] | +0.001036 | [+0.000100, +0.002880] | 0.0063 (0.0088) | +0.003835 |
| V8_ONLINE_CAT_HL60 | F3 | Late | failed | | | | | | | |
| V6_HIER_EB_ENS | F1 | pooled | 112327 | 0.1032 (0.1028) | +0.000362 | [+0.000125, +0.000589] | +0.001151 | [+0.000400, +0.001863] | 0.0019 (0.0063) | -0.000836 |
| V6_HIER_EB_ENS | F1 | Late | 31161 | 0.1068 (0.1059) | +0.000892 | [+0.000271, +0.001443] | +0.003154 | [+0.001568, +0.004596] | 0.0063 (0.0091) | -0.003254 |
| V6_HIER_EB_ENS | F2 | pooled | 107661 | 0.1008 (0.1006) | +0.000276 | [+0.000117, +0.000432] | +0.000626 | [+0.000124, +0.001083] | 0.0024 (0.0020) | -0.001883 |
| V6_HIER_EB_ENS | F2 | Late | 27591 | 0.0994 (0.0991) | +0.000257 | [+0.000005, +0.000506] | +0.000939 | [+0.000160, +0.001729] | 0.0085 (0.0048) | -0.007843 |
| V6_HIER_EB_ENS | F3 | pooled | failed | | | | | | | |
| V6_HIER_EB_ENS | F3 | Late | failed | | | | | | | |

## 6. 90%+ tail slice (p_prior>=0.90, FBQ-188 definition)

| Variant | Fold | n | Brier | dBrier vs frozenCAT | dBrier date CI | tail ECE (frozen) |
|---|---|---|---|---|---|---|
| V1_FROZEN_CAT | F1 | 62320 | 0.0724 | NA | [NA, NA] | 0.0059 (0.0059) |
| V1_FROZEN_CAT | F2 | 59556 | 0.0693 | NA | [NA, NA] | 0.0029 (0.0029) |
| V1_FROZEN_CAT | F3 | 1878 | 0.0718 | NA | [NA, NA] | 0.0184 (0.0184) |
| V2_GLOBAL_PLATT_CAT | F1 | 62320 | 0.0725 | +0.000044 | [-0.000014, +0.000103] | 0.0095 (0.0059) |
| V2_GLOBAL_PLATT_CAT | F2 | 59556 | 0.0693 | +0.000003 | [-0.000004, +0.000011] | 0.0034 (0.0029) |
| V2_GLOBAL_PLATT_CAT | F3 | 1878 | 0.0718 | +0.000007 | [-0.000001, +0.000016] | 0.0185 (0.0184) |
| V3_CELL_PLATT_CAT | F1 | 62320 | 0.0728 | +0.000404 | [+0.000174, +0.000619] | 0.0019 (0.0059) |
| V3_CELL_PLATT_CAT | F2 | 59556 | 0.0694 | +0.000070 | [-0.000073, +0.000214] | 0.0026 (0.0029) |
| V3_CELL_PLATT_CAT | F3 | 1878 | 0.0721 | +0.000279 | [-0.000033, +0.000736] | 0.0200 (0.0184) |
| V4_HIER_EB_CAT | F1 | 62320 | 0.0727 | +0.000275 | [+0.000082, +0.000473] | 0.0022 (0.0059) |
| V4_HIER_EB_CAT | F2 | 59556 | 0.0694 | +0.000033 | [-0.000073, +0.000162] | 0.0017 (0.0029) |
| V4_HIER_EB_CAT | F3 | 1878 | 0.0720 | +0.000176 | [-0.000006, +0.000489] | 0.0206 (0.0184) |
| V5_HIER_EB_CAT_COARSE | F1 | 62320 | 0.0726 | NA | [NA, NA] | 0.0048 (0.0059) |
| V5_HIER_EB_CAT_COARSE | F2 | 59556 | 0.0693 | NA | [NA, NA] | 0.0017 (0.0029) |
| V5_HIER_EB_CAT_COARSE | F3 | 1878 | 0.0720 | NA | [NA, NA] | 0.0214 (0.0184) |
| V8_ONLINE_CAT_HL60 | F1 | 62320 | 0.0724 | -0.000005 | [-0.000045, +0.000035] | 0.0063 (0.0059) |
| V8_ONLINE_CAT_HL60 | F2 | 59556 | 0.0693 | +0.000014 | [-0.000015, +0.000045] | 0.0024 (0.0029) |
| V8_ONLINE_CAT_HL60 | F3 | 1878 | 0.0720 | +0.000204 | [-0.000014, +0.000678] | 0.0173 (0.0184) |

## 7. Selected-leg post-fee ROI (taker primary; selection p > ask + fee)

Exact Kalshi taker fee `ceil(0.07*a*(1-a)*100)/100`. Maker sensitivity (selection with maker fee `ceil(0.0175*a*(1-a)*100)/100`) in JSON for frozen CAT and EB CAT. F1/F2 asks are historical proxies; F3 asks are real Kalshi asks.

| Variant | Fold | n selected (taker) | ROI post-fee taker | Date CI | Gid CI |
|---|---|---|---|---|---|
| V0_RAW_PRIOR | F1 | 54295 | -0.0189 | [-0.0261, -0.0125] | [-0.0258, -0.0126] |
| V0_RAW_PRIOR | F2 | 51234 | -0.0123 | [-0.0189, -0.0053] | [-0.0194, -0.0058] |
| V0_RAW_PRIOR | F3 | 272 | -0.0106 | [-0.0652, +0.0455] | [-0.0599, +0.0337] |
| V1_FROZEN_CAT | F1 | 27539 | +0.0242 | [+0.0169, +0.0313] | [+0.0171, +0.0315] |
| V1_FROZEN_CAT | F2 | 26310 | +0.0288 | [+0.0217, +0.0355] | [+0.0211, +0.0362] |
| V1_FROZEN_CAT | F3 | 1052 | -0.0128 | [-0.0323, +0.0143] | [-0.0336, +0.0093] |
| V1b_FROZEN_XGB | F1 | 29724 | +0.0179 | [+0.0112, +0.0243] | [+0.0108, +0.0248] |
| V1b_FROZEN_XGB | F2 | 27244 | +0.0239 | [+0.0172, +0.0308] | [+0.0156, +0.0313] |
| V1b_FROZEN_XGB | F3 | 1211 | -0.0229 | [-0.0451, +0.0003] | [-0.0463, -0.0011] |
| V1c_FROZEN_LGBM | F1 | 33241 | +0.0109 | [+0.0036, +0.0178] | [+0.0045, +0.0177] |
| V1c_FROZEN_LGBM | F2 | 29151 | +0.0196 | [+0.0128, +0.0260] | [+0.0119, +0.0268] |
| V1c_FROZEN_LGBM | F3 | 1211 | -0.0215 | [-0.0419, +0.0023] | [-0.0427, +0.0013] |
| V1d_FROZEN_ENS | F1 | 29470 | +0.0199 | [+0.0133, +0.0265] | [+0.0124, +0.0267] |
| V1d_FROZEN_ENS | F2 | 27003 | +0.0262 | [+0.0196, +0.0325] | [+0.0184, +0.0334] |
| V1d_FROZEN_ENS | F3 | 1174 | -0.0202 | [-0.0405, +0.0025] | [-0.0429, +0.0021] |
| V2_GLOBAL_PLATT_CAT | F1 | 27559 | +0.0216 | [+0.0135, +0.0293] | [+0.0138, +0.0300] |
| V2_GLOBAL_PLATT_CAT | F2 | 25718 | +0.0295 | [+0.0223, +0.0363] | [+0.0223, +0.0368] |
| V2_GLOBAL_PLATT_CAT | F3 | 1038 | -0.0098 | [-0.0275, +0.0202] | [-0.0306, +0.0110] |
| V3_CELL_PLATT_CAT | F1 | 28773 | +0.0061 | [-0.0004, +0.0128] | [-0.0002, +0.0126] |
| V3_CELL_PLATT_CAT | F2 | 27952 | +0.0201 | [+0.0136, +0.0265] | [+0.0131, +0.0270] |
| V3_CELL_PLATT_CAT | F3 | 1026 | -0.0236 | [-0.0469, +0.0047] | [-0.0472, -0.0011] |
| V4_HIER_EB_CAT | F1 | 27155 | +0.0112 | [+0.0039, +0.0180] | [+0.0045, +0.0178] |
| V4_HIER_EB_CAT | F2 | 26586 | +0.0238 | [+0.0167, +0.0305] | [+0.0165, +0.0309] |
| V4_HIER_EB_CAT | F3 | 1060 | -0.0193 | [-0.0407, +0.0054] | [-0.0392, +0.0039] |
| V5_HIER_EB_CAT_COARSE | F1 | 28947 | +0.0172 | [+0.0090, +0.0250] | [+0.0100, +0.0243] |
| V5_HIER_EB_CAT_COARSE | F2 | 25938 | +0.0291 | [+0.0218, +0.0356] | [+0.0214, +0.0355] |
| V5_HIER_EB_CAT_COARSE | F3 | 1114 | -0.0100 | [-0.0296, +0.0169] | [-0.0314, +0.0112] |
| V6_HIER_EB_ENS | F1 | 27539 | +0.0122 | [+0.0051, +0.0187] | [+0.0061, +0.0189] |
| V6_HIER_EB_ENS | F2 | 26541 | +0.0214 | [+0.0146, +0.0276] | [+0.0144, +0.0283] |
| V7_ONLINE_CAT_HL30 | F1 | 26041 | +0.0265 | [+0.0184, +0.0341] | [+0.0186, +0.0339] |
| V7_ONLINE_CAT_HL30 | F2 | 25927 | +0.0295 | [+0.0220, +0.0369] | [+0.0220, +0.0371] |
| V7_ONLINE_CAT_HL30 | F3 | 1217 | -0.0205 | [-0.0407, +0.0033] | [-0.0400, +0.0005] |
| V8_ONLINE_CAT_HL60 | F1 | 26170 | +0.0269 | [+0.0189, +0.0344] | [+0.0197, +0.0336] |
| V8_ONLINE_CAT_HL60 | F2 | 26205 | +0.0288 | [+0.0215, +0.0359] | [+0.0212, +0.0357] |
| V8_ONLINE_CAT_HL60 | F3 | 1061 | -0.0242 | [-0.0546, +0.0016] | [-0.0449, -0.0022] |

## 8. Multiplicity and gate

- Tests logged: 254; min p=+0.000999; min BH q=+0.005639; min Holm=+0.253746; BH q<=0.05: 46; Holm<=0.05: 0. BH+Holm over ALL logged tests (pooled/Late/90+ Brier+LL gid+date, ECE date for EB, vs-raw frozen tests, taker-ROI gid/date).
- DEPLOYABLE FIX gate (pre-registered): hierarchical EB beats frozen FBQ-188 CAT on pooled AND Late Brier/log-loss in both F1 and F2 with date-clustered 95% CI < 0 and BH q<=0.05 (max q over Brier/LL date+gid in slice). EDGE additionally requires taker-selected ROI >0 with date CI>0, BH q<=0.05, and >= frozen CAT point ROI, in both folds.

| Variant | F1 pooled | F1 Late | F2 pooled | F2 Late | DEPLOYABLE FIX | EDGE |
|---|---|---|---|---|---|---|
| V2_GLOBAL_PLATT_CAT | fail | fail | fail | fail | False | False |
| V3_CELL_PLATT_CAT | fail | fail | fail | fail | False | False |
| V4_HIER_EB_CAT | fail | fail | fail | fail | False | False |
| V5_HIER_EB_CAT_COARSE | fail | fail | fail | fail | False | False |
| V7_ONLINE_CAT_HL30 | fail | fail | fail | fail | False | False |
| V8_ONLINE_CAT_HL60 | fail | fail | fail | fail | False | False |
| V6_HIER_EB_ENS | fail | fail | fail | fail | False | False |

## 9. Verdict and caveats

**NO EDGE** — headline variant `V4_HIER_EB_CAT`. Blind recompute: PROMOTE_OK; frozen evaluator rc=0 for all runs: True. Runtime 258s.

Caveats: (i) F1/F2 asks are sportsbook/consensus proxies, so ROI is proxy-executable only; F3 uses real Kalshi asks and is secondary (no ENS OOF for F3, CAT-only OOF). (ii) Recalibrators are fit on cross-fitted OOF logits within train (date-blocked; blocks span seasons so a block's training set includes later train dates — test season remains strictly future). (iii) Phase uses ex-post sport-season date span (schedule-known in practice, FBQ-202 convention). (iv) Spread regime is sport-calibrated from pregame proxies (NBA f_blowout is a rating-based spread proxy, NFL f_abs_spread, NHL moneyline-implied); measurement error attenuates regime signals. (v) NCAAB excluded (FBQ-188 scope), so F2 Late bias differs slightly from FBQ-202's -0.004668. (vi) Online HL baselines warm-start on in-sample train frozen logits exactly as FBQ-202.

## 10. Artifacts

- `fbq219_hierarchical_eb_regime_priorfit.py`, `.json`, `.md`
- `fbq219_work/eval/*.json` compact frozen-evaluator outputs; `fbq219_work/fbq219_headline_claims.json`; `fbq219_work/fbq219_blind_recompute.json`. Intermediate prediction CSVs deleted after evaluation.
