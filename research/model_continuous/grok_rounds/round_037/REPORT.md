# Round 037 — same-player-pairs builds vs tier-1-first at 2-game 50x/100x/250x/500x; 3-game 1000x pairs + trim; freeze of the round-036 pairs rule
Paper only. Prereg and freeze file: PREREG.md and FREEZE_R036_PAIR.md, committed c477bb386 (Dec 16 1:45 AM PT) before any round-037 build or score. Code: run_r037.py (results.txt, results.json, run.log). tickets.csv and seed_tickets.csv are written locally but not committed (size). Pricing and banding everywhere: round-036 SMOOTH+KINK markup (refit, coefficients identical). No fetches, quotes, previews, orders, sells or messages; no recorder or capture touched; snapshots.db, master.db, odds_hist.db, pm.db not opened. Dec 15 and later not scored; the frozen round-028 rule not scored.

## Counterargument first
- **One date carries half of the 50x and 100x gains.** Nov 9 is 52% (50x) and 53% (100x) of the summed PAIR − BASE difference. Leave-one-date-out never flips the sign (50x min +$0.53, 100x min +$0.50), and all 5 extra seeds agree, but it is still 43 exposed dates.
- **The trim arm is untestable.** Dropping top-line forwards at ≤ .85 and PP defensemen at ≤ .87 leaves too few legs to reach 1000x on 3 games: 14 tickets out of 8,600 draws (0.2%), needing ~100 legs. The seed-level −$69 and −$58 numbers come from 1–2 matched tickets and mean nothing.
- **2-game 500x barely builds at the kink markup** (5% of draws, 0 hits in either arm), so that comparison is empty.
- **The round-036 3-game 1000x pairs gain did not replicate as a clear call on a new seed.** It stays positive in every seed but its CI now includes 0, and Dec 12 carries 70–84% of it.
- 6 primaries: 2 SUPPORTED, 1 REFUTED (small), 3 empty.

## Arms (seed 37, 43 dates, 200 draws/date, SMOOTH+KINK markup)
| shape | arm | built | legs | same-player pairs | hit rate (hits, dates) | median pay | R_adj [CI] | $1 P&L |
|---|---|---|---|---|---|---|---|---|
| 2-game 50x | tier-1-first | 0.96 | 35.3 | 7.8 | 3.5% (292, 17) | 41 | 1.47 [0.75, 2.31] | +0.47 |
| 2-game 50x | **pairs first** | 0.96 | 39.2 | 18.5 | **6.0% (498, 22)** | 42 | **2.54 [1.24, 4.25]** | +1.56 |
| 2-game 100x | tier-1-first | 0.82 | 45.9 | 13.5 | 2.8% (194, 14) | 83 | 2.29 [0.96, 3.86] | +1.29 |
| 2-game 100x | **pairs first** | 0.82 | 48.0 | 22.0 | **3.9% (276, 15)** | 83 | **3.27 [1.55, 5.17]** | +2.30 |
| 2-game 250x | tier-1-first | 0.41 | 57.5 | 20.3 | 1.65% (58, 7) | 206 | 3.42 [0.60, 7.46] | +2.44 |
| 2-game 250x | pairs first | 0.41 | 58.9 | 26.5 | 1.56% (55, 6) | 207 | 3.27 [0.56, 7.09] | +2.24 |
| 2-game 500x | both | 0.05 | ~68 | — | 0 | 407 | — | −1.00 |
| 3-game 1000x | tier-1-first | 0.69 | 79.1 | 26.5 | 0.52% (31, 4) | 815 | 4.24 [0.55, 9.64] | +3.28 |
| 3-game 1000x | pairs first | 0.70 | 78.6 | 35.2 | 0.59% (36, 4) | 814 | 4.85 [0.54, 11.48] | +3.85 |
| 3-game 1000x | pairs + trim | 0.00 | 100.3 | 38.0 | 0 (14 tickets) | 813 | — | −1.00 |

## Primary comparisons (paired $1 P&L, both built, date-clustered 95%)
| comparison | diff | call | hit-rate diff | seeds 3701–3705 | leave-one-date-out | top date share |
|---|---|---|---|---|---|---|
| 2-game 50x pairs − tier-1 | **+$1.08 [+0.12, +2.54]** | **SUPPORTED** | +2.5 pts [+0.2, +5.8] | +1.07 to +1.28, 5/5 | [+0.53, +1.25] | Nov 9 52% |
| 2-game 100x pairs − tier-1 | **+$1.02 [+0.06, +2.37]** | **SUPPORTED** | +1.2 pts [+0.04, +2.8] | +0.86 to +1.23, 5/5 | [+0.50, +1.22] | Nov 9 53% |
| 2-game 250x pairs − tier-1 | −$0.19 [−0.46, −0.004] | REFUTED (small) | −0.09 pts | −0.17 to −0.75, 5/5 | [−0.21, −0.08] | Dec 12 64% |
| 2-game 500x pairs − tier-1 | 0 (406 tickets, 0 hits) | empty | — | — | — | — |
| 3-game 1000x pairs+trim − pairs | 14 tickets | empty | — | — | — | — |
| 3-game 1000x pairs+trim − tier-1 | 14 tickets | empty | — | — | — | — |
Secondary (round-036 replication): 3-game 1000x pairs − tier-1 at SMOOTH+KINK +$0.65 [−0.04, +1.79], 5/5 seeds non-negative (+0.00 to +0.68), Dec 12 84%. At SMOOTH (round-036 banding) on seed 37: +$1.32 [−0.37, +3.57], seeds +0.94 to +1.73. Both INCONCLUSIVE on this seed.

## Rollover (descriptive; $1 rolled into the same arm on the next slate date)
| arm | consecutive date pairs | both days hit | rollover R | median 2-step payout |
|---|---|---|---|---|
| 50x tier-1-first | 42 | 7 | 1.73 | 1,708 |
| **50x pairs first** | 42 | **10** | **6.18** | 1,743 |
| 100x tier-1-first | 40 | 4 | 1.74 | 6,818 |
| **100x pairs first** | 40 | 5 | **5.14** | 6,897 |
A 50x pairs ticket rolled once reaches ~1,700x; it cashed both days on 10 of 42 consecutive date pairs. The R values are descriptive (date-level hit rates multiplied, no CI) and lean on correlated multi-hit dates.

## Who missed
Repeat killers across every band are the same: Marner 2+ PTS at .84 (TOP), LaCombe 2+ at .87 and Gostisbehere 2+ at .86 (PP defensemen), Robert Thomas 2+ at .80. At 250x the pairs build adds tier-2 TOP legs like Geekie 2+ at .93, which is why pairs lose slightly there: pairs need both of a star's legs, and at 250x the extra pair legs are the high-ask TOP rungs that bust together on loud nights.

## Verdict
- **For Blaine's 50x and 100x idea, pairs-first builds are the best lead so far.** 2-game 50x: +$1.08 per $1 [+0.12, +2.54], hit rate 6.0% vs 3.5%, R 2.54 [1.24, 4.25]. 2-game 100x: +$1.02 [+0.06, +2.37], R 3.27 [1.55, 5.17]. Both stable across 5 seeds and every leave-one-date-out run, but Nov 9 carries about half.
- **At 250x, pairs first is slightly worse** (−$0.19 [−0.46, −0.004]); tier-1-first stays the 250x build (R 3.42 [0.60, 7.46]).
- **2-game 500x needs a different shape:** at the kink markup it builds on only 5% of draws.
- **The trim arm can't reach 1000x on 3 games**; the 1000x trim idea needs more games or a lower band.
- **3-game 1000x pairs still leans positive** (+$0.65 [−0.04, +1.79]) but is not a clean call on a new seed and is Dec-12-heavy.
- **Rollover:** 50x pairs rolled once looks promising descriptively (R 6.18, 10 of 42 day-pairs cash both days).
- Confidence: moderate on the 50x/100x pairs lead (seed- and LOSO-stable, one heavy date); low on 1000x.

## Freeze
FREEZE_R036_PAIR.md freezes the round-036 3-game 1000x pairs rule (SMOOTH markup, seed 3616) for slates Dec 16 or later only, once DFO captures resume. Not scored here.

## Ticket building
No live change. Paper guidance: pairs-first for 50x and 100x; tier-1-first for 250x; 3-game pairs for 1000x stays a lead under the freeze.

## Held-out
Held-out scored: 0 slates. Promotions: 0.

## Next test
Round 038: freeze the 2-game 50x and 100x pairs-first rules (plus a 50x two-day rollover rule) for held-out slates after Dec 15. In-sample, test 2-game 500x with the kink markup using 3 games, and the trim arm at 3-game 500x and 4-game 1000x where it can build. Also test whether pairs help at 250x if only tier-1 pairs are used (drop the high-ask TOP pair rungs).

VERDICT_SUMMARY: pairs-first beats tier-1-first at 2-game 50x +$1.08 [+0.12, +2.54] (hit 6.0% vs 3.5%, R 2.54 vs 1.47) and 100x +$1.02 [+0.06, +2.37] (R 3.27 vs 2.29), both 5/5 seeds and LOSO-stable but Nov 9 ~half; 250x pairs −$0.19 [−0.46, −0.004] REFUTED (small); 2-game 500x and 3-game 1000x pairs+trim barely build (empty); 3-game 1000x pairs − tier-1 +$0.65 [−0.04, +1.79] INC, Dec 12 84%; 50x pairs rollover R 6.18 (descriptive); round-036 PAIR 1000x rule frozen for Dec 16+; exposed only; no ticket change; confidence: moderate (50x/100x), low (1000x)
