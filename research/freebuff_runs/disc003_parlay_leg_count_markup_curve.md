# DISC-003: Leg-count markup curve for Kalshi parlay prices vs product of leg asks

**Verdict: INCONCLUSIVE** — Pre-registered fit on 2024-25 + 2025-26 captured parlay quotes cannot be estimated: 0 pre-2026 multi-leg parlay quote rows exist in any read-only source (only single-leg ask panels exist). Dec 1-16 2026 test also has 10 distinct fill dates vs the 14-day gate. Informational 2026-only fallback: spline beats flat CI>0=False, linear CI>0=False, production CI>0=False.

## Scope and hard rules
- Research only. No bets, no trading APIs, no live process, no credential, no git commit/push.
- Databases were opened only with `file:<path>?mode=ro`. No DB writes, inserts, updates or vacuum.
- No raw prediction CSV/parquet dumps were written. Only this script, compact JSON and this report were added.

## Data audit
### Leg-level ask panel (`fs_parlay_legs.parquet`, read-only)
| Season | Rows | Distinct dates | Date min | Date max |
|---|---:|---:|---|---|
| 2023-24 | 282345 | 192 | 2023-09-07 | 2024-04-18 |
| 2024-25 | 338106 | 200 | 2024-09-05 | 2025-04-17 |
| 2025-26 | 329520 | 198 | 2025-09-04 | 2026-04-16 |

Price-source split (CoS-064 guardrail: `translated_main_fair` has ask == fair and is not a real-vig ask):
| Season | Price source | Rows | Mean ask |
|---|---|---:|---:|
| 2023-24 | translated_main_fair | 199617 | 0.8135 |
| 2023-24 | consensus_main | 49424 | 0.5345 |
| 2023-24 | book_contract | 33304 | 0.5335 |
| 2024-25 | translated_main_fair | 219532 | 0.8099 |
| 2024-25 | consensus_main | 50512 | 0.5342 |
| 2024-25 | book_game_contract | 34342 | 0.5258 |
| 2024-25 | book_contract | 33720 | 0.5333 |
| 2025-26 | translated_main_fair | 212272 | 0.8084 |
| 2025-26 | consensus_main | 47950 | 0.5341 |
| 2025-26 | book_contract | 35354 | 0.5332 |
| 2025-26 | book_game_contract | 33944 | 0.5254 |

### Parlay quote / fill panel
| Source | Rows | Date min | Date max | Dates |
|---|---:|---|---|---:|
| `fbq005_fills.csv` | 210 | 2026-10-21 | 2026-12-16 | 23 |
| `rfq_fills.csv` | 165 (credible 164) | 2026-11-25 | 2026-12-16 | 16 |
| `data/real_kalshi_combos.jsonl` | 1779 | 2026-09-26 | 2026-12-23 | 63 |

SQLite URI read-only capture ranges:
- `master.db.quotes`: [17432728, '2026-10-21T03:24:29.350648+00:00', '2026-12-24T19:03:42.957061+00:00']
- `master.db.ticket_log`: [274, '2026-10-21T06:11:42.725553+00:00', '2026-11-28T19:04:18.082585+00:00']
- `master.db.parlay_legs`: [0]
- `snapshots.db.kalshi_offer_capture`: [1946, '2026-12-23T08:01:23.279895+00:00', '2026-12-24T19:15:31.138921+00:00']
- `snapshots.db.line_snapshot`: [200759, '2026-12-23T04:21:05.380703+00:00', '2026-12-24T19:16:20.798910+00:00']
- `odds_hist.db.prop_lines`: [689912, '2023-09-08T00:10:41Z', '2026-10-21T01:00:36Z']

### Critical data gap
- Pre-2026 multi-leg parlay quote rows available: **0**.
- 2024-25 and 2025-26 have single-leg ask panels, but no captured multi-leg parlay/combo quote prices.
- A markup ratio `parlay price / product(leg asks)` cannot be formed for pre-2026 dates. The pre-registered multi-season fit is not estimable.
- The requested fit on 2024-25 + 2025-26 only was therefore **NOT DONE** and **NOT POSSIBLE** with available read-only files.

## Informational 2026-only fallback (clearly not the pre-registered fit)
- Fit: credible RFQ fills 2026-10-21..2026-11-30 excluding Nov 28-29: n=50, dates=10, games=34.
- Test: Dec 1-16 2026: n=128, distinct dates=10 (calendar days=16), games=78.
- Nov 28-29 excluded holdout: n=25.
- Spline knots in log(n_legs) from fit tertiles: 3.0445, 3.4012.
- Monotone spline is constrained decreasing in log(n_legs), which matches the hypothesis that markup = parlay/product rises with leg count (fill/fair falls).

### All-in target (fee included)
| Model | n | RMSE log | MAE log | R2 log | Bias log | Spearman | RMSE level |
|---|---:|---:|---:|---:|---:|---:|---:|
| `flat_markup` | 128 | 0.8308 | 0.7497 | -0.719 | +0.537 | n/a | 0.4088 |
| `legs_linear` | 128 | 1.2140 | 1.0289 | -2.671 | +0.808 | 0.258 | 0.8860 |
| `monotone_spline` | 128 | 1.4383 | 1.0490 | -4.153 | +0.829 | 0.258 | 0.4185 |
| `production_refit` | 128 | 0.8027 | 0.6482 | -0.605 | +0.417 | 0.648 | 0.6538 |
| `production_published` | 128 | 0.4684 | 0.3699 | 0.453 | +0.016 | 0.721 | 0.3617 |

### Pre-fee target
| Model | n | RMSE log | MAE log | R2 log | Bias log | Spearman | RMSE level |
|---|---:|---:|---:|---:|---:|---:|---:|
| `flat_markup` | 128 | 0.8301 | 0.7501 | -0.727 | +0.539 | n/a | 0.4346 |
| `legs_linear` | 128 | 1.2156 | 1.0308 | -2.704 | +0.809 | 0.247 | 0.9430 |
| `monotone_spline` | 128 | 1.4377 | 1.0470 | -4.181 | +0.829 | 0.247 | 0.4470 |
| `production_refit` | 128 | 0.8064 | 0.6512 | -0.630 | +0.418 | 0.638 | 0.6998 |
| `production_published` | 128 | 0.4874 | 0.3971 | 0.405 | +0.045 | 0.699 | 0.3964 |

### Date-clustered bootstrap: monotone spline improvement over baselines
Improvement = RMSE(baseline) - RMSE(spline); positive means the spline has lower RMSE. BH/Holm are over the three all-in comparisons (flat, linear, production_refit); pre-fee is a sensitivity family with its own 3-test correction.
| Target | Baseline | Improvement | Date 95% CI | p (date) | BH q | Holm p | Game 95% CI | p (game) |
|---|---|---:|---|---:|---:|---:|---|---:|
| allin | `flat_markup` | -0.6075 | [-0.9416, -0.2243] | 0.0030 | 0.0045 | 0.0060 | [-0.8492, -0.3767] | 0.0010 |
| allin | `legs_linear` | -0.2243 | [-0.3978, -0.0060] | 0.0480 | 0.0480 | 0.0480 | [-0.3501, -0.0935] | 0.0010 |
| allin | `production_refit` | -0.6356 | [-0.9144, -0.3035] | 0.0020 | 0.0045 | 0.0060 | [-0.7939, -0.4523] | 0.0010 |
| prefee | `flat_markup` | -0.6076 | [-0.9588, -0.2424] | 0.0040 | 0.0060 | 0.0080 | [-0.8530, -0.3537] | 0.0010 |
| prefee | `legs_linear` | -0.2220 | [-0.4030, +0.0056] | 0.0550 | 0.0550 | 0.0550 | [-0.3446, -0.0914] | 0.0040 |
| prefee | `production_refit` | -0.6313 | [-0.9095, -0.3005] | 0.0020 | 0.0060 | 0.0060 | [-0.7991, -0.4553] | 0.0010 |

### Calibration by n_legs bucket (test, all-in)
| Legs bin | n | Observed median | Pred flat | Pred linear | Pred spline | Pred prod refit | Ratio obs/pred spline |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2-19 | 28 | 0.862 | 0.325 | 1.245 | 0.803 | 1.286 | 0.989 |
| 20-29 | 24 | 0.580 | 0.325 | 0.345 | 0.624 | 0.529 | 0.976 |
| 30-39 | 34 | 0.551 | 0.325 | 0.199 | 0.290 | 0.475 | 1.860 |
| 40-49 | 13 | 0.669 | 0.325 | 0.146 | 0.133 | 0.319 | 5.654 |
| 50+ | 29 | 0.580 | 0.325 | 0.094 | 0.048 | 0.200 | 12.261 |

## Fee / RFQ-haircut survival
- Test median fee ratio all-in / pre-fee: **0.9351**.
- Test fills passing fill/fair thresholds: 0.80 = **30.5%**, 0.85 = **25.8%**, 0.90 = **20.3%** (fit: 0.80 = 32.0%).
- All-in vs pre-fee ordering consistent: **True**.

## Gate summary
- `pre_2026_multi_season_parlay_quote_panel_available`: **False**
- `fit_on_2024_25_and_2025_26_only_done`: **False**
- `fit_on_2024_25_and_2025_26_only_possible`: **False**
- `fallback_fit_2026_only`: **True**
- `nov2829_excluded_from_fit`: **True**
- `test_distinct_fill_days`: **10**
- `test_calendar_days`: **16**
- `n_days_gate_min`: **14**
- `n_days_gate_pass_distinct_fill_days`: **False**
- `n_days_gate_pass_calendar_window`: **True**
- `date_clustered_ci`: **True**
- `bh_holm_done`: **True**
- `production_baseline_compared`: **True**
- `fee_haircut_survival_checked`: **True**
- `spline_beats_flat_ci_excl_zero_allin`: **False**
- `spline_beats_linear_ci_excl_zero_allin`: **False**
- `spline_beats_production_ci_excl_zero_allin`: **False**
- `spline_beats_both_baselines_ci_excl_zero_allin`: **False**

## Why the verdict is INCONCLUSIVE
- The pre-registered training panel (2024-25 + 2025-26 captured parlay quotes) does not exist in read-only files. Only single-leg ask panels exist for those seasons, so log(fill/fair) vs leg count cannot be fitted or frozen on them.
- The Dec 1-16 2026 test has only 10 distinct fill dates, below the required `n_days >= 14` gate.
- The informational 2026-only fallback does not meet the pass rule: spline beats flat CI>0 = False, beats linear CI>0 = False, beats production CI>0 = False.
- No ROI/EDGE claim is made; this study only tests a pricing model and does not place bets.

## Artifact pointers
- Script: `research/freebuff_runs/disc003_parlay_leg_count_markup_curve.py`
- Compact JSON: `research/freebuff_runs/disc003_parlay_leg_count_markup_curve.json`
- Report: `research/freebuff_runs/disc003_parlay_leg_count_markup_curve.md`
- No intermediate prediction dumps were kept (none were written).
