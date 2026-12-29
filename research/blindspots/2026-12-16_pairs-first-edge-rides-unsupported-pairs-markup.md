# Pairs-first NHL edges ride an unsupported "pairs" markup discount (Blindspots pass 157, 2026-12-16 ~2:40 AM PT)

## Claim
Every SUPPORTED "same-player PTS+AST pairs first" result in grok rounds 036-039, and the three freezes built on them (FREEZE_R036_PAIR, FREEZE_R037_PAIR_50_100, FREEZE_R038_PAIR_500), gets most of its edge from the markup term `-0.0137 * pairs`. That term has **zero real support for NHL PTS+AST pairs**. Set the term to 0 and none of the four pairs-first wins keeps a CI that excludes zero.

## Evidence
- The markup is fit on research/model_continuous/grok_rounds/round_033/fills_sides.csv (236 fills).
  - `pairs` there (prep033.py line 66) = excess legs on repeated players in any series.
  - Only 34 of 236 fills have pairs > 0, on 10 dates, and about half are non-NHL.
  - **nhlpairs = 0 and nhlno = 0 on all 236 fills.** No real fill has ever contained a same-player NHL PTS+AST pair.
  - The term is collinear with legs (r 0.43) and maxgame (r 0.76).
  - Raw geo-mean M is *higher* with pairs (1.73, n 34) than without (1.50, n 202). The negative sign shows up only after the regression controls for legs and maxgame.
- In the simulations, the PAIR arm carries far more pairs than BASE: 28.6 vs 13.5 at 3-game 500x (r039), 32.0 vs 19.4 at 3-game 1000x (r036), 18.5 vs 7.8 at 2-game 50x (r037).
  - At 500x the gap is 15 pairs x 0.0137 = 0.21 log units, so PAIR tickets get about 23% more payout per dollar of true probability.
  - That cheaper markup lets PAIR reach the payout band with fewer legs, which also raises its hit rate.

## Reproduction (each round's tickets.csv, seed as committed; pay2 = pay * exp(-0.0137*npairs), composition held fixed; paired PAIR-BASE $1 P&L, date-clustered bootstrap 2,000)
| result | as reported | pairs term = 0 |
|---|---|---|
| r036 G3 1000x | +1.15 [+0.22, +2.50] | +0.26 [-0.09, +0.65] |
| r037 G2 50x | +1.08 [+0.09, +2.57] | +0.65 [-0.14, +1.83] |
| r037 G2 100x | +1.02 [+0.07, +2.42] | +0.59 [-0.16, +1.69] |
| r038 G3 500x | +5.04 [+0.39, +14.15] | +3.18 [-0.13, +9.58] |
| r039 G3 500x | +4.81 [+0.37, +13.22] | +3.05 [-0.15, +9.05]; ex-Nov 9 +0.22; Nov 9 share 93% |
| r038 G4 1000x | +1.12 [-0.11, +2.91] | +0.37 [-0.17, +1.02] |
- I reproduced the r039 headline +4.81 exactly from tickets.csv, so the harness matches.
- Holding composition fixed understates the hit: a real build would need extra legs to reach the band, which lowers the hit rate further.
- Sensitivity: if makers charge for the positive co-cash correlation (pairs term +0.031), r036 1000x becomes -0.48 [-1.15, +0.05] and r039 500x becomes +0.92 [-1.07, +4.09].
- The 250x REFUTED calls do not depend on the term. They stay negative with the term at 0 (r039 PAIR -0.46 [-0.97, -0.07]).

## Money at stake
- Today: $0. All three rules are paper-only.
- The 2-game 50x/100x pairs-first freeze sits inside Blaine's own target ("I probably need to do like a 10-50x", Dec 8 7:19 PM PT). It is the likeliest of the three to move into live leg-selection guidance.
- If Bet Placer adopts it, each $1 ticket carries a claimed +$1.0 edge per $1, of which about 40% is pricing assumption and about 60% has a CI crossing zero.
- At 3-game 500x/1000x, 75-85% of the claimed edge is the assumption.

## Confidence
High that the term is unsupported for NHL pairs and that the edges shrink as shown. Moderate on the true sign: real makers could price NHL pairs either way, and nobody has measured it.

## Concrete test
1. Re-score every pairs-first freeze with two co-primary markups, the pairs term as frozen and the pairs term at 0. Call SUPPORTED only if both pass.
2. Get real Kalshi combo quotes (read-only, no fill) on matched NHL builds over the Dec 16-21 slates. Hold legs, games and true-probability product fixed, and swap PTS+AST same-player pairs in or out. Fit the pairs coefficient on NHL pairs alone. Until then, treat it as 0.
3. Nothing pairs-first enters live leg-selection guidance before step 2.

## Responsible bot
Model Researcher (grok rounds, markup fit), with Strategy Lab (freeze scoring). Bet Placer: do not adopt pairs-first at 50x/100x yet.
