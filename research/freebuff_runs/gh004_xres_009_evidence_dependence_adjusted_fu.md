# GH-004 - Dependence-adjusted Bayesian fusion of model, market and lineup evidence

**Date:** 2026-12-17  
**Verdict:** **NO EDGE**  
**Pre-registered gate (F1 & F2, overall):** FAIL

## Summary

Naive fusion double-counts shared information because the leg model already encodes market and lineup signals. This study estimates the 3x3 source-error covariance on train-only folds and uses pmpe-style `w = rowsum(C^-1 diag(C))` to weight three evidence sources in logit space: frozen leg model `p_model`, no-vig market `p_market`, and a train-only no-market challenger (`p_chal`) built from non-market priors, lineup availability and sport/side/market indicators. The challenger adds no market prices.

- Canonical leg panel rebuilt with SLQ-008/010 filters: total n=335069, OOS test rows n=292781 (matches SLQ-010 slq010_preds.csv n=292,781).
- Folds: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 2023-24..2025-26 -> 2026-27 YTD (Nov 28-29 excluded).
- Fee: Kalshi taker per $1 stake `ceil(7*(1-ask))/100` dollars; ROI is on positive-EV selected legs at the posted ask.
- Bootstrap: 1,000 draws, date- and game-clustered, paired differences vs naive_logit.

## Weights and source-error covariance by fold (train-only, cross-fitted challenger)

| fold | lambda | w_model | w_market | w_chal | w_gls_model | w_gls_market | w_gls_chal |
|---|---:|---:|---:|---:|---:|---:|---:|
| F1_2024-25 | 0.00 | 0.978 | 0.000 | 0.022 | 0.979 | 0.000 | 0.021 |
| F2_2025-26 | 0.00 | 0.256 | 0.744 | 0.000 | 0.254 | 0.746 | 0.000 |
| F3_2026-27_YTD | 0.00 | 0.241 | 0.759 | 0.000 | 0.239 | 0.761 | 0.000 |

pmpe weight: `w_i prop C_ii * (C^-1 1)_i` (normalized, non-negative). `lambda` is the train-only diagonal shrinkage picked on the train log-loss grid. In all three folds the grid picked lambda=0.

## Strongest counterargument (read first)

F2 and F3 support the hypothesis: dependence-adjusted weighting beats naive logit averaging on log-loss, ECE and post-fee ROI, with date-clustered CIs excluding zero for the log-loss and ECE deltas. The pre-registered gate nevertheless fails because F1 does not improve. F1 trains on 2023-24, which contains only NBA rows, and tests on 2024-25, which introduces NCAAB/NFL/NHL. On the NBA-only train fold the inverse-covariance weights put ~0.98 on the leg model and ~0 on the market; on the all-sport test fold the market alone has lower log-loss (0.6677 vs 0.6756), so dep_adj inherits the model's loss. This is a real train/test sport-mix shift, not a code error. It means the dependence-adjusted weights are unstable when the training sport mix differs from deployment. F2/F3 weights are market-heavy (~0.75) and match the test ranking. A reviewer who accepts F1 as non-representative could read F2/F3 as a DEPLOYABLE FIX candidate, but the pre-registered gate requires F1 and F2, so the recorded verdict is NO EDGE.

Lineup coverage in panel rows: F1_2024-25=0.546, F2_2025-26=0.534, F3_2026-27_YTD=0.000. Forward F3 has zero lineup coverage because fbq014 ends 2026-10-20. NCAAB has zero lineup coverage in all folds.

Source-error covariance C (rows/cols: model, market, challenger):

- **F1_2024-25**: diag=(0.2446, 0.2452, 0.2481); offdiag m-k=0.2447, m-ch=0.2445, k-ch=0.2448
- **F2_2025-26**: diag=(0.2426, 0.2402, 0.2489); offdiag m-k=0.2389, m-ch=0.2400, k-ch=0.2406
- **F3_2026-27_YTD**: diag=(0.2430, 0.2403, 0.2493); offdiag m-k=0.2389, m-ch=0.2397, k-ch=0.2407

## Overall metrics and post-fee ROI by fold

| fold | method | log-loss | Brier | ECE | slope | n_sel | ROI_sel | ROI_all |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1_2024-25 | model_only | 0.6756 | 0.2419 | 0.0243 | 0.729 | 21299 | -0.0510 | -0.1051 |
| F1_2024-25 | market_only | 0.6677 | 0.2385 | 0.0050 | 1.094 | 0 | nan | -0.1051 |
| F1_2024-25 | challenger_only | 0.6929 | 0.2497 | 0.0293 | 0.515 | 22087 | -0.1524 | -0.1051 |
| F1_2024-25 | naive_logit | 0.6700 | 0.2392 | 0.0135 | 1.425 | 10855 | -0.1236 | -0.1051 |
| F1_2024-25 | naive_product | 0.6711 | 0.2396 | 0.0152 | 1.484 | 8886 | -0.1207 | -0.1051 |
| F1_2024-25 | dep_adj | 0.6753 | 0.2417 | 0.0228 | 0.745 | 21000 | -0.0507 | -0.1051 |
| F1_2024-25 | dep_gls | 0.6753 | 0.2417 | 0.0228 | 0.745 | 21005 | -0.0506 | -0.1051 |
| F2_2025-26 | model_only | 0.6798 | 0.2436 | 0.0277 | 0.654 | 21292 | -0.0497 | -0.1040 |
| F2_2025-26 | market_only | 0.6716 | 0.2403 | 0.0042 | 1.096 | 0 | nan | -0.1040 |
| F2_2025-26 | challenger_only | 0.6931 | 0.2499 | 0.0191 | 0.498 | 19074 | -0.1603 | -0.1040 |
| F2_2025-26 | naive_logit | 0.6735 | 0.2409 | 0.0113 | 1.337 | 9408 | -0.1300 | -0.1040 |
| F2_2025-26 | naive_product | 0.6744 | 0.2412 | 0.0128 | 1.404 | 7791 | -0.1233 | -0.1040 |
| F2_2025-26 | dep_adj | 0.6710 | 0.2400 | 0.0047 | 1.061 | 2924 | -0.0450 | -0.1040 |
| F2_2025-26 | dep_gls | 0.6710 | 0.2400 | 0.0046 | 1.062 | 2856 | -0.0443 | -0.1040 |
| F3_2026-27_YTD | model_only | 0.5072 | 0.1669 | 0.0103 | 0.890 | 19364 | -0.0495 | -0.0397 |
| F3_2026-27_YTD | market_only | 0.4787 | 0.1556 | 0.0148 | 0.878 | 0 | nan | -0.0397 |
| F3_2026-27_YTD | challenger_only | 0.6938 | 0.2503 | 0.2553 | -8.200 | 4625 | -0.0725 | -0.0397 |
| F3_2026-27_YTD | naive_logit | 0.4949 | 0.1617 | 0.0551 | 1.516 | 7504 | -0.0673 | -0.0397 |
| F3_2026-27_YTD | naive_product | 0.5274 | 0.1722 | 0.1047 | 2.350 | 6615 | -0.0668 | -0.0397 |
| F3_2026-27_YTD | dep_adj | 0.4788 | 0.1562 | 0.0160 | 0.955 | 11474 | -0.0548 | -0.0397 |
| F3_2026-27_YTD | dep_gls | 0.4788 | 0.1562 | 0.0160 | 0.954 | 11417 | -0.0544 | -0.0397 |

## dep_adj vs naive_logit: paired differences with clustered 95% CIs

| fold | subset | n | d_log_loss [CI date] | d_ECE | d_ROI [CI date] |
|---|---|---:|---|---:|---|
| F1_2024-25 | all | 118136 | 0.0053 [0.0036, 0.0070] | 0.0093 | 0.0729 [0.0440, 0.0995] |
| F1_2024-25 | NCAAB | 34342 | 0.0163 [0.0127, 0.0202] | 0.0329 | 0.1347 [0.0979, 0.1733] |
| F1_2024-25 | p90 | 904 | -0.0186 [-0.0430, 0.0065] | -0.0524 | 0.3451 [-0.3237, 1.0060] |
| F2_2025-26 | all | 116696 | -0.0025 [-0.0031, -0.0019] | -0.0066 | 0.0850 [0.0467, 0.1252] |
| F2_2025-26 | NCAAB | 33944 | -0.0064 [-0.0081, -0.0050] | -0.0105 | 0.0920 [0.0538, 0.1257] |
| F2_2025-26 | p90 | 1029 | -0.0251 [-0.0343, -0.0161] | -0.0442 | 0.2598 [-0.1108, 0.5099] |
| F3_2026-27_YTD | all | 57949 | -0.0162 [-0.0193, -0.0134] | -0.0391 | 0.0125 [-0.0085, 0.0293] |
| F3_2026-27_YTD | NCAAB | 50135 | -0.0167 [-0.0201, -0.0132] | -0.0368 | 0.0120 [-0.0080, 0.0299] |
| F3_2026-27_YTD | p90 | 12362 | -0.0116 [-0.0183, -0.0042] | -0.0292 | 0.0378 [-0.0366, 0.1143] |

## Pre-registered gate and verdict

- **F1_2024-25**: log_loss improvement significant=False, ECE not worse=False, ROI not lower=True -> pass=False (dLL 0.0053, dECE 0.0093, dROI 0.0729).
- **F2_2025-26**: log_loss improvement significant=True, ECE not worse=True, ROI not lower=True -> pass=True (dLL -0.0025, dECE -0.0066, dROI 0.0850).

**Verdict: NO EDGE.** Gate pass across F1 and F2 = False.

### Multiplicity

Tests with p-values: m=27 (d_log_loss, d_ece, d_roi for dep_adj vs naive_logit across folds and subsets). BH q<=0.05: 17; Holm q<=0.05: 16. The F2/F3 overall log-loss improvements survive Holm (q=0.018 each).

### Gate check

Pre-registered gate: in BOTH F1 and F2 overall, dep_adj must (i) lower log-loss vs naive_logit with date-clustered 95% CI upper < 0, (ii) not worsen ECE (dECE <= 0), and (iii) not lower post-fee selected ROI (dROI >= 0).

## Caveats and limitations

- F1/F2 use historical proxy asks (consensus/book contract), not executable Kalshi asks; only F3 (2026-27 YTD) uses real asks.
- The no-market challenger has sparse non-market features for NCAAB (no prior column; no lineup availability) and missing lineup features for forward rows; it is fit with train-only imputation and missing flags.
- Lineup availability comes from fbq014_legs game-level aggregates; NCAAB has zero coverage. This study cannot test NCAAB lineup availability.
- The canonical panel is game-level/prop legs from existing files (no direct odds_hist.db join was needed); 90%+ subset uses p_model>=0.90.
- Multiple comparisons: BH/Holm q-values are reported in the JSON test table; the gate uses date-clustered CIs on the pre-registered overall comparison.

## Artifacts

- `gh004_xres_009_evidence_dependence_adjusted_fu.py` (this study)
- `gh004_xres_009_evidence_dependence_adjusted_fu.json` (all metrics, weights, covariance, tests)
- `gh004_xres_009_evidence_dependence_adjusted_fu.md` (this report)
