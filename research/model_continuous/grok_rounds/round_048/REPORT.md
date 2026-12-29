# Round 048 report (paper only)
Prereg a79036875 (committed before any round 048 build or scoring). Sixth round under EXPONENTIAL_LOOP.md. Exposed slates Oct 22 – Dec 14 only. Nothing on Dec 15 or later and no frozen rule was scored. No live quote, preview or order. No messages.

VERDICT_SUMMARY: Nothing is SUPPORTED. Every cell has an R_adj point estimate above 1, but every CI includes 1, and the gains sit almost entirely in the second half.
- 2-game 100x on 6+ game slates, rebuilt with fresh seeds: 3.04 [0.59, 6.36] under ANCH10 and 2.52 [0.50, 5.22] under the steeper slope. Without the top 2 dates it is 1.09 and 0.88. INCONCLUSIVE, and still the open lead.
- 2-game 50x on the same slates: 1.56 [0.54, 2.79], and 0.80 without the top 2 dates.
- Current-price regime (Nov 19 – Dec 14): the lead does stay above 1 there. 100x 4.29 [0.90, 8.67], 50x 2.41 [0.97, 4.18], but the first half was only 0.26 and 0.06. So the lift is a second-half effect, not early-season rich asks.
- Upper bands on 6+ game slates (builds 73–99%): 3-game 250x 1.61 [0.27, 3.82], 3-game 500x 2.78 [0.40, 6.09], 4-game 1000x 3.87 [0.32, 9.35]. All INCONCLUSIVE, all second-half.
- Pricing input: there are no NHL-only real fills with 10+ legs in one game. Mixed fills (some NHL legs) give a flat +0.009 per legs-per-game (se 0.016), and non-NHL fills +0.032 (se 0.006). Re-pricing with the mixed slopes gives 100x 2.60 [0.72, 5.01], so the L07 numbers barely move.

## Design notes
Fresh seeds 48 + 4801–4805. Tickets are drawn only on slates with 6+ games (25 dates). ANCH10 = 2.65 at the 4 real NHL fills, legs +0.0081, max legs/game +0.0281. ANCH10H = max legs/game +0.0378. ANCHMIX = 2.65 anchor with the mixed-fill slopes (legs +0.0127, max legs/game +0.0092). Battery as before, with the 6+ game filter standing in for the 4+ game check, plus pass 158. One scoring bug was fixed after the prereg (a helper took the wrong number of arguments). It did not change any ticket. About 20 cells were scored, on slates already scored many hundreds of times with no independent check.

## T1 — L07 full battery, 2-game tier-1-first on 6+ game slates
| cell | markup | R_adj | hits / hit dates | build | LOSO min | top date | without top 2 | halves | seeds |
|---|---|---|---|---|---|---|---|---|---|
| 50x | ANCH10 | 1.56 [0.54, 2.79] | 142 / 12 of 25 | 72% | 1.14 | Dec 12, 31% | 0.80 | 0.06 / 2.41 | 1.50–1.79 |
| 50x | ANCH10H | 1.43 [0.50, 2.58] | 110 / 9 | 61% | 1.08 | 29% | 0.76 | 0.08 / 2.11 | 1.49–1.65 |
| 100x | ANCH10 | 3.04 [0.59, 6.36] | 76 / 7 of 23 | 40% | 1.66 | Dec 12, 50% | 1.09 | 0.26 / 4.29 | 2.29–2.96 |
| 100x | ANCH10H | 2.52 [0.50, 5.22] | 46 / 5 | 29% | 1.63 | 41% | 0.88 | 0.00 / 3.54 | 2.04–3.55 |
Calls: INCONCLUSIVE at both bands (CIs include 1). The 100x rebuild agrees with round 047's reused tickets (2.89; 1.22 without the top 2 dates), except that here removing the top 2 dates brings 100x closer to 1 (1.09). All seeds are above 1, and leave-one-date-out stays above 1. The open weakness is halves: the first half returns almost nothing.

## T2 — L24 current-price regime, Nov 19 – Dec 14, 6+ game slates
| cell | ANCH10 | ANCH10H | without top 2 | seeds |
|---|---|---|---|---|
| 50x | 2.41 [0.97, 4.18]; 140 hits on 10 of 14 dates | 2.11 [0.79, 3.62] | 1.29 / 1.17 | 2.25–2.70 / 2.08–2.39 |
| 100x | 4.29 [0.90, 8.67]; 74 hits on 5 of 14 dates; top date Dec 12 51% | 3.54 [0.83, 6.95] | 1.55 / 1.32 | 3.16–4.20 / 2.77–4.96 |
Answer: yes, it stays above 1 on the current-price half. It does not stay supported there, because both CIs touch just under 1. The first half (Oct 22 – Nov 18, when asks were rich) produced almost no hits: 2 of 142 at 50x and 2 of 76 at 100x are first-half hits. That is the opposite of "riding early-season rich asks". It is a new half dependence, though: 14 dates, with Dec 12 carrying about half the hits.

## T3 — upper bands on 6+ game slates
| cell | ANCH10 R_adj | build | top date | without top 2 | halves | ANCH10H R_adj | without top 2 |
|---|---|---|---|---|---|---|---|
| 3-game 250x | 1.61 [0.27, 3.82] | 91% | 54% | 0.48 | 0.10 / 2.69 | 1.96 [0.31, 4.56] | 0.50 |
| 3-game 500x | 2.78 [0.40, 6.09] | 80% | 46% | 0.88 | 0.00 / 4.43 | 3.37 [0.12, 8.71] | 0.49 |
| 4-game 1000x | 3.87 [0.32, 9.35] | 99% | 54% | 1.05 | 0.00 / 7.16 | 2.93 [0.00, 8.28] | 0.18 |
Calls: all INCONCLUSIVE. The upper bands do build on big slates (73–99%), and the point estimates climb with the band, which keeps 250x–1000x in view. But they are thin: 4–6 hit dates, Dec 12 carries 46–78% of hits, and without the top 2 dates they are at or below 1. 4-game 1000x under ANCH10 stays at 1.05 without the top 2 dates. The same second-half pattern shows up here too (first half 0.00–0.10).

## T4 — legs-per-game slope by fill content (fills with max legs/game ≥ 10)
| fills | n | legs slope | max legs/game slope |
|---|---|---|---|
| all | 38 | +0.0081 (se 0.0043) | +0.0281 (se 0.0097) |
| NHL-only | 0 | — | — |
| some NHL legs (28% of legs) | 24 | +0.0127 (se 0.0066) | +0.0092 (se 0.0155) |
| no NHL legs | 14 | +0.0039 (se 0.0035) | +0.0323 (se 0.0063) |
Re-priced with ANCHMIX: 50x 1.54 [0.59, 2.74]; 100x 2.60 [0.72, 5.01] (ANCH10 3.04), and 1.08 without the top 2 dates. Effect on L07: small. The mixed-fill per-game slope is lower, not steeper, but it is imprecise (se 0.016), and none of these fills is a pure NHL stack. So there is still no real NHL fill that prices a concentrated NHL ticket, and the slope for NHL concentration stays an estimate borrowed from mixed and NBA fills.

## Who missed
Most-damaging busted legs (main seed, ANCH10 and ANCH10H tickets, big slates):
- Nov 23 Boldy 2+/3+ (MIN vs SJS, top line, .87, 7 goals): 1188
- Dec 6 SEA–BUF, 8 goals: Matthew Wood 1+/2+ (.93): 1077
- Dec 1 Barkov 2+ (FLA vs NYI, .88, 9 goals): 1024
- Dec 6 WPG–ANA, 7 goals: Barron 1+/2+ (.94) 1007, Caulfield 1+/2+ (.94) 945, Perfetti 2+ (.95) 943
- Nov 23 Nick Paul 1+/2+ (.95): 973
- Nov 10 Perfetti 2+ (.96): 947
- Dec 8 Aho 2+/3+ (.88): 920
- Dec 6 PIT–SJS, 5 goals: Malkin 2+/3+ (.91), Karlsson 2+/3+ (.94), Celebrini 2+/3+ (.87): 913, 894

By cell:
- 2-game 100x: Wood, Barron, Perfetti, Caulfield (Dec 6 mostly)
- 3-game 500x: Barkov, Boldy, Wood, Barron
- 4-game 1000x: Boldy, Paul, Malkin, LaCombe

Why: Dec 6 was a high-scoring night with several games that took out high-ask depth and star legs together. Half of the killers are legs asked .93–.96. The big dates driving the hits (Dec 12) are the other side of the same quiet-night concentration.
Pregame signal: none found yet. Quiet-night pregame signals stay parked (L09).

## Ledger changes
- L07 updated: 100x rebuild 3.04 [0.59, 6.36] (ANCH10H 2.52), INCONCLUSIVE; second-half 4.29 [0.90, 8.67]. Stays the open lead, now noted as second-half dependent.
- L24 updated: the L07 lift is second-half only (first half 0.06–0.26), so it is not riding early-season rich asks. New half dependence recorded.
- L08/L18 updated: upper bands build on 6+ game slates; point R_adj 1.61 / 2.78 / 3.87, INCONCLUSIVE.
- Added L26: no NHL-only concentrated fills; mixed-fill slope +0.009 (se 0.016) moves L07 little.

## Next tests (tagged)
1. L07 + L24 (half dependence): split Nov 19 – Dec 14 into weeks and check whether the second-half lift is spread across weeks or sits on Dec 12 and 1–2 other nights. Also report the share of hits from the best 2 second-half dates.
2. L08/L18 (upper bands, falsification): 4-game 1000x and 3-game 500x on 6+ game slates, second half only, fresh seeds, with a per-date cap on draws so big slates don't dominate. Any result that fails there drops the upper-band point estimates to a few-night effect.
3. L26 (pricing input): estimate the NHL concentration markup from NHL game totals/alt-goal combos already in the round files, if any exist without protected databases; else mark unknown and keep ANCH10H as the adverse case.
4. L06 (shape, falsification): 2-game vs 3-game at 100x and 250x on 6+ game slates in the second half. If concentration drives the lift, 2-game should stay ahead.
