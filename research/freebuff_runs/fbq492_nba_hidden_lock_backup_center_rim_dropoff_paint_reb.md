# FBQ-492: NBA Hidden Locks (35-70c): Starting Rim-Protector OUT / Foul-Prone Backup-Center Drop-Off -> Opponent Paint Scorer & REB YES
Generated: 2026-12-24T22:46:25.569505-05:00 | Seed: 4922026 | B=2000 | Verdict: **NO EDGE**

## Objective & Hypothesis
- When a team's primary rim protector is OUT or faces a high-foul-draw opponent (whistle-happy crew + foul-prone C), opposing paint scorers and bigs should gain paint FG% / FT opportunities / offensive rebounds; test whether Kalshi 35-70c YES Hidden Locks and 75-89c alt-floor YES props on opposing PTS/REB misprice these triggers vs B1_market_close.
- Counter-hypothesis: any rim-dropoff effect is small relative to vig/fees and B1_market_close is already calibrated; no EDGE.

## Data & Fixed Split
- Historical F1/F2 (real-vig `consensus_main` ONLY, NBA pts/reb YES): total rows=949,971; banned `translated_main_fair` rows=631,421; consensus_main rows=147,886; fair==ask rate=0.000000; featured legs=37,609; by season={'2023-24': 12303, '2024-25': 12896, '2025-26': 12410}; hidden-lock 35-70c rows=37,583. Alt-floor 75-89c is unavailable in real-vig historical main-line feeds (zero rows); alt floors are formal only on real Kalshi alt lines in F3.
- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): quote files=488, quote rows=2,939,804; Dec ET settled dates=19, valid settled ticker-sides=57,444; NBA PTS/REB tickers=7,374 across 16 ET dates; T-60m entry ticker-sides=14,589; line pairs=7,283; main pairs=2,705; alt-floor 75-89c pairs=1,033; matched box=7,283; DNP excluded=0; unmatched=0; featured rows=7,283 over 16 ET dates and 104 games.
- Forward-leg coverage audit: Dec-2026 all-sport legs=24,064 over 16 ET dates; NBA legs=7,280 over 15 ET dates; Multi-date gate(15+ dates, 23k+ valid sides)=True.
- Fixed WF: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 Dec-2026 (16 ET dates) zero-refit models trained on 2023-24..2025-26 real-vig consensus_main. Zero gid overlap; strict chronology; Nov 28-29 excluded; ET slate_date joins everywhere (UTC->America/New_York).
- Thresholds pre-registered: backup C foul-prone pf36 >= 3.5; own team foul-draw rate FTA/FGA >= 0.3; crew high-whistle crew_z >= 0.75; creative paint-funnel top-tertile cutoff from F1 train = 1.494.

## Empirical Box Coupling (Prior-Causal Triggers vs Realized Opponent Paint FG% & OReb)
- **historical_2023_24_to_2025_26** (team-games=7,386, games=3,693, dates=490):
  - rp_out: n_hi=1672, n_lo=5714; d_paintFG=0.0153 CI_gid=[0.0113, 0.0191]; d_ORebRate=0.0137 CI_gid=[0.0094, 0.0177]; d_oppFTA=0.744 CI_gid=[0.352, 1.136]
  - backup_foulprone: n_hi=2777, n_lo=4609; d_paintFG=0.0021 CI_gid=[-0.0015, 0.0054]; d_ORebRate=0.0020 CI_gid=[-0.0018, 0.0056]; d_oppFTA=0.457 CI_gid=[0.139, 0.802]
  - rp_out_and_backup_foulprone: n_hi=610, n_lo=6776; d_paintFG=0.0149 CI_gid=[0.0089, 0.0211]; d_ORebRate=0.0143 CI_gid=[0.0075, 0.0209]; d_oppFTA=0.838 CI_gid=[0.230, 1.456]
  - high_fouldraw_opp: n_hi=815, n_lo=6571; d_paintFG=0.0095 CI_gid=[0.0040, 0.0151]; d_ORebRate=-0.0016 CI_gid=[-0.0070, 0.0041]; d_oppFTA=2.367 CI_gid=[1.820, 2.904]
  - rp_out_x_fouldraw: n_hi=208, n_lo=7178; d_paintFG=0.0218 CI_gid=[0.0119, 0.0311]; d_ORebRate=0.0118 CI_gid=[0.0021, 0.0223]; d_oppFTA=2.289 CI_gid=[1.271, 3.336]
  - stress: n_hi=737, n_lo=6649; d_paintFG=0.0158 CI_gid=[0.0102, 0.0213]; d_ORebRate=0.0148 CI_gid=[0.0086, 0.0210]; d_oppFTA=1.102 CI_gid=[0.546, 1.661]
  - crew_high_whistle: n_hi=1402, n_lo=5984; d_paintFG=0.0028 CI_gid=[-0.0014, 0.0072]; d_ORebRate=-0.0023 CI_gid=[-0.0069, 0.0021]; d_oppFTA=0.386 CI_gid=[-0.071, 0.838]
- **box_2026_27_Oct_Dec** (team-games=906, games=453, dates=62):
  - rp_out: n_hi=202, n_lo=704; d_paintFG=0.0166 CI_gid=[0.0049, 0.0284]; d_ORebRate=0.0078 CI_gid=[-0.0042, 0.0195]; d_oppFTA=1.677 CI_gid=[0.580, 2.733]
  - backup_foulprone: n_hi=387, n_lo=519; d_paintFG=0.0016 CI_gid=[-0.0076, 0.0115]; d_ORebRate=-0.0032 CI_gid=[-0.0128, 0.0071]; d_oppFTA=0.912 CI_gid=[-0.063, 1.871]
  - rp_out_and_backup_foulprone: n_hi=113, n_lo=793; d_paintFG=0.0178 CI_gid=[0.0031, 0.0320]; d_ORebRate=0.0075 CI_gid=[-0.0064, 0.0222]; d_oppFTA=2.178 CI_gid=[0.796, 3.649]
  - high_fouldraw_opp: n_hi=195, n_lo=711; d_paintFG=0.0119 CI_gid=[0.0005, 0.0238]; d_ORebRate=-0.0007 CI_gid=[-0.0119, 0.0109]; d_oppFTA=2.353 CI_gid=[1.122, 3.484]
  - rp_out_x_fouldraw: n_hi=52, n_lo=854; d_paintFG=0.0244 CI_gid=[0.0060, 0.0425]; d_ORebRate=0.0170 CI_gid=[0.0002, 0.0351]; d_oppFTA=2.756 CI_gid=[0.802, 4.810]
  - stress: n_hi=131, n_lo=775; d_paintFG=0.0185 CI_gid=[0.0053, 0.0318]; d_ORebRate=0.0079 CI_gid=[-0.0049, 0.0216]; d_oppFTA=1.765 CI_gid=[0.443, 3.119]

## F1/F2 OOS Probability Results (B1_market_close = real-vig consensus fair; conservative p=max gid/date)
| Fold | Cell | n | B1 Brier | Model Brier | dBrier | CI_gid dBrier | CI_date dBrier | dLL | CI_gid dLL | q_BH | q_Holm |
|---|---|---:|---:|---:|---:|---|---|---:|---|---:|---:|
| F1 | HL_ALL | 12894 | 0.2477 | 0.2488 | 0.0012 | [0.0006, 0.0017] | [0.0006, 0.0017] | 0.0023 | [0.0011, 0.0035] | 1.0000 | 1.0000 |
| F1 | HL_RIM_OUT | 3205 | 0.2486 | 0.2502 | 0.0016 | [0.0002, 0.0029] | [0.0001, 0.0030] | 0.0032 | [0.0003, 0.0058] | 1.0000 | 1.0000 |
| F1 | HL_RIM_OUT_FOUL_BACKUP | 1190 | 0.2488 | 0.2508 | 0.0020 | [-0.0002, 0.0042] | [0.0001, 0.0041] | 0.0041 | [-0.0003, 0.0085] | 1.0000 | 1.0000 |
| F1 | HL_HIGH_FOULDRAW | 747 | 0.2482 | 0.2508 | 0.0026 | [-0.0006, 0.0061] | [-0.0008, 0.0061] | 0.0052 | [-0.0012, 0.0124] | 1.0000 | 1.0000 |
| F1 | HL_RIM_OUT_STRESS | 1263 | 0.2485 | 0.2504 | 0.0019 | [-0.0003, 0.0042] | [-0.0002, 0.0040] | 0.0038 | [-0.0007, 0.0084] | 1.0000 | 1.0000 |
| F1 | HL_PAINT_FUNNEL_CREATIVE | 967 | 0.2474 | 0.2512 | 0.0037 | [0.0014, 0.0062] | [0.0013, 0.0063] | 0.0076 | [0.0028, 0.0124] | 1.0000 | 1.0000 |
| F2 | HL_ALL | 12395 | 0.2480 | 0.2485 | 0.0005 | [-0.0000, 0.0009] | [0.0000, 0.0009] | 0.0009 | [-0.0000, 0.0018] | 1.0000 | 1.0000 |
| F2 | HL_RIM_OUT | 2625 | 0.2479 | 0.2490 | 0.0011 | [-0.0003, 0.0026] | [-0.0003, 0.0028] | 0.0022 | [-0.0006, 0.0052] | 1.0000 | 1.0000 |
| F2 | HL_RIM_OUT_FOUL_BACKUP | 922 | 0.2492 | 0.2508 | 0.0016 | [-0.0013, 0.0043] | [-0.0013, 0.0050] | 0.0033 | [-0.0026, 0.0088] | 1.0000 | 1.0000 |
| F2 | HL_HIGH_FOULDRAW | 1741 | 0.2484 | 0.2476 | -0.0008 | [-0.0020, 0.0005] | [-0.0020, 0.0004] | -0.0016 | [-0.0041, 0.0011] | 1.0000 | 1.0000 |
| F2 | HL_RIM_OUT_STRESS | 1108 | 0.2486 | 0.2499 | 0.0014 | [-0.0012, 0.0037] | [-0.0011, 0.0040] | 0.0028 | [-0.0024, 0.0077] | 1.0000 | 1.0000 |
| F2 | HL_PAINT_FUNNEL_CREATIVE | 2559 | 0.2471 | 0.2469 | -0.0002 | [-0.0013, 0.0009] | [-0.0014, 0.0009] | -0.0004 | [-0.0026, 0.0019] | 1.0000 | 1.0000 |

## F3 Dec-2026 Real Kalshi Results (real asks, exact ceil taker fees, DNP excluded, B=2000 gid/ET-date clustered)
| Cell | n | dates | hit | mean ask | mean mid | Brier B1 | Brier Model | dBrier | ROI all | CI_gid | CI_date | q_BH | Edge n | Edge ROI | Edge CI_gid | Edge CI_date |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|---|
| MAIN_ALL | 503 | 16 | 0.485 | 0.506 | 0.499 | 0.2307 | 0.2330 | 0.0023 | -7.81% | [-16.0%, +1.1%] | [-17.2%, +1.2%] | 0.9995 | 62 | -23.96% | [-41.1%, -5.9%] | [-34.1%, -10.8%] |
| MAIN_RIM_OUT | 63 | 10 | 0.571 | 0.527 | 0.520 | 0.2454 | 0.2537 | 0.0083 | +4.53% | [-16.8%, +21.0%] | [-18.3%, +20.1%] | 0.9540 | 14 | -24.32% | [-66.6%, +16.5%] | [-63.9%, +17.0%] |
| MAIN_RIM_OUT_FOUL_BACKUP | 37 | 7 | 0.595 | 0.531 | 0.524 | 0.2577 | 0.2681 | 0.0103 | +8.00% | [-16.1%, +32.5%] | [-10.6%, +28.2%] | 0.8679 | 0 | - | - | - |
| MAIN_HIGH_FOULDRAW | 78 | 11 | 0.487 | 0.527 | 0.520 | 0.2554 | 0.2604 | 0.0050 | -10.99% | [-35.5%, +8.5%] | [-36.1%, +15.0%] | 0.9995 | 0 | - | - | - |
| MAIN_RIM_OUT_STRESS | 37 | 7 | 0.595 | 0.531 | 0.524 | 0.2577 | 0.2681 | 0.0103 | +8.00% | [-15.3%, +31.3%] | [-13.8%, +27.3%] | 0.8679 | 0 | - | - | - |
| MAIN_PAINT_FUNNEL_CREATIVE | 66 | 10 | 0.485 | 0.506 | 0.498 | 0.2629 | 0.2704 | 0.0075 | -7.89% | [-37.4%, +19.0%] | [-36.4%, +16.8%] | 0.9995 | 0 | - | - | - |
| ALT_ALL | 1033 | 16 | 0.833 | 0.840 | 0.832 | 0.1365 | 0.1369 | 0.0004 | -2.27% | [-4.9%, +0.6%] | [-5.1%, +0.8%] | 0.9995 | 301 | -2.42% | [-7.2%, +2.1%] | [-6.9%, +2.9%] |
| ALT_RIM_OUT | 115 | 11 | 0.835 | 0.838 | 0.830 | 0.1357 | 0.1373 | 0.0016 | -1.95% | [-10.7%, +5.9%] | [-6.6%, +5.7%] | 0.9995 | 30 | -9.31% | [-33.5%, +9.6%] | [-23.0%, +5.8%] |
| ALT_RIM_OUT_FOUL_BACKUP | 69 | 8 | 0.899 | 0.844 | 0.837 | 0.0942 | 0.0929 | -0.0013 | +4.84% | [-5.0%, +13.6%] | [-2.3%, +13.5%] | 0.7621 | 15 | +10.32% | [-1.5%, +19.3%] | [-1.7%, +19.5%] |
| ALT_HIGH_FOULDRAW | 166 | 11 | 0.861 | 0.844 | 0.836 | 0.1182 | 0.1182 | 0.0000 | +0.57% | [-6.2%, +6.5%] | [-6.4%, +6.6%] | 0.9540 | 50 | -2.10% | [-12.6%, +7.8%] | [-11.8%, +7.6%] |
| ALT_RIM_OUT_STRESS | 69 | 8 | 0.899 | 0.844 | 0.837 | 0.0942 | 0.0929 | -0.0013 | +4.84% | [-5.1%, +13.2%] | [-2.2%, +13.2%] | 0.7621 | 15 | +10.32% | [-1.6%, +19.3%] | [-1.5%, +19.3%] |
| ALT_PAINT_FUNNEL_CREATIVE | 131 | 11 | 0.863 | 0.845 | 0.837 | 0.1157 | 0.1164 | 0.0007 | +0.59% | [-6.7%, +7.4%] | [-7.9%, +8.9%] | 0.9540 | 40 | -6.68% | [-19.2%, +4.6%] | [-22.2%, +10.0%] |

## Guardrail-3 Shadow Maker Simulation (shadow_sim.parquet, strict min ask <= L pre-tip, B=2000)
- Shadow cache rows=9,989; NBA PTS/REB YES matched rows=1,586; dates=9 (2026-12-08..2026-12-21); DNP excluded=0; unmatched=0.
| Cell | fill type | n | n_fill | fill_rate | y_fill | adverse_vs_all | ROI_fill_ceil | CI_gid ROI | CI_date ROI |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| ALL_YES | bid | 1586 | 319 | 0.201 | 0.596 | 0.0382 | -2.91% | [-11.7%, +5.2%] | [-12.6%, +3.0%] |
| ALL_YES | bid1c | 1586 | 540 | 0.340 | 0.585 | 0.0278 | -2.74% | [-9.1%, +3.5%] | [-8.8%, +3.0%] |
| MAIN_35_70 | bid | 159 | 41 | 0.258 | 0.415 | -0.0382 | -16.58% | [-56.2%, +26.9%] | [-61.4%, +58.0%] |
| MAIN_35_70 | bid1c | 159 | 64 | 0.403 | 0.406 | -0.0466 | -16.18% | [-46.8%, +16.7%] | [-48.7%, +40.4%] |
| ALT_75_89 | bid | 338 | 82 | 0.243 | 0.829 | 0.0068 | -0.85% | [-12.3%, +8.6%] | [-9.3%, +6.6%] |
| ALT_75_89 | bid1c | 338 | 128 | 0.379 | 0.828 | 0.0056 | -1.49% | [-9.5%, +6.1%] | [-8.6%, +5.3%] |
| RIM_OUT | bid | 126 | 22 | 0.175 | 0.545 | -0.0180 | -6.18% | [-36.1%, +31.6%] | [-32.1%, +32.1%] |
| RIM_OUT | bid1c | 126 | 42 | 0.333 | 0.524 | -0.0397 | -3.93% | [-22.0%, +10.2%] | [-13.7%, +7.5%] |
| RIM_OUT_FOUL_BACKUP | bid | 78 | 13 | 0.167 | 0.538 | -0.0641 | -20.81% | [-51.2%, +27.1%] | [-37.2%, +18.6%] |
| RIM_OUT_FOUL_BACKUP | bid1c | 78 | 25 | 0.321 | 0.520 | -0.0826 | -7.01% | [-30.4%, +20.3%] | [-15.3%, +11.0%] |
| HIGH_FOULDRAW | bid | 214 | 42 | 0.196 | 0.595 | 0.0111 | +5.44% | [-20.6%, +33.2%] | [-22.9%, +23.3%] |
| HIGH_FOULDRAW | bid1c | 214 | 69 | 0.322 | 0.594 | 0.0101 | +2.76% | [-12.3%, +20.0%] | [-13.7%, +12.9%] |
| RIM_OUT_STRESS | bid | 78 | 13 | 0.167 | 0.538 | -0.0641 | -20.81% | [-59.7%, +25.3%] | [-37.7%, +16.3%] |
| RIM_OUT_STRESS | bid1c | 78 | 25 | 0.321 | 0.520 | -0.0826 | -7.01% | [-33.1%, +19.2%] | [-15.3%, +11.0%] |

## Multiplicity, Pass/Fail Gate and Verdict
- Formal tests=44; BH q<=0.05=0; Holm q<=0.05=0; B=2000 gid and ET-date clustered bootstrap; conservative p=max(cluster p).
- Coverage gate=True; EDGE cells=[]; DEPLOYABLE_FIX cells=[].
  - HL_ALL: F1_Brier=False F1_LL=False F2_Brier=False F2_LL=False prob_pass=False F3_ROI_pass=False.
  - HL_RIM_OUT: F1_Brier=False F1_LL=False F2_Brier=False F2_LL=False prob_pass=False F3_ROI_pass=False.
  - HL_RIM_OUT_FOUL_BACKUP: F1_Brier=False F1_LL=False F2_Brier=False F2_LL=False prob_pass=False F3_ROI_pass=False.
  - HL_HIGH_FOULDRAW: F1_Brier=False F1_LL=False F2_Brier=False F2_LL=False prob_pass=False F3_ROI_pass=False.
  - HL_RIM_OUT_STRESS: F1_Brier=False F1_LL=False F2_Brier=False F2_LL=False prob_pass=False F3_ROI_pass=False.
  - HL_PAINT_FUNNEL_CREATIVE: F1_Brier=False F1_LL=False F2_Brier=False F2_LL=False prob_pass=False F3_ROI_pass=False.
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

## Limitations
- Historical OUT trigger is an absence proxy from the active/played box panel (official pre-tip injury timestamps exist only from late Nov 2026; F3 uses box absence plus pre-tip injury snapshot cross-check). Historical F1/F2 ask is real-vig sportsbook consensus, not executable Kalshi ask; F3 ROI uses real Kalshi asks with exact ceil taker fees.
- Referee crew data (`data/nba_factors/officials.pkl`) covers historical seasons but not Dec-2026 F3; crew-whistle effects are measured in empirical box coupling and F1/F2 sensitivity diagnostics only.
- Historical real-vig main-line feeds contain zero 75-89c alt-floor quotes; alt floors are evaluated formally only on real Kalshi alt lines in F3. Historical alt-line fields in fs_nba_base are synthetic normal-implied and are NOT used for ROI/EDGE claims.
- Empirical paint FG% is a box-score proxy: non-3PT FG% allowed = (o_fgm - o_tpm)/(o_fga - o_tpa); no shot-location tracking data available.

## Artifacts and Compliance
- Artifacts: `fbq492_nba_hidden_lock_backup_center_rim_dropoff_paint_reb.py`, `fbq492_nba_hidden_lock_backup_center_rim_dropoff_paint_reb.json`, `fbq492_nba_hidden_lock_backup_center_rim_dropoff_paint_reb.md`; 5-line summary appended to `MASTER_FINDINGS.md`.
- Inputs read-only derived files: fs_nba_base.parquet, fs_parlay_legs.parquet, fs_parlay_forward_legs.parquet, data/nba_factors/team_games.pkl, data/nba_factors/player_features.pkl, data/nba_factors/officials.pkl, data/raw/nba_box, data/raw/nba_v2/box, data/raw/nba_v2/injuries, research/model_continuous/quote_time_log, research/forward_tracker/results.jsonl, fbq404_work/shadow_sim.parquet, maker_fill_simulator.py. `data/odds_hist.db` was not opened; `shadow_quotes.db` was offloaded (guardrail-3 cache shadow_sim.parquet used).
- Frozen evaluator on primary F3 panel: n=1536, brier_model=0.1684, brier_market=0.1673, log_loss=0.5138; blind_recompute=PROMOTE_OK (n_recomputed=1536).
- `translated_main_fair` rows used=0; ET slate_date joins; Nov 28-29 excluded; DNP excluded; frozen_evaluator+blind_recompute run on primary F3 predictions and temp prediction files deleted; no live wiring, bets, APIs, secrets, DB writes, git commit/push.
