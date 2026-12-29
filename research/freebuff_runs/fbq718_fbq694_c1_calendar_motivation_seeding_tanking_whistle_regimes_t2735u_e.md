# FBQ-718 — FBQ-694/695/702 Child #1: Calendar, Seeding/Tanking Cliffs & Conference-Play Motivation Regimes (NBA & NCAAB, t2735u-e)

Generated: 2026-12-26T18:50:25Z | Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) | B=2000 clustered bootstrap

Research only. Zero live wiring, zero bets/API/secrets; no SQLite opened (derived parquet/pkl/json only). CoS-064 guardrails: real-vig consensus / real Kalshi asks only (translated_main_fair used=0), ET slate_date joins everywhere, full F3 coverage gate, maker simulation uses fill-conditional adverse selection (`shadow_sim.parquet`).

## 1. Data, coverage and guardrails
- Global quote_time_log audit: files=524, pregame rows=3038340, unique legs=68653, ET dates=25 (2026-12-03..2026-12-27); results.jsonl rows=31540, settled=31153; full F3 coverage gate=True; Nov 28-29 excluded; no UTC date slicing; `translated_main_fair` rows used=0.
- NBA historical props: rows=73943, seasons={2023: 24712, 2024: 25256, 2025: 23975}; baseline = real-vig devigged consensus `nv_over`; DNP excluded (min>0).
- NCAAB historical team games: rows=13819, seasons={2024: 2432, 2025: 5761, 2026: 5626}; baseline = real-vig devigged multi-book consensus from `closing_all_books.parquet` (spread<=0.05 not applicable to closing; half-lines only); ET `slate_date` joins.
- F3 NBA props panel: rows=25896, ET dates=17 (2026-12-03..2026-12-25), series/markets={'player_rebounds': 7255, 'player_points': 6924, 'player_threes': 6678, 'player_assists': 5039}.
- F3 NCAAB team panel: rows=19249, ET dates=18 (2026-12-03..2026-12-23), markets={'total': 10326, 'spread': 8923}.

## 2. Regimes and features
- **NBA regimes (causal prior-date standings):** early (gp<=20), mid-season, late (games remaining<=15), tank_proxy (late & conference rank>=11), clinched/eliminated/locked, must_win (rank 7-10 late), seeding cliff (late & rank 5-12), b2b, three-in-four, rest advantage. Team mechanism features: prior 3PT% deviation from league prior (`luck_3p`), prior 3PA rate, FTA rate, foul rate, bench-minute share, pace. Player mechanism features: prior z vs line, CV, mean minutes, pct_min>=24.
- **NCAAB regimes:** early non-conference, conference grind (is_conf & gp>=6), late (month>=3 or gp>=25), tank (late & winpct<=0.40), locked (late & winpct>=0.70), bubble (late middle), neutral venue, rest diff, b2b. Team mechanism features computed causally from `team_box`/`player_box`: prior 3PT% deviation, 3PA rate, FTA rate, foul rate, bench share, pace, win%.
- **Interaction hypothesis:** mechanism features × calendar/motivation regimes (early/late/tank/conf) in expanding walk-forward, fit as offset logistic regression on logit(B1 market close).
- **Creative t2735u candidates:** ['cr_revenge', 'cr_revenge_late', 'cr_3pt_reg', 'cr_3pt_reg_late', 'cr_fatigue', 'cr_3pt_reg_avg', 'cr_3pt_reg_diff', 'cr_bench_x_late', 'cr_rest_x_conf', 'cr_revenge_any', 'cr_revenge_diff'] — revenge/rematch (prior H2H loss this season), 3PT-luck × 3PA rate regression, bench-share × late/tanking, rest×conference, fatigue (games_last7 × b2b).

## 3. Historical OOS results (F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26)
- Model selection (mean OOS dBrier improvement over B1 across pooled ALL cells): `{'M_CAL': -0.0002218610306962413, 'M_CREATIVE': -0.0003826240121333619, 'M_INTER': -0.00038117033792020415, 'M_MECH': -3.961012029467129e-05}` -> winner **M_MECH**.

| Sport | Fold | Model | Market | n | dBrier_improve | CI_date | p_date | q_BH | pass_BH |
|---|---|---|---|---:|---:|---|---:|---:|---|
| NBA_PROPS | F1 | M_MECH | ALL | 25256 | -0.00015 | [-0.00047, 0.00015] | 0.340 | 0.475 | False |
| NBA_PROPS | F1 | UNI_cr_revenge | ALL | 25256 | +0.00019 | [-0.00005, 0.00042] | 0.139 | 0.299 | False |
| NBA_PROPS | F1 | UNI_cr_revenge_late | ALL | 25256 | +0.00021 | [-0.00003, 0.00045] | 0.080 | 0.216 | False |
| NBA_PROPS | F1 | UNI_cr_3pt_reg | ALL | 25256 | -0.00007 | [-0.00032, 0.00019] | 0.606 | 0.711 | False |
| NBA_PROPS | F1 | UNI_cr_3pt_reg_late | ALL | 25256 | +0.00019 | [-0.00004, 0.00042] | 0.098 | 0.240 | False |
| NBA_PROPS | F1 | UNI_cr_fatigue | ALL | 25256 | +0.00022 | [-0.00001, 0.00045] | 0.057 | 0.175 | False |
| NBA_PROPS | F1 | M_MECH | player_assists | 6302 | -0.00084 | [-0.00168, -0.00004] | 0.038 | 0.146 | False |
| NBA_PROPS | F1 | M_MECH | player_points | 6560 | -0.00110 | [-0.00193, -0.00029] | 0.010 | 0.062 | False |
| NBA_PROPS | F1 | M_MECH | player_rebounds | 6468 | -0.00066 | [-0.00177, 0.00044] | 0.262 | 0.433 | False |
| NBA_PROPS | F1 | M_MECH | player_threes | 5926 | -0.00087 | [-0.00154, -0.00024] | 0.009 | 0.058 | False |
| NBA_PROPS | F2 | M_MECH | ALL | 23975 | +0.00022 | [-0.00015, 0.00057] | 0.249 | 0.416 | False |
| NBA_PROPS | F2 | UNI_cr_revenge | ALL | 23975 | +0.00026 | [0.00001, 0.00050] | 0.040 | 0.146 | False |
| NBA_PROPS | F2 | UNI_cr_revenge_late | ALL | 23975 | +0.00026 | [0.00001, 0.00050] | 0.040 | 0.146 | False |
| NBA_PROPS | F2 | UNI_cr_3pt_reg | ALL | 23975 | +0.00024 | [-0.00001, 0.00048] | 0.058 | 0.175 | False |
| NBA_PROPS | F2 | UNI_cr_3pt_reg_late | ALL | 23975 | +0.00026 | [0.00000, 0.00049] | 0.048 | 0.159 | False |
| NBA_PROPS | F2 | UNI_cr_fatigue | ALL | 23975 | +0.00027 | [0.00002, 0.00052] | 0.032 | 0.130 | False |
| NBA_PROPS | F2 | M_MECH | player_assists | 5746 | +0.00031 | [-0.00028, 0.00086] | 0.314 | 0.469 | False |
| NBA_PROPS | F2 | M_MECH | player_points | 6397 | -0.00016 | [-0.00081, 0.00044] | 0.635 | 0.733 | False |
| NBA_PROPS | F2 | M_MECH | player_rebounds | 6251 | +0.00029 | [-0.00035, 0.00098] | 0.369 | 0.499 | False |
| NBA_PROPS | F2 | M_MECH | player_threes | 5581 | +0.00053 | [-0.00028, 0.00136] | 0.185 | 0.350 | False |
| NCAAB_TEAM | F1 | M_MECH | spread | 5761 | +0.00023 | [-0.00019, 0.00065] | 0.266 | 0.434 | False |
| NCAAB_TEAM | F2 | M_MECH | spread | 5626 | +0.00012 | [-0.00048, 0.00073] | 0.759 | 0.804 | False |
| NCAAB_TEAM | F1 | M_MECH | total | 5761 | -0.00079 | [-0.00141, -0.00015] | 0.014 | 0.079 | False |
| NCAAB_TEAM | F2 | M_MECH | total | 5626 | +0.00014 | [-0.00027, 0.00052] | 0.495 | 0.633 | False |

- Winner historical gate: hist_pass=False; detail={"NBA_PROPS::F1::ALL": {"dBrier_improve": -0.00015163251125930596, "ci_date": [-0.00046560318572678766, 0.00014725945211726692], "q_bh": 0.47472549019607846, "pass": false}, "NBA_PROPS::F2::ALL": {"dBrier_improve": 0.00021894676079854547, "ci_date": [-0.00014903865897169182, 0.0005747033360552913], "q_bh": 0.4159764705882353, "pass": false}, "NCAAB_TEAM::F1::spread": {"dBrier_improve": 0.00023307892832557492, "ci_date": [-0.00019145340453343505, 0.0006536789217474522], "q_bh": 0.43416091954022995, "pass": false}, "NCAAB_TEAM::F2::spread": {"dBrier_improve": 0.00011544751735156303, "ci_date": [-0.00047804983749281927, 0.0007255028840709979], "q_bh": 0.8043134328358209, "pass": false}, "NCAAB_TEAM::F1::total": {"dBrier_improve": -0.0007912072075075523, "ci_date": [-0.0014136958994518725, -0.00014916964114288682], "q_bh": 0.07888888888888888, "pass": false}, "NCAAB_TEAM::F2::total": {"dBrier_improve": 0.00013770579052314712, "ci_date": [-0.00026772573619697053, 0.0005235220583005957], "q_bh": 0.6332432432432433, "pass": false}}

## 4. F3 zero-refit Dec-2026 real Kalshi asks
### NBA props (KXNBAPTS/AST/REB/3PT)
| Market | n | dates | dBrier_improve vs mid | CI_date | p_date | dLogLoss_improve |
|---|---:|---:|---:|---|---:|---:|
| ALL | 25896 | 17 | -0.00094 | [-0.00141, -0.00045] | 0.000 | -0.00297 |
| player_assists | 5039 | 17 | -0.00087 | [-0.00136, -0.00041] | 0.000 | -0.00236 |
| player_points | 6924 | 17 | -0.00040 | [-0.00106, 0.00024] | 0.224 | -0.00136 |
| player_rebounds | 7255 | 17 | -0.00179 | [-0.00291, -0.00068] | 0.000 | -0.00577 |
| player_threes | 6678 | 17 | -0.00062 | [-0.00116, -0.00002] | 0.048 | -0.00204 |

| ROI cell | n | dates | hit | avg_ask | ROI_net_fee | CI_date |
|---|---:|---:|---:|---:|---:|---|
| all_valid | 25896 | 17 | 0.4980 | 0.5079 | -0.0904 | [-0.11089, -0.06965] |
| model_edge_pos | 4545 | 17 | 0.2497 | 0.2744 | -0.1817 | [-0.23846, -0.12579] |
| model_edge_2pct | 2388 | 17 | 0.2420 | 0.2611 | -0.1764 | [-0.23880, -0.11206] |
| edge_pos::player_assists | 611 | 17 | 0.2619 | 0.2982 | -0.1840 | [-0.28434, -0.08547] |
| edge_pos::player_points | 1122 | 17 | 0.3485 | 0.3623 | -0.0990 | [-0.20434, 0.01410] |
| edge_pos::player_rebounds | 1936 | 17 | 0.1885 | 0.2102 | -0.2015 | [-0.27940, -0.11074] |
| edge_pos::player_threes | 876 | 17 | 0.2500 | 0.2872 | -0.2422 | [-0.33311, -0.14149] |

### NCAAB team markets (KXNCAAMBSPREAD/TOTAL)
| Market | n | dates | dBrier_improve vs mid | CI_date | p_date | dLogLoss_improve |
|---|---:|---:|---:|---|---:|---:|
| ALL | 19249 | 18 | -0.00015 | [-0.00039, 0.00007] | 0.206 | -0.00047 |
| spread | 8923 | 18 | -0.00012 | [-0.00014, -0.00008] | 0.000 | -0.00038 |
| total | 10326 | 18 | -0.00018 | [-0.00064, 0.00024] | 0.466 | -0.00055 |

| ROI cell | n | dates | hit | avg_ask | ROI_net_fee | CI_date |
|---|---:|---:|---:|---:|---:|---|
| all_valid | 19249 | 18 | 0.4976 | 0.5074 | -0.1218 | [-0.14708, -0.09365] |
| model_edge_pos | 624 | 18 | 0.4792 | 0.4999 | -0.1504 | [-0.26293, -0.05487] |
| model_edge_2pct | 140 | 15 | 0.4643 | 0.4902 | -0.1501 | [-0.40535, 0.08031] |
| edge_pos::spread | 293 | 18 | 0.4812 | 0.4869 | -0.1116 | [-0.17851, 0.01642] |
| edge_pos::total | 331 | 16 | 0.4773 | 0.5115 | -0.1847 | [-0.35665, -0.01254] |

- F3 gate: f3_pass=False; detail={"NBA_F3_PROPS": {"n": 25896, "n_dates": 17, "dBrier_improve": -0.0009403558718872477, "ci_date": [-0.001407554798729942, -0.00044656730006251296], "dLogLoss_improve": -0.002965318460804194, "q_bh": 0.0, "pass": false}, "NCAAB_F3_TEAM": {"n": 19249, "n_dates": 18, "dBrier_improve": -0.00015109223748490335, "ci_date": [-0.00039243559846917825, 7.023816052049556e-05], "dLogLoss_improve": -0.000472485671437986, "q_bh": 0.36990123456790125, "pass": false}}; ROI gate=False; coverage gate=True.

## 5. Maker fill-conditional adverse-selection simulation (shadow_sim.parquet)
- shadow_sim rows=9425, games=402, ET dates=10 (<15 required -> diagnostic only, maker gate cannot qualify).
- Ask-crosses-bid pre-tip rows=1163, E[y | ask_crosses_bid_pretip]=0.5417024935511608, mean ask=0.5446259673258814.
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
| ALL_yes_bid | 4708 | 0.14974511469838572 | 0.052626583994649145 | 0.02903344358691656 | 10 | False |
| ALL_yes_bid+1c | 4708 | 0.2678419711129992 | 0.026271276656670173 | 0.009234921215017636 | 10 | False |
| ALL_no_bid | 4717 | 0.09709561161755353 | -0.01042684038870828 | -0.055033073842415514 | 10 | False |
| ALL_no_bid+1c | 4717 | 0.22641509433962265 | -0.012949614868207171 | -0.04880954706146605 | 10 | False |

## 6. Multiplicity, verification and gates
- Formal tests: 142; BH q<=0.05 pass=0; Holm pass=0; by family={'f3_roi': 12, 'f3_score': 8, 'hist_creative': 66, 'hist_score': 56}.
- Gates: {"verdict": "NO EDGE", "EDGE": false, "DEPLOYABLE_FIX": false, "hist_pass": false, "hist_detail": {"NBA_PROPS::F1::ALL": {"dBrier_improve": -0.00015163251125930596, "ci_date": [-0.00046560318572678766, 0.00014725945211726692], "q_bh": 0.47472549019607846, "pass": false}, "NBA_PROPS::F2::ALL": {"dBrier_improve": 0.00021894676079854547, "ci_date": [-0.00014903865897169182, 0.0005747033360552913], "q_bh": 0.4159764705882353, "pass": false}, "NCAAB_TEAM::F1::spread": {"dBrier_improve": 0.00023307892832557492, "ci_date": [-0.00019145340453343505, 0.0006536789217474522], "q_bh": 0.43416091954022995, "pass": false}, "NCAAB_TEAM::F2::spread": {"dBrier_improve": 0.00011544751735156303, "ci_date": [-0.00047804983749281927, 0.0007255028840709979], "q_bh": 0.8043134328358209, "pass": false}, "NCAAB_TEAM::F1::total": {"dBrier_improve": -0.0007912072075075523, "ci_date": [-0.0014136958994518725, -0.00014916964114288682], "q_bh": 0.07888888888888888, "pass": false}, "NCAAB_TEAM::F2::total": {"dBrier_improve": 0.00013770579052314712, "ci_date": [-0.00026772573619697053, 0.0005235220583005957], "q_bh": 0.6332432432432433, "pass": false}}, "f3_pass": false, "f3_detail": {"NBA_F3_PROPS": {"n": 25896, "n_dates": 17, "dBrier_improve": -0.0009403558718872477, "ci_date": [-0.001407554798729942, -0.00044656730006251296], "dLogLoss_improve": -0.002965318460804194, "q_bh": 0.0, "pass": false}, "NCAAB_F3_TEAM": {"n": 19249, "n_dates": 18, "dBrier_improve": -0.00015109223748490335, "ci_date": [-0.00039243559846917825, 7.023816052049556e-05], "dLogLoss_improve": -0.000472485671437986, "q_bh": 0.36990123456790125, "pass": false}}, "f3_roi_pass": false, "f3_roi_best": null, "f3_coverage_gate": true, "maker_gate_pass": false}
- Frozen evaluator: ran=True, n=25896, brier_model=0.13673510409555112, brier_market=0.13579474822366389, roi_post_fee=-0.0384507543072462; blind_recompute ran=True, rc=0; tmp preds deleted=True; main OOS preds CSV deleted per disk hygiene (verdict!=EDGE)=True.

## 7. Verdict
- **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). No regime-interaction arm beats B1_market_close in both F1/F2 and Kalshi mid in F3 after clustered 95% CIs and BH/Holm correction, and no real-ask cell has positive post-fee ROI with 95% CI > 0; fail-closed to NO EDGE.

## 8. Artifacts and compliance
- Script: `research/freebuff_runs/fbq718_fbq694_c1_calendar_motivation_seeding_tanking_whistle_regimes_t2735u_e.py`
- Metrics: `research/freebuff_runs/fbq718_fbq694_c1_calendar_motivation_seeding_tanking_whistle_regimes_t2735u_e.json`
- Report: `research/freebuff_runs/fbq718_fbq694_c1_calendar_motivation_seeding_tanking_whistle_regimes_t2735u_e.md`
- Read-only inputs, zero live wiring, no bets, no trading APIs, no credential reads, no SQLite writes, no git push.