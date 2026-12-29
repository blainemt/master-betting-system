# FBQ-FS-20261228-1841-0029 — MLB umpire strike-zone tendencies vs pregame totals

**Verdict: NO EDGE / NOT DEPLOYABLE (research only).**
**Date:** 2026-12-28 (queued PT). **Focus sport:** MLB. **Scope:** prior-only umpire strike-zone tendency features tested out-of-sample against real pregame SBR consensus totals, plus outcome-only 2026 validation, near-miss lines and inverse-side checks. No bets/orders/APIs. No live model edits. No DB access. No git commit/push.

## Strongest counterargument first
A wide-zone ("pitcher's") umpire should raise called strikes and strikeouts and lower walks/runs. On the available local data, that mechanism is at best very small and it does not survive out-of-sample or multiplicity discipline. In the market-covered folds, real-vig SBR consensus probabilities beat every umpire model on Brier/logloss in 2025 (F2); 2024 (F1) model score differences are indistinguishable from zero. The residual-slope point estimates flip sign between F1 and F2 for five of six features, and the 2026 outcome-only fold shows essentially zero slope for the best-behaved feature (`ump_close_cs_rate`: OOS slope -0.009 runs per SD, p=0.95). No feature delivers a positive real-vig ROI signal or inverse ROI; every multiplicity-significant ROI row is a loss. The main structural limitation is that no 2026 MLB total market quotes exist locally (MLB offseason), so a 2026 market F3 test is impossible here.

## Data coverage and guardrails
- **Derived inputs only (read-only parquet):** `fbq529_work/games_2023..2026.parquet` (umpire assignment, ET game dates, teams/venue/scores), `fbq529_work/sc_agg/ug_2023..2026.parquet` (game-level called-strike zone aggregates), `fbq822_work/takes_2023..2026.parquet` (pitch-level taken pitches, d_in, called_strike/ball), `fbq530_work/games_panel.parquet` (multi-book SBR closing total, real-vig `consensus_p_over`, book decimal odds, scores).
- **Coverage:** 9,720 scheduled games across 2023–2026 (9,690 with settled scores); `games_panel` has 6,455 games with real SBR totals: 2023=2,383, 2024=2,382, 2025=1,690 (2025 panel ends 2025-08-16; 2026 MLB totals absent). 216 push rows excluded from over/under win scoring. Takes vs games ET date mismatches = 0 in all 4 seasons. Max data date used = 2026-09-27 (<= 2026-12-26).
- **Real prices only / no synthetic ask:** no `fs_parlay_legs.parquet` rows used (MLB=0), no `translated_main_fair`/fair==ask rows. ROI uses real SBR book decimal over/under odds, **only from books whose total equals `consensus_total`** (mean across matching books; 1997/2299 non-push F1 rows and 1447/1627 F2 rows had matching-book odds).
- **No maker claim:** `fbq404_work/shadow_sim.parquet` has 0 MLB rows (sports present: NBA, NCAAB, NHL); no maker-priced ROI/EDGE claim is made, so no maker-fill simulation claim is presented.
- **Compute:** offloaded to an Agent37 Tier 2 sandbox (4 CPU, 8 GB) using derived parquet inputs only.
- **No SQLite/DB opened; no network/trading calls; no recorder/live-process/live-model edits; no credential files read.**

## Method
- **Causal prior-only umpire features (6):**
  1. `ump_close_cs_rate`: called-strike rate on close takes (`|d_in| <= 2.0 in`, ball/called_strike only, blocked_ball excluded).
  2. `ump_all_cs_rate`: called-strike rate on all takes.
  3. `ump_oz_cs_rate`: outside-zone called-strike rate (`oz_called/oz_pitch`).
  4. `ump_iz_cs_rate`: in-zone called-strike rate (`iz_called/iz_pitch`).
  5. `ump_k_pa`: umpire K/PA.
  6. `ump_bb_pa`: umpire BB/PA.
  Each feature for a game uses only **strictly earlier ET slate dates** (earlier seasons + earlier dates in the same season), empirical-Bayes shrunk to the expanding prior-date league rate with fixed pre-season priors (close=.50, all=.33, oz=.035, iz=.29, K/PA=.225, BB/PA=.085; pseudocounts 150–300). State is updated only **after** all games of a date (no same-date feedback).
- **Causal expected-total baseline** for outcome-only tests: prior-date shrunk team offense/defense ratings (m=40 games), prior-date venue park factor (m=100), and prior league average runs.
- **Walk-forward folds:** F1 test 2024 (train 2023), F2 test 2025 through 2025-08-16 (train 2023–2024), F3 test 2026 outcome-only (train 2023–2025). Train max date < test min date in every fold (verified in JSON).
- **Model/test:** OLS residual (`total_runs - consensus_total` in F1/F2; `total_runs - causal expected total` in F3) on standardized feature; over probability from Normal CDF with train residual sigma and integer-line push conditioning; primary baseline = real-vig SBR `consensus_p_over`. Date-cluster bootstrap (ET `slate_date`, B=1000) for CIs and two-sided p; BH + Holm per family and global.
- **Near-miss / inverse side:** non-push games with `0 < |total_runs - consensus_total| <= 1` are signed near-miss games (+1 just-over, -1 just-under). High vs low train-tercile signed near-miss difference tests whether an umpire tendency shifts games onto the just-over/just-under side of the line. Inverse-side strategy = bet the opposite of the model's lean (`p_model` vs `consensus_p_over`) at real matched-line book odds.

## Leakage and validity checks
- `train_before_test = True` for all 5 fold checks (F1/F2 market + F1/F2/F3 outcome): F1 train max 2023-10-01 < test min 2024-03-20; F2 train max 2024-09-30 < test min 2025-03-18; F3 train max 2025-09-28 < test min 2026-03-25.
- Feature update happens after each date; explicit assertion: first-date rows all have `ump_prior_games == 0`. Test rows with zero prior umpire games (shrunk to league prior): F1=3, F2=5, F3=2.
- Takes ET `game_date` matches `games` ET slate date in all seasons (0 mismatches); joins are on `game_pk`, not UTC string slicing.
- 2023–2026 only data <= 2026-09-27; no post-cutoff rows.

## Results

### 1) Market folds — descriptive
| fold | train n | test n (non-push) | test dates | over rate | market Brier | market LogLoss | market ECE | all-over ROI | all-under ROI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 2024 | 2,383 | 2,382 (2,299) | 185 | 0.4998 | 0.24999 | 0.69313 | 0.0067 | -5.68% | -3.72% |
| F2 2025 | 4,765 | 1,690 (1,627) | 141 | 0.4714 | 0.24966 | 0.69246 | 0.0287 | -10.70% | +1.04% |

### 2) Primary test — OOS residual slope vs SBR consensus total (runs per train-SD)
| feature | F1 slope [95% CI] | F1 p / q_BH | F2 slope [95% CI] | F2 p / q_BH |
|---|---:|---:|---:|---:|
| ump_close_cs_rate | -0.181 [-0.342, -0.015] | 0.030 / 0.252 | +0.044 [-0.182, +0.276] | 0.735 / 0.802 |
| ump_all_cs_rate | -0.141 [-0.320, +0.056] | 0.160 / 0.384 | +0.149 [-0.075, +0.377] | 0.192 / 0.384 |
| ump_oz_cs_rate | -0.116 [-0.343, +0.119] | 0.330 / 0.495 | +0.176 [-0.076, +0.416] | 0.174 / 0.384 |
| ump_iz_cs_rate | -0.135 [-0.364, +0.083] | 0.266 / 0.456 | +0.082 [-0.212, +0.396] | 0.535 / 0.714 |
| ump_k_pa | -0.215 [-0.443, +0.037] | 0.084 / 0.336 | -0.067 [-0.388, +0.254] | 0.729 / 0.802 |
| ump_bb_pa | +0.276 [+0.012, +0.521] | 0.042 / 0.252 | -0.001 [-0.287, +0.309] | 0.989 / 0.989 |

No feature is significant in the `residual_slope_market` family after BH (0/12; min q=0.25). Five of six features flip sign between F1 and F2.

### 3) Proper-score calibration vs real-vig market probability
- **Model worse than market in F2 (BH-significant):** all six features have negative Brier/LogLoss gains vs `consensus_p_over`; e.g. `ump_close_cs_rate` Brier gain -0.00327 (95% CI [-0.00564, -0.00088], p=0.014, q_BH_family=0.048) and LogLoss gain -0.00658 (CI [-0.01136, -0.00176], q=0.048). Five features are family-BH significant harms; `ump_bb_pa` q=0.072.
- **F1 neutral:** Brier/LogLoss gains vs market are ~0 (-0.0005 to +0.0001; all 95% CIs include 0; min q=0.97).
- **Calibration:** market `p_over` ECE 0.0067 (F1) / 0.0287 (F2); model ECE 0.027–0.063 with mean predicted P(over)=0.525–0.534 vs observed 0.500 (F1) and 0.471 (F2) — the Normal residual model systematically overpredicts over probability.
- **Versus a no-feature intercept-only baseline:** mostly tiny/mixed; F1 `ump_bb_pa` Brier gain +0.00023 (p=0.012, q=0.072), F2 `ump_close_cs_rate` -0.00089 (q=0.234), F2 `ump_iz_cs_rate` -0.00041 (q=0.072). No stable positive feature gain survives BH.

### 4) Real-vig ROI arms (mean matched-line book odds)
All 24 signal/inverse arms are negative. Family-BH significant losses: F1 inverse-side ROI for all six features -7.0% to -8.3% (q_BH=0.008, Holm=0.048); F2 signal ROI for `ump_close_cs_rate` -6.6% (CI [-11.2%, -1.4%], q_BH=0.048). The only non-negative baseline is F2 all-under +1.04%, which is not feature-driven (over rate 47.1% in that partial season). No positive ROI arm exists; fading the signal does not help.

### 5) Outcome-only folds against causal team/park expected-total baseline
| feature | F1 2024 slope / RMSE gain | F2 2025 slope / RMSE gain | F3 2026 slope / RMSE gain |
|---|---:|---:|---:|
| ump_close_cs_rate | -0.236 / +0.0027 | -0.212 / +0.0054 | -0.009 / -0.0049 |
| ump_all_cs_rate | -0.225 / +0.0016 | -0.095 / +0.0007 | -0.055 / -0.0014 |
| ump_oz_cs_rate | -0.167 / +0.0007 | -0.100 / +0.0010 | -0.037 / -0.0015 |
| ump_iz_cs_rate | -0.194 / -0.0062 | -0.023 / +0.0011 | -0.069 / -0.0013 |
| ump_k_pa | -0.269 / -0.0023 | -0.253 / +0.0031 | -0.082 / -0.0007 |
| ump_bb_pa | +0.322 / +0.0004 | +0.175 / +0.0020 | -0.058 / -0.0037 |

No `outcome_baseline_slope` test survives BH (0/18). `ump_close_cs_rate` is directionally negative in all three folds (more called strikes → slightly fewer runs), but F3 2026 is effectively zero (p=0.949) and RMSE gain is negative in F3 for every feature. Effect sizes are tiny: 1 SD (0.034 close-call rate) ≈ 0.2 runs in F1/F2 training, near zero in F3.

### 6) Near-miss lines and inverse side
- Overall non-push near-miss (±1 run of line): F1 218 just-over vs 253 just-under (signed balance -1.52% per game; 83 pushes); F2 125 vs 155 (signed balance -1.84%; 63 pushes).
- High-minus-low tercile signed near-miss difference: 0/12 survive BH. F1 `ump_bb_pa` +0.0855 (95% CI [+0.030, +0.146], p=0.006, q_BH=0.072) flips to -0.0388 in F2 (p=0.178). `ump_close_cs_rate` is flat (-0.0023 F1, -0.00003 F2). No persistent shift of games onto the just-over/just-under side.
- Inverse side: the inverse strategy ROI is negative in every arm (F1 -7.0% to -8.3% BH-significant; F2 -3.1% to -5.5%), so fading near-miss or model signals does not produce a positive real-vig edge.

### 7) Multiple-testing ledger
**114 formal tests** in 6 pre-defined families: `residual_slope_market` 12, `score_gain_market` 24, `score_gain_vs_basemodel` 24, `outcome_baseline_slope` 18, `near_miss_zone` 12, `strategy_roi_real_vig` 24. All 114 rows are in `multiple_testing_ledger.csv` with effect, date-cluster CI, p, family BH q, family Holm, global BH.
- Family BH<=0.05: 17 rows — all negative/harm (6 F1 inverse-ROI losses, 10 F2 score-gain-vs-market losses, 1 F2 signal-ROI loss).
- Family Holm<=0.05: 6 rows (all F1 inverse-ROI losses). Global BH<=0.05: 6 rows (same F1 inverse losses).
- No positive test and no market residual-slope test survives multiplicity correction.

## Verdict and gates
- **EDGE = False.** No multi-fold OOS improvement vs real-vig SBR consensus totals; no positive real-vig ROI or inverse ROI; market score worsens in F2; 2026 slope near zero.
- **DEPLOYABLE_FIX = False.** No calibration or predictive gain at BH<=0.05 that is stable across folds; near-miss/inverse-side variants do not persist.
- **F3 market coverage = False.** MLB is in offseason; no 2026 MLB total market quotes exist locally (`games_panel` ends 2025-08-16; `fs_parlay_legs` MLB rows=0; shadow_sim MLB rows=0). Therefore no taker/maker ROI, EDGE or deployable claim can be made for the requested Dec-2026 F3 market panel.
- **Final:** **NO EDGE / NOT DEPLOYABLE** on available real market data; overall market-tradable hypothesis is **INCONCLUSIVE for Dec-2026 F3 only because the required 2026 MLB market panel does not exist**, with clear negative evidence in F1/F2 and F3 outcome-only. No ROI/EDGE/maker claim is made.

## Limitations
- Umpire features are prior-only (shrunk, low counts early); public pregame umpire assignments are used via schedule `hp_ump`.
- SBR panel has 2025 only through 2025-08-16; 2026 has no local SBR/Kalshi ML totals.
- Normal approximation to integer run totals has mean-vs-median skew; it overpredicts over probability (documented ECE). This weakens model calibration but not the feature-slope/ROI conclusion.
- Book odds differ from consensus line on ~20% of books; ROI restricted to books whose total equals the consensus line (coverage reported).
- 3/5/2 test games had zero prior umpire games and use league prior; no catcher/pitcher interaction tested.

## Artifacts
- Report: `research/freebuff_runs/FBQ-FS-20261228-1841-0029_umpire_zone_and_totals.md`
- Script: `research/freebuff_runs/fbq_fs_20261228_1841_0029_umpire_zone_and_totals.py`
- Results JSON: `research/freebuff_runs/fbq_fs_20261228_1841_0029_work/results.json`
- Multiple-testing ledger: `research/freebuff_runs/fbq_fs_20261228_1841_0029_work/multiple_testing_ledger.csv`
- No raw per-game prediction CSV/parquet dumps were written or retained; only compact JSON, CSV ledger, Markdown report and script remain (intermediate input copies and sandbox logs removed).
