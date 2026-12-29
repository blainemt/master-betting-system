# FBQ-576: NBA Severe-Absence (>=10g) Return x Coach-Proxy Ramp-Conservatism x Blowout/B2B -> Star Minutes-Cap NO & Secondary-Creator Usage Retention
Generated: 2026-12-25T18:35:30.001721+00:00 | Seed: 5762026 | B=2000 | Verdict: **NO EDGE**

## Objective & Hypothesis
- Branching FBQ-551 (whose >=5g absence filter mixed minor/rest absences with major injuries, star return minutes delta only -0.64 min NS): restrict strictly to severe absences (>=10 team-game gap), conditioned on coach-proxy historical return-ramp conservatism (franchise team is the coach proxy; no coach-id field exists locally) and blowout-proxy / B2B contexts, to isolate a real minutes-restriction shock strictly over logit(B1_market_close).
- Star NO hypothesis: returning severe-absence star PTS/REB/AST NO sides are underpriced by the market close; Secondary-creator YES hypothesis: rotation non-star secondary creators (prior usage share>=0.10 or prior ast mean>=2.5) on teams with a returning severe-absence star are underpriced on YES. Counter-hypothesis: regime effects are already priced in real-vig close / real Kalshi ask and do not survive clustered uncertainty, exact ceil fees, and multiplicity control; NO EDGE.

## Data & Fixed Split
- Historical F1/F2 real-vig `consensus_main` ONLY: total legs=949,971; banned translated_main_fair rows=631,421; consensus_main rows=147,886; fair==ask rate=0.000000; featured legs=106,456; by_season={'2023-24': 35710, '2024-25': 36444, '2025-26': 34302}; base join match=1.0000; line match=1.0000; alt_dist nonzero=0.
- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): quote files=497, quote rows=2,966,758; Dec ET settled dates=20, valid settled ticker-sides=57,450; NBA prop tickers=10,001 across 17 ET dates; entry ticker-sides=19,793; main-line sides=7,787; matched box=19,787; DNP excluded=0; unmatched=6; featured OOS rows=19,485 over 16 ET dates and 104 games; featured severe star-return rows=130, severe sec-creator rows=12.
- Forward-leg coverage audit: Dec-2026 all-sport legs=24,064 over 16 ET dates; NBA legs=7,280 over 15 ET dates; multi-date gate (15+ dates, 23k+ valid sides)=True.
- Fixed walk-forward split: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 Dec-2026 zero-refit models trained on 2023-24..2025-26 real-vig consensus_main. Zero gid overlap; strict chronology; Nov 28-29 excluded; ET slate_date joins everywhere (UTC->America/New_York).
- Causal box features: strictly prior box games only. Role/baseline uses the player's last 10 prior appearances from full causal prior team-game history (so a severe >=10-game absence still recovers the pre-absence role): rotation = >=5 appearances and median min>=12; star = rotation and (median min>=24 or prior usage share>=0.13); secondary creator = rotation non-star with prior usage share>=0.10 or prior ast mean>=2.5. Severe return ramp gsr in {1,2,3} after entering gap >=10 team games; absence length carried across the ramp; team severe-returning-star aggregates and secondary-creator flag (rotation non-star secondary creator teammate of a returning severe-absence star).
- Coach-proxy conservatism (franchise team; no coach-id locally, consistent with FBQ-363/436/476): strictly causal expanding team-game mean of rotation-player minute ratio (realized/prior mean) in (a) severe-return ramp games (k=20), (b) prior realized-blowout games (k=50), (c) B2B games (k=50), shrunk to league mean. Blowout proxy = causal |prior-10-game team point-diff - opponent point-diff|/10; no same-game outcome is a feature.

## Empirical Box Coupling (Strictly Prior-Causal Return Regime vs Realized Box Outcomes)
| Comparison | Metric | n_high | n_low | Mean delta high | Mean delta low | Delta | CI_gid | CI_date | p_cons |
|---|---|---:|---:|---:|---:|---:|---|---|---:|
| star_sev_ret_vs_star_normal | min | 353 | 35571 | -4.8423 | -0.2792 | -4.5631 | [-5.2277, -3.8720] | [-5.2067, -3.8858] | 1.0000 |
| star_sev_ret_vs_star_normal | pts | 353 | 35571 | -2.2861 | -0.1311 | -2.1550 | [-2.8201, -1.4865] | [-2.7858, -1.5188] | 1.0000 |
| star_sev_ret_vs_star_normal | reb | 353 | 35571 | -0.7087 | -0.0682 | -0.6406 | [-0.9108, -0.3689] | [-0.8990, -0.3695] | 1.0000 |
| star_sev_ret_vs_star_normal | ast | 353 | 35571 | -0.5676 | 0.0011 | -0.5687 | [-0.7822, -0.3603] | [-0.7689, -0.3464] | 1.0000 |
| star_sev_ret_vs_star_normal | usg | 353 | 35571 | 0.0013 | 0.0001 | 0.0012 | [-0.0027, 0.0049] | [-0.0026, 0.0050] | 0.2889 |
| star_sev_g1_vs_star_normal | min | 141 | 35571 | -6.9381 | -0.2792 | -6.6589 | [-7.5566, -5.7675] | [-7.5624, -5.7410] | 1.0000 |
| star_sev_g1_vs_star_normal | pts | 141 | 35571 | -2.9459 | -0.1311 | -2.8148 | [-3.7585, -1.8300] | [-3.8349, -1.8801] | 1.0000 |
| star_sev_g1_vs_star_normal | reb | 141 | 35571 | -1.1072 | -0.0682 | -1.0390 | [-1.4221, -0.6603] | [-1.4213, -0.6621] | 1.0000 |
| star_sev_g1_vs_star_normal | ast | 141 | 35571 | -0.5899 | 0.0011 | -0.5911 | [-0.9257, -0.2541] | [-0.9114, -0.2642] | 1.0000 |
| star_sev_g1_vs_star_normal | usg | 141 | 35571 | 0.0014 | 0.0001 | 0.0013 | [-0.0049, 0.0077] | [-0.0057, 0.0081] | 0.3523 |
| star_sev_g2_3_vs_star_normal | min | 212 | 35571 | -3.4484 | -0.2792 | -3.1692 | [-4.0149, -2.3155] | [-4.0111, -2.3498] | 1.0000 |
| star_sev_g2_3_vs_star_normal | pts | 212 | 35571 | -1.8472 | -0.1311 | -1.7162 | [-2.6280, -0.8120] | [-2.5553, -0.8730] | 1.0000 |
| star_sev_g2_3_vs_star_normal | reb | 212 | 35571 | -0.4438 | -0.0682 | -0.3756 | [-0.7499, -0.0147] | [-0.7215, -0.0219] | 0.9800 |
| star_sev_g2_3_vs_star_normal | ast | 212 | 35571 | -0.5527 | 0.0011 | -0.5538 | [-0.8254, -0.2702] | [-0.8047, -0.2813] | 1.0000 |
| star_sev_g2_3_vs_star_normal | usg | 212 | 35571 | 0.0013 | 0.0001 | 0.0011 | [-0.0035, 0.0058] | [-0.0036, 0.0059] | 0.3303 |
| sec_sev_vs_sec_normal | min | 320 | 6418 | -1.6062 | 0.8119 | -2.4181 | [-3.2356, -1.5610] | [-3.2652, -1.5678] | 1.0000 |
| sec_sev_vs_sec_normal | pts | 320 | 6418 | -1.1640 | 0.3992 | -1.5632 | [-2.1780, -0.9360] | [-2.1444, -1.0075] | 1.0000 |
| sec_sev_vs_sec_normal | reb | 320 | 6418 | -0.1951 | 0.1088 | -0.3039 | [-0.5783, -0.0256] | [-0.5660, -0.0072] | 0.9850 |
| sec_sev_vs_sec_normal | ast | 320 | 6418 | -0.2773 | 0.0176 | -0.2949 | [-0.5360, -0.0559] | [-0.5412, -0.0563] | 0.9930 |
| sec_sev_vs_sec_normal | usg | 320 | 6418 | -0.0090 | -0.0004 | -0.0087 | [-0.0126, -0.0044] | [-0.0127, -0.0044] | 1.0000 |

## F1/F2 OOS Probability Results vs B1_market_close (real-vig consensus_main; positive dBrier/dL = improvement; primary CREATIVE_LOGIT, with RAMP_LOGIT in JSON)
| Fold | Cell | n | B1 Brier | Model Brier | dBrier | CI_gid dBrier | CI_date dBrier | dLL | CI_gid dLL | q_BH | q_Holm |
|---|---|---:|---:|---:|---:|---|---|---:|---|---:|---:|
| F1 | ALL_MAIN | 36444 | 0.2467 | 0.2470 | -0.0003 | [-0.0007, 0.0001] | [-0.0007, 0.0001] | -0.0005 | [-0.0014, 0.0002] | 1.0000 | 1.0000 |
| F1 | SEV_RET_ALL | 304 | 0.2438 | 0.2584 | -0.0146 | [-0.0269, -0.0021] | [-0.0264, -0.0029] | -0.0312 | [-0.0579, -0.0049] | 1.0000 | 1.0000 |
| F1 | SEV_STAR_RET_G1_3 | 202 | 0.2423 | 0.2614 | -0.0191 | [-0.0387, -0.0005] | [-0.0360, -0.0025] | -0.0410 | [-0.0830, -0.0013] | 1.0000 | 1.0000 |
| F1 | SEV_STAR_RET_NO | 101 | 0.2423 | 0.2614 | -0.0191 | [-0.0391, -0.0018] | [-0.0361, -0.0013] | -0.0410 | [-0.0836, -0.0047] | 1.0000 | 1.0000 |
| F1 | SEV_STAR_RET_G1 | 70 | 0.2433 | 0.2466 | -0.0032 | [-0.0256, 0.0165] | [-0.0253, 0.0180] | -0.0065 | [-0.0515, 0.0331] | 1.0000 | 1.0000 |
| F1 | SEV_STAR_RET_G2_3 | 132 | 0.2418 | 0.2693 | -0.0275 | [-0.0511, -0.0001] | [-0.0482, -0.0048] | -0.0593 | [-0.1098, -0.0014] | 1.0000 | 1.0000 |
| F1 | SEV_SEC_CREATOR_ALL | 168 | 0.2408 | 0.2624 | -0.0216 | [-0.0512, 0.0081] | [-0.0519, 0.0079] | -0.0444 | [-0.1058, 0.0173] | 1.0000 | 1.0000 |
| F1 | SEV_SEC_CREATOR_YES | 84 | 0.2408 | 0.2624 | -0.0216 | [-0.0524, 0.0111] | [-0.0524, 0.0092] | -0.0444 | [-0.1087, 0.0242] | 1.0000 | 1.0000 |
| F1 | SEV_RET_UNION | 370 | 0.2416 | 0.2619 | -0.0202 | [-0.0344, -0.0047] | [-0.0340, -0.0051] | -0.0425 | [-0.0728, -0.0097] | 1.0000 | 1.0000 |
| F2 | ALL_MAIN | 34302 | 0.2470 | 0.2470 | -0.0000 | [-0.0004, 0.0003] | [-0.0004, 0.0003] | -0.0001 | [-0.0008, 0.0007] | 1.0000 | 1.0000 |
| F2 | SEV_RET_ALL | 402 | 0.2454 | 0.2476 | -0.0022 | [-0.0127, 0.0084] | [-0.0141, 0.0090] | -0.0051 | [-0.0266, 0.0169] | 1.0000 | 1.0000 |
| F2 | SEV_STAR_RET_G1_3 | 320 | 0.2471 | 0.2496 | -0.0024 | [-0.0160, 0.0099] | [-0.0167, 0.0109] | -0.0056 | [-0.0337, 0.0197] | 1.0000 | 1.0000 |
| F2 | SEV_STAR_RET_NO | 160 | 0.2471 | 0.2496 | -0.0024 | [-0.0158, 0.0100] | [-0.0165, 0.0109] | -0.0056 | [-0.0335, 0.0200] | 1.0000 | 1.0000 |
| F2 | SEV_STAR_RET_G1 | 118 | 0.2466 | 0.2506 | -0.0040 | [-0.0128, 0.0060] | [-0.0137, 0.0054] | -0.0080 | [-0.0258, 0.0121] | 1.0000 | 1.0000 |
| F2 | SEV_STAR_RET_G2_3 | 202 | 0.2474 | 0.2490 | -0.0015 | [-0.0213, 0.0180] | [-0.0210, 0.0188] | -0.0041 | [-0.0452, 0.0365] | 1.0000 | 1.0000 |
| F2 | SEV_SEC_CREATOR_ALL | 174 | 0.2579 | 0.2626 | -0.0047 | [-0.0192, 0.0110] | [-0.0205, 0.0094] | -0.0103 | [-0.0402, 0.0222] | 1.0000 | 1.0000 |
| F2 | SEV_SEC_CREATOR_YES | 87 | 0.2579 | 0.2626 | -0.0047 | [-0.0195, 0.0116] | [-0.0197, 0.0094] | -0.0103 | [-0.0408, 0.0233] | 1.0000 | 1.0000 |
| F2 | SEV_RET_UNION | 494 | 0.2509 | 0.2542 | -0.0032 | [-0.0136, 0.0065] | [-0.0136, 0.0069] | -0.0072 | [-0.0291, 0.0130] | 1.0000 | 1.0000 |

## t2735u Creative Candidate Walk-Forward Tests (univariate offset logit on SEV_RET_UNION; positive dBrier = beats B1)
- star_sev_x_prior_starter_under: mean_dBrier=0.00023, pass_both_folds_all_metrics=False
- star_sev_prev_touch_delta_under: mean_dBrier=0.00005, pass_both_folds_all_metrics=False
- sec_sev_x_prior_starter_over: mean_dBrier=0.00002, pass_both_folds_all_metrics=False
- star_sev_prev_usg_delta_under: mean_dBrier=0.00001, pass_both_folds_all_metrics=False
- sec_sev_prev_touch_gain_over: mean_dBrier=0.00000, pass_both_folds_all_metrics=False
- sec_sev_x_prev_min_delta_over: mean_dBrier=0.00000, pass_both_folds_all_metrics=False
- star_sev_g1_b2b_under: mean_dBrier=-0.00002, pass_both_folds_all_metrics=False
- sec_sev_x_prior_usg_over: mean_dBrier=-0.00002, pass_both_folds_all_metrics=False
- star_sev_x_prior_touch_under: mean_dBrier=-0.00027, pass_both_folds_all_metrics=False
- star_sev_x_team_pace_under: mean_dBrier=-0.00037, pass_both_folds_all_metrics=False
- sec_sev_x_prior_touch_over: mean_dBrier=-0.00084, pass_both_folds_all_metrics=False
- sec_sev_x_team_ret_abs_over: mean_dBrier=-0.00382, pass_both_folds_all_metrics=False

## F3 Dec-2026 Real Kalshi Results (real asks, exact ceil taker fees, DNP excluded, B=2000 gid/ET-date clustered)
| Cell | n | dates | hit | mean ask | Brier mid | Brier Model | dBrier | ROI all | CI_gid | CI_date | q_BH | Edge n | Edge ROI | Edge CI_gid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|
| ALL_MAIN | 7649 | 16 | 0.500 | 0.507 | 0.1786 | 0.1788 | 0.0003 | -4.90% | [-5.0%, -4.8%] | [-5.0%, -4.8%] | 1.0000 | 815 | +0.64% | [-3.6%, +5.0%] |
| MAIN_35_65 | 964 | 16 | 0.474 | 0.487 | 0.2335 | 0.2337 | 0.0001 | -6.52% | [-8.7%, -4.3%] | [-8.0%, -5.3%] | 1.0000 | 146 | +4.69% | [-8.4%, +19.5%] |
| SEV_RET_ALL | 54 | 7 | 0.500 | 0.508 | 0.1986 | 0.1974 | -0.0012 | -4.86% | [-5.2%, -4.5%] | [-5.2%, -4.5%] | 1.0000 | 14 | +1.35% | [-21.8%, +44.9%] |
| SEV_STAR_RET_G1_3 | 54 | 7 | 0.500 | 0.508 | 0.1986 | 0.1974 | -0.0012 | -4.86% | [-5.2%, -4.5%] | [-5.2%, -4.5%] | 1.0000 | 14 | +1.35% | [-22.0%, +40.6%] |
| SEV_STAR_RET_NO | 27 | 7 | 0.630 | 0.542 | 0.1986 | 0.1974 | -0.0012 | +12.43% | [-29.2%, +53.4%] | [-11.7%, +40.7%] | 1.0000 | 6 | +11.61% | [-47.9%, +44.6%] |
| SEV_STAR_RET_G1 | 18 | 2 | 0.500 | 0.506 | 0.2145 | 0.2146 | 0.0002 | -4.76% | [-5.4%, -4.2%] | [-5.4%, -4.5%] | 1.0000 | 4 | +17.65% | [-29.1%, +177.8%] |
| SEV_STAR_RET_G2_3 | 36 | 5 | 0.500 | 0.509 | 0.1907 | 0.1888 | -0.0019 | -4.91% | [-5.3%, -4.5%] | [-5.4%, -4.5%] | 1.0000 | 10 | -5.21% | [-33.8%, +47.4%] |
| SEV_SEC_CREATOR_ALL | 6 | 2 | 0.500 | 0.510 | 0.1361 | 0.1115 | -0.0246 | -5.66% | [-6.1%, -4.8%] | [-6.1%, -4.8%] | - | 1 | +85.19% | - |
| SEV_SEC_CREATOR_YES | 3 | 2 | 0.333 | 0.463 | 0.1361 | 0.1115 | -0.0246 | -31.03% | [-100.0%, +6.4%] | [-100.0%, +6.4%] | - | 0 | - | - |
| SEV_RET_UNION | 60 | 8 | 0.500 | 0.508 | 0.1924 | 0.1888 | -0.0036 | -4.94% | [-5.3%, -4.5%] | [-5.3%, -4.6%] | 1.0000 | 15 | +6.16% | [-18.2%, +51.5%] |

## Guardrail-3 Shadow Maker Simulation (shadow_sim.parquet, strict min ask <= L pre-tip, B=2000; diagnostic only: 10 ET dates <15, no maker-ROI EDGE claim)
- Shadow cache rows=4,153; NBA matched rows=4,077; dates=9 (2026-12-08..2026-12-21); DNP excluded=0; unmatched=0.
| Cell | fill type | n | n_fill | fill_rate | y_fill | adverse_vs_all | ROI_fill_ceil | CI_gid ROI | CI_date ROI |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| SH_SEV_STAR_RET | bid | 6 | 0 | 0.000 | - | - | - | - | - |
| SH_SEV_STAR_RET | bid1c | 6 | 1 | 0.167 | 1.000 | 0.5000 | +9.89% | [+9.9%, +9.9%] | [+9.9%, +9.9%] |
| SH_SEV_STAR_RET_NO | bid | 3 | 0 | 0.000 | - | - | - | - | - |
| SH_SEV_STAR_RET_NO | bid1c | 3 | 1 | 0.333 | 1.000 | 0.0000 | +9.89% | [+9.9%, +9.9%] | [+9.9%, +9.9%] |
| SH_SEV_SEC_CREATOR | bid | 2 | 1 | 0.500 | 0.000 | -0.5000 | -100.00% | - | - |
| SH_SEV_SEC_CREATOR | bid1c | 2 | 1 | 0.500 | 0.000 | -0.5000 | -100.00% | - | - |
| SH_SEV_SEC_CREATOR_YES | bid | 1 | 0 | 0.000 | - | - | - | - | - |
| SH_SEV_SEC_CREATOR_YES | bid1c | 1 | 0 | 0.000 | - | - | - | - | - |
| SH_SEV_RET_ALL | bid | 6 | 0 | 0.000 | - | - | - | - | - |
| SH_SEV_RET_ALL | bid1c | 6 | 1 | 0.167 | 1.000 | 0.5000 | +9.89% | [+9.9%, +9.9%] | [+9.9%, +9.9%] |
| SH_SEV_RET_UNION | bid | 8 | 1 | 0.125 | 0.000 | -0.5000 | -100.00% | [-100.0%, -100.0%] | [-100.0%, -100.0%] |
| SH_SEV_RET_UNION | bid1c | 8 | 2 | 0.250 | 0.500 | 0.0000 | -21.26% | [-100.0%, +9.9%] | [-100.0%, +9.9%] |
| SH_MAIN_ALL | bid | 1587 | 274 | 0.173 | 0.471 | -0.0295 | -8.35% | [-22.0%, +3.5%] | [-25.9%, +8.0%] |
| SH_MAIN_ALL | bid1c | 1587 | 466 | 0.294 | 0.502 | 0.0018 | -3.48% | [-11.3%, +4.7%] | [-12.2%, +7.3%] |
| SH_MAIN_35_65 | bid | 327 | 60 | 0.183 | 0.450 | -0.0454 | -4.22% | [-39.1%, +30.8%] | [-38.9%, +39.9%] |
| SH_MAIN_35_65 | bid1c | 327 | 98 | 0.300 | 0.469 | -0.0260 | -1.35% | [-20.6%, +20.4%] | [-25.0%, +30.0%] |

## Multiplicity, Pass/Fail Gate and Verdict
- Formal tests=134; BH q<=0.05=0; Holm q<=0.05=0; B=2000 gid and ET-date clustered bootstrap; conservative p=max(cluster p).
- Coverage gate=True; EDGE cells=[]; DEPLOYABLE_FIX cells=[]; deploy_pairs=[]; maker reduction cells=[].
  - ALL_MAIN: prob_pass_any=False models={'RAMP_LOGIT': False, 'CREATIVE_LOGIT': False} F3_ROI_pass=False.
  - SEV_RET_ALL: prob_pass_any=False models={'RAMP_LOGIT': False, 'CREATIVE_LOGIT': False} F3_ROI_pass=False.
  - SEV_STAR_RET_G1_3: prob_pass_any=False models={'RAMP_LOGIT': False, 'CREATIVE_LOGIT': False} F3_ROI_pass=False.
  - SEV_STAR_RET_NO: prob_pass_any=False models={'RAMP_LOGIT': False, 'CREATIVE_LOGIT': False} F3_ROI_pass=False.
  - SEV_STAR_RET_G1: prob_pass_any=False models={'RAMP_LOGIT': False, 'CREATIVE_LOGIT': False} F3_ROI_pass=False.
  - SEV_STAR_RET_G2_3: prob_pass_any=False models={'RAMP_LOGIT': False, 'CREATIVE_LOGIT': False} F3_ROI_pass=False.
  - SEV_SEC_CREATOR_ALL: prob_pass_any=False models={'RAMP_LOGIT': False, 'CREATIVE_LOGIT': False} F3_ROI_pass=False.
  - SEV_SEC_CREATOR_YES: prob_pass_any=False models={'RAMP_LOGIT': False, 'CREATIVE_LOGIT': False} F3_ROI_pass=False.
  - SEV_RET_UNION: prob_pass_any=False models={'RAMP_LOGIT': False, 'CREATIVE_LOGIT': False} F3_ROI_pass=False.
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

## Limitations
- Historical absence/return flags are derived from prior box participation (player missing from team box games), not official pre-tip injury timestamps; feature is strictly prior to the target game, and the panel conditions on player participation (DNP excluded in F3; historical legs all played). Public injury reports exist only from late Nov 2026; quote-time injury_status is stored as diagnostic only and not a model feature.
- Historical F1/F2 ask is real-vig sportsbook consensus, not executable Kalshi ask; F3 ROI uses real Kalshi asks with exact ceil taker fees. Historical real-vig main-line feeds have no alt lines (alt_dist nonzero=0).
- No coach-id field exists in any local NBA table; franchise team is the coach proxy (documented, consistent with FBQ-363/436/476). Coach-proxy conservatism is a team-level expanding time-series estimator, not an official coach-firing split.
- Star/rotation/secondary-creator role definitions (player's last 10 prior appearances in full causal prior team-game history; rotation median min>=12; star median min>=24 or usage>=0.13; secondary creator prior usage>=0.10 or prior ast mean>=2.5) are fixed pre-tip and causal. F3 Dec-2026 severe-absence (>=10g) return cells are tiny because early-season long absences barely have time to end by late December; any insufficient cell is underpowered.
- Absence length is a proxy for injury severity; no official minutes-cap label is available historically. Previous-return-game minutes/touch delta is strictly prior for gsr>=2 and 0 for gsr=1. Touch-rate is box-derived (fga+0.44*fta+tov+ast)/min; no local player-level PBP touch feed exists.
- Shadow maker cache covers 10 ET dates (<15), so maker simulation is diagnostic only and cannot satisfy the 15-date F3 maker gate.

## Artifacts and Compliance
- Artifacts: `fbq576_env_nba_severe_absence_10g_coach_ramp_usage_retention.py`, `fbq576_env_nba_severe_absence_10g_coach_ramp_usage_retention.json`, `fbq576_env_nba_severe_absence_10g_coach_ramp_usage_retention.md`; 5-line summary appended to `MASTER_FINDINGS.md`.
- Inputs read-only derived files: research/freebuff_runs/fs_nba_base.parquet, research/freebuff_runs/fs_parlay_legs.parquet, research/freebuff_runs/fs_parlay_forward_legs.parquet, data/nba_factors/player_features.pkl, data/nba_factors/team_games.pkl, research/forward_tracker/results.jsonl, research/freebuff_runs/fbq404_work/shadow_sim.parquet, research/freebuff_runs/maker_fill_simulator.py; quote_time_log parquet logs and raw 2026-27 box JSON files. No SQLite database was opened; shadow_sim.parquet cache used.
- Frozen evaluator on primary F3 OOS main-line panel: n=7649, brier_model=0.1788, brier_market=0.1786, log_loss=0.5395, brier_skill_vs_market=-0.0015; blind_recompute=PROMOTE_OK (n_recomputed=7649).
- `translated_main_fair` rows used=0; ET slate_date joins; Nov 28-29 excluded; DNP excluded; frozen_evaluator+blind_recompute run on primary F3 OOS predictions and temp prediction files deleted; no live wiring, bets, APIs, secrets, DB writes, git commit/push.
