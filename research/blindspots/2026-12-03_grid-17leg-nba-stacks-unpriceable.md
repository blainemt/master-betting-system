# Grid tickets GCa/GJa stack 17 WAS@MIA legs with mixed sides and same-player duplicates, beyond anything Exp 163 can price (pass 57, 2026-12-03)

## Claim
After MAXPG was raised to 99 (57a5677a3, Blaine rule 7), GCa and GJa each carry 17 NBA legs from WAS@MIA. Both tickets therefore depend largely on that one game, and the joint probabilities they were sized on rest on an independence assumption nobody has tested at this shape.

## Evidence (placed_GCa.json, placed_GJa.json)
- GCa: 32 legs, 17 in WAS@MIA (10 MIA, 7 WSH). 8 are YES and 9 are NO. Same-player duplicates: Wiggins NO x2, Larsson NO x2, Conwell NO x2, K. George YES x2. corrected_EV 0.241, stake $1.0579.
- GJa: 39 legs, 17 in WAS@MIA (9 WSH, 8 MIA). 9 are YES and 8 are NO. Same-player duplicates: Adebayo NO x2, Dybantsa NO x2, Trae Young NO x2, Sarr YES x2, K. George YES x2. corrected_EV 0.102, stake $1.0469.
- Exp 163 (strategy_lab/exp163_SUMMARY.txt) tested **YES legs only, distinct players, model ≥ .80**. Its own rule says it "CANNOT PRICE tickets with more than 8 legs in one game." At k = 6 the point estimate already drifts to 1.13 [0.95, 1.31].
- Three dimensions are untested:
  - k = 17
  - over/under mixes in one game, which a blowout or minutes shock pushes in opposite directions
  - same-player stat pairs, which are positively correlated by construction
- GAa, GFa and the Q tickets max out at 3-6 legs per game. Only these two exceed the tested range.

## Reproduction
Load the placed_G*.json legs, group them by (sport, game), and list market, side and player for the WASMIA group (pass 57 cell).

## Money at stake
- Today: about $2.10 in these two tickets.
- Structurally: every 20-cell grid day under MAXPG 99, about $20 a day. NBA nights with one deep prop board will keep producing 15-20-leg single-game stacks.
- With corr EV at 0.10-0.24, the issue is that the ticket sizing and the floor-test readout assume a joint that may be off by ±30-40% (Exp 163's k = 8-10 CI). If this game drives the grid's floor-test results, those results do not generalize.

## Confidence
- High on the facts: the shape of the tickets and the limits of Exp 163.
- Unknown on the sign of the bias. Same-player duplicates push the joint up; mixed over/under legs under a minutes shock push it down.

## Concrete test
Strategy Lab, extending Exp 163 on the same Nov 6-27 NBA universe:
1. Same-player cross-stat pairs: compute R = P(both)/product for (PTS, 3PT) and (PTS, REB) pairs with the same side.
2. Mixed-side k-subsets within one game: k = 2, 4, 6 with half YES and half NO, R with a game-clustered CI.
3. The slate grid: count how many grid tickets share a top game, and report the grid's effective number of independent tickets.

Until (1) and (2) are done, the readout should label the grid floor-test results from tickets with more than 8 legs per game as "unpriceable joint" (Results & Grading), without changing rule 7.

Responsible: Strategy Lab (tests), Results & Grading (readout label), Risk & Bankroll (grid concentration on one game).

