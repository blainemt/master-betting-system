# FBQ-639 — NHL 3v3 Overtime & Regulation-Tie Asymmetry: Low-Event Defensive Matchups -> Underdog +1.5 Alt-Spread & Under Alt-Total Pricing

**Study:** FBQ-639  |  **Generated:** 2026-12-26T02:09:41-05:00  |  **Seed:** 6392026  |  **Bootstrap B:** 2000

## Verdict: **NO EDGE**

- EDGE = False  |  DEPLOYABLE_FIX = False
- F3 coverage gate (15+ ET dates / 23k+ legs) = True
- Historical Kalshi mid available = False  | strict dual-baseline pass = False
- Formal tests = 811 | q_BH(gid)<=0.05 = 0 | q_BH(date)<=0.05 = 0 | Holm(gid)<=0.05 = 0
- Strict dual-baseline gate (Blindspots Pass 178) requires beating BOTH B1_market_close AND Kalshi mid OOS on F1 & F2 plus real-ask F3 ROI. Historical F1/F2 panels have real-vig B1 close but NO Kalshi bid/ask mid, so hist_dual_baseline_pass=False and EDGE/DEPLOYABLE_FIX cannot pass regardless of B1 deltas. Maker claims impossible: shadow_sim has zero KXNHLTOTAL/KXNHLSPREAD rows.

## 1. Hypothesis & Causal Features

Low-event defensive matchups raise regulation-tie probability; a regulation tie means 3v3 OT/SO adds exactly one goal to the final score. Underdog +1.5 covers every regulation tie (favorite margin <= 1), and under alt-totals can be mispriced if the market ignores the tie/OT goal-addition asymmetry.

- **Market anchor:** F1/F2 B1_market_close (`fit_b1_market` real-vig close total/over/ML residual model); F3 Kalshi de-vig mid anchor (main total line over mid and 1.5 spread mids inverted with B1 residual sd).
- **Structural model:** Bivariate-Poisson/Skellam `P(reg tie)=P(H=A)` with lambda pair fixed so final total mean = mu_t and final margin mean = mu_m (subtracting P(tie)*1 goal for the OT/SO goal addition); exact discrete PMFs with scaled tie mass and OT home-win split.
- **Causal tie predictor (offset-logit anchored to Skellam tie prob):** rolling pace, shots for/against, total mean, goals for/against, save%, goalie SV%/GSAx, backup flag, close-rate, margin/total sd, blocks, prior-season Moneypuck 5v5 xGA/HD-xGA/shots-against (strictly prior season), rest/B2B.
- **3v3 OT skill asymmetry:** rolling goal-differential + shooting/save edge adjusts OT home-win probability in tie states (spread margin split).

### t2735u creative candidate variables tested
- f_low_event_raw = composite low-event defensive index (-pace, -shots, -total_mean, -goals, +save%)
- f_low_pace / f_low_shots / f_low_total / f_low_goals = low-event defensive components
- f_prior_xga / f_prior_hdxga / f_prior_shots_a = prior-season Moneypuck 5v5 suppression
- f_goalie_duel = goalie SV% + 0.1*prior/rolling GSAx
- f_low_x_goalie = low-event total x goalie SV% interaction
- f_low_x_gsax = low-event total x goalie GSAx interaction
- f_low_x_backup = low-event total x backup-goalie flag
- f_low_x_b2b = low-event total x back-to-back flag
- f_low_x_close = low-event total x rolling close-game rate
- f_low_x_ot = low-event total x 3v3 OT skill asymmetry
- f_ot_skill_asym = rolling goal-differential + shooting/save edge (3v3 OT proxy)
- f_hits_blocks_low = -(hits + blocks) physical defensive low-event proxy
- f_prior_xga_x_goalie = prior 5v5 xGA x goalie SV% interaction
- f_pdo_low / f_shots_match_low / f_pp_low / f_sched_density = PDO mean-reversion, shot-match, PP suppression, schedule density
- ticker residual creative features: f_tie_x_linegap, f_low_x_linegap, f_goalie_x_linegap, f_fav_sign, f_fav_x_pmf_edge, f_ot_skill_side, f_tie_x_fav

## 2. Data Coverage & Guardrails

- Historical games = 3,932 across seasons ['2023-24', '2024-25', '2025-26'] (observed regulation-tie rate = 0.221007)
- F3 tickers = 1,507 | band side legs = 1,122 | games = 118 | ET dates = 16 (2026-12-03..2026-12-22)
- translated_main_fair rows used = 0 (banned)
- Nov 28-29 excluded = True
- F3 coverage gate = True
- F1/F2 baseline: real-vig B1_market_close from games_analysis.pkl (close_tot/close_p_over/close_p_ml). Historical Kalshi mid does NOT exist locally -> strict dual-baseline flagged unverifiable on F1/F2.
- F3 baseline: Kalshi de-vig mid; execution asks with spread<=0.05 and exact ceil taker fee. H29 1.0854 RFQ cut is N/A for singles.
- Global F3 audit: {"quote_time_log": {"n_files": 520, "rows": 3012304, "unique_legs": 66491, "unique_games": 1094, "et_dates": 24, "date_min": "2026-12-03 00:00:00", "date_max": "2026-12-26 00:00:00"}, "results_jsonl": {"n_rows": 30802, "unique_settled_dates": 23, "date_min": "2026-12-02", "date_max": "2026-12-25"}, "by_sport": [{"sport": "NBA", "legs": 32499, "et_dates": 20}, {"sport": "NCAAB", "legs": 24655, "et_dates": 20}, {"sport": "NHL", "legs": 7516, "et_dates": 20}, {"sport": "NFL", "legs": 1821, "et_dates": 12}], "full_f3_coverage_gate": true}
- Settlement validation: {"total": {"n": 1735, "agree": 1735, "rate": 1.0}, "spread": {"n": 1536, "agree": 1536, "rate": 1.0}, "panel_total": {"n": 498, "agree": 498, "rate": 1.0}, "panel_spread": {"n": 320, "agree": 320, "rate": 1.0}}

## 3. Regulation-Tie Model Diagnostics (F1/F2 OOS, F3 predicted)

| Fold | Obs tie | Low-event tie | Non-low tie | Skellam Brier | Calib Brier | Tie-core Brier | Tie-creative Brier |
|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | 0.206555 | 0.214718 | 0.18125 | 0.16620 | 0.16419 | 0.16470 | 0.16526 |
| F2 | 0.248476 | 0.277457 | 0.229508 | 0.19400 | 0.18806 | 0.19222 | 0.19312 |

- F3 predicted tie summary: {"n_games": 118, "tie_label_available_f3": false, "pred_tie_mean": 0.203279, "pred_tie_mean_low_event": 0.22831, "pred_tie_mean_non_low_event": 0.19655, "pred_tie_p90": 0.241022, "pred_ot_home_mean": 0.546895}
- F3 regulation-tie label is unavailable (box JSON has no OT/SO period flag); F3 evaluation uses fully settled final total/margin outcomes.

Top univariate causal regulation-tie feature deltas (dBrier > 0 = better):
- f_low_event_raw: mean_dBrier=0.000242 mean_dLogLoss=0.0007035 F1=0.000174 F2=0.00031 folds=2
- f_pdo_low: mean_dBrier=0.0002005 mean_dLogLoss=0.0005995 F1=0.000225 F2=0.000176 folds=2
- f_shots_match_low: mean_dBrier=9.65e-05 mean_dLogLoss=0.00029949999999999996 F1=-4e-05 F2=0.000233 folds=2
- f_low_total: mean_dBrier=8.5e-05 mean_dLogLoss=0.000214 F1=0.000194 F2=-2.4e-05 folds=2
- f_low_x_goalie: mean_dBrier=8.15e-05 mean_dLogLoss=0.00020200000000000003 F1=0.000205 F2=-4.2e-05 folds=2
- f_low_shots: mean_dBrier=6.400000000000001e-05 mean_dLogLoss=0.000196 F1=-1.3e-05 F2=0.000141 folds=2
- f_low_pace: mean_dBrier=6.400000000000001e-05 mean_dLogLoss=0.000196 F1=-1.3e-05 F2=0.000141 folds=2
- f_low_goals: mean_dBrier=6.050000000000001e-05 mean_dLogLoss=0.00018000000000000004 F1=0.000189 F2=-6.8e-05 folds=2
- f_ot_skill_asym: mean_dBrier=3e-05 mean_dLogLoss=0.000101 F1=6.7e-05 F2=-7e-06 folds=2
- f_low_x_ot: mean_dBrier=2.15e-05 mean_dLogLoss=7.25e-05 F1=5e-05 F2=-7e-06 folds=2

## 4. Historical F1/F2 OOS Results (vs B1_market_close)

| Fold | Band/Market | Model | Arm | n | Brier B1 | Brier Model | dBrier | dLogLoss | q_BH gid |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| F1 | 35_70__total | v639_pmf | ALL | 5254 | 0.24649 | 0.24519 | +0.00130 | +0.00268 | 0.309933 |
| F1 | 35_70__total | v639_pmf | YES | 2624 | 0.24619 | 0.24490 | +0.00129 | +0.00266 | 0.312658 |
| F1 | 35_70__total | v639_pmf | NO | 2630 | 0.24679 | 0.24547 | +0.00132 | +0.00271 | 0.33437 |
| F1 | 35_70__total | v639_pmf | UNDER_TOTAL | 2630 | 0.24679 | 0.24547 | +0.00132 | +0.00271 | 0.33437 |
| F1 | 35_70__total | v639_pmf | UNDER_ALT | 624 | 0.24489 | 0.24469 | +0.00021 | +0.00051 | 1.0 |
| F1 | 35_70__total | v639_pmf | LOW_EVENT | 3973 | 0.24608 | 0.24474 | +0.00134 | +0.00277 | 0.437721 |
| F1 | 35_70__total | v639_pmf | EDGE_POS | 1138 | 0.24730 | 0.24468 | +0.00262 | +0.00541 | 0.294762 |
| F1 | 35_70__total | v639_tie | ALL | 5254 | 0.24649 | 0.24516 | +0.00133 | +0.00275 | 0.294762 |
| F1 | 35_70__total | v639_tie | YES | 2624 | 0.24619 | 0.24487 | +0.00132 | +0.00272 | 0.294762 |
| F1 | 35_70__total | v639_tie | NO | 2630 | 0.24679 | 0.24544 | +0.00135 | +0.00277 | 0.294762 |
| F1 | 35_70__total | v639_tie | UNDER_TOTAL | 2630 | 0.24679 | 0.24544 | +0.00135 | +0.00277 | 0.294762 |
| F1 | 35_70__total | v639_tie | UNDER_ALT | 624 | 0.24489 | 0.24469 | +0.00021 | +0.00051 | 1.0 |
| F1 | 35_70__total | v639_tie | LOW_EVENT | 3973 | 0.24608 | 0.24469 | +0.00139 | +0.00288 | 0.357048 |
| F1 | 35_70__total | v639_tie | EDGE_POS | 1129 | 0.24724 | 0.24446 | +0.00277 | +0.00573 | 0.294762 |
| F1 | 35_70__total | v639_ot | ALL | 5254 | 0.24649 | 0.24516 | +0.00133 | +0.00275 | 0.294762 |
| F1 | 35_70__total | v639_ot | YES | 2624 | 0.24619 | 0.24487 | +0.00132 | +0.00272 | 0.294762 |
| F1 | 35_70__total | v639_ot | NO | 2630 | 0.24679 | 0.24544 | +0.00135 | +0.00277 | 0.294762 |
| F1 | 35_70__total | v639_ot | UNDER_TOTAL | 2630 | 0.24679 | 0.24544 | +0.00135 | +0.00277 | 0.294762 |
| F1 | 35_70__total | v639_ot | UNDER_ALT | 624 | 0.24489 | 0.24469 | +0.00021 | +0.00051 | 1.0 |
| F1 | 35_70__total | v639_ot | LOW_EVENT | 3973 | 0.24608 | 0.24469 | +0.00139 | +0.00288 | 0.357048 |
| F1 | 35_70__total | v639_ot | EDGE_POS | 1129 | 0.24724 | 0.24447 | +0.00277 | +0.00572 | 0.294762 |
| F1 | 35_70__total | v639_creative | ALL | 5254 | 0.24649 | 0.24621 | +0.00028 | +0.00053 | 1.0 |
| F1 | 35_70__total | v639_creative | YES | 2624 | 0.24619 | 0.24589 | +0.00030 | +0.00058 | 1.0 |
| F1 | 35_70__total | v639_creative | NO | 2630 | 0.24679 | 0.24653 | +0.00026 | +0.00049 | 1.0 |
| F1 | 35_70__total | v639_creative | UNDER_TOTAL | 2630 | 0.24679 | 0.24653 | +0.00026 | +0.00049 | 1.0 |
| F1 | 35_70__total | v639_creative | UNDER_ALT | 624 | 0.24489 | 0.24669 | -0.00179 | -0.00358 | 1.0 |
| F1 | 35_70__total | v639_creative | LOW_EVENT | 3973 | 0.24608 | 0.24637 | -0.00028 | -0.00061 | 1.0 |
| F1 | 35_70__total | v639_creative | EDGE_POS | 2107 | 0.24678 | 0.24656 | +0.00022 | +0.00040 | 1.0 |
| F1 | 35_70__spread | v639_pmf | ALL | 2746 | 0.23495 | 0.23788 | -0.00293 | -0.00679 | 1.0 |
| F1 | 35_70__spread | v639_pmf | YES | 1092 | 0.23786 | 0.24016 | -0.00230 | -0.00516 | 1.0 |
| F1 | 35_70__spread | v639_pmf | NO | 1654 | 0.23303 | 0.23637 | -0.00334 | -0.00787 | 1.0 |
| F1 | 35_70__spread | v639_pmf | DOG_PLUS15 | 1298 | 0.23937 | 0.24414 | -0.00476 | -0.01104 | 1.0 |
| F1 | 35_70__spread | v639_pmf | LOW_EVENT | 2059 | 0.23438 | 0.23817 | -0.00380 | -0.00845 | 1.0 |
| F1 | 35_70__spread | v639_pmf | EDGE_POS | 1649 | 0.23287 | 0.23625 | -0.00338 | -0.00795 | 1.0 |
| F1 | 35_70__spread | v639_tie | ALL | 2746 | 0.23495 | 0.23917 | -0.00422 | -0.00976 | 1.0 |
| F1 | 35_70__spread | v639_tie | YES | 1092 | 0.23786 | 0.24159 | -0.00373 | -0.00836 | 1.0 |
| F1 | 35_70__spread | v639_tie | NO | 1654 | 0.23303 | 0.23758 | -0.00455 | -0.01068 | 1.0 |
| F1 | 35_70__spread | v639_tie | DOG_PLUS15 | 1298 | 0.23937 | 0.24540 | -0.00602 | -0.01396 | 1.0 |
| F1 | 35_70__spread | v639_tie | LOW_EVENT | 2059 | 0.23438 | 0.23920 | -0.00482 | -0.01085 | 1.0 |
| F1 | 35_70__spread | v639_tie | EDGE_POS | 1625 | 0.23280 | 0.23746 | -0.00466 | -0.01092 | 1.0 |
| F1 | 35_70__spread | v639_ot | ALL | 2746 | 0.23495 | 0.23919 | -0.00424 | -0.00979 | 1.0 |
| F1 | 35_70__spread | v639_ot | YES | 1092 | 0.23786 | 0.24161 | -0.00375 | -0.00841 | 1.0 |
| F1 | 35_70__spread | v639_ot | NO | 1654 | 0.23303 | 0.23759 | -0.00456 | -0.01070 | 1.0 |
| F1 | 35_70__spread | v639_ot | DOG_PLUS15 | 1298 | 0.23937 | 0.24541 | -0.00604 | -0.01399 | 1.0 |
| F1 | 35_70__spread | v639_ot | LOW_EVENT | 2059 | 0.23438 | 0.23917 | -0.00479 | -0.01078 | 1.0 |
| F1 | 35_70__spread | v639_ot | EDGE_POS | 1623 | 0.23292 | 0.23762 | -0.00469 | -0.01099 | 1.0 |
| F1 | 35_70__spread | v639_creative | ALL | 2746 | 0.23495 | 0.23590 | -0.00095 | -0.00201 | 1.0 |
| F1 | 35_70__spread | v639_creative | YES | 1092 | 0.23786 | 0.23896 | -0.00110 | -0.00232 | 1.0 |
| F1 | 35_70__spread | v639_creative | NO | 1654 | 0.23303 | 0.23388 | -0.00085 | -0.00181 | 1.0 |
| F1 | 35_70__spread | v639_creative | DOG_PLUS15 | 1298 | 0.23937 | 0.24048 | -0.00111 | -0.00246 | 1.0 |
| F1 | 35_70__spread | v639_creative | LOW_EVENT | 2059 | 0.23438 | 0.23487 | -0.00049 | -0.00102 | 1.0 |
| F1 | 35_70__spread | v639_creative | EDGE_POS | 770 | 0.23252 | 0.23484 | -0.00232 | -0.00496 | 1.0 |
| F1 | 80_90__total | v639_pmf | ALL | 2639 | 0.13124 | 0.13118 | +0.00005 | +0.00037 | 1.0 |
| F1 | 80_90__total | v639_pmf | YES | 1321 | 0.12320 | 0.12294 | +0.00026 | +0.00121 | 1.0 |
| F1 | 80_90__total | v639_pmf | NO | 1318 | 0.13930 | 0.13945 | -0.00015 | -0.00046 | 1.0 |
| F1 | 80_90__total | v639_pmf | UNDER_TOTAL | 1318 | 0.13930 | 0.13945 | -0.00015 | -0.00046 | 1.0 |
| F1 | 80_90__total | v639_pmf | LOW_EVENT | 1997 | 0.13218 | 0.13223 | -0.00005 | -0.00010 | 1.0 |
| F1 | 80_90__total | v639_pmf | EDGE_POS | 7 | 0.01222 | 0.00365 | +0.00857 | +0.05454 | None |
| F1 | 80_90__total | v639_tie | ALL | 2639 | 0.13124 | 0.13115 | +0.00009 | +0.00049 | 1.0 |
| F1 | 80_90__total | v639_tie | YES | 1321 | 0.12320 | 0.12293 | +0.00027 | +0.00123 | 1.0 |
| F1 | 80_90__total | v639_tie | NO | 1318 | 0.13930 | 0.13938 | -0.00009 | -0.00024 | 1.0 |
| F1 | 80_90__total | v639_tie | UNDER_TOTAL | 1318 | 0.13930 | 0.13938 | -0.00009 | -0.00024 | 1.0 |
| F1 | 80_90__total | v639_tie | LOW_EVENT | 1997 | 0.13218 | 0.13220 | -0.00002 | +0.00000 | 1.0 |
| F1 | 80_90__total | v639_tie | EDGE_POS | 7 | 0.01222 | 0.00362 | +0.00860 | +0.05485 | None |
| F1 | 80_90__total | v639_ot | ALL | 2639 | 0.13124 | 0.13115 | +0.00009 | +0.00049 | 1.0 |
| F1 | 80_90__total | v639_ot | YES | 1321 | 0.12320 | 0.12293 | +0.00027 | +0.00123 | 1.0 |
| F1 | 80_90__total | v639_ot | NO | 1318 | 0.13930 | 0.13938 | -0.00009 | -0.00024 | 1.0 |
| F1 | 80_90__total | v639_ot | UNDER_TOTAL | 1318 | 0.13930 | 0.13938 | -0.00009 | -0.00024 | 1.0 |
| F1 | 80_90__total | v639_ot | LOW_EVENT | 1997 | 0.13218 | 0.13220 | -0.00002 | +0.00000 | 1.0 |
| F1 | 80_90__total | v639_ot | EDGE_POS | 7 | 0.01222 | 0.00362 | +0.00860 | +0.05486 | None |
| F1 | 80_90__total | v639_creative | ALL | 2639 | 0.13124 | 0.13191 | -0.00067 | -0.00261 | 1.0 |
| F1 | 80_90__total | v639_creative | YES | 1321 | 0.12320 | 0.12337 | -0.00018 | -0.00014 | 1.0 |
| F1 | 80_90__total | v639_creative | NO | 1318 | 0.13930 | 0.14046 | -0.00117 | -0.00508 | 1.0 |
| F1 | 80_90__total | v639_creative | UNDER_TOTAL | 1318 | 0.13930 | 0.14046 | -0.00117 | -0.00508 | 1.0 |
| F1 | 80_90__total | v639_creative | LOW_EVENT | 1997 | 0.13218 | 0.13319 | -0.00101 | -0.00401 | 1.0 |
| F1 | 80_90__total | v639_creative | EDGE_POS | 972 | 0.13966 | 0.14114 | -0.00149 | -0.00645 | 1.0 |
| F1 | 80_90__spread | v639_pmf | ALL | 1375 | 0.13212 | 0.13395 | -0.00184 | -0.00788 | 1.0 |
| F1 | 80_90__spread | v639_pmf | NO | 1375 | 0.13212 | 0.13395 | -0.00184 | -0.00788 | 1.0 |
| F1 | 80_90__spread | v639_pmf | LOW_EVENT | 1043 | 0.12749 | 0.12901 | -0.00152 | -0.00637 | 1.0 |
| F1 | 80_90__spread | v639_pmf | EDGE_POS | 1287 | 0.13315 | 0.13504 | -0.00189 | -0.00812 | 1.0 |

Best historical cells by dBrier (descriptive, n>=20):
- F2 35_70__spread v639_pmf LOW_EVENT n=979 dBrier=+0.00610 dLL=+0.01363 q=0.294762
- F2 35_70__spread v639_tie LOW_EVENT n=979 dBrier=+0.00429 dLL=+0.00934 q=0.505483
- F2 35_70__spread v639_ot LOW_EVENT n=979 dBrier=+0.00419 dLL=+0.00911 q=0.505483
- F2 35_70__total v639_pmf EDGE_POS n=683 dBrier=+0.00371 dLL=+0.00747 q=0.294762
- F2 35_70__total v639_tie EDGE_POS n=757 dBrier=+0.00342 dLL=+0.00691 q=0.294762
- F2 35_70__total v639_ot EDGE_POS n=758 dBrier=+0.00339 dLL=+0.00685 q=0.294762
- F2 35_70__spread v639_pmf YES n=891 dBrier=+0.00299 dLL=+0.00668 q=0.66283
- F1 35_70__total v639_tie EDGE_POS n=1129 dBrier=+0.00277 dLL=+0.00573 q=0.294762
- F1 35_70__total v639_ot EDGE_POS n=1129 dBrier=+0.00277 dLL=+0.00572 q=0.294762
- F2 35_70__spread v639_tie YES n=891 dBrier=+0.00273 dLL=+0.00595 q=0.59473

Best DOG_PLUS15 / UNDER_ALT / LOW_EVENT historical cells:
- F2 35_70__spread v639_pmf LOW_EVENT n=979 dBrier=+0.00610 dLL=+0.01363 q=0.294762
- F2 35_70__spread v639_tie LOW_EVENT n=979 dBrier=+0.00429 dLL=+0.00934 q=0.505483
- F2 35_70__spread v639_ot LOW_EVENT n=979 dBrier=+0.00419 dLL=+0.00911 q=0.505483
- F2 35_70__spread v639_pmf DOG_PLUS15 n=1312 dBrier=+0.00246 dLL=+0.00547 q=0.623199
- F2 35_70__spread v639_tie DOG_PLUS15 n=1312 dBrier=+0.00235 dLL=+0.00512 q=0.505483
- F2 35_70__spread v639_ot DOG_PLUS15 n=1312 dBrier=+0.00224 dLL=+0.00487 q=0.565635
- F1 35_70__total v639_tie LOW_EVENT n=3973 dBrier=+0.00139 dLL=+0.00288 q=0.357048
- F1 35_70__total v639_ot LOW_EVENT n=3973 dBrier=+0.00139 dLL=+0.00288 q=0.357048
- F1 35_70__total v639_pmf LOW_EVENT n=3973 dBrier=+0.00134 dLL=+0.00277 q=0.437721
- F2 35_70__total v639_creative LOW_EVENT n=2076 dBrier=+0.00117 dLL=+0.00233 q=1.0
- F2 35_70__total v639_creative UNDER_ALT n=743 dBrier=+0.00110 dLL=+0.00222 q=1.0
- F2 35_70__total v639_tie UNDER_ALT n=743 dBrier=+0.00078 dLL=+0.00161 q=0.505483
- F2 35_70__total v639_ot UNDER_ALT n=743 dBrier=+0.00078 dLL=+0.00161 q=0.505483
- F2 35_70__total v639_pmf UNDER_ALT n=743 dBrier=+0.00076 dLL=+0.00157 q=0.505483
- F2 35_70__total v639_tie LOW_EVENT n=2076 dBrier=+0.00040 dLL=+0.00081 q=1.0

## 5. F3 Dec-2026 Real Kalshi Ask Results (vs Kalshi mid + real ask execution)

| Band/Market | Model | Arm | n | dates | Taker ROI (ceil) | dBrier vs mid | dLogLoss vs mid | q_BH gid |
|---|---|---|---:|---:|---:|---:|---:|---:|
| 35_70__total | v639_pmf | ALL | 488 | 16 | -0.05806 | -0.00233 | -0.00463 | 1.0 |
| 35_70__total | v639_pmf | YES | 242 | 16 | +0.00476 | -0.00253 | -0.00509 | 1.0 |
| 35_70__total | v639_pmf | NO | 246 | 16 | -0.12371 | -0.00213 | -0.00419 | 1.0 |
| 35_70__total | v639_pmf | UNDER_TOTAL | 246 | 16 | -0.12371 | -0.00213 | -0.00419 | 1.0 |
| 35_70__total | v639_pmf | UNDER_ALT | 75 | 16 | -0.12033 | +0.00056 | +0.00111 | 1.0 |
| 35_70__total | v639_pmf | LOW_EVENT | 102 | 11 | -0.05433 | +0.00849 | +0.01779 | 1.0 |
| 35_70__total | v639_pmf | EDGE_POS | 72 | 15 | -0.13354 | -0.00910 | -0.01816 | 1.0 |
| 35_70__total | v639_tie | ALL | 488 | 16 | -0.05806 | -0.00249 | -0.00496 | 1.0 |
| 35_70__total | v639_tie | YES | 242 | 16 | +0.00476 | -0.00269 | -0.00541 | 1.0 |
| 35_70__total | v639_tie | NO | 246 | 16 | -0.12371 | -0.00229 | -0.00452 | 1.0 |
| 35_70__total | v639_tie | UNDER_TOTAL | 246 | 16 | -0.12371 | -0.00229 | -0.00452 | 1.0 |
| 35_70__total | v639_tie | UNDER_ALT | 75 | 16 | -0.12033 | +0.00061 | +0.00122 | 1.0 |
| 35_70__total | v639_tie | LOW_EVENT | 102 | 11 | -0.05433 | +0.00845 | +0.01771 | 1.0 |
| 35_70__total | v639_tie | EDGE_POS | 72 | 15 | -0.13354 | -0.00929 | -0.01858 | 1.0 |
| 35_70__total | v639_ot | ALL | 488 | 16 | -0.05806 | -0.00249 | -0.00496 | 1.0 |
| 35_70__total | v639_ot | YES | 242 | 16 | +0.00476 | -0.00268 | -0.00541 | 1.0 |
| 35_70__total | v639_ot | NO | 246 | 16 | -0.12371 | -0.00229 | -0.00452 | 1.0 |
| 35_70__total | v639_ot | UNDER_TOTAL | 246 | 16 | -0.12371 | -0.00229 | -0.00452 | 1.0 |
| 35_70__total | v639_ot | UNDER_ALT | 75 | 16 | -0.12033 | +0.00062 | +0.00124 | 1.0 |
| 35_70__total | v639_ot | LOW_EVENT | 102 | 11 | -0.05433 | +0.00845 | +0.01770 | 1.0 |
| 35_70__total | v639_ot | EDGE_POS | 72 | 15 | -0.13354 | -0.00929 | -0.01859 | 1.0 |
| 35_70__total | v639_creative | ALL | 488 | 16 | -0.05806 | -0.00426 | -0.00863 | 1.0 |
| 35_70__total | v639_creative | YES | 242 | 16 | +0.00476 | -0.00426 | -0.00861 | 1.0 |
| 35_70__total | v639_creative | NO | 246 | 16 | -0.12371 | -0.00426 | -0.00864 | 1.0 |
| 35_70__total | v639_creative | UNDER_TOTAL | 246 | 16 | -0.12371 | -0.00426 | -0.00864 | 1.0 |
| 35_70__total | v639_creative | UNDER_ALT | 75 | 16 | -0.12033 | +0.00167 | +0.00352 | 1.0 |
| 35_70__total | v639_creative | LOW_EVENT | 102 | 11 | -0.05433 | +0.01659 | +0.03541 | 1.0 |
| 35_70__total | v639_creative | EDGE_POS | 146 | 16 | -0.07805 | -0.00777 | -0.01580 | 1.0 |
| 35_70__spread | v639_pmf | ALL | 230 | 16 | -0.05315 | -0.00534 | -0.01116 | 1.0 |
| 35_70__spread | v639_pmf | YES | 101 | 16 | -0.00045 | -0.00506 | -0.01019 | 1.0 |
| 35_70__spread | v639_pmf | NO | 129 | 16 | -0.08156 | -0.00555 | -0.01192 | 1.0 |
| 35_70__spread | v639_pmf | DOG_PLUS15 | 106 | 16 | -0.09747 | -0.00659 | -0.01409 | 1.0 |
| 35_70__spread | v639_pmf | LOW_EVENT | 42 | 11 | -0.02003 | -0.00619 | -0.01283 | 1.0 |
| 35_70__spread | v639_pmf | EDGE_POS | 129 | 16 | -0.08156 | -0.00555 | -0.01192 | 1.0 |
| 35_70__spread | v639_tie | ALL | 230 | 16 | -0.05315 | -0.00279 | -0.00575 | 1.0 |
| 35_70__spread | v639_tie | YES | 101 | 16 | -0.00045 | -0.00225 | -0.00422 | 1.0 |
| 35_70__spread | v639_tie | NO | 129 | 16 | -0.08156 | -0.00322 | -0.00694 | 1.0 |
| 35_70__spread | v639_tie | DOG_PLUS15 | 106 | 16 | -0.09747 | -0.00404 | -0.00867 | 1.0 |
| 35_70__spread | v639_tie | LOW_EVENT | 42 | 11 | -0.02003 | -0.00389 | -0.00798 | 1.0 |
| 35_70__spread | v639_tie | EDGE_POS | 128 | 16 | -0.08732 | -0.00340 | -0.00731 | 1.0 |
| 35_70__spread | v639_ot | ALL | 230 | 16 | -0.05315 | -0.00240 | -0.00484 | 1.0 |
| 35_70__spread | v639_ot | YES | 101 | 16 | -0.00045 | -0.00183 | -0.00325 | 1.0 |
| 35_70__spread | v639_ot | NO | 129 | 16 | -0.08156 | -0.00285 | -0.00608 | 1.0 |
| 35_70__spread | v639_ot | DOG_PLUS15 | 106 | 16 | -0.09747 | -0.00377 | -0.00805 | 1.0 |
| 35_70__spread | v639_ot | LOW_EVENT | 42 | 11 | -0.02003 | -0.00373 | -0.00762 | 1.0 |
| 35_70__spread | v639_ot | EDGE_POS | 128 | 16 | -0.08732 | -0.00301 | -0.00641 | 1.0 |
| 35_70__spread | v639_creative | ALL | 230 | 16 | -0.05315 | -0.00491 | -0.01040 | 1.0 |
| 35_70__spread | v639_creative | YES | 101 | 16 | -0.00045 | -0.00596 | -0.01273 | 1.0 |
| 35_70__spread | v639_creative | NO | 129 | 16 | -0.08156 | -0.00409 | -0.00858 | 1.0 |
| 35_70__spread | v639_creative | DOG_PLUS15 | 106 | 16 | -0.09747 | -0.00470 | -0.00996 | 1.0 |
| 35_70__spread | v639_creative | LOW_EVENT | 42 | 11 | -0.02003 | -0.00783 | -0.01600 | 1.0 |
| 35_70__spread | v639_creative | EDGE_POS | 79 | 16 | -0.13295 | -0.00673 | -0.01420 | 1.0 |
| 80_90__total | v639_pmf | ALL | 257 | 16 | -0.00716 | -0.00087 | -0.00271 | 1.0 |
| 80_90__total | v639_pmf | YES | 151 | 16 | -0.01157 | -0.00043 | -0.00084 | 1.0 |
| 80_90__total | v639_pmf | NO | 106 | 16 | -0.00078 | -0.00150 | -0.00539 | 1.0 |
| 80_90__total | v639_pmf | UNDER_TOTAL | 106 | 16 | -0.00078 | -0.00150 | -0.00539 | 1.0 |
| 80_90__total | v639_pmf | LOW_EVENT | 54 | 11 | +0.01315 | +0.00124 | +0.00577 | 1.0 |
| 80_90__total | v639_pmf | EDGE_POS | 21 | 13 | +0.06443 | +0.00410 | +0.01532 | 1.0 |
| 80_90__total | v639_tie | ALL | 257 | 16 | -0.00716 | -0.00108 | -0.00346 | 1.0 |
| 80_90__total | v639_tie | YES | 151 | 16 | -0.01157 | -0.00058 | -0.00130 | 1.0 |
| 80_90__total | v639_tie | NO | 106 | 16 | -0.00078 | -0.00180 | -0.00652 | 1.0 |
| 80_90__total | v639_tie | UNDER_TOTAL | 106 | 16 | -0.00078 | -0.00180 | -0.00652 | 1.0 |
| 80_90__total | v639_tie | LOW_EVENT | 54 | 11 | +0.01315 | +0.00131 | +0.00601 | 1.0 |
| 80_90__total | v639_tie | EDGE_POS | 22 | 14 | +0.01713 | +0.00163 | +0.00546 | 1.0 |
| 80_90__total | v639_ot | ALL | 257 | 16 | -0.00716 | -0.00108 | -0.00346 | 1.0 |
| 80_90__total | v639_ot | YES | 151 | 16 | -0.01157 | -0.00058 | -0.00131 | 1.0 |
| 80_90__total | v639_ot | NO | 106 | 16 | -0.00078 | -0.00180 | -0.00653 | 1.0 |
| 80_90__total | v639_ot | UNDER_TOTAL | 106 | 16 | -0.00078 | -0.00180 | -0.00653 | 1.0 |
| 80_90__total | v639_ot | LOW_EVENT | 54 | 11 | +0.01315 | +0.00131 | +0.00601 | 1.0 |
| 80_90__total | v639_ot | EDGE_POS | 22 | 14 | +0.01713 | +0.00162 | +0.00542 | 1.0 |
| 80_90__total | v639_creative | ALL | 257 | 16 | -0.00716 | -0.00092 | -0.00387 | 1.0 |
| 80_90__total | v639_creative | YES | 151 | 16 | -0.01157 | -0.00035 | -0.00044 | 1.0 |
| 80_90__total | v639_creative | NO | 106 | 16 | -0.00078 | -0.00173 | -0.00876 | 1.0 |
| 80_90__total | v639_creative | UNDER_TOTAL | 106 | 16 | -0.00078 | -0.00173 | -0.00876 | 1.0 |
| 80_90__total | v639_creative | LOW_EVENT | 54 | 11 | +0.01315 | +0.00014 | +0.00301 | 1.0 |
| 80_90__total | v639_creative | EDGE_POS | 53 | 16 | -0.04972 | -0.00335 | -0.01415 | 1.0 |
| 80_90__spread | v639_pmf | ALL | 147 | 16 | -0.00016 | -0.00120 | -0.00644 | 1.0 |
| 80_90__spread | v639_pmf | NO | 147 | 16 | -0.00016 | -0.00120 | -0.00644 | 1.0 |
| 80_90__spread | v639_pmf | LOW_EVENT | 32 | 11 | -0.05144 | -0.00497 | -0.02754 | 1.0 |
| 80_90__spread | v639_pmf | EDGE_POS | 139 | 16 | -0.00101 | -0.00135 | -0.00718 | 1.0 |

Key F3 arms (DOG_PLUS15 / UNDER_ALT / LOW_EVENT):
- 80_90__total v639_pmf LOW_EVENT n=54 dates=11 roi=+0.01315 dBrier=+0.00124 q=1.0
- 80_90__total v639_tie LOW_EVENT n=54 dates=11 roi=+0.01315 dBrier=+0.00131 q=1.0
- 80_90__total v639_ot LOW_EVENT n=54 dates=11 roi=+0.01315 dBrier=+0.00131 q=1.0
- 80_90__total v639_creative LOW_EVENT n=54 dates=11 roi=+0.01315 dBrier=+0.00014 q=1.0
- 35_70__spread v639_pmf LOW_EVENT n=42 dates=11 roi=-0.02003 dBrier=-0.00619 q=1.0
- 35_70__spread v639_tie LOW_EVENT n=42 dates=11 roi=-0.02003 dBrier=-0.00389 q=1.0
- 35_70__spread v639_ot LOW_EVENT n=42 dates=11 roi=-0.02003 dBrier=-0.00373 q=1.0
- 35_70__spread v639_creative LOW_EVENT n=42 dates=11 roi=-0.02003 dBrier=-0.00783 q=1.0
- 80_90__spread v639_pmf LOW_EVENT n=32 dates=11 roi=-0.05144 dBrier=-0.00497 q=1.0
- 80_90__spread v639_tie LOW_EVENT n=32 dates=11 roi=-0.05144 dBrier=-0.00468 q=1.0
- 80_90__spread v639_ot LOW_EVENT n=32 dates=11 roi=-0.05144 dBrier=-0.00422 q=1.0
- 80_90__spread v639_creative LOW_EVENT n=32 dates=11 roi=-0.05144 dBrier=-0.00600 q=1.0
- 35_70__total v639_pmf LOW_EVENT n=102 dates=11 roi=-0.05433 dBrier=+0.00849 q=1.0
- 35_70__total v639_tie LOW_EVENT n=102 dates=11 roi=-0.05433 dBrier=+0.00845 q=1.0
- 35_70__total v639_ot LOW_EVENT n=102 dates=11 roi=-0.05433 dBrier=+0.00845 q=1.0
- 35_70__total v639_creative LOW_EVENT n=102 dates=11 roi=-0.05433 dBrier=+0.01659 q=1.0
- 35_70__spread v639_pmf DOG_PLUS15 n=106 dates=16 roi=-0.09747 dBrier=-0.00659 q=1.0
- 35_70__spread v639_tie DOG_PLUS15 n=106 dates=16 roi=-0.09747 dBrier=-0.00404 q=1.0
- 35_70__spread v639_ot DOG_PLUS15 n=106 dates=16 roi=-0.09747 dBrier=-0.00377 q=1.0
- 35_70__spread v639_creative DOG_PLUS15 n=106 dates=16 roi=-0.09747 dBrier=-0.00470 q=1.0

Best F3 cells by taker ROI (descriptive, n>=20):
- 80_90__total v639_pmf EDGE_POS n=21 dates=13 roi=+0.06443 dBrier=+0.00410 q=1.0
- 80_90__total v639_tie EDGE_POS n=22 dates=14 roi=+0.01713 dBrier=+0.00163 q=1.0
- 80_90__total v639_ot EDGE_POS n=22 dates=14 roi=+0.01713 dBrier=+0.00162 q=1.0
- 80_90__total v639_pmf LOW_EVENT n=54 dates=11 roi=+0.01315 dBrier=+0.00124 q=1.0
- 80_90__total v639_tie LOW_EVENT n=54 dates=11 roi=+0.01315 dBrier=+0.00131 q=1.0
- 80_90__total v639_ot LOW_EVENT n=54 dates=11 roi=+0.01315 dBrier=+0.00131 q=1.0
- 80_90__total v639_creative LOW_EVENT n=54 dates=11 roi=+0.01315 dBrier=+0.00014 q=1.0
- 35_70__total v639_pmf YES n=242 dates=16 roi=+0.00476 dBrier=-0.00253 q=1.0
- 35_70__total v639_tie YES n=242 dates=16 roi=+0.00476 dBrier=-0.00269 q=1.0
- 35_70__total v639_ot YES n=242 dates=16 roi=+0.00476 dBrier=-0.00268 q=1.0

## 6. Combo Diagnostics: Exact Joint vs Independent Product vs Gaussian Copula

Joint event = underdog +1.5 covers AND final total < alt line just below main.

| Fold | Model | n | obs joint | Exact Brier | Indep Brier | Copula Brier | Exact LL | Indep LL | Copula LL |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | v639_pmf | 1312 | 0.227134 | 0.172751 | 0.172749 | 0.17275 | 0.527192 | 0.52756 | 0.527564 |
| F1 | v639_tie | 1312 | 0.227134 | 0.172857 | 0.172897 | 0.172898 | 0.527398 | 0.527887 | 0.527891 |
| F1 | v639_ot | 1312 | 0.227134 | 0.172862 | 0.172894 | 0.172895 | 0.527403 | 0.527871 | 0.527875 |
| F1 | v639_creative | 1312 | 0.227134 | 0.172891 | 0.172933 | 0.172934 | 0.527469 | 0.527961 | 0.527965 |
| F2 | v639_pmf | 1312 | 0.22561 | 0.171527 | 0.170436 | 0.170483 | 0.524201 | 0.521523 | 0.52166 |
| F2 | v639_tie | 1312 | 0.22561 | 0.171329 | 0.170405 | 0.170442 | 0.523731 | 0.521424 | 0.521534 |
| F2 | v639_ot | 1312 | 0.22561 | 0.171364 | 0.170446 | 0.170482 | 0.523806 | 0.521518 | 0.521629 |
| F2 | v639_creative | 1312 | 0.22561 | 0.171403 | 0.170482 | 0.170518 | 0.523901 | 0.521606 | 0.521717 |
| F3 | v639_pmf | 118 | 0.228814 | 0.172571 | 0.172505 | 0.172573 | 0.526803 | 0.526452 | 0.526698 |
| F3 | v639_tie | 118 | 0.228814 | 0.172269 | 0.172253 | 0.172312 | 0.526078 | 0.525804 | 0.52603 |
| F3 | v639_ot | 118 | 0.228814 | 0.172203 | 0.172162 | 0.172221 | 0.525908 | 0.525548 | 0.525779 |
| F3 | v639_creative | 118 | 0.228814 | 0.172127 | 0.17208 | 0.172138 | 0.525709 | 0.525302 | 0.525533 |

## 7. Multiplicity & Inference

- Formal summary: {'n_tests': 811, 'n_q_bh_gid_le05': 0, 'n_q_bh_date_le05': 0, 'n_holm_gid_le05': 0, 'n_holm_date_le05': 0, 'n_q_fam_gid_le05': 0, 'n_sig_any': 0}
- B=2000 game-id and ET-date clustered bootstrap 95% CIs; BH and Holm applied across all formal cells and within family.

## 8. Maker Fill-Conditional Simulation (CoS-064 Guardrail 3)

- {"available": true, "source": "fbq404_work/shadow_sim.parquet", "n_rows_total": 9989, "n_rows_nhl": 564, "nhl_series_counts": {"KXNHLPTS": 564}, "panel_tickers": 1507, "overlap_rows_nhl_panel": 0, "overlap_rows_kxnhl_game_series": 0, "overlap_frac_nhl": 0.0, "target_series": ["KXNHLTOTAL", "KXNHLSPREAD"], "maker_claim": false, "note": "shadow_sim.parquet has zero KXNHLTOTAL/KXNHLSPREAD rows; zero overlap with this study's game-line panel. Fill-conditional maker_fill_simulator was run per CoS-064 Guardrail 3; no maker-priced ROI/EDGE claim is made.", "generic_shadow_cell": {"n": 9989, "n_fill": 1260, "fill_rate": 0.12613875262789068, "y_all": 0.5056562218440285, "y_fill": 0.526984126984127, "adverse_vs_all": 0.021327905140098524, "roi_fill_ceil": -0.009738565015733835, "roi_uncond_ceil": -0.002454857675528264, "p_roi_fill_pos_gid": 0.6441779110444777}}

## 9. Frozen Evaluator + Blind Recompute

- Frozen evaluator: {"preds_rows": 106, "variant": "FBQ639_F3_v639_creative_35_70_spread_DOG_PLUS15", "pcol": "p_v639_creative", "n_dates": 16, "metrics": {"n": 106, "n_priced": 106, "hit_rate": 0.5660377358490566, "roi_pre_fee": -0.07233354230539359, "roi_post_fee": -0.10190296359824388, "p_value_roi_post_fee_le0": 0.9035482258870565, "brier_model": 0.2444778847085585, "brier_market": 0.24016037735849058, "brier_skill_vs_market": -0.01797760062486553, "log_loss": 0.6822662332251052}}
- Blind recompute: {"result": "REPRO_OK_NO_EDGE", "tol": 0.01, "n_recomputed": 106, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-22)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 106, "claimed": 106.0, "units": "count", "recomputed": 106, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.5660377358490566, "claimed": 0.5660377358490566, "units": "fraction", "recomputed": 0.5660377358490566, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.1019029635

## 10. Limitations
- Historical F1/F2 panels have real-vig B1_market_close but NO Kalshi bid/ask mid; the strict dual-baseline (B1 AND Kalshi mid) gate is thus uncertifiable on F1/F2 (hist_dual_baseline_pass=False).
- F3 nhl_box JSONs have no OT/SO period flag, so regulation-tie labels are unavailable on F3; F3 evaluation covers fully settled final total/margin rung outcomes.
- Prior-season Moneypuck 5v5 team metrics have no 2022-23 cache, so F1 training relies on causal in-season rolling features; prior-5v5 features enter from F2/F3.
- Regulation-tie base rate in this sample is 22.1% overall (23.6% for closing totals <=5.5), below the 28-32% motivating prior; causal low-event features shift tie probability only modestly.
- shadow_sim.parquet has zero KXNHLTOTAL/KXNHLSPREAD rows; no maker-priced claim is made.

## 11. Artifacts
- Script: `research/freebuff_runs/fbq639_nhl_3v3_ot_skill_asymmetry_reg_tie_alt_spread_cushion.py`
- Report: `research/freebuff_runs/fbq639_nhl_3v3_ot_skill_asymmetry_reg_tie_alt_spread_cushion.md`
- Metrics: `research/freebuff_runs/fbq639_nhl_3v3_ot_skill_asymmetry_reg_tie_alt_spread_cushion.json`
- 5-line verified summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`
