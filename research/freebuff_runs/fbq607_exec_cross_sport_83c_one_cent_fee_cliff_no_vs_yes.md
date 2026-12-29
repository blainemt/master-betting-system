# FBQ-607: Cross-Sport 0.80-0.82 (2c Fee) vs 0.83-0.95 (1c Fee) NO-vs-YES Realized ROI Cliff Audit

- **Verdict:** `NO EDGE` | EDGE=False | DEPLOYABLE_FIX=False | F3 coverage gate=True
- **Gates detail:** F1 B1 pass=False (1 hist pass tests), F2 B1 pass=True; strict both-baseline F1&F2 pass=False (historical Kalshi mid available=False); F3 Kalshi-mid score pass=False (0 tests); F3 taker ROI both-cluster 15d pass=False (0 cells); maker pass=False (0); |Delta_AS| reduction pass=False (n=0).
- **Multiplicity:** formal tests=444 (with p=444); BH<=0.05=135; Holm<=0.05=0; families with BH<=0.05=14.
- **F3 coverage:** quote_time_log unique legs=65,583, ET dates=24 (2026-12-03 00:00:00..2026-12-26 00:00:00); results.jsonl rows=30,802, settled dates=23; F3 combined panel rows=46,551 over 33 ET dates (quote_time_log NBA/NHL/NCAAB + derived NFL ladder weeks 8-13); ET slate dates, Nov 28-29 excluded; real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP excluded.
- **Guardrails:** zero translated_main_fair/synthetic fair==ask rows; historical real-vig panels only; maker sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (diagnostic only, shadow dates<15); read-only SQLite / derived only; no live/API/secrets/bets/git push.

## 1. Data, Fixed Split, and Audits
- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 Dec-2026 real Kalshi asks (plus derived NFL ladder Oct 29-Dec 7 2026). Zero gid overlap enforced in train/test; Nov 28-29 excluded.
- Real-vig audits (zero translated_main_fair): NBA={'sport': 'NBA', 'rows_consensus_main': 147886, 'fair_eq_ask_rate': 0.0, 'translated_main_fair_used': 0, 'lines_joined_both_sides': 73146, 'no_side_match_rate': 1.0, 'sides_rows': 145610, 'band80_95_rows': 33}; NFL={'sport': 'NFL', 'rows_source_book_2023_2025': 41038, 'fair_eq_ask_rate': 0.0, 'translated_main_fair_used': 0, 'lines': 40781, 'sides_rows': 78214, 'band80_95_rows': 1}; NHL={'sport': 'NHL', 'rows_player_points_3seasons': 5331, 'fair_eq_ask_rate': 0.0, 'translated_main_fair_used': 0, 'y_vs_actual_match': 1.0, 'lines': 5277, 'sides_rows': 10105, 'band80_95_rows': 93}; NCAAB={'sport': 'NCAAB', 'rows_book_game_contract': 68286, 'translated_main_fair_banned_rows': 0, 'fair_eq_ask_rate': 0.0, 'served_f_p_model_coverage': 1.0, 'f_p_market_equals_fair': 1.0, 'sides_rows': 66979, 'band80_95_rows': 2762}
- F3 DNP audit: {'nba': {'box_2026_files': 453, 'box_dates': 62, 'box_player_games': 9943, 'dnp_name_dates': 1903, 'date_min': '2026-10-20', 'date_max': '2026-12-23', 'quote_player_rows_before_dnp': 26552, 'quote_player_rows_kept_played': 26548, 'dnp_or_unmatched_excluded': 4}, 'nhl': {'nhl_box_files': 482, 'nhl_box_dates': 66, 'nhl_player_games': 17280, 'date_min': '2026-10-16', 'date_max': '2026-12-22', 'quote_player_rows_before_dnp': 4232, 'quote_player_rows_kept_played': 4090, 'dnp_or_unmatched_excluded': 142}}
- t2735u creative variables WF-tested: {'nba': ['zero_rate12 (prior stat==0)', 'mean_stat10', 'sd_stat10', 'min_mean10', 'pct_min24'], 'nfl': ['zero_rate12', 'dud50_rate12 (prior stat <= 0.5*line)', 'snap_pct_ewm5', 'snap_mean10', 'snap_range10', 'low_snap_tail_rate10', 'snap_cv5', 'targets/carries/receiving_yards/rushing_yards/receptions ewm5'], 'nhl': ['points_mean10', 'points_sd10', 'zero_rate12 (prior points==0)', 'toi_mean10', 'shifts_mean10'], 'historical': ['fs_parlay f_mean/f_sd/f_min_mean/f_pct_min24/f_p_min? (minutes-floor stability)', 'NFL th_nfl_rec_zero_rate12/th_nfl_rec_dud50_12/th_nfl_snap_mean10/th_nfl_snap_range10/th_nfl_low_snap_tail_rate10/ta_nfl_snap_cv5', 'NHL toi_prior/pp_share_prior/point_rate60_prior/pp_share_trend/toi_trend']}

## 2. Historical OOS F1/F2 Summaries (vs B1_market_close, real-vig panels)
| sport | fold | model | status | n_train | n_test | band80_95 | hit | mkt_brier | model_brier | mkt_ll | model_ll |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | F1 | ResidLogit_base | ok | 24582 | 49816 | 22 | 0.499 | 0.2450 | 0.2449 | 0.6830 | 0.6829 |
| NBA | F1 | ResidLogit_creative | ok | 24582 | 49816 | 22 | 0.499 | 0.2450 | 0.2451 | 0.6830 | 0.6832 |
| NBA | F2 | ResidLogit_base | ok | 49598 | 46834 | 7 | 0.499 | 0.2456 | 0.2453 | 0.6842 | 0.6835 |
| NBA | F2 | ResidLogit_creative | ok | 49598 | 46834 | 7 | 0.499 | 0.2456 | 0.2452 | 0.6842 | 0.6834 |
| NFL | F1 | ResidLogit_base | ok | 12629 | 25713 | 1 | 0.488 | 0.2435 | 0.2437 | 0.6799 | 0.6802 |
| NFL | F1 | ResidLogit_creative | ok | 12629 | 25713 | 1 | 0.488 | 0.2435 | 0.2439 | 0.6799 | 0.6807 |
| NFL | F2 | ResidLogit_base | ok | 26197 | 29029 | 0 | 0.499 | 0.2479 | 0.2480 | 0.6889 | 0.6891 |
| NFL | F2 | ResidLogit_creative | ok | 26197 | 29029 | 0 | 0.499 | 0.2479 | 0.2481 | 0.6889 | 0.6893 |
| NHL | F1 | ResidLogit_base | ok | 2228 | 2981 | 4 | 0.498 | 0.2427 | 0.2442 | 0.6781 | 0.6814 |
| NHL | F1 | ResidLogit_creative | ok | 2228 | 2981 | 4 | 0.498 | 0.2427 | 0.2454 | 0.6781 | 0.6839 |
| NHL | F2 | ResidLogit_base | ok | 3725 | 3101 | 1 | 0.500 | 0.2393 | 0.2405 | 0.6714 | 0.6737 |
| NHL | F2 | ResidLogit_creative | ok | 3725 | 3101 | 1 | 0.500 | 0.2393 | 0.2416 | 0.6714 | 0.6761 |
| NCAAB | F1 | Served_f_p_model | skipped_no_train_season | 0 | 33693 | None | NA | NA | NA | NA | NA |
| NCAAB | F2 | Served_f_p_model | ok | 33693 | 33286 | 1377 | 0.498 | 0.2278 | 0.2425 | 0.6424 | 0.6774 |

### Historical OOS pass specs vs B1_market_close (BH q<=0.05, clustered CI)
- hist_score_NBA|ResidLogit_creative|brier|all
Top near-pass historical score tests (lowest q_BH):
| sport | fold | model | metric | band | cluster | n | delta | CI | q_BH |
|---|---|---|---|---|---|---|---|---|---|
| NCAAB | F2 | Served_f_p_model | brier | 80_95 | gid | 1377 | 0.008872 | [0.005515, 0.012226] | 0.0079 |
| NCAAB | F2 | Served_f_p_model | brier | 80_95 | date | 1377 | 0.008872 | [0.004716, 0.013174] | 0.0079 |
| NCAAB | F2 | Served_f_p_model | brier | all | gid | 33286 | 0.014715 | [0.012689, 0.016629] | 0.0079 |
| NCAAB | F2 | Served_f_p_model | brier | all | date | 33286 | 0.014715 | [0.012348, 0.017434] | 0.0079 |
| NCAAB | F2 | Served_f_p_model | brier | 80_82 | gid | 225 | 0.017872 | [0.007699, 0.028469] | 0.0079 |
| NCAAB | F2 | Served_f_p_model | logloss | all | gid | 33286 | 0.034986 | [0.030188, 0.039685] | 0.0079 |
| NCAAB | F2 | Served_f_p_model | logloss | all | date | 33286 | 0.034986 | [0.029470, 0.040855] | 0.0079 |
| NCAAB | F2 | Served_f_p_model | logloss | 80_95 | gid | 1377 | 0.035261 | [0.020565, 0.050303] | 0.0079 |
| NCAAB | F2 | Served_f_p_model | logloss | 80_95 | date | 1377 | 0.035261 | [0.019520, 0.050301] | 0.0079 |
| NCAAB | F2 | Served_f_p_model | logloss | 80_82 | gid | 225 | 0.063198 | [0.027009, 0.104961] | 0.0079 |
| NCAAB | F2 | Served_f_p_model | brier | 80_82 | date | 225 | 0.017872 | [0.007018, 0.029127] | 0.0108 |
| NCAAB | F2 | Served_f_p_model | logloss | 80_82 | date | 225 | 0.063198 | [0.022546, 0.106545] | 0.0183 |

### Historical real-vig band ROI audit (descriptive; not real Kalshi asks)
| sport | fold | side | band | n | dates | hit | avg_ask | ROI | gid CI95 |
|---|---|---|---|---|---|---|---|---|---|
| NBA | F1 | no | 80_82 | 14 | 13 | 0.929 | 0.809 | 12.08% | [NA, NA] |
| NBA | F1 | no | 83_89 | 5 | 5 | 0.600 | 0.838 | -29.25% | [NA, NA] |
| NBA | F1 | no | 90_95 | 1 | 1 | 1.000 | 0.935 | 5.77% | [NA, NA] |
| NBA | F2 | no | 80_82 | 7 | 7 | 1.000 | 0.808 | 20.80% | [NA, NA] |
| NFL | F1 | no | 83_89 | 1 | 1 | 1.000 | 0.875 | 12.99% | [NA, NA] |
| NHL | F1 | no | 80_82 | 2 | 2 | 0.500 | 0.816 | -40.22% | [NA, NA] |
| NHL | F2 | no | 80_82 | 1 | 1 | 1.000 | 0.800 | 21.95% | [NA, NA] |

## 3. F3 Real-Kalshi Band ROI Audit (NO vs YES; 80-82 vs 83-89 vs 90-95)
| sport | side | band | n | dates | hit | avg_ask | avg_fee | ROI | gid CI95 | date CI95 |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA | yes | 80_82 | 498 | 16 | 0.7992 | 0.8099 | 0.0200 | -3.69% | [-8.19%, 0.59%] | [-7.69%, -0.19%] |
| NBA | yes | 83_89 | 1331 | 16 | 0.8618 | 0.8604 | 0.0100 | -0.99% | [-3.42%, 1.26%] | [-3.36%, 1.43%] |
| NBA | yes | 90_95 | 951 | 16 | 0.9096 | 0.9199 | 0.0100 | -2.19% | [-4.55%, 0.13%] | [-3.64%, -0.74%] |
| NBA | no | 80_82 | 747 | 16 | 0.7738 | 0.8103 | 0.0200 | -6.81% | [-10.72%, -3.29%] | [-11.23%, -2.39%] |
| NBA | no | 83_89 | 2272 | 16 | 0.8578 | 0.8621 | 0.0100 | -1.63% | [-3.39%, -0.01%] | [-3.12%, -0.35%] |
| NBA | no | 90_95 | 2060 | 16 | 0.9175 | 0.9242 | 0.0100 | -1.79% | [-3.06%, -0.58%] | [-2.69%, -0.75%] |
| NFL | yes | 80_82 | 360 | 19 | 0.7889 | 0.8103 | 0.0200 | -4.98% | [-11.02%, 0.81%] | [-10.07%, -1.21%] |
| NFL | yes | 83_89 | 695 | 19 | 0.8216 | 0.8560 | 0.0100 | -5.13% | [-9.39%, -1.11%] | [-8.39%, -1.20%] |
| NFL | yes | 90_95 | 141 | 17 | 0.8652 | 0.9140 | 0.0100 | -6.36% | [-15.99%, 1.37%] | [-14.49%, 1.76%] |
| NFL | no | 80_82 | 807 | 19 | 0.8191 | 0.8106 | 0.0200 | -1.39% | [-5.24%, 2.08%] | [-5.17%, 1.17%] |
| NFL | no | 83_89 | 2186 | 19 | 0.8568 | 0.8624 | 0.0100 | -1.78% | [-4.18%, 0.57%] | [-3.71%, 0.50%] |
| NFL | no | 90_95 | 2940 | 19 | 0.9259 | 0.9275 | 0.0100 | -1.24% | [-2.80%, 0.24%] | [-2.59%, 0.42%] |
| NHL | yes | 80_82 | 3 | 3 | 1.0000 | 0.8067 | 0.0200 | 20.97% | [NA, NA] | [NA, NA] |
| NHL | yes | 83_89 | 2 | 2 | 1.0000 | 0.8450 | 0.0100 | 16.96% | [NA, NA] | [NA, NA] |
| NHL | no | 80_82 | 182 | 14 | 0.8462 | 0.8097 | 0.0200 | 1.99% | [-4.92%, 8.83%] | [-3.00%, 6.74%] |
| NHL | no | 83_89 | 592 | 14 | 0.8767 | 0.8613 | 0.0100 | 0.62% | [-3.22%, 4.35%] | [-3.92%, 4.77%] |
| NHL | no | 90_95 | 548 | 14 | 0.9088 | 0.9218 | 0.0100 | -2.47% | [-5.58%, 0.36%] | [-5.11%, -0.03%] |
| NCAAB | yes | 80_82 | 325 | 17 | 0.7969 | 0.8108 | 0.0200 | -4.07% | [-9.58%, 1.33%] | [-7.37%, -0.89%] |
| NCAAB | yes | 83_89 | 899 | 17 | 0.8320 | 0.8614 | 0.0100 | -4.51% | [-7.85%, -1.61%] | [-6.76%, -0.69%] |
| NCAAB | yes | 90_95 | 1252 | 17 | 0.9097 | 0.9265 | 0.0100 | -2.85% | [-5.39%, -0.56%] | [-5.15%, 0.07%] |
| NCAAB | no | 80_82 | 362 | 17 | 0.8204 | 0.8108 | 0.0200 | -1.25% | [-6.02%, 3.57%] | [-4.40%, 1.49%] |
| NCAAB | no | 83_89 | 1491 | 17 | 0.8571 | 0.8632 | 0.0100 | -1.83% | [-4.11%, 0.37%] | [-4.29%, 0.26%] |
| NCAAB | no | 90_95 | 2008 | 17 | 0.9074 | 0.9258 | 0.0100 | -3.04% | [-4.80%, -1.34%] | [-4.60%, -1.53%] |
| ALL | yes | 80_82 | 1186 | 33 | 0.7960 | 0.8102 | 0.0200 | -4.13% | [-7.21%, -1.35%] | [-6.73%, -2.13%] |
| ALL | yes | 83_89 | 2927 | 33 | 0.8432 | 0.8596 | 0.0100 | -3.04% | [-4.87%, -1.29%] | [-4.86%, -1.27%] |
| ALL | yes | 90_95 | 2344 | 31 | 0.9070 | 0.9231 | 0.0100 | -2.79% | [-4.50%, -1.19%] | [-4.41%, -1.37%] |
| ALL | no | 80_82 | 2098 | 33 | 0.8055 | 0.8105 | 0.0200 | -3.00% | [-5.10%, -0.92%] | [-5.15%, -0.88%] |
| ALL | no | 83_89 | 6541 | 33 | 0.8590 | 0.8623 | 0.0100 | -1.52% | [-2.71%, -0.41%] | [-2.45%, -0.52%] |
| ALL | no | 90_95 | 7556 | 33 | 0.9174 | 0.9258 | 0.0100 | -1.96% | [-2.82%, -1.10%] | [-2.60%, -1.21%] |

### NO-minus-YES gaps and fee-cliff differences (B=2000 cluster bootstrap, BH across all formal tests)
| sport | side | band | n_a | n_yes | diff_ROI | CI95 |
|---|---|---|---|---|---|---|
| NBA | no_minus_yes | 80_82 | 747 | 498 | -3.12% | [-9.19%, 2.92%] |
| NBA | no_minus_yes | 80_82 | 747 | 498 | -3.12% | [-8.72%, 2.71%] |
| NBA | no_minus_yes | 83_89 | 2272 | 1331 | -0.64% | [-3.62%, 2.33%] |
| NBA | no_minus_yes | 83_89 | 2272 | 1331 | -0.64% | [-3.64%, 2.44%] |
| NBA | no_minus_yes | 90_95 | 2060 | 951 | 0.40% | [-2.25%, 3.06%] |
| NBA | no_minus_yes | 90_95 | 2060 | 951 | 0.40% | [-2.28%, 3.00%] |
| NBA | yes | 83_89_minus_80_82 | None | None | 2.71% | [-2.13%, 7.73%] |
| NBA | yes | 83_89_minus_80_82 | None | None | 2.71% | [-2.01%, 7.29%] |
| NBA | yes | 90_95_minus_80_82 | None | None | 1.51% | [-3.36%, 6.77%] |
| NBA | yes | 90_95_minus_80_82 | None | None | 1.51% | [-3.36%, 6.44%] |
| NBA | no | 83_89_minus_80_82 | None | None | 5.18% | [1.38%, 9.15%] |
| NBA | no | 83_89_minus_80_82 | None | None | 5.18% | [1.38%, 8.96%] |
| NBA | no | 90_95_minus_80_82 | None | None | 5.02% | [1.71%, 8.41%] |
| NBA | no | 90_95_minus_80_82 | None | None | 5.02% | [1.63%, 8.41%] |
| NFL | no_minus_yes | 80_82 | 807 | 360 | 3.60% | [-4.44%, 11.93%] |
| NFL | no_minus_yes | 80_82 | 807 | 360 | 3.60% | [-3.90%, 11.30%] |
| NFL | no_minus_yes | 83_89 | 2186 | 695 | 3.34% | [-1.93%, 8.36%] |
| NFL | no_minus_yes | 83_89 | 2186 | 695 | 3.34% | [-1.68%, 8.70%] |
| NFL | no_minus_yes | 90_95 | 2940 | 141 | 5.11% | [-2.99%, 14.21%] |
| NFL | no_minus_yes | 90_95 | 2940 | 141 | 5.11% | [-2.97%, 14.69%] |
| NFL | yes | 83_89_minus_80_82 | None | None | -0.14% | [-5.90%, 5.54%] |
| NFL | yes | 83_89_minus_80_82 | None | None | -0.14% | [-5.70%, 5.69%] |
| NFL | yes | 90_95_minus_80_82 | None | None | -1.37% | [-8.96%, 5.69%] |
| NFL | yes | 90_95_minus_80_82 | None | None | -1.37% | [-9.12%, 6.37%] |
| NFL | no | 83_89_minus_80_82 | None | None | -0.40% | [-3.82%, 3.25%] |
| NFL | no | 83_89_minus_80_82 | None | None | -0.40% | [-3.97%, 3.06%] |
| NFL | no | 90_95_minus_80_82 | None | None | 0.14% | [-3.28%, 3.94%] |
| NFL | no | 90_95_minus_80_82 | None | None | 0.14% | [-3.20%, 3.76%] |
| NHL | no | 83_89_minus_80_82 | None | None | -1.37% | [-8.53%, 6.11%] |
| NHL | no | 83_89_minus_80_82 | None | None | -1.37% | [-8.48%, 6.23%] |
| NHL | no | 90_95_minus_80_82 | None | None | -4.46% | [-11.15%, 2.42%] |
| NHL | no | 90_95_minus_80_82 | None | None | -4.46% | [-11.20%, 2.48%] |
| NCAAB | no_minus_yes | 80_82 | 362 | 325 | 2.82% | [-4.66%, 10.25%] |
| NCAAB | no_minus_yes | 80_82 | 362 | 325 | 2.82% | [-4.13%, 9.84%] |
| NCAAB | no_minus_yes | 83_89 | 1491 | 899 | 2.68% | [-1.37%, 6.84%] |
| NCAAB | no_minus_yes | 83_89 | 1491 | 899 | 2.68% | [-1.46%, 6.61%] |
| NCAAB | no_minus_yes | 90_95 | 2008 | 1252 | -0.19% | [-3.16%, 2.98%] |
| NCAAB | no_minus_yes | 90_95 | 2008 | 1252 | -0.19% | [-3.09%, 2.80%] |
| NCAAB | yes | 83_89_minus_80_82 | None | None | -0.44% | [-5.31%, 4.67%] |
| NCAAB | yes | 83_89_minus_80_82 | None | None | -0.44% | [-5.33%, 4.29%] |
| NCAAB | yes | 90_95_minus_80_82 | None | None | 1.22% | [-3.82%, 6.52%] |
| NCAAB | yes | 90_95_minus_80_82 | None | None | 1.22% | [-3.91%, 6.41%] |
| NCAAB | no | 83_89_minus_80_82 | None | None | -0.58% | [-5.44%, 4.23%] |
| NCAAB | no | 83_89_minus_80_82 | None | None | -0.58% | [-5.52%, 4.35%] |
| NCAAB | no | 90_95_minus_80_82 | None | None | -1.79% | [-6.10%, 2.74%] |
| NCAAB | no | 90_95_minus_80_82 | None | None | -1.79% | [-6.47%, 2.87%] |
| ALL | no_minus_yes | 80_82 | 2098 | 1186 | 1.13% | [-2.62%, 4.99%] |
| ALL | no_minus_yes | 80_82 | 2098 | 1186 | 1.13% | [-2.67%, 5.00%] |
| ALL | no_minus_yes | 83_89 | 6541 | 2927 | 1.51% | [-0.69%, 3.84%] |
| ALL | no_minus_yes | 83_89 | 6541 | 2927 | 1.51% | [-0.74%, 3.89%] |
| ALL | no_minus_yes | 90_95 | 7556 | 2344 | 0.83% | [-1.10%, 2.66%] |
| ALL | no_minus_yes | 90_95 | 7556 | 2344 | 0.83% | [-1.01%, 2.64%] |
| ALL | yes | 83_89_minus_80_82 | None | None | 1.09% | [-1.86%, 4.12%] |
| ALL | yes | 83_89_minus_80_82 | None | None | 1.09% | [-1.93%, 4.09%] |
| ALL | yes | 90_95_minus_80_82 | None | None | 1.34% | [-1.63%, 4.48%] |
| ALL | yes | 90_95_minus_80_82 | None | None | 1.34% | [-1.72%, 4.52%] |
| ALL | no | 83_89_minus_80_82 | None | None | 1.48% | [-0.75%, 3.79%] |
| ALL | no | 83_89_minus_80_82 | None | None | 1.48% | [-0.74%, 3.74%] |
| ALL | no | 90_95_minus_80_82 | None | None | 1.04% | [-1.06%, 3.20%] |
| ALL | no | 90_95_minus_80_82 | None | None | 1.04% | [-1.01%, 3.11%] |

### F3 zero-actual high-bust NO vs zero-bust workhorse YES arms
| arm | sport | side | n | dates | hit | avg_ask | ROI | zero_act_rate | gid CI95 |
|---|---|---|---|---|---|---|---|---|---|
| workhorse_yes | NBA | yes | 1529 | 16 | 0.8869 | 0.8891 | -1.36% | 0.113 | [-3.35%, 0.52%] |
| workhorse_yes | ALL | yes | 1529 | 16 | 0.8869 | 0.8891 | -1.36% | 0.113 | [-3.42%, 0.52%] |
| zero_actual_high_bust_no | NBA | no | 1935 | 16 | 0.8672 | 0.8825 | -2.98% | 0.867 | [-4.75%, -1.26%] |
| zero_actual_high_bust_no | NFL | no | 1860 | 19 | 0.8715 | 0.8875 | -3.05% | 0.872 | [-5.79%, -0.39%] |
| zero_actual_high_bust_no | NHL | no | 177 | 14 | 0.9266 | 0.9027 | 1.49% | 0.927 | [-3.03%, 5.45%] |
| zero_actual_high_bust_no | ALL | no | 3972 | 33 | 0.8719 | 0.8857 | -2.81% | 0.872 | [-4.39%, -1.29%] |

### F3 real-Kalshi score tests vs Kalshi mid (Brier/log-loss)
| sport | side | band | model | n | dates | hit | brier_mid | brier_model | ll_mid | ll_model |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA | yes | 80_95 | Served_model_p | 2780 | 16 | 0.8669 | 0.11334 | 0.11620 | 0.38349 | 0.39289 |
| NBA | yes | 80_82 | Served_model_p | 498 | 16 | 0.7992 | 0.16050 | 0.16204 | 0.50157 | 0.50525 |
| NBA | yes | 83_89 | Served_model_p | 1331 | 16 | 0.8618 | 0.11802 | 0.12200 | 0.39721 | 0.41069 |
| NBA | yes | 90_95 | Served_model_p | 951 | 16 | 0.9096 | 0.08210 | 0.08408 | 0.30246 | 0.30913 |
| NBA | no | 80_95 | Served_model_p | 5079 | 16 | 0.8697 | 0.11088 | 0.11287 | 0.37636 | 0.38339 |
| NBA | no | 80_82 | Served_model_p | 747 | 16 | 0.7738 | 0.17596 | 0.18106 | 0.53748 | 0.55243 |
| NBA | no | 83_89 | Served_model_p | 2272 | 16 | 0.8578 | 0.12149 | 0.12350 | 0.40695 | 0.41385 |
| NBA | no | 90_95 | Served_model_p | 2060 | 16 | 0.9175 | 0.07559 | 0.07642 | 0.28419 | 0.28849 |
| NFL | yes | 80_95 | NFL_ResidLogitHist | 1196 | 19 | 0.8169 | 0.14941 | 0.14936 | 0.47592 | 0.47591 |
| NFL | yes | 80_82 | NFL_ResidLogitHist | 360 | 19 | 0.7889 | 0.16725 | 0.16765 | 0.51765 | 0.51908 |
| NFL | yes | 83_89 | NFL_ResidLogitHist | 695 | 19 | 0.8216 | 0.14647 | 0.14622 | 0.46854 | 0.46792 |
| NFL | yes | 90_95 | NFL_ResidLogitHist | 141 | 17 | 0.8652 | 0.11833 | 0.11816 | 0.40568 | 0.40507 |
| NFL | no | 80_95 | NFL_ResidLogitHist | 5933 | 19 | 0.8859 | 0.09935 | 0.09961 | 0.34628 | 0.34747 |
| NFL | no | 80_82 | NFL_ResidLogitHist | 807 | 19 | 0.8191 | 0.14872 | 0.14910 | 0.47445 | 0.47545 |
| NFL | no | 83_89 | NFL_ResidLogitHist | 2186 | 19 | 0.8568 | 0.12244 | 0.12269 | 0.40974 | 0.41064 |
| NFL | no | 90_95 | NFL_ResidLogitHist | 2940 | 19 | 0.9259 | 0.06863 | 0.06886 | 0.26392 | 0.26538 |
| NHL | no | 80_95 | Served_model_p | 1300 | 14 | 0.8869 | 0.10059 | 0.10058 | 0.35353 | 0.35518 |
| NHL | no | 80_82 | Served_model_p | 177 | 14 | 0.8475 | 0.13049 | 0.13001 | 0.43132 | 0.43041 |
| NHL | no | 83_89 | Served_model_p | 585 | 14 | 0.8769 | 0.10937 | 0.10897 | 0.37869 | 0.37824 |
| NHL | no | 90_95 | Served_model_p | 538 | 14 | 0.9108 | 0.08120 | 0.08179 | 0.30059 | 0.30535 |
| NCAAB | yes | 80_95 | Served_model_p | 1959 | 17 | 0.8734 | 0.10848 | 0.11162 | 0.37002 | 0.38582 |
| NCAAB | yes | 80_82 | Served_model_p | 265 | 17 | 0.8075 | 0.15550 | 0.16232 | 0.49005 | 0.51863 |
| NCAAB | yes | 83_89 | Served_model_p | 718 | 17 | 0.8370 | 0.13652 | 0.13965 | 0.44503 | 0.46228 |
| NCAAB | yes | 90_95 | Served_model_p | 976 | 17 | 0.9180 | 0.07509 | 0.07723 | 0.28226 | 0.29352 |
| NCAAB | no | 80_95 | Served_model_p | 3089 | 17 | 0.8805 | 0.10387 | 0.10910 | 0.35954 | 0.38307 |
| NCAAB | no | 80_82 | Served_model_p | 299 | 17 | 0.8194 | 0.14859 | 0.16077 | 0.47419 | 0.52937 |
| NCAAB | no | 83_89 | Served_model_p | 1207 | 17 | 0.8558 | 0.12295 | 0.12763 | 0.41067 | 0.42961 |
| NCAAB | no | 90_95 | Served_model_p | 1583 | 17 | 0.9109 | 0.08088 | 0.08521 | 0.29890 | 0.31994 |
| ALL | yes | 80_95 | Mixed_model_p | 5940 | 33 | 0.8591 | 0.11893 | 0.12134 | 0.39751 | 0.40724 |
| ALL | yes | 80_82 | Mixed_model_p | 1126 | 33 | 0.7984 | 0.16116 | 0.16370 | 0.50325 | 0.51242 |
| ALL | yes | 83_89 | Mixed_model_p | 2746 | 33 | 0.8452 | 0.12999 | 0.13272 | 0.42761 | 0.43862 |
| ALL | yes | 90_95 | Mixed_model_p | 2068 | 31 | 0.9105 | 0.08126 | 0.08317 | 0.29996 | 0.30830 |
| ALL | no | 80_95 | Mixed_model_p | 15401 | 33 | 0.8796 | 0.10417 | 0.10597 | 0.35947 | 0.36711 |
| ALL | no | 80_82 | Mixed_model_p | 2030 | 33 | 0.8049 | 0.15714 | 0.16091 | 0.49385 | 0.50779 |
| ALL | no | 83_89 | Mixed_model_p | 6250 | 33 | 0.8589 | 0.12097 | 0.12266 | 0.40600 | 0.41244 |
| ALL | no | 90_95 | Mixed_model_p | 7121 | 33 | 0.9190 | 0.07432 | 0.07566 | 0.28033 | 0.28721 |

## 4. Maker Fill-Conditional Simulation & Adverse Selection (Diagnostic Only)
- shadow_sim.parquet rows=9989, games=435, ET dates=10 (<15 -> cannot support maker EDGE claim); raw shadow_quotes.db not touched; maker_fill_simulator strict min ask<=L at bid and bid+1c.
| sport | side | band | variant | n | n_fill | fill_rate | y_all | y_fill | AS=adv_vs_all | ROI_fill | gid CI95 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | yes | 80_82 | bid | 229 | 30 | 0.131 | 0.8122 | 0.8667 | 0.0544 | 7.48% | [-9.05%, 20.21%] |
| ALL | yes | 80_82 | bid1c | 229 | 59 | 0.258 | 0.8122 | 0.8475 | 0.0352 | 4.95% | [-7.76%, 15.10%] |
| ALL | yes | 83_89 | bid | 590 | 96 | 0.163 | 0.8475 | 0.8229 | -0.0245 | -4.31% | [-15.12%, 4.82%] |
| ALL | yes | 83_89 | bid1c | 590 | 197 | 0.334 | 0.8475 | 0.8528 | 0.0053 | -0.93% | [-6.72%, 4.66%] |
| ALL | yes | 90_95 | bid | 442 | 50 | 0.113 | 0.9118 | 0.9200 | 0.0082 | 0.83% | [-7.96%, 7.55%] |
| ALL | yes | 90_95 | bid1c | 442 | 102 | 0.231 | 0.9118 | 0.8824 | -0.0294 | -3.68% | [-11.78%, 3.83%] |
| ALL | no | 80_82 | bid | 92 | 9 | 0.098 | 0.7609 | 0.7778 | 0.0169 | -3.58% | [-45.32%, 24.78%] |
| ALL | no | 80_82 | bid1c | 92 | 23 | 0.250 | 0.7609 | 0.7826 | 0.0217 | -3.33% | [-25.19%, 16.11%] |
| ALL | no | 83_89 | bid | 518 | 35 | 0.068 | 0.8726 | 0.8857 | 0.0131 | 2.55% | [-10.28%, 12.73%] |
| ALL | no | 83_89 | bid1c | 518 | 109 | 0.210 | 0.8726 | 0.8899 | 0.0173 | 2.94% | [-4.06%, 9.45%] |
| ALL | no | 90_95 | bid | 599 | 30 | 0.050 | 0.9165 | 0.9667 | 0.0501 | 5.57% | [-2.77%, 9.78%] |
| ALL | no | 90_95 | bid1c | 599 | 128 | 0.214 | 0.9165 | 0.9141 | -0.0025 | -0.59% | [-6.12%, 4.45%] |
| NBA | yes | 80_82 | bid | 183 | 27 | 0.148 | 0.8251 | 0.8519 | 0.0267 | 5.70% | [-13.10%, 19.87%] |
| NBA | yes | 80_82 | bid1c | 183 | 52 | 0.284 | 0.8251 | 0.8462 | 0.0210 | 4.79% | [-9.68%, 15.79%] |
| NBA | yes | 83_89 | bid | 474 | 84 | 0.177 | 0.8439 | 0.8333 | -0.0105 | -3.06% | [-13.40%, 6.64%] |
| NBA | yes | 83_89 | bid1c | 474 | 168 | 0.354 | 0.8439 | 0.8512 | 0.0073 | -1.09% | [-7.05%, 4.64%] |
| NBA | yes | 90_95 | bid | 348 | 43 | 0.124 | 0.9138 | 0.9070 | -0.0068 | -0.41% | [-10.80%, 7.44%] |
| NBA | yes | 90_95 | bid1c | 348 | 86 | 0.247 | 0.9138 | 0.8721 | -0.0417 | -4.70% | [-13.99%, 3.53%] |
| NBA | no | 80_82 | bid | 41 | 3 | 0.073 | 0.7073 | 0.3333 | -0.3740 | -59.02% | [-100.00%, 23.46%] |
| NBA | no | 80_82 | bid1c | 41 | 9 | 0.220 | 0.7073 | 0.5556 | -0.1518 | -31.79% | [-69.47%, 5.45%] |
| NBA | no | 83_89 | bid | 294 | 13 | 0.044 | 0.8810 | 0.8462 | -0.0348 | -2.40% | [-26.47%, 15.51%] |
| NBA | no | 83_89 | bid1c | 294 | 55 | 0.187 | 0.8810 | 0.8727 | -0.0082 | 0.90% | [-9.62%, 10.60%] |
| NBA | no | 90_95 | bid | 345 | 18 | 0.052 | 0.9188 | 0.9444 | 0.0256 | 3.22% | [-11.16%, 10.05%] |
| NBA | no | 90_95 | bid1c | 345 | 87 | 0.252 | 0.9188 | 0.9195 | 0.0007 | -0.01% | [-7.02%, 6.02%] |
| NCAAB | yes | 80_82 | bid | 45 | 3 | 0.067 | 0.7556 | 1.0000 | 0.2444 | 23.46% | [21.95%, 25.00%] |
| NCAAB | yes | 80_82 | bid1c | 45 | 6 | 0.133 | 0.7556 | 0.8333 | 0.0778 | 3.09% | [-38.46%, 24.62%] |
| NCAAB | yes | 83_89 | bid | 116 | 12 | 0.103 | 0.8621 | 0.7500 | -0.1121 | -13.04% | [-42.11%, 15.32%] |
| NCAAB | yes | 83_89 | bid1c | 116 | 29 | 0.250 | 0.8621 | 0.8621 | 0.0000 | 0.04% | [-15.08%, 15.20%] |
| NCAAB | yes | 90_95 | bid | 94 | 7 | 0.074 | 0.9043 | 1.0000 | 0.0957 | 8.36% | [6.71%, 9.89%] |
| NCAAB | yes | 90_95 | bid1c | 94 | 16 | 0.170 | 0.9043 | 0.9375 | 0.0332 | 1.76% | [-10.94%, 9.13%] |
| NCAAB | no | 83_89 | bid | 147 | 18 | 0.122 | 0.8639 | 0.8889 | 0.0249 | 3.43% | [-15.31%, 16.47%] |
| NCAAB | no | 83_89 | bid1c | 147 | 38 | 0.259 | 0.8639 | 0.8684 | 0.0045 | 0.30% | [-12.75%, 11.75%] |
| NCAAB | no | 90_95 | bid | 194 | 8 | 0.041 | 0.9021 | 1.0000 | 0.0979 | 8.55% | [6.67%, 10.50%] |
| NCAAB | no | 90_95 | bid1c | 194 | 27 | 0.139 | 0.9021 | 0.8889 | -0.0132 | -3.61% | [-17.40%, 8.50%] |
| NHL | no | 83_89 | bid | 77 | 4 | 0.052 | 0.8571 | 1.0000 | 0.1429 | 14.61% | [12.36%, 21.95%] |
| NHL | no | 83_89 | bid1c | 77 | 16 | 0.208 | 0.8571 | 1.0000 | 0.1429 | 16.28% | [14.19%, 18.92%] |
| NHL | no | 90_95 | bid | 60 | 4 | 0.067 | 0.9500 | 1.0000 | 0.0500 | 10.19% | [9.89%, 10.85%] |
| NHL | no | 90_95 | bid1c | 60 | 14 | 0.233 | 0.9500 | 0.9286 | -0.0214 | 1.64% | [-17.43%, 10.11%] |

## 5. Frozen Evaluator / Blind Recompute
- F3_ALL_80_95_Model: n=21341, brier=0.11025, logloss=0.37828, roi_post_fee=-1.18%
- F3_NFL_80_95_ResidLogitHist: n=7129, brier=0.10795, logloss=0.36902, roi_post_fee=-1.20%
- F3_NBA_80_95_Served: n=7859, brier=0.11405, logloss=0.38675, roi_post_fee=-1.43%
- blind_recompute variant=F3_ALL_80_95_Model, status=None, comparisons=[('n', 'MATCH', 0.0), ('brier', 'MATCH', 0.0), ('log_loss', 'MATCH', 0.0), ('roi_post_fee', 'MATCH', 0.0)]

## 6. Why It Missed / Next Hypothesis / Limitations
- Verdict NO EDGE because the strict gate requires beating BOTH B1_market_close AND Kalshi mid on F1 & F2 OOS, but historical Kalshi mid is unavailable in the 2023-25 real-vig book panel (historical_kalshi_mid_available=False); strict both-baseline F1&F2 win cannot be certified.
- Historical F1/F2 vs B1_market_close: F1 pass=False, F2 pass=True (pass tests=1); top specs=['hist_score_NBA|ResidLogit_creative|brier|all'].
- F3 pooled 80_82: NO n=2098 ROI=-3.00% (gid CI [-5.10%, -0.92%]), YES n=1186 ROI=-4.13% (gid CI [-7.21%, -1.35%])
- F3 pooled 83_89: NO n=6541 ROI=-1.52% (gid CI [-2.71%, -0.41%]), YES n=2927 ROI=-3.04% (gid CI [-4.87%, -1.29%])
- F3 pooled 90_95: NO n=7556 ROI=-1.96% (gid CI [-2.82%, -1.10%]), YES n=2344 ROI=-2.79% (gid CI [-4.50%, -1.19%])
- workhorse_yes n=1529 ROI=-1.36% (gid CI [-3.42%, 0.52%])
- zero_actual_high_bust_no n=3972 ROI=-2.81% (gid CI [-4.39%, -1.29%])
- F3 Kalshi-mid score pass=False (0 tests); F3 taker ROI both-cluster 15d pass=False (0 cells); maker pass=False (shadow dates=10<15 -> diagnostic only).
- Next hypothesis: Collect real Kalshi mid + ask history across 15+ ET dates for all four sports and a >=15 ET-date maker shadow cache (including NFL props), then re-test fee-cliff NO-vs-YES gaps and zero-bust workhorse YES / zero-actual NO arms with strict both-baseline OOS checks.
- Limitation: Historical real-vig high-band (0.80-0.95) rows are sparse for NBA/NHL because consensus_main/book_contract lines are mostly near 0.50; NCAAB F1 train has no 2023-24 real-vig book_game_contract rows.
- Limitation: Historical Kalshi mid does not exist; F1/F2 only test vs B1_market_close (real-vig fair) and F3 tests vs real Kalshi mid_side.
- Limitation: NFL F3 panel uses the derived kalshi_lag cache (weeks 8-13, Oct 29-Dec 7 2026, 4 prop markets) because master.db is forbidden; it is Exp-329-style but not the full master.db panel and includes pass_yds not present in the 2023-25 book training panel.
- Limitation: maker shadow_sim.parquet covers only 10 ET dates (NBA/NCAAB/NHL; no NFL props), so maker fill-conditional results are diagnostic and cannot satisfy the 15+ ET-date maker gate.
- Limitation: F3 NBA/NHL DNP exclusion relies on raw box JSONs and name matching; unmatched players were excluded conservatively.

## Guardrails & Artifacts
- Artifacts: `fbq607_exec_cross_sport_83c_one_cent_fee_cliff_no_vs_yes.py`, `fbq607_exec_cross_sport_83c_one_cent_fee_cliff_no_vs_yes.json`, `fbq607_exec_cross_sport_83c_one_cent_fee_cliff_no_vs_yes.md`, appended summary in `MASTER_FINDINGS.md`; no raw prediction dumps kept; all new files under research/freebuff_runs/.
- Read-only derived parquet/json + quote_time_log + results.jsonl + fbq404_work/shadow_sim.parquet; no DB writes; no live processes/recorders/models touched; no bets/APIs/secrets/git push.
- ET slate_date UTC->America/New_York joins; Nov 28-29 excluded; translated_main_fair used=0; spread<=0.05; exact ceil fees; DNP excluded; historical Kalshi mid unavailable noted.
