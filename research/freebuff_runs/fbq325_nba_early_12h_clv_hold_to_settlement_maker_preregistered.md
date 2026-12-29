# FBQ-325 - Pre-Registered Low-Multiplicity Audit of NBA >12h Early-Open Hold-to-Settlement & Maker-Limit Entry

- **Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)
- **Timestamp:** 2026-12-23T16:22:09.640947+00:00
- **Folds:** F1 2023-24 -> 2024-25; F2 2023-24+2024-25 -> 2025-26; zero gid overlap asserted, Nov 28-29 excluded.
- **Read-only DB:** `file:/workspace/master-betting/data/odds_hist.db?mode=ro` (URI mode=ro; no writes, no WAL touch).
- **Pre-registered family:** 96 tests = 2 folds x 2 clusterings x (12 ROI + 6 maker-minus-taker + 4 gate-value + 2 CLV); BH<=0.05: 48, Holm<=0.05: 0, min BH q=0.0023976023976023976, min Holm q=0.0959040959040959.

## Pre-Registration
- Strict chronological walk-forward OOS: F1 tests 2024-25, F2 tests 2025-26; all rolling stats/quantiles/thresholds from prior dates only; zero gid overlap asserted; Nov 28-29 excluded everywhere.
- 12 cells: window ['>12h', '4-12h'] x strata ['NO', 'YES', 'All'] x policy ['hold_taker', 'hold_maker'].
- `hold_taker` = early-window ask proxy, hold to settlement, taker fee; `hold_maker` = same entry, maker fee stress (maker fill/queue not modeled, upper bound).
- `gap_crit` = max ask premium over no-vig (cents) at which realized post-fee hold ROI = 0 (bisection, clipped to [0, 25]c).
- EDGE/DEPLOYABLE FIX gates exactly as specified in the task; BH+Holm over the full family only.
- FIX criterion note (declared before the final run): the maker-minus-taker diff is mechanically positive (maker fee < taker fee pointwise) and assumes maker fills at the ask, so it is reported as a diagnostic only; the FIX gate is the gate value-add (YES vs All on the full test universe).

## Fold Model Diagnostics
`{"F1": {"n_train": 111699, "n_test": 118647, "fit_date_max": "2024-01-28", "cal_date_max": "2024-03-09", "conf_date_max": "2024-04-18", "pooled_se": 0.005, "n_conf_cells": 12}, "F2": {"n_train": 230346, "n_test": 117930, "fit_date_max": "2024-11-03", "cal_date_max": "2025-01-23", "conf_date_max": "2025-04-17", "pooled_se": 0.005, "n_conf_cells": 12}}`

## CLV Audit (NBA, gated vs price-matched placebo, cents)
| fold\|window | n_opp | n_gated | n_placebo | CLV gated | CI_date | CI_gid | placebo | gated-placebo | CI_date | CI_gid | q_BH_date | q_Holm_date |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1|>12h | 660 | 105 | 555 | +2.87c | [+2.25, +3.50] | [+2.21, +3.52] | +0.28c | +2.58c | [+1.88, +3.20] | [+1.86, +3.25] | 0.0023976023976023976 | 0.0959040959040959 |
| F1|4-12h | 1062 | 140 | 922 | +1.91c | [+1.38, +2.39] | [+1.35, +2.41] | -0.14c | +2.05c | [+1.26, +2.69] | [+1.32, +2.73] | 0.0023976023976023976 | 0.0959040959040959 |
| F2|>12h | 1096 | 209 | 887 | +3.74c | [+3.31, +4.18] | [+3.29, +4.19] | +0.44c | +3.31c | [+2.72, +3.92] | [+2.67, +3.95] | 0.0023976023976023976 | 0.0959040959040959 |
| F2|4-12h | 2090 | 449 | 1641 | +2.14c | [+1.78, +2.53] | [+1.78, +2.53] | -1.18c | +3.32c | [+2.93, +3.74] | [+2.92, +3.72] | 0.0023976023976023976 | 0.0959040959040959 |

## Hold-to-Settlement ROI (post-fee, by fold)
### F1
| window | strata | policy | n | ROI | CI_date | CI_gid | q_BH_date | q_BH_gid | q_Holm_date | hit | cost | CLV | ask gap | gap_crit |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| >12h | NO | hold_taker | 555 | -4.79% | [-10.93%, +0.52%] | [-10.65%, +0.41%] | 1.0 | 1.0 | 1.0 | 0.548 | 0.575 | -0.14c | +3.28c | 0.53c |
| >12h | NO | hold_maker | 555 | -3.10% | [-9.36%, +2.30%] | [-9.07%, +2.18%] | 1.0 | 1.0 | 1.0 | 0.548 | 0.565 | -0.14c | +3.28c | 1.53c |
| >12h | YES | hold_taker | 105 | +1.91% | [-18.37%, +22.71%] | [-19.56%, +20.49%] | 0.6323676323676324 | 0.6323676323676324 | 1.0 | 0.571 | 0.561 | +2.87c | +1.85c | 2.92c |
| >12h | YES | hold_maker | 105 | +3.76% | [-16.89%, +24.94%] | [-18.10%, +22.67%] | 0.5361196180868312 | 0.5444877702942219 | 1.0 | 0.571 | 0.551 | +2.87c | +1.85c | 3.92c |
| >12h | All | hold_taker | 660 | -3.75% | [-8.84%, +1.43%] | [-9.18%, +1.59%] | 1.0 | 1.0 | 1.0 | 0.552 | 0.573 | +0.34c | +3.05c | 0.91c |
| >12h | All | hold_maker | 660 | -2.04% | [-7.22%, +3.23%] | [-7.57%, +3.39%] | 1.0 | 1.0 | 1.0 | 0.552 | 0.563 | +0.34c | +3.05c | 1.91c |
| 4-12h | NO | hold_taker | 922 | -5.21% | [-9.75%, -1.06%] | [-9.83%, -0.90%] | 1.0 | 1.0 | 1.0 | 0.547 | 0.577 | -0.20c | +3.09c | 0.09c |
| 4-12h | NO | hold_maker | 922 | -3.54% | [-8.16%, +0.68%] | [-8.24%, +0.85%] | 1.0 | 1.0 | 1.0 | 0.547 | 0.567 | -0.20c | +3.09c | 1.09c |
| 4-12h | YES | hold_taker | 140 | +7.85% | [-11.14%, +21.42%] | [-10.98%, +22.19%] | 0.3322391893820465 | 0.30863681772772683 | 1.0 | 0.607 | 0.563 | +1.91c | +1.28c | 5.70c |
| 4-12h | YES | hold_maker | 140 | +9.80% | [-9.52%, +23.60%] | [-9.38%, +24.42%] | 0.24686424686424685 | 0.23704597289502952 | 1.0 | 0.607 | 0.553 | +1.91c | +1.28c | 6.70c |
| 4-12h | All | hold_taker | 1062 | -3.52% | [-8.44%, +1.00%] | [-8.61%, +1.11%] | 1.0 | 1.0 | 1.0 | 0.555 | 0.575 | +0.08c | +2.85c | 0.83c |
| 4-12h | All | hold_maker | 1062 | -1.82% | [-6.82%, +2.79%] | [-6.99%, +2.89%] | 1.0 | 1.0 | 1.0 | 0.555 | 0.565 | +0.08c | +2.85c | 1.83c |

### F2
| window | strata | policy | n | ROI | CI_date | CI_gid | q_BH_date | q_BH_gid | q_Holm_date | hit | cost | CLV | ask gap | gap_crit |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| >12h | NO | hold_taker | 887 | -7.47% | [-11.31%, -3.79%] | [-11.13%, -3.62%] | 1.0 | 1.0 | 1.0 | 0.539 | 0.582 | -0.23c | +3.26c | <=0.00c |
| >12h | NO | hold_maker | 887 | -5.85% | [-9.75%, -2.11%] | [-9.57%, -1.93%] | 1.0 | 1.0 | 1.0 | 0.539 | 0.572 | -0.23c | +3.26c | <=0.00c |
| >12h | YES | hold_taker | 209 | +17.07% | [+5.65%, +28.80%] | [+6.32%, +27.49%] | 0.006121538036431654 | 0.004169743300178083 | 0.14985014985014986 | 0.651 | 0.556 | +3.74c | +1.18c | 10.67c |
| >12h | YES | hold_maker | 209 | +19.22% | [+7.60%, +31.17%] | [+8.24%, +29.87%] | 0.004169743300178083 | 0.004169743300178083 | 0.11188811188811189 | 0.651 | 0.546 | +3.74c | +1.18c | 11.67c |
| >12h | All | hold_taker | 1096 | -2.96% | [-6.36%, +0.36%] | [-6.27%, +0.60%] | 1.0 | 1.0 | 1.0 | 0.560 | 0.577 | +0.53c | +2.86c | 1.15c |
| >12h | All | hold_maker | 1096 | -1.25% | [-4.70%, +2.12%] | [-4.61%, +2.37%] | 1.0 | 1.0 | 1.0 | 0.560 | 0.567 | +0.53c | +2.86c | 2.15c |
| 4-12h | NO | hold_taker | 1641 | -8.11% | [-11.08%, -5.06%] | [-11.22%, -4.91%] | 1.0 | 1.0 | 1.0 | 0.545 | 0.593 | -0.42c | +2.92c | <=0.00c |
| 4-12h | NO | hold_maker | 1641 | -6.53% | [-9.55%, -3.44%] | [-9.71%, -3.28%] | 1.0 | 1.0 | 1.0 | 0.545 | 0.583 | -0.42c | +2.92c | <=0.00c |
| 4-12h | YES | hold_taker | 449 | +10.22% | [+3.06%, +17.41%] | [+3.19%, +17.57%] | 0.01198801198801199 | 0.004169743300178083 | 0.2937062937062937 | 0.661 | 0.600 | +2.14c | +0.65c | 6.78c |
| 4-12h | YES | hold_maker | 449 | +12.08% | [+4.80%, +19.42%] | [+4.96%, +19.55%] | 0.004169743300178083 | 0.0023976023976023976 | 0.11188811188811189 | 0.661 | 0.590 | +2.14c | +0.65c | 7.78c |
| 4-12h | All | hold_taker | 2090 | -4.13% | [-6.87%, -1.41%] | [-7.15%, -1.28%] | 1.0 | 1.0 | 1.0 | 0.570 | 0.594 | +0.13c | +2.44c | <=0.00c |
| 4-12h | All | hold_maker | 2090 | -2.49% | [-5.27%, +0.27%] | [-5.56%, +0.41%] | 1.0 | 1.0 | 1.0 | 0.570 | 0.584 | +0.13c | +2.44c | 0.98c |

## Paired ROI Diffs (maker-minus-taker fee diagnostic; YES-minus-All gate value)
| fold | window | strata/policy | comparison | n | ROI diff | CI_date | CI_gid | q_BH_date | q_BH_gid |
|---|---|---|---|---|---|---|---|---|---|
| F1 | >12h | NO | maker_minus_taker | 555 | +1.68% | [+1.59%, +1.78%] | [+1.58%, +1.78%] | 0.0023976023976023976 | 0.0023976023976023976 |
| F1 | >12h | YES | maker_minus_taker | 105 | +1.85% | [+1.44%, +2.21%] | [+1.45%, +2.20%] | 0.0023976023976023976 | 0.0023976023976023976 |
| F1 | >12h | All | maker_minus_taker | 660 | +1.71% | [+1.61%, +1.80%] | [+1.62%, +1.81%] | 0.0023976023976023976 | 0.0023976023976023976 |
| F1 | >12h | hold_taker | YES_minus_All | 105 | +5.66% | [-14.77%, +25.76%] | [-14.27%, +23.82%] | 0.47152847152847155 | 0.47152847152847155 |
| F1 | >12h | hold_maker | YES_minus_All | 105 | +5.80% | [-15.00%, +26.25%] | [-14.47%, +24.30%] | 0.47152847152847155 | 0.47152847152847155 |
| F1 | 4-12h | NO | maker_minus_taker | 922 | +1.67% | [+1.59%, +1.75%] | [+1.59%, +1.75%] | 0.0023976023976023976 | 0.0023976023976023976 |
| F1 | 4-12h | YES | maker_minus_taker | 140 | +1.95% | [+1.58%, +2.21%] | [+1.60%, +2.21%] | 0.0023976023976023976 | 0.0023976023976023976 |
| F1 | 4-12h | All | maker_minus_taker | 1062 | +1.71% | [+1.62%, +1.79%] | [+1.62%, +1.79%] | 0.0023976023976023976 | 0.0023976023976023976 |
| F1 | 4-12h | hold_taker | YES_minus_All | 140 | +11.37% | [-4.70%, +23.42%] | [-4.80%, +23.28%] | 0.14385614385614384 | 0.14193806193806194 |
| F1 | 4-12h | hold_maker | YES_minus_All | 140 | +11.61% | [-4.75%, +23.88%] | [-4.83%, +23.74%] | 0.14385614385614384 | 0.14193806193806194 |
| F2 | >12h | NO | maker_minus_taker | 887 | +1.62% | [+1.54%, +1.68%] | [+1.55%, +1.68%] | 0.0023976023976023976 | 0.0023976023976023976 |
| F2 | >12h | YES | maker_minus_taker | 209 | +2.14% | [+1.93%, +2.35%] | [+1.94%, +2.35%] | 0.0023976023976023976 | 0.0023976023976023976 |
| F2 | >12h | All | maker_minus_taker | 1096 | +1.71% | [+1.65%, +1.77%] | [+1.65%, +1.77%] | 0.0023976023976023976 | 0.0023976023976023976 |
| F2 | >12h | hold_taker | YES_minus_All | 209 | +20.03% | [+9.79%, +29.51%] | [+9.92%, +30.20%] | 0.004169743300178083 | 0.0023976023976023976 |
| F2 | >12h | hold_maker | YES_minus_All | 209 | +20.47% | [+10.06%, +30.12%] | [+10.16%, +30.82%] | 0.0023976023976023976 | 0.0023976023976023976 |
| F2 | 4-12h | NO | maker_minus_taker | 1641 | +1.58% | [+1.53%, +1.63%] | [+1.53%, +1.62%] | 0.0023976023976023976 | 0.0023976023976023976 |
| F2 | 4-12h | YES | maker_minus_taker | 449 | +1.87% | [+1.74%, +1.99%] | [+1.74%, +1.99%] | 0.0023976023976023976 | 0.0023976023976023976 |
| F2 | 4-12h | All | maker_minus_taker | 2090 | +1.64% | [+1.59%, +1.69%] | [+1.59%, +1.68%] | 0.0023976023976023976 | 0.0023976023976023976 |
| F2 | 4-12h | hold_taker | YES_minus_All | 449 | +14.35% | [+7.42%, +20.79%] | [+7.80%, +21.07%] | 0.0023976023976023976 | 0.0023976023976023976 |
| F2 | 4-12h | hold_maker | YES_minus_All | 449 | +14.58% | [+7.52%, +21.12%] | [+7.90%, +21.42%] | 0.0023976023976023976 | 0.0023976023976023976 |

## Calibration (5 equal-count bins of p_iso)
| fold\|window\|strata | n | mean p_iso | hit rate | ECE | Brier p_iso | Brier ask | mean ask gap |
|---|---|---|---|---|---|---|---|
| F1|>12h|NO | 555 | 0.523 | 0.548 | 0.0246 | 0.2442 | 0.24431398041450353 | +3.28c |
| F1|>12h|YES | 105 | 0.609 | 0.571 | 0.0869 | 0.2429 | 0.24406901317717347 | +1.85c |
| F1|>12h|All | 660 | 0.537 | 0.552 | 0.0293 | 0.2440 | 0.24427500835401922 | +3.05c |
| F1|4-12h|NO | 922 | 0.528 | 0.547 | 0.0320 | 0.2439 | 0.24484093784835692 | +3.09c |
| F1|4-12h|YES | 140 | 0.611 | 0.607 | 0.0373 | 0.2377 | 0.24561233162130308 | +1.28c |
| F1|4-12h|All | 1062 | 0.539 | 0.555 | 0.0195 | 0.2431 | 0.24494262817624063 | +2.85c |
| F2|>12h|NO | 887 | 0.530 | 0.539 | 0.0266 | 0.2461 | 0.24943286226267342 | +3.26c |
| F2|>12h|YES | 209 | 0.599 | 0.651 | 0.0638 | 0.2239 | 0.23613688847349124 | +1.18c |
| F2|>12h|All | 1096 | 0.543 | 0.560 | 0.0210 | 0.2418 | 0.2468974074068896 | +2.86c |
| F2|4-12h|NO | 1641 | 0.543 | 0.545 | 0.0102 | 0.2433 | 0.2465706547186122 | +2.92c |
| F2|4-12h|YES | 449 | 0.645 | 0.661 | 0.0446 | 0.2217 | 0.229184676935396 | +0.65c |
| F2|4-12h|All | 2090 | 0.565 | 0.570 | 0.0108 | 0.2387 | 0.2428355810226007 | +2.44c |

## Gates
- EDGE cells: 0 -> `[]`
- DEPLOYABLE FIX cells (gate value-add, YES vs All): 0 -> `[]`
- Maker-minus-taker fee diff significant in 6 diagnostic cells (cannot trigger FIX; maker fills at ask unmodeled).
- F3: Zero-refit Dec-2026 real-ask NBA legs matched to the odds_hist pre-tip panel: 0 rows. odds_hist.db NBA prop_lines snapshot max = 2026-04-12 (no Dec-2026 NBA snapshots), so forward real-ask legs cannot be conditioned on time-to-tip; F3 not estimable.

## Why it missed / Next hypothesis
- **Why it missed (EDGE):** the gated (`YES`) hold-to-settlement cells are point-positive in both folds (F2 >12h hold_taker=+17.07%; F2 >12h hold_maker=+19.22%; F2 4-12h hold_taker=+10.22%; F2 4-12h hold_maker=+12.08%), but F1's clustered CIs still include 0 because the gated F1 sample is small (n=105/140) even though the CLV edge vs placebo is genuine in both folds; no cell clears BH q<=0.05 in both folds.
- **Next hypothesis:** extend the entry panel to any early snapshot (>=4h) rather than one snapshot per window, or add a cheap-ask (ask gap <= 1c) pre-filter to grow gated F1 n; re-test the same 12 pre-registered hold-to-settlement cells with maker entry priced at the bid.

## Method notes
- Entry ask proxy = early-window consensus no-vig side prob + leg recorded Kalshi ask-over-fair markup (clipped 0-25c); historical asks are proxies, not executable quotes.
- Exact fees: taker `ceil(0.07*p*(1-p)*100)/100`; maker stress `ceil(0.0175*p*(1-p)*100)/100`; no exit fee (hold to settlement).
- CIs: date- and gid-clustered percentile bootstrap (B=1000). Multiplicity: BH and Holm over the full pre-registered 96-test family only.
- Zero gid overlap and strict chronological order asserted per fold; Nov 28-29 excluded everywhere.
- No raw row-level prediction dumps retained. No bets, no trading APIs, no credential/env reads, no git commit/push.
