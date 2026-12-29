# FBQ-783: Coach Timeout/Challenge Tendencies and Scoring Response After Stoppages

**Verdict: INCONCLUSIVE** (overall fixed primary split; EDGE=False, DEPLOYABLE_FIX=False). Available-fold verdict: **NO EDGE**.

## Strongest counterargument first
- Timeout and challenge timing is driven by game state (score margin, clock, opponent run size) and coaching style is confounded with team-season roster and opponent quality. Local PBP timeout/challenge events exist only for 2025-26 and 2026-27, so the fixed F1/F2 folds cannot be evaluated; the strongest claim here is only association in available seasons, not a causal or deployable edge.

## Hypothesis & fixed split
- H1: coaches differ persistently in calling timeouts to stop opponent runs and in challenge frequency; teams with run-stopping coaches allow smaller opponent runs, lowering total variance.
- H2: after a timeout the calling team scores on the next possession at a coach-dependent rate, shifting late-game player scoring.
- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 frozen 2025-26 fit -> 2026-27 YTD Dec-2026 real Kalshi player asks. **F1 and F2 are INCONCLUSIVE**: PBP timeout/challenge fields do not exist before 2025-26 (PBP games 2025-26=1,235; 2026-27 YTD=344), and substituting seasons is forbidden.
- Available evidence: S2526 = strict chronological within-2025-26 walk-forward (expanding strictly-prior coach tendencies, min 8 prior team games); F3 = frozen full-2025-26 coach tendencies evaluated on 2026-27 totals/team totals and Dec-2026 real Kalshi asks (17 raw ET dates / 13,519 NBA YES legs; featured matched rows below). Coach identity = team-season proxy (no coach-id field in local NBA tables).

## Guardrails & coverage
- Real-vig sources only: fs_nba_base nv_over/po consensus_main (spread <=0.05, min>0, Nov 28-29 excluded); translated_main_fair rows used=0 (audited fs_parlay_legs NBA price sources: {'translated_main_fair': 631421, 'consensus_main': 147886}); exact ceil taker fee ceil(7*p*(1-p))/100; DNP/scalar excluded.
- S2526 props eligible rows=20,774 games=383 dates=143 star_share=0.203 cut=2026-01-31 train_rows=11,849 test_rows=8,925 train/test gid overlap=0.
- F3 coverage: quote_time_log pregame ET dates=26, all-sport YES legs=28,629, YES dates=20, results_scalar_rows=387, coverage gate 15+ dates & 23k+ legs=True. F3 NBA props raw YES legs=13,519, matched=12,816 match_rate=0.948, featured=12,816, dates=16, games=104, star_share=0.214, dates=2026-12-03..2026-12-23.
- Totals panels: {'raw_rows': 1484, 's2526_eligible': 1043, 'f3_eligible': 326, 's2526_games': 1043, 'f3_games': 326, 's2526_dates': 146, 'f3_dates': 49, 'cut_date': '2026-01-30', 's2526_train_rows': 553, 's2526_test_rows': 490, 'train_gid_overlap': 0} (real-vig closing consensus totals from Odds API game_snapshots; no NBA Kalshi total/spread settlement tickers exist in results.jsonl, so F3 Kalshi-total baseline is unavailable and totals are secondary/residual only).

## S2526 within-season chronological walk-forward (vs real-vig close B1)
| Cell | n | dBrier | CI_gid | CI_date | q_BH | q_Holm | dLogLoss | q_LL |
|---|---:|---:|---|---|---:|---:|---:|---:|
| M_H1 | 8,925 | -0.00045 | [-0.00129,0.00034] | [-0.00127,0.00041] | 0.4999 | 1.0000 | -0.00096 | 0.4741 |
| M_H2 | 8,925 | -0.00030 | [-0.00103,0.00051] | [-0.00105,0.00043] | 0.6159 | 1.0000 | -0.00062 | 0.6043 |
| M_STAR | 8,925 | -0.00049 | [-0.00130,0.00031] | [-0.00133,0.00032] | 0.4462 | 1.0000 | -0.00100 | 0.4380 |
| M_CHAL | 8,925 | -0.00048 | [-0.00114,0.00018] | [-0.00113,0.00020] | 0.3285 | 1.0000 | -0.00099 | 0.3142 |
| M_COMBINED | 8,925 | -0.00086 | [-0.00188,0.00021] | [-0.00198,0.00021] | 0.2753 | 1.0000 | -0.00180 | 0.2560 |
| M_PLACEBO | 8,925 | -0.00436 | [-0.00579,-0.00300] | [-0.00568,-0.00306] | 0.0000 | 0.0000 | -0.00901 | 0.0000 |
| U_new_to_per_opp8run | 8,925 | -0.00045 | [-0.00113,0.00025] | [-0.00111,0.00024] | 0.3569 | 1.0000 | -0.00094 | 0.3515 |
| U_new_avg_run_before_to | 8,925 | -0.00026 | [-0.00097,0.00049] | [-0.00100,0.00051] | 0.6583 | 1.0000 | -0.00056 | 0.6261 |
| U_new_post_caller_next | 8,925 | -0.00043 | [-0.00112,0.00022] | [-0.00106,0.00021] | 0.3764 | 1.0000 | -0.00087 | 0.3694 |
| U_new_post_opp2_pts | 8,925 | -0.00038 | [-0.00102,0.00026] | [-0.00106,0.00033] | 0.4462 | 1.0000 | -0.00079 | 0.4958 |
| U_new_post_caller2_pts | 8,925 | -0.00027 | [-0.00095,0.00038] | [-0.00096,0.00040] | 0.6241 | 1.0000 | -0.00056 | 0.6043 |
| U_new_post_net2 | 8,925 | -0.00031 | [-0.00097,0.00033] | [-0.00100,0.00036] | 0.5432 | 1.0000 | -0.00066 | 0.5349 |
| U_new_challenge_rate | 8,925 | -0.00032 | [-0.00100,0.00031] | [-0.00099,0.00039] | 0.5539 | 1.0000 | -0.00067 | 0.5012 |
| U_new_challenge_overturn | 8,925 | -0.00046 | [-0.00113,0.00019] | [-0.00112,0.00022] | 0.3345 | 1.0000 | -0.00095 | 0.3142 |
| U_new_late_to_pg | 8,925 | -0.00026 | [-0.00102,0.00045] | [-0.00094,0.00046] | 0.6241 | 1.0000 | -0.00055 | 0.6283 |

## F3 Dec-2026 real Kalshi asks (vs Kalshi mid)
| Cell | n | dBrier | CI_gid | CI_date | q_BH | q_Holm | dLogLoss | q_LL |
|---|---:|---:|---|---|---:|---:|---:|---:|
| M_H1 | 12,816 | -0.00024 | [-0.00047,-0.00001] | [-0.00045,-0.00008] | 0.1422 | 1.0000 | -0.00083 | 0.1136 |
| M_H2 | 12,816 | -0.00026 | [-0.00049,-0.00002] | [-0.00048,0.00002] | 0.1775 | 1.0000 | -0.00083 | 0.1757 |
| M_STAR | 12,816 | -0.00042 | [-0.00067,-0.00018] | [-0.00071,-0.00013] | 0.0786 | 0.9450 | -0.00129 | 0.0681 |
| M_CHAL | 12,816 | -0.00018 | [-0.00040,0.00003] | [-0.00043,0.00005] | 0.2753 | 1.0000 | -0.00058 | 0.2403 |
| M_COMBINED | 12,816 | -0.00063 | [-0.00097,-0.00030] | [-0.00099,-0.00030] | 0.0000 | 0.0000 | -0.00194 | 0.0000 |
| M_PLACEBO | 12,816 | -0.00099 | [-0.00137,-0.00059] | [-0.00135,-0.00052] | 0.0000 | 0.0000 | -0.00309 | 0.0162 |
| U_new_to_per_opp8run | 12,816 | -0.00017 | [-0.00037,0.00003] | [-0.00036,-0.00001] | 0.2382 | 1.0000 | -0.00054 | 0.1844 |
| U_new_avg_run_before_to | 12,816 | -0.00022 | [-0.00044,-0.00001] | [-0.00043,-0.00004] | 0.1460 | 1.0000 | -0.00074 | 0.1007 |
| U_new_post_caller_next | 12,816 | -0.00015 | [-0.00033,0.00005] | [-0.00034,0.00005] | 0.3060 | 1.0000 | -0.00049 | 0.2454 |
| U_new_post_opp2_pts | 12,816 | -0.00008 | [-0.00027,0.00010] | [-0.00027,0.00012] | 0.5840 | 1.0000 | -0.00033 | 0.4380 |
| U_new_post_caller2_pts | 12,816 | -0.00020 | [-0.00037,-0.00002] | [-0.00040,0.00000] | 0.1549 | 1.0000 | -0.00061 | 0.1635 |
| U_new_post_net2 | 12,816 | -0.00015 | [-0.00034,0.00005] | [-0.00032,0.00001] | 0.2753 | 1.0000 | -0.00048 | 0.2119 |
| U_new_challenge_rate | 12,816 | -0.00016 | [-0.00039,0.00006] | [-0.00038,0.00004] | 0.3173 | 1.0000 | -0.00051 | 0.2560 |
| U_new_challenge_overturn | 12,816 | -0.00018 | [-0.00036,0.00001] | [-0.00039,0.00002] | 0.2309 | 1.0000 | -0.00059 | 0.1635 |
| U_new_late_to_pg | 12,816 | -0.00023 | [-0.00043,-0.00001] | [-0.00044,-0.00001] | 0.1418 | 1.0000 | -0.00078 | 0.1126 |

## New stoppage variables (strict WF OOS, pooled ALL scope)
| Candidate | S2526 dBrier (q) | F3 dBrier (q) |
|---|---:|---:|
| U_new_to_per_opp8run | -0.00045 (0.3569) | -0.00017 (0.2382) |
| U_new_avg_run_before_to | -0.00026 (0.6583) | -0.00022 (0.1460) |
| U_new_post_caller_next | -0.00043 (0.3764) | -0.00015 (0.3060) |
| U_new_post_opp2_pts | -0.00038 (0.4462) | -0.00008 (0.5840) |
| U_new_post_caller2_pts | -0.00027 (0.6241) | -0.00020 (0.1549) |
| U_new_post_net2 | -0.00031 (0.5432) | -0.00015 (0.2753) |
| U_new_challenge_rate | -0.00032 (0.5539) | -0.00016 (0.3173) |
| U_new_challenge_overturn | -0.00046 (0.3345) | -0.00018 (0.2309) |
| U_new_late_to_pg | -0.00026 (0.6241) | -0.00023 (0.1418) |

## Totals/team-totals residuals and H1/H2 mechanisms
| Cell | n | dImprove | CI_gid | CI_date | p | q_BH |
|---|---:|---:|---|---|---:|---:|
| S2526|resid_total_game|ALL | 490 | -7.85211 | [-17.0695,2.0417] | [-16.3138,0.1432] | 0.1130 | 0.2260 |
| S2526|resid_team_total|ALL | 980 | -2.98937 | [-4.7214,-1.2006] | [-4.5356,-1.5147] | 0.0000 | 0.0000 |
| S2526|resid_team_total|HOME | 490 | -2.25619 | [-4.4340,0.1062] | [-4.7595,0.1210] | 0.0640 | 0.1431 |
| S2526|resid_team_total|AWAY | 490 | -3.72255 | [-6.1949,-1.2655] | [-5.8085,-1.5786] | 0.0020 | 0.0127 |
| F3|resid_total_game|ALL | 326 | -4.33275 | [-11.3872,2.6100] | [-10.8542,2.5708] | 0.2270 | 0.3514 |
| F3|resid_team_total|ALL | 652 | -1.51400 | [-2.8541,0.0036] | [-3.1729,0.1903] | 0.0810 | 0.1710 |
| F3|resid_team_total|HOME | 326 | -0.54479 | [-2.5342,1.6174] | [-2.8688,1.9196] | 0.6610 | 0.7849 |
| F3|resid_team_total|AWAY | 326 | -2.48321 | [-4.3558,-0.5372] | [-4.3074,-0.5891] | 0.0090 | 0.0427 |
| 2025-26|persistence|to_pg | 30 | 0.67664 | NA | NA | 0.0000 | 0.0005 |
| 2025-26|persistence|to_per_opp8run | 30 | 0.22534 | NA | NA | 0.2312 | 0.3514 |
| 2025-26|persistence|avg_run_before_to | 30 | 0.34279 | NA | NA | 0.0637 | 0.1431 |
| 2025-26|persistence|challenges_pg | 30 | 0.83668 | NA | NA | 0.0000 | 0.0000 |
| 2025-26|persistence|challenge_overturn_rate | 30 | 0.07037 | NA | NA | 0.7117 | 0.8123 |
| 2025-26|persistence|post_caller_next_rate | 30 | 0.38148 | NA | NA | 0.0375 | 0.1188 |
| 2025-26|persistence|post_opp2_pts | 30 | 0.37063 | NA | NA | 0.0438 | 0.1188 |
| 2025-26|persistence|post_net2 | 30 | 0.45590 | NA | NA | 0.0113 | 0.0479 |
| 2025-26|persistence|late_to_pg | 30 | 0.57876 | NA | NA | 0.0008 | 0.0077 |
| 2026-27|persistence|to_pg | 30 | 0.54250 | NA | NA | 0.0020 | 0.0127 |
| 2026-27|persistence|to_per_opp8run | 30 | 0.04732 | NA | NA | 0.8039 | 0.8256 |
| 2026-27|persistence|avg_run_before_to | 30 | 0.14597 | NA | NA | 0.4415 | 0.5785 |
| 2026-27|persistence|challenges_pg | 30 | 0.43034 | NA | NA | 0.0176 | 0.0669 |
| 2026-27|persistence|challenge_overturn_rate | 30 | -0.06654 | NA | NA | 0.7268 | 0.8123 |
| 2026-27|persistence|post_caller_next_rate | 30 | -0.06064 | NA | NA | 0.7502 | 0.8145 |
| 2026-27|persistence|post_opp2_pts | 30 | 0.10088 | NA | NA | 0.5958 | 0.7303 |
| 2026-27|persistence|post_net2 | 30 | 0.01342 | NA | NA | 0.9439 | 0.9439 |
| 2026-27|persistence|late_to_pg | 30 | 0.37289 | NA | NA | 0.0424 | 0.1188 |
| S2526|timeout_events|post_caller_next|ALL | 4823 | 0.00019 | [-0.0003,0.0006] | [-0.0003,0.0006] | 0.4030 | 0.5469 |
| F3|timeout_events|post_caller_next|ALL | 3743 | 0.00016 | [-0.0003,0.0006] | [-0.0002,0.0006] | 0.4840 | 0.6131 |
| S2526|timeout_events|post_caller2_pts|ALL | 4641 | 0.00572 | [0.0005,0.0107] | [0.0010,0.0103] | 0.0330 | 0.1140 |
| F3|timeout_events|post_caller2_pts|ALL | 3570 | -0.00083 | [-0.0064,0.0047] | [-0.0064,0.0044] | 0.7850 | 0.8256 |
| S2526|timeout_events|post_opp2_pts|ALL | 4632 | 0.00300 | [0.0010,0.0050] | [0.0012,0.0049] | 0.0040 | 0.0217 |
| F3|timeout_events|post_opp2_pts|ALL | 3557 | 0.00137 | [-0.0018,0.0044] | [-0.0016,0.0043] | 0.3730 | 0.5250 |
| S2526|timeout_events|post_net2|ALL | 4530 | 0.00483 | [-0.0022,0.0117] | [-0.0005,0.0101] | 0.1780 | 0.3075 |
| F3|timeout_events|post_net2|ALL | 3456 | 0.00499 | [-0.0027,0.0124] | [-0.0026,0.0121] | 0.1980 | 0.3271 |
| S2526|pbp_player_late|ALL|ALL | 10174 | 0.00549 | [-0.0001,0.0115] | [-0.0002,0.0109] | 0.0600 | 0.1431 |
| S2526|pbp_player_late|STAR|ALL | 1286 | 0.02019 | [-0.0213,0.0601] | [-0.0197,0.0604] | 0.3240 | 0.4735 |
| F3|pbp_player_late|ALL|ALL | 6758 | -0.00773 | [-0.0164,0.0007] | [-0.0193,0.0024] | 0.1270 | 0.2298 |
| F3|pbp_player_late|STAR|ALL | 921 | -0.05177 | [-0.1096,0.0036] | [-0.1251,0.0152] | 0.1270 | 0.2298 |

## Taker ROI at real asks (EDGE_SELECT: p_model > ask+fee; >=50 bets)
| Cell | n | ROI | CI_gid | CI_date | staked$ | PnL$ |
|---|---:|---:|---|---|---:|---:|
| S2526|nba_props_2526_wf|M_H1|ALL|POOLED|ROI | 108 | -0.1983 | [-0.3798,-0.0178] | [-0.3754,-0.0088] | $57.38 | $-11.38 |
| S2526|nba_props_2526_wf|M_H1|ALL|ast|ROI | 55 | -0.1827 | [-0.4352,0.1000] | [-0.4177,0.0755] | $29.37 | $-5.37 |
| S2526|nba_props_2526_wf|M_H2|ALL|POOLED|ROI | 149 | -0.1495 | [-0.2898,-0.0103] | [-0.2869,-0.0055] | $79.95 | $-11.95 |
| S2526|nba_props_2526_wf|M_H2|ALL|tpm|ROI | 87 | -0.1985 | [-0.3898,-0.0033] | [-0.4148,0.0124] | $46.16 | $-9.16 |
| S2526|nba_props_2526_wf|M_STAR|ALL|POOLED|ROI | 194 | -0.0995 | [-0.2242,0.0231] | [-0.2419,0.0418] | $104.39 | $-10.39 |
| S2526|nba_props_2526_wf|M_STAR|STAR|POOLED|ROI | 55 | -0.1568 | [-0.4238,0.0892] | [-0.4114,0.0947] | $29.65 | $-4.65 |
| S2526|nba_props_2526_wf|M_STAR|ALL|reb|ROI | 50 | 0.1259 | [-0.0761,0.3384] | [-0.1053,0.3493] | $27.53 | $3.47 |
| S2526|nba_props_2526_wf|M_STAR|ALL|tpm|ROI | 81 | -0.2460 | [-0.4492,-0.0304] | [-0.4524,-0.0411] | $42.44 | $-10.44 |
| S2526|nba_props_2526_wf|M_CHAL|ALL|POOLED|ROI | 57 | -0.1234 | [-0.3771,0.1755] | [-0.3582,0.1377] | $29.66 | $-3.66 |
| S2526|nba_props_2526_wf|M_COMBINED|ALL|POOLED|ROI | 200 | -0.1220 | [-0.2218,-0.0129] | [-0.2334,-0.0013] | $108.20 | $-13.20 |
| S2526|nba_props_2526_wf|M_COMBINED|ALL|ast|ROI | 85 | -0.1084 | [-0.2273,0.0201] | [-0.2225,0.0153] | $45.99 | $-4.99 |
| S2526|nba_props_2526_wf|M_COMBINED|ALL|tpm|ROI | 55 | -0.2127 | [-0.4597,0.0520] | [-0.4447,0.0782] | $29.21 | $-6.21 |
| F3|f3_nba_props_dec2026|M_STAR|ALL|POOLED|ROI | 132 | -0.1677 | [-0.3503,0.0163] | [-0.3502,-0.0220] | $40.85 | $-6.85 |
| F3|f3_nba_props_dec2026|M_STAR|STAR|POOLED|ROI | 85 | -0.1415 | [-0.3391,0.0504] | [-0.3899,0.0306] | $31.45 | $-4.45 |
| F3|f3_nba_props_dec2026|M_STAR|ALL|tpm|ROI | 52 | -0.2901 | [-0.7087,0.2049] | [-0.6792,0.1285] | $9.86 | $-2.86 |
| F3|f3_nba_props_dec2026|M_COMBINED|ALL|POOLED|ROI | 298 | -0.1480 | [-0.2702,-0.0134] | [-0.2560,-0.0404] | $103.29 | $-15.29 |
| F3|f3_nba_props_dec2026|M_COMBINED|STAR|POOLED|ROI | 136 | 0.0092 | [-0.1801,0.1894] | [-0.1118,0.1339] | $55.49 | $0.51 |
| F3|f3_nba_props_dec2026|M_COMBINED|STAR_PTS|POOLED|ROI | 64 | 0.0244 | [-0.2698,0.3643] | [-0.1923,0.3252] | $25.38 | $0.62 |
| F3|f3_nba_props_dec2026|M_COMBINED|ALL|ast|ROI | 67 | -0.0181 | [-0.2162,0.1650] | [-0.1975,0.1482] | $31.57 | $-0.57 |
| F3|f3_nba_props_dec2026|M_COMBINED|ALL|pts|ROI | 124 | -0.1495 | [-0.3105,0.0368] | [-0.2927,0.0257] | $49.38 | $-7.38 |
| F3|f3_nba_props_dec2026|M_COMBINED|ALL|tpm|ROI | 98 | -0.3347 | [-0.6662,0.0934] | [-0.6267,0.0472] | $19.54 | $-6.54 |

## Multiplicity & gates
- Formal score tests=146, BH<=0.05=9, Holm<=0.05=5, logloss BH<=0.05=12; ROI tests=38, ROI BH<=0.05=0, ROI Holm<=0.05=0; residual/mechanism tests=38, BH<=0.05=9.
- Gates: coverage=True, F3 panel dates=True, F3 gate=True, fixed folds={'F1': 'INCONCLUSIVE (no 2023-24 PBP timeout/challenge source)', 'F2': 'INCONCLUSIVE (no 2024-25 PBP timeout/challenge source)'}, score_pass=[], roi_pass=[], available_folds_verdict=NO EDGE.
- Frozen verification: ran=True frozen_returncode=0 metrics_n=12816 brier=0.1357797637467206 log_loss=0.4342410478011547 roi_post_fee=-0.08515971412856488 blind_result=REPRO_OK_NO_EDGE reproduction_ok=True temp_deleted=True. Frozen baseline is real ask (YES legs), not Kalshi mid; dual-baseline gate is computed in the tables above.

## Artifacts & hygiene
- Script: `research/freebuff_runs/fbq783_env_coach_timeout_challenge_stoppage_response.py`; metrics: `fbq783_env_coach_timeout_challenge_stoppage_response.json`; report: `fbq783_env_coach_timeout_challenge_stoppage_response.md`.
- Primary OOS predictions: `fbq783_env_coach_timeout_challenge_stoppage_response_preds.csv` rows=21741 by_fold={'F3': 12816, 'S2526': 8925}; deleted_after_frozen=True (non-winner disk hygiene; intermediate cache/work dir removed=True).
- Read-only parquet/pkl/jsonl inputs; zero SQLite writes; no live wiring/API/bets/secrets; no git commit or push. No maker-ROI claim.
