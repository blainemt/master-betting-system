# DISC-002: Season-held-out leg-count markup curve for multi-leg Kalshi RFQ fills

**Verdict: NO EDGE** — Leg-count-only does not beat the same-game concentration-only model on OOS RMSE with a game-clustered 95% CI excluding zero. The study also fails the multi-season walk-forward availability gate and the distinct-fill-day gate (10 vs 14).

## Scope and hard rules
- Research only. No database was opened; all inputs are existing derived CSV/JSONL files.
- No recorder, live process, model, API, credential, or git action was touched.
- No raw prediction CSV/parquet dumps were written. Only this script, compact JSON, and this Markdown report were added in `research/freebuff_runs/`.
- No acceptance rule was changed.

## Data audit and requirement gaps
| Source | Rows | Date range | Distinct dates |
|---|---:|---|---|
| `fbq005_fills.csv` (real RFQ fills) | 210 | 2026-10-21 to 2026-12-16 | 23 |
| `rfq_fills.csv` (subset with credibility flags) | 165 | 2026-11-25 to 2026-12-16 | 16 |
| `data/real_kalshi_combos.jsonl` | text audit | 2026-10-21 to 2026-12-17 | 16 |

- **Multi-season requirement: NOT MET.** All RFQ fill logs start 2026-10-21. No 2023-24, 2024-25 or 2025-26 multi-leg RFQ combo quotes/fills exist in the available derived logs. The required multi-season walk-forward cannot be run.
- **`n_days >= 14` requirement: NOT MET on distinct fill days.** The test window is Dec 1-16 (16 calendar days) but has fills on only **10 distinct dates**. If the gate counts calendar days in the window, it passes; if it counts distinct evaluation fill days (as in SLQ-001's `n_oos_dates`), it fails.
- **No Nov 28-29 fitting:** honored. Those two dates are excluded from every fit and reported separately.

## Samples
| Cohort | n fills | Distinct dates | Distinct games | Median fill/fair (all-in) | Median fill/fair (pre-fee) |
|---|---:|---:|---:|---:|---:|
| Fit: Nov 2026 excl. Nov 28-29 | 29 | 6 | 16 | 0.353 | 0.377 |
| Test: Dec 1-16 2026 | 128 | 10 | 78 | 0.629 | 0.673 |
| Nov 28-29 holdout (not fitted) | 25 | 2 | n/a | 0.436 | 0.466 |

Target: `log(fill_fair)`, where `fill_fair = fill all-in multiple / product-of-leg-asks multiple` (from `posted_mult`). Lower ratio = larger RFQ markup/haircut. Primary target is all-in (fee included); pre-fee target isolates the RFQ haircut.

## Model definitions
- `const`: training mean only.
- `conc_max_only`: same-game concentration-only model, `log_fill ~ conc_max_game` (legs in most-loaded game; the FBQ-003/005 regressor).
- `legs_linear`: leg-count-only, `log_fill ~ log(n_legs)`.
- `legs_spline`: leg-count-only linear spline in `log(n_legs)` with 2 knots at training tertiles.
- `legs_quadratic`: leg-count-only quadratic in `log(n_legs)`.
- `both_linear` / `both_spline`: leg-count + concentration terms.
- `fbq009_published` / `fbq003_published`: current production baseline formulas from FBQ-009 (all-in) and FBQ-003 (pre-fee), fixed published coefficients. `_refit` versions refit the same terms on Nov data only.

## Out-of-sample results, Dec 1-16 2026 (fit on Nov excl. Nov 28-29)

### All-in target (includes fee)
| Model | n | RMSE log | MAE log | R² log | Bias log | Spearman | RMSE level |
|---|---:|---:|---:|---:|---:|---:|---:|
| `const` | 128 | 1.0942 | 1.0306 | -1.982 | +0.892 | n/a | 0.487 |
| `conc_max_only` | 128 | 0.7613 | 0.6703 | -0.444 | +0.553 | 0.504 | 0.365 |
| `legs_linear` | 128 | 1.4941 | 1.2465 | -4.561 | +0.824 | 0.258 | 4.519 |
| `legs_spline` | 128 | 1.5055 | 1.0836 | -4.646 | +0.918 | 0.258 | 0.425 |
| `legs_quadratic` | 128 | 1.5270 | 1.1826 | -4.808 | +0.856 | 0.227 | 0.475 |
| `both_linear` | 128 | 1.4689 | 1.2293 | -4.375 | +0.570 | 0.339 | 7.008 |
| `both_spline` | 128 | 1.5206 | 1.1604 | -4.760 | +0.741 | 0.309 | 0.475 |
| `fbq009_refit` | 128 | 0.9636 | 0.8234 | -1.313 | +0.615 | 0.594 | 0.419 |
| `fbq009_published` | 128 | 0.4684 | 0.3699 | 0.453 | +0.016 | 0.721 | 0.362 |
| `fbq009_temporal_split` | 128 | 0.5383 | 0.4311 | 0.278 | +0.129 | 0.668 | 0.432 |

### Pre-fee target
| Model | n | RMSE log | MAE log | R² log | Bias log | Spearman | RMSE level |
|---|---:|---:|---:|---:|---:|---:|---:|
| `const` | 128 | 1.0943 | 1.0313 | -2.001 | +0.894 | n/a | 0.519 |
| `conc_max_only` | 128 | 0.7618 | 0.6711 | -0.455 | +0.554 | 0.499 | 0.388 |
| `legs_linear` | 128 | 1.4951 | 1.2471 | -4.603 | +0.826 | 0.247 | 4.722 |
| `legs_spline` | 128 | 1.5052 | 1.0832 | -4.679 | +0.920 | 0.247 | 0.454 |
| `legs_quadratic` | 128 | 1.5263 | 1.1816 | -4.839 | +0.858 | 0.220 | 0.506 |
| `both_linear` | 128 | 1.4693 | 1.2288 | -4.411 | +0.571 | 0.331 | 7.327 |
| `both_spline` | 128 | 1.5195 | 1.1581 | -4.787 | +0.742 | 0.299 | 0.505 |
| `fbq009_refit` | 128 | 0.9668 | 0.8262 | -1.343 | +0.616 | 0.585 | 0.449 |
| `fbq003_refit_prefee` | 128 | 0.9668 | 0.8262 | -1.343 | +0.616 | 0.585 | 0.449 |
| `fbq003_published` | 128 | 0.4874 | 0.3971 | 0.405 | +0.045 | 0.699 | 0.396 |

Note on production baselines: `fbq009_published` was estimated on all 165 fills including Dec 1-16, so its Dec RMSE is optimistic (in-sample to part of the test). `fbq009_refit` (same formula, fitted on Nov only) is the leak-free production-formula comparison. `fbq009_temporal_split` uses FBQ-009's own pre-Dec-9 fit coefficients and is also shown.

## Pass-rule test: leg-containing model vs concentration-only (RMSE log difference)
Negative difference = leg-containing model has lower OOS RMSE than `conc_max_only`. CIs are 95% percentile bootstrap; primary is game-clustered, date-clustered is sensitivity. BH/Holm are over the 8-test family (4 models x 2 targets, game-clustered p).
| Target | Model | RMSE diff vs conc | Game 95% CI | p (game) | Date 95% CI | p (date) | BH q | Holm p |
|---|---|---:|---|---:|---|---:|---:|---:|
| allin | `legs_linear` | +0.7327 | [+0.5770, +0.8989] | 0.001 | [+0.5872, +0.9266] | 0.001 | 0.001 | 0.008 |
| allin | `legs_spline` | +0.7442 | [+0.5281, +0.9582] | 0.001 | [+0.4337, +1.0638] | 0.001 | 0.001 | 0.008 |
| allin | `both_linear` | +0.7076 | [+0.5574, +0.8773] | 0.001 | [+0.5980, +0.8598] | 0.001 | 0.001 | 0.008 |
| allin | `both_spline` | +0.7593 | [+0.5592, +0.9587] | 0.001 | [+0.4516, +0.9966] | 0.001 | 0.001 | 0.008 |
| prefee | `legs_linear` | +0.7333 | [+0.5809, +0.9017] | 0.001 | [+0.5914, +0.9189] | 0.001 | 0.001 | 0.008 |
| prefee | `legs_spline` | +0.7434 | [+0.5147, +0.9587] | 0.001 | [+0.4051, +1.0636] | 0.001 | 0.001 | 0.008 |
| prefee | `both_linear` | +0.7075 | [+0.5558, +0.8717] | 0.001 | [+0.5960, +0.8760] | 0.001 | 0.001 | 0.008 |
| prefee | `both_spline` | +0.7576 | [+0.5517, +0.9650] | 0.001 | [+0.4713, +1.0152] | 0.001 | 0.001 | 0.008 |

Multiplicity: 8 tests: 4 leg-containing models x 2 targets (all-in, pre-fee), vs conc_max_only, game-clustered bootstrap p. Minimum p = 0.001, minimum BH q = 0.001, minimum Holm p = 0.008; 8/8 tests have a game-clustered 95% CI excluding zero.

## Secondary: strict expanding-date walk-forward within Dec 1-16
For each Dec date, models are refit on all credible fills with strictly earlier dates (Nov 28-29 excluded), then scored on that date. Pooled: 128 rows, 10 dates.
| Model | RMSE log | MAE log | R² log | Bias log |
|---|---:|---:|---:|---:|
| `conc_max_only` | 0.5959 | 0.4609 | 0.115 | +0.267 |
| `legs_linear` | 0.8441 | 0.7139 | -0.775 | +0.452 |
| `legs_spline` | 0.9532 | 0.7021 | -1.263 | +0.452 |
| `both_linear` | 0.7754 | 0.6539 | -0.498 | +0.398 |

- `legs_linear` minus `conc_max_only`: RMSE diff +0.2482, game-clustered 95% CI [+0.1412, +0.3594], p=0.001.
- `both_linear` minus `conc_max_only`: RMSE diff +0.1794, game-clustered 95% CI [+0.1200, +0.2559], p=0.001.

## Sensitivity of primary RMSE comparison to fit window and target winsorization
| Fit variant | Fit n | Dates | Winsor | conc_max_only | legs_linear | both_linear | fbq009_refit |
|---|---:|---:|---|---:|---:|---:|---:|
| `nov_full_excl2829` | 29 | 6 | raw | 0.761 | 1.494 | 1.469 | 0.964 |
| `nov_full_excl2829` | 29 | 6 | winsor_5_95 | 0.724 | 1.334 | 1.298 | 0.834 |
| `nov_rfq_only` | 10 | 3 | raw | 3.258 | 2.072 | 3.126 | 1.968 |
| `nov_rfq_only` | 10 | 3 | winsor_5_95 | 2.975 | 1.950 | 2.849 | 1.078 |
| `oct_nov_excl2829` | 50 | 10 | raw | 0.688 | 1.214 | 1.141 | 0.803 |
| `oct_nov_excl2829` | 50 | 10 | winsor_5_95 | 0.636 | 1.050 | 0.976 | 0.675 |
| `nov_excl_extreme_posted` | 21 | 5 | raw | 0.526 | 0.675 | 0.662 | 0.659 |
| `nov_excl_extreme_posted` | 21 | 5 | winsor_5_95 | 0.527 | 0.673 | 0.658 | 0.654 |

Concentration-only beats leg-count-only in every robust fit variant except the tiny `nov_rfq_only` fit (10 fills, 3 dates), where both are poor and the production formula is still better. Winsorizing the extreme Nov 27 targets narrows but does not close the gap.

## Fit-window coefficients (target log fill_fair all-in, game-clustered SE)
- `conc_max_only`: const=-0.3952 (SE 0.4219), conc_max_game=-0.1652 (SE 0.0953); 16 game clusters.
- `legs_linear`: const=+5.3060 (SE 2.8816), log_n_legs=-1.9856 (SE 0.8872); 16 game clusters.
- `both_linear`: const=+5.7946 (SE 2.9617), log_n_legs=-1.8879 (SE 0.8871), conc_max_game=-0.1255 (SE 0.0355); 16 game clusters.
- `fbq009_refit`: const=-0.5987 (SE 1.1214), conc_max_game=-0.1002 (SE 0.0208), log_n_legs=+0.8817 (SE 0.4729), log_posted=-0.6012 (SE 0.1136), post_rule=+0.0000 (SE 0.0000); 16 game clusters.

## Fill/fair ratio and fee/RFQ-haircut survival
- Test median fee ratio (all-in / pre-fee fill/fair): **0.9351**.
- Test fills passing fill/fair thresholds: 0.80 = **30.5%**, 0.85 = **25.8%**, 0.90 = **20.3%** (fit Nov: 0.80 = 27.6%).
- Pre-fee vs all-in RMSE ordering survives fee: **True**.

### Test fill/fair by leg-count bin
| Legs bin | n | Median legs | Median games | Median max in one game | Median posted x | Median fill/fair all-in | Median pre-fee | Pass 0.80 | Pass 0.85 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2-19 | 28 | 14 | 7.5 | 2 | 88.0 | 0.862 | 0.921 | 57.1% | 53.6% |
| 20-29 | 24 | 24 | 16.0 | 3 | 204.2 | 0.580 | 0.620 | 25.0% | 20.8% |
| 30-39 | 34 | 34 | 20.0 | 4 | 73.6 | 0.551 | 0.589 | 14.7% | 8.8% |
| 40-49 | 13 | 43 | 24.0 | 4 | 274.0 | 0.669 | 0.716 | 46.2% | 46.2% |
| 50+ | 29 | 60 | 30.0 | 7 | 687.5 | 0.580 | 0.621 | 20.7% | 13.8% |

## Why the verdict is what it is
- Primary pass rule (leg-count-only beats concentration-only on OOS RMSE with a game-clustered 95% CI excluding zero): **NOT MET** on the available Dec 1-16 test.
- Design gates: multi-season walk-forward **NOT MET** (only one partial 2026 season of RFQ fills exists); `n_days >= 14` on distinct fill days **NOT MET** (10 test fill dates, though the horizon is 16 calendar days).
- The Nov fit sample is small (29 fills, 6 dates, 2 pre-rule legacy dates vs 4 `pre` dates) and the Dec test spans a rule change (pre-rule early Dec vs post-rule Dec 9-16). These make any single-season curve fragile even before the multi-season gate.
- The observed level pattern does not support the simple claim that markup rises monotonically with leg count after controlling for ticket shape: larger tickets have lower fill/fair, but `log_n_legs` and `log_posted` are strongly collinear. FBQ-009's production baseline includes both terms plus concentration and posted multiple, so a leg-count-only curve omits the dominant posted-multiple term.

## Artifact pointers
- Script: `research/freebuff_runs/disc002_leg_count_markup_curve_season_holdout.py`
- Compact JSON: `research/freebuff_runs/disc002_leg_count_markup_curve_season_holdout.json`
- Report: `research/freebuff_runs/disc002_leg_count_markup_curve_season_holdout.md`
- No intermediate prediction dumps were kept (none were written).
