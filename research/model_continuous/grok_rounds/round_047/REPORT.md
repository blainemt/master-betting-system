# Round 047 report (paper only)
Prereg c6b207b1e (committed before any round 047 build or scoring). Fifth round under EXPONENTIAL_LOOP.md. Exposed slates Oct 22 – Dec 14 only. Nothing on Dec 15 or later and no frozen rule was scored. No live quote, preview or order. No messages.

VERDICT_SUMMARY: Nothing is SUPPORTED.
- **Single game vs 2 games at 5x (L06):** the edge does not survive the pricing battery. It holds under a flat 2.65 (+$0.26 [+0.13, +0.40]) but not under the steeper legs-per-game slope (+$0.05 [−0.14, +0.24]) or the fitted smooth+kink markup (+$0.06 [−0.05, +0.17]). Single-game tickets also can't reach Blaine's 50x+ bands: 0–2% build at 50x and 100x.
- **Single-game pairs-first:** neutral with no charge (+$0.03 [−0.06, +0.15]) and worse under a half-lift charge (−$0.08 [−0.15, −0.02]).
- **2-game 50x pairs-first under fair-maker pricing (L16):** each pair charged half its bucket lift gives −$0.16 [−0.48, +0.13]; on 4+ game slates −$0.29 [−0.62, −0.04]. L16 is REVERSED under fair pricing.
- **Early-season richness (L24):** not explained by scoring. Each extra goal in a game adds +2.6 pts of bust excess (date-level rho +0.65), but both halves averaged the same goals (6.42 vs 6.37), and the shift stays at −3.0 pts [−4.0, −1.9] after controlling for goals. The asks really were rich early and close to fair later.
- **2-game 100x on 6+ game slates (L07):** R_adj 2.89 [0.77, 5.72], and 1.22 [0.25, 2.53] without the top 2 dates. INCONCLUSIVE, but this is the one cell inside Blaine's 50x–1000x range still worth chasing. 150x drops to 0.58 without its top 2 dates.

## Design notes
Seeds 47 + 4701–4705; T4 reused round 046's ANCH10 tickets (seeds 46 + 4601–4605). Markups: ANCH10 (2.65 at the 4 real NHL fills; legs +0.0081, max legs per game +0.0281), ANCH10H (per-game slope +0.0378), FIT (smooth+kink, fitted pairs term), FLAT265, ZERO, and the bucket half-lift charge (+0.063 per pair with both legs ≤ .90, +0.031 otherwise). Battery as round 046, including pass 158. About 30 cells were scored this round, on slates already scored many hundreds of times with no independent check.

## T1 — L06 pricing battery: 1 game vs 2 games at 5x
| markup | 1-game R_adj (build) | 2-game R_adj | 1g − 2g per $1 | without top 2 | notes |
|---|---|---|---|---|---|
| ANCH10H | 0.58 [0.29, 0.88] (30%) | 0.44 [0.31, 0.59] | +0.05 [−0.14, +0.24] | −0.03 [−0.19, +0.13] | top date 85%; halves +0.11 / −0.01 |
| FIT | 0.89 [0.69, 1.09] (96%) | 0.82 [0.66, 1.00] | +0.06 [−0.05, +0.17] | +0.02 [−0.08, +0.12] | halves −0.04 / +0.16 |
| FLAT 2.65 | 0.78 [0.59, 0.98] (93%) | 0.49 [0.36, 0.65] | +0.26 [+0.13, +0.40] | +0.22 [+0.09, +0.34] | passes all |
| ANCH10 (ref) | 0.85 [0.61, 1.08] (54%) | 0.50 [0.37, 0.65] | +0.27 [+0.13, +0.43] | +0.20 [+0.08, +0.34] | repeats round 046 |
Call: INCONCLUSIVE. The relative CANDIDATE from round 046 does not hold under all three pricings: it needs a cheap charge for piling legs into one game. Every arm runs below its price. Higher bands: one game builds at 50x/100x on 0%/0% of draws (ANCH10 and fitted) and 2%/1% (flat 2.65), with 0 hits. So single-game tickets are a 5x-range shape and cannot serve 50x–1000x. L06 → FRAGILE (pricing).

## T2 — L06 + L11: single-game 5x pairs-first vs tier-1-first
- No pairs charge (ANCH10): +$0.03 [−0.06, +0.15]. Top date 148% of the net; without the top 2 dates −$0.03 [−0.08, +0.01].
- Half-lift charge: −$0.08 [−0.15, −0.02]. Without the top 2 dates −$0.04 [−0.09, −0.00]; seeds −0.05 to −0.08. Pairs-first builds on 17% of draws vs 23% for tier-1-first.
- Call: INCONCLUSIVE under the co-primary rule. With fair overlap pricing it is worse.

## T3 — L24: does early-season richness track outcomes?
Leg-level OLS on 10,441 legs with settled game goals, date-cluster bootstrap:
- Raw first-to-second-half shift: −3.1 pts [−4.8, −1.1].
- Goals-adjusted shift: −3.0 pts [−4.0, −1.9].
- Excess per extra game goal: +2.6 pts [+2.3, +2.9].
- Mean game goals: first half 6.42, second half 6.37.
- Date-level Spearman, goals vs excess: +0.65.
- By week (excess, goals): Oct 26 +7.0 / 7.06; Nov 2 +4.7 / 6.45; Nov 16 +2.7 / 6.96; Nov 23 −0.9 / 5.81; Dec 7 +0.7 / 6.49.

Call: NOT OUTCOMES. Scoring explains a lot of which nights bust, but not the shift between halves: the early asks were rich at the same scoring level. With round 046 (not capture timing), the likeliest reading is that the market got sharper after mid-November. Practical consequence: the second half (Nov 19 – Dec 14) is the regime closest to today's prices, and leads should be checked there.

## T4 — L07/L08: 2-game ladder on 6+ game slates (round 046 ANCH10 tickets)
| band | R_adj | hits / dates | top date | without top 2 (Dec 12, Nov 23) | seeds | seeds without top 2 |
|---|---|---|---|---|---|---|
| 100x | 2.89 [0.77, 5.72] | 72 on 7 of 23 | 46% | 1.22 [0.25, 2.53] | 2.34–3.16 | 0.85–1.57 |
| 150x | 3.19 [0.27, 7.08] | 32 on 4 of 21 | 47% | 0.58 [0.00, 1.39] | 3.21–4.72 | 0.47–1.56 |
Preregistered rule: the climb counts as a few-date artifact only if both bands fall below 1 without the top 2 dates. 100x stays at 1.22, so the call is "not explained by few dates" for 100x. 150x does fall below 1. Plain reading: on big slates, 2-game 100x is the one remaining cell where a realistically priced stack looks above its price after removing its best 2 nights. The CI still includes 1 and it hasn't been rebuilt with its own battery. INCONCLUSIVE; next round's main lead.

## T5 — L16 fair-maker pricing, 2-game 50x pairs-first vs tier-1-first
| pricing | diff | without top 2 | 4+ game slates | seeds |
|---|---|---|---|---|
| bucket half-lift per pair | −0.16 [−0.48, +0.13]; build 65%/69% | +0.01 [−0.20, +0.24] | −0.29 [−0.62, −0.04] | −0.09 to +0.04 (4 of 5 negative) |
| zero pairs term (ref) | +0.76 [+0.01, +1.77]; top date Nov 9 49% | +0.16 [−0.18, +0.48] | +0.19 [−0.19, +0.54] | +0.75 to +0.86 |
Call: INCONCLUSIVE by the CI, but the fair-maker point estimate is negative and the 4+ game CI is below 0. L16 → REVERSED (fair pricing). It would only come back with evidence that makers charge well under half the overlap.

## Who missed
Most-damaging busted legs (main seed, ANCH10, flat 2.65 and fair-pairs tickets):
- Nov 18 Hutson 2+ (5-goal game): 1109
- Dec 9 NJD–DET, 8 goals: Luke Hughes 2+ (.92) 1005 and Connor Brown 2+ (.93) 977
- Dec 13 LaCombe 2+ (.87, 7 goals): 935
- Nov 6 Kaprizov 2+/3+ (.81): 863
- Nov 2 Marner 2+ (.84, 5 goals): 860
- Dec 11 Celebrini 2+/3+ (.84, 7 goals): 852
- Dec 13 TBL–STL, 9 goals: Goncalves 2+ (.94) 783 and Carlson 2+ (.90) 773
- Nov 18 Geekie 2+ (.93): 752
- Dec 7 Rossi 2+ (.93): 715
- Oct 28 Nugent-Hopkins 2+ (.91): 702

Why: the games that killed tickets averaged 7.39 goals (ticket-weighted) vs 6.39 for all legs. Big-scoring games bust several 2+ legs at once, and stars hitting 2+ in normal games account for the rest.

Pregame signal: none found yet. Scoring is an outcome, and pregame scoring proxies stay parked (L09).

## Ledger changes
- L06 → FRAGILE (pricing): 1g > 2g at 5x only under cheap per-game charges; single game unbuildable at 50x+.
- L16 → REVERSED (fair pricing).
- L24 updated: NOT OUTCOMES; the market got sharper after mid-November; use the second half as the current-price regime.
- L07 updated: 100x on 6+ game slates is the open lead.
- Added L25: single-game pairs-first under a half-lift charge is worse.

## Next tests (tagged)
1. L07 (main lead, full battery): rebuild 2-game 100x tier-1-first on 6+ game slates only, under ANCH10 and ANCH10H, fresh seeds, with all battery items plus pass 158. Also 2-game 50x on the same slates.
2. L24 (current-price regime): score the same 6+ game 100x cell on Nov 19 – Dec 14 only, where the asks were near fair. If it is above 1 there too, it isn't riding early-season rich asks.
3. L08/L18 (higher bands in view): 3-game 250x and 500x and 4-game 1000x tier-1-first under ANCH10 on 6+ game slates, R_adj and build rates. That checks whether the big-slate effect reaches Blaine's upper bands.
4. L06 pricing input: refit the legs-per-game slope on NHL-only fills with 10+ legs in one game (24 fills) vs NBA-only. If NHL is steeper, ANCH10 is too kind to concentrated NHL stacks and every L07 number drops.
