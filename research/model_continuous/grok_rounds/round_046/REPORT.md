# Round 046 report (paper only)
Prereg b4eccbff6 (committed before any round 046 build or leg-level scoring). Fourth round under EXPONENTIAL_LOOP.md. Exposed slates Oct 22 – Dec 14 only. Nothing on Dec 15 or later and no frozen rule was scored. No live quote, preview or order. No messages.

VERDICT_SUMMARY: Nothing is SUPPORTED as an edge over the price.
- **Asks pricing shift (L24):** the drop in how much asks under-priced busts is not capture timing. Within matched capture-lead bins it is still −3.1 pts [−5.7, −1.2] (raw −3.2). It is pool-wide: no leg group differs from the pool in either half, so the leg-group trims never had a stable basis.
- **Pairs lift (L16):** the pairs the 2-game 50x tickets use cash together with ln lift +0.071 [+0.060, +0.083]. Half of that (+0.036) is above the +0.032 breakeven, so a maker charging half the lift wipes out the pairs-first edge on all dates. Without Nov 9 and Dec 2, a charge of about a fifth of the lift is enough.
- **Band ladder (L07):** 2-game R_adj rises with the band on 5 of 6 seeds (20x 0.71, 50x 1.19, 100x 1.53, 150x 1.89, 200x 2.85). But R(200) − R(50) is +1.66 [−0.88, +6.24], and without the top 2 dates every band from 50x up falls below 1. Call: does not keep rising by the preregistered rule.
- **Single game vs 2 games at 5x (L06):** one game beats two by +$0.28 [+0.14, +0.44] per $1. It passes every stability check, including without the top 2 dates (+$0.23 [+0.09, +0.37]). But both run below their price (R_adj 0.88 vs 0.50), and the adverse-pricing rerun hasn't been done, so it is a CANDIDATE for the concentration mechanism, not an edge.
- **10x:** EMPTY (one game builds 9%).
- **One leg per player:** parked.

## Design notes
Same pool, draws and bootstrap as rounds 043–045. Seeds 46 + 4601–4605. ANCH10 = 2.65 at the 4 real NHL fills, legs +0.0081, max legs per game +0.0281 (round 045 refit). Battery as round 045, including pass 158 (without the top 2 dates; top-date share). Known gap, preregistered: no adverse-markup rerun this round. About 30 cells and 12 leg-level comparisons were scored, on slates already scored many hundreds of times with no independent check.

## T1 — L24: is the first/second-half shift capture timing?
Before this prereg I had seen that capture lead (tip − capture) runs mostly under 6 h in the first half and about 20–23 h in the second.
| measure | value |
|---|---|
| pool excess, first half (Oct 22 – Nov 18) | +3.5 pts [+2.1, +4.9] |
| pool excess, second half (Nov 19 – Dec 14) | +0.3 pts [−0.8, +1.5] |
| raw shift | −3.2 pts [−5.0, −1.4] |
| lead-adjusted shift (within matched lead bins) | −3.1 pts [−5.7, −1.2] |
Within each lead bin, first half vs second half: ≤2 h +2.8 vs +1.0; 12–24 h +3.7 vs +0.1; 24–48 h +5.3 vs +1.4; > 48 h +3.9 vs −2.0. By week, the excess is +1.6 (Oct 19), +7.0 (Oct 26), +4.9 (Nov 2), +0.6 (Nov 9), +2.7 (Nov 16), then −0.9, −0.1 and +0.7 for the three weeks from Nov 23.
Call: NOT TIMING. The rich asks were early-season and pool-wide.

Trims within matched lead bins (group minus pool, first half / second half):
| group | first half | second half | call |
|---|---|---|---|
| 2+ rungs | +0.1 [−0.6, +1.4] | −0.3 [−1.3, +0.2] | does not transfer |
| 3+ rungs | +1.7 [−3.3, +5.4] | −1.0 [−2.3, +3.4] | does not transfer |
| 1+ rungs | −1.9 [−7.1, +1.1] | +5.2 [−2.2, +12.2] | does not transfer |
| asks > .93 | +0.1 [−1.6, +2.0] | −1.0 [−2.1, +0.8] | does not transfer |
| PP defensemen | +2.5 [−0.2, +6.3] | −0.4 [−3.3, +0.9] | does not transfer |
| assists 2+ .84–.90, top line / PP defense | +3.7 [−0.6, +8.6] | −1.6 [−3.6, +2.1] | does not transfer |
No group was reliably worse than the pool in either half. The "killer groups" of rounds 043–045 were the pool-wide early-season excess plus noise. This explains the three faded trims (043 C5, 044 T4, 045 T2).

## T2 — L16: co-cash lift of the pairs the 2-game 50x tickets use
I rebuilt pairs-first at 2-game 50x (zero pairs term, 6 seeds) and recorded the pairs each ticket uses: 948,520 pair-uses. Every one is a 2-leg points+assists group, covering 3,875 of the 4,063 such player-games in the pool.
| bucket | n | ln lift, usage-weighted | half of it | vs breakeven +0.032 / +0.015 |
|---|---|---|---|---|
| all | 4063 | +0.071 [+0.060, +0.083] | +0.036 | above both |
| both 2+ | 2412 | +0.083 [+0.067, +0.100] | +0.041 | above both |
| any 1+ | 431 | +0.028 [+0.010, +0.048] | +0.014 | below both |
| any 3+ | 1220 | +0.070 [+0.051, +0.090] | +0.035 | above both |
| max ask ≤ .90 | 518 | +0.126 [+0.088, +0.166] | +0.063 | above both |
| max ask > .90 | 3545 | +0.062 [+0.051, +0.074] | +0.031 | about equal to +0.032, above +0.015 |
Plain reading: the pairs these tickets use cash together a little more than the round 031 average (+0.068). If makers charge half of that, the 2-game 50x pairs-first edge is gone, even counting Nov 9 and Dec 2. Without those two nights, a charge of about a fifth of the lift kills it. The pairs with both legs at .90 or lower co-cash the most (+0.126), so they are also the ones a fair maker would charge most for.

## T3 — L07/L06 band ladder, 2-game tier-1-first under ANCH10
| band | R_adj | hits / hit dates | build | without top 2 | halves | seeds |
|---|---|---|---|---|---|---|
| 20x | 0.71 [0.38, 1.10] | 353 / 22 | 97% | 0.51 | 0.41 / 0.97 | 0.65–0.73 |
| 50x | 1.19 [0.51, 1.97] | 194 / 17 | 78% | 0.79 | 0.55 / 1.65 | 1.09–1.30 |
| 100x | 1.53 [0.36, 3.16] | 73 / 8 | 46% | 0.62 | 0.37 / 2.11 | 1.26–1.69 |
| 150x | 1.89 [0.07, 4.37] | 32 / 4 | 24% | 0.32 | 0.00 / 3.13 | 1.91–2.81 |
| 200x | 2.85 [0.00, 7.76] | 22 / 3 | 15% | 0.14 | 0.00 / 5.59 | 2.41–3.16 |
- Rising 50 → 100 → 150/200 on 5 of 6 seeds.
- R(200) − R(50) = +1.66 [−0.88, +6.24].
- Call: does not keep rising (preregistered rule: the CI includes 0). Every band is INCONCLUSIVE.
- Plain reading: the point estimates climb with the band, but the higher bands get their R_adj from 3–8 dates. Without the 2 best dates, every band from 50x up is below 1. The climb is a few quiet nights, not a steady lift.

## T4 — L06 single game vs 2 games, ANCH10
| band | 1-game R_adj | 2-game R_adj | 1g − 2g per $1 | call |
|---|---|---|---|---|
| 5x | 0.88 [0.63, 1.12]; build 53%, hit 21.2%, 23 legs | 0.50 [0.36, 0.66]; hit 11.5%, 14 legs | +0.28 [+0.14, +0.44] | CANDIDATE (relative) |
| 10x | 0.54 [0.00, 1.46]; build 9% | 0.55 [0.32, 0.82] | +0.05 [−0.37, +0.62] | EMPTY |
At 5x, the 1g − 2g difference passes:
- LOSO [+0.25, +0.31]
- top date 12%
- without top 2 dates: +0.23 [+0.09, +0.37]
- 4+ game slates: +0.30 [+0.14, +0.46]
- seeds: +0.20 to +0.29
- halves: +0.23 / +0.33

The scoring rule labels it SUPPORTED (in-sample). I record it as a CANDIDATE for two reasons. First, the adverse-markup rerun hasn't been done (the preregistered gap). Second, a 23-legs-in-one-game ticket is priced by a slope fit on only 38 fills. Neither arm beats its price. One game is less bad than two, which is what the concentration mechanism predicts.

## T5 — L19/L20 parked
One leg per player was at or below its own price in two rounds (044, 045), and there is no new pricing input. Parked, no test.

## Who missed
Most-damaging busted legs (main seed, ANCH10 tickets):
- Nov 18 Lane Hutson 2+ (MTL vs NJD, PP defense, .85, captured 19.8 h before tip): 1771
- Nov 2 Marner 2+ (.84, 0.7 h): 1504
- Dec 13 LaCombe 2+ (.87, 44 h): 1178
- Dec 11 Celebrini 2+/3+ (.84, 49 h): 1112
- Nov 18 BOS–DET took out three BOS legs: Geekie 2+ (.93), Zacha 2+ (.92) and Lohrei 1+ (.82)
- Oct 30 Seth Jones 2+ (FLA vs WPG, PP defense, .87)
- Nov 6 Kaprizov 2+/3+ (.81), Nov 9 Dellandrea 1+ (.87)
- Nov 4 LAK–SJS: Panarin 2+/3+ (.96) and Gustafsson 2+ (.96) in the same game

Why: big nights by one team (BOS on Nov 18, LAK on Nov 4) bust several legs in one game, which is the downside of concentration. Separately, stars hit 2+ at .81–.87. Capture lead ranges from 0.7 h to 49 h among these killers, so lead time doesn't separate them (T1), and no rung, ask or role group separates them from the pool in either half.

Pregame signal: none found yet.

## Ledger changes
- L24 → SURVIVING (descriptive): not capture timing; pool-wide early-season excess; no group-relative signal.
- L16 updated with the lift of used pairs. It needs makers to charge under about 45% of the lift (under about 21% without the top 2 dates). Status: FRAGILE (pricing-dependent; gone at a half-lift charge).
- L07 updated with the ladder: INCONCLUSIVE; few-date driven.
- L06 updated: 1-game beats 2-game at 5x is a CANDIDATE (relative; both below implied; adverse pricing pending).
- L19 and L20 → PARKED.
- L22 note: explained by L24.

## Next tests (tagged)
1. L06 (pricing battery, the cheapest falsification of the new CANDIDATE): re-score 1-game vs 2-game at 5x under ANCH10H (+1 se legs-per-game slope), under smooth+kink fitted, and under a flat 2.65. The CANDIDATE stands only if 1-game still wins under all three.
2. L06 + L11 (combination): 1-game 5x with same-player pairs first vs 1-game tier-1-first, under a zero pairs term and a half-lift charge using the bucket lifts measured here (≤ .90 pairs +0.126, > .90 +0.062).
3. L24 (explanation, outcome-side): per-date league scoring (goals per game from settled game results already in the pool files) vs pool excess. If the early-season excess tracks scoring, it's outcomes, not pricing, and no trim can use it.
4. L07/L08 (falsification of the ladder): 2-game 100x and 150x on slates with ≥ 6 games only, without the top 2 dates. If R_adj is still below 1, the high-band climb is a small-slate artifact.
5. L16 (bucket pricing): re-score 2-game 50x pairs-first with a per-pair charge equal to half its bucket's measured lift. That is the fair-maker case; expected to be negative.
