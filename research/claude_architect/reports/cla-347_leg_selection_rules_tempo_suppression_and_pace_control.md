# CLA-347 — Leg-selection rules: tempo suppression and pace control

Claude Architect Worker 5, December 27, 2026 (Pacific Time). Catalog row: NCAAB-04 in `research/discovery/niche_micro_stats_catalog.md`. Earlier briefs on this topic: CLA-162 (walk-forward validation), CLA-252 (prototype feed), CLA-163 and CLA-253 (possession length and transition).

**Status: research and shadow only.** No bet was placed, no RFQ was created or accepted, no production file was edited, no SQLite database was opened, and no result for a game dated December 27 or later was read. Every output row carries `prob_adjustment: 0`.

**What ran.** Python and DuckDB are refused in this runner. All numbers come from single-line `jq` programs over extracts built by earlier briefs; the program text is in `CLA-347_scripts/analysis_passes.md`. The rule stage ran inline in `jq`. Its Python port (`cla347_pace_rules.py`) was written and **never executed**.

Evidence labels: **[M]** measured in this brief, **[C]** carried from an earlier brief, **[P]** proposed, or arithmetic on measured values.

---

## 1. Bottom line

1. **Pace is not a leg selector in any of the six sports.** On 5,104 real NBA Kalshi legs at an 85c+ ask (12 slates, December 8 to 25), YES floors hit 90.5% in slow games and 88.2% in fast games against mids of 89.0c and 89.3c. Measured against the mid, slow-game floors ran 2.6 points better than fast-game floors, with a z of about 1.1; the sign is the opposite of the usual "fast game helps floors" story [M].
2. **Using pace as a probability adjustment makes the forecast worse.** Walk-forward over 10 slates and 4,242 legs, adding a pace-cell offset to the mid raised the Brier score from 0.08624 to 0.08641 (z 2.5 in the wrong direction; 2 of 10 slates better) [M].
3. **Even knowing the realised pace would not help.** With hindsight, YES floors hit 90.5% in the third of games that ran shortest on possessions and 89.3% in the third that ran longest. Of 143 missed floors, 34% came in the short-pace third, which holds 35% of the legs [M]. A pace shortfall is therefore not a valid post-mortem explanation for a missed floor.
4. **Pace does not create dependence between legs.** Same-game pairs of different players correlate between −0.015 and +0.012; legs in different games on one slate correlate −0.0002 (SE 0.0005); two slow games on one slate +0.0008 (SE 0.0020) [M]. No pace-cell cap is needed.
5. **Pace does not make tail-total boosters safer.** The NBA total's miss against the close is as wide in slow games (SD 17.0 points, 99 games) as overall (16.8). NHL NO Over 9.5 hit 90.9%, 92.4% and 90.7% across low, middle and high shot-event thirds (433 games) [M]. The NCAAB result was already null (CLA-162) [C].
6. **Two shadow leads, neither close to promotion.** (L1) YES floors in pace-mismatch games hit 86.6% against an 89.5c mid (426 legs, 24 games; contrast z about −2.3 before any multiple-testing correction). (L2) NBA games with a closing spread under 4 finished 20+ points under the closing total in 21 of 126 games against 15 of 218 otherwise; on walk-forward test games the YES Over − 20 leg hit 88.4% against 95.4%, but as a probability rule it did not beat the pooled rate (z −0.6) [M]. Both are logged only.
7. **The rules below therefore say: do nothing with pace in the builders, log it in the audit, and keep the standing rules.** The one earlier lead, the NCAAB steal-pressure flag (CLA-162), stays in shadow and cannot reach a live ticket while NCAAB is excluded.

---

## 2. The rules

`pace_cell`, `mismatch_cell` and `close_spread` are defined in section 4. "Kalshi" means a Protected combo on the 100x, 250x, 500x or 1000x ladder. Stakes are dollars.

### 2.1 Standing rules restated (not changed by this brief)

| ID | Rule | Lint code | Severity |
|---|---|---|---|
| S1 | Six core sports only: NBA, NFL, NHL, NCAAB, NCAAF, MLB | `SPORT_OUT_OF_SCOPE` | BLOCK |
| S2 | No NCAAB leg on a live Kalshi ticket | `NCAAB_NOT_ON_LIVE_TICKETS` | BLOCK |
| S3 | Protected Picks on for every Kalshi parlay | `PROTECTED_PICKS_OFF` | BLOCK |
| S4 | Every Kalshi YES player prop is a `*PROT` market | `YES_PROP_NOT_PROT` | BLOCK |
| S5 | No player NO ceiling legs | `PLAYER_NO_CEILING` | BLOCK |
| S6 | A Dabble slip has exactly 16 legs | `DABBLE_NOT_16_LEGS` | BLOCK |
| S7 | If the safer rung is at its exposure cap, switch to a different player; never take a tighter rung on the same player | handled by the picker (T7) | n/a |

### 2.2 Tempo rules

| ID | Rule | Threshold or action | Evidence | Label |
|---|---|---|---|---|
| T1 | **No pace selector.** The pace cell never changes a leg's probability, rank, inclusion or stake | `prob_adjustment = 0`. Leg probability stays the mid, or `min(model, mid)` where a model exists (CLA-184, CLA-274) | Section 5.1 to 5.4 | [M] |
| T2 | **Protected star floors: no slow-game veto and no fast-game bonus** | Inclusion stays as set elsewhere: `*PROT` YES at a 96c+ ask (CLA-276, CLA-296), quote width under 5c (CLA-125), stat cushion gates from CLA-323, CLA-325 and CLA-332 | SLOW 90.5% against 89.0c; 90c+ band 91.5% against 91.5c in slow games; Protected legs show no pace order (5.5) | [M] |
| T3 | **Right-tail breakouts: a fast game is not a reason to add one** | No inclusion rule from pace | No real leg at or under 40c in the tracked table, so untested here; the right-tail panel was null against asks (CLA-082) | [C] |
| T4 | **Tail-total and spread boosters: pace neither qualifies nor vetoes** | Existing filters decide (NHL: goalies, xG, referees). NBA distance base rates this season: NO Over + 20 hit 88.4%, + 25 hit 93.3%; YES Over − 20 hit 89.5%, − 25 hit 92.7% (344 games). Overtime adds 22.4 points on average and produced 4 of the 23 finishes at + 25 or more | Section 5.9, 5.10 | [M] |
| T5 | **NCAAB steal-pressure flag stays in shadow** | `sx ≥ 0.10333` marks YES Over legs 15 to 24 points under the close as `WARN` in research replays only | 85.1% flagged against 90.8% (z −2.3); forward leg 83.8% against 89.8% (z −1.9) | [C] CLA-162, CLA-252 |
| T6 | **Independence and exposure caps.** No cap by pace cell. Per ticket: at most 2 legs from one game on Kalshi and 3 on a Dabble slip; one leg per player; a tail-total booster is the only leg from its game. Per wave of 8+ Kalshi tickets: one game on at most 25% of the wave's dollars ($6.25 of a $25.00 wave of ten $2.50 tickets, so at most two tickets) | `GAME_LEG_CAP` WARN, `PLAYER_REPEATED` BLOCK, `TAIL_TOTAL_SHARES_GAME` WARN, wave row WARN | Pace adds no dependence (5.7). The per-game and wave caps are a guard against events this 17-slate sample cannot measure (postponement, late scratch, one blowout) and against the same-game price cost (CLA-268); stacked legs on one player ran 3.8 points under (CLA-282); the 25% wave cap matches CLA-344 R8 | [M] for the null, [C] and [P] for the caps |
| T7 | **Replacement when a rung is capped.** Pick the replacement player by highest mid among eligible legs in a game not yet on the ticket. Pace cell is not a tie-break | Picker order: other game first, then mid, then narrower quote | Safest rung +14.6 points on real tickets; switch-player beat tighter rung in replay (CLA-305, CLA-306) | [C] |
| T8 | **Dabble 16-leg slips: pace is not a filter.** Do not swap a leg for a pace reason; the count stays 16 | none | Dabble NBA legs null on opponent pace (CLA-162) | [C] |
| T9 | **Pre-bet audit logs pace, and blocks only on S1 to S6** | Log `pace_cell`, `mismatch_cell`, `close_spread`, `pace_mix` and lead flags for every leg and ticket | n/a | [P] |
| T10 | **Post-mortem: a pace tag is descriptive, never a cause for a player leg** | Tag `PACE_SHORT`, `PACE_LONG`, `OVERTIME` from realised possessions; `attribution` stays `"descriptive_only"` for player legs. For a total leg the tag may be recorded as a contributing factor | Misses are spread evenly across realised pace thirds (5.6) | [M] |

### 2.3 Shadow leads (logged, no action)

| ID | Lead | Flag | Measured | Next step |
|---|---|---|---|---|
| L1 | NBA YES player floors in a pace-mismatch game hit less than the mid | `mismatch_cell == "MISMATCH"` | 86.6% against 89.5c (426 legs, 24 games, z −1.75); other games +1.5 points; contrast z about −2.3 | Pre-registered forward test, section 10 |
| L2 | NBA YES Over legs 20+ points under the close miss more when the closing spread is under 4 | `close_spread == true` on a `total_yes_over` leg | In sample 83.3% (126 games) against 93.1% (218); walk-forward test games 88.4% (86) against 95.4% (151) | Back-season test on 2024-25 and 2025-26 closes, then quotes; section 10 |
| L3 | NCAAB steal-pressure flag (T5) | `sx ≥ 0.10333` | See CLA-252 | Forward test already registered in CLA-162 section 10.4 |

---

## 3. Data and method

| Source | Rows | Coverage | Used for |
|---|---:|---|---|
| `CLA-253_scripts/legs253.jsonl` | 13,174 legs | NBA graded Kalshi player legs, December 3 to 25, 2026, 17 slates, 112 games; 12,818 tracked panel legs and 356 Protected legs | Sections 5.1 to 5.5, 5.7, 5.8 |
| `CLA-253_scripts/pm253.jsonl` | 10,490 legs with realised pace | 88 games | Sections 5.6, 5.7 |
| `CLA-085_scripts/nba_feat.jsonl` | 344 games | NBA, October 20 to December 25, 2026; closing total and spread | Section 5.9 |
| `CLA-120_scripts/gf26.jsonl` | 433 test games | NHL, October 24 to December 22, 2026 | Section 5.10 |
| `CLA-253_scripts/shadow_poss_nba_2026-12-27.jsonl` | 24 rows | Pre-game pace rows for 12 games | Stage and worked examples |

**Leg filter.** Graded, a bid on the book, quote width under 5c (CLA-125), ask at 85c or more: 6,110 legs (1,875 YES floors, 4,235 NO ceilings). The first 5 slates (December 3 to 7, 19 games) have fewer than 15 earlier games and are burn-in, leaving 5,104 legs on 12 slates and 93 games (December 8 to 25). The walk-forward test slates are the last 10 of those (December 11 to 25). NO ceiling legs appear in the tables because they are in the tracked panel; S5 keeps them off tickets.

**No look-ahead.** Pace features come from CLA-253's stage B, which uses only slates strictly before the leg's slate. The thirds are cut on games from earlier slates. Leg quotes are the pre-game ask and bid.

**Scoring.** The reference probability is the mid, (ask + bid) / 2. "Gap" is hit rate minus mean mid, in points. Brier is the mean squared error of the mid. z-values cluster by game: sum of residuals over the square root of the sum of squared per-game residual sums. Protected legs have no bid in the table and are scored against the ask.

**Walk-forward.** For each test slate, the offset for a (side, pace cell) is the mean residual of all earlier flagged legs in that cell, shrunk with 100 pseudo-legs at zero. The forecast is the mid plus the offset, clipped to 1% and 99%. Test slates are flagged slates 3 to 12.

**Not re-tested here.** NFL, NCAAF and MLB have no new test in this brief; their rows in section 5.11 are carried from CLA-162.

---

## 4. Feature definitions

All are built before tip from earlier games only.

| Name | Definition | Cells |
|---|---|---|
| `poss_exp` | Expected possessions per team for the game: CLA-253 `matchup.poss_exp`, from each team's as-of offensive and defensive possession length against the league mean | `pace_cell`: SLOW if ≤ 98.50, FAST if ≥ 100.50, else MID (cuts from the 107 games before December 25) |
| `opp_supp` | Opponent defence's as-of possession length allowed minus the league mean, in seconds (`opp_apld − Lapl`) | SUPP if in the upper third (≥ +0.146 s at the last cut), QUICK if in the lower third (≤ −0.129 s) |
| `mismatch_sec` | Absolute difference between the team's expected possession length and the game's: `abs(apl_exp − apl_g)`. It is half the gap between the two teams' expected possession lengths | `mismatch_cell`: MISMATCH if ≥ 0.3433 s, MATCHED if ≤ 0.1697 s, else MID |
| `close_spread` | Absolute closing spread under 4 points | true or false |
| `shock` (post-mortem only) | Realised possessions per team minus `poss_exp` | SHORT if ≤ −3.14, LONG if ≥ −0.44 (thirds of 88 games; SD 3.74 possessions) |
| NHL `event_rate` | Mean of the two teams' as-of shot events per game (both teams, from the xG shot table), 8+ earlier games each | Thirds on earlier games |

The stage freezes the cuts. Re-estimate them weekly from earlier slates only and record the cut values in the shadow row.

---

## 5. Results

### 5.1 NBA real legs by as-of pace third [M]

| Side | Pace cell | Legs | Games | Hit % | Mid | Ask | Gap | z | Brier |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| YES floor | SLOW | 696 | 38 | 90.5 | 89.0 | 89.9 | +1.5 | 1.28 | 0.0859 |
| YES floor | MID | 610 | 37 | 89.0 | 89.3 | 90.2 | −0.3 | −0.19 | 0.0958 |
| YES floor | FAST | 279 | 18 | 88.2 | 89.3 | 90.1 | −1.1 | −0.53 | 0.1033 |
| NO ceiling | SLOW | 1,477 | 38 | 90.3 | 90.4 | 91.3 | −0.1 | −0.11 | 0.0862 |
| NO ceiling | MID | 1,314 | 37 | 90.4 | 90.3 | 91.2 | +0.1 | 0.10 | 0.0854 |
| NO ceiling | FAST | 728 | 18 | 91.9 | 90.7 | 91.6 | +1.2 | 0.84 | 0.0724 |

No cell differs from its mid. The burn-in slates (290 YES legs, 18 games) hit 93.1% against 89.1c, which shows how large a gap chance alone produces at this sample size.

At a 90c+ ask: YES floors hit 91.5% (365 legs, mid 91.5c) in slow games, 91.5% (352, 91.7c) in middle games and 91.3% (149, 91.9c) in fast games. NO ceilings hit 92.4%, 92.6% and 95.3% against mids of 92.8c, 92.7c and 93.2c (935, 826 and 464 legs; largest z 1.55).

### 5.2 By market, YES floors [M]

| Market | SLOW | MID | FAST |
|---|---|---|---|
| Points | 89.5% vs 87.9c (152) | 85.1% vs 87.9c (121) | 82.8% vs 88.1c (58) |
| Rebounds | 90.0% vs 89.3c (239) | 89.7% vs 89.5c (243) | 88.5% vs 89.6c (104) |
| Assists | 91.7% vs 90.0c (157) | 90.0% vs 90.8c (140) | 91.3% vs 90.6c (69) |
| Threes | 91.2% vs 88.6c (148) | 90.6% vs 88.4c (106) | 89.6% vs 88.1c (48) |

Hit rate against mean mid, legs in brackets. The largest cell gap is points floors in fast games, −5.3 points on 58 legs in 18 games (z −1.14). Nothing here supports a rule.

### 5.3 Opponent suppression [M]

YES floors against a defence that lengthens possessions (SUPP) hit 89.9% against 89.0c (546 legs, 50 games, z 0.56). Against a QUICK defence they hit 90.1% against 89.2c (513 legs). The contrast is zero. NO ceilings: SUPP 91.7% against 90.4c (z 1.41), QUICK 89.8% against 90.6c (z −0.73). This agrees with CLA-162, where 861 floors and 2,249 ceilings at 90c+ showed no opponent-pace effect [C].

### 5.4 Walk-forward: mid alone against mid plus pace offset [M]

| Legs | n | Games | Slates | Brier, mid | Brier, mid + pace | Change ×10⁴ | z | Slates better |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 4,242 | 77 | 10 | 0.08624 | 0.08641 | +1.74 | +2.46 | 2 of 10 |
| YES floors | 1,332 | 77 | 10 | 0.09128 | 0.09141 | +1.30 | +0.92 | 3 of 10 |
| NO ceilings | 2,910 | 77 | 10 | 0.08393 | 0.08412 | +1.94 | +2.28 | 1 of 10 |

A positive change is worse. The training offsets ranged from −1.6 to +2.5 points and did not carry forward. This is the basis for T1.

### 5.5 Protected legs [M]

351 Protected YES legs in 29 games hit 85.2% against an 88.9c ask (gap −3.7, z −1.65), the shortfall already documented in CLA-295 to CLA-297. By pace cell: FAST 89.2% against 86.1c (65 legs, 4 games), MID 82.8% against 89.3c (215 legs, 18 games, z −2.02), SLOW 88.7% against 90.4c (71 legs, 7 games). The middle cell is the worst, so pace does not order the shortfall. The sample is too small to say more.

### 5.6 Realised pace shock, a hindsight bound [M]

| Side | Shock third | Legs | Games | Hit % | Mid | Gap | z |
|---|---|---:|---:|---:|---:|---:|---:|
| YES floor | SHORT | 516 | 33 | 90.5 | 89.4 | +1.1 | 0.84 |
| YES floor | MID | 437 | 34 | 91.5 | 89.0 | +2.6 | 1.61 |
| YES floor | LONG | 531 | 36 | 89.3 | 89.0 | +0.2 | 0.16 |
| NO ceiling | SHORT | 1,167 | 33 | 91.0 | 90.4 | +0.6 | 0.68 |
| NO ceiling | MID | 1,051 | 34 | 90.7 | 90.4 | +0.3 | 0.25 |
| NO ceiling | LONG | 1,216 | 36 | 90.6 | 90.5 | +0.2 | 0.20 |

A one-SD pace shock is 3.7 possessions, under 4% of a game. A floor priced at 90c already sits far enough below the player's usual output that a 4% change in opportunities rarely decides it. Since perfect knowledge of pace gives no separation, no pre-game pace estimate can. Only 2 of the 88 games went to overtime, so overtime's effect on player legs is not measurable here.

### 5.7 Independence [M]

Same-game pairs of different players, one rung per player, market and side (4,536 legs, 88 games):

| Pair type | Pairs | Correlation | SE | After removing the pace shock |
|---|---:|---:|---:|---:|
| Opposing teams, NO and NO | 27,133 | −0.012 | 0.006 | −0.012 |
| Opposing teams, NO and YES | 25,602 | −0.015 | 0.008 | −0.015 |
| Opposing teams, YES and YES | 5,934 | −0.009 | 0.014 | −0.011 |
| Same team, NO and NO | 23,851 | 0.000 | 0.006 | 0.000 |
| Same team, NO and YES | 22,015 | +0.012 | 0.008 | +0.011 |
| Same team, YES and YES | 5,040 | +0.006 | 0.015 | +0.005 |

Removing each leg's pace-shock third mean changes no cell by more than 0.002, so pace is not a shared factor inside a game.

Different games on the same slate (4,715 legs, 12 slates): all pairs −0.0002 (SE 0.0005); YES with YES −0.0035 (0.0025); two slow games +0.0008 (0.0020); two fast games −0.0071 (0.0068). This matches the cross-game zero in CLA-087 [C]. A ticket with every leg from slow games is no more correlated than a mixed one.

### 5.8 Pace mismatch (lead L1) [M]

| Side | Mismatch cell | Legs | Games | Hit % | Mid | Gap | z |
|---|---|---:|---:|---:|---:|---:|---:|
| YES floor | MATCHED | 582 | 36 | 89.7 | 89.0 | +0.7 | 0.44 |
| YES floor | MID | 577 | 33 | 91.5 | 89.1 | +2.4 | 1.84 |
| YES floor | MISMATCH | 426 | 24 | 86.6 | 89.5 | −2.8 | −1.75 |
| NO ceiling | MATCHED | 1,213 | 36 | 91.9 | 90.6 | +1.3 | 1.56 |
| NO ceiling | MID | 1,243 | 33 | 89.5 | 90.5 | −0.9 | −0.88 |
| NO ceiling | MISMATCH | 1,063 | 24 | 90.6 | 90.2 | +0.4 | 0.42 |

MISMATCH against the other two YES cells combined is −4.3 points with a z of about −2.3 (from the cell standard errors). Reasons not to act: the order across thirds is not monotone, the NO side shows nothing, the cell rests on 24 games, and it is one of 14 contrasts in this brief (a Bonferroni bar of about z 2.9). It is logged as L1.

### 5.9 NBA totals: width of the miss, overtime and the spread band [M]

**Width by pace** (190 games from November 10, both teams with 8+ earlier games, as-of thirds of mean team pace):

| Cell | Games | Mean close | Residual SD | ≥ +15 | ≤ −15 | ≥ +25 | ≤ −25 |
|---|---:|---:|---:|---:|---:|---:|---:|
| SLOW | 99 | 219.9 | 17.0 | 23.2% | 18.2% | 6.1% | 3.0% |
| MID | 57 | 227.4 | 17.7 | 24.6% | 15.8% | 12.3% | 7.0% |
| FAST | 34 | 230.6 | 14.0 | 20.6% | 14.7% | 0.0% | 2.9% |
| All | 190 | 224.0 | 16.8 | 23.2% | 16.8% | 6.8% | 4.2% |

The market moves the line with pace (219.9 to 230.6) and the width of the miss does not shrink in slow games. A fixed-distance tail leg is not safer there. By pace mismatch the SD is 17.0, 16.6 and 16.5.

**Overtime** (344 games): 15 went to overtime (4.4%). Overtime added 22.4 points on average; those games finished 15.3 points over the close on average against −0.9 for regulation games. Four of the 23 finishes at + 25 or more were overtime games. Overtime counts by absolute spread were 3 of 126 (under 4), 7 of 109 (4 to 7.5), 3 of 72 (8 to 11.5) and 2 of 37 (12+), too few to rank the bands.

**Spread band (lead L2).** Found while checking overtime risk:

| Abs. closing spread | Games | ≤ −20 | ≤ −25 | ≥ +20 | ≥ +25 | YES Over − 20 hit | NO Over + 20 hit |
|---|---:|---:|---:|---:|---:|---:|---:|
| Under 4 | 126 | 21 | 18 | 15 | 7 | 83.3% | 88.1% |
| 4 to 7.5 | 109 | 9 | 5 | 12 | 7 | 91.7% | 89.0% |
| 8 or more | 109 | 6 | 2 | 13 | 9 | 94.5% | 88.1% |

The under tail is fatter in close-spread games in both halves of the season (before November 23: 12 of 70 against 12 of 140; after: 9 of 56 against 3 of 78). The over tail is flat. In-sample z for 20+ under: 2.9.

Walk-forward (237 games from November 4, at least 100 earlier games, band rate shrunk with 20 pseudo-games at the pooled rate):

| Leg | Games | Hit % | Pooled forecast | Band forecast | Brier, pooled | Brier, band | z | Slates better |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| YES Over − 20, all | 237 | 92.8 | 87.4 | 87.4 | 0.07078 | 0.06983 | −0.62 | 17 of 35 |
| YES Over − 20, spread under 4 | 86 | 88.4 | 87.5 | 81.9 | 0.10529 | 0.11011 | +1.08 | 9 of 30 |
| YES Over − 20, spread 4+ | 151 | 95.4 | 87.4 | 90.6 | 0.05113 | 0.04689 | −2.82 | 25 of 31 |
| NO Over + 20, all | 237 | 87.3 | 88.9 | 88.8 | 0.11127 | 0.11157 | +1.68 | 17 of 35 |

The direction held out of sample (88.4% against 95.4%, two-sample z 2.0), but the band rule did not beat the pooled rate overall (z −0.62), and the base rate itself drifted from 87.4% to 92.8%. The tracked Kalshi table has no NBA total legs (CLA-344), so there is no test against prices. This is a lead, not a rule.

### 5.10 NHL: low-event games and tail totals [M]

| Event third | Games | Expected events | Realised events | Mean total | NO Over 9.5 | NO Over 8.5 | YES Over 2.5 | YES Over 3.5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| LOW | 132 | 80.4 | 79.6 | 6.40 | 90.9% | 80.3% | 97.7% | 89.4% |
| MID | 172 | 82.8 | 83.3 | 6.39 | 92.4% | 82.6% | 96.5% | 87.2% |
| HIGH | 129 | 85.1 | 84.9 | 6.35 | 90.7% | 78.3% | 96.1% | 87.6% |

Shot-event rate persists (79.6 against 84.9 realised) and carries no information about goals or tails. Low-event matchups are not a booster filter. This agrees with CLA-120, where the xG twin failed on tail totals [C].

### 5.11 Other sports [C]

| Sport | Finding | Source |
|---|---|---|
| NCAAB | Defensive suppression is real (slope 0.81 on opponent possession length, z 10) and additive (no interaction with fast offences, z −0.9). No feature lowered the walk-forward Brier on tail totals. The player-floor effect went to zero once the market-implied team total was in the baseline | CLA-162 |
| NCAAB | Steal-pressure flag: see T5 and L3 | CLA-162, CLA-252 |
| NFL | Plays-per-game pace is priced: r 0.21 with the total line, residual r −0.006 on 1,585 games | CLA-162 |
| NCAAF | Null on 158 games | CLA-162 |
| MLB | No clock-possession construct to suppress; no tempo rule. Out of season | n/a |

### 5.12 Dabble [C]

Dabble NBA legs showed no opponent-pace effect in CLA-162. This brief adds no Dabble test. T8 follows from that and from sections 5.1 to 5.7.

---

## 6. Worked examples

The fixtures are in `CLA-347_scripts/fixtures_tickets_2026-12-27.jsonl`. Player names are placeholders and the prices in the arithmetic are assumed for illustration. They are not tickets to place. Game rows are pre-game December 27 rows.

Stage output for the 12 NBA games: 4 SLOW (OKC@HOU 97.45, CHA@MIA 97.36, BKN@NY 95.23, POR@DET 98.19), 5 MID, 3 FAST (UTAH@SAC 102.04, IND@DEN 100.78, MIN@GS 101.02); 5 MISMATCH; 4 close-spread. Eleven of the 12 rows are `STALE` because NBA summaries on disk stop at December 25.

**Example 1: Kalshi 100x at $2.50, passes (FX1).** Four `*PROT` YES floors from four games (OKC@HOU, BKN@NY, CHA@MIA, IND@DEN) and one NHL NO Over 9.5 booster. Verdict `PASS`. Pace mix is 3 SLOW, 1 FAST, 1 without a row. Two legs carry the L1 flag as `INFO`. With assumed mids of 96c on each floor and 92c on the booster, the ticket estimate is 0.96⁴ × 0.92 = 78.1%. Had the builder applied the largest training offsets from section 5.4 (+1.4 points on the three slow floors, −1.6 on the fast one), the estimate would read 0.974³ × 0.944 × 0.92 = 80.2%. That 2.1-point change has no support, which is why T1 fixes the adjustment at zero.

**Example 2: Kalshi 250x at $2.50, blocked (FX2).** Three legs from OKC@HOU, one of them a YES prop that is not `*PROT`, plus a player NO ceiling. Findings: `YES_PROP_NOT_PROT` BLOCK, `PLAYER_NO_CEILING` BLOCK, `GAME_LEG_CAP` WARN. Fix: use the `*PROT` market for the prop, drop the ceiling, and move one OKC@HOU leg to another game.

**Example 3: Kalshi 500x at $2.50, blocked (FX3).** A YES Over 214.5 on UTAH@SAC (close 234.5, spread 2.5) sits with a SAC player floor, plus an NCAAB total leg. Findings: `NCAAB_NOT_ON_LIVE_TICKETS` BLOCK, `TAIL_TOTAL_SHARES_GAME` WARN, `L2_CLOSE_SPREAD_YES_OVER_FLOOR` INFO. Fix: remove the NCAAB leg and move the player floor to another game. The L2 flag is logged; it does not remove the total leg.

**Example 4: capped rung (S7, T7).** The builder wants a star's points floor at the safest rung and that rung is at its exposure cap. It must not take the next rung up on the same player. The picker takes the highest-mid eligible `*PROT` floor from a game not yet on the ticket. If that game is BKN@NY, the slowest game on the slate at 95.23 expected possessions, the leg is still taken: slow-game floors hit 90.5% against an 89.0c mid.

**Example 5: Dabble (FX4, FX5).** A 15-leg slip is blocked with `DABBLE_NOT_16_LEGS`. The 16-leg slip passes with at most 2 legs per game; its 7 L1 flags are logged and no leg is swapped.

**Example 6: post-mortem.** A points floor misses in a game that ran 5 possessions short. The row gets `PACE_SHORT` with `attribution: "descriptive_only"`. The review should look at minutes, role and foul trouble, because floors missed at the same rate in short and long games (section 5.6).

**Multiplier efficiency.** Ask minus mid was 0.8c to 0.9c on these legs in every pace third. Paying the ask on eight 90c legs costs about (0.900 / 0.891)⁸ = 1.084, or 8% of price, whatever the pace cell. Pace offers no cheaper legs and no reason to accept a wider quote [P on M].

---

## 7. Prototype

`CLA-347_scripts/stage_r_pace_rules.jq` reads CLA-253 `game_side` rows plus ticket rows and writes game, ticket and wave rows. Pseudocode:

```
for each game (two game_side rows, built before tip):
    pace_cell      = SLOW if poss_exp <= 98.50 else FAST if poss_exp >= 100.50 else MID
    mismatch_cell  = MISMATCH if abs(apl_exp - apl_g) >= 0.3433 else MATCHED if <= 0.1697 else MID
    close_spread   = abs(spread) < 4
    prob_adjustment = 0 ; builder_action = "none"
    log_flags      = [L1 if MISMATCH] + [L2 if close_spread]

for each ticket:
    BLOCK  sport outside the six; NCAAB on Kalshi; Kalshi YES player prop not *PROT;
           Kalshi player NO leg; Protected Picks off; Dabble slip not 16 legs; a player twice
    WARN   more than 2 legs in a game (Kalshi) or 3 (Dabble); a total leg sharing its game
    INFO   L1 on a player floor in a MISMATCH game; L2 on a YES Over total in a close-spread game;
           NBA leg with no pace row
    verdict = BLOCK over WARN over PASS ; pace_mix = count of legs by pace cell

for the Kalshi wave (8+ tickets): WARN if any game carries more than 25% of the wave's dollars
```

The stage ran on the December 27 rows and the five fixtures: 12 game rows, verdicts `PASS`, `BLOCK`, `BLOCK`, `BLOCK`, `PASS`, and a wave row marked `NOT_EVALUATED_UNDER_8_TICKETS`. Output: `shadow_cla347_pace_rules_2026-12-27.jsonl`.

`cla347_pace_rules.py` ports the stage, with `--selftest` comparing against that output. It has not been run. It needs a first run and a matching selftest before anyone relies on it.

---

## 8. Shadow-output schema

`cla347.pace_rules.v1`, one row per game:

| Field | Type | Meaning |
|---|---|---|
| `sport`, `slate`, `game_id`, `away`, `home`, `tip_utc` | string | Identity |
| `source_status` | `OK` or `STALE` | `OK` only when both CLA-253 side rows have status `OK`; otherwise `STALE` (a team's recent games are missing from the source) |
| `total`, `spread` | number | Market lines in the source row |
| `poss_exp`, `pace_cell` | number, enum | Section 4 |
| `mismatch_sec`, `mismatch_cell` | number, enum | Section 4 |
| `close_spread` | boolean | Section 4 |
| `prob_adjustment` | 0 | Always zero |
| `builder_action` | `"none"` | Always none |
| `log_flags` | array | `L1_MISMATCH_YES_FLOOR`, `L2_CLOSE_SPREAD_YES_OVER_FLOOR` |
| `shadow_only` | true | |

`cla347.ticketlint.v1`, one row per ticket: `ticket_id`, `venue`, `rung`, `stake_dollars`, `n_legs`, `pace_mix` (legs per pace cell, `NA` without a row), `verdict`, `findings[{code, sev, leg_idx, game_id, n, player}]`, `prob_adjustment: 0`, `shadow_only: true`.

`cla347.wave.v1`, one row per Kalshi wave: `n_tickets`, `wave_dollars`, `cap_share` (0.25), `per_game[{game_id, dollars, share}]`, `over_cap[]`, `verdict`.

`cla347.pm.v1`, post-mortem row per graded leg (specified, not built): leg identity, `pace_cell`, `mismatch_cell`, `close_spread`, `realised_poss`, `shock`, `shock_third`, `overtime`, `tags[]` (`PACE_SHORT`, `PACE_LONG`, `OVERTIME`), `attribution` (`"descriptive_only"` for player legs, `"contributing"` allowed for totals), `hit`, `ask`, `bid`.

---

## 9. Pre-bet audit and post-mortem use

- **Pre-bet.** Run the stage on the candidate tickets after the injury check. A `BLOCK` stops the ticket. A `WARN` needs a one-line reason in the snapshot. `INFO` rows are stored with the immutable pre-bet snapshot and change nothing.
- **Post-mortem.** Join graded legs to the game rows and write `cla347.pm.v1`. Report weekly: hit rate against mid by `pace_cell` and `mismatch_cell` with game-clustered z, the L1 and L2 tallies, and the share of misses by `shock_third`. If the miss share in SHORT games stays near the leg share, pace remains ruled out as a cause.
- **Calibration watch.** If any pace cell's gap passes |z| 3 on 150+ games, open a new brief; do not change a builder from the weekly table.

---

## 10. Promotion criteria and pre-registered tests

A lead moves from shadow to a builder only when all of these hold:

1. A pre-registered forward test reaches game-clustered t ≥ 3.0 at its stop count, read once.
2. The look is counted in the multiple-testing ledger (section 11).
3. In a walk-forward against the mid (or against the pooled rate where no quote exists), the Brier score improves and at least 60% of test slates improve.
4. It is paper-tested on single contracts first.
5. Blaine has seen it and said yes. Results from December 27 onward stay unopened until the holdout is released.

**L1 forward test.** Leg: one YES player floor per player and market, the rung with mid nearest 90c, ask 85c+, width under 5c. Flag: `mismatch_sec ≥ 0.3433`, fixed. Metric: mean (hit − mid), flagged minus unflagged, clustered by game. Stop count: 180 flagged games and 360 unflagged, which gives t = 3 if the true gap is half the measured 4.3 points (about 46 flagged games would do if the gap were as large as measured). Fail and retire if the gap is above −1.0 point at the stop count.

**L2 test.** Step 1: repeat section 5.9 on 2024-25 and 2025-26 closing lines (about 2,460 games), same bands, no retuning; continue only if 20+ under is at least 4 points more frequent at spreads under 4 with z ≥ 3. Step 2: start recording Kalshi NBA total rungs so the leg can be scored against a mid. Step 3: forward test on one YES Over rung per game nearest 20 under the close; 194 close-spread games give t = 3 at the measured 7-point gap and 379 at a 5-point gap. Neither step changes a ticket.

**L3.** Unchanged from CLA-162 section 10.4.

---

## 11. Multiple-testing ledger

This brief ran 14 planned contrasts and about 170 cells in total.

| # | Contrast | Result |
|---|---|---|
| 1, 2 | NBA pace third, YES floors and NO ceilings | null (z about 1.1 and −0.6) |
| 3, 4 | Opponent suppression, YES and NO | null |
| 5 | Walk-forward pace offset against the mid | worse, z +2.5 |
| 6 | Protected YES by pace | no order |
| 7 | Realised shock, YES and NO | null |
| 8 | Same-game pairs, with and without shock | all within ±0.015 |
| 9 | Cross-game pairs by pace cell | zero |
| 10 | Pace mismatch, YES floors | z about −2.3, lead L1 |
| 11 | NBA total residual width by pace | null |
| 12 | NBA total tails by spread band (found after looking at four bands and two tails) | in-sample z 2.9, walk-forward not better than pooled; lead L2 |
| 13 | NBA overtime by spread | too few |
| 14 | NHL tails by event third | null |

With 14 contrasts the Bonferroni bar is about z 2.9. Nothing clears it out of sample.

---

## 12. Limits

- **Short NBA window.** 17 slates and 112 games in December. A gap of 2 to 3 points in a cell of 20 to 40 games is within noise, as the burn-in row shows.
- **Protected legs:** 351 legs in 29 games, scored against the ask because the table has no bid.
- **No right-tail legs** at or under 40c in the tracked table, so T3 rests on CLA-082.
- **No Kalshi NBA total quotes**, so section 5.9 is a comparison of outcome rates, not of prices.
- **NHL:** one partial season, 433 games; the 10+ goal tail has about 37 events.
- **Thirds are uneven** under expanding cuts (99 slow against 34 fast games in the totals table).
- **Shock thirds** are cut on the full sample because they are hindsight by construction.
- **L2 was found after looking**, and its bands were then reduced from four to three.
- **The stage's cuts are frozen** at the December 25 values, and 11 of 12 December 27 rows are stale.
- **Tooling:** the `.jq` stage file and the program text in `analysis_passes.md` were typed after the inline runs and were not re-run from file. The Python port was not run.
- **Not done:** NFL, NCAAF and MLB re-tests; a Dabble join; any test on December 27 or later results.

---

## 13. Files

All under `research/claude_architect/reports/CLA-347_scripts/`:

- `README.md` — inputs, outputs, commands, golden values, traps
- `analysis_passes.md` — jq program text for every pass
- `res_a1` to `res_a6`, `res_b1` to `res_b4`, `res_c1` (`.json`) — results quoted above
- `stage_r_pace_rules.jq` — rule and lint stage (ran inline)
- `cla347_pace_rules.py` — Python port, not executed
- `fixtures_tickets_2026-12-27.jsonl` — five lint fixtures
- `shadow_cla347_pace_rules_2026-12-27.jsonl` — stage output
