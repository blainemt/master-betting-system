# Runpod GPU Batch 08 — Protected-Leg Loss Causes & Replacement Strategies (batch08_v1)

- smoke: True  GPU: cpu (CUDA used: False)
- script SHA-256: e5a0ef0fa07df3bec4ea456556b3d7d23fc122cc4c0617713d075a622f535cf6
- holdout rule: all inputs filtered and asserted date < 2026-12-27; forward window 2026-12-18..2026-12-26
- inputs:
  - freebuff_runs/fs_parlay_legs.parquet: 35211977 bytes, mtime 2026-12-27T07:44:13.152833+00:00, sha256 cb573abd134eaaa7
  - freebuff_runs/fs_parlay_forward_legs.parquet: 633839 bytes, mtime 2026-12-27T07:44:13.056833+00:00, sha256 cdb255c882867f3f
  - freebuff_runs/injury_espn_events.csv: 223972 bytes, mtime 2026-12-27T07:44:13.156833+00:00, sha256 c324010d11f68ff3
  - freebuff_runs/injury_official_events.csv: 126232 bytes, mtime 2026-12-27T07:44:13.156833+00:00, sha256 99cbd91cdfa09812
  - freebuff_runs/injury_news_lag_kalshi_legs.csv: 5020459 bytes, mtime 2026-12-27T07:44:13.164833+00:00, sha256 7d990142a6aaacad
  - loss_autopsy/legs_all.jsonl: 9984710 bytes, mtime 2026-12-27T07:44:13.188833+00:00, sha256 8c33520849c097e2
  - claude_handoff/real_ticket_legs_export.csv: 3576602 bytes, mtime 2026-12-27T07:44:13.196833+00:00, sha256 29c02b2aa1c9212f
  - claude_handoff/real_tickets_export.csv: 182696 bytes, mtime 2026-12-27T07:44:13.196833+00:00, sha256 9ce2a29e27781aeb
  - combo/kalshi_combo_legs.parquet: 270518 bytes, mtime 2026-12-27T07:44:13.220833+00:00, sha256 26113706e1d51c67
  - kalshi_scout/high_prob_legs_dec02.json: 7998403 bytes, mtime 2026-12-27T07:44:13.216833+00:00, sha256 c181a6d9b005b204
- date ranges (min .. max, rows):
  - combo_legs: 2026-09-23 .. 2026-12-26 (17851)
  - legs_all: 2026-12-01 .. 2026-12-25 (8440)
  - ticket_export: 2026-09-23 .. 2026-12-26 (18519)
  - dedup_graded_legs: 2026-09-23 .. 2026-12-26 (10132)
  - aux_hist_and_fwd_kalshi: 2023-09-07 .. 2026-12-16 (30000)
- coverage: {"raw_rows": 44810, "dedup_legs": 10203, "graded_hit_miss": 10132, "graded_priced": 8053, "protected_graded": 921, "protected_graded_priced": 747, "protected_by_sport": {"NBA": 660, "NFL": 87}, "postgame_coverage_protected": 0.11400651465798045, "postgame_coverage_nonprotected": 0.44077733145152537, "injury_timeline_covered_protected": 0.0, "void_counts": {"protected=0": 55, "protected=1": 16}, "void_dnp_share_protected": 0.0}
- models: {"binary_bust": "XGBoost CUDA hist (market-logit base_margin), CatBoost GPU (baseline=market logit), PyTorch residual MLP seeds [0, 1]", "cause_multiclass": "XGBoost CUDA multi:softprob, CatBoost GPU MultiClass, PyTorch MLP; classes ['hit', 'dnp', 'reduced_minutes', 'blowout', 'normal_shortfall']", "ensemble": "mean of xgb, cat, mlp"}
- weights: aux book rows 1.0; real Kalshi rows 4.0; Protected real rows 16.0 (binary). Cause model: Protected x4.
- features (56): ask, ask_logit, thr, model_p, model_minus_ask, season_min, l5_min, role_shift_min, n_prior, l10_side_rate, l10_mean, starter, lead_h, spread, placed_in_game, injury_listed, inj_timeline_covered, inj_status_out, inj_status_questionable, pl_prior_n, pl_prior_bust, protected, side_no, n_tickets, sport=NBA, sport=NCAAB, sport=NCAAF, sport=NFL, sport=NHL, market_family=ast, market_family=blk, market_family=goals, market_family=moneyline, market_family=other, market_family=pass, market_family=pra, market_family=pts, market_family=reb, market_family=rec, market_family=recyds, market_family=rush, market_family=spread, market_family=td, market_family=team_total, market_family=threes, market_family=total, ask_band=0.60-0.70, ask_band=0.70-0.75, ask_band=0.75-0.80, ask_band=0.80-0.85, ask_band=0.85-0.90, ask_band=0.90-0.95, ask_band=0.95+, ask_band=lt0.60, side=no, side=yes
- postgame columns used only as diagnostic labels: minutes, actual, game_margin_abs, team_margin, dnp, dnp_reason, result, hit, cause, has_postgame

## Stage 1 — Protected gap diagnosis (matched on sport, market family, side, ask band)
### all_dates_main_sports: all dates, main sports (NCAAB excluded)
- protected_raw: {"n": 747, "hit": 0.8246318607764391, "mean_ask": 0.8832797858099062, "ev_after_fee": -0.06549466064257028}
- nonprotected_raw: {"n": 6626, "hit": 0.8555689707214006, "mean_ask": 0.8511900090552369, "ev_after_fee": -0.0037922080063386688}
- matched_strata: 50
- protected_match_coverage: 0.9785809906291834
- matched: {"protected_hit": 0.8276333789329685, "nonprotected_hit_matched": 0.8819014124710947, "protected_ask": 0.8859917920656635, "nonprotected_ask_matched": 0.8843956743008372, "protected_ev": -0.06517884062927497, "nonprotected_ev_matched": -0.00942182784681035, "hit_gap_protected_minus_nonprotected": -0.05426803353812615, "ask_gap_protected_minus_nonprotected": 0.0015961177648262659, "ev_gap_protected_minus_nonprotected": -0.055757012782464616, "pnl_diff_t_min_cluster": -4.973704780243347, "pnl_diff_p_two_sided": 0.002517509931739381}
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
- matched: {"protected_hit": 0.8384279475982532, "nonprotected_hit_matched": 0.867060323856187, "protected_ask": 0.8903275109170306, "nonprotected_ask_matched": 0.8873140759735599, "protected_ev": -0.058522905749636096, "nonprotected_ev_matched": -0.027063480986600476, "hit_gap_protected_minus_nonprotected": -0.0286323762579338, "ask_gap_protected_minus_nonprotected": 0.0030134349434706165, "ev_gap_protected_minus_nonprotected": -0.03145942476303562, "pnl_diff_t_min_cluster": -3.2364405920291404, "pnl_diff_p_two_sided": 0.023040214269697268}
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
| wf1 | wf | 2026-10-21..2026-11-21 | 27989/0/0 | 1753 (8) | 0 | 0.4133/0.4118 | 0.706/0.710 | 0.9030/0.8976 | 0.781/0.750 | NA/NA | NA (0) |
| wf2 | wf | 2026-11-22..2026-12-17 | 28832/1753/8 | 3694 (6) | 0 | 0.3795/0.3848 | 0.694/0.678 | 0.2695/0.3005 | 0.900/0.800 | NA/NA | NA (0) |
| forward | forward | 2026-12-18..2026-12-26 | 30000/5447/14 | 2558 (729) | 0 | 0.3735/0.3712 | 0.658/0.663 | 0.4366/0.4233 | 0.664/0.666 | 0.1285/0.1318 | 0.444 (9) |
- wf1 NCAAB shadow: n=28 LL mkt/ens 0.3667/0.3674
- wf2 NCAAB shadow: n=576 LL mkt/ens 0.4466/0.4452
- forward protected cause-of-bust true {"dnp": 0, "reduced_minutes": 0, "blowout": 5, "normal_shortfall": 4} predicted {"dnp": 0, "reduced_minutes": 0, "blowout": 0, "normal_shortfall": 9}
- forward NCAAB shadow: n=76 LL mkt/ens 0.3457/0.3478

## Stage 3 — replacement strategies at real Kalshi prices (fee 0.07*P*(1-P))
- alternative coverage: {"protected_legs": 747, "with_same_player_safer_line": 10, "with_same_player_same_line_standard": 72, "with_other_similar_price_same_game": 605, "pool_size": 28598, "pool_graded": 6384}
- alternative rules: {"same_player_safer_line": "same base series/game/subject/side, standard (non-PROT) listing, YES: lower threshold, NO: higher threshold, ask >= protected ask - 0.02, graded", "other_similar_price": "other nonprotected graded leg in same game, different subject, |ask - protected ask| <= 0.04", "standard_same_line": "same player/stat/threshold/side standard listing (switch protection off), graded", "existence": "alternatives must appear in exported real Kalshi legs/listings (ticket export, legs_all, combo legs, Dec 2 scout scan, injury-lag listings)"}
- veto thresholds: {"method": "within-slice quantile (1-frac) of ensemble bust scores from strictly earlier OOS folds, same slice; if earlier slice < 50 scored legs, threshold = (1-frac) quantile of earlier OOS main-sport legs with ask>=0.80 (source logged per fold)", "fractions": [0.05, 0.1, 0.15, 0.2, 0.3, 0.4]}

| slice | rule | strategy | status | fwd slice n | fwd played n | fwd actual frac flagged | fwd frac removed/replaced | fwd W/L | fwd pnl | fwd keep pnl | fwd delta | fwd delta t | wf delta | wf delta t | wf frac flagged | bonf p | BH q | reasons |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| protected_main | always | skip | SHADOW | 729 | 0 | 1.000 | 1.000 | 0/0 | 0.0000 | -0.0615 | 0.0615 | 3.25 | 0.1752 | 1.02 | 1.000 | 1.0000 | 0.2043 | forward_n<50,forward_wins_or_losses<3,wf_delta_cluster_t<2,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | always | repl_same_player_safer_else_keep | REJECT | 729 | 729 | 1.000 | 0.011 | 609/120 | -0.0597 | -0.0615 | 0.0018 | 0.98 | -0.0142 | -1.17 | 1.000 | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | always | repl_same_player_safer_else_skip | SHADOW | 729 | 8 | 1.000 | 1.000 | 8/0 | 0.0010 | -0.0615 | 0.0625 | 3.31 | 0.1852 | 1.03 | 1.000 | 1.0000 | 0.2043 | forward_n<50,forward_wins_or_losses<3,wf_delta_cluster_t<2,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | always | repl_other_similar_else_keep | SHADOW | 729 | 729 | 1.000 | 0.822 | 658/71 | 0.0077 | -0.0615 | 0.0692 | 2.45 | 0.1476 | 1.22 | 1.000 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | always | repl_other_similar_else_skip | SHADOW | 729 | 599 | 1.000 | 1.000 | 547/52 | 0.0144 | -0.0615 | 0.0759 | 2.68 | 0.2439 | 1.21 | 1.000 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | always | switch_to_standard_same_line_else_keep | SHADOW | 729 | 729 | 1.000 | 0.099 | 607/122 | -0.0600 | -0.0615 | 0.0015 | 2.09 | 0.0000 | NA | 1.000 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_5pct | skip | SHADOW | 729 | 530 | 0.273 | 0.273 | 463/67 | -0.0338 | -0.0615 | 0.0277 | 2.11 | -0.0096 | -0.42 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_5pct | repl_same_player_safer_else_keep | REJECT | 729 | 729 | 0.273 | 0.011 | 609/120 | -0.0597 | -0.0615 | 0.0018 | 0.98 | 0.0000 | NA | 0.500 | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_5pct | repl_same_player_safer_else_skip | SHADOW | 729 | 538 | 0.273 | 0.273 | 471/67 | -0.0328 | -0.0615 | 0.0287 | 2.17 | -0.0096 | -0.42 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_5pct | repl_other_similar_else_keep | SHADOW | 729 | 729 | 0.273 | 0.193 | 631/98 | -0.0293 | -0.0615 | 0.0322 | 1.59 | 0.0000 | NA | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_5pct | repl_other_similar_else_skip | SHADOW | 729 | 671 | 0.273 | 0.273 | 583/88 | -0.0286 | -0.0615 | 0.0330 | 1.62 | 0.0092 | 1.11 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_5pct | switch_to_standard_same_line_else_keep | REJECT | 729 | 729 | 0.273 | 0.027 | 607/122 | -0.0613 | -0.0615 | 0.0002 | 0.81 | 0.0000 | NA | 0.500 | 1.0000 | 0.2530 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_10pct | skip | SHADOW | 729 | 475 | 0.348 | 0.348 | 421/54 | -0.0262 | -0.0615 | 0.0353 | 2.43 | -0.0096 | -0.42 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_10pct | repl_same_player_safer_else_keep | REJECT | 729 | 729 | 0.348 | 0.011 | 609/120 | -0.0597 | -0.0615 | 0.0018 | 0.98 | 0.0000 | NA | 0.500 | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_10pct | repl_same_player_safer_else_skip | SHADOW | 729 | 483 | 0.348 | 0.348 | 429/54 | -0.0252 | -0.0615 | 0.0363 | 2.49 | -0.0096 | -0.42 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_10pct | repl_other_similar_else_keep | SHADOW | 729 | 729 | 0.348 | 0.252 | 634/95 | -0.0253 | -0.0615 | 0.0362 | 1.71 | 0.0000 | NA | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_10pct | repl_other_similar_else_skip | SHADOW | 729 | 659 | 0.348 | 0.348 | 578/81 | -0.0214 | -0.0615 | 0.0401 | 1.86 | 0.0092 | 1.11 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_10pct | switch_to_standard_same_line_else_keep | REJECT | 729 | 729 | 0.348 | 0.037 | 607/122 | -0.0613 | -0.0615 | 0.0003 | 0.89 | 0.0000 | NA | 0.500 | 1.0000 | 0.2433 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_15pct | skip | SHADOW | 729 | 445 | 0.390 | 0.390 | 395/50 | -0.0256 | -0.0615 | 0.0359 | 2.49 | -0.0096 | -0.42 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_15pct | repl_same_player_safer_else_keep | REJECT | 729 | 729 | 0.390 | 0.011 | 609/120 | -0.0597 | -0.0615 | 0.0018 | 0.98 | 0.0000 | NA | 0.500 | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_15pct | repl_same_player_safer_else_skip | SHADOW | 729 | 453 | 0.390 | 0.390 | 403/50 | -0.0247 | -0.0615 | 0.0368 | 2.55 | -0.0096 | -0.42 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_15pct | repl_other_similar_else_keep | REJECT | 729 | 729 | 0.390 | 0.291 | 632/97 | -0.0282 | -0.0615 | 0.0334 | 1.49 | 0.0000 | NA | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_15pct | repl_other_similar_else_skip | SHADOW | 729 | 657 | 0.390 | 0.390 | 575/82 | -0.0232 | -0.0615 | 0.0384 | 1.69 | 0.0092 | 1.11 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_15pct | switch_to_standard_same_line_else_keep | REJECT | 729 | 729 | 0.390 | 0.043 | 607/122 | -0.0611 | -0.0615 | 0.0004 | 1.20 | 0.0000 | NA | 0.500 | 1.0000 | 0.2304 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_20pct | skip | SHADOW | 729 | 412 | 0.435 | 0.435 | 366/46 | -0.0255 | -0.0615 | 0.0360 | 2.48 | -0.0096 | -0.42 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_20pct | repl_same_player_safer_else_keep | REJECT | 729 | 729 | 0.435 | 0.011 | 609/120 | -0.0597 | -0.0615 | 0.0018 | 0.98 | 0.0000 | NA | 0.500 | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_20pct | repl_same_player_safer_else_skip | SHADOW | 729 | 420 | 0.435 | 0.435 | 374/46 | -0.0245 | -0.0615 | 0.0370 | 2.55 | -0.0096 | -0.42 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_20pct | repl_other_similar_else_keep | SHADOW | 729 | 729 | 0.435 | 0.331 | 635/94 | -0.0242 | -0.0615 | 0.0373 | 1.62 | 0.0000 | NA | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_20pct | repl_other_similar_else_skip | SHADOW | 729 | 653 | 0.435 | 0.435 | 575/78 | -0.0186 | -0.0615 | 0.0429 | 1.88 | 0.0092 | 1.11 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_20pct | switch_to_standard_same_line_else_keep | REJECT | 729 | 729 | 0.435 | 0.051 | 607/122 | -0.0611 | -0.0615 | 0.0004 | 1.32 | 0.0000 | NA | 0.500 | 1.0000 | 0.2166 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_30pct | skip | SHADOW | 729 | 363 | 0.502 | 0.502 | 322/41 | -0.0255 | -0.0615 | 0.0361 | 2.34 | -0.0096 | -0.42 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_30pct | repl_same_player_safer_else_keep | REJECT | 729 | 729 | 0.502 | 0.011 | 609/120 | -0.0597 | -0.0615 | 0.0018 | 0.98 | 0.0000 | NA | 0.500 | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_30pct | repl_same_player_safer_else_skip | SHADOW | 729 | 371 | 0.502 | 0.502 | 330/41 | -0.0245 | -0.0615 | 0.0370 | 2.40 | -0.0096 | -0.42 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_30pct | repl_other_similar_else_keep | SHADOW | 729 | 729 | 0.502 | 0.395 | 634/95 | -0.0259 | -0.0615 | 0.0356 | 1.51 | 0.0000 | NA | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_30pct | repl_other_similar_else_skip | SHADOW | 729 | 651 | 0.502 | 0.502 | 572/79 | -0.0205 | -0.0615 | 0.0410 | 1.71 | 0.0092 | 1.11 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_30pct | switch_to_standard_same_line_else_keep | SHADOW | 729 | 729 | 0.502 | 0.058 | 607/122 | -0.0610 | -0.0615 | 0.0006 | 1.59 | 0.0000 | NA | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_40pct | skip | SHADOW | 729 | 300 | 0.588 | 0.588 | 268/32 | -0.0211 | -0.0615 | 0.0405 | 2.43 | -0.0096 | -0.42 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_40pct | repl_same_player_safer_else_keep | REJECT | 729 | 729 | 0.588 | 0.011 | 609/120 | -0.0597 | -0.0615 | 0.0018 | 0.98 | 0.0000 | NA | 0.500 | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_40pct | repl_same_player_safer_else_skip | SHADOW | 729 | 308 | 0.588 | 0.588 | 276/32 | -0.0201 | -0.0615 | 0.0414 | 2.49 | -0.0096 | -0.42 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_40pct | repl_other_similar_else_keep | SHADOW | 729 | 729 | 0.588 | 0.476 | 641/88 | -0.0164 | -0.0615 | 0.0451 | 1.82 | 0.0000 | NA | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_40pct | repl_other_similar_else_skip | SHADOW | 729 | 647 | 0.588 | 0.588 | 575/72 | -0.0116 | -0.0615 | 0.0499 | 1.98 | 0.0092 | 1.11 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_main | veto_top_40pct | switch_to_standard_same_line_else_keep | SHADOW | 729 | 729 | 0.588 | 0.071 | 607/122 | -0.0607 | -0.0615 | 0.0008 | 1.56 | 0.0000 | NA | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | always | skip | SHADOW | 642 | 0 | 1.000 | 1.000 | 0/0 | 0.0000 | -0.0482 | 0.0482 | 2.67 | 0.1752 | 1.02 | 1.000 | 1.0000 | 0.2043 | forward_n<50,forward_wins_or_losses<3,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | always | repl_same_player_safer_else_keep | REJECT | 642 | 642 | 1.000 | 0.008 | 546/96 | -0.0475 | -0.0482 | 0.0007 | 0.44 | -0.0142 | -1.17 | 1.000 | 1.0000 | 0.3424 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | always | repl_same_player_safer_else_skip | SHADOW | 642 | 5 | 1.000 | 1.000 | 5/0 | 0.0005 | -0.0482 | 0.0487 | 2.70 | 0.1852 | 1.03 | 1.000 | 1.0000 | 0.2043 | forward_n<50,forward_wins_or_losses<3,wf_delta_cluster_t<2,forward_delta_cluster_t<3,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | always | repl_other_similar_else_keep | SHADOW | 642 | 642 | 1.000 | 0.861 | 588/54 | 0.0179 | -0.0482 | 0.0661 | 2.23 | 0.1476 | 1.22 | 1.000 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | always | repl_other_similar_else_skip | SHADOW | 642 | 553 | 1.000 | 1.000 | 509/44 | 0.0183 | -0.0482 | 0.0665 | 2.23 | 0.2439 | 1.21 | 1.000 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | always | switch_to_standard_same_line_else_keep | SHADOW | 642 | 642 | 1.000 | 0.095 | 545/97 | -0.0469 | -0.0482 | 0.0013 | 2.66 | 0.0000 | NA | 1.000 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_5pct | skip | REJECT | 642 | 484 | 0.246 | 0.246 | 426/58 | -0.0302 | -0.0482 | 0.0180 | 1.46 | -0.0096 | -0.42 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_5pct | repl_same_player_safer_else_keep | REJECT | 642 | 642 | 0.246 | 0.008 | 546/96 | -0.0475 | -0.0482 | 0.0007 | 0.44 | 0.0000 | NA | 0.500 | 1.0000 | 0.3424 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_5pct | repl_same_player_safer_else_skip | REJECT | 642 | 489 | 0.246 | 0.246 | 431/58 | -0.0297 | -0.0482 | 0.0185 | 1.50 | -0.0096 | -0.42 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_5pct | repl_other_similar_else_keep | REJECT | 642 | 642 | 0.246 | 0.181 | 562/80 | -0.0225 | -0.0482 | 0.0257 | 1.30 | 0.0000 | NA | 0.500 | 1.0000 | 0.2287 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_5pct | repl_other_similar_else_skip | REJECT | 642 | 600 | 0.246 | 0.246 | 526/74 | -0.0239 | -0.0482 | 0.0243 | 1.23 | 0.0092 | 1.11 | 0.500 | 1.0000 | 0.2304 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_5pct | switch_to_standard_same_line_else_keep | REJECT | 642 | 642 | 0.246 | 0.025 | 545/97 | -0.0481 | -0.0482 | 0.0001 | 0.33 | 0.0000 | NA | 0.500 | 1.0000 | 0.3784 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_10pct | skip | SHADOW | 642 | 437 | 0.319 | 0.319 | 390/47 | -0.0231 | -0.0482 | 0.0251 | 1.86 | -0.0096 | -0.42 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_10pct | repl_same_player_safer_else_keep | REJECT | 642 | 642 | 0.319 | 0.008 | 546/96 | -0.0475 | -0.0482 | 0.0007 | 0.44 | 0.0000 | NA | 0.500 | 1.0000 | 0.3424 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_10pct | repl_same_player_safer_else_skip | SHADOW | 642 | 442 | 0.319 | 0.319 | 395/47 | -0.0226 | -0.0482 | 0.0256 | 1.89 | -0.0096 | -0.42 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_10pct | repl_other_similar_else_keep | REJECT | 642 | 642 | 0.319 | 0.240 | 566/76 | -0.0165 | -0.0482 | 0.0318 | 1.47 | 0.0000 | NA | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_10pct | repl_other_similar_else_skip | SHADOW | 642 | 591 | 0.319 | 0.319 | 524/67 | -0.0152 | -0.0482 | 0.0330 | 1.52 | 0.0092 | 1.11 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_10pct | switch_to_standard_same_line_else_keep | REJECT | 642 | 642 | 0.319 | 0.033 | 545/97 | -0.0481 | -0.0482 | 0.0001 | 0.45 | 0.0000 | NA | 0.500 | 1.0000 | 0.3424 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_15pct | skip | SHADOW | 642 | 410 | 0.361 | 0.361 | 366/44 | -0.0236 | -0.0482 | 0.0246 | 1.81 | -0.0096 | -0.42 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_15pct | repl_same_player_safer_else_keep | REJECT | 642 | 642 | 0.361 | 0.008 | 546/96 | -0.0475 | -0.0482 | 0.0007 | 0.44 | 0.0000 | NA | 0.500 | 1.0000 | 0.3424 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_15pct | repl_same_player_safer_else_skip | SHADOW | 642 | 415 | 0.361 | 0.361 | 371/44 | -0.0231 | -0.0482 | 0.0251 | 1.84 | -0.0096 | -0.42 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_15pct | repl_other_similar_else_keep | REJECT | 642 | 642 | 0.361 | 0.282 | 564/78 | -0.0197 | -0.0482 | 0.0285 | 1.23 | 0.0000 | NA | 0.500 | 1.0000 | 0.2304 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_15pct | repl_other_similar_else_skip | REJECT | 642 | 591 | 0.361 | 0.361 | 522/69 | -0.0184 | -0.0482 | 0.0298 | 1.28 | 0.0092 | 1.11 | 0.500 | 1.0000 | 0.2298 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_15pct | switch_to_standard_same_line_else_keep | REJECT | 642 | 642 | 0.361 | 0.039 | 545/97 | -0.0480 | -0.0482 | 0.0003 | 0.84 | 0.0000 | NA | 0.500 | 1.0000 | 0.2515 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_20pct | skip | SHADOW | 642 | 378 | 0.411 | 0.411 | 338/40 | -0.0232 | -0.0482 | 0.0250 | 1.82 | -0.0096 | -0.42 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_20pct | repl_same_player_safer_else_keep | REJECT | 642 | 642 | 0.411 | 0.008 | 546/96 | -0.0475 | -0.0482 | 0.0007 | 0.44 | 0.0000 | NA | 0.500 | 1.0000 | 0.3424 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_20pct | repl_same_player_safer_else_skip | SHADOW | 642 | 383 | 0.411 | 0.411 | 343/40 | -0.0228 | -0.0482 | 0.0255 | 1.85 | -0.0096 | -0.42 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_20pct | repl_other_similar_else_keep | REJECT | 642 | 642 | 0.411 | 0.327 | 567/75 | -0.0152 | -0.0482 | 0.0330 | 1.41 | 0.0000 | NA | 0.500 | 1.0000 | 0.2110 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_20pct | repl_other_similar_else_skip | REJECT | 642 | 588 | 0.411 | 0.411 | 523/65 | -0.0130 | -0.0482 | 0.0352 | 1.50 | 0.0092 | 1.11 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_20pct | switch_to_standard_same_line_else_keep | REJECT | 642 | 642 | 0.411 | 0.048 | 545/97 | -0.0479 | -0.0482 | 0.0003 | 0.89 | 0.0000 | NA | 0.500 | 1.0000 | 0.2458 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_30pct | skip | SHADOW | 642 | 333 | 0.481 | 0.481 | 297/36 | -0.0241 | -0.0482 | 0.0241 | 1.69 | -0.0096 | -0.42 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_30pct | repl_same_player_safer_else_keep | REJECT | 642 | 642 | 0.481 | 0.008 | 546/96 | -0.0475 | -0.0482 | 0.0007 | 0.44 | 0.0000 | NA | 0.500 | 1.0000 | 0.3424 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_30pct | repl_same_player_safer_else_skip | SHADOW | 642 | 338 | 0.481 | 0.481 | 302/36 | -0.0236 | -0.0482 | 0.0246 | 1.72 | -0.0096 | -0.42 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_30pct | repl_other_similar_else_keep | REJECT | 642 | 642 | 0.481 | 0.396 | 566/76 | -0.0172 | -0.0482 | 0.0311 | 1.26 | 0.0000 | NA | 0.500 | 1.0000 | 0.2304 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_30pct | repl_other_similar_else_skip | REJECT | 642 | 587 | 0.481 | 0.481 | 521/66 | -0.0151 | -0.0482 | 0.0331 | 1.33 | 0.0092 | 1.11 | 0.500 | 1.0000 | 0.2215 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_30pct | switch_to_standard_same_line_else_keep | REJECT | 642 | 642 | 0.481 | 0.055 | 545/97 | -0.0478 | -0.0482 | 0.0004 | 1.15 | 0.0000 | NA | 0.500 | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_40pct | skip | SHADOW | 642 | 277 | 0.569 | 0.569 | 249/28 | -0.0197 | -0.0482 | 0.0285 | 1.87 | -0.0096 | -0.42 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_40pct | repl_same_player_safer_else_keep | REJECT | 642 | 642 | 0.569 | 0.008 | 546/96 | -0.0475 | -0.0482 | 0.0007 | 0.44 | 0.0000 | NA | 0.500 | 1.0000 | 0.3424 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_40pct | repl_same_player_safer_else_skip | SHADOW | 642 | 282 | 0.569 | 0.569 | 254/28 | -0.0192 | -0.0482 | 0.0290 | 1.90 | -0.0096 | -0.42 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_40pct | repl_other_similar_else_keep | SHADOW | 642 | 642 | 0.569 | 0.478 | 572/70 | -0.0079 | -0.0482 | 0.0403 | 1.56 | 0.0000 | NA | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_40pct | repl_other_similar_else_skip | SHADOW | 642 | 584 | 0.569 | 0.569 | 524/60 | -0.0063 | -0.0482 | 0.0419 | 1.61 | 0.0092 | 1.11 | 0.500 | 1.0000 | 0.2043 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nba | veto_top_40pct | switch_to_standard_same_line_else_keep | REJECT | 642 | 642 | 0.569 | 0.065 | 545/97 | -0.0477 | -0.0482 | 0.0005 | 1.40 | 0.0000 | NA | 0.500 | 1.0000 | 0.2110 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | always | skip | SHADOW | 87 | 0 | 1.000 | 1.000 | 0/0 | 0.0000 | -0.1597 | 0.1597 | 1.97 | NA | NA | NA | 1.0000 | 0.2043 | forward_n<50,forward_wins_or_losses<3,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | always | repl_same_player_safer_else_keep | REJECT | 87 | 87 | 1.000 | 0.034 | 63/24 | -0.1497 | -0.1597 | 0.0101 | 0.96 | NA | NA | NA | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | always | repl_same_player_safer_else_skip | SHADOW | 87 | 3 | 1.000 | 1.000 | 3/0 | 0.0045 | -0.1597 | 0.1643 | 2.07 | NA | NA | NA | 1.0000 | 0.2043 | forward_n<50,forward_wins_or_losses<3,wf_delta_cluster_t<2,forward_delta_cluster_t<3,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | always | repl_other_similar_else_keep | REJECT | 87 | 87 | 1.000 | 0.529 | 70/17 | -0.0674 | -0.1597 | 0.0923 | 0.94 | NA | NA | NA | 1.0000 | 0.2433 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | always | repl_other_similar_else_skip | SHADOW | 87 | 46 | 1.000 | 1.000 | 38/8 | -0.0148 | -0.1597 | 0.1449 | 1.51 | NA | NA | NA | 1.0000 | 0.2110 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | always | switch_to_standard_same_line_else_keep | REJECT | 87 | 87 | 1.000 | 0.126 | 62/25 | -0.1567 | -0.1597 | 0.0031 | 1.02 | NA | NA | NA | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_5pct | skip | SHADOW | 87 | 46 | 0.471 | 0.471 | 37/9 | -0.0602 | -0.1597 | 0.0995 | 1.62 | NA | NA | NA | 1.0000 | 0.2043 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_5pct | repl_same_player_safer_else_keep | REJECT | 87 | 87 | 0.471 | 0.034 | 63/24 | -0.1497 | -0.1597 | 0.0101 | 0.96 | NA | NA | NA | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_5pct | repl_same_player_safer_else_skip | SHADOW | 87 | 49 | 0.471 | 0.471 | 40/9 | -0.0557 | -0.1597 | 0.1040 | 1.71 | NA | NA | NA | 1.0000 | 0.2043 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_5pct | repl_other_similar_else_keep | REJECT | 87 | 87 | 0.471 | 0.287 | 69/18 | -0.0790 | -0.1597 | 0.0807 | 0.89 | NA | NA | NA | 1.0000 | 0.2503 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_5pct | repl_other_similar_else_skip | REJECT | 87 | 71 | 0.471 | 0.471 | 57/14 | -0.0632 | -0.1597 | 0.0965 | 1.04 | NA | NA | NA | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_5pct | switch_to_standard_same_line_else_keep | REJECT | 87 | 87 | 0.471 | 0.046 | 62/25 | -0.1589 | -0.1597 | 0.0009 | 1.02 | NA | NA | NA | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_10pct | skip | SHADOW | 87 | 38 | 0.563 | 0.563 | 31/7 | -0.0488 | -0.1597 | 0.1109 | 1.57 | NA | NA | NA | 1.0000 | 0.2043 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_10pct | repl_same_player_safer_else_keep | REJECT | 87 | 87 | 0.563 | 0.034 | 63/24 | -0.1497 | -0.1597 | 0.0101 | 0.96 | NA | NA | NA | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_10pct | repl_same_player_safer_else_skip | SHADOW | 87 | 41 | 0.563 | 0.563 | 34/7 | -0.0443 | -0.1597 | 0.1155 | 1.65 | NA | NA | NA | 1.0000 | 0.2043 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_10pct | repl_other_similar_else_keep | REJECT | 87 | 87 | 0.563 | 0.345 | 68/19 | -0.0907 | -0.1597 | 0.0691 | 0.82 | NA | NA | NA | 1.0000 | 0.2530 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_10pct | repl_other_similar_else_skip | REJECT | 87 | 68 | 0.563 | 0.563 | 54/14 | -0.0675 | -0.1597 | 0.0922 | 1.03 | NA | NA | NA | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_10pct | switch_to_standard_same_line_else_keep | REJECT | 87 | 87 | 0.563 | 0.069 | 62/25 | -0.1585 | -0.1597 | 0.0012 | 1.02 | NA | NA | NA | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_15pct | skip | SHADOW | 87 | 35 | 0.598 | 0.598 | 29/6 | -0.0408 | -0.1597 | 0.1190 | 1.85 | NA | NA | NA | 1.0000 | 0.2043 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_15pct | repl_same_player_safer_else_keep | REJECT | 87 | 87 | 0.598 | 0.034 | 63/24 | -0.1497 | -0.1597 | 0.0101 | 0.96 | NA | NA | NA | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_15pct | repl_same_player_safer_else_skip | SHADOW | 87 | 38 | 0.598 | 0.598 | 32/6 | -0.0362 | -0.1597 | 0.1235 | 1.95 | NA | NA | NA | 1.0000 | 0.2043 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_15pct | repl_other_similar_else_keep | REJECT | 87 | 87 | 0.598 | 0.356 | 68/19 | -0.0907 | -0.1597 | 0.0691 | 0.82 | NA | NA | NA | 1.0000 | 0.2530 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_15pct | repl_other_similar_else_skip | REJECT | 87 | 66 | 0.598 | 0.598 | 53/13 | -0.0583 | -0.1597 | 0.1014 | 1.18 | NA | NA | NA | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_15pct | switch_to_standard_same_line_else_keep | REJECT | 87 | 87 | 0.598 | 0.069 | 62/25 | -0.1585 | -0.1597 | 0.0012 | 1.02 | NA | NA | NA | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_20pct | skip | SHADOW | 87 | 34 | 0.609 | 0.609 | 28/6 | -0.0421 | -0.1597 | 0.1177 | 1.81 | NA | NA | NA | 1.0000 | 0.2043 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_20pct | repl_same_player_safer_else_keep | REJECT | 87 | 87 | 0.609 | 0.034 | 63/24 | -0.1497 | -0.1597 | 0.0101 | 0.96 | NA | NA | NA | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_20pct | repl_same_player_safer_else_skip | SHADOW | 87 | 37 | 0.609 | 0.609 | 31/6 | -0.0375 | -0.1597 | 0.1222 | 1.90 | NA | NA | NA | 1.0000 | 0.2043 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_20pct | repl_other_similar_else_keep | REJECT | 87 | 87 | 0.609 | 0.356 | 68/19 | -0.0907 | -0.1597 | 0.0691 | 0.82 | NA | NA | NA | 1.0000 | 0.2530 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_20pct | repl_other_similar_else_skip | REJECT | 87 | 65 | 0.609 | 0.609 | 52/13 | -0.0596 | -0.1597 | 0.1002 | 1.16 | NA | NA | NA | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_20pct | switch_to_standard_same_line_else_keep | REJECT | 87 | 87 | 0.609 | 0.069 | 62/25 | -0.1585 | -0.1597 | 0.0012 | 1.02 | NA | NA | NA | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_30pct | skip | SHADOW | 87 | 30 | 0.655 | 0.655 | 25/5 | -0.0356 | -0.1597 | 0.1241 | 1.74 | NA | NA | NA | 1.0000 | 0.2043 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_30pct | repl_same_player_safer_else_keep | REJECT | 87 | 87 | 0.655 | 0.034 | 63/24 | -0.1497 | -0.1597 | 0.0101 | 0.96 | NA | NA | NA | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_30pct | repl_same_player_safer_else_skip | SHADOW | 87 | 33 | 0.655 | 0.655 | 28/5 | -0.0310 | -0.1597 | 0.1287 | 1.82 | NA | NA | NA | 1.0000 | 0.2043 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_30pct | repl_other_similar_else_keep | REJECT | 87 | 87 | 0.655 | 0.391 | 68/19 | -0.0907 | -0.1597 | 0.0691 | 0.82 | NA | NA | NA | 1.0000 | 0.2530 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_30pct | repl_other_similar_else_skip | REJECT | 87 | 64 | 0.655 | 0.655 | 51/13 | -0.0607 | -0.1597 | 0.0991 | 1.14 | NA | NA | NA | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_30pct | switch_to_standard_same_line_else_keep | REJECT | 87 | 87 | 0.655 | 0.080 | 62/25 | -0.1583 | -0.1597 | 0.0014 | 1.02 | NA | NA | NA | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_40pct | skip | SHADOW | 87 | 23 | 0.736 | 0.736 | 19/4 | -0.0312 | -0.1597 | 0.1285 | 1.61 | NA | NA | NA | 1.0000 | 0.2043 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_40pct | repl_same_player_safer_else_keep | REJECT | 87 | 87 | 0.736 | 0.034 | 63/24 | -0.1497 | -0.1597 | 0.0101 | 0.96 | NA | NA | NA | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_40pct | repl_same_player_safer_else_skip | SHADOW | 87 | 26 | 0.736 | 0.736 | 22/4 | -0.0267 | -0.1597 | 0.1331 | 1.69 | NA | NA | NA | 1.0000 | 0.2043 | forward_n<50,wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_40pct | repl_other_similar_else_keep | REJECT | 87 | 87 | 0.736 | 0.460 | 69/18 | -0.0793 | -0.1597 | 0.0805 | 0.89 | NA | NA | NA | 1.0000 | 0.2503 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_40pct | repl_other_similar_else_skip | REJECT | 87 | 63 | 0.736 | 0.736 | 51/12 | -0.0506 | -0.1597 | 0.1092 | 1.17 | NA | NA | NA | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |
| protected_nfl | veto_top_40pct | switch_to_standard_same_line_else_keep | REJECT | 87 | 87 | 0.736 | 0.115 | 62/25 | -0.1569 | -0.1597 | 0.0028 | 1.02 | NA | NA | NA | 1.0000 | 0.2432 | wf_delta_cluster_t<2,forward_delta_cluster_t<3,forward_ev_after_fee<=0,bonferroni>=0.05,bh_q>=0.05 |

- gate: PROMOTE 0 / SHADOW 63 / REJECT 63 (Bonferroni over 126 tests)

## Stage 4 — correlated parlay Monte Carlo
- protected tickets: 8 (eligible real Kalshi tickets: 391); total MC trials: 200000; trials per ticket-strategy: 3125
- dependence: Gaussian copula with same-game / different-game residual correlations estimated on eligible tickets before 2026-12-18; rhos: {"same": {"pairs": 21645, "rho": 0.02077055504602038}, "diff": {"pairs": 149653, "rho": -0.002266331718059337}}
- pricing: ticket cost = 1 / recorded real combined multiplier (fill_price_or_mult); modified tickets rescale cost by product(new leg asks)/product(old leg asks); fee = 0.07*cost*(1-cost) per contract
### all
| strategy | tickets | changed tickets | prot legs changed/total | MC joint hit | indep joint hit | realized joint hit | mean cost | MC return/stake | realized return/stake | d MC hit vs keep | d MC return vs keep | d realized return vs keep | t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| keep | 8 | 0 | 0/157 | 0.0083 | 0.0078 | 0.0000 | 0.0104 | -0.3793 | -1.0693 | 0.0000 | 0.0000 | 0.0000 | NA |
| repl_other_similar_else_keep | 8 | 8 | 147/157 | 0.0084 | 0.0076 | 0.1250 | 0.0107 | -0.4441 | 44.0425 | 0.0001 | -0.0648 | 45.1118 | 0.98 |
| repl_other_similar_else_keep_gated20 | 8 | 6 | 40/157 | 0.0081 | 0.0078 | 0.1250 | 0.0103 | -0.4170 | 43.7891 | -0.0002 | -0.0377 | 44.8584 | 0.98 |
| repl_other_similar_else_skip | 8 | 8 | 157/157 | 0.0094 | 0.0086 | 0.1250 | 0.0123 | -0.5460 | 44.0426 | 0.0011 | -0.1667 | 45.1119 | 0.98 |
| repl_same_player_safer_else_keep | 8 | 3 | 4/157 | 0.0082 | 0.0079 | 0.0000 | 0.0101 | -0.3558 | -1.0693 | -0.0001 | 0.0235 | -0.0000 | -1.50 |
| skip | 8 | 8 | 171/157 | 0.0076 | 0.0078 | 0.0000 | 0.0732 | -0.9191 | -1.0649 | -0.0006 | -0.5398 | 0.0044 | 1.87 |
| skip_gated20 | 8 | 7 | 50/157 | 0.0086 | 0.0078 | 0.0000 | 0.0243 | -0.6822 | -1.0683 | 0.0003 | -0.3029 | 0.0010 | 1.64 |
| switch_to_standard_same_line_else_keep | 8 | 4 | 14/157 | 0.0083 | 0.0078 | 0.0000 | 0.0104 | -0.4593 | -1.0693 | 0.0000 | -0.0800 | 0.0000 | 1.08 |

### forward
| strategy | tickets | changed tickets | prot legs changed/total | MC joint hit | indep joint hit | realized joint hit | mean cost | MC return/stake | realized return/stake | d MC hit vs keep | d MC return vs keep | d realized return vs keep | t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| keep | 8 | 0 | 0/157 | 0.0083 | 0.0078 | 0.0000 | 0.0104 | -0.3793 | -1.0693 | 0.0000 | 0.0000 | 0.0000 | NA |
| repl_other_similar_else_keep | 8 | 8 | 147/157 | 0.0084 | 0.0076 | 0.1250 | 0.0107 | -0.4441 | 44.0425 | 0.0001 | -0.0648 | 45.1118 | 0.98 |
| repl_other_similar_else_keep_gated20 | 8 | 6 | 40/157 | 0.0081 | 0.0078 | 0.1250 | 0.0103 | -0.4170 | 43.7891 | -0.0002 | -0.0377 | 44.8584 | 0.98 |
| repl_other_similar_else_skip | 8 | 8 | 157/157 | 0.0094 | 0.0086 | 0.1250 | 0.0123 | -0.5460 | 44.0426 | 0.0011 | -0.1667 | 45.1119 | 0.98 |
| repl_same_player_safer_else_keep | 8 | 3 | 4/157 | 0.0082 | 0.0079 | 0.0000 | 0.0101 | -0.3558 | -1.0693 | -0.0001 | 0.0235 | -0.0000 | -1.50 |
| skip | 8 | 8 | 171/157 | 0.0076 | 0.0078 | 0.0000 | 0.0732 | -0.9191 | -1.0649 | -0.0006 | -0.5398 | 0.0044 | 1.87 |
| skip_gated20 | 8 | 7 | 50/157 | 0.0086 | 0.0078 | 0.0000 | 0.0243 | -0.6822 | -1.0683 | 0.0003 | -0.3029 | 0.0010 | 1.64 |
| switch_to_standard_same_line_else_keep | 8 | 4 | 14/157 | 0.0083 | 0.0078 | 0.0000 | 0.0104 | -0.4593 | -1.0693 | 0.0000 | -0.0800 | 0.0000 | 1.08 |

### pre_forward
| strategy | tickets | changed tickets | prot legs changed/total | MC joint hit | indep joint hit | realized joint hit | mean cost | MC return/stake | realized return/stake | d MC hit vs keep | d MC return vs keep | d realized return vs keep | t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|

runtime_secs: 185.4
