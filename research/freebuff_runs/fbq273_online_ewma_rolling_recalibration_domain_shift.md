# FBQ-273 — Online EWMA rolling recalibration under domain shift

**Status: NOT EVALUABLE — required frozen predictions are unavailable.** No EWMA estimates or candidate-vs-baseline metrics are reported. This is not a finding of no edge.

## Audit result

FBQ-273 requires the same frozen Stage-1 logits/FBQ-220 stack probabilities for each settled historical row and each forward row, so the static prior and online recalibrator can be compared on identical rows. The FBQ-249 JSON contains aggregate scores, fitted parameters, and tests, but no row-level predictions. Its report says the raw prediction CSVs were deleted after evaluation; its script confirms temporary variant predictions are removed.

The listed parlay files do not provide a valid replacement:

| Source | Rows | Available model score | Completeness / provenance |
|---|---:|---|---|
| `fs_parlay_legs.parquet` | 949,971 | `f_p_model` | 68,286 non-null; 881,685 null. All 282,345 rows in 2023–24 are null; the observed non-null values are on `book_game_contract` rows and are not the FBQ-249 four-family stack. |
| `fs_parlay_forward_legs.parquet` | 59,814 | `f_p_model` | 59,042 non-null; 772 null. The existing research record does not verify its upstream model provenance or equivalence to the FBQ-249 Stage-1 stack. |
| FBQ-249 JSON | — | aggregate metrics and calibrator parameters | No prediction vectors or per-row logits. |

Additional existing scored parquet files contain `p_prior` and several individual model columns, but do not contain the FBQ-249 four-family stack logits across all folds and F3. Substituting these signals would change the prediction model and invalidate the requested static-baseline comparison. No model was retrained, and no mismatched probability field was used as if it were the frozen Stage-1 output.

## Existing FBQ-249 reference values (not an FBQ-273 comparison)

The following are copied from the verified FBQ-249 report for context only. No EWMA output is available to compare against them.

| Slice | Variant | n | Brier | Log-loss | 90–99% ECE |
|---|---|---:|---:|---:|---:|
| F1 2024–25 | Static raw stack | 52,563 | 0.0489 | 0.1978 | 0.0052 |
| F1 2024–25 | Static Platt | 52,563 | 0.0489 | 0.1984 | 0.0075 |
| F1 2024–25 | Static Beta | 52,563 | 0.0489 | 0.1978 | 0.0054 |
| F1 2024–25 | FBQ-249 V5 epistemic shrink | 52,563 | 0.0489 | 0.1981 | 0.0023 |
| F2 2025–26 | Static raw stack | 50,783 | 0.0489 | 0.1979 | 0.0020 |
| F2 2025–26 | Static Platt | 50,783 | 0.0489 | 0.1980 | 0.0025 |
| F2 2025–26 | Static Beta | 50,783 | 0.0489 | 0.1978 | 0.0014 |
| F2 2025–26 | FBQ-249 V5 epistemic shrink | 50,783 | 0.0489 | 0.1980 | 0.0018 |
| F3 Dec 2026 real asks | Static raw stack | 1,709 | 0.0824 | 0.3070 | 0.0206 |
| F3 Dec 2026 real asks | Static Platt | 1,709 | 0.0824 | 0.3069 | 0.0192 |
| F3 Dec 2026 real asks | Static Beta | 1,709 | 0.0825 | 0.3076 | 0.0196 |
| F3 Dec 2026 real asks | FBQ-249 V5 epistemic shrink | 1,709 | 0.0824 | 0.3072 | 0.0181 |

## Evaluation and gate

The intended daily causal update (`date < d`), half-life and shrinkage grid, full-season F1/F2 and 2026–27 YTD evaluation, early-season 30-day slices, December forward check, date/game clustered bootstrap intervals (B≥1,000), and BH/Holm correction were **not run**. There are no FBQ-273 p-values, confidence intervals, EWMA metrics, or deployment-gate results. Fees were not evaluated.

**Conclusion: not evaluable.** The 30% F3 tail-ECE reduction threshold, log-loss significance, and full-season Brier non-degradation conditions remain untested. The historical FBQ-249 scores above are reference results, not evidence that an EWMA update would help or hurt.

## Input needed to run the preregistered comparison

Provide a compact row-level prediction table created from the original frozen FBQ-220 model, with one row per scored leg and at least: `date`, `gid`, `season`, `fold`, `outcome`, frozen stack probability/logit, and the same static Platt/Beta baseline predictions (or sufficient train-only OOF logits to reproduce them). It must include 2023–24 training outcomes, F1 and F2 tests, and matching model output for the F3 forward rows. Preserve the F3 real-ask outcome and ask fields. This is the data availability blocker; no database was accessed.

## Artifacts

- `fbq273_online_ewma_rolling_recalibration_domain_shift.json` — source audit, verified coverage, existing FBQ-249 reference metrics, and explicit non-evaluation status.
- `fbq273_online_ewma_rolling_recalibration_domain_shift.md` — this report.
