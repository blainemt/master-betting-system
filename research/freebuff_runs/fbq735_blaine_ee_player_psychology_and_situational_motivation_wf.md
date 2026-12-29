# FBQ-735 — Blaine EE Track #1: Player Psychology, Situational Motivation & Slump-Response Fingerprints Cross-Sport WF

Generated: 2026-12-26T20:04:13Z | Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) | B=2000 clustered bootstrap

Research only. Zero live wiring, zero bets/API/secrets; no SQLite opened (derived parquet/pkl/json only; shadow_sim.parquet for maker diagnostic). CoS-064 guardrails: real-vig consensus / real-vig book_contract / real Kalshi asks only (`translated_main_fair` used=0), ET slate_date joins everywhere, full F3 coverage gate, maker simulation uses fill-conditional adverse selection and is diagnostic only (<15 dates).

## 1. Data, coverage and guardrails
- Global F3 audit: quote files=526, pregame rows=3050728, unique legs=68665, ET dates=25 (2026-12-03..2026-12-27); Dec-2026 settled results=31153 across 24 dates; full F3 coverage gate=True; NFL player-prop legs in Dec-2026 quotes=0 (fail-closed); NCAAB player-prop legs=0.
- Historical rows: {"NBA": 73146, "NHL": 8930, "NFL": 16297, "NCAAB_SPREAD": 13813, "NCAAB_TOTAL": 13813}. F1: train 2023-24 -> test 2024-25; F2: train 2023-24..2024-25 -> test 2025-26 (NCAAB: 2024 -> 2025, 2024-25 -> 2026). Zero gid overlap across folds; Nov 28-29 excluded; exact ceil taker fee `ceil(7*p*(1-p))/100`; spread<=0.05.
- F3 panel NBA: rows=13075, ET dates=17 (2026-12-03..2026-12-25), games=106, markets={'player_rebounds': 3646, 'player_points': 3478, 'player_threes': 3391, 'player_assists': 2560}.
- F3 panel NHL: rows=2079, ET dates=14 (2026-12-03..2026-12-21), games=98, markets={'points': 2079}.
- F3 panel NCAAB_SPREAD: rows=4477, ET dates=18 (2026-12-03..2026-12-23), games=535, markets={'spread': 4477}.
- F3 panel NCAAB_TOTAL: rows=5181, ET dates=18 (2026-12-03..2026-12-23), games=533, markets={'total': 5181}.
- Baselines: F1/F2 = B1_market_close (NBA real-vig devigged consensus `nv_over`; NHL/NFL real-vig `book_contract` `fair` with `fair != ask`; NCAAB real-vig multi-book closing consensus). F3 = real Kalshi mid/ask (YES side, ask-bid <= 0.05).

## 2. Psychology / motivation mechanisms and features
- **NBA:** revenge games (causal prior-team set / first game back vs former team), contract/trade-deadline showcase (Feb 1-10), 65-game milestone & post-65 exhale, national-TV bounce-back after cold/hot game + prior-game benching, backup-to-starter motor (starter rate5 <0.5 / <0.3), eliminated-team veteran business decisions, OT/rivalry hangovers, party-city layover, and hierarchical empirical-Bayes (K=8) per-player slump-response fingerprints (response z and minutes-volume response after a prev game z<-0.75), plus 3 creative interactions (revenge x national TV, slump fingerprint x cold x national TV, eliminated veteran x starter).
- **NHL:** revenge/homecoming, schedule/travel hangover (rest, b2b, 3-in-4, travel_km, tz/east shift, trip index, divisional, backup goalie), power-play/TOI role, EB-shrunk slump-response fingerprints for points & SOG, plus 3 creative interactions (revenge x homecoming, slump x homecoming, backup x revenge).
- **NFL:** revenge games, new-coach 5-game bump (from nfl_games coach log), short-week/long-rest/weather/OT/party-city layovers, snap/target-share role motor & breakout, eliminated-team veteran behavior, EB-shrunk slump-response fingerprints for receptions / rec yds / rush yds, plus 3 creative interactions (revenge x primetime, slump x cold x primetime, new coach x snap jump).
- **NCAAB:** rematch/revenge (prior H2H loss), conference rivalry, rest/b2b/OT-hangover, late-season tank/locked/bubble, EB-shrunk team margin slump-response fingerprints, plus 3 creative interactions (revenge x b2b, slump x conference, OT x revenge).

## 3. Historical OOS results vs B1_market_close
- Winners per sport by mean OOS dBrier improvement: `{"NBA": "M_BOUNCE", "NHL": "M_ROLE", "NFL": "M_ROLE", "NCAAB_SPREAD": "M_MECH", "NCAAB_TOTAL": "M_REVENGE"}`.

| Sport | Fold | Model | Market | n | dBrier_improve | CI_date | p_date | q_BH | pass_BH |
|---|---|---|---|---:|---:|---|---:|---:|---|
| NBA | F1 | M_BOUNCE | ALL | 25016 | -0.00000 | [-0.00030, 0.00028] | 0.952 | 0.973 | False |
| NBA | F1 | UNI_cr_revenge_tv | ALL | 25016 | +0.00002 | [-0.00026, 0.00030] | 0.861 | 0.924 | False |
| NBA | F1 | UNI_cr_slump_natl | ALL | 25016 | +0.00006 | [-0.00019, 0.00032] | 0.692 | 0.822 | False |
| NBA | F1 | UNI_cr_elim_vet | ALL | 25016 | +0.00012 | [-0.00014, 0.00038] | 0.350 | 0.551 | False |
| NBA | F2 | M_BOUNCE | ALL | 23548 | +0.00037 | [0.00009, 0.00064] | 0.008 | 0.055 | False |
| NBA | F2 | UNI_cr_revenge_tv | ALL | 23548 | +0.00033 | [0.00007, 0.00060] | 0.015 | 0.080 | False |
| NBA | F2 | UNI_cr_slump_natl | ALL | 23548 | +0.00028 | [0.00003, 0.00053] | 0.030 | 0.128 | False |
| NBA | F2 | UNI_cr_elim_vet | ALL | 23548 | +0.00028 | [0.00003, 0.00051] | 0.029 | 0.126 | False |
| NHL | F1 | M_ROLE | ALL | 2864 | -0.00101 | [-0.00245, 0.00028] | 0.145 | 0.347 | False |
| NHL | F1 | UNI_cr_revenge_homecoming | ALL | 2864 | +0.00001 | [-0.00115, 0.00118] | 1.000 | 1.000 | False |
| NHL | F1 | UNI_cr_slump_homecoming | ALL | 2864 | -0.00021 | [-0.00160, 0.00112] | 0.764 | 0.868 | False |
| NHL | F1 | UNI_cr_backup_revenge | ALL | 2864 | -0.00044 | [-0.00185, 0.00086] | 0.560 | 0.721 | False |
| NHL | F2 | M_ROLE | ALL | 2896 | +0.00023 | [-0.00084, 0.00125] | 0.681 | 0.821 | False |
| NHL | F2 | UNI_cr_revenge_homecoming | ALL | 2896 | +0.00028 | [-0.00096, 0.00134] | 0.580 | 0.741 | False |
| NHL | F2 | UNI_cr_slump_homecoming | ALL | 2896 | +0.00049 | [-0.00039, 0.00132] | 0.258 | 0.470 | False |
| NHL | F2 | UNI_cr_backup_revenge | ALL | 2896 | +0.00073 | [-0.00002, 0.00145] | 0.059 | 0.219 | False |
| NFL | F1 | M_ROLE | ALL | 5491 | -0.00053 | [-0.00146, 0.00044] | 0.273 | 0.484 | False |
| NFL | F1 | UNI_cr_revenge_night | ALL | 5491 | -0.00039 | [-0.00112, 0.00030] | 0.288 | 0.486 | False |
| NFL | F1 | UNI_cr_slump_primetime | ALL | 5491 | -0.00043 | [-0.00114, 0.00032] | 0.282 | 0.486 | False |
| NFL | F1 | UNI_cr_coach_snap | ALL | 5491 | -0.00106 | [-0.00226, 0.00006] | 0.063 | 0.231 | False |
| NFL | F2 | M_ROLE | ALL | 5980 | +0.00033 | [-0.00026, 0.00095] | 0.284 | 0.486 | False |
| NFL | F2 | UNI_cr_revenge_night | ALL | 5980 | -0.00014 | [-0.00053, 0.00025] | 0.466 | 0.646 | False |
| NFL | F2 | UNI_cr_slump_primetime | ALL | 5980 | -0.00031 | [-0.00074, 0.00009] | 0.127 | 0.333 | False |
| NFL | F2 | UNI_cr_coach_snap | ALL | 5980 | -0.00019 | [-0.00055, 0.00020] | 0.315 | 0.509 | False |
| NCAAB_SPREAD | F1 | M_MECH | spread | 5756 | -0.00012 | [-0.00046, 0.00022] | 0.495 | 0.661 | False |
| NCAAB_SPREAD | F1 | UNI_cr_rev_b2b_s | spread | 5756 | -0.00007 | [-0.00036, 0.00025] | 0.693 | 0.822 | False |
| NCAAB_SPREAD | F1 | UNI_cr_slump_conf_s | spread | 5756 | -0.00011 | [-0.00043, 0.00020] | 0.469 | 0.646 | False |
| NCAAB_SPREAD | F1 | UNI_cr_ot_rev_s | spread | 5756 | -0.00037 | [-0.00080, 0.00002] | 0.073 | 0.241 | False |
| NCAAB_SPREAD | F2 | M_MECH | spread | 5626 | +0.00001 | [-0.00031, 0.00033] | 0.954 | 0.973 | False |
| NCAAB_SPREAD | F2 | UNI_cr_rev_b2b_s | spread | 5626 | -0.00030 | [-0.00057, -0.00009] | 0.000 | 0.000 | False |
| NCAAB_SPREAD | F2 | UNI_cr_slump_conf_s | spread | 5626 | -0.00006 | [-0.00022, 0.00009] | 0.445 | 0.638 | False |
| NCAAB_SPREAD | F2 | UNI_cr_ot_rev_s | spread | 5626 | -0.00004 | [-0.00016, 0.00011] | 0.537 | 0.701 | False |
| NCAAB_TOTAL | F1 | M_REVENGE | total | 5756 | -0.00005 | [-0.00057, 0.00042] | 0.854 | 0.924 | False |
| NCAAB_TOTAL | F1 | UNI_cr_rev_b2b_t | total | 5756 | -0.00013 | [-0.00063, 0.00035] | 0.619 | 0.778 | False |
| NCAAB_TOTAL | F1 | UNI_cr_slump_conf_t | total | 5756 | -0.00013 | [-0.00049, 0.00022] | 0.442 | 0.637 | False |
| NCAAB_TOTAL | F1 | UNI_cr_ot_rev_t | total | 5756 | -0.00004 | [-0.00040, 0.00034] | 0.864 | 0.924 | False |
| NCAAB_TOTAL | F2 | M_REVENGE | total | 5626 | -0.00005 | [-0.00040, 0.00033] | 0.804 | 0.882 | False |
| NCAAB_TOTAL | F2 | UNI_cr_rev_b2b_t | total | 5626 | +0.00007 | [-0.00022, 0.00038] | 0.698 | 0.822 | False |
| NCAAB_TOTAL | F2 | UNI_cr_slump_conf_t | total | 5626 | -0.00010 | [-0.00025, 0.00005] | 0.167 | 0.370 | False |
| NCAAB_TOTAL | F2 | UNI_cr_ot_rev_t | total | 5626 | -0.00014 | [-0.00051, 0.00017] | 0.420 | 0.612 | False |

- Historical gate detail: {"NBA": [{"fold": "F1", "n": 25016, "dBrier_improve": -2.2719706866116867e-06, "ci_date": [-0.0003047717573100147, 0.0002796610490871636], "q_bh": 0.973208053691275, "pass": false}, {"fold": "F2", "n": 23548, "dBrier_improve": 0.0003708577893907176, "ci_date": [9.137159519446324e-05, 0.0006396023969181208], "q_bh": 0.05527272727272727, "pass": false}], "NHL": [{"fold": "F1", "n": 2864, "dBrier_improve": -0.0010147366676946594, "ci_date": [-0.0024542302108354675, 0.0002796039262584372], "q_bh": 0.34708661417322834, "pass": false}, {"fold": "F2", "n": 2896, "dBrier_improve": 0.00023052153313978964, "ci_date": [-0.0008366880753751997, 0.001252587147624661], "q_bh": 0.8206798418972332, "pass": false}], "NFL": [{"fold": "F1", "n": 5491, "dBrier_improve": -0.0005339437234109341, "ci_date": [-0.0014617512165015555, 0.0004402089827033921], "q_bh": 0.4842790697674419, "pass": false}, {"fold": "F2", "n": 5980, "dBrier_improve": 0.00032800536734114175, "ci_date": [-0.0002625304157853286, 0.0009485709951232541], "q_bh": 0.48639999999999994, "pass": false}], "NCAAB_SPREAD": [{"fold": "F1", "n": 5756, "dBrier_improve": -0.0001175646313380349, "ci_date": [-0.00046452786221659874, 0.0002195966478683624], "q_bh": 0.6613333333333333, "pass": false}, {"fold": "F2", "n": 5626, "dBrier_improve": 9.330578209671054e-06, "ci_date": [-0.0003111116616902958, 0.00033139563788758917], "q_bh": 0.973208053691275, "pass": false}], "NCAAB_TOTAL": [{"fold": "F1", "n": 5756, "dBrier_improve": -4.7901731196258266e-05, "ci_date": [-0.0005722397392062357, 0.00041811425397347493], "q_bh": 0.9236923076923077, "pass": false}, {"fold": "F2", "n": 5626, "dBrier_improve": -4.895000321187814e-05, "ci_date": [-0.00039713826060445507, 0.0003339275890849142], "q_bh": 0.8823682310469315, "pass": false}]}

## 4. F3 zero-refit Dec-2026 real Kalshi asks
| Sport | Model | Market | n | dates | dBrier_improve vs mid | CI_date | dLogLoss_improve | q_BH |
|---|---|---|---:|---:|---:|---|---:|---:|
| NBA | M_BOUNCE | ALL | 13075 | 17 | -0.00013 | [-0.00032, 0.00002] | -0.00046 | 0.254 |
| NCAAB_SPREAD | M_MECH | spread | 4477 | 18 | -0.00000 | [-0.00031, 0.00041] | -0.00015 | 1.000 |
| NCAAB_TOTAL | M_REVENGE | total | 5181 | 18 | +0.00010 | [-0.00007, 0.00036] | +0.00035 | 0.485 |

### F3 real-ask net-fee ROI (winner models)
| Sport | Cell | n | dates | hit | avg_ask | ROI_net_fee | CI_date |
|---|---|---:|---:|---:|---:|---:|---|
| NBA | ALL | 13075 | 17 | 0.3965 | 0.4038 | -0.1030 | [-0.14248, -0.06045] |
| NHL | points | 2079 | 14 | 0.1881 | 0.2006 | -0.1509 | [-0.26050, -0.03763] |
| NHL | edge_pos | 442 | 12 | 0.1538 | 0.2119 | -0.3413 | [-0.56704, -0.02719] |
| NHL | edge_2pct | 372 | 4 | 0.1667 | 0.2188 | -0.3136 | NA |
| NHL | edge_pos::points | 442 | 12 | 0.1538 | 0.2119 | -0.3413 | [-0.56200, -0.02957] |
| NCAAB_SPREAD | spread | 4477 | 18 | 0.2520 | 0.2585 | -0.1919 | [-0.26047, -0.11253] |
| NCAAB_SPREAD | edge_pos | 36 | 9 | 0.2778 | 0.3406 | -0.2958 | [-0.68628, 0.27833] |
| NCAAB_SPREAD | edge_pos::spread | 36 | 9 | 0.2778 | 0.3406 | -0.2958 | [-0.73133, 0.29121] |
| NCAAB_TOTAL | total | 5181 | 18 | 0.5184 | 0.5281 | -0.1094 | [-0.18690, -0.00689] |
| NCAAB_TOTAL | edge_pos | 35 | 6 | 0.7143 | 0.5954 | +0.3038 | [-0.15764, 1.03903] |
| NCAAB_TOTAL | edge_2pct | 20 | 6 | 0.7500 | 0.6130 | +0.1430 | [-0.16249, 0.68260] |
| NCAAB_TOTAL | edge_pos::total | 35 | 6 | 0.7143 | 0.5954 | +0.3038 | [-0.16595, 1.06224] |

- F3 gate detail: {"NBA": [{"market": "ALL", "n": 13075, "n_dates": 17, "dBrier_improve": -0.00013378306841267876, "ci_date": [-0.0003229090511388811, 1.5050081798475943e-05], "dLogLoss_improve": -0.00045885256899764305, "q_bh": 0.2538556701030928, "pass": false}], "NHL": [], "NCAAB_SPREAD": [{"market": "spread", "n": 4477, "n_dates": 18, "dBrier_improve": -4.2268451240813996e-06, "ci_date": [-0.0003060004526027287, 0.0004052618977313008], "dLogLoss_improve": -0.00015384187747783987, "q_bh": 1.0, "pass": false}], "NCAAB_TOTAL": [{"market": "total", "n": 5181, "n_dates": 18, "dBrier_improve": 9.646244068844702e-05, "ci_date": [-6.683076161284183e-05, 0.00036274639996130035], "dLogLoss_improve": 0.00034942105442715553, "q_bh": 0.4846628571428572, "pass": false}], "NFL": [{"note": "Dec-2026 quote_time_log has no NFL player-prop legs; fail-closed"}]}

## 5. Maker fill-conditional adverse-selection simulation (diagnostic)
- shadow_sim rows=9989, games=435, ET dates=10 (<15 -> diagnostic only, maker gate cannot qualify).
- Ask-crosses-bid pre-tip rows=1260, E[y | ask_crosses_bid_pretip]=0.526984126984127, mean ask=0.5346984126984127.
| Cell | n | fill_rate | adverse_vs_all | ROI_fill_ceil | dates | pass_15 |
|---|---:|---:|---:|---:|---:|---|
| KXNBAPTS_yes_bid | 740 | 0.2418918918918919 | 0.0385701343801903 | -0.06316668212596234 | 9 | False |
| KXNBAPTS_yes_bid+1c | 740 | 0.37972972972972974 | 0.03660190439549871 | -0.04085473198567353 | 9 | False |
| KXNBAPTS_no_bid | 740 | 0.08243243243243244 | 0.017478954364200272 | -0.02565768106528096 | 9 | False |
| KXNBAPTS_no_bid+1c | 740 | 0.21891891891891893 | 0.038021354688021425 | -0.008955223880597026 | 9 | False |
| KXNBAREB_yes_bid | 846 | 0.16548463356973994 | 0.05060790273556226 | 0.012744651797906228 | 9 | False |
| KXNBAREB_yes_bid+1c | 846 | 0.3061465721040189 | 0.024932227059886625 | -0.01360968909976277 | 9 | False |
| KXNBAREB_no_bid | 847 | 0.07319952774498228 | -0.06074570590699624 | -0.14529914529914534 | 9 | False |
| KXNBAREB_no_bid+1c | 847 | 0.2066115702479339 | 0.0015584415584415368 | -0.045127534336167445 | 9 | False |
| KXNCAAMBTOTAL_yes_bid | 871 | 0.1079219288174512 | 0.12042895180399149 | 0.14169215086646272 | 10 | False |
| KXNCAAMBTOTAL_yes_bid+1c | 871 | 0.18484500574052812 | 0.05884576163615751 | 0.06514738667327222 | 10 | False |
| KXNCAAMBTOTAL_no_bid | 887 | 0.1262683201803833 | -0.16953213077790308 | -0.14893617021276598 | 10 | False |
| KXNCAAMBTOTAL_no_bid+1c | 887 | 0.24689966178128522 | -0.13813943671397616 | -0.10588708057062492 | 10 | False |
| KXNCAAMBSPREAD_yes_bid | 863 | 0.13557358053302435 | 0.12363946083528932 | 0.18293902032655787 | 10 | False |
| KXNCAAMBSPREAD_yes_bid+1c | 863 | 0.253765932792584 | 0.0875781097054451 | 0.11408199643493762 | 10 | False |
| KXNCAAMBSPREAD_no_bid | 880 | 0.14659090909090908 | 0.08472515856236784 | 0.04745894219578429 | 10 | False |
| KXNCAAMBSPREAD_no_bid+1c | 880 | 0.24772727272727274 | 0.034799833194328555 | -0.015625000000000007 | 10 | False |
| KXNHLPTS_yes_bid | 282 | 0.20921985815602837 | -0.12880153864647192 | -0.5447647951441578 | 6 | False |
| KXNHLPTS_yes_bid+1c | 282 | 0.3723404255319149 | -0.05906788247213779 | -0.23761118170266834 | 6 | False |
| ALL_yes_bid | 4990 | 0.1531062124248497 | 0.03214072123304201 | 0.011083948448959234 | 10 | False |
| ALL_yes_bid+1c | 4990 | 0.27374749498997997 | 0.013348512544855473 | 0.0013060513713539406 | 10 | False |
| ALL_no_bid | 4999 | 0.09921984396879376 | -0.006058469758467799 | -0.044943820224719114 | 10 | False |
| ALL_no_bid+1c | 4999 | 0.22844568913782756 | -0.009539911484923946 | -0.04255693618219579 | 10 | False |

## 6. Multiplicity, verification and gates
- Formal tests across all tested arms/slices: 304; BH q<=0.05 & CI>0 pass=0; Holm pass=0; by family={'f3_roi': 12, 'f3_score': 58, 'hist_creative': 30, 'hist_score': 204}.
- Gates: {"verdict": "NO EDGE", "EDGE": false, "DEPLOYABLE_FIX": false, "coverage_gate": true, "hist_pass": {"NBA": false, "NHL": false, "NFL": false, "NCAAB_SPREAD": false, "NCAAB_TOTAL": false}, "hist_detail": {"NBA": [{"fold": "F1", "n": 25016, "dBrier_improve": -2.2719706866116867e-06, "ci_date": [-0.0003047717573100147, 0.0002796610490871636], "q_bh": 0.973208053691275, "pass": false}, {"fold": "F2", "n": 23548, "dBrier_improve": 0.0003708577893907176, "ci_date": [9.137159519446324e-05, 0.0006396023969181208], "q_bh": 0.05527272727272727, "pass": false}], "NHL": [{"fold": "F1", "n": 2864, "dBrier_improve": -0.0010147366676946594, "ci_date": [-0.0024542302108354675, 0.0002796039262584372], "q_bh": 0.34708661417322834, "pass": false}, {"fold": "F2", "n": 2896, "dBrier_improve": 0.00023052153313978964, "ci_date": [-0.0008366880753751997, 0.001252587147624661], "q_bh": 0.8206798418972332, "pass": false}], "NFL": [{"fold": "F1", "n": 5491, "dBrier_improve": -0.0005339437234109341, "ci_date": [-0.0014617512165015555, 0.0004402089827033921], "q_bh": 0.4842790697674419, "pass": false}, {"fold": "F2", "n": 5980, "dBrier_improve": 0.00032800536734114175, "ci_date": [-0.0002625304157853286, 0.0009485709951232541], "q_bh": 0.48639999999999994, "pass": false}], "NCAAB_SPREAD": [{"fold": "F1", "n": 5756, "dBrier_improve": -0.0001175646313380349, "ci_date": [-0.00046452786221659874, 0.0002195966478683624], "q_bh": 0.6613333333333333, "pass": false}, {"fold": "F2", "n": 5626, "dBrier_improve": 9.330578209671054e-06, "ci_date": [-0.0003111116616902958, 0.00033139563788758917], "q_bh": 0.973208053691275, "pass": false}], "NCAAB_TOTAL": [{"fold": "F1", "n": 5756, "dBrier_improve": -4.7901731196258266e-05, "ci_date": [-0.0005722397392062357, 0.00041811425397347493], "q_bh": 0.9236923076923077, "pass": false}, {"fold": "F2", "n": 5626, "dBrier_improve": -4.895000321187814e-05, "ci_date": [-0.00039713826060445507, 0.0003339275890849142], "q_bh": 0.8823682310469315, "pass": false}]}, "f3_pass": {"NBA": false, "NHL": false, "NCAAB_SPREAD": false, "NCAAB_TOTAL": false, "NFL": false}, "f3_detail": {"NBA": [{"market": "ALL", "n": 13075, "n_dates": 17, "dBrier_improve": -0.00013378306841267876, "ci_date": [-0.0003229090511388811, 1.5050081798475943e-05], "dLogLoss_improve": -0.00045885256899764305, "q_bh": 0.2538556701030928, "pass": false}], "NHL": [], "NCAAB_SPREAD": [{"market": "spread", "n": 4477, "n_dates": 18, "dBrier_improve": -4.2268451240813996e-06, "ci_date": [-0.0003060004526027287, 0.0004052618977313008], "dLogLoss_improve": -0.00015384187747783987, "q_bh": 1.0, "pass": false}], "NCAAB_TOTAL": [{"market": "total", "n": 5181, "n_dates": 18, "dBrier_improve": 9.646244068844702e-05, "ci_date": [-6.683076161284183e-05, 0.00036274639996130035], "dLogLoss_improve": 0.00034942105442715553, "q_bh": 0.4846628571428572, "pass": false}], "NFL": [{"note": "Dec-2026 quote_time_log has no NFL player-prop legs; fail-closed"}]}, "f3_roi_pass": {"NBA": false, "NHL": false, "NCAAB_SPREAD": false, "NCAAB_TOTAL": false, "NFL": false}, "f3_roi_best": {"NBA": null, "NHL": null, "NCAAB_SPREAD": null, "NCAAB_TOTAL": null, "NFL": null}, "sport_edge": {"NBA": false, "NHL": false, "NFL": false, "NCAAB_SPREAD": false, "NCAAB_TOTAL": false}, "maker_gate_pass": false}
- Frozen evaluator (NBA): ran=True, n=13075, brier_model=0.13541207369938782, brier_market=0.13527829063097516, roi_post_fee=-0.031109611513203985; blind_recompute ran=True, rc=0; tmp preds deleted=True; main OOS preds CSV deleted per disk hygiene (verdict!=EDGE)=True.

## 7. Strongest counterargument
- **Claim:** Psychology/motivation signals are folklore: volume/role effects are already in sharp market priors and are dominated by injury/rotation news.
- **Test:** All psychology arms are benchmarked against B1_market_close (F1/F2) and Kalshi mid/ask (F3) with strict chronological OOS, exact ceil taker fees, and global BH/Holm correction across every tested arm/slice. F3 real-ask ROI also requires positive net-fee ROI CI > 0.
- **Result:** {"hist_pass": {"NBA": false, "NHL": false, "NFL": false, "NCAAB_SPREAD": false, "NCAAB_TOTAL": false}, "f3_pass": {"NBA": false, "NHL": false, "NCAAB_SPREAD": false, "NCAAB_TOTAL": false, "NFL": false}, "f3_roi_pass": {"NBA": false, "NHL": false, "NCAAB_SPREAD": false, "NCAAB_TOTAL": false, "NFL": false}, "sport_edge": {"NBA": false, "NHL": false, "NFL": false, "NCAAB_SPREAD": false, "NCAAB_TOTAL": false}}

## 8. Verdict
- **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). No psychology/motivation arm beats B1_market_close in F1/F2 and Kalshi mid in F3 after clustered 95% CIs and global BH/Holm correction, and no real-ask cell has positive post-fee ROI with 95% CI > 0; fail-closed to NO EDGE.

## 9. Artifacts and compliance
- Script: `research/freebuff_runs/fbq735_blaine_ee_player_psychology_and_situational_motivation_wf.py`
- Metrics: `research/freebuff_runs/fbq735_blaine_ee_player_psychology_and_situational_motivation_wf.json`
- Report: `research/freebuff_runs/fbq735_blaine_ee_player_psychology_and_situational_motivation_wf.md`
- Read-only inputs, zero live wiring, no bets, no trading APIs, no credential reads, no SQLite writes, no git commit or push. Disk hygiene: intermediate/frozen temp preds deleted; non-EDGE main OOS preds CSV deleted.