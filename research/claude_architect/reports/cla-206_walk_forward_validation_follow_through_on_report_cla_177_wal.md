# CLA-206 — Follow-through on CLA-177: replaying its shadow rules on real tickets through Dec 26

Worker 6, 2026-12-27. Research only: no orders, no RFQs, no database opened, no production file edited, nothing committed.

**What this brief is.** CLA-177 tested the six GB-145 "Findings" (combo multiplier credit, same-game haircut, maker and tick effects) and ended with eight shadow rules, R1 to R8, each with a promotion test that it said "cannot be met from history alone". This report follows through on that list. It does three things CLA-177 did not:

1. folds Dec 26 (the discovery day, graded after CLA-177's main panel was built) into the walk-forward as a test day;
2. replays each shadow rule on real fills to see what it would have flagged, what those legs did, and whether its promotion test can be passed or failed at all;
3. uses two larger extracts where the CLA-177 samples were thin: 25,712 quoted Kalshi legs for the 98.5¢ cap and 893 graded Dabble legs for same-event dependence.

---

## 0. Bottom line

**Verdict: REJECT again as a hit-rate or calibration feature. PROMOTE one rule (the 98.5¢ cap, for surplus legs) to a hard gate. Replace two rules that do not work as written (R1, R2) with one that does ("trim to rung", shadow). Respecify two (R4, R5). Kill one (R8).**

No new data has arrived since CLA-177: the ticket ledger was last written at 11:12 PM PT on Dec 26, there is no RFQ round after GB-145, and no `cla177_combo_shadow` log was found under `research/` (the schema name appears only in the CLA-177 report). Every result below is a replay on tickets placed before the rules were written.

| CLA-177 rule | What the replay found | Verdict here |
|---|---|---|
| R1 zone break-even (`p_hit < ask^slope` on an add-on leg) | The test is true for every leg. On 17,493 tightly quoted legs the mid was at or above the ask on none, so no leg can pass at any slope. Its promotion test ("flagged legs hit 2 points under `need_hit`") is passed automatically by any calibrated leg. | **Withdraw as written.** Replace with R1′ |
| R2 sub-tick add-on | Applied leg by leg it flags 1,677 of 6,950 legs on real fills (24%), and 796 of 819 on tickets above 3,000x posted. Dropping them all would more than halve the payout on the median affected ticket. It only means something for the marginal leg past the rung. | **Fold into R1′** |
| **R1′ trim to rung (new)** | Of 116 real fills with a usable rung target, 60 (52%) came in 5% or more above the rung and only 15 (13%) within 5% of it. Trimming the surplus legs on the 51 tickets where a whole leg fits: 224 legs dropped (median 3 per ticket, mean ask 91.5¢, they hit 89.7%), median win chance up 1.33x on those tickets, expected wins up 12% across the 116. **No losing ticket would have been saved** (every trimmed ticket also missed a kept leg). | **Shadow.** Cheap hygiene, not a hit-rate gain |
| R3 cap on legs at 98.5¢+ | 783 quoted legs at 98.5¢+ hit 97.6% (19 misses) against the 99.2–99.8% they need; the same in both halves of December (97.5%, 97.8%). 64 placed legs hit 95.3% (3 misses). | **Promote to a hard gate for surplus legs**; warning for core legs |
| R4 same-game surcharge detector (bracketed re-quote) | CLA-177's base-drift rule (under 1%) alone would have thrown out 18 of the 24 in-scope GB-145 observations, including all 8 same-game ones; its 30-second rule would have thrown out all 24. A same-second ratio separates the classes better: 1 of 16 independent legs above the 0.03 threshold against 7 of 8 same-game. | **Respecify** (§5.4) |
| R5 quote sanity | The "fewer than 2 quotes" clause fires on 202 of 219 test fills because the ledger usually logs only the accepted quote. The residual clause alone fires on 32 (15%). The promotion bar (error at or under 0.30) sits on the historical value: 0.325 in Dec 2–12, 0.290 in Dec 16–26. | **Respecify** (§5.5) |
| R6 legs-per-game term | No new priced tickets. | Unchanged (shadow) |
| R7 pool exclusions | NCAAB game totals quoted at 98.5¢+ hit 93.8% (160 legs, 10 misses). | Keep |
| R8 stage telemetry (first-or-solo against added, 90¢+) | Through Dec 26 the gap outside `*PROT` is −0.1 points (SE 0.7), positive on 13 of 27 days. Inside `*PROT` it is +3.4 (SE 1.6) but falls to +1.5 (SE 2.0) inside the 90–95¢ band and reverses on unique legs. A stage offset does not improve the walk-forward Brier score, including on Dec 26 itself. | **Kill as a rule candidate**; keep the column in the log |

Hit rate and calibration by the segments the brief names (unique settled legs from real tickets, Oct 21 – Dec 26, ask 90¢ or higher):

| Segment | Legs | Mean ask | Hit | Misses | Hit − ask (date-clustered SE) | Walk-forward Brier: ask / best offset |
|---|---|---|---|---|---|---|
| All 90¢+ legs | 3,183 | 93.0 | 92.5 | 238 | −0.4 (0.5) | 0.06922 / 0.06899 |
| NO ceilings (player prop NO), NBA / NHL / NFL | 1,081 / 378 / 191 | 93.1 / 92.4 / 93.9 | 93.2 / 93.9 / 93.7 | 73 / 23 / 12 | +0.2 (0.7) / +1.5 (1.4) / −0.1 (2.6) | 0.06101 / 0.06102 |
| Protected floors (`*PROT` YES), NBA / NFL | 351 / 25 | 93.5 / 93.7 | 89.5 / 88.0 | 37 / 3 | −4.1 (0.8) / −5.7 (9.3) | 0.09486 / 0.09362 |
| Unprotected YES floors, NBA | 651 | 92.8 | 92.3 | 50 | −0.5 (0.9) | 0.07133 / 0.07137 |
| Tail totals (game totals; NBA, NHL, NFL, NCAAF) | 89 | 92.4 | 94.4 | 5 | +2.0 (1.8) | — |
| All team-level boosters, same four sports | 212 | 92.4 | 93.4 | 14 | +0.9 (1.5) | — |
| NCAAB game totals | 135 | 92.4 | 85.2 | 20 | −7.2 (2.7) | — |

Leg counts are all unique legs; the Brier columns are on the 3,083 of them that fall on walk-forward test dates (the first five dates are training only).

Nothing in the GB-145 findings or in the CLA-177 rules moves any of these rows. The one place a learned offset helps is `*PROT` YES, and what helps there is the price band, not the stacking position: `*PROT` floors at 95¢+ hit 114 of 117 (97.4%), at 90–95¢ they hit 222 of 259 (85.7%). On Dec 26, which no earlier report used for that rule, the 95¢+ floors went 49 of 51 and the 90–95¢ floors 57 of 63.

**What to do with it.** Change four lines of the CLA-177 shadow spec before anyone wires it (§5): swap R1 and R2 for the trim, make R3 a gate on surplus legs, change the R4 estimator, and drop the quote-count clause from R5. Expect the trim to raise win chance by about a third on roughly four tickets in ten and to change no realized result in any sample we can collect this season; its value is that it costs nothing.

---

## 1. Scope, data, method, limits

### 1.1 Scope and standing rules

Six core sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB); the EPL legs in the GB-145 files are left out. MLB has no priced settled combo leg on disk. Protected Picks stays on for every Kalshi parlay and `*PROT` stays mandatory on every YES player prop; no rule here drops either. Dabble slips stay at exactly 16 legs. Where a rule needs a replacement leg it is a different player or game, never a tighter rung on the same player. Stakes are in dollars.

NCAAB appears in the historical tickets and is reported. As in CLA-177, it stays out of the Kalshi add-on pool; that still needs one line from Blaine.

### 1.2 Data

| Panel | Rows | Dates | Source |
|---|---|---|---|
| Ticket-leg panel | 14,675 priced, graded ticket-leg rows on 416 tickets; 8,062 unique leg-sides | 47 dates, Oct 21 – Dec 26 | `CLA-206_scripts/tl2.jsonl`, built from `CLA-175_scripts/tl.jsonl` |
| Pricing panel | 344 core-sport tickets with every leg ask known; 219 test fills | 21 days; test days Dec 2 – Dec 26 | `CLA-079_scripts/obs.jsonl` |
| Fills with every leg priced and graded | 197 fills, 6,950 legs | 21 days | join of the two above (`replay.jsonl`) |
| Fills with a logged rung target | 151; 116 with posted multiple at or above the target | 15 days, Dec 3 – Dec 26 | `replay_wf.jsonl` |
| Quoted-leg panel | 25,712 legs with ask, mid and outcome (NBA 11,914; NCAAB 11,919; NHL 1,879) | 20 dates, Dec 3 – Dec 25 | `CLA-103_scripts/panel_trk.jsonl` |
| GB-145 discovery sample | 24 in-scope variants priced by the reference maker (16 independent, 8 same-game) | Dec 26, 5:06–5:19 PM PT | `CLA-076_scripts/rfq_flat.jsonl`, `var_maker.jsonl` |
| Dabble | 893 graded legs with an engine probability (NBA 441, NHL 412, NFL 40) | 38 dates | `CLA-088_scripts/legs_u.jsonl` |

The ticket-leg panel is CLA-177's panel plus Dec 26 (393 unique legs on that date).

### 1.3 Method

- **Chronological walk-forward.** Anything fitted uses earlier dates only: the price-curve slopes are refit for each test day on the days before it, calibration offsets are `Σ(hit − ask) / (n + 200)` over earlier dates, and the first five dates are training only. Rules with fixed numbers (the 98.5¢ cap, the 0.03 surcharge threshold, the sub-tick formula) need no fit, so every date tests them.
- **Information timing.** Every input to a rule is known before placement: leg asks, the ticket's own quote, the rung target, earlier settled legs. Outcomes are used only for scoring.
- **Errors.** Standard errors are clustered by game date.
- **Tools.** The runner refuses Python and DuckDB. Every number comes from single-line `jq` programs (`CLA-206_scripts/README.md`). The Python in §5.6 was not executed.

### 1.4 Limits

1. **Still no forward test.** All tickets pre-date the rules. The first forward evidence will be the shadow log.
2. **The trim is a prediction, not an observation.** It assumes a re-quote of the shorter ticket lands on the walk-forward curve with the same residual the full ticket had. No re-quote of a trimmed ticket exists on disk.
3. **Rung labels are imperfect.** 35 of 151 fills carry a target above their own posted multiple (Dec 3 letter-tagged tickets, for example target 100 at 68x posted). They are excluded from the rung tables and cannot be trimmed, so they do not affect the trim results.
4. **Curve knots** (20x, 300x, 3,000x) were chosen on the full sample in CLA-079; only the slopes are walk-forward.
5. **The quoted-leg panel is quoted, not placed**, and half of it is NCAAB. Results are split by sport where that matters.
6. **Ticket-level outcomes are nearly uninformative.** The 197 priced fills won twice. Rules are scored on legs, on expected wins at the asks, and on whether they fire sensibly.
7. The Dabble table uses the engine's probability, not Dabble's implied price, so a shared model bias on a date shows up as correlation between unrelated events.

---

## 2. Hit rate and calibration with Dec 26 folded in

### 2.1 Bucket tables by segment and ask band

Unique legs (earliest ticket per leg-side), Oct 21 – Dec 26. Cells: legs, mean ask → hit, hit − ask in points (date-clustered SE), Brier score of the ask.

| Ask band | NO ceilings | `*PROT` YES floors | Unprotected YES floors | Team-level, five sports | Team-level, NCAAB |
|---|---|---|---|---|---|
| Under 85¢ | 949, 77.4 → 77.1, −0.2 (1.5), 0.172 | 204, 79.4 → 68.6, **−10.8 (2.3)**, 0.216 | 808, 72.3 → 72.5, +0.2 (1.5), 0.191 | 561, 75.8 → 76.1, +0.3 (2.7), 0.182 | 226, 75.0 → 69.9, −5.1 (5.3), 0.210 |
| 85–90¢ | 1,060, 87.2 → 88.2, +1.0 (0.9), 0.104 | 214, 87.1 → 83.2, **−3.9 (1.5)**, 0.141 | 454, 87.1 → 88.3, +1.2 (1.9), 0.103 | 226, 87.2 → 88.5, +1.2 (1.9), 0.101 | 177, 87.4 → 85.9, −1.5 (2.4), 0.121 |
| 90–93¢ | 759, 91.0 → 92.1, +1.1 (1.0), 0.073 | 157, 91.1 → 86.6, −4.5 (2.6), 0.118 | 330, 91.0 → 91.2, +0.2 (1.5), 0.080 | 111, 91.1 → 91.9, +0.8 (2.1), 0.075 | 136, 91.0 → 89.7, −1.3 (1.4), 0.093 |
| 93–95¢ | 526, 93.5 → 93.5, 0.0 (0.8), 0.060 | 102, 93.5 → 84.3, **−9.2 (3.4)**, 0.140 | 191, 93.5 → 92.1, −1.4 (1.4), 0.073 | 77, 93.4 → 93.5, +0.2 (2.5), 0.061 | 111, 93.5 → 91.0, −2.6 (2.2), 0.082 |
| 95–97¢ | 191, 95.5 → 96.3, +0.9 (1.2), 0.036 | 52, 95.5 → 94.2, −1.2 (3.0), 0.054 | 100, 95.4 → 98.0, +2.6 (1.5), 0.021 | 17, 95.4 → 100 | 24, 95.3 → 95.8, +0.5 (5.0), 0.040 |
| 97¢ and up | 174, 97.6 → 96.0, −1.7 (1.2), 0.038 | 65, 98.0 → 100, no miss | 47, 97.7 → 89.4, **−8.3 (2.8)**, 0.103 | 7, 97.0 → 100 | 6, 97.3 → 100 |

Tail totals alone (game totals, five sports): under 85¢ 183 legs, −2.0 (4.6); 85–90¢ 93 legs, 87.1 → 93.5, +6.5 (2.1); 90–93¢ 51 legs, +0.9 (3.3); 93–95¢ 30 legs, +3.2 (3.6); 95–97¢ 8 legs, no miss.

Reading:

- NO ceilings and five-sport team-level legs sit within about one point of the ask in every band from 85¢ to 97¢. That is unchanged from CLA-177.
- `*PROT` YES floors are under their ask in every band below 95¢ and fine at 95¢ and above.
- Unprotected YES props at 97¢+ missed 5 of 47. They are barred by the standing `*PROT` rule anyway.
- The 85–90¢ tail totals ran 6.5 points over their ask on 93 legs across 15 dates. That is the only positive cell worth a note; it is one cell of thirty, so it is logged as a lead, not a finding.

### 2.2 Class by sport at 90¢+

| Class | Sport | Legs | Dates | Mean ask | Hit | Misses | Hit − ask (SE) |
|---|---|---|---|---|---|---|---|
| NO ceiling | NBA | 1,081 | 22 | 93.1 | 93.2 | 73 | +0.2 (0.7) |
| NO ceiling | NHL | 378 | 15 | 92.4 | 93.9 | 23 | +1.5 (1.4) |
| NO ceiling | NFL | 191 | 6 | 93.9 | 93.7 | 12 | −0.1 (2.6) |
| YES floor, unprotected | NBA | 651 | 32 | 92.8 | 92.3 | 50 | −0.5 (0.9) |
| `*PROT` YES floor | NBA | 351 | 6 | 93.5 | 89.5 | 37 | −4.1 (0.8) |
| `*PROT` YES floor | NFL | 25 | 3 | 93.7 | 88.0 | 3 | −5.7 (9.3) |
| Game total | NBA | 42 | 11 | 92.4 | 95.2 | 2 | +2.8 (2.2) |
| Game total | NHL | 30 | 10 | 92.4 | 93.3 | 2 | +0.9 (4.3) |
| Game total | NCAAF | 13 | 4 | 92.4 | 92.3 | 1 | −0.1 (7.5) |
| Game total | NFL | 4 | 3 | 91.3 | 100 | 0 | |
| Game total | NCAAB | 135 | 9 | 92.4 | 85.2 | 20 | −7.2 (2.7) |
| Spread | NBA | 23 | 9 | 92.3 | 95.7 | 1 | +3.3 (4.8) |
| Spread | NHL | 14 | 7 | 92.9 | 92.9 | 1 | 0.0 (6.3) |
| Spread | NCAAF | 8 | 2 | 90.5 | 62.5 | 3 | −28 (16) |
| Spread | NCAAB | 119 | 10 | 92.7 | 96.6 | 4 | +3.9 (1.5) |
| Team total | NBA | 54 | 10 | 92.6 | 94.4 | 3 | +1.9 (4.4) |
| Team total | NCAAF | 10 | 3 | 91.7 | 90.0 | 1 | −1.7 (12.8) |

Small cells not listed: NFL unprotected YES 16 (1 miss), NFL spreads 2, NFL team totals 5, NHL team total 1, moneylines 29 (1 miss, NCAAB). Adding Dec 26 raised the five-sport team-level count from 194 to 212 with no new miss. It is still far short of the 1,075 legs CLA-177 set for calling that class certified.

### 2.3 R8: does the highest-ask leg of each game hit better?

CLA-177 logged one day (Dec 26) on which first-or-solo legs at 90¢+ went unbeaten while added same-game legs missed 14 times, and asked for telemetry. With Dec 26 in the panel (rows unique by leg and stage group; "days" are dates with at least five legs in each group):

| Legs at 90¢+ | First or solo: n, hit − ask | Added: n, hit − ask | Gap (SE) | Days with a positive gap |
|---|---|---|---|---|
| All | 1,298, 0.0 | 2,221, −0.6 | +0.5 (0.8) | 15 of 27 |
| Not `*PROT` | 1,154, +0.2 | 1,894, +0.3 | −0.1 (0.7) | 13 of 27 |
| Not `*PROT`, NCAAB excluded | 904, +0.9 | 1,851, +0.1 | +0.8 (0.7) | 14 of 27 |
| Not `*PROT`, 90–95¢ only | 876, +0.3 | 1,542, +0.3 | −0.1 (0.9) | 10 of 22 |
| NO ceilings | 566, +1.5 | 1,249, 0.0 | +1.5 (0.9) | 10 of 19 |
| Unprotected YES floors | 223, −1.2 | 489, +0.5 | −1.7 (1.7) | 5 of 16 |
| Team-level, five sports | 115, +1.8 | 113, 0.0 | +1.8 (3.5) | 1 of 5 |
| `*PROT` YES | 144, −2.0 | 327, −5.4 | +3.4 (1.6) | 4 of 4 |
| `*PROT` YES, 90–95¢ only | 83, −5.8 | 241, −7.2 | +1.5 (2.0) | 3 of 4 |
| Before Dec 26, all | 1,230, −0.4 | 2,081, −0.5 | +0.1 (0.7) | 14 of 26 |
| Dec 26 only | 68, no miss | 140, 11 misses | +8.4 | 1 of 1 |

- Outside `*PROT` there is no gap: −0.1 points, positive on half the days.
- Inside `*PROT` the raw gap is 3.4 points and positive on all four days with data. It is a price-band effect. First-or-solo `*PROT` legs are 42% at 95¢+ (61 of 144); added legs are 26% (86 of 327). Inside the 90–95¢ band the gap is 1.5 points (SE 2.0). On unique legs (stage taken from the earliest ticket) it reverses in that band: first-or-solo 45 of 54 (83.3% against 92.7¢), added 177 of 205 (86.3% against 91.9¢). At 95¢+ it is 50 of 50 against 64 of 67.
- Dec 26 remains the only day with a large gap. Twenty-six earlier days average +0.1.

So the Dec 26 pattern was a mix of one good day for high-ask legs and the known weakness of `*PROT` floors under 95¢. A "one leg per game" or "highest-ask leg only" rule would not have selected better legs in any segment.

### 2.4 Walk-forward Brier scores

7,675 test legs on 42 test dates; offsets fit on earlier dates only.

| Test set | Legs | Ask | Hit | Brier: ask | + class × sport | + stage | + class × stage |
|---|---|---|---|---|---|---|---|
| All | 7,675 | 85.8 | 85.3 | 0.11801 | 0.11803 | 0.11808 | 0.11792 |
| 90¢+ | 3,083 | 93.0 | 92.5 | 0.06922 | 0.06911 | 0.06924 | 0.06899 |
| 90¢+ NO ceilings | 1,632 | 93.0 | 93.4 | 0.06101 | 0.06117 | 0.06102 | 0.06106 |
| 90¢+ `*PROT` YES | 376 | 93.6 | 89.4 | 0.09486 | 0.09372 | 0.09472 | 0.09362 |
| 90¢+ unprotected YES | 594 | 92.8 | 92.3 | 0.07133 | 0.07162 | 0.07137 | 0.07144 |
| 90¢+ game totals (NCAAB included) | 217 | 92.4 | 88.5 | 0.10291 | 0.10162 | 0.10349 | 0.10133 |
| 90¢+ spreads | 166 | 92.5 | 94.6 | 0.05207 | 0.05156 | 0.05193 | 0.05189 |
| 90¢+ team totals | 70 | 92.7 | 94.3 | 0.05394 | 0.05430 | 0.05392 | 0.05381 |
| Dec 26, all | 393 | 87.8 | 85.8 | 0.11691 | 0.11619 | 0.11670 | 0.11652 |
| Dec 26, 90¢+ | 184 | 93.3 | 94.6 | 0.05179 | 0.05190 | 0.05175 | 0.05195 |

A stage offset alone changes nothing (0.06924 against 0.06922 at 90¢+). The class offsets gain about 0.0001–0.0002, all of it from `*PROT` YES and NCAAB game totals, which earlier reports already flag. On Dec 26, the day that prompted R8, no offset beat the raw ask at 90¢+. The ask remains the best available probability, as CLA-177 concluded.

### 2.5 Protected floors by band, before and on Dec 26

| `*PROT` YES legs | To Dec 25: n, ask → hit | Dec 26: n, ask → hit |
|---|---|---|
| Under 90¢ | 322, 82.9 → 75.5 (79 misses) | 96, 84.7 → 78.1 (21 misses) |
| 90–95¢ | 196, 92.1 → 84.2 (31 misses) | 63, 92.0 → 90.5 (6 misses) |
| 95¢ and up | 66, 96.8 → 98.5 (1 miss) | 51, 97.1 → 96.1 (2 misses) |

By date at 90¢+: Dec 21 110 legs, 92.5 → 86.4; Dec 23 107 legs, 93.9 → 88.8; Dec 25 37 legs, 93.3 → 89.2; Dec 26 114 legs, 94.3 → 93.0. By sport at all asks: NBA 710 legs, 88.4 → 83.8; NFL 84 legs, 86.1 → 70.2.

The 95¢ floor for `*PROT` legs proposed in CLA-178 held on the one day not used to propose it (49 of 51). The 90–95¢ band improved on Dec 26 but is still under its ask. This is six dates in total, so the band rule stays where CLA-178 left it; nothing in the GB-145 findings adds to it.

### 2.6 R3: legs at 97¢ and above

Placed legs through Dec 26:

| Ask | Legs | Dates | Mean ask | Hit | Misses | Hit − ask (SE) |
|---|---|---|---|---|---|---|
| 97¢+ | 299 | 22 | 97.7 | 96.0 | 12 | −1.7 (1.3) |
| 98.5¢+ | 64 | 7 | 99.0 | 95.3 | 3 | −3.7 (4.6) |

By class at 97¢+: NO ceilings 174 (7 misses), unprotected YES 47 (5 misses), `*PROT` YES 65 (none), team-level 13 (none).

Quoted legs (the larger panel, Dec 3 – Dec 25):

| Quoted legs | n | Mean ask | Mean mid | Hit | Misses |
|---|---|---|---|---|---|
| 98.5¢+, all | 783 | 99.0 | 97.6 | 97.6 | 19 |
| 98.5¢+, quote under 5¢ wide | 714 | 99.0 | 97.8 | 97.6 | 17 |
| 98.5¢+, Dec 3–13 | 510 | 99.0 | | 97.5 | 13 |
| 98.5¢+, Dec 14–25 | 273 | 99.0 | | 97.8 | 6 |
| 98.5¢+, NBA player props | 79 | 99.0 | | 97.5 | 2 |
| 98.5¢+, NCAAB spreads | 520 | 99.0 | | 98.7 | 7 |
| 98.5¢+, NCAAB game totals | 160 | 99.0 | | 93.8 | 10 |
| 98.5¢+, NCAAB moneylines | 23 | 99.0 | | 100 | 0 |
| 97¢+, NBA and NHL | 574 | 97.6 | | 96.5 | 20 |
| 97–98.5¢, NBA and NHL | 494 | 97.4 | | 96.4 | 18 |
| 97¢+, all | 2,478 | 98.0 | 96.8 | 97.2 | 69 |

- A 98.5¢ leg needs to hit 99.2–99.8% to pay for itself on a ticket above 20x posted (CLA-177 §4.8). The quoted panel says 97.6%, the same in both halves of the month. Against 99.2% the shortfall is 1.6 points (date-clustered SE 0.9); with independent legs the upper 97.5% bound on the hit rate is 98.5%. On 9 of the 17 dates with ten or more such legs the day's hit rate was under 99.2%.
- The mid, not the ask, is the calibrated number: mean mid 97.6, hit 97.6.
- The NBA-and-NHL subset is small at 98.5¢+ (80 legs, 2 misses) but at 97¢+ it has 574 legs hitting 96.5%, which already meets the condition CLA-177 set for a hard gate ("150 more graded legs at 97¢+ with the hit rate still under 98%").
- NCAAB game totals quoted at 99¢ missed 10 of 160. That supports keeping them out of every pool (R7).

### 2.7 Dabble 16-leg slips

Dabble pays fixed leg decimals with no RFQ, so the only GB-145 question that transfers is dependence. CLA-177 had 293 legs; the CLA-088 table has 893.

| Pair type | Pairs | Residual correlation |
|---|---|---|
| Same player | 51 | +0.369 |
| Same event, different players | 2,277 | +0.027 |
| Different events, same date | 12,647 | +0.046 |

Hit rate 65.8% against a mean engine probability of 67.5%. Legs from unrelated events on the same date correlate slightly more (+0.046) than legs from the same event (+0.027), which is what a shared model error on a date produces; there is no same-event dependence beyond it. Across the 12 dates with at least 20 same-event pairs the value ranges from −0.14 to +0.53. The conclusion stands: the one-leg-per-player guard covers the only dependence that shows, the slip stays at exactly 16 legs, and nothing in the GB-145 findings bears on Dabble leg accuracy.

---

## 3. Rule replays

### 3.1 R1 as written flags every leg

R1 flags an add-on leg when `p_hit < need_hit = ask^slope`. CLA-177 defines `p_hit` as the mid when the quote is two-sided, otherwise the ask minus a class offset, and never above the ask for `*PROT` legs. With a slope of 1 or less, `ask^slope ≥ ask`. So R1 passes a leg only if its probability is at least its ask.

On the 17,493 quoted legs between 80¢ and 99.5¢ with a quote under 5¢ wide, the mid was at or above the ask on **0**. No leg passes R1 at slope 1.000, 0.851 or 0.567. R1 therefore says "drop every add-on leg", and all of its content sits in the word "add-on", which CLA-177 defined ("the ticket is already at its rung without it") but did not measure.

The promotion test has the same problem. "Flagged legs hit below their `need_hit` by 2 points or more" is true of any calibrated 92¢ leg above 20x posted (need 93.2% to 98.7%), so it would pass with no information.

What does carry information is the efficiency ratio CLA-176 called `kappa_mid = ln(ask) / ln(mid)`: log-multiple bought per unit of log-survival given up. It is a pre-bet quantity with no fitted part. By quartile on the same 17,493 legs:

| Quartile of `kappa_mid` | Legs | Mean ask | Mean mid | Hit | Predicted | Realized |
|---|---|---|---|---|---|---|
| Lowest | 4,373 | 96.2 | 94.8 | 94.6 | 0.688 | 0.709 |
| Second | 4,373 | 90.6 | 89.4 | 90.2 | 0.880 | 0.968 |
| Third | 4,373 | 87.4 | 86.6 | 86.1 | 0.932 | 0.912 |
| Highest | 4,374 | 85.3 | 84.8 | 84.7 | 0.963 | 0.964 |

The least efficient legs are the highest-ask ones: at a mean ask of 96.2¢ they buy 0.69–0.71 units of multiple per unit of survival. That gives the drop order for a trim (highest ask first), which the replay in §3.4 confirms.

### 3.2 R2 as written flags legs that jointly carry the payout

R2 flags an add-on leg whose own lift, `slope × ln(1/ask)`, moves the price by less than one tick. Applied to every leg of the 197 real fills with all legs priced and graded (6,950 legs):

| Posted zone | Tickets | Legs | Flagged sub-tick | Tickets with a flag | Misses among flagged |
|---|---|---|---|---|---|
| Under 20x | 22 | 404 | 2 | 1 | 0 |
| 20–300x | 80 | 2,449 | 170 (7%) | 20 | 16 |
| 300–3,000x | 80 | 3,278 | 709 (22%) | 36 | 70 |
| Above 3,000x | 15 | 819 | 796 (97%) | 15 | 135 |
| All | 197 | 6,950 | 1,677 (24%) | 72 | 221 |

Flagged legs: mean ask 89.1¢, hit 86.8%. On the median affected ticket the flagged legs are 38% of the ticket and together move the price by a factor of 2.27. Each is sub-tick alone; together they are most of the payout. Above 3,000x the rule would remove nearly the whole ticket.

Inside the 95¢+ band the flag does not separate legs by hit rate: flagged 188 legs, 94.1% against 96.2¢; unflagged 175 legs, 94.3% against 95.6¢. The tick test is a price fact about one marginal leg. It belongs inside the trim, applied to the whole surplus set at once on the tick grid.

### 3.3 Rung attainment on real fills

"Add-on" needs a rung. 151 fills between Dec 3 and Dec 26 logged a numeric target; on 116 of them the posted multiple was at or above the target, so the label can be read as that ticket's rung. Gross multiple (`1 / fill price`) divided by target:

| | P10 | Q1 | Median | Q3 | P90 |
|---|---|---|---|---|---|
| Gross multiple ÷ target, 116 fills | 0.667 | 0.870 | 1.053 | 1.235 | 1.493 |

| Rung | Fills | Short by more than 5% | Within 5% | Over by 5% or more | Median ratio | Median posted ÷ target |
|---|---|---|---|---|---|---|
| Under 50x | 15 | 4 | 4 | 7 | 1.03 | 1.1 |
| 50–199x | 38 | 4 | 6 | 28 | 1.11 | 1.6 |
| 250x | 22 | 10 | 1 | 11 | 1.08 | 1.6 |
| 500x | 23 | 9 | 2 | 12 | 1.07 | 2.1 |
| 750x and up | 18 | 14 | 2 | 2 | 0.91 | 3.7 |
| **All** | **116** | **41 (35%)** | **15 (13%)** | **60 (52%)** | 1.05 | |

By period: Dec 3–12, 47 fills, 18 short / 4 near / 25 over; Dec 16–25, 56 fills, 18 / 7 / 31; Dec 26, 13 fills, 5 / 4 / 4.

- Only 13% of fills land within 5% of their rung. Half overshoot; a third fall short. The pattern is the same in each period.
- The misses follow the quote, not the build. Overshooting fills had a median curve residual of −0.11 (40 of 60 priced cheaper than the curve predicted); short fills had +0.17 (47 of 72, counted on all 151). The builder aims with an expected price and the realized quote lands a tick or more either side.
- At 750x and above the rung is usually out of reach: posted multiples run 3.7 times the target and 14 of 18 fills still came in short. This matters for CLA-177's R1 condition "the rung was still reached on at least 95% of tickets after dropping them": the baseline rate of reaching the rung at all is 65%.

### 3.4 R1′: trim to rung, walk-forward replay

**Rule.** After the quote arrives, if the gross multiple is above the rung, drop the highest-ask legs one at a time while the predicted price of the remaining ticket still meets the rung on the tick grid. Predicted price = product of remaining asks × the walk-forward curve markup at the new posted multiple × the ticket's own residual (its actual quote against the curve), rounded up to the grid. Curve slopes for each day come from earlier days only.

A first version used the local zone slope and failed: above 3,000x the slope is 0.16, so it judged every leg nearly free and emptied one 33-leg ticket. The curve has to be followed down as legs come off.

Result on the 151 targeted fills (all trimmed tickets are among the 116 with a usable rung):

| Drop order | Tickets trimmed | Legs dropped | Median per ticket | Mean ask | Hit | Misses | `*PROT` legs dropped | Misses per unit of log-ask removed | Median win-chance gain | Tickets saved |
|---|---|---|---|---|---|---|---|---|---|---|
| Highest ask first | 51 | 224 | 3 | 91.5 | 89.7 | 23 | 33 | 1.14 | 1.33x | 0 |
| Worst walk-forward class offset first | 48 | 175 | 2 | 90.1 | 88.6 | 20 | 40 | 1.07 | 1.30x | 0 |
| Lowest ask first | 29 | 64 | 1 | 79.4 | 82.8 | 11 | 2 | 0.73 | 1.49x | 0 |
| Whole tickets, for reference | 151 | | | | | | | 1.06 | | |

By period, highest ask first: Dec 3–12, 24 tickets, 117 legs, 13 misses (88.9% against 92.2¢); Dec 16–25, 26 tickets, 106 legs, 10 misses (90.6% against 90.7¢); Dec 26, 1 ticket, 1 leg.

By rung, highest ask first:

| Rung | Tickets trimmed (of) | Legs dropped | Misses among them | Expected wins at asks: before → after |
|---|---|---|---|---|
| Under 50x | 6 (15) | 15 | 1 | 0.825 → 0.878 |
| 50–199x | 23 (38) | 93 | 10 | 0.379 → 0.461 |
| 250x | 10 (22) | 60 | 6 | 0.050 → 0.064 |
| 500x | 11 (23) | 54 | 6 | 0.023 → 0.027 |
| 750x and up | 1 (18) | 2 | 0 | 0.006 → 0.007 |
| **All** | **51 (116)** | **224** | **23** | **1.283 → 1.437 (+12%)** |

Worked examples from the replay, at a $5 stake (gross of fees):

| Ticket | Rung | Filled at | Legs | Trim | Predicted price after | Pays before → after | Win chance at asks before → after | Dropped legs that missed |
|---|---|---|---|---|---|---|---|---|
| `GAa`, Dec 3 | 50x | $0.016 (63x) | 37 | 3 legs | $0.020 (50x) | $313 → $250 | 1.21% → 1.49% | 0 |
| `K75b`, Dec 11 | 75x | $0.0091 (110x) | 46 | 5 legs | $0.013 (77x) | $549 → $385 | 0.63% → 0.90% | 1 |
| `D21_PROT80_250`, Dec 21 | 250x | $0.0030 (333x) | 46 | 3 legs | $0.0038 (263x) | $1,667 → $1,316 | 0.27% → 0.37% | 0 |
| `D25W3L_500`, Dec 25 | 500x | $0.0016 (625x) | 33 | 4 legs | $0.0020 (500x) | $3,125 → $2,500 | 0.065% → 0.090% | 1 |

Each of these four tickets also missed five or six of the legs it would have kept.

Reading:

1. **The trim is real but small.** About four tickets in ten carry two to five legs past the rung. Removing them raises the win chance by about a third on those tickets and expected wins by 12% overall. Summed over all 151 fills at $5 each, expected return at the asks moves from $480 to $499.
2. **It would not have changed one result.** Every trimmed ticket also lost a kept leg. Real tickets lose by several legs (CLA-176: only 39 of 2,839 missed ticket-legs were the sole miss), so removing three legs does not rescue them. No test on wins can confirm the trim in a season; §5.7 sets tests that can.
3. **The dropped legs were ordinary legs.** They hit 89.7% against a 91.5¢ ask, 1.8 points under, about the panel average. The trim does not find bad legs; it removes risk nobody is paid for.
4. **Drop order barely matters, and highest-ask-first is the right default.** It removed misses at 1.14 per unit of multiple given up, against 1.07 for the class-offset order and 0.73 for lowest-ask-first. Low-ask legs earn their place; the 96¢+ legs are the inefficient ones (§3.1).
5. **Dec 26 had almost nothing to trim** (1 leg on 19 targeted fills). The builds that day were already close to their rungs.

### 3.5 R4: the surcharge detector needs a different estimator

CLA-177 §6.4 specified a bracket: quote the base, quote base + leg, quote the base again within 30 seconds, discard if the two base quotes differ by more than 1%. Applying those rules to the GB-145 sample itself (reference maker, EPL variants removed):

| | Independent legs (16) | Same-game legs (8) |
|---|---|---|
| Bracket estimate: median, SD | +0.0155, 0.018 | +0.0572, 0.015 |
| Bracket above the 0.03 threshold | 2 | 7 |
| Brackets passing the 1% drift rule | 6 | **0** |
| Brackets with both base quotes within 30 s | 0 | 0 |
| Same-second estimate `ln(price / product of that RFQ's asks)`: median, SD | +0.0020, 0.018 | +0.0593, 0.021 |
| Same-second above 0.03 | 1 | 7 |
| Same-second above 0.04 | 1 | 6 |

- The drift rule alone rejects every same-game observation in the discovery sample, and no observation of either kind has both base quotes within 30 seconds. The experiment spaced RFQs about 19 seconds apart, so a base–variant–base triple cannot fit inside 30 seconds.
- The bracket estimate carries a bias of about +1.5% on independent legs because the base price drifted between quotes (−3.2%, +2.1% and +2.3% on three of the four base pairs). Among the six brackets that pass the drift rule, two of six independent legs still cross 0.03.
- The same-second ratio is unbiased on independent legs (median +0.2%) and separates the classes: 1 false alarm in 16, 7 detections in 8. Requiring two repeats above 0.03 gives a false-alarm rate near 0.4% and a detection rate near 77%, if repeats are independent.
- Two cautions from the same file. The base ticket's own ratio ranged from +0.2% to −5.2% across its six quotes, because three of its four games were in play. And three of the eight same-game variants (and three independent ones) held a leg quoted 47–67¢ wide, where the displayed ask means little. A detector has to require pre-game legs and tight quotes or it will measure stale asks.

None of this changes CLA-177's finding that the surcharge is absent from real pre-game fills. It changes how to look for it.

### 3.6 R5: the quote-sanity rule fires on nearly everything

R5 flags a ticket when the best quote is more than 0.30 log units above the curve's expected price, or fewer than two quotes arrived, or the second-best quote is more than 0.50 worse than the best. On the 219 walk-forward test fills (Dec 2 – Dec 26):

| Clause | Fires on |
|---|---|
| Residual above +0.30 | 32 (15%) |
| Fewer than two quotes logged | 202 (92%): 95 with one logged, 107 with none |
| Second-best gap above 0.50 | 3 of the 17 fills with two or more logged |
| Any clause | 205 (94%) |
| Residual or gap only | 35 (16%) |

The quote list in the ledger usually holds only the accepted price, so the count clause cannot be evaluated from it. It needs the number of quotes received written at request time.

The residual clause is usable but clustered: 10 of its 32 hits are on Dec 3, none on Dec 26. Walk-forward error by window: Dec 2–12, 102 fills, 0.325; Dec 16–26, 117 fills, 0.290 (median residual −0.046). By day it ranges from 0.07 to 0.70 and is above 0.30 on 7 of 16 days. CLA-177's promotion bar ("error at or under 0.30 over 100 more tickets") would have failed in the first window and passed in the second with no change in anything. The bar sits on the baseline.

Residuals are also two-sided: 52 fills (24%) priced more than 0.30 *below* the curve. Those are the overshooting tickets of §3.3, and the trim is the correct response to them.

### 3.7 R6 and R7

- **R6 (legs-per-game term).** No priced ticket has been added since CLA-177, so its 0.058 coefficient and "better on 9 of 16 days" record are unchanged.
- **R7 (pool exclusions).** NCAAB game totals: 135 placed legs at 90¢+ hit 85.2%; 160 quoted at 98.5¢+ hit 93.8%. Unprotected YES props at 97¢+ missed 5 of 47. Both exclusions stand.

---

## 4. Verdicts

| Item | Verdict | Basis |
|---|---|---|
| GB-145 findings and CLA-177 rules as a hit-rate or calibration gain for 90%+ legs, protected floors, NO ceilings, tail-total boosters | **REJECT** | §2.1–2.4: no segment moves; walk-forward Brier 0.06922 against 0.06924 (stage) and 0.06899 (best offset) at 90¢+; Dec 26 no gain |
| R1 zone break-even, as written | **WITHDRAW** | True of every leg (0 of 17,493 with mid at or above ask); promotion test passes automatically |
| R2 sub-tick, as a per-leg flag | **WITHDRAW** | Flags 24% of all legs, 97% above 3,000x; flagged legs jointly move price 2.27x |
| R1′ trim to rung, highest ask first, tick-aware | **SHADOW** | 52% of usable fills overshoot by 5%+; 51 tickets, 224 legs, median gain 1.33x, expected wins +12%; 0 tickets saved; price after trim unverified |
| R3 cap at 98.5¢+ | **PROMOTE** to hard gate on surplus legs, audit warning on core legs | 783 quoted legs 97.6% (needs 99.2%+), stable across halves; 64 placed legs 95.3%; NBA and NHL at 97¢+ 574 legs 96.5% |
| R4 bracketed surcharge detector | **RESPECIFY** | Drift rule rejects 18 of 24 discovery observations, all 8 same-game; 30-second rule rejects all 24; same-second ratio: 1 of 16 against 7 of 8 |
| R5 quote sanity | **RESPECIFY** | Count clause fires on 92%; promotion bar equals the baseline |
| R6 legs-per-game term | **SHADOW**, unchanged | No new data |
| R7 exclusions (NCAAB game totals; YES props without `*PROT`) | **KEEP** | §2.6, §3.7 |
| R8 first-or-solo against added | **KILL** as a rule candidate | Gap −0.1 (0.7) outside `*PROT`; the `*PROT` gap is a price-band effect; no Brier gain |
| `*PROT` floor at 95¢ (from CLA-178) | Consistent on one new day | Dec 26: 49 of 51 at 95¢+, 57 of 63 at 90–95¢ |
| Tail totals at 85–90¢, five sports | **LEAD only** | +6.5 (2.1) on 93 legs; one cell of thirty |
| Dabble | No action | Same-event +0.027 against cross-event +0.046 |

---

## 5. Implementable output

Nothing below changes production code. It amends the CLA-177 shadow spec; RFQs stay with the order-authorised role.

### 5.1 Feature definitions

Per ticket, at quote time:

| Feature | Definition |
|---|---|
| `A`, `u` | Product of the side asks read in the same second as the quotes; `u = ln(1/A)` |
| `b` | Curve slopes `(b1, b2, b3)` refit on all tickets from earlier days: `ln(P/A) ~ b1·(u − ln 20)⁺ + b2·(u − ln 300)⁺ + b3·(u − ln 3000)⁺`. Full-sample values: 0.149, 0.284, 0.407 |
| `m(u)` | `b1·(u − ln 20)⁺ + b2·(u − ln 300)⁺ + b3·(u − ln 3000)⁺` |
| `resid` | `ln(P_best / A) − m(u)` |
| `rung` | Target gross multiple of the ticket. Valid only if `1/A ≥ rung` |
| `over_ratio` | `(1 / P_best) / rung` |
| `grid(p)` | Round up to $0.0001 if `p < $0.00995`, else to $0.001 |
| `P_hat(S)` | Predicted price of a leg subset `S`: `grid(exp(−(u_S − m(u_S) − resid)))` |
| `n_quotes_received` | Count of maker quotes returned by the RFQ, written at request time (not the length of the logged price list) |
| `pregame_all`, `max_leg_width` | Every leg's game not yet started; widest `ask − bid` among the legs |

Per leg:

| Feature | Definition |
|---|---|
| `role` | `surplus` if the trim of §5.2 drops it, else `core` |
| `kappa_mid` | `ln(ask) / ln(mid)` when the quote is two-sided and under 5¢ wide, else null |
| `stage` | `solo` / `first` / `added` as in CLA-177; telemetry only |
| `band` | `<85`, `85–90`, `90–93`, `93–95`, `95–97`, `97+` |

### 5.2 R1′ trim to rung

```
if over_ratio >= 1.05:
    order legs by ask, highest first (ties by ticker)
    keep = all legs
    for leg in order:
        if 1 / P_hat(keep − leg) >= rung:  keep = keep − leg     # leg is surplus
        else: stop
    if any leg was dropped:
        shadow: log the surplus legs and P_hat(keep); no change to the order
        live (after promotion): re-quote `keep` once; accept if 1/price >= rung, else place the original
```

- A leg at 98.5¢ or above that the trim marks surplus is blocked outright (R3).
- If the quote is short of the rung (`over_ratio < 0.95`), this rule does nothing. Any leg added to reach the rung is a different player or game, never a tighter rung on a player already at an exposure cap.
- A `*PROT` YES leg may be dropped like any other; no YES prop is ever swapped to its unprotected twin.

### 5.3 R3 gate

| Leg | Action |
|---|---|
| Ask ≥ 0.985 and `role == surplus` | Block (`SURPLUS_ASK_985`) |
| Ask ≥ 0.985 and `role == core` | Audit warning (`CORE_ASK_985`); count per ticket |
| Ask ≥ 0.97, unprotected YES prop | Already barred by the `*PROT` rule; log `PROT_MISSING` |

### 5.4 R4′ surcharge detector (design only)

For a candidate leg `L` whose game is already on base ticket `B`:

1. Preconditions: every leg pre-game; every leg quoted under 5¢ wide; `1/A` of `B + L` under 20x, so the curve expects a ratio of zero.
2. In one burst, request `B`, `B + L`, `B`, `B + L` (four RFQs, deleted unfilled unless the placer takes one).
3. For each response compute the same-second ratio `y = ln(P_best / A)` from that RFQ's own leg asks.
4. Void the test if either base ratio is outside ±0.02.
5. Flag `SAME_GAME_SURCHARGE` if both `y(B + L)` values exceed 0.03. Action: swap `L` for a leg from a different game or player.

### 5.5 R5′ quote sanity

| Clause | Threshold | Action |
|---|---|---|
| Dear quote | `resid > +0.30` | Log `QUOTE_DEAR`; one re-quote |
| Thin book | `n_quotes_received < 2` (from the new field only) | Log `QUOTE_THIN`; one re-quote |
| Wide book | `ln(P_second / P_best) > 0.50` | Log only |
| Cheap quote | `resid < −0.30` | Run the trim (§5.2) |

### 5.6 Prototype (Python; **not executed**, the runner refuses Python)

```python
# cla206_rung_trim.py -- prototype only, never run. Standard library only.
import math

KNOTS = (math.log(20), math.log(300), math.log(3000))
B_FULL = (0.149, 0.284, 0.407)      # replace with slopes refit on earlier days


def markup(u: float, b=B_FULL) -> float:
    return sum(bi * max(u - k, 0.0) for bi, k in zip(b, KNOTS))


def grid(p: float) -> float:
    t = 0.0001 if p < 0.00995 else 0.001
    return math.ceil(p / t - 1e-6) * t


def p_hat(u: float, resid: float = 0.0, b=B_FULL) -> float:
    """Predicted buyer price for a ticket with log posted multiple u."""
    return grid(math.exp(-(u - markup(u, b) - resid)))


def trim_to_rung(legs: list[dict], price: float, rung: float, b=B_FULL) -> dict:
    """legs: dicts with 'ask' and 'ticker'. price: best quote for the full ticket."""
    u = -sum(math.log(l["ask"]) for l in legs)
    if math.exp(u) < rung:
        return {"valid": False, "reason": "posted multiple below rung"}
    resid = math.log(price) + u - markup(u, b)
    over = (1.0 / price) / rung
    keep, drop, uk, stopped = [], [], u, over < 1.05
    for leg in sorted(legs, key=lambda l: (-l["ask"], l["ticker"])):
        u2 = uk + math.log(leg["ask"])
        if not stopped and 1.0 / p_hat(u2, resid, b) >= rung * 0.999999:
            drop.append(leg)
            uk = u2
        else:
            stopped = True
            keep.append(leg)
    return {"valid": True, "over_ratio": round(over, 3), "resid": round(resid, 4),
            "keep": keep, "surplus": drop, "p_hat_after": p_hat(uk, resid, b),
            "win_chance_gain": round(math.exp(u - uk), 3)}


def r3_action(ask: float, role: str) -> str:
    if ask < 0.985:
        return "OK"
    return "BLOCK" if role == "surplus" else "WARN"


def same_second_ratio(price: float, asks: list[float]) -> float:
    return math.log(price) - sum(math.log(a) for a in asks)


def surcharge_flag(y_base: list[float], y_with: list[float],
                   pregame_all: bool, max_leg_width: float, posted: float) -> str:
    if not pregame_all or max_leg_width >= 0.05 or posted >= 20 or len(y_with) < 2:
        return "INVALID"
    if any(abs(y) > 0.02 for y in y_base):
        return "VOID_BASE"
    return "SAME_GAME_SURCHARGE" if min(y_with) > 0.03 else "NONE"
```

Golden values for a port: `markup(ln 1000) = 0.149·ln 50 + 0.284·ln(10/3) = 0.9248`; `p_hat(ln 1000) = grid(0.002521) = 0.0026` (385x); `grid(0.0091) = 0.0091`; `grid(0.0126) = 0.013`. From the replay with that day's slopes: `K75b` (46 legs, price $0.0091, rung 75) trims 5 legs to a predicted $0.013 with a win-chance gain of 1.44; `D21_PROT80_250` (46 legs, $0.0030, rung 250) trims 3 legs to $0.0038, gain 1.37.

### 5.7 Shadow-output schema: changes to `cla177_combo_shadow.v1`

Bump to `cla206_combo_shadow.v2`. Every v1 field stays except `need_hit`, `ticks_moved` and the three flags `ADDON_BELOW_BREAKEVEN`, `ADDON_SUBTICK`, `ADDON_ASK_985`, which are removed. Added fields:

```json
{
  "schema": "cla206_combo_shadow.v2",
  "rung": 250, "rung_valid": true, "over_ratio": 1.333,
  "curve_b": [0.151, 0.279, 0.412], "resid": -0.094,
  "n_quotes_received": 4, "pregame_all": true, "max_leg_width": 0.03,
  "trim": {
    "n_surplus": 3, "surplus_tickers": ["...", "...", "..."],
    "p_hat_after": 0.0038, "win_chance_gain": 1.37,
    "requote_price": null, "requote_reached_rung": null
  },
  "surcharge_test": {"leg": null, "y_base": [], "y_with": [], "result": null},
  "legs": [{
    "ticker": "KXNBAPTSPROT-26DEC28DETCHI-...", "side": "yes", "sport": "NBA", "cls": "prot_yes",
    "is_prot": true, "ask": 0.97, "bid": 0.95, "mid": 0.96, "band": "97+",
    "kappa_mid": 0.746, "stage": "added", "role": "surplus",
    "flags": [], "outcome": null
  }],
  "ticket_flags": ["QUOTE_CHEAP"],
  "placed": false, "result": null, "revenue_usd": null, "graded_at_pt": null
}
```

`requote_price`, `requote_reached_rung`, `outcome`, `result`, `revenue_usd` and `graded_at_pt` are filled later; nothing else is rewritten.

### 5.8 Promotion criteria

| Rule | Promote when | Kill when | Why this test |
|---|---|---|---|
| R1′ trim | (a) 40 trim re-quotes by the placer: the trimmed ticket prices at or above its rung on 36 or more. (b) 300 or more graded surplus legs with hit − ask inside ±3 points. | Fewer than 28 of 40 re-quotes reach the rung, or the trimmed ticket's price is worse than `p_hat_after` by more than one tick on half of them | (a) passes with probability 0.95 if the true rate is 95%, 0.26 at 85%, 0.08 at 80%. Wins cannot be the test: about one ticket in a hundred wins |
| R3 gate on surplus legs | Now | 300 further graded legs at 98.5¢+ with 3 or fewer misses | That happens with probability 0.07 if the true rate is the measured 97.6%, and about 0.78 if it is 99.2% |
| R3 warning on core legs → gate | 150 more placed legs at 97¢+ in NBA, NFL, NHL with the hit rate under 98% | Same kill as above | CLA-177's condition, now on placed legs only |
| R4′ detector | 30 valid four-RFQ tests on pre-game same-game legs across at least 5 games and 3 sports. If 10 or more flag, add a per-game charge to the expected-price model | 2 or fewer flag: close F2 as an artefact of one in-play game | False-alarm rate about 0.4% per test, so 2 flags in 30 is already above noise |
| R5′ quote sanity | 30 re-quotes triggered by `QUOTE_DEAR` or `QUOTE_THIN` improve the price by a median of 5% or more | Median improvement under one tick | Tests the action, not the curve |
| Curve health (was R5's bar) | Walk-forward error at or under 0.35 on each new block of 100 tickets | Above 0.40 on a block: refit knots | History: 0.325 and 0.290 on the two blocks so far |
| R6 legs-per-game term | Unchanged from CLA-177 | Unchanged | |
| R8 | Closed. Reopen only if, inside the 90–95¢ band and separately inside and outside `*PROT`, the gap reaches 2 points with a date-clustered z of 2 over 20 further days | | With the SE seen here (0.9 on 39 dates), 20 more days cannot detect less than about 2.5 points |

---

## 6. Pre-bet and post-mortem audit hooks

**Pre-bet, one line per ticket:** rung and whether it is valid; `over_ratio`; `resid`; number of surplus legs and the predicted price without them; count of legs at 98.5¢+ by role; `n_quotes_received`; `*PROT` check on every YES prop; count of `*PROT` YES legs under 95¢; Protected Picks flag.

**Post-mortem, per settled ticket:**

1. Rung attainment: `over_ratio` by rung and by day (the §3.3 table, kept running). A rise in the share short of the rung means the curve has moved.
2. For each missed leg: `role`, `band`, `cls`, `kappa_mid`. A ticket whose only misses are surplus legs is the costed error this rule targets; the replay found none in 151.
3. Counterfactual without surplus legs: would the kept legs all have hit, and the payout at `p_hat_after` or the re-quote. Report tickets saved and dollars of payout given up side by side.
4. Legs at 98.5¢+: running count and misses by role.
5. `*PROT` YES by band (under 90¢, 90–95¢, 95¢+): running hit rate against ask (the §2.5 table).

---

## 7. Not verified

- That a re-quote of a trimmed ticket lands at `p_hat_after`. This is the main open assumption of R1′.
- Whether makers return fewer quotes for shorter tickets.
- The same-game surcharge on any pre-game ticket: still no pre-game bracket on a second game.
- The rung labels on the 35 fills whose target exceeds their posted multiple.
- Placed legs at 98.5¢+ in NBA, NFL and NHL beyond the 64 on disk; the larger sample is quoted legs and half NCAAB.
- Any pricing in the one-miss collection.
- The Python in §5.6.
- MLB: no data.

---

## 8. Standing-rule check

| Rule | Status |
|---|---|
| Six core sports only | Yes; EPL variants removed from the RFQ sample |
| Protected Picks on; `*PROT` on every YES player prop | Kept; the trim never swaps a protected leg for its unprotected twin |
| Dabble slips exactly 16 legs | Unchanged; §2.7 |
| At an exposure cap, switch player rather than tighten the rung | Written into §5.2 and §5.4 |
| Hit probability and calibration ahead of quote EV | Verdicts are stated on hit rate and Brier first (§2, §4); the trim is scored on win chance at a fixed rung |
| Stakes in dollars | §3.4 |
| No database, no orders, no RFQs, no production edits, no commits | None |

---

## 9. Files

| File | Content |
|---|---|
| `CLA-206_scripts/tl2.jsonl` | 18,202 ticket-leg rows from 561 graded tickets through Dec 26, with within-game ask rank, stage and class |
| `CLA-206_scripts/replay.jsonl` | 197 real fills: per-leg sub-tick and 98.5¢ flags with outcomes |
| `CLA-206_scripts/replay_wf.jsonl` | 151 targeted fills: walk-forward curve slopes, residual, rung ratio and three trim results each |
| `CLA-206_scripts/overshoot.jsonl` | Superseded local-slope draft of the trim (kept as the counter-example) |
| `CLA-206_scripts/README.md` | Build commands, program descriptions, check values, traps |
| Inputs reused | `CLA-175_scripts/tl.jsonl`, `CLA-079_scripts/obs.jsonl`, `CLA-076_scripts/rfq_flat.jsonl` and `var_maker.jsonl`, `CLA-103_scripts/panel_trk.jsonl`, `CLA-088_scripts/legs_u.jsonl` |
