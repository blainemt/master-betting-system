# CLA-078 — Cross-Sport Global Booster Integration into the Protected Parlay Builder

- **Author:** Claude Architect (Worker 8). **Date:** 2026-12-26 PT. **Type:** research and specification only.
- **Nothing was changed outside `research/claude_architect/reports/`.** No database, WAL or SHM file was opened, port :8787 was not touched, no production file was edited, no RFQ was created or accepted, no bet was placed, nothing was committed or pushed.
- **Code references** are to commit `e5fe9f6c9` (BP-88), with no uncommitted changes in the three files at the time of reading: `research/live_snipe/tail_total_boosters.py` (1,281 lines), `research/live_snipe/preplacement_gate.py` (4,021 lines), `scripts/place_combo.py` (2,464 lines).

## Executive summary

1. **Independent boosters are paid in full; same-game boosters are not.** Re-scoring the 31 single-leg RFQ additions in GB-145: independent legs priced under 98c got a median 100.3% of their standalone multiplier and never lowered the payout (0 of 10). Same-game legs got a median 93.8% and lowered the payout 4 times in 8.
2. **Legs priced 98c or higher add nothing measurable.** Nine independent additions at 98–100c had a mean payout change of −0.1% and lowered the quote 4 times in 9. The base ticket's own quote moved by 1.8–2.1% (one standard deviation) between identical requests, which is larger than the 1–2% such a leg can add. The spec excludes boosters at an ask of 0.97 or more.
3. **The class the strategy leans on is the weakest measured one.** Placed NBA `*PROT` YES legs at 90–94c hit 84.6% (159 of 188, five slates) against a mean ask of 92.1c. Standard-series YES legs in the same band hit 91.5% (463 of 506). `*PROT` YES at 95–99c hit 98.4% (61 of 62).
4. **Team-level tails and 90–94c NO ceilings hit at about their price.** Placed team tail NO legs at 90–94c: 93.2% (69 of 74). NBA prop NO at 90–94c: 91.6% on 1,923 tracked legs. NHL prop NO at 90–94c: 91.2% on 510. Placed NFL prop NO at 90–99c: 92.5–96.3% on 189 legs.
5. **NO ceilings priced 95–99c are a trap on the tracked board.** NBA prop NO at 95–99c hit 93.3% (1,175 of 1,260) against 96.6c. NHL prop NO at 95–99c hit 87.5% (98 of 112) against 96.1c.
6. **Tail base rates, measured here.** NHL 2026-27 (482 games): NO Over 9.5 wins 91.9%, NO Over 10.5 wins 93.6%, NO Over 11.5 wins 98.1%. NBA 2026-27 (344 games with a stored closing total): the final total beat the close by 25 or more in 6.7% of games, by 30 or more in 4.1%, by 35 or more in 2.6%. NCAAF (311 games): the total beat the close by 24 or more in 5.1%.
7. **Boosters lift a ticket by about 2x, not 250x.** One booster per independent game at 92c gives 1.65x with 6 games, 1.95x with 8 and 2.72x with 12. They replace star-floor legs; they do not replace the core.
8. **What that replacement is worth at $5.** Swapping 8 `*PROT` star floors for 8 independent boosters leaves the leg count at 51 / 55 / 62 for 250x / 500x / 1000x. At December's measured rates the hit chance improves 2.15x (1 in 11,581 to 1 in 5,390 at 250x). If star floors hit like their standard twins the gain is 1.15x.
9. **Two gaps in the current code.** (a) The slate-wide NO rule matches the exact rung, so NO Over 9.5 on one ticket and NO Over 10.5 on another in the same game both pass. (b) BP-85 needs every pregame game on a ticket inside T-90, so a cross-sport ticket only passes if its games tip within about 70 minutes of each other.
10. **Promotion is by settled-leg accuracy per class.** A 90%+ booster class is promoted at 282 or more hits in 300 settled shadow legs over at least 12 slates. A class whose true rate is 90% passes that rule 1.0% of the time; a true 95% class passes 82.5% of the time.

---

## 0. Scope, labels and limits

**What this report specifies.** How the protected parlay builder adds vetted boosters from every eligible sport: class registry, vetting gates, independence, re-quote confirmation, news timing, exposure caps, the 250x / 500x / 1000x ladders at $5, text-only wiring diffs, a shadow-output schema and promotion criteria.

**Standing rules carried through unchanged.**

| Rule | Where it is enforced in this spec |
|---|---|
| Protected Picks on for every Kalshi parlay; `*PROT` mandatory on every YES player prop | §2.2, §5.4 step 1, check V1 |
| Unprotected legs allowed only as vetted team-level tails and structural NO ceilings, independent of games on the ticket, confirmed by a re-quote | §5.2–§5.5 |
| No NCAAB / CBB in Kalshi parlay recommendations | §2.1, check V2 |
| No repeated NO legs across tickets | §5.6 |
| If a safer ceiling rung is capped, switch players; never tighten the rung | §5.6 rule E4 |
| True leg hit probability ranks ahead of quote EV | §5.1, §5.4 |
| Stakes in dollars; $5 per ticket | §4 |
| Dabble slips stay at exactly 16 legs | Not touched. Nothing here builds or resizes a Dabble slip |

**Labels.** **[V]** read from the cited file in this session. **[C]** computed in this session. **[X]** quoted from another report, not re-derived. **[H]** design choice or hypothesis to be tested in shadow. **[P]** prior, not checked against data.

**Session limits.**

- `python3` and `duckdb` were refused by the runner. Every number comes from inline `jq` over JSON and JSONL files. The Odds API parquet could not be read, so NHL and NFL tails are not conditioned on a closing line.
- The RFQ evidence is one base ticket on one evening (GB-145). I re-scored its saved results; I did not create any RFQ.
- "Placed" panels are legs the bot or the owner chose, so they carry selection. The "tracked" panel is the forward tracker's candidate board for NBA and NHL props only; it has no team-level markets.
- Sibling briefs CLA-072 to CLA-077 had not written reports when this one was drafted, so nothing here depends on them.

---

## 1. What the builder does today [V]

| Piece | Location | Behaviour |
|---|---|---|
| Default strategy | `preplacement_gate.py:3549`, `:3984-4009` | `protected_yes_star_floor`: `*PROT` YES star floors first, other YES next, NO ceilings last, each by calibrated probability |
| Protected default | `place_combo.py:1100-1105`, `:1146-1180` | YES legs move to a supplied `*PROT` market; a YES leg with no known `*PROT` market is **kept as standard** with a note (`:1723-1726`) |
| Mandatory `*PROT` (optional flag) | `tail_total_boosters.py:1137-1179`; gate `:2435-2440` | Fails closed when a YES player prop has no `*PROT` market. Off unless `mandatory_prot_yes_player_props` is passed |
| Tail-total boosters (BP-88) | `tail_total_boosters.py:32`, `:938-1045` | Three series only: `KXNHLTOTAL`, `KXNBATOTAL`, `KXNFLTOTAL`. NHL needs rung Over 9.5 or higher, ask ≥ 0.85, model ≥ 0.80, both goalies confirmed, consensus total ≤ 6.0, expected-goals and referee vetoes. NBA needs line ≥ 255.5 and line − consensus ≥ 25; NFL needs ≥ 58.5 and ≥ 12 |
| Independence | `tail_total_boosters.py:1065-1084`, `:1100-1112` | A booster is dropped if its game holds a core leg; one booster per game |
| NO reuse (BP-87) | `preplacement_gate.py:3551`, `:3767-3816`; `tail_total_boosters.py:1067-1089` | A NO leg may sit on one ticket per slate. Identity is the `*PROT`-stripped ticker or player, series, **line** and side |
| Late news (BP-85) | `preplacement_gate.py:3182-3184`, `:3416-3440` | Every pregame NBA, NFL and NHL game on the ticket must be inside T-90 with a late report at most 120 minutes old; both NHL goalies confirmed; live legs exempt |
| Extreme-tail NO (BP-87) | `preplacement_gate.py:3553-3563` | `KXNBAREB` NO needs rung ≥ 16 and `KXNBAPTS` NO needs rung ≥ 35, each with ask and model ≥ 0.92 |
| Base-plus-variants RFQ | `BLAINE_STANDING_ORDERS.md:78` (owner rule of Nov 28) | Before any combo, quote the base and 3–5 variants that add very safe legs, one per game, and place the best quoted payout |

Four gaps follow from this table:

- **G1.** Boosters exist for three series in three sports. Spreads, team totals, NCAAF, soccer and all structural NO ceilings have no vetting path.
- **G2.** NO reuse is rung-level. A neighbouring rung in the same game on a second ticket passes, although one 10-goal game busts both.
- **G3.** Nothing checks the quote after a booster is added. The Nov 28 owner rule asks for exactly that comparison.
- **G4.** With the mandatory flag off, a YES player prop without a `*PROT` twin is placed as standard. For a protected build that must be a hard stop.

---

## 2. Eligible universe by sport

### 2.1 What can be a leg [V, `all_sport_booster_universe.md` §1–§2]

| Sport | `*PROT` YES series | Booster-eligible series | Notes |
|---|---|---|---|
| NBA | Points, rebounds, assists, threes, PRA, steals, blocks, stocks, double and triple doubles | Totals, precise totals, team totals, spreads, half and quarter lines (both sides except moneyline-type events); prop NO on standard series | 634 sides at 90c+ on Dec 26 |
| NFL | Pass yards, pass TDs, interceptions, receptions, receiving yards, rush yards, rush-plus-receiving yards, TDs | Totals, team totals, spreads, win margin; yardage and reception NO | One game on Dec 26; 1,222 sides at 90c+ on the Sunday slate |
| NHL | **None** | Totals, team totals, spreads, period lines (both sides); goals, points, assists NO | 267 sides at 90c+ |
| NCAAF | None | Spreads, totals, team totals, half and quarter lines | Bowls only |
| Soccer (EPL, La Liga, Serie A, Ligue 1, Championship and others) | None | Totals, spreads, team totals, first-half lines | No Dec 26 matches; 156 sides at 90c+ over Dec 27–Jan 2 |
| Darts, cricket, international basketball | None | YES-only moneylines | No model exists |
| Tennis (ITF men only) | None | 2 events | Not usable |
| NCAAB / WCBB | — | Listed in the collection | **Excluded by rule** |
| UFC, golf, esports, boxing, MLS, UCL/UEL, ATP/WTA | — | Not in the combo collections | Not eligible |
| MLB | — | Out of season | Revisit in 2027 |

### 2.2 Consequences of mandatory `*PROT` [C]

- **NHL and NCAAF contribute no YES player props.** They have no `*PROT` series, so a YES player prop from either sport fails the rule. Both enter as team-level legs and NO ceilings only.
- **Team-level YES legs are allowed unprotected.** `KXNHLTOTAL` YES Over 2.5 or `KXNFLTEAMTOTAL` YES over 7.5 are not player props.
- **NO ceilings go on the standard series, not the `*PROT` series.** On a standard series an in-game exit leaves the player short of the line and the NO wins. On a `*PROT` series a first-half exit settles at the pregame fair price (CLA-037 §2.1 [X]), which trims the payout instead of winning the leg.
- **A did-not-play is not a NO win.** It settles at a fair price on both series (CLA-037 §2.1 [X]). A NO ceiling on a player ruled out before the tip is removed, not kept.
- **Every ticket keeps at least one `*PROT` YES core leg.** This module does not build booster-only tickets, so `protected_picks` is true on every ticket it emits.

---

## 3. Evidence

### 3.1 RFQ credit, re-scored from GB-145 [C from V]

Source: `research/discovery/gb145_rfq_experiments/rfq_analysis.json`. Base ticket: four `*PROT` YES legs from four games. "Credit" is the marginal payout ratio divided by 1/ask of the added leg. The base is interpolated in time.

| Added leg | Ask | n | Median credit | Range | Payout went down | Mean payout change |
|---|---|---|---|---|---|---|
| Independent (other sport or other NBA game) | < 0.98 | 10 | 100.3% | 96.7–105.7% | 0 of 10 | +9.8% |
| Independent | ≥ 0.98 | 9 | 99.0% | 94.5–100.9% | 4 of 9 | −0.1% |
| Same game as a core leg | < 0.98 | 8 | 93.8% | 74.7–95.8% | 4 of 8 | −0.8% |
| Same game as a core leg | ≥ 0.98 | 4 | 95.7% | 88.5–100.7% | 3 of 4 | −3.4% |

By source of the added leg: cross-sport mean 100.1% (n = 14), other NBA game 97.6% (n = 5), same game 92.8% (n = 12). Stacks quoted together: three NHL NO Over 9.5 legs 100.7% and 99.6%; one NHL plus one EPL leg 98.1%.

**Noise.** The base was quoted six times in 13 minutes: 0.765, 0.741, 0.749, 0.765, 0.762, 0.780 (1.282x to 1.350x). The standard deviation of the log price is 1.8%, and the root-mean-square change between consecutive base quotes is 2.1%. One re-quote therefore cannot resolve a lift smaller than about 2%.

**Best maker.** Maker `3bfc7aa4` held the best base quote all six times. It was absent on 0 of 14 cross-sport additions, 1 of 5 other-NBA-game additions (the 100c leg) and 4 of 12 same-game additions. In the five cases where it was absent the credit averaged 90.1% and the payout fell three times. In one case (three NHL legs, round 1) it was absent and maker `91e827a3` still paid 100.7%.

Readings:

- Independence is the main driver. The maker check catches the worst cases and is not sufficient by itself: eight same-game additions kept the best maker and still got 93–97%.
- An absent best maker is not always a loss. The confirmation test in §5.5 therefore accepts either the same maker or a price at least as good as the product of the asks implies.
- Legs at 98c and above are inside the noise and lose payout nearly half the time.

### 3.2 Settled-leg accuracy by class [C]

**Placed panel.** `CLA-057_scripts/dataset_a_dedup.jsonl`: 7,676 unique priced and settled Kalshi contracts from placed tickets, 2026-10-21 to 2026-12-25. NCAAB rows excluded. SE is clustered by date. κ = ln(hit rate) ÷ ln(mean ask); below 1 means the legs beat their price.

| Class | Ask band | Hits / n | Hit rate | Mean ask | Dates | Clustered SE | κ |
|---|---|---|---|---|---|---|---|
| NBA `*PROT` YES | 80–89c | 204 / 250 | 81.6% | 85.0c | 6 | 1.2 | 1.26 |
| NBA `*PROT` YES | 90–94c | 159 / 188 | **84.6%** | 92.1c | 5 | 0.6 | 2.03 |
| NBA `*PROT` YES | 95–99c | 61 / 62 | 98.4% | 96.8c | 5 | 1.9 | 0.50 |
| NBA standard YES | 90–94c | 463 / 506 | 91.5% | 91.9c | 30 | 1.2 | 1.06 |
| NBA standard YES | 95–99c | 128 / 134 | 95.5% | 96.1c | 17 | 1.5 | 1.15 |
| NBA prop NO | 90–94c | 766 / 831 | 92.2% | 92.1c | 20 | 0.8 | 0.99 |
| NBA prop NO | 95–99c | 225 / 233 | 96.6% | 96.8c | 14 | 0.9 | 1.08 |
| NHL prop NO | 90–94c | 278 / 298 | 93.3% | 92.0c | 14 | 1.3 | 0.83 |
| NHL prop NO | 95–99c | 52 / 56 | 92.9% | 95.6c | 9 | 2.9 | 1.64 |
| NFL prop NO | 90–94c | 99 / 107 | 92.5% | 92.2c | 6 | 3.7 | 0.96 |
| NFL prop NO | 95–99c | 79 / 82 | 96.3% | 96.1c | 5 | 1.5 | 0.95 |
| Team tail NO (totals, spreads, margins; all sports) | 80–89c | 228 / 281 | 81.1% | 84.1c | 16 | 2.6 | 1.21 |
| Team tail NO | 90–94c | 69 / 74 | 93.2% | 91.9c | 12 | 2.7 | 0.82 |
| Team total YES | 80–89c | 157 / 177 | 88.7% | 84.7c | 19 | 3.5 | 0.72 |
| Team total YES | 90–94c | 85 / 93 | 91.4% | 92.2c | 12 | 3.2 | 1.10 |

Series detail at an ask of 90c or more, placed panel: `KXNBASPREAD` NO 18 of 18; `KXNBATOTAL` NO 14 of 14; `KXNHLTOTAL` NO 16 of 17; `KXNHLSPREAD` NO 12 of 13; `KXNBAREB` NO 213 of 223 (95.5%); `KXNHLPTS` NO 177 of 187 (94.7%); `KXNFLRECYDS` NO 92 of 98; `KXNFLRSHYDS` NO 27 of 28; `KXNFLREC` NO 17 of 17. Weak cells: `KXNFLTD` NO 24 of 27 (88.9% against 92.5c) and 37 of 45 at 85–89c; `KXNHLAST` NO 47 of 53 (88.7% against 93.1c).

**Tracked panel.** Last pre-tip quote per tracked leg (`CLA-054_scripts/ft_last_pretip.jsonl`) joined to `research/forward_tracker/results.jsonl`, Dec 3–25. NO side only.

| Series | Ask band | Hits / n | Hit rate | Mean ask | Dates | Clustered SE | κ |
|---|---|---|---|---|---|---|---|
| `KXNBAREB` NO | 90–94c | 411 / 446 | 92.2% | 92.0c | 18 | 1.2 | 0.98 |
| `KXNBA3PT` NO | 90–94c | 540 / 586 | 92.2% | 92.0c | 17 | 1.2 | 0.98 |
| `KXNBAAST` NO | 90–94c | 328 / 359 | 91.4% | 92.0c | 17 | 1.2 | 1.09 |
| `KXNBAPTS` NO | 90–94c | 483 / 532 | 90.8% | 92.0c | 19 | 1.0 | 1.16 |
| `KXNHLPTS` NO | 90–94c | 465 / 510 | 91.2% | 91.9c | 14 | 1.2 | 1.09 |
| `KXNBAAST` NO | 95–99c | 317 / 334 | 94.9% | 96.8c | 19 | 1.2 | 1.58 |
| `KXNBA3PT` NO | 95–99c | 312 / 334 | 93.4% | 96.6c | 17 | 1.4 | 1.96 |
| `KXNBAPTS` NO | 95–99c | 234 / 254 | 92.1% | 96.4c | 18 | 1.6 | 2.26 |
| `KXNBAREB` NO | 95–99c | 312 / 338 | 92.3% | 96.6c | 18 | 1.8 | 2.34 |
| `KXNHLPTS` NO | 95–99c | 98 / 112 | 87.5% | 96.1c | 13 | 3.9 | 3.36 |

All NBA prop NO on the tracked board: 91.6% at 90–94c (1,762 of 1,923) and 93.3% at 95–99c (1,175 of 1,260).

Readings:

- On the tracked board a 96c NO ceiling was no safer than a 92c one. Rebounds NO hit 92.2% at 90–94c and 92.3% at 95–99c. The extra 4c bought nothing.
- The placed 95–99c NO legs did better (96.6%) than the tracked ones (93.3%). The placed legs passed the bot's gates, so some vetting value exists; the tracked number is what an unvetted pick delivers.
- `*PROT` YES at 90–94c is 7.5 points under its price on five slates. CLA-037 reported the same shape from a different extract (88.4% at 90–99c, 79.4% for points [X]).
- Team tail NO at 80–89c is below its price (81.1% against 84.1c). There is no evidence yet for an 80–85% team-tail tier.

### 3.3 Tail base rates [C]

**NHL, 2026-27, 482 games to Dec 22** (`CLA-060_scripts/games.jsonl`). Mean total 6.37 goals.

| Total goals | ≤ 2 | 9 | 10 | 11 | 12+ |
|---|---|---|---|---|---|
| Games | 15 | 51 | 8 | 22 | 9 |

| Leg | Wins / n | Rate | Wilson 95% lower bound |
|---|---|---|---|
| NO Over 9.5 | 443 / 482 | 91.9% | 89.1% |
| NO Over 10.5 | 451 / 482 | 93.6% | 91.0% |
| NO Over 11.5 | 473 / 482 | 98.1% | 96.5% |
| YES Over 2.5 | 467 / 482 | 96.9% | 94.9% |

- **Parity matters.** A game tied after regulation always ends on an odd total, so 10 is rare (8 games) and 11 is common (22). Moving from the 9.5 rung to the 10.5 rung adds 1.7 points of safety; moving from 10.5 to 11.5 adds 4.6. The big step in safety is the 11.5 rung.
- **Only the 9.5 rung falls short of a 90% lower bound without vetting** (0.891). The 10.5 rung clears it (0.910) and the 11.5 rung clears 95% (0.965).
- **A team's prior scoring level does not sort the tail.** Splitting 345 games (both teams with 8 or more prior games) into thirds by the teams' average prior game total: 10-goal games were 11, 10 and 9 of 115 from the lowest third to the highest. A home-made scoring-environment veto has no support in this sample. The market consensus total and goalie confirmation in BP-88 were not testable here.
- **Margins.** A margin of 4 or more occurred in 79 games (16.4%), 5 or more in 26 (5.4%). For one named team that is about 8% and 3% on average.
- Dec 26 asks for NO Over 9.5 ranged from 85c to 99c [V]. Against a 91.9% base rate, a 97–99c ask needs a real reason.

**NBA, 2026-27, 344 games with a stored closing total** (ESPN summary `pickcenter[0].overUnder`, 50 dates; extract in `CLA-078_scripts/nba_2027_ou.jsonl`). Residual = final total − closing total: mean −0.19, SD 17.44.

| Residual at least | +15 | +20 | +25 | +30 | +35 | +40 |
|---|---|---|---|---|---|---|
| Games | 73 | 40 | 23 | 14 | 9 | 5 |
| Share | 21.2% | 11.6% | 6.7% | 4.1% | 2.6% | 1.5% |

- Low side: residual ≤ −25 in 25 games (7.3%), ≤ −30 in 13 (3.8%), ≤ −35 in 7 (2.0%).
- **The live BP-88 NBA gate, replayed.** 241 games had 255.5 − close ≥ 25. Ten of them reached 256: NO Over 255.5 would have won 231 of 241 = 95.9% (lower bound 92.5%). Those legs are typically priced 96–98c, so the gate admits legs at or slightly under their price.
- Absolute lines drift by season: 256 or more points occurred in 5.8% of 2026-27 games and 11.6% of 2025-26 games (143 of 1,237). Gates should use the margin over the close.
- Blowouts: a margin of 25 or more in 12.2% of 2026-27 games and 13.8% of 2025-26 games; 30 or more in 8.1% and 7.8%.
- Caveat: CLA-062 found ESPN's stored "close" off by 3 points in two bowls. The NBA field was not audited against a book feed.

**NCAAF, 311 games with a closing total and spread** (`CLA-062_scripts/gx.jsonl`). Total residual SD 14.65; against-the-spread residual 15.69 (root mean square).

| Tail | +14 | +21 | +24 | +28 | +35 |
|---|---|---|---|---|---|
| Total over the close by at least | 62 (19.9%) | 32 (10.3%) | 16 (5.1%) | 11 (3.5%) | 3 (1.0%) |
| One side beats the spread by at least | 56 and 56 (18.0%) | 26 and 33 (8.4%, 10.6%) | — | 15 and 17 (4.8%, 5.5%) | — |

College tails are fat. A NO on "wins by X or more" needs X at least 28 points beyond that team's closing margin to reach about 95%.

**Not measured.** NFL and soccer tails: no readable closing-line table for the NFL in this runner, and no soccer results on disk.

### 3.4 Class status after the evidence

| Class | Tier it can claim today | Why |
|---|---|---|
| `KXNHLTOTAL` NO Over 11.5 | 95%+ candidate | 98.1% base rate, lower bound 96.5% |
| `KXNHLTOTAL` NO Over 10.5 | 90%+ candidate | 93.6% base rate, lower bound 91.0% |
| `KXNHLTOTAL` NO Over 9.5 | 90%+ only if the vetted subset proves better than the base rate | 91.9% base rate, lower bound 89.1%; placed 16 of 17 at 90c+ |
| `KXNHLTOTAL` YES Over 2.5 | 90%+ candidate, close to 95% | 96.9% base rate, lower bound 94.9%; placed YES at 85–89c went 21 of 21 |
| `KXNBATOTAL` NO, line − close ≥ 35 | 95%+ candidate | 97.4% (335 of 344), lower bound 95.1% |
| `KXNBATOTAL` NO, line − close ≥ 30 | 90%+ candidate | 95.9% (330 of 344), lower bound 93.3% |
| `KXNBASPREAD` NO, `KXNHLSPREAD` NO at 90c+ | 90%+ candidate | 30 of 31 placed; small |
| NCAAF total NO, line − close ≥ 24; spread NO, 28+ beyond the close | 90%+ candidate | 94.9% (lower bound 91.8%) and about 95% |
| NBA, NHL, NFL prop NO at 90–94c | 90%+ candidate, not yet at the promotion bar | 91–93% on 2,433 tracked and 1,236 placed legs |
| Any NO ceiling at 95–99c without extra vetting | **Not a booster** | 93.3% and 87.5% tracked, against 96c |
| `KXNFLTD` NO, `KXNHLAST` NO | **Excluded** | Below price; the Nov 29 lesson already bans anytime-TD NO (`BLAINE_STANDING_ORDERS.md:208`) |
| Team tail NO at 80–89c | **Not certified** | 81.1% against 84.1c |
| Soccer, NFL team tails | Shadow only | No local evidence |
| Darts, cricket, international moneylines | Not eligible | No model probability; a leg without one does not go in a real ticket (`:208`) |

---

## 4. Ladder math at $5

### 4.1 What a booster is worth [C]

Pricing law from CLA-040 §2 [X, one day of fills]: `net multiple ≈ 1 ÷ (1.07 × (Π ask + 0.0006))`. The ask-product a ticket must assemble is 319x for 250x, 788x for 500x and 2,989x for 1000x. A $5 ticket returns $1,250, $2,500 or $5,000.

Independent boosters at 92c, one per independent game:

| Independent games used | 6 | 8 | 9 | 12 | 15 |
|---|---|---|---|---|---|
| Payout lift | 1.65x | 1.95x | 2.12x | 2.72x | 3.49x |

- One 92c booster supplies the payout of 1.15 star floors at 93c, or 0.42 of an anchor at 82c.
- Swapping star floors for boosters changes the hit chance by `p_booster ÷ p_floor^1.15` per swap: 1.115 if the floor truly hits 84.6% and the booster 92%; 1.019 if the floor hits 91.5%.
- Boosters cannot carry the ladder. Twelve of them cover 1.00 of the 5.76 log-units a 250x ticket needs.

### 4.2 Reference tickets [C]

Blocks: anchors at a mean ask of 82c, `*PROT` star floors at 93c (7 per core game, CLA-040 cap), boosters at 92c. "1 in N" is the chance that every leg hits, legs independent.

Scenarios: **At ask** — every leg hits at its price. **December** — anchors 80.6% (standard YES at 80–84c, both panels), star floors 84.6%, boosters 92%. **Standard-twin** — as December with star floors at 91.5%. **Vetted** — boosters truly 95%, everything else at its ask. **Certified** — anchors 84%, star floors 95%, boosters 95%.

| Target ($5 pays) | Build | Anchors / floors / boosters | Legs | At ask | December | Standard-twin | Vetted | Certified |
|---|---|---|---|---|---|---|---|---|
| 250x ($1,250) | No boosters | 16 / 35 / 0 | 51 | 1 in 319 | 1 in 11,581 | 1 in 745 | 1 in 319 | 1 in 102 |
| 250x | 8 boosters replace 8 floors | 16 / 27 / 8 | 51 | 1 in 319 | 1 in 5,390 | 1 in 649 | 1 in 246 | 1 in 95 |
| 500x ($2,500) | No boosters | 21 / 35 / 0 | 56 | 1 in 788 | 1 in 30,977 | 1 in 1,992 | 1 in 788 | 1 in 227 |
| 500x | 8 boosters replace 8 floors | 20 / 27 / 8 | 55 | 1 in 788 | 1 in 14,417 | 1 in 1,736 | 1 in 610 | 1 in 210 |
| 1000x ($5,000) | No boosters | 28 / 35 / 0 | 63 | 1 in 2,989 | 1 in 131,919 | 1 in 8,483 | 1 in 2,989 | 1 in 731 |
| 1000x | 8 boosters replace 8 floors | 27 / 27 / 8 | 62 | 1 in 2,989 | 1 in 61,397 | 1 in 7,392 | 1 in 2,312 | 1 in 678 |

Expected return on a $5 ticket with 8 boosters:

| Target | At ask | December | Standard-twin | Vetted | Certified |
|---|---|---|---|---|---|
| 250x | $3.92 | $0.23 | $1.93 | $5.08 | $13.16 |
| 500x | $3.17 | $0.17 | $1.44 | $4.10 | $11.90 |
| 1000x | $1.67 | $0.08 | $0.68 | $2.16 | $7.37 |

Readings:

- The booster swap is worth 2.15x in hit chance under December's rates and 1.15x under the standard-twin rates, at every rung of the ladder.
- The spread between columns is far larger than the spread between rows. Whether the core legs hit at 84.6% or 95% moves the 250x ticket from 1 in 5,390 to 1 in 95. Boosters help; leg accuracy decides.
- The 1000x rung stays the worst buy: 3.8 times the ask-product of the 500x for twice the payout (CLA-040 §2.2 [X]).

### 4.3 How many boosters a wave of three tickets can hold [C from H]

With the caps in §5.6 (a NO family on one ticket per slate, a booster game on at most two of the three tickets), `G` independent games supply at most `floor(2G ÷ 3)` boosters per ticket when each game offers two distinct vetted families, and `G ÷ 3` when it offers one. Twelve independent games give 8 or 4 boosters per ticket. The tables above use 8.

---

## 5. Builder specification

### 5.1 Tiers and the conservative probability [H]

`p_cons = min(p_table, p_market − b_band, p_model)`, using whichever terms exist; a team-level leg needs `p_table`, a prop leg needs `p_model`.

- `p_table`: Wilson 95% lower bound of the class's empirical rate at the leg's own margin (the §3.3 tables, rebuilt nightly), for team-level tails.
- `p_market − b_band`: side mid minus the measured band bias. Start at 0 for 90–94c NO, 3.3 points for 95–96c NBA NO, 7.5 points for `*PROT` YES at 90–94c (§3.2).
- `p_model`: calibrated model probability, capped at the mid plus 2 points (CLA-037 §6.3 [X]).

| Tier | `p_cons` | Ask band | Use |
|---|---|---|---|
| B95 | ≥ 0.95 | 0.90–0.96 | First to be stacked |
| B90 | ≥ 0.90 | 0.88–0.96 | Stacked after B95 |
| B80 | ≥ 0.85, and model at least 3 points above the ask | 0.80–0.89 | High-conviction 80–85%+ legs. At most 2 per ticket until the class is certified (§8) |
| Not a booster | ask ≥ 0.97, or `p_cons` under the tier floor | — | §3.1: no measurable lift; §3.2: no extra safety |

**Ranking is by `p_cons`, highest first.** There is no EV floor and no leg is dropped for a thin edge. κ is only a tie-break between legs within 0.5 points of `p_cons`, and a leg is dropped for payout reasons only when the re-quote shows it does not raise the payout (§5.5).

### 5.2 Vetting gates by class [H unless marked]

| Class | Gate | Veto |
|---|---|---|
| NHL total NO | Safest rung whose ask is in band: Over 11.5, then 10.5, then 9.5; existing BP-88 checks kept: both goalies confirmed, consensus total ≤ 6.0, expected-goals and referee screens | Either starter unconfirmed; dual backups; top-5 event matchup on the slate |
| NHL total YES Over 2.5 | Ask ≤ 0.96; both goalies confirmed | Consensus total ≤ 5.0 |
| NHL / NBA spread NO ("team wins by X+") | X at least 28 points (NBA) or 4 goals (NHL) beyond that team's closing margin | Named team favoured by 9.5+ (NBA) or priced above 65% (NHL) |
| NBA total NO | Line − close ≥ 35 for B95 (97.4%, lower bound 95.1%) and ≥ 30 for B90 (95.9%, lower bound 93.3%) [C]; ≥ 25 with line ≥ 255.5 stays as the live BP-88 gate | Fast-pace and overtime-trap vetoes as in BP-88 |
| NBA / NFL team total | NO: line − implied team total ≥ 18 (NBA), ≥ 14 (NFL) [P]. YES floors: implied − line ≥ the same | NFL wind ≥ 20 mph for YES floors [P] |
| NFL total and spread NO | BP-88 values (line ≥ 58.5, margin ≥ 12) until a residual table exists | — |
| NCAAF total NO; spread NO | Line − close ≥ 24; X ≥ closing margin + 28 [C] | Quarterback opt-out status unknown (CLA-062 [X]) |
| Soccer total NO Over 5.5, YES Over 0.5, underdog spread NO | Shadow only; match date must equal the slate date | Lineups not out |
| Structural NO ceiling (NBA, NHL, NFL props) | Standard series; ask 0.90–0.94 for B90; line at least the player's L30 maximum and at least mean + 2.5 SD; BP-87 minimum rungs and BP-59 vetoes unchanged; one per player | Same-position starter newly out or questionable (role shock); player himself questionable or out; `KXNFLTD` and `KXNHLAST` excluded |

### 5.3 Independence [H, from §3.1]

- **I1.** A booster's game must hold no other leg on the ticket, core or booster.
- **I2.** One booster per game per ticket.
- **I3.** Game identity is the team pair and date, not the event ticker, so a first-half line and a full-game line are the same game.
- **I4.** No booster on a team that plays twice across the ticket's dates.
- **I5.** At most 6 boosters of one family type per ticket (for example NHL NO Over 9.5). Six at 91.9% all hit 60% of the time.

### 5.4 Build order

```
def build_ticket(core_pool, booster_pool, wave, target_M, cfg):
    # 1. Core. *PROT is mandatory on every YES player prop.
    core = pick_core(core_pool, wave, cfg)                      # owner's high-conviction anchors + star floors
    core, failures, _ = enforce_mandatory_prot_on_yes_player_props(core)
    if failures: return NO_TICKET("yes_player_prop_missing_prot", failures)   # never sent as standard
    if not any(is_prot(l) and side(l) == "yes" for l in core): return NO_TICKET("no_protected_core_leg")

    # 2. Boosters: vetted, independent, not capped out, ranked by p_cons.
    cands = [b for b in booster_pool
             if not is_ncaab(b) and event_date(b) == wave.slate_date
             and tier(b) is not None and vet(b, cfg).ok
             and game(b) not in games(core)
             and inside_tip_window(b, core, cfg)                 # 5.7
             and exposure_ok(b, wave, cfg)]                      # 5.6; a capped family is skipped, never re-runged
    cands = one_per_game(sorted(cands, key=(-p_cons, kappa, ticker)))

    # 3. Stack boosters, then trim the weakest star floors while the target is still met.
    L_need = ln(F_required(target_M))
    boosters = cands[: cfg.max_boosters_per_ticket]
    floors_by_weakness = sorted(star_floors(core), key=(p_cons, ticker))
    while L(core) + L(boosters) - l(floors_by_weakness[0]) >= L_need and len(star_floors(core)) > cfg.min_star_floors:
        core.remove(floors_by_weakness.pop(0))                   # boosters displace the lowest-p_cons floors
    if L(core) + L(boosters) < L_need: return NO_TICKET("short_of_target", L_need - L(core) - L(boosters))

    # 4. Re-quote confirmation (5.5). Boosters that fail are dropped; the floors removed for them are restored.
    boosters = confirm_by_requote(core, boosters, cfg)
    restore_floors_until_target(core, boosters, L_need)
    return Ticket(core + boosters)
```

All sorts break ties on the ticker so the same inputs give the same ticket. Step 3 is what makes boosters raise the hit chance: without it they only raise the payout past the target.

### 5.5 Re-quote confirmation [H, thresholds from §3.1]

This implements the owner's Nov 28 rule (`BLAINE_STANDING_ORDERS.md:78`) for the booster block. It runs inside the Bet Placer's normal placement flow; shadow mode records what the quotes showed and changes nothing.

1. Quote the core ticket alone (`B0`). Record the best price, every maker's price and the best maker's id (the anchor maker).
2. Quote core plus all selected boosters (`FULL`).
3. Quote the core again (`B1`). The base price is the geometric mean of `B0` and `B1`.
4. `credit = (base price ÷ FULL price) ÷ Π(1/ask of the boosters)`.
5. **Accept the block** if `credit ≥ 0.97` **and** (the anchor maker quotes `FULL` **or** the best `FULL` price is at or below `base × Π ask`) **and** at least 3 makers quote.
6. On failure, repeat steps 1–4 once. A second failure splits the boosters in two halves by `p_cons` rank and tests each half (at most two levels deep). A half that fails at one leg drops that leg.
7. A booster at 99c or 100c is never added. A booster whose own ask moved 3c or more between selection and `FULL` is dropped.
8. The placement quote must still meet the target multiple and the existing fill-to-fair floors (`preplacement_gate.py:119-121`); nothing here relaxes them.

Error rates [C]: with a sandwich base the credit noise is about 2.2% (1.8% × √1.5). A truly independent block (credit 1.00) fails one test 8.7% of the time and both tests under 1%. A block paid at 94% passes one test 8.7% of the time.

### 5.6 Exposure across tickets [H; E1 is the live BP-87 rule]

| # | Rule | Value |
|---|---|---|
| E1 | Same NO leg (PROT-stripped ticker, or player, series, line, side) | One ticket per slate |
| E2 | Same NO **family** across rungs: (game, series) for team-level legs; (player, stat) for ceilings | One ticket per slate. Closes gap G2 |
| E3 | Booster game | At most 2 of 3 tickets in a wave; `ceil(2T ÷ 3)` for `T` tickets; via distinct families |
| E4 | Never tighter | If the chosen rung's family is capped out, skip that player or game and take the next candidate. Never a tighter rung, never a looser rung of the same family on another ticket |
| E5 | Team-level YES booster | At most 2 tickets (`HARD_MAX_WAVE_EXPOSURE_PER_LEG`, `preplacement_gate.py:96`) |
| E6 | Core `*PROT` YES family and player | At most 2 of 3 tickets (CLA-040 §6.3 [X]) |
| E7 | Boosters per ticket | At most 12; at most 6 of one family type; at most 2 of tier B80 |
| E8 | Boosters' share of a ticket's log-multiple | At most 25% |
| E9 | Dollars riding on one booster game | $10 (two $5 tickets); on one NO leg, $5 |
| E10 | Contradictions | Existing cross-ticket check (`preplacement_gate.py:3917`) extended to booster families: no NO Over on one ticket and YES Over on another in the same game |

The rung for a family is fixed once per slate at build time: the safest rung inside the tier's ask band (for a NO ceiling, the highest line; for NHL totals, Over 11.5, then 10.5, then 9.5).

### 5.7 Injury and goalie news timing

| Sport | News | Rule for boosters | Source |
|---|---|---|---|
| NBA | Official injury report | BP-85 unchanged: inside T-90 with a late report ≤ 120 minutes old. Tail-total NO: a star ruled out lowers the total and is not a veto. NO ceiling: veto on a same-position starter newly out | `preplacement_gate.py:3416-3440` [V] |
| NHL | Starting goalies | Both confirmed, no exceptions for boosters. At about T-55, 59 of 60 named starters started; early projections changed about 1 time in 10 | CLA-060 §0 [X] |
| NFL | Inactives; wind | Inside T-90 with inactives posted [P]; wind veto for YES team-total floors | BP-85 [V]; CLA-026 not re-read |
| NCAAF | Bowl opt-outs | Fail closed if the starting quarterback's status is unknown | CLA-062 [X] |
| Soccer | Line-ups | Shadow only; require the line-up file before a leg is logged as eligible | [P] |

**Tip-window clustering.** BP-85 requires every pregame game on the ticket to be inside T-90 at placement. A cross-sport ticket therefore passes only if its pregame games tip within `90 − build time` minutes of each other; with 20 minutes for building and quoting that is 70 minutes. The builder groups each slate into tip windows (for example an early window and a late window) and draws boosters only from games inside the core's window. Games already in progress are exempt under BP-85 but are not boosters (CLA-040 cap: no legs in started games). The spec does not relax BP-85.

**Re-check.** A booster selected more than 20 minutes before placement is re-vetted against the newest goalie and injury files. A changed goalie or a new "out" tag on a role-relevant player removes the leg and triggers step 4 of §5.4 again.

### 5.8 Validation checks, fail-closed

| # | Check | Pass condition |
|---|---|---|
| V1 | `*PROT` | Every YES player prop is a `*PROT` market; at least one `*PROT` YES leg on the ticket |
| V2 | NCAAB | No leg with a `KXNCAAMB`, `KXNCAAWB` or `KXNCAAB` prefix (`preplacement_gate.py:82`) |
| V3 | Class | Every unprotected leg is a registered booster class with a passing verdict |
| V4 | Independence | I1–I5 |
| V5 | Exposure | E1–E10 against today's placed and planned tickets |
| V6 | Timing | BP-85 passed for every game; tip window respected; re-check done |
| V7 | Re-quote | Block accepted under §5.5, with the record attached |
| V8 | Ask band | No booster at 0.97 or more |
| V9 | Slate date | Every booster's event date equals the slate date |
| V10 | Target | Quoted net multiple meets the target, or an explicit `under_target` exception is logged |

---

## 6. Wiring diffs for OpenCode (text only; not applied)

Rule id below is `CSB-1`; the Bet Placer assigns the BP number. Everything defaults to off or shadow, so existing callers are unchanged.

### 6.1 New file `research/live_snipe/cross_sport_boosters.py`

```
+"""CSB-1: cross-sport booster registry, vetting, independence, exposure, re-quote check, shadow rows.
+Pure functions. No network, no orders, no DB. Reads local JSON only."""
+from research.live_snipe import tail_total_boosters as _ttb
+
+MODES = ("off", "shadow", "live")
+MAX_BOOSTER_ASK = 0.96            # CLA-078 3.1: >= 0.97 adds no measurable payout
+MIN_CREDIT = 0.97                 # CLA-078 5.5
+MIN_MAKERS = 3
+MAX_BOOSTERS_PER_TICKET = 12
+MAX_PER_FAMILY_TYPE = 6
+MAX_B80_PER_TICKET = 2
+MAX_BOOSTER_LOG_SHARE = 0.25
+MAX_TICKETS_PER_NO_FAMILY_SLATE = 1
+MAX_TICKETS_PER_BOOSTER_GAME_FRACTION = 2 / 3
+TIP_WINDOW_MIN = 70.0
+TIERS = {"B95": 0.95, "B90": 0.90, "B80": 0.85}
+CLASS_REGISTRY = {   # class_id -> {sport, series, side, kind: team_tail|team_floor|no_ceiling, stage}
+    "NHL_TOT_NO": {...}, "NHL_TOT_YES": {...}, "NHL_SPREAD_NO": {...}, "NBA_TOT_NO": {...},
+    "NBA_SPREAD_NO": {...}, "NBA_TEAMTOT": {...}, "NFL_TOT_NO": {...}, "NFL_TEAMTOT": {...},
+    "CFB_TOT_NO": {...}, "CFB_SPREAD_NO": {...}, "SOC_TOT": {...}, "SOC_SPREAD_NO": {...},
+    "NBA_NO_CEIL": {...}, "NHL_NO_CEIL": {...}, "NFL_NO_CEIL": {...},
+}
+EXCLUDED_SERIES = ("KXNFLTD", "KXNFLFIRSTTD", "KXNHLAST", "KXNHLFIRSTGOAL")
+
+def classify_booster(leg) -> Optional[str]: ...            # None for NCAAB, non-sports, YES player props, excluded series
+def family_key(leg) -> tuple: ...                           # (game, base series) or (player, stat); rung-free
+def p_cons(leg, tail_tables, band_bias) -> Optional[float]: ...
+def tier_of(leg, p) -> Optional[str]: ...                   # None when ask >= 0.97 or p under the floor
+def evaluate_booster(leg, **ctx) -> _ttb.BoosterVerdict: ...  # delegates the three total series to _ttb.evaluate_tail_total_booster
+def select_cross_sport_boosters(candidates, *, core_legs, wave_tickets, slate_date, cfg=None, **ctx) -> dict: ...
+def credit_from_quotes(base_before, full, base_after, added_legs) -> dict: ...   # {credit, anchor_maker, anchor_present, n_makers, accept}
+def validate_cross_sport_boosters_on_ticket(legs, *, wave_tickets=None, slate_date=None, **ctx) -> list: ...  # V1-V9 reasons
+def shadow_rows(wave, tickets, verdicts, requotes) -> list: ...                  # schema in CLA-078 section 7
+def append_shadow(rows, path) -> None: ...                  # JSONL append under research/live_snipe/shadow/cross_sport_boosters/
```

### 6.2 `research/live_snipe/tail_total_boosters.py` — family-level NO reuse (gap G2)

```
@@ def select_tail_total_boosters(  (lines 1065-1089)
     prior_no: set = set()
+    prior_no_family: set = set()      # CSB-1: (game, base series) of every prior NO booster, rung-free
     for pt in prior_tickets or []:
         pl = pt.get("legs") if isinstance(pt, Mapping) else pt
         for x in pl or []:
             if isinstance(x, Mapping) and leg_side(x) == "no":
                 prior_no.add(leg_ticker(x))
+                if is_tail_total_series_leg(x):
+                    prior_no_family.add((game_identity(x), base_series(x)))
 ...
         if v.ticker in prior_no:
             v.ok = False
             v.reasons.append("no_leg_reused_across_slate_tickets (BP-87 slate-wide NO cap = 1)")
             rejected.append(v)
             continue
+        if (v.game, base_series(v.leg or {})) in prior_no_family:
+            v.ok = False
+            v.reasons.append("no_family_reused_across_slate_tickets (CSB-1: same game and series at "
+                             "another rung; switch games, do not change the rung)")
+            rejected.append(v)
+            continue
```

### 6.3 `research/live_snipe/preplacement_gate.py`

```
@@ def validate_pregame_ticket(  (signature, after line 2070)
     prot_ticker_map: Optional[Mapping[str, str]] = None,  # BP-88
+    cross_sport_boosters: Optional[str] = None,  # CSB-1: None/"off" | "shadow" | "live"
+    cross_sport_context: Optional[Mapping[str, Any]] = None,  # CSB-1
@@ end of the BP-88 block  (before `return res`, line 2457)
+    # CSB-1 (CLA-078): cross-sport boosters. "shadow" records reasons as warnings; "live" fails closed.
+    _csb_mode = cross_sport_boosters or ticket.get("cross_sport_boosters") or "off"
+    res.metrics["cross_sport_boosters_mode"] = _csb_mode
+    if _csb_mode in ("shadow", "live"):
+        try:
+            from research.live_snipe import cross_sport_boosters as _csb
+            _csb_reasons = _csb.validate_cross_sport_boosters_on_ticket(
+                legs, wave_tickets=_b87_prior if enforce_bp87_slate_guards else None,
+                slate_date=eff_slate_date, **dict(cross_sport_context or {}))
+        except Exception as _csb_exc:
+            _csb_reasons = [f"csb1_module_unavailable ({type(_csb_exc).__name__})"]
+        res.metrics["cross_sport_booster_reasons"] = list(_csb_reasons)
+        for _r in _csb_reasons:
+            (res.fail if _csb_mode == "live" else res.warn)(_r)
+        if _csb_mode == "live":   # V1: a protected build never sends a standard YES player prop
+            _, _pf, _ = _ttb.enforce_mandatory_prot_on_yes_player_props(
+                [l for l in legs if isinstance(l, Mapping)], prot_ticker_map=prot_ticker_map)
+            for _r in _pf:
+                res.fail(_r)
```

Note for OpenCode: `_b87_prior` is bound only inside the `enforce_bp87_slate_guards` branch (line 2362), and `_ttb` only inside the BP-88 branch (line 2431). Import and resolve both explicitly in the new block.

### 6.4 `scripts/place_combo.py`

```
@@ imports  (after line 98)
+from research.live_snipe import cross_sport_boosters as _csb  # CSB-1
@@ def place_combo(  (after line 1623)
     tail_total_context: Optional[Mapping[str, Any]] = None,  # BP-88
+    cross_sport_boosters: Optional[str] = None,  # CSB-1: "off" | "shadow" | "live"
+    cross_sport_context: Optional[Mapping[str, Any]] = None,  # CSB-1
+    booster_requote: Optional[Mapping[str, Any]] = None,  # CSB-1: {base_before, full, base_after} quote lists
@@ gate call  (lines 1894-1901)
             prot_ticker_map=prot_ticker_map,
+            cross_sport_boosters=cross_sport_boosters,
+            cross_sport_context=cross_sport_context,
@@ after the BP-88 note block  (after line 1911)
+        # CSB-1: re-quote confirmation record. Shadow: note only. Live: refuse when the block was not accepted.
+        if cross_sport_boosters in ("shadow", "live"):
+            _rq = (_csb.credit_from_quotes(**booster_requote, added_legs=[l for l in rows if l.get("csb_class")])
+                   if booster_requote else {"accept": False, "reason": "no_requote_record"})
+            result.notes.append("csb1_requote: " + json.dumps(_rq, sort_keys=True))
+            if cross_sport_boosters == "live" and not _rq.get("accept"):
+                raise PlaceComboError("csb1_requote_not_confirmed: " + str(_rq.get("reason") or _rq.get("credit")))
+            _csb.append_shadow(_csb.shadow_rows(...), path=None)   # default shadow path
@@ argument parser  (near line 2437)
+    ap.add_argument("--cross-sport-boosters", choices=("off", "shadow", "live"), default="off",
+                    help="CSB-1: vetted independent cross-sport boosters (CLA-078)")
```

`place_combo` does not create the three confirmation RFQs itself. The caller (the wave script) collects them with the existing RFQ helper, passes the quote lists in, and `credit_from_quotes` scores them through `_select_open_quotes` (`:1520-1539`) so foreign and own-maker quotes are filtered the same way as at placement.

### 6.5 Tests OpenCode should add

| Fixture | Expected |
|---|---|
| YES `KXNHLPTS` leg on a protected build | `yes_player_prop_missing_prot` |
| `KXNHLTOTAL` NO Over 9.5 on ticket A, NO Over 10.5 same game on ticket B | Second fails `no_family_reused_across_slate_tickets` |
| Booster in a game that holds a core leg | `tail_total_not_independent` |
| Booster ask 0.98 | `tier_of` returns `None` |
| `KXNCAAMBTOTAL` NO at 0.95 | `classify_booster` returns `None`; gate fails V2 |
| EPL leg dated the day after the slate | Fails V9 |
| GB-145 round-1 rows replayed through `credit_from_quotes` | NOP spread 100c rejected; three-NHL stack accepted with the anchor maker absent; same-game additions are never reached because V4 fails first |
| Family capped out | Next candidate from another game is chosen; no other rung of the capped family appears on any ticket |

---

## 7. Shadow-output schema

One JSONL file per slate: `research/live_snipe/shadow/cross_sport_boosters/<slate_date>.jsonl`. Append-only. Every row has `rec`, `schema: "csb1.v1"`, `slate_date`, `wave_id`, `ts_pt`.

| `rec` | Fields |
|---|---|
| `wave` | `targets` ([250, 500, 1000]), `stake_usd` (5.00), `tip_window` ({`start_pt`, `end_pt`}), `core_games` [], `independent_games` [], `n_candidates`, `cfg_hash`, `code_commit` |
| `candidate` | `ticker`, `side`, `sport`, `series`, `class_id`, `family_key`, `game`, `tip_pt`, `line`, `rung`, `ask`, `bid`, `mid`, `spread`, `p_table`, `p_model`, `p_market_adj`, `p_cons`, `tier`, `kappa`, `margin_vs_close`, `close_source`, `vet_ok`, `vet_reasons` [], `vet_details` {goalies, consensus_total, pace_z, …}, `independent` (bool), `exposure_ok` (bool), `exposure_reasons` [], `selected_for` [ticket ids] |
| `ticket` | `ticket_id`, `target`, `stake_usd`, `payout_usd_at_target`, `n_anchor`, `n_star_floor`, `n_booster`, `legs` [{`ticker`, `side`, `role`: anchor \| star_floor \| booster, `class_id`, `ask`, `p_cons`, `protected`}], `floors_displaced` [], `ask_product_mult`, `L_need`, `L_core`, `L_boosters`, `booster_log_share`, `hit_1_in_at_ask`, `hit_1_in_p_cons`, `checks` {V1…V10: bool}, `status`: built \| no_ticket, `no_ticket_reason` |
| `requote` | `ticket_id`, `attempt`, `base_before_px`, `full_px`, `base_after_px`, `base_px`, `ask_product_added`, `credit`, `anchor_maker`, `anchor_present`, `n_makers`, `makers` {id8: px}, `accept`, `dropped_legs` [], `source`: placement \| probe \| none |
| `settle` | `ticker`, `side`, `class_id`, `tier`, `ask`, `p_cons`, `result`: hit \| miss \| void \| fair_price, `settle_value`, `final_stat`, `margin_to_line`, `ticket_ids` [], `was_live_leg` (bool), `graded_from`: kalshi \| box_score |
| `class_day` | `class_id`, `tier`, `n`, `hits`, `mean_ask`, `mean_p_cons`, `kappa`, `cum_n`, `cum_hits`, `wilson_lb`, `stage` |

Rules:

- Every vetted candidate is logged and later settled, whether or not it was selected. Promotion is judged on **unique settled candidates that passed vetting**, not on placed legs, so the sample is free of selection by ticket.
- A leg is counted once per slate however many tickets hold it. Voids and fair-price settlements are logged and left out of hit-rate denominators.
- `requote.source = "none"` in pure shadow mode. Credit is only recorded when the Bet Placer's own base-plus-variants quotes (Nov 28 rule) are available.
- Example `settle` row: `{"rec":"settle","schema":"csb1.v1","slate_date":"2026-12-27","wave_id":"W1","ticker":"KXNHLTOTAL-26DEC27XXXYYY-10","side":"no","class_id":"NHL_TOT_NO","tier":"B90","ask":0.92,"p_cons":0.905,"result":"hit","settle_value":1,"final_stat":7,"margin_to_line":2.5,"ticket_ids":["W1_250X"],"was_live_leg":false,"graded_from":"kalshi"}` (illustrative ticker).

---

## 8. Promotion criteria

Stages follow `research/closed_loop/PROMOTION_LEDGER.md`: `UNWIRED → SHADOW_PAPER → LIVE_DEPLOYED → RETIRED`. Each class in the registry is its own ledger row. A ticket win cannot validate anything at 1 in 300 or longer; the unit is the settled leg.

### 8.1 Rules [H; operating characteristics C]

| Tier claimed | To enter `LIVE_DEPLOYED` | Chance a class passes, by its true hit rate |
|---|---|---|
| B90 | ≥ 300 unique settled shadow legs over ≥ 12 slates and ≥ 80 distinct games; **≥ 282 hits (94.0%)**; Wilson 95% lower bound ≥ 0.90 (0.907 at 282 of 300); hit rate ≥ mean ask − 1.0 point; no single slate supplies more than 20% of the legs | 90%: 1.0%. 92%: 11.8%. 93%: 29.3%. 94%: 56.2%. 95%: 82.5%. 96%: 96.6% |
| B90, early review | ≥ 200 legs over ≥ 10 slates; ≥ 188 hits | 90%: 3.2%. 93%: 35.1%. 95%: 79.6%. 96%: 94.0%. Lower bound is 0.898, so this only opens a capped trial: at most 4 boosters of the class per ticket |
| B95 | ≥ 300 legs over ≥ 12 slates; ≥ 291 hits (97.0%); lower bound ≥ 0.944 | 93%: 0.2%. 95%: 6.5%. 96%: 23.7%. 97%: 58.7%. 98%: 91.8% |
| B80 | ≥ 300 legs over ≥ 12 slates; **≥ 258 hits (86.0%)**; lower bound ≥ 0.816; hit rate ≥ mean ask | 80%: 0.4%. 82%: 3.9%. 84%: 19.4%. 86%: 54.1%. 88%: 87.5%. 90%: 98.9% |
| Any tier | Re-quote credit: median ≥ 0.98 on ≥ 20 accepted blocks containing the class, and the block lowered the payout in at most 10% of them | From `requote` rows |

Kill and demotion:

- **Early kill in shadow:** 87 or fewer hits in the first 100 legs of a B90 class ends the trial. A true 90% class is stopped 19.8% of the time, a true 93% class 2.2%, a true 95% class 0.1%.
- **Demotion when live:** 132 or fewer hits in the last 150 settled legs (88.0%) for B90, or 120 or fewer (80.0%) for B80, returns the class to `SHADOW_PAPER`. By normal approximation a true 94% class trips the B90 rule in about 0.2% of windows and a true 86% class in about 79% [C, approximate]. A one-sided CUSUM alarm against the tier floor (CLA-057 method [X]) does the same.
- **Two same-class busts on one slate** freeze the class for the next slate pending a cause review.

### 8.2 Where each class stands against these rules [C]

| Class | Evidence so far | Verdict |
|---|---|---|
| NHL total NO Over 9.5 | Base rate 443 of 482 (lower bound 0.891); placed 16 of 17 | Short of B90 on the base rate alone. Needs vetted shadow legs at ≥ 94% |
| NHL total NO Over 10.5 | 451 of 482 (lower bound 0.910) | B90 on the base rate; 93.6% is just under the 94% promotion bar, so vetting has to add a little |
| NHL total NO Over 11.5 | 473 of 482 (lower bound 0.965) | Meets the B95 bar as an unconditional base rate; promotion still needs priced shadow legs, since the ask may be 97c+ and then it is not a booster |
| NBA total NO, margin ≥ 30 / ≥ 35 | 330 and 335 of 344 (lower bounds 0.933, 0.951) | B90 and B95 on base rates; shadow legs must confirm at Kalshi prices |
| NBA / NHL / NFL prop NO at 90–94c | 91–93% on 2,433 tracked and 1,236 placed legs | Fails the 94% bar as an unvetted class. The role-lock gates must lift it by 2–3 points in shadow |
| Team tail NO at 90–94c, placed | 69 of 74 (lower bound 0.851) | Too small |
| `*PROT` YES 90–94c (core, for reference) | 159 of 188 (lower bound 0.787) | Would fail a B90 bar by a wide margin |

Time to decision: with 8–12 vetted candidates per class per slate, 300 legs take 25–38 slates for a single class; pooling NHL total NO across both rungs, or NO ceilings across the three NBA stats, reaches 300 in 10–15 slates.

### 8.3 What stays the owner's call

Promotion governs what the builder adds **automatically**. A leg the owner asks for by name is placed as requested under the existing owner-request rules, logged with `class_id` and settled into the same shadow file.

---

## 9. Conflicts and decisions for the owner

| # | Issue | Recommendation |
|---|---|---|
| D1 | The RFQ tests used EPL legs dated Dec 27 on a Dec 26 ticket. The Dec 23 ladder rule says today's games only (`BLAINE_STANDING_ORDERS.md:467`) | Keep the rule: check V9. Soccer boosts only a slate that has soccer |
| D2 | BP-85's T-90 window makes a wide cross-sport ticket unplaceable | Tip-window waves (§5.7). Do not relax BP-85 or the two-confirmed-goalies rule |
| D3 | The "safest" legs at 97–99c are excluded as boosters | Keep the exclusion. They added −0.1% on average and lowered the quote 4 times in 9 |
| D4 | NO family cap across rungs is tighter than BP-87's leg-level cap | Adopt. It is the cross-ticket form of "switch players, never tighten" |
| D5 | NHL and NCAAF YES player props cannot be used on a protected build | Follows from mandatory `*PROT`. NHL enters through totals, spreads and NO ceilings |
| D6 | Boosters displace the weakest `*PROT` star floors (§5.4 step 3) | Adopt. It is the only step that converts a booster into a higher hit chance at a fixed payout |
| D7 | The 80–85% booster tier has no certified class; team tail NO at 80–89c ran 3 points under its price | Build it in shadow, cap it at 2 per ticket, and let the owner's named high-conviction legs through as now |
| D8 | NO ceilings on the standard series while YES props are `*PROT` | Adopt. An in-game exit wins a standard NO and only trims a `*PROT` NO |

---

## 10. Implementation tickets

| ID | Owner | Deliverable | Acceptance |
|---|---|---|---|
| O-1 | OpenCode | `cross_sport_boosters.py` per §6.1, pure functions | §6.5 fixtures pass; same inputs give byte-identical output |
| O-2 | OpenCode | Family-level NO reuse per §6.2 | Neighbouring-rung fixture fails |
| O-3 | OpenCode | Gate and `place_combo` wiring per §6.3–§6.4, default off | Existing test suite unchanged with the flag off |
| O-4 | OpenCode | Nightly tail-table builder: NBA from `data/raw/nba_v2/summary`, NHL from `data/raw/nhl_box`, NCAAF from `data/raw/cfb/summary`, NFL from the Odds API parquet | Reproduces §3.3 within one game per cell |
| O-5 | OpenCode | Shadow writer and nightly settler per §7 | A replay of Dec 26 produces `candidate`, `ticket`, `settle` and `class_day` rows |
| F-1 | Freebuff | NHL and NFL tail tables conditioned on the closing total and spread (parquet) | Tables with Wilson bounds by margin bucket |
| F-2 | Freebuff | Repeat GB-145 on 10 bases across 5 slates with the sandwich design | Credit by class with intervals; confirm or revise the 0.97 floor |
| F-3 | Freebuff | Role-lock gate backtest for NO ceilings on the tracked board | Vetted 90–94c NO legs at ≥ 94% or the gate is revised |
| F-4 | Freebuff | Audit ESPN `pickcenter` totals against a book close for NBA | Share of games off by 2+ points |

Rollout: O-1 to O-3 land with the flag off; O-5 turns on `shadow`; each class moves to `live` only through §8.

---

## 11. Not verified, and risks

- **One evening of quotes.** Every credit number comes from one base ticket, 34 variant requests and 6 base quotes. Maker behaviour on other days, at $5 on 50-leg tickets, or on tickets priced near 0.003 is unmeasured. The maker floor of about 0.06c (CLA-040) may absorb part of a booster's lift on long tickets.
- **Noise estimate rests on six base quotes.** The 0.97 credit floor and its error rates assume that 1.8–2.1% holds generally.
- **Placed panels are selected.** The `*PROT` YES result covers five slates; its clustered SE (0.6) is small because the five daily rates happened to agree, not because five clusters pin the rate down.
- **Tracked panel covers Dec 3–25 and props only.** No team-level market was in it.
- **NHL parity pattern and the 10 versus 11 split** come from 482 games; the exact shares will move.
- **NBA closing totals are ESPN's stored value**, not audited. NFL and soccer tails were not measured at all.
- **`p_cons` for team tails uses unconditional or margin-only tables.** Goalie, pace and referee vetoes are carried over from BP-88 untested; the one veto tested here (prior scoring level) showed nothing.
- **Independence across sports is assumed.** Same-night league-wide effects were not measured. Cap I5 limits the damage.
- **The role-lock gate for NO ceilings is a design.** No game logs were read to test it.
- **Fair-price settlement inside a combo** is assumed to scale the payout (CLA-037 §13 [X]).
- **Line numbers** refer to commit `e5fe9f6c9`. Other agents edit these files during the day; OpenCode should re-anchor on the function names.

---

## Appendix A — thresholds in one place

| Item | Value | Section | Status |
|---|---|---|---|
| Booster ask band | 0.88–0.96 (B80: 0.80–0.89); never ≥ 0.97 | 5.1 | [C] / [H] |
| Tier floors on `p_cons` | 0.95 / 0.90 / 0.85 | 5.1 | [H] |
| Band bias | 0 (90–94c NO); 3.3 points (95–96c NBA NO); 7.5 points (`*PROT` YES 90–94c) | 5.1 | [C] |
| NHL total NO rungs | Safest in band: Over 11.5, then 10.5, then 9.5 | 3.3, 5.2 | [C] |
| NBA total NO margin | ≥ 35 for B95, ≥ 30 for B90; BP-88's 25 unchanged live | 5.2 | [C] |
| Promotion, B95 | 291 of 300, ≥ 12 slates | 8.1 | [H], rates [C] |
| Demotion | ≤ 132 of last 150 (B90); ≤ 120 of last 150 (B80) | 8.1 | [H] |
| NCAAF margins | Total ≥ 24; spread ≥ 28 beyond the close | 5.2 | [C] |
| Credit floor / minimum makers | 0.97 / 3 | 5.5 | [H] |
| Boosters per ticket / per family type / B80 | 12 / 6 / 2 | 5.6 | [H] |
| Booster share of log-multiple | ≤ 25% | 5.6 | [H] |
| NO leg and NO family | One ticket per slate | 5.6 | BP-87 / [H] |
| Booster game | 2 of 3 tickets | 5.6 | [H] |
| Tip window | 70 minutes | 5.7 | [H] from BP-85 |
| Promotion, B90 | 282 of 300, ≥ 12 slates | 8.1 | [H], rates [C] |
| Promotion, B80 | 258 of 300, ≥ 12 slates | 8.1 | [H], rates [C] |
| Early kill | ≤ 87 of first 100 | 8.1 | [H], rates [C] |
| Stake / payouts | $5 → $1,250, $2,500, $5,000 | 4 | Owner rule |

## Appendix B — how the numbers were produced

All programs are single-line inline `jq`; the main ones are saved in `CLA-078_scripts/README.md`.

- **§3.1:** `rfq_analysis.json` → variants with one added leg, classed by name (`samegame` or `band_85` = same game; `nba_xgame` = other NBA game; else cross-sport); medians and counts by class and ask band. Base noise from the six `bases` prices.
- **§3.2 placed:** `CLA-057_scripts/dataset_a_dedup.jsonl`, rows with an ask and a result, NCAAB series removed; classes by series suffix and side; date-clustered SE = √(D/(D−1) · Σ_d (h_d − p·n_d)²) ÷ N.
- **§3.2 tracked:** `jq -s` over `research/forward_tracker/results.jsonl` and `CLA-054_scripts/ft_last_pretip.jsonl`; a leg hits when the market result equals its side.
- **§3.3:** NHL from `CLA-060_scripts/games.jsonl`; prior scoring level = mean game total of each team's earlier games, both teams with at least 8. NBA closing totals extracted from `data/raw/nba_v2/summary/4019*.json` into `CLA-078_scripts/nba_2027_ou.jsonl`; 2025-26 totals from `CLA-033_scripts/ls_2025_26.jsonl`. NCAAF from `CLA-062_scripts/gx.jsonl` (`t`, `s`, `hs`, `as`).
- **§4:** `F = 1 ÷ (1/(1.07·M) − 0.0006)`; anchors needed = `(ln F − B·ln(1/0.92) − S·ln(1/0.93)) ÷ ln(1/0.82)`; hit chance = product of per-block rates.
- **§5.5 and §8:** normal tail for the credit test; exact binomial sums (`lgamma`) for pass and kill probabilities; Wilson bounds at z = 1.96.
