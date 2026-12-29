# Round 045 report (paper only)
Prereg 4f60d5d11 (committed before any round 045 build). Third round under EXPONENTIAL_LOOP.md. Blindspots pass 158 (c6bd43b0d) was added to the battery: every comparison also reports its result without the top 2 dates and the top-date share. Exposed slates Oct 22 – Dec 14 only. Nothing on Dec 15 or later and no frozen rule was scored. No live quote, preview or order.

VERDICT_SUMMARY: Nothing is SUPPORTED. (1) With the legs-per-game slope refit on real fills that have 10+ legs in one game (+0.028 vs +0.039), 2-game tier-1-first is near its price: 50x R_adj 1.21 [0.55, 1.97], 100x 1.53 [0.42, 3.04], both INCONCLUSIVE. Without the top 2 dates they drop to 0.84 and 0.73. (2) Dropping asks above .93 (the rule turned on; 1+ rungs did not qualify) is INCONCLUSIVE at 2-game 50x and 3-game 500x. (3) One leg per player at its own price is below implied at 4-game 250x, 0.55 [0.17, 0.98], and 0.61 [0.22, 1.11] at 5-game: no edge. (4) The 2-game 50x pairs-first lead breaks even at a pairs term of +0.032 [+0.007, +0.068], which is exactly the half co-cash charge. Without Nov 9 and Dec 2 it breaks even at +0.015 [below grid, +0.028]. So it needs makers to charge less than half the measured overlap. With the pass-158 check it is FRAGILE: zero term +$0.72 [+0.02, +1.60], but +$0.20 [−0.17, +0.55] without the top 2 dates. (5) A single game cannot reach 20x or 50x after markup (builds 0–1%), so the single-game falsification is EMPTY. Who missed: asks under-priced busts by +3 to +5 pts in every bucket in the first half and by about 0 in the second half. Leg-group trims learned on the first half therefore can't carry over.

## Design notes
Same pool, bands, draws and bootstrap as rounds 043/044. Seeds 45 + 4501–4505. New battery item from pass 158: the estimate without the top 2 dates must keep the sign, and its CI and the top-date share are reported. One scoring-code fix before the final run: the first breakeven pass dropped every date missing at any grid point, which left only 2 dates. The final version uses each grid point's own dates, and that is the version reported. About 40 cells were scored this round, on the same Oct 22 – Dec 14 slates that have been scored many hundreds of times with no independent check.

## T1 — legs-per-game slope refit (L07/L23 pricing)
I refit on the 38 real fills with maxgame ≥ 10 (24 of them include NHL): legs +0.0081 (se 0.0043), max legs per game +0.0281 (se 0.0097). ANCH10 = 2.65 at the 4 real NHL fills, rising by these slopes. ANCH10H uses the legs-per-game slope + 1 se. ANCH = round 044's slopes.
| cell | ANCH10 | ANCH10H (adverse) | ANCH (044) | call |
|---|---|---|---|---|
| 2-game 50x | 1.21 [0.55, 1.97]; build 78%, 197 hits on 15 of 41 dates, 45 legs (25 per game); LOSO min 0.99; top 21%; w/o top 2 0.84; halves 0.68 / 1.59; seeds 1.10–1.29 | 1.00 [0.39, 1.73] | 1.19 [0.49, 2.04] | INCONCLUSIVE |
| 2-game 100x | 1.53 [0.42, 3.04]; build 47%, 74 hits on 8 dates; top 41%; w/o top 2 0.73; halves 0.19 / 2.18; seeds 1.35–1.72 | 1.39 [0.15, 3.05] (build 30%) | 1.57 [0.35, 3.19] | INCONCLUSIVE |
In plain terms, at a realistic concentration charge, 2-game stacks at 50x and 100x land around their price, with seeds a little above 1. That is not the 5x of round 043. Without the 2 best dates both drop below 1. The refit slope is only about 30% smaller than round 044's, so 250x stays out of reach.

## T2 — drop asks above .93 (L02 extended; second half only, co-primary FIT + ZERO)
Rule check on Oct 22 – Nov 18: asks above .93 busted +4.1 pts over implied vs +3.5 for the pool, so they were dropped (1,860 second-half legs). 1+ rungs busted +3.1 and were kept.
| cell | FIT | ZERO | call |
|---|---|---|---|
| 2-game 50x | −0.10 [−0.27, +0.08]; w/o top 2 −0.01 | +0.02 [−0.11, +0.16]; top date 260% of the net; w/o top 2 −0.05 [−0.15, +0.02] | INCONCLUSIVE |
| 3-game 500x | −0.08 [−0.42, +0.29]; w/o top 2 +0.14 [−0.02, +0.44] | −0.18 [−0.62, +0.09]; w/o top 2 +0.04 [+0.00, +0.10] | INCONCLUSIVE |
Seeds split in every cell. In the second half, legs above .93 busted only +0.2 pts over implied, so there was little left to remove (see Who missed).

## T3 — one leg per player at its own price (L20; ZERO, which doesn't move CAP's price)
| cell | CAP R_adj | tier-1-first R_adj | notes |
|---|---|---|---|
| 4-game 250x | 0.55 [0.17, 0.98]; 19 hits on 7 of 37 dates; w/o top 2 0.37; halves 0.00 / 1.02; seeds 0.89–1.18 | 0.90 [0.26, 1.65] | below implied at the main seed |
| 5-game 250x | 0.61 [0.22, 1.11]; 17 hits on 7 of 30 dates; w/o top 2 0.39; seeds 0.58–1.08 | 0.76 [0.22, 1.37] | — |
Call: INCONCLUSIVE overall. 4-game alone is below implied, and every seed is at or below about 1.2. Together with round 044 (5-game 500x 1.07, 6-game 1000x 0 hits), one leg per player runs at or below its price wherever it builds.

## T4 — pairs-term breakeven for 2-game 50x pairs-first (L16)
PAIR − BASE, date-equal $1 diff, by pairs term e (dates, PAIR/BASE build rate):
| e | all dates | without Nov 9 + Dec 2 |
|---|---|---|
| −0.0137 (fitted) | +1.16 (43 d, 96%/96%) | +0.30 |
| 0 | +0.72 (93%/93%) | +0.20 |
| +0.010 | +0.47 | +0.11 |
| +0.020 | +0.26 | −0.10 |
| +0.031 (half lift) | +0.01 (70%/73%) | −0.21 |
| +0.045 | −0.20 (51%/60%) | −0.30 |
| +0.068 (full lift) | −0.03 (21 d, 12%/34%) | −0.03 |
| +0.100 | 0 (2 d, PAIR builds 0%) | 0 |
- Breakeven e* = +0.032 [+0.007, +0.068], with seeds at +0.029 to +0.034. That is right at the half lift (+0.031) and below the full lift (+0.068).
- Without Nov 9 and Dec 2, e* = +0.015 [below −0.014, +0.028], with seeds +0.013 to +0.017. That is below even the half lift.
- Pass 158 on L16 (seed 45): zero term +0.72 [+0.02, +1.60], top date Nov 9 44%, without top 2 +0.20 [−0.17, +0.55], 4+ game slates +0.23 [−0.17, +0.60]. Fitted term +1.16 [+0.14, +2.59], without top 2 +0.30 [−0.06, +0.66]. Call: FRAGILE (fails the 4+ game CI, and the CI without the top 2 dates includes 0). At the half charge: +0.01 [−0.35, +0.51], and without the top 2 dates −0.21 [−0.47, −0.02].
- Plain reading: the pairs lead is worth money only if makers charge less than about half of how much same-player points and assists actually cash together. Outside its two big quiet nights, it needs them to charge less than about a quarter.

## T5 — single game vs 2 games (L06 falsification)
One game cannot build to 50x (0% of draws) or to 20x (1%) under either anchored markup: one game has about 20 legs, and the markup rises with legs per game. EMPTY. Side result: 2-game tier-1-first under ANCH10 rises with the band: 20x 0.69 [0.37, 1.06] (343 hits), 50x 1.21, 100x 1.53. That fits the concentration mechanism (more legs per game means more of the payoff rides on one quiet game), but it does not test it.

## Who missed
Most-damaging busted legs (main seed, ZERO and ANCH10 tickets):
- Dec 13 LaCombe 2+ (ANA at TOR, PP defenseman, .87): 2211
- Nov 2 Marner 2+ (.84): 1800
- Dec 13 Carlson 2+ (TBL at STL, .90) and Goncalves 2+ (.94), same game: 1739 and 1637
- Celebrini 2+/3+ on Dec 11 (.84) and Nov 15 (.88): 1718 and 1618
- Zach Benson 2+ on Nov 22 (.92) and Dec 4 (.94)
- Dec 7 Rossi 2+ (.93), Nov 22 Bertuzzi 2+ (.95), Nov 23 Boldy 2+/3+ (.87), Nov 1 Gostisbehere 2+ (.86)

Why: these are the same top-line and PP-defense 2+ legs as in rounds 043 and 044, plus same-game double busts (TBL–STL Dec 13).

What changed this round is the bust rate beyond implied by half:
| bucket | first half (Oct 22 – Nov 18) | second half (Nov 19 – Dec 14) |
|---|---|---|
| 2+ rungs | +3.5 pts | +0.0 |
| 3+ rungs | +3.6 | +0.4 |
| 1+ rungs | +3.1 | +3.6 |
| ask ≤ .84 | +3.4 | +0.8 |
| ask .84–.87 | +3.7 | −1.8 |
| ask .87–.90 | +2.9 | −0.3 |
| ask .90–.93 | +2.9 | +1.5 |
| ask > .93 | +4.1 | +0.2 |
| PP defense | +5.0 | −0.7 |
| top line | +3.1 | +0.2 |
In the first half the asks were rich almost everywhere; in the second half they were close to fair, except 1+ rungs (L02). That is why every trim learned on the first half (043 C5, 044 T4, 045 T2) faded.

Pregame signal: none found yet. Where to look next: whether the shift comes from capture timing (ask age before tip) or from a real market change.

## Ledger changes
- L07 updated: 250x stays REVERSED; 50x/100x are INCONCLUSIVE near 1 at realistic pricing.
- L16: pass 158 recorded, plus the breakeven e* and the 045 battery. Stays FRAGILE.
- L20 → SURVIVING (negative): no edge at its own price.
- L23 updated: single-game is unbuildable, and 2-game R_adj rises with the band.
- Added L24: first-half asks under-priced busts about +3.5 pts across buckets, the second half about 0; first-half-learned trims don't transfer.

## Next tests (tagged)
1. L24 (data check, falsification): is the first-half/second-half shift a capture-timing artifact? Split the excess by ask age before tip and by week, and re-score L02/L22-style trims within matched ask-age bins.
2. L16 (pricing input, assumption-free): measure the co-cash lift for the pairs these 50x tickets actually use (by rung and ask), and compare it with e* = +0.032. If their lift is well above +0.064, a fair maker charge (half or more of the lift) wipes the edge out.
3. L07/L06 (band ladder, falsification): 2-game tier-1-first under ANCH10 at 150x and 200x, plus the 20/50/100x ladder across seeds. If R_adj stops rising with the band, the concentration story is wrong for the 2-game shape.
4. L06 (single game at a reachable band): 1-game vs 2-game at 5x and 10x under ANCH10, so the concentration falsification can actually run.
5. L20/L19: park one-leg-per-player (two rounds at or below its own price) unless a new pricing input appears. No new test.
