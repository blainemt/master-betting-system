# Round 023 — hybrid "lowest-ask-first" (HY) vs CM at real (post-markup) 100x–1000x
Paper only. Prereg: PREREG.md and HELDOUT_FREEZE_R022.md, committed a799daa77 (Dec 16 12:30 AM PT) before any ticket was built. Code: run_r023.py (seed 23). Output: results.txt, results.json, run.log (tickets.csv on disk, not committed). Data: round_017/rows_exposed.csv (read-only), round 021 markup fit log M = 0.143 + 0.0097 × legs. No fetches, no orders, no messages. Blaine's 50x–1000x targets are an idea being tested, not a rule. A miss is a selection problem to fix.

## Counterargument first
- **Everything is EXPOSED** (Oct 9 – Dec 14, 66 slates, 13,200 game-set draws). Dec 15 was NOT scored: no complete settled Dec 15 pool with placement asks is on disk (round_017 quotes end Dec 14; daily/ ends Dec 14). Nothing fetched.
- **Round 022's CM 1000x "CI above 1" does not survive a reseed.** Same data and rules with seed 23 gives CM 1000x R_adj 2.64 [0.95, 4.76], 10 hits / 8 slates, vs 3.72 [1.31, 6.57], 14 hits in round 022. The draw-to-draw noise at 1000x is as big as the effect the CI was resting on. P&L CI lower is now +$0.005, effectively 0.
- **Markup is extrapolated** to 58–71 legs (round 021 has 3 combos with 40+ legs in 3 or fewer games).
- **Hits are few and clustered**: 7–11 hitting slates at 500x–1000x. Legs are added in random order; this tests a build rule, not player-level picks.
- Four bands tested for H1, no multiplicity correction; none came out SUPPORTED anyway.

## Feasibility after markup (built share of all 1–3 game draws; 3-game share in parentheses) and legs
| build | 100x | 250x | 500x | 1000x | legs 100x → 1000x |
|---|---|---|---|---|---|
| CM (high-alt + assists, .80–.97, closest .88) | .56 (1.00) | .42 (.97) | .33 (.89) | .24 (.71) | 47 → 71 |
| **HY** (same legs, .80–.88 first, then .88–.97) | **.62 (1.00)** | **.48 (.99)** | **.36 (.96)** | **.30 (.87)** | **34 → 58** (tier-2 legs 9 → 26) |
| C (high-alt only, .80–.97) | .31 (.84) | .16 (.51) | .08 (.25) | .02 (.07) | 45 → 64 |
| HYA (HY without assists) | .38 (.90) | .23 (.68) | .14 (.44) | .08 (.24) | 35 → 55 |
HY keeps, and widens, CM's 1000x reach (built 30% vs 24% of draws; 87% vs 71% of 3-game sets), because lower-ask rungs add more multiple per leg than the markup takes back. Median ask product for a real 1000x: HY 1,679x vs CM 1,945x (the markup is lower with fewer legs).

## Tickets at real prices (R_adj = hits / Σ real implied; $1 paper P&L; date-clustered 95% CI)
| build | band | tickets | legs | hits (slates) | hit [CI] | real implied | R_adj [CI] | $1 P&L [CI] |
|---|---|---|---|---|---|---|---|---|
| CM | 100x | 7,439 | 47.3 | 97 (33) | 1.30% [0.84, 1.83] | 1.18% | 1.11 [0.71, 1.57] | +$0.11 [−0.30, +0.59] |
| CM | 250x | 5,575 | 56.9 | 46 (17) | 0.83% [0.45, 1.28] | 0.47% | 1.76 [0.96, 2.70] | +$0.77 [−0.06, +1.73] |
| CM | 500x | 4,284 | 63.6 | 19 (10) | 0.44% [0.19, 0.75] | 0.24% | 1.89 [0.73, 3.22] | +$0.88 [−0.26, +2.24] |
| CM | 1000x | 3,227 | 70.9 | 10 (8) | 0.31% [0.11, 0.57] | 0.12% | 2.64 [0.95, 4.76] | +$1.62 [+0.005, +3.70] |
| HY | 100x | 8,116 | 33.8 | 105 (25) | 1.29% [0.75, 2.00] | 1.18% | 1.09 [0.62, 1.68] | +$0.10 [−0.38, +0.68] |
| HY | 250x | 6,308 | 43.0 | 47 (17) | 0.75% [0.38, 1.21] | 0.48% | 1.56 [0.79, 2.50] | +$0.57 [−0.22, +1.48] |
| HY | 500x | 4,774 | 49.6 | 29 (11) | 0.61% [0.22, 1.14] | 0.24% | 2.53 [0.89, 4.64] | +$1.54 [−0.09, +3.65] |
| HY | 1000x | 3,976 | 58.1 | 13 (7) | 0.33% [0.08, 0.66] | 0.12% | 2.72 [0.63, 5.58] | +$1.68 [−0.36, +4.38] |
| C | 50x / 100x | 5,798 / 4,088 | 39 / 45 | 92 (33) / 35 (18) | 1.59% / 0.86% | 2.36% / 1.18% | **0.67 [0.44, 0.95]** / 0.73 [0.41, 1.10] | −$0.33 / −$0.26 |
| HYA | 50x / 100x | 6,652 / 4,958 | 29 / 35 | 102 (29) / 44 (16) | 1.53% / 0.89% | 2.37% / 1.19% | **0.65 [0.41, 0.91]** / 0.75 [0.39, 1.15] | −$0.36 / −$0.26 |
| HYA | 250x–1000x | 3,036–1,004 | 44–55 | 10 / 3 / 1 | | | 0.69 / 0.68 / 0.83 (CIs include 1) | |
50x (secondary): CM 1.59 [0.71, 3.17], HY 1.53 [0.63, 2.99]. Halves (≤ Nov 10 / after) R_adj: HY 500x 2.65 / 2.44, HY 1000x 3.76 / 1.88, CM 1000x 2.95 / 2.38, CM 250x 1.10 / 2.36. No cell had a CI lower bound above 1, so no leave-one-slate-out was triggered.

## H1 — HY − CM, paired on the same draws
| band | pairs | legs HY vs CM (cut [CI]) | hits HY vs CM | $1 P&L diff [CI] | verdict |
|---|---|---|---|---|---|
| 100x | 7,439 | 33.3 vs 47.3 (−14.1 [−14.6, −13.5]) | 99 vs 97 | +$0.02 [−0.30, +0.35] | INCONCLUSIVE |
| 250x | 5,575 | 42.1 vs 56.9 (−14.9 [−15.5, −14.2]) | 43 vs 46 | −$0.14 [−0.76, +0.53] | INCONCLUSIVE |
| 500x | 4,284 | 48.8 vs 63.6 (−14.8 [−15.5, −14.1]) | 25 vs 19 | +$0.56 [−0.30, +1.78] | INCONCLUSIVE |
| 1000x | 3,227 | 57.5 vs 70.9 (−13.4 [−14.2, −12.7]) | 11 vs 10 | +$0.18 [−1.26, +1.83] | INCONCLUSIVE |
Diagnostic HYA − C: 50x +$0.02, 100x −$0.11, 250x −$0.04, 500x +$0.04 (all INCONCLUSIVE); 1000x 294 pairs, 0 vs 1 hit.

## Sensitivity (R_adj; flat 1.27 / fees / steep slope / shallow slope)
- HY 500x: 3.73 / 2.38 / 2.27 / 2.80 — CM 500x: 3.18 / 1.77 / 1.58 / 2.22
- HY 1000x: 3.27 / 2.55 / 2.33 / 3.11 — CM 1000x: 3.10 / 2.48 / 2.13 / 3.07
- HY 250x: 2.16 / 1.47 / 1.44 / 1.68 — CM 250x: 2.77 / 1.65 / 1.52 / 2.00
Under the steep-markup case, HY holds up better than CM at 500x–1000x, as expected from carrying ~14 fewer legs.

## Verdict
- **H1 (HY beats CM on $1 P&L): INCONCLUSIVE at all four bands.** Same games, same hit rate (within ±0.15pp), ~14 fewer legs. Best point is 500x, +$0.56 per $1 [−0.30, +1.78] (25 vs 19 hits).
- **H2 (keeps 1000x reach): YES, and better.** HY 1000x built 0.301 vs CM 0.244 (3-game 0.87 vs 0.71), so the bar (≥ CM − 0.05) is passed.
- **H3 (fewer legs): YES, meaningful.** Paired cut 13.4 legs at 1000x [12.7, 14.2] (58 vs 71), and 14–15 legs at 100x–500x, which clears the 10-leg bar.
- **H4 (HY alone): INCONCLUSIVE at every band** (all R_adj points above 1 at 100x–1000x, all CIs include 1; 500x lower bound 0.89, 1000x 0.63).
- **The edge, if real, is in the NHL assists NO legs, not the ask filter.** Without assists, both C and HYA are below fair at 50x (DEAD: 0.67 [0.44, 0.95] and 0.65 [0.41, 0.91]) and around 0.7 at 100x–500x. Every big-band cell above 1.5 includes assists.
- **Round 022's CM 1000x CI-above-1 was partly draw luck**: reseeded, 2.64 [0.95, 4.76]. Still the strongest big-band point, still exposed.
- Bottom line for Blaine's big multiples: HY is the better way to build the same CM ticket. It reaches 1000x more often, needs about 13 fewer legs, has fewer legs exposed to the extrapolated markup, and hits just as often. Not proven better on P&L.

## Ticket building
No live change from an exposed result. If CM-style big tickets get built anyway, HY ordering (fill with .80–.88 rungs first, top up with .88–.97) produces the same real multiple with about 13–15 fewer legs at no measured cost in hit rate. HY is not part of the frozen held-out (it was defined after round 022's freeze candidates); it can be added as a separate held-out arm with these exact rules, written down before any Dec 15+ scoring. Promotions: 0.

## Exposed vs held-out
Exposed: 13,200 draws, about 82,000 paper tickets (CM 29,193; HY 32,071; C 13,395; HYA 17,452), 66 slates. Held-out: 0. Frozen held-out rules: HELDOUT_FREEZE_R022.md (CM 3-game real 1000x at about 1,900x in asks; F/FM at 50x–100x; no low rungs).

## Next test
Round 024: decompose the assists effect. Is CM/HY's big-band edge driven by NHL assists NO legs (k = 1 vs 2+, price band, NHL-heavy vs NBA-heavy tickets)? Run leg-level R by assists rung and an "assists-share" ticket split at 250x–1000x, and run a seed-stability check (10 seeds) on CM/HY 500x–1000x so draw noise is separated from signal. Add HY as a held-out arm in a short addendum to the freeze before any Dec 15+ scoring. Score the frozen held-out once a complete settled Dec 15+ pool with placement asks is on disk.

VERDICT_SUMMARY: hybrid lowest-ask-first (HY, .80–.88 rungs first then .88–.97, high-alt + NHL assists NO, exposed 66 slates) vs CM at real post-markup prices: paired $1 P&L INCONCLUSIVE at 100x +$0.02 [−0.30, +0.35], 250x −$0.14 [−0.76, +0.53], 500x +$0.56 [−0.30, +1.78], 1000x +$0.18 [−1.26, +1.83]; HY keeps and widens 1000x reach (built 0.30 vs 0.24; 3-game 0.87 vs 0.71) with 13.4 fewer legs [12.7, 14.2] (58 vs 71) and the same hit rate; HY alone R_adj 100x 1.09 [0.62, 1.68], 250x 1.56 [0.79, 2.50], 500x 2.53 [0.89, 4.64], 1000x 2.72 [0.63, 5.58], all INC; reseeded CM 1000x 2.64 [0.95, 4.76] (r022's CI>1 not seed-robust); without assists C/HYA DEAD at 50x (0.67, 0.65); Dec 15 not scored (no complete pool); no ticket change; confidence: low–moderate
