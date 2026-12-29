# REPORT — NCAAB leg gate: model vs market-normal calibration (scout-2026-12-02-161)

- **Date:** 2026-12-23 PT
- **Prereg commit (before Dec 2–22 feature build / outcomes):** `de4c01bd1` (`PREREG.md`)
- **Paper only:** Read-only on `data/cbb/` and `research/cbb/`. Zero edits to live model/config/gates/placers. Zero live DB access. Zero Kalshi calls. Zero bets. No push.
- **Seals respected:** `2026-12-04_ncaab_wf/forecasts_frozen.jsonl` and `2026-12-08_ncaab_forward/daily_forward_forecasts.jsonl` (`ncaab|game_winner|elo_margin_rest`) were **NOT** read.

## Verdict

**`PASS_GATE` on both the full 2026-27 holdout and the clean unseen post-Dec-2 slice.**

| Cohort | Rule C hit − Rule A hit | Date-cluster 95% CI | C volume (% of A) | Kill bar | Verdict |
|---|---:|---:|---:|---|---|
| **Full 2026-27** (n=1,377, 37 days, Nov 16–Dec 22) | **+4.58 pp** | **[+3.09, +5.96] pp** | **81.8%** (508/621) | ≥ +2.0 pp & ≥ 20% | **PASS_GATE** |
| **Clean post-Dec-2** (n=807, 20 days, Dec 3–Dec 22) | **+4.61 pp** | **[+2.66, +6.25] pp** | **83.2%** (331/398) | ≥ +2.0 pp & ≥ 20% | **PASS_GATE** |

Note: **No betting edge is proved here.** This study evaluates favorite hit-rate calibration against **retrospective DraftKings closes** (`closing_lines.parquet`), not executable early-entry Kalshi asks + fees. What it proves cleanly out-of-sample is that dropping the ~17–18% of model `P >= 0.80` legs where `Phi(close_margin / 11.130) < 0.80` removes **catastrophic model overconfidence**: those dropped `A_only` legs hit **68.1%** vs **85.3%** predicted on full 2026-27 (**-17.1 pp**; **65.7%** vs **85.6%**, **-19.9 pp**, post-Dec-2).

## 1. Repro & Parity Verification

- **Scout diag repro (`oos_predictions.parquet`, 2025+2026, n=9,778 regular):** `close_resid_sd=11.1394`, `model_resid_sd=11.7415`, `b_model=-0.0208 (se 0.0317)`, `b_close=1.0265 (se 0.0369)`, `ll_model=0.55693`, `ll_close=0.53518` — matches Scout's Dec 2 exploratory note exactly.
- **Read-only 2026-27 feature extension parity (`features.parquet` through 2026-12-01, n=1,715):** `max |raw_margin diff| = 1.26e-10`, `max |min_games diff| = 0`.
- **Training fits (2024–2026 regular only, n=14,417: 2024=4,639, 2025=4,908, 2026=4,870):**
  - `production_calibration.json` (already 2024–2026 only, n=18,835): `intercept=-0.187282`, `slope=1.490584`, `sd_model_regular=11.834341`.
  - `sd_close_2024_2026 = 11.130222` (1 parameter, held flat across `|close_margin|`; binned SDs on 2024–2026: 10.91 / 11.16 / 11.32 / 10.70 / 11.27 / 11.07 / 12.21 for (0,3] / (3,6] / (6,9] / (9,12] / (12,15] / (15,20] / (20,60]).
  - `sd_blend_2024_2026 = 11.141520` (fixed `w=0.15`, 0 tuning).
- **Definitions tried:** 4 fixed rules (A, B, C, D); 0 hyperparameters tuned.
- **Sample accounting (2026-27 through Dec 22):** 2,747 final games total → 1,389 regular (`min_games >= 5`) → **1,377** with closing spread (100% `DraftKings`).

## 2. Full 2026-27 Holdout (`n=1,377`, 37 days, 2026-11-16..2026-12-22)

- **OLS `margin ~ 1 + mean_margin + close_margin`:** `b_model = +0.0264` (date-cluster SE `0.0695`), `b_close = 1.0086` (cl SE `0.0729`), `resid_sd = 11.6647`.
- **Overall scores:** LL model `0.49744`, close `0.46437`, blend `0.46543`; Brier model `0.16784`, close `0.15861`, blend `0.15875`.

| Rule | n (legs/day) | % of A | Hit rate [Wilson 95%] | Mean pred | Obs − Pred | Miss/20 (exp / obs) |
|---|---:|---:|---:|---:|---:|---:|
| **A** (model ≥ 0.80) | 621 (16.78) | 100.0% | 88.73% [86.00, 90.98] | 92.23% | **-3.50 pp** | 1.56 / 2.25 |
| **B** (close-norm ≥ 0.80) | 574 (15.51) | 92.4% | 92.68% [90.26, 94.54] | 92.42% | +0.26 pp | 1.52 / 1.46 |
| **C** (both ≥ 0.80, vs close p) | 508 (13.73) | **81.8%** | **93.31% [90.79, 95.17]** | 93.41% | -0.11 pp | 1.32 / 1.34 |
| **C** (vs model p) | 508 (13.73) | 81.8% | 93.31% [90.79, 95.17] | 93.78% | -0.47 pp | 1.24 / 1.34 |
| **D** (0.15 blend ≥ 0.80) | 560 (15.14) | 90.2% | 92.50% [90.02, 94.40] | 92.89% | -0.39 pp | 1.42 / 1.50 |
| *A_only (dropped by C)* | 113 (3.05) | — | **68.14% [59.08, 76.01]** | 85.25% | **-17.11 pp** | 2.95 / 6.37 |
| *B_only (missed by A)* | 66 (1.78) | — | 87.88% [77.86, 93.73] | 84.78% | +3.10 pp | 3.05 / 2.42 |

Paired date-cluster bootstrap (B=4,000, seed 20261223): `C − A = +4.58 pp` `[+3.09, +5.96]` (`p_ge_0.02=0.999`), `B − A = +3.96 pp` `[+2.12, +5.67]`, `D − A = +3.77 pp` `[+2.02, +5.38]`.

Bin reliability (n, pred, obs, gap):
- **A:** [0.80,0.85) (120, .825, .725, **-.100**) | [0.85,0.90) (113, .875, .850, -.025) | [0.90,0.95) (120, .927, .908, -.018) | [0.95,1.00] (268, .984, .966, -.018)
- **B:** [0.80,0.85) (141, .825, .809, -.016) | [0.85,0.90) (69, .879, .841, -.038) | [0.90,0.95) (85, .923, .953, +.030) | [0.95,1.00] (279, .986, **1.000**, +.014)
- **C (vs close):** [0.80,0.85) (97, .827, .794, -.033) | [0.85,0.90) (59, .879, .831, -.049) | [0.90,0.95) (75, .923, .947, +.023) | [0.95,1.00] (277, .987, **1.000**, +.014)
- **D:** [0.80,0.85) (104, .825, .760, -.066) | [0.85,0.90) (92, .878, .891, +.013) | [0.90,0.95) (87, .924, .920, -.004) | [0.95,1.00] (277, .986, **1.000**, +.014)

`no_ties=True` sensitivity: `n_A=632` (hit 88.77%), `n_C=510` (hit 93.33%), lift **+4.56 pp**.

## 3. Clean Unseen Post-Dec-2 Slice (`n=807`, 20 days, 2026-12-03..2026-12-22)

- **OLS:** `b_model = -0.0500` (cl SE `0.0677`), `b_close = 1.1009` (cl SE `0.0644`), `resid_sd = 11.5346`.
- **Overall scores:** LL model `0.47421`, close `0.43729`, blend `0.43898`; Brier model `0.15868`, close `0.14782`, blend `0.14828`.

| Rule | n (legs/day) | % of A | Hit rate [Wilson 95%] | Mean pred | Obs − Pred | Miss/20 (exp / obs) |
|---|---:|---:|---:|---:|---:|---:|
| **A** (model ≥ 0.80) | 398 (19.90) | 100.0% | 88.44% [84.93, 91.22] | 92.67% | **-4.22 pp** | 1.47 / 2.31 |
| **B** (close-norm ≥ 0.80) | 369 (18.45) | 92.7% | 93.22% [90.19, 95.37] | 92.72% | +0.51 pp | 1.46 / 1.36 |
| **C** (both ≥ 0.80, vs close p) | 331 (16.55) | **83.2%** | **93.05% [89.79, 95.33]** | 93.56% | -0.50 pp | 1.29 / 1.39 |
| **D** (0.15 blend ≥ 0.80) | 361 (18.05) | 90.7% | 92.80% [89.66, 95.04] | 93.18% | -0.38 pp | 1.36 / 1.44 |
| *A_only (dropped by C)* | 67 (3.35) | — | **65.67% [53.73, 75.91]** | 85.57% | **-19.90 pp** | 2.89 / 6.87 |
| *B_only (missed by A)* | 38 (1.90) | — | 94.74% [82.71, 98.54] | 85.42% | +9.31 pp | 2.92 / 1.05 |

Paired date-cluster bootstrap: `C − A = +4.61 pp` `[+2.66, +6.25]` (`p_ge_0.02=0.9948`), `B − A = +4.78 pp` `[+2.77, +6.51]`, `D − A = +4.36 pp` `[+2.41, +6.11]`.

`early_to_dec1` (`n=507`, 16 days): A 89.12% (n=193), B 92.13% (n=178), C 94.12% (n=153, 79.3% of A), D 91.91% (n=173), `A_only` 70.00% (n=40).
`in_sample_2024_2026` (reference only, `n=14,417`): A 86.09% (n=5,469), B 90.43% (n=4,202), C 90.94% (n=3,851, 70.4% of A), D 90.17% (n=4,231), `A_only` 74.54% (n=1,618).

## 4. Limitations & Practical Next Step

1. **No opening-line phase available:** `data/cbb/closing_all_books.parquet` (71,877 rows) has `phase == 'explicit_close'` on every row; for 2027 it holds only `DraftKings` (2,225) and `DraftKings - Live Odds` (645, excluded). Earliest non-live `DraftKings` `fetched_at` equals `closing_lines.parquet` on all 2027 games (0 differences). Therefore this does **not** test early-entry spreads yet.
2. **Model adds ~0 beyond close:** `b_model` is indistinguishable from 0 in 2025–26, full 2026-27, and clean post-Dec-2; Rule B alone matches or slightly beats Rule C on post-Dec-2 (93.22% vs 93.05% at higher volume). Using the market-normal probability directly dominates the un-gated box-score model on calibration.
3. **NBA/NHL repeat:** `NOT_AVAILABLE` (`research/gamelines_rebuild_2026_11_04/` contains only `finals/`).
4. **Next practical test (paper-only):** Test Rule B/C using **timestamped pre-tip Kalshi/early-book quotes** (e.g., `data/cbb/cbb_game_lines.sqlite3` early snapshots vs Kalshi pre-tip asks + exact fee `0.07*a*(1-a)`) to check whether any executable post-fee edge exists, and verify whether replacing raw `model_p >= 0.80` with market-normal agreement protects NCAAB floor-test legs without killing volume.
