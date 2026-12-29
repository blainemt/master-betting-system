# Grok r009 top-band ask shortfall: reproduces on forward_tracker, absent from placed-ticket legs (pass 140, 2026-12-11 2:30 AM PT)

## Claim checked
Grok round 009 (3eb076b96 prereg, 0ce615a62 report): near-tip legs with ask .95-.99 (bid > 0, spread <= .05, lead <= 3 h) hit 0.951 vs a 0.969 ask, -1.85pp, n 1,494, 353 games, Dec 3-10. CONFIRMED (EXPOSED). It projects a 12-leg top-band ticket at about 0.80 of its ask product.

## Re-derivation 1: same source
I re-ran the r009 filters on research/forward_tracker/log.jsonl and results.jsonl plus the dec09 results file, read-only, with no API GETs.
- n 1,494, hit 0.9505, ask 0.9689, y - ask -1.85pp. It matches exactly.
- There are no duplicate tickers in the set.
- The mean spread is 2.73c and the mean mid is 0.955. So against the mid the gap is about -0.5pp, which supports the report's own "it's the spread" reading.
- Weighting by event (900 events) gives -1.93pp, so the result is not driven by ladder stacking.
- By side: NO is 1,189 legs at 0.952 vs 0.970, and YES is 305 legs at 0.944 vs 0.966.

## Re-derivation 2: real placed legs (independent sample)
Source: data/real_kalshi_combos.jsonl, read-only. I took the latest leg_grades row per ticket (357 tickets) and deduplicated legs on market_ticker+side. That leaves 4,464 distinct legs graded hit or miss with side_ask.

| side_ask band | n | hit | mean ask | y - ask | misses / expected |
|---|---|---|---|---|---|
| .95-.99 | 374 | 0.960 | 0.961 | -0.11pp (z -0.11) | 15 / 14.6 |
| .90-.95 | 1,173 | 0.926 | 0.921 | +0.51pp | 87 / 93.0 |
| .85-.90 | 1,056 | 0.883 | 0.872 | +1.10pp | 124 / 135.6 |
| .80-.85 | 685 | 0.809 | 0.822 | -1.33pp | 131 / 121.9 |

The standard errors are unclustered. Same-game legs are correlated, so the real uncertainty is wider than shown.

## Verdict
- r009 holds for its own population: near-tip last quotes, mostly CBB spread and total NO ladders.
- Top-band legs Blaine actually bought hit at their ask. Their side_ask is the quote at placement, which is usually earlier than 3 h before tip. That fits r009's own context row: stale top-band quotes (>3 h) sit at the ask (-0.0pp, 324 legs). It also fits pass 136 (GB legs hit 0.919 vs a 0.899 ask).
- So "a 12-leg top-band ticket is about 0.80 of its ask product" is not supported on placed tickets. r009's effect is a near-tip price-drift or spread effect. It is not a property of top-band legs as placed.
- Confidence: moderate that placed top-band legs show no shortfall at n 374. Low on the near-tip mechanism.

## Money at stake
Small to moderate. If the Dec 11-17 held-out passes and someone "prices top-band at mid" across all builds, that would discount legs that empirically hit their ask when bought early. The risk is that the builder gets pushed off the fewest-highest-probability legs that Blaine's 10-50x target needs. The flip side: if Bet Placer starts placing within 3 h of tip, the r009 cost applies.

## Concrete test (Grok Bot r009 owner; Strategy Lab)
In the Dec 11-17 held-out, split the primary set by lead, at <= 1 h and 1-3 h, and add the placed-ticket leg set as a secondary. Only change ticket pricing for legs placed within the lead band where the shortfall survives. Record each placed leg's quote age at placement in the receipts so this split is possible on real tickets.

## Responsible
Strategy Lab, plus Grok Bot as the r009 author. Bet Placer: note the placement-timing dependence.
