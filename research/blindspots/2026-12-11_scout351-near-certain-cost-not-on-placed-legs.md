# Scout 351's near-certain leg cost does not reproduce on real placed legs

Pass 150, 2026-12-11, 9:40 PM PT. Responsible: Strategy Lab (and Model Researcher, before either uses scout 351 for leg selection).

## Claim tested
Scout 351 (a2138efaf, research/web_scout/scout351_near_certain_legs.out.txt) says Kalshi near-certain legs cost the most per leg. Its numbers: ask 0.95-0.98 gives hit-ask-fee -1.85c and log(hit/ask) -0.0165 per leg; ask 0.98-1.00 gives -2.52c and -0.0248 per leg. Its universe is forward-tracker legs <=3h before tip with book width <=6c, Dec 3-10. Its parlay view also assumes "Kalshi combos priced off asks".

## Evidence (independent re-derivation on real tickets)
Source: the latest leg_grades row per ticket in data/real_kalshi_combos.jsonl (375 settled tickets), read-only. I deduped legs by (market_ticker, side) and kept the first placement-time side_ask, which leaves 4,597 unique legs. hit/miss only; void and unfinalized excluded.

| side_ask band | n | hit | ask | hit-ask | se (date-clustered) | log(hit/ask)/leg |
|---|---|---|---|---|---|---|
| <0.80 | 1171 | 69.3 | 68.8 | +0.43c | 1.41 | +0.0062 |
| 0.80-0.90 | 1801 | 85.2 | 85.2 | +0.00c | 0.82 | +0.0000 |
| 0.90-0.95 | 1257 | 92.6 | 92.1 | +0.54c | 0.70 | +0.0059 |
| 0.95-0.98 | 338 | 95.9 | 95.9 | -0.05c | 0.82 | -0.0006 |
| 0.98+ | 30 | 90.0 | 98.4 | -8.43c | 6.64 | -0.0896 |

- On legs Blaine actually bought, 0.95-0.98 is priced right: -0.05c against the scout's -1.85c. Per-instance counts (7,829 legs, repeats included) agree: -0.24c, se 0.94.
- The 0.98+ band agrees with the scout in direction, but n=30 across 7 dates is not evidence.
- So the scout's per-leg cost is a property of the tracker's near-tip, tight-book universe. It does not show up at placement-time asks on placed legs.
- Where real Kalshi tickets lose is the combo price against the product of the leg asks (execution audit c86825f59: GB1650 fill/fair 0.023), not leg miscalibration. The scout's "combos priced off asks" premise is therefore false for the real fills.

## Reproduction
Read the latest leg_grades row per ticker from data/real_kalshi_combos.jsonl. Dedupe by (market_ticker, side), band by side_ask, and compare mean(hit) with mean(side_ask). Cluster the se by the date segment of market_ticker.

## Money at stake
Low to moderate. If Strategy Lab or the builders drop 0.95-0.98 legs on scout 351's say-so, they lose the cheapest high-probability legs, which reach a 10-50x target with the fewest legs, and they gain nothing measurable. The real loss driver, the combo discount, stays untouched.

## Confidence
Moderate. 338 legs in the band, same Dec 3-11 window, different universe and timing from the scout's.

## Concrete test
Strategy Lab: before any leg-band rule based on scout 351, rerun its band table on placed legs (above) and on tracker legs matched to the same market_ticker/side at placement-time lead. Only adopt a 0.95+ penalty if the matched placed-leg diff is below -1c with se under 0.6c.

