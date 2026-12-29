# Round 033 — does the same-game concentration charge on real combo fills depend on side (NO vs YES)?
Paper only. Prereg: PREREG.md, committed 42fbb257d (Dec 16 1:18 AM PT; the file says "~1:20", the commit time is the real one) before any fit with side-split terms. Code: prep033.py (round-032 rebuild plus per-game NO/YES counts), run_r033.py. Output: results.txt, results.json, run.log, fills_sides.csv (on disk). Data: data/real_kalshi_combos.jsonl (same 236 round-021 fills, identical M); round_031/tickets.csv for the paper stacks. No fetches, quotes, previews, orders, sells or messages; no recorder or capture touched; snapshots.db, master.db, odds_hist.db and pm.db not opened. Dec 15 and the frozen round-028 rule not scored.

## Counterargument first
- **Few concentrated fills per side.** Among fills with 10+ legs in one game, 8 have an all-NO most-loaded game, 9 all-YES and 21 mixed. The side split rests on small groups.
- **The paper stacks are far outside the fill range on the NO side.** The most NO legs in any fill's most-loaded game is 23. The 2-game NHL stacks put 28–35 all-NO legs in one game.
- **Side is confounded with overlap.** The all-YES concentrated fills have a median of 16 same-player pairs; the all-NO ones have 0. The pairs term controls for this only partly.

## Coverage
236 fills. The most-loaded game is all NO in 61, all YES in 103, mixed in 71; 1 fill has unknown-side legs there. Max NO legs in the most-loaded game: 23. Max YES: 31.

## Fits (log M, date-clustered 95% CI)
| term | F0 round-032 | F1 side split (primary) | F2 any-game side split (secondary) |
|---|---|---|---|
| legs | +0.0062 [+0.0006, +0.0134] | +0.0066 [+0.0013, +0.0133] | +0.0062 [+0.0004, +0.0142] |
| maxgame | +0.0294 [+0.0074, +0.0497] | — | — |
| NO concentration | — | **maxg_no +0.0240 [−0.0031, +0.0415]** | maxNO_any +0.0177 [−0.0161, +0.0370] |
| YES concentration | — | **maxg_yes +0.0400 [+0.0100, +0.0732]** | maxYES_any +0.0326 [+0.0031, +0.0617] |
| hasNHL | +0.099 [−0.108, +0.287] | +0.134 [−0.074, +0.316] | +0.122 [−0.085, +0.312] |
| pairs | −0.0174 [−0.0388, −0.0013] | −0.0191 [−0.0557, −0.0011] | −0.0131 [−0.0442, +0.0030] |
- **maxg_no − maxg_yes = −0.0160 [−0.0519, +0.0050] → NO SIDE DIFFERENCE** (preregistered call).
- The all-NO charge (+0.0240) is a bit below the pooled +0.0294, and the YES charge (+0.0400) a bit above. The NO coefficient's CI includes 0 and includes +0.0294, so neither preregistered re-pricing trigger fired. The re-pricing below is a sensitivity.
- Descriptive, unadjusted: fills with 10+ legs in one game have geo-mean M 2.26 for all-NO (n 8), 1.54 for all-YES (n 9, median 16 pairs) and 1.98 for mixed (n 21). The all-NO group isn't cheaper once overlap is left unadjusted, which is the opposite direction from the fitted NO/YES gap. With 8–9 fills per group, neither view is firm.

## Re-pricing (sensitivity; R_adj = hits / Σ(1/payout), date-clustered CI)
| stack | round-021 | round-025 conc. | round-032 pairs | **F1 all-NO** | F1 NO-coef low | F1 NO-coef high |
|---|---|---|---|---|---|---|
| 2-game G2 250x | 5.16 [1.73, 9.42] | 3.75 [1.25, 6.84] | 3.57 [1.20, 6.51] | **4.23 [1.41, 7.71]** | 9.01 [3.01, 16.43] | 2.57 [0.87, 4.71] |
| 2-game G2 500x | 8.09 [0.80, 18.33] | 5.70 [0.56, 12.86] | 5.48 [0.54, 12.52] | 6.62 [0.65, 15.20] | 15.43 [1.54, 35.79] | 3.81 [0.37, 8.68] |
| 2-game G2 1000x | 1.84 [0.00, 6.80] | 1.26 [0.00, 4.69] | 1.21 [0.00, 4.60] | 1.49 [0.00, 5.76] | 2.22 [0.00, 8.22] | 0.81 [0.00, 3.07] |
| 3-game G3 1000x | 3.14 [0.42, 7.27] | 2.53 [0.34, 5.90] | 2.54 [0.35, 5.86] | 2.91 [0.40, 6.74] | 3.78 [0.51, 8.74] | 1.93 [0.26, 4.49] |
- Under the all-NO coefficient, the 2-game 250x paper edge is 4.23 [1.41, 7.71], a bit better than under round-032 pricing (3.57), and still above 1. At the least favorable end of the NO coefficient, it's 2.57 [0.87, 4.71].
- The low end of the NO coefficient (−0.003) implies almost no concentration charge, which gives 9.01 at 250x. That's not credible as a floor; treat it as the edge of a wide fit.

## Comparison log: 3-game 1000x − 2-game 500x at $1 (round 031 seed 31)
**Best supported markup: round 032** (concentration + pairs, no side split), because this round found no side difference.
| markup | both built | per attempt (unbuilt = $0) |
|---|---|---|
| round-021 | −$2.61 [−7.28, +0.48] | −$0.15 [−1.55, +1.62] |
| round-025 concentration | −$1.21 [−4.60, +1.39] | +$0.03 [−1.16, +1.68] |
| **round-032 pairs (best supported)** | **−$1.33 [−4.42, +0.88]** | −$0.00 [−1.10, +1.52] |
| F1 all-NO (sensitivity) | −$1.98 [−5.66, +0.52] | −$0.05 [−1.26, +1.58] |
- Under every markup, 3-game 1000x trails 2-game 500x when both build, and is about even per attempt. All INCONCLUSIVE.
- Note: the first run of this comparison printed +0.00 everywhere because of an index-alignment bug in the re-pricing code (the payout Series didn't line up with the ticket index). It was fixed before reporting; the round-021 number now reproduces round 031's −$2.61.

## Verdict
- **The same-game concentration charge doesn't clearly depend on side.** All-NO +0.0240 [−0.0031, +0.0415] vs all-YES +0.0400 [+0.0100, +0.0732]; difference −0.0160 [−0.0519, +0.0050]. NO SIDE DIFFERENCE. The point estimate leans toward a smaller charge for all-NO concentration, but the CI covers 0 and the unadjusted group means point the other way.
- **The paper edge survives.** Under the all-NO coefficient, 2-game 250x is 4.23 [1.41, 7.71]. Under the best-supported round-032 markup it's 3.57 [1.20, 6.51].
- **3-game 1000x vs 2-game 500x stays inconclusive, leaning against on built tickets** (−$1.33 [−4.42, +0.88] under round 032).
- Confidence: low on a side difference (small groups, confounding with overlap, extrapolation). Low on the size of the paper edge. The real price of a 50–70 leg all-NO NHL stack is still unknown.

## Ticket building
No live change.

## Held-out
Held-out scored: 0 slates. Promotions: 0.

## Next test
Round 034: the remaining pricing question is the **price floor and tick**. Kalshi's minimum combo price is $0.001, and round 021 found 47% of >200x fills at $0.001–$0.002. Check on the 236 fills whether the markup rises as the implied combo price approaches the floor, and what that does to 500x/1000x paper payouts, which sit near the floor. Meanwhile, the frozen round-028 rule still needs DFO captures to resume. A real quote on one 2-game NHL all-NO stack would settle the price question directly, but it needs Blaine's go-ahead and hasn't been requested.

VERDICT_SUMMARY: same-game concentration charge shows NO SIDE DIFFERENCE — maxg_no +0.0240 [−0.0031, +0.0415] vs maxg_yes +0.0400 [+0.0100, +0.0732], diff −0.0160 [−0.0519, +0.0050]; any-game split +0.0177 vs +0.0326; concentrated groups small (10+ legs: all-NO 8 fills geoM 2.26, all-YES 9 geoM 1.54 with pairs); sensitivity re-price G2 250x 4.23 [1.41, 7.71], 500x 6.62, 1000x 1.49, G3 1000x 2.91 — edge survives; best-supported markup round 032: G3@1000x − G2@500x both-built −$1.33 [−4.42, +0.88], per attempt −$0.00 [−1.10, +1.52] INC; max NO legs in any fill's most-loaded game 23 vs 28–35 in stacks; exposed only; no ticket change; confidence: low
