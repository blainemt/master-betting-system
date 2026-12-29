# Round 022 — "fewer, lower-ask legs" vs the current many-leg build at real (post-markup) 50x–1000x
Paper only. Prereg: PREREG.md, committed 148b17583 (Dec 16 12:26 AM PT) before any ticket was built. Code: run_r022.py. Output: results.txt, results.json, tickets.csv, run.log. Data: round_017/rows_exposed.csv (on disk, read-only), round 021 markup fit log M = 0.143 + 0.0097 × legs. No fetches, no orders, no messages. Blaine's 50x–1000x targets are an idea being tested, not a rule. A miss is a selection problem to fix.

## Counterargument first
- **Everything is EXPOSED** (Oct 9 – Dec 14, 66 slates, 13,200 game-set draws). No held-out data was scored. Dec 15 was not scored: there's no settled Dec 15 pool with placement asks on disk, and round_017 quotes end at Dec 14.
- **The markup is extrapolated.** Real ask products here run 60–70 legs for CM at 500x–1000x. Round 021's fit has only 3 combos with 40+ legs inside 3 or fewer games. A wrong slope moves the big bands the most (see the sensitivity checks).
- **Hits are few and clustered.** The effective sample is the number of slates with a hit (in parentheses), not the ticket count. Dec 12 and Nov 28 lead most of the big-band results.
- **Legs are added in random order, not chosen by a model.** This tests a build rule, not player-level picks.
- **F is only buildable on game sets that have many legs priced .80–.88.** So the F-vs-C paired comparison is limited to those draws, and C does worse there (1.27% at 50x) than across all its draws (1.75%).

## Feasibility after markup (share of 1–3 game draws where the band can be built; 3-game share)
| build | 50x | 100x | 250x | 500x | 1000x | legs/ticket 50x → 1000x |
|---|---|---|---|---|---|---|
| F (high-alt, ask .80–.88) | .19 (3g .51) | .09 (.27) | .03 (.08) | .005 (.02) | .000 (4 tickets) | 24 → 43 |
| FM (F + NHL assists NO .80–.88) | .38 (.93) | .26 (.73) | .12 (.33) | .045 (.11) | .006 (.02) | 24 → 42 |
| C (current, ask .80–.97 = r020 SA) | .43 (.96) | .31 (.85) | .17 (.54) | .08 (.26) | .02 (.07) | 39 → 63 |
| CM (C + assists = r020 SM1) | .65 (1.00) | .56 (1.00) | .42 (.98) | .32 (.89) | .24 (.71) | 40 → 71 |
| H (ask .90–.97 only) | 0 | 0 | 0 | 0 | 0 | — |
The mechanism holds: lower-ask legs reach the same real multiple with about 35–40% fewer legs (24 vs 37–39 at 50x, 34 vs 51–53 at 250x). But capping asks at .88 leaves too few eligible legs in 1–3 games, so F can't reach 250x+ and FM barely reaches 500x+. Stacks built only from .90+ legs can't reach even 50x real in 3 games: each .94 leg adds about 6% to the multiple, and the markup takes about 1% back.

## Tickets at real prices (R_adj = hits / Σ real implied; $1 paper P&L; date-clustered 95% CI)
| build | band | tickets | legs | hits (slates) | hit [CI] | real implied | R_adj [CI] | $1 P&L [CI] |
|---|---|---|---|---|---|---|---|---|
| F | 50x | 2,442 | 24.4 | 50 (17) | 2.05% [1.03, 3.21] | 2.31% | 0.887 [0.466, 1.397] | −$0.12 [−0.53, +0.37] |
| F | 100x | 1,192 | 28.7 | 8 (5) | 0.67% [0.14, 1.43] | 1.16% | 0.580 [0.115, 1.220] | −$0.41 [−0.87, +0.27] |
| F | 250x | 333 | 34.2 | 0 | 0 | 0.46% | 0 | −$1.00 |
| F | 500x / 1000x | 69 / 4 | 38 / 43 | 0 | 0 | | 0 | −$1.00 |
| FM | 50x | 5,062 | 24.1 | 98 (26) | 1.94% [1.06, 3.03] | 2.31% | 0.839 [0.463, 1.286] | −$0.16 [−0.54, +0.31] |
| FM | 100x | 3,431 | 28.3 | 47 (18) | 1.37% [0.63, 2.40] | 1.15% | 1.189 [0.529, 2.116] | +$0.19 [−0.46, +1.07] |
| FM | 250x | 1,526 | 33.7 | 13 (6) | 0.85% [0.20, 1.77] | 0.46% | 1.848 [0.447, 3.915] | +$0.87 [−0.58, +2.95] |
| FM | 500x / 1000x | 590 / 84 | 37 / 42 | 0 | 0 | | 0 | −$1.00 |
| C | 50x | 5,718 | 38.6 | 100 (31) | 1.75% [1.14, 2.42] | 2.36% | 0.742 [0.477, 1.017] | −$0.26 [−0.53, +0.03] |
| C | 100x | 4,071 | 45.3 | 28 (13) | 0.69% [0.33, 1.09] | 1.18% | **0.584 [0.279, 0.926]** | −$0.42 [−0.74, −0.07] |
| C | 250x | 2,286 | 53.5 | 12 (7) | 0.52% [0.17, 0.95] | 0.47% | 1.115 [0.356, 1.985] | +$0.11 [−0.65, +1.01] |
| C | 500x | 1,104 | 58.7 | 2 (2) | 0.18% [0, 0.49] | 0.24% | 0.769 [0, 2.052] | −$0.24 [−1.00, +1.08] |
| C | 1000x | 295 | 63.0 | 1 (1) | 0.34% [0, 1.17] | 0.12% | 2.885 [0, 10.3] | +$1.73 [−1.00, +8.58] |
| CM | 50x | 8,626 | 40.0 | 341 (43) | 3.95% [1.85, 7.26] | 2.35% | 1.680 [0.788, 3.176] | +$0.67 [−0.23, +2.11] |
| CM | 100x | 7,342 | 47.2 | 101 (25) | 1.38% [0.80, 1.99] | 1.18% | 1.170 [0.705, 1.701] | +$0.17 [−0.31, +0.70] |
| CM | 250x | 5,558 | 56.6 | 50 (18) | 0.90% [0.43, 1.47] | 0.47% | 1.911 [0.866, 3.139] | +$0.91 [−0.10, +2.13] |
| CM | 500x | 4,260 | 63.4 | 18 (9) | 0.42% [0.16, 0.76] | 0.24% | 1.796 [0.617, 3.213] | +$0.79 [−0.33, +2.20] |
| CM | 1000x | 3,204 | 70.5 | 14 (8) | 0.44% [0.15, 0.76] | 0.12% | **3.715 [1.305, 6.568]** | **+$2.71 [+0.35, +5.51]** |
Median ask products for CM: 72x / 154x / 423x / 904x / 1,941x, which is markup × band as preregistered. A real 1000x needed about 1,900x in asks.
Halves (R_adj ≤ Nov 10 / after): F 50x 0.62 / 1.01; FM 100x 1.54 / 0.94; FM 250x 2.53 / 1.41; CM 250x 1.27 / 2.51; CM 1000x 2.49 / 4.62.
Concentration check (diagnostic, not preregistered): CM 1000x without its best slate (Dec 12) = 2.99, and its minimum leave-one-slate-out = 2.98. CM 500x drops to 1.32 and CM 250x to 1.52 without Dec 12. FM 250x drops to 1.15 without Oct 10.

## H1 — paired on the same draws, $1 P&L difference (date-clustered CI)
| band | F − C | FM − CM | FM − C |
|---|---|---|---|
| 50x | **+$0.34 [+0.10, +0.62] SUPPORTED** (hit 2.05% vs 1.27%, 24 vs 37 legs, 2,441 pairs) | −$0.06 [−0.29, +0.22] INC | +$0.04 [−0.28, +0.40] INC |
| 100x | +$0.24 [−0.27, +0.95] INC | +$0.41 [−0.11, +1.09] INC (1.37% vs 0.93%) | +$0.27 [−0.15, +0.73] INC |
| 250x | −$0.72 [−2.61, 0] INC (333 pairs, F 0 hits) | +$0.57 [−0.81, +2.64] INC | −$0.86 [−1.92, +0.01] INC |
| 500x | 0 hits either side (66 pairs) | −$0.73 [−2.57, 0] INC | — |
| 1000x | 4 pairs | 84 pairs, 0 hits | — |
F vs H: no pairs, since H can't build.

## Sensitivity (R_adj on the same tickets; markup flat 1.27 / with fees / steep slope / shallow slope)
- F 50x: 1.02 / 0.83 / 0.89 / 0.88
- FM 100x: 1.43 / 1.12 / 1.18 / 1.20
- FM 250x: 2.33 / 1.74 / 1.78 / 1.91
- C 100x: 0.83 / 0.55 / 0.53 / 0.63
- CM 250x: 3.01 / 1.80 / 1.65 / 2.18
- CM 1000x: 4.37 / 3.49 / 3.01 / 4.33

## Verdict
- **H1: "fewer, lower-ask legs" helps where it can be built, at 50x and possibly 100x.** At 50x, F beats the current build on the same games by +$0.34 per $1 [+0.10, +0.62] with 13 fewer legs. That's SUPPORTED, but exposed. At 100x the FM−CM point is +$0.41 and the CI includes 0. F alone at 50x is still below fair price after markup (0.89 [0.47, 1.40], INCONCLUSIVE).
- **H2: F alone is INCONCLUSIVE at 50x–100x and has 0 hits at 250x+.** It's usually not buildable there (8% of 3-game sets at 250x, 2% at 500x, 0 at 1000x). At big multiples, a strict .80–.88 cap is a feasibility failure, not a proven loser: 333 F tickets at 250x carried only about 1.5 expected hits.
- **H3 (fewer legs): confirmed.** F/FM use 24–42 legs, against C/CM's 39–71 at the same real band.
- **The big-multiple lead is CM (high-alt + NHL assists NO, asks .80–.97) at real 1000x.** It hits 0.44% against 0.12% real implied, R_adj 3.72 [1.31, 6.57], $1 P&L +$2.71 [+0.35, +5.51], 14 hits on 8 slates. It survives leave-one-slate-out (≥2.98) and every markup sensitivity (3.0–4.4). This is the first big-band cell whose CI stays above 1 after markup. It is exposed, rests on 8 slates, and uses a markup extrapolated to about 70 legs, so it is a candidate to freeze, not a ticket change.
- **Current build C (no assists) at 100x is below fair price** (0.58 [0.28, 0.93]). In this run, real-price 100x stacks built only from high-alt legs lost money.
- **Pure high-ask (.90+) many-leg stacks can't reach real 50x in 1–3 games.** Piling up .95+ legs is the wrong way to build multiple once the markup is counted.

## Ticket building
No live change from an exposed result. Candidates to freeze for the Dec 15–21 held-out: (1) at 50x–100x, prefer legs priced .80–.88 when the games offer enough of them (F/FM), and fall back to .80–.97 otherwise; (2) at 250x–1000x, use 3-game CM stacks sized to an ask product of about M(legs) × target (about 1,900x for a real 1000x); (3) no low rungs and no .90+-only stacks. Promotions: 0.

## Exposed vs held-out
Exposed: 13,200 draws, 59,000+ paper tickets (F 4,040; FM 10,693; C 13,474; CM 28,990; H 0), 66 slates. Held-out: 0.

## Next test
Round 023: a hybrid "lowest-ask-first" build. Within 3 games, fill each ticket with legs priced .80–.88 first and top up with .88–.97 only as needed to reach M × band. Compare it, paired, with CM at 100x–1000x, to see if it keeps CM's 1000x reach while cutting about 10–20 legs. Freeze the CM 1000x and F/FM 50x rules (written down before Dec 15 games are scored) for the held-out once a settled Dec 15+ pool with placement asks is on disk. Measure the markup on any real ≤3-game 40+ leg fills to pin down the slope.

VERDICT_SUMMARY: at real post-markup prices (exposed, 66 slates), fewer lower-ask legs (.80–.88) beat the current many-leg build on the same games at 50x (+$0.34/$1 [+0.10, +0.62], 24 vs 37 legs; SUPPORTED) but F alone is still INCONCLUSIVE (R_adj 0.89 [0.47, 1.40]), F can't build 250x+ (≤8% of 3-game sets, 0 hits); FM−CM 100x +$0.41 [−0.11, +1.09] INC; current CM (high-alt + assists, .80–.97) at real 1000x (ask product ~1,941x, 70 legs) R_adj 3.72 [1.31, 6.57], $1 P&L +$2.71 [+0.35, +5.51], 14 hits / 8 slates, survives leave-one-slate-out (2.98) and markup sensitivity (3.0–4.4), first big band with CI above 1 after markup, but markup extrapolated to 70 legs; C 100x below fair 0.58 [0.28, 0.93]; .90+-only stacks can't reach 50x; no ticket change; confidence: low–moderate (exposed, few hitting slates)
