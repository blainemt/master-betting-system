# Runpod GPU Batch 08 — Protected-Leg Loss Causes & Replacement Strategies (batch08_v1)

- smoke: False  GPU: NVIDIA RTX 2000 Ada Generation (CUDA used: True)
- script SHA-256: 704bf5ea7a2c52e2de1cfb29c89d03be1b8f80f40875f8e8e62ec2231a51f1eb
- holdout rule: all inputs filtered and asserted date < 2026-12-27; forward window 2026-12-18..2026-12-26
- inputs:
  - freebuff_runs/fs_parlay_legs.parquet: 35211977 bytes, mtime 2026-12-27T07:44:13+00:00, sha256 cb573abd134eaaa7
  - freebuff_runs/fs_parlay_forward_legs.parquet: 633839 bytes, mtime 2026-12-27T07:44:13+00:00, sha256 cdb255c882867f3f
  - freebuff_runs/injury_espn_events.csv: 223972 bytes, mtime 2026-12-27T07:44:13+00:00, sha256 c324010d11f68ff3
  - freebuff_runs/injury_official_events.csv: 126232 bytes, mtime 2026-12-27T07:44:13+00:00, sha256 99cbd91cdfa09812
  - freebuff_runs/injury_news_lag_kalshi_legs.csv: 5020459 bytes, mtime 2026-12-27T07:44:13+00:00, sha256 7d990142a6aaacad
  - loss_autopsy/legs_all.jsonl: 9984710 bytes, mtime 2026-12-27T07:44:13+00:00, sha256 8c33520849c097e2
  - claude_handoff/real_ticket_legs_export.csv: 3576602 bytes, mtime 2026-12-27T07:44:13+00:00, sha256 29c02b2aa1c9212f
  - claude_handoff/real_tickets_export.csv: 182696 bytes, mtime 2026-12-27T07:44:13+00:00, sha256 9ce2a29e27781aeb
  - combo/kalshi_combo_legs.parquet: 270518 bytes, mtime 2026-12-27T07:44:13+00:00, sha256 26113706e1d51c67
  - kalshi_scout/high_prob_legs_dec02.json: 7998403 bytes, mtime 2026-12-27T07:44:13+00:00, sha256 c181a6d9b005b204
- date ranges (min .. max, rows):
  - combo_legs: 2026-09-23 .. 2026-12-26 (17851)
  - legs_all: 2026-12-01 .. 2026-12-25 (8440)
  - ticket_export: 2026-09-23 .. 2026-12-26 (18519)
  - dedup_graded_legs: 2026-09-23 .. 2026-12-26 (10132)
  - aux_hist_and_fwd_kalshi: 2023-09-07 .. 2026-12-16 (679109)
- coverage: {"raw_rows": 44810, "dedup_legs": 10203, "graded_hit_miss": 10132, "graded_priced": 8053, "protected_graded": 921, "protected_graded_priced": 747, "protected_by_sport": {"NBA": 660, "NFL": 87}, "postgame_coverage_protected": 0.11400651465798045, "postgame_coverage_nonprotected": 0.44077733145152537, "injury_timeline_covered_protected": 0.0, "void_counts": {"protected=0": 55, "protected=1": 16}, "void_dnp_share_protected": 0.0}
- models: {"binary_bust": "XGBoost CUDA hist (market-logit base_margin), CatBoost GPU (baseline=market logit), PyTorch residual MLP seeds [0, 1, 2, 3, 4]", "cause_multiclass": "XGBoost CUDA multi:softprob, CatBoost GPU MultiClass, PyTorch MLP; classes ['hit', 'dnp', 'reduced_minutes', 'blowout', 'normal_shortfall']", "ensemble": "mean of xgb, cat, mlp"}
- weights: aux book rows 1.0; real Kalshi rows 4.0; Protected real rows 16.0 (binary). Cause model: Protected x4.
- features (56): ask, ask_logit, thr, model_p, model_minus_ask, season_min, l5_min, role_shift_min, n_prior, l10_side_rate, l10_mean, starter, lead_h, spread, placed_in_game, injury_listed, inj_timeline_covered, inj_status_out, inj_status_questionable, pl_prior_n, pl_prior_bust, protected, side_no, n_tickets, sport=NBA, sport=NCAAB, sport=NCAAF, sport=NFL, sport=NHL, market_family=ast, market_family=blk, market_family=goals, market_family=moneyline, market_family=other, market_family=pass, market_family=pra, market_family=pts, market_family=reb, market_family=rec, market_family=recyds, market_family=rush, market_family=spread, market_family=td, market_family=team_total, market_family=threes, market_family=total, ask_band=0.60-0.70, ask_band=0.70-0.75, ask_band=0.75-0.80, ask_band=0.80-0.85, ask_band=0.85-0.90, ask_band=0.90-0.95, ask_band=0.95+, ask_band=lt0.60, side=no, side=yes
- postgame columns used only as diagnostic labels: minutes, actual, game_margin_abs, team_margin, dnp, dnp_reason, result, hit, cause, has_postgame

## Stage 1 — Protected gap diagnosis (matched on sport, market family, side, ask band)
### all_dates_main_sports: all dates, main sports (NCAAB excluded)
- protected_raw: {"n": 747, "hit": 0.8246318607764391, "mean_ask": 0.8832797858099062, "ev_after_fee": -0.06549466064257028}
- nonprotected_raw: {"n": 6626, "hit": 0.8555689707214006, "mean_ask": 0.8511900090552369, "ev_after_fee": -0.0037922080063386688}
- matched_strata: 50
- protected_match_coverage: 0.9785809906291834
- matched: {"protected_hit": 0.8276333789329685, "nonprotected_hit_matched": 0.8819014124710947, "protected_ask": 0.8859917920656635, "nonprotected_ask_matched": 0.8843956743008372, "protected_ev": -0.06517884062927497, "nonprotected_ev_matched": -0.00942182784681035, "hit_gap_protected_minus_nonprotected": -0.05426803353812615, "ask_gap_protected_minus_nonprotected": 0.0015961177648262659, "ev_gap_protected_minus_nonprotected": -0.055757012782464616, "pnl_diff_t_min_cluster": -4.973704780243348, "pnl_diff_p_two_sided": 0.002517509931739381}
- protected_by_sport: {"NBA": {"n": 660, "hit": 0.8393939393939394, "ask": 0.8857575757575757, "ev": -0.05307305151515152}, "NFL": {"n": 87, "hit": 0.7126436781609196, "ask": 0.8644827586206898, "ev": -0.15972755747126438}}
- protected_by_family: {"ast": {"n": 119, "hit": 0.8487394957983193, "ask": 0.9004201680672268, "ev": -0.05768949579831934}, "blk": {"n": 1, "hit": 1.0, "ask": 0.99, "ev": 0.009307000000000008}, "other": {"n": 10, "hit": 0.5, "ask": 0.6359999999999999, "ev": -0.14746599999999999}, "pass": {"n": 18, "hit": 0.6111111111111112, "ask": 0.8813888888888889, "ev": -0.2773122916666667}, "pra": {"n": 31, "hit": 0.8064516129032258, "ask": 0.8764516129032256, "ev": -0.07741988709677422}, "pts": {"n": 137, "hit": 0.7591240875912408, "ask": 0.8689781021897811, "ev": -0.11760682116788321}, "reb": {"n": 240, "hit": 0.8791666666666667, "ask": 0.9041458333333333, "ev": -0.030839646875000012}, "rec": {"n": 27, "hit": 0.8148148148148148, "ask": 0.8855555555555555, "ev": -0.07759322222222223}, "recyds": {"n": 32, "hit": 0.59375, "ask": 0.84078125, "ev": -0.2561504453125}, "rush": {"n": 10, "hit": 1.0, "ask": 0.8530000000000001, "ev": 0.13871550000000002}, "threes": {"n": 122, "hit": 0.8770491803278688, "ask": 0.8761065573770491, "ev": -0.006427415983606565}}
- protected_by_band: {"0.70-0.75": {"n": 16, "hit": 0.625, "ask": 0.719375, "ev": -0.1084909375}, "0.75-0.80": {"n": 27, "hit": 0.5185185185185185, "ask": 0.7670370370370373, "ev": -0.26101144444444446}, "0.80-0.85": {"n": 139, "hit": 0.7553956834532374, "ask": 0.8236330935251799, "ev": -0.07839424640287769}, "0.85-0.90": {"n": 193, "hit": 0.8393782383419689, "ask": 0.8701554404145078, "ev": -0.038670971502590676}, "0.90-0.95": {"n": 252, "hit": 0.8412698412698413, "ask": 0.9204761904761904, "ev": -0.08431715476190477}, "0.95+": {"n": 114, "hit": 0.9824561403508771, "ask": 0.9703947368421053, "ev": 0.010065344298245635}, "lt0.60": {"n": 6, "hit": 0.16666666666666666, "ask": 0.42999999999999994, "ev": -0.28009599999999996}}
- protected_by_side: {"yes": {"n": 747, "hit": 0.8246318607764391, "ask": 0.8832797858099062, "ev": -0.06549466064257028}}
- protected_bust_causes: {"n": 747, "busts": 131, "bust_rate": 0.1753681392235609, "postgame_coverage_of_busts": 0.06870229007633588, "cause_counts": {"unknown_no_postgame": 122, "blowout": 5, "normal_shortfall": 4}, "cause_share_of_legs": {"unknown_no_postgame": 0.16331994645247658, "blowout": 0.006693440428380187, "normal_shortfall": 0.00535475234270415}}
- matched_nonprotected_bust_causes: {"n": 1666, "busts": 216, "bust_rate": 0.12965186074429771, "postgame_coverage_of_busts": 0.39814814814814814, "cause_counts": {"unknown_no_postgame": 130, "normal_shortfall": 56, "reduced_minutes": 15, "blowout": 15}, "cause_share_of_legs": {"unknown_no_postgame": 0.07803121248499399, "normal_shortfall": 0.03361344537815126, "reduced_minutes": 0.00900360144057623, "blowout": 0.00900360144057623}}

| sport | family | side | band | n_prot | hit_prot | ask_prot | n_nonprot | hit_nonprot | ask_nonprot |
|---|---|---|---|---|---|---|---|---|---|
| NBA | reb | yes | 0.90-0.95 | 101 | 0.8614 | 0.9205 | 257 | 0.9339 | 0.9208 |
| NBA | reb | yes | 0.95+ | 53 | 0.9811 | 0.9704 | 76 | 0.9737 | 0.9600 |
| NBA | pts | yes | 0.85-0.90 | 51 | 0.7843 | 0.8669 | 75 | 0.8800 | 0.8696 |
| NBA | reb | yes | 0.85-0.90 | 45 | 0.8889 | 0.8700 | 158 | 0.8861 | 0.8717 |
| NBA | pts | yes | 0.90-0.95 | 43 | 0.7907 | 0.9203 | 82 | 0.8780 | 0.9166 |
| NBA | threes | yes | 0.90-0.95 | 42 | 0.9048 | 0.9232 | 94 | 0.9362 | 0.9168 |
| NBA | ast | yes | 0.90-0.95 | 38 | 0.8158 | 0.9196 | 82 | 0.8780 | 0.9215 |
| NBA | reb | yes | 0.80-0.85 | 35 | 0.7714 | 0.8269 | 83 | 0.8313 | 0.8229 |
| NBA | threes | yes | 0.85-0.90 | 32 | 0.9062 | 0.8706 | 110 | 0.8727 | 0.8737 |
| NBA | threes | yes | 0.80-0.85 | 32 | 0.8438 | 0.8231 | 63 | 0.8254 | 0.8255 |
| NBA | ast | yes | 0.95+ | 30 | 0.9667 | 0.9747 | 45 | 0.9333 | 0.9639 |
| NBA | ast | yes | 0.85-0.90 | 26 | 0.9231 | 0.8760 | 64 | 0.9219 | 0.8736 |
| NBA | pts | yes | 0.80-0.85 | 23 | 0.6957 | 0.8280 | 48 | 0.7917 | 0.8241 |
| NBA | ast | yes | 0.80-0.85 | 20 | 0.7500 | 0.8210 | 45 | 0.8222 | 0.8221 |
| NBA | pra | yes | 0.85-0.90 | 14 | 0.7143 | 0.8671 | 10 | 0.8000 | 0.8645 |
| NFL | recyds | yes | 0.80-0.85 | 13 | 0.5385 | 0.8177 | 20 | 0.7000 | 0.8193 |
| NFL | recyds | yes | 0.85-0.90 | 10 | 0.6000 | 0.8710 | 24 | 0.8750 | 0.8660 |
| NBA | pts | yes | 0.75-0.80 | 9 | 0.4444 | 0.7656 | 24 | 0.8333 | 0.7717 |
| NBA | threes | yes | 0.95+ | 9 | 1.0000 | 0.9633 | 5 | 0.8000 | 0.9560 |
| NFL | rec | yes | 0.90-0.95 | 8 | 0.7500 | 0.9225 | 3 | 1.0000 | 0.9167 |
| NFL | pass | yes | 0.90-0.95 | 7 | 0.5714 | 0.9171 | 2 | 1.0000 | 0.9050 |
| NBA | pra | yes | 0.90-0.95 | 7 | 0.8571 | 0.9136 | 2 | 0.5000 | 0.9200 |
| NBA | other | yes | lt0.60 | 6 | 0.1667 | 0.4300 | NA | NA | NA |
| NBA | pra | yes | 0.80-0.85 | 6 | 0.8333 | 0.8200 | 11 | 0.7273 | 0.8141 |
| NFL | rec | yes | 0.80-0.85 | 6 | 0.8333 | 0.8233 | 2 | 1.0000 | 0.8100 |

### forward_main_sports: forward 2026-12-18..26, main sports
- protected_raw: {"n": 729, "hit": 0.8326474622770919, "mean_ask": 0.8874211248285322, "ev_after_fee": -0.061517019890260635}
- nonprotected_raw: {"n": 1753, "hit": 0.8807758128921849, "mean_ask": 0.8816086708499715, "ev_after_fee": -0.007863036223616659}
- matched_strata: 37
- protected_match_coverage: 0.9423868312757202
- matched: {"protected_hit": 0.8384279475982532, "nonprotected_hit_matched": 0.867060323856187, "protected_ask": 0.8903275109170306, "nonprotected_ask_matched": 0.8873140759735599, "protected_ev": -0.058522905749636096, "nonprotected_ev_matched": -0.027063480986600476, "hit_gap_protected_minus_nonprotected": -0.0286323762579338, "ask_gap_protected_minus_nonprotected": 0.0030134349434706165, "ev_gap_protected_minus_nonprotected": -0.03145942476303562, "pnl_diff_t_min_cluster": -3.23644059202914, "pnl_diff_p_two_sided": 0.023040214269697268}
- protected_by_sport: {"NBA": {"n": 642, "hit": 0.8489096573208723, "ask": 0.8905295950155764, "ev": -0.048208115264797506}, "NFL": {"n": 87, "hit": 0.7126436781609196, "ask": 0.8644827586206898, "ev": -0.15972755747126438}}
- protected_by_family: {"ast": {"n": 117, "hit": 0.8547008547008547, "ask": 0.9014529914529913, "ev": -0.05270393162393164}, "blk": {"n": 1, "hit": 1.0, "ask": 0.99, "ev": 0.009307000000000008}, "pass": {"n": 18, "hit": 0.6111111111111112, "ask": 0.8813888888888889, "ev": -0.2773122916666667}, "pra": {"n": 31, "hit": 0.8064516129032258, "ask": 0.8764516129032256, "ev": -0.07741988709677422}, "pts": {"n": 135, "hit": 0.7703703703703704, "ask": 0.8703703703703703, "ev": -0.10768685555555556}, "reb": {"n": 238, "hit": 0.8823529411764706, "ask": 0.9047689075630254, "ev": -0.02824275315126051}, "rec": {"n": 27, "hit": 0.8148148148148148, "ask": 0.8855555555555555, "ev": -0.07759322222222223}, "recyds": {"n": 32, "hit": 0.59375, "ask": 0.84078125, "ev": -0.2561504453125}, "rush": {"n": 10, "hit": 1.0, "ask": 0.8530000000000001, "ev": 0.13871550000000002}, "threes": {"n": 120, "hit": 0.875, "ask": 0.8771249999999999, "ev": -0.009441997916666674}}
- protected_by_band: {"0.70-0.75": {"n": 16, "hit": 0.625, "ask": 0.719375, "ev": -0.1084909375}, "0.75-0.80": {"n": 25, "hit": 0.56, "ask": 0.7664000000000002, "ev": -0.21891600000000003}, "0.80-0.85": {"n": 134, "hit": 0.7611940298507462, "ask": 0.823768656716418, "ev": -0.07272524067164178}, "0.85-0.90": {"n": 191, "hit": 0.837696335078534, "ask": 0.8701047120418848, "ev": -0.04030465183246073}, "0.90-0.95": {"n": 251, "hit": 0.8406374501992032, "ask": 0.9203984063745019, "ev": -0.08487639442231076}, "0.95+": {"n": 112, "hit": 0.9821428571428571, "ask": 0.9702232142857143, "ev": 0.009912439732142878}}
- protected_by_side: {"yes": {"n": 729, "hit": 0.8326474622770919, "ask": 0.8874211248285322, "ev": -0.061517019890260635}}
- protected_bust_causes: {"n": 729, "busts": 122, "bust_rate": 0.1673525377229081, "postgame_coverage_of_busts": 0.07377049180327869, "cause_counts": {"unknown_no_postgame": 113, "blowout": 5, "normal_shortfall": 4}, "cause_share_of_legs": {"unknown_no_postgame": 0.1550068587105624, "blowout": 0.006858710562414266, "normal_shortfall": 0.0054869684499314125}}
- matched_nonprotected_bust_causes: {"n": 320, "busts": 47, "bust_rate": 0.146875, "postgame_coverage_of_busts": 0.6382978723404256, "cause_counts": {"unknown_no_postgame": 17, "normal_shortfall": 15, "blowout": 11, "reduced_minutes": 4}, "cause_share_of_legs": {"unknown_no_postgame": 0.053125, "normal_shortfall": 0.046875, "blowout": 0.034375, "reduced_minutes": 0.0125}}

| sport | family | side | band | n_prot | hit_prot | ask_prot | n_nonprot | hit_nonprot | ask_nonprot |
|---|---|---|---|---|---|---|---|---|---|
| NBA | reb | yes | 0.90-0.95 | 101 | 0.8614 | 0.9205 | 41 | 0.9024 | 0.9229 |
| NBA | reb | yes | 0.95+ | 53 | 0.9811 | 0.9704 | 6 | 1.0000 | 0.9567 |
| NBA | pts | yes | 0.85-0.90 | 51 | 0.7843 | 0.8669 | 22 | 0.8636 | 0.8705 |
| NBA | reb | yes | 0.85-0.90 | 45 | 0.8889 | 0.8700 | 32 | 0.8438 | 0.8719 |
| NBA | pts | yes | 0.90-0.95 | 43 | 0.7907 | 0.9203 | 25 | 0.9200 | 0.9164 |
| NBA | threes | yes | 0.90-0.95 | 42 | 0.9048 | 0.9232 | 19 | 1.0000 | 0.9179 |
| NBA | ast | yes | 0.90-0.95 | 38 | 0.8158 | 0.9196 | 18 | 0.8333 | 0.9122 |
| NBA | reb | yes | 0.80-0.85 | 33 | 0.7879 | 0.8267 | 23 | 0.7826 | 0.8235 |
| NBA | threes | yes | 0.85-0.90 | 32 | 0.9062 | 0.8706 | 25 | 0.8000 | 0.8704 |
| NBA | threes | yes | 0.80-0.85 | 30 | 0.8333 | 0.8237 | 14 | 0.9286 | 0.8229 |
| NBA | ast | yes | 0.95+ | 30 | 0.9667 | 0.9747 | 3 | 1.0000 | 0.9567 |
| NBA | ast | yes | 0.85-0.90 | 25 | 0.9200 | 0.8762 | 16 | 0.9375 | 0.8806 |
| NBA | pts | yes | 0.80-0.85 | 23 | 0.6957 | 0.8280 | 16 | 0.6875 | 0.8281 |
| NBA | ast | yes | 0.80-0.85 | 19 | 0.7895 | 0.8216 | 6 | 1.0000 | 0.8233 |
| NBA | pra | yes | 0.85-0.90 | 14 | 0.7143 | 0.8671 | 8 | 0.7500 | 0.8662 |
| NFL | recyds | yes | 0.80-0.85 | 13 | 0.5385 | 0.8177 | 2 | 0.0000 | 0.8000 |
| NFL | recyds | yes | 0.85-0.90 | 10 | 0.6000 | 0.8710 | 3 | 1.0000 | 0.8667 |
| NBA | threes | yes | 0.95+ | 9 | 1.0000 | 0.9633 | 1 | 1.0000 | 0.9500 |
| NFL | rec | yes | 0.90-0.95 | 8 | 0.7500 | 0.9225 | 2 | 1.0000 | 0.9100 |
| NBA | pts | yes | 0.75-0.80 | 7 | 0.5714 | 0.7629 | 1 | 0.0000 | 0.7550 |
| NBA | pra | yes | 0.90-0.95 | 7 | 0.8571 | 0.9136 | 2 | 0.5000 | 0.9200 |
| NFL | pass | yes | 0.90-0.95 | 7 | 0.5714 | 0.9171 | NA | NA | NA |
| NBA | pra | yes | 0.80-0.85 | 6 | 0.8333 | 0.8200 | 8 | 0.6250 | 0.8156 |
| NBA | pts | yes | 0.95+ | 6 | 1.0000 | 0.9533 | 2 | 1.0000 | 0.9600 |
| NFL | rec | yes | 0.80-0.85 | 6 | 0.8333 | 0.8233 | 1 | 1.0000 | 0.8000 |

### pre_forward_main_sports: before 2026-12-18, main sports
- protected_raw: {"n": 18, "hit": 0.5, "mean_ask": 0.7155555555555556, "ev_after_fee": -0.22658911111111107}
- nonprotected_raw: {"n": 4873, "hit": 0.8465011286681715, "mean_ask": 0.8402472809357685, "ev_after_fee": -0.0023277791401600696}
- matched_strata: 5
- protected_match_coverage: 0.4444444444444444
- matched: {"protected_hit": 0.5, "nonprotected_hit_matched": 0.8428132038768685, "protected_ask": 0.8150000000000001, "nonprotected_ask_matched": 0.8169672498179874, "protected_ev": -0.32549300000000003, "nonprotected_ev_matched": 0.015455981018911536, "hit_gap_protected_minus_nonprotected": -0.34281320387686853, "ask_gap_protected_minus_nonprotected": -0.0019672498179873488, "ev_gap_protected_minus_nonprotected": -0.3409489810189116, "pnl_diff_t_min_cluster": -18.046995470068957, "pnl_diff_p_two_sided": 0.035239628621119845}
- protected_by_sport: {"NBA": {"n": 18, "hit": 0.5, "ask": 0.7155555555555556, "ev": -0.22658911111111107}}
- protected_by_family: {"ast": {"n": 2, "hit": 0.5, "ask": 0.8400000000000001, "ev": -0.349345}, "other": {"n": 10, "hit": 0.5, "ask": 0.6359999999999999, "ev": -0.14746599999999999}, "pts": {"n": 2, "hit": 0.0, "ask": 0.775, "ev": -0.7872045000000001}, "reb": {"n": 2, "hit": 0.5, "ask": 0.83, "ev": -0.33986999999999995}, "threes": {"n": 2, "hit": 1.0, "ask": 0.815, "ev": 0.17444749999999998}}
- protected_by_band: {"0.75-0.80": {"n": 2, "hit": 0.0, "ask": 0.775, "ev": -0.7872045000000001}, "0.80-0.85": {"n": 5, "hit": 0.6, "ask": 0.82, "ev": -0.23032360000000002}, "0.85-0.90": {"n": 2, "hit": 1.0, "ask": 0.875, "ev": 0.11734549999999999}, "0.90-0.95": {"n": 1, "hit": 1.0, "ask": 0.94, "ev": 0.056052000000000046}, "0.95+": {"n": 2, "hit": 1.0, "ask": 0.98, "ev": 0.018628000000000016}, "lt0.60": {"n": 6, "hit": 0.16666666666666666, "ask": 0.42999999999999994, "ev": -0.28009599999999996}}
- protected_by_side: {"yes": {"n": 18, "hit": 0.5, "ask": 0.7155555555555556, "ev": -0.22658911111111107}}
- protected_bust_causes: {"n": 18, "busts": 9, "bust_rate": 0.5, "postgame_coverage_of_busts": 0.0, "cause_counts": {"unknown_no_postgame": 9}, "cause_share_of_legs": {"unknown_no_postgame": 0.5}}
- matched_nonprotected_bust_causes: {"n": 219, "busts": 34, "bust_rate": 0.1552511415525114, "postgame_coverage_of_busts": 0.2647058823529412, "cause_counts": {"unknown_no_postgame": 25, "normal_shortfall": 9}, "cause_share_of_legs": {"unknown_no_postgame": 0.1141552511415525, "normal_shortfall": 0.0410958904109589}}

| sport | family | side | band | n_prot | hit_prot | ask_prot | n_nonprot | hit_nonprot | ask_nonprot |
|---|---|---|---|---|---|---|---|---|---|
| NBA | other | yes | lt0.60 | 6 | 0.1667 | 0.4300 | NA | NA | NA |
| NBA | threes | yes | 0.80-0.85 | 2 | 1.0000 | 0.8150 | 49 | 0.7959 | 0.8262 |
| NBA | other | yes | 0.95+ | 2 | 1.0000 | 0.9800 | NA | NA | NA |
| NBA | pts | yes | 0.75-0.80 | 2 | 0.0000 | 0.7750 | 23 | 0.8696 | 0.7724 |
| NBA | reb | yes | 0.80-0.85 | 2 | 0.5000 | 0.8300 | 60 | 0.8500 | 0.8227 |
| NBA | ast | yes | 0.80-0.85 | 1 | 0.0000 | 0.8100 | 39 | 0.7949 | 0.8219 |
| NBA | other | yes | 0.90-0.95 | 1 | 1.0000 | 0.9400 | NA | NA | NA |
| NBA | ast | yes | 0.85-0.90 | 1 | 1.0000 | 0.8700 | 48 | 0.9167 | 0.8712 |
| NBA | other | yes | 0.85-0.90 | 1 | 1.0000 | 0.8800 | NA | NA | NA |

### ncaab_shadow: NCAAB shadow

- same_line_pairs_all: {"label": "same player/game/stat/threshold/side PROT vs STD, all dates", "pairs": 72, "prot_ask": 0.8843055555555556, "std_ask": 0.8684722222222222, "premium_prot_minus_std": 0.015833333333333324, "prot_hit": 0.8194444444444444, "std_hit": 0.8194444444444444, "outcome_disagreements": 0, "prot_ev": -0.071881625, "std_ev": -0.05688343055555556, "prot_void_or_saved": 0}
- same_line_pairs_forward: {"label": "same-line PROT vs STD, forward", "pairs": 72, "prot_ask": 0.8843055555555556, "std_ask": 0.8684722222222222, "premium_prot_minus_std": 0.015833333333333324, "prot_hit": 0.8194444444444444, "std_hit": 0.8194444444444444, "outcome_disagreements": 0, "prot_ev": -0.071881625, "std_ev": -0.05688343055555556, "prot_void_or_saved": 0}
## Stage 2 — walk-forward GPU models (binary bust + multiclass bust cause)
| fold | kind | window | train aux/real/prot | test n (prot) | overlap | main LL mkt/ens | main AUC mkt/ens | prot LL mkt/ens | prot AUC mkt/ens | cause LL ens/prior | cause-of-bust acc (n) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| wf1 | wf | 2026-10-21..2026-11-05 | 631682/0/0 | 785 (0) | 0 | 0.4283/0.4325 | 0.722/0.721 | NA/NA | NA/NA | NA/NA | NA (0) |
| wf2 | wf | 2026-11-08..2026-11-21 | 639004/785/0 | 968 (8) | 0 | 0.4015/0.4345 | 0.695/0.632 | 0.9030/1.2107 | 0.781/0.438 | NA/NA | NA (0) |
| wf3 | wf | 2026-11-22..2026-12-02 | 652528/1753/8 | 1548 (6) | 0 | 0.3951/0.4088 | 0.710/0.676 | 0.2695/0.2956 | 0.900/0.800 | NA/NA | NA (0) |
| wf4 | wf | 2026-12-03..2026-12-17 | 662344/3301/14 | 2146 (0) | 0 | 0.3660/0.4129 | 0.670/0.591 | NA/NA | NA/NA | NA/NA | NA (0) |
| forward | forward | 2026-12-18..2026-12-26 | 679109/5447/14 | 2558 (729) | 0 | 0.3735/0.3896 | 0.658/0.636 | 0.4366/0.4445 | 0.664/0.659 | 0.1226/0.1318 | 0.444 (9) |
- wf1 NCAAB shadow: n=26 LL mkt/ens 0.3330/0.3545
- wf2 NCAAB shadow: n=2 LL mkt/ens 0.8045/1.0608
- wf3 NCAAB shadow: n=102 LL mkt/ens 0.4265/0.4032
- wf4 NCAAB shadow: n=474 LL mkt/ens 0.4509/0.4749
- forward protected cause-of-bust true {"dnp": 0, "reduced_minutes": 0, "blowout": 5, "normal_shortfall": 4} predicted {"dnp": 0, "reduced_minutes": 0, "blowout": 0, "normal_shortfall": 9}
- forward NCAAB shadow: n=76 LL mkt/ens 0.3457/0.3427

## Stage 3 — replacement strategies at real Kalshi prices (fee 0.07*P*(1-P))
- alternative coverage: {"protected_legs": 747, "with_same_player_safer_line": 10, "with_same_player_same_line_standard": 72, "with_other_similar_price_same_game": 605, "pool_size": 28598, "pool_graded": 6384}
- alternative rules: {"same_player_safer_line": "same base series/game/subject/side, standard (non-PROT) listing, YES: lower threshold, NO: higher threshold, ask >= protected ask - 0.02, graded", "other_similar_price": "other nonprotected graded leg in same game, different subject, |ask - protected ask| <= 0.04", "standard_same_line": "same player/stat/threshold/side standard listing (switch protection off), graded", "existence": "alternatives must appear in exported real Kalshi legs/listings (ticket export, legs_all, combo legs, Dec 2 scout scan, injury-lag listings)"}
- veto thresholds: {"method": "within-slice quantile (1-frac) of ensemble bust scores from strictly earlier OOS folds, same slice; if earlier slice has < 10 scored legs, threshold = (1-frac) quantile of earlier OOS main-sport legs with ask>=0.80 (source logged per fold); actual fraction flagged is always reported", "fractions": [0.05, 0.1, 0.15, 0.2, 0.3, 0.4]}

| slice | rule | strategy | status | fwd slice n | fwd played n | fwd actual frac flagged | fwd frac removed/replaced | fwd W/L | fwd pnl | fwd keep pnl | fwd delta | fwd delta t | wf delta | wf delta t | wf frac flagged | bonf p | BH q | reasons |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| protected_main | always | skip | SHADOW | 729 | 0 | 1.000 | 1.000 | 0/0 | 0.0000 | -0.0615 | 0.0615 | 3.25 | 0.1752 | 1.02 | 1.000 | 1.0000 | 0.2038 | forward_n<50,forward_wins_or_losses<3,wf_delta_cluster_t<2,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | always | repl_same_player_safer_else_keep | REJECT | 729 | 729 | 1.000 | 0.011 | 609/120 | -0.0597 | -0.0615 | 0.0018 | 0.98 | -0.0142 | -1.17 | 1.000 | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | always | repl_same_player_safer_else_skip | SHADOW | 729 | 8 | 1.000 | 1.000 | 8/0 | 0.0010 | -0.0615 | 0.0625 | 3.31 | 0.1852 | 1.03 | 1.000 | 1.0000 | 0.2038 | forward_n<50,forward_wins_or_losses<3,wf_delta_cluster_t<2,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | always | repl_other_similar_else_keep | SHADOW | 729 | 729 | 1.000 | 0.822 | 658/71 | 0.0077 | -0.0615 | 0.0692 | 2.45 | 0.1476 | 1.22 | 1.000 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | always | repl_other_similar_else_skip | SHADOW | 729 | 599 | 1.000 | 1.000 | 547/52 | 0.0144 | -0.0615 | 0.0759 | 2.68 | 0.2439 | 1.21 | 1.000 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | always | switch_to_standard_same_line_else_keep | SHADOW | 729 | 729 | 1.000 | 0.099 | 607/122 | -0.0600 | -0.0615 | 0.0015 | 2.09 | 0.0000 | NA | 1.000 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_5pct | skip | SHADOW | 729 | 704 | 0.034 | 0.034 | 592/112 | -0.0555 | -0.0615 | 0.0061 | 1.90 | 0.0039 | 0.88 | 0.143 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_5pct | repl_same_player_safer_else_keep | REJECT | 729 | 729 | 0.034 | 0.001 | 607/122 | -0.0616 | -0.0615 | -0.0001 | -0.99 | 0.0000 | NA | 0.143 | 1.0000 | 0.8225 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_5pct | repl_same_player_safer_else_skip | SHADOW | 729 | 705 | 0.034 | 0.034 | 593/112 | -0.0553 | -0.0615 | 0.0062 | 1.96 | 0.0039 | 0.88 | 0.143 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_5pct | repl_other_similar_else_keep | SHADOW | 729 | 729 | 0.034 | 0.027 | 613/116 | -0.0534 | -0.0615 | 0.0081 | 1.59 | 0.0000 | NA | 0.143 | 1.0000 | 0.2090 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_5pct | repl_other_similar_else_skip | SHADOW | 729 | 724 | 0.034 | 0.034 | 610/114 | -0.0520 | -0.0615 | 0.0095 | 2.08 | 0.0039 | 0.88 | 0.143 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_5pct | switch_to_standard_same_line_else_keep | REJECT | 729 | 729 | 0.034 | 0.000 | 607/122 | -0.0615 | -0.0615 | 0.0000 | NA | 0.0000 | NA | 0.143 | NA | NA | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_10pct | skip | SHADOW | 729 | 672 | 0.078 | 0.078 | 569/103 | -0.0512 | -0.0615 | 0.0103 | 2.02 | 0.0039 | 0.88 | 0.143 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_10pct | repl_same_player_safer_else_keep | REJECT | 729 | 729 | 0.078 | 0.003 | 607/122 | -0.0618 | -0.0615 | -0.0003 | -1.21 | 0.0000 | NA | 0.143 | 1.0000 | 0.8604 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_10pct | repl_same_player_safer_else_skip | SHADOW | 729 | 674 | 0.078 | 0.078 | 571/103 | -0.0509 | -0.0615 | 0.0106 | 2.07 | 0.0039 | 0.88 | 0.143 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_10pct | repl_other_similar_else_keep | REJECT | 729 | 729 | 0.078 | 0.059 | 615/114 | -0.0508 | -0.0615 | 0.0107 | 1.31 | 0.0000 | NA | 0.143 | 1.0000 | 0.2226 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_10pct | repl_other_similar_else_skip | SHADOW | 729 | 715 | 0.078 | 0.078 | 606/109 | -0.0474 | -0.0615 | 0.0141 | 1.70 | 0.0039 | 0.88 | 0.143 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_10pct | switch_to_standard_same_line_else_keep | REJECT | 729 | 729 | 0.078 | 0.003 | 607/122 | -0.0615 | -0.0615 | 0.0000 | 0.99 | 0.0000 | NA | 0.143 | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_15pct | skip | SHADOW | 729 | 428 | 0.413 | 0.413 | 381/47 | -0.0215 | -0.0615 | 0.0400 | 2.60 | 0.0039 | 0.88 | 0.143 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_15pct | repl_same_player_safer_else_keep | REJECT | 729 | 729 | 0.413 | 0.011 | 609/120 | -0.0597 | -0.0615 | 0.0018 | 0.98 | 0.0000 | NA | 0.143 | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_15pct | repl_same_player_safer_else_skip | SHADOW | 729 | 436 | 0.413 | 0.413 | 389/47 | -0.0205 | -0.0615 | 0.0410 | 2.65 | 0.0039 | 0.88 | 0.143 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_15pct | repl_other_similar_else_keep | SHADOW | 729 | 729 | 0.413 | 0.325 | 638/91 | -0.0200 | -0.0615 | 0.0415 | 1.80 | 0.0000 | NA | 0.143 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_15pct | repl_other_similar_else_skip | SHADOW | 729 | 665 | 0.413 | 0.413 | 585/80 | -0.0187 | -0.0615 | 0.0428 | 1.83 | 0.0039 | 0.88 | 0.143 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_15pct | switch_to_standard_same_line_else_keep | REJECT | 729 | 729 | 0.413 | 0.047 | 607/122 | -0.0613 | -0.0615 | 0.0002 | 0.84 | 0.0000 | NA | 0.143 | 1.0000 | 0.2530 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_20pct | skip | SHADOW | 729 | 385 | 0.472 | 0.472 | 343/42 | -0.0209 | -0.0615 | 0.0406 | 2.54 | 0.0605 | 1.24 | 0.214 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_20pct | repl_same_player_safer_else_keep | REJECT | 729 | 729 | 0.472 | 0.011 | 609/120 | -0.0597 | -0.0615 | 0.0018 | 0.98 | 0.0000 | NA | 0.214 | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_20pct | repl_same_player_safer_else_skip | SHADOW | 729 | 393 | 0.472 | 0.472 | 351/42 | -0.0200 | -0.0615 | 0.0416 | 2.60 | 0.0605 | 1.24 | 0.214 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_20pct | repl_other_similar_else_keep | SHADOW | 729 | 729 | 0.472 | 0.373 | 637/92 | -0.0215 | -0.0615 | 0.0401 | 1.64 | 0.0707 | 1.14 | 0.214 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_20pct | repl_other_similar_else_skip | SHADOW | 729 | 657 | 0.472 | 0.472 | 579/78 | -0.0176 | -0.0615 | 0.0439 | 1.79 | 0.0747 | 1.22 | 0.214 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_20pct | switch_to_standard_same_line_else_keep | SHADOW | 729 | 729 | 0.472 | 0.053 | 607/122 | -0.0611 | -0.0615 | 0.0004 | 1.53 | 0.0000 | NA | 0.214 | 1.0000 | 0.2090 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_30pct | skip | SHADOW | 729 | 332 | 0.545 | 0.545 | 297/35 | -0.0187 | -0.0615 | 0.0428 | 2.56 | 0.0403 | 0.70 | 0.357 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_30pct | repl_same_player_safer_else_keep | REJECT | 729 | 729 | 0.545 | 0.011 | 609/120 | -0.0597 | -0.0615 | 0.0018 | 0.98 | -0.0068 | -1.17 | 0.357 | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_30pct | repl_same_player_safer_else_skip | SHADOW | 729 | 340 | 0.545 | 0.545 | 305/35 | -0.0177 | -0.0615 | 0.0438 | 2.62 | 0.0457 | 0.83 | 0.357 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_30pct | repl_other_similar_else_keep | REJECT | 729 | 729 | 0.545 | 0.439 | 636/93 | -0.0231 | -0.0615 | 0.0384 | 1.47 | 0.0707 | 1.14 | 0.357 | 1.0000 | 0.2090 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_30pct | repl_other_similar_else_skip | SHADOW | 729 | 652 | 0.545 | 0.545 | 575/77 | -0.0173 | -0.0615 | 0.0442 | 1.70 | 0.0626 | 0.92 | 0.357 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_30pct | switch_to_standard_same_line_else_keep | SHADOW | 729 | 729 | 0.545 | 0.064 | 607/122 | -0.0608 | -0.0615 | 0.0007 | 2.07 | 0.0000 | NA | 0.357 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_40pct | skip | SHADOW | 729 | 318 | 0.564 | 0.564 | 286/32 | -0.0162 | -0.0615 | 0.0453 | 2.68 | 0.0841 | 1.05 | 0.500 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_40pct | repl_same_player_safer_else_keep | REJECT | 729 | 729 | 0.564 | 0.011 | 609/120 | -0.0597 | -0.0615 | 0.0018 | 0.98 | -0.0142 | -1.17 | 0.500 | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_40pct | repl_same_player_safer_else_skip | SHADOW | 729 | 326 | 0.564 | 0.564 | 294/32 | -0.0153 | -0.0615 | 0.0463 | 2.74 | 0.0941 | 1.06 | 0.500 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_40pct | repl_other_similar_else_keep | SHADOW | 729 | 729 | 0.564 | 0.457 | 639/90 | -0.0190 | -0.0615 | 0.0425 | 1.64 | 0.1422 | 1.17 | 0.500 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_40pct | repl_other_similar_else_skip | SHADOW | 729 | 651 | 0.564 | 0.564 | 577/74 | -0.0134 | -0.0615 | 0.0481 | 1.84 | 0.1219 | 1.26 | 0.500 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_40pct | switch_to_standard_same_line_else_keep | SHADOW | 729 | 729 | 0.564 | 0.066 | 607/122 | -0.0608 | -0.0615 | 0.0007 | 1.99 | 0.0000 | NA | 0.500 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | always | skip | SHADOW | 642 | 0 | 1.000 | 1.000 | 0/0 | 0.0000 | -0.0482 | 0.0482 | 2.67 | 0.1752 | 1.02 | 1.000 | 1.0000 | 0.2038 | forward_n<50,forward_wins_or_losses<3,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | always | repl_same_player_safer_else_keep | REJECT | 642 | 642 | 1.000 | 0.008 | 546/96 | -0.0475 | -0.0482 | 0.0007 | 0.44 | -0.0142 | -1.17 | 1.000 | 1.0000 | 0.3511 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | always | repl_same_player_safer_else_skip | SHADOW | 642 | 5 | 1.000 | 1.000 | 5/0 | 0.0005 | -0.0482 | 0.0487 | 2.70 | 0.1852 | 1.03 | 1.000 | 1.0000 | 0.2038 | forward_n<50,forward_wins_or_losses<3,wf_delta_cluster_t<2,forward_delta_cluster_t<3,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | always | repl_other_similar_else_keep | SHADOW | 642 | 642 | 1.000 | 0.861 | 588/54 | 0.0179 | -0.0482 | 0.0661 | 2.23 | 0.1476 | 1.22 | 1.000 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | always | repl_other_similar_else_skip | SHADOW | 642 | 553 | 1.000 | 1.000 | 509/44 | 0.0183 | -0.0482 | 0.0665 | 2.23 | 0.2439 | 1.21 | 1.000 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | always | switch_to_standard_same_line_else_keep | SHADOW | 642 | 642 | 1.000 | 0.095 | 545/97 | -0.0469 | -0.0482 | 0.0013 | 2.66 | 0.0000 | NA | 1.000 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_5pct | skip | REJECT | 642 | 627 | 0.023 | 0.023 | 535/92 | -0.0459 | -0.0482 | 0.0023 | 1.13 | 0.0039 | 0.88 | 0.143 | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_5pct | repl_same_player_safer_else_keep | REJECT | 642 | 642 | 0.023 | 0.000 | 545/97 | -0.0482 | -0.0482 | 0.0000 | NA | 0.0000 | NA | 0.143 | NA | NA | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_5pct | repl_same_player_safer_else_skip | REJECT | 642 | 627 | 0.023 | 0.023 | 535/92 | -0.0459 | -0.0482 | 0.0023 | 1.13 | 0.0039 | 0.88 | 0.143 | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_5pct | repl_other_similar_else_keep | REJECT | 642 | 642 | 0.023 | 0.023 | 548/94 | -0.0437 | -0.0482 | 0.0045 | 1.33 | 0.0000 | NA | 0.143 | 1.0000 | 0.2226 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_5pct | repl_other_similar_else_skip | REJECT | 642 | 642 | 0.023 | 0.023 | 548/94 | -0.0437 | -0.0482 | 0.0045 | 1.33 | 0.0039 | 0.88 | 0.143 | 1.0000 | 0.2226 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_5pct | switch_to_standard_same_line_else_keep | REJECT | 642 | 642 | 0.023 | 0.000 | 545/97 | -0.0482 | -0.0482 | 0.0000 | NA | 0.0000 | NA | 0.143 | NA | NA | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_10pct | skip | REJECT | 642 | 601 | 0.064 | 0.064 | 515/86 | -0.0436 | -0.0482 | 0.0046 | 1.15 | 0.0039 | 0.88 | 0.143 | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_10pct | repl_same_player_safer_else_keep | REJECT | 642 | 642 | 0.064 | 0.002 | 545/97 | -0.0484 | -0.0482 | -0.0002 | -1.00 | 0.0000 | NA | 0.143 | 1.0000 | 0.8225 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_10pct | repl_same_player_safer_else_skip | REJECT | 642 | 602 | 0.064 | 0.064 | 516/86 | -0.0436 | -0.0482 | 0.0046 | 1.17 | 0.0039 | 0.88 | 0.143 | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_10pct | repl_other_similar_else_keep | REJECT | 642 | 642 | 0.064 | 0.051 | 548/94 | -0.0438 | -0.0482 | 0.0044 | 0.63 | 0.0000 | NA | 0.143 | 1.0000 | 0.3048 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_10pct | repl_other_similar_else_skip | REJECT | 642 | 634 | 0.064 | 0.064 | 542/92 | -0.0428 | -0.0482 | 0.0054 | 0.77 | 0.0039 | 0.88 | 0.143 | 1.0000 | 0.2649 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_10pct | switch_to_standard_same_line_else_keep | REJECT | 642 | 642 | 0.064 | 0.003 | 545/97 | -0.0482 | -0.0482 | 0.0000 | 0.98 | 0.0000 | NA | 0.143 | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_15pct | skip | SHADOW | 642 | 389 | 0.394 | 0.394 | 349/40 | -0.0180 | -0.0482 | 0.0302 | 2.05 | 0.0039 | 0.88 | 0.143 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_15pct | repl_same_player_safer_else_keep | REJECT | 642 | 642 | 0.394 | 0.008 | 546/96 | -0.0475 | -0.0482 | 0.0007 | 0.44 | 0.0000 | NA | 0.143 | 1.0000 | 0.3511 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_15pct | repl_same_player_safer_else_skip | SHADOW | 642 | 394 | 0.394 | 0.394 | 354/40 | -0.0176 | -0.0482 | 0.0306 | 2.08 | 0.0039 | 0.88 | 0.143 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_15pct | repl_other_similar_else_keep | SHADOW | 642 | 642 | 0.394 | 0.324 | 570/72 | -0.0104 | -0.0482 | 0.0378 | 1.57 | 0.0000 | NA | 0.143 | 1.0000 | 0.2090 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_15pct | repl_other_similar_else_skip | SHADOW | 642 | 597 | 0.394 | 0.394 | 531/66 | -0.0121 | -0.0482 | 0.0361 | 1.51 | 0.0039 | 0.88 | 0.143 | 1.0000 | 0.2090 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_15pct | switch_to_standard_same_line_else_keep | REJECT | 642 | 642 | 0.394 | 0.045 | 545/97 | -0.0481 | -0.0482 | 0.0001 | 0.44 | 0.0000 | NA | 0.143 | 1.0000 | 0.3513 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_20pct | skip | SHADOW | 642 | 349 | 0.456 | 0.456 | 313/36 | -0.0184 | -0.0482 | 0.0298 | 1.88 | 0.0605 | 1.24 | 0.214 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_20pct | repl_same_player_safer_else_keep | REJECT | 642 | 642 | 0.456 | 0.008 | 546/96 | -0.0475 | -0.0482 | 0.0007 | 0.44 | 0.0000 | NA | 0.214 | 1.0000 | 0.3511 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_20pct | repl_same_player_safer_else_skip | SHADOW | 642 | 354 | 0.456 | 0.456 | 318/36 | -0.0179 | -0.0482 | 0.0303 | 1.91 | 0.0605 | 1.24 | 0.214 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_20pct | repl_other_similar_else_keep | REJECT | 642 | 642 | 0.456 | 0.375 | 569/73 | -0.0121 | -0.0482 | 0.0361 | 1.41 | 0.0707 | 1.14 | 0.214 | 1.0000 | 0.2158 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_20pct | repl_other_similar_else_skip | REJECT | 642 | 590 | 0.456 | 0.456 | 525/65 | -0.0122 | -0.0482 | 0.0360 | 1.40 | 0.0747 | 1.22 | 0.214 | 1.0000 | 0.2158 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_20pct | switch_to_standard_same_line_else_keep | REJECT | 642 | 642 | 0.456 | 0.051 | 545/97 | -0.0479 | -0.0482 | 0.0003 | 1.15 | 0.0000 | NA | 0.214 | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_30pct | skip | SHADOW | 642 | 296 | 0.539 | 0.539 | 267/29 | -0.0159 | -0.0482 | 0.0323 | 1.92 | 0.0403 | 0.70 | 0.357 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_30pct | repl_same_player_safer_else_keep | REJECT | 642 | 642 | 0.539 | 0.008 | 546/96 | -0.0475 | -0.0482 | 0.0007 | 0.44 | -0.0068 | -1.17 | 0.357 | 1.0000 | 0.3511 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_30pct | repl_same_player_safer_else_skip | SHADOW | 642 | 301 | 0.539 | 0.539 | 272/29 | -0.0154 | -0.0482 | 0.0328 | 1.95 | 0.0457 | 0.83 | 0.357 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_30pct | repl_other_similar_else_keep | REJECT | 642 | 642 | 0.539 | 0.450 | 568/74 | -0.0139 | -0.0482 | 0.0343 | 1.25 | 0.0707 | 1.14 | 0.357 | 1.0000 | 0.2382 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_30pct | repl_other_similar_else_skip | REJECT | 642 | 585 | 0.539 | 0.539 | 521/64 | -0.0119 | -0.0482 | 0.0363 | 1.32 | 0.0626 | 0.92 | 0.357 | 1.0000 | 0.2238 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_30pct | switch_to_standard_same_line_else_keep | SHADOW | 642 | 642 | 0.539 | 0.064 | 545/97 | -0.0476 | -0.0482 | 0.0006 | 2.63 | 0.0000 | NA | 0.357 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_40pct | skip | SHADOW | 642 | 285 | 0.556 | 0.556 | 259/26 | -0.0127 | -0.0482 | 0.0355 | 2.08 | 0.0841 | 1.05 | 0.500 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_40pct | repl_same_player_safer_else_keep | REJECT | 642 | 642 | 0.556 | 0.008 | 546/96 | -0.0475 | -0.0482 | 0.0007 | 0.44 | -0.0142 | -1.17 | 0.500 | 1.0000 | 0.3511 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_40pct | repl_same_player_safer_else_skip | SHADOW | 642 | 290 | 0.556 | 0.556 | 264/26 | -0.0122 | -0.0482 | 0.0360 | 2.11 | 0.0941 | 1.06 | 0.500 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_40pct | repl_other_similar_else_keep | REJECT | 642 | 642 | 0.556 | 0.467 | 571/71 | -0.0093 | -0.0482 | 0.0389 | 1.41 | 0.1422 | 1.17 | 0.500 | 1.0000 | 0.2158 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_40pct | repl_other_similar_else_skip | REJECT | 642 | 585 | 0.556 | 0.556 | 524/61 | -0.0073 | -0.0482 | 0.0409 | 1.47 | 0.1219 | 1.26 | 0.500 | 1.0000 | 0.2095 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_40pct | switch_to_standard_same_line_else_keep | SHADOW | 642 | 642 | 0.556 | 0.064 | 545/97 | -0.0476 | -0.0482 | 0.0006 | 2.63 | 0.0000 | NA | 0.500 | 1.0000 | 0.2038 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | always | skip | SHADOW | 87 | 0 | 1.000 | 1.000 | 0/0 | 0.0000 | -0.1597 | 0.1597 | 1.97 | NA | NA | NA | 1.0000 | 0.2038 | forward_n<50,forward_wins_or_losses<3,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | always | repl_same_player_safer_else_keep | REJECT | 87 | 87 | 1.000 | 0.034 | 63/24 | -0.1497 | -0.1597 | 0.0101 | 0.96 | NA | NA | NA | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | always | repl_same_player_safer_else_skip | SHADOW | 87 | 3 | 1.000 | 1.000 | 3/0 | 0.0045 | -0.1597 | 0.1643 | 2.07 | NA | NA | NA | 1.0000 | 0.2038 | forward_n<50,forward_wins_or_losses<3,wf_delta_cluster_t<2,forward_delta_cluster_t<3,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | always | repl_other_similar_else_keep | REJECT | 87 | 87 | 1.000 | 0.529 | 70/17 | -0.0674 | -0.1597 | 0.0923 | 0.94 | NA | NA | NA | 1.0000 | 0.2443 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | always | repl_other_similar_else_skip | SHADOW | 87 | 46 | 1.000 | 1.000 | 38/8 | -0.0148 | -0.1597 | 0.1449 | 1.51 | NA | NA | NA | 1.0000 | 0.2158 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | always | switch_to_standard_same_line_else_keep | REJECT | 87 | 87 | 1.000 | 0.126 | 62/25 | -0.1567 | -0.1597 | 0.0031 | 1.02 | NA | NA | NA | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_5pct | skip | SHADOW | 87 | 43 | 0.506 | 0.506 | 35/8 | -0.0526 | -0.1597 | 0.1071 | 1.63 | NA | NA | NA | 1.0000 | 0.2090 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_5pct | repl_same_player_safer_else_keep | REJECT | 87 | 87 | 0.506 | 0.034 | 63/24 | -0.1497 | -0.1597 | 0.0101 | 0.96 | NA | NA | NA | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_5pct | repl_same_player_safer_else_skip | SHADOW | 87 | 46 | 0.506 | 0.506 | 38/8 | -0.0481 | -0.1597 | 0.1116 | 1.71 | NA | NA | NA | 1.0000 | 0.2090 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_5pct | repl_other_similar_else_keep | REJECT | 87 | 87 | 0.506 | 0.333 | 68/19 | -0.0905 | -0.1597 | 0.0692 | 0.83 | NA | NA | NA | 1.0000 | 0.2580 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_5pct | repl_other_similar_else_skip | REJECT | 87 | 72 | 0.506 | 0.506 | 57/15 | -0.0732 | -0.1597 | 0.0866 | 1.01 | NA | NA | NA | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_5pct | switch_to_standard_same_line_else_keep | REJECT | 87 | 87 | 0.506 | 0.057 | 62/25 | -0.1587 | -0.1597 | 0.0010 | 1.02 | NA | NA | NA | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_10pct | skip | SHADOW | 87 | 39 | 0.552 | 0.552 | 32/7 | -0.0469 | -0.1597 | 0.1129 | 1.59 | NA | NA | NA | 1.0000 | 0.2090 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_10pct | repl_same_player_safer_else_keep | REJECT | 87 | 87 | 0.552 | 0.034 | 63/24 | -0.1497 | -0.1597 | 0.0101 | 0.96 | NA | NA | NA | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_10pct | repl_same_player_safer_else_skip | SHADOW | 87 | 42 | 0.552 | 0.552 | 35/7 | -0.0423 | -0.1597 | 0.1174 | 1.67 | NA | NA | NA | 1.0000 | 0.2090 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_10pct | repl_other_similar_else_keep | REJECT | 87 | 87 | 0.552 | 0.333 | 68/19 | -0.0905 | -0.1597 | 0.0692 | 0.83 | NA | NA | NA | 1.0000 | 0.2580 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_10pct | repl_other_similar_else_skip | REJECT | 87 | 68 | 0.552 | 0.552 | 54/14 | -0.0674 | -0.1597 | 0.0923 | 1.03 | NA | NA | NA | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_10pct | switch_to_standard_same_line_else_keep | REJECT | 87 | 87 | 0.552 | 0.057 | 62/25 | -0.1587 | -0.1597 | 0.0010 | 1.02 | NA | NA | NA | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_15pct | skip | SHADOW | 87 | 36 | 0.586 | 0.586 | 30/6 | -0.0394 | -0.1597 | 0.1204 | 1.90 | NA | NA | NA | 1.0000 | 0.2038 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_15pct | repl_same_player_safer_else_keep | REJECT | 87 | 87 | 0.586 | 0.034 | 63/24 | -0.1497 | -0.1597 | 0.0101 | 0.96 | NA | NA | NA | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_15pct | repl_same_player_safer_else_skip | SHADOW | 87 | 39 | 0.586 | 0.586 | 33/6 | -0.0348 | -0.1597 | 0.1249 | 1.99 | NA | NA | NA | 1.0000 | 0.2038 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_15pct | repl_other_similar_else_keep | REJECT | 87 | 87 | 0.586 | 0.356 | 68/19 | -0.0907 | -0.1597 | 0.0691 | 0.82 | NA | NA | NA | 1.0000 | 0.2580 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_15pct | repl_other_similar_else_skip | REJECT | 87 | 67 | 0.586 | 0.586 | 54/13 | -0.0572 | -0.1597 | 0.1025 | 1.20 | NA | NA | NA | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_15pct | switch_to_standard_same_line_else_keep | REJECT | 87 | 87 | 0.586 | 0.069 | 62/25 | -0.1585 | -0.1597 | 0.0012 | 1.02 | NA | NA | NA | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_20pct | skip | SHADOW | 87 | 35 | 0.598 | 0.598 | 29/6 | -0.0401 | -0.1597 | 0.1196 | 1.88 | NA | NA | NA | 1.0000 | 0.2038 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_20pct | repl_same_player_safer_else_keep | REJECT | 87 | 87 | 0.598 | 0.034 | 63/24 | -0.1497 | -0.1597 | 0.0101 | 0.96 | NA | NA | NA | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_20pct | repl_same_player_safer_else_skip | SHADOW | 87 | 38 | 0.598 | 0.598 | 32/6 | -0.0356 | -0.1597 | 0.1241 | 1.98 | NA | NA | NA | 1.0000 | 0.2038 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_20pct | repl_other_similar_else_keep | REJECT | 87 | 87 | 0.598 | 0.368 | 68/19 | -0.0907 | -0.1597 | 0.0691 | 0.82 | NA | NA | NA | 1.0000 | 0.2580 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_20pct | repl_other_similar_else_skip | REJECT | 87 | 67 | 0.598 | 0.598 | 54/13 | -0.0572 | -0.1597 | 0.1025 | 1.20 | NA | NA | NA | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_20pct | switch_to_standard_same_line_else_keep | REJECT | 87 | 87 | 0.598 | 0.069 | 62/25 | -0.1585 | -0.1597 | 0.0012 | 1.02 | NA | NA | NA | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_30pct | skip | SHADOW | 87 | 29 | 0.667 | 0.667 | 23/6 | -0.0470 | -0.1597 | 0.1127 | 1.73 | NA | NA | NA | 1.0000 | 0.2090 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_30pct | repl_same_player_safer_else_keep | REJECT | 87 | 87 | 0.667 | 0.034 | 63/24 | -0.1497 | -0.1597 | 0.0101 | 0.96 | NA | NA | NA | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_30pct | repl_same_player_safer_else_skip | SHADOW | 87 | 32 | 0.667 | 0.667 | 26/6 | -0.0425 | -0.1597 | 0.1173 | 1.82 | NA | NA | NA | 1.0000 | 0.2044 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_30pct | repl_other_similar_else_keep | REJECT | 87 | 87 | 0.667 | 0.402 | 68/19 | -0.0907 | -0.1597 | 0.0691 | 0.82 | NA | NA | NA | 1.0000 | 0.2580 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_30pct | repl_other_similar_else_skip | REJECT | 87 | 64 | 0.667 | 0.667 | 51/13 | -0.0607 | -0.1597 | 0.0991 | 1.14 | NA | NA | NA | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_30pct | switch_to_standard_same_line_else_keep | REJECT | 87 | 87 | 0.667 | 0.092 | 62/25 | -0.1577 | -0.1597 | 0.0021 | 1.02 | NA | NA | NA | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_40pct | skip | SHADOW | 87 | 19 | 0.782 | 0.782 | 15/4 | -0.0339 | -0.1597 | 0.1258 | 1.59 | NA | NA | NA | 1.0000 | 0.2090 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_40pct | repl_same_player_safer_else_keep | REJECT | 87 | 87 | 0.782 | 0.034 | 63/24 | -0.1497 | -0.1597 | 0.0101 | 0.96 | NA | NA | NA | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_40pct | repl_same_player_safer_else_skip | SHADOW | 87 | 22 | 0.782 | 0.782 | 18/4 | -0.0294 | -0.1597 | 0.1303 | 1.67 | NA | NA | NA | 1.0000 | 0.2090 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_40pct | repl_other_similar_else_keep | REJECT | 87 | 87 | 0.782 | 0.460 | 69/18 | -0.0792 | -0.1597 | 0.0806 | 0.89 | NA | NA | NA | 1.0000 | 0.2530 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_40pct | repl_other_similar_else_skip | REJECT | 87 | 59 | 0.782 | 0.782 | 47/12 | -0.0531 | -0.1597 | 0.1066 | 1.14 | NA | NA | NA | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_40pct | switch_to_standard_same_line_else_keep | REJECT | 87 | 87 | 0.782 | 0.103 | 62/25 | -0.1573 | -0.1597 | 0.0024 | 1.02 | NA | NA | NA | 1.0000 | 0.2419 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |

- gate: PROMOTE 0 / SHADOW 62 / REJECT 64 (Bonferroni over 126 tests)

## Stage 4 — correlated parlay Monte Carlo
- protected tickets: 74 (eligible real Kalshi tickets: 391); total MC trials: 11840000; trials per ticket-strategy: 20000
- dependence: Gaussian copula with same-game / different-game residual correlations estimated on eligible tickets before 2026-12-18; rhos: {"same": {"pairs": 21645, "rho": 0.02077055504602038}, "diff": {"pairs": 149653, "rho": -0.002266331718059337}}
- pricing: ticket cost = 1 / recorded real combined multiplier (fill_price_or_mult); modified tickets rescale cost by product(new leg asks)/product(old leg asks); fee = 0.07*cost*(1-cost) per contract
### all
| strategy | tickets | changed tickets | prot legs changed/total | MC joint hit | indep joint hit | realized joint hit | mean cost | MC return/stake | realized return/stake | d MC hit vs keep | d MC return vs keep | d realized return vs keep | t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| keep | 74 | 0 | 0/1352 | 0.0264 | 0.0257 | 0.0000 | 0.0299 | -0.3811 | -1.0679 | 0.0000 | 0.0000 | 0.0000 | NA |
| repl_other_similar_else_keep | 74 | 74 | 1226/1352 | 0.0265 | 0.0257 | 0.1622 | 0.0300 | -0.2977 | 10.5961 | 0.0001 | 0.0834 | 11.6640 | 1.35 |
| repl_other_similar_else_keep_gated20 | 74 | 69 | 475/1352 | 0.0264 | 0.0259 | 0.1081 | 0.0297 | -0.3308 | 2.4485 | 0.0000 | 0.0503 | 3.5164 | 1.93 |
| repl_other_similar_else_skip | 74 | 74 | 1352/1352 | 0.0437 | 0.0430 | 0.2027 | 0.0416 | -0.3312 | 11.0318 | 0.0173 | 0.0499 | 12.0997 | 1.43 |
| repl_same_player_safer_else_keep | 74 | 14 | 18/1352 | 0.0266 | 0.0259 | 0.0000 | 0.0296 | -0.3326 | -1.0679 | 0.0003 | 0.0485 | -0.0000 | -2.02 |
| skip | 74 | 74 | 1498/1352 | 0.0260 | 0.0255 | 0.0000 | 0.1701 | -0.9068 | -1.0581 | -0.0004 | -0.5257 | 0.0098 | 2.60 |
| skip_gated20 | 74 | 71 | 625/1352 | 0.0262 | 0.0257 | 0.0000 | 0.0776 | -0.7691 | -1.0646 | -0.0002 | -0.3880 | 0.0033 | 2.31 |
| switch_to_standard_same_line_else_keep | 74 | 46 | 146/1352 | 0.0260 | 0.0255 | 0.0000 | 0.0302 | -0.4333 | -1.0679 | -0.0004 | -0.0522 | 0.0000 | 1.78 |

### forward
| strategy | tickets | changed tickets | prot legs changed/total | MC joint hit | indep joint hit | realized joint hit | mean cost | MC return/stake | realized return/stake | d MC hit vs keep | d MC return vs keep | d realized return vs keep | t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| keep | 70 | 0 | 0/1326 | 0.0261 | 0.0256 | 0.0000 | 0.0290 | -0.4700 | -1.0680 | 0.0000 | 0.0000 | 0.0000 | NA |
| repl_other_similar_else_keep | 70 | 70 | 1214/1326 | 0.0262 | 0.0256 | 0.1714 | 0.0290 | -0.3741 | 11.2625 | 0.0001 | 0.0959 | 12.3305 | 1.29 |
| repl_other_similar_else_keep_gated20 | 70 | 68 | 474/1326 | 0.0262 | 0.0258 | 0.1143 | 0.0288 | -0.4259 | 2.6494 | 0.0000 | 0.0441 | 3.7174 | 1.93 |
| repl_other_similar_else_skip | 70 | 70 | 1326/1326 | 0.0325 | 0.0319 | 0.2000 | 0.0382 | -0.4075 | 11.6057 | 0.0064 | 0.0625 | 12.6737 | 1.35 |
| repl_same_player_safer_else_keep | 70 | 13 | 16/1326 | 0.0263 | 0.0257 | 0.0000 | 0.0288 | -0.4319 | -1.0680 | 0.0002 | 0.0381 | -0.0000 | -3.19 |
| skip | 70 | 70 | 1472/1326 | 0.0257 | 0.0254 | 0.0000 | 0.1701 | -0.9083 | -1.0581 | -0.0004 | -0.4383 | 0.0099 | 2.36 |
| skip_gated20 | 70 | 69 | 618/1326 | 0.0259 | 0.0255 | 0.0000 | 0.0777 | -0.7784 | -1.0646 | -0.0002 | -0.3084 | 0.0034 | 2.13 |
| switch_to_standard_same_line_else_keep | 70 | 46 | 146/1326 | 0.0258 | 0.0254 | 0.0000 | 0.0294 | -0.5135 | -1.0679 | -0.0003 | -0.0435 | 0.0000 | 1.70 |

### pre_forward
| strategy | tickets | changed tickets | prot legs changed/total | MC joint hit | indep joint hit | realized joint hit | mean cost | MC return/stake | realized return/stake | d MC hit vs keep | d MC return vs keep | d realized return vs keep | t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| keep | 4 | 0 | 0/26 | 0.0310 | 0.0283 | 0.0000 | 0.0455 | 1.1746 | -1.0668 | 0.0000 | 0.0000 | 0.0000 | NA |
| repl_other_similar_else_keep | 4 | 4 | 12/26 | 0.0304 | 0.0271 | 0.0000 | 0.0476 | 1.0380 | -1.0667 | -0.0006 | -0.1367 | 0.0001 | 2.03 |
| repl_other_similar_else_keep_gated20 | 4 | 1 | 1/26 | 0.0309 | 0.0284 | 0.0000 | 0.0453 | 1.3349 | -1.0668 | -0.0001 | 0.1603 | -0.0000 | -2.00 |
| repl_other_similar_else_skip | 4 | 4 | 26/26 | 0.2396 | 0.2363 | 0.2500 | 0.1005 | 1.0042 | 0.9886 | 0.2086 | -0.1705 | 2.0555 | 0.67 |
| repl_same_player_safer_else_keep | 4 | 1 | 2/26 | 0.0317 | 0.0302 | 0.0000 | 0.0429 | 1.4051 | -1.0670 | 0.0006 | 0.2305 | -0.0002 | -2.00 |
| skip | 4 | 4 | 26/26 | 0.0308 | 0.0283 | 0.0000 | 0.1701 | -0.8797 | -1.0581 | -0.0002 | -2.0543 | 0.0087 | 7.73 |
| skip_gated20 | 4 | 2 | 7/26 | 0.0304 | 0.0283 | 0.0000 | 0.0767 | -0.6060 | -1.0646 | -0.0006 | -1.7807 | 0.0022 | 0.78 |
| switch_to_standard_same_line_else_keep | 4 | 0 | 0/26 | 0.0302 | 0.0283 | 0.0000 | 0.0455 | 0.9706 | -1.0668 | -0.0009 | -0.2040 | 0.0000 | NA |

runtime_secs: 624.3
