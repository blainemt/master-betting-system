# Batch 18 — Teammate usage spillover, schedule/fatigue asymmetry & orthogonal signal stack (batch18_v1)

Generated 2026-12-27 04:46 PT. GPU: NVIDIA RTX 2000 Ada Generation. Smoke: False. Runtime 420.6 s.
Script SHA-256: caeb0eddb350a4f31bfa0bfbda32ea65e7db1259b82569db29bea35867145a08
Date range: 2026-12-03 .. 2026-12-26. Cutoff OK (all < 2026-12-27): True. Forward start: 2026-12-20.

**Result: 0 promoted, 12 paper leads, 23 rejected** across 35 predeclared strategies.

## Universe & coverage
- snapshot_rows_raw: 3028906
- rows_dropped_cutoff_or_unparsed: 0
- paired_quotes: 1478777
- tickers: 67216
- decision_rule_counts: {"latest_snapshot_ge30min_to_tip": 66509, "latest_snapshot_available": 707}
- decision_median_minutes_to_tip: 52.64
- decision_contracts: 67216
- by_sport: {"NBA": 33417, "NCAAB": 23921, "NHL": 8057, "NFL": 1821}
- by_kind: {"prop": 30933, "total": 18560, "spread": 15717, "moneyline": 2006}
- graded_contracts: 41272
- graded_by_sport: {"NBA": 31344, "NHL": 7855, "NFL": 1821, "NCAAB": 252}
- graded_by_kind: {"prop": 28658, "total": 6014, "spread": 5926, "moneyline": 674}
- grade_sources: {"box": 27960, "nan": 25639, "score": 12226, "box_agrees": 674, "dnp_void": 304, "graded": 276, "score_agrees": 136, "box_conflicts": 1}
- void_contracts: 305
- date_min: "2026-12-03"
- date_max: "2026-12-26"
- ladder_loo_available: 27627
- protected_contracts: 0

## Injury / spillover coverage (pregame reports vs prior-game absence proxies)
- event_order_check: {"NBA": {"second_team_is_home": 132, "second_team_is_away": 0}, "NHL": {"second_team_is_home": 144, "second_team_is_away": 0}, "NFL": {"second_team_is_home": 39, "second_team_is_away": 0}}
- injury_reports: {"injury_rows": 14430, "injury_snapshots": 144, "injury_ts_min": "2026-11-25 08:06:45+00:00", "injury_ts_max": "2026-12-27 08:01:52+00:00", "status_counts": {"Out": 11896, "Day-To-Day": 2464, "Suspension": 70}, "unmapped_team_rows": 0}
- prop_rows: 30933
- NBA_prop_rows: 25035
- NBA_prop_with_absence_proxy: 25035
- NBA_prop_with_pregame_injury_report: 23685
- NBA_prop_top2_absent_last1: 1649
- NBA_prop_top2_out_pregame: 1896
- NHL_prop_rows: 5898
- NHL_prop_with_absence_proxy: 5898
- NHL_prop_with_pregame_injury_report: 0
- NHL_prop_top2_absent_last1: 78
- NHL_prop_top2_out_pregame: 0
- team_rows: 36283
- team_rows_with_schedule: 12362
- prop_rows_with_schedule: 30933
- injury_asof_rows: 33417
- injury_lookahead_violations_ts_ge_decision_snap: 0
- injury_lookahead_violations_ts_ge_tip: 0
- injury_asof_median_age_h: 0.380111
- nba_rows_with_pregame_injury_report: 31792
- rows_event_matched_to_books: 42665
- rows_with_book_prob_asof: 19094
- book_src_counts: {"prop_odds_asof": 8115, "book_spread_normal_approx": 5254, "book_total_normal_approx": 5173, "book_h2h_asof": 552}
- book_by_kind: {"prop": 8115, "spread": 5254, "total": 5173, "moneyline": 552}

## Stage A — spillover & fatigue mispricing audit (real asks, fee 0.07*P*(1-P))
| slice | side | n | games | hit | mean ask | hit - ask | EV after fee | t_min |
|---|---|---|---|---|---|---|---|---|
| ALL props | YES | 28658 | 249 | 0.3776 | 0.3887 | -0.0112 | -0.0222 | -8.35 |
| ALL props | NO | 28658 | 249 | 0.6224 | 0.6297 | -0.0073 | -0.0180 | -6.66 |
| NBA props teammate top-2 absent last game (prior-game proxy) | YES | 1418 | 16 | 0.3963 | 0.4004 | -0.0041 | -0.0149 | -0.89 |
| NBA props teammate top-2 absent last game (prior-game proxy) | NO | 1418 | 16 | 0.6037 | 0.6165 | -0.0128 | -0.0233 | -1.43 |
| NBA props no top-2 teammate absent last game | YES | 21544 | 121 | 0.4055 | 0.4160 | -0.0105 | -0.0214 | -5.40 |
| NBA props absent-teammate usage share >= 15% | YES | 5576 | 53 | 0.4055 | 0.4145 | -0.0091 | -0.0199 | -3.19 |
| NHL props teammate top-2 absent last game (prior-game proxy) | YES | 73 | 4 | 0.2329 | 0.2790 | -0.0462 | -0.0579 | -1.39 |
| NHL props teammate top-2 absent last game (prior-game proxy) | NO | 73 | 4 | 0.7671 | 0.7396 | 0.0275 | 0.0165 | 0.37 |
| NHL props no top-2 teammate absent last game | YES | 5623 | 128 | 0.2675 | 0.2827 | -0.0152 | -0.0268 | -3.54 |
| NHL props absent-teammate usage share >= 15% | YES | 204 | 9 | 0.2255 | 0.2787 | -0.0532 | -0.0648 | -1.45 |
| NBA props teammate top-2 OUT on pregame injury report | YES | 1720 | 18 | 0.4163 | 0.4248 | -0.0085 | -0.0194 | -1.46 |
| NBA props teammate top-2 OUT on pregame injury report | NO | 1720 | 18 | 0.5837 | 0.5926 | -0.0089 | -0.0196 | -1.41 |
| NBA props teammate top-2 OUT or Day-To-Day pregame | YES | 2725 | 32 | 0.4143 | 0.4243 | -0.0100 | -0.0209 | -2.63 |
| NBA props no teammate OUT pregame (report available) | YES | 616 | 7 | 0.3701 | 0.4223 | -0.0522 | -0.0632 | -2.65 |
| NBA props pregame OUT usage share >= 15% | YES | 5224 | 52 | 0.4125 | 0.4222 | -0.0097 | -0.0206 | -3.19 |
| NBA props player on B2B | NO | 1856 | 20 | 0.6051 | 0.6025 | 0.0026 | -0.0081 | -0.69 |
| NBA props player on 3-in-4 | NO | 4152 | 34 | 0.6067 | 0.6030 | 0.0036 | -0.0070 | -1.32 |
| NBA props player on 4-in-6 | NO | 4642 | 37 | 0.6066 | 0.6021 | 0.0046 | -0.0061 | -0.54 |
| NBA props player rested >= 2 days | YES | 9691 | 60 | 0.4112 | 0.4146 | -0.0034 | -0.0143 | -2.45 |
| NBA heavy favorite props (YES>=80c) on B2B | NO | 304 | 20 | 0.1480 | 0.1430 | 0.0050 | -0.0033 | -0.20 |
| NBA heavy favorite props (YES>=80c) not B2B | NO | 3329 | 119 | 0.1238 | 0.1417 | -0.0179 | -0.0260 | -3.93 |
| NBA props altitude visitor | NO | 502 | 5 | 0.5837 | 0.6016 | -0.0179 | -0.0288 | -1.32 |
| NBA props road trip length >= 3 | NO | 2575 | 28 | 0.5922 | 0.5986 | -0.0064 | -0.0171 | -1.54 |
| NHL props player on B2B | NO | 718 | 31 | 0.7493 | 0.7361 | 0.0132 | 0.0021 | 0.07 |
| NHL props player on 3-in-4 | NO | 1020 | 43 | 0.7363 | 0.7371 | -0.0008 | -0.0118 | -1.18 |
| NHL props player on 4-in-6 | NO | 945 | 38 | 0.7397 | 0.7394 | 0.0003 | -0.0106 | -0.55 |
| NHL props player rested >= 2 days | YES | 1773 | 61 | 0.2865 | 0.2855 | 0.0010 | -0.0106 | -0.66 |
| NHL heavy favorite props (YES>=80c) on B2B | NO | 0 |  | NA | NA | NA | NA | NA |
| NHL heavy favorite props (YES>=80c) not B2B | NO | 10 | 6 | 0.4000 | 0.5640 | -0.1640 | -0.1712 | -1.93 |
| NHL props altitude visitor | NO | 111 | 5 | 0.8559 | 0.7378 | 0.1180 | 0.1069 | 1.81 |
| NHL props road trip length >= 3 | NO | 916 | 41 | 0.7293 | 0.7321 | -0.0029 | -0.0140 | -0.72 |
| NBA props high workload (minutes_last_7d top quintile >= 101) | NO | 4662 | 79 | 0.5716 | 0.5698 | 0.0018 | -0.0091 | -0.98 |
| NHL props high workload (minutes_last_7d top quintile >= 66) | NO | 1145 | 108 | 0.7223 | 0.7220 | 0.0003 | -0.0108 | -0.76 |
| Team ML/spread: rested (rest>=2d) vs B2B opponent | YES | 569 | 52 | 0.3972 | 0.3377 | 0.0595 | 0.0472 | 0.74 |
| Team ML/spread: B2B team vs rested opponent | YES | 464 | 52 | 0.1918 | 0.2410 | -0.0492 | -0.0597 | -1.33 |
| Team ML/spread: B2B team vs rested opponent | NO | 464 | 52 | 0.8082 | 0.7809 | 0.0273 | 0.0176 | 0.36 |
| Team ML: rested vs B2B opponent | YES | 52 | 52 | 0.7115 | 0.5963 | 0.1152 | 0.0999 | 1.72 |
| Team ML/spread: rest_diff >= +2 days | YES | 240 | 26 | 0.4125 | 0.3392 | 0.0733 | 0.0608 | 0.48 |
| Team ML/spread: rest_diff <= -2 days | NO | 177 | 26 | 0.8249 | 0.7922 | 0.0327 | 0.0229 | 0.31 |
| Game total: both teams B2B -> Under (NO) | NO | 141 | 9 | 0.5603 | 0.4764 | 0.0839 | 0.0734 | 0.69 |
| Game total: any team B2B -> Under (NO) | NO | 1100 | 60 | 0.4718 | 0.4832 | -0.0114 | -0.0220 | -0.73 |
| Game total: either team 3-in-4 -> Under (NO) | NO | 1460 | 80 | 0.4986 | 0.4863 | 0.0124 | 0.0018 | 0.05 |
| Game total: no team B2B | NO | 4735 | 254 | 0.4680 | 0.4934 | -0.0254 | -0.0361 | -2.26 |
| Game total: altitude venue | YES | 266 | 14 | 0.5714 | 0.5494 | 0.0221 | 0.0112 | 0.15 |
| Team ML/spread: altitude visitor | YES | 141 | 15 | 0.2482 | 0.2641 | -0.0159 | -0.0271 | -0.46 |
| Team ML/spread: road trip length >= 3 | YES | 643 | 78 | 0.2442 | 0.2686 | -0.0244 | -0.0357 | -0.74 |
| Team ML/spread: road trip length >= 3 | NO | 643 | 78 | 0.7558 | 0.7456 | 0.0102 | -0.0006 | -0.01 |
| NBA team markets: own top-2 OUT pregame | NO | 967 | 20 | 0.6525 | 0.6026 | 0.0500 | 0.0392 | 0.93 |
| NBA team markets: opponent top-2 OUT pregame | YES | 344 | 20 | 0.3634 | 0.2636 | 0.0998 | 0.0891 | 1.16 |
| Team markets: own top-2 absent last game | NO | 927 | 22 | 0.5858 | 0.5774 | 0.0084 | -0.0025 | -0.06 |
| Sportsbook p_yes - Kalshi mid >= 3c | YES | 3175 | 243 | 0.3065 | 0.3227 | -0.0162 | -0.0283 | -2.44 |
| Sportsbook p_yes - Kalshi mid <= -3c | NO | 3474 | 282 | 0.5702 | 0.5765 | -0.0062 | -0.0178 | -1.33 |
| Ladder: leave-one-out p - mid >= 3c | YES | 3162 | 192 | 0.4396 | 0.4467 | -0.0071 | -0.0188 | -2.29 |
| Ladder: mid - leave-one-out p >= 3c | NO | 3881 | 164 | 0.4159 | 0.4240 | -0.0081 | -0.0209 | -3.18 |

## Stage B — walk-forward OOS accuracy vs Kalshi ask (32306 OOS contracts)
Ablation table (ensemble of XGBoost CUDA base_margin, CatBoost GPU baseline, zero-init residual MLP). dll = log-loss(model) - log-loss(ask); negative = better than ask.
| ablation | overall LL | NBA_props LL | NHL_props LL | team_markets LL | mid_range_25_75c LL | overall Brier | overall dll t |
|---|---|---|---|---|---|---|---|
| market_only | 0.4740 | 0.4710 | 0.4647 | 0.4831 | 0.6432 | 0.1546 | NA |
| market+fatigue | 0.4904 | 0.4794 | 0.4676 | 0.5201 | 0.6657 | 0.1604 | 2.91 |
| market+spillover | 0.4878 | 0.4767 | 0.4678 | 0.5166 | 0.6625 | 0.1594 | 3.36 |
| market+ladder | 0.4772 | 0.4713 | 0.4661 | 0.4927 | 0.6479 | 0.1558 | 3.13 |
| market+sportsbook | 0.4796 | 0.4710 | 0.4673 | 0.5009 | 0.6508 | 0.1567 | 2.72 |
| full_stack | 0.4998 | 0.4857 | 0.4723 | 0.5373 | 0.6773 | 0.1633 | 4.77 |

Per-model overall OOS log-loss:
- market+fatigue: xgb 0.4887, cat 0.4919, nn 0.5073, ensemble 0.4904
- market+spillover: xgb 0.4934, cat 0.4941, nn 0.4975, ensemble 0.4878
- market+ladder: xgb 0.4806, cat 0.4815, nn 0.4744, ensemble 0.4772
- market+sportsbook: xgb 0.4848, cat 0.4901, nn 0.4745, ensemble 0.4796
- full_stack: xgb 0.4990, cat 0.4941, nn 0.5569, ensemble 0.4998

Other segments (ensemble log-loss):
- NBA_props: n=18907 ask LL 0.4710, full_stack 0.4857, fatigue 0.4794, spillover 0.4767, ladder 0.4713, sportsbook 0.4710
- NHL_props: n=3626 ask LL 0.4647, full_stack 0.4723, fatigue 0.4676, spillover 0.4678, ladder 0.4661, sportsbook 0.4673
- team_markets: n=9773 ask LL 0.4831, full_stack 0.5373, fatigue 0.5201, spillover 0.5166, ladder 0.4927, sportsbook 0.5009
- mid_range_25_75c: n=14004 ask LL 0.6432, full_stack 0.6773, fatigue 0.6657, spillover 0.6625, ladder 0.6479, sportsbook 0.6508
- NBA_team_markets: n=7105 ask LL 0.4854, full_stack 0.5520, fatigue 0.5306, spillover 0.5278, ladder 0.4958, sportsbook 0.5047
- NHL_team_markets: n=1439 ask LL 0.4825, full_stack 0.4987, fatigue 0.4990, spillover 0.4900, ladder 0.4902, sportsbook 0.4935
- NFL_team_markets: n=1169 ask LL 0.4732, full_stack 0.5004, fatigue 0.4860, spillover 0.4854, ladder 0.4801, sportsbook 0.4910
- NCAAB_shadow: n=60 ask LL 0.4193, full_stack 0.4390, fatigue 0.4384, spillover 0.4393, ladder 0.4241, sportsbook 0.4269
- top2_missing_props: n=2283 ask LL 0.4586, full_stack 0.4849, fatigue 0.4702, spillover 0.4748, ladder 0.4598, sportsbook 0.4614
- b2b_any: n=3305 ask LL 0.4537, full_stack 0.4796, fatigue 0.4860, spillover 0.4724, ladder 0.4571, sportsbook 0.4611

## Stage C — strategies (real Kalshi asks + fee 0.07*P*(1-P))
| strategy | status | pricing | n all | EV all | n WF | EV WF | t WF | n fwd | W/L fwd | EV fwd | t fwd | Bonf p | BH q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SP01_yes_prop_top2_absent_last1 | REJECT | REAL_KALSHI_ASK | 1491 | -0.0170 | 933 | -0.0152 | -0.64 | 558 | 216/342 | -0.0200 | -0.82 | 1.0000 | 0.9904 |
| SP02_yes_prop_top2_out_pregame | REJECT | REAL_KALSHI_ASK | 1720 | -0.0194 | 927 | 0.0015 | 0.06 | 793 | 309/484 | -0.0439 | -2.87 | 1.0000 | 0.9904 |
| SP03_yes_prop_absent_usage15 | REJECT | REAL_KALSHI_ASK | 5780 | -0.0215 | 2661 | -0.0127 | -1.36 | 3119 | 1220/1899 | -0.0290 | -3.80 | 1.0000 | 0.9904 |
| SP04_yes_prop_inj_out_usage15 | REJECT | REAL_KALSHI_ASK | 5224 | -0.0206 | 2564 | -0.0254 | -2.45 | 2660 | 1102/1558 | -0.0160 | -1.83 | 1.0000 | 0.9904 |
| SP05_yes_prop_top2_missing_mid | REJECT | REAL_KALSHI_ASK | 1195 | -0.0113 | 672 | 0.0124 | 0.47 | 523 | 241/282 | -0.0418 | -1.67 | 1.0000 | 0.9904 |
| SP06_no_prop_top2_missing | REJECT | REAL_KALSHI_ASK | 2858 | -0.0207 | 1596 | -0.0354 | -2.00 | 1262 | 775/487 | -0.0020 | -0.12 | 1.0000 | 0.9904 |
| SP07_yes_nba_prop_top2_dtd | REJECT | REAL_KALSHI_ASK | 1005 | -0.0235 | 728 | -0.0229 | -0.84 | 277 | 114/163 | -0.0250 | -1.32 | 1.0000 | 0.9904 |
| SP08_yes_prop_top2_absent_stack_book | REJECT | REAL_KALSHI_ASK | 450 | -0.0115 | 158 | 0.0193 | 2.62 | 292 | 121/171 | -0.0281 | -0.82 | 1.0000 | 0.9904 |
| FT09_no_prop_b2b | REJECT | REAL_KALSHI_ASK | 2574 | -0.0052 | 1020 | -0.0104 | -0.59 | 1554 | 962/592 | -0.0019 | -0.22 | 1.0000 | 0.9904 |
| FT10_no_prop_3in4 | REJECT | REAL_KALSHI_ASK | 5172 | -0.0079 | 2101 | -0.0123 | -1.46 | 3071 | 1893/1178 | -0.0049 | -1.09 | 1.0000 | 0.9904 |
| FT11_no_prop_4in6 | PAPER_LEAD | REAL_KALSHI_ASK | 5587 | -0.0068 | 1897 | -0.0290 | -2.40 | 3690 | 2306/1384 | 0.0045 | 0.33 | 1.0000 | 0.9904 |
| FT12_no_fav80_prop_b2b | PAPER_LEAD | REAL_KALSHI_ASK | 304 | -0.0033 | 63 | -0.0271 | -0.49 | 241 | 37/204 | 0.0029 | 0.09 | 1.0000 | 0.9904 |
| FT13_no_fav80_prop_3in4 | REJECT | REAL_KALSHI_ASK | 663 | -0.0162 | 201 | -0.0257 | -1.15 | 462 | 63/399 | -0.0121 | -1.63 | 1.0000 | 0.9904 |
| FT14_no_prop_high_workload7d | REJECT | REAL_KALSHI_ASK | 9326 | -0.0187 | 3953 | -0.0316 | -3.27 | 5373 | 3171/2202 | -0.0092 | -1.09 | 1.0000 | 0.9904 |
| FT15_yes_prop_rested | REJECT | REAL_KALSHI_ASK | 11464 | -0.0138 | 8632 | -0.0115 | -1.50 | 2832 | 1054/1778 | -0.0207 | -2.74 | 1.0000 | 0.9904 |
| FT16_no_prop_roadtrip3 | REJECT | REAL_KALSHI_ASK | 3491 | -0.0163 | 1877 | -0.0134 | -0.99 | 1614 | 979/635 | -0.0196 | -1.70 | 1.0000 | 0.9904 |
| FT17_no_prop_altitude_visitor | REJECT | REAL_KALSHI_ASK | 613 | -0.0042 | 522 | 0.0043 | 0.15 | 91 | 51/40 | -0.0527 | NA | NA | NA |
| TM18_yes_mlspread_rested_vs_b2b | PAPER_LEAD | REAL_KALSHI_ASK | 569 | 0.0472 | 294 | 0.0322 | 0.58 | 275 | 112/163 | 0.0633 | 0.53 | 1.0000 | 0.9904 |
| TM19_no_mlspread_b2b_vs_rested | PAPER_LEAD | REAL_KALSHI_ASK | 464 | 0.0176 | 254 | 0.0202 | 0.26 | 210 | 169/41 | 0.0144 | 0.21 | 1.0000 | 0.9904 |
| TM20_yes_ml_rest_diff2 | REJECT | REAL_KALSHI_ASK | 240 | 0.0608 | 156 | 0.1507 | 1.48 | 84 | 17/67 | -0.1063 | -0.52 | 1.0000 | 0.9904 |
| TM21_no_total_both_b2b | PAPER_LEAD | REAL_KALSHI_ASK | 141 | 0.0734 | 83 | -0.0569 | -0.84 | 58 | 46/12 | 0.2600 | 1.11 | 1.0000 | 0.9904 |
| TM22_no_total_any_b2b | PAPER_LEAD | REAL_KALSHI_ASK | 1100 | -0.0220 | 620 | -0.0436 | -1.40 | 480 | 244/236 | 0.0059 | 0.09 | 1.0000 | 0.9904 |
| TM23_no_total_either_3in4 | PAPER_LEAD | REAL_KALSHI_ASK | 1460 | 0.0018 | 741 | -0.0501 | -1.86 | 719 | 406/313 | 0.0553 | 0.98 | 1.0000 | 0.9904 |
| TM24_no_mlspread_altitude_visitor | PAPER_LEAD | REAL_KALSHI_ASK | 141 | -0.0101 | 107 | -0.0283 | -0.38 | 34 | 26/8 | 0.0471 | 46.36 | 0.2403 | 0.2334 |
| TM25_no_team_own_top2_out | PAPER_LEAD | REAL_KALSHI_ASK | 388 | 0.0680 | 255 | 0.0750 | 0.92 | 133 | 112/21 | 0.0547 | 0.52 | 1.0000 | 0.9904 |
| TM26_yes_team_opp_top2_out | PAPER_LEAD | REAL_KALSHI_ASK | 344 | 0.0891 | 163 | -0.0057 | -0.07 | 181 | 91/90 | 0.1745 | 1.50 | 1.0000 | 0.9904 |
| MD27_yes_full_edge2 | REJECT | REAL_KALSHI_ASK | 9263 | -0.0330 | 6268 | -0.0352 | -3.29 | 2995 | 1409/1586 | -0.0283 | -1.68 | 1.0000 | 0.9904 |
| MD28_no_full_edge2 | REJECT | REAL_KALSHI_ASK | 10363 | -0.0320 | 6605 | -0.0478 | -4.30 | 3758 | 2351/1407 | -0.0044 | -0.47 | 1.0000 | 0.9904 |
| MD29_yes_full_edge4 | REJECT | REAL_KALSHI_ASK | 6632 | -0.0395 | 4663 | -0.0398 | -3.24 | 1969 | 901/1068 | -0.0386 | -1.83 | 1.0000 | 0.9904 |
| MD30_no_full_edge4 | PAPER_LEAD | REAL_KALSHI_ASK | 7342 | -0.0301 | 4880 | -0.0471 | -2.99 | 2462 | 1482/980 | 0.0036 | 0.16 | 1.0000 | 0.9904 |
| MD31_yes_fatigue_edge3 | REJECT | REAL_KALSHI_ASK | 5726 | -0.0378 | 3829 | -0.0364 | -2.45 | 1897 | 896/1001 | -0.0406 | -1.90 | 1.0000 | 0.9904 |
| MD32_no_spillover_edge3 | REJECT | REAL_KALSHI_ASK | 5573 | -0.0352 | 3952 | -0.0390 | -2.45 | 1621 | 978/643 | -0.0260 | -0.88 | 1.0000 | 0.9904 |
| MD33_yes_full_edge2_mid | REJECT | REAL_KALSHI_ASK | 5189 | -0.0393 | 3493 | -0.0347 | -2.21 | 1696 | 793/903 | -0.0486 | -2.14 | 1.0000 | 0.9904 |
| BK34_yes_book_gap3 | REJECT | REAL_KALSHI_ASK | 3175 | -0.0283 | 1648 | -0.0272 | -1.46 | 1527 | 467/1060 | -0.0294 | -2.22 | 1.0000 | 0.9904 |
| CB35_2leg_crossgame_spill_fatigue_APPROX | PAPER_LEAD | APPROX_PRODUCT_OF_ASKS | 49 | 0.0371 | 33 | 0.0372 | 0.63 | 16 | 16/0 | 0.0370 | 5.33 | 1.0000 | 0.9904 |

## Monte Carlo: 140681533 GPU trials completed (requested 6000000) on cuda
- SP01_yes_prop_top2_absent_last1: n=1491 boot mean -0.0201 p05 -0.0480 p95 0.0050 P(EV>0) 0.109 dd p95 40.954
- SP02_yes_prop_top2_out_pregame: n=1720 boot mean -0.0188 p05 -0.0401 p95 0.0055 P(EV>0) 0.093 dd p95 49.403
- SP03_yes_prop_absent_usage15: n=5780 boot mean -0.0210 p05 -0.0309 p95 -0.0105 P(EV>0) 0.001 dd p95 140.737
- SP04_yes_prop_inj_out_usage15: n=5224 boot mean -0.0201 p05 -0.0292 p95 -0.0085 P(EV>0) 0.006 dd p95 125.839
- SP05_yes_prop_top2_missing_mid: n=1195 boot mean -0.0108 p05 -0.0425 p95 0.0204 P(EV>0) 0.301 dd p95 36.302
- SP06_no_prop_top2_missing: n=2858 boot mean -0.0205 p05 -0.0427 p95 0.0016 P(EV>0) 0.066 dd p95 82.073
- SP07_yes_nba_prop_top2_dtd: n=1005 boot mean -0.0239 p05 -0.0561 p95 0.0055 P(EV>0) 0.099 dd p95 37.164
- SP08_yes_prop_top2_absent_stack_book: n=450 boot mean -0.0105 p05 -0.0518 p95 0.0240 P(EV>0) 0.371 dd p95 12.014
- FT09_no_prop_b2b: n=2574 boot mean -0.0051 p05 -0.0206 p95 0.0112 P(EV>0) 0.259 dd p95 33.742
- FT10_no_prop_3in4: n=5172 boot mean -0.0076 p05 -0.0152 p95 -0.0002 P(EV>0) 0.045 dd p95 54.044
- FT11_no_prop_4in6: n=5587 boot mean -0.0075 p05 -0.0251 p95 0.0103 P(EV>0) 0.224 dd p95 83.309
- FT12_no_fav80_prop_b2b: n=304 boot mean -0.0072 p05 -0.0585 p95 0.0249 P(EV>0) 0.420 dd p95 4.716
- FT13_no_fav80_prop_3in4: n=663 boot mean -0.0171 p05 -0.0367 p95 -0.0016 P(EV>0) 0.040 dd p95 13.880
- FT14_no_prop_high_workload7d: n=9326 boot mean -0.0197 p05 -0.0341 p95 -0.0090 P(EV>0) 0.000 dd p95 190.428
- FT15_yes_prop_rested: n=11464 boot mean -0.0135 p05 -0.0235 p95 -0.0025 P(EV>0) 0.029 dd p95 201.744
- FT16_no_prop_roadtrip3: n=3491 boot mean -0.0169 p05 -0.0313 p95 -0.0023 P(EV>0) 0.025 dd p95 78.372
- FT17_no_prop_altitude_visitor: n=613 boot mean -0.0032 p05 -0.0275 p95 0.0222 P(EV>0) 0.390 dd p95 11.171
- TM18_yes_mlspread_rested_vs_b2b: n=569 boot mean 0.0497 p05 -0.0286 p95 0.1443 P(EV>0) 0.833 dd p95 18.492
- TM19_no_mlspread_b2b_vs_rested: n=464 boot mean 0.0203 p05 -0.0511 p95 0.0886 P(EV>0) 0.686 dd p95 20.091
- TM20_yes_ml_rest_diff2: n=240 boot mean 0.0703 p05 -0.1231 p95 0.2799 P(EV>0) 0.672 dd p95 26.452
- TM21_no_total_both_b2b: n=141 boot mean 0.0563 p05 -0.1119 p95 0.1927 P(EV>0) 0.730 dd p95 8.977
- TM22_no_total_any_b2b: n=1100 boot mean -0.0225 p05 -0.0688 p95 0.0275 P(EV>0) 0.226 dd p95 52.450
- TM23_no_total_either_3in4: n=1460 boot mean -0.0003 p05 -0.0494 p95 0.0369 P(EV>0) 0.534 dd p95 48.836
- TM24_no_mlspread_altitude_visitor: n=141 boot mean -0.0078 p05 -0.1202 p95 0.0765 P(EV>0) 0.491 dd p95 9.552
- TM25_no_team_own_top2_out: n=388 boot mean 0.0758 p05 -0.0206 p95 0.1808 P(EV>0) 0.897 dd p95 17.570
- TM26_yes_team_opp_top2_out: n=344 boot mean 0.0927 p05 -0.0078 p95 0.1932 P(EV>0) 0.940 dd p95 13.202
- MD27_yes_full_edge2: n=9263 boot mean -0.0333 p05 -0.0481 p95 -0.0194 P(EV>0) 0.000 dd p95 314.215
- MD28_no_full_edge2: n=10363 boot mean -0.0319 p05 -0.0485 p95 -0.0151 P(EV>0) 0.000 dd p95 361.023
- MD29_yes_full_edge4: n=6632 boot mean -0.0395 p05 -0.0569 p95 -0.0228 P(EV>0) 0.000 dd p95 269.790
- MD30_no_full_edge4: n=7342 boot mean -0.0296 p05 -0.0525 p95 -0.0062 P(EV>0) 0.014 dd p95 262.631
- MD31_yes_fatigue_edge3: n=5726 boot mean -0.0377 p05 -0.0608 p95 -0.0165 P(EV>0) 0.000 dd p95 232.116
- MD32_no_spillover_edge3: n=5573 boot mean -0.0348 p05 -0.0582 p95 -0.0109 P(EV>0) 0.003 dd p95 221.994
- MD33_yes_full_edge2_mid: n=5189 boot mean -0.0396 p05 -0.0617 p95 -0.0174 P(EV>0) 0.000 dd p95 226.520
- BK34_yes_book_gap3: n=3175 boot mean -0.0277 p05 -0.0475 p95 -0.0076 P(EV>0) 0.014 dd p95 110.976
- CB35_2leg_crossgame_spill_fatigue_APPROX: n=49 boot mean 0.0334 p05 -0.0369 p95 0.0950 P(EV>0) 0.816 dd p95 1.743

## Notes
- Prices are recorded pregame Kalshi snapshot yes/no bids and asks only; no fabricated quotes and no fs_parlay_legs prices.
- Decision snapshot = latest pregame snapshot with >= 30 minutes to tip, else latest available pregame snapshot.
- Pregame injury reports: ESPN NBA injury snapshots with internal timestamps strictly earlier than the decision snapshot timestamp (and therefore before tip); latest snapshot must be <= 36h old. Statuses: Out/Suspension = OUT, Day-To-Day = questionable-like. No NHL pregame injury files were available, so NHL spillover uses only the prior-game absence proxy.
- Prior-game absence proxy: a regular teammate (>=2 appearances in the team's prior games) who did not play in the team's previous game; only games with date strictly < game_date are used. Current-game DNP/minutes are never used to define teammate absence.
- Usage shares come from the team's last 15 games strictly before game_date (minutes per team game + scoring/shots).
- Schedule features use team game logs with dates strictly < game_date; home/away and venue are known pregame.
- Sportsbook features use only sportsbook snapshots with timestamp <= the Kalshi decision snapshot timestamp (as-of). Spread/total book probabilities are normal approximations around the consensus main line; prop probabilities use the matching line or nearest line within 2.5.
- Ladder skew = leave-one-rung-out survival fit on the same player's other rungs at their decision quotes (>= 3 rungs).
- Walk-forward expanding date blocks; model strategies evaluated only on out-of-sample folds.
- CB35 combo is APPROXIMATE (product of leg asks); real Kalshi combo prices carry a markup.
- Monte Carlo = GPU date-cluster bootstrap and date-order drawdown permutations of real settled bets.
- No LightGBM. Research/paper only; no bets placed.
