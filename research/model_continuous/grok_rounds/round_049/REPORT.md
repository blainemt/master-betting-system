# Round 049 report (paper only)
Prereg 72d3f1bed (committed before any round 049 build or scoring). Seventh round under EXPONENTIAL_LOOP.md. Exposed slates Oct 22 – Dec 14 only. Nothing on Dec 15 or later and no frozen rule was scored. No live quote, preview or order. No messages.

VERDICT_SUMMARY: Nothing is SUPPORTED.
- Weekly split: the second-half 2-game 100x lift sits on a few nights. The best 2 second-half dates (Dec 12 and Dec 5) carry 70% of hits. Without them R_adj is 1.55 [0.00, 3.71]. 50x is more spread out (best 2 dates 54%; without them 1.29 [0.51, 2.17]).
- Upper bands, second half, fresh seeds, per-date cap of 20: 3-game 500x 10.36 [0.00, 26.61] but only 7 hits on 2 dates, and 0 without the top 2 dates. 4-game 1000x 0 hits on the main seed. Both are recorded as a few-night effect.
- NHL concentration markup: UNKNOWN. The in-repo fill files have no leg-level series, and the NHL max-legs-per-game column is 0 on every fill, so NHL totals/alt-goal combos can't be identified. ANCH10H stays the adverse case.
- 2-game vs 3-game, second half: at 100x, 2-game is ahead under ANCH10 by +$1.86 [−0.02, +4.36], INCONCLUSIVE. At 250x, 2-game barely builds under ANCH10 (8%) and has 0 hits, so 3-game is ahead by default.
- Exposure: these slates have been scored many hundreds of times across rounds 017–049. Treat every lift here as exposed.

## Design notes
T1 reused round 048 tickets (seeds 48 + 4801–4805). T2 and T4 used fresh seeds 49 + 4901–4905. ANCH10 = 2.65 at the 4 real NHL fills, legs +0.0081, max legs/game +0.0281. ANCH10H = max legs/game +0.0378. ZERO = smooth+kink with the pairs term 0. The per-date cap keeps the first 20 draws that built on each date. About 20 cells were scored.

## T1 — L07 + L24 weekly split of Nov 19 – Dec 14 (6+ game slates)
| cell | second half R_adj | week of Nov 16 (Nov 19–22) | week of Nov 23 | week of Nov 30 | week of Dec 7 | best 2 dates | without best 2 |
|---|---|---|---|---|---|---|---|
| 100x ANCH10 | 4.29 [0.83, 8.45] | 0 hits, 0.00 | 16 hits, 4.95 | 20 hits, 3.26 | 38 hits, 7.13 | Dec 12 + Dec 5: 70% | 1.55 [0.00, 3.71] |
| 100x ANCH10H | 3.54 [0.71, 6.83] | 0.00 | 8.60 | 1.57 | 4.71 | Dec 12 + Nov 23: 70% | 1.32 [0.00, 3.01] |
| 50x ANCH10 | 2.41 [0.97, 4.08] | 0.36 | 3.43 | 2.02 | 3.19 | Dec 12 + Nov 23: 54% | 1.29 [0.51, 2.17] |
| 50x ANCH10H | 2.11 [0.79, 3.52] | 0.27 | 3.31 | 1.90 | 2.42 | 54% | 1.17 [0.30, 2.19] |
Hit dates for 2-game 100x, ANCH10, main seed: Nov 19 (2), Nov 23 (18), Nov 28 (10), Dec 5 (10), Dec 6 (11), Dec 12 (56).
Answer: 100x sits mostly on Dec 12 plus one or two other nights (best-2 share 59–82% across seeds). It is positive in every week from Nov 23 on, though, and the point estimate stays above 1 without the best 2 dates. 50x is spread across the second half by the preregistered rule. Both are INCONCLUSIVE.

## T2 — L08/L18 upper bands, second half, fresh seeds, per-date cap 20
| cell | markup | uncapped R_adj | uncapped without top 2 | capped R_adj | capped hits | capped without top 2 |
|---|---|---|---|---|---|---|
| 3-game 500x | ANCH10 | 6.07 [0.81, 13.14]; build 81% | 1.70 | 10.36 [0.00, 26.61] | 7 on 2 of 14 dates | 0.00 |
| 3-game 500x | ANCH10H | 4.59 [0.63, 10.44] | 1.20 | 2.96 [0.00, 7.40] | 2 on 2 dates | 0.00 |
| 4-game 1000x | ANCH10 | 3.28 [0.00, 7.77]; build 99% | 0.35 | 0.00 [0.00, 0.00] | 0 | 0.00 |
| 4-game 1000x | ANCH10H | 5.36 [0.00, 15.19] | 0.35 | 0.00 [0.00, 0.00] | 0 | 0.00 |
Capped seeds: 500x 1.48–11.83; 1000x 0–8.94.
Call: INCONCLUSIVE. Recorded as a few-night effect: with a per-date cap, the upper bands cash on 0–2 dates. The cap keeps early draws, and if the winning draws come later in a date, it drops them. So the capped numbers are a harsher cut than a random sample of draws. The uncapped 500x stays at 1.20–1.70 without the top 2 dates, while uncapped 1000x falls to 0.35.

## T3 — L26 NHL concentration markup
round_032/fills_struct.csv and round_033/fills_sides.csv: 236 fills each, 124 with NHL legs, 7 NHL-only. There is no leg-level series or ticker column for legs. maxnhlgame is 0 on every fill. NHL totals or alt-goal combos can't be identified without going back to leg-level sources, some of which are protected. Call: NHL concentration markup UNKNOWN; ANCH10H stays the adverse case.

## T4 — L06 2-game vs 3-game, second half, 6+ game slates
| band | markup | 2g − 3g per $1 | R_adj 2g | R_adj 3g | build 2g/3g | without top 2 | seeds |
|---|---|---|---|---|---|---|---|
| 100x | ANCH10 | +1.86 [−0.02, +4.36] | 3.59 [0.85, 7.07] | 1.74 [0.60, 3.32] | 40% / 100% | +0.50 [−0.63, +1.84] | +1.27 to +2.37 |
| 100x | ANCH10H | +2.08 [+0.42, +4.19] | 3.48 [0.80, 6.76] | 1.38 [0.42, 2.80] | 29% / 99% | +0.88 [−0.13, +2.21] | +0.47 to +2.63 |
| 100x | ZERO | +0.82 [−0.52, +2.38] | 3.51 [1.05, 6.55] | 2.43 [1.09, 4.09] | 65% / 100% | −0.13 [−1.20, +0.86] | +1.28 to +1.93 |
| 250x | ANCH10 | −4.09 [−12.28, +0.00] | 0.00 (0 hits) | 3.14 [0.45, 7.06] | 8% / 92% | −5.11 | −2.85 to +0.67 |
| 250x | ANCH10H | −5.81 [−17.42, +0.00] | 0.00 | 2.42 [0.38, 5.51] | 3% / 88% | −7.47 | — |
| 250x | ZERO | +2.27 [−1.47, +7.11] | 7.10 [0.00, 17.21] | 3.58 [0.82, 7.17] | 21% / 99% | −0.75 | −1.67 to +1.76 |
Calls: INCONCLUSIVE at both bands. At 100x, 2-game leads on every seed and under both anchored markups, which fits the concentration mechanism, but the primary CI touches 0 and the gain without the top 2 dates is small. At 250x the realistic markups make 2-game almost unbuildable (3–8%), so 3-game wins there by buildability (L18), not by outcome.

## Who missed
Most-damaging busted legs (main seed, ANCH10 and ANCH10H, second half):
- Nov 23 Boldy 2+/3+ (MIN vs SJS, .87, 7 goals): 1360
- Dec 6 Wood 1+/2+ (SEA vs BUF, .93, 8 goals): 1178
- Dec 1 Barkov 2+ (.88, 9 goals): 1138
- Dec 6 Barron 1+/2+ (.94, 7 goals): 1098
- Dec 8 Aho 2+/3+ (.88): 1086
- Nov 23 Nick Paul 1+/2+ (.95): 1070
- Nov 30 Pinto 2+ (.95) and Jarvis 2+ (.94): 1001, 996
- Dec 6 STL–NSH, 9 goals: Robert Thomas 2+/3+ (.89) 996 and Josi 2+ (.85) 994
- Dec 6 Caulfield and Perfetti (.94–.95)

Why: high-scoring nights (7–9 goals) and stars or depth players hitting 2+ at .87–.95. Dec 6 took out legs in three different games.
Pregame signal: none found yet. Quiet-night pregame signals stay parked (L09).

## Exposure
These Oct 22 – Dec 14 slates have been scored many hundreds of times across rounds 017–049, so every lift here is exposed and in-sample. An independent check needs held-out slates from Dec 15 on, with placement asks stored outside the protected databases, scored once against a rule frozen beforehand. Until that exists, no in-sample result should be treated as confirmed.

## Ledger changes
- L07 updated: second-half 100x sits on a few nights (best 2 dates 70%); 50x more spread out (54%).
- L08/L18 updated: upper bands in the second half with a per-date cap are a few-night effect.
- L26 → UNKNOWN (no leg-level series in the fill files); ANCH10H kept as adverse.
- L06 updated: 2-game ahead of 3-game at 100x in the second half, INCONCLUSIVE; at 250x 2-game unbuildable under ANCH10.

## Next tests (tagged)
1. L07 (night concentration, falsification): list the second-half dates by slate goals and test whether the hit dates are the lowest-scoring ones. This is an outcome check, not a pregame signal. If the hits come from ordinary scoring nights, the lift is not a quiet-night effect.
2. L08 (upper bands, cap sensitivity): re-score 3-game 500x and 4-game 1000x with a random 20-draw cap per date (average over 20 random caps) instead of the first 20 draws.
3. L07 (50x, spread): 2-game 50x on 6+ game slates, second half, fresh seeds, full battery + pass 158. It is the most spread-out cell so far.
4. L06 (concentration, independent of band): compare 2-game vs 3-game at 100x on first-half dates as a contrast. If 2-game leads only in the second half, the concentration effect is period-specific.
