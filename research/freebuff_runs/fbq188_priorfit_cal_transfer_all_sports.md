# FBQ-188 — GH-010 prior-fit zero-refit calibration transfer (XGB/LGBM/CatBoost/TabICL) on NBA, NHL & NFL 80%-99% legs

Generated: 2026-12-21T17:08:30. Study: FBQ-188. Verdict: **EDGE**.

## 1. Hypothesis and scope

GH-010 showed prior-fit zero-refit calibration beat raw priors and segment Platt on NCAAB (dBrier -0.0162 H1, -0.0057 forward). This study applies the same transfer to NBA, NHL and NFL 80%-99% alt legs and tests whether it improves OOS Brier/log-loss over segment Platt and increases model-vs-market blend weight.

## 2. Data and fixed walk-forward split

- Panel built from read-only derived parquet: `fs_parlay_legs.parquet` (sport in NBA/NHL/NFL), scored `p_prior` from `fs_parlay_scored_nfl.parquet`, `fs_parlay_scored_nhl.parquet`, `fs_parlay_part_nba_2023-24_scored.parquet`. NBA 2024-25/2025-26 `p_prior` is rebuilt with the exact FBQ-174 `prior_over` formula (NBA 2023-24 rebuild vs scored: mean abs diff +0.005459, max +0.272010).
- High-probability slice: `0.80 <= p_prior <= 0.99`, finite `hit`; Nov 28-29 excluded. Historical asks are sportsbook/consensus translated proxies; F3 forward uses real Kalshi asks.
- F3 (2026-27 YTD, NBA/NHL only) is a secondary zero-refit forward execution sanity check. `odds_hist.db` was not queried (not needed).

| Fold | Prior-fit rows | Test rows | Test 90%+ | Test by sport | Train window | Test window |
|---|---|---|---|---|---|---|
| F1 | 100206 | 113413 | 62904 | NBA=111708, NFL=1628, NHL=77 | 2023-09-07 to 2024-04-16 | 2024-09-05 to 2025-04-13 |
| F2 | 213619 | 109591 | 60610 | NBA=107922, NFL=1598, NHL=71 | 2023-09-07 to 2025-04-13 | 2025-09-04 to 2026-04-12 |
| F3 | 323210 | 5055 | 1878 | NBA=4567, NHL=488 | 2023-09-07 to 2026-04-12 | 2026-11-11 to 2026-12-16 |

## 3. Models compared

Raw `p_prior`; intercept-only offset (FBQ-141); Beta calibration; FBQ-174 hierarchical segment Platt (sport|market|side|dist bucket, min group 100, sport|side and global fallback); and prior-fit XGBoost (300 trees, depth 4), LightGBM (300 trees, 31 leaves), CatBoost (400 iters, depth 5) and TabICLv2 (context cap 4000 rows, 1 estimator, chunked prediction) trained strictly on earlier seasons and applied zero-refit to the next season. Pregame features = market/logit prior-ask-fair edges, line/alt distance/side/sport/market dummies plus pregame player/game features from `fs_parlay_legs` (F3 lacks these, median-filled).

| Fold | Variant | Status | Fit s | Predict s | ms/1k |
|---|---|---|---|---|---|
| F1 | V4_XGB_PRIORFIT | ok | 1.26 | 0.08 | NA |
| F1 | V5_LGBM_PRIORFIT | ok | 1.32 | 0.35 | NA |
| F1 | V6_CATBOOST_PRIORFIT | ok | 3.82 | 0.02 | NA |
| F1 | V7_TABICL_PRIORFIT | ok | 0.3 | 535.7 | 4723.48 |
| F2 | V4_XGB_PRIORFIT | ok | 15.58 | 0.21 | NA |
| F2 | V5_LGBM_PRIORFIT | ok | 18.51 | 0.62 | NA |
| F2 | V6_CATBOOST_PRIORFIT | ok | 25.06 | 0.05 | NA |
| F2 | V7_TABICL_PRIORFIT | ok | 1.18 | 381.42 | 3480.41 |
| F3 | V4_XGB_PRIORFIT | ok | 3.83 | 0.0 | NA |
| F3 | V5_LGBM_PRIORFIT | ok | 3.32 | 0.01 | NA |
| F3 | V6_CATBOOST_PRIORFIT | ok | 9.46 | 0.0 | NA |
| F3 | V7_TABICL_PRIORFIT | ok | 0.5 | 21.85 | 4321.58 |

## 4. Walk-forward OOS proper scores (F1, F2 primary; F3 secondary)

| Variant | Fold | n | Brier | Log-loss | dBrier vs raw | dBrier gid CI | dBrier date CI | dLL vs raw | dLL gid CI | dLL date CI | Slope / intercept |
|---|---|---|---|---|---|---|---|---|---|---|---|
| V0_RAW_PRIOR | F1 | 113413 | 0.1095 | 0.3772 | +0.000000 | [NA, NA] | [NA, NA] | +0.000000 | [NA, NA] | [NA, NA] | 0.6642 / 0.3542 |
| V0_RAW_PRIOR | F2 | 109591 | 0.1073 | 0.3701 | +0.000000 | [NA, NA] | [NA, NA] | +0.000000 | [NA, NA] | [NA, NA] | 0.6881 / 0.3304 |
| V0_RAW_PRIOR | F3 | 5055 | 0.1075 | 0.3674 | +0.000000 | [NA, NA] | [NA, NA] | +0.000000 | [NA, NA] | [NA, NA] | 0.9618 / -0.0083 |
| V1_INTERCEPT_ONLY | F1 | 113413 | 0.1087 | 0.3707 | -0.000740 | [-0.001028, -0.000433] | [-0.001098, -0.000394] | -0.006493 | [-0.008041, -0.005083] | [-0.008148, -0.004793] | 0.6641 / 0.6119 |
| V1_INTERCEPT_ONLY | F2 | 109591 | 0.1067 | 0.3648 | -0.000578 | [-0.000884, -0.000294] | [-0.000891, -0.000269] | -0.005348 | [-0.006563, -0.003995] | [-0.006931, -0.003918] | 0.6875 / 0.5907 |
| V1_INTERCEPT_ONLY | F3 | 5055 | 0.1086 | 0.3715 | +0.001144 | [+0.000142, +0.002122] | [-0.000476, +0.002772] | +0.004134 | [+0.000470, +0.007640] | [-0.001677, +0.009788] | 0.9621 / 0.3396 |
| V2_BETA_CAL | F1 | 113413 | 0.1083 | 0.3678 | -0.001144 | [-0.001431, -0.000852] | [-0.001489, -0.000826] | -0.009371 | [-0.011650, -0.007305] | [-0.011836, -0.007053] | 1.1099 / -0.1756 |
| V2_BETA_CAL | F2 | 109591 | 0.1063 | 0.3623 | -0.000940 | [-0.001201, -0.000705] | [-0.001212, -0.000684] | -0.007828 | [-0.009541, -0.006084] | [-0.009820, -0.006022] | 1.0862 / -0.1169 |
| V2_BETA_CAL | F3 | 5055 | 0.1080 | 0.3697 | +0.000508 | [-0.000165, +0.001171] | [-0.000554, +0.001561] | +0.002300 | [-0.000786, +0.005361] | [-0.002151, +0.006825] | 1.3398 / -0.3575 |
| V3_SEGMENT_PLATT | F1 | 113413 | 0.1045 | 0.3526 | -0.004979 | [-0.005701, -0.004289] | [-0.005973, -0.004102] | -0.024607 | [-0.028110, -0.021495] | [-0.029006, -0.020702] | 1.0725 / -0.1319 |
| V3_SEGMENT_PLATT | F2 | 109591 | 0.1023 | 0.3472 | -0.004937 | [-0.005705, -0.004262] | [-0.005927, -0.004066] | -0.022921 | [-0.025892, -0.019701] | [-0.026757, -0.019453] | 1.0246 / -0.0333 |
| V3_SEGMENT_PLATT | F3 | 5055 | 0.1228 | 0.4090 | +0.015300 | [+0.011881, +0.019324] | [+0.007714, +0.026438] | +0.041591 | [+0.030571, +0.053383] | [+0.023630, +0.072417] | 0.2741 / 1.5249 |
| V4_XGB_PRIORFIT | F1 | 113413 | 0.1027 | 0.3444 | -0.006804 | [-0.007762, -0.005836] | [-0.007990, -0.005716] | -0.032817 | [-0.036961, -0.028910] | [-0.037670, -0.028405] | 1.0270 / -0.0561 |
| V4_XGB_PRIORFIT | F2 | 109591 | 0.1007 | 0.3395 | -0.006561 | [-0.007462, -0.005713] | [-0.007704, -0.005546] | -0.030662 | [-0.034128, -0.027013] | [-0.035031, -0.026378] | 0.9953 / 0.0131 |
| V4_XGB_PRIORFIT | F3 | 5055 | 0.1086 | 0.3747 | +0.001141 | [+0.000261, +0.002205] | [+0.000000, +0.002238] | +0.007301 | [+0.001747, +0.014804] | [+0.000731, +0.014749] | 0.6566 / 0.6007 |
| V5_LGBM_PRIORFIT | F1 | 113413 | 0.1031 | 0.3458 | -0.006348 | [-0.007285, -0.005404] | [-0.007526, -0.005301] | -0.031412 | [-0.035442, -0.027533] | [-0.036244, -0.027132] | 0.9735 / 0.0276 |
| V5_LGBM_PRIORFIT | F2 | 109591 | 0.1010 | 0.3402 | -0.006266 | [-0.007146, -0.005423] | [-0.007422, -0.005269] | -0.029899 | [-0.033311, -0.026294] | [-0.034275, -0.025701] | 0.9687 / 0.0539 |
| V5_LGBM_PRIORFIT | F3 | 5055 | 0.1091 | 0.3765 | +0.001576 | [+0.000581, +0.002753] | [+0.000395, +0.002785] | +0.009085 | [+0.003231, +0.017091] | [+0.002616, +0.017055] | 0.5582 / 0.8230 |
| V6_CATBOOST_PRIORFIT | F1 | 113413 | 0.1026 | 0.3444 | -0.006888 | [-0.007821, -0.005979] | [-0.008062, -0.005793] | -0.032789 | [-0.036942, -0.029005] | [-0.037800, -0.028327] | 1.0609 / -0.1175 |
| V6_CATBOOST_PRIORFIT | F2 | 109591 | 0.1005 | 0.3391 | -0.006745 | [-0.007673, -0.005916] | [-0.007910, -0.005716] | -0.031064 | [-0.034509, -0.027483] | [-0.035453, -0.026883] | 1.0246 / -0.0374 |
| V6_CATBOOST_PRIORFIT | F3 | 5055 | 0.1085 | 0.3728 | +0.001042 | [+0.000279, +0.001939] | [+0.000042, +0.002004] | +0.005351 | [+0.001417, +0.010954] | [+0.000428, +0.010649] | 0.7998 / 0.3929 |
| V7_TABICL_PRIORFIT | F1 | 113413 | 0.1032 | 0.3477 | -0.006278 | [-0.007227, -0.005296] | [-0.007520, -0.005133] | -0.029492 | [-0.033787, -0.025552] | [-0.034622, -0.024872] | 0.8835 / 0.1326 |
| V7_TABICL_PRIORFIT | F2 | 109591 | 0.1017 | 0.3447 | -0.005573 | [-0.006474, -0.004693] | [-0.006657, -0.004575] | -0.025447 | [-0.028864, -0.021809] | [-0.029816, -0.021266] | 0.9210 / -0.0646 |
| V7_TABICL_PRIORFIT | F3 | 5055 | 0.1078 | 0.3705 | +0.000331 | [-0.000477, +0.001351] | [-0.000715, +0.001348] | +0.003106 | [-0.001647, +0.009859] | [-0.002787, +0.009794] | 0.8755 / 0.1538 |

Paired deltas are challenger minus raw `p_prior` (negative is better). Cluster bootstrap 1,000 draws by game (`gid`) and date. Relative to segment Platt for each challenger is in the JSON (`vs_segplatt`).

## 5. 90%+ tail slice and blend weight

| Variant | Fold | n | Brier | Brier raw | 90%+ tail ECE | ECE raw | dLL | Blend w* (Brier) | Blend w* (logloss) |
|---|---|---|---|---|---|---|---|---|---|
| V0_RAW_PRIOR | F1 | 62904 | 0.0778 | 0.0778 | 0.0354 | 0.0354 | +0.000000 | 0.0600 | 0.0700 |
| V0_RAW_PRIOR | F2 | 60610 | 0.0744 | 0.0744 | 0.0311 | 0.0311 | +0.000000 | 0.0800 | 0.1000 |
| V0_RAW_PRIOR | F3 | 1878 | 0.0711 | 0.0711 | 0.0101 | 0.0101 | +0.000000 | 1.0000 | 1.0000 |
| V1_INTERCEPT_ONLY | F1 | 62904 | 0.0769 | 0.0778 | 0.0143 | 0.0354 | -0.009839 | 0.0700 | 0.1000 |
| V1_INTERCEPT_ONLY | F2 | 60610 | 0.0737 | 0.0744 | 0.0130 | 0.0311 | -0.008047 | 0.0700 | 0.1100 |
| V1_INTERCEPT_ONLY | F3 | 1878 | 0.0714 | 0.0711 | 0.0161 | 0.0101 | +0.000853 | 0.4000 | 0.4900 |
| V2_BETA_CAL | F1 | 62904 | 0.0766 | 0.0778 | 0.0057 | 0.0354 | -0.013645 | 0.0900 | 0.1400 |
| V2_BETA_CAL | F2 | 60610 | 0.0735 | 0.0744 | 0.0069 | 0.0311 | -0.011162 | 0.1000 | 0.1500 |
| V2_BETA_CAL | F3 | 1878 | 0.0716 | 0.0711 | 0.0256 | 0.0101 | +0.002441 | 0.5200 | 0.5700 |
| V3_SEGMENT_PLATT | F1 | 62904 | 0.0736 | 0.0778 | 0.0036 | 0.0354 | -0.029120 | 0.3000 | 0.3400 |
| V3_SEGMENT_PLATT | F2 | 60610 | 0.0706 | 0.0744 | 0.0043 | 0.0311 | -0.025636 | 0.3100 | 0.3500 |
| V3_SEGMENT_PLATT | F3 | 1878 | 0.0872 | 0.0711 | 0.0887 | 0.0101 | +0.048970 | 0.1100 | 0.1600 |
| V4_XGB_PRIORFIT | F1 | 62904 | 0.0722 | 0.0778 | 0.0041 | 0.0354 | -0.037381 | 0.7000 | 0.8000 |
| V4_XGB_PRIORFIT | F2 | 60610 | 0.0693 | 0.0744 | 0.0016 | 0.0311 | -0.033650 | 0.7100 | 0.8400 |
| V4_XGB_PRIORFIT | F3 | 1878 | 0.0721 | 0.0711 | 0.0189 | 0.0101 | +0.005608 | 0.1400 | 0.3900 |
| V5_LGBM_PRIORFIT | F1 | 62904 | 0.0725 | 0.0778 | 0.0029 | 0.0354 | -0.036310 | 0.5300 | 0.6600 |
| V5_LGBM_PRIORFIT | F2 | 60610 | 0.0695 | 0.0744 | 0.0012 | 0.0311 | -0.032937 | 0.5700 | 0.7300 |
| V5_LGBM_PRIORFIT | F3 | 1878 | 0.0724 | 0.0711 | 0.0199 | 0.0101 | +0.007725 | 0.0700 | 0.2900 |
| V6_CATBOOST_PRIORFIT | F1 | 62904 | 0.0722 | 0.0778 | 0.0068 | 0.0354 | -0.036854 | 0.7600 | 0.8400 |
| V6_CATBOOST_PRIORFIT | F2 | 60610 | 0.0692 | 0.0744 | 0.0019 | 0.0311 | -0.033607 | 0.7900 | 0.8900 |
| V6_CATBOOST_PRIORFIT | F3 | 1878 | 0.0721 | 0.0711 | 0.0178 | 0.0101 | +0.004657 | 0.2500 | 0.5400 |
| V7_TABICL_PRIORFIT | F1 | 62904 | 0.0727 | 0.0778 | 0.0063 | 0.0354 | -0.033414 | 0.5200 | 0.5700 |
| V7_TABICL_PRIORFIT | F2 | 60610 | 0.0697 | 0.0744 | 0.0112 | 0.0311 | -0.029879 | 0.3800 | 0.4600 |
| V7_TABICL_PRIORFIT | F3 | 1878 | 0.0714 | 0.0711 | 0.0099 | 0.0101 | +0.001506 | 0.9400 | 1.0000 |

Headline prior-fit variant: **V6_CATBOOST_PRIORFIT** (best prior-fit by pooled F1+F2 Brier).

## 6. Selected-leg post-fee ROI (taker fee exact Kalshi formula)

| Variant | Fold | n selected | ROI post-fee | Date CI | Gid CI |
|---|---|---|---|---|---|
| V0_RAW_PRIOR | F1 | 54792 | -0.0186 | [-0.0254, -0.0116] | [-0.0248, -0.0119] |
| V0_RAW_PRIOR | F2 | 52060 | -0.0128 | [-0.0197, -0.0058] | [-0.0196, -0.0065] |
| V0_RAW_PRIOR | F3 | 272 | -0.0106 | [-0.0655, 0.0441] | [-0.0629, 0.0364] |
| V1_INTERCEPT_ONLY | F1 | 30984 | -0.0218 | [-0.0331, -0.0117] | [-0.0317, -0.0120] |
| V1_INTERCEPT_ONLY | F2 | 29825 | -0.0134 | [-0.0239, -0.0031] | [-0.0229, -0.0037] |
| V2_BETA_CAL | F1 | 29971 | -0.0212 | [-0.0332, -0.0095] | [-0.0312, -0.0108] |
| V2_BETA_CAL | F2 | 28899 | -0.0114 | [-0.0221, -0.0011] | [-0.0210, -0.0007] |
| V2_BETA_CAL | F3 | 56 | 0.0819 | [-0.0053, 0.1376] | [-0.0009, 0.1548] |
| V3_SEGMENT_PLATT | F1 | 35818 | -0.0030 | [-0.0110, 0.0041] | [-0.0104, 0.0043] |
| V3_SEGMENT_PLATT | F2 | 34850 | 0.0041 | [-0.0027, 0.0113] | [-0.0026, 0.0114] |
| V3_SEGMENT_PLATT | F3 | 1030 | -0.0084 | [-0.0294, 0.0127] | [-0.0280, 0.0130] |
| V4_XGB_PRIORFIT | F1 | 29577 | 0.0227 | [0.0153, 0.0296] | [0.0160, 0.0300] |
| V4_XGB_PRIORFIT | F2 | 27833 | 0.0229 | [0.0155, 0.0298] | [0.0160, 0.0298] |
| V4_XGB_PRIORFIT | F3 | 1263 | -0.0218 | [-0.0432, 0.0003] | [-0.0448, -0.0007] |
| V5_LGBM_PRIORFIT | F1 | 32372 | 0.0124 | [0.0051, 0.0195] | [0.0052, 0.0195] |
| V5_LGBM_PRIORFIT | F2 | 29525 | 0.0184 | [0.0119, 0.0242] | [0.0118, 0.0252] |
| V5_LGBM_PRIORFIT | F3 | 1282 | -0.0280 | [-0.0503, -0.0018] | [-0.0506, -0.0072] |
| V6_CATBOOST_PRIORFIT | F1 | 28562 | 0.0217 | [0.0145, 0.0286] | [0.0145, 0.0292] |
| V6_CATBOOST_PRIORFIT | F2 | 26702 | 0.0289 | [0.0212, 0.0358] | [0.0215, 0.0356] |
| V6_CATBOOST_PRIORFIT | F3 | 650 | -0.0215 | [-0.0667, 0.0264] | [-0.0514, 0.0085] |
| V7_TABICL_PRIORFIT | F1 | 43328 | 0.0023 | [-0.0023, 0.0066] | [-0.0021, 0.0065] |
| V7_TABICL_PRIORFIT | F2 | 51707 | 0.0015 | [-0.0039, 0.0068] | [-0.0042, 0.0070] |
| V7_TABICL_PRIORFIT | F3 | 903 | 0.0083 | [-0.0120, 0.0381] | [-0.0155, 0.0325] |

Selection rule: `p_model > ask + fee`. F1/F2 asks are historical proxies; F3 asks are real Kalshi asks.

## 7. Multiplicity and gate

- Tests logged: 202; min p=+0.000999; min BH q=0.0016; min Holm=0.2018; BH q<=0.05: 125; Holm<=0.05: 0.

| Variant | F1 vs raw pass | F1 vs seg Pl pass | F2 vs raw pass | F2 vs seg Pl pass | DEPLOYABLE FIX | EDGE |
|---|---|---|---|---|---|---|
| V1_INTERCEPT_ONLY | True | False | True | False | False | False |
| V2_BETA_CAL | True | False | True | False | False | False |
| V3_SEGMENT_PLATT | True | False | True | False | False | False |
| V4_XGB_PRIORFIT | True | True | True | True | True | True |
| V5_LGBM_PRIORFIT | True | True | True | True | True | True |
| V6_CATBOOST_PRIORFIT | True | True | True | True | True | True |
| V7_TABICL_PRIORFIT | True | True | True | True | True | False |

Gate rule: DEPLOYABLE FIX beats raw AND segment Platt on OOS Brier/log-loss in BOTH F1 and F2 with game/date clustered 95% CI < 0 and BH q <= 0.05; EDGE requires positive post-fee ROI (date-clustered 95% CI > 0) replicated in BOTH F1 and F2 with BH q <= 0.05.

## 8. Verdict

**EDGE** — headline variant V6_CATBOOST_PRIORFIT; deployable-fix variants: V4_XGB_PRIORFIT, V5_LGBM_PRIORFIT, V6_CATBOOST_PRIORFIT, V7_TABICL_PRIORFIT; EDGE variants: V4_XGB_PRIORFIT, V5_LGBM_PRIORFIT, V6_CATBOOST_PRIORFIT. Blind recompute: PROMOTE_OK; frozen evaluator all rc=0: True.

## 9. Artifacts

`fbq188_priorfit_cal_transfer_all_sports.py`, `.json`, `.md`, `fbq188_work/eval/` (compact frozen eval JSONs), `fbq188_work/fbq188_headline_claims.json`, `fbq188_work/fbq188_blind_recompute.json`. Intermediate prediction dumps deleted after evaluation.
