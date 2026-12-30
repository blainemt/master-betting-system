# FBQ-FS-20261229-1534-0092 — Goalie fatigue alt totals V4 (new interaction variants, NHL real alt odds + Dec-2026 Kalshi real asks)

**Verdict: NO EDGE / NOT DEPLOYABLE (research only, fail-closed on strict dual baseline).**
**Generated:** 2026-12-29T18:46:11-05:00  |  **Seed:** 20261230  |  **Bootstrap B:** 2000  |  **Primary new variant:** `R7_fatigue_x_opp_rest_ge4`

Scope: hypothesis family `goalie_fatigue_alt_totals` (focus sport ALL -> goalie-specific mechanism is NHL only; no other sport has goalies). Research only: no bets/orders/APIs, no live model edits, no SQLite opened, no git commit/push. All new files are under `research/freebuff_runs/`.

## 1. Bottom line
- **12 new preregistered interaction variants (R1..R12) plus 3 prior anchor controls (V0, N17, Q7) were tested walk-forward** on real sportsbook alternate-total prices (2024-25, 2025-26) and Dec-2026 KXNHLTOTAL real Kalshi asks. Of **440 formal tests** (630 ledger rows), **0** survive BH q<=0.05 by game or date; Holm = 0; family-wise BH = 0. 9 formal cells have uncorrected p_gid<0.05, min formal q_bh_gid=0.2199 (section 4d).
- **No new interaction adds robust OOS calibration skill.** Primary `R7_fatigue_x_opp_rest_ge4` coefficient estimates are small (F1 -0.0030, F2 +0.0644, F3 +0.0864). dBrier vs B1/Kalshi mid is -0.000003 (F1, p=0.718), +0.000175 (F2, p=0.033, uncorrected), -0.000276 (F3, p=0.732); all CIs cross 0. F2 is the only fold with a positive uncorrected dBrier/dLogLoss, and it does not survive BH (q=1.0). Real sportsbook no-vig consensus and Kalshi mid tie or beat the model on Brier in F1/F2/F3.
- **ROI is negative or insignificant.** Primary real-price ROI is negative on all over/under cells in F1/F2; F3 all-over -6.96% (n=246 tickers / 28 games / 15 ET dates, CI [-21.13%, +7.97%], p=0.813), F3 all-under +0.10%, F3 near-main over -2.25% and near-main under -8.72%. The inverse UNDER side is not significantly positive after real prices/fees (F3 all-under +0.10%, CI crosses 0).
- **Best F3 rung cells fail multiplicity and the 15-ET-date gate:** `R1_fatigue_x_high_margin_sd` F3 below_main over +5.52% (n=51, 17 games, 9 dates, p_gid=0.0005, q_bh=0.220); `R1_fatigue_x_high_margin_sd` F3 near_main over +29.14% (n=45, 17 games, 9 dates, p_gid=0.0065, q_bh=1.000); `R3_fatigue_away_only` F3 below_main over +3.55% (n=78, 26 games, 13 dates, p_gid=0.0185, q_bh=1.000); `R1_fatigue_x_high_margin_sd` F3 all over +10.11% (n=147, 17 games, 9 dates, p_gid=0.0650, q_bh=1.000). All are small-sample, single-fold diagnostics and not the primary variant.
- **Near-miss lines show no consistent fatigue interaction.** Primary trigger vs non-trigger near-miss shares: F1 22.94% vs 23.26% (diff -0.32pp, p_gid=0.46), F2 19.59% vs 19.57% (diff +0.02pp, p_gid=0.96), F3 20.33% vs 20.32% (diff +0.01pp, p_gid=0.95; diagnostic formal=False). Near-miss ROI subsets are ex-post selection-biased diagnostics (formal=False); the F3 near-miss inverse UNDER is +12.76%, not a tradable edge.
- **Maker adverse-selection sim was run** (`maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`) but shadow_sim has **zero KXNHLTOTAL rows** (only KXNHLPTS, 564 rows / 6 dates): **maker_claim_allowed=False**. No maker ROI/EDGE claim is made.
- **Frozen evaluator + blind recompute:** F3 primary (R7) 2264 side rows / 17 ET dates: hit 50.00%, post-fee ROI -6.27%, Brier model 0.140256 vs ask 0.140106 (skill -0.001072), logloss 0.43454, ECE 0.01097. Blind recompute `REPRO_OK_NO_EDGE` (reproduction_ok=True, split CLEAN). The model is worse than the Kalshi ask on Brier (negative skill), post-fee ROI is strongly negative -> NO EDGE.

## 2. Data and coverage (read-only derived files, all data <= 2026-12-26)
- Historical games: **3932** games, seasons {'2024-25': 1312, '2025-26': 1312, '2023-24': 1308}, dates 2023-10-10..2026-04-16. Closing real-vig anchors `close_tot`/`close_p_over` from prior verified panels; zero `translated_main_fair` columns loaded.
- Real sportsbook alternate-total odds: **22670 game-line rows / 2547 games** in {'2025-26': 12628, '2024-25': 10042} (2023-24 has no alt odds; used for F1 training via close anchors only).
- F3 Dec-2026 KXNHLTOTAL from `quote_time_log` (ET slate_date, real asks, spread<=0.05): **1132 total tickers / 129 games / 17 ET dates (2026-12-03..2026-12-26)**.
- **Global F3 audit <= 2026-12-26:** quote_time_log 3,087,642 rows / 68,254 legs / 1,094 games / 24 ET dates; results.jsonl 35,508 rows / 24 settled dates; full 15+ date/23k+ leg gate = **True**. Files after 2026-12-26 were excluded from analysis.
- Note on feature drift: `pace` and shot-volume medians drift across seasons (NHL 2023-24 vs 2026-27), so the new variants use season-stable workload/schedule/team-save%/PDO/margin-volatility/posted-line features; thresholds are preregistered constants.

### Leakage / validity guards (all checks pass: `all_pass=True`)
- Date cutoff <= 2026-12-26 on every panel: hist max 2026-04-16, F3 max 2026-12-26.
- ET slate-date joins everywhere: F3 `game_start_utc` -> America/New_York equals `sd` with date_mismatch=0, pre-tip snapshot share=1.0. No raw UTC `[:10]` slicing on box-score JSON.
- Causal goalie workload: independently recomputed from `goalie_starter_flags` each starter's strictly prior start shotsAgainst and rest days; stored `gw_prev_sa`/`gw_prev_rest` agree 1.0000 on both sides (n=3840/3827). Prior start only; no same-game or post-game information.
- Feature panels are compact derived parquets; no `master.db`, `pm.db`, `snapshots.db`, WAL/SHM, or other SQLite opened; no credential files read; no live model code edited; no bets or APIs; no git commit/push.
- F3 own-game mapping full (129 games, 17 dates, date_map mismatch 0); alt-odds gids all present in hist games; full F3 coverage gate True; F3 real asks present with ya+na>1 share 1.0.

## 3. Variants tested (pre-registered; all counted in ledger)
| id | definition | F1/F2/F3 test trigger games |
|---|---|---:|
| `V0_baseline_ge35_le2` | ANCHOR (prior 0020 baseline): either starter prev SA>=35 and rest<=2 | 103 | 89 | 6 |
| `N17_rest_le2_sa25` | ANCHOR (prior 0044 primary): either starter rest<=2 AND prev SA>=25 | 452 | 426 | 42 |
| `Q7_fatigue_team_lowsave` | ANCHOR (prior 0068 primary): (tired home starter & home save_pct<0.90) OR (tired away starter & away save_pct<0.90) | 296 | 315 | 31 |
| `R1_fatigue_x_high_margin_sd` | NEW: N17-trigger AND margin_sd>=2.5 (volatile blowout-prone game) | 154 | 133 | 17 |
| `R2_fatigue_home_only` | NEW: home starter N17-trigger AND away starter not N17-trigger (venue asymmetry) | 227 | 207 | 11 |
| `R3_fatigue_away_only` | NEW: away starter N17-trigger AND home starter not N17-trigger (venue asymmetry) | 180 | 181 | 26 |
| `R4_fatigue_both_n17` | NEW: both starters meet N17 trigger (double fatigue) | 45 | 38 | 5 |
| `R5_fatigue_x_opp_b2b` | NEW: N17-trigger AND opposing team on back-to-back (b2b_h/b2b_a) | 71 | 60 | 6 |
| `R6_fatigue_x_opp_3in4` | NEW: N17-trigger AND opposing team three-in-four (three_in_four_h/a>0) | 80 | 84 | 7 |
| `R7_fatigue_x_opp_rest_ge4` | PRIMARY: N17-trigger AND opposing starter rest>=4 (tired goalie vs fresh opposing goalie) | 264 | 255 | 28 |
| `R8_fatigue_x_high_line` | NEW: N17-trigger AND posted main total line>=6.0 (high-total game) | 208 | 236 | 9 |
| `R9_fatigue_x_low_line` | NEW: N17-trigger AND posted main total line<=5.5 (low-total game) | 244 | 190 | 33 |
| `R10_fatigue_x_opp_lowsave` | NEW: (tired home starter & away save_pct<0.88) OR (tired away starter & home save_pct<0.88) (opponent goaltending weak) | 130 | 170 | 24 |
| `R11_fatigue_x_team_pdo_high` | NEW: (tired home starter & home pdo>=1.01) OR (tired away starter & away pdo>=1.01) (tired goalie's team high PDO) | 170 | 149 | 23 |
| `R12_fatigue_x_recent_highsa` | NEW: N17-trigger AND tired starter high_sa_cnt3>=1 (recent 35+ SA start in last 3) | 202 | 160 | 13 |

Walk-forward folds: **F1** train 2023-24 -> test 2024-25; **F2** train 2023-24+2024-25 -> test 2025-26; **F3** train 2023-24..2025-26 -> test Dec-2026 KXNHLTOTAL real asks. Line features: `close_tot` (historical closing total) and `main_line` (F3 Kalshi main line) with preregistered thresholds `>=6.0` (high) and `<=5.5` (low).

## 4. Out-of-sample results (primary R7 and all variants)
### 4a. Calibration (tickers 0.10-0.90; model = market anchor + fitted variant offset)
| fold | n | coef_b | dBrier | dBrier 95% CI (gid) | p_dBrier | dLogLoss | p_dLogLoss | ECE baseline | ECE model | baseline |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
| F1 | 7872 | -0.00299 | -0.000003 | [-0.000012, +0.000006] | 0.718 | -0.000006 | 0.681 | +0.0180 | +0.0179 | B1_market_close |
| F2 | 7872 | +0.06436 | +0.000175 | [-0.000014, +0.000360] | 0.033 | +0.000430 | 0.033 | +0.0162 | +0.0143 | B1_market_close |
| F3 | 785 | +0.08641 | -0.000276 | [-0.001099, +0.000529] | 0.732 | -0.000827 | 0.762 | +0.0207 | +0.0228 | Kalshi_mid |
- Real sportsbook no-vig consensus / Kalshi mid beats or ties the primary model on Brier: F1 consensus 0.15354631 vs B1 0.15368533 vs model 0.15368703; F2 consensus 0.14873064 vs B1 0.14905822 vs model 0.14893512; F3 Kalshi mid 0.18297758 vs model 0.18325325 (dBrier -0.000276, CI crossing 0).
- F3 calibration bins for primary (mean_p vs realized y):
| bin | n | mean_p | y_rate |
|---|---:|---:|---:|
| 0.1 | 113 | 0.159 | 0.168 |
| 0.2 | 147 | 0.249 | 0.238 |
| 0.3 | 34 | 0.338 | 0.235 |
| 0.4 | 84 | 0.454 | 0.464 |
| 0.5 | 116 | 0.551 | 0.595 |
| 0.6 | 50 | 0.632 | 0.640 |
| 0.7 | 62 | 0.772 | 0.726 |
| 0.8 | 176 | 0.853 | 0.864 |
| 0.9 | 3 | 0.903 | 0.667 |

### 4b. Primary real-price ROI (OVER and inverse UNDER)
Historical F1/F2: real sportsbook best decimal odds, half-integer lines; F3: real Kalshi ask + exact ceil 7% taker fee. `near_main` = |line - main_line| <= 1.0. Cluster bootstrap p is one-sided p(ROI<=0) by game. All cells have BH q=1.0.
| fold | universe | side | n | games | dates | hit | ROI | 95% CI (gid) | p (gid) |
|---|---|---|---:|---:|---:|---:|---:|---|---:|
| F1 | all | over | 2001 | 252 | 121 | +51.82% | -2.40% | [-13.91%, +9.18%] | 0.682 |
| F1 | all | under | 2001 | 252 | 121 | +48.18% | -16.24% | [-24.77%, -6.46%] | 1.000 |
| F1 | near_main | over | 756 | 252 | 121 | +51.98% | -1.49% | [-12.37%, +8.97%] | 0.628 |
| F1 | near_main | under | 756 | 252 | 121 | +48.02% | -7.74% | [-18.13%, +3.48%] | 0.911 |
| F2 | all | over | 2476 | 252 | 113 | +44.95% | -0.79% | [-17.61%, +18.80%] | 0.559 |
| F2 | all | under | 2476 | 252 | 113 | +55.05% | -15.53% | [-24.22%, -6.07%] | 0.999 |
| F2 | near_main | over | 756 | 252 | 113 | +54.23% | +0.31% | [-9.75%, +10.62%] | 0.489 |
| F2 | near_main | under | 756 | 252 | 113 | +45.77% | -13.57% | [-24.11%, -3.16%] | 0.992 |
| F3 | all | over | 246 | 28 | 15 | +56.10% | -6.96% | [-21.13%, +7.97%] | 0.813 |
| F3 | all | under | 246 | 28 | 15 | +43.90% | +0.10% | [-20.36%, +19.77%] | 0.501 |
| F3 | near_main | over | 78 | 28 | 15 | +62.82% | -2.25% | [-27.78%, +23.00%] | 0.559 |
| F3 | near_main | under | 78 | 28 | 15 | +37.18% | -8.72% | [-48.01%, +32.14%] | 0.675 |

Line-regime cells above/below main are in the ledger and JSON. Best formal uncorrected ROI cells are all small-sample F3/F1 rungs that fail multiplicity (section 4d).

### 4c. Primary near-miss lines and inverse side (trigger vs non-trigger)
| fold | group | n lines | games | near-miss share | near-miss over hit | near-miss over ROI* | near-miss under ROI* |
|---|---|---:|---:|---:|---:|---:|---:|
| F1 | trigger | 2001 | 252 | +22.94% | +50.76% | +29.44% | +24.99% |
| F1 | non_trigger | 8041 | 1012 | +23.26% | +50.27% | +21.83% | +32.25% |
| F2 | trigger | 2476 | 252 | +19.59% | +49.90% | +63.72% | +33.11% |
| F2 | non_trigger | 10152 | 1031 | +19.57% | +49.92% | +56.44% | +32.30% |
| F3 | trigger | 246 | 28 | +20.33% | +50.00% | -17.11% | +12.76% |
| F3 | non_trigger | 886 | 101 | +20.32% | +50.56% | -6.76% | -1.66% |

*Near-miss ROI is an ex-post outcome-conditioned subset diagnostic (`formal=False`): both OVER and UNDER sides are inflated by selecting lines that finished within 0.5 goals of the total and by cross-book best-price selection; it is NOT tradable or EDGE evidence. Near-miss under hit = 1 - over hit. Near-miss share difference (trigger minus non-trigger): F1 -0.32% (p_gid=0.462); F2 +0.02% (p_gid=0.963); F3 +0.01% (p_gid=0.947).

### 4d. All formal cells with uncorrected p_gid<0.05 (none survive multiplicity)
| variant | family | fold | universe | side | metric | n | games | dates | effect | 95% CI (gid) | p_gid | q_bh_gid |
|---|---|---|---|---|---|---:|---:|---:|---:|---|---:|---:|
| `R1_fatigue_x_high_margin_sd` | ROI | F3 | below_main | over | roi | 51 | 17 | 9 | +0.05525 | [+0.04615, +0.06494] | 0.0005 | 0.2199 |
| `R1_fatigue_x_high_margin_sd` | ROI | F3 | near_main | over | roi | 45 | 17 | 9 | +0.29145 | [+0.06616, +0.49704] | 0.0065 | 1.0000 |
| `V0_baseline_ge35_le2` | ROI | F1 | below_main | over | roi | 230 | 96 | 73 | +0.04579 | [+0.00320, +0.08408] | 0.0185 | 1.0000 |
| `R3_fatigue_away_only` | ROI | F3 | below_main | over | roi | 78 | 26 | 13 | +0.03550 | [+0.00361, +0.05462] | 0.0185 | 1.0000 |
| `R4_fatigue_both_n17` | ROI | F1 | below_main | over | roi | 98 | 44 | 39 | +0.05488 | [+0.00153, +0.09485] | 0.0215 | 1.0000 |
| `R7_fatigue_x_opp_rest_ge4` | CALIB | F2 | tickers_10_90 | yes | dLogLoss | 7872 | 1312 | 167 | +0.00043 | [-0.00003, +0.00088] | 0.0330 | 1.0000 |
| `R7_fatigue_x_opp_rest_ge4` | CALIB | F2 | tickers_10_90 | yes | dBrier | 7872 | 1312 | 167 | +0.00017 | [-0.00001, +0.00036] | 0.0330 | 1.0000 |
| `R1_fatigue_x_high_margin_sd` | CALIB | F3 | tickers_10_90 | yes | dBrier | 785 | 129 | 17 | +0.00006 | [-0.00001, +0.00014] | 0.0395 | 1.0000 |
| `R1_fatigue_x_high_margin_sd` | CALIB | F3 | tickers_10_90 | yes | dLogLoss | 785 | 129 | 17 | +0.00015 | [-0.00002, +0.00035] | 0.0445 | 1.0000 |

Best F3 rung cells: `R1_fatigue_x_high_margin_sd` F3 below_main over +5.52% (n=51, 17 games, 9 dates, p_gid=0.0005, q_bh=0.220); `R1_fatigue_x_high_margin_sd` F3 near_main over +29.14% (n=45, 17 games, 9 dates, p_gid=0.0065, q_bh=1.000); `R3_fatigue_away_only` F3 below_main over +3.55% (n=78, 26 games, 13 dates, p_gid=0.0185, q_bh=1.000); `R1_fatigue_x_high_margin_sd` F3 all over +10.11% (n=147, 17 games, 9 dates, p_gid=0.0650, q_bh=1.000). They fail the 15-date floor and BH multiplicity and are recorded as uncorrected candidate signals, not EDGE.

### 4e. F3 frozen evaluator + blind recompute
- Frozen evaluator (F3 primary R7, 2264 side rows / 17 ET dates): hit 50.00%, ROI pre-fee -2.55%, ROI post-fee -6.27% (cluster 95% CI [-15.93%, +4.74%], p(ROI<=0)=0.8806), Brier model 0.140256 vs ask 0.140106 (skill -0.001072), logloss 0.43454, ECE 0.01097.
- Blind recompute: **REPRO_OK_NO_EDGE**, reproduction_ok=True, split CLEAN, n_recomputed=2264; all 9 numeric claims MATCH exactly. Brier skill vs the Kalshi ask is negative (-0.001072) and post-fee ROI is -6.27%. No economic edge.

## 5. Multiplicity ledger and gates
- Ledger rows: **630** (formal **440**; by family: {'ROI': 360, 'NEAR_MISS': 135, 'CALIB': 90, 'DESC': 45}). Non-formal rows are low-support cells (n<20 or <10 games), ex-post near-miss diagnostics, and low-trigger cells.
- BH q<=0.05 by gid: **0**; by date: **0**; Holm: **0**; family-wise BH: **0**. Min formal q_bh_gid = 0.2199.
- Gates: **EDGE=False**, **DEPLOYABLE_FIX=False**, verdict **NO EDGE**. Strict gate requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 (clustered 95% CI > 0, BH q<=0.05) AND positive net-of-fee F3 real-ask ROI (15+ ET dates, clustered 95% CI > 0, BH q<=0.05). Historical Kalshi mid is absent locally (quote_time_log starts Dec-2026), so F1/F2 Kalshi-mid baseline is unverifiable and EDGE/DEPLOYABLE_FIX cannot be certified -> NO EDGE (fail-closed).

## 6. Maker adverse-selection simulation
- Ran `maker_fill_simulator.py` on `research/freebuff_runs/fbq404_work/shadow_sim.parquet`: 9989 rows total, 564 NHL rows, series {'KXNHLPTS': 564}; zero overlap with the 1132 KXNHLTOTAL tickers -> **maker_claim_allowed=False**.
- Diagnostic only on available KXNHLPTS shadow legs (bid, fill-conditional): n=564.0, games=33.0, dates=6.0, fill_rate=0.172, y_all=0.500, y_fill=0.351, adverse_vs_all=-0.149, roi_fill_ceil=-15.32%. Not a maker claim for alt totals; under 15 dates.

## 7. Why it missed / Next hypothesis
- **Why it missed:** the new axes (margin volatility, venue asymmetry, double fatigue, opponent back-to-back/3-in-4/fresh-rest, posted-line regime, opponent save%, team PDO, recent high-shot cluster) do not shift total goals beyond the pregame line in a stable way. Point estimates flip sign across folds; F2 R7 shows a small positive dBrier (p=0.033 uncorrected) that vanishes under BH and flips negative in F3 (dBrier -0.000276); real-price ROI is negative after vig/fee; F3 trigger samples (5-33 games, 9-15 ET dates) cannot power a 15-date conclusion; near-miss shares are equal across trigger groups; near-miss ROI is selection-biased; inverse UNDER is not significantly positive.
- **Next hypothesis:** (1) require confirmed pre-tip starter identity (not reconstructed prior-start workload) and test fatigue x confirmed back-up surprise in a multi-month forward alt-total panel; (2) test cross-market relative value between KXNHLTOTAL and KXNHLTSPREAD when a fatigued/confirmed backup starter is known; (3) the small below/above-main rung signals (R1/R3, 9-13 dates) need a powered preregistered forward test before any claim; (4) wait for KXNHLTOTAL shadow maker rows to price fill-conditional adverse selection (`maker_claim_allowed` is currently false).

## 8. Limitations
- Historical F1/F2 have no real Kalshi alt-rung asks/mid; only B1_market_close (real-vig closing totals/over) and real sportsbook alternate_totals best decimal odds/fair consensus, so the strict dual-baseline (B1_market_close AND Kalshi mid) cannot be verified and EDGE/DEPLOYABLE_FIX is never certified (fail-closed).
- F3 Dec-2026 KXNHLTOTAL real-ask panel is small: 129 games / 17 ET dates; new-variant triggers span 5-33 games and some rung subsets cover only 9-13 ET dates (underpowered).
- Near-miss ROI rows are an ex-post diagnostic subset (|actual total - line| = 0.5); both over and under ROI are inflated by outcome-dependent line selection and cross-book best-price selection, so those rows are marked formal=False and are NOT tradable or EDGE evidence. Only near-miss shares and hit-rate differences by trigger group are informative.
- 2023-24 goalie workload uses prior reconstruction and F1 training sees a wider high-shot tail (documented in prior studies; features are strictly prior-start verified).
- Hist `close_tot` and F3 `main_line` have different distributions (hist median 6.0-6.5, F3 mostly 5.5); the posted-line variants apply the same preregistered numeric thresholds, which yields fewer F3 high-line triggers.

## 9. Artifacts and reproducibility
All new files are inside `research/freebuff_runs/`:
- Report: `research/freebuff_runs/FBQ-FS-20261229-1534-0092_goalie_fatigue_alt_totals.md`
- Compact results JSON: `research/freebuff_runs/FBQ-FS-20261229-1534-0092_goalie_fatigue_alt_totals.json`
- Ledger CSV: `research/freebuff_runs/FBQ-FS-20261229-1534-0092_goalie_fatigue_alt_totals_ledger.csv`
- Variant summary CSV: `research/freebuff_runs/FBQ-FS-20261229-1534-0092_goalie_fatigue_alt_totals_variant_summary.csv`
- Work dir: `research/freebuff_runs/fbq_fs_20261229_1534_0092_work/`
  - `analysis_goalie_fatigue_alt_totals_v4.py` (Agent37 main analysis)
  - `coverage_audit.py`, `coverage_audit.json`; `leakage_check.py`, `leakage_check.json`
  - `maker_sim_check.py`, `maker_sim.json`
  - `results.json`, `ledger.csv`, `variant_summary.csv`, `preds_sha256.txt`
  - `evals/eval_f3_primary.json`, `evals/blind_claims.json`, `evals/blind_result.json`, `evals/frozen_eval_stdout.json`
  - `build_report.py` (this report builder)
  - `inputs/hist_games.parquet`, `inputs/hist_alt_totals.parquet`, `inputs/f3_panel.parquet`, `inputs/coverage_audit.json`, `inputs/maker_sim.json`
  - `agent37_run.log`; `a37_out/` (Agent37 batch output; raw prediction CSV deleted)
- Commands:
  - Coverage audit: `python3 research/freebuff_runs/fbq_fs_20261229_1534_0092_work/coverage_audit.py`
  - Leakage check: `python3 research/freebuff_runs/fbq_fs_20261229_1534_0092_work/leakage_check.py`
  - Maker check: `python3 research/freebuff_runs/fbq_fs_20261229_1534_0092_work/maker_sim_check.py`
  - Full compute on Agent37: `python3 research/agent37_fleet/agent37_runner.py run-batch --script research/freebuff_runs/fbq_fs_20261229_1534_0092_work/analysis_goalie_fatigue_alt_totals_v4.py --input research/freebuff_runs/fbq_fs_20261229_1534_0092_work/inputs --pip numpy --pip pandas --pip pyarrow --memory 8 --type performance --timeout 1800 --output-dir research/freebuff_runs/fbq_fs_20261229_1534_0092_work/a37_out`
  - Frozen eval (primary): `python3 research/freebuff_runs/frozen_evaluator.py eval --preds <temporary f3 side-level dump> --study-id FBQ-FS-20261229-1534-0092 --variant-id FBQGFAT4_F3_R7_fatigue_x_opp_rest_ge4 --family goalie_fatigue_alt_totals --status discard --liquidity taker --stake dollar --bootstrap 2000 --out research/freebuff_runs/fbq_fs_20261229_1534_0092_work/evals/eval_f3_primary.json`
  - Blind recompute: `python3 research/freebuff_runs/blind_recompute.py --preds <temporary f3 side-level dump> --claimed research/freebuff_runs/fbq_fs_20261229_1534_0092_work/evals/blind_claims.json --json`
  - Raw canonical prediction dump deleted after frozen_evaluator and blind_recompute per disk hygiene (sha256 in `preds_sha256.txt`); no raw prediction parquet/CSV retained.
