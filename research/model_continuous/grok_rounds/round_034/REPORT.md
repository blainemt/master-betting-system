# Round 034 — does the combo markup rise as the implied combo price approaches Kalshi's $0.001 floor? Effect on 500x/1000x paper payouts
Paper only. Prereg: PREREG.md, committed 075e06265 (Dec 16 1:20 AM PT; the file says "~1:22", the commit time is the real one) before any floor-related fit. The prereg notes that the coverage check had already printed geo-mean markup by implied-price bin, so the direction was visible before preregistration. Code: run_r034.py. Output: results.txt, results.json, run.log, explore_mech.txt (post-hoc mechanical-floor check). Data: round_033/fills_sides.csv (236 round-021 fills); round_031/tickets.csv for paper stacks. No fetches, quotes, previews, orders, sells or messages; no recorder or capture touched; snapshots.db, master.db, odds_hist.db and pm.db not opened. Dec 15 and the frozen round-028 rule not scored.

## Counterargument first
- **Part of the floor effect is mechanical.** If a combo can only be bought at $0.001 or more, then a ticket whose legs multiply to 0.0005 has M >= 2 whatever the maker charges. 46 fills have implied price q < 0.001. Of those, 33 were priced at or above $0.001, and 70% have M at least 0.001/q.
- **The recorded price ex-fee isn't strictly floored.** 13 fills have px below $0.001 (minimum $0.00063), so cost/contracts can come out under a tenth of a cent, perhaps from fractional contracts or fee accounting.
- **FD (floor distance) only turns on below q = 0.001,** so the coefficient is identified by those 46 fills.

## Fit: the markup rises sharply below the floor (preregistered call: FLOOR EFFECT)
FD = max(0, −ln(q / 0.001)).
| term | round-032 fit | + FD (primary) | + near-floor flag (q < 0.002) | FD, fills q < 0.005 only (n 107) |
|---|---|---|---|---|
| legs | +0.0062 | +0.0009 [−0.0035, +0.0078] | +0.0002 | −0.0022 |
| maxgame | +0.0294 | +0.0327 [+0.0105, +0.0466] | +0.0375 | +0.0462 |
| hasNHL | +0.099 | +0.169 [−0.001, +0.316] | +0.147 | +0.080 |
| pairs | −0.0174 | −0.0104 [−0.0313, +0.0023] | −0.0124 | −0.0142 |
| **FD** | — | **+0.765 [+0.472, +1.041]** | near +0.427 [+0.233, +0.595] | +0.646 [+0.407, +0.931] |
- At q = 0.0005 (FD = ln 2), the markup is ×1.70 higher than at q >= 0.001, holding legs, concentration, NHL and pairs fixed. At q = 0.00025 it's ×2.9.
- Adding FD absorbs the legs term (+0.0062 → +0.0009). Long tickets are the ones near the floor, so part of what looked like a per-leg markup is a near-floor markup.
- **Post-hoc mechanical check (explore_mech.txt):** among the 190 fills with q >= 0.001, the coefficient on −ln(q) is only +0.061 (OLS se 0.015). So above the floor, cheaper combos cost only slightly more in markup. Below it, the 46 fills have geo-mean M 2.33, against a mechanical floor markup of 1.78. Observed M is below the mechanical floor in 39% of them. So most of the jump below $0.001 is the floor itself, plus a modest extra.

## Re-pricing (price floored at $0.001; R_adj = hits / Σ(1/payout), date-clustered CI)
| stack | median implied Π asks | round-032 pricing | **floor fit** | FD CI low | FD CI high |
|---|---|---|---|---|---|
| 2-game G2 250x | 0.00253 | 3.57 [1.22, 6.65] | 3.55 [1.22, 6.60] | 3.55 | 3.55 |
| 2-game G2 500x | 0.00119 | 5.48 [0.35, 12.48] | 5.45 [0.35, 12.38] | 5.45 | 5.45 |
| 2-game G2 1000x | 0.00056 | 1.21 [0.00, 4.84] | **0.78 [0.00, 3.04]** | 0.92 | 0.67 |
| 3-game G3 1000x | 0.00058 | 2.54 [0.35, 5.91] | **1.78 [0.25, 4.20]** | 2.09 | 1.53 |
- **250x and 500x are unaffected.** Their implied prices sit above $0.001 (median 0.0025 and 0.0012), so FD = 0.
- **1000x is hit hard.** Two-game 1000x falls from 1.21 to 0.78, below 1 on points. Three-game 1000x falls from 2.54 to 1.78 [0.25, 4.20]. Median payouts drop from 552 to 356 and from 676 to 477.
- No paper ticket ends up pinned at exactly $0.001 after markup.
- The floor fit's extra markup below $0.001 is mostly the mechanical floor. The paper pricing already pays whatever the fitted M implies. So this re-pricing is the realistic one for a buyer who can't pay less than $0.001, provided Kalshi really enforces $0.001 on combos.

## Comparison log: 3-game 1000x − 2-game 500x at $1 (round 031 seed 31)
| pricing | both built | per attempt |
|---|---|---|
| round-032 | −$1.33 [−4.17, +1.09] | −$0.00 [−1.10, +1.39] |
| **floor fit** | **−$2.38 [−5.40, −0.15]** | −$0.66 [−1.53, +0.27] |
- With the floor effect, 3-game 1000x is **REFUTED against 2-game 500x** on built tickets. The floor penalty falls on 1000x tickets and not on 500x tickets.

## Verdict
- **Yes, the markup rises sharply as the implied combo price drops below $0.001.** FD +0.765 [+0.472, +1.041], FLOOR EFFECT. Most of that is mechanical: a buyer can't pay less than the minimum price.
- **500x paper payouts are unaffected** (2-game 500x 5.45 [0.35, 12.38]). **1000x payouts shrink:** two-game 0.78 [0.00, 3.04], three-game 1.78 [0.25, 4.20].
- **Three-game 1000x loses to two-game 500x at $1 once the floor is priced in:** −$2.38 [−5.40, −0.15].
- For Blaine's 1000x target, the floor means a real 1000x needs the legs to multiply to well past 2000x, and the markup on those tickets is higher than the earlier fits assumed.
- Confidence: moderate that near-floor combos carry a higher effective markup (clear CI, consistent secondary fits). Low on how much of it is mechanical vs maker pricing. Low on the size of any paper edge.

## Ticket building
No live change. Paper guidance: for 1000x targets, price in the $0.001 floor. Treat 1000x paper returns from earlier rounds as optimistic.

## Held-out
Held-out scored: 0 slates. Promotions: 0.

## Next test
Round 035: separate the mechanical floor from maker pricing properly. Model the fill price as max(0.001, M_base × q), or fit log price with a censored (Tobit-style) model, on the 236 fills. Then re-price 1000x stacks with the mechanical floor only, and compare with this round's FD fit. Also check whether fills priced below $0.001 are fractional-contract artifacts. A real quote on a 1000x NHL stack would settle it, but that needs Blaine's go-ahead and hasn't been requested.

VERDICT_SUMMARY: combo markup rises sharply below the $0.001 floor — FD coefficient +0.765 [+0.472, +1.041] (FLOOR EFFECT; near-floor flag +0.427 [+0.233, +0.595]; q<0.005 subset +0.646 [+0.406, +0.931]); mostly mechanical (below-floor fills geoM 2.33 vs mechanical 1.78; above-floor slope on −ln q only +0.061); re-priced G2 250x 3.55 [1.22, 6.60] and 500x 5.45 [0.35, 12.38] unchanged; G2 1000x 1.21 → 0.78 [0.00, 3.04]; G3 1000x 2.54 → 1.78 [0.25, 4.20]; G3@1000x − G2@500x both-built −$2.38 [−5.40, −0.15] REFUTED under floor pricing; exposed only; no ticket change; confidence: moderate (floor effect), low (mechanical share)
