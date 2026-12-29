# FBQ-761: Referee Crews, Physicality and Foul-Bonus Regimes

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False, fail_closed=True).

## Hypothesis & design
- H1: high-prior-foul crews raise free-throw attempts mainly for high-driving / high-FTA players against teams that reach the bonus early (crew foul rate x player FTA/drive rate x opponent FTA-allowed/bonus-early).
- H2: a player's first-quarter foul disrupts minutes more under crews that keep calling fouls, lowering second-half production (player prior Q1-foul rate x crew Q1->Q4 continuation; in-game Q1 foul x continuation direct mechanism on PBP points).
- H3: opponents with high prior contact and turnover-forcing rates amplify crew-specific foul effects on star minutes (crew foul rate x opponent PF / turnover-forcing x star).
- Fixed split: strict season-by-season chronological walk-forward F1 (train 2023-24 -> test 2024-25), F2 (train 2023-24+2024-25 -> test 2025-26), F3 (frozen 2025-26 fit evaluated on Dec-2026 real Kalshi asks). Zero game overlap; no Nov 28-29 rows.
- Candidate discovery (5 families, tested separately with strict WF OOS + global BH/Holm): coach/rotation microstructure (`new_rot_depth`), scheme/shot-diet geometry (`new_scheme_fta_rate`, `new_player_ft_rate`, PBP `new_pbp_drive_per36`, `new_pbp_team_drive_share`), opportunity quality/hidden box-score luck (`new_opp_luck`), schedule/fatigue/physicality micro-contexts (`new_sched_load`, PBP `new_pbp_q1_foul_rate`, `new_pbp_crew_early`, `new_pbp_crew_cont`, `new_pbp_opp_bonus`), market microstructure (`new_mkt_dispersion`, F3 `f3_mkt_spread`).

## Guardrails & coverage
- Historical F1/F2 panel: NBA rows=73,734 (seasons={'2023-24': 24651, '2024-25': 25219, '2025-26': 23864}), games=1,297, dates=476, real-vig consensus_main only (0 translated_main_fair rows; audited against fs_parlay_legs); spread<=0.05; Nov 28-29 excluded; exact ceil taker fees; DNP/scalar excluded.
- F1/F2 feature coverage: crew_known=0.994, pbp_crew=0.320, pbp_player_q1_foul=0.317, h2h_nonzero=0.886; pre-fold gid overlap={'gid_overlap_F1': 0, 'gid_overlap_F2': 0}.
- F3 quote_time_log pregame ET dates=25, valid YES legs=28,629, YES dates=20, results rows=31,540, scalar rows=387, coverage gate 15+ dates & 23k+ legs=True; price source: real Kalshi asks joined to results.jsonl; ET slate dates; spread<=0.05; scalar/DNP excluded.
- F3 NBA props: featured=13,516/13,519 match=1.000, dates=17, games=109, main=5,221, crew_known_share=0.793 (14 ET dates), pbp_crew_known_share=0.793 (14 ET dates), pbp_q1foul_share=0.791, active_rates={'star': 0.4766203018644569, 'team_late': 0.9482095294465819, 'team_elim': 0.3134063332346848, 'crew_known': 0.7927641313998224}.
- PBP/ESPN audit: {'summary_games': 1579, 'player_pbp_rows': 32477, 'team_pbp_rows': 3158, 'espn_team_games': 598, 'pbp_date_min': '2025-10-21', 'pbp_date_max': '2026-12-25', 'q4_swallow_mean': 1.3499437055801844, 'bonus_early_mean': 0.14151304867184966}.

## F1/F2 hypothesis & combined models (vs B1_market_close real-vig fair)
| Cell | n | dBrier | CI_gid | CI_date | q_BH | q_Holm | dLogLoss | q_BH_LL |
|---|---:|---:|---|---|---:|---:|---:|---:|
| F1 / NBA / M_PARENT / ALL | 25,219 | -0.00158 | [-0.00222,-0.00095] | [-0.00221,-0.00088] | 0.0000 | 0.0000 | -0.00326 | 0.0000 |
| F1 / NBA / M_CREW / ALL | 25,219 | -0.00072 | [-0.00117,-0.00027] | [-0.00119,-0.00022] | 0.0154 | 1.0000 | -0.00147 | 0.0203 |
| F1 / NBA / M_H1 / ALL | 25,219 | -0.00076 | [-0.00122,-0.00030] | [-0.00124,-0.00031] | 0.0154 | 1.0000 | -0.00157 | 0.0057 |
| F1 / NBA / M_H3 / ALL | 25,219 | -0.00095 | [-0.00145,-0.00047] | [-0.00152,-0.00044] | 0.0000 | 0.0000 | -0.00204 | 0.0000 |
| F1 / NBA / M_NEW / ALL | 25,219 | -0.00197 | [-0.00277,-0.00121] | [-0.00270,-0.00124] | 0.0000 | 0.0000 | -0.00484 | 0.0000 |
| F1 / NBA / M_H1H3 / ALL | 25,219 | -0.00133 | [-0.00185,-0.00086] | [-0.00191,-0.00075] | 0.0000 | 0.0000 | -0.00285 | 0.0000 |
| F1 / NBA / M_COMBINED / ALL | 25,219 | -0.00548 | [-0.00670,-0.00432] | [-0.00666,-0.00436] | 0.0000 | 0.0000 | -0.01339 | 0.0000 |
| F1 / NBA / M_CREATIVE / ALL | 25,219 | -0.00566 | [-0.00706,-0.00436] | [-0.00690,-0.00448] | 0.0000 | 0.0000 | -0.01464 | 0.0000 |
| F1 / NBA / M_PLACEBO / ALL | 25,219 | -0.00260 | [-0.00322,-0.00196] | [-0.00324,-0.00196] | 0.0000 | 0.0000 | -0.00535 | 0.0000 |
| F1 / NBA / U_ROT_DEPTH / ALL | 25,219 | -0.00007 | [-0.00041,0.00026] | [-0.00041,0.00027] | 0.8722 | 1.0000 | -0.00012 | 0.9192 |
| F1 / NBA / U_SCHEME_FTA / ALL | 25,219 | 0.00006 | [-0.00025,0.00039] | [-0.00030,0.00042] | 0.8912 | 1.0000 | 0.00014 | 0.8912 |
| F1 / NBA / U_PLAYER_FT_RATE / ALL | 25,219 | 0.00004 | [-0.00027,0.00036] | [-0.00028,0.00040] | 1.0000 | 1.0000 | 0.00010 | 0.9428 |
| F1 / NBA / U_OPP_LUCK / ALL | 25,219 | 0.00007 | [-0.00026,0.00038] | [-0.00028,0.00040] | 0.8828 | 1.0000 | 0.00015 | 0.8625 |
| F1 / NBA / U_SCHED_LOAD / ALL | 25,219 | 0.00006 | [-0.00026,0.00038] | [-0.00026,0.00040] | 0.8859 | 1.0000 | 0.00015 | 0.8828 |
| F1 / NBA / U_MKT_DISPERSION / ALL | 25,219 | -0.00164 | [-0.00241,-0.00096] | [-0.00234,-0.00095] | 0.0000 | 0.0000 | -0.00398 | 0.0000 |
| F2 / NBA / M_PARENT / ALL | 23,864 | -0.00052 | [-0.00105,-0.00003] | [-0.00105,-0.00002] | 0.1648 | 1.0000 | -0.00108 | 0.2052 |
| F2 / NBA / M_CREW / ALL | 23,864 | 0.00010 | [-0.00027,0.00046] | [-0.00028,0.00048] | 0.8158 | 1.0000 | 0.00020 | 0.8441 |
| F2 / NBA / M_H1 / ALL | 23,864 | 0.00016 | [-0.00016,0.00049] | [-0.00016,0.00048] | 0.5577 | 1.0000 | 0.00033 | 0.5370 |
| F2 / NBA / M_H3 / ALL | 23,864 | 0.00023 | [-0.00013,0.00058] | [-0.00011,0.00056] | 0.4386 | 1.0000 | 0.00047 | 0.4383 |
| F2 / NBA / M_NEW / ALL | 23,864 | 0.00016 | [-0.00018,0.00052] | [-0.00022,0.00053] | 0.6220 | 1.0000 | 0.00032 | 0.6183 |
| F2 / NBA / M_H1H3 / ALL | 23,864 | 0.00021 | [-0.00014,0.00057] | [-0.00013,0.00053] | 0.4819 | 1.0000 | 0.00044 | 0.4892 |
| F2 / NBA / M_COMBINED / ALL | 23,864 | -0.00057 | [-0.00112,-0.00003] | [-0.00116,0.00001] | 0.1810 | 1.0000 | -0.00119 | 0.1978 |
| F2 / NBA / M_CREATIVE / ALL | 23,864 | -0.00071 | [-0.00128,-0.00014] | [-0.00133,-0.00011] | 0.0987 | 1.0000 | -0.00148 | 0.0825 |
| F2 / NBA / M_PLACEBO / ALL | 23,864 | -0.00076 | [-0.00125,-0.00030] | [-0.00124,-0.00026] | 0.0154 | 1.0000 | -0.00157 | 0.0298 |
| F2 / NBA / U_ROT_DEPTH / ALL | 23,864 | 0.00015 | [-0.00014,0.00044] | [-0.00013,0.00042] | 0.5362 | 1.0000 | 0.00032 | 0.5431 |
| F2 / NBA / U_SCHEME_FTA / ALL | 23,864 | 0.00022 | [-0.00014,0.00056] | [-0.00015,0.00058] | 0.4538 | 1.0000 | 0.00046 | 0.4535 |
| F2 / NBA / U_PLAYER_FT_RATE / ALL | 23,864 | 0.00016 | [-0.00015,0.00047] | [-0.00015,0.00047] | 0.5362 | 1.0000 | 0.00033 | 0.5362 |
| F2 / NBA / U_OPP_LUCK / ALL | 23,864 | 0.00017 | [-0.00014,0.00048] | [-0.00013,0.00048] | 0.5098 | 1.0000 | 0.00036 | 0.5032 |
| F2 / NBA / U_SCHED_LOAD / ALL | 23,864 | 0.00018 | [-0.00013,0.00048] | [-0.00012,0.00048] | 0.4892 | 1.0000 | 0.00038 | 0.4892 |
| F2 / NBA / U_MKT_DISPERSION / ALL | 23,864 | 0.00018 | [-0.00014,0.00047] | [-0.00011,0.00046] | 0.5048 | 1.0000 | 0.00036 | 0.4892 |

### F1/F2 vs parent FBQ-737 M_COMBINED baseline (ALL scopes)
| Cell | n | dBrier_vs_parent | CI_gid | CI_date | p | q_BH | q_Holm | dLL_vs_parent |
|---|---:|---:|---|---|---:|---:|---:|---:|
| F1 / NBA / M_CREW / ALL | 25,219 | 0.00085 | [0.00042,0.00126] | [0.00047,0.00123] | 0.0000 | 0.0000 | 0.0000 | 0.00179 |
| F1 / NBA / M_H1 / ALL | 25,219 | 0.00081 | [0.00022,0.00134] | [0.00023,0.00135] | 0.0070 | 0.0298 | 1.0000 | 0.00169 |
| F1 / NBA / M_H3 / ALL | 25,219 | 0.00063 | [0.00006,0.00123] | [0.00003,0.00119] | 0.0380 | 0.2171 | 1.0000 | 0.00122 |
| F1 / NBA / M_NEW / ALL | 25,219 | -0.00039 | [-0.00129,0.00045] | [-0.00129,0.00046] | 0.3790 | 0.3642 | 1.0000 | -0.00158 |
| F1 / NBA / M_H1H3 / ALL | 25,219 | 0.00024 | [-0.00036,0.00081] | [-0.00036,0.00082] | 0.4460 | 0.7508 | 1.0000 | 0.00041 |
| F1 / NBA / M_COMBINED / ALL | 25,219 | -0.00390 | [-0.00499,-0.00290] | [-0.00487,-0.00295] | 0.0000 | 0.0000 | 0.0000 | -0.01013 |
| F1 / NBA / M_CREATIVE / ALL | 25,219 | -0.00408 | [-0.00537,-0.00296] | [-0.00524,-0.00304] | 0.0000 | 0.0000 | 0.0000 | -0.01138 |
| F2 / NBA / M_CREW / ALL | 23,864 | 0.00062 | [0.00033,0.00092] | [0.00033,0.00094] | 0.0000 | 0.0000 | 0.0000 | 0.00128 |
| F2 / NBA / M_H1 / ALL | 23,864 | 0.00068 | [0.00033,0.00100] | [0.00034,0.00102] | 0.0000 | 0.0000 | 0.0000 | 0.00141 |
| F2 / NBA / M_H3 / ALL | 23,864 | 0.00075 | [0.00040,0.00108] | [0.00041,0.00111] | 0.0000 | 0.0000 | 0.0000 | 0.00155 |
| F2 / NBA / M_NEW / ALL | 23,864 | 0.00068 | [0.00033,0.00103] | [0.00034,0.00103] | 0.0010 | 0.0000 | 0.0000 | 0.00140 |
| F2 / NBA / M_H1H3 / ALL | 23,864 | 0.00073 | [0.00037,0.00108] | [0.00039,0.00109] | 0.0010 | 0.0000 | 0.0000 | 0.00152 |
| F2 / NBA / M_COMBINED / ALL | 23,864 | -0.00005 | [-0.00021,0.00012] | [-0.00022,0.00013] | 0.5670 | 0.7277 | 1.0000 | -0.00011 |
| F2 / NBA / M_CREATIVE / ALL | 23,864 | -0.00019 | [-0.00039,0.00001] | [-0.00040,0.00001] | 0.0620 | 0.2330 | 1.0000 | -0.00040 |
| F2H2 / NBA / M_H2 / ALL | 12,629 | 0.00198 | [0.00129,0.00267] | [0.00127,0.00269] | 0.0000 | 0.0000 | 0.0000 | 0.00414 |
| F2H2 / NBA / M_H1PBP / ALL | 12,629 | 0.00128 | [0.00051,0.00197] | [0.00052,0.00204] | 0.0000 | 0.0000 | 0.0000 | 0.00271 |
| F2H2 / NBA / M_NEWPBP / ALL | 12,629 | 0.00170 | [0.00093,0.00242] | [0.00098,0.00246] | 0.0000 | 0.0000 | 0.0000 | 0.00355 |
| F2H2 / NBA / M_COMBINED_PBP / ALL | 12,629 | -0.00208 | [-0.00282,-0.00135] | [-0.00278,-0.00139] | 0.0000 | 0.0000 | 0.0000 | -0.00442 |
| F2H2 / NBA / M_COMBINED / ALL | 12,629 | -0.00131 | [-0.00180,-0.00081] | [-0.00184,-0.00079] | 0.0000 | 0.0000 | 0.0000 | -0.00276 |

## New candidate-variable discovery (strict WF OOS, F1/F2 + F3)
| Candidate | Family | F1 dBrier (q) | F2 dBrier (q) | F3 dBrier (q) |
|---|---|---:|---:|---:|
| U_ROT_DEPTH | coach_rotation | -0.00007 (0.8722) | 0.00015 (0.5362) | -0.00013 (0.5362) |
| U_SCHEME_FTA | scheme_shot_diet | 0.00006 (0.8912) | 0.00022 (0.4538) | -0.00005 (0.8571) |
| U_PLAYER_FT_RATE | scheme_shot_diet | 0.00004 (1.0000) | 0.00016 (0.5362) | -0.00010 (0.6434) |
| U_OPP_LUCK | opportunity_luck | 0.00007 (0.8828) | 0.00017 (0.5098) | -0.00010 (0.6434) |
| U_SCHED_LOAD | schedule_fatigue | 0.00006 (0.8859) | 0.00018 (0.4892) | -0.00007 (0.7527) |
| U_MKT_DISPERSION | market_microstructure | -0.00164 (0.0000) | 0.00018 (0.5048) | -0.00007 (0.7675) |
| U_PBP_DRIVE36 | scheme_shot_diet_pbp | NA | NA | -0.00012 (0.5809) |
| U_PBP_TEAM_DRIVE | scheme_shot_diet_pbp | NA | NA | -0.00008 (0.7221) |
| U_PBP_Q1_FOUL | physicality_pbp | NA | NA | -0.00006 (0.8643) |
| U_PBP_CREW_EARLY | physicality_pbp | NA | NA | -0.00005 (0.8306) |
| U_PBP_CREW_CONT | physicality_pbp | NA | NA | -0.00006 (0.8019) |
| U_PBP_OPP_BONUS | physicality_pbp | NA | NA | -0.00007 (0.8036) |

## H2 / PBP 2025-26 internal chronological WF (Oct-Dec train -> Jan-Apr test)
| Cell | n | dBrier | CI_gid | CI_date | q_BH | q_Holm | dLogLoss | q_BH_LL |
|---|---:|---:|---|---|---:|---:|---:|---:|
| F2H2 / NBA / M_PARENT / ALL | 12,629 | -0.00236 | [-0.00324,-0.00148] | [-0.00338,-0.00138] | 0.0000 | 0.0000 | -0.00494 | 0.0000 |
| F2H2 / NBA / M_H2 / ALL | 12,629 | -0.00038 | [-0.00092,0.00016] | [-0.00094,0.00018] | 0.4014 | 1.0000 | -0.00080 | 0.4055 |
| F2H2 / NBA / M_H1PBP / ALL | 12,629 | -0.00108 | [-0.00171,-0.00041] | [-0.00180,-0.00039] | 0.0109 | 0.7780 | -0.00224 | 0.0057 |
| F2H2 / NBA / M_NEWPBP / ALL | 12,629 | -0.00066 | [-0.00123,-0.00007] | [-0.00130,-0.00003] | 0.1388 | 1.0000 | -0.00139 | 0.1573 |
| F2H2 / NBA / M_COMBINED_PBP / ALL | 12,629 | -0.00444 | [-0.00567,-0.00331] | [-0.00574,-0.00313] | 0.0000 | 0.0000 | -0.00936 | 0.0000 |
| F2H2 / NBA / M_COMBINED / ALL | 12,629 | -0.00367 | [-0.00466,-0.00271] | [-0.00487,-0.00251] | 0.0000 | 0.0000 | -0.00771 | 0.0000 |
| F2H2 / NBA / U_PBP_DRIVE36 / ALL | 12,629 | -0.00046 | [-0.00099,0.00008] | [-0.00101,0.00007] | 0.2561 | 1.0000 | -0.00096 | 0.2506 |
| F2H2 / NBA / U_PBP_TEAM_DRIVE / ALL | 12,629 | -0.00052 | [-0.00103,0.00000] | [-0.00112,0.00002] | 0.2145 | 1.0000 | -0.00109 | 0.2154 |
| F2H2 / NBA / U_PBP_Q1_FOUL / ALL | 12,629 | -0.00041 | [-0.00091,0.00012] | [-0.00095,0.00021] | 0.3795 | 1.0000 | -0.00085 | 0.3757 |
| F2H2 / NBA / U_PBP_CREW_EARLY / ALL | 12,629 | -0.00044 | [-0.00101,0.00013] | [-0.00108,0.00018] | 0.3826 | 1.0000 | -0.00094 | 0.3642 |
| F2H2 / NBA / U_PBP_CREW_CONT / ALL | 12,629 | -0.00045 | [-0.00101,0.00006] | [-0.00101,0.00010] | 0.2940 | 1.0000 | -0.00095 | 0.2721 |
| F2H2 / NBA / U_PBP_OPP_BONUS / ALL | 12,629 | -0.00040 | [-0.00092,0.00010] | [-0.00094,0.00016] | 0.3521 | 1.0000 | -0.00084 | 0.3546 |

- H2 F1/F2 primary gate note: INCONCLUSIVE for the strict F1/F2 score gate because local PBP first-quarter/foul-continuation features start in 2025-26 (slim summaries), so 2023-24/2024-25 training folds have no PBP feature coverage; H2 is tested via the 2025-26 internal chronological WF above and via the frozen prior-season F3 evaluation below.

## Direct mechanism diagnostics (OOS)
- H1 actual FTA: {"F1": {"coefs": {"crew_foul_mean": -0.004904086726568587, "crew_fta_mean": 0.007737323804341916, "h1_crew_x_drive": -0.1295162047123414, "h1_crew_x_oppbonus": -0.039606524551630405, "h1_threeway": 0.0031928461471727805, "opp_fta_allowed_mean": 0.1814533520035495, "player_fta_per36": 1.5703317900349887}, "high_exposure_fta_mean": 4.847264076130055, "high_minus_low_fta": 3.866137985725614, "low_exposure_fta_mean": 0.9811260904044409, "n": 25219, "oos_corr": 0.5451074313677791}, "F2": {"coefs": {"crew_foul_mean": 0.050397633530127266, "crew_fta_mean": -0.02827028250017984, "h1_crew_x_drive": -0.13040704330819725, "h1_crew_x_oppbonus": -0.03111602649355449, "h1_threeway": -0.02238525330699261, "opp_fta_allowed_mean": 0.17830395633173987, "player_fta_per36": 1.543184682473537}, "high_exposure_fta_mean": 5.275561515253101, "high_minus_low_fta": 4.088836741535367, "low_exposure_fta_mean": 1.1867247737177338, "n": 23864, "oos_corr": 0.551751176991043}}
- H3 actual minutes: {"F1": {"coefs": {"crew_foul_mean": 0.0010024204585455674, "h3_crew_x_oppcontact_x_star": 0.07921564822353855, "h3_crew_x_opptov_x_star": 0.1576422208146786, "h3_oppcontact_x_opptov_star": 0.06959926217785162, "opp_pf_mean": 0.016103267540410585, "opp_tov_forced_mean": 0.04557068436987375, "star": 3.8895396230070154}, "high_exposure_min_mean": 33.067248215701824, "high_minus_low_min": 11.284536082474226, "low_exposure_min_mean": 21.782712133227598, "n": 25219, "oos_corr": 0.5549583344764655}, "F2": {"coefs": {"crew_foul_mean": -0.030457232301247254, "h3_crew_x_oppcontact_x_star": 0.0544567846070142, "h3_crew_x_opptov_x_star": 0.10811309315024903, "h3_oppcontact_x_opptov_star": 0.012338893834447284, "opp_pf_mean": -0.0036549889520994805, "opp_tov_forced_mean": 0.03553863237070186, "star": 3.866229466670906}, "high_exposure_min_mean": 32.66610794502179, "high_minus_low_min": 11.370432450553135, "low_exposure_min_mean": 21.295675494468657, "n": 23864, "oos_corr": 0.5432636550759861}}
- H2 in-game Q1 foul x crew continuation -> second-half PBP points: {"coefs": {"crew_pbp_cont": 0.056975666484621816, "q1_foul_2p": 0.13478050601660907, "q1_fouls": -0.060463426674151624}, "cut_date": "2026-01-07", "mean_h2pts_q1foul0_lo_cont": 6.20925925925926, "mean_h2pts_q1foul_ge2_hi_cont": 5.466666666666667, "n_test": 3451, "n_train": 2935, "oos_corr": 0.4920684318637191}

## Historical real-vig taker ROI (exact ceil fees, $1 stake)
| Cell | n | ROI | CI_gid | CI_date | q_BH | q_Holm | Staked_$ | PnL_$ |
|---|---:|---:|---|---|---:|---:|---:|---:|
| ROI / F1 / NBA / M_PARENT / ALL_YES | 25,219 | -0.1262 | [-0.1378,-0.1145] | [-0.1367,-0.1148] | 1.0000 | 1.0000 | 13771.44 | -1737.44 |
| ROI / F1 / NBA / M_PARENT / EDGE_SELECT | 1,324 | -0.1248 | [-0.1718,-0.0789] | [-0.1672,-0.0833] | 1.0000 | 1.0000 | 711.88 | -88.88 |
| ROI / F1 / NBA / M_CREW / ALL_YES | 25,219 | -0.1262 | [-0.1377,-0.1141] | [-0.1369,-0.1152] | 1.0000 | 1.0000 | 13771.44 | -1737.44 |
| ROI / F1 / NBA / M_CREW / EDGE_SELECT | 350 | -0.0996 | [-0.1926,0.0017] | [-0.1926,-0.0082] | 1.0000 | 1.0000 | 186.59 | -18.59 |
| ROI / F1 / NBA / M_H1 / ALL_YES | 25,219 | -0.1262 | [-0.1381,-0.1149] | [-0.1373,-0.1148] | 1.0000 | 1.0000 | 13771.44 | -1737.44 |
| ROI / F1 / NBA / M_H1 / EDGE_SELECT | 537 | -0.0917 | [-0.1696,-0.0076] | [-0.1678,-0.0131] | 1.0000 | 1.0000 | 285.14 | -26.14 |
| ROI / F1 / NBA / M_H3 / ALL_YES | 25,219 | -0.1262 | [-0.1388,-0.1142] | [-0.1373,-0.1143] | 1.0000 | 1.0000 | 13771.44 | -1737.44 |
| ROI / F1 / NBA / M_H3 / EDGE_SELECT | 900 | -0.0889 | [-0.1480,-0.0339] | [-0.1460,-0.0300] | 1.0000 | 1.0000 | 482.94 | -42.94 |
| ROI / F1 / NBA / M_NEW / ALL_YES | 25,219 | -0.1262 | [-0.1377,-0.1150] | [-0.1371,-0.1147] | 1.0000 | 1.0000 | 13771.44 | -1737.44 |
| ROI / F1 / NBA / M_NEW / EDGE_SELECT | 559 | -0.1182 | [-0.1899,-0.0417] | [-0.1926,-0.0362] | 1.0000 | 1.0000 | 309.58 | -36.58 |
| ROI / F1 / NBA / M_H1H3 / ALL_YES | 25,219 | -0.1262 | [-0.1381,-0.1147] | [-0.1372,-0.1143] | 1.0000 | 1.0000 | 13771.44 | -1737.44 |
| ROI / F1 / NBA / M_H1H3 / EDGE_SELECT | 1,568 | -0.0638 | [-0.1117,-0.0180] | [-0.1064,-0.0194] | 1.0000 | 1.0000 | 847.05 | -54.05 |
| ROI / F1 / NBA / M_COMBINED / ALL_YES | 25,219 | -0.1262 | [-0.1373,-0.1143] | [-0.1376,-0.1150] | 1.0000 | 1.0000 | 13771.44 | -1737.44 |
| ROI / F1 / NBA / M_COMBINED / EDGE_SELECT | 3,396 | -0.1159 | [-0.1438,-0.0870] | [-0.1419,-0.0879] | 1.0000 | 1.0000 | 1851.67 | -214.67 |
| ROI / F1 / NBA / M_CREATIVE / ALL_YES | 25,219 | -0.1262 | [-0.1371,-0.1142] | [-0.1371,-0.1153] | 1.0000 | 1.0000 | 13771.44 | -1737.44 |
| ROI / F1 / NBA / M_CREATIVE / EDGE_SELECT | 3,421 | -0.1073 | [-0.1368,-0.0780] | [-0.1362,-0.0788] | 1.0000 | 1.0000 | 1869.69 | -200.69 |
| ROI / F1 / NBA / M_PLACEBO / ALL_YES | 25,219 | -0.1262 | [-0.1378,-0.1136] | [-0.1371,-0.1150] | 1.0000 | 1.0000 | 13771.44 | -1737.44 |
| ROI / F1 / NBA / M_PLACEBO / EDGE_SELECT | 3,121 | -0.1249 | [-0.1578,-0.0926] | [-0.1568,-0.0930] | 1.0000 | 1.0000 | 1691.23 | -211.23 |
| ROI / F2 / NBA / M_PARENT / ALL_YES | 23,864 | -0.1278 | [-0.1403,-0.1145] | [-0.1401,-0.1161] | 1.0000 | 1.0000 | 13034.66 | -1665.66 |
| ROI / F2 / NBA / M_PARENT / EDGE_SELECT | 618 | -0.0840 | [-0.1525,-0.0125] | [-0.1538,-0.0131] | 1.0000 | 1.0000 | 335.14 | -28.14 |
| ROI / F2 / NBA / M_CREW / ALL_YES | 23,864 | -0.1278 | [-0.1401,-0.1144] | [-0.1400,-0.1148] | 1.0000 | 1.0000 | 13034.66 | -1665.66 |
| ROI / F2 / NBA / M_CREW / EDGE_SELECT | 76 | -0.2438 | [-0.4298,-0.0554] | [-0.4313,-0.0503] | 1.0000 | 1.0000 | 40.99 | -9.99 |
| ROI / F2 / NBA / M_H1 / ALL_YES | 23,864 | -0.1278 | [-0.1400,-0.1142] | [-0.1402,-0.1155] | 1.0000 | 1.0000 | 13034.66 | -1665.66 |
| ROI / F2 / NBA / M_H3 / ALL_YES | 23,864 | -0.1278 | [-0.1411,-0.1159] | [-0.1406,-0.1153] | 1.0000 | 1.0000 | 13034.66 | -1665.66 |
| ROI / F2 / NBA / M_NEW / ALL_YES | 23,864 | -0.1278 | [-0.1415,-0.1155] | [-0.1406,-0.1141] | 1.0000 | 1.0000 | 13034.66 | -1665.66 |
| ROI / F2 / NBA / M_H1H3 / ALL_YES | 23,864 | -0.1278 | [-0.1401,-0.1151] | [-0.1399,-0.1145] | 1.0000 | 1.0000 | 13034.66 | -1665.66 |
| ROI / F2 / NBA / M_H1H3 / EDGE_SELECT | 50 | -0.0752 | [-0.3421,0.1954] | [-0.3141,0.1575] | 0.8912 | 1.0000 | 27.03 | -2.03 |
| ROI / F2 / NBA / M_COMBINED / ALL_YES | 23,864 | -0.1278 | [-0.1409,-0.1149] | [-0.1400,-0.1160] | 1.0000 | 1.0000 | 13034.66 | -1665.66 |
| ROI / F2 / NBA / M_COMBINED / EDGE_SELECT | 586 | -0.0917 | [-0.1645,-0.0187] | [-0.1716,-0.0140] | 1.0000 | 1.0000 | 318.19 | -29.19 |
| ROI / F2 / NBA / M_CREATIVE / ALL_YES | 23,864 | -0.1278 | [-0.1410,-0.1150] | [-0.1396,-0.1152] | 1.0000 | 1.0000 | 13034.66 | -1665.66 |
| ROI / F2 / NBA / M_CREATIVE / EDGE_SELECT | 634 | -0.0856 | [-0.1565,-0.0177] | [-0.1582,-0.0123] | 1.0000 | 1.0000 | 344.48 | -29.48 |
| ROI / F2 / NBA / M_PLACEBO / ALL_YES | 23,864 | -0.1278 | [-0.1400,-0.1155] | [-0.1405,-0.1151] | 1.0000 | 1.0000 | 13034.66 | -1665.66 |
| ROI / F2 / NBA / M_PLACEBO / EDGE_SELECT | 792 | -0.1452 | [-0.2070,-0.0817] | [-0.2125,-0.0802] | 1.0000 | 1.0000 | 432.85 | -62.85 |
| ROI / F2H2 / NBA / M_H2 / ALL_YES | 12,629 | -0.1339 | [-0.1514,-0.1171] | [-0.1517,-0.1169] | 1.0000 | 1.0000 | 6895.25 | -923.25 |
| ROI / F2H2 / NBA / M_H2 / EDGE_SELECT | 163 | -0.1860 | [-0.3211,-0.0480] | [-0.3375,-0.0313] | 1.0000 | 1.0000 | 84.76 | -15.76 |
| ROI / F2H2 / NBA / M_COMBINED_PBP / ALL_YES | 12,629 | -0.1339 | [-0.1511,-0.1174] | [-0.1520,-0.1164] | 1.0000 | 1.0000 | 6895.25 | -923.25 |
| ROI / F2H2 / NBA / M_COMBINED_PBP / EDGE_SELECT | 1,776 | -0.1367 | [-0.1815,-0.0946] | [-0.1817,-0.0898] | 1.0000 | 1.0000 | 959.08 | -131.08 |
| ROI / F2H2 / NBA / M_COMBINED / ALL_YES | 12,629 | -0.1339 | [-0.1509,-0.1168] | [-0.1519,-0.1158] | 1.0000 | 1.0000 | 6895.25 | -923.25 |
| ROI / F2H2 / NBA / M_COMBINED / EDGE_SELECT | 1,799 | -0.1545 | [-0.1971,-0.1131] | [-0.1962,-0.1149] | 1.0000 | 1.0000 | 973.36 | -150.36 |

## F3 Dec-2026 real Kalshi score cells (vs Kalshi mid)
| Cell | n | dates | dBrier | CI_gid | CI_date | q_BH | q_Holm | dLogLoss | q_BH_LL |
|---|---:|---:|---:|---|---|---:|---:|---:|---:|
| F3 / NBA / M_PARENT / ALL | 13,516 | 17 | -0.00031 | [-0.00079,0.00013] | [-0.00071,0.00011] | 0.3892 | 1.0000 | -0.00126 | 0.2641 |
| F3 / NBA / M_PARENT / MAIN | 5,221 | 17 | -0.00023 | [-0.00104,0.00059] | [-0.00109,0.00077] | 0.8483 | 1.0000 | -0.00099 | 0.6438 |
| F3 / NBA / M_CREW / ALL | 13,516 | 17 | -0.00017 | [-0.00044,0.00008] | [-0.00036,0.00005] | 0.4276 | 1.0000 | -0.00063 | 0.3695 |
| F3 / NBA / M_CREW / MAIN | 5,221 | 17 | -0.00027 | [-0.00073,0.00017] | [-0.00077,0.00023] | 0.5205 | 1.0000 | -0.00082 | 0.4014 |
| F3 / NBA / M_H1 / ALL | 13,516 | 17 | -0.00011 | [-0.00036,0.00015] | [-0.00031,0.00011] | 0.6442 | 1.0000 | -0.00050 | 0.5032 |
| F3 / NBA / M_H1 / MAIN | 5,221 | 17 | -0.00022 | [-0.00066,0.00022] | [-0.00073,0.00026] | 0.6226 | 1.0000 | -0.00068 | 0.4928 |
| F3 / NBA / M_H3 / ALL | 13,516 | 17 | -0.00014 | [-0.00044,0.00017] | [-0.00036,0.00007] | 0.5957 | 1.0000 | -0.00058 | 0.4928 |
| F3 / NBA / M_H3 / MAIN | 5,221 | 17 | -0.00020 | [-0.00078,0.00037] | [-0.00062,0.00023] | 0.6623 | 1.0000 | -0.00067 | 0.5896 |
| F3 / NBA / M_NEW / ALL | 13,516 | 17 | -0.00017 | [-0.00042,0.00010] | [-0.00036,0.00002] | 0.4534 | 1.0000 | -0.00070 | 0.3262 |
| F3 / NBA / M_NEW / MAIN | 5,221 | 17 | -0.00035 | [-0.00080,0.00012] | [-0.00079,0.00011] | 0.3642 | 1.0000 | -0.00107 | 0.2492 |
| F3 / NBA / M_H1H3 / ALL | 13,516 | 17 | -0.00015 | [-0.00053,0.00022] | [-0.00047,0.00014] | 0.6497 | 1.0000 | -0.00065 | 0.5048 |
| F3 / NBA / M_H1H3 / MAIN | 5,221 | 17 | -0.00021 | [-0.00093,0.00046] | [-0.00087,0.00049] | 0.7858 | 1.0000 | -0.00067 | 0.6497 |
| F3 / NBA / M_COMBINED / ALL | 13,516 | 17 | -0.00040 | [-0.00095,0.00017] | [-0.00099,0.00017] | 0.4055 | 1.0000 | -0.00163 | 0.2330 |
| F3 / NBA / M_COMBINED / MAIN | 5,221 | 17 | -0.00025 | [-0.00131,0.00081] | [-0.00154,0.00105] | 0.8912 | 1.0000 | -0.00105 | 0.7073 |
| F3 / NBA / M_CREATIVE / ALL | 13,516 | 17 | -0.00041 | [-0.00099,0.00017] | [-0.00108,0.00019] | 0.4058 | 1.0000 | -0.00170 | 0.2329 |
| F3 / NBA / M_CREATIVE / MAIN | 5,221 | 17 | -0.00025 | [-0.00125,0.00077] | [-0.00152,0.00109] | 0.8912 | 1.0000 | -0.00104 | 0.7094 |
| F3 / NBA / M_H2 / ALL | 13,516 | 17 | -0.00002 | [-0.00026,0.00020] | [-0.00018,0.00012] | 1.0000 | 1.0000 | -0.00020 | 0.8107 |
| F3 / NBA / M_H2 / MAIN | 5,221 | 17 | 0.00000 | [-0.00040,0.00042] | [-0.00033,0.00032] | 1.0000 | 1.0000 | -0.00006 | 1.0000 |
| F3 / NBA / M_H1PBP / ALL | 13,516 | 17 | -0.00011 | [-0.00038,0.00016] | [-0.00034,0.00013] | 0.6434 | 1.0000 | -0.00050 | 0.5083 |
| F3 / NBA / M_H1PBP / MAIN | 5,221 | 17 | -0.00019 | [-0.00064,0.00027] | [-0.00075,0.00036] | 0.7427 | 1.0000 | -0.00059 | 0.6434 |
| F3 / NBA / M_NEWPBP / ALL | 13,516 | 17 | -0.00009 | [-0.00038,0.00022] | [-0.00037,0.00020] | 0.7920 | 1.0000 | -0.00056 | 0.4892 |
| F3 / NBA / M_NEWPBP / MAIN | 5,221 | 17 | -0.00014 | [-0.00066,0.00038] | [-0.00075,0.00041] | 0.8556 | 1.0000 | -0.00063 | 0.6130 |
| F3 / NBA / M_COMBINED_PBP / ALL | 13,516 | 17 | -0.00041 | [-0.00103,0.00019] | [-0.00115,0.00023] | 0.4386 | 1.0000 | -0.00180 | 0.2330 |
| F3 / NBA / M_COMBINED_PBP / MAIN | 5,221 | 17 | -0.00022 | [-0.00140,0.00090] | [-0.00172,0.00125] | 0.9452 | 1.0000 | -0.00095 | 0.7920 |
| F3 / NBA / M_PLACEBO / ALL | 13,516 | 17 | -0.00163 | [-0.00228,-0.00094] | [-0.00229,-0.00100] | 0.0000 | 0.0000 | -0.00492 | 0.0000 |
| F3 / NBA / M_PLACEBO / MAIN | 5,221 | 17 | -0.00240 | [-0.00361,-0.00111] | [-0.00358,-0.00117] | 0.0000 | 0.0000 | -0.00587 | 0.0057 |
| F3 / NBA / M_F3_MKT / ALL | 13,516 | 17 | -0.00017 | [-0.00044,0.00009] | [-0.00035,0.00001] | 0.4055 | 1.0000 | -0.00070 | 0.3330 |
| F3 / NBA / M_F3_MKT / MAIN | 5,221 | 17 | -0.00035 | [-0.00083,0.00011] | [-0.00079,0.00011] | 0.3521 | 1.0000 | -0.00107 | 0.2548 |
| F3 / NBA / U_ROT_DEPTH / ALL | 13,516 | 17 | -0.00013 | [-0.00040,0.00013] | [-0.00032,0.00006] | 0.5362 | 1.0000 | -0.00059 | 0.4055 |
| F3 / NBA / U_SCHEME_FTA / ALL | 13,516 | 17 | -0.00005 | [-0.00029,0.00019] | [-0.00027,0.00018] | 0.8571 | 1.0000 | -0.00033 | 0.6130 |
| F3 / NBA / U_PLAYER_FT_RATE / ALL | 13,516 | 17 | -0.00010 | [-0.00034,0.00016] | [-0.00030,0.00013] | 0.6434 | 1.0000 | -0.00048 | 0.5098 |
| F3 / NBA / U_OPP_LUCK / ALL | 13,516 | 17 | -0.00010 | [-0.00033,0.00015] | [-0.00029,0.00013] | 0.6434 | 1.0000 | -0.00046 | 0.4538 |
| F3 / NBA / U_SCHED_LOAD / ALL | 13,516 | 17 | -0.00007 | [-0.00032,0.00018] | [-0.00027,0.00017] | 0.7527 | 1.0000 | -0.00039 | 0.5607 |
| F3 / NBA / U_MKT_DISPERSION / ALL | 13,516 | 17 | -0.00007 | [-0.00031,0.00016] | [-0.00028,0.00018] | 0.7675 | 1.0000 | -0.00039 | 0.5621 |
| F3 / NBA / U_PBP_DRIVE36 / ALL | 13,516 | 17 | -0.00012 | [-0.00039,0.00013] | [-0.00035,0.00013] | 0.5809 | 1.0000 | -0.00063 | 0.3589 |
| F3 / NBA / U_PBP_TEAM_DRIVE / ALL | 13,516 | 17 | -0.00008 | [-0.00033,0.00017] | [-0.00029,0.00014] | 0.7221 | 1.0000 | -0.00044 | 0.5321 |
| F3 / NBA / U_PBP_Q1_FOUL / ALL | 13,516 | 17 | -0.00006 | [-0.00029,0.00020] | [-0.00026,0.00018] | 0.8643 | 1.0000 | -0.00035 | 0.5993 |
| F3 / NBA / U_PBP_CREW_EARLY / ALL | 13,516 | 17 | -0.00005 | [-0.00032,0.00021] | [-0.00026,0.00021] | 0.8306 | 1.0000 | -0.00035 | 0.6329 |
| F3 / NBA / U_PBP_CREW_CONT / ALL | 13,516 | 17 | -0.00006 | [-0.00030,0.00019] | [-0.00026,0.00017] | 0.8019 | 1.0000 | -0.00033 | 0.6130 |
| F3 / NBA / U_PBP_OPP_BONUS / ALL | 13,516 | 17 | -0.00007 | [-0.00033,0.00020] | [-0.00030,0.00021] | 0.8036 | 1.0000 | -0.00038 | 0.6329 |

## F3 real-ask taker ROI (exact ceil fees, $1 stake, both sides)
| Cell | n | ROI | CI_gid | CI_date | q_BH | q_Holm | mean_ask | Staked_$ | PnL_$ |
|---|---:|---:|---|---|---:|---:|---:|---:|---:|
| ROI / F3 / NBA / M_PARENT / ALL_YES | 13,516 | -0.0554 | [-0.0758,-0.0345] | [-0.0731,-0.0368] | 1.0000 | 1.0000 | 0.4037 | 5654.22 | -313.22 |
| ROI / F3 / NBA / M_PARENT / EDGE_BEST_SIDE | 4,206 | -0.0312 | [-0.0502,-0.0114] | [-0.0443,-0.0186] | 1.0000 | 1.0000 | 0.6923 | 2975.71 | -92.71 |
| ROI / F3 / NBA / M_PARENT / EDGE_YES | 941 | -0.0378 | [-0.0843,0.0055] | [-0.0665,-0.0043] | 1.0000 | 1.0000 | 0.6430 | 619.39 | -23.39 |
| ROI / F3 / NBA / M_CREW / ALL_YES | 13,516 | -0.0554 | [-0.0753,-0.0352] | [-0.0733,-0.0351] | 1.0000 | 1.0000 | 0.4037 | 5654.22 | -313.22 |
| ROI / F3 / NBA / M_CREW / EDGE_BEST_SIDE | 1,475 | -0.0397 | [-0.0770,-0.0027] | [-0.0706,-0.0115] | 1.0000 | 1.0000 | 0.6176 | 934.13 | -37.13 |
| ROI / F3 / NBA / M_CREW / EDGE_YES | 267 | -0.0127 | [-0.1157,0.1064] | [-0.1215,0.1253] | 0.7713 | 1.0000 | 0.4966 | 136.74 | -1.74 |
| ROI / F3 / NBA / M_H1 / ALL_YES | 13,516 | -0.0554 | [-0.0761,-0.0343] | [-0.0730,-0.0349] | 1.0000 | 1.0000 | 0.4037 | 5654.22 | -313.22 |
| ROI / F3 / NBA / M_H1 / EDGE_BEST_SIDE | 1,623 | -0.0257 | [-0.0557,0.0048] | [-0.0546,-0.0042] | 1.0000 | 1.0000 | 0.6446 | 1071.49 | -27.49 |
| ROI / F3 / NBA / M_H1 / EDGE_YES | 264 | -0.0597 | [-0.1639,0.0580] | [-0.1328,0.0218] | 1.0000 | 1.0000 | 0.4676 | 127.62 | -7.62 |
| ROI / F3 / NBA / M_H3 / ALL_YES | 13,516 | -0.0554 | [-0.0763,-0.0349] | [-0.0723,-0.0352] | 1.0000 | 1.0000 | 0.4037 | 5654.22 | -313.22 |
| ROI / F3 / NBA / M_H3 / EDGE_BEST_SIDE | 2,398 | -0.0217 | [-0.0526,0.0080] | [-0.0451,0.0026] | 1.0000 | 1.0000 | 0.5958 | 1465.84 | -31.84 |
| ROI / F3 / NBA / M_H3 / EDGE_YES | 549 | 0.0087 | [-0.0949,0.1029] | [-0.0800,0.0981] | 0.6497 | 1.0000 | 0.4181 | 237.92 | 2.08 |
| ROI / F3 / NBA / M_NEW / ALL_YES | 13,516 | -0.0554 | [-0.0770,-0.0344] | [-0.0729,-0.0359] | 1.0000 | 1.0000 | 0.4037 | 5654.22 | -313.22 |
| ROI / F3 / NBA / M_NEW / EDGE_BEST_SIDE | 1,659 | -0.0232 | [-0.0587,0.0106] | [-0.0507,-0.0005] | 1.0000 | 1.0000 | 0.6781 | 1150.64 | -26.64 |
| ROI / F3 / NBA / M_NEW / EDGE_YES | 122 | 0.0000 | [-0.1262,0.1150] | [-0.1222,0.1245] | 0.6966 | 1.0000 | 0.7397 | 92.00 | 0.00 |
| ROI / F3 / NBA / M_H1H3 / ALL_YES | 13,516 | -0.0554 | [-0.0761,-0.0336] | [-0.0741,-0.0354] | 1.0000 | 1.0000 | 0.4037 | 5654.22 | -313.22 |
| ROI / F3 / NBA / M_H1H3 / EDGE_BEST_SIDE | 2,992 | -0.0198 | [-0.0439,0.0051] | [-0.0397,-0.0035] | 1.0000 | 1.0000 | 0.6152 | 1887.36 | -37.36 |
| ROI / F3 / NBA / M_H1H3 / EDGE_YES | 469 | -0.0352 | [-0.1310,0.0561] | [-0.1405,0.0497] | 0.9483 | 1.0000 | 0.4509 | 218.70 | -7.70 |
| ROI / F3 / NBA / M_COMBINED / ALL_YES | 13,516 | -0.0554 | [-0.0765,-0.0355] | [-0.0735,-0.0360] | 1.0000 | 1.0000 | 0.4037 | 5654.22 | -313.22 |
| ROI / F3 / NBA / M_COMBINED / EDGE_BEST_SIDE | 5,540 | -0.0191 | [-0.0362,-0.0023] | [-0.0344,-0.0033] | 1.0000 | 1.0000 | 0.6797 | 3849.67 | -73.67 |
| ROI / F3 / NBA / M_COMBINED / EDGE_YES | 864 | -0.0112 | [-0.0536,0.0322] | [-0.0466,0.0348] | 0.8859 | 1.0000 | 0.6394 | 565.32 | -6.32 |
| ROI / F3 / NBA / M_CREATIVE / ALL_YES | 13,516 | -0.0554 | [-0.0754,-0.0339] | [-0.0723,-0.0351] | 1.0000 | 1.0000 | 0.4037 | 5654.22 | -313.22 |
| ROI / F3 / NBA / M_CREATIVE / EDGE_BEST_SIDE | 5,665 | -0.0218 | [-0.0376,-0.0065] | [-0.0362,-0.0068] | 1.0000 | 1.0000 | 0.6800 | 3937.93 | -85.93 |
| ROI / F3 / NBA / M_CREATIVE / EDGE_YES | 859 | -0.0136 | [-0.0585,0.0300] | [-0.0466,0.0308] | 0.9477 | 1.0000 | 0.6353 | 558.57 | -7.57 |
| ROI / F3 / NBA / M_H2 / ALL_YES | 13,516 | -0.0554 | [-0.0760,-0.0351] | [-0.0736,-0.0366] | 1.0000 | 1.0000 | 0.4037 | 5654.22 | -313.22 |
| ROI / F3 / NBA / M_H2 / EDGE_BEST_SIDE | 1,357 | -0.0034 | [-0.0424,0.0337] | [-0.0412,0.0321] | 0.7663 | 1.0000 | 0.6390 | 888.03 | -3.03 |
| ROI / F3 / NBA / M_H2 / EDGE_YES | 255 | 0.0466 | [-0.0933,0.2098] | [-0.0905,0.2172] | 0.4892 | 1.0000 | 0.4159 | 109.88 | 5.12 |
| ROI / F3 / NBA / M_H1PBP / ALL_YES | 13,516 | -0.0554 | [-0.0744,-0.0349] | [-0.0727,-0.0343] | 1.0000 | 1.0000 | 0.4037 | 5654.22 | -313.22 |
| ROI / F3 / NBA / M_H1PBP / EDGE_BEST_SIDE | 1,959 | -0.0209 | [-0.0511,0.0084] | [-0.0506,0.0051] | 1.0000 | 1.0000 | 0.6435 | 1291.02 | -27.02 |
| ROI / F3 / NBA / M_H1PBP / EDGE_YES | 270 | -0.0459 | [-0.1460,0.0684] | [-0.0934,0.0208] | 1.0000 | 1.0000 | 0.4582 | 127.87 | -5.87 |
| ROI / F3 / NBA / M_NEWPBP / ALL_YES | 13,516 | -0.0554 | [-0.0757,-0.0350] | [-0.0736,-0.0356] | 1.0000 | 1.0000 | 0.4037 | 5654.22 | -313.22 |
| ROI / F3 / NBA / M_NEWPBP / EDGE_BEST_SIDE | 1,792 | -0.0317 | [-0.0687,0.0034] | [-0.0668,-0.0033] | 1.0000 | 1.0000 | 0.6680 | 1224.85 | -38.85 |
| ROI / F3 / NBA / M_NEWPBP / EDGE_YES | 99 | -0.1098 | [-0.2413,0.0068] | [-0.2642,0.0108] | 1.0000 | 1.0000 | 0.7578 | 76.39 | -8.39 |
| ROI / F3 / NBA / M_COMBINED_PBP / ALL_YES | 13,516 | -0.0554 | [-0.0765,-0.0342] | [-0.0738,-0.0363] | 1.0000 | 1.0000 | 0.4037 | 5654.22 | -313.22 |
| ROI / F3 / NBA / M_COMBINED_PBP / EDGE_BEST_SIDE | 6,043 | -0.0202 | [-0.0362,-0.0030] | [-0.0374,-0.0032] | 1.0000 | 1.0000 | 0.6800 | 4200.89 | -84.89 |
| ROI / F3 / NBA / M_COMBINED_PBP / EDGE_YES | 884 | -0.0026 | [-0.0417,0.0376] | [-0.0333,0.0372] | 0.7785 | 1.0000 | 0.6567 | 593.56 | -1.56 |
| ROI / F3 / NBA / M_F3_MKT / ALL_YES | 13,516 | -0.0554 | [-0.0772,-0.0344] | [-0.0734,-0.0363] | 1.0000 | 1.0000 | 0.4037 | 5654.22 | -313.22 |
| ROI / F3 / NBA / M_F3_MKT / EDGE_BEST_SIDE | 1,659 | -0.0232 | [-0.0571,0.0120] | [-0.0525,-0.0005] | 1.0000 | 1.0000 | 0.6781 | 1150.64 | -26.64 |
| ROI / F3 / NBA / M_F3_MKT / EDGE_YES | 122 | 0.0000 | [-0.1295,0.1118] | [-0.1217,0.1227] | 0.6885 | 1.0000 | 0.7397 | 92.00 | 0.00 |

## Multiplicity, maker diagnostic & verification
- Formal tests=472, BH<=0.05=99, Holm<=0.05=72; gates: coverage=True, F3 panel dates=True, F3=True.
- Joint score pass (F1+F2 vs market & parent): []; joint EDGE pass (F1+F2+F3 ROI): []; hist_pass=[]; hist_pass_vs_parent=[['F1', 'NBA', 'M_CREW'], ['F2', 'NBA', 'M_CREW'], ['F2', 'NBA', 'M_H1'], ['F2', 'NBA', 'M_H3'], ['F2', 'NBA', 'M_NEW'], ['F2', 'NBA', 'M_H1H3']]; f3_score_pass=[]; hist_roi_pass=[]; f3_roi_pass=[].
- Maker diagnostic (shadow_sim): available=True, n_rows=9362, n_dates=10, maker_claim_allowed=False, ask_crosses_bid_rows=1193, E[y|ask_crosses_bid_pretip]=0.5289; shadow_sim covers 10 ET dates (<15 required): diagnostic only, never a maker ROI/EDGE claim.
- Frozen verification: ran=True, returncode=0, metrics={'n': 13516, 'hit_rate': 0.3951612903225806, 'brier': 0.135377741850905, 'log_loss': 0.43300229631169895, 'brier_model': 0.135377741850905, 'brier_market': 0.1355086638058597, 'roi_pre_fee': -0.0507385406800709, 'roi_post_fee': -0.09313302839879124}, blind_result=PROMOTE_OK, reproduction_ok=True, promotion_edge=PASS, tmp_deleted=True. primary F3 variant=M_H2. Note: blind_recompute PROMOTE_OK here means reproduction checks passed against the real-ask baseline (model Brier 0.135378 vs ask 0.135509); vs Kalshi mid the primary variant dBrier is negative (-0.00002) and post-fee ROI is negative (-0.0931), so the formal verdict stays NO EDGE.

## Mechanism / strongest counterargument
- Mechanism tested head-on: crew prior box/PBP foul and FTA rates, crew Q1->Q4 continuation and bonus timing, player FTA/drive/FT-shooting physicality, opponent contact (PF) and turnover forcing, plus H1/H2/H3 three-way interactions and 12 candidate variables across 5 families; placebo permuted features tested in every fold and F3.
- Strongest counterargument: (1) referee assignment cache is summary metadata; pregame crew availability is an operational assumption (F3 crew known share ~0.81, some Dec games missing); (2) local PBP foul-period/player-shooting features start in 2025-26 (slim summaries) so H2/PBP variants cannot be trained in F1/F2 folds and are tested only via 2025-26 internal WF and frozen prior-season F3; (3) the market already prices public crew/foul/usage information, so conditional crew effects are small and noisy under BH/Holm across hundreds of tests; (4) any EDGE claim requires joint F1+F2 Brier/log-loss lift over both market and parent plus positive fee-adjusted ROI CIs in all folds; fail-closed verdict stands.

## Artifacts
- Script: `research/freebuff_runs/fbq761_env_referee_crew_physicality_foul_bonus.py`; JSON: `fbq761_env_referee_crew_physicality_foul_bonus.json`; MD: `fbq761_env_referee_crew_physicality_foul_bonus.md`; preds: `fbq761_env_referee_crew_physicality_foul_bonus_preds.csv` (62,599 rows, deleted after frozen verification per non-winner disk hygiene=True); 5-line summary appended to `MASTER_FINDINGS.md`; read-only derived inputs, zero SQLite writes, no live wiring/API/bets/secrets, no git commit or push; temp work files removed.
