# Batch 09 (batch09_v1): Sharp Sportsbook vs Kalshi Price Discrepancy, Vig-Free Consensus & Joint Parlay Edge

Generated 2026-12-27 08:43:59 PT. Script SHA-256 `7ea9cf8ec98daf43f68a9277cee30906d14ed66747df0f1a0ca381ac67a568b4`. Research/paper only. Smoke=True.
Runtime 211.3 s. GPU: NVIDIA RTX 2000 Ada Generation device=cuda.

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
| combo_legs | MLB | KXMLBGAME | 9 | 0 | 0 | 0 | 0.0000 | college_code_unmapped |
| combo_legs | NBA | KXNBA1H | 20 | 0 | 0 | 0 | 0.0000 | period_market_not_in_books |
| combo_legs | NBA | KXNBA1HSPREAD | 10 | 7 | 10 | 10 | 1.0000 | nan |
| combo_legs | NBA | KXNBA1HTOTAL | 14 | 11 | 0 | 0 | 0.0000 | line_not_quoted |
| combo_legs | NBA | KXNBA1QSPREAD | 3 | 3 | 3 | 3 | 1.0000 | nan |
| combo_legs | NBA | KXNBA1QTOTAL | 3 | 3 | 0 | 0 | 0.0000 | line_not_quoted |
| combo_legs | NBA | KXNBA2DPROT | 10 | 10 | 0 | 0 | 0.0000 | player_market_not_in_books |
| combo_legs | NBA | KXNBA3PT | 1447 | 1326 | 648 | 27 | 0.4478 | match_error:TypeError |
| combo_legs | NBA | KXNBA3PTPROT | 349 | 349 | 324 | 4 | 0.9284 | match_error:TypeError |
| combo_legs | NBA | KXNBAAST | 1181 | 1121 | 431 | 33 | 0.3649 | match_error:TypeError |
| combo_legs | NBA | KXNBAASTPROT | 378 | 369 | 315 | 3 | 0.8333 | line_not_quoted |
| combo_legs | NBA | KXNBABLK | 16 | 16 | 0 | 0 | 0.0000 | player_market_not_in_books |
| combo_legs | NBA | KXNBABLKPROT | 3 | 3 | 0 | 0 | 0.0000 | player_market_not_in_books |
| combo_legs | NBA | KXNBAGAME | 138 | 51 | 101 | 0 | 0.7319 | moneyline_proxy_spread_-0.5_not_quoted |
| combo_legs | NBA | KXNBAPRA | 220 | 138 | 0 | 0 | 0.0000 | player_market_not_in_books |
| combo_legs | NBA | KXNBAPRAPROT | 172 | 73 | 0 | 0 | 0.0000 | player_market_not_in_books |
| combo_legs | NBA | KXNBAPTS | 1548 | 1327 | 693 | 45 | 0.4477 | match_error:TypeError |
| combo_legs | NBA | KXNBAPTSPROT | 381 | 355 | 345 | 11 | 0.9055 | match_error:TypeError |
| combo_legs | NBA | KXNBAREB | 2138 | 2075 | 903 | 40 | 0.4224 | match_error:TypeError |
| combo_legs | NBA | KXNBAREBPROT | 829 | 817 | 718 | 16 | 0.8661 | line_not_quoted |
| combo_legs | NBA | KXNBASPREAD | 335 | 299 | 330 | 330 | 0.9851 | no_book_event_on_date |
| combo_legs | NBA | KXNBASTL | 89 | 77 | 0 | 0 | 0.0000 | player_market_not_in_books |
| combo_legs | NBA | KXNBASTOCK | 9 | 8 | 0 | 0 | 0.0000 | player_market_not_in_books |
| combo_legs | NBA | KXNBATEAMTOTAL | 337 | 322 | 0 | 0 | 0.0000 | team_total_not_in_books |
| combo_legs | NBA | KXNBATOTAL | 327 | 313 | 0 | 0 | 0.0000 | line_not_quoted |
| combo_legs | NCAAB | KXNCAAMB1H | 8 | 7 | 0 | 0 | 0.0000 | period_market_not_in_books |
| combo_legs | NCAAB | KXNCAAMB1HTOTAL | 1 | 0 | 0 | 0 | 0.0000 | college_code_unmapped |
| combo_legs | NCAAB | KXNCAAMBGAME | 160 | 133 | 7 | 0 | 0.0438 | no_book_events_on_date |
| combo_legs | NCAAB | KXNCAAMBSPREAD | 466 | 464 | 54 | 54 | 0.1159 | no_book_events_on_date |
| combo_legs | NCAAB | KXNCAAMBTOTAL | 687 | 677 | 0 | 0 | 0.0000 | college_code_unmapped |
| combo_legs | NCAAF | KXNCAAF1H | 1 | 0 | 0 | 0 | 0.0000 | period_market_not_in_books |
| combo_legs | NCAAF | KXNCAAF1HTOTAL | 3 | 3 | 0 | 0 | 0.0000 | college_code_unmapped |
| combo_legs | NCAAF | KXNCAAF1QSPREAD | 1 | 0 | 0 | 0 | 0.0000 | no_book_events_on_date |
| combo_legs | NCAAF | KXNCAAFGAME | 352 | 0 | 0 | 0 | 0.0000 | no_book_events_on_date |
| combo_legs | NCAAF | KXNCAAFSPREAD | 126 | 19 | 0 | 0 | 0.0000 | no_book_events_on_date |
| combo_legs | NCAAF | KXNCAAFTEAMTOTAL | 21 | 21 | 0 | 0 | 0.0000 | team_total_not_in_books |
| combo_legs | NCAAF | KXNCAAFTOTAL | 13 | 13 | 0 | 0 | 0.0000 | college_code_unmapped |
| combo_legs | NFL | KXNFLGAME | 159 | 15 | 155 | 0 | 0.9748 | moneyline_proxy_spread_-0.5_not_quoted |
| combo_legs | NFL | KXNFLPASSCOMP | 5 | 4 | 0 | 0 | 0.0000 | player_market_not_in_books |
| combo_legs | NFL | KXNFLPASSINT | 2 | 0 | 0 | 0 | 0.0000 | player_market_not_in_books |
| combo_legs | NFL | KXNFLPASSTDS | 3 | 0 | 0 | 0 | 0.0000 | match_error:TypeError |
| combo_legs | NFL | KXNFLPASSTDSPROT | 12 | 8 | 3 | 3 | 0.2500 | line_not_quoted |
| combo_legs | NFL | KXNFLPASSYDS | 124 | 91 | 26 | 0 | 0.2097 | match_error:TypeError |
| combo_legs | NFL | KXNFLPASSYDSPROT | 51 | 41 | 51 | 0 | 1.0000 | nan |
| combo_legs | NFL | KXNFLREC | 112 | 93 | 80 | 0 | 0.7143 | match_error:TypeError |
| combo_legs | NFL | KXNFLRECPROT | 85 | 75 | 80 | 0 | 0.9412 | match_error:TypeError |
| combo_legs | NFL | KXNFLRECYDS | 721 | 611 | 167 | 1 | 0.2316 | match_error:TypeError |
| combo_legs | NFL | KXNFLRECYDSPROT | 108 | 79 | 95 | 3 | 0.8796 | match_error:TypeError |
| combo_legs | NFL | KXNFLRRYDS | 6 | 0 | 0 | 0 | 0.0000 | player_market_not_in_books |
| combo_legs | NFL | KXNFLRSHYDS | 258 | 202 | 42 | 0 | 0.1628 | match_error:TypeError |
| combo_legs | NFL | KXNFLRSHYDSPROT | 33 | 20 | 33 | 0 | 1.0000 | nan |
| combo_legs | NFL | KXNFLSPREAD | 196 | 44 | 196 | 196 | 1.0000 | nan |
| combo_legs | NFL | KXNFLTD | 404 | 278 | 84 | 0 | 0.2079 | match_error:TypeError |
| combo_legs | NFL | KXNFLTDPROT | 2 | 0 | 2 | 0 | 1.0000 | nan |
| combo_legs | NFL | KXNFLTEAMTOTAL | 60 | 58 | 0 | 0 | 0.0000 | team_total_not_in_books |
| combo_legs | NFL | KXNFLTOTAL | 29 | 27 | 0 | 0 | 0.0000 | line_not_quoted |
| combo_legs | NHL | KXNHLAST | 266 | 235 | 31 | 31 | 0.1165 | match_error:TypeError |
| combo_legs | NHL | KXNHLGAME | 89 | 36 | 0 | 0 | 0.0000 | moneyline_proxy_spread_-0.5_not_quoted |
| combo_legs | NHL | KXNHLGOAL | 1030 | 663 | 35 | 35 | 0.0340 | match_error:TypeError |
| combo_legs | NHL | KXNHLPTS | 1837 | 1747 | 62 | 62 | 0.0338 | match_error:TypeError |
| combo_legs | NHL | KXNHLSPREAD | 210 | 139 | 205 | 205 | 0.9762 | line_not_quoted |
| combo_legs | NHL | KXNHLTOTAL | 234 | 215 | 0 | 0 | 0.0000 | line_not_quoted |
| fs_forward_ticker_legs | NHL | KXNHLAST | 38 | 38 | 0 | 0 | 0.0000 | match_error:TypeError |
| fs_forward_ticker_legs | NHL | KXNHLGOAL | 102 | 102 | 0 | 0 | 0.0000 | match_error:TypeError |
| fs_forward_ticker_legs | NHL | KXNHLPTS | 718 | 718 | 0 | 0 | 0.0000 | match_error:TypeError |

Match reasons overall: {"match_error:TypeError": 7551, "ok": 6229, "line_not_quoted": 1200, "college_code_unmapped": 864, "no_book_events_on_date": 824, "player_market_not_in_books": 532, "team_total_not_in_books": 418, "moneyline_proxy_spread_-0.5_not_quoted": 132, "period_market_not_in_books": 29, "no_book_event_on_date": 25, "college_event_not_found": 23, "selected_team_unresolved": 9, "college_event_ambiguous": 5}

Devig methods among matched: {"alternate_ladder_one_sided": 4768, "two_way": 1112, "two_way|ml_via_alt_spread_-0.5": 263, "one_sided_overround_adjusted": 86}

## Stage A: single-leg models (walk-forward OOS)

Folds: [{"fold": 0, "train_legs": 1170, "test_legs": 3001, "test_start": "2026-11-15", "test_end": "2026-12-08", "train_matched": 85, "test_matched": 86, "recal_intercept": 0.013875000000000002, "sharp_blend_weight": 0.0}, {"fold": 1, "train_legs": 4171, "test_legs": 3695, "test_start": "2026-12-09", "test_end": "2026-12-26", "train_matched": 171, "test_matched": 2217, "recal_intercept": 0.010187500000000002, "sharp_blend_weight": 0.09279309439709628}]

| slice | n | hit | mean ask | Brier ask | Brier ask_recal | Brier sharp_blend | Brier xgb_cuda | Brier cat_gpu | Brier torch_resid | EV after fee |
|---|---|---|---|---|---|---|---|---|---|---|
| main_ex_ncaab_all_oos | 6044 | 0.8580 | 0.8610 | 0.11480 | 0.11480 | 0.11478 | 0.11814 | 0.11695 | 0.11939 | -0.0107 |
| main_ex_ncaab_sharp_matched | 2256 | 0.8586 | 0.8737 | 0.11750 | 0.11752 | 0.11746 | 0.11961 | 0.11968 | 0.12980 | -0.0224 |
| main_ex_ncaab_unmatched | 3788 | 0.8577 | 0.8533 | 0.11319 | 0.11318 | 0.11318 | 0.11726 | 0.11532 | 0.11320 | -0.0038 |
| main_high_prob_80_95 | 4729 | 0.8797 | 0.8841 | 0.10363 | 0.10365 | 0.10359 | 0.10515 | 0.10465 | 0.10687 | -0.0115 |
| main_protected_series_80_95 | 560 | 0.8286 | 0.8844 | 0.14319 | 0.14331 | 0.14285 | 0.13987 | 0.14348 | 0.14527 | -0.0628 |
| main_high_prob_80_95_sharp_matched | 1832 | 0.8630 | 0.8859 | 0.11622 | 0.11627 | 0.11614 | 0.11792 | 0.11763 | 0.12448 | -0.0298 |
| main_forward | 2051 | 0.8640 | 0.8834 | 0.11238 | 0.11243 | 0.11234 | 0.11395 | 0.11430 | 0.12142 | -0.0263 |
| ncaab_shadow_only | 652 | 0.8267 | 0.8551 | 0.13546 | 0.13556 | 0.13558 | 0.14077 | 0.13780 | 0.13541 | -0.0365 |

Matched-only sharp vs ask:

- main_ex_ncaab_all_oos: matched n=2256, mean p_sharp=0.8129, mean ask=0.8737, hit=0.8586, Brier sharp=0.12619 vs ask=0.11750, logloss sharp=0.41248 vs ask=0.38933
- main_ex_ncaab_sharp_matched: matched n=2256, mean p_sharp=0.8129, mean ask=0.8737, hit=0.8586, Brier sharp=0.12619 vs ask=0.11750, logloss sharp=0.41248 vs ask=0.38933
- main_high_prob_80_95: matched n=1832, mean p_sharp=0.8233, mean ask=0.8859, hit=0.8630, Brier sharp=0.12427 vs ask=0.11622, logloss sharp=0.41210 vs ask=0.39192
- main_protected_series_80_95: matched n=494, mean p_sharp=0.8416, mean ask=0.8854, hit=0.8198, Brier sharp=0.14637 vs ask=0.14967, logloss sharp=0.46451 vs ask=0.48430
- main_high_prob_80_95_sharp_matched: matched n=1832, mean p_sharp=0.8233, mean ask=0.8859, hit=0.8630, Brier sharp=0.12427 vs ask=0.11622, logloss sharp=0.41210 vs ask=0.39192
- main_forward: matched n=1567, mean p_sharp=0.8208, mean ask=0.8832, hit=0.8519, Brier sharp=0.13015 vs ask=0.12135, logloss sharp=0.42158 vs ask=0.39835
- ncaab_shadow_only: matched n=47, mean p_sharp=0.7969, mean ask=0.8181, hit=0.7447, Brier sharp=0.19597 vs ask=0.18784, logloss sharp=0.57103 vs ask=0.55863

### High-probability bust filters

- {"protected_only": false, "keep_if_sharp_minus_kalshi_ge": -0.04, "n_base": 4729, "base_hit": 0.8796785789807571, "base_mean_ask": 0.8841086910551913, "n_kept": 3714, "kept_hit": 0.8842218632202478, "n_vetoed": 1015, "vetoed_hit": 0.8630541871921182, "vetoed_mean_ask": 0.8944187192118227, "kept_ev_after_fee": -0.004274371230479271, "base_ev_after_fee": -0.011483626030873339, "forward_kept_n": 993, "forward_kept_ev_after_fee": -0.014942163645518631}
- {"protected_only": false, "keep_if_sharp_minus_kalshi_ge": -0.02, "n_base": 4729, "base_hit": 0.8796785789807571, "base_mean_ask": 0.8841086910551913, "n_kept": 3212, "kept_hit": 0.887920298879203, "n_vetoed": 1517, "vetoed_hit": 0.8622280817402769, "vetoed_mean_ask": 0.8909986816084376, "kept_ev_after_fee": -0.00016062056351183246, "base_ev_after_fee": -0.011483626030873339, "forward_kept_n": 633, "forward_kept_ev_after_fee": 0.0005923538704581341}
- {"protected_only": false, "keep_if_sharp_minus_kalshi_ge": 0.0, "n_base": 4729, "base_hit": 0.8796785789807571, "base_mean_ask": 0.8841086910551913, "n_kept": 3021, "kept_hit": 0.8871234690499834, "n_vetoed": 1708, "vetoed_hit": 0.8665105386416861, "vetoed_mean_ask": 0.8885333723653396, "kept_ev_after_fee": -0.0016704395067858348, "base_ev_after_fee": -0.011483626030873339, "forward_kept_n": 512, "forward_kept_ev_after_fee": -0.003627088867187503}
- {"protected_only": false, "keep_if_sharp_minus_kalshi_ge": 0.02, "n_base": 4729, "base_hit": 0.8796785789807571, "base_mean_ask": 0.8841086910551913, "n_kept": 2946, "kept_hit": 0.8896809232858113, "n_vetoed": 1783, "vetoed_hit": 0.8631519910263601, "vetoed_mean_ask": 0.8869545709478408, "kept_ev_after_fee": 0.0001479492532247082, "base_ev_after_fee": -0.011483626030873339, "forward_kept_n": 466, "forward_kept_ev_after_fee": 0.007636100321888405}
- {"protected_only": true, "keep_if_sharp_minus_kalshi_ge": -0.04, "n_base": 560, "base_hit": 0.8285714285714286, "base_mean_ask": 0.8843928571428571, "n_kept": 307, "kept_hit": 0.8599348534201955, "n_vetoed": 253, "vetoed_hit": 0.7905138339920948, "vetoed_mean_ask": 0.9027470355731224, "kept_ev_after_fee": -0.01717943566775244, "base_ev_after_fee": -0.06284923482142857, "forward_kept_n": 305, "forward_kept_ev_after_fee": -0.01784507131147541}
- {"protected_only": true, "keep_if_sharp_minus_kalshi_ge": -0.02, "n_base": 560, "base_hit": 0.8285714285714286, "base_mean_ask": 0.8843928571428571, "n_kept": 115, "kept_hit": 0.9043478260869565, "n_vetoed": 445, "vetoed_hit": 0.8089887640449438, "vetoed_mean_ask": 0.8899213483146067, "kept_ev_after_fee": 0.033182554347826076, "base_ev_after_fee": -0.06284923482142857, "forward_kept_n": 113, "forward_kept_ev_after_fee": 0.03227728982300885}
- {"protected_only": true, "keep_if_sharp_minus_kalshi_ge": 0.0, "n_base": 560, "base_hit": 0.8285714285714286, "base_mean_ask": 0.8843928571428571, "n_kept": 78, "kept_hit": 0.8974358974358975, "n_vetoed": 482, "vetoed_hit": 0.8174273858921162, "vetoed_mean_ask": 0.8867323651452281, "kept_ev_after_fee": 0.019703548076923077, "base_ev_after_fee": -0.06284923482142857, "forward_kept_n": 76, "forward_kept_ev_after_fee": 0.018002851973684217}
- {"protected_only": true, "keep_if_sharp_minus_kalshi_ge": 0.02, "n_base": 560, "base_hit": 0.8285714285714286, "base_mean_ask": 0.8843928571428571, "n_kept": 72, "kept_hit": 0.9027777777777778, "n_vetoed": 488, "vetoed_hit": 0.8176229508196722, "vetoed_mean_ask": 0.8861577868852459, "kept_ev_after_fee": 0.022679038194444445, "base_ev_after_fee": -0.06284923482142857, "forward_kept_n": 70, "forward_kept_ev_after_fee": 0.020917582142857133}
- {"model_veto": "xgb_cuda", "veto_bottom_frac": 0.1, "n_base": 4729, "base_hit": 0.8796785789807571, "n_kept": 4255, "kept_hit": 0.8893066980023502, "kept_ev_after_fee": -0.007676896004700355, "base_ev_after_fee": -0.011483626030873339}
- {"model_veto": "xgb_cuda", "veto_bottom_frac": 0.2, "n_base": 4729, "base_hit": 0.8796785789807571, "n_kept": 3762, "kept_hit": 0.8981924508240298, "kept_ev_after_fee": -0.004512750996810215, "base_ev_after_fee": -0.011483626030873339}
- {"model_veto": "cat_gpu", "veto_bottom_frac": 0.1, "n_base": 4729, "base_hit": 0.8796785789807571, "n_kept": 4256, "kept_hit": 0.8898026315789473, "kept_ev_after_fee": -0.0059485296640037644, "base_ev_after_fee": -0.011483626030873339}
- {"model_veto": "cat_gpu", "veto_bottom_frac": 0.2, "n_base": 4729, "base_hit": 0.8796785789807571, "n_kept": 3783, "kept_hit": 0.8987575997885277, "kept_ev_after_fee": -0.0013863815754692106, "base_ev_after_fee": -0.011483626030873339}
- {"model_veto": "torch_resid", "veto_bottom_frac": 0.1, "n_base": 4729, "base_hit": 0.8796785789807571, "n_kept": 4256, "kept_hit": 0.8888627819548872, "kept_ev_after_fee": -0.009466362605733086, "base_ev_after_fee": -0.011483626030873339}
- {"model_veto": "torch_resid", "veto_bottom_frac": 0.2, "n_base": 4729, "base_hit": 0.8796785789807571, "n_kept": 3783, "kept_hit": 0.8963785355537933, "kept_ev_after_fee": -0.008030979711868894, "base_ev_after_fee": -0.011483626030873339}

### Positive-EV leg selection (realized, after Kalshi fee)

| selection | n | hit | mean ask | EV after fee | clustered t | fwd n | fwd EV | fwd t |
|---|---|---|---|---|---|---|---|---|
| all_legs | 6044 | 0.8580 | 0.8610 | -0.0107 | -2.02 | 2051 | -0.0263 | -4.08 |
| sharp_edge_gt_0 | 117 | 0.8291 | 0.8056 | 0.0131 | 0.24 | 67 | -0.0532 | -0.84 |
| sharp_edge_gt_0.02 | 39 | 0.8205 | 0.7862 | 0.0233 | 0.34 | 22 | -0.0949 | -1.12 |
| sharp_edge_lt_-0.02 | 1806 | 0.8638 | 0.8890 | -0.0319 | -5.66 | 1313 | -0.0405 | -9.89 |
| xgb_cuda_ev_gt_0 | 2235 | 0.8389 | 0.8477 | -0.0171 | -1.90 | 430 | -0.0293 | -1.18 |
| xgb_cuda_ev_gt_0.02 | 1132 | 0.7862 | 0.8029 | -0.0270 | -1.84 | 218 | -0.0400 | -0.94 |
| cat_gpu_ev_gt_0 | 2550 | 0.8467 | 0.8508 | -0.0123 | -1.65 | 493 | -0.0142 | -0.68 |
| cat_gpu_ev_gt_0.02 | 740 | 0.7514 | 0.7593 | -0.0198 | -1.09 | 190 | -0.0312 | -0.82 |
| torch_resid_ev_gt_0 | 2193 | 0.8650 | 0.8714 | -0.0139 | -2.72 | 1049 | -0.0259 | -5.78 |
| torch_resid_ev_gt_0.02 | 1112 | 0.8462 | 0.8581 | -0.0200 | -2.98 | 688 | -0.0302 | -6.14 |
| sharp_blend_ev_gt_0 | 9 | 0.7778 | 0.8444 | -0.0757 | -0.64 | 6 | -0.1779 | -1.15 |
| sharp_blend_ev_gt_0.02 | 0 | - | - | - | - | - | - | - |

## Stage B: ticket joint hit probability

Folds: [{"fold": 0, "train_tickets": 82, "test_tickets": 134, "test_start": "2026-11-15", "test_end": "2026-12-03", "test_wins": 3}, {"fold": 1, "train_tickets": 216, "test_tickets": 195, "test_start": "2026-12-04", "test_end": "2026-12-26", "test_wins": 1}]

| slice | tickets | wins | realized | Brier prod_ask | Brier prod_cal | Brier prod_sharp_adj | Brier prod_leg_model | Brier xgb_joint | Brier cat_joint | Brier torch_joint | LL prod_ask | LL prod_cal | LL prod_sharp_adj | LL prod_leg_model | LL xgb_joint | LL cat_joint | LL torch_joint |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| wf_oos_all | 329 | 4 | 0.0122 | 0.01646 | 0.02458 | 0.01567 | 0.01623 | 0.01149 | 0.01554 | 0.01189 | 0.05921 | 0.09726 | 0.05455 | 0.05929 | 0.04561 | 0.05063 | 0.04774 |
| wf_oos_ex_ncaab | 223 | 3 | 0.0135 | 0.01680 | 0.02731 | 0.01438 | 0.01639 | 0.01227 | 0.01663 | 0.01283 | 0.06316 | 0.11665 | 0.05301 | 0.06243 | 0.04968 | 0.05481 | 0.05243 |
| forward | 103 | 0 | 0.0000 | 0.01012 | 0.01923 | 0.00516 | 0.00781 | 0.00402 | 0.00168 | 0.00521 | 0.05454 | 0.07687 | 0.03472 | 0.04570 | 0.03395 | 0.01674 | 0.03926 |
| ncaab_shadow_only | 106 | 1 | 0.0094 | 0.01574 | 0.01886 | 0.01839 | 0.01587 | 0.00986 | 0.01325 | 0.00990 | 0.05091 | 0.05645 | 0.05778 | 0.05267 | 0.03705 | 0.04183 | 0.03787 |
| sharp_covered_tickets | 185 | 1 | 0.0054 | 0.00859 | 0.01481 | 0.00720 | 0.00720 | 0.00598 | 0.00569 | 0.00651 | 0.04464 | 0.05991 | 0.03634 | 0.04070 | 0.03367 | 0.02551 | 0.03684 |

## Stage C: CUDA Monte Carlo on real constructed tickets

Constructed tickets: 6691; rules: 72; CUDA MC trials: 60219 (target 60000); dummy top-up: 0. Status: {"PROMOTE": 0, "SHADOW": 14, "REJECT": 58}.

| rule | legs | max/game | sports | filter | tickets | wins | realized hit | prod ask | MC p(model) | ROI after fee | fwd n | fwd W/L | fwd ROI | fwd t | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 70 | 6 | 2 | NHL | sharp_veto_overpriced | 66 | 27 | 0.4091 | 0.3239 | 0.3081 | 0.0192 | 6 | 6/0 | 0.8118 | 13.67 | SHADOW |
| 71 | 6 | 2 | NHL | model_veto_bust | 52 | 30 | 0.5769 | 0.3919 | 0.4423 | 0.3276 | 6 | 5/1 | 0.4534 | 1.61 | SHADOW |
| 42 | 4 | 1 | NHL | none | 66 | 37 | 0.5606 | 0.4643 | 0.4545 | 0.1354 | 6 | 6/0 | 0.4219 | 40.23 | SHADOW |
| 52 | 4 | 2 | NHL | sharp_veto_overpriced | 81 | 44 | 0.5432 | 0.4465 | 0.5144 | 0.1705 | 9 | 9/0 | 0.3598 | 5.86 | SHADOW |
| 55 | 6 | 1 | ex_ncaab | sharp_veto_overpriced | 108 | 36 | 0.3333 | 0.3320 | 0.3148 | 0.0162 | 12 | 6/6 | 0.3259 | 0.46 | SHADOW |
| 34 | 3 | 2 | NHL | sharp_veto_overpriced | 81 | 52 | 0.6420 | 0.5321 | 0.4979 | 0.1744 | 9 | 9/0 | 0.2812 | 5.41 | SHADOW |
| 58 | 6 | 1 | NBA | sharp_veto_overpriced | 66 | 27 | 0.4091 | 0.3852 | 0.3737 | 0.0580 | 9 | 6/3 | 0.2740 | 1.01 | SHADOW |
| 5 | 2 | 1 | NBA | model_veto_bust | 99 | 85 | 0.8586 | 0.7670 | 0.7845 | 0.0938 | 12 | 12/0 | 0.2592 | 7.08 | SHADOW |
| 57 | 6 | 1 | NBA | none | 66 | 31 | 0.4697 | 0.3708 | 0.3939 | 0.3038 | 9 | 5/4 | 0.2426 | 0.94 | SHADOW |
| 25 | 3 | 1 | NHL | sharp_veto_overpriced | 75 | 50 | 0.6667 | 0.5040 | 0.5689 | 0.3487 | 6 | 5/1 | 0.1452 | 0.86 | SHADOW |
| 0 | 2 | 1 | ex_ncaab | none | 125 | 90 | 0.7200 | 0.6891 | 0.6560 | 0.0672 | 18 | 13/5 | 0.1206 | 0.36 | SHADOW |
| 15 | 2 | 2 | NHL | none | 81 | 55 | 0.6790 | 0.6469 | 0.6337 | 0.0185 | 9 | 8/1 | 0.0872 | 0.56 | SHADOW |
| 16 | 2 | 2 | NHL | sharp_veto_overpriced | 81 | 54 | 0.6667 | 0.6488 | 0.7202 | 0.0560 | 9 | 8/1 | 0.0319 | 0.27 | SHADOW |
| 59 | 6 | 1 | NBA | model_veto_bust | 66 | 33 | 0.5000 | 0.4581 | 0.4343 | 0.0823 | 9 | 5/4 | 0.0275 | 0.10 | SHADOW |
| 44 | 4 | 1 | NHL | model_veto_bust | 56 | 30 | 0.5357 | 0.5349 | 0.5476 | -0.0507 | 6 | 6/0 | 0.4791 | 11.45 | REJECT |
| 69 | 6 | 2 | NHL | none | 66 | 22 | 0.3333 | 0.3249 | 0.3232 | -0.1017 | 6 | 5/1 | 0.4151 | 1.41 | REJECT |
| 64 | 6 | 2 | ex_ncaab | sharp_veto_overpriced | 120 | 39 | 0.3250 | 0.3524 | 0.3139 | -0.2772 | 15 | 11/4 | 0.3935 | 1.85 | REJECT |
| 24 | 3 | 1 | NHL | none | 75 | 38 | 0.5067 | 0.5116 | 0.5511 | -0.0936 | 6 | 6/0 | 0.3087 | 529.23 | REJECT |
| 31 | 3 | 2 | NBA | sharp_veto_overpriced | 102 | 59 | 0.5784 | 0.5891 | 0.6078 | -0.0795 | 12 | 10/2 | 0.2937 | 2.55 | REJECT |
| 26 | 3 | 1 | NHL | model_veto_bust | 58 | 33 | 0.5690 | 0.6285 | 0.6609 | -0.1534 | 6 | 6/0 | 0.2799 | 7.24 | REJECT |
| 17 | 2 | 2 | NHL | model_veto_bust | 69 | 51 | 0.7391 | 0.7325 | 0.7536 | -0.0203 | 9 | 9/0 | 0.1834 | 5.42 | REJECT |
| 56 | 6 | 1 | ex_ncaab | model_veto_bust | 101 | 43 | 0.4257 | 0.4377 | 0.4785 | -0.0521 | 14 | 7/7 | 0.1574 | 0.34 | REJECT |
| 46 | 4 | 2 | ex_ncaab | sharp_veto_overpriced | 121 | 55 | 0.4545 | 0.4850 | 0.4793 | -0.0801 | 16 | 11/5 | 0.1434 | 0.44 | REJECT |
| 4 | 2 | 1 | NBA | sharp_veto_overpriced | 102 | 70 | 0.6863 | 0.6967 | 0.6895 | -0.0653 | 12 | 10/2 | 0.1077 | 1.00 | REJECT |
| 12 | 2 | 2 | NBA | none | 108 | 72 | 0.6667 | 0.7040 | 0.6883 | -0.0936 | 15 | 13/2 | 0.1050 | 0.80 | REJECT |
| 53 | 4 | 2 | NHL | model_veto_bust | 63 | 32 | 0.5079 | 0.5502 | 0.6085 | -0.1246 | 9 | 7/2 | 0.1025 | 0.56 | REJECT |
| 6 | 2 | 1 | NHL | none | 81 | 48 | 0.5926 | 0.6565 | 0.6667 | -0.1798 | 9 | 8/1 | 0.0508 | 0.42 | REJECT |
| 7 | 2 | 1 | NHL | sharp_veto_overpriced | 81 | 52 | 0.6420 | 0.6274 | 0.6584 | -0.0242 | 9 | 8/1 | 0.0409 | 0.35 | REJECT |
| 8 | 2 | 1 | NHL | model_veto_bust | 66 | 49 | 0.7424 | 0.7417 | 0.7778 | -0.0258 | 9 | 8/1 | 0.0342 | 0.29 | REJECT |
| 67 | 6 | 2 | NBA | sharp_veto_overpriced | 93 | 30 | 0.3226 | 0.3750 | 0.4122 | -0.1603 | 12 | 5/7 | 0.0121 | 0.02 | REJECT |
| 18 | 3 | 1 | ex_ncaab | none | 123 | 65 | 0.5285 | 0.5766 | 0.6043 | -0.1672 | 18 | 12/6 | 0.0087 | 0.03 | REJECT |
| 32 | 3 | 2 | NBA | model_veto_bust | 99 | 67 | 0.6768 | 0.6821 | 0.6364 | -0.0485 | 12 | 9/3 | 0.0038 | 0.04 | REJECT |
| 28 | 3 | 2 | ex_ncaab | sharp_veto_overpriced | 123 | 70 | 0.5691 | 0.5745 | 0.6016 | -0.0542 | 18 | 12/6 | -0.0004 | -0.00 | REJECT |
| 50 | 4 | 2 | NBA | model_veto_bust | 99 | 66 | 0.6667 | 0.5939 | 0.5758 | 0.0907 | 12 | 8/4 | -0.0048 | -0.04 | REJECT |
| 14 | 2 | 2 | NBA | model_veto_bust | 105 | 90 | 0.8571 | 0.7762 | 0.8095 | 0.0902 | 15 | 12/3 | -0.0109 | -0.33 | REJECT |
| 33 | 3 | 2 | NHL | none | 81 | 38 | 0.4691 | 0.5334 | 0.5597 | -0.2018 | 9 | 7/2 | -0.0210 | -0.14 | REJECT |
| 43 | 4 | 1 | NHL | sharp_veto_overpriced | 66 | 33 | 0.5000 | 0.4657 | 0.4747 | 0.0473 | 6 | 4/2 | -0.0459 | -0.10 | REJECT |
| 30 | 3 | 2 | NBA | none | 102 | 65 | 0.6373 | 0.6009 | 0.6013 | -0.0159 | 12 | 8/4 | -0.0507 | -0.59 | REJECT |
| 11 | 2 | 2 | ex_ncaab | model_veto_bust | 126 | 93 | 0.7381 | 0.7487 | 0.7725 | -0.0456 | 21 | 15/6 | -0.0583 | -0.85 | REJECT |
| 2 | 2 | 1 | ex_ncaab | model_veto_bust | 122 | 93 | 0.7623 | 0.7508 | 0.7459 | -0.0001 | 18 | 11/7 | -0.0710 | -0.40 | REJECT |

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
