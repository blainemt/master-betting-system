# FBQ-528: NHL Chaos-Goal Index (Tempo x Backup-GSAx Gap x 3-in-4 Road Fatigue x EN-Pull) -> Alt-Total / Team-Total Tails

- Generated: 2026-12-25T10:13:45Z UTC; runtime=39.8s; B=2000 gid/ET-date clustered bootstrap.
- **Verdict: `NO EDGE`** (EDGE=False, DEPLOYABLE_FIX=False).
- Formal cells=1,118; global BH q<=0.05 gid/date=0/0; Holm gid/date=0/0.

## 1. Pass/Fail gates
- EDGE requires F1+F2 Brier/log-loss beats vs `B1_market_close` (clustered CI>0, BH q<=0.05) AND F3 positive net-of-fee taker ROI on 15+ ET dates (CI>0, BH q<=0.05).
- Hist cells passing q<=0.05 CI>0: 0; F3 taker cells passing: 0.
- EDGE hits: 0; DEPLOYABLE FIX hits: 0.

## 2. Data, splits, and CoS-064 guardrails
- F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero gid/date overlap; Nov 28-29 excluded.
- F1/F2 hist games=3,932 (2023-10-10..2026-04-16); closing anchors `close_tot`/`close_p_over`/`close_p_ml` from games_analysis.pkl; devig corr=0.9998; **translated_main_fair rows used=0**.
- Global quote_time_log Dec-2026: rows=2,951,200, tickers=65,198, ticker-sides=130,396, games=1,073, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results.jsonl rows=30,799, ET dates=22 (zero KXNHLTOTAL/KXNHLSPREAD rows); global full-F3 coverage gate=True.
- F3 Kalshi tickers=1,507; band side legs=1,274; ET dates=16 (2026-12-03..2026-12-22); games=118; unmatched tickers=0; spread<=0.05; exact ceil taker fee; DNP/unmatched excluded.
- Settlement validation vs Kalshi settled JSON: total rate=1.0000, spread rate=1.0000, panel total=1.0000, panel spread=1.0000 (box finals; results.jsonl lacks game-line rows).
- Causal goalie features: merge_ok=0.9967, p_backup mean=0.4590, prior GSAx nonzero=1.0000; strict pre-tip CONFIRMED team rows=44 games=29 dates=['2026-12-09', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22'] name_match=1.0000.
- Read-only odds_hist audit: opened=ro, writes=0, NHL team total/spread rows=0 (market rows: {'player_points': {'rows': 23032, 'events': 389}, 'player_shots_on_goal': {'rows': 41796, 'events': 389}}).
- shadow_quotes.db absent; `fbq404_work/shadow_sim.parquet` used via maker_fill_simulator.py.

## 3. Models, features, and thresholds
- `B1_market_close`: train-only empirical residual location-scale vs closing total/prob/ML anchors. `B1_cont` Gaussian 1.8-sigma is reported only as contrast.
- Models fit on historical train tickers in B1-fair [0.10,0.90] total / [0.10,0.70] spread with L2 (lambda=50.0) offset by logit(B1_fair).
- Feature sets: `v528_chaos` (12 total / 16 spread), `v528_fatigue` (23/29), `v528_full` (64/72).
- Bands: [('35_65', 0.35, 0.6500001), ('75_89', 0.75, 0.8900001)] (primary 35_65); historical band by B1 side fair, F3 band by real ask. Arms: ['ALL', 'YES', 'NO', 'BACKUP_ANY', 'BACKUP_TEAM', 'GSAX_GAP_HIGH', 'CHAOS_HIGH', 'THREE_IN_FOUR_ROAD', 'HIGH_PACE_OPP', 'PULL_AGGR_HIGH'].
- F3 thresholds (train pooled hist): `{"F3": {"total": {"chaos": 5.076829259695471, "pace": 9.36, "pull": 30.3}, "spread": {"chaos": 0.43552153028302015, "pace": 9.44, "pull": 31.3}}}`.
- Creative t2735u candidates included: backup-prob x GSAx gap, goalie volatility x pace, 3-in-4 road x opponent pace/pull, pull x trailing/close/pace, empty-net exposure, two-way rush index, weak-goalie-opponent x rush pace, line-relative interactions.

## 4. F1 / F2 historical bands and performance
- Hist `35_65` band side legs=21,554 (YES=10,777, NO=10,777; games=3,932, dates=528); by_market={'total': 15662, 'spread': 5892}.
- Hist `75_89` band side legs=20,935 (YES=7,522, NO=13,413; games=3,932, dates=528); by_market={'total': 13627, 'spread': 7308}.
- F1: train=1308 games, test=1312 games, gid_overlap=0, date_overlap=0.
  - B1 contrast 35_65__total: Brier B1_market_close=0.2466 vs B1_cont=0.2540; LogLoss 0.6863 vs 0.7033 (n=5,234).
  - B1 contrast 35_65__spread: Brier B1_market_close=0.2379 vs B1_cont=0.2461; LogLoss 0.6686 vs 0.6880 (n=2,184).
  - B1 contrast 75_89__total: Brier B1_market_close=0.1576 vs B1_cont=0.1627; LogLoss 0.4934 vs 0.5218 (n=5,124).
  - B1 contrast 75_89__spread: Brier B1_market_close=0.1538 vs B1_cont=0.1638; LogLoss 0.4850 vs 0.5331 (n=2,219).
  - Top 6 cells by dBrier (F1):
    - 35_65 total v528_chaos HIGH_PACE_OPP n=820 hit=0.5000 Brier B1=0.2483/M=0.2463 dBrier=0.0020 [-0.0002,0.0043] qdate=0.041979; dLL=0.0041 [-0.0005,0.0086] qdate=0.039480
    - 35_65 spread v528_chaos THREE_IN_FOUR_ROAD n=112 hit=0.5000 Brier B1=0.2447/M=0.2428 dBrier=0.0020 [-0.0068,0.0107] qdate=0.337831; dLL=0.0042 [-0.0151,0.0220] qdate=0.302849
    - 75_89 spread v528_chaos THREE_IN_FOUR_ROAD n=276 hit=0.7899 Brier B1=0.1648/M=0.1629 dBrier=0.0020 [-0.0003,0.0044] qdate=0.050975; dLL=0.0063 [-0.0018,0.0141] qdate=0.059470
    - 35_65 total v528_chaos CHAOS_HIGH n=3342 hit=0.5000 Brier B1=0.2468/M=0.2448 dBrier=0.0019 [-0.0000,0.0041] qdate=0.026987; dLL=0.0040 [-0.0006,0.0083] qdate=0.042479
    - 35_65 total v528_chaos THREE_IN_FOUR_ROAD n=1090 hit=0.5000 Brier B1=0.2451/M=0.2432 dBrier=0.0019 [-0.0021,0.0060] qdate=0.163918; dLL=0.0039 [-0.0045,0.0123] qdate=0.174413
    - 35_65 total v528_chaos GSAX_GAP_HIGH n=2194 hit=0.5000 Brier B1=0.2493/M=0.2474 dBrier=0.0019 [-0.0008,0.0048] qdate=0.089455; dLL=0.0039 [-0.0020,0.0096] qdate=0.080960
- F2: train=2620 games, test=1312 games, gid_overlap=0, date_overlap=0.
  - B1 contrast 35_65__total: Brier B1_market_close=0.2467 vs B1_cont=0.2526; LogLoss 0.6865 vs 0.7002 (n=5,240).
  - B1 contrast 35_65__spread: Brier B1_market_close=0.2256 vs B1_cont=0.2270; LogLoss 0.6436 vs 0.6472 (n=1,782).
  - B1 contrast 75_89__total: Brier B1_market_close=0.1474 vs B1_cont=0.1515; LogLoss 0.4694 vs 0.4913 (n=4,982).
  - B1 contrast 75_89__spread: Brier B1_market_close=0.1509 vs B1_cont=0.1591; LogLoss 0.4793 vs 0.5238 (n=2,499).
  - Top 6 cells by dBrier (F2):
    - 35_65 spread v528_full BACKUP_TEAM n=642 hit=0.5000 Brier B1=0.2251/M=0.2220 dBrier=0.0031 [-0.0023,0.0084] qdate=0.131934; dLL=0.0068 [-0.0053,0.0182] qdate=0.124938
    - 35_65 spread v528_fatigue HIGH_PACE_OPP n=540 hit=0.5000 Brier B1=0.2311/M=0.2280 dBrier=0.0031 [-0.0015,0.0078] qdate=0.092454; dLL=0.0068 [-0.0031,0.0173] qdate=0.083458
    - 35_65 spread v528_fatigue BACKUP_TEAM n=642 hit=0.5000 Brier B1=0.2251/M=0.2226 dBrier=0.0025 [-0.0025,0.0073] qdate=0.152924; dLL=0.0054 [-0.0058,0.0162] qdate=0.160420
    - 35_65 total v528_fatigue THREE_IN_FOUR_ROAD n=1210 hit=0.5000 Brier B1=0.2486/M=0.2464 dBrier=0.0023 [-0.0015,0.0060] qdate=0.111944; dLL=0.0046 [-0.0031,0.0121] qdate=0.113943
    - 35_65 spread v528_fatigue BACKUP_ANY n=1090 hit=0.5000 Brier B1=0.2296/M=0.2276 dBrier=0.0020 [-0.0016,0.0057] qdate=0.146927; dLL=0.0043 [-0.0038,0.0121] qdate=0.154423
    - 35_65 spread v528_chaos BACKUP_TEAM n=642 hit=0.5000 Brier B1=0.2251/M=0.2232 dBrier=0.0019 [-0.0021,0.0057] qdate=0.168916; dLL=0.0041 [-0.0045,0.0127] qdate=0.174413

## 5. F3 real-ask performance (Dec-2026 ET dates)
- F3 `35_65` band side legs=654 (YES=333, NO=321; games=118, dates=16); by_market={'total': 464, 'spread': 190}; backup_any=411, backup_team=348, 3in4road=121, confirmed=94, confirmed_backup=70.
- F3 `75_89` band side legs=620 (YES=201, NO=419; games=118, dates=16); by_market={'total': 383, 'spread': 237}; backup_any=387, backup_team=344, 3in4road=128, confirmed=92, confirmed_backup=70.
- Top 12 F3 cells by net-of-fee taker ROI (exact ceil fee):
  - 75_89 spread v528_chaos THREE_IN_FOUR_ROAD n=36 dates=11 games=25 hit=0.9444 ask=0.8278 ROI=0.1206 CI_date=[0.0397,0.1864] p_le0_date=0.002999; hit-ask=0.1167 [0.0490,0.1723] p_date=0.001999; dBrier=-0.0016 [-0.0048,0.0020] p_date=0.808596
  - 75_89 spread v528_fatigue THREE_IN_FOUR_ROAD n=36 dates=11 games=25 hit=0.9444 ask=0.8278 ROI=0.1206 CI_date=[0.0397,0.1864] p_le0_date=0.002999; hit-ask=0.1167 [0.0490,0.1723] p_date=0.001999; dBrier=-0.0012 [-0.0041,0.0017] p_date=0.770615
  - 75_89 spread v528_full THREE_IN_FOUR_ROAD n=36 dates=11 games=25 hit=0.9444 ask=0.8278 ROI=0.1206 CI_date=[0.0397,0.1864] p_le0_date=0.002999; hit-ask=0.1167 [0.0490,0.1723] p_date=0.001999; dBrier=0.0036 [0.0003,0.0071] p_date=0.020490
  - 75_89 spread v528_chaos BACKUP_TEAM n=107 dates=16 games=64 hit=0.9346 ask=0.8222 ROI=0.1154 CI_date=[0.0515,0.1658] p_le0_date=0.001499; hit-ask=0.1123 [0.0638,0.1569] p_date=0.000500; dBrier=0.0009 [-0.0008,0.0024] p_date=0.130935
  - 75_89 spread v528_fatigue BACKUP_TEAM n=107 dates=16 games=64 hit=0.9346 ask=0.8222 ROI=0.1154 CI_date=[0.0515,0.1658] p_le0_date=0.001499; hit-ask=0.1123 [0.0638,0.1569] p_date=0.000500; dBrier=0.0017 [0.0001,0.0030] p_date=0.019990
  - 75_89 spread v528_full BACKUP_TEAM n=107 dates=16 games=64 hit=0.9346 ask=0.8222 ROI=0.1154 CI_date=[0.0515,0.1658] p_le0_date=0.001499; hit-ask=0.1123 [0.0638,0.1569] p_date=0.000500; dBrier=0.0040 [0.0016,0.0069] p_date=0.000500
  - 75_89 spread v528_chaos HIGH_PACE_OPP n=81 dates=16 games=55 hit=0.9136 ask=0.8189 ROI=0.0950 CI_date=[0.0276,0.1537] p_le0_date=0.003998; hit-ask=0.0947 [0.0411,0.1445] p_date=0.001000; dBrier=0.0013 [-0.0006,0.0038] p_date=0.110445
  - 75_89 spread v528_fatigue HIGH_PACE_OPP n=81 dates=16 games=55 hit=0.9136 ask=0.8189 ROI=0.0950 CI_date=[0.0276,0.1537] p_le0_date=0.003998; hit-ask=0.0947 [0.0411,0.1445] p_date=0.001000; dBrier=0.0015 [-0.0008,0.0040] p_date=0.109945
  - 75_89 spread v528_full HIGH_PACE_OPP n=81 dates=16 games=55 hit=0.9136 ask=0.8189 ROI=0.0950 CI_date=[0.0276,0.1537] p_le0_date=0.003998; hit-ask=0.0947 [0.0411,0.1445] p_date=0.001000; dBrier=0.0023 [-0.0006,0.0054] p_date=0.065967
  - 75_89 spread v528_chaos CHAOS_HIGH n=90 dates=16 games=66 hit=0.8778 ask=0.8166 ROI=0.0545 CI_date=[0.0028,0.1099] p_le0_date=0.018491; hit-ask=0.0612 [0.0165,0.1070] p_date=0.004498; dBrier=-0.0000 [-0.0018,0.0021] p_date=0.507246
  - 75_89 spread v528_fatigue CHAOS_HIGH n=90 dates=16 games=66 hit=0.8778 ask=0.8166 ROI=0.0545 CI_date=[0.0028,0.1099] p_le0_date=0.018491; hit-ask=0.0612 [0.0165,0.1070] p_date=0.004498; dBrier=-0.0002 [-0.0016,0.0013] p_date=0.590205
  - 75_89 spread v528_full CHAOS_HIGH n=90 dates=16 games=66 hit=0.8778 ask=0.8166 ROI=0.0545 CI_date=[0.0028,0.1099] p_le0_date=0.018491; hit-ask=0.0612 [0.0165,0.1070] p_date=0.004498; dBrier=0.0016 [-0.0028,0.0060] p_date=0.219890

## 6. Maker adverse-selection simulation
- shadow_sim.parquet via maker_fill_simulator.py: total rows=9989, NHL rows=564, NHL series={'KXNHLPTS': 564}, overlap with FBQ-528 panel=0; target KXNHLTOTAL/KXNHLSPREAD present=['KXNHLTOTAL', 'KXNHLSPREAD']. **No maker claim/gate from shadow cache (zero overlap).**
- Diagnostic-only quote_time_log fill sim (strict min ask<=L at bid / bid+1c, maker ceil fee 1/1.75%; B=2000): cells=20 (error=None).
  - 35_65 total HIGH_PACE_OPP h=60m bid n=152 fill=17 rate=0.112 y_all=0.4803 y_fill=0.5294 AS=0.0491 ROI_fill=0.1125 CI_gid=[-0.4625,0.6750] CI_date=[-0.7812,0.7733]
  - 35_65 total HIGH_PACE_OPP h=60m bid1c n=152 fill=17 rate=0.112 y_all=0.4803 y_fill=0.5294 AS=0.0491 ROI_fill=0.1125 CI_gid=[-0.5025,0.6981] CI_date=[-0.7845,0.7618]
  - 35_65 spread CHAOS_HIGH h=60m bid n=77 fill=5 rate=0.065 y_all=0.4675 y_fill=0.6000 AS=0.1325 ROI_fill=0.1070 CI_gid=[-1.0000,1.0576] CI_date=[-1.0000,1.0677]
  - 35_65 spread CHAOS_HIGH h=60m bid1c n=77 fill=5 rate=0.065 y_all=0.4675 y_fill=0.6000 AS=0.1325 ROI_fill=0.1070 CI_gid=[-1.0000,1.0333] CI_date=[-1.0000,1.0833]
  - 35_65 total CHAOS_HIGH h=60m bid n=143 fill=13 rate=0.091 y_all=0.4965 y_fill=0.4615 AS=-0.0350 ROI_fill=-0.0148 CI_gid=[-0.6705,0.6228] CI_date=[-0.5919,0.6667]
  - 35_65 total CHAOS_HIGH h=60m bid1c n=143 fill=13 rate=0.091 y_all=0.4965 y_fill=0.4615 AS=-0.0350 ROI_fill=-0.0148 CI_gid=[-0.6762,0.6251] CI_date=[-0.6000,0.6456]
  - 35_65 total BACKUP_TEAM h=60m bid n=284 fill=35 rate=0.123 y_all=0.4894 y_fill=0.4286 AS=-0.0609 ROI_fill=-0.1429 CI_gid=[-0.5235,0.2539] CI_date=[-0.5687,0.3771]
  - 35_65 total BACKUP_TEAM h=60m bid1c n=284 fill=35 rate=0.123 y_all=0.4894 y_fill=0.4286 AS=-0.0609 ROI_fill=-0.1429 CI_gid=[-0.5337,0.2719] CI_date=[-0.5471,0.3919]

## 7. Frozen evaluator + blind recompute
- Variant `FBQ528_F3_v528_full_35_65_ALL`, rows=654, dates=16.
- frozen_evaluator error=None; metrics=`{"n": 654, "n_priced": 654, "hit_rate": 0.4892966360856269, "roi_pre_fee": -0.031659690260658846, "roi_post_fee": -0.06882140483821629, "p_value_roi_post_fee_le0": 1.0, "brier_model": 0.2419622869484522, "brier_market": 0.23915351681957184, "brier_skill_vs_market": -0.011744632344250272, "log_loss": 0.67620801353938}`
- blind_recompute=`{"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 654, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-22)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 654, "claimed": 654.0, "units": "count", "recomputed": 654, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.4892966360856269, "claimed": 0.4892966360856269, "units": "fraction", "recomputed": 0.4892966360856269, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.06882140483821629, "claimed": -0.06882140483821629, "units": "fraction", "recomputed": -0.06882140483821629, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier_model", "metric": "brier_model", "claimed_raw": 0.24`
- All temporary prediction files deleted after evaluation.

## 8. Limitations
- F3 KXNHLTOTAL/KXNHLSPREAD real-ask window is Dec-2026 only (16 ET dates after spread<=0.05/filters; global quote_time_log 23 ET dates); per-cell date counts can be <15 for narrow arms/bands.
- 2023-24 goalie logs are synthetic from team_games starter ids; GSAx gap for 2023-24 falls back to 0 unless prior-season Moneypuck data exists (none for 2023-24).
- results.jsonl has no KXNHLTOTAL/KXNHLSPREAD settled rows; settlement is box finals validated against Kalshi settled JSON.
- Maker adverse-selection gate cannot be certified from shadow_sim (zero game-line rows); quote_time_log maker sim is diagnostic only.
- B1_market_close uses de-vig consensus closing anchors from games_analysis.pkl; real-vig audit correlation is reported.

## 9. Artifacts
- Script: `research/freebuff_runs/fbq528_nhl_custom_tempo_backup_goalie_3in4_tail_index.py`
- Metrics: `research/freebuff_runs/fbq528_nhl_custom_tempo_backup_goalie_3in4_tail_index.json`
- Report: `research/freebuff_runs/fbq528_nhl_custom_tempo_backup_goalie_3in4_tail_index.md`
- 5-line summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.
