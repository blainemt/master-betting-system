# Original local-data findings

All reported values are computed by own_research.py. Predictors use strictly earlier observations; fitted parameters use the stated training partition. CIs are normal 95% intervals clustered by game (NFL by season-week where applicable), descriptive rather than causal. Hyperparameters are fixed before evaluation. Negative delta MAE means improvement. No sportsbook odds, actual lines, or profitability claims. See own_results.json and own_reliability.csv for machine-readable results.


## 1. NHL back-to-back effects

Skater baseline: prior-season/earlier-position SOG rate shrunk with 150 minutes, multiplied by prior L5 TOI; at least 10 same-season appearances. Team baseline: prior same-season mean SOG, at least 10 games. Goalie baseline: starter’s prior same-season mean saves, at least 10 starts; includes pulled/short starts. Team-rest flags, not individual days off. CIs cluster skaters by game.

Skater evaluation n=77846, MAE=1.0370.

| split | group | n | mean residual | CI low | CI high |
| --- | --- | --- | --- | --- | --- |
| rest | B2B | 12683 | -0.0626 | -0.0867 | -0.0385 |
| rest | rested | 65163 | -0.0221 | -0.0330 | -0.0112 |
| opp_rest | B2B | 12602 | 0.0059 | -0.0199 | 0.0316 |
| opp_rest | rested | 65244 | -0.0354 | -0.0461 | -0.0246 |

Team SOG:

| split | group | n | mean residual | CI low | CI high |
| --- | --- | --- | --- | --- | --- |
| rest | B2B | 751 | -1.0694 | -1.4886 | -0.6503 |
| rest | rested | 3860 | -0.2152 | -0.4038 | -0.0266 |
| opp_rest | B2B | 743 | 0.2873 | -0.1593 | 0.7340 |
| opp_rest | rested | 3868 | -0.4776 | -0.6641 | -0.2910 |

Starting goalie saves:

| split | group | n | mean residual | CI low | CI high |
| --- | --- | --- | --- | --- | --- |
| rest | B2B | 532 | 0.5134 | -0.0596 | 1.0864 |
| rest | rested | 3148 | -0.6835 | -0.9160 | -0.4509 |
| opp_rest | B2B | 595 | -1.0211 | -1.5708 | -0.4714 |
| opp_rest | rested | 3085 | -0.4119 | -0.6465 | -0.1774 |

B2B goalie change: 805/868 = 92.7419%.

Conclusion/confidence: moderate for descriptive rest associations; low for causal fatigue. Model: retain team and opponent rest flags for validation; starter identity is required for goalie projections. Do not apply raw subgroup residuals as causal corrections.


## 2. NHL count distribution and threshold calibration

Train 2024 season n=38970; holdout later seasons n=38876. NB2 variance=mu+alpha*mu²; maximum-likelihood alpha=0.071506; training Pearson squared residual/mean=1.1040. Dispersion is fitted only on train; mean stays fixed.

| SOG >= | method | n | Brier | log loss |
| --- | --- | --- | --- | --- |
| 2 | Poisson | 38876 | 0.2126 | 0.6146 |
| 2 | NB | 38876 | 0.2121 | 0.6135 |
| 2 | L10 empirical | 38876 | 0.2290 | 0.7630 |
| 3 | Poisson | 38876 | 0.1505 | 0.4661 |
| 3 | NB | 38876 | 0.1503 | 0.4653 |
| 3 | L10 empirical | 38876 | 0.1623 | 0.7028 |

Reliability by equal-count decile (ties split deterministically; L10 probabilities clipped only for scoring):

| threshold | method | decile | n | pred | observed |
| --- | --- | --- | --- | --- | --- |
| 2 | Poisson | 1 | 3888 | 0.1412 | 0.1700 |
| 2 | Poisson | 2 | 3888 | 0.2229 | 0.2389 |
| 2 | Poisson | 3 | 3887 | 0.2823 | 0.2820 |
| 2 | Poisson | 4 | 3888 | 0.3360 | 0.3284 |
| 2 | Poisson | 5 | 3887 | 0.3935 | 0.3836 |
| 2 | Poisson | 6 | 3888 | 0.4574 | 0.4329 |
| 2 | Poisson | 7 | 3887 | 0.5281 | 0.4983 |
| 2 | Poisson | 8 | 3888 | 0.6071 | 0.5874 |
| 2 | Poisson | 9 | 3887 | 0.6869 | 0.6488 |
| 2 | Poisson | 10 | 3888 | 0.8071 | 0.7721 |
| 2 | NB | 1 | 3888 | 0.1435 | 0.1700 |
| 2 | NB | 2 | 3888 | 0.2240 | 0.2389 |
| 2 | NB | 3 | 3887 | 0.2815 | 0.2820 |
| 2 | NB | 4 | 3888 | 0.3329 | 0.3284 |
| 2 | NB | 5 | 3887 | 0.3876 | 0.3836 |
| 2 | NB | 6 | 3888 | 0.4479 | 0.4329 |
| 2 | NB | 7 | 3887 | 0.5142 | 0.4983 |
| 2 | NB | 8 | 3888 | 0.5881 | 0.5874 |
| 2 | NB | 9 | 3887 | 0.6629 | 0.6488 |
| 2 | NB | 10 | 3888 | 0.7777 | 0.7721 |
| 2 | L10 empirical | 1 | 3888 | 0.0643 | 0.2122 |
| 2 | L10 empirical | 2 | 3888 | 0.1732 | 0.2690 |
| 2 | L10 empirical | 3 | 3887 | 0.2438 | 0.3036 |
| 2 | L10 empirical | 4 | 3888 | 0.3000 | 0.3302 |
| 2 | L10 empirical | 5 | 3887 | 0.3962 | 0.4085 |
| 2 | L10 empirical | 6 | 3888 | 0.4560 | 0.4334 |
| 2 | L10 empirical | 7 | 3887 | 0.5289 | 0.4929 |
| 2 | L10 empirical | 8 | 3888 | 0.6141 | 0.5586 |
| 2 | L10 empirical | 9 | 3887 | 0.7189 | 0.6187 |
| 2 | L10 empirical | 10 | 3888 | 0.8649 | 0.7153 |
| 3 | Poisson | 1 | 3888 | 0.0302 | 0.0442 |
| 3 | Poisson | 2 | 3888 | 0.0611 | 0.0774 |
| 3 | Poisson | 3 | 3887 | 0.0897 | 0.1001 |
| 3 | Poisson | 4 | 3888 | 0.1199 | 0.1265 |
| 3 | Poisson | 5 | 3887 | 0.1566 | 0.1582 |
| 3 | Poisson | 6 | 3888 | 0.2030 | 0.2029 |
| 3 | Poisson | 7 | 3887 | 0.2616 | 0.2483 |
| 3 | Poisson | 8 | 3888 | 0.3370 | 0.3351 |
| 3 | Poisson | 9 | 3887 | 0.4255 | 0.4073 |
| 3 | Poisson | 10 | 3888 | 0.5915 | 0.5460 |
| 3 | NB | 1 | 3888 | 0.0336 | 0.0442 |
| 3 | NB | 2 | 3888 | 0.0665 | 0.0774 |
| 3 | NB | 3 | 3887 | 0.0961 | 0.1001 |
| 3 | NB | 4 | 3888 | 0.1267 | 0.1265 |
| 3 | NB | 5 | 3887 | 0.1632 | 0.1582 |
| 3 | NB | 6 | 3888 | 0.2086 | 0.2029 |
| 3 | NB | 7 | 3887 | 0.2648 | 0.2483 |
| 3 | NB | 8 | 3888 | 0.3357 | 0.3351 |
| 3 | NB | 9 | 3887 | 0.4174 | 0.4073 |
| 3 | NB | 10 | 3888 | 0.5686 | 0.5460 |
| 3 | L10 empirical | 1 | 3888 | 0.0000 | 0.0849 |
| 3 | L10 empirical | 2 | 3888 | 0.0000 | 0.0841 |
| 3 | L10 empirical | 3 | 3887 | 0.0757 | 0.1392 |
| 3 | L10 empirical | 4 | 3888 | 0.1000 | 0.1409 |
| 3 | L10 empirical | 5 | 3887 | 0.1491 | 0.1621 |
| 3 | L10 empirical | 6 | 3888 | 0.2000 | 0.2014 |
| 3 | L10 empirical | 7 | 3887 | 0.2731 | 0.2544 |
| 3 | L10 empirical | 8 | 3888 | 0.3476 | 0.2996 |
| 3 | L10 empirical | 9 | 3887 | 0.4542 | 0.3808 |
| 3 | L10 empirical | 10 | 3888 | 0.6525 | 0.4987 |

Conclusion/confidence: moderate. Prefer the held-out probability model with lower Brier/log loss, rather than treating a last-10 hit fraction as a fair price. Positive NB dispersion can reflect mean-model error as well as intrinsic overdispersion.


## 3. NHL opponent shots allowed

Fit 2024 n=38721, test later n=38649. Opponent prior allowed shrunk by 10 team games to earlier-date league mean. Poisson-offset fitted exponent beta=0.8621; test baseline MAE=1.0328, adjusted=1.0298, delta=-0.0030.

Conclusion/confidence: moderate; a single season boundary limits replication. Model candidate: mu_adjusted=mu*(opponent_shrunk_allowed/prior_league_mean)^beta; deploy only if held-out gain is material and repeats.


## 4. NBA recency and last-10 hit claims

Played means nonempty stats and positive minutes; ignored active flag. Local Eastern game date. 26669 player-games loaded; 21186 eligible with at least 10 same-season appearances. Evaluation is sequential without fitted weights; includes all provided games (no reliable REG/playoff marker). Rate predictor = prior cumulative production / prior cumulative minutes × prior L5 minutes, conditional on playing.

| stat | predictor | n | MAE |
| --- | --- | --- | --- |
| points | l5 | 21186 | 4.9260 |
| points | l10 | 21186 | 4.7730 |
| points | std | 21186 | 4.7885 |
| points | ewm | 21186 | 4.7052 |
| points | rate | 21186 | 4.7202 |
| rebounds | l5 | 21186 | 2.0179 |
| rebounds | l10 | 21186 | 1.9567 |
| rebounds | std | 21186 | 1.9392 |
| rebounds | ewm | 21186 | 1.9216 |
| rebounds | rate | 21186 | 1.9269 |
| assists | l5 | 21186 | 1.4356 |
| assists | l10 | 21186 | 1.3984 |
| assists | std | 21186 | 1.3897 |
| assists | ewm | 21186 | 1.3770 |
| assists | rate | 21186 | 1.3755 |
| PRA | l5 | 21186 | 6.4273 |
| PRA | l10 | 21186 | 6.2901 |
| PRA | std | 21186 | 6.3536 |
| PRA | ewm | 21186 | 6.2050 |
| PRA | rate | 21186 | 6.2259 |

points: test L10 >=70% n=1880, actual over rate=0.6277.

rebounds: test L10 >=70% n=1519, actual over rate=0.5727.

assists: test L10 >=70% n=1529, actual over rate=0.5847.

PRA: test L10 >=70% n=2063, actual over rate=0.6471.

| stat | model | train n | test n | Brier | log loss | hit coefficient |
| --- | --- | --- | --- | --- | --- | --- |
| points | mean | 11021 | 10165 | 0.2458 | 0.6847 | nan |
| points | mean+hit | 11021 | 10165 | 0.2428 | 0.6787 | 0.7521 |
| rebounds | mean | 11021 | 10165 | 0.2462 | 0.6855 | nan |
| rebounds | mean+hit | 11021 | 10165 | 0.2441 | 0.6813 | 0.6304 |
| assists | mean | 11021 | 10165 | 0.2424 | 0.6778 | nan |
| assists | mean+hit | 11021 | 10165 | 0.2413 | 0.6754 | 0.5746 |
| PRA | mean | 11021 | 10165 | 0.2432 | 0.6794 | nan |
| PRA | mean+hit | 11021 | 10165 | 0.2402 | 0.6732 | 0.8216 |

Lines are floor(prior mean)+0.5 (nearest half-integer), recomputed before each game; L10 hits use this upcoming line. Logistic train before 2026-02-01, test on/after; controls prior mean, mean-minus-line and L5 minutes. Conclusion/confidence: moderate for forecast rankings, low for simulated-line betting claims. Model: use the MAE winner per stat; treat hit rate only as a candidate incremental feature, never a standalone 70% probability.


## 5. NBA usage redistribution

Pregame roster proxy: players seen for this team within 30 days, with at least 10 earlier team-season appearances, excluding anyone subsequently seen on another team. Top two ranked by prior mean minutes × prior mean (FGA+0.44 FTA+TOV). Absence = entirely missing from box, or listed DNP with injury/rest/personal-type reason. Other DNPs are not classified as injuries. This is retrospective availability, not timestamped injury news. Baseline = own prior team-season per-appearance mean; historical starter fraction >=0.5 defines role, never current-game starter status. Guard vs big uses recorded position. Trades and long injuries remain potential roster-proxy errors.

Absence team-events=865, affected eligible teammate rows=10322, participating rows=7836, missing top-player slots=1066.

Participants only

| role | change | n | mean | CI low | CI high |
| --- | --- | --- | --- | --- | --- |
| ('bench',) | minutes | 4870 | 3.2113 | 2.9072 | 3.5153 |
| ('bench',) | FGA | 4870 | 1.4403 | 1.2923 | 1.5882 |
| ('bench',) | points | 4870 | 1.8712 | 1.6619 | 2.0804 |
| ('starter',) | minutes | 2966 | 0.1634 | -0.1142 | 0.4410 |
| ('starter',) | FGA | 2966 | 0.8710 | 0.7190 | 1.0230 |
| ('starter',) | points | 2966 | 1.0010 | 0.7509 | 1.2510 |
| ('big',) | minutes | 3976 | 2.0277 | 1.7614 | 2.2940 |
| ('big',) | FGA | 3976 | 1.1286 | 0.9929 | 1.2643 |
| ('big',) | points | 3976 | 1.4555 | 1.2438 | 1.6671 |
| ('guard',) | minutes | 3860 | 2.0884 | 1.8028 | 2.3740 |
| ('guard',) | FGA | 3860 | 1.3239 | 1.1676 | 1.4802 |
| ('guard',) | points | 3860 | 1.6307 | 1.3984 | 1.8630 |

Roster proxy including nonparticipants as zero

| role | change | n | mean | CI low | CI high |
| --- | --- | --- | --- | --- | --- |
| ('bench',) | minutes | 6654 | -1.6996 | -1.9534 | -1.4457 |
| ('bench',) | FGA | 6654 | -0.2527 | -0.3649 | -0.1404 |
| ('bench',) | points | 6654 | -0.2305 | -0.3805 | -0.0806 |
| ('starter',) | minutes | 3668 | -5.0490 | -5.4970 | -4.6010 |
| ('starter',) | FGA | 3668 | -1.1156 | -1.2972 | -0.9341 |
| ('starter',) | points | 3668 | -1.5436 | -1.8039 | -1.2832 |
| ('big',) | minutes | 5317 | -2.9479 | -3.1788 | -2.7170 |
| ('big',) | FGA | 5317 | -0.5856 | -0.6893 | -0.4818 |
| ('big',) | points | 5317 | -0.7861 | -0.9411 | -0.6312 |
| ('guard',) | minutes | 5005 | -2.8281 | -3.0990 | -2.5572 |
| ('guard',) | FGA | 5005 | -0.5314 | -0.6533 | -0.4096 |
| ('guard',) | points | 5005 | -0.6026 | -0.7794 | -0.4257 |

Eligible-roster net FGA gain / absent baseline FGA=-0.3423; points=-0.3109. Remaining historical starters absorb -0.2427 of absent FGA, and 0.7088 of observed net FGA gain. Usage-proportional expected starter fraction (absent-FGA weighted)=0.5079.

Usage-proportional check: through-origin slope of actual FGA change on absent FGA × prior remaining usage share=-0.2680; proportional-model MAE=4.2289, zero-change MAE=3.8687.

Conclusion/confidence: low. This is an observational roster-proxy study; net absorption is not a conserved causal allocation and can be negative or exceed total lost production. Baselines exclude absent games and new/low-history teammates. Model: use confirmed pregame absences plus separate minutes and per-minute usage adjustments; do not hard-code proportional redistribution from this estimate.


## 6. NBA back-to-back minutes and points

Prior own same-season mean residual, at least 10 previous appearances; conditional on playing. CIs cluster by game. Excludes zero-minute DNPs, so this does not measure rest-related probability of sitting out.

minutes

| split | group | n | mean residual | CI low | CI high |
| --- | --- | --- | --- | --- | --- |
| rest | B2B | 3788 | 1.2753 | 0.9403 | 1.6104 |
| rest | rested | 17335 | 0.4171 | 0.2624 | 0.5718 |

points

| split | group | n | mean residual | CI low | CI high |
| --- | --- | --- | --- | --- | --- |
| rest | B2B | 3788 | 0.7446 | 0.4977 | 0.9915 |
| rest | rested | 17335 | 0.2549 | 0.1425 | 0.3674 |

Conclusion/confidence: moderate for descriptive participating-player effects, low for causal fatigue. Model: separate participation/availability prediction from minutes given participation; validate rest as a feature in each.


## 7. NFL usage versus production

REG only. Train 2020–2023 n=14630, test 2024–2025 n=7662. At least 3 earlier same-season recorded appearances; L1/L3 refer to appearances, not necessarily adjacent calendar weeks. Conditional on appearing in weekly stats; missing player-weeks are not imputed zeros. Team pass proxy is prior team mean QB pass attempts. Fit a separate affine calibration for each feature, position, and target using training only; uncalibrated same-unit baselines are also shown. No 2026 outcomes enter evaluation.

| position | outcome | feature | test n | MAE | R2 | slope |
| --- | --- | --- | --- | --- | --- | --- |
| WR | targets | targets_l1 | 3601 | 2.2213 | 0.3651 | 0.5652 |
| WR | targets | targets_l3 | 3601 | 2.0086 | 0.4616 | 0.7742 |
| WR | targets | targets_std | 3601 | 1.9683 | 0.4731 | 0.8514 |
| WR | targets | receiving_yards_l1 | 3601 | 2.4446 | 0.2521 | 0.0470 |
| WR | targets | receiving_yards_l3 | 3601 | 2.1708 | 0.3847 | 0.0760 |
| WR | targets | receiving_yards_std | 3601 | 2.0576 | 0.4288 | 0.0898 |
| WR | targets | share_att_std | 3601 | 1.9647 | 0.4758 | 0.8096 |
| WR | targets | share_att_l3 | 3601 | 2.0189 | 0.4570 | 0.7361 |
| WR | receiving_yards | targets_l1 | 3601 | 23.8913 | 0.2451 | 4.7445 |
| WR | receiving_yards | targets_l3 | 3601 | 22.1427 | 0.3151 | 6.5168 |
| WR | receiving_yards | targets_std | 3601 | 21.7561 | 0.3262 | 7.2446 |
| WR | receiving_yards | receiving_yards_l1 | 3601 | 24.9280 | 0.2000 | 0.4126 |
| WR | receiving_yards | receiving_yards_l3 | 3601 | 22.8233 | 0.2943 | 0.6671 |
| WR | receiving_yards | receiving_yards_std | 3601 | 21.7121 | 0.3297 | 0.7930 |
| WR | receiving_yards | share_att_std | 3601 | 21.7806 | 0.3270 | 6.9026 |
| WR | receiving_yards | share_att_l3 | 3601 | 22.2491 | 0.3116 | 6.2065 |
| TE | targets | targets_l1 | 1777 | 1.8365 | 0.3120 | 0.5528 |
| TE | targets | targets_l3 | 1777 | 1.6682 | 0.3975 | 0.7747 |
| TE | targets | targets_std | 1777 | 1.6302 | 0.4314 | 0.8852 |
| TE | targets | receiving_yards_l1 | 1777 | 1.9874 | 0.2161 | 0.0497 |
| TE | targets | receiving_yards_l3 | 1777 | 1.8084 | 0.3268 | 0.0800 |
| TE | targets | receiving_yards_std | 1777 | 1.6885 | 0.3981 | 0.1035 |
| TE | targets | share_att_std | 1777 | 1.6288 | 0.4335 | 0.8571 |
| TE | targets | share_att_l3 | 1777 | 1.6728 | 0.3939 | 0.7412 |
| TE | receiving_yards | targets_l1 | 1777 | 17.5176 | 0.2249 | 4.2529 |
| TE | receiving_yards | targets_l3 | 1777 | 16.6714 | 0.2792 | 5.9775 |
| TE | receiving_yards | targets_std | 1777 | 16.3319 | 0.3070 | 6.7937 |
| TE | receiving_yards | receiving_yards_l1 | 1777 | 18.3223 | 0.1681 | 0.3976 |
| TE | receiving_yards | receiving_yards_l3 | 1777 | 16.9295 | 0.2655 | 0.6410 |
| TE | receiving_yards | receiving_yards_std | 1777 | 16.2612 | 0.3161 | 0.8242 |
| TE | receiving_yards | share_att_std | 1777 | 16.3163 | 0.3078 | 6.5921 |
| TE | receiving_yards | share_att_l3 | 1777 | 16.7050 | 0.2770 | 5.7421 |
| RB | targets | targets_l1 | 2284 | 1.4759 | 0.2181 | 0.4097 |
| RB | targets | targets_l3 | 2284 | 1.3364 | 0.3198 | 0.6513 |
| RB | targets | targets_std | 2284 | 1.2927 | 0.3536 | 0.7477 |
| RB | targets | receiving_yards_l1 | 2284 | 1.5727 | 0.1343 | 0.0440 |
| RB | targets | receiving_yards_l3 | 2284 | 1.4399 | 0.2396 | 0.0840 |
| RB | targets | receiving_yards_std | 2284 | 1.3584 | 0.3024 | 0.1091 |
| RB | targets | share_att_std | 2284 | 1.2902 | 0.3544 | 0.7243 |
| RB | targets | share_att_l3 | 2284 | 1.3376 | 0.3209 | 0.6202 |
| RB | receiving_yards | targets_l1 | 2284 | 11.3514 | 0.1431 | 2.3964 |
| RB | receiving_yards | targets_l3 | 2284 | 10.6123 | 0.2010 | 3.7496 |
| RB | receiving_yards | targets_std | 2284 | 10.4407 | 0.2174 | 4.2478 |
| RB | receiving_yards | receiving_yards_l1 | 2284 | 11.8894 | 0.0972 | 0.2632 |
| RB | receiving_yards | receiving_yards_l3 | 2284 | 11.1366 | 0.1670 | 0.4946 |
| RB | receiving_yards | receiving_yards_std | 2284 | 10.7436 | 0.2058 | 0.6330 |
| RB | receiving_yards | share_att_std | 2284 | 10.4202 | 0.2186 | 4.1255 |
| RB | receiving_yards | share_att_l3 | 2284 | 10.6254 | 0.2028 | 3.5900 |

Uncalibrated same-unit forecasts:

| position | outcome | feature | n | MAE | R2 |
| --- | --- | --- | --- | --- | --- |
| WR | targets | targets_l1 | 3601 | 2.2513 | 0.2177 |
| WR | targets | targets_l3 | 3601 | 1.9798 | 0.4328 |
| WR | targets | targets_std | 3601 | 1.9297 | 0.4649 |
| WR | targets | share_att_std | 3601 | 1.9545 | 0.4599 |
| WR | targets | share_att_l3 | 3601 | 2.0325 | 0.4053 |
| WR | receiving_yards | receiving_yards_l1 | 3601 | 26.1533 | -0.0961 |
| WR | receiving_yards | receiving_yards_l3 | 3601 | 22.5548 | 0.2358 |
| WR | receiving_yards | receiving_yards_std | 3601 | 21.3481 | 0.3185 |
| TE | targets | targets_l1 | 1777 | 1.9544 | 0.1216 |
| TE | targets | targets_l3 | 1777 | 1.6789 | 0.3617 |
| TE | targets | targets_std | 1777 | 1.6164 | 0.4219 |
| TE | targets | share_att_std | 1777 | 1.6254 | 0.4276 |
| TE | targets | share_att_l3 | 1777 | 1.7181 | 0.3436 |
| TE | receiving_yards | receiving_yards_l1 | 1777 | 20.4969 | -0.1838 |
| TE | receiving_yards | receiving_yards_l3 | 1777 | 17.0649 | 0.2005 |
| TE | receiving_yards | receiving_yards_std | 1777 | 15.9533 | 0.3042 |
| RB | targets | targets_l1 | 2284 | 1.4912 | -0.0523 |
| RB | targets | targets_l3 | 2284 | 1.2989 | 0.2582 |
| RB | targets | targets_std | 2284 | 1.2466 | 0.3348 |
| RB | targets | share_att_std | 2284 | 1.2629 | 0.3217 |
| RB | targets | share_att_l3 | 2284 | 1.3230 | 0.2363 |
| RB | receiving_yards | receiving_yards_l1 | 2284 | 12.5429 | -0.3751 |
| RB | receiving_yards | receiving_yards_l3 | 2284 | 10.8867 | 0.0503 |
| RB | receiving_yards | receiving_yards_std | 2284 | 10.3220 | 0.1651 |

Conclusion/confidence: moderate, with two held-out seasons. “Usage beats production” is a testable comparison of calibrated target-volume versus past-yard features, not an assumption. Model: choose by held-out position-specific MAE and R²; retain production if target-only signals do not beat it.


## 8. NFL defense versus position

| position | train n | test n | DvP coefficient | base MAE | DvP MAE | delta MAE | delta CI low | delta CI high |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| WR | 6995 | 3601 | 0.1078 | 21.3103 | 21.3203 | 0.0099 | -0.0296 | 0.0494 |
| TE | 3327 | 1777 | 0.1289 | 16.1231 | 16.0927 | -0.0304 | -0.0709 | 0.0101 |
| RB | 4308 | 2284 | 0.1560 | 10.3670 | 10.3494 | -0.0176 | -0.0437 | 0.0085 |

Opponent prior same-season total receiving yards allowed per position-game, including zero-position games, shrunk by 8 defense games to league positional mean from strictly earlier weeks. Feature is shrunk allowed minus prior league mean; coefficient units are player yards per extra positional yard allowed. Additive OLS, all coefficients trained 2020–2023; holdout 2024–2025. Delta CIs cluster by season-week. Baseline uses L3 targets, STD targets, STD receiving yards and STD target-share × prior team attempts.

Conclusion/confidence: moderate for this incremental test; low for universal opponent multipliers. Model: retain DvP only for positions with negative holdout delta supported by its CI; otherwise default its coefficient to zero. No current-week opponent outcomes or full-season defensive ranks are used.
