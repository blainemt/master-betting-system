# GH-010 — Prior-fitted TabICLv2 zero-refit calibration transfer (NCAAB 80%+ / 90%+ legs)

Generated: 2026-12-21T14:44:08. Study: GH-010. Verdict: **DEPLOYABLE FIX**.

## 1. Hypothesis and scope

A tabular foundation model (TabICLv2, via AutoDeep AutoRunner) prior-fitted on earlier NCAAB seasons transfers calibration to a new season without season-specific refitting, reducing 80%+ / 90%+ leg overconfidence and improving Brier/log-loss versus raw `p_prior` and FBQ-174 segment Platt, especially under roster/conference/rule shift.

Data note: the brief reference to a separate NCAAB dataset parquet file and a 2023-24 NCAAB prior-fit could not be satisfied locally. No such dataset file exists, and NCAAB legs start at 2024-25 (`fs_parlay_legs.parquet`, `fs_parlay_scored_ncaab.parquet`). The panel is built from `fs_parlay_legs.parquet` NCAAB rows plus `fs_ncaab_features.parquet` pregame game features joined on game id, and the FBQ-174 preds CSV was absent at runtime (deleted by another study's cleanup), so the panel was rebuilt directly from `fs_parlay_legs.parquet` + `fs_parlay_scored_ncaab.parquet` (rows: 4362, hit rate 0.8402). Strict walk-forward folds: H1 prior-fit 2024-25 -> test 2025-26; FWD prior-fit 2024-25+2025-26 -> 2026-27 real-ask legs (Nov 1-Dec 16 2026). Dates 2026-11-28/29 excluded. Zero `gid` overlap and train-max-date < test-min-date verified for both folds.

## 2. Panel and features

| Fold | Prior-fit rows | Test rows | Test 90%+ | Test games | Test dates | Test window |
|---|---|---|---|---|---|---|
| H1 | 2056 | 2306 | 1029 | 2215 | 140 | 2025-11-03 to 2026-03-27 |
| FWD | 4362 | 22496 | 11364 | 1697 | 43 | 2026-11-01 to 2026-12-16 |

Features are pregame only: `p_prior` and its logit, market `fair` and `ask` logits, prior-vs-market edges, line/abs-line/rung distance, side and market dummies, and pregame game features from `fs_ncaab_features` (tempo, predicted tempo, neutral, conference game, early season, min games, team games played, continuity). Forward rows use real Kalshi asks (price_source: {'kalshi_ask': 22496}). Historical asks are sportsbook/consensus translated proxies.

## 3. Models compared (AutoDeep AutoRunner, fixed budget)

AutoDeep 0.5.0 (MIT, vendored at `vendor_AutoDeep/`) AutoRunner was run once per fold with `models=[tabicl,xgb,lgbm,catboost]`, `time_budget=180s`, `max_evals=6`, optimising log-loss on the prior-fit season only. TabICLv2 config was capped at 4 estimators and 5,000 context rows for CPU cost control. Each AutoRunner run held out a 2% internal test split of the prior-fit season; its saved model was then applied unchanged to the later season (no test-season refit). Segment Platt is the FBQ-174 hierarchical Platt calibrator (NCAAB market|side|rung distance with side/global fallback, minimum group 100), fitted on prior-fit rows only.

| Fold | Model | Status | Fit s | Predict s | ms/1k | CPU $/1M | Val log-loss | Trials |
|---|---|---|---|---|---|---|---|---|
| H1 | tabicl | ok | 13.39 | 12.603 | 5465.3 | 0.1518 | 0.3728 | 1 |
| H1 | xgb | ok | 0.6 | 0.018 | 7.87 | 0.0002 | 0.3709 | 6 |
| H1 | lgbm | ok | 0.47 | 0.011 | 4.85 | 0.0001 | 0.3685 | 6 |
| H1 | catboost | ok | 2.94 | 0.012 | 5.22 | 0.0001 | 0.3592 | 6 |
| FWD | tabicl | ok | 33.97 | 96.464 | 4288.04 | 0.1191 | 0.3710 | 1 |
| FWD | xgb | ok | 1.07 | 0.073 | 3.26 | 0.0001 | 0.3740 | 6 |
| FWD | lgbm | ok | 0.84 | 0.033 | 1.47 | 0.0 | 0.3728 | 6 |
| FWD | catboost | ok | 4.25 | 0.048 | 2.13 | 0.0001 | 0.3717 | 6 |

Upstream fraud benchmark harness cost/latency reference (source: `paolo-perrone/fraud-foundation-vs-boosting`, MIT; 50k train rows, Colab T4 + 13 GB CPU): XGBoost CPU 38.3 ms/1k (fit 7.1 s), LightGBM 74.3 ms/1k (fit 29.7 s), CatBoost 161.2 ms/1k (fit 68.0 s), TabICL GPU 1,895 ms/1k (fit 3.2 s, peak GPU 14.41 GB) and TabICL was killed on CPU for host-memory exhaustion. Our much smaller NCAAB context (<=4,362 rows) runs TabICL on CPU; see table above for measured latency.

## 4. Walk-forward OOS proper scores (H1 and FWD)

| Variant | Fold | n | Brier | Log-loss | dBrier vs raw | dBrier gid CI | dBrier date CI | dLL vs raw | dLL gid CI | dLL date CI | Slope / intercept |
|---|---|---|---|---|---|---|---|---|---|---|---|
| V0_RAW_PRIOR | H1 | 2306 | 0.1424 | 0.4573 | +0.000000 | [NA, NA] | [NA, NA] | +0.000000 | [NA, NA] | [NA, NA] | 0.8724 / -0.3317 |
| V0_RAW_PRIOR | FWD | 22496 | 0.1000 | 0.3493 | +0.000000 | [NA, NA] | [NA, NA] | +0.000000 | [NA, NA] | [NA, NA] | 0.6442 / 0.5824 |
| V1_SEGMENT_PLATT | H1 | 2306 | 0.1389 | 0.4421 | -0.003502 | [-0.004407, -0.002626] | [-0.004414, -0.002603] | -0.015288 | [-0.019391, -0.011271] | [-0.019622, -0.011078] | 1.0253 / -0.3890 |
| V1_SEGMENT_PLATT | FWD | 22496 | 0.1016 | 0.3523 | +0.001644 | [+0.000895, +0.002371] | [+0.000487, +0.002819] | +0.003022 | [-0.000947, +0.006601] | [-0.001970, +0.007585] | 0.7127 / 0.7784 |
| V2_TABICL_PRIORFIT | H1 | 2306 | 0.1262 | 0.4023 | -0.016189 | [-0.020556, -0.011678] | [-0.020918, -0.011784] | -0.055011 | [-0.070000, -0.040742] | [-0.067055, -0.041703] | 0.9015 / -0.1253 |
| V2_TABICL_PRIORFIT | FWD | 22496 | 0.0943 | 0.3267 | -0.005701 | [-0.007582, -0.003768] | [-0.007839, -0.003620] | -0.022537 | [-0.030319, -0.014847] | [-0.030489, -0.015347] | 1.1644 / -0.0218 |
| V3_XGB_PRIORFIT | H1 | 2306 | 0.1279 | 0.4056 | -0.014521 | [-0.018150, -0.010752] | [-0.018667, -0.010752] | -0.051742 | [-0.065342, -0.038599] | [-0.064898, -0.038933] | 1.2877 / -0.6036 |
| V3_XGB_PRIORFIT | FWD | 22496 | 0.0936 | 0.3242 | -0.006371 | [-0.008157, -0.004628] | [-0.008167, -0.004606] | -0.025010 | [-0.031240, -0.017723] | [-0.031246, -0.019277] | 0.8938 / 0.0167 |
| V4_LGBM_PRIORFIT | H1 | 2306 | 0.1273 | 0.4044 | -0.015101 | [-0.018898, -0.011075] | [-0.019215, -0.011119] | -0.052956 | [-0.067408, -0.040087] | [-0.065618, -0.039430] | 1.2079 / -0.4412 |
| V4_LGBM_PRIORFIT | FWD | 22496 | 0.0939 | 0.3277 | -0.006012 | [-0.007753, -0.004179] | [-0.007705, -0.004216] | -0.021512 | [-0.028170, -0.014200] | [-0.027575, -0.015538] | 0.8082 / 0.1506 |
| V5_CATBOOST_PRIORFIT | H1 | 2306 | 0.1294 | 0.4127 | -0.013004 | [-0.018129, -0.007668] | [-0.017858, -0.008565] | -0.044606 | [-0.060932, -0.027412] | [-0.060028, -0.029535] | 0.7799 / 0.1382 |
| V5_CATBOOST_PRIORFIT | FWD | 22496 | 0.0968 | 0.3339 | -0.003130 | [-0.005322, -0.001005] | [-0.006060, -0.000392] | -0.015328 | [-0.024070, -0.006841] | [-0.024902, -0.006222] | 0.9453 / 0.4474 |

Paired deltas are challenger minus raw `p_prior` (negative is better). Cluster bootstrap 1,000 draws by game (`gid`) and date. Relative to segment Platt for each challenger is in the JSON (`vs_segplatt`).

## 5. 90%+ legs slice

| Variant | Fold | n | Brier | Brier raw | dBrier | dLL | Bust rate |
|---|---|---|---|---|---|---|---|
| V0_RAW_PRIOR | H1 | 1029 | 0.0876 | 0.0876 | +0.000000 | +0.000000 | 0.0972 |
| V0_RAW_PRIOR | FWD | 11364 | 0.0700 | 0.0700 | +0.000000 | +0.000000 | 0.0758 |
| V1_SEGMENT_PLATT | H1 | 1029 | 0.0860 | 0.0876 | -0.001588 | -0.012112 | 0.0972 |
| V1_SEGMENT_PLATT | FWD | 11364 | 0.0700 | 0.0700 | -0.000027 | -0.004114 | 0.0758 |
| V2_TABICL_PRIORFIT | H1 | 1029 | 0.0796 | 0.0876 | -0.008014 | -0.042438 | 0.0972 |
| V2_TABICL_PRIORFIT | FWD | 11364 | 0.0670 | 0.0700 | -0.002985 | -0.017149 | 0.0758 |
| V3_XGB_PRIORFIT | H1 | 1029 | 0.0797 | 0.0876 | -0.007882 | -0.038370 | 0.0972 |
| V3_XGB_PRIORFIT | FWD | 11364 | 0.0662 | 0.0700 | -0.003870 | -0.021914 | 0.0758 |
| V4_LGBM_PRIORFIT | H1 | 1029 | 0.0800 | 0.0876 | -0.007576 | -0.037550 | 0.0972 |
| V4_LGBM_PRIORFIT | FWD | 11364 | 0.0664 | 0.0700 | -0.003645 | -0.019079 | 0.0758 |
| V5_CATBOOST_PRIORFIT | H1 | 1029 | 0.0784 | 0.0876 | -0.009232 | -0.043678 | 0.0972 |
| V5_CATBOOST_PRIORFIT | FWD | 11364 | 0.0692 | 0.0700 | -0.000803 | -0.010839 | 0.0758 |

## 6. High-prob bust rate by market / side / rung distance (FWD, headline)

| Market | Side | Dist | n | Mean p_prior | Hit rate | Bust rate | Mean p_model | Brier raw | Brier model |
|---|---|---|---|---|---|---|---|---|---|
| spread | NO | 2+ | 7961 | 0.9191 | 0.8969 | 0.1031 | 0.8739 | 0.0907 | 0.0828 |
| spread | NO | 0-1 | 388 | 0.9069 | 0.9149 | 0.0851 | 0.8618 | 0.0765 | 0.0717 |
| total | YES | 2+ | 5635 | 0.8877 | 0.8756 | 0.1244 | 0.8529 | 0.1071 | 0.1050 |
| total | NO | 2+ | 5544 | 0.8858 | 0.8840 | 0.1160 | 0.8516 | 0.1023 | 0.1004 |
| spread | YES | 2+ | 1049 | 0.8949 | 0.8904 | 0.1096 | 0.8590 | 0.0946 | 0.0862 |
| spread | NO | 1-2 | 462 | 0.8816 | 0.8355 | 0.1645 | 0.7910 | 0.1351 | 0.1181 |
| spread | NO | 0 | 296 | 0.8900 | 0.8277 | 0.1723 | 0.8055 | 0.1444 | 0.1207 |

## 7. 2026-27 real-ask forward gate (zero refit)

Selection rule (pre-registered): `p_model > ask + exact taker fee`, fee = ceil(0.07 * a * (1-a) * 100)/100 dollars. ROI = sum(hit - ask - fee) / sum(ask + fee).

| Variant | n all 80%+ | ROI all 80%+ | n selected | ROI selected | ROI sel gid CI | ROI sel date CI | n sel 90%+ | ROI sel 90%+ |
|---|---|---|---|---|---|---|---|---|
| V0_RAW_PRIOR | 22496 | -3.28% | 6998 | -3.49% | [-5.35%, -1.55%] | [-5.34%, -1.63%] | 3668 | -3.08% |
| V1_SEGMENT_PLATT | 22496 | -3.28% | 3296 | -4.57% | [-7.77%, -1.52%] | [-7.13%, -1.57%] | 1824 | -3.47% |
| V2_TABICL_PRIORFIT | 22496 | -3.28% | 195 | -8.37% | [-23.59%, 7.54%] | [-18.30%, 6.77%] | 7 | 4.71% |
| V3_XGB_PRIORFIT | 22496 | -3.28% | 4953 | -2.52% | [-4.00%, -1.11%] | [-3.64%, -1.43%] | 2232 | -2.80% |
| V4_LGBM_PRIORFIT | 22496 | -3.28% | 6991 | -3.10% | [-4.21%, -2.03%] | [-4.41%, -2.07%] | 3005 | -2.74% |
| V5_CATBOOST_PRIORFIT | 22496 | -3.28% | 734 | -6.84% | [-11.13%, -2.15%] | [-11.43%, -2.60%] | 189 | -11.60% |

## 8. Multiple testing and gates

Tests collected: 312 (overall paired proper-score deltas by game/date cluster vs raw and segment Platt, 90%+ slice, segment grid market x side x rung, and forward selected-ROI cluster tests). BH q<=0.05: 223; Holm<=0.05: 0; min BH q=0.0020.

Deployable-fix gate requires, in BOTH H1 and FWD, against raw `p_prior` and FBQ-174 segment Platt: negative dBrier and dLogLoss, both game and date clustered 95% CI upper bounds < 0, and BH q <= 0.05 for all four tests.

| Variant | Deployable fix gate | H1 vs raw | H1 vs seg Platt | FWD vs raw | FWD vs seg Platt |
|---|---|---|---|---|---|
| V1_SEGMENT_PLATT | fail | PASS | n/a | fail | n/a |
| V2_TABICL_PRIORFIT | PASS | PASS | PASS | PASS | PASS |
| V3_XGB_PRIORFIT | PASS | PASS | PASS | PASS | PASS |
| V4_LGBM_PRIORFIT | PASS | PASS | PASS | PASS | PASS |
| V5_CATBOOST_PRIORFIT | PASS | PASS | PASS | PASS | PASS |

Headline forward ROI gate (EDGE only): fail. Details: {"selected": {"n": 195, "roi_post_fee": -0.08366533425124209, "ci_lower_min": -0.23591080849566903, "pass": false}, "selected_90plus": {"n": 7, "roi_post_fee": 0.04712044817585598, "ci_lower_min": -1.0, "pass": false}}.

## 9. Verdict

**DEPLOYABLE FIX**. Headline model: V2_TABICL_PRIORFIT. Frozen evaluator runs: 12, all rc=0: True. Blind recompute (forward headline): PROMOTE_OK.

## 10. Artifacts

- `gh010_tabicl_ncaab_priorfit_calibration.py` (this study)
- `gh010_tabicl_ncaab_priorfit_calibration.json` (all metrics)
- `gh010_tabicl_ncaab_priorfit_calibration.md` (this report)
- `gh010_work/eval/*.json` compact frozen-evaluator outputs; `gh010_work/gh010_headline_claims.json`; `gh010_work/gh010_blind_recompute.json`
- `vendor_AutoDeep/` (MIT AutoDeep 0.5.0 source; TabICL pip package is BSD-3)
