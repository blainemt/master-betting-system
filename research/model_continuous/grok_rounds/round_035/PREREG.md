# Round 035 PREREG — separate the mechanical $0.001 floor from maker pricing in real combo fills; re-price 1000x NHL stacks with the mechanical floor only vs round 034's floor-distance fit; audit the 13 fills priced below $0.001 (paper)
Written Dec 16 2026 ~1:24 AM PT, before any censored fit or mechanical-floor re-pricing. Before writing, the 13 fills priced below $0.001 were listed with their recorded fields (an artifact check, no model fit): each has a recorded yes_price of $0.0006–$0.0009 equal to cost/contracts, with fees recorded separately. Paper only: no fetches, quotes, previews, orders, sells or messages; no recorder or capture touched. Dec 15 and the frozen round-028 rule not scored. A weak 1000x price is a pricing and leg-selection problem to solve, not evidence that big parlays don't work.

## Data (read-only)
round_033/fills_sides.csv (236 round-021 fills); data/real_kalshi_combos.jsonl for the below-$0.001 audit; round_031/tickets.csv for paper stacks. No other DBs opened.

## Models
- **Censored (Tobit-style) fit:** dependent variable y = ln(px). A fill is left-censored at c = ln(0.001) if px <= 0.001 (the floor hides the maker's unfloored price). Latent model: y* = a + b·legs + c·maxgame + d·hasNHL + e·pairs + ln(q) + ε, ε ~ N(0, σ²), fitted by maximum likelihood. The coefficient on ln(q) is free (not fixed at 1). Date-clustered bootstrap 2,000 (seed 3535) for CIs; failed bootstrap fits dropped.
- **Mechanical-floor model:** M_base from the round-032 OLS fit on fills with px > 0.001 only (unfloored fills). Price = max(0.001, M_base × q).
- Compare maker markup: censored-model predicted M_base vs round-034 floor-distance fit.

## Artifact audit (13 fills px < $0.001)
For each: recorded yes_price, cost, contracts, fees, stake, mode, source, date. Fractional contracts? Fees included in cost? Is cost/contracts consistent with yes_price? Summarize by date and source.

## Re-pricing
For G2 1000x and G3@1000x (also G2 250x/500x for reference):
- MECH: price = max(0.001, M_base × q), M_base from unfloored fills (round-032 form).
- CENS: maker price from the censored model, then price = max(0.001, maker price).
- R034: round-034 floor-distance fit (price = q × M_FD, floored at 0.001).
- R032: round-032 fit, no floor term.
Payout = min(1/price, 1000). R_adj = hits / Σ(1/payout), date-clustered CI. Also the share of tickets pinned at $0.001.

## Not a promotion
Exposed only. No live ticket change regardless of result.
