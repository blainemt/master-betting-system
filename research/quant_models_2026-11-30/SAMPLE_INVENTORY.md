# Sample inventory (no outcomes)

Written 2026-11-30 before model scoring. Counts and field coverage only.
No hit rates, no Brier, no log loss, no ROI, no miss ratios.
Barred window for fitting/choosing: 2026-11-28 and 2026-11-29.


## k_legs.parquet (research/mass_search/data/k_legs.parquet)

- rows: 62,442
- columns: ['day', 'ticker', 'side', 'league', 'family', 'mtype', 'direction', 'ask', 'model_p', 'threshold', 'player', 'game', 'event_id', 'is_home', 'injury', 'quote_age_min', 'tts_h', 'proj_min', 'blowout_high', 'rest', 'opp_rest', 'y', 'rung_rank', 'n_rungs']
- day min/max: 2026-11-06 .. 2026-11-28
- n unique days: 19
- days: ['2026-11-06', '2026-11-10', '2026-11-11', '2026-11-12', '2026-11-13', '2026-11-14', '2026-11-15', '2026-11-17', '2026-11-18', '2026-11-19', '2026-11-20', '2026-11-21', '2026-11-22', '2026-11-23', '2026-11-24', '2026-11-25', '2026-11-26', '2026-11-27', '2026-11-28']
- rows on barred Nov 28-29: 2,568
- rows excluding barred days: 59,874
- n unique games (col game, excl barred): 261
- n unique event_id (excl barred): 261
- n unique tickers (excl barred): 33571
- league counts (excl barred): {'nba': 45540, 'nhl': 8710, 'nfl': 5624}
- family counts (excl barred): {'player_points': 18399, 'player_rebounds': 10415, 'player_threes': 10240, 'player_points_rebounds_assists': 7766, 'player_assists': 7430, 'player_reception_yds': 2151, 'player_receptions': 1219, 'player_rush_yds': 831, 'SPREAD': 640, 'TOTAL': 460, 'player_pass_yds': 323}
- mtype counts (excl barred): {'alt': 41567, 'main': 18307}
- n with ask in (0,1) excl barred: 59,874
- ask min/max where present excl barred: 0.05 .. 0.9
- n with model_p excl barred: 59,874
- n with graded y (non-null only, no rate) excl barred: 59,874
- n with tts_h > 0 (quote before start, excl barred): 59,874
- tts_h min/median/max excl barred (non-null): 0.9847386052777778 / 5.854826597222222 / 9.016935365277778
- n complete (ask+model_p+y+tts_h>0) excl barred: 59,874
- n complete games: 261
- n complete days: ['2026-11-06', '2026-11-10', '2026-11-11', '2026-11-12', '2026-11-13', '2026-11-14', '2026-11-15', '2026-11-17', '2026-11-18', '2026-11-19', '2026-11-20', '2026-11-21', '2026-11-22', '2026-11-23', '2026-11-24', '2026-11-25', '2026-11-26', '2026-11-27']
- n ask > 0.90 excl barred: 0
- n ask >= 0.90 excl barred: 887
- n non-null proj_min excl barred: 45,540
- n non-null blowout_high excl barred: 45,540
- n non-null rest excl barred: 54,806
- n non-null opp_rest excl barred: 54,806
- n non-null injury excl barred: 49,876

Day counts excl barred (n rows / n with complete fields):
- 2026-11-06: n=3,447 complete=3,447 games=12
- 2026-11-10: n=2,812 complete=2,812 games=13
- 2026-11-11: n=3,821 complete=3,821 games=16
- 2026-11-12: n=2,126 complete=2,126 games=14
- 2026-11-13: n=3,687 complete=3,687 games=11
- 2026-11-14: n=2,375 complete=2,375 games=18
- 2026-11-15: n=4,919 complete=4,919 games=17
- 2026-11-17: n=2,733 complete=2,733 games=16
- 2026-11-18: n=4,061 complete=4,061 games=14
- 2026-11-19: n=2,722 complete=2,722 games=17
- 2026-11-20: n=3,523 complete=3,523 games=9
- 2026-11-21: n=2,482 complete=2,482 games=18
- 2026-11-22: n=4,290 complete=4,290 games=15
- 2026-11-23: n=4,308 complete=4,308 games=18
- 2026-11-24: n=1,274 complete=1,274 games=4
- 2026-11-25: n=4,783 complete=4,783 games=24
- 2026-11-26: n=826 complete=826 games=2
- 2026-11-27: n=5,685 complete=5,685 games=23

## data/real_kalshi_combos.jsonl

- n records: 193
- records with a parseable date: 116
- date min/max: 2026-10-21 .. 2026-11-30
- date counts: {'2026-10-21': 8, '2026-10-28': 3, '2026-10-29': 9, '2026-10-30': 5, '2026-11-20': 3, '2026-11-21': 13, '2026-11-22': 3, '2026-11-23': 2, '2026-11-25': 9, '2026-11-26': 3, '2026-11-27': 11, '2026-11-28': 28, '2026-11-29': 16, '2026-11-30': 3}
- records dated Nov 28-29 (do not use settlements to fit/choose): 44
- records with embedded legs: 13
- records with legs_file: 96
- records with a result/won/leg_hits/pnl field present (not the value): 77
- records with a joint-model field present: 65
- records with prod_ask or ask_joint: 74
- mode counts: {'combo': 7, 'None': 92, 'mve_rfq': 60, 'mve_taker_limit_buy': 22, 'mve_rfq_accept': 12}
- n_legs observations (mixed field types): 17 buckets; sample [(5, 2), (4, 1), (20, 1), (42, 2), (13, 1), (45, 1), (80, 1), ('n_legs_field=80', 1), (73, 1), ('n_legs_field=73', 1), (49, 1), ('n_legs_field=49', 1), ('n_legs_field=42', 1), (14, 1), ('n_legs_field=14', 1), (44, 1), ('n_legs_field=44', 1)]
- legs_file exists on disk: 96; missing: 0
- example legs_files: ['/workspace/master-betting/data/real_bets/kalshi_combo_2026-10-21_legs.json', '/workspace/master-betting/data/real_bets/kalshi_combo2_2026-10-21_legs.json', '/workspace/master-betting/data/real_bets/kalshi_combo3_2026-10-21_legs.json', '/workspace/master-betting/data/real_bets/kalshi_bet4_2026-10-21_legs.json', '/workspace/master-betting/data/real_bets/kalshi_bet5_2026-10-21_legs.json']

## Paper-trial ticket files (names/counts only for barred days)

- day dirs: ['2026-11-06', '2026-11-10', '2026-11-11', '2026-11-12', '2026-11-13', '2026-11-14', '2026-11-15', '2026-11-17', '2026-11-18', '2026-11-19', '2026-11-20', '2026-11-21', '2026-11-22', '2026-11-23', '2026-11-24', '2026-11-25', '2026-11-26', '2026-11-27', '2026-11-28', '2026-11-29']
- 2026-11-06: tickets.json exists=True n_tickets=3 n_leg_slots=20 n_games_mentioned=7 grades.json exists=True (grades not scored here)
- 2026-11-10: tickets.json exists=True n_tickets=3 n_leg_slots=21 n_games_mentioned=6 grades.json exists=True (grades not scored here)
- 2026-11-11: tickets.json exists=True n_tickets=3 n_leg_slots=37 n_games_mentioned=10 grades.json exists=True (grades not scored here)
- 2026-11-12: tickets.json exists=True n_tickets=3 n_leg_slots=25 n_games_mentioned=6 grades.json exists=True (grades not scored here)
- 2026-11-13: tickets.json exists=True n_tickets=3 n_leg_slots=60 n_games_mentioned=11 grades.json exists=True (grades not scored here)
- 2026-11-14: tickets.json exists=True n_tickets=3 n_leg_slots=27 n_games_mentioned=15 grades.json exists=True (grades not scored here)
- 2026-11-15: tickets.json exists=True n_tickets=3 n_leg_slots=32 n_games_mentioned=17 grades.json exists=True (grades not scored here)
- 2026-11-17: tickets.json exists=True n_tickets=3 n_leg_slots=31 n_games_mentioned=16 grades.json exists=True (grades not scored here)
- 2026-11-18: tickets.json exists=True n_tickets=3 n_leg_slots=25 n_games_mentioned=14 grades.json exists=True (grades not scored here)
- 2026-11-19: tickets.json exists=True n_tickets=3 n_leg_slots=32 n_games_mentioned=17 grades.json exists=True (grades not scored here)
- 2026-11-20: tickets.json exists=True n_tickets=3 n_leg_slots=18 n_games_mentioned=9 grades.json exists=True (grades not scored here)
- 2026-11-21: tickets.json exists=True n_tickets=3 n_leg_slots=32 n_games_mentioned=17 grades.json exists=True (grades not scored here)
- 2026-11-22: tickets.json exists=True n_tickets=3 n_leg_slots=27 n_games_mentioned=15 grades.json exists=True (grades not scored here)
- 2026-11-23: tickets.json exists=True n_tickets=3 n_leg_slots=32 n_games_mentioned=18 grades.json exists=True (grades not scored here)
- 2026-11-24: tickets.json exists=True n_tickets=3 n_leg_slots=29 n_games_mentioned=3 grades.json exists=True (grades not scored here)
- 2026-11-25: tickets.json exists=True n_tickets=3 n_leg_slots=91 n_games_mentioned=8 grades.json exists=True (grades not scored here)
- 2026-11-26: tickets.json exists=True n_tickets=3 n_leg_slots=0 n_games_mentioned=0 grades.json exists=True (grades not scored here)
- 2026-11-27: tickets.json exists=True n_tickets=3 n_leg_slots=88 n_games_mentioned=8 grades.json exists=True (grades not scored here)
- 2026-11-28: BARRED; tickets.json exists=True; grades.json exists=True (NOT OPENED)
- 2026-11-29: BARRED; tickets.json exists=True; grades.json exists=True (NOT OPENED)
- rolling ticket files: ['routine_tickets_2026-11-21.attempt1_greedy_bug_abstain.json', 'routine_tickets_2026-11-21.json', 'routine_tickets_2026-11-22.json', 'routine_tickets_2026-11-23.json', 'routine_tickets_2026-11-24.json', 'routine_tickets_2026-11-25.json', 'routine_tickets_2026-11-26.json', 'routine_tickets_2026-11-27.json', 'routine_tickets_2026-11-28.json', 'routine_tickets_2026-11-29.json']
- rolling grade files: ['routine_grades_2026-11-22.json', 'routine_grades_2026-11-23.json', 'routine_grades_2026-11-24.json', 'routine_grades_2026-11-25.json', 'routine_grades_2026-11-27.json', 'routine_grades_2026-11-28.json'] (Nov 28-29 grade files listed but not opened)

## Strategy Lab caches (read-only reuse allowed; date filter required)

- exp43_cache candle files: 902
- real_legs_graded.json: list n=2168
  keys: ['ask', 'date', 'file', 'hit', 'live', 'p', 'side', 'sport', 'src', 'ticker']
- results file present (not opened for scores): exp10_scout21_results.json size=34331
- results file present (not opened for scores): exp11_idea32_results.json size=227173
- results file present (not opened for scores): exp12_idea33_results.json size=14446
- results file present (not opened for scores): exp13_idea31_results.json size=74030
- results file present (not opened for scores): exp14_idea34_results.json size=159123
- results file present (not opened for scores): exp15_idea35_results.json size=4825
- results file present (not opened for scores): exp17_idea36_results.json size=15160
- results file present (not opened for scores): exp18_idea40_results.json size=9821
- results file present (not opened for scores): exp19_idea42_results.json size=19469
- results file present (not opened for scores): exp19b_idea42_results.json size=39456
- results file present (not opened for scores): exp1_results.json size=83199
- results file present (not opened for scores): exp20_idea43_results.json size=248592
- results file present (not opened for scores): exp21_scout35_results.json size=45110
- results file present (not opened for scores): exp22_scout40_results.json size=5260
- results file present (not opened for scores): exp23_idea46_47_results.json size=83794
- results file present (not opened for scores): exp24_idea48_nhlno_results.json size=7366
- results file present (not opened for scores): exp25_scout46_results.json size=104991
- results file present (not opened for scores): exp26_idea44_results.json size=1140
- results file present (not opened for scores): exp27_idea50_results.json size=118330
- results file present (not opened for scores): exp28_idea53_results.json size=53998
- results file present (not opened for scores): exp29_scout61_results.json size=3938
- results file present (not opened for scores): exp2_results.json size=32836
- results file present (not opened for scores): exp30_scout69_results.json size=7123
- results file present (not opened for scores): exp31_scout70_results.json size=24535
- results file present (not opened for scores): exp32_scout73_results.json size=5271
- results file present (not opened for scores): exp33_scout75_results.json size=3650
- results file present (not opened for scores): exp34_cycle21_verify_results.json size=8351
- results file present (not opened for scores): exp35_idea54_tick_results.json size=30134
- results file present (not opened for scores): exp35b_other_logs_scan_results.json size=28634
- results file present (not opened for scores): exp36_scout80_results.json size=28456
- results file present (not opened for scores): exp37_scout82_results.json size=8550
- results file present (not opened for scores): exp38_scout83_results.json size=3764
- results file present (not opened for scores): exp38b_sens_results.json size=1219
- results file present (not opened for scores): exp39_forward_results.json size=7367
- results file present (not opened for scores): exp39_scout76_results.json size=22432
- results file present (not opened for scores): exp39_scout76_results_bothsides_BUG.json size=14971
- results file present (not opened for scores): exp3_results.json size=29471
- results file present (not opened for scores): exp40_scout86_results.json size=10460
- results file present (not opened for scores): exp41_idea58_results.json size=841477
- results file present (not opened for scores): exp41b_posthoc_relative_results.json size=139
- results file present (not opened for scores): exp42_idea57_results.json size=6599
- results file present (not opened for scores): exp43_idea59_results.json size=8910
- results file present (not opened for scores): exp43b_posthoc_yes_results.json size=2525
- results file present (not opened for scores): exp44_scout93_results.json size=1892
- results file present (not opened for scores): exp45_nba_7080_results.json size=23359
- results file present (not opened for scores): exp46_scout95_results.json size=3369
- results file present (not opened for scores): exp4_results.json size=6380
- results file present (not opened for scores): exp5_results.json size=59521
- results file present (not opened for scores): exp6_results.json size=5379
- results file present (not opened for scores): exp7_idea26_results.json size=108103
- results file present (not opened for scores): exp8_idea29_results.json size=30762
- results file present (not opened for scores): exp9_idea30_results.json size=9849

## Minutes / box inputs

- data/raw/nba_box files: 148
- sample paths: ['401910012.json', '401909989.json', '401910023.json', '401910059.json', '401909325.json', '401909969.json', '401910042.json', '401910037.json']
- unique suffixes: Counter({'.json': 147, '.md': 1})

## Real-ticket sources for paper Kelly replay

- LEDGER.md exists: True size=217409
- data/real_bets files: 265
- sample: ['kalshi_nfl_alta_2026-11-01_receipt.json', 'kalshi_day2_b_2026-11-01_legs.json', 'kalshi_nov25_T1_legs.json', 'kalshi_nov28_big_36leg_BIG250_legs.json', 'kalshi_nov28_big_34leg_BIG500_receipt_2026-11-28.json', 'kalshi_nov4_safe50_legs.json', 'kalshi_live_soft_2026-10-28_result.json', 'dabble_slips_summary.json', 'kalshi_nov28_GL_19leg_CXV4QOBL2_legs.json', 'kalshi_nov29_today500x_80leg_VP3U2JXDK.json', 'kalshi_nov21_T1_27leg_legs.json', 'kalshi_nov30_safe90stack_14leg_2AGXALVUO.json', 'kalshi_nov28_big_35leg_BIG750_receipt_2026-11-28.json', 'kalshi_nov21_T10_25leg_legs.json', 'blaine_nov29_nfl_10leg_JWY7KIOGN_20261129_legs.json', 'kalshi_nov21_T1_27leg_receipt_2026-11-21.json', 'kalshi_d500_2026-10-31_receipt.json', 'kalshi_nfl_n1000_2026-11-01_legs.json', 'kalshi_p5_early_20261125_LARKMUMPFIELD4-15_receipt_2026-11-25.json', 'kalshi_nov28_NHL_pts_NO_25leg_T2_legs.json']
