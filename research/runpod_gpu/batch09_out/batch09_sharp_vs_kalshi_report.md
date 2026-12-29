# Batch 09 (batch09_v1): Sharp Sportsbook vs Kalshi Price Discrepancy, Vig-Free Consensus & Joint Parlay Edge

Generated 2026-12-27 09:05:32 PT. Script SHA-256 `3cd369273fb28859dee7f72a2d0cf56c54ac311c3c6a8693d4ebdf30e7c1927d`. Research/paper only. Smoke=False.
Runtime 587.2 s. GPU: NVIDIA RTX 2000 Ada Generation device=cuda.

## Holdout audit (all inputs < 2026-12-27)

| input | rows before | rows after | min date | max date |
|---|---|---|---|---|
| kalshi_combo_legs | 17881 | 17841 | 2026-09-23 | 2026-12-26 |
| legs_all_jsonl | 8440 | 8440 | 2026-12-01 | 2026-12-25 |
| real_ticket_legs_export | 18553 | 18523 | 2026-09-23 | 2026-12-26 |
| fs_parlay_forward_legs | 59814 | 59271 | 2026-10-28 | 2026-12-16 |
| sharp_event_odds_pregame | 5442994 | 5442994 | 2024-09-05 | 2026-12-26 |
| fs_nhl_dataset | 161297 | 161297 | 2023-10-10 | 2026-12-15 |

## Stage 0: sharp-book match coverage by sport x market

Books in extract: fanduel (1054002), draftkings (961227), betrivers (902938), williamhill_us (864360), bovada (544853), fanatics (542734), betmgm (480437), betonlineag (58843), mybookieag (29580), circasports (3928), lowvig (92). Pinnacle absent.

| universe | sport | series | legs | real ask | matched | two-way devig | match rate | top unmatched reason |
|---|---|---|---|---|---|---|---|---|
| combo_legs | MLB | KXMLBGAME | 9 | 0 | 0 | 0 | 0.0000 | sport_not_in_book_extract |
| combo_legs | NBA | KXNBA1H | 20 | 0 | 0 | 0 | 0.0000 | period_market_not_in_books |
| combo_legs | NBA | KXNBA1HSPREAD | 10 | 7 | 0 | 0 | 0.0000 | period_market_not_in_books |
| combo_legs | NBA | KXNBA1HTOTAL | 14 | 11 | 0 | 0 | 0.0000 | period_market_not_in_books |
| combo_legs | NBA | KXNBA1QSPREAD | 3 | 3 | 0 | 0 | 0.0000 | period_market_not_in_books |
| combo_legs | NBA | KXNBA1QTOTAL | 3 | 3 | 0 | 0 | 0.0000 | period_market_not_in_books |
| combo_legs | NBA | KXNBA2DPROT | 10 | 10 | 0 | 0 | 0.0000 | player_market_not_in_books |
| combo_legs | NBA | KXNBA3PT | 1447 | 1326 | 648 | 27 | 0.4478 | no_event_or_players_on_date |
| combo_legs | NBA | KXNBA3PTPROT | 349 | 349 | 324 | 4 | 0.9284 | ambiguous_player |
| combo_legs | NBA | KXNBAAST | 1181 | 1121 | 431 | 33 | 0.3649 | no_event_or_players_on_date |
| combo_legs | NBA | KXNBAASTPROT | 378 | 369 | 315 | 3 | 0.8333 | line_not_quoted |
| combo_legs | NBA | KXNBABLK | 16 | 16 | 0 | 0 | 0.0000 | player_market_not_in_books |
| combo_legs | NBA | KXNBABLKPROT | 3 | 3 | 0 | 0 | 0.0000 | player_market_not_in_books |
| combo_legs | NBA | KXNBAGAME | 138 | 51 | 101 | 0 | 0.7319 | moneyline_proxy_spread_-0.5_not_quoted |
| combo_legs | NBA | KXNBAPRA | 220 | 138 | 0 | 0 | 0.0000 | player_market_not_in_books |
| combo_legs | NBA | KXNBAPRAPROT | 172 | 73 | 0 | 0 | 0.0000 | player_market_not_in_books |
| combo_legs | NBA | KXNBAPTS | 1548 | 1327 | 693 | 45 | 0.4477 | no_event_or_players_on_date |
| combo_legs | NBA | KXNBAPTSPROT | 381 | 355 | 345 | 11 | 0.9055 | ambiguous_player |
| combo_legs | NBA | KXNBAREB | 2138 | 2075 | 903 | 40 | 0.4224 | no_event_or_players_on_date |
| combo_legs | NBA | KXNBAREBPROT | 829 | 817 | 718 | 16 | 0.8661 | line_not_quoted |
| combo_legs | NBA | KXNBASPREAD | 335 | 299 | 330 | 330 | 0.9851 | no_book_event_on_date |
| combo_legs | NBA | KXNBASTL | 89 | 77 | 0 | 0 | 0.0000 | player_market_not_in_books |
| combo_legs | NBA | KXNBASTOCK | 9 | 8 | 0 | 0 | 0.0000 | player_market_not_in_books |
| combo_legs | NBA | KXNBATEAMTOTAL | 337 | 322 | 0 | 0 | 0.0000 | team_total_not_in_books |
| combo_legs | NBA | KXNBATOTAL | 327 | 313 | 327 | 327 | 1.0000 | nan |
| combo_legs | NCAAB | KXNCAAMB1H | 8 | 7 | 0 | 0 | 0.0000 | period_market_not_in_books |
| combo_legs | NCAAB | KXNCAAMB1HTOTAL | 1 | 0 | 0 | 0 | 0.0000 | period_market_not_in_books |
| combo_legs | NCAAB | KXNCAAMBGAME | 160 | 133 | 7 | 0 | 0.0438 | no_book_events_on_date |
| combo_legs | NCAAB | KXNCAAMBSPREAD | 466 | 464 | 54 | 54 | 0.1159 | no_book_events_on_date |
| combo_legs | NCAAB | KXNCAAMBTOTAL | 687 | 677 | 22 | 22 | 0.0320 | college_code_unmapped |
| combo_legs | NCAAF | KXNCAAF1H | 1 | 0 | 0 | 0 | 0.0000 | period_market_not_in_books |
| combo_legs | NCAAF | KXNCAAF1HTOTAL | 3 | 3 | 0 | 0 | 0.0000 | period_market_not_in_books |
| combo_legs | NCAAF | KXNCAAF1QSPREAD | 1 | 0 | 0 | 0 | 0.0000 | period_market_not_in_books |
| combo_legs | NCAAF | KXNCAAFGAME | 352 | 0 | 0 | 0 | 0.0000 | no_book_events_on_date |
| combo_legs | NCAAF | KXNCAAFSPREAD | 126 | 19 | 0 | 0 | 0.0000 | no_book_events_on_date |
| combo_legs | NCAAF | KXNCAAFTEAMTOTAL | 21 | 21 | 0 | 0 | 0.0000 | team_total_not_in_books |
| combo_legs | NCAAF | KXNCAAFTOTAL | 13 | 13 | 0 | 0 | 0.0000 | college_code_unmapped |
| combo_legs | NFL | KXNFLGAME | 159 | 15 | 155 | 0 | 0.9748 | moneyline_proxy_spread_-0.5_not_quoted |
| combo_legs | NFL | KXNFLPASSCOMP | 5 | 4 | 0 | 0 | 0.0000 | player_market_not_in_books |
| combo_legs | NFL | KXNFLPASSINT | 2 | 0 | 0 | 0 | 0.0000 | player_market_not_in_books |
| combo_legs | NFL | KXNFLPASSTDS | 3 | 0 | 0 | 0 | 0.0000 | no_event_or_players_on_date |
| combo_legs | NFL | KXNFLPASSTDSPROT | 12 | 8 | 3 | 3 | 0.2500 | line_not_quoted |
| combo_legs | NFL | KXNFLPASSYDS | 124 | 91 | 26 | 0 | 0.2097 | no_event_or_players_on_date |
| combo_legs | NFL | KXNFLPASSYDSPROT | 51 | 41 | 51 | 0 | 1.0000 | nan |
| combo_legs | NFL | KXNFLREC | 112 | 93 | 80 | 0 | 0.7143 | no_event_or_players_on_date |
| combo_legs | NFL | KXNFLRECPROT | 85 | 75 | 80 | 0 | 0.9412 | player_not_in_book_props |
| combo_legs | NFL | KXNFLRECYDS | 721 | 611 | 167 | 1 | 0.2316 | no_event_or_players_on_date |
| combo_legs | NFL | KXNFLRECYDSPROT | 108 | 79 | 95 | 3 | 0.8796 | player_not_in_book_props |
| combo_legs | NFL | KXNFLRRYDS | 6 | 0 | 0 | 0 | 0.0000 | player_market_not_in_books |
| combo_legs | NFL | KXNFLRSHYDS | 258 | 202 | 42 | 0 | 0.1628 | no_event_or_players_on_date |
| combo_legs | NFL | KXNFLRSHYDSPROT | 33 | 20 | 33 | 0 | 1.0000 | nan |
| combo_legs | NFL | KXNFLSPREAD | 196 | 44 | 196 | 196 | 1.0000 | nan |
| combo_legs | NFL | KXNFLTD | 404 | 278 | 84 | 0 | 0.2079 | no_event_or_players_on_date |
| combo_legs | NFL | KXNFLTDPROT | 2 | 0 | 2 | 0 | 1.0000 | nan |
| combo_legs | NFL | KXNFLTEAMTOTAL | 60 | 58 | 0 | 0 | 0.0000 | team_total_not_in_books |
| combo_legs | NFL | KXNFLTOTAL | 29 | 27 | 29 | 29 | 1.0000 | nan |
| combo_legs | NHL | KXNHLAST | 266 | 235 | 31 | 31 | 0.1165 | no_event_or_players_on_date |
| combo_legs | NHL | KXNHLGAME | 89 | 36 | 0 | 0 | 0.0000 | moneyline_proxy_spread_-0.5_not_quoted |
| combo_legs | NHL | KXNHLGOAL | 1030 | 663 | 35 | 35 | 0.0340 | no_event_or_players_on_date |
| combo_legs | NHL | KXNHLPTS | 1837 | 1747 | 62 | 62 | 0.0338 | no_event_or_players_on_date |
| combo_legs | NHL | KXNHLSPREAD | 210 | 139 | 205 | 205 | 0.9762 | line_not_quoted |
| combo_legs | NHL | KXNHLTOTAL | 234 | 215 | 228 | 228 | 0.9744 | no_book_event_on_date |
| fs_forward_ticker_legs | NHL | KXNHLAST | 38 | 38 | 0 | 0 | 0.0000 | no_event_or_players_on_date |
| fs_forward_ticker_legs | NHL | KXNHLGOAL | 102 | 102 | 0 | 0 | 0.0000 | no_event_or_players_on_date |
| fs_forward_ticker_legs | NHL | KXNHLPTS | 718 | 718 | 0 | 0 | 0.0000 | no_event_or_players_on_date |

Match reasons overall: {"no_event_or_players_on_date": 7180, "ok": 6822, "no_book_events_on_date": 1136, "line_not_quoted": 606, "player_market_not_in_books": 532, "college_code_unmapped": 491, "team_total_not_in_books": 418, "player_not_in_book_props": 204, "ambiguous_player": 167, "moneyline_proxy_spread_-0.5_not_quoted": 132, "period_market_not_in_books": 64, "college_event_not_found": 41, "no_book_event_on_date": 25, "sport_not_in_book_extract": 9, "selected_team_unresolved": 9, "college_event_ambiguous": 5}

Devig methods among matched: {"alternate_ladder_one_sided": 4768, "two_way": 1705, "two_way|ml_via_alt_spread_-0.5": 263, "one_sided_overround_adjusted": 86}

## Stage A: single-leg models (walk-forward OOS)

Folds: [{"fold": 0, "train_legs": 1170, "test_legs": 805, "test_start": "2026-11-15", "test_end": "2026-11-25", "train_matched": 201, "test_matched": 109, "recal_intercept": 0.013875000000000002, "sharp_blend_weight": 0.08404688858181772}, {"fold": 1, "train_legs": 1975, "test_legs": 924, "test_start": "2026-11-26", "test_end": "2026-11-30", "train_matched": 310, "test_matched": 25, "recal_intercept": 0.00025, "sharp_blend_weight": 0.14594679461635549}, {"fold": 2, "train_legs": 2899, "test_legs": 1272, "test_start": "2026-12-01", "test_end": "2026-12-08", "train_matched": 335, "test_matched": 16, "recal_intercept": 0.038812500000000014, "sharp_blend_weight": 0.19671213349966388}, {"fold": 3, "train_legs": 4171, "test_legs": 1134, "test_start": "2026-12-09", "test_end": "2026-12-16", "train_matched": 351, "test_matched": 316, "recal_intercept": 0.010187500000000002, "sharp_blend_weight": 0.22556351623238652}, {"fold": 4, "train_legs": 5305, "test_legs": 1229, "test_start": "2026-12-17", "test_end": "2026-12-21", "train_matched": 667, "test_matched": 931, "recal_intercept": 0.010312500000000002, "sharp_blend_weight": 0.17253674948781397}, {"fold": 5, "train_legs": 6534, "test_legs": 1332, "test_start": "2026-12-22", "test_end": "2026-12-26", "train_matched": 1598, "test_matched": 1115, "recal_intercept": -0.020000000000000004, "sharp_blend_weight": 0.19697676757606364}]

| slice | n | hit | mean ask | Brier ask | Brier ask_recal | Brier sharp_blend | Brier xgb_cuda | Brier cat_gpu | Brier torch_resid | EV after fee |
|---|---|---|---|---|---|---|---|---|---|---|
| main_ex_ncaab_all_oos | 6044 | 0.8580 | 0.8610 | 0.11480 | 0.11479 | 0.11477 | 0.12247 | 0.11959 | 0.12054 | -0.0107 |
| main_ex_ncaab_sharp_matched | 2451 | 0.8584 | 0.8711 | 0.11719 | 0.11714 | 0.11710 | 0.12919 | 0.12553 | 0.12836 | -0.0201 |
| main_ex_ncaab_unmatched | 3593 | 0.8578 | 0.8540 | 0.11317 | 0.11318 | 0.11318 | 0.11788 | 0.11554 | 0.11521 | -0.0043 |
| main_high_prob_80_95 | 4729 | 0.8797 | 0.8841 | 0.10363 | 0.10361 | 0.10354 | 0.10976 | 0.10692 | 0.10805 | -0.0115 |
| main_protected_series_80_95 | 560 | 0.8286 | 0.8844 | 0.14319 | 0.14309 | 0.14218 | 0.14596 | 0.14788 | 0.14376 | -0.0628 |
| main_high_prob_80_95_sharp_matched | 1997 | 0.8653 | 0.8837 | 0.11441 | 0.11435 | 0.11419 | 0.12580 | 0.12046 | 0.12259 | -0.0254 |
| main_forward | 2051 | 0.8640 | 0.8834 | 0.11238 | 0.11237 | 0.11230 | 0.11645 | 0.11662 | 0.11703 | -0.0263 |
| ncaab_shadow_only | 652 | 0.8267 | 0.8551 | 0.13546 | 0.13568 | 0.13577 | 0.14288 | 0.14068 | 0.14906 | -0.0365 |

Matched-only sharp vs ask:

- main_ex_ncaab_all_oos: matched n=2451, mean p_sharp=0.8145, mean ask=0.8711, hit=0.8584, Brier sharp=0.12541 vs ask=0.11719, logloss sharp=0.40988 vs ask=0.38825
- main_ex_ncaab_sharp_matched: matched n=2451, mean p_sharp=0.8145, mean ask=0.8711, hit=0.8584, Brier sharp=0.12541 vs ask=0.11719, logloss sharp=0.40988 vs ask=0.38825
- main_high_prob_80_95: matched n=1997, mean p_sharp=0.8256, mean ask=0.8837, hit=0.8653, Brier sharp=0.12205 vs ask=0.11441, logloss sharp=0.40576 vs ask=0.38689
- main_protected_series_80_95: matched n=494, mean p_sharp=0.8416, mean ask=0.8854, hit=0.8198, Brier sharp=0.14637 vs ask=0.14967, logloss sharp=0.46451 vs ask=0.48430
- main_high_prob_80_95_sharp_matched: matched n=1997, mean p_sharp=0.8256, mean ask=0.8837, hit=0.8653, Brier sharp=0.12205 vs ask=0.11441, logloss sharp=0.40576 vs ask=0.38689
- main_forward: matched n=1657, mean p_sharp=0.8224, mean ask=0.8817, hit=0.8552, Brier sharp=0.12781 vs ask=0.11916, logloss sharp=0.41578 vs ask=0.39288
- ncaab_shadow_only: matched n=61, mean p_sharp=0.7944, mean ask=0.8126, hit=0.7541, Brier sharp=0.18300 vs ask=0.17483, logloss sharp=0.53766 vs ask=0.52389

### High-probability bust filters

- {"protected_only": false, "keep_if_sharp_minus_kalshi_ge": -0.04, "n_base": 4729, "base_hit": 0.8796785789807571, "base_mean_ask": 0.8841086910551913, "n_kept": 3698, "kept_hit": 0.8848025959978366, "n_vetoed": 1031, "vetoed_hit": 0.8612997090203686, "vetoed_mean_ask": 0.8939039767216295, "kept_ev_after_fee": -0.003776466941590052, "base_ev_after_fee": -0.011483626030873339, "forward_kept_n": 986, "forward_kept_ev_after_fee": -0.014989602941176473}
- {"protected_only": false, "keep_if_sharp_minus_kalshi_ge": -0.02, "n_base": 4729, "base_hit": 0.8796785789807571, "base_mean_ask": 0.8841086910551913, "n_kept": 3187, "kept_hit": 0.8889237527455287, "n_vetoed": 1542, "vetoed_hit": 0.8605706874189365, "vetoed_mean_ask": 0.8904377431906615, "kept_ev_after_fee": 0.0006599434421085639, "base_ev_after_fee": -0.011483626030873339, "forward_kept_n": 621, "forward_kept_ev_after_fee": 0.0027790579710144907}
- {"protected_only": false, "keep_if_sharp_minus_kalshi_ge": 0.0, "n_base": 4729, "base_hit": 0.8796785789807571, "base_mean_ask": 0.8841086910551913, "n_kept": 2947, "kept_hit": 0.8873430607397353, "n_vetoed": 1782, "vetoed_hit": 0.867003367003367, "vetoed_mean_ask": 0.8872502805836139, "kept_ev_after_fee": -0.002022444010858501, "base_ev_after_fee": -0.011483626030873339, "forward_kept_n": 469, "forward_kept_ev_after_fee": -0.007619215884861408}
- {"protected_only": false, "keep_if_sharp_minus_kalshi_ge": 0.02, "n_base": 4729, "base_hit": 0.8796785789807571, "base_mean_ask": 0.8841086910551913, "n_kept": 2814, "kept_hit": 0.8898365316275764, "n_vetoed": 1915, "vetoed_hit": 0.8647519582245431, "vetoed_mean_ask": 0.8851201044386423, "kept_ev_after_fee": -0.0006779055614783254, "base_ev_after_fee": -0.011483626030873339, "forward_kept_n": 397, "forward_kept_ev_after_fee": 0.001100528967254406}
- {"protected_only": true, "keep_if_sharp_minus_kalshi_ge": -0.04, "n_base": 560, "base_hit": 0.8285714285714286, "base_mean_ask": 0.8843928571428571, "n_kept": 307, "kept_hit": 0.8599348534201955, "n_vetoed": 253, "vetoed_hit": 0.7905138339920948, "vetoed_mean_ask": 0.9027470355731224, "kept_ev_after_fee": -0.01717943566775244, "base_ev_after_fee": -0.06284923482142857, "forward_kept_n": 305, "forward_kept_ev_after_fee": -0.01784507131147541}
- {"protected_only": true, "keep_if_sharp_minus_kalshi_ge": -0.02, "n_base": 560, "base_hit": 0.8285714285714286, "base_mean_ask": 0.8843928571428571, "n_kept": 115, "kept_hit": 0.9043478260869565, "n_vetoed": 445, "vetoed_hit": 0.8089887640449438, "vetoed_mean_ask": 0.8899213483146067, "kept_ev_after_fee": 0.033182554347826076, "base_ev_after_fee": -0.06284923482142857, "forward_kept_n": 113, "forward_kept_ev_after_fee": 0.03227728982300885}
- {"protected_only": true, "keep_if_sharp_minus_kalshi_ge": 0.0, "n_base": 560, "base_hit": 0.8285714285714286, "base_mean_ask": 0.8843928571428571, "n_kept": 78, "kept_hit": 0.8974358974358975, "n_vetoed": 482, "vetoed_hit": 0.8174273858921162, "vetoed_mean_ask": 0.8867323651452281, "kept_ev_after_fee": 0.019703548076923077, "base_ev_after_fee": -0.06284923482142857, "forward_kept_n": 76, "forward_kept_ev_after_fee": 0.018002851973684217}
- {"protected_only": true, "keep_if_sharp_minus_kalshi_ge": 0.02, "n_base": 560, "base_hit": 0.8285714285714286, "base_mean_ask": 0.8843928571428571, "n_kept": 72, "kept_hit": 0.9027777777777778, "n_vetoed": 488, "vetoed_hit": 0.8176229508196722, "vetoed_mean_ask": 0.8861577868852459, "kept_ev_after_fee": 0.022679038194444445, "base_ev_after_fee": -0.06284923482142857, "forward_kept_n": 70, "forward_kept_ev_after_fee": 0.020917582142857133}
- {"model_veto": "xgb_cuda", "veto_bottom_frac": 0.1, "n_base": 4729, "base_hit": 0.8796785789807571, "n_kept": 4256, "kept_hit": 0.8853383458646616, "kept_ev_after_fee": -0.00927312212171053, "base_ev_after_fee": -0.011483626030873339}
- {"model_veto": "xgb_cuda", "veto_bottom_frac": 0.2, "n_base": 4729, "base_hit": 0.8796785789807571, "n_kept": 3783, "kept_hit": 0.8905630452022204, "kept_ev_after_fee": -0.0086318088157547, "base_ev_after_fee": -0.011483626030873339}
- {"model_veto": "cat_gpu", "veto_bottom_frac": 0.1, "n_base": 4729, "base_hit": 0.8796785789807571, "n_kept": 4256, "kept_hit": 0.8888627819548872, "kept_ev_after_fee": -0.006403966459116546, "base_ev_after_fee": -0.011483626030873339}
- {"model_veto": "cat_gpu", "veto_bottom_frac": 0.2, "n_base": 4729, "base_hit": 0.8796785789807571, "n_kept": 3770, "kept_hit": 0.8962864721485411, "kept_ev_after_fee": -0.004958562267904515, "base_ev_after_fee": -0.011483626030873339}
- {"model_veto": "torch_resid", "veto_bottom_frac": 0.1, "n_base": 4729, "base_hit": 0.8796785789807571, "n_kept": 4247, "kept_hit": 0.888156345655757, "kept_ev_after_fee": -0.0077756892512361704, "base_ev_after_fee": -0.011483626030873339}
- {"model_veto": "torch_resid", "veto_bottom_frac": 0.2, "n_base": 4729, "base_hit": 0.8796785789807571, "n_kept": 3783, "kept_hit": 0.8990219402590537, "kept_ev_after_fee": -0.001778120737509918, "base_ev_after_fee": -0.011483626030873339}

### Positive-EV leg selection (realized, after Kalshi fee)

| selection | n | hit | mean ask | EV after fee | clustered t | fwd n | fwd EV | fwd t |
|---|---|---|---|---|---|---|---|---|
| all_legs | 6044 | 0.8580 | 0.8610 | -0.0107 | -2.02 | 2051 | -0.0263 | -4.08 |
| sharp_edge_gt_0 | 184 | 0.8533 | 0.8235 | 0.0201 | 0.58 | 102 | -0.0189 | -0.42 |
| sharp_edge_gt_0.02 | 63 | 0.8571 | 0.8059 | 0.0409 | 0.89 | 33 | -0.0170 | -0.28 |
| sharp_edge_lt_-0.02 | 1838 | 0.8618 | 0.8882 | -0.0331 | -5.76 | 1326 | -0.0410 | -12.74 |
| xgb_cuda_ev_gt_0 | 3120 | 0.8542 | 0.8605 | -0.0142 | -2.90 | 1027 | -0.0183 | -2.39 |
| xgb_cuda_ev_gt_0.02 | 1969 | 0.8329 | 0.8424 | -0.0181 | -2.65 | 643 | -0.0183 | -1.75 |
| cat_gpu_ev_gt_0 | 3004 | 0.8678 | 0.8665 | -0.0062 | -1.04 | 832 | -0.0123 | -1.94 |
| cat_gpu_ev_gt_0.02 | 1054 | 0.8159 | 0.8173 | -0.0110 | -0.83 | 410 | -0.0177 | -1.58 |
| torch_resid_ev_gt_0 | 3032 | 0.8651 | 0.8637 | -0.0064 | -1.00 | 869 | -0.0187 | -1.43 |
| torch_resid_ev_gt_0.02 | 1455 | 0.8467 | 0.8450 | -0.0070 | -0.70 | 492 | -0.0234 | -1.64 |
| sharp_blend_ev_gt_0 | 35 | 0.8571 | 0.8271 | 0.0206 | 0.35 | 18 | -0.0313 | -0.62 |
| sharp_blend_ev_gt_0.02 | 4 | 0.5000 | 0.8425 | -0.3518 | -1.69 | 3 | -0.5097 | -2.32 |

## Stage B: ticket joint hit probability

Folds: [{"fold": 0, "train_tickets": 82, "test_tickets": 42, "test_start": "2026-11-15", "test_end": "2026-11-25", "test_wins": 2}, {"fold": 1, "train_tickets": 124, "test_tickets": 45, "test_start": "2026-11-26", "test_end": "2026-12-01", "test_wins": 1}, {"fold": 2, "train_tickets": 169, "test_tickets": 77, "test_start": "2026-12-02", "test_end": "2026-12-10", "test_wins": 0}, {"fold": 3, "train_tickets": 246, "test_tickets": 62, "test_start": "2026-12-11", "test_end": "2026-12-18", "test_wins": 1}, {"fold": 4, "train_tickets": 307, "test_tickets": 103, "test_start": "2026-12-21", "test_end": "2026-12-26", "test_wins": 0}]

| slice | tickets | wins | realized | Brier prod_ask | Brier prod_cal | Brier prod_sharp_adj | Brier prod_leg_model | Brier xgb_joint | Brier cat_joint | Brier torch_joint | LL prod_ask | LL prod_cal | LL prod_sharp_adj | LL prod_leg_model | LL xgb_joint | LL cat_joint | LL torch_joint |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| wf_oos_all | 329 | 4 | 0.0122 | 0.01646 | 0.02458 | 0.01581 | 0.01871 | 0.01184 | 0.01670 | 0.01205 | 0.05921 | 0.09726 | 0.05515 | 0.06654 | 0.04618 | 0.05709 | 0.04801 |
| wf_oos_ex_ncaab | 223 | 3 | 0.0135 | 0.01680 | 0.02731 | 0.01438 | 0.01752 | 0.01237 | 0.01812 | 0.01292 | 0.06316 | 0.11665 | 0.05301 | 0.06406 | 0.04955 | 0.05988 | 0.05250 |
| forward | 103 | 0 | 0.0000 | 0.01012 | 0.01923 | 0.00516 | 0.00910 | 0.00355 | 0.00076 | 0.00499 | 0.05454 | 0.07687 | 0.03471 | 0.04720 | 0.03169 | 0.00921 | 0.03829 |
| ncaab_shadow_only | 106 | 1 | 0.0094 | 0.01574 | 0.01886 | 0.01882 | 0.02120 | 0.01073 | 0.01373 | 0.01024 | 0.05091 | 0.05645 | 0.05965 | 0.07176 | 0.03910 | 0.05120 | 0.03856 |
| sharp_covered_tickets | 185 | 1 | 0.0054 | 0.00859 | 0.01481 | 0.00745 | 0.01059 | 0.00588 | 0.00567 | 0.00645 | 0.04464 | 0.05991 | 0.03741 | 0.05032 | 0.03286 | 0.02716 | 0.03645 |

## Stage C: CUDA Monte Carlo on real constructed tickets

Constructed tickets: 253383; rules: 942; CUDA MC trials: 6081192 (target 6000000); dummy top-up: 0. Status: {"PROMOTE": 0, "SHADOW": 248, "REJECT": 694}.

| rule | legs | max/game | sports | filter | tickets | wins | realized hit | prod ask | MC p(model) | ROI after fee | fwd n | fwd W/L | fwd ROI | fwd t | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 705 | 8 | 3 | NFL | sharp_edge_ge_0 | 12 | 12 | 1.0000 | 0.1663 | 0.1354 | 4.8289 | 12 | 12/0 | 4.8289 | - | SHADOW |
| 706 | 8 | 3 | NFL | sharp_veto_overpriced | 72 | 26 | 0.3611 | 0.2312 | 0.2101 | 0.2227 | 12 | 12/0 | 3.2754 | - | SHADOW |
| 545 | 6 | 2 | NFL | sharp_edge_ge_0 | 12 | 12 | 1.0000 | 0.2633 | 0.2292 | 2.6783 | 12 | 12/0 | 2.6783 | - | SHADOW |
| 585 | 6 | 3 | NFL | sharp_edge_ge_0 | 12 | 12 | 1.0000 | 0.2642 | 0.2500 | 2.6535 | 12 | 12/0 | 2.6535 | 38.32 | SHADOW |
| 465 | 5 | 3 | NFL | sharp_edge_ge_0 | 12 | 12 | 1.0000 | 0.3013 | 0.2500 | 2.2756 | 12 | 12/0 | 2.2756 | 41.65 | SHADOW |
| 586 | 6 | 3 | NFL | sharp_veto_overpriced | 72 | 30 | 0.4167 | 0.3010 | 0.2500 | 0.3948 | 12 | 12/0 | 2.2135 | 321.24 | SHADOW |
| 546 | 6 | 2 | NFL | sharp_veto_overpriced | 72 | 30 | 0.4167 | 0.3028 | 0.2726 | 0.2183 | 12 | 12/0 | 2.0699 | - | SHADOW |
| 425 | 5 | 2 | NFL | sharp_edge_ge_0 | 12 | 12 | 1.0000 | 0.3236 | 0.2500 | 2.0176 | 12 | 12/0 | 2.0176 | - | SHADOW |
| 924 | 12 | 3 | ex_ncaab | sharp_or_model_veto | 420 | 84 | 0.2000 | 0.1948 | 0.2095 | 0.0009 | 48 | 25/23 | 1.6575 | 2.35 | SHADOW |
| 882 | 12 | 2 | ex_ncaab | sharp_veto_overpriced | 432 | 77 | 0.1782 | 0.1281 | 0.1311 | 0.2162 | 48 | 18/30 | 1.6379 | 1.06 | SHADOW |
| 345 | 4 | 3 | NFL | sharp_edge_ge_0 | 13 | 13 | 1.0000 | 0.3579 | 0.3750 | 1.8876 | 12 | 12/0 | 1.6301 | 11.22 | SHADOW |
| 305 | 4 | 2 | NFL | sharp_edge_ge_0 | 13 | 13 | 1.0000 | 0.3583 | 0.3558 | 1.8647 | 12 | 12/0 | 1.6053 | 45.56 | SHADOW |
| 466 | 5 | 3 | NFL | sharp_veto_overpriced | 72 | 36 | 0.5000 | 0.3651 | 0.3299 | 0.4157 | 12 | 12/0 | 1.5941 | 20.27 | SHADOW |
| 922 | 12 | 3 | ex_ncaab | sharp_veto_overpriced | 456 | 76 | 0.1667 | 0.1330 | 0.1453 | 0.0881 | 48 | 20/28 | 1.5177 | 1.52 | SHADOW |
| 426 | 5 | 2 | NFL | sharp_veto_overpriced | 72 | 37 | 0.5139 | 0.3872 | 0.3524 | 0.2549 | 12 | 12/0 | 1.4403 | - | SHADOW |
| 591 | 6 | 3 | NFL | protected_sharp_veto | 60 | 35 | 0.5833 | 0.5362 | 0.4896 | 0.1005 | 12 | 12/0 | 1.4222 | 8.97 | SHADOW |
| 884 | 12 | 2 | ex_ncaab | sharp_or_model_veto | 396 | 92 | 0.2323 | 0.1956 | 0.2206 | 0.1538 | 48 | 23/25 | 1.3378 | 1.33 | SHADOW |
| 428 | 5 | 2 | NFL | sharp_or_model_veto | 61 | 33 | 0.5410 | 0.4959 | 0.5328 | 0.0580 | 12 | 12/0 | 1.2290 | - | SHADOW |
| 468 | 5 | 3 | NFL | sharp_or_model_veto | 61 | 35 | 0.5738 | 0.5096 | 0.5246 | 0.0468 | 12 | 12/0 | 1.1227 | 50.77 | SHADOW |
| 927 | 12 | 3 | ex_ncaab | protected_sharp_veto | 396 | 127 | 0.3207 | 0.2847 | 0.2907 | 0.0992 | 48 | 25/23 | 1.1199 | 1.53 | SHADOW |
| 471 | 5 | 3 | NFL | protected_sharp_veto | 60 | 44 | 0.7333 | 0.5966 | 0.5521 | 0.2350 | 12 | 12/0 | 1.1085 | 13.16 | SHADOW |
| 431 | 5 | 2 | NFL | protected_sharp_veto | 60 | 36 | 0.6000 | 0.5856 | 0.5583 | 0.0211 | 12 | 12/0 | 1.1042 | - | SHADOW |
| 145 | 3 | 1 | NFL | sharp_edge_ge_0 | 14 | 14 | 1.0000 | 0.4503 | 0.3571 | 1.2268 | 12 | 12/0 | 1.0404 | - | SHADOW |
| 847 | 12 | 1 | ex_ncaab | protected_sharp_veto | 216 | 84 | 0.3889 | 0.2818 | 0.2627 | 0.2846 | 36 | 20/16 | 1.0371 | 1.71 | SHADOW |
| 346 | 4 | 3 | NFL | sharp_veto_overpriced | 74 | 34 | 0.4595 | 0.4422 | 0.4679 | 0.0196 | 14 | 13/1 | 1.0035 | 4.22 | SHADOW |
| 801 | 10 | 3 | ex_ncaab | sharp_edge_ge_0 | 71 | 24 | 0.3380 | 0.1652 | 0.2588 | 2.0524 | 36 | 8/28 | 0.9845 | 0.55 | SHADOW |
| 185 | 3 | 2 | NFL | sharp_edge_ge_0 | 16 | 16 | 1.0000 | 0.4406 | 0.4375 | 1.4297 | 12 | 12/0 | 0.9619 | 43.69 | SHADOW |
| 804 | 10 | 3 | ex_ncaab | sharp_or_model_veto | 420 | 127 | 0.3024 | 0.2536 | 0.2726 | 0.1157 | 48 | 28/20 | 0.9519 | 3.09 | SHADOW |
| 602 | 8 | 1 | ex_ncaab | sharp_veto_overpriced | 408 | 117 | 0.2868 | 0.2419 | 0.2396 | 0.1486 | 48 | 28/20 | 0.9478 | 1.64 | SHADOW |
| 767 | 10 | 2 | ex_ncaab | protected_sharp_veto | 384 | 149 | 0.3880 | 0.3518 | 0.3532 | 0.0636 | 48 | 28/20 | 0.9053 | 1.73 | SHADOW |
| 642 | 8 | 2 | ex_ncaab | sharp_veto_overpriced | 456 | 125 | 0.2741 | 0.2512 | 0.2678 | 0.0044 | 48 | 27/21 | 0.8483 | 1.17 | SHADOW |
| 921 | 12 | 3 | ex_ncaab | sharp_edge_ge_0 | 60 | 9 | 0.1500 | 0.1044 | 0.1729 | 2.5235 | 36 | 6/30 | 0.8425 | 0.62 | SHADOW |
| 807 | 10 | 3 | ex_ncaab | protected_sharp_veto | 396 | 152 | 0.3838 | 0.3516 | 0.3715 | 0.0576 | 48 | 30/18 | 0.8383 | 1.68 | SHADOW |
| 311 | 4 | 2 | NFL | protected_sharp_veto | 61 | 43 | 0.7049 | 0.6554 | 0.6148 | 0.0651 | 12 | 12/0 | 0.7884 | 51.65 | SHADOW |
| 641 | 8 | 2 | ex_ncaab | sharp_edge_ge_0 | 82 | 37 | 0.4512 | 0.2230 | 0.2561 | 1.0885 | 36 | 13/23 | 0.7841 | 0.71 | SHADOW |
| 351 | 4 | 3 | NFL | protected_sharp_veto | 62 | 48 | 0.7742 | 0.6627 | 0.6290 | 0.1624 | 13 | 13/0 | 0.7822 | 12.85 | SHADOW |
| 735 | 10 | 1 | NBA | protected_sharp_veto | 96 | 39 | 0.4062 | 0.3368 | 0.3229 | 0.1308 | 24 | 13/11 | 0.7722 | 1.85 | SHADOW |
| 348 | 4 | 3 | NFL | sharp_or_model_veto | 65 | 42 | 0.6462 | 0.6108 | 0.5885 | 0.0346 | 12 | 12/0 | 0.7389 | 13.78 | SHADOW |
| 662 | 8 | 2 | NHL | protected_only | 156 | 76 | 0.4872 | 0.4080 | 0.4343 | 0.1324 | 24 | 20/4 | 0.7266 | 1.79 | SHADOW |
| 889 | 12 | 2 | NBA | sharp_edge_ge_0 | 24 | 7 | 0.2917 | 0.1411 | 0.3906 | 0.7150 | 24 | 7/17 | 0.7150 | 0.42 | SHADOW |

Gate: {"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_clustered_t_min": 2.0, "forward_clustered_t_min": 3.0, "bonferroni_p_max": 0.05, "bh_q_max": 0.05, "positive_ev_after_fee": true, "real_market_asks_only": true, "ncaab_never_promote": true}

## Bonus audit: nhl_player_breakout asks

SYNTHETIC/DERIVED: fs_nhl_dataset has no ask/price/odds column. Batch 03 built nhl_player_breakout rows with price_source='nhl_dataset_baserate' and set the baseline 'ask' to a prior-only Poisson right-tail probability (rate per 60 x prior TOI). These are NOT real tradable Kalshi (or sportsbook) asks; any ROI computed on them is not realizable.

Rows: [{"market": "nhl_points_2plus", "n": 155330, "poisson_prior_mean": 0.08397706319548777, "hit_rate": 0.0899311144015966}, {"market": "nhl_sog_4plus", "n": 155330, "poisson_prior_mean": 0.1121812941005564, "hit_rate": 0.1082018927444795}]

## Notes

- LightGBM not imported. GPU models: XGBoost device=cuda, CatBoost task_type=GPU (binary; predict_proba shape checked == (n,2)), PyTorch residual nets with market-logit offset/base_margin.
- Sportsbook source: pre-extracted pregame subset of data/odds_api_historical/event_odds (snapshot_ts <= commence_time; commence < 2026-12-27 00:00 PT). Books present: betmgm, betonlineag, betrivers, bovada, circasports, draftkings, fanatics, fanduel, lowvig, mybookieag, williamhill_us. Pinnacle is NOT present in this dataset, so p_pinnacle_novig is null; 'sharp' subset = betonlineag/lowvig/circasports when quoted, otherwise the consensus median.
- Sportsbook coverage: alternate spreads/totals for NBA/NFL/NHL span 2024-2026; player props exist only for games from ~2026-12-15/16 onward; NCAAB close_alts covers Nov-Dec 2024 plus Dec 15-24 2026; no MLB odds at all. Unmatched legs keep sharp features missing (never imputed as odds); models use ask fallbacks plus a sharp_matched flag.
- Devig: multiplicative and power devig on two-way quotes (both sides at the same line). One-sided alternate ladders (Over-only) and anytime-TD are adjusted by the median two-way overround of the same sport/market family and flagged in 'devig'.
- Kalshi player 'k+' maps to sportsbook Over (k-0.5); spread 'wins by over n-0.5' maps to team handicap -(n-0.5); totals ticker number n maps to Over n-0.5; moneyline uses alternate spread -0.5 where quoted (not available for NHL). NO sides take the opposite book side.
- Player identity: Kalshi selection encodes team code + first initial + last name + jersey; matched to sportsbook player names on the same sport and US/Eastern game date; ambiguous matches are left unmatched.
- Pregame only: closing snapshots are ~5 minutes before commence; open snapshots (where present) give the open-to-close move feature.
- Stage A/B walk-forward is strictly chronological by event/slate date; Stage A test legs whose game appears in training are dropped; Stage B training tickets are purged unless their last leg date precedes the test block.
- Stage C: every MC trial is a simulation of a REAL constructed ticket (real Kalshi legs and asks); independent leg draws under three probability sets (OOS leg model, ask, sharp-adjusted). No dummy top-up. Pricing P=prod(leg asks), fee=0.07*P*(1-P), pnl=1/(P+fee)-1 if all hit else -1. Counterfactual tickets replayed on realized outcomes.
- Stage C clustered t clusters by slate date and by n_games; min of the two. Promotion uses the hardened gate; NCAAB never promotes.
- Forward segment = date >= 2026-12-20 and < 2026-12-27.
- NCAAB is excluded from main Stage A evaluation and reported separately as shadow-only.
