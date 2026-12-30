# FBQ-FS-20261229-1353-0077 — MLB umpire strike-zone geometry vs pregame totals

**Verdict: NO EDGE / NOT DEPLOYABLE (research only).**
**Date:** 2026-12-29 (queued PT). **Focus sport:** MLB. **Scope:** new prior-only pitch-level strike-zone geometry features tested out-of-sample against real pregame SBR consensus totals (F1 2024, F2 2025), plus outcome-only 2026 validation (F3), near-miss line checks and inverse-side ROI. No bets/orders/trading APIs. No live model edits. No SQLite/database access. No git commit or push. No new report overwritten (all outputs are new untracked paths).

## Strongest counterargument first
A wider or more generous plate zone should raise called strikes and strikeouts and lower walks/runs. On the available data the mechanism is weak and unstable, and geometry-adjusted features do not beat the real-vig market. In the market folds the real-vig SBR consensus beats every new feature on Brier/logloss in F2 (all four features harm at family-BH q=0.027–0.028); in F1 the score differences are indistinguishable from zero. The F1 market slope for `ump_bum_close_adj` (-0.188, p=0.040) and `ump_missed_strike_rate` (+0.217, p=0.040) flip sign in F2 (+0.054, -0.018), and neither survives BH. In the 2026 outcome-only fold all four slopes are near zero (|slope| <= 0.052) and every feature worsens RMSE versus the causal team/park baseline. No feature produces a positive real-vig ROI or inverse ROI; every multiplicity-significant ROI row is a loss. Structural limit: no 2026 MLB total market quotes exist locally (MLB offseason), so the requested Dec-2026 F3 market test cannot be run.

## Data coverage and guardrails
- **Derived read-only parquet inputs only:** `fbq529_work/games_2023..2026.parquet` (umpire assignment `hp_ump_id`, ET game dates, teams/venue/scores), `fbq529_work/sc_agg/ug_2023..2026.parquet` (game K/PA/BB context), `fbq822_work/takes_2023..2026.parquet` (pitch-level taken pitches: `d_in`, `nearest_edge`, `true_strike`, `description`, ET `game_date`), `fbq530_work/games_panel.parquet` (multi-book SBR closing total, real-vig `consensus_p_over`, matched-line book decimal odds, scores).
- **Coverage:** 9,720 scheduled games across 2023–2026; 9,690 have settled totals for features. `games_panel` has 6,455 games with real SBR totals: 2023=2,383; 2024=2,382; 2025=1,690 (consensus totals end 2025-08-16); 2026 MLB totals absent. 216 push rows excluded from over/under win scoring. Takes ET `game_date` vs games ET slate date mismatches = 0 in all four seasons. Max data date used = 2026-09-27 (<= 2026-12-26).
- **Real prices only / no synthetic ask:** no `translated_main_fair`/fair==ask rows used. ROI uses real SBR book decimal over/under odds only from books whose total equals `consensus_total`; mean-odds and best-odds arms are reported. `fs_parlay_legs.parquet` is not present locally.
- **No maker claim:** `fbq404_work/shadow_sim.parquet` has 0 MLB rows (sports NBA 5,536 / NCAAB 3,889 / NHL 564). No maker-priced ROI/EDGE claim is made; no maker-fill claim is presented.
- **Compute-plane offload:** all feature construction, walk-forward evaluation and bootstrap loops ran on an Agent37 Tier 2 sandbox (4 CPU, 8 GB, performance type) using the staged derived parquet inputs only.
- **No SQLite/DB opened; no network/trading calls; no recorder/live-process/live-model edits; no credential files read.**

## Method: new causal prior-only zone-geometry features (4)
Each feature for a game uses only **strictly earlier ET slate dates** (earlier seasons + earlier dates in the same season); umpire and league state update only **after** all games of a date (no same-date feedback).
1. `ump_bum_close_adj`: difficulty-adjusted close-call called-strike residual. On takes with `|d_in| <= 2.0 in` (ball/called_strike only, blocked_ball excluded), `d_in` is binned in 0.5 in steps over [-2, +2]; a prior-date league calibration gives expected called-strike probability per bin `(bin_cs + 200*0.50)/(bin_n + 200)`; the residual `actual - expected` is summed per umpire and shrunk to 0 with pseudocount 150.
2. `ump_top_vs_bot_bias`: for close takes whose nearest edge is `top` or `bot`, shrunk top-edge residual minus shrunk bottom-edge residual (pseudocount 75 per side).
3. `ump_xpos_vs_xneg_bias`: same directional tilt for `xpos` minus `xneg` edges (pseudocount 75 per side).
4. `ump_missed_strike_rate`: called-ball rate on rulebook true strikes (`true_strike == True`), shrunk toward the prior-date league missed-strike rate (pre-set prior 0.104, pseudocount 150; league pseudocount 500).
Context-only columns (not formally tested) compute raw prior close CS rate, all-take CS rate, and K/PA, BB/PA for correlation checks.

- **Causal expected-total baseline** for outcome-only tests: prior-date shrunk team offense/defense ratings (m=40 games), prior-date venue park factor (m=100), prior league average runs.
- **Walk-forward folds:** F1 test 2024 (train 2023), F2 test 2025 through 2025-08-16 (train 2023–2024), F3 test 2026 outcome-only (train 2023–2025). Train max date < test min date in every fold.
- **Model/test:** OLS residual (`total_runs - consensus_total` in F1/F2; `total_runs - causal expected total` in F3) on the standardized feature; over probability from Normal CDF with train residual sigma and integer-line push conditioning; primary baseline = real-vig SBR `consensus_p_over`. Date-cluster bootstrap (ET `slate_date`, B=1000) for CIs and two-sided p; BH + Holm per family and global.
- **Near-miss / line strata / inverse side:** non-push games with `0 < |total_runs - consensus_total| <= 1` are signed near-miss (+1 just-over, -1 just-under). Tests: high vs low train-tercile signed near-miss difference; near-miss frequency difference; signed near-miss within low-line (`consensus_total <= 8.0`) and high-line (`> 8.0`) strata. Inverse-side strategy = bet the opposite of the model's lean (`p_model` vs `consensus_p_over`) at real matched-line mean book odds and best book odds.

## Leakage and validity checks
- `train_before_test = True` for all 5 fold checks: F1 market train max 2023-10-01 < test min 2024-03-20; F2 train max 2024-09-30 < test min 2025-03-18; F1/F2/F3 outcome same gaps (F3 train max 2025-09-28 < test min 2026-03-25).
- Explicit assertion: first-date rows have `ump_prior_games == 0` (observed max 0.0). Test rows with zero prior umpire games (use prior baseline): F1=3, F2=5, F3=2; median prior umpire games F1=41, F2=67.
- Takes ET `game_date` matches games ET slate date in all seasons (0 mismatches); joins are on `game_pk`, not UTC string slicing.
- All data <= 2026-09-27; no post-cutoff rows. State updates after each date only.

## Results

### 1) Market folds — descriptive
| fold | train n | test n (non-push) | test dates | over rate | market Brier | market LogLoss | market ECE | all-over mean ROI | all-under mean ROI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 2024 | 2,383 | 2,382 (2,299) | 185 | 0.4998 | 0.24999 | 0.69313 | 0.0067 | -5.68% | -3.72% |
| F2 2025 | 4,765 | 1,690 (1,627) | 141 | 0.4714 | 0.24966 | 0.69246 | 0.0287 | -10.70% | +1.04% |

Best-odds buy-all baselines: F1 over -3.88% / under -1.91%; F2 over -8.98% / under +2.98% (the F2 under baseline is not feature-driven; over rate 47.1% in that partial season).

### 2) Calibration
- Market `p_over` ECE: 0.0067 (F1) / 0.0287 (F2).
- Model `p_over` ECE: F1 0.0266–0.0292; F2 0.0557–0.0621. Mean predicted P(over)=0.526–0.533 vs market mean 0.5005/0.5002 and observed 0.4998 (F1) / 0.4714 (F2). The Normal residual model systematically overpredicts over probability; its Brier/logloss is below the market in F2 and mixed near zero in F1.

### 3) Market residual slopes (OOS, runs per train SD)
| feature | F1 slope (p, q_BH) | F2 slope (p, q_BH) |
|---|---|---|
| ump_bum_close_adj | -0.1876 (0.040, 0.160) | +0.0544 (0.633, 0.946) |
| ump_top_vs_bot_bias | +0.0021 (0.967, 0.967) | -0.0576 (0.585, 0.946) |
| ump_xpos_vs_xneg_bias | +0.0271 (0.709, 0.946) | +0.0487 (0.635, 0.946) |
| ump_missed_strike_rate | +0.2171 (0.040, 0.160) | -0.0175 (0.871, 0.967) |

No market residual-slope test survives multiplicity correction (0/8). The two F1 nominal signals flip sign in F2.

### 4) Market score gains vs real-vig consensus and vs no-feature baseline
- **Vs real-vig market:** F1 gains are mixed and tiny (Brier gain +0.00013 to -0.00052; all p >= 0.51). F2 all four features **harm** vs market: Brier gain -0.00235 to -0.00323, LogLoss gain -0.00472 to -0.00649 (family-BH q=0.027–0.028; 8/16 rows significant harm).
- **Vs intercept-only baseline model:** no gain survives BH (0/16). F1 `ump_bum_close_adj` Brier +0.00049 (p=0.322, q=0.506); F2 `ump_bum_close_adj` -0.00085 (p=0.078, q=0.506). Other features near zero.

### 5) Outcome-only folds against causal team/park expected-total baseline
| feature | F1 2024 slope / RMSE gain | F2 2025 slope / RMSE gain | F3 2026 slope / RMSE gain |
|---|---:|---:|---:|
| ump_bum_close_adj | -0.245 / +0.0039 | -0.209 / +0.0049 | -0.022 / -0.0046 |
| ump_top_vs_bot_bias | +0.007 / -0.0043 | -0.097 / +0.0002 | +0.018 / -0.0015 |
| ump_xpos_vs_xneg_bias | +0.021 / -0.0037 | -0.005 / +0.0007 | -0.046 / -0.0015 |
| ump_missed_strike_rate | +0.273 / +0.0018 | +0.210 / +0.0054 | +0.052 / -0.0034 |

No `outcome_baseline_slope` test survives BH (0/12; best q=0.0599 for F1 bum/miss; Holm 0.1199). `ump_bum_close_adj` (negative) and `ump_missed_strike_rate` (positive) have directionally consistent slopes in F1/F2, but F3 2026 is effectively zero (p=0.799 / 0.649) and F3 RMSE gain is negative for all four features.

### 6) Near-miss lines and inverse side
- Overall non-push near-miss (±1 run of line): F1 218 just-over vs 253 just-under (signed balance -1.52% per game; near-any rate 20.49%; 83 pushes); F2 125 vs 155 (signed balance -1.84%; near-any rate 17.21%; 63 pushes).
- Signed near-miss high-minus-low tercile: 0/8 survive BH; all |effect| <= 0.035 and p >= 0.21. Near-miss frequency high-minus-low: 0/8 survive (q >= 0.72). Line-strata signed near-miss: 0/16 survive BH; the only nominal signal is F1 `ump_xpos_vs_xneg_bias` high-line +0.0676 (p=0.026, q=0.416), which is negative in F2 (-0.0083) and does not survive correction. No persistent shift of games onto the just-over/just-under side or into/out of near-miss ranges.
- Signal/inverse ROI at real matched-line mean odds: F1 signal -1.27% to -2.55% (ns); F1 inverse -6.85% to -8.13% (family-BH q=0.008; Holm/global significant losses). F2 signal -3.81% to -6.35% (`ump_bum_close_adj` -6.35% q=0.045; `ump_missed_strike_rate` -5.92% q=0.048, both harm); F2 inverse -3.31% to -5.84% (ns after BH, q >= 0.068). Best-odds arms: F1 signal near zero (best +0.61% CI [-3.9%, +4.8%], p=0.80); F1 inverse -5.12% to -6.40% (2 BH-significant losses: misstrike q=0.032, bum q=0.048); F2 signal -1.92% to -4.53% (ns) and F2 inverse -1.47% to -4.08% (ns). Fading the model does not produce a positive real-vig edge.

### 7) Multiple-testing ledger
**116 formal tests** in 9 pre-defined families: `score_gain_market` 16, `score_gain_vs_basemodel` 16, `strategy_roi_real_vig` 16, `strategy_roi_real_vig_best` 16, `near_miss_zone_strata` 16, `outcome_baseline_slope` 12, `residual_slope_market` 8, `near_miss_zone` 8, `near_miss_rate` 8. All 116 rows are in `multiple_testing_ledger.csv` with effect, date-cluster CI, p, family BH q, family Holm, global BH; no skipped rows.
- Family BH<=0.05: 16 rows — all negative/harm (8 F2 score-gain-vs-market losses, 6 mean-odds ROI losses [4 F1 inverse + 2 F2 signal], 2 best-odds F1 inverse losses).
- Family Holm<=0.05: 5 rows (4 F1 inverse mean-odds ROI losses + 1 F1 inverse best-odds loss). Global BH<=0.05: 5 rows (same). Global Holm: 0 rows (min 0.232).
- No positive test and no market residual-slope or outcome-slope test survives multiplicity correction.
- Prior related studies (FBQ-FS-20261228-0809-0005 and 1841-0029) each counted 114 tests over 6 raw scalar features; combined cumulative formal tests across the three related runs = 344.

## Verdict and gates
- **EDGE = False.** No multi-fold OOS improvement vs real-vig SBR consensus totals; no positive real-vig ROI or inverse ROI (mean or best odds); score worsens in F2; 2026 outcome slope near zero and negative RMSE gain.
- **DEPLOYABLE_FIX = False.** No calibration or predictive gain at BH<=0.05 that is stable across folds; near-miss, line-strata and inverse-side variants do not persist.
- **F3 market coverage = False.** MLB is in offseason; no 2026 MLB total market quotes exist locally (`games_panel` consensus totals end 2025-08-16; `shadow_sim` MLB rows=0; `fs_parlay_legs.parquet` absent). Therefore no taker/maker ROI, EDGE or deployable claim can be made for the requested Dec-2026 F3 market panel.
- **Final:** **NO EDGE / NOT DEPLOYABLE** on available real market data; overall market-tradable hypothesis is **INCONCLUSIVE for Dec-2026 F3 only because the required 2026 MLB market panel does not exist**, with clear negative evidence in F1/F2 and F3 outcome-only. No ROI/EDGE/maker claim is made.

## Limitations
- Umpire features are prior-only and heavily shrunk early; low counts in early dates. Public pregame umpire assignments come from schedule `hp_ump_id`.
- The new difficulty-adjusted close feature is strongly correlated with the raw prior close CS rate (`r=0.981`), so most of its information overlaps the earlier scalar feature; the directional top/bottom and left/right biases are nearly independent (`|r|<=0.14`) but null. `ump_missed_strike_rate` correlates -0.716 with the adjusted close feature.
- SBR panel has 2025 only through 2025-08-16; 2026 has no local SBR/Kalshi MLB totals. 2026 Statcast calls include the ABS challenge era; no pre-challenge ABS calls are available locally.
- Normal approximation to integer run totals has mean-vs-median skew; it overpredicts over probability (documented ECE). This weakens model calibration but not the feature-slope/ROI conclusion.
- Book odds differ from consensus line on ~20% of books; ROI restricted to books whose total equals the consensus line (coverage reported per n).
- 3/5/2 test games had zero prior umpire games and use the prior baseline; no catcher/pitcher interaction tested.

## Artifacts
- Report: `research/freebuff_runs/FBQ-FS-20261229-1353-0077_umpire_zone_and_totals.md`
- Script: `research/freebuff_runs/fbq_fs_20261229_1353_0077_umpire_zone_and_totals.py`
- Results JSON: `research/freebuff_runs/fbq_fs_20261229_1353_0077_work/results.json`
- Multiple-testing ledger: `research/freebuff_runs/fbq_fs_20261229_1353_0077_work/multiple_testing_ledger.csv`
- No raw per-game prediction CSV/parquet dumps were written or retained; only compact JSON, CSV ledger, Markdown report and script remain (staged input copies and sandbox logs removed).
