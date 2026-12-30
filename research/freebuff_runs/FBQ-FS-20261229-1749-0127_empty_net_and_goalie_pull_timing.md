# FBQ-FS-20261229-1749-0127: NHL empty-net / goalie-pull timing, near-miss lines and inverse side

**Research verdict: NO EDGE (not deployable).** Research-only study; no bets, no trading APIs, no live-model edits, no SQLite opened.

- Data cutoff: **<= 2026-12-26** (all inputs asserted). Historical fit <= 2025-06-30, historical OOS >= 2025-10-01; Kalshi F3 fit <= 2026-12-12, OOS >= 2026-12-13.
- Mechanical compute rule verdict: **CANDIDATE (requires forward test)** (2 rules pass the mechanical positive-OOS BH gate; see candidate scrutiny below; the research verdict is NO EDGE because they fail fit consistency and robustness).
- Every tested variant is counted in the ledger (891 rows, 863 p-value tests).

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
| hist_player_points (line 0.5) | over | n=3605, ROI=-13.46%, CI=[-17.40%, -9.54%], p=0.002 |
| hist_player_points (line 0.5) | under | n=3605, ROI=-1.19%, CI=[-4.83%, 3.02%], p=0.629 |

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
| hist_team_totals | coach_en_sum | 2620 / 1894 | -0.0242 | 0.5361 | -0.000117 | 0.2338 |
| hist_team_totals | coach_rate_diff | 2620 / 1894 | 0.0092 | 0.8147 | 0.000061 | 0.2118 |
| hist_team_totals | coach_time_diff | 2620 / 1894 | -0.0222 | 0.5710 | -0.000048 | 0.6334 |
| hist_team_totals | coach_down2_sum | 2620 / 1894 | 0.0282 | 0.4726 | -0.000080 | 0.5574 |
| hist_player_points | own_coach_agg | 3765 / 3807 | -0.0194 | 0.5769 | 0.000123 | 0.0659 |
| hist_player_points | opp_coach_agg | 3765 / 3807 | 0.0034 | 0.9223 | 0.000017 | 0.2018 |
| hist_player_points | coach_agg_sum | 3765 / 3807 | -0.0110 | 0.7500 | 0.000009 | 0.7872 |
| hist_player_points | coach_agg_diff | 3765 / 3807 | -0.0161 | 0.6427 | 0.000129 | 0.0240 |
| hist_player_points | own_coach_pull_time | 3765 / 3807 | -0.0491 | 0.1591 | 0.000134 | 0.4236 |
| hist_player_points | own_team_pull_time | 3765 / 3807 | -0.0729 | 0.0365 | 0.000126 | 0.6434 |
| hist_player_points | pull_secs | 3730 / 3807 | -0.0323 | 0.3638 | 0.000074 | 0.1958 |
| hist_player_points | coach_time_sum | 3765 / 3807 | -0.0117 | 0.7354 | -0.000007 | 0.8052 |
| hist_player_points | coach_rate_sum | 3765 / 3807 | -0.0642 | 0.0637 | -0.000261 | 0.3097 |
| hist_player_points | coach_rate_diff | 3765 / 3807 | 0.0272 | 0.4331 | -0.000196 | 0.1039 |
| hist_player_points | own_coach_en_sum | 3765 / 3807 | -0.0115 | 0.7402 | 0.000043 | 0.3536 |
| hist_player_points | opp_coach_en_sum | 3765 / 3807 | -0.0272 | 0.4328 | -0.000038 | 0.7093 |
| kalshi_f3_totals | home_coach_agg | 694 / 438 | 0.2867 | 0.0039 | -0.007312 | 0.0699 |
| kalshi_f3_totals | away_coach_agg | 694 / 438 | -0.2584 | 0.0090 | -0.002321 | 0.3137 |
| kalshi_f3_totals | coach_agg_sum | 694 / 438 | 0.0402 | 0.6802 | -0.000732 | 0.0559 |
| kalshi_f3_totals | coach_agg_diff | 694 / 438 | 0.3786 | 0.0002 | -0.008356 | 0.1499 |
| kalshi_f3_totals | coach_time_sum | 694 / 438 | -0.2761 | 0.0058 | -0.007370 | 0.1698 |
| kalshi_f3_totals | team_time_sum | 694 / 438 | -0.3084 | 0.0021 | -0.007389 | 0.0759 |
| kalshi_f3_totals | coach_rate_sum | 694 / 438 | 0.1754 | 0.0743 | -0.005281 | 0.0020 |
| kalshi_f3_totals | coach_rate_diff | 694 / 438 | 0.4728 | 0.0000 | -0.009033 | 0.3117 |
| kalshi_f3_totals | coach_en_sum | 694 / 438 | -0.2231 | 0.0251 | 0.000522 | 0.6973 |
| kalshi_f3_totals | team_pull_rate_sum | 694 / 438 | 0.1485 | 0.1290 | -0.002357 | 0.0220 |
| kalshi_f3_totals | coach_down2_sum | 694 / 438 | 0.1700 | 0.0851 | -0.003909 | 0.0460 |
| kalshi_f3_pts | own_coach_agg | 3484 / 2364 | 0.0908 | 0.0331 | 0.000187 | 0.4356 |
| kalshi_f3_pts | opp_coach_agg | 3484 / 2364 | 0.0428 | 0.3121 | -0.000442 | 0.0240 |
| kalshi_f3_pts | coach_agg_sum | 3484 / 2364 | 0.0974 | 0.0221 | -0.000666 | 0.1019 |
| kalshi_f3_pts | coach_agg_diff | 3484 / 2364 | 0.0299 | 0.4800 | 0.000264 | 0.0160 |
| kalshi_f3_pts | own_coach_pull_time | 3484 / 2364 | 0.0568 | 0.1811 | 0.000341 | 0.3856 |
| kalshi_f3_pts | own_team_pull_time | 3484 / 2364 | 0.1151 | 0.0064 | 0.000418 | 0.5075 |
| kalshi_f3_pts | own_coach_pull_rate | 3484 / 2364 | 0.0574 | 0.1745 | -0.000082 | 0.7333 |
| kalshi_f3_pts | own_team_pull_rate | 3484 / 2364 | -0.0246 | 0.5627 | -0.000029 | 0.7832 |
| kalshi_f3_pts | opp_team_pull_time | 3484 / 2364 | -0.2091 | 0.0000 | -0.001893 | 0.0200 |
| kalshi_f3_pts | team_time_sum | 3484 / 2364 | -0.0727 | 0.0881 | -0.000765 | 0.1279 |
| kalshi_f3_pts | opp_coach_pull_rate | 3484 / 2364 | 0.1387 | 0.0009 | -0.002465 | 0.0020 |
| kalshi_f3_pts | coach_rate_diff | 3484 / 2364 | -0.0660 | 0.1194 | -0.000794 | 0.0040 |
| kalshi_f3_pts | coach_down2_sum | 3484 / 2364 | 0.1260 | 0.0025 | -0.001510 | 0.0400 |
| kalshi_f3_pts | coach_time_diff | 3484 / 2364 | 0.1578 | 0.0002 | -0.000664 | 0.2278 |

- Historical player-points combined logit (own/opp coach agg + own pull time + usage controls): delta Brier OOS = -0.001247 (boot p=0.0120); coach 2-df Wald p=0.9058.

### 4.3 Positive OOS rules (top 30 by p; complete ledger in CSV)
| Family | Variant | Metric | n | Value | p | q BH | q BH family | q BH tradable | Tradable |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| kalshi_f3_pts | coach_agg_diff_all_no_low_oos | roi_taker_fee | 426 | 0.0625 | 0.0020 | 0.0198 | 0.0159 | 0.0214 | True |
| kalshi_f3_pts | opp_coach_pull_rate_line05_no_high_oos | roi_taker_fee | 227 | 0.1449 | 0.0020 | 0.0198 | 0.0159 | 0.0214 | True |
| kalshi_f3_pts | f3_pts_logit_inc_coach_agg_diff_delta_brier_oos | delta_brier_oos_improvement | 2364 | 0.0003 | 0.0160 | 0.0926 | 0.0805 | 0.0895 | True |
| hist_player_points | player_points_logit_inc_coach_agg_diff_delta_brier_oos | delta_brier_oos_improvement | 3807 | 0.0001 | 0.0240 | 0.1224 | 0.1100 | 0.1175 | True |
| kalshi_f3_totals | coach_down2_sum_no_high_oos | roi_taker_fee | 86 | 0.2142 | 0.0260 | 0.1274 | 0.1385 | 0.1232 | True |
| kalshi_f3_totals | coach_rate_sum_no_high_oos | roi_taker_fee | 112 | 0.1970 | 0.0260 | 0.1274 | 0.1385 | 0.1232 | True |
| kalshi_f3_pts | coach_down2_sum_line05_no_high_oos | roi_taker_fee | 192 | 0.1489 | 0.0340 | 0.1527 | 0.1369 | 0.1479 | True |
| kalshi_f3_pts | opp_coach_pull_rate_line05_yes_low_oos | roi_taker_fee | 309 | 0.0624 | 0.0420 | 0.1749 | 0.1593 | 0.1690 | True |
| hist_player_points | player_points_logit_inc_own_coach_agg_delta_brier_oos | delta_brier_oos_improvement | 3807 | 0.0001 | 0.0659 | 0.2421 | 0.2150 | 0.2322 | True |
| hist_player_points | opp_coach_en_sum_under_low_oos | roi | 99 | 0.1812 | 0.0679 | 0.2443 | 0.2150 | 0.2322 | True |
| kalshi_f3_totals | home_coach_agg_no_high_oos | roi_taker_fee | 122 | 0.1282 | 0.0759 | 0.2600 | 0.2597 | 0.2480 | True |
| kalshi_f3_pts | coach_agg_diff_line05_no_low_oos | roi_taker_fee | 175 | 0.0787 | 0.0839 | 0.2807 | 0.2714 | 0.2682 | True |
| hist_player_points | coach_agg_diff_under_high_oos | roi | 779 | 0.0714 | 0.1079 | 0.3277 | 0.2926 | 0.3080 | True |
| kalshi_f3_pts | own_team_pull_time_all_no_low_oos | roi_taker_fee | 624 | 0.0463 | 0.1099 | 0.3293 | 0.3199 | 0.3092 | True |
| kalshi_f3_totals | coach_rate_diff_no_high_oos | roi_taker_fee | 79 | 0.1751 | 0.1898 | 0.4255 | 0.3796 | 0.4134 | True |
| hist_player_points | player_points_logit_inc_pull_secs_delta_brier_oos | delta_brier_oos_improvement | 3807 | 0.0001 | 0.1958 | 0.4366 | 0.4075 | 0.4223 | True |
| hist_player_points | player_points_logit_inc_opp_coach_agg_delta_brier_oos | delta_brier_oos_improvement | 3807 | 0.0000 | 0.2018 | 0.4398 | 0.4152 | 0.4223 | True |
| hist_team_totals | team_totals_logit_inc_coach_rate_diff_delta_brier_oos | delta_brier_oos_improvement | 1894 | 0.0001 | 0.2118 | 0.4502 | 0.6142 | 0.4324 | True |
| kalshi_f3_pts | own_coach_pull_time_all_no_low_oos | roi_taker_fee | 649 | 0.0416 | 0.2358 | 0.4787 | 0.4826 | 0.4652 | True |
| hist_player_points | opp_coach_agg_under_low_oos | roi | 1077 | 0.0435 | 0.2438 | 0.4881 | 0.4795 | 0.4746 | True |
| kalshi_f3_totals | coach_rate_diff_yes_low_oos | roi_taker_fee | 99 | 0.1714 | 0.2657 | 0.5153 | 0.4656 | 0.5040 | True |
| kalshi_f3_totals | home_coach_agg_yes_low_oos | roi_taker_fee | 87 | 0.1952 | 0.2757 | 0.5276 | 0.4744 | 0.5147 | True |
| hist_player_points | coach_agg_sum_under_high_oos | roi | 581 | 0.0519 | 0.2837 | 0.5334 | 0.5236 | 0.5230 | True |
| kalshi_f3_pts | opp_coach_agg_line05_no_high_oos | roi_taker_fee | 266 | 0.0567 | 0.2957 | 0.5465 | 0.5454 | 0.5334 | True |
| hist_player_points | player_points_logit_inc_own_coach_en_sum_delta_brier_oos | delta_brier_oos_improvement | 3807 | 0.0000 | 0.3536 | 0.6080 | 0.5972 | 0.5941 | True |
| kalshi_f3_totals | team_time_sum_yes_high_oos | roi_taker_fee | 110 | 0.1060 | 0.3616 | 0.6132 | 0.5564 | 0.5990 | True |
| kalshi_f3_totals | team_pull_rate_sum_no_high_oos | roi_taker_fee | 112 | 0.0996 | 0.3616 | 0.6132 | 0.5564 | 0.5990 | True |
| kalshi_f3_pts | own_coach_pull_time_line05_no_low_oos | roi_taker_fee | 278 | 0.0368 | 0.3676 | 0.6173 | 0.6091 | 0.6005 | True |
| kalshi_f3_pts | team_time_sum_line05_no_low_oos | roi_taker_fee | 306 | 0.0558 | 0.3796 | 0.6228 | 0.6216 | 0.6116 | True |
| kalshi_f3_pts | f3_pts_logit_inc_own_coach_pull_time_delta_brier_oos | delta_brier_oos_improvement | 2364 | 0.0003 | 0.3856 | 0.6279 | 0.6236 | 0.6161 | True |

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
- outcome_just_over: n=671, ROI=91.70%, CI=[90.70%, 92.68%], p=0.002
- outcome_just_over_inverse: n=671, ROI=-100.00%, CI=[-100.00%, -100.00%], p=0.002
- outcome_just_under: n=637, ROI=95.74%, CI=[94.82%, 96.59%], p=0.002
- outcome_just_under_inverse: n=637, ROI=-100.00%, CI=[-100.00%, -100.00%], p=0.002
- near_coinflip_over_fit: n=920, ROI=-8.23%, CI=[-14.37%, -2.01%], p=0.012
- near_coinflip_over_oos: n=671, ROI=-5.27%, CI=[-12.60%, 1.83%], p=0.150
- near_coinflip_inverse_under_fit: n=920, ROI=-0.98%, CI=[-7.02%, 4.84%], p=0.741
- near_coinflip_inverse_under_oos: n=671, ROI=-3.79%, CI=[-10.74%, 3.05%], p=0.302
- prior_game_nearmiss_inverse_over_fit: n=1145, ROI=-6.47%, CI=[-12.32%, -0.81%], p=0.016
- prior_game_nearmiss_inverse_under_fit: n=1145, ROI=-1.91%, CI=[-7.18%, 3.89%], p=0.571
- prior_game_nearmiss_inverse_over_oos: n=1022, ROI=-1.91%, CI=[-7.52%, 3.65%], p=0.513
- prior_game_nearmiss_inverse_under_oos: n=1022, ROI=-6.59%, CI=[-12.21%, -1.08%], p=0.024

### hist_player_points
- near_line_offset_-1_over: n=98, ROI=-1.66%, CI=[-14.54%, 10.13%], p=0.803
- near_line_offset_-1_under: n=98, ROI=-13.15%, CI=[-42.88%, 19.36%], p=0.356
- near_line_offset_0_over: n=6870, ROI=-11.68%, CI=[-14.76%, -8.48%], p=0.002
- near_line_offset_0_under: n=6870, ROI=-1.94%, CI=[-4.65%, 1.05%], p=0.176
- near_line_offset_1_over: n=601, ROI=-23.52%, CI=[-42.39%, -4.84%], p=0.016
- near_line_offset_1_under: n=601, ROI=-2.61%, CI=[-6.90%, 1.82%], p=0.238
- outcome_just_miss_yes: n=3983, ROI=-100.00%, CI=[-100.00%, -100.00%], p=0.002
- outcome_just_miss_yes_inverse: n=3983, ROI=72.62%, CI=[69.83%, 75.81%], p=0.002
- outcome_just_hit_yes: n=2215, ROI=115.22%, CI=[110.70%, 119.72%], p=0.002
- outcome_just_hit_yes_inverse: n=2215, ROI=-100.00%, CI=[-100.00%, -100.00%], p=0.002
- just_miss_n: 3983
- just_hit_n: 2215
- just_miss_implied_mean: 0.4301190216529906
- just_hit_implied_mean: 0.47051648818427355
- just_miss_mean_actual: 0.08988199849359779
- just_hit_mean_actual: 1.0636568848758465
- prior_just_miss_over_fit: n=1638, ROI=-8.38%, CI=[-15.22%, -0.74%], p=0.036
- prior_just_miss_over_oos: n=2000, ROI=-10.06%, CI=[-16.35%, -4.57%], p=0.002
- prior_just_miss_under_fit: n=1638, ROI=-4.61%, CI=[-10.13%, 0.68%], p=0.094
- prior_just_miss_under_oos: n=2000, ROI=-3.01%, CI=[-7.28%, 2.02%], p=0.248
- prior_just_hit_over_fit: n=1085, ROI=-14.12%, CI=[-21.50%, -6.14%], p=0.002
- prior_just_hit_over_oos: n=1058, ROI=-11.00%, CI=[-17.40%, -5.36%], p=0.002
- prior_just_hit_under_fit: n=1085, ROI=-3.32%, CI=[-9.32%, 2.85%], p=0.304
- prior_just_hit_under_oos: n=1058, ROI=-0.70%, CI=[-6.15%, 5.97%], p=0.809

### kalshi_f3_totals
- near_line_offset_-1_yes: n=129, ROI=-2.23%, CI=[-12.30%, 9.99%], p=0.671
- near_line_offset_-1_no: n=129, ROI=-9.22%, CI=[-31.50%, 7.10%], p=0.284
- near_line_offset_0_yes: n=129, ROI=6.54%, CI=[-4.90%, 21.93%], p=0.304
- near_line_offset_0_no: n=129, ROI=-16.03%, CI=[-30.55%, -3.78%], p=0.006
- near_line_offset_1_yes: n=129, ROI=-13.26%, CI=[-29.37%, 9.31%], p=0.200
- near_line_offset_1_no: n=129, ROI=-0.78%, CI=[-10.59%, 7.60%], p=0.945
- outcome_just_over_yes: n=116, ROI=62.17%, CI=[53.94%, 74.17%], p=0.002
- outcome_just_over_no_inverse: n=116, ROI=-100.00%, CI=[-100.00%, -100.00%], p=0.002
- outcome_just_under_no: n=114, ROI=80.92%, CI=[68.04%, 94.36%], p=0.002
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
- outcome_just_miss_no_inverse: n=2251, ROI=42.30%, CI=[40.79%, 43.67%], p=0.002
- outcome_just_hit_yes: n=1097, ROI=133.67%, CI=[129.14%, 138.92%], p=0.002
- outcome_just_hit_no_inverse: n=1095, ROI=-100.00%, CI=[-100.00%, -100.00%], p=0.002
- just_miss_n_tickers: 2256
- just_hit_n_tickers: 1097
- prior_just_miss_yes_fit: n=1298, ROI=-12.89%, CI=[-21.81%, -1.46%], p=0.034
- prior_just_miss_yes_oos: n=1223, ROI=-11.14%, CI=[-17.46%, -0.73%], p=0.042
- prior_just_miss_no_fit: n=1294, ROI=-1.53%, CI=[-6.08%, 2.03%], p=0.539
- prior_just_miss_no_oos: n=1219, ROI=-1.89%, CI=[-5.91%, 0.41%], p=0.164

### Near-miss occurrence by coach-pull timing (hi vs lo quartile, outcome-defined near-miss |actual-line|==0.5)

| Family / feature | Split | hi share (n) | lo share (n) | Diff (hi-lo) | 95% CI | p |
|---|---|---:|---:|---:|---|---:|---|
| hist_team_totals_coach_agg_sum | coach_agg_sum_fit | 27.02% (655) | 29.01% (655) | -0.0198 | [-0.0700, 0.0299] | 0.3836 |
| hist_team_totals_coach_agg_sum | coach_agg_sum_oos | 29.35% (293) | 35.05% (485) | -0.0570 | [-0.1306, 0.0180] | 0.1319 |
| hist_team_totals_team_time_sum | team_time_sum_fit | 24.43% (655) | 24.73% (655) | -0.0031 | [-0.0441, 0.0360] | 0.8831 |
| hist_team_totals_team_time_sum | team_time_sum_oos | 31.62% (136) | 33.61% (485) | -0.0199 | [-0.1022, 0.0630] | 0.6274 |
| hist_team_totals_coach_resid_time | coach_resid_time_fit | 28.40% (655) | 25.35% (1842) | 0.0304 | [-0.0079, 0.0671] | 0.1199 |
| hist_team_totals_coach_resid_time | coach_resid_time_oos | 30.47% (804) | 33.52% (904) | -0.0305 | [-0.0693, 0.0102] | 0.1259 |
| hist_player_points_own_coach_agg | own_coach_agg_fit | 78.07% (944) | 76.11% (946) | 0.0196 | [-0.0259, 0.0665] | 0.4116 |
| hist_player_points_own_coach_agg | own_coach_agg_oos | 88.98% (490) | 84.20% (1095) | 0.0478 | [0.0127, 0.0884] | 0.0140 |
| hist_player_points_own_coach_pull_time | own_coach_pull_time_fit | 75.89% (954) | 79.05% (945) | -0.0316 | [-0.0813, 0.0159] | 0.2318 |
| hist_player_points_own_coach_pull_time | own_coach_pull_time_oos | 88.95% (353) | 85.84% (989) | 0.0311 | [-0.0156, 0.0735] | 0.1878 |
| hist_player_points_coach_agg_sum | coach_agg_sum_fit | 77.44% (953) | 78.73% (945) | -0.0129 | [-0.0544, 0.0333] | 0.5914 |
| hist_player_points_coach_agg_sum | coach_agg_sum_oos | 86.75% (581) | 85.00% (1220) | 0.0175 | [-0.0324, 0.0650] | 0.4675 |
| kalshi_f3_totals_home_coach_agg | home_coach_agg_fit | 17.82% (174) | 21.86% (183) | -0.0404 | [-0.0885, 0.0040] | 0.0719 |
| kalshi_f3_totals_home_coach_agg | home_coach_agg_oos | 22.95% (122) | 19.79% (96) | 0.0316 | [-0.0040, 0.0444] | 0.0920 |
| kalshi_f3_totals_away_coach_agg | away_coach_agg_fit | 20.63% (189) | 19.89% (176) | 0.0075 | [-0.0283, 0.0509] | 0.7113 |
| kalshi_f3_totals_away_coach_agg | away_coach_agg_oos | 22.48% (129) | 21.35% (178) | 0.0113 | [-0.0132, 0.0340] | 0.4316 |
| kalshi_f3_totals_coach_agg_sum | coach_agg_sum_fit | 20.88% (182) | 19.66% (178) | 0.0122 | [-0.0262, 0.0430] | 0.5495 |
| kalshi_f3_totals_coach_agg_sum | coach_agg_sum_oos | 22.14% (131) | 19.15% (141) | 0.0299 | [0.0003, 0.0671] | 0.0519 |
| kalshi_f3_pts_own_coach_agg | own_coach_agg_fit | 57.07% (1789) | 59.96% (1868) | -0.0289 | [-0.0620, 0.0133] | 0.1698 |
| kalshi_f3_pts_own_coach_agg | own_coach_agg_oos | 58.05% (1347) | 58.88% (1391) | -0.0082 | [-0.0464, 0.0413] | 0.7692 |
| kalshi_f3_pts_own_coach_pull_time | own_coach_pull_time_fit | 57.52% (1756) | 59.22% (1908) | -0.0171 | [-0.0349, 0.0015] | 0.0779 |
| kalshi_f3_pts_own_coach_pull_time | own_coach_pull_time_oos | 57.35% (1238) | 57.53% (1302) | -0.0018 | [-0.0675, 0.0654] | 0.9650 |
| kalshi_f3_pts_coach_agg_sum | coach_agg_sum_fit | 55.88% (1736) | 59.52% (1796) | -0.0365 | [-0.0735, 0.0251] | 0.2158 |
| kalshi_f3_pts_coach_agg_sum | coach_agg_sum_oos | 57.38% (1457) | 57.92% (1521) | -0.0054 | [-0.0423, 0.0240] | 0.6533 |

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

Same-game pull timing is tied to empty-net and score state (lookahead mechanism). Pregame coach/team priors correlate only weakly with realized pull timing and totals.

## 7. Multiple-testing ledger and candidate scrutiny

- Ledger rows: 891; p-value tests: 863; global BH rejects q<0.05: 116; family BH rejects: 115; tradable rows: 588; tradable BH rejects: 79.
- Tradable significant OOS: 2 positive and 30 negative.
- Family row counts: {'hist_player_points': 182, 'hist_player_points_near_line': 6, 'hist_player_points_near_miss': 18, 'hist_team_totals': 177, 'hist_team_totals_near_miss': 18, 'kalshi_f3_pts': 265, 'kalshi_f3_pts_near_line': 6, 'kalshi_f3_pts_near_miss': 14, 'kalshi_f3_totals': 163, 'kalshi_f3_totals_near_line': 6, 'kalshi_f3_totals_near_miss': 10, 'mechanism_pbp': 26}

**Candidate:** `coach_agg_diff_all_no_low_oos`: OOS n=426, ROI after taker fee=6.25%, p=0.0020, global q=0.0198, family q=0.0159, tradable q=0.0214; fit ROI=-5.13% (p=0.0080); OOS games/dates=18/6; logit incremental={"delta_brier_oos": -4.104373336860645e-05, "p": 0.1618381618381618, "notes": "Wald p_fit=0.8814; coef_z=-0.005846; delta_logloss_oos=-0.00008"}. Classified unstable/noise: fit-period ROI is negative (-5.13%); historical analog OOS is negative (-10.63%); OOS logit incremental Brier gain is non-positive (-0.000041); only 6 OOS dates / 18 games; one of 2 positive OOS BH rejections among 281 tradable OOS tests.

**Candidate:** `opp_coach_pull_rate_line05_no_high_oos`: OOS n=227, ROI after taker fee=14.49%, p=0.0020, global q=0.0198, family q=0.0159, tradable q=0.0214; fit ROI=-17.84% (p=0.0020); OOS games/dates=20/7; logit incremental={"delta_brier_oos": -0.0024649002278898, "p": 0.0019980019980019, "notes": "Wald p_fit=0.000912; coef_z=0.1387; delta_logloss_oos=-0.00601"}. Classified unstable/noise: fit-period ROI is negative (-17.84%); OOS logit incremental Brier gain is non-positive (-0.002465); only 7 OOS dates / 20 games; one of 2 positive OOS BH rejections among 281 tradable OOS tests.

## 8. Frozen evaluator and blind recompute (primary F3 totals variant)

- Variant: `FBQFS1749_F3_TOTALS_COACH_RATE_SUM` (F3 KXNHLTOTAL OOS, logistic incremental `coach_rate_sum`, fit <= 2026-12-12, OOS >= 2026-12-13).
- Rows=829, games=50, dates=7; raw prediction dump deleted after eval; sha256 `10ffcdef4b588531c1299ecb03fdfe5418e6bec3ab1fe9b5be1a537189bf9363` stored in `preds_sha256.json`.
- Frozen evaluator: Brier model=0.1387, Brier market=0.1309, Brier skill vs market=-0.0591, logloss=0.4331, ECE=0.0376, ROI post-fee (all rows)= -15.65%.
- Blind recompute result: **REPRO_OK_NO_EDGE**, reproduction_ok=True, promotion_edge=FAIL, split=CLEAN.

## 9. Maker adverse-selection guardrail

- Simulator `fbq732_work/maker_fill_simulator.py` run on `fbq404_work/shadow_sim.parquet`: total 9989 rows, NHL 564 rows (all KXNHLPTS), overlap with target KXNHLTOTAL panel = 0.
- **maker_claim_allowed = False**. No maker ROI/EDGE claim is made; KXNHLTOTAL has zero shadow_sim rows. KXNHLPTS fill diagnostic: fill_rate=17.20%, y_fill=35.05%, adverse_vs_all=-14.95%.

## 10. Artifacts and reproduction

- Report MD: `FBQ-FS-20261229-1749-0127_empty_net_and_goalie_pull_timing.md`; JSON: `FBQ-FS-20261229-1749-0127_empty_net_and_goalie_pull_timing.json`
- Ledger CSV: `FBQ-FS-20261229-1749-0127_multiple_testing_ledger.csv`; variant summary: `FBQ-FS-20261229-1749-0127_variant_summary.csv`
- Compute: `python3 research/freebuff_runs/fbq_fs_20261229_1749_0127_compute.py`
- Maker check: `python3 research/freebuff_runs/fbq_fs_20261229_1749_0127_maker_check.py`
- Primary frozen eval output: `fbq_fs_20261229_1749_0127_work/evals/eval_f3_primary.json`; blind: `fbq_fs_20261229_1749_0127_work/evals/blind_result.json`.
- Intermediate raw prediction CSV deleted per disk hygiene; inputs retained only in work/inputs; no shared input files deleted.

## 11. Limitations

- The Kalshi F3 panel has only 17 dates (fit 10 dates, OOS 7 dates), so cluster bootstrap p-values are coarse and multiple-testing significance is fragile.
- Historical player-points panel ends 2026-10-20; Kalshi F3 player-points OOS uses Dec 2026 only.
- Same-game pull variables are descriptive lookahead; only pregame coach/team priors are used for trading tests.
- No edge was found that survives fit/OOS consistency, historical analogs, calibration checks and the multiple-testing ledger.
