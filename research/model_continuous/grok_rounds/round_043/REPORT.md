# Round 043 report (paper only)
Prereg a5ba52f0c (committed before any round 043 build). First round under EXPONENTIAL_LOOP.md. Exposed slates Oct 22 – Dec 14 only; nothing on Dec 15 or later and no frozen rule was scored. No live quote, preview or order.

VERDICT_SUMMARY: Of 5 children, one passes its preregistered rule: 2-game 250x tier-1-first, rebuilt and paid at the observed NHL-prop markup 2.65, R_adj 5.00 [1.18, 9.77]. It passes leave-one-date-out, halves, seeds and 4+ game slates, but the markup it rides on has no support: it fails at an adverse 3.31 (3.96 [0.90, 7.96]), and the tickets are about 56 legs on 2 games, while the only real NHL prop fills are 25–42 legs on 13 games. Ledger: FRAGILE (pricing). One leg per player with more games now builds on about 100% of draws at 3-, 4-, 5- and 6-game shapes but does not beat tier-1-first under the fitted or zero pairs term. Pairs with both legs at .90 or lower at 2-game 50x lean positive in every markup (zero +$0.19 [−0.03, +0.54], half charge +$0.09 [+0.01, +0.22]) but the zero-term CI touches 0 and Nov 9 carries 84%: INCONCLUSIVE. Lowest-asks-first at 50x, its rollover, and state-specific repeat-killer avoidance: all INCONCLUSIVE. Round 042 is recorded as L19 (CAP at 2 games is negative, and the battery shows it fails halves at 100x).

## 0. Round 042 through the 2.2 battery → ledger L19 (stress042.txt)
No rebuild. From round_042 outputs:
- Pricing: CAP pays the same under every pairs term. CAP − BASE flips sign with the term, because BASE's price depends on it: 2-game 50x is −$0.16 fitted, −$0.16 zero, +$0.01 half charge, +$0.13 full charge, and every CI crosses 0 except fitted 100x (−$0.96 [−2.20, −0.08]). Support: 104 of 236 real fills have NHL legs and no repeated players, so CAP's shape (one leg per player) is the best-supported shape for pricing.
- Halves (≤ Nov 18 vs after): 50x fitted −0.22 / −0.12 and zero −0.06 / −0.25 (same sign in both halves). 100x fitted −0.16 / −1.76: the second half carries it.
- 4+ game slates: 50x −0.11 [−0.27, +0.06] fitted, −0.17 [−0.44, +0.09] zero. 100x −1.09 [−2.43, −0.09] fitted.
- Build rate: 2-game 250x and 3-game 500x/1000x CAP are EMPTY (3, 1 and 0 hit dates or fewer).
- L19: one leg per player does not beat tier-1-first at 2-game 50x/100x. Status: SURVIVING (negative), pricing-independent on the CAP side. Its one useful property is that CAP's price is independent of the pairs term.

## Common design
Same pool, tiers, bands and smooth+kink markup as rounds 041/042. 200 draws per date, arms share games within a draw, main seed 43 plus 4301–4305. Paired $1 P&L difference, date-equal weight, 2000-rep date bootstrap. Battery on every comparison: LOSO sign, top-date share, 4+ game slates, 5 seeds, halves, build rate. One code fix after launch: the ZERO main-seed process stopped while writing avoid_rule.json (a JSON type error) and was re-run after a one-line cast fix. The build logic was not changed.

Looks: this round scored about 35 cells. Across rounds 017–043, the same Oct 22 – Dec 14 slates have been scored many hundreds of times (rough count), with no independent check since. Read every CI with that in mind.

## C1 — one leg per player with more games (L19 child). Co-primary FIT + ZERO; ROBUST if CORRH + CORR also pass
CAP now builds on 97–100% of draws in every cell (round 042's 2-game/3-game CAP was EMPTY at 250x+).
| cell | FIT | ZERO | CORRH | CORR | call |
|---|---|---|---|---|---|
| 3-game 100x | −0.18 [−0.46, +0.10] | −0.08 [−0.34, +0.22] | +0.12 [−0.04, +0.32] | +0.12 [−0.12, +0.40] | INCONCLUSIVE |
| 4-game 250x | −0.06 [−0.48, +0.34] | −0.10 [−0.42, +0.15] | −0.07 [−0.43, +0.41] | +0.19 [−0.12, +0.53] | INCONCLUSIVE |
| 5-game 500x | −0.00 [−0.44, +0.37] | +0.07 [−0.42, +0.64] | +0.31 [−0.33, +1.09] | +0.14 [−0.01, +0.35] | INCONCLUSIVE |
| 6-game 1000x | +0.48 [−0.00, +1.10] | −0.95 [−2.21, +0.00] | −0.33 [−0.98, +0.00] | +0.15 [−0.33, +0.64] | INCONCLUSIVE |
Hits are thin at the top: 6-game 1000x CAP/BASE hit 5/2 tickets (fitted) and 1/7 (zero), on 2–4 dates. Seeds flip sign in every cell. Plain reading: spreading one leg per player over more games makes CAP buildable, but it is no better than tier-1-first on the same games. The sign tracks the pairs term on BASE's side, not anything CAP does.

## C2 — pairs with both legs at .90 or lower first (L11 + L17 child). Co-primary ZERO + CORRH
| cell | ZERO | CORRH | FIT (ref) | call |
|---|---|---|---|---|
| 2-game 50x | +0.19 [−0.03, +0.54] | +0.09 [+0.01, +0.22] | +0.17 [−0.01, +0.45] | INCONCLUSIVE |
| 2-game 100x | +0.07 [−0.02, +0.17] | −0.10 [−0.35, +0.12] (build 29%) | −0.04 [−0.21, +0.13] | INCONCLUSIVE |
At 50x: all 15 seed runs across the three markups are positive, LOSO keeps the sign, and both halves are positive. But the zero-term CI touches 0, Nov 9 carries 84% under zero (54% under the half charge), and on 4+ game slates it shrinks to +0.02 [−0.06, +0.12] (zero) and +0.04 [−0.00, +0.10] (half charge). PAIRLO 50x tickets hit 3.5% vs 3.1% for tier-1-first (R_adj 1.47 vs 1.28, zero markup). This is the closest thing to a pricing-robust pairs lead so far, and it has the same quiet-small-slate dependence as before.

## C3 — fewer, lower-ask legs (L04 child). Co-primary FIT + ZERO
- 2-game 50x LOW − BASE: fitted −0.08 [−0.49, +0.22], zero +0.01 [−0.21, +0.21], half charge +0.06 [−0.11, +0.28]. All 5 zero-term seeds are negative. LOW uses 30 legs vs 37 (median), at a mean ask of .862 vs .877, and the hit rate is the same (3.09% vs 3.07%). INCONCLUSIVE. Going after the lowest asks gives up as much hit rate as the shorter ticket saves.
- 2-game 100x (secondary): fitted −0.29 [−0.61, +0.01], zero −0.14 [−0.41, +0.11]. LOSO and halves are negative throughout: leaning worse.
- 50x two-day rollover, LOW − BASE: zero −0.02 [−0.81, +0.68] over 42 date pairs, only 2 of them positive. Fitted +0.06 [−1.12, +1.03]. INCONCLUSIVE. Rollovers cash on so few date pairs that this test cannot separate the two arms.

## C4 — 2-game 250x at the observed NHL-prop markup 2.65 (L07 child)
Tier-1-first was rebuilt so the payout after a flat 2.65 markup lands in the 250x band, and paid at that price.
| markup | R_adj | hits / hit dates | build | LOSO min | halves | 4+ game | seeds |
|---|---|---|---|---|---|---|---|
| flat 2.65 | 5.00 [1.18, 9.77] | 105 / 9 of 38 | 51% | 3.34 | 5.10 / 4.94 | 5.92 [1.38, 11.63] | 5.35, 4.69, 4.76, 4.79, 5.04 |
| flat 3.31 (adverse) | 3.96 [0.90, 7.96] | 66 / 7 | 40% | 2.58 | 0.17 / 6.02 | 4.59 [1.02, 9.14] | 3.2–4.7 |
| smooth+kink, zero | 3.30 [0.10, 8.41] | 30 / 4 | 22% | 1.41 | 0.00 / 5.47 | — | 2.4–3.5 |
| smooth+kink, fitted | 4.30 [0.84, 8.91] | 73 / 7 | 41% | 2.35 | 0.53 / 6.17 | — | 3.4–4.5 |
The preregistered call is SUPPORTED above implied (in-sample) at 2.65: the top date is Nov 4 with 35% of hits, and every battery item passes. Battery item 1 (pricing) fails, though: at 3.31 and under both smooth+kink fits the CI includes 1. Support is also zero. These tickets have a median of 56 legs on 2 games (about 28 per game), while the 4 real NHL prop fills behind 2.65 are 25–42 legs spread over 13 games, and markups rise with legs and with legs per game (L03, L14). This differs from Blindspots 156 (1.95 [0.59, 3.56]), which divided raw-250x tickets' payout by 2.65. Here the tickets are rebuilt to net 250x after 2.65. Ledger L07 stays FRAGILE, now for pricing support only. No freeze.

## C5 — avoid repeat-killer legs only in the state where they busted (L22 child). Co-primary FIT + ZERO, scored Nov 19 – Dec 14
The rule was learned on Oct 22 – Nov 18 (state = home or away). It avoids Marner 2+ (home and away), LaCombe 2+ (both), Gostisbehere 2+ (both), Robert Thomas 2+ (home only) and Celebrini 2+ (away only). That removes 67 second-half legs and touches 48% of draws. In three of the five players the "state" rule ended up covering both states.
| cell | FIT | ZERO | call |
|---|---|---|---|
| 2-game 50x | +0.05 [−0.17, +0.32] | +0.06 [−0.08, +0.21] | INCONCLUSIVE |
| 2-game 100x | −0.03 [−0.31, +0.21] | +0.05 [−0.16, +0.27] | INCONCLUSIVE |
| 2-game 250x | −0.16 [−1.07, +0.78] | +0.58 [−0.23, +1.78] (build 21%) | INCONCLUSIVE |
Seeds split in every cell. The halves check does not apply, since scoring is second-half only by design.

## Who missed
Most-damaging busted legs (main seed, zero markup and flat 2.65, all arms; counts are paper tickets killed):
- Nov 2 Mitch Marner 2+ (points, VGK at BOS, top line, .84): 2442
- Dec 13 Jackson LaCombe 2+ (ANA at TOR, PP defenseman, .87; both teams on back-to-backs): 2369
- Dec 13 John Carlson 2+ (TBL at STL, PP defenseman, .90; both on back-to-backs): 2313
- Dec 11 Macklin Celebrini 2+/3+ (SJS vs LAK, top line, .84): 2307
- Dec 7 Marco Rossi 2+ (top line, .93), Nov 18 Lane Hutson 2+ (PP defenseman, .85), Dec 13 Gage Goncalves 2+ (.94), Dec 6 Matthew Wood 1+/2+ (second PP unit, .93), Nov 23 Matt Boldy 2+/3+ (.87), Nov 15 Celebrini again (.88)

Why: almost all are 2+ rungs, mostly assists 2+, on top-line forwards and power-play defensemen asked at .84–.90. These are the legs most exposed to a big night by one player. Dec 13 TBL–STL killed two legs in the same game (Carlson and Goncalves), which is the correlated-bust side of L06.

Pregame signal: none found yet. Every bucket busts about 1.5–3 points above its implied rate (home +1.5, away +1.9, top line +1.5, PP defenseman +1.8, second PP unit +2.9, tier 1 +1.6, tier 2 +1.8), so the asks run a little rich everywhere rather than in one role. One loose lead: legs where the team was on a back-to-back busted at +0.3 points over implied vs +2.1 for rested teams (n 1388 vs 8907). That is a quiet-night-type signal, which stays parked (L09) until a new data source appears. Where to look next: per-leg assists 2+ asks at .84–.90 against an independent assists projection.

## Not run
Every requested child was run. Pregame quiet-night signals stayed parked. No new freeze.

## Next tests (3–5 children, tagged)
1. L07 (pricing support), the cheapest falsification of the load-bearing assumption: re-score C4 with a markup anchored at 2.65 for the 4 real NHL fills but rising with legs per game by the fitted legs/maxgame slopes. Also cap legs per game near the real fills (about 3 legs per game × more games) so the ticket shape has support.
2. L21 (pairs ≤ .90 at 50x): a falsification arm with pairs that have any leg above .90 first, at 2-game 50x under zero and half charge, plus a version without Nov 9 and 4+ game slates only. The lead stands only if ≤ .90 beats > .90.
3. L20 (CAP, more games): score CAP's own R_adj against 1 at 5- and 6-game 500x/1000x. CAP's price does not depend on the pairs term, and the shape has 104 supported fills. This asks whether a 1000x ticket can beat its price on a well-supported shape, rather than CAP vs BASE.
4. L22 (who missed): drop only assists 2+ legs asked at .84–.90 on top-line forwards and PP defensemen (a leg-and-rung trim, not role-wide) at 2-game 50x and 250x, scored on the second half with the drop rule fixed from the first half.
5. L04 + L21 combination: PAIRLO 50x two-day rollover vs tier-1-first rollover, with the result reported per date pair, since rollovers cash on only 2–4 of 42 pairs.
