# SLQ-006 — Split/staged tickets vs mega-combo under date-latent correlation

**Verdict: NO EDGE. Overall confidence: moderate.**

## Strongest counterargument
FBQ-048’s typical pooled date rho is about 0.03. At K=10, the equal-marginal copula lift is small relative to observed RFQ execution haircuts; the FBQ-017 fill/fair retained fractions are far below 1. The 2026–27 estimate is a short partial-season shift, not a persistence result. Correlation is a calibration adjustment, not evidence that a combo is mispriced.

## Full-season primary evidence available
The existing FBQ-062 walk-forward is the relevant historical replay: 2023–24 → 2024–25 (129 slate-days) and 2023–24 + 2024–25 → 2025–26 (126 slate-days), zero gid overlap. It selected legs by a train-fit model, generated mega / round-robin tickets and included cent-rounded taker fees. The historical prices are book/consensus/translated proxies. It did not apply observed RFQ fill/fair drag.

| Fold | Architecture | K | k | Markup | n tickets | n days | ROI post-fee | Date-cluster 95% CI | Holm p (legacy family) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | staged | — | — | 0% | 128 | 128 | -1.000 | [-1.000, -1.000] | 1 |
| F1 | mega | 6 | — | 0% | 129 | 129 | -1.000 | [-1.000, -1.000] | 1 |
| F1 | rr2 | 6 | 2 | 0% | 1935 | 129 | -0.239 | [-0.412, -0.063] | 1 |
| F1 | rr3 | 6 | 3 | 0% | 2580 | 129 | -0.315 | [-0.611, -0.005] | 1 |
| F1 | rr4 | 6 | 4 | 0% | 1935 | 129 | -0.490 | [-0.832, -0.115] | 1 |
| F1 | mega | 10 | — | 0% | 129 | 129 | -1.000 | [-1.000, -1.000] | 1 |
| F1 | rr2 | 10 | 2 | 0% | 5805 | 129 | -0.172 | [-0.304, -0.059] | 1 |
| F1 | rr3 | 10 | 3 | 0% | 15480 | 129 | -0.256 | [-0.431, -0.077] | 1 |
| F1 | rr4 | 10 | 4 | 0% | 27090 | 129 | -0.454 | [-0.644, -0.245] | 1 |
| F2 | staged | — | — | 0% | 125 | 125 | 1.437 | [0.689, 2.191] | 0.3477 |
| F2 | mega | 6 | — | 0% | 126 | 126 | 0.481 | [-0.225, 1.245] | 1 |
| F2 | rr2 | 6 | 2 | 0% | 1890 | 126 | 0.210 | [0.115, 0.311] | 0.3477 |
| F2 | rr3 | 6 | 3 | 0% | 2520 | 126 | 0.350 | [0.168, 0.525] | 0.3477 |
| F2 | rr4 | 6 | 4 | 0% | 1890 | 126 | 0.491 | [0.206, 0.795] | 0.3477 |
| F2 | mega | 10 | — | 0% | 126 | 126 | 0.313 | [-1.000, 1.793] | 1 |
| F2 | rr2 | 10 | 2 | 0% | 5670 | 126 | 0.148 | [0.062, 0.238] | 0.3477 |
| F2 | rr3 | 10 | 3 | 0% | 15120 | 126 | 0.254 | [0.103, 0.403] | 0.3477 |
| F2 | rr4 | 10 | 4 | 0% | 26460 | 126 | 0.376 | [0.161, 0.601] | 0.3477 |

These are **existing FBQ-062 figures**, not an SLQ-006 rerun. They are included to anchor the counterfactual and must not be read as meeting the requested architecture/sensitivity family.

## Real-ticket pricing evidence
The available executed-fill export yields a proxy regression with n=172 tickets across 18 dates (2026-10-28 to 2026-12-16). The response is executed fill price; the product regressor uses a geometric per-leg ask proxy; rho is fixed at 0.0257 from prior-season FBQ-048 fit. This is not the requested quote-fair regression. The exact test is **not identified** from the derived export, and this forward-only slice cannot support EDGE.

| Proxy regression coefficient | Estimate | Date-cluster bootstrap 95% CI | p (bootstrap) | q BH | q Holm |
|---|---:|---:|---:|---:|---:|
| log(product ask proxy) | 1.120 | [0.856, 1.307] | 0.0020 | 0.0040 | 0.0040 |
| log(copula/product) uplift proxy | 1.666 | [0.355, 2.451] | 0.0160 | 0.0160 | 0.0160 |

These slopes are a proxy association only: the dependent variable is execution price, not quote fair; the leg-product input is imputed geometrically; the slice is 18 dates. Do not interpret the positive uplift coefficient as evidence that makers price the copula correctly or incorrectly.

## Correlation lift and drag sensitivity
For equal 90% leg marginals, examples of relative joint-probability uplift:

| Season estimate | rho | K=4 | K=6 | K=10 | K=20 |
|---|---:|---:|---:|---:|---:|
| 2024-25 pooled OOS | 0.0312 | 0.7% | 1.8% | 5.2% | 22.1% |
| 2025-26 pooled OOS | 0.0262 | 0.6% | 1.5% | 4.4% | 18.6% |
| 2026-27 pooled OOS | 0.1466 | 3.5% | 8.3% | 23.2% | 97.2% |

FBQ-017’s fill/fair ratio percentiles are retained-fair factors, not universal realized ROI deductions. Mechanical proportional-drag sensitivity is included in the JSON and is explicitly not treated as an observed architecture return. Real RFQ evidence starts 2026-10-21 and is forward-only.

## Multiplicity, inference, and limits
FBQ-062 used 1,000 date-block bootstrap draws for its legacy architecture estimates and reports family BH/Holm adjustments. The new SLQ-006 architecture × K × k × rho × drag family cannot be assigned valid p/q values from summary outputs: per-variant selected-slate arrays are not available. No SLQ-006-wide adjusted significance claim is made. Any legacy slice with fewer than 14 days is TOO SHORT; the FBQ-062 historical F1/F2 slices each exceed that threshold. The 2026-27 partial-season date-rho slice has 27 dates but does not prove persistence.

## Requested cells not established
- K=4 and K=20 full-season architecture replay; k=5 disjoint tickets; staged rollover replay using game-start order with empirical fill/fair pricing.
- Exact real-ticket quote-vs-copula regression with a matched per-leg ask vector and quoted fair.
- Full-season 2026–27 YTD architecture comparison, plus game/date-clustered inference and BH/Holm over the complete SLQ-006 sensitivity family.

## Verdict
**NO EDGE.** No architecture rule has demonstrated positive, drag-adjusted OOS ROI in every season fold with a CI excluding zero and family-wise Holm survival. In the legacy equal-stake replay, F1 K=6 mega, staged, RR3 and RR4 are outperformed by RR2; F1 K=10 RR2/RR3/RR4 are outperformed by mega. In F2 K=6, the split variants are outperformed by mega/staged, while at F2 K=10 the best split sizes outperform mega/RR2. These are historical proxy-price comparisons before empirical RFQ haircut, not robust dominance after drag. No architecture is globally dominant; singles remain the lower-friction benchmark. Do not label split/staged tickets a deployable fix from this record.

### Artifact notes
- Canonical prediction file: `slq006_ticket_preds.csv` (30600 rows; source FBQ-062 RR3/K10 F1+F2 tickets).
- Frozen evaluator (`slq006_frozen_eval.json`) reports contract-weighted one-contract ROI post-fee 17.32% with a gid-cluster 95% CI [10.43%, 24.89%]. This is not the FBQ-062 equal-total-stake-per-slate estimand (RR3/K10 equal-stake ROI -25.76% pooled; date CI [5.04%, 29.46%] in its legacy output), and its historical prices are non-executable proxies. The divergence is why neither number is promoted as evidence of edge.
- JSON contains the full available legacy result table, date-rho uplift grid, proxy regression details, sensitivity cells, and explicit missing-cell declarations.
