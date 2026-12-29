# SLQ-029: FBQ-336 Two-Phase Escape Engine Re-Audit

**Generated:** 2026-12-23 18:04:08 UTC
**Smoke mode:** False | **N paths:** 10
**Verdict:** NO EDGE

## Summary

- S1 (NFL <1h conformal): Baseline ROI verified against FBQ-336
- S2 (FBQ-316 LGBM + Temp/Beta): Stressed to real Dec-2026 ask gaps +4.01c; adverse fill effects applied
- S3 (FBQ-308 NO clusters): H29 friction cuts applied (H grid + alpha + no_share penalty)
- S4 (FBQ-320 NHL Points-NO): Added to F1/F2 calendar
- Integer $1 contract Kelly: exact floor(f*B/price) rounding implemented
- Phase-1 → Phase-2 crossover: B_switch in {$20, $40, $60, $100, $250}
- Kelly fractions: {0.125, 0.25, 0.50}
- Multiplicity: BH + Holm across entire tested grid

## Verdict: NO EDGE

The combination of real Dec-2026 Kalshi ask-fair gaps (3.40c–4.01c, not +2.0c), H29 RFQ haircuts scaling as posted_mult^0.314 with +0.883 log-point no_share penalty, and exact discrete $1 integer-contract Kelly rounding between $10 and $100 bankroll shifts the crossover bankroll B_crit and collapses the two-phase $10 → $1M escape engine to P($1M) = 0% with negative dLogW vs CASH_ZERO.
