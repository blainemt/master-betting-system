# FBQ-125: Is NCAAB leg overconfidence an EARLY-SEASON regime?

Calibration slope of NCAAB provided p by month (Nov / Dec / Jan-Feb / Mar-Apr) across 2024-25 and 2025-26, a walk-forward month-aware temperature fold, and a zero-refit Nov-Dec 2026 forward check.

**Verdict: NO EDGE.** The pre-registered early-season regime is not supported: overconfidence is present in every month, and it is milder in Nov-Dec than in Jan-Apr, the opposite direction. A month-indexed temperature does not beat a flat temperature out of sample, and it hurts on the 2026-27 Nov-Dec forward panel.

## 1. Hypothesis (pre-registered)

NCAAB provided-p overconfidence (SLQ-008 pooled slope about 0.55-0.64) is concentrated early in the season (Nov-Dec), so a month-aware temperature fixes it and live December tickets are hit hardest.

Registered prediction: the early-minus-late slope difference (Nov+Dec minus Jan-Apr) is negative in both seasons.

## 2. Data

- `research/freebuff_runs/fs_parlay_legs.parquet`, sport NCAAB, `book_game_contract`, `side == YES` (one row per contract side). 2024-25: 17,171 rows, 5,763 games, 2024-11-04..2025-04-07. 2025-26: 16,972 rows, 5,748 games, 2025-11-03..2026-04-06. YES and NO rows are exact mirrors (hit_YES + hit_NO = 1 on 100% of pairs).
- Provided p = `f_p_model` (the column SLQ-008 and FBQ-116 scored). It is the prediction under test, never a feature. `f_tempo`, `f_p_market`, `actual` are not used.
- Historical `ask` = vig-inclusive book-game implied price. **Proxy only; cannot earn EDGE.**
- `research/freebuff_runs/fs_parlay_forward_legs.parquet`, sport NCAAB, `kalshi_ask`, `side == YES`: 2026-27 Nov (13,245 rows, 2026-11-01..11-27) and Dec 1-16 (6,830 rows). Real Kalshi asks, executable.
- Fee: `ceil(7*a*(1-a))/100` per $1-face contract.
- Rows dated 2026-11-28/29: 0 present (asserted), excluded from all fitting.
- Month bins: Nov | Dec | Jan-Feb | Mar-Apr. Early = Nov+Dec; Late = Jan-Apr.

## 3. Folds

- F0 (train 2023-24 -> test 2024-25): **impossible**, no NCAAB 2023-24 rows in any derived file.
- F1 (train 2024-25 -> test 2025-26): primary historical fold. Train max 2025-04-07 < test min 2025-11-03. Game overlap = 0.
- F2 (zero-refit forward): calibrators fit on 2024-25 + 2025-26 (train max 2026-04-06), applied unchanged to 2026-27 Nov-Dec kalshi_ask YES rows. Game overlap with history = 0.
- Limitation: the 2025-26 outcomes were already scored by SLQ-008 and FBQ-116, so F1 is not a fresh holdout for the calibration question.

## 4. Results: per season and pooled

Slope = logistic coefficient on logit(p), intercept included, YES rows. Slope < 1 = overconfident. CI = 95% percentile bootstrap, B=1000, game-clustered and date-clustered. n = YES legs.

| Season | Bin | n | slope | game CI | date CI | intercept | mean p | hit |
|---|---|---:|---:|---|---|---:|---:|---:|
| 2024-25 | Nov | 3,637 | 0.806 | [0.675, 0.931] | [0.631, 1.016] | -0.145 | 0.634 | 0.579 |
| 2024-25 | Dec | 2,727 | 0.920 | [0.793, 1.065] | [0.815, 1.031] | -0.222 | 0.641 | 0.583 |
| 2024-25 | Jan-Feb | 8,458 | 0.729 | [0.654, 0.809] | [0.637, 0.829] | -0.174 | 0.637 | 0.567 |
| 2024-25 | Mar-Apr | 2,349 | 0.956 | [0.802, 1.131] | [0.795, 1.128] | -0.242 | 0.631 | 0.571 |
| 2025-26 | Nov | 3,544 | 0.801 | [0.680, 0.928] | [0.718, 0.895] | -0.149 | 0.647 | 0.588 |
| 2025-26 | Dec | 2,810 | 0.787 | [0.681, 0.917] | [0.661, 0.941] | -0.275 | 0.656 | 0.570 |
| 2025-26 | Jan-Feb | 8,742 | 0.665 | [0.602, 0.736] | [0.599, 0.742] | -0.200 | 0.643 | 0.557 |
| 2025-26 | Mar-Apr | 1,876 | 0.719 | [0.580, 0.867] | [0.569, 0.907] | -0.249 | 0.639 | 0.549 |
| pooled | Nov | 7,181 | 0.803 | [0.715, 0.897] | [0.710, 0.911] | -0.147 | 0.640 | 0.584 |
| pooled | Dec | 5,537 | 0.838 | [0.761, 0.936] | [0.754, 0.940] | -0.243 | 0.649 | 0.577 |
| pooled | Jan-Feb | 17,200 | 0.693 | [0.645, 0.743] | [0.634, 0.755] | -0.186 | 0.640 | 0.562 |
| pooled | Mar-Apr | 4,225 | 0.833 | [0.724, 0.951] | [0.713, 0.961] | -0.240 | 0.634 | 0.561 |

Early-minus-late slope difference (positive = early less overconfident):

| Season | Early - Late | game CI | date CI | Registry q (BH) |
|---|---:|---|---|---:|
| 2024-25 | +0.092 | [-0.026, +0.210] | [-0.051, +0.237] | 0.198 |
| 2025-26 | +0.119 | [+0.015, +0.228] | [+0.006, +0.228] | 0.055 |
| pooled | +0.104 | [+0.024, +0.186] | [+0.022, +0.197] | 0.022 |

Reading: the sign is opposite to the pre-registered prediction in both seasons. Nov is milder than Jan-Feb, not worse. Nov alone is still below 1 with the game CI excluding 1 in both seasons, so overconfidence is present early too; it is not absent early. The intercept is about -0.15 to -0.28 in every bin, so the level bias on YES rows is stable across months.

### Walk-forward calibrators, F1 (train 2024-25, test 2025-26, n = 16,972)

Log-loss gain (positive = better). Calibrators are fit only on 2024-25.

| Comparison | gain | game CI | date CI | BH q |
|---|---:|---|---|---:|
| C1 flat temperature vs raw | +0.01459 | [+0.01236, +0.01695] | [+0.01217, +0.01698] | 0.000 |
| **C2 month temperature vs raw** | +0.01461 | [+0.01213, +0.01695] | [+0.01216, +0.01693] | 0.000 |
| C3 flat Platt vs raw | +0.01693 | [+0.01454, +0.01949] | [+0.01445, +0.01936] | 0.000 |
| C4 month Platt vs raw | +0.01704 | [+0.01438, +0.01986] | [+0.01452, +0.01954] | 0.000 |
| **C2 month temperature vs C1 flat (headline)** | **+0.00003** | [-0.00035, +0.00044] | [-0.00043, +0.00045] | 0.892 |
| C3 flat Platt vs C1 flat | +0.00234 | [+0.00134, +0.00333] | [+0.00137, +0.00326] | 0.000 |

Headline C2 vs C1 gain is zero within CI, and the date-CI lower bound is negative, so the month-aware gate fails.

Test-season calibration (F1): raw log-loss 0.6744, slope 0.718; C1 0.6598, slope 1.127; C2 0.6598, slope 1.119; C3 0.6575, slope 0.896; C4 0.6574, slope 0.893. The flat temperature overshoots the slope on 2025-26 (1.13) because the level (intercept) bias dominates; a Platt intercept fixes that.

### Historical proxy rule ROI, F1 (take YES leg iff q - a - fee > 0; proxy prices)

| Variant | ROI post-fee | n | game CI | date CI |
|---|---:|---:|---|---|
| raw p | -8.38% | 11,034 | [-10.2%, -6.6%] | [-10.0%, -6.6%] |
| C2 month temperature | -9.33% | 7,528 | [-11.5%, -7.2%] | [-11.5%, -7.2%] |
| bet every YES leg | -7.65% | 16,972 | [-8.9%, -6.4%] | [-8.9%, -6.5%] |

Proxy prices: these numbers cannot earn EDGE.

## 5. Dec 2026 forward sanity check (zero refit, secondary)

Calibrators fit on 2024-25 + 2025-26 and applied unchanged to the 2026-27 kalshi_ask YES panel (n = 20,075; Nov 13,245, Dec 6,830).

| Check | Result |
|---|---|
| Raw slope (forward) | 0.965 (mean p 0.732, hit 0.715) |
| C2 slope (forward) | 1.479 |
| C2 vs raw log-loss, Nov-Dec pooled | **-0.00831** [-0.01374, -0.00303] game; [-0.01469, -0.00284] date; BH q 0.007 |
| C2 vs raw, Nov only | -0.01392 [-0.01989, -0.00807] |
| C2 vs raw, Dec only | +0.00257 [-0.00796, +0.01368] (n.s.) |
| Rule ROI, raw p (real asks) | -5.36% [-8.74%, -1.82%] game, n = 7,742 |
| Rule ROI, C2 (real asks) | -6.69% [-12.03%, -1.54%] game, n = 4,476 |
| Rule ROI, C2, Dec only | -7.84% [-16.08%, +0.39%] game, n = 1,905 |
| Bet every YES leg (real asks) | -4.87% [-6.61%, -3.27%] game, n = 20,075 |

The historical month temperature moves the forward slope from 0.97 to 1.48, which over-corrects. It worsens forward log-loss and does not transfer. The forward population is a different one (mean p 0.73 vs 0.64 historical).

Caveat: FBQ-116 reported -2.79% on Dec 1-16 NCAAB real asks; that figure covers both sides of each contract. Here YES legs only are scored, so the two numbers are not directly comparable.

## 6. Multiplicity

- Study registry: 49 tests (18 slope-vs-1 tests and 3 contrasts, 7 historical calibrator comparisons, 5 forward calibrator comparisons, 2 per-bin forward, 14 ROI tests). Each test's p = max(game-bootstrap p, date-bootstrap p).
- BH q <= 0.05: 36 of 49. Holm <= 0.05: 26 of 49. Most BH survivors are slope-vs-1 tests (15 of 18 slope tests at q <= 0.05), so overconfidence is real even in Nov.
- The pre-registered headline tests do not survive: C2 vs C1 (q 0.892), early-minus-late 2024-25 (q 0.198), and forward C2 vs raw Dec (q 0.699). The pooled early-minus-late contrast does survive BH (q 0.022), but in the wrong direction for the hypothesis.
- frozen_evaluator `multiplicity --study-id FBQ-125`: 10 variants tried (1 keep = hist_F1_C2, 9 discard).

## 7. Verdict

**NO EDGE.** Under the pre-registered rules:
- EDGE gate: fails. The forward rule ROI is negative in every variant, with CI upper bounds below 0 for the headline variants; no variant has positive post-fee ROI on executable asks with CI lower bounds above 0.
- DEPLOYABLE FIX gate: fails. C2 does not beat C1 OOS (date-CI lower bound -0.00043), and C2 does not beat raw on the forward panel (log-loss -0.0083).
- EARLY-SEASON REGIME flag: not supported. The early-minus-late difference is positive in both seasons, so early-season NCAAB is less overconfident, not more.

### Why it missed (failure mode)

1. The overconfidence is not an early-season effect. Point slopes are below 1 in every bin (0.67-0.96), significantly below 1 in Nov and Jan-Feb in both seasons, and lowest in Jan-Feb, where the most games fall.
2. The dominant miscalibration is a level bias on YES rows: intercept -0.15 to -0.28, mean p 0.63-0.66 vs hit 0.55-0.59, stable across bins. A month-indexed temperature (a slope fix) cannot remove a level bias, so C2 adds nothing over C1 (gain +0.00003); only the Platt intercept (C3) helps (gain +0.00234 over C1).
3. The forward panel is a different population (raw p already near-calibrated, slope 0.97). A historical slope fix over-corrects it (C2 slope 1.48).
4. On real asks, the YES legs are priced above their realized hit rate (mean ask 0.736 vs hit 0.715 on the forward panel), so the bet loses before fees; calibration fixes do not change that sign.

### Why it worked / failed (what we learned)

- Worked: the registered slope-by-month measurement is clean. The early-minus-late contrast is statistically significant (pooled q 0.022, 2025-26 CI excludes 0) and tells us the early-season hypothesis is wrong in direction. The early-season regime is ruled out, not just unproven.
- Failed: the month-aware temperature design. A month slope is not the right object because the error is a level shift.

### Next hypothesis

Fix the YES-side level bias with a month-free Platt intercept refit on the most recent same-population legs (rolling window on real Kalshi asks), and test whether Jan-Feb conference-play share explains the lower Jan-Feb slope. A new study should use real-ask execution and maker-only pricing (FBQ-034 path) before any ROI claim.

## 8. Limitations

- Only one historical fold (F1). NCAAB has no 2023-24 rows, so the registered F0 fold could not be built, and the calibrator stability across seasons is untested.
- 2025-26 was already scored by SLQ-008 and FBQ-116; the holdout is not fresh.
- Historical ask = vig-inclusive book-game proxy; historical ROI cannot earn EDGE.
- The forward panel covers only 2026-27 Nov-Dec (about six weeks); the Jan-Apr forward bins are not observed.
- f_p_model provenance is not auditable; treated as the provided prediction.
- Month bins are coarse (Mar and Apr merged). The Mar-Apr slope has wide CIs (about 0.3 wide) because of the smaller sample.
- YES-side only: NO legs are exact mirrors for the historical data, but forward NO asks are not scored.

## 9. Five-line summary

1. OOS metric: month-indexed temperature vs flat temperature on 2025-26 (train 2024-25): log-loss gain +0.00003 [-0.00035, +0.00044] game CI, BH q 0.892; 2025-26 raw slope 0.72; pooled bin slopes 0.80 Nov, 0.84 Dec, 0.69 Jan-Feb, 0.83 Mar-Apr.
2. 95% CI: early-minus-late slope difference pooled +0.104 [+0.024, +0.186] game (q 0.022), i.e. early less overconfident, not more; 2024-25 +0.092 [-0.026, +0.210], 2025-26 +0.119 [+0.015, +0.228].
3. Mechanism: overconfidence is a stable YES-side level bias (intercept -0.15 to -0.28) present in every month; a month slope fix cannot remove it, and a historical slope fix over-corrects the 2026-27 forward population (slope 0.97 -> 1.48).
4. Verdict: NO EDGE (early-season regime not supported; no deployable month-aware fix; forward C2 log-loss -0.0083 [-0.0137, -0.0030]).
5. Artifacts: `fbq125_ncaab_early_season_overconfidence_drift.{md,json,py}`, `fbq125_ncaab_early_season_overconfidence_drift_preds.csv`, `fbq125_work/` (10 variant CSVs, frozen-evaluator JSONs, `blind_recompute_headline.json` PROMOTE_OK).
