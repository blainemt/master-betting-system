# Round 044 report (paper only)
Prereg 8eeaeda05 (committed before any round 044 build). Second round under EXPONENTIAL_LOOP.md. Exposed slates Oct 22 – Dec 14 only. Nothing on Dec 15 or later and no frozen rule was scored. No live quote, preview or order.

VERDICT_SUMMARY: Nothing is SUPPORTED, and two leads fall. (1) L07, the 2-game 250x edge: once the 2.65 markup is anchored to the 4 real NHL fills and allowed to rise with legs per game, the shape barely builds (10% of draws, 3 hits on 1 date, R_adj 0.74 [0.00, 2.70]: EMPTY). The shape that real fills actually support, at most 3 legs per game across 10 games, runs well below its price at 50x: 0.24 [0.08, 0.44] anchored, 0.51 [0.22, 0.87] fitted. So that is REFUTED, and the edge only exists where nobody has shown a real price. (2) L21, pairs at .90 or lower: the falsification arm (pairs with a leg above .90) does just as well, PAIRLO − PAIRHI −$0.09 [−0.68, +0.47] zero and +$0.19 [−0.07, +0.49] half charge. So the ".90 or lower" part is not what helps, and against tier-1-first it is +$0.20 [+0.03, +0.47] with the pairs term at 0 but +$0.005 [−0.04, +0.06] under the half charge. One leg per player's own price at 5-game 500x: R_adj 1.07 [0.21, 2.21] (INCONCLUSIVE). At 6-game 1000x: 0 hits (EMPTY). Assists 2+ drop: INCONCLUSIVE at 50x, EMPTY at 250x. The first-half killer excess (+4.2 pts) fell to +0.3 pts in the second half. PAIRLO rollover: +$0.70 [−0.00, +1.50] with zero pairs term, −$0.36 [−1.02, +0.10] under the half charge (INCONCLUSIVE).

## Design notes
Same pool, bands, draws and bootstrap as round 043. Seeds 44 + 4401–4405. One tightening relative to round 043: the 4+ game slate check now needs its CI to exclude 0 (or 1), not just keep the sign. About 45 cells were scored this round, on the same Oct 22 – Dec 14 slates that rounds 017–043 have already scored many hundreds of times with no independent check. Read the CIs with that in mind.

## T1 — L07 pricing support
Anchored markup: ln M = ln 2.65 − 0.0024·(legs − 33) + 0.0392·(max legs per game − 3). 33 and 3 come from the 4 real NHL prop fills (Nov 28), and the slopes are the fitted smooth+kink slopes. ANCHQ also adds the fitted price-level slopes, and ANCH125 is ANCH × 1.25.
| cell | ANCH | ANCHQ | ANCH125 | fitted smooth+kink (ref) | call |
|---|---|---|---|---|---|
| 2-game 250x tier-1-first | 0.74 [0.00, 2.70]; build 10%, 3 hits on 1 date, about 64 legs, 34 per game | build 1%, 0 hits | build 7%, 0 hits | — (round 043: 4.30 [0.84, 8.91]) | EMPTY |
| 10-game, ≤3 legs per game, 50x | 0.24 [0.08, 0.44]; build 100%, 28 legs | 0.30 [0.09, 0.57] | 0.14 [0.05, 0.25] | 0.51 [0.22, 0.87] | REFUTED (below implied) |
| same, 100x | 0.07 [0.00, 0.18]; 2 hit dates | 0.13 [0.00, 0.34] | build 12%, 0 hits | 0.46 [0.16, 0.87] | EMPTY by rule (2 hit dates); every estimate far below 1 |
| same, 250x | build 0% | 0% | 0% | build 3%, 0 hits | EMPTY |
In plain terms, the 2-game edge needs about 28–34 legs per game. If the maker charges for legs-per-game concentration at the fitted rate, the markup is about 3 times larger, about 8.5x instead of 2.65, and the ticket hardly ever reaches 250x. The shape that does have pricing support (about 3 legs per game, spread over many games) loses even before markup: 28 legs across 10 games all have to cash, and the games don't move together. This fits L06 and L08: the cash comes from one quiet game, and spreading removes it. L07 moves to REVERSED (pricing). The only open question left is the real markup on concentrated 2-game NHL stacks, which paper data cannot settle.

## T2 — L21 falsification, 2-game 50x (co-primary ZERO + CORRH)
| comparison | ZERO | CORRH | FIT (ref) | call |
|---|---|---|---|---|
| PAIRLO − PAIRHI | −0.09 [−0.68, +0.47] | +0.19 [−0.07, +0.49] | −0.32 [−0.96, +0.23] | INCONCLUSIVE: ≤ .90 does not beat > .90 |
| PAIRLO − BASE | +0.20 [+0.03, +0.47] (Nov 9 55%) | +0.005 [−0.04, +0.06] | +0.15 [−0.02, +0.43] | INCONCLUSIVE |
| PAIRHI − BASE | +0.29 [−0.29, +0.95] | −0.19 [−0.49, +0.08] | +0.47 [−0.13, +1.20] | INCONCLUSIVE |
| PAIRLO − BASE without Nov 9 | +0.09 [+0.01, +0.20] | −0.01 [−0.05, +0.03] | — | INCONCLUSIVE |
| PAIRLO − BASE, 4+ game slates | +0.09 [+0.00, +0.22] | −0.01 [−0.06, +0.04] | — | INCONCLUSIVE |
Every pairs arm helps when overlap is free (zero) and stops helping once makers charge half the co-cash lift. The ≤ .90 filter doesn't change that. Its preregistered falsification failed: the arm with legs above .90 does as well. L21 is REVERSED as a separate mechanism and folds back into L16, the generic 2-game 50x pairs result, which still depends on the pairs price. Note also that round 043's main seed had PAIRLO − BASE under the half charge at +0.09 [+0.01, +0.22], and seed 44 gives +0.005. The CORRH CI at a single seed is seed-sensitive.

## T3 — L20 one leg per player's own price (ZERO; CAP's price doesn't depend on the pairs term)
| cell | CAP R_adj | tier-1-first R_adj (ref) | call |
|---|---|---|---|
| 5-game 500x | 1.07 [0.21, 2.21]; 15 hits on 5 of 30 dates; LOSO min 0.66; halves 0.00 / 2.01; seeds 0.64–1.14 | 0.86 [0.21, 1.65] | INCONCLUSIVE |
| 6-game 1000x | 0 hits on 26 dates (build 100%) | 0.48 [0.00, 1.27], 3 hits | EMPTY (0 hits) |
CAP builds everywhere but runs at about its price. It is not an edge, and like L23 it is spread thin, with up to 11 legs in the busiest game.

## T4 — L22 drop assists 2+ legs at .84–.90 on top-line forwards and PP defensemen (co-primary FIT + ZERO, Nov 19 – Dec 14)
Rule check on Oct 22 – Nov 18: the group (n 375) busted +5.7 pts over implied vs +3.5 for the pool, so the drop was turned on. It removed 503 second-half legs.
| cell | FIT | ZERO | call |
|---|---|---|---|
| 2-game 50x | −0.06 [−0.42, +0.39] | +0.02 [−0.43, +0.60] | INCONCLUSIVE |
| 2-game 250x | +0.26 [+0.00, +0.73]; DROP builds 13%, 2 hit dates | +1.67 [−4.22, +9.22]; builds 5% | EMPTY |
The pattern didn't last. Assists 2+ busted +4.2 pts over implied in the first half and only +0.3 pts in the second. Together with round 043 C5, that makes two nulls on the repeat-killer mechanism, so L22 is parked (2.4).

## T5 — PAIRLO 50x two-day rollover vs tier-1-first rollover
- ZERO: +0.70 [−0.00, +1.50] over 42 date pairs, 4 up and 2 down; top pair 36%; seeds +0.36 to +0.71.
- CORRH: −0.36 [−1.02, +0.10], 1 up and 2 down.
- FIT: +0.60 [−0.82, +2.41].
- Call: INCONCLUSIVE.

Date pairs where either arm cashed (ZERO, of about 200 draws):
| days | PAIRLO cashed | BASE cashed | mean diff per $1 |
|---|---|---|---|
| Nov 9 → 10 | 4 | 3 | +10.11 |
| Nov 23 → 25 | 1 | 0 | +10.76 |
| Nov 27 → 28 | 1 | 1 | −0.27 |
| Dec 2 → 3 | 1 | 0 | +8.74 |
| Dec 5 → 6 | 1 | 1 | +0.52 |
| Dec 6 → 7 | 1 | 1 | −0.33 |
Rollovers cash on 6 of 42 date pairs, at most 4 of 200 draws per pair. With so few cashes, one ticket decides each pair.

## Who missed
Most-damaging busted legs (main seed, ZERO and ANCH tickets, all arms):
- Nov 23 Matt Boldy 2+/3+ (MIN at SJS, top line, .87): 1137
- Dec 8 Sebastian Aho 2+/3+ (CAR vs NYR, top line, .88): 1060
- Dec 6 Morgan Barron 1+/2+ (WPG at ANA, low line, .94): 1059
- Nov 18 Lane Hutson 2+ (PP defenseman, .85): 1046
- Nov 17 Leon Draisaitl 2+/3+ (.85): 1018
- Nov 23 Nick Paul 1+/2+ (second PP unit, .95): 1004
- Dec 6 Matthew Wood 1+/2+ (.93), Dec 14 Dylan Larkin 2+ (.94), Nov 8 Malkin 2+ (.95), Nov 30 Taylor Hall and Seth Jarvis 2+ (.94–.95, same CAR–NYR game), Dec 10 LaCombe 2+ (.87)

Why: this round's arms used more legs per game (S3, CAP), so many of the killers are high-ask .93–.95 legs on depth or second-unit players. Busts beyond implied are largest at the edges of the ask range: ≤ .84 +2.0 pts, .84–.87 +0.6, .87–.90 +1.1, .90–.93 +2.1, > .93 +2.0. They are also largest on 1+ rungs (+3.4 pts vs +1.6 on 2+). That is the opposite of the L22 premise, which targeted .84–.90. Nov 30 CAR–NYR shows the same-game double bust again.

Pregame signal: none found yet. Where to look next is a rung-and-ask filter (drop 1+ rungs and > .93 asks), learned on the first half. That is L02's low-rungs mechanism extended, and it is not a quiet-night signal.

## Ledger changes
- L07 → REVERSED (pricing): EMPTY under the anchored markup, and its supported shape is REFUTED.
- L21 → REVERSED (falsification failed): folded into L16.
- L16 updated with round 044 (positive at zero only).
- L20 updated with CAP's own R_adj.
- L22 → PARKED (two nulls; killer excess did not persist).
- Added L23: the supported 3-per-game shape runs far below implied.

## Next tests (tagged)
1. L06/L08 + pricing (falsification of the anchored maxgame slope): refit the maxgame slope on fills with 10+ legs in one game only (NBA same-game builds exist at 18–27 per game), and re-price 2-game 50x and 100x. Those bands build at lower legs per game, so the anchored markup is closer to support.
2. L02 extended (Who missed): drop 1+ rungs and asks above .93 at 2-game 50x and 3-game 500x, with the rule fixed on the first half and scored on the second.
3. L20 (CAP, other band): CAP's own R_adj at 4-game 250x and 5-game 250x, for more hit dates. It stands only if R_adj CI > 1 at both.
4. L16 (pairs price bound, assumption-free): find the pairs term that makes 2-game 50x pairs-first break even vs tier-1-first, and compare it with the measured co-cash lift (+0.068). A breakeven below +0.031 means the lead needs makers to under-charge overlap.
5. L06 (concentration, falsification): 1-game stacks at 50x vs 2-game at 50x under the same anchored markup. If concentration is the mechanism, 1-game should win on hit rate per implied.
