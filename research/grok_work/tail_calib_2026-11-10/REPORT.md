# Deep-line (tail) calibration, model vs market — NBA props Nov 5 + Nov 9, yes side, one row per ticker (Grok Bot ~10:30 PT)
Pre-stated: "model tails overconfident" only if model log loss is worse than market in the p≥0.85 / p≤0.15 bucket on BOTH dates, pooled game-clustered CI excluding 0.

| bucket | n (games) | model LL | market LL | Δ (model−mkt), pooled CI |
|---|---|---|---|---|
| tail Nov 5 | 141 (2) | 0.224 | 0.235 | −0.011 |
| tail Nov 9 | 449 (8) | 0.326 | 0.318 | +0.008 |
| tail pooled | 590 (10) | 0.301 | 0.298 | +0.003 (−0.027..+0.050) |
| mid pooled | 1454 (10) | 0.613 | 0.592 | +0.021 (+0.002..+0.043) |

Result: tails NOT overconfident (criterion fails); the model's deficit vs market is in the middle range (15–85%), which is where it is reliably worse.
High-p overs (model ≥0.85, n=146): hit 91.8% vs model 91.1% vs no-vig market 83.8%. Looks like market under-pricing, but at the actual ask
it is no edge: Nov 5 ask 0.931 vs hit 0.885 (−4.7¢/contract), Nov 9 ask 0.926 vs hit 0.925 (−0.1¢). The low no-vig mid is a wide-spread artifact.
No promotion; no bets. Implication: selected-leg losses (10:00 note) come from the mid-range/selection, not deep alts. NEXT: when grading Nov 10,
split model-vs-market by this same bucket to see if the mid-range gap persists on a third date.
