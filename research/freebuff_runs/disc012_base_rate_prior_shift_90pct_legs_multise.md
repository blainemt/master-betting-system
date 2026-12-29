# DISC-012: Base-rate prior shift for 90%+ sports legs, walk-forward across seasons

**Verdict: INCONCLUSIVE** — The literal pre-registered pass gate passes 3 of 4 season blocks (NBA 2024-25, NBA 2025-26, NCAAB 2026-27) with date- and game-cluster 95% CIs excluding 0 and primary BH q ≤ 0.011, but 2 of the 3 passing blocks use zero-vig `translated_main_fair` NBA rows (calibration proxy only; only 15 real-vig NBA ask≥0.90 rows exist), and the real-ask NCAAB 2026-27 block is a constant moneyline-derived shift whose ECE90 is significantly worse than Platt, isotonic and production cap95. NCAAB 2025-26 fails, and no model survives taker fees or the 5% RFQ haircut. No ROI/EDGE claim is made; `p_shift` is not certified as a production replacement.

## Scope and hard rules

- Research only. No bets, no trading API, no live model/recorder/refresh loop/watchdog/port 8787/running process touched, no credential file read, no git commit/push, no queue edit.
- Read-only derived parquet files only; no SQLite database was opened or modified. Inputs: `research/runpod_gpu/batch08_build/data/freebuff_runs/fs_parlay_legs.parquet` (NBA 2023-26 historical) and `fs_parlay_forward_legs.parquet` (2026-27 forward), plus `research/freebuff_runs/fbq793_work/inputs/f3_audit.parquet` for the multi-date F3 coverage audit.
- All new files are inside `research/freebuff_runs/`: this report, one compact JSON, and the scripts/compact panel in `disc012_work/`. No intermediate raw prediction CSV/parquet dumps were written. Heavy modeling and 5,000-replicate clustered bootstrap ran on Agent37 Tier 2 (`agent37_runner.py run-batch`, 8 GB sandbox, job 62.8 s, succeeded); local Python was limited to lightweight prep and formatting.
- Guardrail 1 (no synthetic-ask ROI claims): no ROI/EDGE claim is made. NBA historical `translated_main_fair` has `ask == fair` on 100% of rows (zero-vig, 203,342 rows) and is used for **calibration shape only**; no ROI is computed for those blocks. Real-vig NBA `consensus_main` has only 15 ask≥0.90 rows over three seasons, so it is reported as coverage only and not used for inference. Forward NCAAB and NBA tests use `price_source == 'kalshi_ask'` real Kalshi asks. NCAAB historical `book_game_contract` has vig (`ask > fair`) and is labelled a book-game proxy, not a Kalshi ask.
- Guardrail 2 (ET slate dates / F3 coverage): dates are ET slate dates. The forward test panel is multi-date (NCAAB 16,080 valid 90%+ legs / 43 dates / 1,681 games; NBA 2,217 / 13 dates / 76 games), not a single-date `real_kalshi_combos.jsonl` slice. The derived F3 audit has 53,206 valid rows across 18 ET dates 2026-12-03 → 2026-12-22 (NBA 23,122; NCAAB 25,843; NHL 4,241) and passes the 15-date/23k-leg gate. Its date range overlaps the Dec portion of the forward panel; Nov 2026 forward rows (2026-11-01 → 2026-11-27) predate the F3 window and are not independently covered by that audit.
- No Nov 28–29 fitting or scoring: 2026-11-28 and 2026-11-29 are explicitly excluded; `bad_dates_present` is empty. Training seasons are 2023-24 through 2025-26 only.
- Guardrail 3 (maker adverse selection): not triggered. No maker-priced ROI/EDGE claim is made, so `maker_fill_simulator.py` was not run.

## 1. Coverage audit

| Panel | Selection / source | Rows | Games | ET dates | Date range | Mean ask | Mean hit | ask−hit |
|---|---|---:|---:|---:|---|---:|---:|---:|
| NBA 2023-24 train | `translated_main_fair` proxy, ask≥0.90 | 66,342 | 423 | 153 | 2023-10-24 → 2024-04-14 | 0.9573 | 0.9367 | +2.05 pp |
| NBA 2024-25 test / 2025-26 train | `translated_main_fair` proxy, ask≥0.90 | 70,046 | 439 | 162 | 2024-10-22 → 2025-04-13 | 0.9568 | 0.9429 | +1.39 pp |
| NBA 2025-26 test | `translated_main_fair` proxy, ask≥0.90 | 66,954 | 435 | 161 | 2025-10-21 → 2026-04-12 | 0.9568 | 0.9429 | +1.39 pp |
| NCAAB 2024-25 train / 2025-26 test | `book_game_contract` book proxy, ask≥0.90 | 1,201 | 1,201 | 127 | 2024-11-04 → 2025-03-23 | 0.9522 | 0.9400 | +1.21 pp |
| NCAAB 2025-26 test / 2026-27 train | `book_game_contract` book proxy, ask≥0.90 | 1,130 | 1,130 | 129 | 2025-11-03 → 2026-03-22 | 0.9529 | 0.9442 | +0.86 pp |
| **NCAAB 2026-27 test** | **`kalshi_ask` real ask, ask≥0.90** | **16,080** | **1,681** | **43** | **2026-11-01 → 2026-12-16** | **0.9511** | **0.9302** | **+2.09 pp** |
| NCAAB 2026-27 Nov subset | real ask, ask≥0.90 | 11,327 | 1,155 | 27 | 2026-11-01 → 2026-11-27 | — | — | — |
| NCAAB 2026-27 Dec subset | real ask, ask≥0.90 | 4,753 | 526 | 16 | 2026-12-01 → 2026-12-16 | 0.9492 | 0.9377 | +1.15 pp |
| NBA 2026-27 Dec sensitivity | `kalshi_ask` real ask, ask≥0.90 | 2,217 | 76 | 13 | 2026-12-01 → 2026-12-16 | 0.9325 | 0.9116 | +2.09 pp |
| NBA real-vig coverage probe | `consensus_main`, ask≥0.90 | 15 | 15 | 15 | 2023-24 (2), 2024-25 (13) | 0.9684 | 1.0000 | −3.16 pp |
| F3 coverage audit (cross-check only) | `f3_audit.parquet`, ask_valid | 53,206 | — | 18 | 2026-12-03 → 2026-12-22 | — | — | — |

NCAAB 2026-27 forward coverage by market/side (ask≥0.90): `game` NO 416 / YES 435 (hit ~0.976–0.979), `spread` NO 6,409 / YES 1,188 (hit 0.941–0.945), `total` NO 3,766 / YES 3,866 (hit 0.912–0.916). NCAAB historical 90%+ rows are almost entirely moneyline YES (1,200 in 2024-25; 1,129 in 2025-26; a single moneyline NO row in each).

## 2. Method

- **Pre-registered walk-forward blocks (4):**
  1. `NBA_2024-25`: train 2023-24; test 2024-25; source `translated_main_fair` (zero-vig calibration proxy; no ROI).
  2. `NBA_2025-26`: train 2023-24 + 2024-25; test 2025-26; same source.
  3. `NCAAB_2025-26`: train 2024-25; test 2025-26; source `book_game_contract` (real-vig book proxy; ROI labelled proxy).
  4. `NCAAB_2026-27`: train 2024-25 + 2025-26; test 2026-27 Nov 1–Dec 16; source `kalshi_ask` (real ask; ROI real-ask).
- **Raw probability:** the 90%+ selection uses `ask >= 0.90` (strictly `< 1.0`), and raw `p = ask`. The NCAAB provided model probability `f_p_model` is a separate sensitivity (`p_model >= 0.90`); NBA historical `f_p_model` is unavailable/NaN.
- **Base rates (training seasons only):** `base_rate` and `mean_p_train` are computed per sport × market × side from training-season 90%+ rows. A cell requires n ≥ 100; otherwise fallback is side-level (n ≥ 100), then sport overall. For NCAAB 2026-27, training contains only moneyline 90%+ rows, so all 16,080 test rows fall back to moneyline-derived side/sport priors (10,591 sport, 5,489 side) and the shift is effectively one constant adjustment across every test row.
- **Prior shift:** `p_shift = clip(p + λ · (base_rate − mean_p_train), 0.01, 0.99)`, with `λ` fitted on training 90%+ rows by log-loss with a bounded [0, 3] search (pre-registered). Brier-optimal `λ` and fixed `λ = 1` (`p_shift_lam1`) are reported as sensitivities.
- **Controls:** Platt (`logit(p) = a + b·logit(ask)`, fitted by log-loss on training 90%+ rows); isotonic (`IsotonicRegression` on the 1-cent ask grid, clipped); production baseline `cap95 = min(p, 0.95)` (with `cap94` sensitivity).
- **Metrics:** ECE in the 90%+ bin = `|mean(pred) − mean(hit)|` on selected rows (primary), plus fixed-bin ECE as a diagnostic; Brier; log-loss; mean predicted probability vs realized hit rate. Fee = `ceil(0.07 · p · (1−p) · 100)/100` per contract; RFQ haircut = 5% payout reduction (`H = 0.95`). ROI is reported on all rows and on positive-edge (`p − ask − fee > 0`) take subsets where they exist.
- **Uncertainty and multiplicity:** 5,000-replicate bootstrap, seed 20261228; date-cluster primary, game-cluster secondary. Two-sided bootstrap p-values, BH q-values and Holm-adjusted p-values. Primary family = 8 tests (4 blocks × ECE90/Brier, `p_shift` vs `raw`); secondary family = 72 contrasts; pooled diagnostics = 20 tests.
- **Pass gate (as pre-registered):** both ΔECE90 and ΔBrier for `p_shift` vs `raw` positive with date-cluster 95% CI lower bound > 0, p₂ ≤ 0.05, primary BH q ≤ 0.05, and n_days ≥ 14, in at least 3 of 4 season blocks. All four blocks have 43–162 test dates, well above 14.

## 3. Base rates and fitted parameters

| Block | n_train | n_test | Test dates | Test games | Date range | λ (log-loss) | λ (Brier) | Train base rate | Train mean p |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| NBA_2024-25 | 66,342 | 70,046 | 162 | 439 | 2024-10-22 → 2025-04-13 | 1.0005 | 1.0000 | 0.9367 | 0.9569 |
| NBA_2025-26 | 136,388 | 66,954 | 161 | 435 | 2025-10-21 → 2026-04-12 | 0.9967 | 1.0017 | 0.9399 | 0.9567 |
| NCAAB_2025-26 | 1,201 | 1,130 | 129 | 1,130 | 2025-11-03 → 2026-03-22 | 0.2903 | 0.9958 | 0.9400 | 0.9522 |
| NCAAB_2026-27 | 2,331 | 16,080 | 43 | 1,681 | 2026-11-01 → 2026-12-16 | 0.5232 | 0.9976 | 0.9421 | 0.9525 |

NBA cell deltas (`base_rate − mean_p_train`) are heterogeneous: e.g. 2024-25 training `pts` NO −5.46 pp, `pts` YES −4.61 pp, `ast` NO −3.12 pp, `reb` NO −1.71 pp, `tpm` NO −0.76 pp, while `ast` YES and `reb` YES are ≈0. This is a real market-class calibration effect, not one global shift. Platt parameters: NBA 2024-25 `a=0.571, b=0.667`; NBA 2025-26 `a=0.560, b=0.690`; NCAAB 2025-26 `a=−0.801, b=1.198`; NCAAB 2026-27 `a=−0.385, b=1.061`. Brier-optimal λ is near 1 in all four blocks; log-loss λ is much smaller in NCAAB because the highest-priced rows are not uniformly overconfident.

## 4. Main results

### 4.1 Pre-registered pass gate (`p_shift` vs `raw`)

Positive Δ = candidate improves. The passing blocks also have game-cluster 95% CIs excluding 0 (see JSON), though the formal gate used date-cluster CI as primary.

| Block | ΔECE90 | Date-cluster 95% CI | BH q | ECE pass | ΔBrier | Date-cluster 95% CI | BH q | Block pass |
|---|---:|---|---:|---|---:|---|---:|---|
| NBA_2024-25 | +0.697 pp | [0.190, 1.209] pp | 0.0107 | Yes | +0.000298 | [0.000145, 0.000452] | 0.0006 | **Yes** |
| NBA_2025-26 | +1.060 pp | [0.594, 1.531] pp | 0.0006 | Yes | +0.000352 | [0.000230, 0.000471] | 0.0006 | **Yes** |
| NCAAB_2025-26 | +0.353 pp | [−0.353, +0.353] pp | 0.3159 | No | +0.000048 | [−0.000044, 0.000146] | 0.3159 | **No** |
| NCAAB_2026-27 | +0.545 pp | [0.545, 0.545] pp | 0.0006 | Yes | +0.000198 | [0.000119, 0.000285] | 0.0006 | **Yes** |

**Pass gate result: 3 / 4 blocks pass (literal `pass: true`).** Holm-adjusted p-values in the 8-test primary family are ≤ 0.024 for every passing test (0.024 for NBA 2024-25 ECE; 0.0032 for the other five); NCAAB 2025-26 Holm p = 0.632. The NCAAB 2026-27 date-cluster CI is effectively degenerate because all test rows receive the same constant shift (`base_rate − mean_p_train ≈ −0.01044`, λ = 0.5232 → −0.545 pp): on every test date the raw gap exceeds the shift, so the paired ECE90 difference is identically +0.545 pp. That makes the CI statistically valid for the fixed constant shift but not evidence of a market-specific prior effect; the game-cluster Brier CI is non-degenerate [0.000135, 0.000263].

### 4.2 Method comparison per block (ECE90 in pp, Brier)

| Block / model | ECE90 (pp) | Fixed-bin ECE (pp) | Brier | Log-loss | Mean p | Hit rate |
|---|---:|---:|---:|---:|---:|---:|
| **NBA_2024-25** raw | 1.357 | 1.357 | 0.053271 | 0.21463 | 0.9565 | 0.9429 |
| p_shift (λ=1.0005) | 0.661 | 0.661 | 0.052973 | 0.21039 | 0.9363 | 0.9429 |
| p_shift λ=1 | 0.660 | 0.660 | 0.052973 | 0.21039 | 0.9363 | 0.9429 |
| Platt | 0.663 | 0.663 | 0.053131 | 0.21204 | 0.9363 | 0.9429 |
| Isotonic | 0.662 | 0.662 | 0.053145 | 0.21222 | 0.9363 | 0.9429 |
| cap95 (production) | 0.245 | 1.027 | 0.053357 | 0.21477 | 0.9404 | 0.9429 |
| **NBA_2025-26** raw | 1.355 | 1.355 | 0.053258 | 0.21489 | 0.9565 | 0.9429 |
| p_shift (λ=0.9967) | 0.294 | 0.314 | 0.052906 | 0.21039 | 0.9400 | 0.9429 |
| p_shift λ=1 | 0.300 | 0.320 | 0.052906 | 0.21040 | 0.9399 | 0.9429 |
| Platt | 0.323 | 0.323 | 0.053079 | 0.21185 | 0.9397 | 0.9429 |
| Isotonic | 0.321 | 0.336 | 0.053090 | 0.21196 | 0.9397 | 0.9429 |
| cap95 (production) | 0.251 | 0.933 | 0.053331 | 0.21482 | 0.9404 | 0.9429 |
| **NCAAB_2025-26** raw | 0.862 | 1.518 | 0.051819 | 0.20663 | 0.9529 | 0.9442 |
| p_shift (λ=0.2903) | 0.510 | 1.045 | 0.051770 | 0.20605 | 0.9493 | 0.9442 |
| p_shift λ=1 | 0.353 | 0.546 | 0.051757 | 0.20616 | 0.9407 | 0.9442 |
| Platt | 0.381 | 1.225 | 0.051902 | 0.20685 | 0.9404 | 0.9442 |
| Isotonic | 0.432 | 1.109 | 0.051632 | 0.20577 | 0.9399 | 0.9442 |
| cap95 (production) | 0.561 | 1.501 | 0.052079 | 0.21043 | 0.9386 | 0.9442 |
| **NCAAB_2026-27** raw | 2.090 | 2.090 | 0.064771 | 0.25586 | 0.9511 | 0.9302 |
| p_shift (λ=0.5232) | 1.545 | 1.545 | 0.064572 | 0.25223 | 0.9457 | 0.9302 |
| p_shift λ=1 | 1.048 | 1.048 | 0.064443 | 0.25027 | 0.9407 | 0.9302 |
| Platt | 1.015 | 1.368 | 0.064561 | 0.25327 | 0.9404 | 0.9302 |
| Isotonic | 0.995 | 1.425 | 0.064605 | 0.25348 | 0.9402 | 0.9302 |
| cap95 (production) | 0.792 | 0.792 | 0.064521 | 0.25016 | 0.9381 | 0.9302 |

Key secondary contrasts (date-cluster CI, secondary-family BH q):

| Block | Metric | Contrast | Δ (positive = first better) | 95% CI | BH q |
|---|---|---|---:|---|---:|
| NBA_2024-25 | ECE90 | p_shift vs cap95 | −0.004155 | [−0.004328, −0.003885] | 0.0028 |
| NBA_2024-25 | Brier | p_shift vs cap95 | +0.000384 | [+0.000265, +0.000508] | 0.0010 |
| NBA_2025-26 | ECE90 | p_shift vs cap95 | −0.000436 | [−0.000583, −0.000256] | 0.045 |
| NBA_2025-26 | Brier | p_shift vs cap95 | +0.000425 | [+0.000326, +0.000523] | 0.0010 |
| NBA_2025-26 | ECE90 | p_shift vs Platt | +0.000289 | [+0.000165, +0.000408] | 0.023 |
| NBA_2025-26 | Brier | p_shift vs Platt | +0.000173 | [+0.000098, +0.000244] | 0.0010 |
| NCAAB_2026-27 | ECE90 | p_shift vs cap95 | −0.007529 | [−0.008581, −0.006519] | 0.0010 |
| NCAAB_2026-27 | Brier | p_shift vs cap95 | −0.000051 | [−0.000281, +0.000150] | 0.859 |
| NCAAB_2026-27 | ECE90 | p_shift vs Platt | −0.005294 | [−0.005798, −0.004715] | <0.001 |
| NCAAB_2026-27 | ECE90 | p_shift vs Isotonic | −0.005496 | [−0.006006, −0.004902] | <0.001 |
| NCAAB_2025-26 | ECE90 | p_shift vs cap95 | +0.000513 | [−0.011711, +0.011880] | 0.984 |
| NCAAB_2025-26 | Brier | p_shift vs cap95 | +0.000308 | [−0.000060, +0.000618] | 0.147 |

**Production baseline comparison:** `cap95` beats raw on ECE90 in both NBA blocks (ECE90 0.245–0.251 pp) and in real-ask NCAAB 2026-27 (0.792 pp; Δ +1.298 pp vs raw, BH q = 0.001), but it **worsens Brier** in both NBA blocks (NBA 2024-25 Δ −0.000086, CI excludes 0; NBA 2025-26 Δ −0.000073, CI just excludes 0; secondary BH q 0.028/0.077) and is statistically tied with raw on NCAAB 2026-27 Brier (Δ +0.000249, CI includes 0). Its low single-bin ECE90 in NBA comes from piling mass at 0.95 (fixed-bin ECE 0.93–1.03 pp), whereas `p_shift` has lower fixed-bin ECE and lower Brier in NBA. On real-ask NCAAB 2026-27, however, `cap95` is better than `p_shift` on both single-bin ECE90 (0.792 vs 1.545 pp; p_shift−cap95 = −0.007529, CI excludes 0) and fixed-bin ECE (0.792 vs 1.545), with Brier tied (Δ −0.000051, CI spans 0). `p_shift` also loses to Platt and isotonic on ECE90 in real-ask NCAAB 2026-27 (by 0.53–0.55 pp, CI excludes 0).

### 4.3 Pooled diagnostics

Pooled rows concatenate test blocks within a sport with block×date clusters; pooled BH/Holm is over 20 tests. These are diagnostic, not the pre-registered 4-block gate.

| Pooled set | n / dates / games | Model | ECE90 (pp) | Brier | ΔECE90 vs raw [CI] | ΔBrier vs raw [CI] |
|---|---|---|---:|---:|---|---|
| NBA 2024-26 OOS | 137,000 / 323 / 874 | raw | 1.356 | 0.053264 | — | — |
| | | p_shift | 0.482 | 0.052940 | +0.874 pp [+0.535, +1.236] | +0.000324 [+0.000226, +0.000427] |
| | | Platt | 0.497 | 0.053106 | +0.859 pp [+0.518, +1.222] | +0.000159 [+0.000094, +0.000228] |
| | | Isotonic | 0.495 | 0.053118 | +0.861 pp [+0.521, +1.223] | +0.000146 [+0.000081, +0.000215] |
| | | cap95 | 0.248 | 0.053344 | +1.108 pp [+0.769, +1.470] | −0.000080 [−0.000130, −0.000028] |
| NCAAB 2025-27 OOS | 17,210 / 172 / 2,811 | raw | 2.010 | 0.063920 | — | — |
| | | p_shift | 1.477 | 0.063732 | +0.533 pp [+0.526, +0.537] | +0.000188 [+0.000114, +0.000272] |
| | | Platt | 0.924 | 0.063729 | +1.086 pp [+1.030, +1.135] | +0.000191 [+0.000030, +0.000344] |
| | | Isotonic | 0.901 | 0.063753 | +1.108 pp [+1.052, +1.158] | +0.000167 [−0.000010, +0.000332] |
| | | cap95 | 0.703 | 0.063704 | +1.307 pp [+1.209, +1.406] | +0.000216 [−0.000033, +0.000509] |

Pooled BH q = 0.0005 for all p_shift, Platt, isotonic and cap95 ECE tests; pooled p_shift Brier q = 0.0005 in both sports. The pooled NCAAB improvement is dominated by the 2026-27 block; it does not remove the NCAAB 2025-26 block failure. Pooled NBA rows are zero-vig proxy rows (no ROI claim).

## 5. Fee-adjusted ROI and RFQ-haircut survival

No ROI is computed for NBA historical `translated_main_fair` rows (guardrail 1). ROI is computed for NCAAB 2025-26 (book proxy, real-vig `book_game_contract`), NCAAB 2026-27 (real Kalshi ask), and NBA Dec 2026 real-ask sensitivity. "Take" means model probability exceeds ask + taker fee.

| Block / source | n | Realized hit | Mean ask | All-row gross edge | All-row post-fee edge | All-row post-fee ROI [95% CI] | RFQ-95 post-fee edge |
|---|---:|---:|---:|---:|---:|---|---:|
| NCAAB_2025-26 `book_game_vig_proxy` | 1,130 | 0.9442 | 0.9529 | −0.86 pp | −1.86 pp | −1.93% [−3.37%, −0.59%] | −6.58 pp |
| NCAAB_2026-27 `real_kalshi_ask` | 16,080 | 0.9302 | 0.9511 | −2.09 pp | −3.09 pp | −3.22% [−4.05%, −2.47%] | −7.74 pp |
| NBA_2026-27 Dec `real_kalshi_ask` (sensitivity) | 2,217 | 0.9116 | 0.9325 | −2.09 pp | −3.10 pp | −3.28% [−4.79%, −1.41%] | −7.65 pp |

In both primary real-ask / proxy blocks, **every predictor takes zero rows** (`n_take = 0` for raw, p_shift, Platt, isotonic, cap95 and cap94): no calibrated probability exceeds ask + 1-cent fee. Mean model edge over all rows is negative for every predictor (NCAAB 2026-27: raw −1.00 pp, p_shift −1.545 pp, Platt −2.075 pp, isotonic −2.095 pp, cap95 −2.298 pp; RFQ-95 edges −5.76 to −6.99 pp). The 5% RFQ haircut makes all edges substantially more negative. The NCAAB model-p sensitivity does take bets (raw provided `f_p_model` 3,576 rows in 2026-27; 624 rows in 2025-26 proxy), but post-fee take ROI is still negative: 2026-27 raw −3.07% [−4.45%, −1.49%], p_shift −4.79% [−7.62%, −1.69%], cap95 −3.34% [−5.01%, −1.52%]; 2025-26 proxy raw −3.86% [−6.67%, −1.22%], p_shift −5.69% [−9.41%, −2.20%]. **No predictor survives taker fees or the RFQ haircut; no EDGE/ROI claim is made.**

## 6. Sensitivities

### 6.1 NCAAB 2026-27 real-ask month split

| Month | n / dates / games | raw ECE90 | p_shift ECE90 | ΔECE90 [95% CI] | raw Brier | p_shift Brier | ΔBrier [95% CI] |
|---|---|---|---:|---:|---|---:|---:|---|
| Nov | 11,327 / 27 / 1,155 | 2.485 pp | 1.939 pp | +0.545 pp [+0.545, +0.545] | 0.067630 | 0.067389 | +0.000241 [+0.000139, +0.000346] |
| Dec | 4,753 / 16 / 526 | 1.150 pp | 0.604 pp | +0.545 pp [+0.545, +0.545] | 0.057955 | 0.057859 | +0.000096 [+0.000038, +0.000157] |

Both months move in the same direction with CIs excluding 0, because the shift is constant; they do not resolve the comparison against Platt/isotonic/cap95, which have lower ECE90 in the pooled block.

### 6.2 NCAAB provided model probability `f_p_model` (selection `p_model >= 0.90`)

| Block | n_train / n_test | Test dates | λ | raw ECE90 / Brier | p_shift ECE90 / Brier | ΔECE90 [CI] | ΔBrier [CI] | p_shift vs controls |
|---|---|---|---|---|---:|---|---|---|
| NCAAB_2025-26_modelp (book proxy) | 889 / 1,029 | 133 | 0.8962 | 4.425 pp / 0.087596 | 2.639 pp / 0.086312 | +1.787 pp [+1.785, +1.789] | +0.001284 [+0.000642, +0.001945] | Platt 2.270 pp / 0.085823; iso 2.205 pp / 0.085675; cap95 3.335 pp / 0.087571 |
| NCAAB_2026-27_modelp (real ask) | 1,918 / 10,484 | 43 | 0.9632 | 2.350 pp / 0.074302 | 0.913 pp / 0.073834 | +1.437 pp [−0.235, +3.189] | +0.000469 [−0.000077, +0.001040] | Platt 1.260 pp / 0.074363; iso 1.310 pp / 0.074653; cap95 1.515 pp / 0.074031 |

For the 2025-26 model-p block both CIs exclude 0, but `p_shift` ECE90 is worse than Platt/isotonic (and Brier slightly worse than Platt/isotonic). For the real-ask 2026-27 model-p block the point improves over raw and is better than Platt/isotonic/cap95 on both ECE90 and Brier, but the date-cluster CI includes 0 (p₂ ≈ 0.090). Model-p ROI is negative post-fee in both blocks (see Section 5).

### 6.3 NBA Dec 2026 real-ask sensitivity (13 dates; below 14-date gate, not pass-eligible)

n = 2,217, 76 games, 2026-12-01 → 2026-12-16; trained on all three NBA historical proxy seasons; λ = 0.9871.

| Model | ECE90 (pp) | Brier | ΔECE90 vs raw [CI] | ΔBrier vs raw [CI] |
|---|---:|---:|---|---|
| raw | 2.095 | 0.081342 | — | — |
| p_shift | 0.635 | 0.081116 | +1.460 pp [−0.795, +1.497] | +0.000226 [−0.000534, +0.000811] |
| Platt | 0.594 | 0.080903 | +1.500 pp [−0.796, +1.521] | +0.000440 [−0.000130, +0.000968] |
| Isotonic | 0.630 | 0.080891 | +1.465 pp [−0.762, +1.481] | +0.000451 [−0.000090, +0.000965] |
| cap95 | 1.661 | 0.080823 | +0.434 pp [+0.265, +0.519] | +0.000519 [+0.000049, +0.001093] |
| p_shift vs cap95 | — | — | +1.027 pp [−1.071, +1.097] | −0.000293 [−0.000825, +0.000130] |

The real-ask NBA Dec panel points in the same direction as the historical proxy (p_shift cuts ECE90 from 2.10 to 0.64 pp, Brier slightly better), but it has only 13 dates and neither ECE nor Brier CI excludes 0. `cap95` is the only predictor whose ECE90 and Brier CIs vs raw exclude 0 on this panel. It does not rescue the historical NBA proxy limitation.

### 6.4 NBA real-vig `consensus_main` coverage probe

Only 15 rows with ask ≥ 0.90 exist across 2023-24 → 2025-26 (2 rows in 2023-24, 13 in 2024-25, 0 in 2025-26), 15 dates, 15 games, mean ask 0.9684, mean hit 1.0000. This is far too small for inference; no model fitting or ROI claim uses it.

## 7. Interpretation and limitations

1. **Literal gate passes, but it is not a real-market certification.** Three of four blocks pass the pre-registered calibration gate. Two of those three (NBA) are `translated_main_fair` rows where ask == fair zero-vig; guardrail 1 forbids ROI/EDGE conclusions from them. The real-vig NBA ask≥0.90 sample has only 15 rows. Thus the NBA pass is calibration-shape evidence only, and the only gate-eligible real-ask pass is NCAAB 2026-27.
2. **Real-ask NCAAB pass beats raw but loses to existing methods and production baseline on ECE90.** In NCAAB 2026-27, p_shift improves ECE90 by 0.545 pp vs raw, but residual ECE90 is 1.545 pp versus Platt 1.015 pp, isotonic 0.995 pp, and cap95 0.792 pp (p_shift worse than each with CI excluding 0). Brier improves vs raw by 0.000198 and is tied with cap95/Platt. This does not support the paper claim that the prior shift removes overconfidence *more than* Platt/isotonic on real-ask NCAAB data.
3. **NCAAB 2026-27 prior is not market-class specific.** NCAAB training history has only moneyline 90%+ rows; all 16,080 test rows (game/spread/total × YES/NO) fall back to moneyline-derived side/sport priors, making the shift one global constant (−0.545 pp) and the ECE CI degenerate. A true sport × stat × side prior for NCAAB spreads/totals requires more historical NCAAB market rows than currently exist.
4. **NCAAB 2025-26 block fails.** Improvement vs raw is small (+0.353 pp ECE, +0.000048 Brier) and CIs include 0; λ fitted by log-loss is only 0.29. The Brier-optimal λ is ~1.0, which improves point estimates more in that block, but still has CIs spanning 0.
5. **Production baseline comparison is mixed and metric-dependent.** cap95 achieves lower single-bin ECE90 than p_shift in 3 of 4 blocks (and significantly lower in NBA 2025-26 and NCAAB 2026-27), because capping at 0.95 pulls the mean down to match the hit rate in the 90%+ bin. However cap95 worsens Brier in both NBA blocks and has worse fixed-bin ECE in NBA; in real-ask NCAAB 2026-27 cap95 is better on both ECE90 and fixed-bin ECE with Brier tied. p_shift is not a clean improvement over current production calibration.
6. **No fee/RFQ survival.** There are zero take signals in the primary blocks; all-row post-fee ROI is −1.93% (book proxy) and −3.22% (real Kalshi ask), and RFQ-95 edges are −6.6 to −7.7 pp. Even model-p sensitivity takes are negative post-fee. No betting edge is present.
7. **Block 4 is partial-season.** NCAAB 2026-27 covers Nov 1–Dec 16 only (43 dates, 16,080 rows), not a settled full season; Nov dates are outside the F3 audit window. Results should not be extrapolated to the full season without a later walk-forward refresh.
8. **No Nov 28–29 leakage; no tuning on test outcomes.** Base rates, λ, Platt and isotonic are fitted on training seasons only; all test metrics are out-of-sample. Pre-registered B was 5,000; p₂ = 0.0004 is the bootstrap resolution floor.

## 8. Reproduction

- Scripts: `research/freebuff_runs/disc012_work/prep_inputs.py` (compact panel + coverage audit), `research/freebuff_runs/disc012_work/agent37_in/disc012_analysis.py` (all models, bootstrap, BH/Holm, sensitivities).
- Compact result JSON: `research/freebuff_runs/disc012_base_rate_prior_shift_90pct_legs_multise.json` (copy of the Agent37 `result.json`, includes per-block metrics, all tests, CIs, ROI, sensitivities, multiplicity, pass gate).
- Agent37 run: batch `ea2f38584abf4acc8e9ebd3ac1812981`, 1 job succeeded (`exit_code 0`, 62.8 s job / 118 s wall), output written to `disc012_work/agent37_out3/000/output/result.json`.
- No raw prediction dumps were written; no shared inputs were deleted or modified. No git commit/push was made. Target report and JSON were verified not git-tracked before creation.
