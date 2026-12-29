# FBQ-127: NHL environment regime -- close_tot x opponent shot suppression

Generated: 2026-12-17T11:45:58.522802. Pillar: environments_regimes. Parent studies: FBQ-092, FBQ-101, FBQ-045.

## 1. Hypothesis
NHL SOG/points UNDERS are underpriced in low close_tot games against shot-suppressing opponents (low opp_team_sog_a10), and the regime survives season by season. Pre-registered primary cell: train-defined lowest close_tot level x train-defined bottom tercile of opp_team_sog_a10.

## 2. Data
- Source: `research/freebuff_runs/fs_nhl_contracts_features.parquet` (read-only derived parquet; no SQLite needed).
- Rows total 14298, rows used 14298, excluded 2026-11-28/29 rows 0.
- Seasons used: {'2023-24': 4023, '2024-25': 3035, '2025-26': 3093, '2026-27': 4147}; dates 2023-10-10..2026-10-20; unique gids 389, dates 305.
- Outcome: y = 1 if actual >= k (over hit); under hit = 1 - y. Probability: vig-free consensus P(over); under fair = 1 - market_p.
- Proxy prices: under ask = 1 / under_decimal (vig-inclusive book price, proxy); over ask = 1 / over_decimal (vig-inclusive book price, proxy). Fee: ceil(7*a*(1-a)*100)/100 per $1-face contract (Kalshi taker).
- Leakage controls: features only close_tot, opp_team_sog_a10 (pregame); actual/y never used as features; f_p_model not used.

## 3. Folds and pre-registered bins
Strict chronological walk-forward by season, zero gid overlap, no tuning on test seasons. Bins fit on training seasons only and applied unchanged to test.

| Fold | Train seasons | Test season | n train | n test | games train/test | dates test | train max date | test date range | gid overlap | train cell n | test cell n |
|---|---|---|---:|---:|---|---:|---|---|---:|---:|---:|
| F1 | 2023-24 | 2024-25 | 4023 | 3035 | 105/96 | 96 | 2024-04-18 | 2024-10-04..2025-04-17 | 0 | 290 | 1211 |
| F2 | 2023-24, 2024-25 | 2025-26 | 7058 | 3093 | 201/92 | 92 | 2025-04-17 | 2025-10-07..2026-04-16 | 0 | 1271 | 678 |
| F3 | 2023-24, 2024-25, 2025-26 | 2026-27 | 10151 | 4147 | 293/96 | 14 | 2026-04-16 | 2026-10-07..2026-10-20 | 0 | 1736 | 917 |

- Fold 2024-25: close levels [5.5, 6.0, 6.5] (map value->bin), opp_team_sog_a10 cuts [29.5556, 30.7778], train close bins {'0': 591, '1': 1486, '2': 1946}, train sog bins {'0': 1417, '1': 1314, '2': 1292}.
- Fold 2025-26: close levels [5.5, 6.0, 6.5] (map value->bin), opp_team_sog_a10 cuts [29.0556, 30.1667], train close bins {'0': 2228, '1': 1486, '2': 3344}, train sog bins {'0': 2515, '1': 2255, '2': 2288}.
- Fold 2026-27: close levels [5.5, 6.0, 6.5] (map value->bin), opp_team_sog_a10 cuts [28.8333, 30.0556], train close bins {'0': 3482, '1': 1486, '2': 5183}, train sog bins {'0': 3563, '1': 3394, '2': 3194}.

## 4. Results per season + pooled
Under residual = market_p - y (positive = unders underpriced). Proxy ROI post-fee uses the vig-inclusive proxy under ask and exact Kalshi taker fee; all historical prices are proxies and proxy ROI cannot earn EDGE. CIs are 95% game-clustered and date-clustered bootstrap (1,000 draws each).

### 4.1 Primary cell (low total x suppressor): under residual and proxy ROI
| Slice | n | games | under residual | game CI | date CI | p(>0) | hit rate | market under fair | proxy ROI pre-fee | proxy ROI post-fee | game CI | date CI | p(ROI<=0) |
|---|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---|---|---:|
| 2024-25 | 1211 | 51 | 0.004636 | [-0.0304, 0.0367] | [-0.0333, 0.0395] | 0.4176 | 0.5161 | 0.5115 | -5.32% | -8.67% | [-14.55%, -1.95%] | [-13.92%, -2.77%] | 0.9990 |
| 2025-26 | 678 | 30 | 0.057019 | [0.0083, 0.1037] | [0.0117, 0.1067] | 0.0130 | 0.5752 | 0.5182 | 4.09% | 0.46% | [-7.05%, 7.79%] | [-7.45%, 7.99%] | 0.4745 |
| 2026-27 | 917 | 30 | 0.027613 | [-0.0189, 0.0717] | [0.0019, 0.0544] | 0.1219 | 0.5692 | 0.5416 | -1.74% | -5.00% | [-12.37%, 1.73%] | [-9.30%, -0.68%] | 0.9850 |
| pooled | 2806 | 111 | 0.024802 | [-0.0008, 0.0481] | [0.0044, 0.0457] | 0.0300 | 0.5478 | 0.5230 | -1.85% | -5.24% | [-9.33%, -0.78%] | [-8.95%, -1.38%] | 0.9940 |

Sign consistency of primary cell under residual across test seasons: {'2024-25': True, '2025-26': True, '2026-27': True} -> positive (unders underpriced); same sign all seasons = True.

### 4.2 Pre-registered cell definitions: pooled OOS and per-season under residual / proxy ROI
| Slice | Definition | n | under residual | game CI | date CI | p(>0) | proxy ROI post-fee | game CI | date CI | p(ROI<=0) |
|---|---|---:|---:|---|---|---:|---:|---|---|---:|
| 2024-25 | primary_lowtot_suppressor | 1211 | 0.004636 | [-0.0304, 0.0367] | [-0.0333, 0.0395] | 0.4176 | -8.67% | [-14.55%, -1.95%] | [-13.92%, -2.77%] | 0.9990 |
| 2024-25 | stat_sog_lowtot_suppressor | 607 | -0.000507 | [-0.0399, 0.0388] | [-0.0382, 0.0412] | 0.5175 | -9.73% | [-17.14%, -2.41%] | [-17.21%, -2.68%] | 0.9970 |
| 2024-25 | stat_points_lowtot_suppressor | 604 | 0.009804 | [-0.0414, 0.0593] | [-0.0377, 0.0577] | 0.3646 | -7.66% | [-16.30%, 0.93%] | [-16.69%, 0.52%] | 0.9590 |
| 2025-26 | primary_lowtot_suppressor | 678 | 0.057019 | [0.0083, 0.1037] | [0.0117, 0.1067] | 0.0130 | 0.46% | [-7.05%, 7.79%] | [-7.45%, 7.99%] | 0.4745 |
| 2025-26 | stat_sog_lowtot_suppressor | 324 | 0.041452 | [-0.0266, 0.0989] | [-0.0211, 0.1001] | 0.1199 | -2.17% | [-14.13%, 9.73%] | [-14.17%, 9.34%] | 0.6354 |
| 2025-26 | stat_points_lowtot_suppressor | 354 | 0.071266 | [0.0199, 0.1300] | [0.0131, 0.1239] | 0.0050 | 2.68% | [-6.31%, 12.62%] | [-6.22%, 12.87%] | 0.3107 |
| 2026-27 | primary_lowtot_suppressor | 917 | 0.027613 | [-0.0189, 0.0717] | [0.0019, 0.0544] | 0.1219 | -5.00% | [-12.37%, 1.73%] | [-9.30%, -0.68%] | 0.9850 |
| 2026-27 | stat_sog_lowtot_suppressor | 432 | 0.040581 | [-0.0181, 0.0859] | [0.0002, 0.0801] | 0.0839 | -2.89% | [-12.29%, 5.69%] | [-10.29%, 4.68%] | 0.7812 |
| 2026-27 | stat_points_lowtot_suppressor | 485 | 0.016062 | [-0.0445, 0.0820] | [-0.0236, 0.0684] | 0.3067 | -6.68% | [-16.10%, 2.48%] | [-13.25%, 1.63%] | 0.9391 |
| pooled | primary_lowtot_suppressor | 2806 | 0.024802 | [-0.0008, 0.0481] | [0.0044, 0.0457] | 0.0300 | -5.24% | [-9.33%, -0.78%] | [-8.95%, -1.38%] | 0.9940 |
| pooled | stat_sog_lowtot_suppressor | 1363 | 0.022490 | [-0.0071, 0.0531] | [-0.0043, 0.0504] | 0.0799 | -5.75% | [-11.18%, -0.67%] | [-10.79%, -0.44%] | 0.9860 |
| pooled | stat_points_lowtot_suppressor | 1443 | 0.026985 | [-0.0044, 0.0561] | [-0.0024, 0.0579] | 0.0509 | -4.80% | [-10.27%, 0.33%] | [-9.51%, 0.30%] | 0.9680 |
| pooled | lowtot_or_mid_suppressor | 2806 | 0.024802 | [0.0009, 0.0498] | [0.0034, 0.0458] | 0.0200 | -5.24% | [-9.10%, -1.00%] | [-8.92%, -1.22%] | 0.9980 |
| pooled | suppressor_only | 6434 | 0.025456 | [0.0109, 0.0415] | [0.0130, 0.0381] | 0.0010 | -5.15% | [-7.70%, -2.63%] | [-7.39%, -2.88%] | 1.0000 |
| pooled | lowtot_only | 4262 | 0.020469 | [0.0018, 0.0388] | [0.0016, 0.0386] | 0.0190 | -5.99% | [-9.12%, -2.66%] | [-8.76%, -2.99%] | 1.0000 |

### 4.3 Offset logistic models (offset = logit(market_p)) OOS log-loss vs offset-only M0
Negative dLogLoss = model better than offset-only. M0 offset-only; M1 offset + standardized close_tot + standardized opp_team_sog_a10 (primary); M2 offset + primary-cell indicator; M3 M1 + interaction.
| Slice | n | LL M0 | LL M1 | dLL M1-M0 | game CI | date CI | p(dLL<0) | dLL M2-M0 | dLL M3-M0 | dBrier M1-M0 |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| 2024-25 | 3035 | 0.681391 | 0.681114 | -0.000277 | [-0.003962, 0.003379] | [-0.003869, 0.003555] | 0.4436 | -0.000434 | 0.000235 | -0.000119 |
| 2025-26 | 3093 | 0.672508 | 0.674098 | 0.001590 | [-0.000880, 0.003941] | [-0.000899, 0.003857] | 0.9101 | 0.000548 | 0.001095 | 0.000764 |
| 2026-27 | 4147 | 0.657175 | 0.658098 | 0.000923 | [-0.000266, 0.002197] | [-0.000630, 0.002403] | 0.9331 | 0.000093 | 0.000736 | 0.000454 |
| pooled | 10275 | 0.668944 | 0.669713 | 0.000769 | [-0.000562, 0.002198] | [-0.000679, 0.002262] | 0.8671 | 0.000074 | 0.000696 | 0.000378 |

### 4.4 Frozen evaluator canonical eval (proxy prices, taker fee)
| Variant | n | Brier (model) | Brier (market) | Brier skill vs market | log loss | ROI pre-fee | ROI post-fee | hit rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| cell_under_offset_only_m0 | 2806 | 0.237844 | 0.237803 | -0.000173 | 0.668347 | -1.98% | -5.38% | 0.5478 |
| cell_under_offset_linear_m1 | 2806 | 0.238161 | 0.237803 | -0.001503 | 0.668994 | -1.98% | -5.38% | 0.5478 |
| cell_under_offset_cell_m2 | 2806 | 0.237937 | 0.237803 | -0.000561 | 0.668539 | -1.98% | -5.38% | 0.5478 |
| cell_under_offset_interaction_m3 | 2806 | 0.238086 | 0.237803 | -0.001190 | 0.668833 | -1.98% | -5.38% | 0.5478 |
| oos_over_offset_only_m0 | 10275 | 0.238303 | 0.241006 | 0.011215 | 0.668944 | -10.83% | -14.21% | 0.4557 |
| oos_over_offset_linear_m1 | 10275 | 0.238681 | 0.241006 | 0.009646 | 0.669713 | -10.83% | -14.21% | 0.4557 |
| oos_over_offset_cell_m2 | 10275 | 0.238340 | 0.241006 | 0.011062 | 0.669018 | -10.83% | -14.21% | 0.4557 |
| oos_over_offset_interaction_m3 | 10275 | 0.238639 | 0.241006 | 0.009820 | 0.669639 | -10.83% | -14.21% | 0.4557 |

## 5. Dec 2026 forward sanity check (secondary, zero refit)
- NHL real `kalshi_ask` rows dated 2026-12-01..2026-12-16: n=490 (2026-12-01..2026-12-15); markets {'points': 308, 'goals': 86, 'assists': 69, 'total': 15, 'spread': 7, 'moneyline': 5}.
- Has SOG market: False; gid overlap with contract features: 0; has close_tot/opp_team_sog_a10 fields: False.
- Evaluable: False. Forward NHL Dec 1-16 2026 real-ask rows contain no player_shots_on_goal market, no close_tot / opp_team_sog_a10 feature columns, and zero gid overlap with fs_nhl_contracts_features (encoded player_key/event ids). Zero-refit regime join is therefore not evaluable; f_p_model is not used.

## 6. Multiplicity
- Registered tests across every slice, definition, stat split, cell residual/ROI and offset-model dLogLoss: m=68 (tests with a numeric p-value: 68).
- BH q <= 0.05: 0 tests; Holm p <= 0.05: 0 tests; min BH q = 0.050949; min Holm p = 0.067932.
- BH and Holm include every variant/definition/stat-split registered above; frozen_evaluator experiment log also logs 8 prediction variants.
- Headline primary cell residual test: p=0.029970, BH q=0.185269, Holm=1.000000. Primary cell proxy ROI test: p=0.994006, BH q=1.000000, Holm=1.000000.
- Primary offset model M1 vs M0 dLogLoss test: p=0.867133, BH q=1.000000, Holm=1.000000.
- Blind recomputation on headline slice (`cell_under_offset_linear_m1`): PROMOTE_OK (exit 0); split status and comparisons in `fbq127_work/fbq127_blind_recompute_headline.json`.

## 7. Verdict: **NO EDGE**
- EDGE gate met: False. Requirements: {'under_residual_positive_all_test_seasons': True, 'pooled_proxy_roi_game_and_date_ci_lower_gt0': False, 'pooled_under_residual_bh_q_le_0.05': False, 'pooled_proxy_roi_bh_q_le_0.05': False, 'blind_recompute_promote_ok': True, 'forward_real_ask_evaluable': False, 'proxy_prices_note': 'historical book prices are proxies; proxy ROI alone cannot earn EDGE'}.
- DEPLOYABLE FIX gate met: False. Requirements: {'m1_vs_m0_pooled_dlogloss_both_ci_upper_lt0': False, 'm1_vs_m0_bh_q_le_0.05': False, 'm1_vs_m0_negative_point_every_test_season': False, 'season_m1_dlogloss_sign': {'2024-25': -1, '2025-26': 1, '2026-27': 1}, 'blind_recompute_promote_ok': True}.

## 8. Why it worked / failed
- Pooled primary cell n=2806 (games 111, dates 91); under residual 0.024802 (game CI [-0.0008, 0.0481], date CI [0.0044, 0.0457]); proxy ROI post-fee -5.24% (game CI [-9.33%, -0.78%], date CI [-8.95%, -1.38%]).
- Offset-only vs covariate models: pooled dLogLoss M1-M0 0.000769 (game CI [-0.000562, 0.002198], date CI [-0.000679, 0.002262]); the market offset already absorbs most opponent/total signal if the CI includes 0.
- The historical under prices are vig-inclusive book proxies; even a positive proxy ROI cannot certify EDGE, and the Dec 2026 real-ask forward panel is not joinable to the regime features. No executable edge is claimed.

## 9. Limitations
- Panel is main-line only (14,298 rows, 389 games); the primary cell is a 1/9 slice and per-season cells are modest (n ~ hundreds).
- `close_tot` has only 5.5 / 6.0 / 6.5 in this panel; the middle level appears only in 2023-24 training data, so later seasons have no middle-total bin.
- Historical prices (`over_decimal`, `under_decimal`, `market_p`) are consensus book proxies, not real executable Kalshi asks.
- Dec 2026 forward NHL real-ask rows have no SOG market and no close_tot/opp_team_sog_a10 fields and no gid/player join to the contract panel, so zero-refit forward evaluation is not possible.
- Bootstrap intervals reflect cluster resampling, not model-selection uncertainty; onset 2026-27 YTD covers only Oct 7-20 2026.

## 10. Five-line summary
1. OOS metric: pooled walk-forward primary low-total x suppressor cell (n=2806) under residual 0.024802 vs market; proxy under ROI post-fee -5.24%; offset model M1 dLogLoss vs offset-only 0.000769.
2. 95% CI: primary under residual game [-0.000776, 0.048109] / date [0.004432, 0.045734]; proxy ROI game [-9.33%, -0.78%] / date [-8.95%, -1.38%]; M1 dLogLoss game [-0.000562, 0.002198] / date [-0.000679, 0.002262].
3. Mechanism: unders in low-total games against low opp_team_sog_a10 opponents would be underpriced if books under-adjust the opponent shot-suppression environment; sign consistency across test seasons = True.
4. Verdict: NO EDGE over m=68 registered tests (BH q<=0.05: 0, Holm: 0); 8 frozen-evaluator variants; blind_recompute PROMOTE_OK.
5. Artifacts: `research/freebuff_runs/fbq127_nhl_opponent_shot_suppression_total_regime.md`, `.json`, `.py`, `fbq127_nhl_opponent_shot_suppression_total_regime_preds.csv`, `fbq127_work/eval/` (compact eval JSONs), `fbq127_work/fbq127_headline_claim.json`, `fbq127_work/fbq127_blind_recompute_headline.json`.
