# FBQ-784: NBA Cup knockout and holiday schedule regime — rest, motivation and rotation changes versus regular slates

Generated: 2026-12-27T07:10:45.477611+00:00 | **Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False) | B=1000 clustered bootstrap

## 0. Strongest counterargument first

- **Low power:** Cup knockout games are 7 per season and Christmas games 5 per season; per-fold labeled cells have <5 ET dates and few games. Labeled single-fold cells under-clustered=True. Pooled OOS MDEs (Brier delta, row approx) are reported below; if the true effect is smaller than the MDE the hypothesis is INCONCLUSIVE rather than a null proof.
| cell | n_rows | n_games | n_dates | mean_dBrier(market) | MDE80_Brier | underpowered(MDE>0.01) |
|---|---|---|---|---|---|---|
| ALL | 125319 | 972 | 337 | 0.00128 | 0.00034 | False |
| CUP_GROUP | 3886 | 34 | 12 | 0.00167 | 0.00172 | False |
| CUP_KNOCKOUT | 2525 | 11 | 8 | 0.00072 | 0.00145 | False |
| HOLIDAY_ANY | 3080 | 19 | 7 | 0.00100 | 0.00142 | False |

## 1. Data, labels, fixed split, audits & guardrails

- Historical real-vig NBA legs (consensus_main only): rows=146,292; seasons={'2023-24': 49164, '2024-25': 50032, '2025-26': 47096}; translated_main_fair rows used=0 (excluded=631,421); Nov28-29 excluded rows=1,594; DNP rows excluded=0; join pid match=1.0000; schedule join=1.0000.
- F3 Dec-2026 real Kalshi quotes joined results.jsonl (ET slate_date): coverage gate=True (legs=58,849, ET dates=20, 2026-12-03 00:00:00..2026-12-25 00:00:00); NBA props panel rows=28,191, tickers=14,104, ET dates=17, games=109, pid_match=0.9983; spread<=0.05, exact ceil taker fee.
- F3 panel cells: {'ALL': 28191, 'CUP_GROUP': 0, 'CUP_KNOCKOUT': 2029, 'HOLIDAY_ANY': 1414}; markets={'reb': 7983, 'pts': 7385, 'tpm': 7362, 'ast': 5461}; sides={'YES': 14097, 'NO': 14094}.
- Box-score descriptive F3 table uses box_all through 2026-12-23 (the last box date); the 5 Dec-25 Christmas games are in the F3 quote/results predictive panel (1,414 side rows) but have no box rows, so F3 CHRISTMAS descriptive shift is not shown.
- Labels by date (NBA Cup dates from schedule): Cup group-play and Cup knockout dates per season verified against game counts (60 group games / 7 knockout games per season); Christmas=Dec 25; other holidays=US holiday calendar in-season; nearby regular controls=regular games within +/-14 days of any labeled date. Game counts: {'2023-24': {'games': 1231, 'CUP_GROUP': 60, 'CUP_KNOCKOUT': 7, 'CHRISTMAS': 5, 'HOLIDAY_OTHER': 19, 'regular_controls': 1140}, '2024-25': {'games': 1231, 'CUP_GROUP': 60, 'CUP_KNOCKOUT': 7, 'CHRISTMAS': 5, 'HOLIDAY_OTHER': 16, 'regular_controls': 1143}, '2025-26': {'games': 1231, 'CUP_GROUP': 60, 'CUP_KNOCKOUT': 7, 'CHRISTMAS': 5, 'HOLIDAY_OTHER': 14, 'regular_controls': 1145}, '2026-27': {'games': 458, 'CUP_GROUP': 60, 'CUP_KNOCKOUT': 7, 'CHRISTMAS': 5, 'HOLIDAY_OTHER': 0, 'regular_controls': 386}}.
- Fixed WF: F1 train 2023-24 -> OOS 2024-25 (gid overlap=0); F2 train 2023-24+2024-25 -> OOS 2025-26 (overlap=0); F3 prior-season fit 2023-24..2025-26 -> Dec-2026 (overlap=0); Nov 28-29 excluded; no translated_main_fair rows; ET joins; no SQLite opened.

## 2. Descriptive shift by label (prior-season fits; clustered bootstrap by gid)

| fold | season | label | metric | n_rows | n_games | n_dates | diff_vs_controls | CI95(gid) | MDE80 | label_gids | diff_vs_near_controls |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | 2024-25 | CUP_GROUP | starter_min_resid | 120 | 60 | 7 | 1.3172 | [-2.2659, 4.7711] | 5.0037 | 60 | 0.9283 |
| F1 | 2024-25 | CUP_GROUP | bench_share_resid | 120 | 60 | 7 | -0.0057 | [-0.0185, 0.0073] | 0.0184 | 60 | -0.0037 |
| F1 | 2024-25 | CUP_GROUP | bench_pts_share_resid | 120 | 60 | 7 | -0.0046 | [-0.0212, 0.0131] | 0.0256 | 60 | -0.0038 |
| F1 | 2024-25 | CUP_GROUP | poss_resid | 120 | 60 | 7 | 0.7220 | [-0.7906, 2.2309] | 2.1669 | 60 | 0.6901 |
| F1 | 2024-25 | CUP_GROUP | total_resid_raw | 120 | 60 | 7 | -2.7419 | [-7.7717, 2.0029] | 6.7497 | 60 | -2.8992 |
| F1 | 2024-25 | CUP_KNOCKOUT | starter_min_resid | 14 | 7 | 4 | 9.2008 | [2.2902, 16.6382] | 9.9461 | 7 | 8.8238 |
| F1 | 2024-25 | CUP_KNOCKOUT | bench_share_resid | 14 | 7 | 4 | -0.0418 | [-0.0731, -0.0125] | 0.0422 | 7 | -0.0399 |
| F1 | 2024-25 | CUP_KNOCKOUT | bench_pts_share_resid | 14 | 7 | 4 | -0.0250 | [-0.0625, 0.0076] | 0.0495 | 7 | -0.0243 |
| F1 | 2024-25 | CUP_KNOCKOUT | poss_resid | 14 | 7 | 4 | -2.0029 | [-4.5664, 0.4104] | 3.6171 | 7 | -1.9882 |
| F1 | 2024-25 | CUP_KNOCKOUT | total_resid_raw | 14 | 7 | 4 | -20.2717 | [-33.4911, -6.1253] | 19.4099 | 7 | -20.4474 |
| F1 | 2024-25 | CHRISTMAS | starter_min_resid | 10 | 5 | 1 | 10.3441 | [3.7288, 18.0956] | 10.0118 | 5 | 9.9773 |
| F1 | 2024-25 | CHRISTMAS | bench_share_resid | 10 | 5 | 1 | -0.0470 | [-0.0762, -0.0176] | 0.0431 | 5 | -0.0451 |
| F1 | 2024-25 | CHRISTMAS | bench_pts_share_resid | 10 | 5 | 1 | -0.0860 | [-0.1430, -0.0289] | 0.0792 | 5 | -0.0851 |
| F1 | 2024-25 | CHRISTMAS | poss_resid | 10 | 5 | 1 | -5.5207 | [-7.7048, -2.7058] | 3.6017 | 5 | -5.4950 |
| F1 | 2024-25 | CHRISTMAS | total_resid_raw | 10 | 5 | 1 | -4.4137 | [-18.9242, 7.5106] | 18.3449 | 5 | -4.6867 |
| F1 | 2024-25 | HOLIDAY_OTHER | starter_min_resid | 32 | 16 | 2 | -0.1783 | [-10.2670, 9.9181] | 14.2630 | 16 | -0.5007 |
| F1 | 2024-25 | HOLIDAY_OTHER | bench_share_resid | 32 | 16 | 2 | 0.0016 | [-0.0342, 0.0448] | 0.0556 | 16 | 0.0033 |
| F1 | 2024-25 | HOLIDAY_OTHER | bench_pts_share_resid | 32 | 16 | 2 | -0.0068 | [-0.0506, 0.0411] | 0.0670 | 16 | -0.0061 |
| F1 | 2024-25 | HOLIDAY_OTHER | poss_resid | 32 | 16 | 2 | 1.4391 | [-0.6299, 3.8202] | 3.2662 | 16 | 1.4237 |
| F1 | 2024-25 | HOLIDAY_OTHER | total_resid_raw | 32 | 16 | 2 | -7.6578 | [-14.1260, 0.3739] | 10.3951 | 16 | -7.8492 |
| F2 | 2025-26 | CUP_GROUP | starter_min_resid | 120 | 60 | 7 | 4.9868 | [1.3211, 8.3917] | 5.1538 | 60 | 4.1158 |
| F2 | 2025-26 | CUP_GROUP | bench_share_resid | 120 | 60 | 7 | -0.0200 | [-0.0338, -0.0060] | 0.0194 | 60 | -0.0169 |
| F2 | 2025-26 | CUP_GROUP | bench_pts_share_resid | 120 | 60 | 7 | -0.0317 | [-0.0536, -0.0113] | 0.0295 | 60 | -0.0236 |
| F2 | 2025-26 | CUP_GROUP | poss_resid | 120 | 60 | 7 | 1.0041 | [-0.2084, 2.4612] | 1.9756 | 60 | 0.7044 |
| F2 | 2025-26 | CUP_GROUP | total_resid_raw | 120 | 60 | 7 | -1.0133 | [-5.9508, 4.1533] | 7.0689 | 60 | 0.0012 |
| F2 | 2025-26 | CUP_GROUP | total_resid_fit | 120 | 60 | 7 | -1.2302 | [-6.0108, 3.9804] | 6.9501 | 60 | -0.1593 |
| F2 | 2025-26 | CUP_KNOCKOUT | starter_min_resid | 14 | 7 | 4 | 9.4773 | [-4.7337, 23.2827] | 19.8450 | 7 | 8.7954 |
| F2 | 2025-26 | CUP_KNOCKOUT | bench_share_resid | 14 | 7 | 4 | -0.0427 | [-0.0969, 0.0288] | 0.0913 | 7 | -0.0403 |
| F2 | 2025-26 | CUP_KNOCKOUT | bench_pts_share_resid | 14 | 7 | 4 | -0.0452 | [-0.1266, 0.0454] | 0.1267 | 7 | -0.0384 |
| F2 | 2025-26 | CUP_KNOCKOUT | poss_resid | 14 | 7 | 4 | 0.6872 | [-2.6840, 3.6742] | 4.5654 | 7 | 0.4325 |
| F2 | 2025-26 | CUP_KNOCKOUT | total_resid_raw | 14 | 7 | 4 | 1.4269 | [-8.7515, 12.9780] | 15.2695 | 7 | 2.3839 |
| F2 | 2025-26 | CUP_KNOCKOUT | total_resid_fit | 14 | 7 | 4 | 1.4111 | [-8.3560, 12.1241] | 14.8599 | 7 | 2.4140 |
| F2 | 2025-26 | CHRISTMAS | starter_min_resid | 10 | 5 | 1 | 7.0730 | [-6.4628, 28.3083] | 26.4268 | 5 | 6.4163 |
| F2 | 2025-26 | CHRISTMAS | bench_share_resid | 10 | 5 | 1 | -0.0176 | [-0.0706, 0.0241] | 0.0692 | 5 | -0.0154 |
| F2 | 2025-26 | CHRISTMAS | bench_pts_share_resid | 10 | 5 | 1 | 0.0104 | [-0.0934, 0.1023] | 0.1396 | 5 | 0.0169 |
| F2 | 2025-26 | CHRISTMAS | poss_resid | 10 | 5 | 1 | 2.2474 | [-7.4109, 13.3039] | 14.3708 | 5 | 1.9875 |
| F2 | 2025-26 | CHRISTMAS | total_resid_raw | 10 | 5 | 1 | 7.1694 | [-13.4255, 28.2072] | 28.7961 | 5 | 8.1054 |
| F2 | 2025-26 | CHRISTMAS | total_resid_fit | 10 | 5 | 1 | 6.9811 | [-13.8077, 30.9418] | 30.3602 | 5 | 7.9637 |
| F2 | 2025-26 | HOLIDAY_OTHER | starter_min_resid | 28 | 14 | 2 | 1.6267 | [-3.6597, 6.9214] | 7.7549 | 14 | 0.9803 |
| F2 | 2025-26 | HOLIDAY_OTHER | bench_share_resid | 28 | 14 | 2 | -0.0097 | [-0.0316, 0.0135] | 0.0317 | 14 | -0.0074 |
| F2 | 2025-26 | HOLIDAY_OTHER | bench_pts_share_resid | 28 | 14 | 2 | -0.0131 | [-0.0524, 0.0252] | 0.0545 | 14 | -0.0065 |
| F2 | 2025-26 | HOLIDAY_OTHER | poss_resid | 28 | 14 | 2 | -1.0906 | [-4.0548, 1.7084] | 4.1710 | 14 | -1.3290 |
| F2 | 2025-26 | HOLIDAY_OTHER | total_resid_raw | 28 | 14 | 2 | -4.3900 | [-10.2163, 2.5699] | 9.5622 | 14 | -3.3750 |
| F2 | 2025-26 | HOLIDAY_OTHER | total_resid_fit | 28 | 14 | 2 | -4.3048 | [-10.2510, 3.1406] | 9.2554 | 14 | -3.2450 |
| F3 | 2026-27 | CUP_GROUP | starter_min_resid | 120 | 60 | 7 | 2.3582 | [-1.1956, 5.8693] | 5.1527 | 60 | 2.4789 |
| F3 | 2026-27 | CUP_GROUP | bench_share_resid | 120 | 60 | 7 | -0.0118 | [-0.0257, 0.0025] | 0.0204 | 60 | -0.0123 |
| F3 | 2026-27 | CUP_GROUP | bench_pts_share_resid | 120 | 60 | 7 | -0.0164 | [-0.0361, 0.0042] | 0.0298 | 60 | -0.0177 |
| F3 | 2026-27 | CUP_GROUP | poss_resid | 120 | 60 | 7 | -0.8602 | [-2.0983, 0.3582] | 1.7587 | 60 | -0.9427 |
| F3 | 2026-27 | CUP_GROUP | total_resid_raw | 120 | 60 | 7 | -4.9369 | [-10.0855, 0.1882] | 7.1766 | 60 | -5.1298 |
| F3 | 2026-27 | CUP_GROUP | total_resid_fit | 120 | 60 | 7 | -4.9474 | [-10.0283, 0.0765] | 7.2374 | 60 | -5.1359 |
| F3 | 2026-27 | CUP_KNOCKOUT | starter_min_resid | 14 | 7 | 4 | 6.4384 | [0.0049, 13.7888] | 10.2316 | 7 | 6.7719 |
| F3 | 2026-27 | CUP_KNOCKOUT | bench_share_resid | 14 | 7 | 4 | -0.0291 | [-0.0608, -0.0035] | 0.0431 | 7 | -0.0308 |
| F3 | 2026-27 | CUP_KNOCKOUT | bench_pts_share_resid | 14 | 7 | 4 | -0.0747 | [-0.1467, -0.0097] | 0.1031 | 7 | -0.0771 |
| F3 | 2026-27 | CUP_KNOCKOUT | poss_resid | 14 | 7 | 4 | -4.5056 | [-6.7514, -1.9828] | 3.3833 | 7 | -4.6324 |
| F3 | 2026-27 | CUP_KNOCKOUT | total_resid_raw | 14 | 7 | 4 | -10.1409 | [-26.7309, 9.8110] | 25.3864 | 7 | -10.8310 |
| F3 | 2026-27 | CUP_KNOCKOUT | total_resid_fit | 14 | 7 | 4 | -9.8899 | [-26.8890, 7.7069] | 25.3137 | 7 | -10.5808 |

## 3. F1/F2 OOS vs B1_market_close (real-vig consensus_main fair)

- Pass cells vs B1_market_close: F1=0, F2=0, both-fold cells=[].
Best F2 OOS Brier deltas (model - B1; negative=better):
| arm | cell | metric | n | gids | dates | delta | CI_gid | CI_date | p | q_bh |
|---|---|---|---|---|---|---|---|---|---|---|
| FULL | CUP_KNOCKOUT | brier | 260 | 2 | 2 | -0.00051 | [-0.0035, 0.0025] | [-0.0035, 0.0025] | 0.2408 | 1.0000 |
| REGIME | HOLIDAY_ANY | brier | 714 | 6 | 3 | -0.00050 | [-0.0008, -0.0002] | [-0.0012, -0.0003] | 0.0010 | 0.0240 |
| REGIME_CONTEXT | CUP_GROUP | brier | 2022 | 17 | 6 | -0.00014 | [-0.0010, 0.0007] | [-0.0013, 0.0007] | 0.3786 | 1.0000 |
| FULL | CUP_GROUP | brier | 2022 | 17 | 6 | -0.00001 | [-0.0010, 0.0009] | [-0.0014, 0.0009] | 0.5115 | 1.0000 |
| REGIME | ALL | brier | 47096 | 428 | 159 | 0.00000 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | 0.5834 | 1.0000 |

## 4. F3 Dec-2026 OOS vs Kalshi mid and real-ask taker ROI

- Score pass cells vs Kalshi mid: 0; fee-adjusted taker ROI pass cells (CI lower>0, BH q<=0.05, n>=50): 0.
Best F3 OOS Brier deltas vs Kalshi mid (model - mid; negative=better):
| arm | cell | metric | n | gids | dates | delta | CI_gid | CI_date | p | q_bh |
|---|---|---|---|---|---|---|---|---|---|---|
| NEW_SCHED | ALL | brier | 28191 | 109 | 17 | -0.00002 | [-0.0001, 0.0000] | [-0.0001, 0.0000] | 0.1958 | 1.0000 |
| REGIME | CUP_KNOCKOUT | brier | 2029 | 7 | 4 | -0.00002 | [-0.0003, 0.0002] | [-0.0002, 0.0002] | 0.4366 | 1.0000 |
| REGIME_CONTEXT | CUP_KNOCKOUT | brier | 2029 | 7 | 4 | -0.00000 | [-0.0005, 0.0004] | [-0.0003, 0.0002] | 0.4935 | 1.0000 |
| NEW_SCHED | CUP_KNOCKOUT | brier | 2029 | 7 | 4 | 0.00001 | [-0.0002, 0.0002] | [-0.0003, 0.0002] | 0.5934 | 1.0000 |
| REGIME_CONTEXT | ALL | brier | 28191 | 109 | 17 | 0.00004 | [-0.0001, 0.0002] | [-0.0002, 0.0003] | 0.6853 | 1.0000 |
Best F3 fee-adjusted taker ROI arms at real Kalshi ask (selection rules; 1-contract stakes):
| arm | rule | bets | stake$ | pnl$ | ROI | CI_gid | CI_date | p | q_bh |
|---|---|---|---|---|---|---|---|---|---|
| REGIME | EDGE_2C | 57 | $26.66 | $1.34 | 0.0521 | [-0.0535, 0.1747] | NA | 1.0000 | 1.0000 |
| REGIME_CONTEXT | EDGE_1C | 1506 | $1119.46 | $-10.46 | -0.0089 | [-0.0380, 0.0213] | [-0.0353, 0.0169] | 0.7293 | 1.0000 |
| FULL | EDGE_1C | 1826 | $1339.12 | $-27.12 | -0.0198 | [-0.0487, 0.0132] | [-0.0495, 0.0065] | 0.9191 | 1.0000 |
| REGIME_CONTEXT | EDGE_2C | 154 | $108.30 | $-6.30 | -0.0538 | [-0.1512, 0.0708] | [-0.1090, 0.2173] | 0.8272 | 1.0000 |
| FULL | EDGE_2C | 374 | $265.49 | $-11.49 | -0.0578 | [-0.1247, 0.0478] | [-0.0995, 0.0684] | 0.8242 | 1.0000 |

Best historical real-ask fee-adjusted ROI arms (selection rules; 1-contract stakes):
| fold | arm | rule | bets | stake$ | pnl$ | ROI | CI_gid | CI_date | p | q_bh |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | REGIME_CONTEXT | EDGE_2C | 400 | $221.40 | $-7.40 | -0.0393 | [-0.1370, 0.0841] | [-0.1495, 0.0495] | 0.8631 | 1.0000 |
| F1 | REGIME_CONTEXT | EDGE_1C | 696 | $388.98 | $-19.98 | -0.0545 | [-0.1304, 0.0223] | [-0.1301, 0.0068] | 0.9570 | 1.0000 |
| F2 | REGIME_CONTEXT | EDGE_1C | 126 | $69.33 | $-4.33 | -0.0772 | [-0.2417, 0.1112] | [-0.2267, 0.2025] | 0.7592 | 1.0000 |
| F1 | FULL | EDGE_2C | 1349 | $749.99 | $-65.99 | -0.0918 | [-0.1544, -0.0294] | [-0.1538, -0.0392] | 1.0000 | 1.0000 |
| F1 | FULL | EDGE_1C | 2603 | $1450.44 | $-129.44 | -0.0922 | [-0.1245, -0.0531] | [-0.1247, -0.0546] | 1.0000 | 1.0000 |

## 5. New schedule variables (walk-forward tested)

- `sched_days_since_cup`: days since the team's most recent prior Cup game (group or knockout)
- `sched_cup_games_last14`: count of team Cup games in the prior 14 days (strictly pregame)
- `sched_cup_ko_rest_days`: rest days before a Cup knockout game (0 otherwise)
- `sched_post_cup_ko_3d`: 1 if team played a Cup knockout game in the prior 3 days
- `sched_holiday_rest`: rest days before a Christmas/other holiday game (0 otherwise)
- All five new variables are in the `NEW_SCHED` and `FULL` arms; strict walk-forward OOS tests appear in the JSON tests array with BH/Holm q values.

## 6. Multiplicity, maker diagnostic, frozen verification

- Formal tests=96 (hist_score=64, hist_roi=9, f3_score=16, f3_roi=7); BH q<=0.05=4; Holm q<=0.05=0; under-clustered tests=43 (not counted as passes). All 4 BH q<=0.05 hits are under-clustered cells (F1 CUP_KNOCKOUT and F2 HOLIDAY_ANY, <=3 dates/<=6 gids) and are excluded from passes.
- Maker diagnostic on shadow_sim.parquet (diagnostic only, no maker-ROI claim): available=True, shadow_dates=10, rows_spread<=5c=9989, E[y|ask_crosses_bid_pretip]=0.526984126984127, cells=4.
- Frozen evaluator on primary F3 FULL arm: variant=F3_FROZEN_FULL_DEC2026_KALSHI_REAL_ASK, rows=28191, metrics={"n":28191,"brier":0.13488059340311745,"brier_model":0.13488059340311745,"brier_market":0.134892103862935,"brier_skill_vs_market":8.533086435680293e-05,"log_loss":0.43178053808941735,"log_loss_market":0.43196394765549684,"ece_10bin":0.006329998085932069,"roi_pre_fee":-0.041351721174221055,"roi_post_fee":-0.07777299784340706,"roi_one_contract_post_fee":-0.04315186806740035,"hit_rate":0.4998758469014934,"p_value_roi_post_fee_le0":1.0}; blind_recompute result=PROMOTE_OK. Blind recompute reproduces the frozen metrics; its looser directional promotion_edge check is not the study's dual-baseline/BH/ROI gate (F3 fee-adjusted taker ROI is negative and zero formal score/ROI tests pass).

## 7. Verdict & hygiene

- **Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False). Dual-baseline pass cells=[]; dual-baseline ROI pass=[]. Strongest counterargument: small labeled sample/low power; labeled single-fold cells under-clustered=True. Available-fold evidence shows zero OOS score/ROI pass cells and negative taker ROI; INCONCLUSIVE is driven by low power/under-clustering, not a null proof.
- Artifacts: script `.py`, report `.md`, metrics `.json`; no existing report overwritten. Primary OOS predictions CSV deletion per disk hygiene when verdict != EDGE (see JSON `disk_hygiene`); no raw prediction dumps retained. No bets/APIs/secrets/live wiring/git push; no forbidden DB opened; read-only derived inputs only.
