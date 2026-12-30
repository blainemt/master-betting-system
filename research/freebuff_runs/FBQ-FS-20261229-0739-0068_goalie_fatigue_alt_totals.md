# FBQ-FS-20261229-0739-0068 — Goalie fatigue alt totals V3 (new interaction variants, NHL real alt odds + Dec-2026 Kalshi real asks)

**Verdict: NO EDGE / NOT DEPLOYABLE (research only, fail-closed on strict dual baseline).**
**Generated:** 2026-12-29T17:46:40-05:00  |  **Seed:** 20261229  |  **Bootstrap B:** 2000  |  **Primary new variant:** `Q7_fatigue_team_lowsave`

Scope: hypothesis family `goalie_fatigue_alt_totals` (focus sport ALL -> goalie-specific mechanism is NHL only; no other sport has goalies). Research only: no bets/orders/APIs, no live model edits, no SQLite opened, no git commit/push. All new files are under `research/freebuff_runs/`.

## 1. Bottom line
- **15 new preregistered interaction variants (Q1..Q15) plus 2 prior anchor controls (V0, N17) were tested walk-forward** on real sportsbook alternate-total prices (2024-25, 2025-26) and Dec-2026 KXNHLTOTAL real Kalshi asks. Of **484 formal tests** (714 ledger rows), **0** survive BH q<=0.05 by game or date; Holm = 0; family-wise BH = 0. Nine formal cells have uncorrected p_gid<0.05, all q_bh>=0.121 or 1.0 (section 4d).
- **No new interaction adds OOS calibration skill.** Primary `Q7_fatigue_team_lowsave` coefficient estimates are tiny (F1 0.0098, F2 0.0516, F3 0.0487). dBrier vs B1/Kalshi mid is +1.19e-06 (F1, p=0.46), +8.31e-05 (F2, p=0.17), +1.28e-04 (F3, p=0.30); all CIs cross 0. Real sportsbook no-vig consensus and Kalshi mid tie or beat the model on Brier in F1/F2/F3.
- **ROI is negative or insignificant.** Primary real-price ROI is negative on all over/under cells in F1/F2 and F3 all-over/all-under. F3 primary all-over: n=271 tickers / 31 games / 13 ET dates, ROI -0.81% (CI [-13.73%, +12.33%], p=0.537). F3 near-main over +11.05% (CI [-10.68%, +31.28%], p=0.138, q=1.0); near-main under -29.00%. The inverse UNDER side is not positive after real prices/fees.
- **Near-miss lines show no consistent fatigue interaction.** Primary trigger vs non-trigger near-miss shares: F1 23.33% vs 23.15% (diff +0.17pp, p=0.63), F2 19.33% vs 19.65% (diff -0.33pp, p=0.19), F3 22.14% vs 19.74% (diff +2.40pp, p_gid=0.022, p_date=0.074; diagnostic formal=False, date CI crosses 0). Near-miss ROI subsets are ex-post selection-biased diagnostics (formal=False); the F3 near-miss inverse UNDER is -6.80%, not positive.
- **Two small F3 rung cells have strong uncorrected bootstrap p but fail multiplicity and the 15-ET-date gate:** `Q1_fatigue_x_3in4` F3 below_main over +5.11% (n=42, 14 games, 9 dates, q_bh=0.121); `Q2_fatigue_x_close` F3 above_main under +16.18% (n=54, 18 games, 9 dates, q_bh=0.121). Both are small-sample, single-fold diagnostics, not primary, and <15 dates.
- **Maker adverse-selection sim was run** (`maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`) but shadow_sim has **zero KXNHLTOTAL rows** (only KXNHLPTS, 564 rows / 6 dates): **maker_claim_allowed=False**. No maker ROI/EDGE claim is made.
- **Frozen evaluator + blind recompute:** F3 primary (Q7) 2264 side rows / 17 ET dates: hit 50.00%, post-fee ROI -6.27%, Brier model 0.139984 vs ask 0.140106 (skill +0.000868), logloss 0.43389, ECE 0.01091. Blind recompute `PROMOTE_OK` (reproduction_ok=True, split CLEAN). The mechanical PROMOTE_OK reflects only the tiny Brier edge vs the ask price; vs Kalshi mid dBrier is +1.28e-04 with CI crossing 0 and post-fee ROI is -6.27% -> NO EDGE.

## 2. Data and coverage (read-only derived files, all data <= 2026-12-26)
- Historical games: **3932** games, seasons {'2024-25': 1312, '2025-26': 1312, '2023-24': 1308}, dates 2023-10-10..2026-04-16. Closing real-vig anchors `close_tot`/`close_p_over` from prior verified panels; zero `translated_main_fair` columns loaded.
- Real sportsbook alternate-total odds: **22670 game-line rows / 2547 games** in {'2025-26': 12628, '2024-25': 10042} (2023-24 has no alt odds; used for F1 training via close anchors only).
- F3 Dec-2026 KXNHLTOTAL from `quote_time_log` (ET slate_date, real asks, spread<=0.05): **1132 total tickers / 129 games / 17 ET dates (2026-12-03..2026-12-26)**.
- **Global F3 audit <= 2026-12-26:** quote_time_log 3,087,642 rows / 68,254 legs / 1,094 games / 24 ET dates; results.jsonl 35,508 rows / 24 settled dates; full 15+ date/23k+ leg gate = **True**. Files after 2026-12-26 were excluded from analysis.
- Note on feature drift: `pace` and `shot_match` medians drift across seasons (NHL 2023-24 vs 2026-27), so new variants deliberately use season-stable workload/team-save%/schedule/close-rate features; thresholds are preregistered constants.

### Leakage / validity guards (all checks pass: `all_pass=True`)
- Date cutoff <= 2026-12-26 on every panel: hist max 2026-04-16, F3 max 2026-12-26.
- ET slate-date joins everywhere: F3 `game_start_utc` -> America/New_York equals `sd` with date_mismatch=0, pre-tip snapshot share=1.0. No raw UTC `[:10]` slicing on box-score JSON.
- Causal goalie workload: independently recomputed from `goalie_starter_flags` each starter's strictly prior start shotsAgainst and rest days; stored `gw_prev_sa`/`gw_prev_rest` agree 1.0000 on both sides (n=3840/3827). Prior start only; no same-game or post-game information.
- Feature panels are compact derived parquets; no `master.db`, `pm.db`, `snapshots.db`, WAL/SHM, or other SQLite opened; no credential files read; no live model code edited; no bets or APIs; no git commit/push.
- F3 own-game mapping full (129 games, 17 dates, date_map mismatch 0); alt-odds gids all present in hist games; full F3 coverage gate True; F3 real asks present with ya+na>1 share 1.0.

## 3. Variants tested (pre-registered; all counted in ledger)
`Q12_fatigue_sev_ge4` collapses to the same trigger set as the `V0_baseline_ge35_le2` anchor in these panels (severity>=4 == fatigue flag), so it is effectively a duplicate control; it is still counted in the ledger.
| id | definition | F1/F2/F3 test trigger games |
|---|---|---:|
| `V0_baseline_ge35_le2` | ANCHOR (prior 0020 baseline): either starter prev SA>=35 and rest<=2 | 103 | 89 | 6 |
| `N17_rest_le2_sa25` | ANCHOR (prior 0044 primary): either starter rest<=2 AND prev SA>=25 | 452 | 426 | 42 |
| `Q1_fatigue_x_3in4` | N17-trigger AND three_in_four_any>0 (schedule-density interaction) | 122 | 126 | 14 |
| `Q2_fatigue_x_close` | N17-trigger AND close_rate>=0.45 (close-game interaction) | 133 | 194 | 18 |
| `Q3_fatigue_x_highsd` | N17-trigger AND total_sd>=2.3 (high-variance total interaction) | 120 | 113 | 25 |
| `Q4_fatigue_x_lowsd` | N17-trigger AND total_sd<=1.9 (low-variance total interaction) | 137 | 140 | 4 |
| `Q5_fatigue_opp_offense` | (tired home starter & away ppg_for>=0.80) OR (tired away starter & home ppg_for>=0.80) | 163 | 162 | 18 |
| `Q6_fatigue_own_shotallow` | (tired home starter & home shots_allowed>=29) OR (tired away starter & away shots_allowed>=29) | 213 | 188 | 18 |
| `Q7_fatigue_team_lowsave` | PRIMARY: (tired home starter & home save_pct<0.90) OR (tired away starter & away save_pct<0.90) | 296 | 315 | 31 |
| `Q8_fatigue_team_highsave` | (tired home starter & home save_pct>=0.90) OR (tired away starter & away save_pct>=0.90) | 175 | 120 | 12 |
| `Q9_both_tired_heavy` | both starters rest<=3 AND prev SA>=28 | 71 | 69 | 5 |
| `Q10_fatigue_sa30_lowsv3` | either starter rest<=2 AND prev SA>=30 AND prior3 save%<0.90 | 92 | 95 | 12 |
| `Q11_both_rest_ge5` | ANTI-CONTROL: both starters rest>=5 (well-rested goalies) | 203 | 166 | 26 |
| `Q12_fatigue_sev_ge4` | either starter fatigue severity>=4 | 103 | 89 | 6 |
| `Q13_fatigue_own_high_ppg_against` | (tired home starter & home ppg_against>=0.9) OR (tired away starter & away ppg_against>=0.9) | 114 | 131 | 4 |
| `Q14_fatigue_sa32_lowsv3` | either starter rest<=2 AND prev SA>=32 AND prior3 save%<0.90 | 61 | 68 | 6 |
| `Q15_fatigue_rest_le2_sv3_lt88_sa25` | either starter rest<=2 AND prev SA>=25 AND prior3 save%<0.88 | 89 | 111 | 9 |

Walk-forward folds: **F1** train 2023-24 -> test 2024-25; **F2** train 2023-24+2024-25 -> test 2025-26; **F3** train 2023-24..2025-26 -> test Dec-2026 KXNHLTOTAL real asks.

## 4. Out-of-sample results (primary Q7 and all variants)
### 4a. Calibration (tickers 0.10-0.90; model = market anchor + fitted variant offset)
| fold | n | coef_b | dBrier | dBrier 95% CI (gid) | p_dBrier | dLogLoss | p_dLogLoss | ECE baseline | ECE model | baseline |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
| F1 | 7872 | +0.00977 | +0.000001 | [-0.000030, +0.000034] | 0.462 | +0.000003 | 0.483 | +0.0180 | +0.0183 | B1_market_close |
| F2 | 7872 | +0.05159 | +0.000083 | [-0.000086, +0.000250] | 0.171 | +0.000220 | 0.165 | +0.0162 | +0.0143 | B1_market_close |
| F3 | 785 | +0.04871 | +0.000128 | [-0.000345, +0.000595] | 0.302 | +0.000202 | 0.380 | +0.0207 | +0.0220 | Kalshi_mid |
- Real sportsbook no-vig consensus / Kalshi mid beats or ties the primary model on Brier: F1 consensus 0.153546 vs B1 0.153685 vs model 0.153686; F2 consensus 0.148731 vs B1 0.149058 vs model 0.148994; F3 Kalshi mid 0.182978 vs model vs mid: dBrier +0.000128 (CI crossing 0).
- F3 calibration bins for primary (mean_p vs realized y): 0.1:0.168(n=113), 0.2:0.236(n=148), 0.3:0.242(n=33), 0.4:0.461(n=89), 0.5:0.607(n=112), 0.6:0.647(n=51), 0.7:0.726(n=62), 0.8:0.859(n=177); ECE Kalshi mid 0.0207 vs model 0.0220.

### 4b. Primary real-price ROI (OVER and inverse UNDER)
Historical F1/F2: real sportsbook best decimal odds, half-integer lines; F3: real Kalshi ask + exact ceil 7% taker fee. `near_main` = |line - main_line| <= 1.0. Cluster bootstrap p is one-sided p(ROI<=0) by game. All cells have BH q=1.0.
| fold | universe | side | n | games | dates | hit | ROI | 95% CI (gid) | p (gid) |
|---|---|---|---:|---:|---:|---:|---:|---|---:|
| F1 | all | over | 2255 | 284 | 126 | +50.95% | -5.79% | [-16.16%, +4.55%] | 0.861 |
| F1 | all | under | 2255 | 284 | 126 | +49.05% | -16.17% | [-24.29%, -7.63%] | 1.000 |
| F1 | near_main | over | 852 | 284 | 126 | +50.35% | -4.81% | [-14.85%, +5.23%] | 0.830 |
| F1 | near_main | under | 852 | 284 | 126 | +49.65% | -4.86% | [-14.76%, +5.43%] | 0.815 |
| F2 | all | over | 3037 | 309 | 126 | +43.63% | -6.68% | [-20.94%, +10.69%] | 0.798 |
| F2 | all | under | 3037 | 309 | 126 | +56.37% | -9.74% | [-18.42%, +0.19%] | 0.972 |
| F2 | near_main | over | 924 | 309 | 126 | +50.76% | -5.09% | [-14.12%, +4.54%] | 0.856 |
| F2 | near_main | under | 924 | 309 | 126 | +49.24% | -7.34% | [-16.96%, +2.05%] | 0.937 |
| F3 | all | over | 271 | 31 | 13 | +59.41% | -0.81% | [-13.73%, +12.33%] | 0.537 |
| F3 | all | under | 271 | 31 | 13 | +40.59% | -8.30% | [-25.93%, +9.23%] | 0.830 |
| F3 | near_main | over | 85 | 31 | 13 | +70.59% | +11.05% | [-10.68%, +31.28%] | 0.138 |
| F3 | near_main | under | 85 | 31 | 13 | +29.41% | -29.00% | [-60.12%, +4.80%] | 0.956 |

### 4c. Primary near-miss lines and inverse side (trigger vs non-trigger)
| fold | group | n lines | games | near-miss share | near-miss over hit | near-miss over ROI* | near-miss under ROI* |
|---|---|---:|---:|---:|---:|---:|---:|
| F1 | trigger | 2255 | 284 | +23.33% | +50.95% | +29.48% | +24.90% |
| F1 | non_trigger | 7787 | 980 | +23.15% | +50.19% | +21.53% | +32.55% |
| F2 | trigger | 3037 | 309 | +19.33% | +49.74% | +50.65% | +35.14% |
| F2 | non_trigger | 9591 | 974 | +19.65% | +49.97% | +60.12% | +31.62% |
| F3 | trigger | 271 | 31 | +22.14% | +50.00% | -1.93% | -6.80% |
| F3 | non_trigger | 861 | 98 | +19.74% | +50.59% | -11.50% | +4.37% |

*Near-miss ROI is an ex-post outcome-conditioned subset diagnostic (`formal=False`): both OVER and UNDER sides are inflated by selecting lines that finished within 0.5 goals of the total and by cross-book best-price selection; it is NOT tradable or EDGE evidence. Near-miss under hit = 1 - over hit. Near-miss share difference (trigger minus non-trigger): F1 +0.17% (p_gid=0.633); F2 -0.33% (p_gid=0.190); F3 +2.40% (p_gid=0.022, p_date=0.074; diagnostic only).

### 4d. All formal cells with uncorrected p_gid<0.05 (none survive multiplicity)
| variant | family | fold | universe | side | metric | n | games | dates | effect | 95% CI (gid) | p_gid | q_bh_gid |
|---|---|---|---|---|---|---:|---:|---:|---:|---|---:|---:|
| `V0_baseline_ge35_le2` | ROI | F1 | below_main | over | roi | 230 | 96 | 73 | +0.04579 | [+0.00164, +0.08443] | 0.0220 | 1.0000 |
| `Q12_fatigue_sev_ge4` | ROI | F1 | below_main | over | roi | 230 | 96 | 73 | +0.04579 | [+0.00164, +0.08443] | 0.0220 | 1.0000 |
| `Q14_fatigue_sa32_lowsv3` | ROI | F1 | below_main | over | roi | 140 | 58 | 50 | +0.06044 | [+0.00856, +0.10407] | 0.0135 | 1.0000 |
| `Q13_fatigue_own_high_ppg_against` | CALIB | F2 | tickers_10_90 | yes | dBrier | 7872 | 1312 | 167 | +0.00002 | [+0.00000, +0.00003] | 0.0155 | 1.0000 |
| `Q13_fatigue_own_high_ppg_against` | CALIB | F2 | tickers_10_90 | yes | dLogLoss | 7872 | 1312 | 167 | +0.00004 | [-0.00000, +0.00009] | 0.0310 | 1.0000 |
| `Q1_fatigue_x_3in4` | ROI | F3 | near_main | over | roi | 39 | 14 | 9 | +0.25000 | [-0.03321, +0.49000] | 0.0440 | 1.0000 |
| `Q1_fatigue_x_3in4` | ROI | F3 | below_main | over | roi | 42 | 14 | 9 | +0.05105 | [+0.04193, +0.06142] | 0.0005 | 0.1209 |
| `Q2_fatigue_x_close` | ROI | F3 | above_main | under | roi | 54 | 18 | 9 | +0.16175 | [+0.09526, +0.21814] | 0.0005 | 0.1209 |
| `Q10_fatigue_sa30_lowsv3` | ROI | F3 | near_main | over | roi | 32 | 12 | 9 | +0.30751 | [+0.00305, +0.53279] | 0.0240 | 1.0000 |

Best F3 rung cells (`Q2_fatigue_x_close` above_main under, `Q1_fatigue_x_3in4` below_main over) cover only 9 ET dates and 14-18 games; both fail the 15-date floor and BH (q_bh=0.121), and neither is the primary variant. They are recorded as uncorrected candidate signals, not EDGE.

### 4e. F3 frozen evaluator + blind recompute
- Frozen evaluator (F3 primary Q7, 2264 side rows / 17 ET dates): hit 50.00%, ROI pre-fee -2.55%, ROI post-fee -6.27% (cluster 95% CI [-15.93%, +4.74%], p(ROI<=0)=0.8806), Brier model 0.139984 vs ask 0.140106 (skill +0.000868), logloss 0.43389, ECE 0.01091, label_sanity OK, dates 2026-12-03 00:00:00+00:00..2026-12-26 00:00:00+00:00.
- Blind recompute: **PROMOTE_OK**, reproduction_ok=True, promotion_edge=PASS, split {'status': 'CLEAN', 'checks': ['dates parseable (2026-12-03 .. 2026-12-26)']}, n_recomputed=2264; all 9 numeric claims (n, hit_rate, brier_model, brier_market, brier_skill_vs_market, roi_pre_fee, roi_post_fee, log_loss, ece_10bin) MATCH exactly. The mechanical PROMOTE_OK reflects only the tiny Brier edge vs the ask price; against Kalshi mid the primary F3 dBrier is +1.28e-04 with CI crossing 0 (p=0.30), and post-fee ROI is -6.27%. No economic edge.

## 5. Multiplicity ledger and gates
- Ledger rows: **714** (formal **484**; by family: {'ROI': 408, 'NEAR_MISS': 153, 'CALIB': 102, 'DESC': 51}). Non-formal rows are low-support cells (n<20 or <10 games), ex-post near-miss diagnostics, and low-trigger cells.
- BH q<=0.05 by gid: **0**; by date: **0**; Holm: **0**; family-wise BH: **0**. Min formal q_bh_gid = 0.1209.
- Gates: **EDGE=False**, **DEPLOYABLE_FIX=False**, verdict **NO EDGE**. Strict gate requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 (clustered 95% CI > 0, BH q<=0.05) AND positive net-of-fee F3 real-ask ROI (15+ ET dates, clustered 95% CI > 0, BH q<=0.05). Historical Kalshi mid is absent locally (quote_time_log starts Dec-2026), so F1/F2 Kalshi-mid baseline is unverifiable and EDGE/DEPLOYABLE_FIX cannot be certified -> NO EDGE (fail-closed).

## 6. Maker adverse-selection simulation
- Ran `maker_fill_simulator.py` on `research/freebuff_runs/fbq404_work/shadow_sim.parquet`: 9989 rows total, 564 NHL rows, series {'KXNHLPTS': 564}; zero overlap with the 1132 KXNHLTOTAL tickers -> **maker_claim_allowed=False**.
- Diagnostic only on available KXNHLPTS shadow legs (bid, fill-conditional): n=564.0, games=33.0, dates=6.0, fill_rate=0.172, y_all=0.500, y_fill=0.351, adverse_vs_all=-0.149, roi_fill_ceil=-15.32%. Not a maker claim for alt totals; under 15 dates.

## 7. Why it missed / Next hypothesis
- **Why it missed:** adding schedule-density, close-game, total-variance, opponent-offense, shot-volume, team-save%, both-tired, and severity interactions to the short-rest/prior-shot workload trigger does not shift total goals beyond the pregame line. Point estimates flip sign across seasons; real-price ROI is negative after vig/fee; F3 trigger samples (4-31 games, 9-13 ET dates) cannot power a 15-date/50-bet conclusion; near-miss shares are essentially equal; near-miss ROI is selection-biased; inverse UNDER is not positive.
- **Next hypothesis:** (1) require confirmed pre-tip starter identity (not reconstructed prior-start workload) and test fatigue × confirmed back-up surprise in a multi-month forward alt-total panel; (2) test cross-market relative value between KXNHLTOTAL and KXNHLTSPREAD when a fatigued/confirmed backup starter is known; (3) the small below/above-main rung signals (Q1/Q2, 9 dates) need a powered preregistered forward test before any claim; (4) wait for KXNHLTOTAL shadow maker rows to price fill-conditional adverse selection (`maker_claim_allowed` is currently false).

## 8. Limitations
- Historical F1/F2 have no real Kalshi alt-rung asks/mid; only B1_market_close (real-vig closing totals/over) and real sportsbook alternate_totals best decimal odds/fair consensus, so the strict dual-baseline (B1_market_close AND Kalshi mid) cannot be verified and EDGE/DEPLOYABLE_FIX is never certified (fail-closed).
- F3 Dec-2026 KXNHLTOTAL real-ask panel is small: 129 games / 17 ET dates; new-variant triggers span 4-31 games and some rung subsets cover only 9 ET dates (underpowered).
- Near-miss ROI rows are an ex-post diagnostic subset (|actual total - line| = 0.5); both over and under ROI are inflated by outcome-dependent line selection and cross-book best-price selection, so those rows are marked formal=False and are NOT tradable or EDGE evidence. Only near-miss shares and hit-rate differences by trigger group are informative.
- 2023-24 goalie workload uses prior reconstruction and F1 training sees a wider high-shot tail (documented in prior studies; features are strictly prior-start verified).
- `Q12_fatigue_sev_ge4` duplicates the V0 trigger set in these panels.

## 9. Artifacts and reproducibility
All new files are inside `research/freebuff_runs/`:
- Report: `research/freebuff_runs/FBQ-FS-20261229-0739-0068_goalie_fatigue_alt_totals.md`
- Compact results JSON: `research/freebuff_runs/FBQ-FS-20261229-0739-0068_goalie_fatigue_alt_totals.json`
- Ledger CSV: `research/freebuff_runs/FBQ-FS-20261229-0739-0068_goalie_fatigue_alt_totals_ledger.csv`
- Variant summary CSV: `research/freebuff_runs/FBQ-FS-20261229-0739-0068_goalie_fatigue_alt_totals_variant_summary.csv`
- Work dir: `research/freebuff_runs/fbq_fs_20261229_0739_0068_work/`
  - `analysis_goalie_fatigue_alt_totals_v3.py` (Agent37 main analysis)
  - `coverage_audit.py`, `coverage_audit.json`; `leakage_check.py`, `leakage_check.json`
  - `maker_sim_check.py`, `maker_sim.json`
  - `results.json`, `ledger.csv`, `variant_summary.csv`, `preds_sha256.txt`
  - `evals/eval_f3_primary.json`, `evals/blind_claims.json`, `evals/blind_result.json`, `evals/frozen_eval_stdout.json`
  - `build_report.py` (this report builder)
  - `inputs/hist_games.parquet`, `inputs/hist_alt_totals.parquet`, `inputs/f3_panel.parquet`, `inputs/coverage_audit.json`, `inputs/maker_sim.json`
  - `agent37_run.log`; `a37_out/` (Agent37 batch output; raw prediction CSV deleted)
- Commands:
  - Coverage audit: `python3 research/freebuff_runs/fbq_fs_20261229_0739_0068_work/coverage_audit.py`
  - Leakage check: `python3 research/freebuff_runs/fbq_fs_20261229_0739_0068_work/leakage_check.py`
  - Maker check: `python3 research/freebuff_runs/fbq_fs_20261229_0739_0068_work/maker_sim_check.py`
  - Full compute on Agent37: `python3 research/agent37_fleet/agent37_runner.py run-batch --script research/freebuff_runs/fbq_fs_20261229_0739_0068_work/analysis_goalie_fatigue_alt_totals_v3.py --input research/freebuff_runs/fbq_fs_20261229_0739_0068_work/inputs --pip numpy --pip pandas --pip pyarrow --memory 8 --type performance --timeout 1800 --output-dir research/freebuff_runs/fbq_fs_20261229_0739_0068_work/a37_out`
  - Frozen eval (primary): `python3 research/freebuff_runs/frozen_evaluator.py eval --preds <temporary f3 side-level dump> --study-id FBQ-FS-20261229-0739-0068 --variant-id FBQGFAT3_F3_Q7_fatigue_team_lowsave --family goalie_fatigue_alt_totals --status discard --liquidity taker --stake dollar --bootstrap 2000 --out research/freebuff_runs/fbq_fs_20261229_0739_0068_work/evals/eval_f3_primary.json`
  - Blind recompute: `python3 research/freebuff_runs/blind_recompute.py --preds <temporary f3 side-level dump> --claimed research/freebuff_runs/fbq_fs_20261229_0739_0068_work/evals/blind_claims.json --json`
  - Raw canonical prediction dump deleted after frozen_evaluator and blind_recompute per disk hygiene (sha256 in `preds_sha256.txt`); no raw prediction parquet/CSV retained.
