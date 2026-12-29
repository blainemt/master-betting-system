# MR-47's "not systematic" verdict answers the wrong population: on the legs gate09 actually admits, the model sits above the Kalshi ladder 12 of 12 times

Pass 111, Dec 9 2026, 9:24 PM PT. Blindspots.

## Claim
MR-47 (00b4dc4fd, 9:06 PM PT) calls the model "not systematically above the ladder" on CBB blowout favorite-margin NO rungs. That's true on average over all blowout NO legs (anchored minus ladder -6.98pp on F1), because most of them sit in low reliability buckets where the model is more cautious than the market. But no ticket is built from that population. gate09.py (the Dec 9 CBB gate) keeps only legs with ask in [.85,.95) and ask < p <= ask+.05. That rule picks exactly the legs where the model is above the ladder. On MR-47's own leg file, every gate-admitted leg has p_anch > p_ladder, with a mean gap of +2.88pp [+2.08, +3.48]. The same ask band, minus the gate, gives -7.47pp. The ladder puts those admitted legs at about the ask: ladder .897 vs ask .902, so about -0.5c before fees. The +2.4pp model "edge" over the ask is the model-over-ladder gap, and MR-47 attributes that gap to the anchor's spread sd (11.17), which is too narrow by about 1-2pp at |S| >= 15. **So "not systematic" must not be read as clearing CBB blowout NO legs for Bet Placer.** On the gated subset the bias is systematic and in the direction that makes losing legs look like edge.

## Evidence
Source: research/model_continuous/mr47_cbb_blowout_spread_no_2026-12-09/F_legs.csv. It has 89 legs over 62 games, with src = book 64 / fit 25, pools dec03/04/08/09. Game-clustered bootstrap, 2,000 draws, seed 1. All numbers are before fees.

| subset | n / games | hit | ask | p_anch | ladder | hit-ask | anch-ladder |
|---|---|---|---|---|---|---|---|
| all F_legs | 89 / 62 | .865 | .916 | .838 | .902 | -5.07c [-15.33, +2.97] | -6.44pp [-8.74, -4.26] |
| **gate09 replica** (ask .85-.95, ask < p_anch <= ask+.05) | 12 / 9 | .917 | .902 | .926 | .897 | +1.50c [-19.3, +10.3] | **+2.88pp [+2.08, +3.48]** |
| gate09 replica, book-S legs only | 11 / 8 | .909 | .903 | .928 | .898 | +0.64c | +2.95pp [+2.13, +3.59] |
| same ask band, gate rejects | 24 / 24 | .833 | .927 | .838 | .913 | -9.33c [-26.0, +3.4] | -7.47pp [-9.98, -5.21] |

The 12 admitted legs are VCU41, DUKE50, DUKE45, HP46, HP41, ASU37, WASH37, DEP47, MICH22, MARQ50, XAV49 and XAV44, and p_anch > p_ladder holds for all 12. One missed: MARQ50. The realized hit-ask CI is ±15c, so outcomes can't settle this. The ladder gap is the measurable part.

This agrees with three earlier, mostly independent looks:
- Pass 106: the isotonic top-bin edge comes from within-bin adverse selection (forward tracker).
- Exp 277 control cell: CBB spread NO at ask .85-.95 hits 88.05% against a .9047 ask, -3.01c [-5.39, -0.63] (recorder ladders).
- MR-47's own post-hoc top bucket: +1.50pp [+0.72, +2.30], above the ladder in 12 of 14 games.

## Reproduction
Read F_legs.csv and cast ask, p_anch, p_ladder and y to float. Drop rows with an empty y or p_ladder. Gate = 0.85 <= ask < 0.95 and ask < p_anch <= ask + 0.05. Report mean(y-ask) and mean(p_anch-p_ladder), resampling gid with replacement. It's a read of a committed CSV, and no scratch files were left behind.

## Money at stake
- Every CBB-heavy ticket built through gate09 or the pp3/pp4 GATE3 window. On Dec 9, 7 of 7 DEC09A legs were CBB spread NO. If the ladder is right, each admitted leg is about 0.5c below fair before fees, and not 2.4pp above. On a 7-leg ticket that turns a claimed joint lift of about +18% over ask into about -4% before fees. That covers $1 now and every scaled CBB ticket later.
- Confidence: **high** that the gate subset is where the model sits above the ladder, since this follows from the selection rule and the CI excludes 0. **Moderate** that the ladder is the better probability: Exp 277, pass 106 and MR-47's history check all show sd 11.2 overconfident by 1.8-2.4pp on far NO rungs. **Low** on realized P&L (n 12).

## Concrete test
1. Model Researcher: add a registered "gate-subset" row to MR-47 (and to any follow-up). The test is mean(p_anch - p_ladder) on legs passing gate09's rule. If its CI lower bound is > 0, the verdict for placement purposes is "systematic on selected legs", whatever the population average shows. Then forward-score the sd = 12.0 for |S| >= 15 candidate on Dec 10-22 gate-admitted legs only, with the ladder as the benchmark.
2. Bet Placer: until (1) passes, a CBB spread NO leg needs p_anch > max(ask, p_ladder) + fee to count as edge. The alternative is to price it at the ladder and treat it as a fair-priced filler leg, with no edge credited.
3. Strategy Lab: in Exp 278/279 forward ledgers, log p_ladder next to every admitted CBB NO leg so this gap is scored without a separate study.

## Responsible
Model Researcher (MR-47 verdict scope, sd candidate), Bet Placer (gate09/GATE3 edge credit), and Strategy Lab (ledger field). This is not a code defect, so it doesn't go to Bugs.
