# Round 034 PREREG — does the combo markup rise as the implied combo price approaches Kalshi's $0.001 floor? Effect on 500x/1000x paper payouts (paper)
Written Dec 16 2026 ~1:22 AM PT, before any floor-related fit. A coverage check ran first, and it printed geo-mean markup by implied-price bin (descriptive, no fit): implied <= 0.0005 geoM 2.77 (n 18), 0.0005–0.001 2.08 (28), 0.001–0.002 1.63 (24), 0.002–0.005 1.42 (37). So the direction was visible before the prereg; the fit, controls and re-pricing were not run. Also seen: 13 fills have price ex-fee below $0.001 (min 0.00063), so the recorded ex-fee price is not strictly floored at $0.001. Paper only: no fetches, quotes, previews, orders, sells or messages; no recorder or capture touched. Dec 15 and the frozen round-028 rule not scored. Blaine's 500x/1000x targets are ideas being tested, not rules.

## Data (read-only)
round_033/fills_sides.csv (the 236 round-021 fills with legs, maxgame, pairs, M, price ex-fee px, implied price = product of leg asks). round_031/tickets.csv for paper stacks (G2@250/500/1000, G3@1000). No other DBs opened.

## Definitions
- implied price q = product of placement leg asks; floor distance FD = max(0, −ln(q / 0.001)) (0 when q >= 0.001; larger = closer to / past the floor).
- Near-floor flag: q < 0.002 (secondary).

## Fits (OLS of log M; date-clustered bootstrap 2,000, seed 3434)
- F032 (round 032 best-supported): 1 + legs + maxgame + hasNHL + pairs.
- **F034 (primary): F032 + FD.** Call: FLOOR EFFECT if FD coefficient CI lower > 0; LOWER NEAR FLOOR if CI upper < 0; else NO CLEAR FLOOR EFFECT.
- Secondary: F032 + near-floor flag; FD coefficient on fills with q < 0.005 only.
- Mechanical check: share of fills with px <= 0.001 where q < 0.001 (the floor forces M >= 0.001/q).

## Re-pricing
For each paper ticket: M = exp(F034 intercept + legs·legs + maxgame·maxgame + hasNHL + pairs·npairs + FD·FD_ticket), FD_ticket from the ticket's implied price Π asks (before markup). Price = max(Π asks · M, 0.001) (the floor applies to what the buyer pays); payout = min(1/price, 1000). Report R_adj = hits / Σ(1/payout) with date-clustered CI for G2 250x/500x/1000x and G3@1000x, next to round-032 pricing computed the same way (with the $0.001 floor on price). Sensitivity: FD coefficient CI bounds. Also report the share of tickets whose price is pinned at $0.001.

## Comparison log
G3@1000x − G2@500x paired $1 P&L (both built; per attempt with unbuilt = $0) under round-032 and F034 pricing.

## Not a promotion
Exposed only. No live ticket change regardless of result.
