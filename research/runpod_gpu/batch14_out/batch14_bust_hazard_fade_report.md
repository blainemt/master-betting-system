# Runpod GPU Batch 14 (batch14_v1): Residual Market-Anchored Bust-Hazard, Real-Quote Protected/Heavy-Favorite NO Fades, Same-Game Correlated Bust Simulation

Generated 2026-12-27 10:40:14 UTC (machine clock). Script SHA-256 `2189b4f78d219a48c5c820858eff130eaedee933d1541d796fbbcc57ceacf776`. Research / paper only. Runtime 93.2s. Device: NVIDIA RTX 2000 Ada Generation (cuda). Smoke: False.

## Holdout and inputs
- Graded ticker dates 2026-09-23 to 2026-12-26 (cutoff 2026-12-27, asserted). Unique graded tickers 10129, protected 921. Dropped on/after cutoff: 0; non-core dropped: 4; conflicting outcomes: 0.
- Snapshots: 3028906 rows, tickers 68103, dates 2026-12-03 to 2026-12-26, Protected tickers in snapshots: 0, max |no_ask - (1 - yes_bid)| = 1.1102230246251565e-16.
- Protected candle quotes: 14701 tickers, 2026-11-04 to 2026-12-26, bid>0 share 0.9542, median spread 10.0c.

## Join coverage (Protected flag x real no_ask)
- graded_tickers: 10129
- graded_protected_tickers: 921
- protected_by_series: {"KXNBAREBPROT": 252, "KXNBAPTSPROT": 156, "KXNBAASTPROT": 128, "KXNBA3PTPROT": 123, "KXNBAPRAPROT": 108, "KXNFLRECYDSPROT": 56, "KXNFLRECPROT": 35, "KXNFLPASSYDSPROT": 23, "KXNFLRSHYDSPROT": 20, "KXNBA2DPROT": 10, "KXNFLPASSTDSPROT": 7, "KXNFLTDPROT": 2, "KXNBABLKPROT": 1}
- protected_in_snapshot_export: 0
- protected_with_bt05_candle_quote: 593
- protected_with_real_yes_bid_gt0: 593
- protected_with_real_no_ask: 593
- protected_with_real_no_ask_and_yes_ask_ge_075: 593
- protected_with_real_no_ask_and_yes_ask_ge_080: 593
- protected_quote_source_counts: {"prot_candle_t60": 593, "recorded_yes_leg_price": 218, "none": 110}
- protected_no_quote_by_series: {"KXNFLRECYDSPROT": 56, "KXNBAPRAPROT": 54, "KXNBAREBPROT": 53, "KXNFLRECPROT": 35, "KXNBAASTPROT": 29, "KXNFLPASSYDSPROT": 23, "KXNBAPTSPROT": 22, "KXNFLRSHYDSPROT": 20, "KXNBA3PTPROT": 16, "KXNBA2DPROT": 10, "KXNFLPASSTDSPROT": 7, "KXNFLTDPROT": 2, "KXNBABLKPROT": 1}
- all_with_real_no_ask: 4107
- heavy75_tickers: 3066
- heavy75_with_real_no_ask: 1492
- heavy80_with_real_no_ask: 1391
- quote_source_counts: {"none": 3899, "snapshot_t60": 3514, "recorded_yes_leg_price": 2123, "prot_candle_t60": 593}
- batch12_failure_explanation: Batch 12 built fade rows only from kalshi_pregame_snapshots, which contain zero *PROT series tickers, and fade OOS rows carried prot from snapshot-joined legs, so Protected fade tests had n=0. Batch 14 joins Protected quotes by exact Protected ticker from the recorded bt05 candlestick export.

## Feature coverage
- sharp_matched: 3584
- sharp_matched_protected: 715
- game_spread: 9032
- game_spread_protected: 921
- game_total: 9032
- subj_team_spread: 8116
- minutes_features: 5911
- minutes_features_protected: 756
- rest_days: 6963
- pid_methods: {"batch10_map": 4131, "unmapped": 4025, "jersey_map": 1973}
- inj_listed: 82
- inj_questionable: 2
- inj_return: 142
- injury: {"injury_events": 1922, "injury_event_date_min": "2026-12-08 18:00:00+00:00", "injury_event_date_max": "2026-12-17 03:26:38+00:00"}
- sharp_match_reasons: {"no_event_or_players_on_date": 4263, "ok": 3584, "college_code_unmapped": 1025, "player_market_not_in_books": 369, "line_not_quoted": 281, "team_total_not_in_books": 267, "player_not_in_book_props": 89, "ambiguous_player": 88, "moneyline_proxy_spread_-0.5_not_quoted": 82, "period_market_not_in_books": 60, "no_book_event_on_date": 12, "sport_not_in_book_extract": 9}

## Stage A: walk-forward OOS bust prediction (Brier / log-loss; lower is better)
| slice | n | bust rate | mean yes ask | Brier p_mkt_bust | Brier p_mkt_recal_bust | Brier p_xgb_bust | Brier p_cat_bust | Brier p_torch_bust | Brier p_ens_bust | LL p_mkt_bust | LL p_mkt_recal_bust | LL p_xgb_bust | LL p_cat_bust | LL p_torch_bust | LL p_ens_bust |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL_heavy75_or_protected_incl_ncaab | 2433 | 0.1496 | 0.8775 | 0.1231 | 0.1233 | 0.1300 | 0.1320 | 0.1232 | 0.1271 | 0.4064 | 0.4074 | 0.4450 | 0.4596 | 0.4069 | 0.4292 |
| MAIN_heavy75_or_protected | 2161 | 0.1453 | 0.8789 | 0.1197 | 0.1198 | 0.1268 | 0.1287 | 0.1197 | 0.1238 | 0.3969 | 0.3973 | 0.4377 | 0.4511 | 0.3971 | 0.4200 |
| MAIN_heavy_favorites_yes_ask_ge_075 | 2145 | 0.1436 | 0.8801 | 0.1188 | 0.1189 | 0.1260 | 0.1280 | 0.1188 | 0.1230 | 0.3948 | 0.3952 | 0.4359 | 0.4496 | 0.3949 | 0.4182 |
| MAIN_heavy_favorites_yes_ask_ge_080 | 1984 | 0.1300 | 0.8889 | 0.1106 | 0.1106 | 0.1160 | 0.1181 | 0.1106 | 0.1139 | 0.3753 | 0.3753 | 0.4121 | 0.4260 | 0.3753 | 0.3967 |
| MAIN_protected | 797 | 0.1619 | 0.8849 | 0.1311 | 0.1310 | 0.1363 | 0.1421 | 0.1311 | 0.1359 | 0.4240 | 0.4237 | 0.4638 | 0.5030 | 0.4238 | 0.4552 |
| MAIN_nonprotected_heavy75 | 1364 | 0.1356 | 0.8754 | 0.1130 | 0.1132 | 0.1213 | 0.1209 | 0.1131 | 0.1167 | 0.3811 | 0.3818 | 0.4224 | 0.4208 | 0.3814 | 0.3995 |
| MAIN_real_no_ask_fadeable | 1287 | 0.1469 | 0.8810 | 0.1228 | 0.1229 | 0.1291 | 0.1325 | 0.1228 | 0.1269 | 0.4080 | 0.4081 | 0.4511 | 0.4720 | 0.4080 | 0.4349 |
| MAIN_protected_real_no_ask_fadeable | 588 | 0.1480 | 0.8889 | 0.1246 | 0.1246 | 0.1298 | 0.1363 | 0.1246 | 0.1296 | 0.4134 | 0.4132 | 0.4555 | 0.5039 | 0.4133 | 0.4483 |
| NCAAB_shadow | 272 | 0.1838 | 0.8663 | 0.1498 | 0.1511 | 0.1553 | 0.1581 | 0.1506 | 0.1538 | 0.4819 | 0.4877 | 0.5029 | 0.5274 | 0.4852 | 0.5018 |
| MAIN_wf_segment | 1089 | 0.1249 | 0.8783 | 0.1056 | 0.1059 | 0.1150 | 0.1149 | 0.1058 | 0.1099 | 0.3622 | 0.3632 | 0.4053 | 0.4063 | 0.3627 | 0.3821 |
| MAIN_forward_segment | 1072 | 0.1660 | 0.8795 | 0.1340 | 0.1339 | 0.1388 | 0.1428 | 0.1339 | 0.1379 | 0.4322 | 0.4319 | 0.4706 | 0.4966 | 0.4320 | 0.4585 |
| protected_NBA | 710 | 0.1465 | 0.8876 | 0.1215 | 0.1214 | 0.1274 | 0.1327 | 0.1214 | 0.1265 | 0.4003 | 0.4001 | 0.4439 | 0.4834 | 0.4002 | 0.4336 |
| protected_NFL | 87 | 0.2874 | 0.8630 | 0.2098 | 0.2095 | 0.2090 | 0.2187 | 0.2096 | 0.2127 | 0.6174 | 0.6161 | 0.6263 | 0.6626 | 0.6166 | 0.6317 |

Paired log-loss difference vs market (negative = model better), min clustered t:
- ALL_heavy75_or_protected_incl_ncaab: p_xgb_bust: 0.0385 (t 5.48); p_cat_bust: 0.0532 (t 6.39); p_torch_bust: 0.0005 (t 1.13); p_ens_bust: 0.0227 (t 4.67)
- MAIN_heavy75_or_protected: p_xgb_bust: 0.0407 (t 5.21); p_cat_bust: 0.0542 (t 5.93); p_torch_bust: 0.0001 (t 0.37); p_ens_bust: 0.0231 (t 4.30)
- MAIN_heavy_favorites_yes_ask_ge_075: p_xgb_bust: 0.0411 (t 5.19); p_cat_bust: 0.0548 (t 5.86); p_torch_bust: 0.0001 (t 0.38); p_ens_bust: 0.0234 (t 4.28)
- MAIN_heavy_favorites_yes_ask_ge_080: p_xgb_bust: 0.0368 (t 4.55); p_cat_bust: 0.0507 (t 5.41); p_torch_bust: -0.0001 (t -0.24); p_ens_bust: 0.0214 (t 3.89)
- MAIN_protected: p_xgb_bust: 0.0398 (t 3.29); p_cat_bust: 0.0790 (t 5.32); p_torch_bust: -0.0002 (t -1.85); p_ens_bust: 0.0312 (t 3.73)
- MAIN_nonprotected_heavy75: p_xgb_bust: 0.0413 (t 4.69); p_cat_bust: 0.0397 (t 4.30); p_torch_bust: 0.0003 (t 0.58); p_ens_bust: 0.0183 (t 3.20)
- MAIN_real_no_ask_fadeable: p_xgb_bust: 0.0431 (t 3.95); p_cat_bust: 0.0640 (t 5.22); p_torch_bust: 0.0000 (t 0.18); p_ens_bust: 0.0269 (t 3.73)
- MAIN_protected_real_no_ask_fadeable: p_xgb_bust: 0.0422 (t 2.52); p_cat_bust: 0.0906 (t 4.59); p_torch_bust: -0.0001 (t -0.91); p_ens_bust: 0.0349 (t 3.14)
- NCAAB_shadow: p_xgb_bust: 0.0210 (t 2.15); p_cat_bust: 0.0455 (t 2.73); p_torch_bust: 0.0034 (t 1.88); p_ens_bust: 0.0199 (t 2.25)
- MAIN_wf_segment: p_xgb_bust: 0.0430 (t 4.46); p_cat_bust: 0.0441 (t 4.52); p_torch_bust: 0.0004 (t 0.65); p_ens_bust: 0.0199 (t 3.23)
- MAIN_forward_segment: p_xgb_bust: 0.0384 (t 2.92); p_cat_bust: 0.0644 (t 4.16); p_torch_bust: -0.0002 (t -1.94); p_ens_bust: 0.0263 (t 2.98)
- protected_NBA: p_xgb_bust: 0.0436 (t 3.33); p_cat_bust: 0.0831 (t 5.12); p_torch_bust: -0.0001 (t -1.17); p_ens_bust: 0.0332 (t 3.64)
- protected_NFL: p_xgb_bust: 0.0089 (t 0.33); p_cat_bust: 0.0452 (t 1.53); p_torch_bust: -0.0008 (t -1.96); p_ens_bust: 0.0143 (t 0.78)

Folds:
- {"fold": 0, "start": "2026-11-14", "end": "2026-11-25", "n_train": 649, "n_test": 210, "n_test_dropped_game_overlap": 0, "train_max_date": "2026-11-13", "market_recal_intercept_bust": -0.1840625000000001, "torch_mean_abs_delta_test": 0.1091298907995224}
- {"fold": 1, "start": "2026-11-26", "end": "2026-12-01", "n_train": 859, "n_test": 303, "n_test_dropped_game_overlap": 0, "train_max_date": "2026-11-25", "market_recal_intercept_bust": -0.09431250000000002, "torch_mean_abs_delta_test": 0.05637926608324051}
- {"fold": 2, "start": "2026-12-02", "end": "2026-12-11", "n_train": 1162, "n_test": 475, "n_test_dropped_game_overlap": 0, "train_max_date": "2026-12-01", "market_recal_intercept_bust": -0.09187500000000003, "torch_mean_abs_delta_test": 0.05450927093625069}
- {"fold": 3, "start": "2026-12-12", "end": "2026-12-20", "n_train": 1637, "n_test": 386, "n_test_dropped_game_overlap": 0, "train_max_date": "2026-12-11", "market_recal_intercept_bust": 0.026562500000000003, "torch_mean_abs_delta_test": 0.016140738502144814}
- {"fold": 4, "start": "2026-12-21", "end": "2026-12-26", "n_train": 2023, "n_test": 1059, "n_test_dropped_game_overlap": 0, "train_max_date": "2026-12-20", "market_recal_intercept_bust": 0.008500000000000002, "torch_mean_abs_delta_test": 0.005170850083231926}

## Stage B: real-quote NO fades
- fadeable_oos_rows_real_no_ask_main: 1287
- fadeable_protected: 588
- fadeable_heavy75: 1287
- fadeable_heavy80: 1235
- by_quote_source: {"snapshot_t60": 699, "prot_candle_t60": 588}
- protected_by_quote_source: {"prot_candle_t60": 588}
- shock_flag_rows: 83
- blowout_flag_rows: 453

Maker fill info:
- MAKER1c|heavy80_all: {"eligible_with_path": 265, "filled": 32, "fill_rate": 0.12075471698113208, "rule_rows_total": 1235, "rule_rows_without_path_protected_or_recorded": 970, "taker_ev_on_eligible": -0.01462623773584906, "taker_ev_on_filled": 0.029644843750000004, "taker_ev_on_unfilled": -0.020706386266094428}
- MAKER1c|heavy75_resid_edge_ge_0.02: {"eligible_with_path": 18, "filled": 3, "fill_rate": 0.16666666666666666, "rule_rows_total": 82, "rule_rows_without_path_protected_or_recorded": 64, "taker_ev_on_eligible": -0.022961611111111113, "taker_ev_on_filled": 0.08056999999999999, "taker_ev_on_unfilled": -0.04366793333333334}
- MAKER1c|protected_all: {"eligible_with_path": 0, "filled": 0, "fill_rate": null, "rule_rows_total": 588, "rule_rows_without_path_protected_or_recorded": 588, "taker_ev_on_eligible": null, "taker_ev_on_filled": null, "taker_ev_on_unfilled": null}
- MAKER2c|heavy80_all: {"eligible_with_path": 57, "filled": 4, "fill_rate": 0.07017543859649122, "rule_rows_total": 1235, "rule_rows_without_path_protected_or_recorded": 1178, "taker_ev_on_eligible": -0.032693105263157905, "taker_ev_on_filled": 0.08061649999999998, "taker_ev_on_unfilled": -0.04124477358490567}
- MAKER2c|heavy75_resid_edge_ge_0.02: {"eligible_with_path": 3, "filled": 0, "fill_rate": 0.0, "rule_rows_total": 82, "rule_rows_without_path_protected_or_recorded": 79, "taker_ev_on_eligible": 0.12222199999999994, "taker_ev_on_filled": null, "taker_ev_on_unfilled": 0.12222199999999994}
- MAKER2c|protected_all: {"eligible_with_path": 0, "filled": 0, "fill_rate": null, "rule_rows_total": 588, "rule_rows_without_path_protected_or_recorded": 588, "taker_ev_on_eligible": null, "taker_ev_on_filled": null, "taker_ev_on_unfilled": null}
- MAKER3c|heavy80_all: {"eligible_with_path": 13, "filled": 0, "fill_rate": 0.0, "rule_rows_total": 1235, "rule_rows_without_path_protected_or_recorded": 1222, "taker_ev_on_eligible": -0.09636607692307692, "taker_ev_on_filled": null, "taker_ev_on_unfilled": -0.09636607692307692}
- MAKER3c|heavy75_resid_edge_ge_0.02: {"eligible_with_path": 0, "filled": 0, "fill_rate": null, "rule_rows_total": 82, "rule_rows_without_path_protected_or_recorded": 82, "taker_ev_on_eligible": null, "taker_ev_on_filled": null, "taker_ev_on_unfilled": null}
- MAKER3c|protected_all: {"eligible_with_path": 0, "filled": 0, "fill_rate": null, "rule_rows_total": 588, "rule_rows_without_path_protected_or_recorded": 588, "taker_ev_on_eligible": null, "taker_ev_on_filled": null, "taker_ev_on_unfilled": null}
- protected_maker_1c: {"n_protected_real_no_ask": 588, "path_available": false, "ev_if_all_filled_at_limit": -0.0102164557823129, "note": "fill rate unobservable (single T-60 candle per Protected ticker); EV conditional on fill; adverse selection not measurable"}
- protected_maker_2c: {"n_protected_real_no_ask": 588, "path_available": false, "ev_if_all_filled_at_limit": 0.0002813061224489996, "note": "fill rate unobservable (single T-60 candle per Protected ticker); EV conditional on fill; adverse selection not measurable"}
- protected_maker_3c: {"n_protected_real_no_ask": 588, "path_available": false, "ev_if_all_filled_at_limit": 0.01079306802721091, "note": "fill rate unobservable (single T-60 candle per Protected ticker); EV conditional on fill; adverse selection not measurable"}

## Strategies (Stage B + C): 31 predeclared; status {"PROMOTE": 0, "PAPER": 0, "REJECT": 31}; promoted []
| candidate | type | status | n all | hit | EV all | t all | n wf | EV wf | t wf | n fwd | W/L fwd | EV fwd | t fwd | bonf p | BH q | price basis |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TAKER|heavy75_all | fade_taker | REJECT | 1287 | 0.1469 | -0.0113 | -0.93 | 494 | -0.0129 | -1.15 | 793 | 124/669 | -0.0104 | -0.60 | 1.0000 | 1.0000 | real recorded no_ask (1 - recorded yes_bid) + fee |
| TAKER|heavy80_all | fade_taker | REJECT | 1235 | 0.1385 | -0.0155 | -1.25 | 469 | -0.0127 | -1.07 | 766 | 112/654 | -0.0173 | -0.99 | 1.0000 | 1.0000 | real recorded no_ask (1 - recorded yes_bid) + fee |
| TAKER|protected_all | fade_taker | REJECT | 588 | 0.1480 | -0.0207 | -1.14 | 0 | - | - | 588 | 87/501 | -0.0207 | -1.14 | 1.0000 | 1.0000 | real recorded no_ask (1 - recorded yes_bid) + fee |
| TAKER|protected_yes80 | fade_taker | REJECT | 588 | 0.1480 | -0.0207 | -1.14 | 0 | - | - | 588 | 87/501 | -0.0207 | -1.14 | 1.0000 | 1.0000 | real recorded no_ask (1 - recorded yes_bid) + fee |
| TAKER|heavy75_resid_edge_ge_0.02 | fade_taker | REJECT | 82 | 0.1829 | -0.0030 | -0.07 | 56 | -0.0338 | -0.73 | 26 | 7/19 | 0.0634 | 0.51 | 1.0000 | 1.0000 | real recorded no_ask (1 - recorded yes_bid) + fee |
| TAKER|protected_resid_edge_ge_0.02 | fade_taker | REJECT | 7 | 0.2857 | 0.0686 | 0.34 | 0 | - | - | 7 | 2/5 | 0.0686 | 0.34 | 1.0000 | 1.0000 | real recorded no_ask (1 - recorded yes_bid) + fee |
| TAKER|heavy75_blowout_spread_ge_8 | fade_taker | REJECT | 453 | 0.1545 | -0.0113 | -0.73 | 164 | -0.0078 | -0.30 | 289 | 47/242 | -0.0133 | -0.55 | 1.0000 | 1.0000 | real recorded no_ask (1 - recorded yes_bid) + fee |
| TAKER|protected_blowout_spread_ge_8 | fade_taker | REJECT | 225 | 0.1644 | -0.0138 | -0.43 | 0 | - | - | 225 | 37/188 | -0.0138 | -0.43 | 1.0000 | 1.0000 | real recorded no_ask (1 - recorded yes_bid) + fee |
| TAKER|heavy75_minutes_or_injury_shock | fade_taker | REJECT | 83 | 0.1084 | -0.0396 | -0.91 | 29 | -0.0732 | -3.13 | 54 | 7/47 | -0.0216 | -0.34 | 1.0000 | 1.0000 | real recorded no_ask (1 - recorded yes_bid) + fee |
| TAKER|protected_minutes_or_injury_shock | fade_taker | REJECT | 45 | 0.1333 | -0.0187 | -0.31 | 0 | - | - | 45 | 6/39 | -0.0187 | -0.31 | 1.0000 | 1.0000 | real recorded no_ask (1 - recorded yes_bid) + fee |
| TAKER|heavy75_sharp_yes_over_ge_0.03 | fade_taker | REJECT | 503 | 0.1372 | -0.0113 | -0.68 | 79 | -0.0480 | -1.90 | 424 | 63/361 | -0.0044 | -0.24 | 1.0000 | 1.0000 | real recorded no_ask (1 - recorded yes_bid) + fee |
| TAKER|protected_sharp_yes_over_ge_0.03 | fade_taker | REJECT | 381 | 0.1391 | -0.0149 | -0.80 | 0 | - | - | 381 | 53/328 | -0.0149 | -0.80 | 1.0000 | 1.0000 | real recorded no_ask (1 - recorded yes_bid) + fee |
| TAKER|heavy80_resid_or_sharp_or_blowout | fade_taker | REJECT | 777 | 0.1390 | -0.0156 | -1.10 | 229 | -0.0219 | -0.89 | 548 | 81/467 | -0.0130 | -0.75 | 1.0000 | 1.0000 | real recorded no_ask (1 - recorded yes_bid) + fee |
| MAKER1c|heavy80_all | fade_maker | REJECT | 32 | 0.1875 | 0.0401 | 0.53 | 19 | 0.0179 | 0.20 | 13 | 3/10 | 0.0727 | 0.50 | 1.0000 | 1.0000 | maker limit = decision no_ask - 1c, filled only if later pregame snapshot no_ask <= limit; fee on limit |
| MAKER1c|heavy75_resid_edge_ge_0.02 | fade_maker | REJECT | 3 | 0.3333 | 0.0909 | 0.28 | 2 | -0.2372 | - | 1 | 1/0 | 0.7472 | - | 1.0000 | 1.0000 | maker limit = decision no_ask - 1c, filled only if later pregame snapshot no_ask <= limit; fee on limit |
| MAKER1c|protected_all | fade_maker | REJECT | 0 | - | - | - | 0 | - | - | 0 | 0/0 | - | - | - | - | maker limit = decision no_ask - 1c, filled only if later pregame snapshot no_ask <= limit; fee on limit |
| MAKER2c|heavy80_all | fade_maker | REJECT | 4 | 0.2500 | 0.1016 | 0.42 | 2 | 0.3464 | - | 2 | 0/2 | -0.1432 | - | 1.0000 | 1.0000 | maker limit = decision no_ask - 2c, filled only if later pregame snapshot no_ask <= limit; fee on limit |
| MAKER2c|heavy75_resid_edge_ge_0.02 | fade_maker | REJECT | 0 | - | - | - | 0 | - | - | 0 | 0/0 | - | - | - | - | maker limit = decision no_ask - 2c, filled only if later pregame snapshot no_ask <= limit; fee on limit |
| MAKER2c|protected_all | fade_maker | REJECT | 0 | - | - | - | 0 | - | - | 0 | 0/0 | - | - | - | - | maker limit = decision no_ask - 2c, filled only if later pregame snapshot no_ask <= limit; fee on limit |
| MAKER3c|heavy80_all | fade_maker | REJECT | 0 | - | - | - | 0 | - | - | 0 | 0/0 | - | - | - | - | maker limit = decision no_ask - 3c, filled only if later pregame snapshot no_ask <= limit; fee on limit |
| MAKER3c|heavy75_resid_edge_ge_0.02 | fade_maker | REJECT | 0 | - | - | - | 0 | - | - | 0 | 0/0 | - | - | - | - | maker limit = decision no_ask - 3c, filled only if later pregame snapshot no_ask <= limit; fee on limit |
| MAKER3c|protected_all | fade_maker | REJECT | 0 | - | - | - | 0 | - | - | 0 | 0/0 | - | - | - | - | maker limit = decision no_ask - 3c, filled only if later pregame snapshot no_ask <= limit; fee on limit |
| COMBO_REAL|all_real_combos_baseline | combo_real | REJECT | 360 | 0.0222 | -0.8134 | -9.30 | 274 | -0.7548 | -6.60 | 86 | 0/86 | -1.0000 | - | 1.0000 | 1.0000 | real ticket fill multiple (1/mult) + fee |
| COMBO_REAL|with_protected_leg | combo_real | REJECT | 55 | 0.0000 | -1.0000 | - | 1 | -1.0000 | - | 54 | 0/54 | -1.0000 | - | - | - | real ticket fill multiple (1/mult) + fee |
| COMBO_REAL|same_game_legs_present | combo_real | REJECT | 281 | 0.0285 | -0.7609 | -6.78 | 198 | -0.6607 | -4.17 | 83 | 0/83 | -1.0000 | - | 1.0000 | 1.0000 | real ticket fill multiple (1/mult) + fee |
| COMBO_REAL|veto_protected_leg | combo_real | REJECT | 305 | 0.0262 | -0.7797 | -7.57 | 273 | -0.7539 | -6.56 | 32 | 0/32 | -1.0000 | - | 1.0000 | 1.0000 | real ticket fill multiple (1/mult) + fee |
| COMBO_REAL|veto_top_quartile_corr_gap | combo_real | REJECT | 309 | 0.0227 | -0.7874 | -7.74 | 226 | -0.7093 | -5.13 | 83 | 0/83 | -1.0000 | - | 1.0000 | 1.0000 | real ticket fill multiple (1/mult) + fee |
| COMBO_REAL|model_ev_corr_positive | combo_real | REJECT | 87 | 0.0115 | -0.9793 | -46.95 | 49 | -0.9633 | -27.35 | 38 | 0/38 | -1.0000 | - | 1.0000 | 1.0000 | real ticket fill multiple (1/mult) + fee |
| NOFADE_COMBO2|heavy75_real_no_ask | combo_nofade | REJECT | 405 | 0.0173 | -0.0165 | -0.04 | 225 | 0.1293 | 0.16 | 180 | 3/177 | -0.1987 | -0.47 | 1.0000 | 1.0000 | product of real no_asks + fee (approx; combo quote not recorded) |
| NOFADE_COMBO3|heavy75_real_no_ask | combo_nofade | REJECT | 360 | 0.0000 | -1.0000 | - | 180 | -1.0000 | - | 180 | 0/180 | -1.0000 | - | - | - | product of real no_asks + fee (approx; combo quote not recorded) |
| NOFADE_COMBO2|protected_real_no_ask | combo_nofade | REJECT | 180 | 0.0167 | -0.1978 | -0.42 | 0 | - | - | 180 | 3/177 | -0.1978 | -0.42 | 1.0000 | 1.0000 | product of real no_asks + fee (approx; combo quote not recorded) |

## Stage C: same-game correlated bust simulation on real combos
- real_combos: 479
- real_combos_main: 360
- with_real_price: 479
- combos_with_protected_leg: 68
- combos_with_same_game_legs: 387
- realized_win_rate: 0.018789144050104383
- mean_real_price: 0.036619363475875494
- mean_sim_p_win_corr: 0.038681208506119474
- mean_sim_p_win_indep: 0.03669751832909392
- protected_combos_realized_win_rate: 0.0
- protected_combos_won: 0
- same_game_correlation_in_sample: {"pairs": 29396, "corr_hit": 0.053747289809448845, "joint_hit_rate": 0.7543543339229827, "independence_expected_joint_hit_from_asks": NaN, "latent_rho": 0.053747289809448845, "in_sample_before": "2026-12-20"}
- veto_corr_gap_threshold_wf_q75: 0.0
- leg_scoring_share_stage_a_oos: 0.5430076406575596
- mc_trials_total: 6000433
- mc_device: cuda
- brier_sim_corr_vs_realized: 0.021413537424270577
- brier_sim_indep_vs_realized: 0.021084062638263935
- brier_price_vs_realized: 0.0191137294694509
- bootstrap_trials_total: 180000
- bootstrap: {"COMBO_REAL|all_real_combos_baseline": {"n": 360, "trials": 20000, "median_roi": -22.24715805053711, "p05_roi": -35.229488372802734, "p95_roi": -12.654038429260254, "p_profit": 0.0}, "COMBO_REAL|with_protected_leg": {"n": 55, "trials": 20000, "median_roi": -29.20389175415039, "p05_roi": -169.5062713623047, "p95_roi": -12.828347206115723, "p_profit": 0.0}, "COMBO_REAL|same_game_legs_present": {"n": 281, "trials": 20000, "median_roi": -18.534692764282227, "p05_roi": -30.96709632873535, "p95_roi": -8.444269180297852, "p_profit": 0.0023}, "COMBO_REAL|veto_protected_leg": {"n": 305, "trials": 20000, "median_roi": -21.118988037109375, "p05_roi": -34.57355880737305, "p95_roi": -10.487135887145996, "p_profit": 0.0007}, "COMBO_REAL|veto_top_quartile_corr_gap": {"n": 309, "trials": 20000, "median_roi": -22.856216430664062, "p05_roi": -36.5856819152832, "p95_roi": -11.590310096740723, "p_profit": 0.0009}, "COMBO_REAL|model_ev_corr_positive": {"n": 87, "trials": 20000, "median_roi": -29.999591827392578, "p05_roi": -64.92278289794922, "p95_roi": -14.109034538269043, "p_profit": 0.0}, "NOFADE_COMBO2|heavy75_real_no_ask": {"n": 405, "trials": 20000, "median_roi": -2.2660317420959473, "p05_roi": -25.286123275756836, "p95_roi": 34.62863540649414, "p_profit": 0.44985}, "NOFADE_COMBO3|heavy75_real_no_ask": {"n": 360, "trials": 20000, "median_roi": -223.93716430664062, "p05_roi": -286.3310241699219, "p95_roi": -181.27122497558594, "p_profit": 0.0}, "NOFADE_COMBO2|protected_real_no_ask": {"n": 180, "trials": 20000, "median_roi": -6.67161750793457, "p05_roi": -29.436677932739258, "p95_roi": 24.96222496032715, "p_profit": 0.2899}}

## Notes
- Research/paper only. Core 6 sports; NCAAB shadow-only and excluded from candidates. All dates < 2026-12-27 asserted.
- Stage A target is YES bust (1 - yes_hit) on heavy favorites (yes_ask >= 0.75) and Protected legs (yes_ask >= 0.60); base_margin = logit(clip(1 - yes_ask)). XGBoost CUDA base_margin, CatBoost GPU baseline, and an L2-regularized PyTorch residual MLP with zero-init output layer. Strict expanding-window walk-forward by date; test rows whose game appears in training are dropped.
- Protected quotes: Protected series are absent from the snapshot export; recorded bt05 candlestick quotes (~T-60) supply prot_ask/prot_bid. no_ask = 1 - yes_bid only when recorded yes_bid > 0. No synthetic NO asks.
- Non-protected decision quote = snapshot nearest T-60 (else last pregame snapshot). Maker fills require a later pregame snapshot with no_ask <= limit. Protected tickers have a single quote, so maker fills are unobservable; sensitivity only.
- Sportsbook features come from sharp_event_odds (consensus spread/total nearest even money at latest pregame snapshot). fs_parlay_legs was not used.
- Minutes/rest features use only player games strictly before the leg date. Injury flags use injury report events timestamped before ~tip; injury timeline covers roughly Dec 8-17 only.
- Stage C: Gaussian-copula GPU Monte Carlo over real graded combos; same-game latent correlation = in-sample pairwise hit correlation (dates < forward start), clipped to [0, 0.9]. Real combo price = 1 / recorded fill multiple; product of leg asks used only when missing (approx). Combo PnL per $1 staked. NO-fade combo prices are products of real no_asks (approx).
- Clustered t = min of game-clustered and date-clustered t. Bonferroni/BH across all predeclared Stage B+C candidates.
