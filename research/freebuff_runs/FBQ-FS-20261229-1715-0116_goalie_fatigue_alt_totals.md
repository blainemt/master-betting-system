# FBQ-FS-20261229-1715-0116 — Goalie fatigue alt totals V5 (new interaction variants: xG/PDO/form/pace-volatility, NHL real alt odds + Dec-2026 Kalshi real asks)

**Verdict: NO EDGE / NOT DEPLOYABLE (research only, fail-closed on strict dual baseline).**
**Generated:** 2026-12-29T20:35:17-05:00  |  **Seed:** 20261231  |  **Bootstrap B:** 2000  |  **Primary new variant:** `T1_fatigue_x_high_xgf_opp`

Scope: hypothesis family `goalie_fatigue_alt_totals` (focus sport ALL -> goalie-specific mechanism is NHL only; no other sport has goalies). Research only: no bets/orders/APIs, no live model edits, no SQLite opened, no git commit/push. All new files are under `research/freebuff_runs/`.

## 1. Bottom line
- **12 new preregistered interaction variants (T1..T12) plus 3 prior anchor controls (V0, N17, Q7) were tested walk-forward** on real sportsbook alternate-total prices (2024-25, 2025-26) and Dec-2026 KXNHLTOTAL real Kalshi asks. Of **445 formal tests** (630 ledger rows), **0** survive BH q<=0.05 by game or date; Holm = 0; family-wise BH = 0. 4 formal cells have uncorrected p_gid<0.05, min formal q_bh_gid=0.6672 (section 4d).
- **No new interaction adds robust OOS calibration skill.** Primary `T1_fatigue_x_high_xgf_opp` coefficient estimates are small (F1 +0.0000, F2 -0.0151, F3 +0.0182). dBrier vs B1/Kalshi mid is +0.000000 (F1, p=0.001), -0.000013 (F2, p=0.791, uncorrected), -0.000069 (F3, p=0.934); all CIs cross 0 (F1 `coef_b`=0 and dBrier=0 exactly, no model adjustment; its p=0.001 is floating-point sign noise from the expit/logit roundtrip at b=0, not a real effect). No fold shows a positive primary dBrier/dLogLoss; T7 shows a small uncorrected positive dBrier in F2 (p=0.011) and T8 is positive but insignificant across folds; neither survives BH (section 4d). Real sportsbook no-vig consensus and Kalshi mid tie or beat the model on Brier in F1/F2/F3.
- **ROI is negative or insignificant.** Primary real-price ROI is negative on all over/under cells in F1/F2; F3 all-over -19.72% (n=88 tickers / 10 games / 6 ET dates, CI [-39.73%, +0.00%], p=0.975), F3 all-under +18.20%, F3 near-main over -17.76% and near-main under +16.91%. The inverse UNDER side is not significantly positive after real prices/fees (F3 all-under +18.20%, CI crosses 0).
- **Best F3 rung cells fail multiplicity and the 15-ET-date gate:** `T1_fatigue_x_high_xgf_opp` F3 above_main under +17.50% (n=30, 10 games, 6 dates, p_gid=0.0015, q_bh=0.667); `T6_fatigue_x_total_mean_ge66` F3 below_main over +3.37% (n=54, 18 games, 11 dates, p_gid=0.0690, q_bh=1.000). All are small-sample, single-fold diagnostics and not the primary variant.
- **Near-miss lines show no consistent interaction across folds (F3 diagnostic only).** Primary trigger vs non-trigger near-miss shares: F1 23.34% vs 23.17% (diff +0.17pp, p_gid=0.69), F2 19.06% vs 19.63% (diff -0.56pp, p_gid=0.21), F3 22.73% vs 20.11% (diff +2.61pp, p_gid=0.002; diagnostic formal=False). The F3 diagnostic shift does not repeat in F1/F2 and is based on only 10 trigger games / 6 ET dates. Near-miss ROI subsets are ex-post selection-biased diagnostics (formal=False); the F3 near-miss inverse UNDER is +19.47%, not a tradable edge.
- **Maker adverse-selection sim was run** (`maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`) but shadow_sim has **zero KXNHLTOTAL rows** (only KXNHLPTS, 564 rows / 6 dates): **maker_claim_allowed=False**. No maker ROI/EDGE claim is made.
- **Frozen evaluator + blind recompute:** F3 primary (T1) 2264 side rows / 17 ET dates: hit 50.00%, post-fee ROI -6.27%, Brier model 0.140123 vs ask 0.140106 (skill -0.000122), logloss 0.43417, ECE 0.00902. Blind recompute `REPRO_OK_NO_EDGE` (reproduction_ok=True, split CLEAN). The model is worse than the Kalshi ask on Brier (negative skill), post-fee ROI is strongly negative -> NO EDGE.

## 2. Data and coverage (read-only derived files, all data <= 2026-12-26)
- Historical games: **3932** games, seasons {'2024-25': 1312, '2025-26': 1312, '2023-24': 1308}, dates 2023-10-10..2026-04-16. Closing real-vig anchors `close_tot`/`close_p_over` from prior verified panels; zero `translated_main_fair` columns loaded.
- Real sportsbook alternate-total odds: **22670 game-line rows / 2547 games** in {'2025-26': 12628, '2024-25': 10042} (2023-24 has no alt odds; used for F1 training via close anchors only).
- F3 Dec-2026 KXNHLTOTAL from `quote_time_log` (ET slate_date, real asks, spread<=0.05): **1132 total tickers / 129 games / 17 ET dates (2026-12-03..2026-12-26)**.
- **Global F3 audit <= 2026-12-26:** quote_time_log 3,087,642 rows / 68,254 legs / 1,094 games / 24 ET dates; results.jsonl 35,508 rows / 24 settled dates; full 15+ date/23k+ leg gate = **True**. Files after 2026-12-26 were excluded from analysis.
- Note on feature drift: `pace` and shot-volume medians drift across seasons (NHL 2023-24 vs 2026-27), so the new variants use season-stable features (team xG, PDO, save%, shooting%, schedule density, total mean, pace volatility, GSAA) with preregistered constants; no threshold is fit on test folds.

### Leakage / validity guards (all checks pass: `all_pass=True`)
- Date cutoff <= 2026-12-26 on every panel: hist max 2026-04-16, F3 max 2026-12-26.
- ET slate-date joins everywhere: F3 `game_start_utc` -> America/New_York equals `sd` with date_mismatch=0, pre-tip snapshot share=1.0. No raw UTC `[:10]` slicing on box-score JSON.
- Causal goalie workload: independently recomputed from `goalie_starter_flags` each starter's strictly prior start shotsAgainst and rest days; stored `gw_prev_sa`/`gw_prev_rest` agree 1.0000 on both sides (n=3840/3827). Prior start only; no same-game or post-game information.
- Feature panels are compact derived parquets; no `master.db`, `pm.db`, `snapshots.db`, WAL/SHM, or other SQLite opened; no credential files read; no live model code edited; no bets or APIs; no git commit/push.
- F3 own-game mapping full (129 games, 17 dates, date_map mismatch 0); alt-odds gids all present in hist games; full F3 coverage gate True; F3 real asks present with ya+na>1 share 1.0.

## 3. Variants tested (pre-registered; all counted in ledger)
| id | definition | F1/F2/F3 test trigger games |
|---|---|---:|
| `V0_baseline_ge35_le2` | ANCHOR (prior 0020 baseline): either starter prev SA>=35 and rest<=2 | 103 / 89 / 6 |
| `N17_rest_le2_sa25` | ANCHOR (prior 0044 primary): either starter rest<=2 AND prev SA>=25 | 452 / 426 / 42 |
| `Q7_fatigue_team_lowsave` | ANCHOR (prior 0068 primary): (tired home starter & home save_pct<0.90) OR (tired away starter & away save_pct<0.90) | 296 / 315 / 31 |
| `T1_fatigue_x_high_xgf_opp` | PRIMARY: (tired home starter & away team_xgf>=0.66) OR (tired away starter & home team_xgf>=0.66) (tired goalie faces high-xG opponent) | 153 / 117 / 10 |
| `T2_fatigue_x_high_hdxgf_opp` | NEW: (tired home starter & away team_hd_xgf>=0.26) OR (tired away starter & home team_hd_xgf>=0.26) (tired goalie faces high-danger xG opponent) | 217 / 137 / 4 |
| `T3_fatigue_x_low_xgf_own` | NEW: (tired home starter & home team_xgf<=0.59) OR (tired away starter & away team_xgf<=0.59) (tired goalie's own team low xG) | 135 / 109 / 13 |
| `T4_fatigue_x_pace_cv_high` | NEW: N17-trigger AND pace_cv>=0.14 (high game-to-game pace volatility) | 130 / 154 / 16 |
| `T5_fatigue_x_schedule_density_ge35` | NEW: N17-trigger AND schedule_density>=3.5 (congested schedule beyond 3-in-4) | 123 / 151 / 16 |
| `T6_fatigue_x_total_mean_ge66` | NEW: N17-trigger AND total_mean>=6.6 (high rolling scoring environment) | 91 / 122 / 18 |
| `T7_fatigue_x_team_pdo_low` | NEW: (tired home starter & home pdo<=0.98) OR (tired away starter & away pdo<=0.98) (tired goalie's team cold PDO) | 129 / 131 / 13 |
| `T8_fatigue_x_opp_pdo_high` | NEW: (tired home starter & away pdo>=1.02) OR (tired away starter & home pdo>=1.02) (opponent hot PDO) | 136 / 109 / 12 |
| `T9_fatigue_x_prev_save_hot` | NEW: (tired home starter & gw_prev_save_pct_h>=0.95) OR (tired away starter & gw_prev_save_pct_a>=0.95) (tired starter coming off a high-save% game) | 134 / 108 / 9 |
| `T10_fatigue_x_prev_gsaa_hot` | NEW: (tired home starter & gw_prev_gsaa1_h>=1.0) OR (tired away starter & gw_prev_gsaa1_a>=1.0) (tired starter coming off a standout GSAA game) | 198 / 154 / 15 |
| `T11_fatigue_x_opp_short_rest` | NEW: (tired home starter & away starter rest<=2) OR (tired away starter & home starter rest<=2) (N17-trigger side faces opposing starter also on short rest) | 93 / 87 / 10 |
| `T12_fatigue_x_team_shoot_low` | NEW: (tired home starter & home shooting_pct<=0.10) OR (tired away starter & away shooting_pct<=0.10) (tired goalie's team low shooting%) | 185 / 139 / 7 |

Walk-forward folds: **F1** train 2023-24 -> test 2024-25; **F2** train 2023-24+2024-25 -> test 2025-26; **F3** train 2023-24..2025-26 -> test Dec-2026 KXNHLTOTAL real asks. All T-variants combine the N17 trigger (rest<=2, prev SA>=25) with season-stable pregame features; thresholds are fixed constants preregistered before seeing test results.

## 4. Out-of-sample results (primary T1 and all variants)
### 4a. Calibration (tickers 0.10-0.90; model = market anchor + fitted variant offset)
| fold | n | coef_b | dBrier | dBrier 95% CI (gid) | p_dBrier | dLogLoss | p_dLogLoss | ECE baseline | ECE model | baseline |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
| F1 | 7872 | +0.00000 | +0.000000 | [+0.000000, +0.000000] | 0.001 | +0.000000 | 0.191 | +0.0180 | +0.0180 | B1_market_close |
| F2 | 7872 | -0.01508 | -0.000013 | [-0.000047, +0.000018] | 0.791 | -0.000036 | 0.801 | +0.0162 | +0.0163 | B1_market_close |
| F3 | 785 | +0.01821 | -0.000069 | [-0.000173, +0.000018] | 0.934 | -0.000185 | 0.943 | +0.0207 | +0.0206 | Kalshi_mid |
- F1 primary has `coef_b`=0.00000 and dBrier=0 exactly (no adjustment; the p=0.001 in the table is floating-point sign noise from the expit/logit roundtrip at b=0, not a real effect).
- Real sportsbook no-vig consensus / Kalshi mid beats or ties the primary model on Brier: F1 consensus 0.15354631 vs B1 0.15368533 vs model 0.15368533; F2 consensus 0.14873064 vs B1 0.14905822 vs model 0.14906639; F3 Kalshi mid 0.18297758 vs model 0.18304629 (dBrier -0.000069, CI crossing 0).
- F3 calibration bins for primary (mean_p vs realized y):
| bin | n | mean_p | y_rate |
|---|---:|---:|---:|
| 0.1 | 120 | 0.159 | 0.167 |
| 0.2 | 145 | 0.250 | 0.234 |
| 0.3 | 29 | 0.339 | 0.276 |
| 0.4 | 91 | 0.454 | 0.462 |
| 0.5 | 113 | 0.552 | 0.611 |
| 0.6 | 48 | 0.631 | 0.646 |
| 0.7 | 64 | 0.774 | 0.734 |
| 0.8 | 175 | 0.853 | 0.857 |

### 4b. Primary real-price ROI (OVER and inverse UNDER)
Historical F1/F2: real sportsbook best decimal odds, half-integer lines; F3: real Kalshi ask + exact ceil 7% taker fee. `near_main` = |line - main_line| <= 1.0. Cluster bootstrap p is one-sided p(ROI<=0) by game. All primary cells have BH q>0.05 (none survive multiplicity).
| fold | universe | side | n | games | dates | hit | ROI | 95% CI (gid) | p (gid) |
|---|---|---|---:|---:|---:|---:|---:|---|---:|
| F1 | all | over | 1191 | 150 | 96 | +49.79% | -10.36% | [-23.86%, +4.63%] | 0.928 |
| F1 | all | under | 1191 | 150 | 96 | +50.21% | -15.27% | [-25.71%, -4.43%] | 0.999 |
| F1 | near_main | over | 450 | 150 | 96 | +48.67% | -8.95% | [-22.16%, +4.38%] | 0.903 |
| F1 | near_main | under | 450 | 150 | 96 | +51.33% | -1.76% | [-15.58%, +11.93%] | 0.605 |
| F2 | all | over | 1107 | 113 | 76 | +43.36% | -6.47% | [-28.63%, +18.13%] | 0.711 |
| F2 | all | under | 1107 | 113 | 76 | +56.64% | -1.99% | [-18.31%, +16.39%] | 0.598 |
| F2 | near_main | over | 338 | 113 | 76 | +50.59% | -2.26% | [-20.02%, +14.54%] | 0.604 |
| F2 | near_main | under | 338 | 113 | 76 | +49.41% | -7.10% | [-22.61%, +10.11%] | 0.809 |
| F3 | all | over | 88 | 10 | 6 | +48.86% | -19.72% | [-39.73%, +0.00%] | 0.975 |
| F3 | all | under | 88 | 10 | 6 | +51.14% | +18.20% | [-9.58%, +46.69%] | 0.103 |
| F3 | near_main | over | 28 | 10 | 6 | +53.57% | -17.76% | [-53.47%, +24.26%] | 0.823 |
| F3 | near_main | under | 28 | 10 | 6 | +46.43% | +16.91% | [-50.79%, +77.37%] | 0.292 |

Line-regime cells above/below main are in the ledger and JSON. Best formal uncorrected ROI cells are all small-sample F3/F1 rungs that fail multiplicity (section 4d).

### 4c. Primary near-miss lines and inverse side (trigger vs non-trigger)
| fold | group | n lines | games | near-miss share | near-miss over hit | near-miss over ROI* | near-miss under ROI* |
|---|---|---:|---:|---:|---:|---:|---:|
| F1 | trigger | 1191 | 150 | +23.34% | +50.72% | +23.23% | +23.87% |
| F1 | non_trigger | 8851 | 1114 | +23.17% | +50.32% | +23.34% | +31.76% |
| F2 | trigger | 1107 | 113 | +19.06% | +48.82% | +40.38% | +52.03% |
| F2 | non_trigger | 11521 | 1170 | +19.63% | +50.02% | +59.50% | +30.63% |
| F3 | trigger | 88 | 10 | +22.73% | +50.00% | -20.45% | +19.47% |
| F3 | non_trigger | 1044 | 119 | +20.11% | +50.48% | -7.98% | -0.29% |

*Near-miss ROI is an ex-post outcome-conditioned subset diagnostic (`formal=False`): both OVER and UNDER sides are inflated by selecting lines that finished within 0.5 goals of the total and by cross-book best-price selection; it is NOT tradable or EDGE evidence. Near-miss under hit = 1 - over hit. Near-miss share difference (trigger minus non-trigger): F1 +0.17% (p_gid=0.691); F2 -0.56% (p_gid=0.212); F3 +2.61% (p_gid=0.002).

### 4d. All formal cells with uncorrected p_gid<0.05 (none survive multiplicity)
| variant | family | fold | universe | side | metric | n | games | dates | effect | 95% CI (gid) | p_gid | q_bh_gid |
|---|---|---|---|---|---|---:|---:|---:|---:|---|---:|---:|
| `T1_fatigue_x_high_xgf_opp` | ROI | F3 | above_main | under | roi | 30 | 10 | 6 | +0.17504 | [+0.08433, +0.23355] | 0.0015 | 0.6672 |
| `T7_fatigue_x_team_pdo_low` | CALIB | F2 | tickers_10_90 | yes | dBrier | 7872 | 1312 | 167 | +0.00023 | [+0.00003, +0.00044] | 0.0110 | 1.0000 |
| `T7_fatigue_x_team_pdo_low` | CALIB | F2 | tickers_10_90 | yes | dLogLoss | 7872 | 1312 | 167 | +0.00057 | [+0.00005, +0.00108] | 0.0190 | 1.0000 |
| `V0_baseline_ge35_le2` | ROI | F1 | below_main | over | roi | 230 | 96 | 73 | +0.04579 | [+0.00052, +0.08349] | 0.0245 | 1.0000 |

Best F3 rung cells: `T1_fatigue_x_high_xgf_opp` F3 above_main under +17.50% (n=30, 10 games, 6 dates, p_gid=0.0015, q_bh=0.667); `T6_fatigue_x_total_mean_ge66` F3 below_main over +3.37% (n=54, 18 games, 11 dates, p_gid=0.0690, q_bh=1.000). They fail the 15-date floor and BH multiplicity and are recorded as uncorrected candidate signals, not EDGE.

### 4e. F3 frozen evaluator + blind recompute
- Frozen evaluator (F3 primary T1, 2264 side rows / 17 ET dates): hit 50.00%, ROI pre-fee -2.55%, ROI post-fee -6.27% (cluster 95% CI [-15.93%, +4.74%], p(ROI<=0)=0.8806), Brier model 0.140123 vs ask 0.140106 (skill -0.000122), logloss 0.43417, ECE 0.00902.
- Blind recompute: **REPRO_OK_NO_EDGE**, reproduction_ok=True, split CLEAN, n_recomputed=2264; all 9 numeric claims MATCH exactly. Brier skill vs the Kalshi ask is negative (-0.000122) and post-fee ROI is -6.27%. No economic edge.

## 5. Multiplicity ledger and gates
- Ledger rows: **630** (formal **445**; by family: {'ROI': 360, 'NEAR_MISS': 135, 'CALIB': 90, 'DESC': 45}). Non-formal rows are low-support cells (n<20 or <10 games), ex-post near-miss diagnostics, and low-trigger cells.
- BH q<=0.05 by gid: **0**; by date: **0**; Holm: **0**; family-wise BH: **0**. Min formal q_bh_gid = 0.6672.
- Gates: **EDGE=False**, **DEPLOYABLE_FIX=False**, verdict **NO EDGE**. Strict gate requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 (clustered 95% CI > 0, BH q<=0.05) AND positive net-of-fee F3 real-ask ROI (15+ ET dates, clustered 95% CI > 0, BH q<=0.05). Historical Kalshi mid is absent locally (quote_time_log starts Dec-2026), so F1/F2 Kalshi-mid baseline is unverifiable and EDGE/DEPLOYABLE_FIX cannot be certified -> NO EDGE (fail-closed).

## 6. Maker adverse-selection simulation
- Ran `maker_fill_simulator.py` on `research/freebuff_runs/fbq404_work/shadow_sim.parquet`: 9989 rows total, 564 NHL rows, series {'KXNHLPTS': 564}; zero overlap with the 1132 KXNHLTOTAL tickers -> **maker_claim_allowed=False**.
- Diagnostic only on available KXNHLPTS shadow legs (bid, fill-conditional): n=564.0, games=33.0, dates=6.0, fill_rate=0.172, y_all=0.500, y_fill=0.351, adverse_vs_all=-0.149, roi_fill_ceil=-15.32%. Not a maker claim for alt totals; under 15 dates.

## 7. Why it missed / Next hypothesis
- **Why it missed:** the new axes (opponent xG / high-danger xG quality, own team xG, pace volatility, schedule density, rolling scoring environment, team/opponent PDO, prior-game save% / GSAA hot form, opposing starter short rest, own shooting%) do not shift total goals beyond the pregame line in a stable way. Primary T1 coefficient estimates are near zero across folds (F1 +0.00000, F2 -0.01508, F3 +0.01821); dBrier is +0.000000 (F1), -0.000013 (F2), -0.000069 (F3) with CIs crossing 0. T8_opp_pdo_high shows a small uncorrected positive dBrier in F2/F3 that does not survive BH; T1 F3 above-main under ROI (+17.50%, p=0.0015) and near-miss F3 shift are small-sample, under 15 dates, and fail multiplicity. Real-price ROI is negative after vig/fee; near-miss ROI is selection-biased; inverse UNDER is not significantly positive.
- **Next hypothesis:** (1) require confirmed pre-tip starter identity (not reconstructed prior-start workload) and test fatigue x confirmed back-up surprise in a multi-month forward alt-total panel; (2) test cross-market relative value between KXNHLTOTAL and KXNHLTSPREAD when a fatigued/confirmed backup starter is known; (3) add travel/timezone/trip features to the F3 panel (present only in historical data) and test road-trip fatigue interactions; (4) wait for KXNHLTOTAL shadow maker rows to price fill-conditional adverse selection (`maker_claim_allowed` is currently false); (5) any above/below-main rung signal needs a powered preregistered forward test before a claim.

## 8. Limitations
- Historical F1/F2 have no real Kalshi alt-rung asks/mid; only B1_market_close (real-vig closing totals/over) and real sportsbook alternate_totals best decimal odds/fair consensus, so the strict dual-baseline (B1_market_close AND Kalshi mid) cannot be verified and EDGE/DEPLOYABLE_FIX is never certified (fail-closed).
- F3 Dec-2026 KXNHLTOTAL real-ask panel is small: 129 games / 17 ET dates; new-variant triggers span 4-18 games (T1 10; T6 18) and some rung subsets cover only 6-11 ET dates (underpowered).
- Near-miss ROI rows are an ex-post diagnostic subset (|actual total - line| = 0.5); both over and under ROI are inflated by outcome-dependent line selection and cross-book best-price selection, so those rows are marked formal=False and are NOT tradable or EDGE evidence. Only near-miss shares and hit-rate differences by trigger group are informative.
- 2023-24 goalie workload uses prior reconstruction and F1 training sees a wider high-shot tail (documented in prior studies; features are strictly prior-start verified).
- Team xG, PDO and shooting% distributions shift moderately between historical seasons and Dec-2026 (F3 team_xgf median 0.632 vs 0.629; shooting_pct median 0.118 vs 0.107), so fixed-threshold variants have a different F3 trigger share; T-variant F3 triggers span 4-18 games (T1 10 games / 6 ET dates), underpowered for 15-date conclusions.
- Near-miss and ROI cells are evaluated on the trigger subset using real sportsbook alternate prices / Kalshi asks; no synthetic-ask fair==ask rows are used (`translated_main_fair` rows = 0).

## 9. Artifacts and reproducibility
All new files are inside `research/freebuff_runs/`:
- Report: `research/freebuff_runs/FBQ-FS-20261229-1715-0116_goalie_fatigue_alt_totals.md`
- Compact results JSON: `research/freebuff_runs/FBQ-FS-20261229-1715-0116_goalie_fatigue_alt_totals.json`
- Ledger CSV: `research/freebuff_runs/FBQ-FS-20261229-1715-0116_goalie_fatigue_alt_totals_ledger.csv`
- Variant summary CSV: `research/freebuff_runs/FBQ-FS-20261229-1715-0116_goalie_fatigue_alt_totals_variant_summary.csv`
- Work dir: `research/freebuff_runs/fbq_fs_20261229_1715_0116_work/`
  - `analysis_goalie_fatigue_alt_totals_v5.py` (Agent37 main analysis)
  - `coverage_audit.py`, `coverage_audit.json`; `leakage_check.py`, `leakage_check.json`
  - `maker_sim_check.py`, `maker_sim.json`
  - `results.json`, `ledger.csv`, `variant_summary.csv`, `preds_sha256.txt`
  - `evals/eval_f3_primary.json`, `evals/blind_claims.json`, `evals/blind_result.json`, `evals/frozen_eval_stdout.json`
  - `build_report.py` (this report builder)
  - `inputs/hist_games.parquet`, `inputs/hist_alt_totals.parquet`, `inputs/f3_panel.parquet`, `inputs/coverage_audit.json`, `inputs/maker_sim.json`
  - `agent37_run.log`; `a37_out/` (Agent37 batch output; raw prediction CSV deleted)
- Commands:
  - Coverage audit: `python3 research/freebuff_runs/fbq_fs_20261229_1715_0116_work/coverage_audit.py`
  - Leakage check: `python3 research/freebuff_runs/fbq_fs_20261229_1715_0116_work/leakage_check.py`
  - Maker check: `python3 research/freebuff_runs/fbq_fs_20261229_1715_0116_work/maker_sim_check.py`
  - Full compute on Agent37: `python3 research/agent37_fleet/agent37_runner.py run-batch --script research/freebuff_runs/fbq_fs_20261229_1715_0116_work/analysis_goalie_fatigue_alt_totals_v5.py --input research/freebuff_runs/fbq_fs_20261229_1715_0116_work/inputs --pip numpy --pip pandas --pip pyarrow --memory 8 --type performance --timeout 1800 --output-dir research/freebuff_runs/fbq_fs_20261229_1715_0116_work/a37_out`
  - Frozen eval (primary): `python3 research/freebuff_runs/frozen_evaluator.py eval --preds <temporary f3 side-level dump> --study-id FBQ-FS-20261229-1715-0116 --variant-id FBQGFAT5_F3_T1_fatigue_x_high_xgf_opp --family goalie_fatigue_alt_totals --status discard --liquidity taker --stake dollar --bootstrap 2000 --out research/freebuff_runs/fbq_fs_20261229_1715_0116_work/evals/eval_f3_primary.json`
  - Blind recompute: `python3 research/freebuff_runs/blind_recompute.py --preds <temporary f3 side-level dump> --claimed research/freebuff_runs/fbq_fs_20261229_1715_0116_work/evals/blind_claims.json --json`
  - Raw canonical prediction dump deleted after frozen_evaluator and blind_recompute per disk hygiene (sha256 in `preds_sha256.txt`); no raw prediction parquet/CSV retained.
