# Round 533 — Pre-registration correction addendum (written before any model scoring)

**Date:** 2026-12-26 PT / after the first leakage-audit pass, before any walk-forward fit or outcome metric.

## What happened

The first run of `score_round533.py` stopped at the pre-scoring leakage audit before fitting any model. The audit flagged 22 features under the PREREG rule "exact-equality rate with `actual`, `over` or any `hit_*` column > 0.50". Inspection of `leakage_audit_pre.json` shows this rule is **miscalibrated for binary and near-saturated features**: a 0/1 feature such as `home` equals the binary outcome `over` on 50.5% of rows by chance, and saturated prior-rate columns (e.g., `prior_hit_yes_6` is 1.0 for most rows because the line-minus-6 cushion is trivial) equal an easy `hit_*` column ~72% of the time. These are not target-game leaks.

## Evidence from the audit (feature vs current-game columns only; no model fit, no outcome performance)

- Max |Pearson correlation| with current-game `actual`: **0.844** (`line`, expected: the market line correlates with the realised stat); next `mean_stat` 0.823, `med_stat` 0.817, `sd_stat` 0.759.
- Max |Pearson correlation| with current-game `min`: **0.613** (`min_mean`), next `pct_min24` 0.608.
- No included feature has |r_actual| > 0.95 or |r_min| > 0.95.
- Max |correlation| with current-game `over` (y) among features: 0.138 (`m_logit`), then 0.071 (`z_mean`). No feature tracks the realised over outcome.
- All flagged exact-match features are binary/low-cardinality or saturated prior rates, with near-zero correlation to `over`.

## Corrected audit rule (replaces the >0.50 exact-equality rule in PREREG.md)

Before fitting, flag a feature only if ANY of:
1. |Pearson correlation| with `actual` > 0.95 or with `min` > 0.95;
2. for a binary (≤2 distinct values) feature: exact equality with `over` or with any `hit_*` column > 0.95 of comparable rows (i.e. the feature literally reproduces a current-game outcome);
3. for a continuous feature: exact equality with `actual` or `min` > 0.99 of rows.

No change to the pre-registered feature list (78 columns), folds, baseline, challenger, hyperparameters, endpoints, bootstrap, Holm family or decision rule. The original stricter-threshold audit output is kept in `leakage_audit_pre.json` for the audit trail; the corrected audit output will be saved in `leakage_audit.json`.
