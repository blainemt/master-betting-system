# FBQ-FS-20261229-1735-0122 — Goalie workload/congestion and back-to-back unders (NHL team totals + saves props) — new variants U1-U12

**Verdict: NO EDGE / NOT DEPLOYABLE (research only, fail-closed on strict dual baseline).**
**Generated:** 2026-12-29T21:10:59-05:00  |  **Seed:** 20261229  |  **Bootstrap B:** 2000  |  **Primary variant:** `U1_tb_backup_3in4`

Scope: hypothesis family `goalie_fatigue_b2b_unders` (NHL only). Tests whether backup / back-to-back goalie spots and workload-congestion shift NHL team totals (real sportsbook alternate-total odds 2024-26 and Dec-2026 KXNHLTOTAL real Kalshi asks) and goalie saves props (real Dabble board lines Nov 2026 + large-sample saves outcome panel), including near-miss lines and the inverse UNDER side. This run adds 12 NEW preregistered workload/congestion variants (U1-U12) plus 2 prior anchors (V0, S1). Research only: no bets/orders/APIs, no live model edits, no SQLite opened, no git commit/push. All new files are under `research/freebuff_runs/`.

## 1. Bottom line
- **650 ledger rows (468 formal)** from 14 team-total variants (2 anchors + 12 new) and saves-prop diagnostics. Formal cells with q_bh_gid<=0.05: **29** (0 outside `SAVES_OUTCOME`); q_bh_date<=0.05: **0**; Holm: **0**; family-wise BH: **42**. No ROI or calibration cell survives BH/Holm on both game and date clusters.
- **Team totals: no shift beyond the pregame line.** Primary `U1_tb_backup_3in4` trigger games F1/F2/F3 = 139/184/18 (F3 10 ET dates). Descriptive diff_total F1 -0.179 (p=0.4298), F2 -0.213 (p=0.2739), F3 +0.159 (p=0.7686); diff_bias -0.220/-0.366/+0.161 (p=0.3338/0.0610/0.7416). Under-rate differences +7.04%/+5.58%/-6.48% (p=0.1259/0.1599/0.5827). No significance in any fold.
- **Calibration adds no robust OOS skill.** Primary coef_b F1/F2/F3 = -0.0014/-0.0765/-0.1073; dBrier 0.000003/0.000035/-0.000321 (p=0.0370/0.3648/0.7371); no positive BH-significant dBrier/dLogLoss cell. Real sportsbook no-vig consensus / Kalshi mid tie or beat the model on Brier in every fold.
- **Real-price ROI is negative or insignificant on both sides.** Primary F3 all-over +2.02%, all-under -12.01%, near-main over +4.43%, near-main under -18.70% (n=158 tickers, 18 games, 10 ET dates). F1/F2 similarly negative or CI-spanning-zero. Inverse UNDER side is not significantly positive in any F3 cell.
- **Near-miss lines show no consistent fatigue interaction.** Primary trigger vs non-trigger near-miss shares: F1 22.62% vs 23.26%, F2 18.90% vs 19.69%, F3 22.15% vs 20.02%. Near-miss ROI subsets are ex-post selection-biased diagnostics (formal=False); F3 near-miss inverse UNDER ROI -10.95% is not a tradable edge.
- **Saves props:** large-sample outcome panel (6,470 starter appearances) shows backup / b2b starters make more saves and face more shots (backup_any +0.54 saves / +0.66 SA; team_b2b +0.88 / +1.00; team_b2b_backup +1.15 / +1.31; global BH q<=0.05 in SAVES_OUTCOME family, outcome-only no price). Real Dabble saves-prop lines exist only for Nov 10-14 2026 (5 ET dates, 60 matched starter props, 35 games): ALL over hit 56.7%, over ROI +14.57%, under ROI -13.43%, near-miss share (|saves-line|=0.5) +20.00%; TEAM_B2B/TEAM_B2B_BACKUP n=2. Diagnostic only (<15-date gate), no EDGE claim.
- **Maker adverse-selection sim was run** on `fbq404_work/shadow_sim.parquet`: scanned 564 NHL rows, series {'KXNHLPTS': 564}, overlap with 1132 KXNHLTOTAL tickers = **0** -> maker_claim_allowed=False. No maker ROI/EDGE claim is made.
- **Frozen evaluator + blind recompute:** F3 primary 2264 side rows / 17 ET dates: hit +50.00%, post-fee ROI -6.27% (CI [-0.15933750024145032, 0.04736225840686029], p=0.8806), Brier model 0.140290 vs ask 0.140106 (skill -0.001315), logloss 0.43464, ECE 0.00946. Blind recompute `REPRO_OK_NO_EDGE` (reproduction_ok=True, promotion_edge=FAIL, split {'status': 'CLEAN', 'checks': ['dates parseable (2026-12-03 .. 2026-12-26)']}); post-fee ROI is strongly negative and Brier skill vs ask is negative -> NO EDGE.

## 2. Data and coverage (read-only derived files, all data <= 2026-12-26)
- Historical games: **3932** games, seasons {'2024-25': 1312, '2025-26': 1312, '2023-24': 1308}, dates 2023-10-10..2026-04-16; closing real-vig anchors `close_tot`/`close_p_over` from prior verified panels; zero `translated_main_fair` columns loaded.
- Real sportsbook alternate-total odds (`fbq797_nhl_alts_raw.parquet`, 4-7 books, latest pre-tip snapshot per book, best decimal price across books, half-integer lines only): **22,670 game-line rows / 2,547 games** in {'2025-26': 12628, '2024-25': 10042} (2023-24 has no alt odds; used for F1 training via close anchors only).
- F3 Dec-2026 KXNHLTOTAL from `quote_time_log` (ET slate_date, real asks, spread<=0.05): **1132 tickers / 129 games / 17 ET dates (2026-12-03..2026-12-26)**; feature coverage {'date_mismatch': 0, 'bk_flag_merge_ok': 1.0, 'gw_feature_merge_ok': 1.0, 'fatigue_any_share': 0.046512, 'backup_any_share': 0.697674, 'team_b2b_any_share': 0.24031, 'conf_ticker_share': 0.142226}.
- **Global F3 audit <= 2026-12-26:** quote_time_log 3,087,642 rows / 68,254 legs / 1,094 games / 24 ET dates; results.jsonl 35,508 rows / 24 settled dates; full 15+ date / 23k+ leg gate = **True**.
- Saves-prop coverage: outcome panel **6,470 starter appearances / 3,235 games** ({'2024-25': 2624, '2025-26': 2624, '2026-27': 1222}, max date 2026-12-26); Dabble board **60 matched starter props / 35 games / 5 ET dates** ['2026-11-10', '2026-11-11', '2026-11-12', '2026-11-13', '2026-11-14'].

### Leakage / validity guards (all checks pass: `all_pass=True`)
- Date cutoff <= 2026-12-26 on every panel: {'hist_games_max': '2026-04-16', 'hist_alt_max': '2026-04-16', 'f3_panel_sd_max': '2026-12-26', 'f3_panel_date_max': '2026-12-26', 'saves_outcome_max': '2026-12-26', 'saves_dabble_et_max': '2026-11-14'}.
- ET slate-date joins: F3 `game_start_utc` -> America/New_York equals `sd` with date_mismatch=0, pre-tip snapshot share=1.0. No raw UTC `[:10]` slicing on box-score JSON.
- Causal goalie workload: independently recomputed from `goalie_starter_flags` each starter's strictly prior start shotsAgainst and rest days; agreement 1.0/1.0 (n=3840/3827).
- Causal backup/team_b2b flags recomputed from strictly prior games: agreement 1.0/1.0 (n=3891).
- Merge gates: alt gid merge True; F3 own-game mapping True (129 games / 17 dates); F3 full coverage gate True; real asks present True; Dabble saves real pregame True; no translated_main_fair columns True.
- No SQLite/master.db/pm.db/snapshots.db/WAL/SHM opened; no credential files read; no live model code edited; no bets or APIs; no git commit/push.

## 3. Variants tested (pre-registered; all counted in ledger)
| id | definition | F1/F2/F3 test trigger games |
|---|---|---:|
| `V0_b2b_goalie` | ANCHOR (prior 0050 baseline): either starter played on the previous calendar day (g_b2b=1) | 44/47/10 |
| `S1_b2b_backup_fresh_opp` | ANCHOR (prior 1554 primary): either side on team_b2b with backup starter AND opposing starter rest>=3 | 186/196/17 |
| `U1_tb_backup_3in4` | PRIMARY: either team on team_b2b with backup starter AND same team also played 3 games in 4 days (three_in_four) | 139/184/18 |
| `U2_tb_backup_opp3in4` | NEW: either team on team_b2b with backup starter AND opponent also played 3 games in 4 days | 44/93/6 |
| `U3_starter_sa3_ge32` | NEW: either starter prior-3-start mean shotsAgainst >= 32 (heavy recent workload) | 367/323/17 |
| `U4_starter_sa5_ge31` | NEW: either starter prior-5-start mean shotsAgainst >= 31 (heavy recent 5-start workload) | 391/347/17 |
| `U5_starter_highsa_cnt3_ge2` | NEW: either starter had >=2 games with 35+ shotsAgainst in last 3 starts | 202/160/11 |
| `U6_starter_fatigue_sev_ge5` | NEW: either starter gw_fatigue_severity >= 5 (scheduled fatigue severity flag) | 103/89/6 |
| `U7_tb_backup_bothbackup` | NEW: either team on team_b2b with backup starter AND opposing starter is also a backup | 98/114/14 |
| `U8_tb_nonbackup_3in4` | NEW: either team on team_b2b with non-backup starter AND same team also played 3 games in 4 days | 81/84/7 |
| `U9_tb_backup_opp_save_lt88` | NEW: team_b2b + backup starter AND opponent team season save_pct < 0.88 | 73/100/12 |
| `U10_starter_sv3_le88` | NEW: either starter prior-3-start save pct <= 0.88 (cold recent form) | 612/694/68 |
| `U11_tb_backup_totalmean_le59` | NEW: team_b2b + backup starter AND rolling game total_mean <= 5.9 (low-scoring environment) | 113/69/7 |
| `U12_backup_opp_tb` | NEW: either backup starter facing an opponent on team_b2b (fresh team backup vs tired opponent) | 155/185/16 |

Walk-forward folds: **F1** train 2023-24 -> test 2024-25; **F2** train 2023-24+2024-25 -> test 2025-26; **F3** train 2023-24..2025-26 -> test Dec-2026 KXNHLTOTAL real asks. F1/F2 alternative-line probabilities use the B1 market-close empirical residual model; the variant adjustment is a 1-feature L2 logistic offset on logit(B1), fit only on training tickers (fair B1 0.10-0.90). ROI universes: all, near_main (|line-main|<=1.0); both OVER and inverse UNDER sides. Near-miss = |actual total - line| = 0.5; thresholds are fixed constants preregistered before test evaluation.

## 4. Out-of-sample results
### 4a. Descriptive total-goal effect vs pregame line (all variants)
| variant | F1 trig | F1 diff_total [CI] p | F1 diff_bias (p) | F2 trig | F2 diff_total [CI] p | F2 diff_bias (p) | F3 trig | F3 diff_total [CI] p | F3 diff_bias (p) |
|---|---:|---|---|---:|---|---|---:|---|---|
| `V0_b2b_goalie` | 44 | +0.034 [-0.69, 0.77] p=0.9375 | +0.046 (0.8606) | 47 | -0.087 [-0.79, 0.59] p=0.8016 | -0.313 (0.4098) | 10 | +1.172 [-0.35, 2.64] p=0.1229 | +1.077 (0.1609) |
| `S1_b2b_backup_fresh_opp` | 186 | -0.006 [-0.38, 0.37] p=0.9775 | -0.127 (0.5397) | 196 | -0.202 [-0.55, 0.14] p=0.2509 | -0.331 (0.0630) | 17 | -0.076 [-1.22, 1.09] p=0.8876 | -0.149 (0.7996) |
| `U1_tb_backup_3in4` | 139 | -0.179 [-0.60, 0.24] p=0.4298 | -0.220 (0.3338) | 184 | -0.213 [-0.61, 0.17] p=0.2739 | -0.366 (0.0610) | 18 | +0.159 [-0.97, 1.24] p=0.7686 | +0.161 (0.7416) |
| `U2_tb_backup_opp3in4` | 44 | +0.034 [-0.62, 0.68] p=0.9335 | -0.024 (0.9275) | 93 | -0.262 [-0.79, 0.26] p=0.3488 | -0.343 (0.1919) | 6 | -0.089 [-2.03, 2.02] p=0.9354 | -0.234 (0.8058) |
| `U3_starter_sa3_ge32` | 367 | +0.047 [-0.23, 0.32] p=0.7286 | -0.093 (0.5377) | 323 | -0.020 [-0.32, 0.26] p=0.8786 | -0.078 (0.5677) | 17 | +1.008 [-0.35, 2.29] p=0.1329 | +1.070 (0.1199) |
| `U4_starter_sa5_ge31` | 391 | +0.009 [-0.26, 0.29] p=0.9835 | -0.085 (0.5857) | 347 | -0.086 [-0.34, 0.18] p=0.5277 | -0.182 (0.1709) | 17 | +0.602 [-0.80, 1.96] p=0.4158 | +0.596 (0.3978) |
| `U5_starter_highsa_cnt3_ge2` | 202 | +0.279 [-0.07, 0.61] p=0.1079 | +0.111 (0.5197) | 160 | -0.125 [-0.46, 0.22] p=0.4608 | -0.132 (0.4758) | 11 | +1.232 [-0.71, 3.05] p=0.2089 | +1.305 (0.1919) |
| `U6_starter_fatigue_sev_ge5` | 103 | +0.386 [-0.01, 0.80] p=0.0570 | +0.366 (0.0860) | 89 | -0.260 [-0.75, 0.25] p=0.2879 | -0.252 (0.2969) | 6 | +0.085 [-2.27, 2.65] p=0.9479 | +0.116 (0.9553) |
| `U7_tb_backup_bothbackup` | 98 | +0.288 [-0.21, 0.83] p=0.2769 | +0.152 (0.5877) | 114 | +0.164 [-0.30, 0.61] p=0.4908 | +0.019 (0.9245) | 14 | -0.149 [-1.31, 1.01] p=0.8086 | -0.143 (0.7996) |
| `U8_tb_nonbackup_3in4` | 81 | -0.191 [-0.69, 0.29] p=0.4518 | -0.089 (0.7246) | 84 | -0.615 [-1.09, -0.12] p=0.0130 | -0.579 (0.0250) | 7 | +1.521 [-0.63, 3.30] p=0.1370 | +1.413 (0.1260) |
| `U9_tb_backup_opp_save_lt88` | 73 | +0.480 [-0.06, 1.02] p=0.0890 | +0.336 (0.2269) | 100 | +0.267 [-0.24, 0.77] p=0.3018 | +0.049 (0.8266) | 12 | -0.002 [-1.42, 1.36] p=0.9695 | -0.108 (0.8876) |
| `U10_starter_sv3_le88` | 612 | +0.023 [-0.23, 0.28] p=0.8506 | -0.110 (0.4008) | 694 | -0.132 [-0.38, 0.12] p=0.3118 | -0.226 (0.0770) | 68 | +0.452 [-0.40, 1.26] p=0.2869 | +0.379 (0.3608) |
| `U11_tb_backup_totalmean_le59` | 113 | -0.330 [-0.78, 0.12] p=0.1389 | -0.169 (0.4618) | 69 | -0.543 [-1.11, 0.07] p=0.0790 | -0.340 (0.2459) | 7 | +0.464 [-1.43, 2.00] p=0.5790 | +0.507 (0.5560) |
| `U12_backup_opp_tb` | 155 | +0.077 [-0.31, 0.50] p=0.7106 | -0.060 (0.7776) | 185 | -0.126 [-0.49, 0.26] p=0.5057 | -0.218 (0.2329) | 16 | +0.093 [-1.01, 1.13] p=0.8646 | +0.079 (0.9095) |

Primary `U1_tb_backup_3in4` is slightly negative on totals in F1/F2 but positive in F3 and never significant: diff_total -0.179/-0.213/+0.159 and diff_bias -0.220/-0.366/+0.161 across F1/F2/F3. No variant shows a significant total-goal shift consistent across folds after multiplicity.

### 4b. Calibration (Brier / log-loss and ECE) — primary and anchors
| fold | variant | n tickers | coef b | Brier baseline | Brier model | dBrier | dBrier 95% CI (gid) | p | ECE baseline | ECE model |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| F1 | `V0_b2b_goalie` | 7872 | -0.1465 | 0.18786 | 0.18784 | 0.000024 | [-0.00017, 0.00021] | 0.3978 | 0.0180 | 0.0174 |
| F1 | `S1_b2b_backup_fresh_opp` | 7872 | 0.0245 | 0.18786 | 0.18790 | -0.000042 | [-0.00011, 0.00002] | 0.9000 | 0.0180 | 0.0184 |
| F1 | `U1_tb_backup_3in4` | 7872 | -0.0014 | 0.18786 | 0.18786 | 0.000003 | [-0.00000, 0.00001] | 0.0370 | 0.0180 | 0.0180 |
| F2 | `V0_b2b_goalie` | 7872 | -0.1114 | 0.18275 | 0.18278 | -0.000034 | [-0.00018, 0.00012] | 0.6732 | 0.0162 | 0.0171 |
| F2 | `S1_b2b_backup_fresh_opp` | 7872 | -0.0101 | 0.18275 | 0.18274 | 0.000008 | [-0.00002, 0.00003] | 0.2839 | 0.0162 | 0.0165 |
| F2 | `U1_tb_backup_3in4` | 7872 | -0.0765 | 0.18275 | 0.18271 | 0.000035 | [-0.00017, 0.00024] | 0.3648 | 0.0162 | 0.0181 |
| F3 | `V0_b2b_goalie` | 785 | -0.0818 | 0.18298 | 0.18342 | -0.000447 | [-0.00108, 0.00010] | 0.9430 | 0.0207 | 0.0194 |
| F3 | `S1_b2b_backup_fresh_opp` | 785 | -0.0565 | 0.18298 | 0.18299 | -0.000015 | [-0.00047, 0.00047] | 0.5027 | 0.0207 | 0.0185 |
| F3 | `U1_tb_backup_3in4` | 785 | -0.1073 | 0.18298 | 0.18330 | -0.000321 | [-0.00118, 0.00060] | 0.7371 | 0.0207 | 0.0148 |

Real-price calibration comparison (primary `U1_tb_backup_3in4`):
- F1 real alt rows (n=9,989): Brier market consensus 0.15355 vs B1 0.15369 vs model 0.15368; dBrier_vs_consensus -0.000137 CI [-0.00103, 0.00076]; logloss consensus 0.47159 vs model 0.47061.
- F2 real alt rows (n=10,243): Brier market consensus 0.14873 vs B1 0.14906 vs model 0.14904; dBrier_vs_consensus -0.000312 CI [-0.00123, 0.00067]; logloss consensus 0.45943 vs model 0.45934.
- F3 KXNHLTOTAL tickers (n=785, primary): Brier Kalshi mid 0.18298 vs model 0.18330; dBrier -0.000321 CI [-0.00118, 0.00060] p=0.7371; logloss mid 0.54823 vs model 0.54910; ECE mid 0.0207 vs model 0.0148 — no improvement over market mid.

### 4c. Out-of-sample real-price ROI (primary `U1_tb_backup_3in4`; OVER and inverse UNDER)
Historical F1/F2: real sportsbook best decimal odds, half-integer lines; F3: real Kalshi ask + exact ceil 7% taker fee. `near_main` = |line - main_line| <= 1.0. Cluster bootstrap p is one-sided p(ROI<=0) by game.
| fold | universe | side | n | games | dates | hit | ROI | 95% CI (gid) | p (gid) |
|---|---|---|---:|---:|---:|---:|---:|---|---:|
| F1 | all | over | 1070 | 135 | 73 | 0.465 | -15.28% | [-29.46%, +0.78%] | 0.9700 |
| F1 | all | under | 1070 | 135 | 73 | 0.535 | +1.96% | [-13.10%, +18.66%] | 0.4323 |
| F1 | near_main | over | 405 | 135 | 73 | 0.447 | -14.96% | [-28.94%, -0.72%] | 0.9810 |
| F1 | near_main | under | 405 | 135 | 73 | 0.553 | +8.46% | [-5.95%, +22.57%] | 0.1379 |
| F2 | all | over | 1804 | 181 | 84 | 0.410 | -13.43% | [-31.11%, +7.89%] | 0.8971 |
| F2 | all | under | 1804 | 181 | 84 | 0.590 | -2.10% | [-13.85%, +10.01%] | 0.6667 |
| F2 | near_main | over | 542 | 181 | 84 | 0.448 | -13.53% | [-25.97%, -0.67%] | 0.9795 |
| F2 | near_main | under | 542 | 181 | 84 | 0.552 | +5.54% | [-7.35%, +18.49%] | 0.2049 |
| F3 | all | over | 158 | 18 | 10 | 0.608 | +2.02% | [-16.68%, +20.33%] | 0.4198 |
| F3 | all | under | 158 | 18 | 10 | 0.392 | -12.01% | [-36.17%, +13.02%] | 0.8316 |
| F3 | near_main | over | 50 | 18 | 10 | 0.660 | +4.43% | [-27.01%, +32.64%] | 0.3833 |
| F3 | near_main | under | 50 | 18 | 10 | 0.340 | -18.70% | [-61.45%, +28.87%] | 0.7701 |

All primary ROI cells fail the multiplicity gate (q_bh_gid>0.05). Above/below-main rung cells are in the ledger and JSON.

### 4d. Primary near-miss lines and inverse side (trigger vs non-trigger)
| fold | group | n lines | games | near-miss share | near-miss over hit | near-miss over ROI* | near-miss under ROI* |
|---|---|---:|---:|---:|---:|---:|---:|
| F1 | trigger | 1070 | 135 | +22.62% | +49.59% | +0.45% | +50.59% |
| F1 | non_trigger | 8972 | 1129 | +23.26% | +50.46% | NA | NA |
| F2 | trigger | 1804 | 181 | +18.90% | +50.15% | +51.16% | +38.25% |
| F2 | non_trigger | 10824 | 1102 | +19.69% | +49.88% | NA | NA |
| F3 | trigger | 158 | 18 | +22.15% | +51.43% | +2.97% | -10.95% |
| F3 | non_trigger | 974 | 111 | +20.02% | +50.26% | NA | NA |

*Near-miss ROI is an ex-post outcome-conditioned subset diagnostic (`formal=False`): both OVER and UNDER sides are inflated by selecting lines that finished within 0.5 goals of the total and by cross-book best-price selection; it is NOT tradable or EDGE evidence. Only near-miss shares and hit rates by trigger group are informative.

### 4e. Saves props — Dabble real lines (Nov 2026) and large-sample outcome panel
| trigger | n | dates | near-miss share | mean bias (saves-line) [CI] p | under hit | under ROI | over ROI |
|---|---:|---:|---:|---|---:|---:|---:|
| `ALL` | 60 | 5 | +20.00% | +0.38 [-1.27, 2.03] p=0.6447 | +43.33% | -13.43% | +14.57% |
| `BACKUP_ANY` | 25 | 5 | +32.00% | +1.26 [-0.78, 3.33] p=0.2049 | +48.00% | -3.04% | +5.12% |
| `NON_BACKUP` | 35 | 5 | +11.43% | -0.24 [-2.32, 2.21] p=0.8156 | +40.00% | -20.86% | +21.31% |
| `TEAM_B2B` | 2 | 2 | +100.00% | -0.50 [-0.50, -0.50] p=0.0010 | +100.00% | +97.00% | -100.00% |
| `TEAM_B2B_BACKUP` | 2 | 2 | +100.00% | -0.50 [-0.50, -0.50] p=0.0010 | +100.00% | +97.00% | -100.00% |
| `ANY_B2B` | 2 | 2 | +100.00% | -0.50 [-0.50, -0.50] p=0.0010 | +100.00% | +97.00% | -100.00% |
| `OPP_BACKUP` | 24 | 5 | +20.83% | +1.54 [-1.04, 4.45] p=0.2389 | +45.83% | -7.79% | +10.75% |
| `OPP_TEAM_B2B` | 3 | 2 | +33.33% | +0.17 [-4.50, 4.50] p=0.7456 | +33.33% | -33.67% | +33.00% |
| `S1_SAVES_BACKUP_LOWSHARE` | 10 | 4 | +30.00% | +1.90 [-1.40, 5.00] p=0.2709 | +50.00% | -0.70% | +1.00% |
| `S2_SAVES_BACKUP_REST_GE4` | 18 | 5 | +44.44% | +1.39 [-0.66, 3.56] p=0.1789 | +44.44% | -9.83% | +12.28% |
| `S3_SAVES_BACKUP_REST_LE2` | 4 | 2 | +0.00% | +1.50 [-6.00, 9.00] p=0.8106 | +50.00% | -1.25% | +3.00% |
| `S5_SAVES_STARTER_CHANGED` | 32 | 5 | +25.00% | +0.88 [-1.50, 3.21] p=0.4418 | +43.75% | -12.47% | +14.12% |
| `S9_SAVES_BACKUP_STARTER_CHANGED` | 20 | 5 | +40.00% | +0.90 [-1.09, 3.18] p=0.3988 | +50.00% | +1.45% | +1.05% |
| `U1_SAVES_BACKUP_TEAM_B2B_LOWSHARE` | 1 | 1 | +100.00% | -0.50 [NA, NA] p=NA | +100.00% | +83.00% | -100.00% |
| `U2_SAVES_BACKUP_OPP_TEAM_B2B` | 1 | 1 | +100.00% | +0.50 [NA, NA] p=NA | +0.00% | -100.00% | +108.00% |
| `U3_SAVES_BACKUP_OPP_BACKUP` | 12 | 4 | +33.33% | -0.50 [-3.42, 2.65] p=0.6877 | +58.33% | +17.58% | -14.25% |

Saves-prop rows are `formal=False` (only 5 ET dates; TEAM_B2B/TEAM_B2B_BACKUP/ANY_B2B n=2). New Dabble trigger diffs vs non-trigger: DIFF_U1_SAVES_BACKUP_TEAM_B2B_LOWSHARE_vs_NON -0.90 (p=0.3407); DIFF_U2_SAVES_BACKUP_OPP_TEAM_B2B_vs_NON +0.12 (p=0.8889); DIFF_U3_SAVES_BACKUP_OPP_BACKUP_vs_NON -1.10 (p=0.5227). The large-sample outcome panel shows backup/b2b starters make more saves (outcome-only, no line/price):
| trigger | n1 | saves diff (p) | shotsAgainst diff (p) | goalsAgainst diff (p) | saves_surprise diff (p) |
|---|---:|---:|---:|---:|---:|
| `BACKUP_ANY` | 2846 | +0.540 (0.0040) | +0.659 (0.0010) | +0.122 (0.0020) | +0.705 (0.0010) |
| `TEAM_B2B` | 990 | +0.881 (0.0010) | +0.996 (0.0010) | +0.118 (0.0310) | +1.036 (0.0010) |
| `G_B2B` | 114 | +0.138 (0.7846) | +0.383 (0.5297) | +0.263 (0.0830) | +0.765 (0.2609) |
| `TEAM_B2B_BACKUP` | 699 | +1.154 (0.0010) | +1.314 (0.0010) | +0.165 (0.0140) | +1.295 (0.0010) |
| `BACKUP_ON_G_B2B` | 52 | +0.440 (0.6377) | +0.521 (0.5937) | +0.111 (0.6337) | +1.252 (0.2559) |
| `S1_SAVES_BACKUP_LOWSHARE` | 1661 | +0.586 (0.0050) | +0.699 (0.0010) | +0.114 (0.0180) | +0.434 (0.0400) |
| `S2_SAVES_BACKUP_REST_GE4` | 2081 | +0.478 (0.0090) | +0.596 (0.0030) | +0.117 (0.0030) | +0.523 (0.0080) |
| `S3_SAVES_BACKUP_REST_LE2` | 389 | +0.347 (0.3278) | +0.377 (0.2939) | +0.041 (0.6507) | +0.710 (0.0840) |
| `S4_SAVES_TEAM_B2B_NONBACKUP` | 291 | +0.070 (0.8876) | +0.057 (0.8956) | -0.015 (0.8826) | +0.234 (0.6057) |
| `S5_SAVES_STARTER_CHANGED` | 3812 | +0.558 (0.0060) | +0.641 (0.0020) | +0.081 (0.0270) | +0.523 (0.0100) |
| `S6_SAVES_BACKUP_HOT_PREV5` | 915 | +1.204 (0.0010) | +1.333 (0.0010) | +0.135 (0.0070) | -3.380 (0.0010) |
| `S7_SAVES_BACKUP_COLD_PREV5` | 1000 | -0.842 (0.0010) | -0.797 (0.0020) | +0.046 (0.3858) | +3.731 (0.0010) |
| `S8_SAVES_G_B2B_NONBACKUP` | 62 | -0.118 (0.9015) | +0.261 (0.7306) | +0.387 (0.0500) | +0.343 (0.6797) |
| `S9_SAVES_BACKUP_STARTER_CHANGED` | 2456 | +0.567 (0.0010) | +0.692 (0.0010) | +0.127 (0.0020) | +0.645 (0.0010) |
| `U1_SAVES_BACKUP_TEAM_B2B_LOWSHARE` | 460 | +1.088 (0.0010) | +1.257 (0.0010) | +0.168 (0.0420) | +0.869 (0.0190) |
| `U2_SAVES_TEAM_B2B_3IN4` | 625 | +0.670 (0.0160) | +0.753 (0.0140) | +0.086 (0.2309) | +1.007 (0.0030) |
| `U3_SAVES_BACKUP_TEAM_B2B_3IN4` | 423 | +1.226 (0.0010) | +1.359 (0.0010) | +0.139 (0.1229) | +1.584 (0.0010) |
| `U4_SAVES_TEAM_B2B_NONBACKUP_SHORTREST` | 62 | -0.118 (0.9015) | +0.261 (0.7306) | +0.387 (0.0500) | +0.343 (0.6797) |

Outcome-only cells with global BH q<=0.05 (29) are in `SAVES_OUTCOME`; they have no market line/price and cannot establish tradable edge.

### 4f. Uncorrected formal cells (p_gid<0.05) and F3 rung candidates
Formal cells with p_gid<0.05: 54 total, of which 7 non-SAVES_OUTCOME; none has q_bh_gid<=0.05 (min q_bh_gid=0.1644). Non-saves examples:
| variant | family | fold | universe | side | metric | n | games | dates | effect | 95% CI (gid) | p_gid | q_bh_gid |
|---|---|---|---|---|---|---:|---:|---:|---:|---|---:|---:|
| `U8_tb_nonbackup_3in4` | DESC | F2 | all_games | mean_total | diff_total | 1312 | 1312 | 167 | -0.61459 | [-1.09451, -0.12223] | 0.0130 | 0.1644 |
| `U8_tb_nonbackup_3in4` | DESC | F2 | all_games | bias_vs_line | diff_bias | 1312 | 1312 | 167 | -0.57864 | [-1.12116, -0.08623] | 0.0250 | 0.2720 |
| `U11_tb_backup_totalmean_le59` | CALIB | F1 | tickers_10_90 | yes | dBrier | 7872 | 1312 | 178 | +0.00015 | [-0.00000, 0.00031] | 0.0275 | 0.2859 |
| `U8_tb_nonbackup_3in4` | DESC | F2 | all_games | under_rate | diff_under_rate | 1312 | 1312 | 167 | +0.12506 | [0.01515, 0.22972] | 0.0330 | 0.3284 |
| `U1_tb_backup_3in4` | CALIB | F1 | tickers_10_90 | yes | dBrier | 7872 | 1312 | 178 | +0.00000 | [-0.00000, 0.00001] | 0.0370 | 0.3606 |
| `U11_tb_backup_totalmean_le59` | CALIB | F1 | tickers_10_90 | yes | dLogLoss | 7872 | 1312 | 178 | +0.00037 | [-0.00003, 0.00076] | 0.0380 | 0.3628 |
| `U1_tb_backup_3in4` | CALIB | F1 | tickers_10_90 | yes | dLogLoss | 7872 | 1312 | 178 | +0.00001 | [-0.00000, 0.00002] | 0.0395 | 0.3669 |

Best formal F3 ROI cells by uncorrected p_gid (none survives BH; all cover <=11 ET dates):
| variant | universe | side | n | games | dates | ROI | 95% CI (gid) | p_gid | q_bh_gid |
|---|---|---|---:|---:|---:|---:|---|---:|---:|
| `V0_b2b_goalie` | all | over | 86 | 10 | 6 | +18.30% | [-9.72%, +42.83%] | 0.0935 | 0.6432 |
| `V0_b2b_goalie` | near_main | over | 26 | 10 | 6 | +24.22% | [-19.26%, +60.77%] | 0.1249 | 0.7549 |
| `U5_starter_highsa_cnt3_ge2` | all | over | 98 | 11 | 8 | +16.72% | [-13.69%, +46.42%] | 0.1489 | 0.7923 |
| `U3_starter_sa3_ge32` | all | over | 151 | 17 | 10 | +12.74% | [-8.50%, +33.91%] | 0.1509 | 0.7923 |
| `U3_starter_sa3_ge32` | near_main | over | 49 | 17 | 10 | +13.38% | [-23.27%, +43.82%] | 0.2149 | 0.9143 |
| `U4_starter_sa5_ge31` | all | over | 149 | 17 | 11 | +6.23% | [-15.77%, +28.66%] | 0.2999 | 0.9439 |
| `U5_starter_highsa_cnt3_ge2` | near_main | over | 32 | 11 | 8 | +11.28% | [-31.71%, +51.52%] | 0.3043 | 0.9439 |
| `U1_tb_backup_3in4` | near_main | over | 50 | 18 | 10 | +4.43% | [-27.01%, +32.64%] | 0.3833 | 1.0000 |

Confirmed pre-tip starter secondary check for primary `U1_tb_backup_3in4`: n=9, games=1, dates=1 (under ROI -28.40%); too small to interpret, diagnostic only.

### 4g. F3 frozen evaluator + blind recompute
- Frozen evaluator (F3 primary `U1_tb_backup_3in4`, 2264 side rows / 17 ET dates): hit +50.00%, ROI pre-fee -2.55%, ROI post-fee -6.27% (cluster 95% CI [-0.15933750024145032, 0.04736225840686029], p(ROI<=0)=0.8806), Brier model 0.140290 vs ask 0.140106 (skill -0.001315), logloss 0.43464, ECE 0.00946, label_sanity OK.
- Blind recompute: **REPRO_OK_NO_EDGE**, reproduction_ok=True, promotion_edge=FAIL, split {'status': 'CLEAN', 'checks': ['dates parseable (2026-12-03 .. 2026-12-26)']}, n_recomputed=2264; all numeric claims checked against `blind_claims.json`. Brier skill vs the Kalshi ask is -0.001315 and post-fee ROI is -6.27%. No economic edge.

## 5. Multiplicity ledger and gates
- Ledger rows: **650** (formal **468**; by family: {'ROI': 168, 'DESC': 126, 'CALIB': 84, 'NEAR_MISS': 84, 'SAVES_OUTCOME': 72, 'CALIB_REAL': 56, 'SAVES_DABBLE': 48, 'SAVES_DABBLE_DIFF': 10, 'ROI_CONF_PRETIP': 2}). Non-formal rows are low-support cells (n<20 or <10 games), ex-post near-miss diagnostics, and 5-date Dabble saves-prop diagnostics.
- BH q<=0.05 by gid: **29** (29 SAVES_OUTCOME outcome-only, 0 other); by date: **0**; Holm: **0**; family-wise BH: **42**. No ROI or calibration cell survives multiplicity on both clusters.
- Gates: **EDGE=False**, **DEPLOYABLE_FIX=False**, verdict **NO EDGE**. Strict gate requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 (clustered 95% CI > 0, BH q<=0.05) AND positive net-of-fee F3 real-ask ROI (15+ ET dates, clustered 95% CI > 0, BH q<=0.05). Historical Kalshi mid is absent locally (quote_time_log starts Dec-2026), so F1/F2 Kalshi-mid baseline is unverifiable; real saves-prop history covers only 5 ET dates and maker shadow_sim has zero KXNHLTOTAL rows; fail-closed -> NO EDGE.

## 6. Maker adverse-selection simulation
- Ran `maker_fill_simulator.py` on `research/freebuff_runs/fbq404_work/shadow_sim.parquet`: 9989 rows total, 564 NHL rows, series {'KXNHLPTS': 564}; zero overlap with the 1132 KXNHLTOTAL tickers -> **maker_claim_allowed=False**.
- Diagnostic only on available KXNHLPTS shadow legs (bid, fill-conditional): n=564.0, games=33.0, dates=6.0, fill_rate=0.172, y_all=0.500, y_fill=0.351, adverse_vs_all=-0.149, roi_fill_ceil=-15.32%. Not a maker claim for alt totals; under 15 dates.

## 7. Leakage checks
- All leakage checks pass: `all_pass=True`. Details above and in `research/freebuff_runs/fbq_fs_20261229_1735_0122_work/leakage_check.json`. Features use strictly prior starts/games (goalie workload, backup, team_b2b); new workload/congestion features (gw_prev_sa3/sa5, gw_high_sa_cnt3, gw_fatigue_severity, three_in_four, total_mean, gw_prev_sv3) come from the verified rich panels and are pregame/prior-only.

## 8. Why it missed / Next hypothesis
- **Why it missed:** adding schedule congestion (3-in-4), cumulative 3/5-start shot workload, repeated high-shot starts, fatigue severity flags, both-backup matchups, weak-opponent save%, cold prior save%, low-scoring environment and backup-vs-tired-opponent interactions does not produce a stable total-goal shift beyond the pregame line. Primary U1 diff_total is -0.179/-0.213/+0.159 across F1/F2/F3 (all p>=0.27), calibration dBrier is +0.000003/+0.000035/-0.000321 (p=0.037/0.365/0.737; F1 uncorrected tiny, fails BH), and F3 real-price ROI is +2.02% all-over / -12.01% all-under after fee (n=158 tickers, 18 games, 10 ET dates; both p>=0.42). F3 has no formal non-saves cell with p_gid<0.05; best uncorrected F3 ROI is V0 all-over +18.30% (10 games, 6 dates, q=0.643).
- **Next hypothesis:** (1) require confirmed pre-tip starter identity across a multi-month panel once quote_time_log has enough confirmed-starter dates (current F3 confirmed subset is 1 game); (2) test cross-market relative value between KXNHLTOTAL and KXNHLTSPREAD when a fatigued/confirmed backup starter is known; (3) add team travel/timezone/trip features on F3 (present only in historical rich panels) and test road-trip fatigue interactions; (4) wait for KXNHLTOTAL shadow maker rows to price fill-conditional adverse selection (`maker_claim_allowed=False`); (5) any above/below-main rung signal needs a powered preregistered forward test before a claim.

## 9. Limitations
- Historical F1/F2 have no real Kalshi alt-rung asks/mid; only B1_market_close (real-vig closing totals/over) and real sportsbook alternate_totals best decimal odds/fair consensus are available, so the strict dual-baseline (B1_market_close AND Kalshi mid) cannot be verified and EDGE/DEPLOYABLE_FIX is never certified (fail-closed).
- F3 Dec-2026 KXNHLTOTAL real-ask panel is small: 129 games / 17 ET dates; primary U1_tb_backup_3in4 trigger spans 18 games / 10 ET dates (F1 139 games, F2 184 games; F3 below the 15-date floor for a certified trigger edge).
- Real saves-prop lines/prices exist only on the Dabble board (Nov 10-14 2026 ET, 5 ET dates, 60 matched starter props, 35 games); quote_time_log has no saves series. Therefore saves-prop OOS ROI is diagnostic only and cannot be certified (5 dates < 15-date gate).
- The large-sample saves outcome panel (6,470 starter appearances, 3,235 games) has no market line/price, so the backup/b2b 'more saves' effect is outcome-only and cannot be converted to a priced under/over ROI on its own. Global BH q<=0.05 occurs only in SAVES_OUTCOME outcome-only cells.
- Near-miss ROI rows are an ex-post diagnostic subset (|actual total - line| = 0.5); both over and under ROI are inflated by outcome-dependent line selection and cross-book best-price selection, so those rows are marked formal=False and are NOT tradable or EDGE evidence. Only near-miss shares and hit rates by trigger group are informative.
- Historical 2024-25/2025-26 real alt odds came from fbq797_nhl_alts_raw.parquet (4-7 books; latest pre-tip snapshot per book, best price across books, half-integer lines only); 2023-24 has no alt odds so F1 training uses B1 close-anchor residual distribution only.
- 2023-24 goalie workload uses prior reconstruction and F1 training sees a somewhat wider high-shot tail (documented in prior studies; features are strictly prior-start verified).
- Confirmed pre-tip starter identity is sparse in the F3 panel (conf_ticker share 0.14); the confirmed pre-tip primary subset has n=9 side rows / 1 game and is not interpretable.
- shadow_sim.parquet contains zero KXNHLTOTAL rows; fill-conditional maker adverse selection cannot be evaluated for this target panel and no maker ROI/EDGE claim is made. Diagnostic on available KXNHLPTS shadow legs (6 dates) is not a maker claim.
- Frozen evaluator Brier skill vs the Kalshi ask is -0.001315 (negative/tiny); vs Kalshi mid F3 dBrier is -0.000321 with 95% CI crossing 0 (p=0.7371) and post-fee ROI is -6.27%, so this is not an economic edge.
- No SQLite/database was opened; no translated_main_fair rows used; no live model code edited; no bets or APIs; no git commit/push; data cutoff <= 2026-12-26 enforced on every panel.

## 10. Artifacts and reproducibility
All new files are inside `research/freebuff_runs/`:
- Report: `research/freebuff_runs/FBQ-FS-20261229-1735-0122_goalie_fatigue_b2b_unders.md`
- Compact results JSON: `research/freebuff_runs/FBQ-FS-20261229-1735-0122_goalie_fatigue_b2b_unders.json`
- Ledger CSV: `research/freebuff_runs/FBQ-FS-20261229-1735-0122_goalie_fatigue_b2b_unders_ledger.csv`
- Variant summary CSV: `research/freebuff_runs/FBQ-FS-20261229-1735-0122_goalie_fatigue_b2b_unders_variant_summary.csv`
- Work dir: `research/freebuff_runs/fbq_fs_20261229_1735_0122_work/`
  - `analysis_goalie_fatigue_b2b_unders_u.py` (Agent37 main analysis)
  - `coverage_audit.py`, `coverage_audit.json`; `leakage_check.py`, `leakage_check.json`
  - `maker_sim_check.py`, `maker_sim.json`
  - `preregistration.json`, `results.json`, `ledger.csv`, `variant_summary.csv`, `preds_sha256.txt`
  - `evals/eval_f3_primary.json`, `evals/blind_claims.json`, `evals/blind_result.json`, `evals/frozen_eval_stdout.json`
  - `build_report.py` (this report builder)
  - `inputs/` (compact merged panels with rich workload/congestion features, coverage/maker/flags JSON)
  - `agent37_run.log`; `a37_out/` (Agent37 batch output; raw prediction CSV deleted)
- Commands:
  - Coverage audit: `python3 research/freebuff_runs/fbq_fs_20261229_1735_0122_work/coverage_audit.py`
  - Leakage check: `python3 research/freebuff_runs/fbq_fs_20261229_1735_0122_work/leakage_check.py`
  - Maker check: `python3 research/freebuff_runs/fbq_fs_20261229_1735_0122_work/maker_sim_check.py`
  - Full compute on Agent37: `python3 research/agent37_fleet/agent37_runner.py run-batch --script research/freebuff_runs/fbq_fs_20261229_1735_0122_work/analysis_goalie_fatigue_b2b_unders_u.py --input research/freebuff_runs/fbq_fs_20261229_1735_0122_work/inputs --pip numpy --pip pandas --pip pyarrow --memory 8 --type performance --timeout 1800 --output-dir research/freebuff_runs/fbq_fs_20261229_1735_0122_work/a37_out`
  - Frozen eval (primary): `python3 research/freebuff_runs/frozen_evaluator.py eval --preds <temporary f3 side-level dump> --study-id FBQ-FS-20261229-1735-0122 --variant-id FBQGFATU_F3_U1_tb_backup_3in4 --family goalie_fatigue_b2b_unders --status discard --liquidity taker --stake dollar --bootstrap 2000 --out research/freebuff_runs/fbq_fs_20261229_1735_0122_work/evals/eval_f3_primary.json`
  - Blind recompute: `python3 research/freebuff_runs/blind_recompute.py --preds <temporary f3 side-level dump> --claimed research/freebuff_runs/fbq_fs_20261229_1735_0122_work/evals/blind_claims.json --json`
  - Raw canonical prediction dump deleted after frozen_evaluator and blind_recompute per disk hygiene (sha256 `b578a2b6a53ab106f1dd96151f9f60f77edc54e5d439379bd0168e94e0eb30af` recorded in `preds_sha256.txt`); no raw prediction parquet/CSV retained.

