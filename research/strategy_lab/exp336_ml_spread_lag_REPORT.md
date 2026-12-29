# Exp 336 — Kalshi moneyline shock to stale alternate-spread rungs — 6:28 PM PT Dec 26 2026

**Strongest counterargument:** The locked rule produced only 3 out-of-sample trades on each primary side. Three winning NO trades cannot establish an edge, and both primary cells had negative average net closing-line value.

**Verdict: INCONCLUSIVE / TOO SHORT. No winner and no forward ledger.** High confidence that this run does not establish an edge; low confidence about the true profitability of the underlying lag hypothesis.

Spec: exp336_ml_spread_lag_spec.json, SHA-256 60d64ed6d72240cabbf8e205f0fec4461fab314eeb060e654603539ce5cf179d, locked before running. Paper only.

## Data and design
- Loaded 957,624 moneyline and spread quote rows for Dec 3–25, 2026; 692,812 valid pregame rows; 0 post-tip rows dropped. Built 461,342 spread transitions.
- Training: Dec 3–11. Chronological OOS: Dec 12–25. Transmission coefficients were refit daily using only earlier dates. YES and NO were evaluated separately, with at most one trade per game per cell.
- All selected trades had finalized binary settlements. Four missing tickers were checked through public Kalshi GET, with 0 fetch errors.
- Signal funnel across both sides (counts only): 293,934 transitions with asks in 0.20–0.90; 998 transitions across 49 games had a moneyline move of at least 3c; 23 transitions across 9 games also had at least 2c residual lag; 10 transitions across 5 games remained after the fee-adjusted edge requirement.

## OOS results
One contract per trade. Costs include the conservative rounded-up taker fee. ROI confidence intervals are in percentage points; C07 and C08 are net closing-line value in cents.

| Cell | n | Days | Cost | Profit | Result | Date 95% CI | Game 95% CI | BH q | Holm p |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|
| C01 | 3 | 2 | $1.01 | -$0.01 | -0.99% | [-100.00, +75.44] | [-100.00, +194.12] | 1.000 | 1.000 |
| C02 | 3 | 2 | $2.06 | +$0.94 | +45.63% | [+13.64, +69.49] | [+13.64, +69.49] | 0.003 | 0.010 |
| C03 | 0 | 0 | — | — | — | — | — | 1.000 | 1.000 |
| C04 | 2 | 1 | $1.18 | +$0.82 | +69.49% | — | [+69.49, +69.49] | 1.000 | 1.000 |
| C05 | 3 | 2 | $0.73 | +$0.27 | +36.99% | [-100.00, +75.44] | [-100.00, +194.12] | 1.000 | 1.000 |
| C06 | 0 | 0 | — | — | — | — | — | 1.000 | 1.000 |
| C07 | 3 | 2 | $1.01 | -$0.01 | -0.33c | [-0.75, +0.50] | [-4.00, +2.50] | 1.000 | 1.000 |
| C08 | 3 | 2 | $2.06 | +$0.94 | -1.00c | [-3.00, +3.00] | [-8.00, +3.00] | 1.000 | 1.000 |
| S01_yes_ml2_lag1 | 5 | 4 | $2.29 | -$0.29 | -12.66% | [-100.00, +63.93] | [-100.00, +90.11] | 1.000 | 1.000 |
| S02_yes_ml2_lag3 | 3 | 3 | $1.30 | -$1.30 | -100.00% | [-100.00, -100.00] | [-100.00, -100.00] | 0.003 | 0.010 |
| S03_yes_ml3_lag1 | 3 | 2 | $1.01 | -$0.01 | -0.99% | [-100.00, +75.44] | [-100.00, +194.12] | 1.000 | 1.000 |
| S04_yes_ml3_lag3 | 2 | 2 | $0.67 | -$0.67 | -100.00% | [-100.00, -100.00] | [-100.00, -100.00] | 0.003 | 0.010 |
| S05_yes_ml4_lag1 | 1 | 1 | $0.23 | -$0.23 | -100.00% | — | — | 1.000 | 1.000 |
| S06_yes_ml4_lag3 | 1 | 1 | $0.23 | -$0.23 | -100.00% | — | — | 1.000 | 1.000 |
| S07_no_ml2_lag1 | 6 | 3 | $4.51 | +$0.49 | +10.86% | [-100.00, +48.51] | [-33.48, +47.06] | 1.000 | 1.000 |
| S08_no_ml2_lag3 | 1 | 1 | $0.59 | +$0.41 | +69.49% | — | — | 1.000 | 1.000 |
| S09_no_ml3_lag1 | 5 | 2 | $3.81 | +$1.19 | +31.23% | [+11.73, +48.51] | [+13.90, +56.25] | 0.067 | 0.229 |
| S10_no_ml3_lag3 | 1 | 1 | $0.59 | +$0.41 | +69.49% | — | — | 1.000 | 1.000 |
| S11_no_ml4_lag1 | 3 | 2 | $2.38 | +$0.62 | +26.05% | [+11.73, +69.49] | [+9.89, +69.49] | 1.000 | 1.000 |
| S12_no_ml4_lag3 | 1 | 1 | $0.59 | +$0.41 | +69.49% | — | — | 1.000 | 1.000 |

C01/C02: immediate YES/NO. C03/C04: delayed next-snapshot YES/NO. C05/C06: cheap 0.10–0.35 YES/NO. C07/C08: net closing-line value of C01/C02. S01–S12: V-308a specification curve.

## Statistical caveat
The preregistered bootstrap is degenerate with very small samples. C02 won 3 of 3 trades, producing a narrow bootstrap interval and nominal significance. This is not credible evidence. Supplementary check: with a null win probability equal to C02's mean all-in cost of 0.6867, the probability of 3 wins in 3 trades is 0.324. The exact 95% interval for a 3/3 win rate is [0.292, 1.000].

## Specification curve and decision
- V-308a: 6/12 specifications positive (50.0%), 2/12 with date-clustered CI above zero (16.7%). FAIL (requires 75% and 25%).
- Training period had 0 primary YES and 0 primary NO trades.
- No cell reached 14 OOS trading days. eval_set/grade.py was not run because no candidate qualified and its fixed evaluation cases do not contain this cross-market signal.
- The preregistered kill rule (both primary ROIs <= 0) did not trigger because C02 was positive. C02 is a tiny-sample observation and is not promoted.
- Multiplicity: 8 formal cells + 12 specification-curve cells = 20.
