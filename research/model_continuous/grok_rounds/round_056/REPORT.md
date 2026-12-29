# Round 056 report (paper only)
Prereg 304f2739b, committed after read-only data checks and before any round 056 build or scoring. Fourteenth round under EXPONENTIAL_LOOP.md. NHL in-sample branches stay parked. No messages, no live quote, preview or order, no process or capture started or restarted. Nothing on Dec 15 or later was scored, and no frozen rule was scored.

VERDICT_SUMMARY: Nothing is SUPPORTED.
- L32 NFL receptions/yardage NO, Nov 22 shape (≤ 4 legs per game, one per player): builds only on the 5 Sunday slates. After markup (FIT), 4x is 0.49 [0.29, 0.69], 10x is 0.27 [0.10, 0.51], 20x is 0.09 [0.00, 2.05] on 3 dates. Even with no markup, 4x is 0.72 [0.53, 0.94]. 50x builds on 1 date only without markup (7 tickets, 0 hits); 100x and up never build, because ≤ 4 legs per game caps a Sunday slate near 11x before markup. REFUTED on exposed history; 50x–1000x cannot be built in this shape.
- L31 real fills by payout band, settlement only: ≤ 5x had 6 settled wins of 20, R 0.75 [0.24, 1.37] against the fill price. Every band above 5x had 0 settled wins (356 tickets). The low-band difference does not hold as a return above price, so the 3x–5x stack was not run.
- Target bands: before Dec 15, 251 real fills at 50x–1000x had 0 settled wins. 5 were sold for a profit, and all 5 later settled NO. Those sales made +$89.91, but the band's total P&L is −$470.03 on $613.14 staked. Above 1000x, 40 fills, 0 settled wins, 1 sold for +$0.88, total −$122.23.

## T1 — L32 NFL receptions/yardage NO parlays
Data: research/model_continuous/nfl_alt_dispersion_2026-12-04/holdout_rungs.pkl, a git-tracked research file outside the protected databases. NFL weeks 8–12, Oct 29 – Nov 30 PT, latest pre-tip snapshot. NO ask = 1 − YES bid. Eligible NO ask .80–.97, one rung per player (closest to .94), 85 rungs without a box row dropped: 1,131 legs, 72 games, 17 PT dates. Passing yards are not in this file, though the Nov 22 winners had 3–4 passing-yards legs.
Markets: receiving yards 506 legs (−0.91 pp vs ask), receptions 304 (+0.48 pp), rushing yards 321 (−1.21 pp). All eligible legs: NO hit 93.19% vs ask 93.81% (−0.62 pp).
Slate = all games on one PT date. 12 of the 17 dates are 1–3 game midweek slates that cannot reach 3x with ≤ 4 legs per game. Only the 5 Sunday slates (Nov 1, 8, 15, 22, 29; 10–13 games) build. Taking the 4 highest-ask legs per game, a Sunday slate tops out at 7.7x–11.4x before markup.

| markup | band | build (all draws) | dates | median legs | hit rate | mean 1/pay | R before markup | R_adj [CI] | top date | without top 2 (pass 158) | LODO min | halves | seeds |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| FIT | 4x | 29% | 5 | 23 | 0.158 | 0.323 | 0.68 | 0.49 [0.29, 0.69] | Nov 22 34% | 0.33 | 0.40 | 0.38 / 0.66 | 0.45–0.51 |
| FIT | 10x | 27% | 5 | 39 | 0.033 | 0.121 | 0.41 | 0.27 [0.10, 0.51] | Nov 22 57% | 0.11 | 0.15 | 0.14 / 0.52 | 0.27–0.37 |
| FIT | 20x | 5% | 3 | 50 | 0.005 | 0.060 | 0.15 | 0.09 [0.00, 2.05] | Nov 15 100% | 0.00 | 0.00 | 0.09 / — | 0.00–0.19 |
| FIT | 50x–1000x | 0% | 0 | — | — | — | — | no builds | — | — | — | — | — |
| ADV | 4x | 29% | 5 | 25 | 0.125 | 0.324 | 0.63 | 0.39 [0.22, 0.55] | Nov 22 35% | 0.24 | 0.31 | 0.30 / 0.52 | 0.36–0.42 |
| ADV | 10x | 23% | 5 | 42 | 0.024 | 0.121 | 0.36 | 0.20 [0.03, 0.43] | Nov 22 68% | 0.04 | 0.08 | 0.08 / 0.54 | 0.20–0.36 |
| ADV | 20x | 2% | 1 | 51 | 0.000 | 0.061 | 0.00 | 0.00 | — | — | — | — | 0.00 |
| NONE | 4x | 29% | 5 | 18 | 0.232 | 0.322 | 0.72 | 0.72 [0.53, 0.94] | Nov 22 31% | 0.56 | 0.63 | 0.60 / 0.91 | 0.72–0.78 |
| NONE | 10x | 29% | 5 | 33 | 0.057 | 0.121 | 0.47 | 0.47 [0.24, 0.77] | Nov 22 42% | 0.25 | 0.34 | 0.36 / 0.64 | 0.47–0.65 |
| NONE | 20x | 22% | 4 | 44 | 0.016 | 0.060 | 0.26 | 0.26 [0.04, 0.67] | Nov 22 75% | 0.04 | 0.08 | 0.08 / 0.91 | 0.26–0.55 |
| NONE | 50x | <1% | 1 | 52 | 0.000 | 0.024 | 0.00 | 0.00 | — | — | — | — | 0.00 |
| NONE | 100x–1000x | 0% | 0 | — | — | — | — | no builds | — | — | — | — | — |

Per Sunday, 4x FIT hit rate vs mean 1/pay: Nov 1 0.09 / 0.32, Nov 8 0.07 / 0.32, Nov 15 0.20 / 0.32, Nov 22 0.27 / 0.32, Nov 29 0.15 / 0.32. Only Nov 22, the winners' slate, is near its price.
Battery: 4x and 10x have CI upper bounds below 1 under FIT, ADV and NONE. Pass 158 lowers every cell. Nov 22 carries 31–75% of hits at 10x–20x. Only 5 dates build, so halves and date bootstraps are thin. Seeds agree within about 0.1 except at 20x, where hits are 0–1 dates.

Who missed (FIT, losing tickets):
- 4x: Nov 15 Emmett Johnson receptions 6+ NO .85 (38), Nov 29 Ollie Gordon II receiving yards 40+ NO .94 (38), Nov 8 Darnell Mooney receiving yards 50+ NO .93 (35), Nov 29 Jerry Jeudy receiving yards 70+ NO .89 (35), Nov 22 Calvin Ridley receiving yards 40+ NO .95 (34).
- 10x: Nov 15 Emmett Johnson receptions 6+ NO .85 (60), Nov 1 Darnell Washington receiving yards 70+ NO .95 (57), Nov 15 Ja'Marr Chase receiving yards 170+ NO .94 (56).
- 20x: Nov 8 Puka Nacua receptions 13+ NO .94 (67), Nov 8 DeMario Douglas receiving yards 80+ NO .93 (53).
These are ordinary .85–.95 legs. No pregame signal separates them; the Sunday leg hit rates on Nov 1 and Nov 8 (0.915, 0.893) were the weakest, which is an outcome, not a pregame signal.

Real Nov 22 context: three same-shape NFL tickets were placed that day at about 4.4x; T2 and T3 won, T1 (21 legs, 90% NO) lost.

Call: REFUTED (exposed) at 3x–20x; 50x–1000x not buildable in the Nov 22 shape.

## T2 — L31 real fills by payout band (settlement only, before Dec 15)
376 graded combos. Sold tickets are scored by their later settlement: all 8 sold tickets before Dec 15 later settled NO.
| band | n | settled wins | win rate | mean fill price | R [bootstrap CI] | median legs | median NO share |
|---|---|---|---|---|---|---|---|
| ≤ 5x | 20 | 6 | 0.300 | 0.401 | 0.75 [0.24, 1.37] | 7.5 | 0.25 |
| 5–10x | 10 | 0 | 0 | 0.153 | 0.00 | 16.5 | 0.87 |
| 10–50x | 55 | 0 | 0 | 0.049 | 0.00 | 24 | 0.60 |
| 50–100x | 46 | 0 | 0 | 0.014 | 0.00 | 29 | 0.59 |
| 100–1000x | 205 | 0 | 0 | 0.0037 | 0.00 | 24 | 0.09 |
| > 1000x | 40 | 0 | 0 | 0.0008 | 0.00 | 31 | 0.00 |

The ≤ 5x tickets won more often than other bands (6 of 20), but less often than their fill prices implied (30% vs 40%). The 6 wins are spread over Oct 21 – Dec 1 and mixed shapes (NBA YES props, NFL yardage NO, a 2-leg NHL ticket). The preregistered condition (R above 1 with interval above 1) fails, so the pregame 3x–5x stack was not run.
Call: low-band difference does not hold as an edge over price. L31 REFUTED as a settlement edge on real fills.

## T3 — Blaine's 50x–1000x target bands in real fills (before Dec 15)
| group | n | settled wins | sold for profit | sold at loss | stake | P&L | median legs | median NO share |
|---|---|---|---|---|---|---|---|---|
| < 50x | 85 | 6 | 0 | 0 | $213.90 | −$162.00 | 18 | 0.57 |
| 50x–1000x | 251 | 0 | 5 | 2 | $613.14 | −$470.03 | 25 | 0.30 |
| > 1000x | 40 | 0 | 1 | 0 | $112.47 | −$122.23 | 31 | 0.00 |

Sold for profit, all later settled NO: Oct 3 NFL/NCAAF moneyline 213x, +$13.79; Nov 22 NFL 135x, 156x, 476x, about +$12 each; Nov 26 NCAAF 909x, +$40.18; Nov 28 NCAAF 1429x, +$0.88. All are YES moneyline/spread tickets with one leg per game. Their profit depended on selling before settlement.
Dec 15, recorded only, not scored: OT736F 22.7x, PKOKQD 14.9x, OXWOEE 22.0x sold for profit and later settled yes; two all-NO losers at 34.5x and 196x. These are below 50x.

Reading: on settlement, no real fill at 5x or above before Dec 15 won. In 50x–1000x the only profits came from early sales of YES moneyline/spread tickets, and cash-out cannot be studied on paper (L30 closed). Nothing here supports a 50x–1000x settlement edge.

## Ledger changes
- L32: REFUTED (exposed) at 3x–20x; 50x+ not buildable in the Nov 22 shape.
- L31: REFUTED as a settlement edge; ≤ 5x R 0.75 [0.24, 1.37]; stack not run.
- L30 stays closed. NHL parking note unchanged.

## Next tests (tagged)
1. L32 (shape limit): if NFL NO parlays are revisited, only a shape without the ≤ 4 legs per game cap could reach 50x+, and it would be a new look on the same 5 Sundays; otherwise park NFL NO parlays.
2. L31 (low band, forward): the ≤ 5x band is the only real-fill band with settled wins, but it is below price; watch only if new real fills at ≤ 5x are recorded.
3. L29 (forward): read-only check of whether near-tip NBA prop asks are being captured for later slates, when a later round asks for it.
