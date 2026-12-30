# FBQ-FS-20261229-1554-0098 — Goalie fatigue / back-to-back unders (NHL team totals + saves props) — interaction variants S1-S12

**Verdict: NO EDGE / NOT DEPLOYABLE (research only, fail-closed on strict dual baseline).**
**Generated:** 2026-12-29T19:25:54-05:00  |  **Seed:** 20261229  |  **Bootstrap B:** 2000  |  **Primary variant:** `S1_b2b_backup_fresh_opp`

Scope: hypothesis family `goalie_fatigue_b2b_unders` (NHL only). Tests whether backup / back-to-back goalie spots shift NHL team totals (real sportsbook alternate-total odds 2024-26 and Dec-2026 KXNHLTOTAL real Kalshi asks) and goalie saves props (real Dabble board lines Nov 2026 + large-sample saves outcome panel), including near-miss lines and the inverse UNDER side. This run adds 12 NEW preregistered interaction variants (S1-S12) plus 2 prior anchors (V0, V4). Research only: no bets/orders/APIs, no live model edits, no SQLite opened, no git commit/push. All new files are under `research/freebuff_runs/`.

## 1. Bottom line
- **620 ledger rows (439 formal)** from 14 team-total variants (2 anchors + 12 new) and saves-prop diagnostics. Formal cells with q_bh_gid<=0.05: **21**, ALL in `SAVES_OUTCOME` outcome-only cells (no market line/price). q_bh_date<=0.05: **0**; Holm: **0**; family-wise BH: **33** (all `SAVES_OUTCOME`). No ROI or calibration cell survives BH/Holm on both game and date clusters.
- **Team totals: no shift beyond the pregame line.** Primary `S1_b2b_backup_fresh_opp` (team on back-to-back + backup starter facing a rest>=3 opposing starter) trigger games F1/F2/F3 = 186/196/17. Descriptive diff_total F1 -0.006 (p=0.9775), F2 -0.202 (p=0.2509), F3 -0.076 (p=0.8876); diff_bias -0.127/-0.331/-0.149 (all p>=0.06). Under-rate differences are +6.5pp/+6.6pp/+2.6pp, p=0.108/0.078/0.871. No significance in any fold.
- **Calibration adds no robust OOS skill.** Primary coef_b F1/F2/F3 = 0.0245/-0.0101/-0.0565; dBrier -0.000042/0.000008/-0.000015 (all CIs cross 0, p=0.900/0.284/0.503). Real sportsbook no-vig consensus / Kalshi mid tie or beat the model on Brier in every fold.
- **Real-price ROI is negative or insignificant on both sides.** Primary F3 all-over -3.28%, all-under -4.94%, near-main over -5.43%, near-main under -3.79% (n=147 tickers, 17 games, 9 ET dates). F1/F2 similarly negative or CI-spanning-zero. Inverse UNDER side is not significantly positive in any F3 cell.
- **Near-miss lines show no consistent fatigue interaction.** Primary trigger vs non-trigger near-miss shares: F1 22.32% vs 23.34%, F2 19.23% vs 19.64%, F3 22.45% vs 20.00%. Near-miss ROI subsets are ex-post selection-biased diagnostics (formal=False); F3 near-miss inverse UNDER ROI -3.79% is not a tradable edge.
- **Saves props:** large-sample outcome panel (6,470 starter appearances) shows backup / b2b starters make more saves and face more shots (backup_any +0.54 saves / +0.66 SA; team_b2b +0.88 / +1.00; team_b2b_backup +1.15 / +1.31; global BH q<=0.05 in SAVES_OUTCOME family, outcome-only no price). Real Dabble saves-prop lines exist only for Nov 10-14 2026 (5 ET dates, 60 matched starter props, 35 games): ALL over hit 56.7%, over ROI +14.57%, under ROI -13.43%; TEAM_B2B/TEAM_B2B_BACKUP n=2. Diagnostic only (<15-date gate), no EDGE claim.
- **Maker adverse-selection sim was run** on `fbq404_work/shadow_sim.parquet`: scanned 564 NHL rows, series {'KXNHLPTS': 564}, overlap with 1132 KXNHLTOTAL tickers = **0** -> maker_claim_allowed=False. No maker ROI/EDGE claim is made.
- **Frozen evaluator + blind recompute:** F3 primary 2264 side rows / 17 ET dates: hit 50.00%, post-fee ROI -6.27% (CI [-0.159, 0.047], p=0.8806), Brier model 0.140081 vs ask 0.140106 (skill 0.000174), logloss 0.43407, ECE 0.00931. Blind recompute `PROMOTE_OK` (reproduction_ok=True, split {'status': 'CLEAN', 'checks': ['dates parseable (2026-12-03 .. 2026-12-26)']}); mechanical PROMOTE_OK reflects only the tiny Brier edge vs the ask price; vs Kalshi mid F3 dBrier is -0.000015 with CI crossing 0 and post-fee ROI is -6.27% -> NO EDGE.

## 2. Data and coverage (read-only derived files, all data <= 2026-12-26)
- Historical games: **3,932** games, seasons {'2024-25': 1312, '2025-26': 1312, '2023-24': 1308}, dates 2023-10-10..2026-04-16; closing real-vig anchors `close_tot`/`close_p_over` from prior verified panels; zero `translated_main_fair` columns loaded.
- Real sportsbook alternate-total odds (`fbq797_nhl_alts_raw.parquet`, 4-7 books, latest pre-tip snapshot per book, best decimal price across books, half-integer lines only): **22,670 game-line rows / 2,547 games** in {'2025-26': 12628, '2024-25': 10042} (2023-24 has no alt odds; used for F1 training via close anchors only).
- F3 Dec-2026 KXNHLTOTAL from `quote_time_log` (ET slate_date, real asks, spread<=0.05): **1,132 tickers / 129 games / 17 ET dates (2026-12-03..2026-12-26)**; feature coverage {'date_mismatch': 0, 'bk_flag_merge_ok': 1.0, 'gw_feature_merge_ok': 1.0, 'fatigue_any_share': 0.046512, 'backup_any_share': 0.697674, 'team_b2b_any_share': 0.24031, 'conf_ticker_share': 0.142226}.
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
| `V4_team_b2b_backup` | ANCHOR (prior 0050 primary): either team on team_b2b and its starter is a backup | 253/271/24 |
| `S1_b2b_backup_fresh_opp` | PRIMARY: either side on team_b2b with backup starter AND opposing starter rest>=3 | 186/196/17 |
| `S2_b2b_backup_goalie_b2b` | NEW: either side on team_b2b with backup starter who also played previous calendar day (g_b2b=1) | 20/17/7 |
| `S3_b2b_backup_low_share` | NEW: team_b2b + backup starter with prior-82-game start share < 0.35 | 187/172/13 |
| `S4_b2b_backup_lowsave_team` | NEW: team_b2b + backup starter whose team season save_pct < 0.90 | 155/202/17 |
| `S5_b2b_backup_both_teams_b2b` | NEW: team_b2b + backup starter AND opponent also on team_b2b | 50/66/5 |
| `S6_b2b_nonbackup_high_sa` | NEW: team_b2b + non-backup starter with previous-start shotsAgainst >= 32 | 29/28/3 |
| `S7_b2b_nonbackup_low_sa` | NEW: team_b2b + non-backup starter with previous-start shotsAgainst < 32 | 89/100/5 |
| `S8_backup_rest_ge4` | NEW: backup starter with rest >= 4 days (rested backup) | 687/714/65 |
| `S9_backup_rest_le2` | NEW: backup starter with rest <= 2 days (short-rest backup) | 142/155/18 |
| `S10_backup_low_share` | NEW: backup starter with prior-82-game start share < 0.35 (deep backup) | 611/565/46 |
| `S11_backup_opp_goalie_b2b` | NEW: backup starter facing an opposing starter who played previous calendar day | 19/28/5 |
| `S12_b2b_backup_low_line` | NEW: team_b2b + backup starter AND posted main total line <= 5.5 | 117/90/18 |

Walk-forward folds: **F1** train 2023-24 -> test 2024-25; **F2** train 2023-24+2024-25 -> test 2025-26; **F3** train 2023-24..2025-26 -> test Dec-2026 KXNHLTOTAL real asks. F1/F2 alternative-line probabilities use the B1 market-close empirical residual model; the variant adjustment is a 1-feature L2 logistic offset on logit(B1), fit only on training tickers (fair B1 0.10-0.90). ROI universes: all, near_main (|line-main|<=1.0); both OVER and inverse UNDER sides. Near-miss = |actual total - line| = 0.5.

## 4. Out-of-sample results
### 4a. Descriptive total-goal effect vs pregame line (all variants)
| variant | F1 trig | F1 diff_total [CI] p | F1 diff_bias (p) | F2 trig | F2 diff_total [CI] p | F2 diff_bias (p) | F3 trig | F3 diff_total [CI] p | F3 diff_bias (p) |
|---|---:|---|---|---:|---|---|---:|---|---|
| `V0_b2b_goalie` | 44 | +0.034 [-0.69, 0.77] p=0.9375 | +0.046 (0.8606) | 47 | -0.087 [-0.79, 0.59] p=0.8016 | -0.313 (0.4098) | 10 | +1.172 [-0.35, 2.64] p=0.1229 | +1.077 (0.1609) |
| `V4_team_b2b_backup` | 253 | -0.115 [-0.44, 0.21] p=0.5007 | -0.203 (0.2389) | 271 | -0.004 [-0.33, 0.30] p=0.9665 | -0.132 (0.4088) | 24 | -0.207 [-1.19, 0.78] p=0.6847 | -0.223 (0.6437) |
| `S1_b2b_backup_fresh_opp` | 186 | -0.006 [-0.38, 0.37] p=0.9775 | -0.127 (0.5397) | 196 | -0.202 [-0.55, 0.14] p=0.2509 | -0.331 (0.0630) | 17 | -0.076 [-1.22, 1.09] p=0.8876 | -0.149 (0.7996) |
| `S2_b2b_backup_goalie_b2b` | 20 | -0.133 [-1.42, 1.30] p=0.8476 | -0.015 (0.9785) | 17 | -0.376 [-1.44, 0.63] p=0.4438 | -0.574 (0.2369) | 7 | +0.162 [-1.55, 1.85] p=0.8312 | +0.129 (0.8726) |
| `S3_b2b_backup_low_share` | 187 | -0.132 [-0.50, 0.23] p=0.4968 | -0.255 (0.1809) | 172 | +0.036 [-0.36, 0.40] p=0.8536 | -0.165 (0.4038) | 13 | -0.038 [-1.33, 1.26] p=0.9865 | -0.084 (0.9005) |
| `S4_b2b_backup_lowsave_team` | 155 | -0.070 [-0.49, 0.34] p=0.7376 | -0.192 (0.3818) | 202 | -0.130 [-0.48, 0.21] p=0.4448 | -0.259 (0.1609) | 17 | -0.143 [-1.17, 0.88] p=0.7856 | -0.149 (0.7776) |
| `S5_b2b_backup_both_teams_b2b` | 50 | +0.207 [-0.43, 0.83] p=0.5127 | +0.068 (0.8316) | 66 | -0.347 [-1.02, 0.36] p=0.3198 | -0.449 (0.1819) | 5 | +0.189 [-2.28, 2.57] p=0.8475 | -0.006 (0.9955) |
| `S6_b2b_nonbackup_high_sa` | 29 | +0.235 [-0.52, 1.01] p=0.5297 | +0.218 (0.6377) | 28 | -0.150 [-1.05, 0.68] p=0.7526 | -0.225 (0.5907) | 3 | +1.960 [0.30, 4.70] p=0.0032 | +1.734 (0.0281) |
| `S7_b2b_nonbackup_low_sa` | 89 | -0.533 [-1.02, -0.06] p=0.0360 | -0.514 (0.0380) | 100 | -0.405 [-0.86, 0.07] p=0.0880 | -0.405 (0.1089) | 5 | +1.021 [-1.65, 2.82] p=0.3698 | +0.930 (0.3671) |
| `S8_backup_rest_ge4` | 687 | -0.002 [-0.25, 0.25] p=0.9655 | -0.110 (0.3948) | 714 | +0.202 [-0.04, 0.45] p=0.1229 | +0.133 (0.3178) | 65 | -0.627 [-1.47, 0.24] p=0.1599 | -0.602 (0.1489) |
| `S9_backup_rest_le2` | 142 | +0.075 [-0.34, 0.52] p=0.7566 | +0.014 (0.9345) | 155 | -0.120 [-0.53, 0.26] p=0.5067 | -0.242 (0.2569) | 18 | +0.288 [-0.57, 1.16] p=0.5117 | +0.258 (0.5627) |
| `S10_backup_low_share` | 611 | +0.103 [-0.14, 0.38] p=0.4338 | -0.072 (0.5907) | 565 | +0.092 [-0.15, 0.34] p=0.4978 | -0.080 (0.5287) | 46 | -0.076 [-0.89, 0.77] p=0.8756 | -0.138 (0.7706) |
| `S11_backup_opp_goalie_b2b` | 19 | +0.345 [-0.73, 1.57] p=0.5727 | +0.285 (0.5637) | 28 | -0.259 [-1.16, 0.67] p=0.5557 | -0.517 (0.2629) | 5 | +0.813 [-0.88, 2.56] p=0.3332 | +0.722 (0.4107) |
| `S12_b2b_backup_low_line` | 117 | -0.455 [-0.94, 0.06] p=0.0750 | +0.057 (0.8016) | 90 | -0.487 [-0.99, 0.02] p=0.0610 | +0.124 (0.6277) | 18 | -0.357 [-1.39, 0.66] p=0.5267 | -0.227 (0.6627) |

Primary `S1_b2b_backup_fresh_opp` is slightly negative on totals (more UNDER-leaning) but never significant: diff_total -0.006/-0.202/-0.076 and diff_bias -0.127/-0.331/-0.149 across F1/F2/F3. S12 (team b2b + backup + low line) is the only variant with a consistent negative total diff across all three folds (-0.455/-0.487/-0.357), but its F3 trigger is only 18 games/11 dates and all calibration/ROI cells fail multiplicity.

### 4b. Calibration (Brier / log-loss and ECE) — primary and anchors
| fold | variant | n tickers | coef b | Brier baseline | Brier model | dBrier | dBrier 95% CI (gid) | p | ECE baseline | ECE model |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| F1 | `V0_b2b_goalie` | 7872 | -0.1465 | 0.18786 | 0.18784 | 0.000024 | [-0.00017, 0.00021] | 0.3978 | 0.0180 | 0.0174 |
| F1 | `V4_team_b2b_backup` | 7872 | 0.0873 | 0.18786 | 0.18815 | -0.000291 | [-0.00057, -0.00002] | 0.9845 | 0.0180 | 0.0201 |
| F1 | `S1_b2b_backup_fresh_opp` | 7872 | 0.0245 | 0.18786 | 0.18790 | -0.000042 | [-0.00011, 0.00002] | 0.9000 | 0.0180 | 0.0184 |
| F2 | `V0_b2b_goalie` | 7872 | -0.1114 | 0.18275 | 0.18278 | -0.000034 | [-0.00018, 0.00012] | 0.6732 | 0.0162 | 0.0171 |
| F2 | `V4_team_b2b_backup` | 7872 | -0.0066 | 0.18275 | 0.18275 | -0.000004 | [-0.00002, 0.00002] | 0.6552 | 0.0162 | 0.0165 |
| F2 | `S1_b2b_backup_fresh_opp` | 7872 | -0.0101 | 0.18275 | 0.18274 | 0.000008 | [-0.00002, 0.00003] | 0.2839 | 0.0162 | 0.0165 |
| F3 | `V0_b2b_goalie` | 785 | -0.0818 | 0.18298 | 0.18342 | -0.000447 | [-0.00108, 0.00010] | 0.9430 | 0.0207 | 0.0194 |
| F3 | `V4_team_b2b_backup` | 785 | -0.0175 | 0.18298 | 0.18297 | 0.000008 | [-0.00015, 0.00019] | 0.4468 | 0.0207 | 0.0205 |
| F3 | `S1_b2b_backup_fresh_opp` | 785 | -0.0565 | 0.18298 | 0.18299 | -0.000015 | [-0.00047, 0.00047] | 0.5027 | 0.0207 | 0.0185 |

Real-price calibration comparison (primary `S1_b2b_backup_fresh_opp`):
- F1 real alt rows (n=9,989): Brier market consensus 0.15355 vs B1 0.15369 vs model 0.15372; dBrier_vs_consensus -0.000170 CI [-0.00107, 0.00073]; logloss consensus 0.47159 vs model 0.47069.
- F2 real alt rows (n=10,243): Brier market consensus 0.14873 vs B1 0.14906 vs model 0.14905; dBrier_vs_consensus -0.000323 CI [-0.00123, 0.00060]; logloss consensus 0.45943 vs model 0.45940.
- F3 KXNHLTOTAL tickers (n=785, primary): Brier Kalshi mid 0.18298 vs model 0.18299; dBrier -0.000015 CI [-0.00047, 0.00047] p=0.5027; logloss mid 0.54823 vs model 0.54828; ECE mid 0.0207 vs model 0.0185 — no improvement over market mid.

### 4c. Out-of-sample real-price ROI (primary `S1_b2b_backup_fresh_opp`; OVER and inverse UNDER)
Historical F1/F2: real sportsbook best decimal odds, half-integer lines; F3: real Kalshi ask + exact ceil 7% taker fee. `near_main` = |line - main_line| <= 1.0. Cluster bootstrap p is one-sided p(ROI<=0) by game.
| fold | universe | side | n | games | dates | hit | ROI | 95% CI (gid) | p (gid) |
|---|---|---|---:|---:|---:|---:|---:|---|---:|
| F1 | all | over | 1416 | 179 | 86 | 0.487 | -5.26% | [-20.14%, +9.67%] | 0.7621 |
| F1 | all | under | 1416 | 179 | 86 | 0.513 | -0.28% | [-14.40%, +14.53%] | 0.5272 |
| F1 | near_main | over | 537 | 179 | 86 | 0.451 | -12.79% | [-25.91%, +0.66%] | 0.9700 |
| F1 | near_main | under | 537 | 179 | 86 | 0.549 | +6.32% | [-6.62%, +19.60%] | 0.1649 |
| F2 | all | over | 1903 | 191 | 97 | 0.412 | -17.46% | [-32.50%, +0.31%] | 0.9725 |
| F2 | all | under | 1903 | 191 | 97 | 0.588 | -6.85% | [-16.84%, +3.96%] | 0.9060 |
| F2 | near_main | over | 573 | 191 | 97 | 0.449 | -14.75% | [-26.61%, -1.86%] | 0.9915 |
| F2 | near_main | under | 573 | 191 | 97 | 0.551 | +3.63% | [-8.85%, +15.81%] | 0.2839 |
| F3 | all | over | 147 | 17 | 9 | 0.578 | -3.28% | [-22.45%, +16.25%] | 0.6262 |
| F3 | all | under | 147 | 17 | 9 | 0.422 | -4.94% | [-31.34%, +20.97%] | 0.6527 |
| F3 | near_main | over | 45 | 17 | 9 | 0.600 | -5.43% | [-41.19%, +26.45%] | 0.6347 |
| F3 | near_main | under | 45 | 17 | 9 | 0.400 | -3.79% | [-52.81%, +50.53%] | 0.5477 |

All primary ROI cells have BH q=1.0 (or >0.05); none survives multiplicity. Above/below-main rung cells are in the ledger and JSON.

### 4d. Primary near-miss lines and inverse side (trigger vs non-trigger)
| fold | group | n lines | games | near-miss share | near-miss over hit | near-miss over ROI* | near-miss under ROI* |
|---|---|---:|---:|---:|---:|---:|---:|
| F1 | trigger | 1416 | 179 | +22.32% | +50.32% | +20.21% | +49.60% |
| F1 | non_trigger | 8626 | 1085 | +23.34% | +50.37% | NA | NA |
| F2 | trigger | 1903 | 191 | +19.23% | +50.27% | +50.11% | +22.74% |
| F2 | non_trigger | 10725 | 1092 | +19.64% | +49.86% | NA | NA |
| F3 | trigger | 147 | 17 | +22.45% | +51.52% | -4.66% | -3.79% |
| F3 | non_trigger | 985 | 112 | +20.00% | +50.25% | NA | NA |

*Near-miss ROI is an ex-post outcome-conditioned subset diagnostic (`formal=False`): both OVER and UNDER sides are inflated by selecting lines that finished within 0.5 goals of the total and by cross-book best-price selection; it is NOT tradable or EDGE evidence. Near-miss share is essentially flat between trigger and non-trigger in all folds (F1 22.3% vs 23.3%; F2 19.2% vs 19.6%; F3 22.4% vs 20.0%).

### 4e. Saves props — Dabble real lines (Nov 2026) and large-sample outcome panel
| trigger | n | dates | mean bias (saves-line) [CI] p | under hit | under ROI | over ROI |
|---|---:|---:|---|---:|---:|---:|
| `ALL` | 60 | 5 | +0.38 [-1.27, 2.03] p=0.6447 | +43.33% | -13.43% | +14.57% |
| `BACKUP_ANY` | 25 | 5 | +1.26 [-0.78, 3.33] p=0.2049 | +48.00% | -3.04% | +5.12% |
| `NON_BACKUP` | 35 | 5 | -0.24 [-2.32, 2.21] p=0.8156 | +40.00% | -20.86% | +21.31% |
| `TEAM_B2B` | 2 | 2 | -0.50 [-0.50, -0.50] p=0.0010 | +100.00% | +97.00% | -100.00% |
| `TEAM_B2B_BACKUP` | 2 | 2 | -0.50 [-0.50, -0.50] p=0.0010 | +100.00% | +97.00% | -100.00% |
| `ANY_B2B` | 2 | 2 | -0.50 [-0.50, -0.50] p=0.0010 | +100.00% | +97.00% | -100.00% |
| `OPP_BACKUP` | 24 | 5 | +1.54 [-1.04, 4.45] p=0.2389 | +45.83% | -7.79% | +10.75% |
| `OPP_TEAM_B2B` | 3 | 2 | +0.17 [-4.50, 4.50] p=0.7456 | +33.33% | -33.67% | +33.00% |
| `S1_SAVES_BACKUP_LOWSHARE` | 10 | 4 | +1.90 [-1.40, 5.00] p=0.2709 | +50.00% | -0.70% | +1.00% |
| `S2_SAVES_BACKUP_REST_GE4` | 18 | 5 | +1.39 [-0.66, 3.56] p=0.1789 | +44.44% | -9.83% | +12.28% |
| `S3_SAVES_BACKUP_REST_LE2` | 4 | 2 | +1.50 [-6.00, 9.00] p=0.8106 | +50.00% | -1.25% | +3.00% |
| `S5_SAVES_STARTER_CHANGED` | 32 | 5 | +0.88 [-1.50, 3.21] p=0.4418 | +43.75% | -12.47% | +14.12% |
| `S9_SAVES_BACKUP_STARTER_CHANGED` | 20 | 5 | +0.90 [-1.09, 3.18] p=0.3988 | +50.00% | +1.45% | +1.05% |

Saves-prop rows are `formal=False` (only 5 ET dates; TEAM_B2B/TEAM_B2B_BACKUP/ANY_B2B n=2). The large-sample outcome panel shows backup/b2b starters make more saves (outcome-only, no line/price):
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

Outcome-only cells with global BH q<=0.05 (21) are all in `SAVES_OUTCOME`; they have no market line/price and cannot establish tradable edge.

### 4f. Uncorrected formal cells (p_gid<0.05) and F3 rung candidates
Formal cells with p_gid<0.05: 46 total, of which 10 non-SAVES_OUTCOME; all have q_bh_gid>0.05 and q_bh_date=1.0. Non-saves examples:
| variant | family | fold | universe | side | metric | n | games | dates | effect | 95% CI (gid) | p_gid | q_bh_gid |
|---|---|---|---|---|---|---:|---:|---:|---:|---|---:|---:|
| `S12_b2b_backup_low_line` | CALIB | F1 | tickers_10_90 | yes | dBrier | 7872 | 1312 | 178 | +0.00029 | [0.00003, 0.00055] | 0.0140 | 0.1920 |
| `S12_b2b_backup_low_line` | CALIB | F1 | tickers_10_90 | yes | dLogLoss | 7872 | 1312 | 178 | +0.00070 | [0.00002, 0.00135] | 0.0230 | 0.2883 |
| `S8_backup_rest_ge4` | CALIB | F2 | tickers_10_90 | yes | dBrier | 7872 | 1312 | 167 | +0.00009 | [0.00000, 0.00018] | 0.0230 | 0.2883 |
| `S8_backup_rest_ge4` | CALIB | F2 | tickers_10_90 | yes | dLogLoss | 7872 | 1312 | 167 | +0.00023 | [-0.00000, 0.00046] | 0.0285 | 0.3380 |
| `S7_b2b_nonbackup_low_sa` | CALIB | F1 | tickers_10_90 | yes | dLogLoss | 7872 | 1312 | 178 | +0.00095 | [-0.00004, 0.00202] | 0.0325 | 0.3657 |
| `S7_b2b_nonbackup_low_sa` | DESC | F1 | all_games | mean_total | diff_total | 1312 | 1312 | 178 | -0.53266 | [-1.02078, -0.06438] | 0.0360 | 0.3949 |
| `S7_b2b_nonbackup_low_sa` | CALIB | F1 | tickers_10_90 | yes | dBrier | 7872 | 1312 | 178 | +0.00036 | [-0.00003, 0.00075] | 0.0370 | 0.3960 |
| `S7_b2b_nonbackup_low_sa` | DESC | F1 | all_games | bias_vs_line | diff_bias | 1312 | 1312 | 178 | -0.51439 | [-0.98538, -0.04375] | 0.0380 | 0.3970 |
| `S8_backup_rest_ge4` | DESC | F3 | all_games | under_rate | diff_under_rate | 126 | 129 | 17 | +0.18184 | [0.00781, 0.33569] | 0.0390 | 0.3980 |
| `S3_b2b_backup_low_share` | DESC | F1 | all_games | under_rate | diff_under_rate | 1312 | 1312 | 178 | +0.07979 | [0.00204, 0.15473] | 0.0450 | 0.4388 |

F3 formal ROI cells with uncorrected p_gid<0.10: `S9_backup_rest_le2` near_main over +19.05% (n=49, 18 games, 8 dates, p_gid=0.0920, q_bh=0.691); `V0_b2b_goalie` all over +18.30% (n=86, 10 games, 6 dates, p_gid=0.0935, q_bh=0.691). Both listed cells cover <=8 ET dates and fail the 15-date floor and BH.

### 4g. F3 frozen evaluator + blind recompute
- Frozen evaluator (F3 primary `S1_b2b_backup_fresh_opp`, 2264 side rows / 17 ET dates): hit 50.00%, ROI pre-fee -2.55%, ROI post-fee -6.27% (cluster 95% CI [-15.93%, +4.74%], p(ROI<=0)=0.8806), Brier model 0.140081 vs ask 0.140106 (skill 0.000174), logloss 0.43407, ECE 0.00931, label_sanity OK.
- Blind recompute: **PROMOTE_OK**, reproduction_ok=True, promotion_edge=PASS, split {'status': 'CLEAN', 'checks': ['dates parseable (2026-12-03 .. 2026-12-26)']}, n_recomputed=2264; all 9 numeric claims MATCH exactly (diff 0). The mechanical PROMOTE_OK reflects only the tiny Brier edge vs the ask price; vs Kalshi mid dBrier is -0.000015 with CI crossing 0 (p=0.5027), and post-fee ROI is -6.27%. No economic edge.

## 5. Multiplicity ledger and gates
- Ledger rows: **620** (formal **439**; by family: {'ROI': 168, 'DESC': 126, 'CALIB': 84, 'NEAR_MISS': 84, 'CALIB_REAL': 56, 'SAVES_OUTCOME': 56, 'SAVES_DABBLE': 39, 'SAVES_DABBLE_DIFF': 7}). Non-formal rows are low-support cells (n<20 or <10 games), ex-post near-miss diagnostics, and 5-date Dabble saves-prop diagnostics.
- BH q<=0.05 by gid: **21** (all `SAVES_OUTCOME` outcome-only, no line/price); by date: **0**; Holm: **0**; family-wise BH: **33** (all `SAVES_OUTCOME`). No ROI or calibration cell survives multiplicity on both clusters.
- Gates: **EDGE=False**, **DEPLOYABLE_FIX=False**, verdict **NO EDGE**. Strict gate requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 (clustered 95% CI > 0, BH q<=0.05) AND positive net-of-fee F3 real-ask ROI (15+ ET dates, clustered 95% CI > 0, BH q<=0.05). Historical Kalshi mid is absent locally (quote_time_log starts Dec-2026), so F1/F2 Kalshi-mid baseline is unverifiable; real saves-prop history covers only 5 ET dates and maker shadow_sim has zero KXNHLTOTAL rows; fail-closed -> NO EDGE.

## 6. Maker adverse-selection simulation
- Ran `maker_fill_simulator.py` on `research/freebuff_runs/fbq404_work/shadow_sim.parquet`: 9989 rows total, 564 NHL rows, series {'KXNHLPTS': 564}; zero overlap with the 1132 KXNHLTOTAL tickers -> **maker_claim_allowed=False**.
- Diagnostic only on available KXNHLPTS shadow legs (bid, fill-conditional): n=564.0, games=33.0, dates=6.0, fill_rate=0.172, y_all=0.500, y_fill=0.351, adverse_vs_all=-0.149, roi_fill_ceil=-15.32%. Not a maker claim for alt totals; under 15 dates.

## 7. Leakage checks
- All leakage checks pass: `all_pass=True`. Details above and in `research/freebuff_runs/fbq_fs_20261229_1554_0098_work/leakage_check.json`. Features use strictly prior starts/games (goalie workload, backup, team_b2b).

## 8. Limitations
- Historical F1/F2 have no real Kalshi alt-rung asks/mid; only B1_market_close (real-vig closing totals/over) and real sportsbook alternate_totals best decimal odds/fair consensus are available, so the strict dual-baseline (B1_market_close AND Kalshi mid) cannot be verified and EDGE/DEPLOYABLE_FIX is never certified (fail-closed).
- F3 Dec-2026 KXNHLTOTAL real-ask panel is small: 129 games / 17 ET dates; primary S1 trigger spans 17 games / 9 ET dates (F1 186 games, F2 196 games; F3 below the 15-date floor for a certified trigger edge).
- Real saves-prop lines/prices exist only on the Dabble board (Nov 10-14 2026 ET, 5 ET dates, 60 matched starter props, 35 games); quote_time_log has no saves series. Therefore saves-prop OOS ROI is diagnostic only and cannot be certified (5 dates < 15-date gate).
- The large-sample saves outcome panel (6,470 starter appearances, 3,235 games, 429 dates) has no market line/price, so the backup/b2b 'more saves' effect is outcome-only and cannot be converted to a priced under/over ROI on its own. Global BH q<=0.05 occurs only in SAVES_OUTCOME outcome-only cells.
- Near-miss ROI rows are an ex-post diagnostic subset (|actual total - line| = 0.5); both over and under ROI are inflated by outcome-dependent line selection and cross-book best-price selection, so those rows are marked formal=False and are NOT tradable or EDGE evidence. Only near-miss shares and hit rates by trigger group are informative.
- Historical 2024-25/2025-26 real alt odds came from fbq797_nhl_alts_raw.parquet (4-7 books; latest pre-tip snapshot per book, best price across books, half-integer lines only); 2023-24 has no alt odds so F1 training uses B1 close-anchor residual distribution only.
- 2023-24 goalie workload uses team_games.pkl goalie/goalie_sa reconstruction (no 2023-24 goalie_games JSON cache); F1 training sees a somewhat wider high-shot tail (documented in prior studies).
- shadow_sim.parquet contains zero KXNHLTOTAL rows; fill-conditional maker adverse selection cannot be evaluated for this target panel and no maker ROI/EDGE claim is made. Diagnostic on available KXNHLPTS shadow legs (6 dates) is not a maker claim.
- Blind recompute returns PROMOTE_OK mechanically because brier_skill_vs_market vs the ask price is +0.000174 (>0); vs Kalshi mid F3 dBrier is -1.52e-05 with 95% CI crossing 0 (p=0.503) and post-fee ROI is -6.27%, so this is not an economic edge.
- No SQLite/database was opened; no translated_main_fair rows used; no live model code edited; no bets or APIs; no git commit/push; data cutoff <= 2026-12-26 enforced on every panel.

## 9. Artifacts and reproducibility
All new files are inside `research/freebuff_runs/`:
- Report: `research/freebuff_runs/FBQ-FS-20261229-1554-0098_goalie_fatigue_b2b_unders.md`
- Compact results JSON: `research/freebuff_runs/FBQ-FS-20261229-1554-0098_goalie_fatigue_b2b_unders.json`
- Ledger CSV: `research/freebuff_runs/FBQ-FS-20261229-1554-0098_goalie_fatigue_b2b_unders_ledger.csv`
- Variant summary CSV: `research/freebuff_runs/FBQ-FS-20261229-1554-0098_goalie_fatigue_b2b_unders_variant_summary.csv`
- Work dir: `research/freebuff_runs/fbq_fs_20261229_1554_0098_work/`
  - `analysis_goalie_fatigue_b2b_unders.py` (Agent37 main analysis)
  - `coverage_audit.py`, `coverage_audit.json`; `leakage_check.py`, `leakage_check.json`
  - `maker_sim_check.py`, `maker_sim.json`
  - `preregistration.json`, `results.json`, `ledger.csv`, `variant_summary.csv`, `preds_sha256.txt`
  - `evals/eval_f3_primary.json`, `evals/blind_claims.json`, `evals/blind_result.json`, `evals/frozen_eval_stdout.json`
  - `build_report.py` (this report builder)
  - `inputs/` (compact merged panels, copied compact prior panels, coverage/maker/flags JSON)
  - `agent37_run.log`; `a37_out/` (Agent37 batch output; raw prediction CSV deleted)
- Commands:
  - Coverage audit: `python3 research/freebuff_runs/fbq_fs_20261229_1554_0098_work/coverage_audit.py`
  - Leakage check: `python3 research/freebuff_runs/fbq_fs_20261229_1554_0098_work/leakage_check.py`
  - Maker check: `python3 research/freebuff_runs/fbq_fs_20261229_1554_0098_work/maker_sim_check.py`
  - Full compute on Agent37: `python3 research/agent37_fleet/agent37_runner.py run-batch --script research/freebuff_runs/fbq_fs_20261229_1554_0098_work/analysis_goalie_fatigue_b2b_unders.py --input research/freebuff_runs/fbq_fs_20261229_1554_0098_work/inputs --pip numpy --pip pandas --pip pyarrow --memory 8 --type performance --timeout 1800 --output-dir research/freebuff_runs/fbq_fs_20261229_1554_0098_work/a37_out`
  - Frozen eval (primary): `python3 research/freebuff_runs/frozen_evaluator.py eval --preds <temporary f3 side-level dump> --study-id FBQ-FS-20261229-1554-0098 --variant-id FBQGFATB2B_F3_S1_b2b_backup_fresh_opp --family goalie_fatigue_b2b_unders --status discard --liquidity taker --stake dollar --bootstrap 2000 --out research/freebuff_runs/fbq_fs_20261229_1554_0098_work/evals/eval_f3_primary.json`
  - Blind recompute: `python3 research/freebuff_runs/blind_recompute.py --preds <temporary f3 side-level dump> --claimed research/freebuff_runs/fbq_fs_20261229_1554_0098_work/evals/blind_claims.json --json`
  - Raw canonical prediction dump deleted after frozen_evaluator and blind_recompute per disk hygiene (sha256 `790d1a0ba7cfb60db1248d28da986b5f0cfd497689d22617deede8538a3f0c79` recorded in `preds_sha256.txt`); no raw prediction parquet/CSV retained.

