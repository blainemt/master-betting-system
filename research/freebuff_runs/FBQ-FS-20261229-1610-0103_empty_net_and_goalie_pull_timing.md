# FBQ-FS-20261229-1610-0103: NHL empty-net / goalie-pull timing, near-miss lines and inverse side

**Research verdict: NO EDGE (not deployable).** Research-only study; no bets, no trading APIs, no live-model edits, no SQLite opened.

- Data cutoff: **<= 2026-12-26** (all inputs asserted). Historical fit <= 2025-06-30, historical OOS >= 2025-10-01; Kalshi F3 fit <= 2026-12-12, OOS >= 2026-12-13.
- Mechanical compute rule verdict: **CANDIDATE (requires forward test)** (one rule passes the mechanical positive-OOS BH gate; see candidate scrutiny below; the research verdict is NO EDGE because it fails fit consistency and robustness).
- Every tested variant is counted in the ledger (651 rows, 623 p-value tests).

## 1. Data and coverage

| Panel | Rows | Games | Dates | Range | Splits / notes |
|---|---:|---:|---:|---|---|
| Historical team totals (real vig) | 4514 | 4514 | 612 | 2023-10-10..2026-12-26 | fit=2620, oos=1894, push=58 |
| Historical player points (sportsbook consensus, real vig) | 7572 | 389 | 305 | 2023-10-10..2026-10-20 | fit=3765, oos=3807, mean vig=6.62% |
| Kalshi F3 KXNHLTOTAL real ask/mid | 1132 tickers | 129 | 17 | 2026-12-03..2026-12-26 | outcome mismatch=0, date_et mismatch=0 |
| Kalshi F3 KXNHLPTS real ask (side-level) | 11658 valid / 11794 rows | 129 | 17 | 2026-12-03..2026-12-26 | tickers=5897, actual missing games=['2026020449'] |
| PBP team-games | 8790 | 4395 | - | 2023-10-10..2026-12-03 | pull rate=39.06%, mean first pull remaining (pulled)=295.9s |
| Player-games joined | 163241 | 4535 | 611 | - | PBP matched games=4394 |

- F3 coverage gate: **True**; quote_time_log <= 2026-12-26: {'rows': 3087642, 'legs': 68254, 'gids': 1094, 'et_dates': 24, 'd0': '2026-12-03', 'd1': '2026-12-26'}.
- ET slate-date joins; no UTC `[:10]` slicing for slate dates.

## 2. Leakage and validation checks

- All input panels date max <= 2026-12-26: **True**.
- Strict-prior coach check on first-date rows: coach_n_prior==0 on 6 of 6 rows (first-date rows stay zero if no prior history exists).
- Same-game `pull_secs` correlation with same-game pull time: r=-0.0018; with prior team pull time: r=-0.1020.
- F3 player-points grade agreement vs existing settled: **99.76%** (n=4202; excluded games ['2026020449']).
- Max absolute pregame feature-vs-outcome correlation in Kalshi totals: 0.04246.
- Synthetic ask used: **False**; SQLite opened: **False**; live model edited: **False**; bet/trading API called: **False**.

## 3. Market calibration (baseline real-vig / mid probabilities)

| Family | Split | n | Brier | Logloss | ECE(10) | Bias (hit - mean_p) | Cal slope | Cal intercept |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| hist_team_totals | fit | 2620 | 0.2493 | 0.6917 | 0.0261 | -0.0256 | 1.058 | -0.104 |
| hist_team_totals | oos | 1894 | 0.2491 | 0.6913 | 0.0080 | 0.0049 | 0.908 | 0.021 |
| hist_team_totals | full | 4514 | 0.2492 | 0.6915 | 0.0131 | -0.0128 | 0.975 | -0.051 |
| hist_player_points | fit | 3765 | 0.2222 | 0.6319 | 0.0171 | -0.0170 | 1.046 | -0.067 |
| hist_player_points | oos | 3807 | 0.2295 | 0.6504 | 0.0297 | -0.0295 | 1.082 | -0.111 |
| hist_player_points | full | 7572 | 0.2259 | 0.6412 | 0.0234 | -0.0233 | 1.061 | -0.090 |
| kalshi_f3_totals | fit | 694 | 0.1503 | 0.4607 | 0.0292 | 0.0130 | 0.894 | 0.091 |
| kalshi_f3_totals | oos | 438 | 0.1239 | 0.3918 | 0.0293 | -0.0058 | 1.170 | -0.049 |
| kalshi_f3_totals | full | 1132 | 0.1401 | 0.4340 | 0.0176 | 0.0057 | 0.985 | 0.041 |
| kalshi_f3_pts | fit | 3484 | 0.1597 | 0.4847 | 0.0155 | -0.0041 | 1.034 | -0.001 |
| kalshi_f3_pts | oos | 2364 | 0.1466 | 0.4519 | 0.0242 | -0.0200 | 1.093 | -0.065 |
| kalshi_f3_pts | full | 5848 | 0.1544 | 0.4714 | 0.0151 | -0.0105 | 1.057 | -0.026 |

## 4. Out-of-sample trading results (real prices, taker fee where applicable)

### 4.1 Baseline over/under or yes/no
| Family | OOS side | Result |
|---|---|---|
| hist_team_totals | over | n=1883, ROI=-2.70%, CI=[-6.68%, 1.59%], p=0.210 |
| hist_team_totals | under | n=1883, ROI=-5.76%, CI=[-10.13%, -1.40%], p=0.010 |
| hist_player_points | over | n=3807, ROI=-13.50%, CI=[-17.84%, -9.72%], p=0.002 |
| hist_player_points | under | n=3807, ROI=-1.23%, CI=[-4.60%, 3.15%], p=0.641 |
| kalshi_f3_totals | yes | n=391, ROI=-5.36%, CI=[-13.48%, 2.57%], p=0.170 |
| kalshi_f3_totals | no | n=438, ROI=-3.22%, CI=[-11.62%, 5.46%], p=0.456 |
| kalshi_f3_pts | yes | n=2364, ROI=-15.00%, CI=[-21.16%, -6.36%], p=0.006 |
| kalshi_f3_pts | no | n=2352, ROI=-0.40%, CI=[-3.67%, 1.98%], p=0.835 |
| hist_player_points (line 0.5) | over | n=3605, ROI=-13.46%, CI=[-17.36%, -9.45%], p=0.002 |
| hist_player_points (line 0.5) | under | n=3605, ROI=-1.19%, CI=[-4.78%, 2.69%], p=0.535 |

### 4.2 Coach / team pull-timing feature logit incremental (fit -> OOS)
| Family | Feature | Fit n / OOS n | Coef (std) | Ward p (fit) | OOS delta Brier | OOS boot p |
|---|---|---|---:|---:|---:|---:|
| hist_team_totals | coach_agg_sum | 2620 / 1894 | -0.0220 | 0.5744 | -0.000067 | 0.4915 |
| hist_team_totals | coach_agg_diff | 2620 / 1894 | -0.0058 | 0.8814 | -0.000041 | 0.1618 |
| hist_team_totals | coach_time_sum | 2620 / 1894 | -0.0481 | 0.2202 | 0.000069 | 0.7832 |
| hist_team_totals | team_time_sum | 2620 / 1894 | -0.0630 | 0.1085 | 0.000035 | 0.8931 |
| hist_team_totals | coach_rate_sum | 2620 / 1894 | -0.0008 | 0.9827 | 0.000001 | 0.8891 |
| hist_team_totals | team_agg_sum | 2620 / 1894 | -0.0320 | 0.4138 | -0.000037 | 0.7672 |
| hist_team_totals | coach_resid_time | 2620 / 1894 | 0.0245 | 0.5320 | -0.000076 | 0.5854 |
| hist_team_totals | coach_resid_rate | 2620 / 1894 | -0.0133 | 0.7347 | -0.000103 | 0.2897 |
| hist_player_points | own_coach_agg | 3765 / 3807 | -0.0194 | 0.5769 | 0.000123 | 0.0659 |
| hist_player_points | opp_coach_agg | 3765 / 3807 | 0.0034 | 0.9223 | 0.000017 | 0.1858 |
| hist_player_points | coach_agg_sum | 3765 / 3807 | -0.0110 | 0.7500 | 0.000009 | 0.7972 |
| hist_player_points | coach_agg_diff | 3765 / 3807 | -0.0161 | 0.6427 | 0.000129 | 0.0220 |
| hist_player_points | own_coach_pull_time | 3765 / 3807 | -0.0491 | 0.1591 | 0.000134 | 0.3756 |
| hist_player_points | own_team_pull_time | 3765 / 3807 | -0.0729 | 0.0365 | 0.000126 | 0.6094 |
| hist_player_points | pull_secs | 3730 / 3807 | -0.0323 | 0.3638 | 0.000074 | 0.1918 |
| hist_player_points | coach_time_sum | 3765 / 3807 | -0.0117 | 0.7354 | -0.000007 | 0.8352 |
| kalshi_f3_totals | home_coach_agg | 694 / 438 | 0.2867 | 0.0039 | -0.007312 | 0.0759 |
| kalshi_f3_totals | away_coach_agg | 694 / 438 | -0.2584 | 0.0090 | -0.002321 | 0.3856 |
| kalshi_f3_totals | coach_agg_sum | 694 / 438 | 0.0402 | 0.6802 | -0.000732 | 0.0639 |
| kalshi_f3_totals | coach_agg_diff | 694 / 438 | 0.3786 | 0.0002 | -0.008356 | 0.1698 |
| kalshi_f3_totals | coach_time_sum | 694 / 438 | -0.2761 | 0.0058 | -0.007370 | 0.1299 |
| kalshi_f3_totals | team_time_sum | 694 / 438 | -0.3084 | 0.0021 | -0.007389 | 0.0879 |
| kalshi_f3_totals | coach_rate_sum | 694 / 438 | 0.1754 | 0.0743 | -0.005281 | 0.0020 |
| kalshi_f3_pts | own_coach_agg | 3484 / 2364 | 0.0908 | 0.0331 | 0.000187 | 0.5175 |
| kalshi_f3_pts | opp_coach_agg | 3484 / 2364 | 0.0428 | 0.3121 | -0.000442 | 0.0320 |
| kalshi_f3_pts | coach_agg_sum | 3484 / 2364 | 0.0974 | 0.0221 | -0.000666 | 0.1339 |
| kalshi_f3_pts | coach_agg_diff | 3484 / 2364 | 0.0299 | 0.4800 | 0.000264 | 0.0140 |
| kalshi_f3_pts | own_coach_pull_time | 3484 / 2364 | 0.0568 | 0.1811 | 0.000341 | 0.3896 |
| kalshi_f3_pts | own_team_pull_time | 3484 / 2364 | 0.1151 | 0.0064 | 0.000418 | 0.5335 |
| kalshi_f3_pts | own_coach_pull_rate | 3484 / 2364 | 0.0574 | 0.1745 | -0.000082 | 0.7652 |
| kalshi_f3_pts | own_team_pull_rate | 3484 / 2364 | -0.0246 | 0.5627 | -0.000029 | 0.7692 |
| kalshi_f3_pts | opp_team_pull_time | 3484 / 2364 | -0.2091 | 0.0000 | -0.001893 | 0.0260 |
| kalshi_f3_pts | team_time_sum | 3484 / 2364 | -0.0727 | 0.0881 | -0.000765 | 0.1179 |

- Historical player-points combined logit (own/opp coach agg + own pull time + usage controls): delta Brier OOS = -0.001247 (boot p=0.0120); coach 2-df Wald p=0.9058. Adding coach pull features does not improve OOS calibration.

### 4.3 Positive OOS rules (top 30 by p; complete ledger in CSV)
| Family | Variant | Metric | n | Value | p | q BH | q BH family | q BH tradable | Tradable |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| kalshi_f3_pts | coach_agg_diff_all_no_low_oos | roi_taker_fee | 426 | 0.0625 | 0.0020 | 0.0192 | 0.0223 | 0.0210 | True |
| kalshi_f3_pts | coach_agg_diff_yes_all_hit_high_minus_low_oos | hit_diff | 1038 | 0.0712 | 0.0020 | 0.0192 | 0.0223 | NA | False |
| hist_player_points_near_miss | nearmiss_trigger_own_coach_agg_oos | near_miss_share_diff | 1585 | 0.0478 | 0.0080 | 0.0559 | 0.0280 | NA | False |
| kalshi_f3_pts | f3_pts_logit_inc_coach_agg_diff_delta_brier_oos | delta_brier_oos_improvement | 2364 | 0.0003 | 0.0140 | 0.0854 | 0.0916 | 0.0827 | True |
| hist_player_points | player_points_logit_inc_coach_agg_diff_delta_brier_oos | delta_brier_oos_improvement | 3807 | 0.0001 | 0.0220 | 0.1175 | 0.0965 | 0.1131 | True |
| kalshi_f3_totals | coach_rate_sum_no_high_oos | roi_taker_fee | 112 | 0.1970 | 0.0320 | 0.1443 | 0.1813 | 0.1356 | True |
| kalshi_f3_totals_near_miss | nearmiss_trigger_coach_agg_sum_oos | near_miss_share_diff | 272 | 0.0299 | 0.0380 | 0.1609 | 0.2278 | NA | False |
| hist_player_points | player_points_logit_inc_own_coach_agg_delta_brier_oos | delta_brier_oos_improvement | 3807 | 0.0001 | 0.0659 | 0.2388 | 0.2027 | 0.2251 | True |
| kalshi_f3_totals | home_coach_agg_no_high_oos | roi_taker_fee | 122 | 0.1282 | 0.0759 | 0.2613 | 0.2924 | 0.2472 | True |
| hist_player_points | coach_agg_diff_under_high_oos | roi | 779 | 0.0714 | 0.0799 | 0.2706 | 0.2286 | 0.2562 | True |
| kalshi_f3_totals_near_miss | nearmiss_trigger_home_coach_agg_oos | near_miss_share_diff | 218 | 0.0316 | 0.1239 | 0.3590 | 0.2478 | NA | False |
| kalshi_f3_pts | coach_agg_diff_yes_line05_hit_high_minus_low_oos | hit_diff | 437 | 0.0523 | 0.1259 | 0.3597 | 0.3857 | NA | False |
| kalshi_f3_pts | coach_agg_diff_line05_no_low_oos | roi_taker_fee | 175 | 0.0787 | 0.1259 | 0.3597 | 0.3857 | 0.3478 | True |
| kalshi_f3_pts | own_team_pull_time_all_no_low_oos | roi_taker_fee | 624 | 0.0463 | 0.1459 | 0.3818 | 0.4136 | 0.3668 | True |
| hist_player_points | opp_coach_agg_over_hit_high_minus_low_oos | hit_diff | 1601 | 0.0535 | 0.1518 | 0.3942 | 0.3524 | NA | False |
| hist_player_points_near_miss | nearmiss_trigger_own_coach_pull_time_oos | near_miss_share_diff | 1342 | 0.0311 | 0.1578 | 0.4017 | 0.3157 | NA | False |
| hist_player_points | player_points_logit_inc_opp_coach_agg_delta_brier_oos | delta_brier_oos_improvement | 3807 | 0.0000 | 0.1858 | 0.4318 | 0.3973 | 0.4152 | True |
| hist_player_points | player_points_logit_inc_pull_secs_delta_brier_oos | delta_brier_oos_improvement | 3807 | 0.0001 | 0.1918 | 0.4391 | 0.3973 | 0.4218 | True |
| hist_team_totals | coach_agg_sum_over_hit_high_minus_low_oos | hit_diff | 778 | 0.0470 | 0.2058 | 0.4507 | 0.5757 | NA | False |
| hist_player_points | opp_coach_agg_under_low_oos | roi | 1077 | 0.0435 | 0.2178 | 0.4615 | 0.4321 | 0.4440 | True |
| hist_team_totals | coach_rate_sum_over_hit_high_minus_low_oos | hit_diff | 930 | 0.0444 | 0.2298 | 0.4724 | 0.5769 | NA | False |
| hist_team_totals | coach_resid_rate_over_hit_high_minus_low_oos | hit_diff | 1852 | 0.0269 | 0.2358 | 0.4800 | 0.5796 | NA | False |
| kalshi_f3_pts | own_team_pull_time_yes_all_hit_high_minus_low_oos | hit_diff | 1207 | 0.0566 | 0.2418 | 0.4859 | 0.5468 | NA | False |
| kalshi_f3_pts | own_coach_pull_time_yes_all_hit_high_minus_low_oos | hit_diff | 1274 | 0.0575 | 0.2597 | 0.5137 | 0.5651 | NA | False |
| kalshi_f3_pts | own_coach_pull_time_all_no_low_oos | roi_taker_fee | 649 | 0.0416 | 0.2697 | 0.5284 | 0.5736 | 0.5126 | True |
| kalshi_f3_pts | opp_coach_agg_line05_no_high_oos | roi_taker_fee | 266 | 0.0567 | 0.2717 | 0.5307 | 0.5736 | 0.5141 | True |
| kalshi_f3_totals | home_coach_agg_yes_low_oos | roi_taker_fee | 87 | 0.1952 | 0.2857 | 0.5477 | 0.5123 | 0.5310 | True |
| hist_player_points | coach_time_sum_over_hit_high_minus_low_oos | hit_diff | 1491 | 0.0462 | 0.2957 | 0.5617 | 0.5421 | NA | False |
| hist_player_points | coach_agg_sum_under_high_oos | roi | 581 | 0.0519 | 0.2997 | 0.5624 | 0.5421 | 0.5449 | True |
| kalshi_f3_totals | team_time_sum_yes_hit_high_minus_low_oos | hit_diff | 262 | 0.1009 | 0.3077 | 0.5722 | 0.5424 | NA | False |

## 5. Near-miss lines and inverse side

Outcome-defined near-miss/inverse rows are selected on realized outcomes and are **descriptive only** (not tradable); pregame near-line, near-coinflip and prior-game near-miss rules are the tradable checks.

### hist_team_totals
- n_nonpush: 4456
- just_over_n: 671
- just_under_n: 637
- just_over_share: 0.1505834829443447
- just_under_share: 0.14295332136445243
- just_over_over_dec_mean: 1.9170083967899507
- just_under_over_dec_mean: 1.887420811267286
- just_over_under_dec_mean: 1.9275260631155342
- just_under_under_dec_mean: 1.957374089366677
- outcome_just_over: n=671, ROI=91.70%, CI=[90.77%, 92.65%], p=0.002
- outcome_just_over_inverse: n=671, ROI=-100.00%, CI=[-100.00%, -100.00%], p=0.002
- outcome_just_under: n=637, ROI=95.74%, CI=[94.86%, 96.64%], p=0.002
- outcome_just_under_inverse: n=637, ROI=-100.00%, CI=[-100.00%, -100.00%], p=0.002
- near_coinflip_over_fit: n=920, ROI=-8.23%, CI=[-14.13%, -2.82%], p=0.002
- near_coinflip_over_oos: n=671, ROI=-5.27%, CI=[-12.54%, 1.96%], p=0.162
- near_coinflip_inverse_under_fit: n=920, ROI=-0.98%, CI=[-7.02%, 4.87%], p=0.767
- near_coinflip_inverse_under_oos: n=671, ROI=-3.79%, CI=[-10.89%, 3.14%], p=0.300
- prior_game_nearmiss_inverse_over_fit: n=1145, ROI=-6.47%, CI=[-12.11%, -0.51%], p=0.034
- prior_game_nearmiss_inverse_under_fit: n=1145, ROI=-1.91%, CI=[-7.45%, 3.17%], p=0.430
- prior_game_nearmiss_inverse_over_oos: n=1022, ROI=-1.91%, CI=[-7.18%, 3.66%], p=0.519
- prior_game_nearmiss_inverse_under_oos: n=1022, ROI=-6.59%, CI=[-12.29%, -0.56%], p=0.032

### hist_player_points
- near_line_offset_-1_over: n=98, ROI=-1.66%, CI=[-14.54%, 10.13%], p=0.803
- near_line_offset_-1_under: n=98, ROI=-13.15%, CI=[-42.88%, 19.36%], p=0.356
- near_line_offset_0_over: n=6870, ROI=-11.68%, CI=[-14.76%, -8.48%], p=0.002
- near_line_offset_0_under: n=6870, ROI=-1.94%, CI=[-4.65%, 1.05%], p=0.176
- near_line_offset_1_over: n=601, ROI=-23.52%, CI=[-42.39%, -4.84%], p=0.016
- near_line_offset_1_under: n=601, ROI=-2.61%, CI=[-6.90%, 1.82%], p=0.238
- outcome_just_miss_yes: n=3983, ROI=-100.00%, CI=[-100.00%, -100.00%], p=0.002
- outcome_just_miss_yes_inverse: n=3983, ROI=72.62%, CI=[70.11%, 75.66%], p=0.002
- outcome_just_hit_yes: n=2215, ROI=115.22%, CI=[110.54%, 119.70%], p=0.002
- outcome_just_hit_yes_inverse: n=2215, ROI=-100.00%, CI=[-100.00%, -100.00%], p=0.002
- just_miss_n: 3983
- just_hit_n: 2215
- just_miss_implied_mean: 0.4301190216529906
- just_hit_implied_mean: 0.47051648818427355
- just_miss_mean_actual: 0.08988199849359779
- just_hit_mean_actual: 1.0636568848758465
- prior_just_miss_over_fit: n=1638, ROI=-8.38%, CI=[-15.58%, -1.02%], p=0.040
- prior_just_miss_over_oos: n=2000, ROI=-10.06%, CI=[-15.49%, -4.89%], p=0.002
- prior_just_miss_under_fit: n=1638, ROI=-4.61%, CI=[-10.03%, 0.85%], p=0.096
- prior_just_miss_under_oos: n=2000, ROI=-3.01%, CI=[-7.66%, 2.31%], p=0.298
- prior_just_hit_over_fit: n=1085, ROI=-14.12%, CI=[-21.48%, -6.65%], p=0.002
- prior_just_hit_over_oos: n=1058, ROI=-11.00%, CI=[-17.38%, -5.22%], p=0.002
- prior_just_hit_under_fit: n=1085, ROI=-3.32%, CI=[-9.73%, 2.85%], p=0.286
- prior_just_hit_under_oos: n=1058, ROI=-0.70%, CI=[-5.68%, 6.00%], p=0.811

### kalshi_f3_totals
- near_line_offset_-1_yes: n=129, ROI=-2.23%, CI=[-12.30%, 9.99%], p=0.671
- near_line_offset_-1_no: n=129, ROI=-9.22%, CI=[-31.50%, 7.10%], p=0.284
- near_line_offset_0_yes: n=129, ROI=6.54%, CI=[-4.90%, 21.93%], p=0.304
- near_line_offset_0_no: n=129, ROI=-16.03%, CI=[-30.55%, -3.78%], p=0.006
- near_line_offset_1_yes: n=129, ROI=-13.26%, CI=[-29.37%, 9.31%], p=0.200
- near_line_offset_1_no: n=129, ROI=-0.78%, CI=[-10.59%, 7.60%], p=0.945
- outcome_just_over_yes: n=116, ROI=62.17%, CI=[54.18%, 74.93%], p=0.002
- outcome_just_over_no_inverse: n=116, ROI=-100.00%, CI=[-100.00%, -100.00%], p=0.002
- outcome_just_under_no: n=114, ROI=80.92%, CI=[66.90%, 95.68%], p=0.002
- outcome_just_under_yes_inverse: n=114, ROI=-100.00%, CI=[-100.00%, -100.00%], p=0.002
- just_over_n: 116
- just_under_n: 114
- just_over_share: 0.10247349823321555
- just_under_share: 0.10070671378091872
- just_over_yes_ask_mean: 0.5997413793103448
- just_under_no_ask_mean: 0.5352631578947368

### kalshi_f3_pts
- near_line_offset_-1_yes: n=117, ROI=6.65%, CI=[-0.07%, 13.77%], p=0.058
- near_line_offset_-1_no: n=117, ROI=-33.79%, CI=[-51.25%, -17.55%], p=0.002
- near_line_offset_0_yes: n=2471, ROI=-7.93%, CI=[-11.46%, -3.38%], p=0.004
- near_line_offset_0_no: n=2471, ROI=-2.91%, CI=[-6.54%, 0.50%], p=0.102
- near_line_offset_1_yes: n=2404, ROI=-24.07%, CI=[-32.09%, -14.53%], p=0.002
- near_line_offset_1_no: n=2392, ROI=-0.51%, CI=[-2.24%, 1.16%], p=0.533
- outcome_just_miss_yes: n=2256, ROI=-100.00%, CI=[-100.00%, -100.00%], p=0.002
- outcome_just_miss_no_inverse: n=2251, ROI=42.30%, CI=[40.86%, 43.80%], p=0.002
- outcome_just_hit_yes: n=1097, ROI=133.67%, CI=[129.30%, 138.86%], p=0.002
- outcome_just_hit_no_inverse: n=1095, ROI=-100.00%, CI=[-100.00%, -100.00%], p=0.002
- just_miss_n_tickers: 2256
- just_hit_n_tickers: 1097
- prior_just_miss_yes_fit: n=1298, ROI=-12.89%, CI=[-22.23%, -1.69%], p=0.032
- prior_just_miss_yes_oos: n=1223, ROI=-11.14%, CI=[-17.91%, -0.14%], p=0.052
- prior_just_miss_no_fit: n=1294, ROI=-1.53%, CI=[-5.76%, 1.96%], p=0.565
- prior_just_miss_no_oos: n=1219, ROI=-1.89%, CI=[-5.81%, 0.58%], p=0.160

### Near-miss occurrence by coach-pull timing (hi vs lo quartile, outcome-defined near-miss |actual-line|==0.5)

| Family / feature | Split | hi share (n) | lo share (n) | Diff (hi-lo) | 95% CI | p |
|---|---|---:|---:|---:|---|---:|
| hist_team_totals_coach_agg_sum | coach_agg_sum_fit | 27.02% (655) | 29.01% (655) | -0.0198 | [-0.0679, 0.0324] | 0.4196 |
| hist_team_totals_coach_agg_sum | coach_agg_sum_oos | 29.35% (293) | 35.05% (485) | -0.0570 | [-0.1261, 0.0107] | 0.1159 |
| hist_team_totals_team_time_sum | team_time_sum_fit | 24.43% (655) | 24.73% (655) | -0.0031 | [-0.0433, 0.0400] | 0.8891 |
| hist_team_totals_team_time_sum | team_time_sum_oos | 31.62% (136) | 33.61% (485) | -0.0199 | [-0.1056, 0.0671] | 0.6314 |
| hist_team_totals_coach_resid_time | coach_resid_time_fit | 28.40% (655) | 25.35% (1842) | 0.0304 | [-0.0093, 0.0718] | 0.1239 |
| hist_team_totals_coach_resid_time | coach_resid_time_oos | 30.47% (804) | 33.52% (904) | -0.0305 | [-0.0694, 0.0105] | 0.1598 |
| hist_player_points_own_coach_agg | own_coach_agg_fit | 78.07% (944) | 76.11% (946) | 0.0196 | [-0.0269, 0.0684] | 0.4016 |
| hist_player_points_own_coach_agg | own_coach_agg_oos | 88.98% (490) | 84.20% (1095) | 0.0478 | [0.0145, 0.0925] | 0.0080 |
| hist_player_points_own_coach_pull_time | own_coach_pull_time_fit | 75.89% (954) | 79.05% (945) | -0.0316 | [-0.0824, 0.0175] | 0.1938 |
| hist_player_points_own_coach_pull_time | own_coach_pull_time_oos | 88.95% (353) | 85.84% (989) | 0.0311 | [-0.0094, 0.0750] | 0.1578 |
| hist_player_points_coach_agg_sum | coach_agg_sum_fit | 77.44% (953) | 78.73% (945) | -0.0129 | [-0.0579, 0.0282] | 0.6054 |
| hist_player_points_coach_agg_sum | coach_agg_sum_oos | 86.75% (581) | 85.00% (1220) | 0.0175 | [-0.0314, 0.0592] | 0.4675 |
| kalshi_f3_totals_home_coach_agg | home_coach_agg_fit | 17.82% (174) | 21.86% (183) | -0.0404 | [-0.0884, 0.0041] | 0.0859 |
| kalshi_f3_totals_home_coach_agg | home_coach_agg_oos | 22.95% (122) | 19.79% (96) | 0.0316 | [-0.0086, 0.0440] | 0.1239 |
| kalshi_f3_totals_away_coach_agg | away_coach_agg_fit | 20.63% (189) | 19.89% (176) | 0.0075 | [-0.0263, 0.0500] | 0.6813 |
| kalshi_f3_totals_away_coach_agg | away_coach_agg_oos | 22.48% (129) | 21.35% (178) | 0.0113 | [-0.0132, 0.0340] | 0.4196 |
| kalshi_f3_totals_coach_agg_sum | coach_agg_sum_fit | 20.88% (182) | 19.66% (178) | 0.0122 | [-0.0272, 0.0440] | 0.5155 |
| kalshi_f3_totals_coach_agg_sum | coach_agg_sum_oos | 22.14% (131) | 19.15% (141) | 0.0299 | [0.0012, 0.0645] | 0.0380 |
| kalshi_f3_pts_own_coach_agg | own_coach_agg_fit | 57.07% (1789) | 59.96% (1868) | -0.0289 | [-0.0626, 0.0151] | 0.1638 |
| kalshi_f3_pts_own_coach_agg | own_coach_agg_oos | 58.05% (1347) | 58.88% (1391) | -0.0082 | [-0.0474, 0.0438] | 0.7453 |
| kalshi_f3_pts_own_coach_pull_time | own_coach_pull_time_fit | 57.52% (1756) | 59.22% (1908) | -0.0171 | [-0.0336, 0.0019] | 0.0739 |
| kalshi_f3_pts_own_coach_pull_time | own_coach_pull_time_oos | 57.35% (1238) | 57.53% (1302) | -0.0018 | [-0.0611, 0.0743] | 0.9870 |
| kalshi_f3_pts_coach_agg_sum | coach_agg_sum_fit | 55.88% (1736) | 59.52% (1796) | -0.0365 | [-0.0714, 0.0227] | 0.2058 |
| kalshi_f3_pts_coach_agg_sum | coach_agg_sum_oos | 57.38% (1457) | 57.92% (1521) | -0.0054 | [-0.0410, 0.0246] | 0.7872 |

Notes: In historical player points many lines are 0.5, so `|actual-line|==0.5` is structurally frequent (~85%); the OOS +4.8pp near-miss-share diff for own_coach_agg is not consistent with fit (+2.0pp, p=0.40) and is not a tradable result.

## 6. Mechanism (descriptive same-game PBP and pregame correlations)

### Same-game / pregame team-level correlations
| Pair | n | Pearson r | p |
|---|---:|---:|---:|
| pulled_p3_vs_actual_total_team_samegame | 8790 | -0.0101 | 0.3414 |
| pulled_p3_vs_en_for_samegame | 8790 | -0.2679 | 0.0000 |
| pulled_p3_vs_en_against_samegame | 8790 | 0.5455 | 0.0000 |
| first_pull_rem_s_vs_en_for_samegame | 3433 | 0.2978 | 0.0000 |
| first_pull_rem_s_vs_en_against_samegame | 3433 | -0.1777 | 0.0000 |
| pulled_p3_vs_actual_gf_samegame | 8790 | -0.3498 | 0.0000 |
| pulled_p3_vs_actual_ga_samegame | 8790 | 0.3363 | 0.0000 |
| coach_pull_rate_vs_pulled_p3_pregame | 8790 | 0.0375 | 0.0004 |
| coach_pull_time_vs_first_pull_rem_s_pregame | 3433 | 0.0212 | 0.2151 |
| coach_agg_vs_pulled_p3_pregame | 8790 | 0.0428 | 0.0001 |
| coach_agg_vs_en_for_pregame | 8790 | -0.0162 | 0.1291 |
| coach_agg_vs_en_against_pregame | 8790 | 0.0239 | 0.0249 |
| team_pull_rate_vs_pulled_p3_pregame | 8790 | 0.0233 | 0.0292 |
| team_pull_time_vs_first_pull_rem_s_pregame | 3433 | 0.0226 | 0.1854 |
| team_pull_time_vs_actual_total_team_pregame | 8790 | -0.0055 | 0.6061 |
| coach_pull_time_vs_actual_total_team_pregame | 8790 | -0.0043 | 0.6901 |
| team_pull_rate_vs_actual_total_team_pregame | 8790 | 0.0265 | 0.0130 |

### Player-level correlations
| Pair | n | Pearson r | p |
|---|---:|---:|---:|
| pulled_p3_vs_y_points_samegame | 158165 | -0.1210 | 0.0000 |
| first_pull_rem_s_vs_y_points_samegame | 61770 | 0.0736 | 0.0000 |
| en_for_vs_y_points_samegame | 158165 | 0.1242 | 0.0000 |
| en_against_vs_y_points_samegame | 158165 | -0.1033 | 0.0000 |
| coach_pull_rate_vs_y_points_pregame | 163241 | -0.0123 | 0.0000 |
| coach_pull_time_vs_y_points_pregame | 163241 | 0.0087 | 0.0004 |
| coach_agg_vs_y_points_pregame | 163241 | -0.0052 | 0.0372 |
| team_pull_rate_vs_y_points_pregame | 163241 | -0.0162 | 0.0000 |
| team_pull_time_vs_y_points_pregame | 163241 | 0.0103 | 0.0000 |

Same-game pull timing is strongly tied to empty-net and score state (e.g., pulled_p3 vs en_against r=0.545, vs GF r=-0.350), but it is a lookahead mechanism. Pregame coach/team priors correlate only weakly with realized pull timing and totals (e.g., coach_agg vs pulled_p3 r=0.043, p=0.0001; team_pull_time vs actual team total r=-0.006, p=0.61).

## 7. Multiple-testing ledger and candidate scrutiny

- Ledger rows: 651; p-value tests: 623; global BH rejects q<0.05: 85; family BH rejects: 84; tradable rows: 420; tradable BH rejects: 57.
- Tradable significant OOS: 1 positive (candidate) and 19 negative. Most significant tradable rows are negative-ROI baselines/rules (vig/fee drag), not edges.
- Family row counts: {'hist_player_points': 126, 'hist_player_points_near_line': 6, 'hist_player_points_near_miss': 18, 'hist_team_totals': 121, 'hist_team_totals_near_miss': 18, 'kalshi_f3_pts': 193, 'kalshi_f3_pts_near_line': 6, 'kalshi_f3_pts_near_miss': 14, 'kalshi_f3_totals': 107, 'kalshi_f3_totals_near_line': 6, 'kalshi_f3_totals_near_miss': 10, 'mechanism_pbp': 26}

**Candidate:** `kalshi_f3_pts coach_agg_diff_all_no_low_oos` (F3 KXNHLPTS NO when own_coach_agg - opp_coach_agg <= fit q25 = -1.1326): OOS n=426, 18 games, 6 dates, hit=79.8%, mean ask=73.6%, ROI after taker fee=+6.25%, p=0.002, global q=0.019, family q=0.022, tradable q=0.021. However: fit ROI is **-5.13%** (n=870, p=0.006); the historical analogous `coach_agg_diff under_low` OOS rule is **-10.63%** (n=838, p=0.002); OOS spans only 6 dates and 18 games; logit incremental Brier gain for coach_agg_diff is only 0.000264 (p_wald_fit=0.48); of 420 tradable tests, 1 positive result at this scale is expected by chance. Classified as unstable/noise, not an edge.

## 8. Frozen evaluator and blind recompute (primary F3 totals variant)

- Variant: `FBQFS1610_F3_TOTALS_COACH_AGG_SUM` (F3 KXNHLTOTAL OOS, logistic incremental `coach_agg_sum`, fit <= 2026-12-12, OOS >= 2026-12-13).
- Rows=829, games=50, dates=7; raw prediction dump deleted after eval; sha256 `fb977538f01a7e9b88c8c0fe6f9156e3537bc385b0d7c168f29dff7c213e7b72` stored in `preds_sha256.json`.
- Frozen evaluator: Brier model=0.1339, Brier market=0.1309, Brier skill vs market=-0.0224, logloss=0.4216, ECE=0.0417, ROI post-fee (all rows)= -15.65%.
- Blind recompute result: **REPRO_OK_NO_EDGE**, reproduction_ok=True, promotion_edge=FAIL, split=CLEAN.

## 9. Maker adverse-selection guardrail

- Simulator `fbq732_work/maker_fill_simulator.py` run on `fbq404_work/shadow_sim.parquet`: total 9989 rows, NHL 564 rows (all KXNHLPTS), overlap with target KXNHLTOTAL panel = 0.
- **maker_claim_allowed = False**. No maker ROI/EDGE claim is made; KXNHLTOTAL has zero shadow_sim rows. KXNHLPTS fill diagnostic: fill_rate=17.20%, y_fill=35.05%, adverse_vs_all=-14.95%.

## 10. Artifacts and reproduction

- Report MD: `FBQ-FS-20261229-1610-0103_empty_net_and_goalie_pull_timing.md`; JSON: `FBQ-FS-20261229-1610-0103_empty_net_and_goalie_pull_timing.json`
- Ledger CSV: `FBQ-FS-20261229-1610-0103_multiple_testing_ledger.csv`; variant summary: `FBQ-FS-20261229-1610-0103_variant_summary.csv`
- Compute: `python3 research/freebuff_runs/fbq_fs_20261229_1610_0103_compute.py`
- Maker check: `python3 research/freebuff_runs/fbq_fs_20261229_1610_0103_maker_check.py`
- Primary frozen eval: `python3 research/freebuff_runs/frozen_evaluator.py eval ...`; blind: `python3 research/freebuff_runs/blind_recompute.py ...`; outputs in `fbq_fs_20261229_1610_0103_work/evals/`.
- Intermediate raw prediction CSV deleted per disk hygiene; inputs retained only in work/inputs; no shared input files deleted.

## 11. Limitations

- The Kalshi F3 panel has only 17 dates (fit 10 dates, OOS 7 dates), so cluster bootstrap p-values are coarse and multiple-testing significance is fragile.
- Historical player-points panel ends 2026-10-20; Kalshi F3 player-points OOS uses Dec 2026 only.
- Same-game pull variables are descriptive lookahead; only pregame coach/team priors are used for trading tests.
- No edge was found that survives fit/OOS consistency, historical analogs, calibration checks and the multiple-testing ledger.
