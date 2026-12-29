# FBQ-021 — Seasonal Calendar Regimes

**Verdict: NO EDGE**

## Key OOS result and 95% CIs

The study partitions each sport-season chronologically into early (first 20% of game dates), mid (20-75%), late (last 25%), and for NCAAB a postseason/tournament proxy (last 10% of dates). NFL uses weeks 1-4 / 5-13 / 14-18. Every model and calibration is fit on strictly earlier seasons only (walk-forward), with Nov 28-29 excluded everywhere. Bootstrap 95% CIs are date-clustered (400 draws); multiplicity is BH and Holm across all 247 tests.

- No tested calendar regime produced a positive fee-adjusted OOS ROI with a positive 95% CI lower bound: 111 ROI tests, 93 BH-significant at q<=0.05, and all positive point estimates have CIs crossing zero or fail BH.
- Main-line under-bias is positive in every sport/regime, but the best price plus the Kalshi fee still gives negative ROI in every pooled regime cell.
- Early-season shrink/prior models do not beat the market OOS Brier; the only BH-significant model Brier tests show the model worse than market (NHL late/mid).
- Late-season low-rated (tanking proxy) teams show no systematic UNDER under-performance (edge diff +0.30 pp, CI [-1.57, +2.23], p=0.75); NBA minutes actually run above prior mean late (+1.51 min vs +0.54 mid; late-minus-other +0.95 min, CI [+0.61, +1.27]).
- NCAAB p>=0.90 overconfidence replicates (-4.08 pp model gap overall; -2.12 pp on Nov-Dec 2026 Kalshi legs), but the early non-conference vs conference contrast is not significant (+2.29 pp, CI [-1.96, +6.00], p=0.25) and Nov vs Dec forward contrast is null (-0.30 pp, p=0.72).

## Data coverage and method

- Inputs: verified derived parquet panels in this folder plus read-only `data/odds_hist.db` (`mode=ro`) for vig and cross-book dispersion.
- NBA lines: 73,146; NHL main lines: 12,778; NFL main lines: 16,299; NCAAB contracts: 49,662.
- Seasons: NBA 2023-24, 2024-25, 2025-26; NHL 2023-24, 2024-25, 2025-26, 2026-27; NFL 2023, 2024, 2025; NCAAB 2024, 2025, 2026.
- NBA uses stored best implied prices; NHL/NFL use stored decimal quotes; NCAAB uses offered implied quotes. All ROI is a quote proxy with the Kalshi fee ceil(0.07*p*(1-p)*100)/100, not executed fills.
- Postseason: NBA/NHL/NFL panels contain regular-season rows only; no playoff rows exist. NCAAB final 10% is the tournament/postseason proxy. NHL 2026-27 is partial (Oct 7-20, all early).

## 1. Market vig and spread width by regime

| Sport | Regime | Seasons | Quotes | Mean hold | Median hold | Vig asymmetry | Cross-book SD | Cross-book range | Books/market |
|---|---|---|---|---|---|---|---|---|---|
| NBA | early | 3 | 90,095 | 6.86% | 6.79% | 11.20% | 1.11 pp | 1.83 pp | 3.64 |
| NBA | late | 3 | 106,473 | 6.87% | 6.81% | 11.02% | 1.16 pp | 1.93 pp | 3.86 |
| NBA | mid | 3 | 256,897 | 6.85% | 6.82% | 11.02% | 1.16 pp | 1.94 pp | 3.70 |
| NFL | early | 3 | 28,921 | 6.69% | 6.70% | 8.10% | 0.96 pp | 1.22 pp | 2.72 |
| NFL | late | 3 | 22,167 | 6.69% | 6.72% | 8.00% | 0.88 pp | 1.11 pp | 2.65 |
| NFL | mid | 3 | 67,269 | 6.74% | 6.83% | 8.74% | 0.87 pp | 1.11 pp | 2.70 |
| NHL | early | 4 | 19,989 | 6.79% | 6.57% | 15.87% | 0.85 pp | 1.61 pp | 3.50 |
| NHL | late | 3 | 11,181 | 6.77% | 6.52% | 15.64% | 0.68 pp | 1.50 pp | 4.38 |
| NHL | mid | 3 | 23,799 | 6.75% | 6.51% | 16.49% | 0.67 pp | 1.46 pp | 4.08 |

Hold and cross-book dispersion are nearly flat across calendar regimes in all three sports (NBA hold ~6.8-7.0%, NHL ~6.6-7.2%, NFL ~6.6-6.8%). Season-by-season cells are in the JSON (`odds_hist_market_stats`).

## 2. Main-line calibration, under-bias, and always-side fee ROI (pooled across seasons, date-clustered CIs)

### NBA
| Regime | Side | n | Fair | Hit | Bias | Bias 95% CI | ROI | ROI 95% CI | Calib intercept | Calib slope |
|---|---|---|---|---|---|---|---|---|---|---|
| early | over | 14865 | 0.496 | 0.485 | -1.02 pp | [-1.85, 0.00] | -9.16% | [-10.70, -7.25]% | -0.039 | 1.206 |
| early | under | 14865 | 0.504 | 0.515 | 1.02 pp | [0.16, 1.76] | -5.49% | [-7.07, -4.08]% | 0.039 | 1.206 |
| late | over | 18320 | 0.493 | 0.478 | -1.50 pp | [-2.25, -0.79] | -10.09% | [-11.53, -8.73]% | -0.058 | 1.145 |
| late | under | 18320 | 0.507 | 0.522 | 1.50 pp | [0.81, 2.25] | -4.62% | [-5.88, -3.27]% | 0.058 | 1.145 |
| mid | over | 39961 | 0.494 | 0.473 | -2.06 pp | [-2.56, -1.56] | -11.06% | [-12.03, -10.13]% | -0.083 | 1.056 |
| mid | under | 39961 | 0.506 | 0.527 | 2.06 pp | [1.51, 2.59] | -3.58% | [-4.57, -2.58]% | 0.083 | 1.056 |

### NHL
| Regime | Side | n | Fair | Hit | Bias | Bias 95% CI | ROI | ROI 95% CI | Calib intercept | Calib slope |
|---|---|---|---|---|---|---|---|---|---|---|
| early | over | 5651 | 0.465 | 0.441 | -2.44 pp | [-3.70, -1.20] | -14.72% | [-17.14, -12.39]% | -0.091 | 1.092 |
| early | under | 5651 | 0.535 | 0.559 | 2.44 pp | [1.35, 3.84] | -5.36% | [-7.17, -2.95]% | 0.091 | 1.092 |
| late | over | 2315 | 0.489 | 0.466 | -2.29 pp | [-4.47, 0.04] | -13.95% | [-18.00, -9.63]% | -0.103 | 0.757 |
| late | under | 2315 | 0.511 | 0.534 | 2.29 pp | [-0.18, 4.53] | -5.51% | [-9.89, -1.53]% | 0.103 | 0.757 |
| mid | over | 4812 | 0.490 | 0.472 | -1.81 pp | [-3.67, -0.02] | -13.04% | [-16.46, -9.75]% | -0.076 | 0.969 |
| mid | under | 4812 | 0.510 | 0.528 | 1.81 pp | [0.00, 3.55] | -6.35% | [-9.55, -3.26]% | 0.076 | 0.969 |

### NFL
| Regime | Side | n | Fair | Hit | Bias | Bias 95% CI | ROI | ROI 95% CI | Calib intercept | Calib slope |
|---|---|---|---|---|---|---|---|---|---|---|
| early | over | 3978 | 0.495 | 0.489 | -0.55 pp | [-2.84, 1.65] | -10.69% | [-14.84, -6.72]% | -0.018 | 1.225 |
| early | under | 3978 | 0.505 | 0.511 | 0.55 pp | [-1.75, 2.72] | -8.64% | [-12.68, -4.75]% | 0.018 | 1.225 |
| late | over | 4067 | 0.496 | 0.478 | -1.84 pp | [-3.51, 0.28] | -13.02% | [-16.04, -9.17]% | -0.074 | 1.039 |
| late | under | 4067 | 0.504 | 0.522 | 1.84 pp | [-0.20, 3.44] | -6.28% | [-9.96, -3.41]% | 0.074 | 1.039 |
| mid | over | 8254 | 0.497 | 0.492 | -0.45 pp | [-1.63, 0.72] | -10.51% | [-12.65, -8.39]% | -0.016 | 1.203 |
| mid | under | 8254 | 0.503 | 0.508 | 0.45 pp | [-0.98, 1.82] | -8.84% | [-11.40, -6.34]% | 0.016 | 1.203 |

### NCAAB (contract side rows)
| Regime | Slice | n | Fair | Hit | Bias | Bias 95% CI | ROI | ROI 95% CI |
|---|---|---|---|---|---|---|---|---|
| early | all_contracts | 10814 | 0.576 | 0.587 | 1.07 pp | [0.04, 2.16] | -5.40% | [-7.01, -3.63]% |
| early | total_under | 1796 | 0.501 | 0.506 | 0.51 pp | [-2.29, 3.09] | -7.11% | [-12.24, -2.36]% |
| late | all_contracts | 7341 | 0.562 | 0.555 | -0.62 pp | [-1.82, 0.54] | -8.38% | [-10.39, -6.46]% |
| late | total_under | 661 | 0.501 | 0.487 | -1.39 pp | [-5.86, 3.20] | -10.59% | [-18.80, -2.16]% |
| mid | all_contracts | 30760 | 0.565 | 0.567 | 0.19 pp | [-0.41, 0.79] | -6.98% | [-7.96, -5.98]% |
| mid | total_under | 3164 | 0.500 | 0.502 | 0.17 pp | [-1.71, 2.03] | -7.71% | [-11.16, -4.31]% |
| postseason | all_contracts | 747 | 0.565 | 0.570 | 0.54 pp | [-4.01, 5.20] | -6.43% | [-13.91, 1.25]% |
| postseason | total_under | 93 | 0.502 | 0.452 | -5.00 pp | [-14.14, 4.14] | -17.18% | [-33.95, -0.43]% |

Main-line under-bias is real and regime-varying (NBA under +1.02 to +2.06 pp; NHL +1.81 to +2.44 pp; NFL +0.45 to +1.84 pp), but every always-under fee-adjusted ROI is negative (NBA -3.58% to -5.49%; NHL -5.36% to -6.35%; NFL -8.64% to -6.28%).

## 3. Residual model OOS Brier and ROI (walk-forward, strict prior seasons)

| Sport | Regime | Bets | Dates | Chosen-side edge | Edge CI | Fee ROI | ROI CI | Brier diff (model-market) | Brier diff CI | p |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA | early | 4577 | 65 | 2.16 pp | [0.27, 3.95] | -3.34% | [-6.64, -0.25]% | -0.00018 | [-0.00155, 0.00098] | 0.786 |
| NBA | late | 5968 | 80 | 2.44 pp | [1.17, 3.68] | -2.88% | [-5.07, -0.76]% | -0.00021 | [-0.00130, 0.00087] | 0.710 |
| NBA | mid | 13063 | 175 | 2.17 pp | [1.27, 3.13] | -3.27% | [-4.83, -1.58]% | -0.00015 | [-0.00081, 0.00050] | 0.651 |
| NHL | early | 3231 | 52 | 0.68 pp | [-1.01, 2.72] | -8.55% | [-11.62, -4.83]% | 0.00169 | [-0.00046, 0.00375] | 0.121 |
| NHL | late | 1095 | 47 | -1.34 pp | [-5.20, 2.51] | -12.12% | [-19.32, -5.01]% | 0.01344 | [0.00639, 0.02053] | 0.000 |
| NHL | mid | 2222 | 101 | 0.38 pp | [-2.15, 3.33] | -8.94% | [-13.60, -3.56]% | 0.00504 | [0.00091, 0.00877] | 0.012 |
| NFL | early | 1828 | 22 | 0.34 pp | [-3.02, 4.14] | -8.99% | [-15.09, -2.12]% | 0.00162 | [-0.00283, 0.00641] | 0.487 |
| NFL | late | 1986 | 28 | 2.11 pp | [-0.14, 4.08] | -5.79% | [-9.81, -2.26]% | 0.00030 | [-0.00228, 0.00416] | 0.852 |
| NFL | mid | 3747 | 47 | 3.03 pp | [1.05, 5.29] | -4.19% | [-7.73, -0.12]% | -0.00063 | [-0.00294, 0.00195] | 0.618 |

Walk-forward market-anchored prior-feature models select bets with fixed absolute edge >=2 pp. The chosen-side hit rate beats the vig-free market in several regimes (NBA early +2.16 pp, late +2.44 pp, mid +2.17 pp), but fee-adjusted ROI stays negative in every regime (-3.34% to -2.88% NBA; -8.55% to -12.12% NHL; -8.99% to -4.19% NFL) because the price includes vig plus fee. OOS Brier does not improve over market; NHL mid/late differences are BH-significant and worse than market (+0.00504 / +0.01344). NCAAB walk-forward Brier differences are near zero (2025 +0.00036, p=0.008 worse; 2026 -0.00003, p=0.45).

## 4. Alt-line tail error

### NBA translated alt rungs (calibration only; no alt asks exist)
| Side | Slice | n | Mean p | Hit | Tail error | 95% CI | p |
|---|---|---|---|---|---|---|---|
| YES | ALL | 44236 | 0.9453 | 0.9448 | -0.05 pp | [-0.34, 0.23] | 0.741 |
| YES | early | 8416 | 0.9467 | 0.9371 | -0.96 pp | [-1.74, -0.15] | 0.015 |
| YES | late | 11352 | 0.9442 | 0.9442 | -0.00 pp | [-0.58, 0.57] | 0.998 |
| YES | mid | 24468 | 0.9454 | 0.9478 | 0.24 pp | [-0.13, 0.60] | 0.209 |
| NO | ALL | 345746 | 0.9815 | 0.9695 | -1.20 pp | [-1.28, -1.12] | 0.000 |
| NO | early | 65722 | 0.9820 | 0.9685 | -1.35 pp | [-1.57, -1.14] | 0.000 |
| NO | late | 87539 | 0.9811 | 0.9680 | -1.32 pp | [-1.50, -1.11] | 0.000 |
| NO | mid | 192485 | 0.9815 | 0.9706 | -1.09 pp | [-1.19, -0.99] | 0.000 |

NBA YES tail (p>=0.90) is slightly overstated early (-0.96 pp, CI [-1.74, -0.15]) but near zero mid/late; NO tail is uniformly overstated (-1.09 to -1.35 pp) in every regime. No alt ask prices are stored, so this is calibration only, not ROI.

### NFL alt rungs (upper tail p>=0.75 and all alt rows; actual stored alt quotes)
| Slice | Tail threshold | n | Mean p | Hit | Tail error | 95% CI | Fee ROI | ROI CI |
|---|---|---|---|---|---|---|---|---|
| ALL_ALT | all | 24482 | 0.553 | 0.558 | 0.50 pp | [-0.07, 1.15] | -8.47% | [-9.39, -7.43]% |
| low_early | 0.75 | 67 | 0.776 | 0.672 | -10.40 pp | [-20.21, 3.66] | -20.94% | [-32.48, -4.42]% |
| low_mid | 0.75 | 226 | 0.786 | 0.779 | -0.73 pp | [-5.36, 4.35] | -9.29% | [-14.76, -3.39]% |
| low_late | 0.75 | 76 | 0.775 | 0.829 | 5.39 pp | [-2.48, 12.34] | -2.28% | [-11.69, 5.71]% |
| high_early | 0.75 | 284 | 0.783 | 0.722 | -6.17 pp | [-12.55, -1.19] | -15.79% | [-23.44, -9.96]% |
| high_mid | 0.75 | 760 | 0.787 | 0.742 | -4.54 pp | [-7.18, -1.13] | -13.76% | [-16.96, -9.95]% |
| high_late | 0.75 | 210 | 0.783 | 0.748 | -3.54 pp | [-7.76, -0.41] | -12.67% | [-17.96, -9.05]% |

NFL high-alt under (NO) upper tail is overconfident early (-6.17 pp) and mid (-4.54 pp) and less so late (-3.54 pp), with negative fee ROI in all regimes. Low-alt over upper tail is sparse early (n=67) and noisy; late point estimate is positive but CI crosses zero. All-alt fee ROI is -8.47%.

## 5. Hypothesis tests

### H1 — Early-season shrinkage/prior models vs market

Walk-forward residual models did not beat the market after fees in early season. In NBA, early chosen-side edge +2.16 pp [CI +0.27, +3.95] but fee ROI -3.34% [-6.64, -0.25]; Brier difference vs market is not significant. NHL early edge +0.68 pp [CI -1.01, +2.72], ROI -8.55%, Brier worse +0.00169 (p=0.121). NFL early edge +0.34 pp [CI -3.02, +4.14], ROI -8.99%. NCAAB 2025 early nonconference Brier diff +0.00023 (p=0.07), 2026 early Brier diff -0.00002 (p=0.97). No early-season OOS edge survives.

### H2 — Late-season tanking / starter-minutes under-performance

| Metric | Regime/contrast | n | Dates | Minutes residual | 95% CI | p |
|---|---|---|---|---|---|---|
| minutes_residual_min_actual_minus_prior_mean | early | 12911 | 87 | 0.623 | [0.318, 0.937] | 0.000 |
| minutes_residual_min_actual_minus_prior_mean | late | 18297 | 118 | 1.512 | [1.264, 1.823] | 0.000 |
| minutes_residual_min_actual_minus_prior_mean | mid | 39917 | 258 | 0.543 | [0.375, 0.740] | 0.000 |
| late_minus_not_late_minutes_resid | late_vs_other | 71125 | - | 0.950 | [0.614, 1.270] | 0.000 |

Late-season minutes are above the prior-season mean, not below: late +1.51 min (CI [+1.26, +1.82]), mid +0.54 min, early +0.62 min; late-minus-other +0.95 min [CI +0.61, +1.27]. Late-season bottom-quartile team-rating (tanking proxy) vs other teams shows no UNDER under-performance: under edge diff +0.30 pp [CI -1.57, +2.23], p=0.75; fee ROI -4.25% vs -4.75% (diff p=0.78).

### H3 — NCAAB p>=0.90 calibration: early non-conference vs conference

| Slice | n | Mean p model | Hit | Model gap | Gap CI | Market gap | ROI | ROI CI | Gap diff | Diff CI | p diff |
|---|---|---|---|---|---|---|---|---|---|---|---|
| all_p90 | 2985 | 0.949 | 0.908 | -4.08 pp | [-5.21, -3.09] | 2.46 pp | -2.33% | [-3.48, -1.32] | - | - | - |
| early_nonconference | 387 | 0.940 | 0.912 | -2.82 pp | [-6.70, 0.48] | 0.44 pp | -4.00% | [-8.20, -0.95] | - | - | - |
| early_all | 400 | 0.940 | 0.912 | -2.78 pp | [-6.17, 0.29] | 0.60 pp | -3.85% | [-6.99, -0.96] | - | - | - |
| nonconference_all | 986 | 0.951 | 0.931 | -2.00 pp | [-3.79, -0.34] | 1.74 pp | -2.65% | [-4.40, -1.16] | - | - | - |
| conference_all | 1999 | 0.948 | 0.897 | -5.11 pp | [-6.36, -3.98] | 2.81 pp | -2.16% | [-3.62, -0.88] | - | - | - |
| late_postseason | 444 | 0.949 | 0.930 | -1.91 pp | [-4.17, 0.18] | 5.59 pp | 0.89% | [-1.61, 2.87] | - | - | - |
| contrast_early_nonconf_minus_conference | - | - | - | - | - | - | - | - | 2.29 pp | [-1.96, 6.00] | 0.253 |


Forward Nov-Dec 2026 Kalshi legs p>=0.90:

| Slice | n | Mean p | Hit | Gap | Gap CI | ROI | Gap diff | p diff |
|---|---|---|---|---|---|---|---|---|
| NOV_nonconf | 6760 | 0.941 | 0.919 | -2.25 pp | [-3.37, -1.19] | -3.29% | - | - |
| FWD_Dec | 4747 | 0.952 | 0.932 | -1.94 pp | [-2.94, -0.80] | -2.37% | - | - |
| all_NOV_DEC | 11507 | 0.946 | 0.924 | -2.12 pp | [-2.90, -1.38] | -2.91% | - | - |
| contrast_NOV_minus_FWD | - | - | - | - | - | - | -0.30 pp | 0.720 |

NCAAB p>=0.90 overconfidence is confirmed in the historical model contracts (-4.08 pp overall) and in forward Nov-Dec 2026 Kalshi legs (-2.12 pp overall; NOV -2.25 pp, Dec -1.94 pp). Early non-conference gap (-2.82 pp) vs conference gap (-5.11 pp) differs by +2.29 pp but CI includes zero (p=0.25); the Nov-vs-Dec forward contrast is -0.30 pp (p=0.72). The known calibration error is not regime-specific enough to support a new calendar rule.

## 6. Multiplicity and conclusion

- Total tests: 247; BH q<=0.05: 140; Holm p<=0.05: 86. ROI-family tests: 111; BH-significant: 93.
- All BH-significant ROI tests are negative after fees; zero positive ROI tests have a positive 95% CI lower bound.
- NO EDGE verdict follows the predeclared rule: no positive BH-significant fee-adjusted ROI with positive CI (no EDGE), and no BH-significant early-vs-conference NCAAB calibration contrast (no regime-specific DEPLOYABLE FIX).
- Calendar regimes explain some descriptive variation (late-season under-bias, alt-tail overconfidence, minutes drift), but the pricing vig plus fee dominates every tradeable cell and no regime-specific OOS edge survives walk-forward validation.

## 7. Artifacts and limitations

- Metrics JSON: `fbq021_seasonal_calendar_regimes.json`; script: `fbq021_seasonal_calendar_regimes.py`; log: `fbq021_run.log`.
- No playoff rows were present in any verified panel or odds_hist.db; postseason results cannot be estimated for NBA/NHL/NFL.
- NHL/NBA alt-line quotes are translated/main-line implied probabilities, not executable alt asks; their tail errors are calibration-only.
- NBA output uses best implied prices plus Kalshi fee proxy; NFL/NCAAB/alt use stored decimal/offered quotes; none are executed fills.
- NHL 2026-27 is partial (Oct 7-20 early-season rows only); it is flagged as partial and appears only in early tests.
- Tanking proxy is a pre-game bottom-quartile team-rating threshold (frozen from prior seasons), not official elimination status.
- Odds_hist vig/spread-width stats use latest snapshot per book/market/player/line; cross-book dispersion is mean standard deviation of no-vig over probability.
- Nov 28-29 rows were excluded from all fitting and evaluation.

