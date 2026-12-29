# CLA-172 — Walk-forward validation: booster-leg counts (GB-145 section 2)

Written Dec 27 2026, 1:15 AM PT. Research only: no database opened, no orders, no RFQs, no production file edited.

## Executive summary

1. **Verdict on counts as a signal: REJECT.** No count (sides per game, per player, per ladder, per slate, rung position, games on the slate) improved hit rate, calibration or Brier score out of sample in any sport. The best case was a Brier change of −0.00006 on 0.069 (1.5 standard errors); most were zero or worse.
2. **Verdict on the booster definition (ask 80–98c, width ≤5c): CONFIRMED as a quote-quality filter, with one correction.** Inside the width rule the mid price is calibrated to within 1 point in every band (20,156 sides). Outside it, 363 NBA and NHL sides asked at 80–98c hit 72%. The count must be read at the mid: counting at the ask understated misses by 11% (NBA), 18% (NCAAB) and 11% (NHL).
3. **The raw count is not an inventory.** In the tracker replay 21,406 raw sides became 16,214 after the standing rules and the 4c gate cap, and 5,485 independent units (26%). On the Dec 26 table itself, 7% of the 1,874 core-sport sides were YES props without `*PROT` (barred), 9% were NO sides of `*PROT` markets, and 35% were game-line ladder rungs.
4. **The Dec 26 "D26" counts mix pre-game and in-play markets.** At the 5:00 PM PT snapshot only 1 of 8 NBA games and 3 of 11 NHL games had not reached tip.
5. **Duplicates:** two rungs of one ladder missed together 11 times more often than independence implies; two legs on one player 1.5 times; legs on different players in the same game 0.97 times (independent). On the Dec 26 holdout slate 330 placed in-band legs sat on 156 player or line units, and same-unit pairs missed together 17 times against 4 expected. This supports "switch to a different player" and gives no support for a per-game cap.
6. **What decides a ticket is the number of legs, not which count bucket they came from.** Of 212 fully graded real tickets with 21 or more legs, 2 had no miss and 14 had at most one; they averaged 5.3 to 6.6 misses. Per-leg miss rates did not rise with ticket length (10% to 13% in every bucket).
7. **95–98c boosters are the least efficient way to add multiple:** +3.9% payout per leg for a 5.6% miss chance (NBA and NHL), against +8.8% for 8.4% at 90–94c.
8. **Promote to shadow only:** a de-duplicated, state-stamped inventory and a per-ticket count budget (prototype executed here, self-test passes). No enforced rule is proposed.

## 1. What was tested

GB-145 section 2 (`research/discovery/all_sport_booster_universe.md:17-74`) defines a booster leg as one market side with ask 80–98c, displayed size of at least 5 contracts and a spread of 5c or less, and tabulates counts by sport and series for Dec 26 (NBA 1,127 sides at 80%+, NHL 429, NFL 253, NCAAF 65).

A count table can be used three ways. Each was tested separately:

| Use | Question | Result |
|---|---|---|
| A. Definition as a filter | Do sides inside the definition hit at their price? | Yes at the mid, no at the ask (section 4) |
| B. Count as a feature | Does a higher or lower count around a leg change its hit probability? | No (sections 5, 9) |
| C. Count as capacity | Does the count say how many legs a ticket can safely hold? | Not as tabulated (sections 3, 6, 7, 8) |

Standing rules applied throughout: six core sports only; `*PROT` mandatory on YES player props; Dabble slips are 16 legs; switch player rather than tighten a rung.

**Scope conflict to flag.** This brief lists NCAAB as a core sport. GB-145 excludes NCAAB from Kalshi parlays and the gate refuses it (`research/live_snipe/preplacement_gate.py:82`, `NCAAB_PREFIXES`). I report NCAAB results separately and mark them "not Kalshi-parlay eligible" instead of choosing a side.

## 2. Data

| Source | Rows used | Dates | Coverage | Limits |
|---|---|---|---|---|
| Forward tracker `research/forward_tracker/log.jsonl` + `results.jsonl` | 220,855 snapshots → 32,773 legs (last quote before tip), 31,103 graded | Dec 3–26 2026 (22 slates; Dec 26 not graded yet) | NBA points, rebounds, assists, threes; NHL points; NCAAB moneyline, spread, total | Logs only legs with model or calibrated probability ≥ 0.70; no size field; no `*PROT` series |
| Placed legs `CLA-103_scripts/panel_plc.jsonl` | 7,676 priced legs, 6,178 at 80–98c | Oct 21–Dec 25 (46 dates) | All series we placed, including `*PROT`, totals, spreads, NFL, NCAAF | Builder-selected legs; ask at placement; no bid |
| Real tickets `CLA-101_scripts/tickets.jsonl` | 322 fully priced and graded of 556 | Oct 21–Dec 25 (43 slates) | Kalshi combos | Dollar fields are on mixed bases (section 8) |
| Game totals | NHL 4,535 games (4 seasons), NFL 2010+, MLB 2021–25, NCAAB 2026-27, NBA 2026-27, NCAAF 2026 | | DraftKings close via ESPN or SBR | Rungs are "close + margin" proxies, not Kalshi prices |
| Dabble `CLA-111_scripts/wf_slips.jsonl` | 54 graded 16-leg slips | 28 dates | | Small |
| Dec 26 counts `research/discovery/gb145_rfq_experiments/series_table.json` | 187 series | one snapshot | | No per-market status or player detail |

Every probability used for a prediction is a price or count logged before tip. Count features use the last pre-tip quote of every leg on the slate, so they are known at tip. Walk-forward fits use only earlier slate dates. Standard errors are clustered by slate date.

Python ran in this session (`python3 file.py`). Scripts and extracts are listed in section 13.

## 3. The Dec 26 count table, decomposed

### 3.1 By class (1,874 sides at 80%+ in NBA, NHL, NFL, NCAAF)

Computed from `series_table.json` (`d80`, `dyes`, `dno`).

| Class | Sides | Share | Status under standing rules | Walk-forward evidence |
|---|---:|---:|---|---|
| NO ceilings on standard player-prop series | 810 | 43% | Usable | Calibrated (sections 4, 7) |
| Game-line rungs (totals, team totals, spreads, halves, quarters) | 657 | 35% | Usable, at most one unit per game per family | Mixed and thin (section 7) |
| NO side of `*PROT` markets | 176 | 9% | Twin of the standard NO on the same player and rung (not verified against the rulebook) | None |
| YES on standard player-prop series | 134 | 7% | **Barred**: `*PROT` is mandatory on YES props | Calibrated, but not usable |
| `*PROT` YES floors | 97 | 5% | The only YES-prop class allowed | Under its ask (section 7) |

The class the rules require for YES props is 5% of the count. Protected floors at 90%+ numbered 31 in the NBA and 6 in the NFL (`all_sport_booster_universe.md:25-27`).

### 3.2 Pre-game versus in-play

Tracker tip times for Dec 26 (PT): NBA 10:00, 12:30, 2:00, 3:00, 4:00, 5:00 (two games), 7:30. NHL 3:00 (one), 4:00 (six), 5:00 (one), 7:00 (three).

At the 5:00–5:03 PM snapshot, 1 NBA game and 3 NHL games were still pre-game; 2 NBA games and 1 NHL game were tipping; the rest were in play or finished.

| Series | Snapshot 80%+ / 90%+ | Tracker, games tipping after 5:03 PM, 80%+ / 90%+ |
|---|---:|---:|
| KXNBAPTS + REB + AST + 3PT | 374 / 223 | 85 / 36 |
| KXNHLPTS | 93 / 64 | 53 / 26 |

The tracker under-counts (it logs only model-supported legs), so the gap is an upper bound on the in-play share. The direction is clear: most of the NBA "D26" count sat on games already under way. Those are live-cushion legs with different risk, and a count that mixes the two states cannot plan a pre-game ticket. GB-145's own note that one base leg moved from 94c to 99c during the session (`all_sport_booster_universe.md:80`) fits this.

### 3.3 Sides, ladders, players, games (tracker, all slates)

| Sport | Slates | Sides 80–98c | Ladders | Player or line units | Games | Sides per unit | Sides per game |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA props | 18 | 9,949 | 8,552 | 1,568 | 117 | 6.3 | 85 |
| NHL points | 15 | 1,623 | 1,594 | 1,593 | 110 | 1.0 | 15 |
| NCAAB lines | 20 | 8,584 | 2,929 | 1,908 | 713 | 4.5 | 12 |

At 90–98c: NBA 4,440 sides, 1,501 players (3.0 sides each); NCAAB 5,292 sides, 2,724 ladders, 697 games.

Median NBA slate: 480 sides at 80%+, 78 players, 5.5 games. The count table's headline number is about six times the number of players behind it.

## 4. Use A — the definition as a filter

The definition has no fitted parameter, so every graded leg is a test of it. Width is ask minus bid at the last pre-tip quote.

### 4.1 Inside the definition (width ≤5c)

| Sport | Ask band | Legs | Dates | Hit | Mean ask | Mean mid | Hit − mid (SE) | Brier ask | Brier mid |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 80–84 | 2,291 | 17 | 80.1% | 82.1% | 81.2% | −1.1 (1.1) | 0.1591 | 0.1588 |
| NBA | 85–89 | 2,753 | 17 | 86.8% | 87.1% | 86.2% | +0.5 (0.6) | 0.1142 | 0.1142 |
| NBA | 90–94 | 2,776 | 17 | 91.6% | 91.9% | 91.0% | +0.6 (0.5) | 0.0765 | 0.0765 |
| NBA | 95–98 | 1,276 | 17 | 94.5% | 96.3% | 95.3% | −0.8 (0.6) | 0.0521 | 0.0517 |
| NHL | 80–84 | 354 | 14 | 87.9% | 82.2% | 81.4% | +6.5 (1.9) | 0.1094 | 0.1104 |
| NHL | 85–89 | 470 | 14 | 86.4% | 87.1% | 86.2% | +0.1 (2.4) | 0.1183 | 0.1182 |
| NHL | 90–94 | 507 | 14 | 91.3% | 91.9% | 91.0% | +0.3 (1.1) | 0.0795 | 0.0795 |
| NHL | 95–98 | 91 | 13 | 93.4% | 95.7% | 94.4% | −1.0 (2.5) | 0.0620 | 0.0614 |
| NCAAB | 80–84 | 1,322 | 19 | 81.7% | 82.1% | 81.1% | +0.6 (1.0) | 0.1496 | 0.1496 |
| NCAAB | 85–89 | 1,970 | 19 | 85.6% | 87.1% | 86.0% | −0.4 (0.7) | 0.1229 | 0.1227 |
| NCAAB | 90–94 | 2,840 | 20 | 91.1% | 92.2% | 90.9% | +0.2 (0.6) | 0.0806 | 0.0805 |
| NCAAB | 95–98 | 2,452 | 20 | 95.6% | 96.7% | 95.4% | +0.2 (0.4) | 0.0414 | 0.0413 |

The NHL 80–84 cell (+6.5 points) is the same cell CLA-125 found and did not act on; it is one cell of twelve.

Chronological halves (split at Dec 13), 90–98c, hit − mid: NBA −0.6 then +0.7; NCAAB +0.5 then −0.2; NHL −0.5 then +2.7 (113 legs). No drift.

### 4.2 Outside the definition

| Group (NBA + NHL) | Legs | Hit | Mean ask | Mean mid |
|---|---:|---:|---:|---:|
| Ask 80–84, width > 5c | 85 | 67.1% | 82.2% | 70.4% |
| Ask 85–89, width > 5c | 70 | 74.3% | 87.1% | 75.7% |
| Ask 90–94, width > 5c | 82 | 75.6% | 92.2% | 78.7% |
| Ask 95–98, width > 5c | 126 | 73.0% | 97.1% | 74.2% |
| Ask 99+, width > 5c | 24 | 41.7% | 99.0% | 69.2% |
| Ask 99+, width ≤ 5c | 107 | 98.1% | 99.0% | 97.5% |

The width rule is what makes the price trustworthy. It removes 3.8% of NBA sides at 80c+, 2.1% of NHL and 7.7% of NCAAB.

### 4.3 5c or 4c?

The count definition allows 5c; the gate and the tail-total builder cap at 4c (`preplacement_gate.py:107`, `tail_total_boosters.py:59`). Sides between 4c and 5c are 3.4% of the booster set (690 of 20,156). They are calibrated at the mid (NBA +0.1 points on 167 legs, NCAAB +0.8 on 482), with the ask about 2.4 and 1.7 points too high. Counting them inflates the inventory with legs the gate will refuse. **Count at 4c.**

### 4.4 Ask versus mid as the counting probability

Expected and realised misses among counted 90–98c sides:

| Sport | Slates | Sides | Realised misses | Implied by ask | Implied by mid | Slate dispersion at mid |
|---|---:|---:|---:|---:|---:|---:|
| NBA | 17 | 4,052 | 302 | 272.7 | 309.5 | 0.98 |
| NCAAB | 20 | 5,292 | 359 | 303.9 | 369.2 | 1.01 |
| NHL | 14 | 598 | 50 | 45.1 | 50.7 | 0.75 |

Misses ran 10.8%, 18.1% and 10.9% above the ask-implied number and within 3% of the mid-implied number. A walk-forward band rate (prior slates' hit rate) predicted slate misses no better than the mid (mean absolute error per slate: NBA 3.96 against 3.41; NCAAB 3.95 against 3.32; NHL 1.38 against 1.23).

Dispersion near 1 means slate-level miss counts at 90–98c behave like independent draws at the mid. Across the whole 80–98c band it rises to 2.3 (NBA), which equals a same-day correlation of about 0.002: too small to matter on a ticket.

**Size ≥ 5 was not testable.** No file I could read records displayed size. This part of the definition is unverified.

## 5. Use B — counts as features

### 5.1 Feature definitions

All computed over sides that meet the definition at their last pre-tip quote, graded or not.

| Feature | Definition |
|---|---|
| `n_game` | Booster sides on the same game |
| `n_lad` | Booster sides on the same ladder (game, player or team, market, side) |
| `n_player` | Booster sides on the same player (or line family) in the game |
| `n_slate`, `n_slate90` | Booster sides on the same date and sport at 80%+ and 90%+ |
| `rung_pos` | Rank of the side within its ladder, safest first |
| `per_game` | `n_slate` divided by games on the slate |

### 5.2 Tercile residuals (hit − mid, points)

| Sport | Feature | Low third | Middle third | High third |
|---|---|---:|---:|---:|
| NBA (9,096 legs) | `n_game` | −0.7 (0.7) | +0.8 (0.6) | −0.2 (1.0) |
| NBA | `n_player` | +0.4 (0.5) | +0.1 (0.9) | −0.6 (0.8) |
| NBA | `n_slate` | +0.2 (0.5) | −0.1 (1.4) | −0.2 (0.6) |
| NBA | `rung_pos` | +0.5 (0.9) | +0.3 (0.8) | −0.9 (0.8) |
| NHL (1,422) | `n_game` | +0.6 (2.0) | +4.7 (1.9) | −0.1 (2.2) |
| NHL | `n_slate` | +0.2 (1.3) | +3.7 (2.2) | +1.3 (2.4) |
| NCAAB (8,584) | `n_game` | −0.1 (1.0) | +0.3 (1.1) | +0.1 (0.6) |
| NCAAB | `n_lad` | −0.0 (0.6) | −0.8 (0.9) | +1.2 (0.7) |
| NCAAB | `rung_pos` | −0.2 (0.4) | +0.3 (0.6) | +0.3 (0.7) |

No monotone pattern. The one cell beyond 2 standard errors (NHL middle third of `n_game`) is not monotone and did not survive the walk-forward fit below.

Thirds are cut on ranks. NBA ladders rarely hold more than one side inside the band, so the low and middle thirds of NBA `rung_pos` are both rung 1 and only the high third contains second and third rungs.

### 5.3 Walk-forward logistic

Baseline: logistic refit of the mid on all earlier dates. Challenger: the same plus the log of one count feature. First six dates are training only.

| Set | Test legs | Dates | Brier mid | Brier refit | Best feature (change vs refit, SE) | Worst feature |
|---|---:|---:|---:|---:|---|---|
| NBA 80–98c | 7,342 | 11 | 0.10612 | 0.10618 | `n_lad` −0.00001 (0.00026) | `n_slate` +0.00051 (0.00045) |
| NBA 90–98c | 3,293 | 11 | 0.06917 | 0.06916 | `n_game` −0.00006 (0.00004) | `rung_pos` +0.00010 (0.00008) |
| NHL 80–98c | 747 | 8 | 0.08964 | 0.08916 | `n_slate` −0.00007 (0.00015) | `n_lad` +0.00030 (0.00016) |
| NHL 90–98c | 292 | 7 | 0.05818 | 0.05905 | none improved | `n_lad` +0.00066 (0.00024) |
| NCAAB 80–98c | 5,557 | 14 | 0.08893 | 0.08898 | `n_player` +0.00001 (0.00004) | `per_game` +0.00053 (0.00060) |
| NCAAB 90–98c | 3,493 | 14 | 0.06219 | 0.06222 | `n_slate90` +0.00002 (0.00004) | `n_lad` +0.00010 (0.00006) |
| NBA + NHL 80–98c | 8,089 | 12 | 0.10460 | 0.10468 | `n_lad` −0.00007 (0.00026) | `n_slate` +0.00017 (0.00012) |

All four features together made every set worse (NBA +0.00067, NCAAB +0.00034, NBA + NHL +0.00024). The largest gain anywhere is 0.09% of the Brier score at 1.5 standard errors. **No count feature carries information beyond the mid.**

## 6. Use C — dependence between counted sides

### 6.1 Pairs of 90–98c sides, NBA

| Pair type | Pairs | Both hit | Product of mids | Both miss | If independent | Ratio |
|---|---:|---:|---:|---:|---:|---:|
| Same ladder (two rungs, one player, one stat) | 77 | 92.2% | 87.0% | 3.90% | 0.35% | 11.1 |
| Same player, other stat or side | 4,973 | 85.0% | 85.0% | 0.93% | 0.61% | 1.52 |
| Same game, other player | 69,991 | 85.8% | 85.3% | 0.56% | 0.58% | 0.97 |
| Other game, same slate | 632,285 | 85.2% | 85.2% | 0.59% | 0.59% | 1.00 |

Pair counts are not independent observations; treat the 1.52 as suggestive (46 double misses against 30 expected).

Intra-class correlation of the residual (hit − mid), 90–98c:

| Sport | Ladder | Player or line unit | Game | Date |
|---|---:|---:|---:|---:|
| NBA | 0.72 | 0.01 (NO legs 0.09, YES legs 0.12) | 0.005 | 0.000 |
| NHL | — | — | 0.045 | −0.002 |
| NCAAB | 0.74 | 0.33 | 0.109 | 0.000 |

Reading:

- **Ladder rungs are one leg.** Counting them separately is double counting.
- **Two legs on one player share risk** (a hot or cold night moves points, threes and assists together). One unit per player is the right count of independent NBA prop legs.
- **Different players in the same NBA game are independent in outcome.** This matches Blaine's Rule 7 (no per-game cap, `preplacement_gate.py:88-91`). The reason to avoid same-game legs is payout credit (92–96% in GB-145 section 3, `all_sport_booster_universe.md:113`), not hit probability. I did not re-test RFQ credit; research workers may not send RFQs.
- **NCAAB lines are heavily dependent within a game** (0.109): spread and total rungs of one game are close to one unit.
- **Slates are independent of each other and legs across games are independent**, so cross-game stacking is as safe as the product of mids says.

### 6.2 Does de-duplicating change survival?

Pseudo-tickets drawn from each slate's graded 90–98c pool (NBA + NHL, 1,500 draws per slate and policy):

| Legs | Policy | Slates | All-hit rate (SE) | Product of mids | Product of asks | Games on ticket |
|---:|---|---:|---:|---:|---:|---:|
| 8 | Any sides | 18 | 52.4% (3.3) | 52.0% | 56.1% | 4.9 |
| 8 | One per player | 18 | 53.1% (3.6) | 51.8% | 55.9% | 5.3 |
| 8 | One per game | 12 | 53.7% (3.3) | 51.1% | 55.2% | 8.0 |
| 16 | Any sides | 17 | 29.5% (2.5) | 27.5% | 32.0% | 7.2 |
| 16 | One per player | 17 | 31.0% (3.4) | 27.2% | 31.7% | 8.2 |
| 16 | Two per game | 10 | 25.4% (1.9) | 26.1% | 30.7% | 8.0 |
| 16 | One per game | 4 | 27.5% (3.4) | 26.0% | 30.6% | 16.0 |

Policies differ by less than one standard error. Survival tracks the product of mids; the product of asks overstates it by 2.5 to 4 points. In NBA and NHL prop pools a random draw rarely picks the same player twice (3 sides per player among 200+), so de-duplication does not move survival there. It matters when a builder ranks by probability, because the top of a ranked list is dense in sibling rungs.

## 7. Placed legs by class (the series the tracker lacks)

6,178 placed legs at 80–98c. Hit minus ask, in points (date-clustered SE):

| Class | 80–89c | 90–94c | 95–98c |
|---|---|---|---|
| NO prop ceilings | +0.7 (1.0), n = 1,504 | +0.4 (0.8), n = 1,236 | −0.7 (0.7), n = 337 |
| Standard YES props (now barred) | −0.1 (1.2), n = 719 | −0.5 (1.1), n = 515 | +1.0 (1.7), n = 133 |
| `*PROT` YES floors | **−4.6 (1.1)**, n = 275, 7 dates | **−8.3 (0.7)**, n = 198, 5 dates | +1.9 (1.7), n = 58 |
| Alt-spread NO | **−5.6 (2.5)**, n = 241 | +2.4 (1.6), n = 130 | n = 14 |
| Tail-total NO | +2.1 (4.3), n = 168 | −1.9 (1.8), n = 79 | 9 of 9 |
| Total floor YES | +0.4 (3.4), n = 257 | −4.4 (3.5), n = 173 | 18 of 18 |

NO ceilings at 90–98c by sport: NBA 92.9% on 1,030 legs (ask 93.0%), NHL 93.2% on 354 (92.5%), NFL 94.2% on 189 (93.9%).

Walk-forward class shift (ask plus the prior-date class residual, shrunk with 100 pseudo-legs; 5,666 test legs on 30 dates): Brier 0.10062 at the ask, +0.00011 (SE 0.00020) with the shift. No gain overall. The one class where the shift helped was `*PROT` YES: −0.00158 (SE 0.00074) on 525 legs, but on 6 test dates.

Reading against the count table:

- The largest counted class (NO ceilings, 43%) is the best-calibrated one.
- The mandated YES class (`*PROT`, 5% of the count) ran 5 to 8 points under its ask on 5 to 7 dates. CLA-103 found standard YES props equally weak on the same dates and CLA-125 found `*PROT` books wider, so the cause is not settled. It is a watch item, not a rule.
- The parallel brief CLA-171 (its scripts folder and summary note, written while this report was in progress) measured the `*PROT` ask at about 2.3 to 3.2c above the standard twin's mid and found identical outcomes on 123 twin pairs. So part of the `*PROT` gap to its ask is a protection premium in the price, and the walk-forward shift that "helps" this class is correcting for that premium. For counting, read a `*PROT` YES floor at the standard twin's mid when one exists.
- Tail-total NO and alt-spread NO have 250 to 385 placed legs each. Their counts on Dec 26 (657 sides) rest on thin settled history.
- These are legs our builder chose, priced at the ask. They are not the quoted universe.

## 8. Real tickets: leg count against outcome

322 fully priced and graded tickets. "Predicted" is the independent-legs probability at the placement asks.

| Legs | Tickets | Mean legs | Misses expected at ask | Misses realised | Clean (realised / predicted) | At most one miss (realised / predicted) |
|---|---:|---:|---:|---:|---|---|
| ≤ 8 | 20 | 5.0 | 1.44 | 1.50 | 15.0% / 31.1% | 45.0% / 56.4% |
| 9–12 | 22 | 10.6 | 3.39 | 3.14 | 4.5% / 6.3% | 18.2% / 18.5% |
| 13–16 | 36 | 14.6 | 3.78 | 3.28 | 0% / 5.5% | 13.9% / 17.0% |
| 17–20 | 32 | 18.6 | 4.03 | 4.13 | 0% / 2.7% | 21.9% / 11.2% |
| 21–30 | 55 | 25.2 | 4.78 | 5.26 | 3.6% / 2.4% | 10.9% / 8.7% |
| 31–45 | 91 | 37.2 | 5.33 | 5.82 | 0% / 1.2% | 7.7% / 5.7% |
| 46+ | 66 | 62.8 | 6.17 | 6.58 | 0% / 0.4% | 1.5% / 2.3% |
| All | 322 | | | | 6 tickets / 13.2 | 39 tickets / 36.5 |

- Per-leg miss rate of 80–98c legs does not worsen with ticket length (10% to 13% in every bucket). Long tickets fail because they hold many legs.
- Same-game concentration did not raise the per-leg miss rate (realised over expected misses: 1.00 at two or fewer legs per game, 1.09 at 2–4, 1.01 at 4–6, 1.09 at 6+).
- A walk-forward correction (scale every leg's miss chance by the prior slates' realised-to-expected ratio) did not improve the survival forecast: Brier +0.00013 (SE 0.00027) for clean, +0.00069 (SE 0.00071) for at most one miss.
- The independent-legs forecast for "at most one miss" was close (39 against 36.5). For "clean" it was twice too high (6 against 13.2), consistent with asks overstating each leg.

**Dollars.** The file shows $490.51 staked and −$488.59 profit and loss on these tickets, but in two buckets the loss exceeds the stake (31–45 legs: $130.95 staked, −$141.78). The stake and profit fields are therefore on different bases for some tickets, probably multi-fill tickets. Treat dollar totals as indicative and use the ledger for money questions.

### 8.1 Count budget

From section 4 hit rates (NBA + NHL, width ≤ 5c):

| Band | Hit | Posted lift per leg | Miss per leg | Lift ÷ miss | Legs for an even chance of at most one miss | Legs for an even chance of clean |
|---|---:|---:|---:|---:|---:|---:|
| 80–84c | 81.2% | +21.8% | 18.8% | 1.16 | 8 | 3 |
| 85–89c | 86.7% | +14.8% | 13.3% | 1.11 | 12 | 5 |
| 90–94c | 91.6% | +8.8% | 8.4% | 1.05 | 19 | 8 |
| 95–98c | 94.4% | +3.9% | 5.6% | 0.70 | 30 | 12 |

The "even chance" columns use expected misses of 1.68 (one miss allowed, as with Protected Picks) and 0.69 (clean).

Legs needed for a posted multiple from independent legs, and survival at realised hit rates:

| Posted multiple | From 90–94c legs: legs, clean, at most one miss | From 95–98c legs: legs, clean, at most one miss |
|---|---|---|
| 2x | 8 legs, 48.7%, 85.3% | 18 legs, 35.5%, 73.3% |
| 10x | 27 legs, 9.2%, 32.1% | 60 legs, 3.2%, 14.5% |
| 100x | 54 legs, 0.8%, 5.0% | 120 legs, 0.1%, 0.8% |
| 250x | 65 legs, 0.3%, 2.3% | 144 legs, 0.03%, 0.3% |

Building a multiple out of 95–98c boosters needs more than twice the legs and survives about a third as often. At 95–98c the half-spread (about 1 point) is a quarter of the lift. NCAAB shows the same shape (lift ÷ miss 0.79 at 95–98c, 0.96 at 90–94c).

The gate already carries a related rule for NBA standard NO legs at 95c+ (`preplacement_gate.py:108`, `OOS_NBA_STD_NO_95_MIN_MID = 0.94`); I did not audit it.

## 9. Tail-total boosters: does slate size matter?

For tail totals the count is the number of games: the builder keeps one booster per game and drops games that already hold a core leg (`tail_total_boosters.py:1050-1114`; `max_boosters` defaults to none at line 1054). So the count question becomes: on slates with more games, does each tail leg hit less often, and do misses cluster?

Walk-forward prediction for each game is the hit rate of all earlier games. Rungs are the closing total plus a margin.

| Sport, rung | OOS games | Slates | Hit | Predicted | Dispersion | Largest slate-size residual (SE) |
|---|---:|---:|---:|---:|---:|---|
| NHL NO Over 9.5 (4 seasons) | 3,934 | 529 | 92.7% | 92.5% | 0.85 | +1.3 (1.1), 1–4 games |
| NHL NO Over 10.5 | 3,934 | 529 | 95.2% | 95.3% | 0.99 | −0.2 (0.7) |
| NHL YES Over 2.5 | 3,934 | 529 | 97.1% | 97.0% | 0.97 | −0.7 (0.6), 5–8 games |
| NFL NO Over close + 12 (2010+) | 4,086 | 878 | 80.5% | 80.6% | 0.82 | +1.2 (1.5) |
| NFL NO Over close + 19 | 4,086 | 878 | 90.9% | 90.7% | 0.89 | +0.7 (1.1) |
| NFL NO Over close + 24 | 4,086 | 878 | 95.0% | 95.2% | 0.96 | −0.5 (2.1) |
| MLB NO Over close + 5.5 (2021–25) | 9,448 | 749 | 86.4% | 86.2% | 1.00 | +2.0 (1.5), 1–8 games |
| MLB NO Over close + 7.5 | 9,448 | 749 | 92.7% | 92.5% | 1.06 | +0.8 (0.5) |
| NCAAB NO Over close + 25.5 (2026-27) | 1,933 | 46 | 93.4% | 93.8% | 1.25 | −3.0 (2.2), 1–20 games |
| NBA NO Over close + 25.5 (2026-27) | 237 | 35 | 93.7% | 92.9% | 1.06 | +1.9 (2.3) |
| NCAAF NO Over close + 24 (2026) | 231 | 24 | 96.5% | 93.5% | 2.72 | inconclusive |

A slate-size-specific rate never beat the pooled rate in NHL, NFL or MLB (Brier differences +0.00001 to +0.00008, all in the wrong direction).

**A false signal worth recording.** Inside 2026-27 alone, NHL NO Over 9.5 on slates of nine or more games hit 89.9% against 93.3% predicted (−3.4 points, SE 1.3), and every such leg hit on only 18% of those slates against 45% expected. Over four seasons the same bucket is 92.5% against 92.5%. Do not build a "big slate" veto from this season.

NHL season rates of totals of ten or more: 7.6%, 7.4%, 7.1%, 7.7% (2023-24 to 2026-27).

Capacity that follows: with one unit per game, every NHL NO Over 9.5 on a nine-game slate all hit on 36% of slates (41% expected). Stacking the whole slate is a coin flip at best. NCAAF has 311 games from late October only and three large Saturdays; I could not test it properly.

## 10. Dabble 16-leg slips

Kalshi booster counts do not exist for Dabble, so the test is whether concentration counts inside a slip matter.

54 graded 16-leg slips: mean 10.5 hits (engine expected 10.2), best 15, none at 16, 7 at 14 or more.

| Distinct games on the slip | Slips | Mean hits | Expected | Share with 14+ |
|---|---:|---:|---:|---:|
| 4 or fewer | 8 | 10.9 | 9.3 | 12.5% |
| 5–7 | 11 | 8.8 | 9.7 | 0% |
| 8 or more | 35 | 10.9 | 10.5 | 17.1% |

Per-leg residuals by number of same-game legs on the slip ranged from −1.1 to +6.1 points with standard errors of 3.4 to 6.3. Nothing here. One slip repeated a player.

The useful number is the per-leg rate: slip legs hit about 65%. Sixteen of sixteen needs legs near 96% each for an even chance. The count budget in section 8.1 applies; the booster table does not.

## 11. Dec 26 after the snapshot

Forty Kalshi combo tickets carry the Dec 26 slate date in `data/real_kalshi_combos.jsonl`. Five were fully graded by 11:12 PM PT. Partly graded tickets are biased (a NO leg finalises early only when it misses), so I used only the five.

| Ticket | Placed (PT) | Legs | In 80–98c | Under 80c | Wider than 5c | `*PROT` | Games | Misses (expected at ask) | Result |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| D26_COS089_10 | 9:17 AM | 10 | 10 | 0 | 0 | 0 | 5 | 0 (0.80) | +$5.45 on $5.00 |
| D26_80_250X | 9:19 AM | 27 | 23 | 4 | 0 | 0 | 8 | 4 (4.98) | +$3.28 on $4.93 despite 4 misses (presumably a cash-out; not verified) |
| D26LATE_PROT_250X | 8:08 PM | 15 | 10 | 5 | 2 | 8 | 4 | 3 (2.58) | −$5.00 |
| D26LATE_PROT_500X | 8:08 PM | 21 | 13 | 8 | 3 | 12 | 4 | 4 (3.59) | −$5.00 |
| D26LATE_PROT_100X | 8:15 PM | 16 | 11 | 5 | 3 | 8 | 4 | 4 (2.79) | −$5.00 |

89 leg slots, 15 misses, 14.7 expected at the ask. This is five tickets and proves nothing by itself. It shows the same picture as section 8: the ten-leg ticket inside the band on five games cashed; the late tickets held legs outside the band, legs wider than 5c and only four games.

### 11.1 Leg-level holdout for the same slate

CLA-171 saved the graded legs of all Dec 26 tickets (`CLA-171_scripts/dec26_legs.jsonl`, 465 legs, graded to 10:25 PM PT). 392 are unique priced legs. This slate is later than every panel used above and is the slate the count table describes.

| Group, ask 80–98c | Legs | Hit | Mean ask | Misses | Expected at ask |
|---|---:|---:|---:|---:|---:|
| All in-band legs | 330 | 85.8% | 89.0% | 47 | 36.2 |
| `*PROT` YES floors | 181 | 84.0% | 90.0% | 29 | 18.2 |
| NO prop ceilings | 85 | 89.4% | 88.2% | 9 | 10.0 |
| Standard YES props | 24 | 83.3% | 86.6% | 4 | 3.2 |
| Spread NO | 14 | 78.6% | 86.0% | 3 | 2.0 |
| Tail-total NO | 13 | 100% | 90.1% | 0 | 1.3 |
| Total YES | 12 | 83.3% | 88.1% | 2 | 1.4 |

Counts on this slate: 330 in-band legs, 272 ladders, 156 units, 24 games. Ninety-one units carried two or more in-band legs (265 legs). Among the 320 same-unit pairs, both legs missed 17 times; 4.0 would be expected if the legs were independent at their asks. Eight units produced two or more misses each.

One slate, so no error bars. It agrees with the walk-forward panels on three points: NO ceilings held their price, `*PROT` YES floors ran under their ask, and legs stacked on one player or one line family failed together.

## 12. Verdicts, spec and promotion criteria

### 12.1 Verdicts

| Item | Verdict | Basis |
|---|---|---|
| Counts as a feature for leg probability (per game, player, ladder, slate, rung position) | **Reject** | Section 5: no Brier gain in any sport |
| Slate size as a veto or tilt for tail totals | **Reject** | Section 9: null over 4 NHL seasons, NFL 2010+, MLB 2021–25 |
| Raw count table as ticket capacity | **Reject as tabulated** | Sections 3 and 6: 26% of raw sides are independent units; in-play and pre-game mixed |
| Width rule in the definition | **Confirmed; count at 4c, read at the mid** | Section 4 |
| Size ≥ 5 | **Not tested** | No size data |
| De-duplicated, state-stamped inventory | **Shadow** | Section 12.3 |
| Ticket count budget telemetry | **Shadow** | Sections 8 and 12.3 |
| One unit per player per ticket | **Shadow advisory** | Section 6.1: ratio 1.52, not yet clustered or held out |
| Prior-date shift for `*PROT` YES floors | **Shadow, not a rule** | Section 7: 6 test dates |
| 95–98c boosters | **No rule; report lift ÷ miss in the audit** | Section 8.1 |

Impact on the brief's priorities:

- **90%+ legs:** hit rate and calibration unchanged by any count; the mid is already calibrated.
- **Protected floors:** the count is small (97 sides, 37 at 90%+ on Dec 26) and the class runs under its ask. Counts cannot fix that.
- **NO ceilings:** the largest and best-calibrated class; the count overstates independent legs about threefold at 90%+.
- **Tail-total boosters:** one unit per game; slate size does not change the hit rate.
- **Dabble 16:** not applicable beyond the count budget.
- **Multiplier efficiency:** prefer 85–94c independent legs to 95–98c legs for the same multiple.
- **Auditing:** add the two shadow outputs below to the pre-bet and post-mortem views.

### 12.2 Thresholds

| Parameter | Value | Source |
|---|---|---|
| Ask band | 0.80 to 0.98 | GB-145 definition |
| Width cap | 0.04 | `preplacement_gate.py:107`; section 4.3 |
| Minimum size | 5 contracts, flagged "not checked" when absent | GB-145; untested |
| Counting probability | mid = (ask + bid) ÷ 2 | Section 4.4 |
| Unit, player props | game + player | Section 6.1 |
| Unit, game lines | game + line family | Section 6.1 (NCAAB 0.109 within game) |
| State | `pre` or `live`, counted apart | Section 3.2 |
| YES player prop | `*PROT` series only | Standing rule |
| Advisory: expected misses, one miss allowed | above 1.68 | Section 8.1 |
| Advisory: expected misses, clean ticket | above 0.69 | Section 8.1 |

### 12.3 Prototype and shadow schema

`research/claude_architect/reports/CLA-172_scripts/cla172_booster_inventory.py` — executed in this session: `--selftest` prints `SELFTEST PASS`; `--replay` wrote 161 rows to `shadow_inventory_replay.jsonl`.

Core logic:

```
vet(quote):
    parse ticker -> series, sport, base stat, prot flag, game, unit, ladder
    reject if: sport not core | no two-sided quote | ask outside 0.80..0.98
               | ask - bid > 0.04 | size < 5 | NO on a YES-only series
               | YES player prop on a non-PROT series | NO side of a PROT market
    class = PROT_FLOOR_YES | PROP_CEILING_NO | TAIL_TOTAL_NO | TOTAL_FLOOR_YES
            | ALT_SPREAD_NO | SPREAD_YES | OTHER_LINE
    mid = (ask + bid) / 2

inventory(quotes, asof):            # one row per sport x state x class
    raw_sides_80/90/95   = sides in the price band, before any rule
    eligible_sides       = sides passing vet
    units                = distinct units among eligible sides (best side = highest mid)
    games                = distinct games among units
    exp_miss_mid/ask     = sum of (1 - mid), sum of (1 - ask) over eligible sides
    log_capacity_units   = sum over units of ln(1 / ask of best side)

ticket_count_budget(legs, allowed_misses):
    p_i = mid of leg i
    exp_miss = sum(1 - p_i)
    p_clean, p_within_allowed = Poisson-binomial over p_i
    same_player_extra_legs, same_ladder_extra_legs, max_legs_per_game
    advisories as in 12.2; rule_blocks only for standing rules
```

Shadow row, inventory (`cla172_booster_inventory_v1`):

| Field | Type | Meaning |
|---|---|---|
| `asof` | string | Snapshot time, PT |
| `sport`, `state`, `cls` | string | Core sport; `pre` or `live`; class |
| `raw_sides_80`, `raw_sides_90`, `raw_sides_95` | int | The GB-145 style counts |
| `eligible_sides`, `eligible_sides_90` | int | After rules and the 4c cap |
| `ladders`, `units`, `games` | int | De-duplicated counts |
| `exp_miss_ask`, `exp_miss_mid` | float | Expected misses among eligible sides |
| `unit_mean_mid` | float | Mean mid of the best side per unit |
| `log_capacity_units`, `log_capacity_games` | float | Log of the multiple available from one leg per unit, per game |
| `size_checked` | bool | False when any quote lacked size |
| `kalshi_parlay_eligible` | bool | False for NCAAB |
| `rejected` | object | Count by rejection reason |
| `graded_sides`, `realised_miss` | int | Filled by the grader after settlement |

Shadow row, ticket (`cla172_ticket_count_budget_v1`): `n_legs`, `n_band`, `units`, `games`, `max_legs_per_game`, `same_player_extra_legs`, `same_ladder_extra_legs`, `exp_miss_mid`, `p_clean`, `p_within_allowed`, `posted_mult_at_ask`, `rule_blocks`, `advisories`; after settlement add `misses` and `won`.

Replay over the tracker (all slates):

| Sport, class | Raw sides | Eligible | Units | Graded | Misses | Expected at mid | Expected at ask |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA NO ceilings | 6,898 | 6,506 | 1,555 | 5,966 | 718 | 700.5 | 650.1 |
| NBA standard YES props | 3,446 | 0 (rule) | 0 | | | | |
| NHL NO ceilings | 1,644 | 1,606 | 1,578 | 1,405 | 156 | 179.3 | 167.2 |
| NHL standard YES props | 14 | 0 (rule) | 0 | | | | |
| NCAAB alt-spread NO | 3,396 | 3,132 | 664 | 3,132 | 284 | 278.9 | 248.9 |
| NCAAB tail-total NO | 2,552 | 2,064 | 626 | 2,064 | 213 | 239.6 | 213.7 |
| NCAAB total floor YES | 2,668 | 2,230 | 652 | 2,230 | 283 | 260.1 | 233.0 |
| NCAAB spread YES | 595 | 483 | 217 | 483 | 37 | 45.9 | 41.6 |
| NCAAB moneyline YES | 193 | 193 | 193 | 193 | 20 | 19.2 | 18.2 |
| All | 21,406 | 16,214 | 5,485 | | | | |

Where it would attach (not edited): the tail-total selector already enforces one booster per game (`tail_total_boosters.py:1099-1112`); the gate has per-game telemetry (`preplacement_gate.py:804-822`) and, as far as a search for `per_player`, `same_player` and `legs_per_player` shows, no per-player check. The ticket budget row belongs beside the gate's `legs_per_game` metric and in the pre-bet audit output. Line numbers refer to the committed state at 1:11 AM PT Dec 27 (no uncommitted change in either file; 4,060 and 1,281 lines).

### 12.4 Promotion criteria

| Output | Promote from shadow to audit display when | Promote to an enforced rule when |
|---|---|---|
| Inventory | 20 graded slates logged; for every sport-class with 300+ graded eligible sides, realised misses within 10% of `exp_miss_mid` and slate dispersion under 1.5; quotes carry size and game state | Not proposed: it is a count, not a gate |
| Ticket count budget | 150 graded tickets on 20+ slates; `p_within_allowed` within 5 points of realised in each fifth of predictions | Its Brier score beats the product-of-asks forecast by 2 date-clustered standard errors on those tickets; then a ceiling on expected misses can be proposed to Blaine |
| One unit per player | 2,000+ new same-player pairs after Dec 26; both-miss ratio at least 1.3 with a date-clustered lower bound above 1.0 | Same test passes on two separate months |
| `*PROT` YES shift | 15+ dates and 1,000+ legs | Brier gain of 0.001 or more at 2 standard errors, and the cause separated from the Dec 21–25 slates |
| Count features | Closed. Re-open only with new inputs: displayed size or depth, or the full quoted universe instead of model-supported legs | |

## 13. Not verified, and files

**Not verified**

- Displayed size ≥ 5: no data.
- In-play share of the Dec 26 snapshot: inferred from tracker tip times; the snapshot table has no market status.
- Whether the NO side of a `*PROT` market is economically the same as the standard NO: not checked against Kalshi rules.
- RFQ credit by leg type: taken from GB-145 section 3, not re-measured.
- NFL, NCAAF and MLB have no quote panel on disk; their classes rest on placed legs and on closing-line proxy rungs. MLB has no Kalshi legs at all (off season).
- `*PROT` series are absent from the tracker; their numbers come from placed legs on 5 to 7 dates.
- Ticket dollar fields are on mixed bases.
- Dec 26 tracker legs are ungraded; 35 of 40 Dec 26 tickets were not fully graded.
- A sibling brief (CLA-171) ran at the same time. I used its Dec 26 holdout file and its summary note; I did not read its report or re-derive its twin-quote numbers.
- `research/preflight/prebet_audit.py` was not opened in this run.

**Files written** (all under `research/claude_architect/reports/CLA-172_scripts/`)

| File | Content |
|---|---|
| `build_panel.py`, `panel.jsonl` | Last pre-tip quote per tracker leg with player, game, bid, ask, result (32,773 rows) |
| `analysis.py` | Sections A–H: slate counts, definition reliability, count features, clustering, pseudo-tickets, placed legs, tickets, tail totals |
| `analysis2.py` | Sections I–P: snapshot reconciliation, ticket survival, tail totals by slate size, Dabble, Dec 26 tickets, retention |
| `analysis3.py`, `analysis4.py`, `analysis5.py` | Dispersion and game-state checks; NCAAF; Dec 26 leg-level holdout |
| `cla172_booster_inventory.py` | Prototype with self-test and replay |
| `shadow_inventory_replay.jsonl` | 161 shadow rows with realised misses |
| `A_slate_counts.csv`, `C_slate_expected_vs_realised.csv`, `F_placed_booster_legs.jsonl`, `G_tickets.csv`, `J_tickets_survival.csv` | Tables behind sections 3, 4, 7, 8 |

Re-run: `python3 build_panel.py`, then `python3 analysis.py`, `python3 analysis2.py`, `python3 analysis3.py`, `python3 analysis4.py`, `python3 analysis5.py`, each by full path from the repo root.
