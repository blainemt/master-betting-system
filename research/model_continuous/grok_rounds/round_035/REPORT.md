# Round 035 — separate the mechanical $0.001 floor from maker pricing; re-price the 1000x NHL stacks; audit the fills priced below $0.001
Paper only. Prereg: PREREG.md, committed d4fe81582 (Dec 16 1:22 AM PT) before any censored fit or mechanical-floor re-pricing. The prereg notes that the 13 fills priced below $0.001 had already been listed with their recorded fields before it was written. Code: run_r035.py (results.txt, results.json, run.log). Post-hoc checks: explore035.py (explore_price.txt; Tobit convergence, uncensored OLS, price-level slope below vs above $0.001), explore_paper.py (explore_paper.txt; paper price distribution), compare035.py (compare035.txt; G3@1000x − G2@500x comparison log). Data: round_033/fills_sides.csv (236 round-021 fills), data/real_kalshi_combos.jsonl for the audit, round_031/tickets.csv for the paper stacks. No fetches, quotes, previews, orders, sells or messages; no recorder or capture touched; snapshots.db, master.db, odds_hist.db and pm.db not opened. Dec 15 and the frozen round-028 rule not scored.

## Counterargument first
- **The "$0.001 floor" may not exist for combos.** 13 of the 236 real fills are priced at $0.00063–$0.0009. If combo prices can go below $0.001, treating fills at or below $0.001 as censored is wrong, and round 034's reading that the near-floor markup rise is "mostly mechanical" loses its mechanism.
- **The censored fit flagged "converged False".** Rechecked post-hoc: Nelder-Mead reports success at the same point with the same negative log-likelihood (78.20056), so the flag comes from the BFGS polish step, not a different optimum.
- **Deviations from prereg:** the censored fit's bootstrap used 400 date resamples, not the 2,000 written in the prereg. All 400 fits were finite.
- **Only 18 fills are at or below $0.001** (5 at exactly $0.001, 13 below). Anything estimated from the near-floor region rests on a small sample.

## Audit: are the 13 fills below $0.001 artifacts? No.
- cost/contracts equals the recorded price in 13/13, and the recorded yes_price matches wherever it is present ($0.0006–$0.0009).
- Fees are recorded as a separate field in 10/13, so the sub-$0.001 price is not a fee-accounting effect.
- 5/13 have fractional contract counts, but their prices are the same kind of exact sub-cent values as the other 8, so fractional contracts don't explain them.
- They come from five sources across Nov 2 – Dec 12: API backfill (Nov 2, 4, 15), Nov 28 mve_rfq parlays (5), the Nov 29 accept, the Dec 10 GB1000 receipt, and the Dec 12 placer.
- **Conclusion:** these look like genuine combo fill prices below $0.001. The data do not support a hard $0.001 minimum on combo prices.

## Censored (Tobit) fit of ln(fill price), 18 fills censored at ln(0.001)
| term | coefficient |
|---|---|
| const | −0.345 [−0.498, −0.202] |
| legs | −0.0021 [−0.0085, +0.0049] |
| maxgame | +0.0431 [+0.0235, +0.0631] |
| hasNHL | +0.1258 [−0.0217, +0.2749] |
| pairs | −0.0187 [−0.0489, −0.0056] |
| **ln(q)** | **+0.894 [+0.854, +0.937]** |
| sigma | +0.331 [+0.273, +0.366] |
- A ln(q) slope of 1 would mean the markup doesn't depend on the price level. The slope is below 1, so the markup rises gradually as the implied price falls. The implied slope of ln M on −ln(q) is about +0.106.
- **Post-hoc uncensored OLS** of ln(px) on all 236 fills (since sub-$0.001 prices are observed, nothing is hidden): ln(q) +0.884 [+0.850, +0.929]. Same conclusion.
- **Post-hoc split:** above $0.001 (218 fills) the slope of ln M on −ln(q) is +0.118 (round 034 found +0.061 with structure terms on a slightly different subset). At or below $0.001 (18 fills) it is +0.827. If every such fill were pinned at a $0.001 floor the slope would be 1. The 18 fills have median observed M 1.82, against a median mechanical floor markup 0.001/q of 2.06 and a median M_base of 1.53 from the unfloored fit. So near-floor fills are marked up more, but not pinned at the floor.

## Mechanical-floor model
M_base is the round-032 form fitted on the 218 fills with px > $0.001: const +0.039, legs +0.0057 [+0.0002, +0.0134], maxgame +0.0324 [+0.0078, +0.0497], hasNHL +0.091, pairs −0.0183 [−0.0411, −0.0024]. Price = max(0.001, M_base × q).

## Re-pricing paper stacks (price floored at $0.001; R_adj = hits / Σ(1/payout), date-clustered CI)
| stack | R032 | R034 (floor-distance) | **MECH (mechanical floor only)** | CENS |
|---|---|---|---|---|
| G2 250x (n 5462) | 3.57 [1.15, 6.48] | 3.55 [1.15, 6.43] | 3.47 [1.12, 6.31] | 2.91 [0.94, 5.28] |
| G2 500x (n 2560) | 5.48 [0.39, 12.42] | 5.45 [0.39, 12.29] | 5.31 [0.38, 12.03] | 4.18 [0.30, 9.47] |
| G2 1000x (n 900) | 1.21 [0.00, 4.65] | 0.78 [0.00, 2.95] | **1.17 [0.00, 4.49]** | 0.86 [0.00, 3.34] |
| G3 1000x (n 7934) | 2.54 [0.35, 5.77] | 1.78 [0.24, 4.06] | **2.51 [0.34, 5.72]** | 2.03 [0.28, 4.63] |
- **No paper ticket is pinned at $0.001 under any variant** (pinned 0.00 everywhere). The 1000x stacks have implied ask products around 0.00056, but after markup the lowest paper price is $0.00109 (G3) and $0.00148 (G2) under MECH. The markup alone lifts every 1000x ticket above $0.001, so a mechanical floor would never bind on these builds.
- **With the mechanical floor only, the 1000x returns go back to about the round-032 values:** G2 1000x 1.17 vs 0.78 under round 034; G3 1000x 2.51 vs 1.78. The round-034 drop came from the floor-distance term charging extra markup below q = 0.001, not from a price floor.
- **The censored model sits in between** (G2 0.86, G3 2.03), because it carries the gradual price-level markup (ln(q) slope 0.894). It also marks 250x and 500x up more (2.91 and 4.18), which is the price of assuming censoring that the audit says isn't there.
- Median maker markup M on G3 1000x: R032 2.54, MECH 2.56, CENS 3.14, R034 3.63. On G2 1000x: 3.22, 3.33, 4.49, 4.96.

## Comparison log: 3-game 1000x − 2-game 500x at $1 (round 031 seed 31, paired by date and draw; post-hoc)
| pricing | both built (n 2538) | per attempt (n 7956) |
|---|---|---|
| R032 | −$1.33 [−4.17, +1.09] | −$0.00 [−1.10, +1.39] |
| R034 | −$2.38 [−5.40, −0.15] | −$0.66 [−1.53, +0.27] |
| **MECH** | **−$1.20 [−3.95, +1.18]** | +$0.03 [−1.07, +1.42] |
| CENS | −$0.94 [−3.08, +0.94] | −$0.10 [−0.98, +1.02] |
- R032 and R034 reproduce rounds 033 and 034 exactly. With the mechanical floor only, the round-034 REFUTED call for three-game 1000x against two-game 500x goes back to inconclusive.

## Verdict
- **The 13 fills below $0.001 are real prices, not fractional-contract or fee-accounting artifacts.** So the premise of a mechanical $0.001 combo floor is not supported.
- **The mechanical floor doesn't bind on any paper 1000x ticket,** because markup lifts them all above $0.001. Re-priced with the mechanical floor only, two-game 1000x is 1.17 [0.00, 4.49] and three-game 1000x is 2.51 [0.34, 5.72], close to round 032 and well above round 034's 0.78 and 1.78.
- **There is still a maker price-level effect:** markup rises gradually as the implied price falls (ln(q) slope 0.894 [0.854, 0.937] censored, 0.884 [0.850, 0.929] uncensored). The censored model, which assumes a floor, gives G2 1000x 0.86 and G3 1000x 2.03.
- **250x and 500x stay strong** under every variant: 2-game 250x 2.91–3.57, 2-game 500x 4.18–5.48.
- For the 1000x target, the pricing problem is maker markup that grows as combos get cheaper, not a hard floor. The leg-selection problem is to build 1000x tickets from legs whose combined price and markup leave the payout high enough, which is what the next test measures.
- Confidence: moderate that the sub-$0.001 fills are genuine and that no mechanical floor binds on the paper builds. Low to moderate on the size of the gradual price-level markup (only 18 near-floor fills). Low on the size of any 1000x paper edge (all intervals reach 0 or near it).

## Ticket building
No live change. Paper guidance: don't apply round 034's floor-distance penalty as a mechanical cost. Price 1000x tickets with the gradual price-level markup instead, and treat round 034's 1000x numbers as the pessimistic end of the range.

## Held-out
Held-out scored: 0 slates. Promotions: 0.

## Next test
Round 036: fit the markup as a smooth function of the implied price level, ln M = round-032 terms + g·(−ln q), on all 236 fills with no floor censoring (plus a check for a kink at q = 0.001), and re-price G2@250/500/1000 and G3@1000 with it. Then test leg selection for 1000x: compare 1000x builds that reach the band with fewer, cheaper-markup legs (for example, legs whose asks sit further from the extremes, or builds with more same-player overlap, which round 032 found cheaper) against the current tier-1-first builds, on hit rate and post-markup payout. A real quote on a 1000x NHL stack would settle the pricing, but that needs Blaine's go-ahead and hasn't been requested.

VERDICT_SUMMARY: the 13 fills below $0.001 are genuine (cost/contracts = price 13/13, fees separate 10/13, fractional contracts 5/13 don't explain it), so no hard $0.001 combo floor is supported; mechanical floor binds on 0% of paper tickets; mechanical-floor-only re-price G2 1000x 1.17 [0.00, 4.49] and G3 1000x 2.51 [0.34, 5.72] vs round 034 0.78 and 1.78; censored model ln(q) slope 0.894 [0.854, 0.937] (uncensored OLS 0.884 [0.850, 0.929]) = gradual price-level markup, CENS G2 1000x 0.86, G3 1000x 2.03; 250x 2.91–3.57 and 500x 4.18–5.48 across variants; G3@1000x − G2@500x MECH −$1.20 [−3.95, +1.18] back to INC; exposed only; no ticket change; confidence: moderate (no mechanical floor), low-moderate (price-level markup size)
