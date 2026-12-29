# CLA-359 — Leg-Selection Rules: By series, Dec 26 (tight liquidity)

Claude Architect, Worker 8. Written Dec 27 2026, 7:53–8:20 PM PT. Research and spec only: nothing was placed, quoted or changed in production, and no RFQ was created. No SQLite database was opened. No result for a game dated Dec 27 or later was read; the leg table filters on the ticker date before any outcome is grouped.

Scope is the six core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB). Soccer, darts, cricket, tennis and international basketball appear in the GB-145 Dec 26 table but are out of scope and get no rule here. NCAAB lines are used only as calibration evidence; NCAAB stays out of Kalshi parlays.

## 1. Summary

The source is GB-145's "By series, Dec 26 (tight liquidity)" table (`research/discovery/all_sport_booster_universe.md` §2). That table counts the tight 80–98¢ sides in each series on one evening. This brief turns it into leg-selection rules, using every graded leg that appeared on a placed Kalshi ticket (Nov 1 to Dec 26: 6,356 legs at 80–99¢ asks, 667 games, 39 dates). It also uses the tight-quote tracker panel from CLA-264 (32,368 graded legs).

**What the evidence says.**

| Finding | Evidence |
|---|---|
| Series identity is not a selector once you have a tight quote | Tracked props in the five tracked series, tight quotes: every series × side is within ±2 points of its mid (4.6). A walk-forward series-shrinkage adjustment on placed legs changed Brier from 0.10276 to 0.10270 and won on 6 of 14 days (4.3) |
| Two price floors carry nearly all of the shortfall on placed legs | Forward week Dec 20–26, NCAAB out, 2,103 legs. Protected YES under 96¢: 639 legs hit 82.2% against an 88.3¢ ask (gap −6.2, game-clustered SE 2.0). Line legs under 85¢: 108 legs, 77.8% against 81.7¢ (−4.0, SE 4.2). The other 1,356 legs hit 90.3% against 90.4¢ (gap −0.0) (section 6) |
| The Protected floor held on the days after it was set | Dec 23–26 only: Protected YES under 96¢, 372 legs, gap −7.1, SE 2.5 (z −2.8). Legs dropped by R1 or R2 missed their ask on 5 of the 6 days with data; Dec 26 alone: 81.4% against 88.2¢ (167 legs) |
| Game-line NO legs are a booster only at the tail | Non-NCAAB game-line NO legs (totals, spreads): 80–85¢ hit 76.5% against 81.8¢ (153 legs; −5.2 before Dec 20, −5.5 after); 90¢+ hit 94.1% against 92.3¢ (85 legs; +1.6 and +2.3) (4.5) |
| Nested rungs of one ladder are one bet, not two | Same game, same total series and side: 232 pairs of placed contracts, 34 joint misses against 3.2 expected if they were independent (5.2) |
| Same-player Protected stacks are strongly dependent | Two Protected YES legs on one player: residual correlation 0.34, 32 joint misses against 6.7 expected. Different players in one game: 0.017 (5.1) |
| Line legs from one game depend on each other; a line and a player prop do not | Same-game spread + team total 0.22, moneyline + spread 0.39, total + spread −0.004. Line + standard prop −0.002 (5.1, 5.2) |
| Tickets are long, so leg calibration is worth more than any booster | All 572 fully graded tickets on file: median 27 legs, 4 won. At 90¢ legs, a 1000x ticket needs 66 legs; overstating each leg by 1 point cuts its no-miss chance to 0.48 of the stated value, and 3 points cuts it to 0.11 (7.1) |
| Most of the Dec 26 tight sides are unusable on a Protected ticket | Of the Dec 26 tight counts, NHL player NO ceilings (GOAL, PTS, AST, FIRSTGOAL: 318 sides) and NBA/NFL player NO ceilings are role-locked traps under the standing order "no player NO ceiling traps". What is left is the 96¢+ Protected floors, the line tails and the team totals (section 3) |

**Rules in one paragraph.** Take a Protected YES floor only at a 96¢+ ask, one per player per ticket, on the safest rung offered. If that rung is at its exposure cap, switch players. Take game-line NO boosters only at a 90¢+ ask, from games with no other line leg on the ticket, and never two rungs of one ladder. Value every leg at min(model, mid), never at the ask. Cap same-game legs by ladder. Drop any leg whose added multiplier falls below 97% of its probability cost after the RFQ credit (7.4). Section 7 gives the full table and section 10 the code.

**Decisions for you.**

- **Nothing here is live.** The two price floors (R1, R2) and the ladder-duplicate block (I3) are written as shadow rules. R1 matches the existing "*PROT YES needs 96c+" research finding and now has forward z −2.8 on Dec 23–26. That is just under the 3.0 promotion bar, so it stays in shadow. Dec 27 is the next sealed forward day.
- **R2 and the line-NO tail rule** each rest on about 100–150 legs per arm. They point the same way in both halves but are not significant (z about −1.5). Keep them as shadow flags.
- **I3 and I4 (one rung per ladder, one Protected leg per player)** are construction rules, not price rules. I recommend them for the builder's lint once you approve, because the dependence evidence (34 against 3.2, 32 against 6.7 joint misses) is far outside noise.

## 2. Scope, data and limits

| Source | What it gave | Size |
|---|---|---|
| `research/discovery/all_sport_booster_universe.md` | Dec 26 5:00 PM PT tight counts by series; RFQ credit by added leg | 187 series, 1,836 events; 24 RFQ variants |
| `data/real_kalshi_combos.jsonl` (`leg_grades` rows) | Every settled leg on a placed ticket, with side ask at build time | 10,217 unique contracts × side up to Dec 26; 6,356 at 80–99¢ from Nov 1 (`CLA-359_scripts/placed_legs_d26.jsonl`) |
| `CLA-264_scripts/panel_cls.jsonl` | Tracker legs with bid, ask, mid, quote class and outcome, Dec 3–26 | 32,368 legs; 19,255 tight |
| `CLA-055_scripts/legs_graded.jsonl` | Graded Dabble slip legs, Oct 21 – Dec 11 | 654 legs, 41 slips |
| CLA-303, CLA-305, CLA-306, CLA-343, CLA-346, CLA-348 reports | Protected book structure, switch-player result, empty-net margins, same-player stacks | cited, not re-run |

Limits that shape every number:

- **Placed legs are selected by the production builder.** A gap against the ask is a statement about legs the builder chose, not about the series as a whole. The tracker panel (4.6) is the unselected check, but it covers only five standard series plus NCAAB lines.
- **All Protected evidence is from Dec 20–26.** Protected legs entered tickets on Dec 20, so no Protected rule has a before/after split. Section 6 uses Dec 23–26 as the cleanest forward window for R1. Earlier briefs that set the 96¢ figure used data through Dec 22.
- **The ask is the build-time side ask.** For line series there is no bid on placed legs, so "mid" in the examples is assumed to be ask − 1¢ for lines and ask − 1.8¢ for Protected legs (the CLA-303 measured mean). The examples label this.
- **Game-clustered standard errors** are `sqrt(Σ_g (Σ (y − ask))²) / n`, with clusters by Kalshi game code. They do not cluster by date, so a bad night counts as many games.
- **`python3` was refused**, so every pass is inline `jq` (programs in `CLA-359_scripts/README.md`). The prototype in section 10 is unexecuted Python, written against the `jq` logic.
- **Dabble data stops on Dec 11** and its lines sit near 50–75%, so Dabble rules here are structural, not price floors.

## 3. Reading the Dec 26 by-series table as a leg supply

GB-145 counted one market side per row (YES or NO) at an 80–98¢ ask with at least 5 contracts displayed and a spread of 5¢ or less. The table is a supply list, not a recommendation. Under the standing orders and the evidence below, here is what each block contributes to a Protected ticket:

| Series block (Dec 26 tight 80%+ / 90%+) | Usable on a Kalshi ticket? | Rule that applies |
|---|---|---|
| KXNHLTOTAL 48 / 27 (NO Over 9.5 at 85–97¢; YES Over 2.5 at 98¢) | Yes, as independent tail boosters | B1: NO side at 90¢+; goalie and referee vetoes; one rung per game |
| KXNHLGOAL 138 / 90, KXNHLPTS 93 / 64, KXNHLAST 69 / 46, KXNHLFIRSTGOAL 18 / 18 (all NO) | No | Player NO ceilings are role-locked traps under the standing order. No NHL `*PROT` series exists, so there is no NHL YES player floor either (CLA-341) |
| KXNHLSPREAD 30 / 12 (NO) | Only at 90¢+ | B2: placed NHL spread NO at 80–85¢ hit 61.1% against 81.8¢ (18 legs); empty-net goals widen 3+ margins (CLA-343) |
| KXNHLTEAMTOTAL 21 / 6 | Neutral | B3 team-total rule |
| KXNHL1PSPREAD / 1PTOTAL 6+4 / 4+0 | No evidence | D_UNTESTED: shadow only |
| KXNBATOTAL 74 / 43, KXNBATOTALPRECISE 64 / 39 | Yes at 90¢+ NO | B1. PRECISE is the same game total on a finer grid, so it shares the ladder key with KXNBATOTAL (I3) |
| KXNBATEAMTOTAL 97 / 55 | Yes | B3 |
| KXNBASPREAD 69 / 47 (NO) | Yes at 90¢+ | B2 |
| KXNBA1H/1Q SPREAD and TOTAL (111 / 58) | Shadow only | No graded placed legs. A first-half leg and a full-game leg on one game are nested scripts (I5) |
| KXNBAREB/3PT/PTS/AST (standard, 374 sides at 80%+) | NO ceilings: no. YES floors: only as `*PROT` | The standing order requires `*PROT` on every YES player prop |
| KXNBAREBPROT/3PTPROT/PTSPROT/ASTPROT/PRAPROT (214 / 111) | Yes at 96¢+ | P1–P4 |
| KXNFLSPREAD 12 / 8, KXNFLTOTAL 9 / 5, KXNFLWINMARGIN 4 / 3 | Yes at 90¢+ NO | B1/B2; WINMARGIN shares the spread ladder key |
| KXNFLTEAMTOTAL 11 / 7 | Yes | B3 |
| KXNFLTD/RECYDS/REC/RSHYDS standard (108 at 80%+) | NO ceilings: no | Placed NFL rushing NO 80.0% against 89.2¢ (55 legs, −9.2); TD NO −3.9 (110 legs) |
| KXNFLRECYDSPROT / RECPROT / TDPROT (31) | Yes at 96¢+ | P1. Placed RECYDSPROT YES: 64.3% against 85.6¢ (28 legs, 7 games) |
| KXNCAAFSPREAD 25 / 12, KXNCAAFTOTAL 13 / 8 | Yes at 90¢+ NO | B1/B2. Only 2 bowls on Dec 26, so at most 2 such legs per ticket |
| NCAAB (KXNCAAMB*) | No | Excluded from Kalshi parlays |
| MLB | No Dec 26 slate | B1 applies in 2027 (CLA-352 total-leg distance thresholds) |

So on a slate like Dec 26, the usable supply is:

1. Protected floors at 96¢+ (on Dec 26 about 31 NBA Protected YES sides were at 90%+; fewer at 96¢+).
2. One tail line per game: NO Over the top total rung, or NO on the big spread.
3. Team-total floors.

Most of the 1,127 NBA and 429 NHL "booster" sides are player NO ceilings or extra rungs of one ladder. After I1–I4 (7.3), a game supplies at most one or two independent line boosters, so the Dec 26 placed tickets' 24 games supported roughly 24–48 of them, not hundreds.

## 4. Calibration by series

### 4.1 Placed legs by series, against the ask (Nov 1 – Dec 26, ask 80–99¢)

Gap is hit rate minus mean ask, in points. SE is game-clustered. Series with 15+ legs.

| Series | Legs | Dates | Games | Hit % | Ask ¢ | Gap | SE | Brier |
|---|---|---|---|---|---|---|---|---|
| KXNBAREB | 956 | 28 | 184 | 90.8 | 89.7 | +1.1 | 0.9 | 0.0809 |
| KXNBA3PT | 715 | 27 | 139 | 90.5 | 90.0 | +0.5 | 1.2 | 0.0856 |
| KXNBAPTS | 681 | 26 | 148 | 88.4 | 89.1 | −0.7 | 1.2 | 0.1006 |
| KXNHLPTS | 656 | 14 | 107 | 89.9 | 87.5 | +2.5 | 1.3 | 0.0895 |
| KXNBAAST | 540 | 26 | 158 | 89.3 | 90.8 | −1.5 | 1.4 | 0.0926 |
| KXNCAAMBTOTAL (excluded sport) | 254 | 10 | 145 | 84.3 | 89.3 | −5.0 | 3.3 | 0.1332 |
| KXNBAREBPROT | 248 | 6 | 39 | 88.3 | 90.9 | −2.6 | 2.0 | 0.1016 |
| KXNCAAMBSPREAD (excluded sport) | 226 | 12 | 158 | 89.4 | 89.6 | −0.2 | 2.1 | 0.0901 |
| KXNFLRECYDS | 217 | 12 | 51 | 88.9 | 89.1 | −0.1 | 2.5 | 0.0947 |
| KXNHLGOAL | 174 | 6 | 19 | 92.5 | 90.3 | +2.3 | 1.9 | 0.0697 |
| KXNBATOTAL | 150 | 17 | 79 | 88.0 | 86.2 | +1.8 | 3.8 | 0.1016 |
| KXNBATEAMTOTAL | 145 | 12 | 54 | 89.7 | 87.5 | +2.2 | 3.2 | 0.0921 |
| KXNBASPREAD | 143 | 15 | 77 | 84.6 | 85.2 | −0.6 | 3.5 | 0.1258 |
| KXNBAPTSPROT | 137 | 5 | 33 | 78.1 | 88.2 | −10.1 | 4.3 | 0.1768 |
| KXNBAASTPROT | 121 | 6 | 36 | 85.1 | 90.4 | −5.2 | 3.2 | 0.1238 |
| KXNBA3PTPROT | 120 | 6 | 35 | 88.3 | 88.3 | −0.0 | 2.9 | 0.1001 |
| KXNFLTD | 110 | 5 | 20 | 82.7 | 86.6 | −3.9 | 2.3 | 0.1428 |
| KXNHLTOTAL | 84 | 15 | 68 | 89.3 | 86.7 | +2.6 | 3.4 | 0.0932 |
| KXNFLRSHYDS | 72 | 8 | 34 | 80.6 | 88.6 | −8.1 | 4.1 | 0.1485 |
| KXNHLAST | 68 | 5 | 12 | 85.3 | 91.6 | −6.4 | 4.7 | 0.1288 |
| KXNBASTL | 56 | 4 | 17 | 92.9 | 90.5 | +2.4 | 3.4 | 0.0669 |
| KXNBAPRA | 54 | 6 | 21 | 81.5 | 84.7 | −3.2 | 4.9 | 0.1544 |
| KXNHLSPREAD | 43 | 13 | 37 | 76.7 | 86.7 | −9.9 | 6.8 | 0.1751 |
| KXNFLPASSYDS | 40 | 5 | 26 | 92.5 | 90.2 | +2.3 | 4.3 | 0.0695 |
| KXNCAAMBGAME (excluded sport) | 38 | 12 | 36 | 89.5 | 89.2 | +0.3 | 5.0 | 0.0923 |
| KXNFLREC | 37 | 3 | 5 | 91.9 | 88.7 | +3.2 | 3.1 | 0.0716 |
| KXNBAPRAPROT | 36 | 4 | 17 | 83.3 | 87.5 | −4.1 | 7.1 | 0.1404 |
| KXNFLRECYDSPROT | 28 | 4 | 7 | 64.3 | 85.6 | −21.3 | 12.4 | 0.2627 |
| KXNFLRECPROT | 24 | 3 | 6 | 87.5 | 89.5 | −2.0 | 3.3 | 0.1095 |
| KXNCAAFSPREAD | 19 | 3 | 19 | 73.7 | 88.1 | −14.4 | 10.7 | 0.2176 |
| KXNBABLK | 15 | 1 | 9 | 100.0 | 90.6 | +9.4 | 4.4 | 0.0092 |
| KXNCAAFTEAMTOTAL | 15 | 3 | 14 | 93.3 | 90.8 | +2.5 | 6.7 | 0.0661 |

All series together: 6,356 legs hit 88.4% against an 89.1¢ ask (−0.7).

The standard player series with large samples hit their ask. The worst series are all Protected series or player NO ceilings with small samples. Sections 4.3 and 6 show the Protected shortfall is better captured by a price band than by the series name.

### 4.2 Series × side, before and after Dec 20

Placed legs with 20+ in the cell. "Train" is dates up to Dec 19, "test" Dec 20–26.

| Series, side | Legs | Gap all | SE | Train n / gap | Test n / gap | Same sign? |
|---|---|---|---|---|---|---|
| KXNHLPTS no | 655 | +2.5 | 1.3 | 582 / +2.8 | 73 / −0.1 | no |
| KXNBAREB yes | 511 | +1.2 | 1.2 | 464 / +2.2 | 47 / −8.7 | no |
| KXNBAPTS no | 495 | +0.1 | 1.3 | 346 / −0.2 | 149 / +0.9 | no |
| KXNBA3PT no | 479 | +0.9 | 1.4 | 326 / +1.7 | 153 / −0.8 | no |
| KXNBAREB no | 445 | +1.0 | 1.4 | 278 / +0.5 | 167 / +1.8 | yes (+) |
| KXNBAAST no | 350 | −2.0 | 1.7 | 201 / −3.7 | 149 / +0.3 | no |
| KXNBAPTS yes | 186 | −2.8 | 2.6 | 150 / −2.4 | 36 / −4.6 | yes (−) |
| KXNHLGOAL no | 174 | +2.3 | 1.9 | 104 / +1.9 | 70 / +2.7 | yes (+) |
| KXNFLRECYDS no | 168 | +1.5 | 2.1 | 124 / +1.7 | 44 / +1.0 | yes (+) |
| KXNBASPREAD no | 128 | −1.7 | 3.9 | 61 / +2.0 | 67 / −5.1 | no |
| KXNFLTD no | 110 | −3.9 | 2.3 | 90 / −4.7 | 20 / 0.0 | no |
| KXNBATEAMTOTAL yes | 107 | +2.0 | 3.7 | 91 / +1.5 | 16 / +5.3 | yes (+) |
| KXNHLAST no | 68 | −6.4 | 4.7 | 39 / −12.7 | 29 / +2.2 | no |
| KXNFLRSHYDS no | 55 | −9.2 | 4.9 | 44 / −7.1 | 11 / −17.6 | yes (−) |
| KXNHLTOTAL no | 53 | +2.0 | 4.3 | 42 / −0.9 | 11 / +12.9 | no |
| KXNHLSPREAD no | 43 | −9.9 | 6.8 | 26 / −1.5 | 17 / −22.8 | yes (−) |

Only 7 of 16 cells keep their sign across the split, about what chance gives. The two negative cells that persist, NFL rushing NO ceilings and NHL spread NO, are already covered by other rules (no player NO ceilings; B2). Series × side is not a stable selector on its own.

### 4.3 Walk-forward: does a series adjustment help?

**Test.** For each test date D from Dec 8 to Dec 26 (14 dates with legs), I fit on placed legs dated before D only:

- Family gap `g_f = Σ(y − ask) / (n_f + 100)`, over the families Protected, player prop and line × side.
- Series gap `g_s = (Σ_s(y − ask) + 100·g_f) / (n_s + 100)`, shrunk toward its family.

The adjusted probability is `clip(ask + g_s, 0.5, 0.995)`. A veto fires when `n_s ≥ 40` and `g_s ≤ −0.03`.

| Measure | Value |
|---|---|
| Test legs / days | 3,905 / 14 |
| Brier, ask | 0.10276 |
| Brier, series-adjusted | 0.10270 |
| Days where adjustment helped / hurt | 6 / 8 |
| Vetoed legs | 204: hit 85.8% against 89.4¢ |
| Kept legs | 3,701: hit 88.2% against 89.3¢ |
| Vetoed series × side | ASTPROT yes 76 (86.8 against 91.3), PTSPROT yes 83 (79.5 against 88.2), REBPROT yes 31 (93.5 against 88.4), NCAAB total yes 14 |

**Verdict: null.** The adjustment is a Brier tie and loses on more days than it wins. The veto only fired on Protected series, through the family prior, and it caught them less cleanly than the plain 96¢ price floor in section 6. Per-series probability offsets are not promoted. Rules in this report key on family, side and price band, not on the series name.

### 4.4 Family × price band (placed legs)

| Family, ask band | Legs | Games | Hit % | Ask ¢ | Gap | SE | Train n / gap | Test n / gap |
|---|---|---|---|---|---|---|---|---|
| Player prop 80–85 | 708 | 234 | 81.2 | 82.3 | −1.1 | 1.5 | 559 / −0.9 | 149 / −1.6 |
| Player prop 85–90 | 1,470 | 291 | 88.2 | 87.2 | +1.0 | 0.8 | 1,130 / +1.6 | 340 / −1.0 |
| Player prop 90–95 | 1,748 | 273 | 92.3 | 92.0 | +0.2 | 0.7 | 1,321 / +0.2 | 427 / +0.4 |
| Player prop 95–99 | 480 | 129 | 96.0 | 96.4 | −0.3 | 0.9 | 309 / −0.9 | 171 / +0.7 |
| Protected 80–85 | 152 | 37 | 73.7 | 82.3 | −8.6 | 4.6 | 5 / — | 147 / −8.2 |
| Protected 85–90 | 208 | 39 | 84.1 | 87.0 | −2.9 | 2.3 | 2 / — | 206 / −3.0 |
| Protected 90–95 | 261 | 43 | 84.7 | 92.1 | −7.4 | 2.8 | 1 / — | 260 / −7.4 |
| Protected 95–99 | 120 | 39 | 97.5 | 97.0 | +0.5 | 1.3 | 2 / — | 118 / +0.5 |
| Line 80–85 | 341 | 190 | 78.6 | 81.9 | −3.3 | 2.5 | 233 / −3.1 | 108 / −4.0 |
| Line 85–90 | 390 | 227 | 87.7 | 87.3 | +0.4 | 1.8 | 231 / −0.2 | 159 / +1.2 |
| Line 90–95 | 426 | 245 | 91.1 | 92.1 | −1.0 | 1.5 | 339 / −0.8 | 87 / −1.9 |
| Line 95–99 | 52 | 43 | 98.1 | 95.8 | +2.3 | 2.0 | 45 / +1.9 | 7 / +4.7 |

Line rows include NCAAB. Without NCAAB: line 80–85 is −2.1 (273 legs), 85–90 +1.9, 90–95 +0.3, 95–99 +4.2 (23 legs).

Standard player props are calibrated to their ask in every band, in both halves. Protected legs are fine at 95¢+ and short everywhere below it. The 85–90 Protected band is the least bad; it does not reach significance on its own (z −1.3).

### 4.5 Line legs by side, band and level (NCAAB out)

| Side, band, level | Legs | Games | Hit % | Ask ¢ | Gap | SE | Train / test gap |
|---|---|---|---|---|---|---|---|
| NO 80–85 game line | 153 | 104 | 76.5 | 81.8 | −5.4 | 3.6 | −5.2 / −5.5 |
| NO 85–90 game line | 105 | 55 | 87.6 | 87.2 | +0.4 | 3.3 | +5.1 / −2.2 |
| NO 90¢+ game line | 85 | 59 | 94.1 | 92.3 | +1.9 | 2.6 | +1.6 / +2.3 |
| NO 90¢+ team total | 12 | 8 | 100.0 | 92.2 | +7.8 | 3.0 | +7.6 / +8.0 |
| YES 80–85 team total | 38 | 31 | 92.1 | 82.1 | +10.0 | 5.9 | +9.1 / +18 (4 legs) |
| YES 85–90 game line | 45 | 36 | 95.6 | 87.6 | +8.0 | 4.4 | +12.2 / +2.2 |
| YES 85–90 team total | 42 | 35 | 83.3 | 87.4 | −4.1 | 5.7 | −5.3 / −1.6 |
| YES 90¢+ game line | 45 | 36 | 88.9 | 92.4 | −3.5 | 4.6 | −2.7 / −5.3 |
| YES 90¢+ team total | 58 | 43 | 93.1 | 92.8 | +0.3 | 4.1 | +1.1 / −4.7 |

By sport, at 90¢+ game-line NO: NBA total 15 of 15 (92.4¢), NBA spread 20 of 21 (92.1¢), NHL total 16 of 17 (91.9¢), NHL spread 9 of 10 (91.7¢). Near the main line, at 80–85¢: NBA spread NO 75.4% against 81.9¢ (69 legs), NHL spread NO 61.1% against 81.8¢ (18), NHL total NO 79.2% against 81.8¢ (24).

What this means: a NO leg near the main line is a coin-flip-adjacent bet priced as safe, and it misses about 5 points more than its ask in both halves. A NO leg at the tail is what GB-145 calls a booster, and it hits at or above its ask. The team-total YES leads at 80–85¢ and game-line YES at 85–90¢ are interesting, but they rest mostly on the train half and are not used (shadow leads only).

### 4.6 Unselected check: tight tracker legs by series, against the mid

From CLA-264's panel: tight quote (bid ≥ 30¢, width ≤ 4¢, ask 80–98¢, pre-game), Dec 3–26. "Gap" is against the mid.

| Series, side | Tight legs | Hit % | Mid ¢ | Gap vs mid | SE | Gap vs ask | Dec 20+ gap |
|---|---|---|---|---|---|---|---|
| KXNBA3PT no | 1,824 | 88.5 | 88.3 | +0.3 | 0.8 | −0.6 | +0.8 |
| KXNBA3PT yes | 687 | 87.5 | 85.6 | +1.8 | 1.3 | +1.0 | +1.5 |
| KXNBAAST no | 1,294 | 87.6 | 88.6 | −1.0 | 0.9 | −1.8 | −0.5 |
| KXNBAAST yes | 637 | 88.1 | 88.1 | −0.1 | 1.2 | −0.9 | +0.8 |
| KXNBAPTS no | 1,676 | 87.8 | 88.0 | −0.3 | 0.8 | −1.1 | −0.6 |
| KXNBAPTS yes | 736 | 85.1 | 85.4 | −0.4 | 1.3 | −1.1 | −4.4 |
| KXNBAREB no | 1,588 | 88.2 | 88.3 | −0.0 | 0.8 | −0.9 | +0.4 |
| KXNBAREB yes | 1,122 | 87.5 | 87.2 | +0.3 | 0.9 | −0.6 | +0.5 |
| KXNHLPTS no | 1,584 | 89.1 | 87.4 | +1.8 | 1.1 | +0.9 | +0.6 |
| KXNCAAMBSPREAD no | 3,132 | 90.9 | 91.1 | −0.2 | 0.7 | −1.1 | +0.5 |
| KXNCAAMBSPREAD yes | 483 | 92.3 | 90.5 | +1.8 | 1.5 | +1.0 | −0.8 |
| KXNCAAMBTOTAL no | 2,064 | 89.7 | 88.4 | +1.3 | 1.2 | 0.0 | +2.3 |
| KXNCAAMBTOTAL yes | 2,230 | 87.3 | 88.3 | −1.0 | 1.2 | −2.2 | −1.5 |
| KXNCAAMBGAME yes | 193 | 89.6 | 90.0 | −0.4 | 2.1 | −0.9 | −1.2 |

Every series × side is within 2 points of its mid, and only one is outside 1.5 SE. This is the base fact behind every rule below: **with a tight quote, the mid is the leg probability, whatever the series.** The standard NBA points YES floor's Dec 20+ cell (−4.4, 249 legs) is the one to watch. It matches CLA-332's "Protected points legs under-hit".

## 5. Dependence by series family

### 5.1 Same-game pairs of placed contracts

All within-game pairs of distinct placed contracts, Nov 1 – Dec 26. The residual is `z = (y − ask)/√(ask(1 − ask))` and ρ is the mean of `z_a·z_b`. "Expected" joint misses assume independence at the ask, which understates expectation for Protected legs, since those miss more than their ask. Read those rows as an upper bound on the excess.

| Pair type | Pairs | ρ | Joint misses | Expected if independent |
|---|---|---|---|---|
| Prop–prop, different players | 42,428 | 0.006 | 526 | 465 |
| Prop–prop, same player | 2,729 | 0.117 | 59 | 28 |
| Prop–Protected, different players | 13,419 | 0.009 | 255 | 145 |
| Prop–Protected, same player | 1,056 | 0.072 | 28 | 12 |
| Protected–Protected, different players | 6,859 | 0.017 | 167 | 80 |
| Protected–Protected, same player | 581 | 0.342 | 32 | 7 |
| Line–prop | 10,470 | −0.002 | 145 | 135 |
| Line–Protected | 4,186 | 0.040 | 109 | 59 |
| Line–line | 2,730 | 0.171 | 98 | 45 |

### 5.2 Same-game line pairs by kind

| Pair | Pairs | ρ | Joint misses | Expected |
|---|---|---|---|---|
| Total–total, same series and side (nested rungs) | 232 | 1.16 | 34 | 3.2 |
| Total–total, other (e.g. full game and precise grid on opposite sides) | 195 | −0.08 | 0 | 3.5 |
| Spread–spread, same series and side | 207 | 0.25 | 10 | 3.2 |
| Team total–team total, same series and side | 136 | 0.26 | 5 | 2.0 |
| Spread–team total | 369 | 0.22 | 13 | 6.9 |
| Moneyline–spread | 68 | 0.39 | 4 | 1.0 |
| Spread–total | 922 | −0.004 | 21 | 15.2 |
| Total–team total | 332 | 0.04 | 7 | 5.4 |

(ρ above 1 is possible on the standardized scale when both legs are priced high and miss together.)

Reading: two rungs of one ladder are effectively the same bet. A spread with its own team total, or a moneyline with its spread, is a game-script pair. A game total with a spread is independent. Player legs from different players in one game are independent of each other and of the lines, which matches CLA-348 and CLA-087. Same-player stacks are dependent, most of all two Protected floors on one player, which matches CLA-346 and CLA-282.

### 5.3 What tickets actually held (Dec 1–26, 301 graded tickets with dates in range)

- 10 tickets held two or more rungs of one line ladder (17 groups; none of those missed twice on the ticket).
- 63 tickets held two or more Protected legs on one player.
- Legs from the single most-used game per ticket: median 7, 75th percentile 12, maximum 46.

GB-145 measured same-game additions at 92–96% RFQ credit. So the typical ticket pays the same-game haircut many times over, and gets nothing for it in leg accuracy.

## 6. Forward-week test of the two price floors

Legs Dec 20–26, NCAAB out, 2,103 legs in 67 games.

- **R1:** drop a Protected YES leg with an ask under 96¢.
- **R2:** drop a line leg with an ask under 85¢.

| Arm | Legs | Games | Hit % | Ask ¢ | Gap | SE | Brier |
|---|---|---|---|---|---|---|---|
| All | 2,103 | 67 | 87.2 | 89.3 | −2.1 | 1.0 | 0.1082 |
| R1 dropped (Protected < 96¢) | 639 | 43 | 82.2 | 88.3 | −6.2 | 2.0 | 0.1483 |
| R2 dropped (line < 85¢) | 108 | 44 | 77.8 | 81.7 | −4.0 | 4.2 | 0.1741 |
| Kept | 1,356 | 63 | 90.3 | 90.4 | −0.0 | 0.8 | 0.0840 |

By day:

| Date | Kept n / hit / ask | Dropped n / hit / ask |
|---|---|---|
| Dec 21 | 364 / 90.4 / 90.3 | 280 / 82.5 / 87.3 |
| Dec 22 | 64 / 89.1 / 91.8 | 18 / 88.9 / 86.6 |
| Dec 23 | 571 / 90.2 / 90.9 | 194 / 79.4 / 87.3 |
| Dec 24 | 2 / — | 4 / — |
| Dec 25 | 170 / 90.0 / 87.8 | 84 / 82.1 / 86.5 |
| Dec 26 | 185 / 91.4 / 90.6 | 167 / 81.4 / 88.2 |

For R1 on Dec 23–26 only (after the 96¢ figure was set from data through Dec 22): 372 legs, gap −7.1, SE 2.5, z −2.8. That is the cleanest forward evidence available and it is just short of the 3.0 bar. On the expected-miss scale, a 30-leg ticket built from dropped-arm legs expects 5.3 misses against 3.5 at the ask. Built from kept-arm legs it expects 2.9, matching its ask.

Caveat: the kept arm's calibration is a property of placed legs, which already passed the production builder. It does not show that every 96¢+ Protected leg on the board is calibrated.

## 7. Kalshi leg-selection rules (100x, 250x, 500x, 1000x ladders)

### 7.1 Why calibration dominates on these ladders

For a no-miss ticket priced fairly at mean leg probability p, a target multiplier M needs n = ⌈ln M / −ln p⌉ legs. Protected Picks (one miss allowed) lowers the multiplier for a given leg set; this table is the plain-product bound.

| M | p | Legs n | P(no miss) | P(≤ 1 miss) | No-miss chance if each leg is 1 pt worse | if 3 pts worse |
|---|---|---|---|---|---|---|
| 100x | 0.85 | 29 | 0.0090 | 0.055 | × 0.71 | × 0.35 |
| 100x | 0.90 | 44 | 0.0097 | 0.057 | × 0.61 | × 0.23 |
| 100x | 0.95 | 90 | 0.0099 | 0.057 | × 0.39 | × 0.06 |
| 250x | 0.90 | 53 | 0.0038 | 0.026 | × 0.55 | × 0.17 |
| 500x | 0.90 | 59 | 0.0020 | 0.015 | × 0.52 | × 0.14 |
| 1000x | 0.85 | 43 | 0.0009 | 0.008 | × 0.60 | × 0.21 |
| 1000x | 0.90 | 66 | 0.0010 | 0.008 | × 0.48 | × 0.11 |
| 1000x | 0.95 | 135 | 0.0010 | 0.008 | × 0.24 | × 0.01 |

The R1-dropped Protected legs sat 6.2 points under their ask. A 1000x ticket that takes even a third of its legs from that arm loses most of its win chance. One leg at 3 points of overstatement costs as much win chance as giving up about a 3% multiplier boost. The ranking is therefore: leg accuracy first, independence second, booster payout third.

### 7.2 Inclusion thresholds and vetoes by series family

`p_use = min(model_p, mid)` where a model exists, else `mid` (CLA-184, CLA-303). For Protected legs `mid` is the Protected book's own mid, never the ask. All thresholds are on the leg's own quote at build time.

| Code | Family / series | Include when | Veto when | Evidence |
|---|---|---|---|---|
| Q0 | Every leg | Tight: bid ≥ 30¢, width ≤ 4¢ (≤ 5¢ at a 96¢+ ask), pre-game with verified start time | Bid < 30¢ (empty book); start time unverified or > 30 min conflict; game started | CLA-303: empty books hit 26–38% against 93¢ asks |
| P1 | `*PROT` YES (NBA PTS/REB/AST/3PT/PRA/STL/BLK/STOCK, NFL REC/RECYDS/RSHYDS/PASSYDS/PASSTDS/TD) | Ask ≥ 96¢ and `p_use` ≥ the ladder floor in 7.5 | Ask < 96¢ (R1). Player status not "active" at the last injury check | Section 6: −6.2 (639 legs), −7.1 on Dec 23–26 |
| P2 | `*PROT` YES, rung choice | The safest rung offered for that player and stat | A tighter rung of the same player when the safer rung is capped. Switch players instead | CLA-305: switch player +34 pp in replay; CLA-306 |
| P3 | `*PROT` YES, points | As P1, plus an SD cushion (L20 mean − rung) / L20 SD ≥ 1.0 (threshold is a judgment; CLA-329 found the SD cushion sorts points floors) | Cushion < 1.0 | CLA-329, CLA-332; tracker NBA points YES Dec 20+ −4.4 |
| P4 | `*PROT` YES, NFL receiving yards | As P1, plus target share ≥ 18% over the last 4 games (judgment threshold, after CLA-314's volume gate) | Any WR/TE whose QB is questionable | Placed RECYDSPROT 64.3% against 85.6¢ (28 legs); CLA-314 volume gate |
| S1 | Standard YES player prop | Never on a Kalshi ticket. Use the `*PROT` twin | Always | Standing order |
| S2 | Standard NO player ceiling (any series) | Never as a booster | Always, unless Blaine names the leg | Standing order "no player NO ceiling traps" |
| B1 | Game-total NO Over (NBA/NFL/NHL/NCAAF TOTAL, NBA TOTALPRECISE) | Ask ≥ 90¢. The rung is at least the sport's tail distance above the main total (judgment, not fitted: NBA ≥ 14 pts, NHL ≥ 3.5 goals, NFL/NCAAF ≥ 13 pts) | Ask < 85¢ (R2). 85–90¢: allowed only as the ticket's single "neutral" line leg. NHL: either starting goalie unconfirmed, or a backup goalie in net. NFL: wind ≥ 15 mph at kickoff is a YES-under veto only | 4.5: NO 90¢+ 94.1% against 92.3¢; 80–85 −5.4 in both halves |
| B2 | Spread NO (NBA/NFL/NHL/NCAAF SPREAD, NFL WINMARGIN) | Ask ≥ 90¢ | Ask < 90¢ for NHL (empty-net margins, CLA-343); ask < 85¢ in other sports | NHL spread NO 80–85: 61.1% against 81.8¢; NBA 75.4% against 81.9¢ |
| B3 | Team total (NBA/NFL/NHL/NCAAF TEAMTOTAL) | YES floor ≥ 85¢, or NO Over ≥ 90¢ | Team total and its own spread or moneyline on one ticket (I5) | 4.5; YES 80–85 lead held in shadow |
| B4 | YES Over a low game total (e.g. NHL Over 2.5 at 98¢) | Ask ≥ 96¢ | Breaks I3 if any other total rung of that game is on the ticket | YES 90¢+ game line −3.5 (45 legs): shadow flag |
| B5 | Moneyline YES (NBA/NHL/NFL/NCAAF GAME) | Ask ≥ 90¢ | Moneyline and spread of one team on one ticket (ρ 0.39) | Small samples |
| B6 | Period lines (NBA 1H/1Q, NHL 1P, NFL 1H/1Q) | Shadow only | Any full-game leg of the same game on the ticket | No graded placed legs |
| X1 | NCAAB (any) | Never on a Kalshi ticket | Always | Standing order |
| X2 | Soccer, tennis, UFC, darts, cricket, international basketball | Never | Always | Standing order |

### 7.3 Independence and exposure caps

Per ticket:

| Code | Rule |
|---|---|
| I1 | At most one leg per player per ticket, all series combined (Protected–Protected same-player ρ 0.34). One standard-twin NO leg on the same player is also blocked |
| I2 | At most one line leg per game, except one total plus one spread of the same game (ρ −0.004) |
| I3 | One rung per ladder. Ladder key = (game, family of series, side), where KXNBATOTAL and KXNBATOTALPRECISE are one family, and SPREAD and WINMARGIN are one family. A second rung is a duplicate, not a booster (34 joint misses against 3.2) |
| I4 | No team total with that team's spread or moneyline (ρ 0.22 and 0.39) |
| I5 | No period line (1H, 1Q, 1P) with any full-game line of the same game |
| I6 | Same-game legs per ticket, all families: ≤ 4 on 100x, ≤ 5 on 250x, ≤ 6 on 500x and 1000x. This is a judgment cap on the RFQ haircut (92–96% credit per same-game addition), not a fitted value |
| I7 | NBA/NFL Protected legs from one game: ≤ 3 per ticket (the line–Protected ρ of 0.04 and Protected–Protected ρ of 0.017 are small but positive) |

Per wave (all tickets placed under one label):

| Code | Rule | Example on a $25 wave (10 tickets × $2.50) |
|---|---|---|
| W1 | One contract on at most 40% of tickets | A leg may sit on at most 4 tickets, or $10 of ticket stake |
| W2 | One player on at most 50% of tickets, all rungs and series combined | At most 5 tickets, $12.50 |
| W3 | One game on at most 60% of tickets | At most 6 tickets, $15 |
| W4 | Switch-player rule: when a player's safest rung hits W1 or W2, the next candidate is a different player's safest rung, never the same player's tighter rung | — |

W1–W3 are judgment caps, set so that one bad night on one game cannot lose more than about 60% of the wave stake by itself. They are in line with CLA-326's finding that one leg sat on 68% of a slate's tickets.

### 7.4 Multiplier efficiency of a candidate leg

For a leg added to a ticket, with RFQ credit c (the share of 1/ask that the best quote actually pays: 0.99–1.01 for independent legs, 0.92–0.96 for same-game legs, from GB-145), the expected-value factor is:

```
f = c · p_use / ask           (1.00 = the leg leaves ticket EV unchanged)
E = ln(c / ask) / ln(1 / p_use)   (multiplier gained per unit of log win-probability given up)
```

**Rule M1.** Add a booster only if `f ≥ 0.97` and the best maker still quotes after the addition (GB-145 finding 3). Among boosters that pass, prefer the higher `p_use` (Blaine's priority), and use `f` to break ties.

Worked values. For mids I assumed ask − 1¢ for lines and ask − 1.8¢ for Protected legs (CLA-303). Credits are the measured GB-145 values.

| Candidate (Dec 26) | Ask | p_use (assumed mid) | Credit c | Payout gain | f | E | M1 |
|---|---|---|---|---|---|---|---|
| NHL PIT@CAR NO Over 9.5 | 94¢ | 0.93 | 0.999 | +6.3% | 0.988 | 0.84 | pass |
| NHL CBJ@WSH NO Over 9.5 | 92¢ | 0.91 | 0.993 | +7.9% | 0.982 | 0.81 | pass |
| NHL NYI@BOS NO Over 9.5 | 85¢ | 0.84 | 1.008 | +18.6% | 0.996 | 0.98 | fails B1 (ask < 90¢) |
| NCAAF MINN NO wins by 17.5+ | 94¢ | 0.93 | 1.010 | +7.4% | 0.999 | 0.99 | pass |
| NBA NOP@BKN NO Over 241.5 (other game) | 98¢ | 0.97 | 0.996 | +1.6% | 0.986 | 0.53 | pass, low value |
| Same game: Ausar Thompson 4+ reb `*PROT` (R1) | 93¢ | 0.912 | 0.941 | +1.2% | 0.923 | 0.13 | fail (R1 and M1) |
| Same game: Jenkins 1+ 3PM `*PROT` (R2) | 85¢ | 0.832 | 0.935 | +10.0% | 0.915 | 0.52 | fail (R1 and M1) |
| Same game: Claxton 2+ reb `*PROT` (R2) | 99¢ | 0.978 | 0.885 | −10.6% | 0.874 | <0 | fail (M1; maker 3bfc7aa4 left) |

What the table shows: no booster at the mid raises ticket EV (f < 1 for all of them). Each one trades a small EV cost for payout. Independent tail legs cost 1–2% each. Same-game additions cost 8–13% each and can lower the payout outright. NYI@BOS shows why the price floor sits on the probability side: its f is the best in the table, but its 85¢ band is where game-line NO legs miss by 5 points (4.5).

### 7.5 Ladder-specific floors

| Ladder | Mean `p_use` per leg (target) | Leg floor | Max line boosters | Max legs per game (I6) | Notes |
|---|---|---|---|---|---|
| 100x | ≥ 0.90 | 0.85 (Protected: 96¢ ask) | 6 | 4 | 30–45 legs; Protected floors are the core |
| 250x | ≥ 0.90 | 0.87 | 8 | 5 | Fill with more independent games, not tighter rungs |
| 500x | ≥ 0.91 | 0.88 | 10 | 6 | — |
| 1000x | ≥ 0.92 | 0.90 | 12 | 6 | 65+ legs at 92¢ is out of reach on a 24-game slate after I1–I6. Build a 1000x rung only on slates with 30+ eligible games, otherwise skip it and say so |

The floors rise with the ladder because each extra leg multiplies the cost of any miscalibration (7.1). On a Dec 26-sized slate, after I1–I7, the realistic supply is about 24 line tails plus the 96¢+ Protected floors. That supports 100x and 250x. It does not support a clean 1000x.

## 8. Dabble 16-leg rules

Dabble is not a Kalshi series board, but the same structure carries over. From 654 graded Dabble legs (41 slips, Oct 21 – Dec 11): legs hit 60.1% against a 65.4% model probability. Slips missed between 2 and 12 legs, and the mean slip used 8.3 events, with up to 3.4 legs from its biggest event.

| League, stat, side | Legs | Events | Hit % | Model p % |
|---|---|---|---|---|
| NBA threes less | 150 | 60 | 55.3 | 64.0 |
| NHL shots on goal less | 114 | 43 | 52.6 | 67.8 |
| NHL points less | 56 | 38 | 60.7 | 68.7 |
| NHL assists less | 51 | 28 | 74.5 | 76.4 |
| NBA PRA less | 45 | 14 | 62.2 | 60.7 |
| NBA assists less | 41 | 22 | 53.7 | 61.9 |
| NHL points more | 41 | 25 | 65.9 | 62.8 |
| NBA threes more | 28 | 20 | 53.6 | 63.6 |
| NBA points less | 19 | 12 | 73.7 | 57.4 |
| NHL SOG more | 18 | 11 | 55.6 | 59.3 |

Rules (Dabble slips are always exactly 16 legs; Blaine places them):

| Code | Rule |
|---|---|
| D1 | Exactly 16 legs. If fewer than 16 pass D2–D6, fill with the next-highest `p_use` legs that still pass D4–D6, and mark the slip `short_supply` rather than loosening D2 |
| D2 | Leg probability is the sharp-book devigged price (power devig, CLA-188), capped by the model: `p_use = min(model, sharp)`. Floor 0.62 per leg (judgment) |
| D3 | NHL "less" on shots on goal and NBA threes "less" need p_use ≥ 0.70. They under-hit the model by 9–15 points, the worst classes in the table (also CLA-336: Dabble SOG legs hit 60%) |
| D4 | At most 2 legs per player and at most 3 per event; no same-player over and under |
| D5 | At least 9 distinct events on the slip |
| D6 | On NHL slates, finalize only after the goalie and injury reports (about 2:30 PM PT); veto any NHL leg whose team's starting goalie is unconfirmed |
| D7 | No NCAAB, soccer, tennis or UFC legs |

D3's 0.70 floor is a judgment, set from in-sample gaps on 264 legs. It is a shadow rule until the Dec 12+ Dabble grades are re-extracted.

## 9. Worked example: a Dec 26 100x Protected ticket, rule by rule

The candidate set is GB-145's Dec 26 5:00 PM PT examples plus the base legs of its RFQ test. Prices are the snapshot asks. Mids are assumed as in 7.4.

| # | Candidate | Ask | Rule outcome |
|---|---|---|---|
| 1 | DETCHI Norman Powell 10+ pts `*PROT` YES | 94¢ | Veto R1 (< 96¢). Powell later moved to 99¢ during the session; re-check at build time. At 96¢+ it passes P1 and P3 |
| 2 | MEMLAC Cedric Coward 10+ pts `*PROT` YES | not listed in GB-145 | Include only if the build-time ask is ≥ 96¢ (P1) |
| 3 | PHXDAL Cooper Flagg 4+ reb `*PROT` YES | not listed in GB-145 | Include only if the build-time ask is ≥ 96¢ (P1) |
| 4 | WASMIN T.J. Hockenson 2+ rec `*PROT` YES | 95¢ | Veto R1. RECPROT is a reception-count floor, so P4's yardage gate does not apply |
| 5 | DETCHI Nic Claxton 2+ reb `*PROT` YES | 98–99¢ | P1 pass. Counts as a DETCHI leg for I6/I7. Check the best maker still quotes (GB-145: 3bfc7aa4 absent both times): if not, drop (M1) |
| 6 | NHL PIT@CAR NO Over 9.5 | 94¢ | B1 pass after goalie check; M1 f 0.988 |
| 7 | NHL CBJ@WSH NO Over 9.5 | 92¢ | B1 pass; f 0.982 |
| 8 | NHL VGK@SJ NO Over 9.5 | 92¢ | B1 pass; f about 0.98 |
| 9 | NHL TB@FLA NO Over 9.5 | 97–99¢ | B1 pass, low value (+1–3%) |
| 10 | NHL NYI@BOS NO Over 9.5 | 85¢ | Veto under B1 (85–90¢ band only as the single neutral line leg; at 85¢ it is on the R2 edge) |
| 11 | NHL UTA@LA YES Over 2.5 | 98¢ | B4 pass, but I2 blocks it if the UTA@LA NO Over 9.5 (92¢) is also on: two total legs in one game. Keep the one with higher p_use: YES Over 2.5 |
| 12 | NCAAF MINN NO wins by 17.5+ | 94¢ | B2 pass; f 0.999 |
| 13 | NBA NOP@BKN NO Over 241.5 | 98¢ | B1 pass (other game) |
| 14 | NBA TOR@ORL NO Over 235.5 | 98–99¢ | B1 pass |
| 15 | NBA NOP NO wins by 11.5+ | 100¢ | Veto: zero payout, and maker 3bfc7aa4 stopped quoting (GB-145 finding 3) |
| 16 | DETCHI NO CHI wins by 24.5+ | 98¢ | Same game as Claxton. I2 allows one line leg per DETCHI. M1: credit 0.95–0.97 gives f about 0.95, so it fails |
| 17 | DETCHI Tre Jones NO 20+ pts | 96¢ | Veto S2 (player NO ceiling) |
| 18 | DETCHI Ausar Thompson 4+ reb `*PROT`, Jenkins 1+ 3PM `*PROT` | 85–93¢ | Veto R1 and M1 |
| 19 | WAS@MIN NO WAS wins by 14.5+ / NO Over 64.5 / YES MIN over 7.5 | 97¢ / 96¢ / 98¢ | B2, B1 and B3 each pass. I2 allows one total plus one spread, so take NO WAS by 14.5+ and NO Over 64.5. The MIN team total would be a third line leg in the game and is blocked by I2. Use it instead of the total only if its p_use is higher |
| 20 | WAS@MIN NO Jefferson 3+ TD, NO Mason 100+ rush yds | 98¢ | Veto S2 |

Result: on the 5:00 PM board only 11 listed legs survive (rows 5–9 and 11–14 plus the two WAS@MIN lines; rows 2–3 if they reach 96¢). Their posted product is 1.56x, nowhere near 100x. Read literally, the rules say: **on Dec 26 at 5:00 PM there was no clean 100x Protected ticket.** To build one, you need either 96¢+ Protected floors at build time on 25–30 more players across the NBA slate, or an earlier and fuller board. The builder should report "supply short: N of target legs" instead of filling with vetoed legs. On the placed Dec 26 tickets, legs dropped by R1 or R2 hit 81.4% against 88.2¢ (section 6).

Dabble example (structure only; no Dec 26 Dabble board on disk): a 16-leg NHL+NBA slip with 6 NHL legs across 4 games (each starting goalie confirmed) and 10 NBA legs across 6 games satisfies D4–D5. Each NHL SOG-less leg needs p_use ≥ 0.70 (D3); a 0.66 SOG-less leg is replaced by the next NBA rebounds-less leg at ≥ 0.62.

## 10. Prototype (unexecuted Python, written against the jq passes)

```python
# cla359_series_rules.py  (prototype; not executed: python3 is refused in this runner)
import math
from collections import Counter, defaultdict

PROT_MIN_ASK = 0.96          # R1 / P1
LINE_NO_TAIL_ASK = 0.90      # B1 / B2
LINE_MIN_ASK = 0.85          # R2
NHL_SPREAD_NO_MIN = 0.90     # B2
TT_YES_MIN = 0.85            # B3
LOW_TOTAL_YES_MIN = 0.96     # B4
ML_YES_MIN = 0.90            # B5
M1_MIN_F = 0.97
PER_GAME_CAP = {100: 4, 250: 5, 500: 6, 1000: 6}
LEG_FLOOR = {100: 0.85, 250: 0.87, 500: 0.88, 1000: 0.90}
BOOSTER_CAP = {100: 6, 250: 8, 500: 10, 1000: 12}
LINE_FAMILY = {  # ladder families for I3
    "TOTAL": "TOT", "TOTALPRECISE": "TOT", "SPREAD": "SPR", "WINMARGIN": "SPR",
    "TEAMTOTAL": "TT", "GAME": "ML",
}

def family(series):
    if series.endswith("PROT"):
        return "prot"
    if series.startswith("KXNCAAMB"):
        return "ncaab"
    for suf in ("TEAMTOTAL", "TOTALPRECISE", "TOTAL", "SPREAD", "WINMARGIN", "GAME"):
        if series.endswith(suf):
            if any(p in series for p in ("1H", "1Q", "1P")):
                return "period"
            return "line"
    return "prop"

def line_kind(series):
    for suf in ("TEAMTOTAL", "TOTALPRECISE", "TOTAL", "SPREAD", "WINMARGIN", "GAME"):
        if series.endswith(suf):
            return LINE_FAMILY[suf]
    return None

def p_use(leg):
    mid = (leg["bid"] + leg["ask"]) / 2.0
    return min(leg["model_p"], mid) if leg.get("model_p") is not None else mid

def leg_rules(leg):
    """Return (eligible, reasons). Leg fields: series, side, ask, bid, sport, start_ok, lead_min,
    is_safest_rung, player_status, goalie_confirmed (NHL), cushion_sd (NBA points), tgt_share4 (NFL rec yds)."""
    r = []
    fam, side, ask, bid = family(leg["series"]), leg["side"], leg["ask"], leg["bid"]
    if leg["sport"] not in ("nba", "nfl", "nhl", "ncaaf", "mlb"):
        r.append("X2_out_of_scope")
    if fam == "ncaab":
        r.append("X1_ncaab")
    if bid is None or bid < 0.30:
        r.append("Q0_empty_book")
    width = None if bid is None else ask - bid
    if width is not None and width > (0.05 if ask >= 0.96 else 0.04) + 1e-9:
        r.append("Q0_wide")
    if not leg.get("start_ok", False) or leg.get("lead_min", 0) < 5:
        r.append("Q0_start")
    if fam == "prop":
        r.append("S1_std_yes_needs_prot" if side == "yes" else "S2_player_no_ceiling")
    if fam == "prot":
        if side != "yes":
            r.append("P_prot_no_side")
        if ask < PROT_MIN_ASK - 1e-9:
            r.append("R1_prot_under_96")
        if leg.get("is_safest_rung") is False:
            r.append("P2_not_safest_rung")
        if leg.get("player_status", "active") != "active":
            r.append("P1_status")
        if "PTSPROT" in leg["series"] and (leg.get("cushion_sd") or 0) < 1.0:
            r.append("P3_points_cushion")
        if "RECYDSPROT" in leg["series"] and (leg.get("tgt_share4") or 0) < 0.18:
            r.append("P4_target_share")
    if fam == "period":
        r.append("B6_shadow_only")
    if fam == "line":
        k = line_kind(leg["series"])
        if ask < LINE_MIN_ASK - 1e-9:
            r.append("R2_line_under_85")
        if side == "no" and k in ("TOT", "SPR"):
            floor = NHL_SPREAD_NO_MIN if (k == "SPR" and leg["sport"] == "nhl") else LINE_NO_TAIL_ASK
            if ask < floor - 1e-9:
                r.append("B1B2_no_not_tail")   # 85-90 band: may be released as the single neutral leg
        if side == "yes" and k == "TOT" and ask < LOW_TOTAL_YES_MIN - 1e-9:
            r.append("B4_low_total_yes")
        if side == "yes" and k == "TT" and ask < TT_YES_MIN - 1e-9:
            r.append("B3_tt_yes")
        if side == "yes" and k == "ML" and ask < ML_YES_MIN - 1e-9:
            r.append("B5_ml_yes")
        if leg["sport"] == "nhl" and not leg.get("goalie_confirmed", False):
            r.append("B1_nhl_goalie")
    return (len(r) == 0, r)

def ladder_key(leg):
    fam = family(leg["series"])
    if fam in ("line", "period"):
        return (leg["game"], fam, line_kind(leg["series"]), leg["side"], leg.get("team"))
    return (leg["game"], leg["player"], leg["series"])

def efficiency(leg, credit):
    p = p_use(leg)
    f = credit * p / leg["ask"]
    E = math.log(credit / leg["ask"]) / math.log(1.0 / p)
    return f, E

def build_ticket(cands, ladder, credit_of, wave_counts, n_tickets_in_wave):
    """Greedy: highest p_use first, every I/W/M rule checked on the partial ticket.
    credit_of(leg, ticket) -> RFQ credit estimate (0.99 independent, 0.94 same game unless measured).
    wave_counts: Counter over ('leg', ticker), ('player', id), ('game', code) across the wave so far."""
    t, games, players, ladders, boosters, line_by_game = [], Counter(), set(), set(), 0, defaultdict(list)
    for leg in sorted(cands, key=lambda x: (-p_use(x), x["ticker"])):
        ok, _ = leg_rules(leg)
        if not ok or p_use(leg) < LEG_FLOOR[ladder]:
            continue
        fam, g = family(leg["series"]), leg["game"]
        pl = leg.get("player")
        if pl and pl in players:                                    # I1
            continue
        lk = ladder_key(leg)
        if lk in ladders:                                           # I3
            continue
        if fam == "line":
            kinds = {line_kind(x["series"]) for x in line_by_game[g]}
            k = line_kind(leg["series"])
            if kinds and not (kinds | {k}) <= {"TOT", "SPR"} or k in kinds:   # I2 (+ I4 via kind set)
                continue
            if boosters >= BOOSTER_CAP[ladder]:
                continue
        if games[g] >= PER_GAME_CAP[ladder]:                         # I6
            continue
        if fam == "prot" and sum(1 for x in t if x["game"] == g and family(x["series"]) == "prot") >= 3:
            continue                                                # I7
        cap = math.floor(0.4 * n_tickets_in_wave)
        if wave_counts[("leg", leg["ticker"])] >= max(cap, 1):       # W1
            continue
        if pl and wave_counts[("player", pl)] >= max(math.floor(0.5 * n_tickets_in_wave), 1):
            continue                                                # W2 (W4: loop moves on to another player)
        if wave_counts[("game", g)] >= max(math.floor(0.6 * n_tickets_in_wave), 1) and games[g] == 0:
            continue                                                # W3
        if fam == "line":
            f, _ = efficiency(leg, credit_of(leg, t))
            if f < M1_MIN_F:                                         # M1
                continue
            boosters += 1
            line_by_game[g].append(leg)
        t.append(leg); games[g] += 1; ladders.add(lk)
        if pl:
            players.add(pl)
    return t
```

Port notes: the I2 test blocks any second line leg in a game unless the pair is one total plus one spread, so it also enforces I4 (a team total never pairs with its spread or moneyline). The `jq` passes in `CLA-359_scripts/README.md` are the executed reference for the evidence, not for this builder. The builder needs a parity test against a fixture pool before it is trusted. W3 as written counts a game once per ticket; that is the intended meaning.

## 11. Shadow-output schema

One JSON line per candidate leg per build, written to `research/claude_architect/reports/CLA-359_scripts/shadow_<date>.jsonl` (or the builder's shadow folder once approved):

| Field | Type | Meaning |
|---|---|---|
| `build_ts` | ISO time | As-of time of the build |
| `ticker`, `side`, `series`, `sport`, `game`, `player`, `team` | str | Identity |
| `family` | str | `prot`, `prop`, `line`, `period`, `ncaab` |
| `line_kind` | str/null | `TOT`, `SPR`, `TT`, `ML` |
| `ladder_key` | str | I3 key, joined with `|` |
| `ask`, `bid`, `mid`, `width_c` | num | Own quote at build time |
| `model_p`, `p_use` | num | `p_use = min(model_p, mid)` |
| `start_src`, `lead_min` | str, int | As CLA-303 v2 |
| `rules_failed` | [str] | Codes from 7.2 (e.g. `R1_prot_under_96`) |
| `eligible` | bool | `rules_failed` empty |
| `neutral_line_release` | bool | NO line leg at 85–90¢ released as the single neutral leg |
| `credit_est`, `f`, `E` | num | 7.4 |
| `ticket_ids` | [str] | Shadow tickets that took the leg |
| `cap_state` | obj | `{leg_share, player_share, game_share}` across the wave at selection time |
| `switched_from` | str/null | Player whose capped safest rung caused the switch (W4) |
| `outcome` | 0/1/null | Filled after settlement, never before the holdout release |

Per shadow ticket: `ticket_id`, `ladder`, `legs`, `posted_product`, `mean_p_use`, `exp_misses = Σ(1 − p_use)`, `p_le1_miss` (Poisson-binomial), `max_same_game`, `n_boosters`, `supply_short` (bool), `rules_version: "cla359_v1"`.

## 12. Pre-bet and post-mortem audit

Pre-bet (fail closed, run on the exact legs sent to the RFQ):

1. Every YES player prop is a `*PROT` contract; Protected Picks is on; no NCAAB, soccer, tennis or UFC leg.
2. Recompute R1, R2, B1–B5 on a fresh quote taken within 2 minutes of the RFQ. A leg that drifted below its floor is dropped, never kept "because it passed earlier".
3. I1–I7 on the final leg list; W1–W3 against every ticket already placed under the label (read `data/real_bets/<date>_<label>.json` and the Kalshi orders first, so a retry does not double count).
4. After the RFQ: read all quotes and take the best. If the best quote is below the posted product × 0.95, list which same-game legs to drop and re-quote once.
5. Write the immutable pre-bet snapshot (the existing audit path). Never `--skip-audit`.

Post-mortem (after settlement, per label):

1. Per leg: `outcome − p_use`, grouped by rule family (P, B, neutral release) and by ladder.
2. Per ticket: `n_miss` against `exp_misses`, and whether the misses came from one game (game-script) or several (calibration).
3. Joint misses inside each I2/I3 group, and same-player misses, against the independence expectation (5.1 method).
4. Every leg that failed a rule but was placed anyway (owner override or a mid-build drift) gets its own row, so overrides are scored too.
5. Append the day to the multiple-testing ledger with `rules_version`.

## 13. Promotion criteria

A rule moves from shadow to the builder only after Blaine has seen it and said yes. The research bar before asking:

| Rule | Promote when |
|---|---|
| R1 (Protected < 96¢) | Forward legs from Dec 27 onward, game-clustered: dropped-arm gap ≤ −3 points with t ≤ −3.0 on its own, and kept-arm Protected legs (≥ 96¢) within ±2 points of their mid. Dec 23–26 gave t −2.8, so about two more ordinary slates should settle it |
| R2 / B1 / B2 (line price floors) | 300+ forward non-NCAAB line legs in the dropped band with t ≤ −3.0, and the 90¢+ NO band not below its ask by more than 1 point |
| I1, I3 (same player, same ladder) | Already beyond noise as dependence (5.1, 5.2). Promote as a lint once approved; validate by showing forward joint misses stay above 3× the independence expectation |
| I2, I4–I7, W1–W3 (caps) | Judgment caps. Promote with the builder after approval; review after 20 labels using the post-mortem miss-clustering pass |
| M1 (f ≥ 0.97) | After 30+ RFQ re-quotes in which the same-game credit is re-measured (GB-145 is one evening). If measured credit for same-game legs stays at or below 0.96, M1 stands |
| D3 (Dabble class floors) | Dec 12+ graded Dabble legs re-extracted. The SOG-less and threes-less classes must under-hit the model by ≥ 5 points with t ≤ −3.0 |

Every tested variant in this report counts in the ledger: the series-shrinkage adjustment (null), the series veto (null), R1, R2, the NO-tail band split, and the three line-YES leads (shadow).

## 14. Limits

- Placed-leg evidence comes from builder-selected legs. A rule that looks good here may only be fixing the builder's own selection error. That is useful, but it is not the same as a property of the series.
- Protected evidence covers seven dates (Dec 20–26), with clusters of 33–43 games per band.
- No bid on placed line legs: line mids in 7.4 and section 9 are assumptions (ask − 1¢).
- RFQ credit comes from one evening, one base ticket and one or two observations per leg type (GB-145 caveat 6).
- Dabble data ends Dec 11 and lacks the books' own leg prices for most rows (`q` ≈ model).
- No MLB slate in range. MLB rules inherit B1 and CLA-352 until 2027 data exist.
- The prototype is unexecuted.

## 15. Files

- `research/claude_architect/reports/CLA-359_scripts/placed_legs_d26.jsonl`: graded placed legs up to Dec 26 (10,217 rows).
- `research/claude_architect/reports/CLA-359_scripts/README.md`: every program used, in order.
- This report.

### Appendix A: leg-table build program (as run)

```
grep '"row_type": *"leg_grades"' data/real_kalshi_combos.jsonl | jq -c -s 'def med: sort as $s | ($s|length) as $n | if $n==0 then null elif ($n%2)==1 then $s[($n-1)/2] else (($s[$n/2-1]+$s[$n/2])/2) end; def mon: {"JAN":"01","FEB":"02","MAR":"03","APR":"04","MAY":"05","JUN":"06","JUL":"07","AUG":"08","SEP":"09","OCT":"10","NOV":"11","DEC":"12"}; def num: (try tonumber catch null) | select(. != null) | select(. > 0 and . < 1); (reduce .[] as $r ({}; .[($r.ticker // $r.ref_id)|tostring] = $r)) | [ .[] | .graded_at as $g | (.ticker // .ref_id | tostring) as $tid | (.legs // [])[] | select(.outcome=="hit" or .outcome=="miss") | select(((.side // "")|ascii_downcase)=="yes" or ((.side // "")|ascii_downcase)=="no") | . + {g: $g, tid: $tid} ] | map(. as $l | ($l.market_ticker | capture("-(?<y>[0-9]{2})(?<m>[A-Z]{3})(?<d>[0-9]{2})")) as $c | $l + {date: ("20"+$c.y+"-"+mon[$c.m]+"-"+$c.d)}) | map(select(.date < "2026-12-27")) | group_by([.market_ticker, ((.side // "")|ascii_downcase)]) | .[] | (.[0]) as $f | {t: $f.market_ticker, side: ($f.side|ascii_downcase), sport: (($f.sport_from_series // $f.sport // "unknown")|ascii_downcase), series: ($f.series // ($f.market_ticker|split("-")[0])), date: $f.date, gm: ($f.market_ticker|split("-")[1]), ask: ([.[]|.side_ask|select(. != null)|num]|med), pcal: ([.[]|(.p_cal // .cal_use)|select(. != null)|num]|med), y: (if $f.outcome=="hit" then 1 else 0 end), n_inst: length, ntk: ([.[]|.tid]|unique|length), g: ([.[]|.g|select(. != null)]|min)}' > research/claude_architect/reports/CLA-359_scripts/placed_legs_d26.jsonl
```

### Appendix B: forward-week floor test (as run)

```
jq -s -c 'def fam: if (.series|test("PROT")) then "prot" elif (.series|test("TOTAL|SPREAD|GAME|WINMARGIN")) then "line" else "prop" end; def st: if length == 0 then null else {n: length, g: ([.[].gm]|unique|length), hit: ((map(.y)|add)/length*1000|round/10), ask: ((map(.ask)|add)/length*1000|round/10), gap: (((map(.y)|add)-(map(.ask)|add))/length*1000|round/10), se: ((group_by(.gm)|map([.[]|.y-.ask]|add)) as $r | ($r|map(.*.)|add|sqrt)/length*1000|round/10), brier: ((map((.y-.ask)*(.y-.ask))|add)/length*10000|round/10000)} end; map(select(.ask != null and .ask >= 0.80 and .ask <= 0.99 and .date > "2026-12-19" and .sport != "cbb") | . + {f: fam} | . + {drop: (if .f == "prot" and .ask < 0.96 then "R1_prot_under96" elif .f == "line" and .ask < 0.85 then "R2_line_under85" else "keep" end)}) | {all: st, by: (group_by(.drop) | map({k: .[0].drop, s: st}))}' research/claude_architect/reports/CLA-359_scripts/placed_legs_d26.jsonl
```
