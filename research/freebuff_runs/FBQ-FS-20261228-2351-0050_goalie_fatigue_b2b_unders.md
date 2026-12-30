# FBQ-FS-20261228-2351-0050 — Goalie fatigue / back-to-back unders (NHL team totals + saves props)

**Verdict: NO EDGE / NOT DEPLOYABLE (research only, fail-closed on strict dual baseline).**
**Generated:** 2026-12-29T10:42:32-05:00  |  **Seed:** 20261228  |  **Bootstrap B:** 2000  |  **Primary variant:** `V4_team_b2b_backup`

Scope: hypothesis family `goalie_fatigue_b2b_unders` (NHL only). Tests whether backup / back-to-back goalie spots shift NHL team totals (real sportsbook alternate-total odds 2024-26 and Dec-2026 KXNHLTOTAL real Kalshi asks) and goalie saves props (real Dabble board lines Nov 2026 + large-sample saves outcome panel), including near-miss lines and the inverse UNDER side. Research only: no bets/orders/APIs, no live model edits, no SQLite opened, no git commit/push. All new files were written under `research/freebuff_runs/`.

## 1. Bottom line
- **12 preregistered variants (V0..V11) were tested walk-forward** on real sportsbook alt-total prices (2024-25, 2025-26) and Dec-2026 KXNHLTOTAL real Kalshi asks. Ledger rows: **490** (**370** formal; by family: {'ROI': 144, 'DESC': 108, 'CALIB': 72, 'NEAR_MISS': 72, 'CALIB_REAL': 48, 'SAVES_DABBLE': 21, 'SAVES_OUTCOME': 20, 'SAVES_DABBLE_DIFF': 3, 'ROI_CONF_PRETIP': 2}). Global BH q<=0.05 by game = **0**, by date = **0**, Holm = **0**. Family-wise BH q<=0.05 = **11**, all in the outcome-only `SAVES_OUTCOME` family (no market line/price).
- **Team totals / alt totals: no shift beyond the pregame line.** Primary `V4_team_b2b_backup` (either team on a back-to-back and its starter is a backup) descriptive total-goal diff vs non-trigger is -0.115 (F1, p=0.48), -0.004 (F2, p=0.99), -0.207 (F3, p=0.70); bias vs line diff is -0.20/-0.13/-0.22 (all p>=0.23); under-rate diff is +6.1pp/+2.9pp/+3.4pp (p=0.085/0.39/0.79). Calibration dBrier is ~0 or negative (F1 -0.000291, F2 -4e-06, F3 +8e-06; CIs cross 0). Real-price ROI for the primary is negative in 11 of 12 all/near-main cells (only F1 near-main under +5.9%, p=0.17).
- **One uncorrected formal ROI positive:** V2_backup_both F1 all-over +12.7% (n=1,707, 216 games, CI [-1.9%, +28.7%], p=0.043, q_bh=1.0); one other uncorrected formal DESC positive is V2_backup_both F1 diff_total +0.48 (p=0.007, q_bh=0.21). Neither survives multiplicity.
- **Near-miss lines and inverse side:** near-miss shares (trigger vs non-trigger) are F1 22.59% vs 23.34%, F2 19.16% vs 19.69%, F3 22.38% vs 19.85%; near-miss over/under hit rates are ~50% both sides. Near-miss ROI subsets are selection-biased (`formal=False`); for F3 the near-miss inverse UNDER is -2.6% (CI [-20.5%, +25.3%]), not positive. F1/F2 near-miss ROI appears inflated on both sides (e.g., F2 primary near-miss over +56.5% and under +26.6%) by outcome-conditioned line selection and cross-book best-price selection, not tradable.
- **Saves props:** the large-sample outcome panel (2024-26, 6,470 starter appearances) shows backup / b2b starters make more saves and face more shots: backup_any +0.54 saves / +0.66 SA, team_b2b +0.88 / +1.00, team_b2b_backup +1.15 / +1.31 (p~0.001, global BH q 0.053-0.074; outcome-only, no line/price). Real Dabble saves-prop lines exist only for Nov 10-14 2026 (5 ET dates, 60 matched starter props, 35 games): ALL over hit 56.7%, over ROI +14.6% (p_gid=0.086), under ROI -13.4%; BACKUP_ANY under ROI -3.0%; TEAM_B2B_BACKUP n=2. Diagnostic only (5 dates < 15-date gate), no EDGE claim.
- **Maker adverse-selection sim was run** (`maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`) but shadow_sim has **zero KXNHLTOTAL rows** (only KXNHLPTS, 564 rows / 6 dates): **maker_claim_allowed=False**; no maker ROI/EDGE claim is made.
- **Frozen evaluator + blind recompute:** F3 primary (V4) 2,264 side rows / 17 ET dates: hit 50.00%, ROI pre-fee -2.55%, post-fee -6.27% (cluster 95% CI [-15.93%,+4.74%], p(ROI<=0)=0.8806), Brier model 0.140067 vs ask 0.140106 (skill 0.000278), logloss 0.43402, ECE 0.00921. Blind recompute: **PROMOTE_OK**, reproduction_ok=True, promotion_edge=PASS, split {'status': 'CLEAN', 'checks': ['dates parseable (2026-12-03 .. 2026-12-26)']}, all 9 numeric claims MATCH exactly (diff 0). The mechanical PROMOTE_OK only reflects the tiny Brier edge vs the ask price; vs Kalshi mid F3 dBrier is +8.04e-06 with CI crossing 0 (p=0.46) and post-fee ROI is -6.27% -> NO EDGE.

## 2. Data and coverage (read-only derived files, all data <= 2026-12-26)
- Historical games: **3,932** regular-season games, seasons {'2024-25': 1312, '2025-26': 1312, '2023-24': 1308}, dates 2023-10-10..2026-04-16; closing real-vig anchors `close_tot`/`close_p_over` from `games_analysis.pkl`; zero `translated_main_fair` rows loaded. Flag merge coverage h/a = 0.9896/0.9896; trigger game counts {'V0_b2b_goalie': 107, 'V1_backup_any': 2650, 'V2_backup_both': 736, 'V3_team_b2b': 993, 'V4_team_b2b_backup': 744, 'V5_team_b2b_starter': 331, 'V6_backup_share_lt50': 2814, 'V7_backup_on_goalie_b2b': 40, 'V8_backup_home': 1541, 'V9_backup_away': 1845, 'V10_rested_nonbackup_both': 457, 'V11_backup_or_b2b_goalie': 2684}.
- Real sportsbook alternate-total odds (`fbq797_nhl_alts_raw.parquet`, 4-7 books, latest pre-tip snapshot per book, best decimal price across books, half-integer lines only): **22,670 game-line rows / 2,547 games** in {'2025-26': 12628, '2024-25': 10042} (2023-24 has no alt odds; used for F1 training via close anchors only).
- F3 Dec-2026 KXNHLTOTAL from `quote_time_log` (ET slate_date, real asks, spread<=0.05): **1,132 total tickers / 129 games / 17 ET dates (2026-12-03..2026-12-26)**; flag merge h/a = 1.0000/1.0000, date_mismatch=0, confirmed pre-tip ticker share=0.1422. Trigger game counts: {'V0_b2b_goalie': 10, 'V1_backup_any': 90, 'V2_backup_both': 31, 'V3_team_b2b': 31, 'V4_team_b2b_backup': 24, 'V5_team_b2b_starter': 8, 'V6_backup_share_lt50': 88, 'V7_backup_on_goalie_b2b': 7, 'V8_backup_home': 55, 'V9_backup_away': 66, 'V10_rested_nonbackup_both': 15, 'V11_backup_or_b2b_goalie': 93}.
- **Global F3 audit <= 2026-12-26:** quote_time_log 3,087,642 rows / 68,254 legs / 1,094 games / 24 ET dates; results.jsonl 34,399 rows / 24 settled dates; full 15+ date / 23k+ leg gate = **True**. (Files after 2026-12-26 excluded from analysis.)
- Saves-prop coverage: Dabble board files 18, raw pregame rows 167, matched starter rows 60, DNP/void rows 1, games 35, ET dates ['2026-11-10', '2026-11-11', '2026-11-12', '2026-11-13', '2026-11-14']; outcome panel rows (2024+) **6,470**; Kalshi saves series present = False; historical sportsbook saves odds present = False.
- Flags validated against `team_goalie_flags.pkl`: overlap 6,448; backup agree 0.9330 (ref mean 0.4152, ours 0.4400); team_b2b agree 1.0000; g_b2b agree 1.0000.

### Leakage / validity checks (all pass)
- `leakage_check.py` all_pass = **True**.
- Date cutoff <= 2026-12-26 on every panel: {'hist_games_max': '2026-04-16', 'hist_alt_max': '2026-04-16', 'f3_panel_sd_max': '2026-12-26', 'saves_outcome_max': '2026-12-26', 'saves_dabble_et_max': '2026-11-14'}.
- F3 ET slate-date joins: {'date_mismatch': 0, 'snapshot_pretip_share': 1.0, 'sd_min': '2026-12-03', 'sd_max': '2026-12-26', 'n_dates': 17}; F3 date==sd mismatch = 0. No raw UTC `[:10]` slicing on box-score JSON.
- Causal flags independently recomputed from strictly prior rows (backup modal-starter prior 10, team_b2b prior calendar day, g_b2b prior appearance incl. relief, prev5 shift 1): {'backup_agree': 1.0, 'team_b2b_agree': 1.0, 'g_b2b_agree': 1.0, 'starter_changed_agree': 1.0, 'prev5_corr': 1.0, 'n_rows': 6470}.
- No synthetic-ask / `translated_main_fair` columns in any input: bad_cols=[].
- Dabble saves props are pregame snapshots on real ET dates: {'n_rows': 60, 'n_games': 35, 'n_dates': 5, 'dates': ['2026-11-10', '2026-11-11', '2026-11-12', '2026-11-13', '2026-11-14'], 'board_et_date_match': 1.0, 'board_dt_min': '2026-11-10T20:52:23.934552+00:00', 'board_dt_max': '2026-11-14T19:07:05.816756+00:00'}.
- No `master.db`, `pm.db`, `snapshots.db`, WAL/SHM, or other SQLite opened; no credential files read; no live model code edited; no bets or APIs; no git commit/push.

## 3. Variants tested (pre-registered; all counted in ledger)
| id | definition | F1/F2/F3 test trigger games |
|---|---|---|
| `V0_b2b_goalie` | either starter played on the previous calendar day (g_b2b=1) | 44/47/10 |
| `V1_backup_any` | either starter is a backup (not modal starter of team's prior 10 games) | 881/918/90 |
| `V2_backup_both` | both starters are backups | 225/273/31 |
| `V3_team_b2b` | either team is playing the 2nd game of a back-to-back (team_b2b=1) | 340/358/31 |
| `V4_team_b2b_backup` | PRIMARY: either team on team_b2b and its starter is a backup | 253/271/24 |
| `V5_team_b2b_starter` | CONTROL: either team on team_b2b and its starter is NOT a backup | 113/125/8 |
| `V6_backup_share_lt50` | either starter has prior-82-game start share < 0.50 | 916/974/88 |
| `V7_backup_on_goalie_b2b` | either starter is a backup AND played previous calendar day | 20/17/7 |
| `V8_backup_home` | home starter is a backup | 485/553/55 |
| `V9_backup_away` | away starter is a backup | 621/638/66 |
| `V10_rested_nonbackup_both` | ANTI-CONTROL: both starters rest>=3 days and neither is a backup | 151/128/15 |
| `V11_backup_or_b2b_goalie` | union: either starter is a backup or played previous calendar day | 894/931/93 |

Walk-forward folds: **F1** train 2023-24 -> test 2024-25; **F2** train 2023-24+2024-25 -> test 2025-26; **F3** train 2023-24..2025-26 -> test Dec-2026 KXNHLTOTAL real asks. F1/F2 alternative-line probabilities use the B1 market-close empirical residual model; the variant adjustment is a 1-feature L2 logistic offset on logit(B1), fit only on training tickers (fair B1 0.10-0.90). ROI universes: all, near_main (|line-main|<=1.0); both OVER and inverse UNDER sides. Near-miss = |actual total - line| = 0.5.

## 4. Out-of-sample results
### 4a. Descriptive total-goal effect vs pregame line (all variants)
| variant | F1 trig | F1 diff_total [CI] p | F1 diff_bias (p) | F2 trig | F2 diff_total [CI] p | F2 diff_bias (p) | F3 trig | F3 diff_total [CI] p | F3 diff_bias (p) |
|---|---:|---|---|---:|---|---|---:|---|---|
| `V0_b2b_goalie` | 44 | +0.034 [-0.67,0.78] p=0.9465 | +0.046 (0.9135) | 47 | -0.087 [-0.78,0.63] p=0.8016 | -0.313 (0.3648) | 10 | +1.172 [-0.41,2.68] p=0.1379 | +1.077 (0.1749) |
| `V1_backup_any` | 881 | +0.055 [-0.22,0.32] p=0.7026 | -0.094 (0.4448) | 918 | +0.163 [-0.11,0.44] p=0.2389 | +0.013 (0.9125) | 90 | -0.025 [-0.93,0.90] p=0.9775 | -0.057 (0.8956) |
| `V2_backup_both` | 225 | +0.482 [0.11,0.84] p=0.0070 | +0.385 (0.0480) | 273 | +0.207 [-0.12,0.53] p=0.1849 | +0.033 (0.8046) | 31 | +0.341 [-0.53,1.29] p=0.4398 | +0.382 (0.4448) |
| `V3_team_b2b` | 340 | -0.173 [-0.46,0.12] p=0.2409 | -0.222 (0.1309) | 358 | -0.069 [-0.35,0.21] p=0.6207 | -0.169 (0.2329) | 31 | +0.171 [-0.73,1.13] p=0.7006 | +0.128 (0.7756) |
| `V4_team_b2b_backup` | 253 | -0.115 [-0.44,0.20] p=0.4838 | -0.203 (0.2259) | 271 | -0.004 [-0.31,0.31] p=0.9895 | -0.132 (0.3958) | 24 | -0.207 [-1.13,0.80] p=0.7046 | -0.223 (0.6417) |
| `V5_team_b2b_starter` | 113 | -0.350 [-0.78,0.08] p=0.1219 | -0.343 (0.1179) | 125 | -0.316 [-0.73,0.11] p=0.1459 | -0.323 (0.1479) | 8 | +1.419 [-0.33,2.94] p=0.1019 | +1.273 (0.1319) |
| `V6_backup_share_lt50` | 916 | +0.192 [-0.09,0.45] p=0.1689 | +0.030 (0.8436) | 974 | +0.282 [0.01,0.55] p=0.0430 | +0.017 (0.8516) | 88 | +0.542 [-0.32,1.42] p=0.2189 | +0.467 (0.2769) |
| `V7_backup_on_goalie_b2b` | 20 | -0.133 [-1.43,1.26] p=0.8186 | -0.015 (0.9385) | 17 | -0.376 [-1.44,0.61] p=0.4458 | -0.574 (0.2209) | 7 | +0.162 [-1.49,1.80] p=0.8110 | +0.129 (0.8850) |
| `V8_backup_home` | 485 | +0.212 [-0.05,0.46] p=0.1189 | +0.115 (0.4258) | 553 | +0.246 [-0.00,0.51] p=0.0540 | +0.170 (0.1799) | 55 | +0.158 [-0.65,0.98] p=0.6777 | +0.148 (0.7476) |
| `V9_backup_away` | 621 | +0.125 [-0.13,0.37] p=0.3218 | +0.029 (0.8196) | 638 | +0.034 [-0.22,0.29] p=0.7816 | -0.133 (0.3038) | 66 | +0.074 [-0.72,0.94] p=0.8566 | +0.087 (0.8526) |
| `V10_rested_nonbackup_both` | 151 | +0.058 [-0.33,0.45] p=0.7946 | +0.204 (0.3228) | 128 | -0.048 [-0.47,0.37] p=0.8176 | +0.107 (0.6137) | 15 | -0.323 [-1.50,0.91] p=0.5777 | -0.271 (0.6567) |
| `V11_backup_or_b2b_goalie` | 894 | +0.055 [-0.22,0.32] p=0.7056 | -0.099 (0.4238) | 931 | +0.199 [-0.08,0.49] p=0.1629 | +0.040 (0.7546) | 93 | +0.349 [-0.60,1.29] p=0.4568 | +0.290 (0.5487) |

Primary V4 direction is slightly negative on totals (more UNDER-leaning) but never significant: diff_total -0.115/-0.004/-0.207 and diff_bias -0.203/-0.132/-0.223 across F1/F2/F3. Under-rate diff is +6.1pp (p=0.085) in F1, +2.9pp (p=0.39) F2, +3.4pp (p=0.79) F3. Control V5 (team b2b with normal starter) flips sign in F3 (+1.42 total, p=0.10, 8 games).

### 4b. Calibration (Brier / log-loss and ECE) — primary and key variants
| fold | variant | n tickers | coef b | Brier baseline | Brier model | dBrier | dBrier 95% CI (gid) | p | ECE baseline | ECE model |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| F1 | `V1_backup_any` | 7872 | 0.0075 | 0.18786 | 0.18790 | -0.000037 | [-0.00008,0.00000] | 0.9690 | 0.0180 | 0.0186 |
| F1 | `V2_backup_both` | 7872 | 0.0277 | 0.18786 | 0.18783 | +0.000036 | [-0.00004,0.00012] | 0.1914 | 0.0180 | 0.0185 |
| F1 | `V3_team_b2b` | 7872 | -0.0432 | 0.18786 | 0.18772 | +0.000144 | [-0.00001,0.00031] | 0.0345 | 0.0180 | 0.0171 |
| F1 | `V4_team_b2b_backup` | 7872 | 0.0873 | 0.18786 | 0.18815 | -0.000291 | [-0.00057,-0.00001] | 0.9785 | 0.0180 | 0.0201 |
| F2 | `V1_backup_any` | 7872 | 0.0011 | 0.18275 | 0.18274 | +0.000007 | [0.00000,0.00001] | 0.0195 | 0.0162 | 0.0161 |
| F2 | `V2_backup_both` | 7872 | 0.1184 | 0.18275 | 0.18251 | +0.000241 | [-0.00011,0.00062] | 0.0980 | 0.0162 | 0.0124 |
| F2 | `V3_team_b2b` | 7872 | -0.0789 | 0.18275 | 0.18285 | -0.000101 | [-0.00039,0.00018] | 0.7616 | 0.0162 | 0.0203 |
| F2 | `V4_team_b2b_backup` | 7872 | -0.0066 | 0.18275 | 0.18275 | -0.000004 | [-0.00002,0.00002] | 0.6522 | 0.0162 | 0.0165 |
| F3 | `V1_backup_any` | 785 | 0.0106 | 0.18298 | 0.18297 | +0.000004 | [-0.00019,0.00020] | 0.4983 | 0.0207 | 0.0207 |
| F3 | `V2_backup_both` | 785 | 0.1169 | 0.18298 | 0.18279 | +0.000190 | [-0.00094,0.00136] | 0.3718 | 0.0207 | 0.0215 |
| F3 | `V3_team_b2b` | 785 | -0.0715 | 0.18298 | 0.18329 | -0.000308 | [-0.00109,0.00050] | 0.7651 | 0.0207 | 0.0163 |
| F3 | `V4_team_b2b_backup` | 785 | -0.0175 | 0.18298 | 0.18297 | +0.000008 | [-0.00016,0.00019] | 0.4628 | 0.0207 | 0.0205 |

Real-price calibration comparison (primary V4):
- F1 real alt rows (n=9,989): Brier market consensus 0.15355 vs B1 0.15369 vs model 0.15391; dBrier_vs_consensus -0.000361 CI [-0.00135,0.00059]; logloss consensus 0.47159 vs model 0.47118.
- F2 real alt rows (n=10,243): Brier market consensus 0.14873 vs B1 0.14906 vs model 0.14906; dBrier_vs_consensus -0.000332 CI [-0.00128,0.00055]; logloss consensus 0.45943 vs model 0.45942.
- F3 KXNHLTOTAL tickers (n=785, primary): Brier Kalshi mid 0.182978 vs model 0.182970; dBrier +8.04e-06 CI [-0.000162, +0.000192] p=0.463; logloss mid 0.548228 vs model 0.548217; ECE mid 0.02073 vs model 0.02046 — no improvement over market mid.

### 4c. Out-of-sample real-price ROI (primary V4; OVER and inverse UNDER)
Historical F1/F2: real sportsbook best decimal odds, half-integer lines; F3: real Kalshi ask + exact ceil 7% taker fee. `near_main` = |line - main_line| <= 1.0. Cluster bootstrap p is one-sided p(ROI<=0) by game. All cells have BH q=1.0.
| fold | universe | side | n | games | dates | hit | ROI | 95% CI (gid) | p (gid) |
|---|---|---|---:|---:|---:|---:|---:|---|---:|
| F1 | all | over | 1948 | 246 | 110 | 0.479 | -9.63% | [-20.91%, +2.63%] | 0.9450 |
| F1 | all | under | 1948 | 246 | 110 | 0.521 | -0.77% | [-12.70%, +11.45%] | 0.5537 |
| F1 | near_main | over | 738 | 246 | 110 | 0.454 | -13.38% | [-24.38%, -2.11%] | 0.9905 |
| F1 | near_main | under | 738 | 246 | 110 | 0.546 | +5.90% | [-5.60%, +17.44%] | 0.1704 |
| F2 | all | over | 2652 | 266 | 116 | 0.428 | -8.73% | [-23.44%, +7.19%] | 0.8626 |
| F2 | all | under | 2652 | 266 | 116 | 0.572 | -9.61% | [-18.34%, -0.51%] | 0.9800 |
| F2 | near_main | over | 797 | 266 | 116 | 0.479 | -7.82% | [-18.38%, +2.67%] | 0.9190 |
| F2 | near_main | under | 797 | 266 | 116 | 0.521 | -1.50% | [-11.69%, +8.93%] | 0.6132 |
| F3 | all | over | 210 | 24 | 11 | 0.571 | -4.29% | [-20.20%, +10.70%] | 0.6972 |
| F3 | all | under | 210 | 24 | 11 | 0.429 | -3.58% | [-23.75%, +17.97%] | 0.6262 |
| F3 | near_main | over | 66 | 24 | 11 | 0.606 | -4.40% | [-31.91%, +22.10%] | 0.6187 |
| F3 | near_main | under | 66 | 24 | 11 | 0.394 | -5.28% | [-45.54%, +36.23%] | 0.6062 |

The only uncorrected formal ROI p<0.05 across all variants/folds is V2_backup_both F1 all-over (n=1,707, 216 games, 113 dates, ROI +12.71%, CI [-1.86%, +28.72%], p=0.043, q_bh=1.0); CI crosses 0. F3 primary all-over ROI -4.29% (n=210, 24 games, 11 dates), all-under -3.58%; near-main over -4.40%, under -5.28% — all negative with wide CIs.

### 4d. Near-miss lines and inverse side (primary V4; trigger vs non-trigger)
| fold | group | n lines | near-miss share | just-miss over | just-make over | near-miss over hit | near-miss over ROI* | near-miss under hit | near-miss under ROI* |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | trigger | 1948 | 22.59% | 11.24% | 11.34% | 50.23% | +18.99% | 49.77% | +48.49% |
| F1 | non_trigger | 8094 | 23.34% | 11.58% | 11.76% | 50.40% | NA | 49.60% | NA |
| F2 | trigger | 2652 | 19.16% | 9.54% | 9.62% | 50.20% | +56.53% | 49.80% | +26.56% |
| F2 | non_trigger | 9976 | 19.69% | 9.87% | 9.81% | 49.85% | NA | 50.15% | NA |
| F3 | trigger | 210 | 22.38% | 10.95% | 11.43% | 51.06% | -5.73% | 48.94% | -2.62% |
| F3 | non_trigger | 922 | 19.85% | 9.87% | 9.98% | 50.27% | NA | 49.73% | NA |

*Near-miss ROI is an ex-post outcome-conditioned subset diagnostic (`formal=False`): both OVER and UNDER sides are inflated by selecting lines that finished within 0.5 goals of the total and by cross-book best-price selection; it is NOT tradable or EDGE evidence. Near-miss OVER/UNDER hit rates are ~50% in every group and fold; F3 near-miss inverse UNDER ROI is -2.6% (CI [-20.5%, +25.3%]), not positive.

### 4e. F3 confirmed pre-tip secondary check (primary V4)
- {"n": 9, "n_games": 1, "n_dates": 1, "under_roi": -0.28400955, "under_roi_ci_gid": [null, null], "over_roi": 0.15830116, "over_roi_ci_gid": [null, null], "note": "strict pre-tip CONFIRMED both starters subset; small n, diagnostic only"}

### 4f. Saves props — large-sample outcome panel + real Dabble lines
Large-sample outcome panel (2024-26, 6,470 starter appearances, 3,235 games, 429 dates; no line/price available):
| trigger | n1 | saves diff [CI] p | shotsAgainst diff [CI] p | goalsAgainst diff [CI] p | saves_surprise diff [CI] p |
|---|---:|---|---|---|---|
| `BACKUP_ANY` | 2846 | +0.540 [0.22,0.89] p=0.0020 | +0.659 [0.33,1.01] p=0.0010 | +0.122 [0.05,0.20] p=0.0020 | +0.705 [0.36,1.07] p=0.0020 |
| `TEAM_B2B` | 990 | +0.881 [0.43,1.32] p=0.0010 | +0.996 [0.55,1.44] p=0.0010 | +0.118 [0.01,0.22] p=0.0320 | +1.036 [0.57,1.54] p=0.0010 |
| `G_B2B` | 114 | +0.138 [-1.01,1.32] p=0.8176 | +0.383 [-0.78,1.61] p=0.5317 | +0.263 [-0.05,0.56] p=0.0970 | +0.765 [-0.56,2.13] p=0.2449 |
| `TEAM_B2B_BACKUP` | 699 | +1.154 [0.65,1.65] p=0.0010 | +1.314 [0.81,1.82] p=0.0010 | +0.165 [0.03,0.29] p=0.0130 | +1.295 [0.73,1.84] p=0.0010 |
| `BACKUP_ON_G_B2B` | 52 | +0.440 [-1.36,2.21] p=0.6377 | +0.521 [-1.32,2.33] p=0.5927 | +0.111 [-0.37,0.57] p=0.6777 | +1.252 [-0.96,3.45] p=0.2669 |

Real Dabble saves-prop lines (['2026-11-10', '2026-11-11', '2026-11-12', '2026-11-13', '2026-11-14'], 60 matched starter props, 35 games; decimal odds, no Kalshi fee): ALL mean bias actual-line +0.383, over hit 56.67%, under ROI -13.43%, over ROI +14.57%.
| trigger | n | n dates | mean bias (saves-line) [CI] p | under hit | under ROI | over ROI |
|---|---:|---:|---|---:|---:|---:|
| `ALL` | 60 | 5 | +0.38 [-1.29,2.08] p=0.6377 | 43.33% | -13.43% | +14.57% |
| `BACKUP_ANY` | 25 | 5 | +1.26 [-0.74,3.36] p=0.2279 | 48.00% | -3.04% | +5.12% |
| `NON_BACKUP` | 35 | 5 | -0.24 [-2.28,2.24] p=0.8146 | 40.00% | -20.86% | +21.31% |
| `TEAM_B2B` | 2 | 2 | -0.50 [-0.50,-0.50] p=0.0010 | 100.00% | +97.00% | -100.00% |
| `TEAM_B2B_BACKUP` | 2 | 2 | -0.50 [-0.50,-0.50] p=0.0010 | 100.00% | +97.00% | -100.00% |
| `ANY_B2B` | 2 | 2 | -0.50 [-0.50,-0.50] p=0.0010 | 100.00% | +97.00% | -100.00% |
| `OPP_BACKUP` | 24 | 5 | +1.54 [-1.07,4.21] p=0.2759 | 45.83% | -7.79% | +10.75% |

Saves-prop rows are `formal=False` (only 5 ET dates; TEAM_B2B/TEAM_B2B_BACKUP/ANY_B2B n=2). The large-sample outcome panel shows backup/b2b starters make more saves, but that is outcome-only with no line/price, and the tiny real prop panel shows no reliable under/over edge.

### 4g. F3 frozen evaluator + blind recompute
- Frozen evaluator (F3 primary V4, 2,264 side rows / 17 ET dates): hit 50.00%, ROI pre-fee -2.55%, ROI post-fee -6.27% (cluster 95% CI [-15.93%,+4.74%], p(ROI<=0)=0.8806), Brier model 0.140067 vs ask 0.140106 (skill 0.000278), logloss 0.43402, ECE 0.00921, label_sanity OK.
- Blind recompute: **PROMOTE_OK**, reproduction_ok=True, promotion_edge=PASS, split {'status': 'CLEAN', 'checks': ['dates parseable (2026-12-03 .. 2026-12-26)']}, n_recomputed=2264; all 9 numeric claims MATCH exactly (diff 0). Mechanical PROMOTE_OK reflects only the tiny Brier edge vs ask price; vs Kalshi mid dBrier is +8.04e-06 with CI crossing 0 (p=0.46), and post-fee ROI is -6.27%.

## 5. Multiplicity ledger and gates
- Ledger rows: **490** (formal **370**; by family: {'ROI': 144, 'DESC': 108, 'CALIB': 72, 'NEAR_MISS': 72, 'CALIB_REAL': 48, 'SAVES_DABBLE': 21, 'SAVES_OUTCOME': 20, 'SAVES_DABBLE_DIFF': 3, 'ROI_CONF_PRETIP': 2}). Non-formal rows are low-support cells (n<20 or <10 games), ex-post near-miss diagnostics, and the 5-date Dabble saves-prop diagnostics.
- BH q<=0.05 by gid: **0**; by date: **0**; Holm: **0**; family-wise BH: **11** (all 11 are `SAVES_OUTCOME` outcome-only cells with no line/price; global q_bh 0.053-0.074). Formal cells with uncorrected p_gid<0.05 are listed in 4c/4a/4f; all have q_bh=1.0 or >0.05.
- Gates: **EDGE=False**, **DEPLOYABLE_FIX=False**, verdict **NO EDGE**. Strict gate requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 (clustered 95% CI > 0, BH q<=0.05) AND positive net-of-fee F3 real-ask ROI (15+ ET dates, clustered 95% CI > 0, BH q<=0.05). Historical Kalshi mid is absent locally (quote_time_log starts Dec-2026), so F1/F2 Kalshi-mid baseline is unverifiable; real saves-prop history covers only 5 ET dates and maker shadow_sim has zero KXNHLTOTAL rows; fail-closed -> NO EDGE.

## 6. Maker adverse-selection simulation
- Ran `maker_fill_simulator.py` on `research/freebuff_runs/fbq404_work/shadow_sim.parquet`: 9989 rows total, 564 NHL rows, series {'KXNHLPTS': 564}; zero overlap with the 1132 KXNHLTOTAL tickers -> **maker_claim_allowed=False**.
- Diagnostic only on available KXNHLPTS shadow legs (bid, fill-conditional): n=564, games=33, dates=6, fill_rate=0.172, y_all=0.500, y_fill=0.351, adverse_vs_all=-0.149, roi_fill_ceil=-15.32%. Not a maker claim for alt totals; under 15 dates.

## 7. Why it missed / Next hypothesis
- **Why it missed:** the team-total effect of backup / back-to-back goalie spots is tiny relative to hockey total variance and is already embedded in the real total/alt-total price; point estimates are slightly UNDER-leaning but unstable and insignificant across seasons; real-price ROI is negative after vig/fee; F3 primary triggers cover only 24 games / 11 ET dates (below the 15-date gate). The saves-prop effect (backup/b2b starters make ~+0.5 to +1.3 more saves) is real in outcome data but has no historical real market line/price to trade against (only 5 Dabble dates), and the small Dabble panel shows no reliable under/over edge.
- **Next hypothesis:** (1) build a longer real saves-prop market panel (or Kalshi/other book saves series) and test backup/b2b vs pregame saves line with proper dual baseline; (2) test cross-market relative value (team total UNDER + goalie saves OVER) when a backup starter on a back-to-back is confirmed pre-tip; (3) keep shadow maker simulation for KXNHLTOTAL once shadow rows exist; (4) any further team-total variants must wait for a larger F3 window (15+ trigger dates).

## 8. Limitations
- Historical F1/F2 have no real Kalshi alt-rung asks/mid; only B1_market_close (real-vig closing totals/over) and real sportsbook alternate_totals best decimal odds/fair consensus are available, so the strict dual-baseline (B1_market_close AND Kalshi mid) cannot be verified and EDGE/DEPLOYABLE_FIX is never certified (fail-closed).
- F3 Dec-2026 KXNHLTOTAL real-ask panel is small: 129 games / 17 ET dates; primary trigger spans 24 games / 11 ET dates (F1 246 games, F2 266 games; F3 below 15-date minimum for a certified trigger edge). Above/below-main rung subsets can be very small.
- Real saves-prop lines/prices exist only on the Dabble board (Nov 10-14 2026 ET, 5 ET dates, 60 matched starter props, 35 games); quote_time_log has no saves series, and odds_api_historical/odds_hist have no goaltender saves market. Therefore saves-prop OOS ROI is diagnostic only and cannot be certified (5 dates < 15-date gate).
- The large-sample saves outcome panel (6,470 starter appearances, 3,235 games, 429 dates) has no market line/price, so the backup/b2b 'more saves' effect is outcome-only and cannot be converted to a priced under/over ROI on its own. Global BH q is 0.053-0.074 (not <=0.05); only family-wise BH within the SAVES_OUTCOME family is <=0.05.
- Near-miss ROI rows are an ex-post diagnostic subset (|actual total - line| = 0.5); both over and under ROI are inflated by outcome-dependent line selection and cross-book best-price selection, so those rows are marked formal=False and are NOT tradable or EDGE evidence. Only near-miss shares and hit rates by trigger group are informative.
- Historical 2024-25/2025-26 real alt odds came from fbq797_nhl_alts_raw.parquet (4-7 books; latest pre-tip snapshot per book, best price across books, half-integer lines only); 2023-24 has no alt odds so F1 training uses B1 close-anchor residual distribution only.
- 2023-24 goalie workload uses team_games.pkl goalie/goalie_sa reconstruction (no 2023-24 goalie_games JSON cache); F1 train sees a somewhat wider high-shot tail (documented limitation).
- shadow_sim.parquet contains zero KXNHLTOTAL rows; fill-conditional maker adverse selection cannot be evaluated for this target panel and no maker ROI/EDGE claim is made. Diagnostic on available KXNHLPTS shadow legs (6 dates) is not a maker claim.
- Blind recompute returns PROMOTE_OK mechanically because brier_skill_vs_market vs the ask price is +0.00028 (>0); vs Kalshi mid the model dBrier is +0.000008 with 95% CI crossing 0 (p=0.46) and post-fee ROI is -6.27%, so this is not an economic edge.
- No SQLite/database was opened; no translated_main_fair rows used; no live model code edited; no bets or APIs; no git commit/push; data cutoff <= 2026-12-26 enforced on every panel.

## 9. Artifacts and reproducibility
All new files are inside `research/freebuff_runs/`:

- Report: `research/freebuff_runs/FBQ-FS-20261228-2351-0050_goalie_fatigue_b2b_unders.md`
- Compact results JSON: `research/freebuff_runs/FBQ-FS-20261228-2351-0050_goalie_fatigue_b2b_unders.json`
- Ledger CSV: `research/freebuff_runs/FBQ-FS-20261228-2351-0050_goalie_fatigue_b2b_unders_ledger.csv`
- Variant summary CSV: `research/freebuff_runs/FBQ-FS-20261228-2351-0050_goalie_fatigue_b2b_unders_variant_summary.csv`
- Work dir: `research/freebuff_runs/fbq_fs_20261228_2351_0050_work/`
  - `research/freebuff_runs/fbq_fs_20261228_2351_0050_work/analysis_goalie_fatigue_b2b_unders.py` (Agent37 main analysis)
  - `research/freebuff_runs/fbq_fs_20261228_2351_0050_work/build_panels_reference.py` (original panel-build script from prior 0026 attempt; inputs copied unchanged)
  - `research/freebuff_runs/fbq_fs_20261228_2351_0050_work/leakage_check.py`, `research/freebuff_runs/fbq_fs_20261228_2351_0050_work/leakage_check.json`
  - `research/freebuff_runs/fbq_fs_20261228_2351_0050_work/results.json`, `ledger.csv`, `variant_summary.csv`, `build_report.py`
  - `research/freebuff_runs/fbq_fs_20261228_2351_0050_work/agent37_run.log`, `agent37_run2.log`, `agent37_stdout.log`, `preds_sha256.txt`
  - `research/freebuff_runs/fbq_fs_20261228_2351_0050_work/evals/eval_f3_primary.json`, `blind_claims.json`, `blind_result.json`, `frozen_eval_stdout.json`
  - `research/freebuff_runs/fbq_fs_20261228_2351_0050_work/inputs/` (copied compact panels + coverage_audit.json + maker_sim.json + flags_validation.json)
- Commands:
  - Leakage/validity check: `python3 research/freebuff_runs/fbq_fs_20261228_2351_0050_work/leakage_check.py`
  - Full compute on Agent37: `python3 research/agent37_fleet/agent37_runner.py run-batch --script research/freebuff_runs/fbq_fs_20261228_2351_0050_work/analysis_goalie_fatigue_b2b_unders.py --input research/freebuff_runs/fbq_fs_20261228_2351_0050_work/inputs --pip numpy --pip pandas --pip pyarrow --memory 8 --type performance --timeout 1800 --output-dir research/freebuff_runs/fbq_fs_20261228_2351_0050_work/a37_out2`
  - Frozen eval (primary): `python3 research/freebuff_runs/frozen_evaluator.py eval --preds <temporary f3 side-level dump> --study-id FBQ-FS-20261228-2351-0050 --variant-id FBQGFATB2B_F3_V4_team_b2b_backup --family goalie_fatigue_b2b_unders --status discard --liquidity taker --stake dollar --bootstrap 2000 --out research/freebuff_runs/fbq_fs_20261228_2351_0050_work/evals/eval_f3_primary.json`
  - Blind recompute: `python3 research/freebuff_runs/blind_recompute.py --preds <temporary f3 side-level dump> --claimed research/freebuff_runs/fbq_fs_20261228_2351_0050_work/evals/blind_claims.json --json`
  - Raw canonical prediction dump was deleted after frozen_evaluator and blind_recompute per disk hygiene (sha256 `5ca6f09162f54f0eb531f819ded2ac92a2c8f9d39afc9d08da1a054087d7e15c` recorded in `research/freebuff_runs/fbq_fs_20261228_2351_0050_work/preds_sha256.txt`); no raw prediction parquet/CSV retained in study outputs.

