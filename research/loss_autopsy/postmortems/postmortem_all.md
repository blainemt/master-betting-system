# Post-mortem audit — Full history

Anchor slate: 2026-12-26 (Pacific). Local Python; zero LLM calls. Research only.

## Coverage

- Kalshi: 559 settled/cashed-out tickets, 17651 leg occurrences; graded legs 17082/17651 (96.78%). Ticket results: {"cashed_out": 14, "lost": 537, "won": 8}.
- Kalshi recorded stake USD 1500.57, recorded P&L USD -666.77.
- Dabble through anchor: 118 slips; {"graded": 108, "no_legs": 1, "pending": 9}. Selected scope: 118 slips.
- Unresolved Dabble slips whose games are past: 0.

## 1. Two-sided counterfactuals

Root causes are deterministic heuristic labels. Secondary evidence is retained as sub-tags in the JSONL.

| Root cause | Kalshi missed occurrences | Dabble missed occurrences | Distinct missed legs |
|---|---|---|---|
| projection_error | 90 | 0 | 55 |
| injury | 73 | 0 | 34 |
| blowout_benching | 57 | 0 | 28 |
| ref_goalie_pace | 283 | 84 | 232 |
| model_market_disagreement | 1191 | 88 | 785 |
| variance | 1206 | 430 | 1013 |

Opposite-side analysis emitted for 3502/3502 (100.00%) of missed legs.

Every missed leg and its opposite-side analysis is in research/loss_autopsy/counterfactuals_all.jsonl.

### Passed high-probability board legs

- Dates with archived board data: 20/71 (28.17%).
- Board legs: 28816; high probability (ask or model >= 0.80): 22850; not placed: 20267.
- Graded passed legs: 19490/20267 (96.17%); winners 16928, losers 2562.
- All graded passed legs: hit rate 0.869; mean ask 0.908; hypothetical profit buying one contract of each priced passed leg: USD -761.08 before fees.
- Priced passed legs with bid-ask spread <= 5 cents: 10116 legs, hit rate 0.880, mean ask 0.883. Spread > 5 cents: 9342 legs, hit rate 0.856, mean ask 0.935.
- Winning passed legs are selected with hindsight; the full passed cohort above is the fairer comparison.
- Explicit logged pass reasons take precedence; otherwise the reason is inferred from available fields.

| Pass reason | Winning passed legs |
|---|---|
| filtered_by_model_below_ask | 13015 |
| not_selected_lower_rank_or_capacity | 2396 |
| filtered_by_rule: STALE,UNCALIBRATED | 698 |
| filtered_by_rule: conflict with 80% rule | 607 |
| filtered_by_rule: STALE | 108 |
| filtered_by_rule: UNCALIBRATED | 40 |
| filtered_by_rule: UNCALIBRATED,STALE | 35 |
| filtered_by_rule: STALE,UNMODELED,UNCALIBRATED | 25 |
| filtered_by_rule: STALE,UNMODELED | 2 |
| filtered_by_rule: UNMODELED,STALE | 1 |
| filtered_by_rule: STALE,UNCALIBRATED,UNMODELED | 1 |

| Sport / market / side | Winning passed legs |
|---|---|
| ncaab/SPREAD/no | 3389 |
| ncaab/TOTAL/yes | 2360 |
| ncaab/TOTAL/no | 2090 |
| nba/3PM/no | 1398 |
| nba/REB/no | 1196 |
| nba/PTS/no | 1188 |
| nba/AST/no | 1031 |
| nhl/PTS/no | 1015 |
| nba/REB/yes | 784 |
| ncaab/SPREAD/yes | 753 |
| nba/PTS/yes | 558 |
| nba/AST/yes | 489 |
| nba/3PM/yes | 458 |
| ncaab/MONEYLINE/yes | 208 |
| nhl/PTS/yes | 8 |

| Date | Passed winner | Side | Ask | Model | Winning margin | Reason |
|---|---|---|---|---|---|---|
| 2026-12-08 | KXNCAAMBTOTAL-26DEC08BUCKUMBC-171 | no | 0.990 | 0.901 | 70.5 | filtered_by_model_below_ask |
| 2026-12-08 | KXNCAAMBTOTAL-26DEC08BUCKUMBC-166 | no | 0.990 | 0.838 | 65.5 | filtered_by_model_below_ask |
| 2026-12-11 | KXNCAAMBTOTAL-26DEC11LAMORST-143 | yes | 0.950 | 0.846 | 64.5 | filtered_by_model_below_ask |
| 2026-12-11 | KXNCAAMBTOTAL-26DEC11LAMORST-145 | yes | 0.950 | 0.816 | 62.5 | filtered_by_model_below_ask |
| 2026-12-08 | KXNCAAMBTOTAL-26DEC08BUCKUMBC-162 | no | 0.990 | 0.773 | 61.5 | filtered_by_model_below_ask |
| 2026-12-08 | KXNCAAMBSPREAD-26DEC08UTSASMU-UTSA4 | no | 0.990 | 0.984 | 60.5 | filtered_by_model_below_ask |
| 2026-12-11 | KXNCAAMBTOTAL-26DEC11LAMORST-147 | yes | 0.970 | 0.782 | 60.5 | filtered_by_model_below_ask |
| 2026-12-08 | KXNCAAMBSPREAD-26DEC08UTSASMU-UTSA3 | no | 0.990 | 0.980 | 59.5 | filtered_by_model_below_ask |
| 2026-12-16 | KXNCAAMBTOTAL-26DEC16SOUORE-128 | yes | 0.990 | 0.978 | 56.5 | filtered_by_model_below_ask |
| 2026-12-16 | KXNCAAMBTOTAL-26DEC16SOUORE-129 | yes | 0.980 | 0.975 | 55.5 | not_selected_lower_rank_or_capacity |
| 2026-12-08 | nan | no | 0.970 | 0.930 | 53.5 | filtered_by_model_below_ask |
| 2026-12-08 | KXNCAAMBTOTAL-26DEC08JKSTTEX-178 | no | 0.940 | 0.885 | 53.5 | filtered_by_model_below_ask |

Dates without board data: 2026-09-23, 2026-09-26, 2026-09-27, 2026-10-04, 2026-10-10, 2026-10-11, 2026-10-13, 2026-10-15, 2026-10-16, 2026-10-17, 2026-10-18, 2026-10-20, 2026-10-21, 2026-10-22, 2026-10-23, 2026-10-24, 2026-10-25, 2026-10-26, 2026-10-28, 2026-10-29, 2026-10-30, 2026-10-31, 2026-11-01, 2026-11-02, 2026-11-03, 2026-11-04, 2026-11-05, 2026-11-06, 2026-11-08, 2026-11-10, 2026-11-11, 2026-11-12, 2026-11-13, 2026-11-14, 2026-11-15, 2026-11-18, 2026-11-19, 2026-11-20, 2026-11-21, 2026-11-22, 2026-11-23, 2026-11-24, 2026-11-25, 2026-11-26, 2026-11-27, 2026-11-28, 2026-11-29, 2026-11-30, 2026-12-01, 2026-12-02, 2026-12-20.

## 2. CLV and execution

CLV is closing probability minus entry price. Distinct legs are used for aggregates.

| Platform | Benchmark | Coverage | Mean CLV | Median CLV | Positive % |
|---|---|---|---|---|---|
| kalshi | Sharp-book no-vig | 92/10214 (0.90%) | -0.0096 | -0.0117 | 25.00 |
| kalshi | Kalshi mid | 4751/10214 (46.51%) | -0.0116 | -0.0050 | 19.03 |
| kalshi | Non-sharp consensus (separate) | 639/10214 (6.26%) | -0.0328 | -0.0256 | 9.86 |
| dabble | Sharp-book no-vig | 65/1318 (4.93%) | -0.0092 | -0.0070 | 38.46 |
| dabble | Kalshi mid | 0/1318 (0.00%) | — | — | — |
| dabble | Non-sharp consensus (separate) | 84/1318 (6.37%) | -0.0024 | -0.0027 | 47.62 |

### Kalshi CLV slices

| Dimension | Value | Legs | Sharp coverage | Sharp mean | Sharp +% | Kalshi coverage | Kalshi mean | Kalshi +% |
|---|---|---|---|---|---|---|---|---|
| sport | mlb | 9 | 0/9 (0.00%) | — | — | 0/9 (0.00%) | — | — |
| sport | nba | 5734 | 22/5734 (0.38%) | -0.0119 | 22.7 | 3122/5734 (54.45%) | -0.0136 | 20.0 |
| sport | ncaab | 709 | 5/709 (0.71%) | -0.0131 | 0.0 | 271/709 (38.22%) | -0.0081 | 19.9 |
| sport | ncaaf | 387 | 4/387 (1.03%) | 0.0303 | 75.0 | 0/387 (0.00%) | — | — |
| sport | ncaawb | 4 | 0/4 (0.00%) | — | — | 0/4 (0.00%) | — | — |
| sport | nfl | 1487 | 28/1487 (1.88%) | -0.0075 | 25.0 | 328/1487 (22.06%) | -0.0145 | 13.4 |
| sport | nhl | 1884 | 33/1884 (1.75%) | -0.0142 | 24.2 | 1030/1884 (54.67%) | -0.0058 | 17.7 |
| market | 1H_MONEYLINE | 27 | 0/27 (0.00%) | — | — | 0/27 (0.00%) | — | — |
| market | 1H_SPREAD | 10 | 0/10 (0.00%) | — | — | 0/10 (0.00%) | — | — |
| market | 1H_TOTAL | 16 | 0/16 (0.00%) | — | — | 0/16 (0.00%) | — | — |
| market | 1Q_SPREAD | 4 | 0/4 (0.00%) | — | — | 0/4 (0.00%) | — | — |
| market | 1Q_TOTAL | 3 | 0/3 (0.00%) | — | — | 0/3 (0.00%) | — | — |
| market | 3PM | 1105 | 1/1105 (0.09%) | -0.0198 | 0.0 | 732/1105 (66.24%) | -0.0104 | 18.2 |
| market | AST | 996 | 2/996 (0.20%) | -0.0237 | 0.0 | 580/996 (58.23%) | -0.0144 | 17.9 |
| market | BLK | 17 | 0/17 (0.00%) | — | — | 0/17 (0.00%) | — | — |
| market | DOUBLE_DOUBLE | 10 | 0/10 (0.00%) | — | — | 0/10 (0.00%) | — | — |
| market | GOALS | 504 | 0/504 (0.00%) | — | — | 117/504 (23.21%) | -0.0061 | 11.1 |
| market | MONEYLINE | 544 | 45/544 (8.27%) | -0.0055 | 28.9 | 5/544 (0.92%) | 0.0040 | 60.0 |
| market | PASSCOMP | 3 | 0/3 (0.00%) | — | — | 0/3 (0.00%) | — | — |
| market | PASSINT | 2 | 0/2 (0.00%) | — | — | 0/2 (0.00%) | — | — |
| market | PASSTDS | 11 | 0/11 (0.00%) | — | — | 0/11 (0.00%) | — | — |
| market | PASSYDS | 102 | 0/102 (0.00%) | — | — | 35/102 (34.31%) | -0.0150 | 17.1 |
| market | PRA | 252 | 0/252 (0.00%) | — | — | 50/252 (19.84%) | -0.0297 | 20.0 |
| market | PTS | 2098 | 7/2098 (0.33%) | -0.0235 | 14.3 | 1443/2098 (68.78%) | -0.0069 | 21.3 |
| market | REB | 1453 | 0/1453 (0.00%) | — | — | 887/1453 (61.05%) | -0.0197 | 19.7 |
| market | REC | 114 | 0/114 (0.00%) | — | — | 12/114 (10.53%) | -0.0038 | 25.0 |
| market | RECYDS | 473 | 0/473 (0.00%) | — | — | 192/473 (40.59%) | -0.0149 | 10.9 |
| market | RRYDS | 6 | 0/6 (0.00%) | — | — | 0/6 (0.00%) | — | — |
| market | RSHYDS | 178 | 0/178 (0.00%) | — | — | 65/178 (36.52%) | -0.0195 | 7.7 |
| market | SPREAD | 923 | 21/923 (2.28%) | -0.0110 | 23.8 | 308/923 (33.37%) | -0.0052 | 24.0 |
| market | STL | 69 | 0/69 (0.00%) | — | — | 0/69 (0.00%) | — | — |
| market | STL+BLK | 9 | 0/9 (0.00%) | — | — | 0/9 (0.00%) | — | — |
| market | TD | 307 | 16/307 (5.21%) | -0.0108 | 25.0 | 0/307 (0.00%) | — | — |
| market | TEAMTOTAL | 261 | 0/261 (0.00%) | — | — | 0/261 (0.00%) | — | — |
| market | TOTAL | 717 | 0/717 (0.00%) | — | — | 325/717 (45.33%) | -0.0108 | 15.4 |
| side | no | 5271 | 28/5271 (0.53%) | -0.0153 | 17.9 | 3158/5271 (59.91%) | -0.0058 | 24.1 |
| side | yes | 4943 | 64/4943 (1.29%) | -0.0071 | 28.1 | 1593/4943 (32.23%) | -0.0232 | 9.0 |

### Dabble CLV slices

| Dimension | Value | Legs | Sharp coverage | Sharp mean | Sharp +% | Kalshi coverage | Kalshi mean | Kalshi +% |
|---|---|---|---|---|---|---|---|---|
| sport | cfb | 6 | 0/6 (0.00%) | — | — | 0/6 (0.00%) | — | — |
| sport | nba | 640 | 52/640 (8.12%) | -0.0108 | 36.5 | 0/640 (0.00%) | — | — |
| sport | nfl | 109 | 1/109 (0.92%) | -0.0024 | 0.0 | 0/109 (0.00%) | — | — |
| sport | nhl | 563 | 12/563 (2.13%) | -0.0029 | 50.0 | 0/563 (0.00%) | — | — |
| market | 3PM | 239 | 13/239 (5.44%) | -0.0219 | 15.4 | 0/239 (0.00%) | — | — |
| market | AST | 266 | 13/266 (4.89%) | -0.0014 | 53.9 | 0/266 (0.00%) | — | — |
| market | BLK | 4 | 0/4 (0.00%) | — | — | 0/4 (0.00%) | — | — |
| market | DOUBLE_DOUBLE | 79 | 0/79 (0.00%) | — | — | 0/79 (0.00%) | — | — |
| market | GOALS | 35 | 0/35 (0.00%) | — | — | 0/35 (0.00%) | — | — |
| market | PASSTDS | 1 | 0/1 (0.00%) | — | — | 0/1 (0.00%) | — | — |
| market | PASSYDS | 2 | 0/2 (0.00%) | — | — | 0/2 (0.00%) | — | — |
| market | PASS_RUSH_YDS | 1 | 0/1 (0.00%) | — | — | 0/1 (0.00%) | — | — |
| market | POINTS_ASSISTS | 4 | 0/4 (0.00%) | — | — | 0/4 (0.00%) | — | — |
| market | POINTS_REBOUNDS | 3 | 0/3 (0.00%) | — | — | 0/3 (0.00%) | — | — |
| market | PRA | 37 | 3/37 (8.11%) | -0.0041 | 33.3 | 0/37 (0.00%) | — | — |
| market | PTS | 218 | 8/218 (3.67%) | -0.0133 | 37.5 | 0/218 (0.00%) | — | — |
| market | REB | 89 | 17/89 (19.10%) | -0.0135 | 35.3 | 0/89 (0.00%) | — | — |
| market | REBOUNDS_ASSISTS | 9 | 0/9 (0.00%) | — | — | 0/9 (0.00%) | — | — |
| market | REC | 30 | 1/30 (3.33%) | -0.0024 | 0.0 | 0/30 (0.00%) | — | — |
| market | RECYDS | 7 | 0/7 (0.00%) | — | — | 0/7 (0.00%) | — | — |
| market | RSHYDS | 4 | 0/4 (0.00%) | — | — | 0/4 (0.00%) | — | — |
| market | RUSH_REC_YDS | 1 | 0/1 (0.00%) | — | — | 0/1 (0.00%) | — | — |
| market | RUSH_TDS | 9 | 0/9 (0.00%) | — | — | 0/9 (0.00%) | — | — |
| market | SACKS | 30 | 0/30 (0.00%) | — | — | 0/30 (0.00%) | — | — |
| market | SAVES | 3 | 0/3 (0.00%) | — | — | 0/3 (0.00%) | — | — |
| market | SOG | 200 | 10/200 (5.00%) | 0.0054 | 60.0 | 0/200 (0.00%) | — | — |
| market | STL | 11 | 0/11 (0.00%) | — | — | 0/11 (0.00%) | — | — |
| market | TD | 30 | 0/30 (0.00%) | — | — | 0/30 (0.00%) | — | — |
| market | TRIPLE_DOUBLE | 6 | 0/6 (0.00%) | — | — | 0/6 (0.00%) | — | — |
| side | no | 1017 | 42/1017 (4.13%) | -0.0059 | 42.9 | 0/1017 (0.00%) | — | — |
| side | yes | 301 | 23/301 (7.64%) | -0.0153 | 30.4 | 0/301 (0.00%) | — | — |

Wave-level CLV for full history is in research/loss_autopsy/clv_execution_audit.json.

### Combo fills

Computed 415/553 (75.05%) of settled combos. Median fair multiplier 234.84x; median fill multiplier 129.85x. Mean haircut 38.96%; median 40.21%; stake-weighted 38.86%; estimated dollar drag USD 297.18.

Maker identified for 115/553 (20.80%) of combos. The fill multiplier is the full winning payout divided by all-in stake, not the amount returned after settlement.

| Maker / fallback channel | Fills | Computed | Mean haircut % | Median haircut % | Stake USD | Dollar drag USD |
|---|---|---|---|---|---|---|
| unknown_maker/rfq | 257 | 254 | 38.36 | 38.58 | 457.73 | 161.41 |
| unknown_maker/unknown_channel | 154 | 46 | 44.25 | 48.76 | 72.43 | 31.85 |
| maker:91e827a3 | 67 | 67 | 36.75 | 47.18 | 130.99 | 57.60 |
| unknown_maker/untracked_api_fill | 24 | 0 | — | — | 0 | 0 |
| maker:c1789477 | 8 | 8 | 43.35 | 42.68 | 36.52 | 17.49 |
| maker:c71ab349 | 8 | 8 | 25.41 | 20.80 | 8.28 | 1.98 |
| maker:6105863f | 7 | 7 | 36.06 | 33.49 | 9.69 | 3.46 |
| maker:2c6d4b7b | 6 | 6 | 60.59 | 66.11 | 8.30 | 5.00 |
| maker:fb7f3ffa | 6 | 6 | 45.46 | 41.84 | 11.49 | 5.88 |
| maker:f16ae795 | 5 | 5 | 11.78 | 5.97 | 8.38 | 0.92 |
| maker:540f79c4 | 3 | 3 | 51.53 | 61.83 | 5.92 | 2.73 |
| unknown_maker/manual | 3 | 0 | — | — | 0 | 0 |
| maker:1768041e | 1 | 1 | 52.54 | 52.54 | 6.26 | 3.29 |
| maker:1a8d2a90 | 1 | 1 | 4.68 | 4.68 | 1.00 | 0.05 |
| maker:52a0e0f3 | 1 | 1 | 87.85 | 87.85 | 1.49 | 1.31 |
| maker:<redacted> | 1 | 1 | 70.93 | 70.93 | 4.81 | 3.41 |
| maker:ed9bf743 | 1 | 1 | 58.64 | 58.64 | 1.38 | 0.81 |

| Execution channel | Fills | Computed | Mean haircut % | Dollar drag USD |
|---|---|---|---|---|
| rfq | 372 | 369 | 38.30 | 265.33 |
| unknown_channel | 154 | 46 | 44.25 | 31.85 |
| untracked_api_fill | 24 | 0 | — | 0 |
| manual | 3 | 0 | — | 0 |

## 3. Rolling calibration and leakage

Distinct legs only. Each forecast is scored on the legs where that forecast exists. Positive leakage = expected hits minus actual hits.

| Window | Platform | Forecast | N | Predicted | Actual | Actual - predicted | Leakage | Brier | Log-loss | Wilson 95% |
|---|---|---|---|---|---|---|---|---|---|---|
| latest_slate | kalshi | model_p | 98 | 0.900 | 0.898 | -0.002 | 0.18 | 0.0851 | 0.2909 | 0.822-0.944 |
| latest_slate | kalshi | cal_use | 45 | 0.866 | 0.867 | 0.000 | -0.02 | 0.1110 | 0.3703 | 0.738-0.937 |
| latest_slate | kalshi | ask | 118 | 0.887 | 0.873 | -0.014 | 1.65 | 0.1047 | 0.3429 | 0.801-0.921 |
| latest_slate | dabble | model_p | 9 | 0.634 | 0.889 | 0.255 | -2.29 | 0.1710 | 0.5302 | 0.565-0.980 |
| latest_slate | dabble | cal_use | 9 | 0.603 | 0.889 | 0.286 | -2.58 | 0.1928 | 0.5752 | 0.565-0.980 |
| latest_slate | dabble | ask | 9 | 0.603 | 0.889 | 0.286 | -2.57 | 0.1912 | 0.5718 | 0.565-0.980 |
| 7d | kalshi | model_p | 1017 | 0.894 | 0.897 | 0.003 | -2.94 | 0.0908 | 0.3189 | 0.877-0.914 |
| 7d | kalshi | cal_use | 2011 | 0.882 | 0.867 | -0.015 | 31.17 | 0.1113 | 0.3730 | 0.851-0.881 |
| 7d | kalshi | ask | 2105 | 0.885 | 0.868 | -0.017 | 35.24 | 0.1103 | 0.3703 | 0.853-0.882 |
| 7d | dabble | model_p | 62 | 0.593 | 0.726 | 0.133 | -8.22 | 0.2130 | 0.6172 | 0.604-0.821 |
| 7d | dabble | cal_use | 62 | 0.553 | 0.726 | 0.173 | -10.71 | 0.2197 | 0.6312 | 0.604-0.821 |
| 7d | dabble | ask | 62 | 0.556 | 0.726 | 0.170 | -10.54 | 0.2182 | 0.6281 | 0.604-0.821 |
| 30d | kalshi | model_p | 3802 | 0.869 | 0.864 | -0.005 | 19.98 | 0.1124 | 0.3771 | 0.852-0.874 |
| 30d | kalshi | cal_use | 4245 | 0.857 | 0.852 | -0.005 | 23.07 | 0.1206 | 0.3988 | 0.841-0.862 |
| 30d | kalshi | ask | 5877 | 0.862 | 0.857 | -0.005 | 28.15 | 0.1158 | 0.3849 | 0.848-0.866 |
| 30d | dabble | model_p | 466 | 0.646 | 0.648 | 0.002 | -0.87 | 0.2281 | 0.6494 | 0.604-0.690 |
| 30d | dabble | cal_use | 514 | 0.630 | 0.650 | 0.020 | -10.30 | 0.2245 | 0.6404 | 0.608-0.690 |
| 30d | dabble | ask | 513 | 0.625 | 0.649 | 0.024 | -12.14 | 0.2234 | 0.6378 | 0.607-0.689 |
| all_time | kalshi | model_p | 5388 | 0.845 | 0.855 | 0.010 | -54.33 | 0.1184 | 0.3945 | 0.846-0.865 |
| all_time | kalshi | cal_use | 4476 | 0.855 | 0.853 | -0.002 | 10.51 | 0.1205 | 0.3987 | 0.842-0.863 |
| all_time | kalshi | ask | 7857 | 0.854 | 0.850 | -0.004 | 28.96 | 0.1185 | 0.3906 | 0.842-0.858 |
| all_time | dabble | model_p | 944 | 0.676 | 0.633 | -0.043 | 40.26 | 0.2320 | 0.6591 | 0.602-0.664 |
| all_time | dabble | cal_use | 765 | 0.689 | 0.706 | 0.017 | -12.82 | 0.1968 | 0.5748 | 0.673-0.737 |
| all_time | dabble | ask | 886 | 0.672 | 0.694 | 0.022 | -19.69 | 0.1996 | 0.5814 | 0.663-0.724 |

Flagged slices: 83. All slices and windows are stored in the calibration JSON outputs.

| Severity | Window | Platform | Dimension | Slice | N | Actual | Reference | Leakage | Flags |
|---|---|---|---|---|---|---|---|---|---|
| high | 7d | kalshi | side | yes | 1263 | 0.816 | 0.877 | 44.70 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 7d | kalshi | prot_status | PROT | 806 | 0.828 | 0.885 | 37.24 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 7d | kalshi | sport_market_side | nba/PTS/yes | 194 | 0.799 | 0.870 | 15.13 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 7d | kalshi | market | PTS | 418 | 0.844 | 0.882 | 13.99 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 7d | kalshi | price_bucket | 0.80-0.85 | 360 | 0.781 | 0.821 | 14.51 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 7d | kalshi | market | SPREAD | 146 | 0.788 | 0.866 | 7.99 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 7d | kalshi | sport_market_side | nba/PRA/yes | 130 | 0.762 | 0.862 | 6.77 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 7d | kalshi | sport_market_side | nfl/RECYDS/yes | 72 | 0.667 | 0.818 | 6.81 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 7d | kalshi | sport_market_side | nfl/PASSYDS/yes | 29 | 0.621 | 0.872 | 2.83 | hit_rate_significantly_below_price |
| high | 30d | kalshi | prot_status | PROT | 816 | 0.824 | 0.881 | 38.60 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 30d | kalshi | sport_market_side | ncaab/TOTAL/yes | 235 | 0.774 | 0.844 | 16.30 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 30d | kalshi | sport_market_side | nba/PTS/yes | 400 | 0.812 | 0.851 | 16.22 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 30d | kalshi | sport_market_side | nba/PRA/yes | 130 | 0.762 | 0.862 | 6.77 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 30d | kalshi | sport_market_side | nfl/RSHYDS/no | 55 | 0.727 | 0.831 | 5.72 | hit_rate_significantly_below_price, cumulative_surplus_leakage, model_p_brier_worse_than_market |
| high | 30d | kalshi | sport_market_side | nhl/AST/no | 100 | 0.860 | 0.913 | 4.97 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | latest_slate | kalshi | price_bucket | 0.85-0.90 | 20 | 0.650 | 0.871 | 4.41 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | all_time | kalshi | prot_status | PROT | 824 | 0.820 | 0.880 | 41.12 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | all_time | kalshi | sport_market_side | ncaab/TOTAL/yes | 244 | 0.770 | 0.842 | 17.60 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | all_time | kalshi | sport_market_side | nfl/RECYDS/yes | 229 | 0.690 | 0.791 | 10.36 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | all_time | kalshi | sport_market_side | nba/PRA/yes | 200 | 0.720 | 0.844 | 8.27 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | all_time | kalshi | sport_market_side | nhl/AST/no | 100 | 0.860 | 0.913 | 4.97 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| medium | 30d | kalshi | sport_market_side | nba/SPREAD/no | 97 | 0.845 | 0.859 | 0.86 | cal_use_brier_worse_than_market |
| medium | all_time | dabble | placement | unknown_delivered | 114 | 0.482 | 0.550 | -0.24 | model_p_brier_worse_than_market |
| medium | all_time | dabble | sport_market_side | nhl/PTS/no | 86 | 0.558 | 0.650 | 6.32 | cumulative_surplus_leakage, model_p_brier_worse_than_market |
| medium | all_time | kalshi | sport_market_side | nfl/RSHYDS/no | 74 | 0.784 | 0.859 | 5.58 | cumulative_surplus_leakage, model_p_brier_worse_than_market |
| medium | all_time | kalshi | market | RSHYDS | 172 | 0.750 | 0.837 | 5.20 | cumulative_surplus_leakage, model_p_brier_worse_than_market |
| medium | all_time | kalshi | sport_market_side | nba/SPREAD/no | 163 | 0.828 | 0.843 | 1.57 | cal_use_brier_worse_than_market |
| medium | all_time | kalshi | sport_market_side | nfl/RSHYDS/yes | 98 | 0.724 | 0.796 | -0.38 | cal_use_brier_worse_than_market |
| medium | all_time | dabble | sport_market_side | nba/REB/no | 50 | 0.600 | 0.558 | -1.24 | model_p_brier_worse_than_market |
| medium | all_time | kalshi | sport_market_side | nfl/PASSYDS/no | 39 | 0.872 | 0.881 | -0.51 | model_p_brier_worse_than_market |

Candidate fixes emitted: 68. Queue: research/loss_autopsy/feature_improvement_queue.jsonl.

| Severity | Target | Slice | Proposed fix |
|---|---|---|---|
| high | bet_placer_filter | kalshi side=yes | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi market=PTS | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi price_bucket=0.80-0.85 | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi sport_market_side=nfl/RECYDS/yes | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi sport_market_side=nfl/PASSYDS/yes | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi sport_market_side=ncaab/TOTAL/yes | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi sport_market_side=nba/PRA/yes | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi prot_status=PROT | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi price_bucket=0.85-0.90 | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi sport_market_side=nba/PTS/yes | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi sport_market_side=nhl/AST/no | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi market=SPREAD | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |

## 4. Dabble coverage and hooks

| Placement | Graded | Pending | Unresolved | No legs |
|---|---|---|---|---|
| paper | 66 | 9 | 0 | 1 |
| real | 14 | 0 | 0 | 0 |
| reported_real | 18 | 0 | 0 | 0 |
| unknown_delivered | 10 | 0 | 0 | 0 |

Exact 0.5 misses: 367 of 602 Dabble missed legs (60.96%).

| Slip | Placement | Leg | Status | Reason |
|---|---|---|---|---|
| 2026-12-26_dabble16_0947 | paper | Jake Guentzel points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_0947 | paper | Tage Thompson points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_0947 | paper | David Pastrnak points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_0947 | paper | JJ Peterka shots_on_goal more 1.5 | pending | game not final |
| 2026-12-26_dabble16_0947 | paper | Lane Hutson points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_0947 | paper | Brock Faber shots_on_goal more 1.5 | pending | game not final |
| 2026-12-26_dabble16_0947 | paper | Adrian Kempe points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_0947 | paper | Macklin Celebrini points less 1.5 | pending | game not final |
| 2026-12-26_dabble16_0947 | paper | Allen Graves threes more 0.5 | pending | game not final |
| 2026-12-26_dabble16_0947 | paper | Josh Giddey threes less 1.5 | pending | game not final |
| 2026-12-26_dabble16_0947 | paper | John Collins rebounds less 6.5 | pending | game not final |
| 2026-12-26_dabble16_0947 | paper | Morez Johnson Jr. assists less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Seth Jones shots_on_goal more 1.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Anthony Cirelli shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Josh Doan shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Luke Evangelista shots_on_goal more 1.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Taylor Hall shots_on_goal more 1.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Quinn Hughes shots_on_goal more 2.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Zach Werenski points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Jalen Suggs assists less 6.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Collin Murray-Boyles assists less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Caleb Martin assists more 2.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Cooper Flagg rebounds more 6.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Jordan Goodwin rebounds less 4.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Aaron Gordon rebounds less 5.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Cedric Coward rebounds less 7.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Anthony Cirelli shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Brayden Point points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Steven Stamkos shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Josh Doan shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Luke Evangelista shots_on_goal more 1.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Nico Hischier points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Zach Werenski points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Martin Pospisil shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Brock Boeser points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Kevin Huerter assists less 3.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Caleb Martin assists more 2.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Zaccharie Risacher rebounds more 3.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Aaron Gordon rebounds less 5.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Cedric Coward rebounds less 7.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Steven Stamkos shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Evan Rodrigues shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | David Pastrnak shots_on_goal less 3.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Jack Roslovic shots_on_goal more 1.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Clayton Keller shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Matvei Gridin shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Will Smith points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Tristan da Silva rebounds less 4.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Desmond Bane assists more 2.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Kevin Huerter assists less 3.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Norman Powell points less 21.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Devin Booker rebounds less 3.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Miles Bridges assists less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Kris Murray threes more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Anthony Cirelli shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Dougie Hamilton shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Kyle Connor shots_on_goal less 3.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Alex Tuch shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Martin Pospisil shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Alexander Wennberg shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Allen Graves rebounds less 5.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Jalen Suggs assists more 5.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Immanuel Quickley assists more 5.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Ausar Thompson rebounds less 8.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Isaiah Joe assists more 2.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Zaccharie Risacher rebounds more 3.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Caleb Martin assists more 2.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Oso Ighodaro rebounds more 4.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Aaron Gordon rebounds less 5.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Cedric Coward rebounds less 7.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Gustav Forsling shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Brayden Point points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Ryan O'Reilly shots_on_goal more 1.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Josh Doan shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Nico Hischier shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Cole Perfetti shots_on_goal more 1.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Quinton Byfield points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Joel Farabee points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Darnell Nurse shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Anthony Black rebounds less 4.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Paul Reed rebounds less 6.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Khaman Maluach rebounds less 7.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Kobe Sanders threes less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Jaylen Wells threes less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Zach Edey rebounds more 6.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Steven Stamkos shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Evan Rodrigues shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | David Pastrnak shots_on_goal less 3.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Kyle Connor shots_on_goal less 3.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Zach Werenski points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Matvei Gridin shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Darnell Nurse shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Will Smith points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Anthony Black rebounds less 4.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Paul Reed rebounds less 6.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Tre Jones assists more 4.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Isaiah Joe assists more 2.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Khaman Maluach rebounds less 7.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Kobe Sanders threes less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Kris Murray threes more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Zach Edey rebounds more 6.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Dougie Hamilton shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Jean-Gabriel Pageau shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Jack Roslovic shots_on_goal more 1.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Nick Suzuki shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Quinton Byfield points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Martin Pospisil shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Joel Farabee points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Alexander Wennberg shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Allen Graves rebounds less 5.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Desmond Bane assists more 2.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Jalen Suggs rebounds more 4.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Kevin Huerter assists less 3.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Ausar Thompson rebounds less 8.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Devin Booker rebounds less 3.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Zaccharie Risacher rebounds more 3.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Jaylen Wells threes less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Ryan O'Reilly shots_on_goal more 1.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Josh Doan shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Nico Hischier shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Cole Perfetti shots_on_goal more 1.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Clayton Keller shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Macklin Celebrini shots_on_goal less 3.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Ja'Kobe Walter rebounds less 3.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Tristan da Silva rebounds less 4.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Immanuel Quickley assists more 5.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Miles Bridges assists less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Ryan Dunn threes less 0.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Caleb Martin assists more 2.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Oso Ighodaro rebounds more 4.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Aaron Gordon rebounds less 5.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Cedric Coward rebounds less 7.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Cam Spencer assists more 6.5 | pending | game not final |

Records without legs: 2026-12-23_capture_blocker.

Real Dabble entries without a matching slip file: 4; 4 lack a recorded result. See dabble_audit.json.

## Kalshi legs still ungraded

| Ticket | Date | Pending legs |
|---|---|---|
| BOWL20_SPREAD80 | 2026-12-25 | 17 |
| BOWL20_ML | 2026-12-25 | 17 |
| D26W2_80_250X | 2026-12-26 | 24 |
| D26W3_80_MAX | 2026-12-26 | 25 |
| D26_ELYH3Y | 2026-12-26 | 21 |
| blaine_manual_20261226_VKA5VBCUX | 2026-12-26 | 18 |
| D26W2B_F80_17X | 2026-12-26 | 18 |
| D26_PROT_500X | 2026-12-26 | 65 |
| D26_COS089_20 | 2026-12-26 | 11 |
| D26_80_100X | 2026-12-26 | 16 |
| D26_PROT_1000X | 2026-12-26 | 73 |
| D26W3_85_MAX | 2026-12-26 | 29 |
| D26W4_100X | 2026-12-26 | 32 |
| D26W2B_F85_15X | 2026-12-26 | 16 |
| D26W2_80_100X | 2026-12-26 | 20 |
| D26_80_1000X | 2026-12-26 | 13 |
| D26_COS089_25 | 2026-12-26 | 17 |
| D26_80_500X | 2026-12-26 | 11 |
| D26W4_MAX99X | 2026-12-26 | 32 |
| D26_COS089_15 | 2026-12-26 | 10 |
| D26_PROT_250X | 2026-12-26 | 60 |
| D26W2_80_500X | 2026-12-26 | 24 |

## Data notes

- Missing values remain missing; no prices, makers, or outcomes are imputed.
- Future board snapshot schema and automation: research/loss_autopsy/POSTMORTEM_README.md.
