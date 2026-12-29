# SLQ-033: FBQ-356 ResNet Ticket Architecture Audit

## Verdict
**NO EDGE / NOT ESTIMABLE FOR THE REQUESTED GATES.** The strongest counterargument is supported by the available executable proxy: real-vig `consensus_main` historical singles are negative before added ask-gap stress. This does not establish a ResNet failure because no gate-specific OOS predictions were retained for this run.

## Guardrails
- ROI uses only `price_source=consensus_main`; `translated_main_fair` rows contribute zero ROI claims.
- No SQLite, live process, trading API, secret, or prediction dump was accessed.
- No maker ROI/EDGE claim is made: `shadow_quotes.db` is absent, so the required fill-conditional adverse-selection simulation cannot run.
- F3 is `TOO SHORT`: the available Dec-2026 panel has 13 dates and is not the required quote-time/results 15+ date, 23k+ leg join.

## Real-Vig Baseline Stress
| Fold | Added ask gap | n | ROI | Bootstrap 95% CI | BH q | Holm q |
|---|---:|---:|---:|---|---:|---:|
| F1 | +0.000 | 50030 | -0.0978 | [-0.0983, -0.0972] | 1.000 | 1.000 |
| F1 | +0.010 | 50030 | -0.1138 | [-0.1142, -0.1132] | 1.000 | 1.000 |
| F1 | +0.020 | 50030 | -0.1292 | [-0.1297, -0.1286] | 1.000 | 1.000 |
| F1 | +0.034 | 50030 | -0.1499 | [-0.1504, -0.1493] | 1.000 | 1.000 |
| F1 | +0.040 | 50030 | -0.1585 | [-0.1589, -0.1579] | 1.000 | 1.000 |
| F2 | +0.000 | 47096 | -0.0976 | [-0.0983, -0.0971] | 1.000 | 1.000 |
| F2 | +0.010 | 47096 | -0.1136 | [-0.1142, -0.1131] | 1.000 | 1.000 |
| F2 | +0.020 | 47096 | -0.1291 | [-0.1296, -0.1286] | 1.000 | 1.000 |
| F2 | +0.034 | 47096 | -0.1498 | [-0.1503, -0.1494] | 1.000 | 1.000 |
| F2 | +0.040 | 47096 | -0.1584 | [-0.1589, -0.1579] | 1.000 | 1.000 |

The zero-gap real-vig baseline is approximately -9.8% in both F1 and F2; at +3.4c it is approximately -15.0%. These are baseline diagnostics, not claims about any neural or LightGBM gate.

## Estimability
- `G_resnet`: not estimable; no retained OOS prediction table.
- `G_lgbm`: not estimable; no retained OOS prediction table.
- `G_agree`: not estimable; no paired ResNet/LightGBM scores.
- `A1` through `A4`: not estimable as gate portfolios; no chronological quote-time ticket join, H29-matched leg records, or maker shadow quotes.
- Discrete `$1` terminal wealth, ruin, Sharpe, and `$1M` probabilities: not estimated for unobserved gates; no fabricated Monte Carlo results.

## Confidence
- Counterargument that real execution costs are a serious obstacle: **high** for the observed real-vig baseline.
- ResNet versus LightGBM agreement-gate conclusion: **unknown**.
- F3 real-ask execution conclusion: **unknown**, and blocked by `TOO SHORT` coverage.
- Maker conclusion: **high confidence that it is untested**, not a profitability claim.

Reproduction: `python3 research/freebuff_runs/slq033_fbq356_resnet_ticket_architecture_epistemic_agreement_discrete_ledger.py`.
