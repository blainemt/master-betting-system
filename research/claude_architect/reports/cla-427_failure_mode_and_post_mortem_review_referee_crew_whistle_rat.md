# CLA-427 — Failure-mode and post-mortem review: referee crew whistle rate (catalog NBA-11, NHL-08)

Claude Architect worker 7, written 2026-12-27, 9:59–10:40 PM PT. Research only: no bet, RFQ, production edit, daemon action, database open or commit. Scope: the six core sports; crew data exists before the game only for NBA and NHL, so every measured result is NBA or NHL (section 10 covers the other four). Every placed or tracked result used is from a slate on or before **2026-12-26**; nothing from the sealed Dec 27+ holdout was opened.

Scripts, extracts and the shadow file: `research/claude_architect/reports/CLA-427_scripts/` (the README lists every file, program and check value). Python was refused in this runner, so every number below comes from inline jq programs over JSONL extracts.

Earlier work this builds on: CLA-022 (design), CLA-148 and CLA-156 (walk-forward validation, null), CLA-238 and CLA-246 (shadow prototypes), CLA-333 and CLA-341 (leg-selection rules, null, NHL veto unsupported). Those briefs asked whether crew whistle predicts leg outcomes. This one asks a narrower post-mortem question: **of the legs and tickets that actually lost, how many lost for a reason the crew whistle measures, and would any rule built on it have won more tickets than it cost?**

Evidence tags: **[M]** measured here, **[C]** carried from an earlier brief, **[P]** proposed by judgment.

---

## 0. Verdict

**No crew-whistle rule would have raised ticket hit rates. Keep crew whistle at zero weight in selection, pricing and stake. Add the post-mortem tag in section 11, because it separates whistle-caused misses from the rest at almost no cost.**

The evidence, most important first:

1. **The crew explains about 4% of placed misses.** Of 1,155 unique NBA/NHL leg misses, 42 (3.6%) are *whistle-consistent*: the crew pointed against the leg before the game **and** the game's realised whistle went against it. Realised whistle matters: 44.6% of misses against 34.3% of hits had a wrong-way realised whistle. The pregame crew picks up little of that: it pointed against 18.3% of misses and 16.0% of hits. That ratio of 1.14 moves an 85c leg to about 83.2c, roughly 1.8 points (section 4) [M].
2. **The ticket counterfactuals are lopsided.** No rule rescued more than 4 tickets without being fitted after the fact. The direction-signed veto (R3) touches 259 tickets ($590.62 staked). It would have removed 523 unique legs that hit 434 times (passed winners) to avoid 89 misses, and it rescues 4 tickets. Those 4 tickets come from 3 distinct player legs, and two of them are the same Dec 25 Stirtz 5+ points floor. 253 of the 259 tickets it touches still lose on other legs (section 5) [M].
3. **Walk-forward Brier gains are zero.** On NBA the signed crew term changes Brier by −0.00012 ± 0.00010 (3,428 test legs, 93 games). On NHL it is +0.00026 ± 0.00056 (817 legs, 69 games), and on the Dec 26 forward day it is −0.00535. Two haircut variants are also null: z 0.88 and 0.16 for a HIGH-crew haircut, z −0.27 for an extreme-crew haircut (section 6) [M].
4. **The two cells that look large are not whistle effects.**
   - *NBA legs under high-whistle crews* hit 81.3% against an 86.0% ask (518 legs, 26 games, z −2.6). They lose on both sides at once: headwind −2.7, tailwind −3.6. Legs in games with a high *realised* whistle are fine (−0.7 ± 1.7). Dropping three games takes the cell to −1.5 ± 1.5, and a placebo crew gives +1.4.
   - *NBA 85c+ legs under any extreme crew* (|z| ≥ 1) run −2.3 against +1.8 for MID crews. Within extreme crews, the games with a *normal* realised whistle are the bad ones (−4.0), which is the opposite of what the mechanism predicts. Dropping four games gives −0.4 ± 1.1, and the walk-forward haircut gains nothing.
   - Both cells are game clusters, mostly DEN–LAC Dec 21 (98 unique legs on 31 tickets) and LAL–MIN Dec 16 (section 7) [M].
5. **CLA-333's `W1` cell (points YES under LOW crews) does not survive its own out-of-window data.** In the window it was found in (Dec 3–25) it reads −24.1 ± 5.1 on 10 games. Before that window (Oct 16–Dec 2, 6 games) it is −12.3 ± 15.2. On the Dec 26 forward day it hit 8 of 8. Points YES under HIGH crews, where the whistle should help, is just as bad: −20.4 and −13.1 in the same two periods. Of its 21 misses, 11 came in games with a normal or high realised free-throw count (section 7.3) [M].
6. **Boosters, Dabble and Protected legs: no crew rule.**
   - Placed NHL NO Over totals in HIGH-crew games hit 6 of 7. The BP-88 replay blocked only winners on placed legs: 2 of 2 vetoed and 2 of 2 failed-closed totals hit.
   - Dabble NHL legs show no direction: headwind −2.9 ± 6.8, tailwind −4.3 ± 6.4, 318 legs.
   - Protected NBA YES legs under extreme crews sit on 7 games only (section 8–9) [M].

What would actually have raised hit rates is outside this feature: **same-game concentration and leg reuse across tickets**. One game (DEN–LAC, Dec 21) put 98 unique legs on 31 tickets and missed 25 against 14.0 expected. The Dec 25 Stirtz 5+ points floor, standard and Protected, sat on 7 tickets carrying $32.92 of stake, and all 7 died on it (section 12).

---

## 1. Sources, seals and joins

| Source | What it gives | Dates | Rows used |
|---|---|---|---:|
| `CLA-305_scripts/ticket_legs_rung.jsonl` | every leg of 561 graded Kalshi tickets: ticker, side, ask, result, stake, Protected flag | Sep 23 – Dec 26 | 18,202 ticket-legs |
| `CLA-238_scripts/crew_nba.jsonl` | NBA as-of crew whistle z (season-centred, shrink K 100), realised whistle, FTA and points residuals | Oct 20 – Dec 25 | 344 games |
| `CLA-238_scripts/shadow_crew_games_dec2026.jsonl` | NBA pregame crews with z (Dec 26 used) | Dec 26 | 8 games |
| `CLA-341_scripts/gz.jsonl` + `CLA-246_scripts/games_all.jsonl` | NHL as-of crew z (power-play chances per 60, K 100, carry 0.6) with teams, realised power-play chances per 60 | Oct 1 – Dec 22 | 592 games (477 rated) |
| `CLA-246_scripts/shadow_ref_games_dec2026.jsonl` | NHL pregame crews with z (Dec 26 used) | Dec 26 | 11 games |
| `CLA-341_scripts/placed_nhl_crew.jsonl` | placed NHL legs with the replayed BP-88 veto state | Dec 1 – Dec 22 | 747 legs |
| `CLA-341_scripts/dabble_nhl_crew.jsonl` | graded Dabble NHL legs with crew z | Oct 28 – Dec | 318 with z and model p |
| `CLA-333` report §3.9 | graded Dabble NBA legs by crew bucket | Nov 28 – Dec 11 | 362 [C] |

**Seal.** The newest slate read is Dec 26. No Dec 27 receipt, tracker row or box score was opened.

**Leak control.** The crew z is strictly prior-date. For Oct 20 – Dec 25 NBA and Oct 1 – Dec 22 NHL it is computed on the post-game crew list. Pregame NBA crews equal the post-game list in 59 of 60 games, and NHL pregame crews are fetched about 8:30–10:35 AM PT on game day [C], so the crew identity was knowable before every placed leg on those dates. Dec 26 uses the pregame snapshots. Realised whistle (`ew`, `ef`, `ppo60`) is used **only** for failure attribution and the oracle bound in section 4, never as a feature.

**Join.** Kalshi game segment (`26DEC21DENLAC`) matched on date token plus team codes in either order, with ESPN→Kalshi code maps (NBA `GS→GSW`, `NY→NYK`, `SA→SAS`, `NO→NOP`, `UTAH→UTA`, `WSH→WAS`; NHL `LAK→LA`, `NJD→NJ`, `SJS→SJ`, `TBL→TB`). Every matched leg matched on its own date; no ±1-day fallback fired.

| Sport | Ticket-legs | HIGH | MID | LOW | No crew | Why no crew |
|---|---:|---:|---:|---:|---:|---|
| NBA | 10,206 | 1,303 | 4,906 | 1,446 | 2,551 | ESPN summaries missing for Nov 18–30, Dec 22, Dec 23 |
| NHL | 3,715 | 336 | 1,705 | 561 | 1,113 | early-season crews with under 10 effective games (unrated) |

Buckets: HIGH z ≥ +1.0, LOW z ≤ −1.0, MID between (CLA-238/CLA-333 cuts, not tuned here).

**Whistle sign** (pre-registered by mechanism; +1 means more whistles help the leg): NBA points, PRA, game and team totals (full, 1H, 1Q) +1 for YES and −1 for NO; NBA assists −1 for YES; NHL points, goals, assists, totals, team totals +1 for YES. Rebounds, threes, steals, blocks, spreads and moneylines are 0 (no clean mechanism). **Crew direction**: HEAD if sign × z ≤ −1, TAIL if ≥ +1, NEUT between, NOSIGN when the sign is 0.

---

## 2. Ticket failure anatomy (561 tickets, Sep 23 – Dec 26) [M]

| Item | Count |
|---|---:|
| Tickets | 561 |
| Won (every leg hit) | 10 |
| Lost with exactly one missed leg | 40 |
| Tickets with at least one NBA or NHL leg | 467 |

The 40 single-miss tickets are the only ones a single-leg rule could flip by itself. Their missed leg:

| Missed leg's crew direction | Tickets | Notes |
|---|---:|---|
| HEAD (crew pointed against the leg) | 4 | Adebayo 10+ pts (Dec 1, z −1.69, realised FTA +0.5, so not the whistle), Dosunmu 10+ pts (Dec 1, z −2.05, FTA −6.4), Stirtz 5+ pts on two tickets (Dec 25, z −3.24, FTA −7.3; CLA-421 also attributes it to 0-for-5 from three on normal attempts) |
| TAIL (crew pointed for the leg) | 5 | four distinct NBA legs in high-whistle games (two points floors, one game total, one team total); one floor sat on two tickets |
| NEUT | 8 | |
| NOSIGN (rebounds, threes, spreads, moneylines) | 8 | |
| NBA/NHL leg, no rated crew | 9 | |
| Other sport | 6 | NCAAB 3, NFL 2, NCAAF 1 |

**HEAD (4) is no more common than TAIL (5) among decisive misses.** The crew direction does not separate the misses that cost tickets.

---

## 3. Calibration of placed legs by crew (unique leg-sides, ask not null) [M]

Diff = hit rate minus mean ask, in points. SE is game-clustered.

### 3.1 By bucket and direction

| Sport | Cell | Legs | Games | Hit | Ask | Diff | SE |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA | all | 5,077 | 194 | 86.4% | 86.5% | −0.1 | 0.7 |
| NBA | HIGH | 518 | 26 | 81.3% | 86.0% | −4.7 | 1.8 |
| NBA | MID | 2,420 | 136 | 87.6% | 85.7% | +1.9 | 0.7 |
| NBA | LOW | 680 | 31 | 86.8% | 87.2% | −0.4 | 1.4 |
| NBA | HEAD | 287 | 49 | 82.9% | 85.7% | −2.7 | 2.2 |
| NBA | TAIL | 260 | 47 | 82.7% | 86.3% | −3.6 | 2.6 |
| NBA | NEUT | 1,116 | 128 | 85.8% | 84.5% | +1.2 | 1.1 |
| NBA | NOSIGN | 1,955 | 176 | 88.0% | 86.9% | +1.1 | 0.8 |
| NHL | all | 1,373 | 183 | 85.0% | 84.4% | +0.6 | 1.1 |
| NHL | HIGH | 102 | 12 | 78.4% | 84.8% | −6.4 | 3.2 |
| NHL | MID | 552 | 98 | 84.8% | 84.5% | +0.2 | 1.7 |
| NHL | LOW | 210 | 34 | 88.1% | 84.1% | +4.0 | 1.9 |
| NHL | HEAD | 95 | 18 | 76.8% | 84.2% | −7.4 | 3.0 |
| NHL | TAIL | 189 | 32 | 91.0% | 84.8% | +6.2 | 1.6 |

NBA HEAD and TAIL are both below the ask, by about the same amount. A whistle effect would push them apart. NHL HEAD and TAIL do split the way the mechanism says, but at three to five times the size the mechanism allows (section 4.2). The NHL HEAD cell is one game: SEA–SJ on Dec 8 carried 43 of its 95 legs and 9 of its misses. Without it, HEAD reads −4.8 ± 4.6. On the Dec 26 forward day NHL HEAD legs hit 11 of 11 (+11.5) [M].

### 3.2 The 85c+ and 90c+ legs the research priority asks about

| Sport | Bucket | 85c+ legs (games) | Diff ± SE | Brier | 90c+ legs (games) | Diff ± SE | Brier |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA | HIGH | 358 (24) | −3.4 ± 1.8 | 0.1141 | 207 (21) | −4.1 ± 2.2 | 0.1029 |
| NBA | MID | 1,643 (129) | +1.8 ± 0.6 | 0.0693 | 1,042 (123) | +1.6 ± 0.7 | 0.0545 |
| NBA | LOW | 496 (28) | −1.7 ± 1.6 | 0.0973 | 320 (28) | −3.5 ± 1.7 | 0.0952 |
| NHL | HIGH | 62 (9) | −1.5 ± 3.2 | 0.0860 | 45 (6) | −0.2 ± 3.2 | 0.0646 |
| NHL | MID | 329 (67) | +1.2 ± 1.9 | 0.0797 | 178 (37) | +1.3 ± 2.2 | 0.0582 |
| NHL | LOW | 125 (24) | +7.2 ± 1.6 | 0.0377 | 59 (20) | +4.4 ± 2.5 | 0.0356 |

At 90c+, NBA HEAD and TAIL legs read −6.7 ± 3.4 and −6.7 ± 4.1: the same size in opposite crew directions. Section 7 tests the "extreme crew, any direction" reading and rejects it.

### 3.3 Protected YES legs (NBA; no NHL Protected series exists [C])

| Bucket | Legs | Games | Hit | Ask | Diff | SE |
|---|---:|---:|---:|---:|---:|---:|
| HIGH | 92 | 3 | 75.0% | 87.2% | −12.2 | 4.8 |
| MID | 303 | 14 | 86.8% | 88.2% | −1.4 | 1.7 |
| LOW | 89 | 4 | 84.3% | 89.0% | −4.7 | 3.7 |

Protected legs began in mid-December, so the extreme-crew cells are 3 and 4 games. The shortfall at HIGH is the known Protected points/rebounds gap (CLA-394: it is shared by standard YES legs) on three slates. It is not a whistle pattern: HIGH should *help* points floors.

### 3.4 By leg class (cells with 5+ legs; full table in the pass output)

Selected rows (NBA unless marked):

| Class | HIGH diff (legs, games) | MID diff | LOW diff (legs, games) |
|---|---:|---:|---:|
| PTS YES, standard (sign +1) | −3.0 (19, 11) | +4.6 | −19.1 (35, 14) |
| PTS YES, Protected (sign +1) | −16.9 (22, 3) | −4.9 | −19.2 (19, 4) |
| PTS NO (sign −1) | −2.7 (75, 12) | +1.7 | +1.0 (86, 21) |
| AST NO (sign +1) | −7.6 (37, 12) | −1.7 | +1.9 (52, 18) |
| REB YES (no sign) | +0.3 (47, 17) | +1.0 | +6.5 (86, 22) |
| REB YES, Protected | −14.9 (27, 3) | +2.5 | −0.1 (32, 4) |
| 3PT YES (no sign) | −13.0 (38, 11) | +3.3 | +3.8 (37, 16) |
| NHL PTS NO (sign −1) | −14.2 (33, 6) | +2.5 | +5.0 (132, 21) |
| NHL GOAL NO (sign −1) | +1.1 (26, 3) | −2.3 | +15.0 (31, 3) |

Points YES floors miss under LOW **and** HIGH crews, and so do the unsigned classes (threes, Protected rebounds). That is a game-cluster pattern, not a whistle pattern.

---

## 4. Mechanism and attribution: how much of a miss can the whistle explain? [M]

### 4.1 Crew → realised whistle (all 2026-27 games in the table)

| Sport | Outcome per unit crew z | Slope | Games |
|---|---|---:|---:|
| NBA | game fouls vs league | +1.10 | 344 |
| NBA | game FTA vs league | +1.32 | 344 |
| NHL | power-play chances per 60 | +0.43 | 477 |

These match CLA-238/CLA-246 (NBA +1.32 fouls, +1.50 FTA; NHL +0.46 chances per 60) [C].

### 4.2 Realised-whistle oracle: the most any whistle forecast could buy

Legs with a whistle sign, split by the game's **realised** whistle (post-game information, so this is an upper bound, not a rule):

| Sport | Realised whistle vs leg | Legs | Games | Diff | SE |
|---|---|---:|---:|---:|---:|
| NBA | wrong way, 4+ FTA | 474 | 101 | −4.3 | 1.9 |
| NBA | within ±4 FTA | 472 | 46 | +1.4 | 2.2 |
| NBA | right way, 4+ FTA | 571 | 113 | +1.6 | 1.4 |
| NHL | wrong way (tercile) | 407 | 68 | −6.2 | 2.3 |
| NHL | middle tercile | 285 | 43 | −1.6 | 2.3 |
| NHL | right way (tercile) | 542 | 74 | +7.4 | 1.4 |

A perfect whistle forecast would separate legs by about 6 points (NBA) and 13.6 points (NHL). The crew captures only part of that:

- **NBA.** The crew moves FTA by 1.3 per z against a realised spread of 8+ FTA between the oracle groups. In the placed games, realised FTA residuals were −0.94 (HIGH), −0.65 (MID) and −1.47 (LOW). HIGH and LOW crews differ by only 0.5 FTA in the games we actually bet. Implied leg effect: under 1 point.
- **NHL.** The oracle slope is +2.26 points per extra power-play chance per 60 in the leg's direction (1,234 legs). The crew adds 0.43 chances per z. Implied leg effect: about **1.0 point per z**, so +2.0 points for the mean HIGH crew (z 2.04) and 1.4 for the mean LOW crew (z −1.43). The measured NHL HEAD −7.4 and TAIL +6.2 are three to five times that.

### 4.3 Attribution of every placed miss (shadow rows, section 11)

| Failure cause (unique NBA/NHL leg misses) | Count | Share |
|---|---:|---:|
| `WHISTLE_CONSISTENT`: crew HEAD and realised whistle wrong way | 42 | 3.6% |
| `CREW_PREDICTED_NOT_REALIZED`: crew HEAD, realised whistle normal or helpful | 47 | 4.1% |
| `WHISTLE_UNPREDICTED`: realised whistle wrong way, crew not HEAD | 201 | 17.4% |
| `NOT_WHISTLE`: signed leg, realised whistle not wrong way | 240 | 20.8% |
| `NOSIGN`: rebounds, threes, spreads, moneylines | 469 | 40.6% |
| `CREW_UNKNOWN`: no rated crew | 156 | 13.5% |
| Total | 1,155 | |

Among rated signed legs with a realised whistle (480 misses, 2,479 hits):

| | Misses | Hits | Ratio |
|---|---:|---:|---:|
| Crew HEAD | 18.3% | 16.0% | 1.14 |
| Realised whistle wrong way | 44.6% | 34.3% | 1.30 |
| Both | 8.8% | 6.7% | 1.31 |

A likelihood ratio of 1.14 turns an 85c leg into about 83.2c, roughly −1.8 points, which is what section 4.2 predicts. The realised whistle is a real cause of misses: 214 of 480 misses had it, 4 in 10 more often than hits did. **The pregame crew cannot see most of it.**

---

## 5. Two-sided ticket counterfactuals [M]

Each rule drops its flagged legs from every ticket. A ticket is **rescued** if it lost, every miss is flagged, and at least 2 legs remain. Net = stake ÷ product of the remaining asks − stake (fees ignored). Where a ticket has null asks this is an upper bound; the $24.99 Dec 25 ticket has null asks and shows $0. **Passed winners** are flagged unique legs that hit.

| Rule | Flagged unique legs | Hit / miss | Hit rate vs ask | Tickets touched | Stake touched | Won tickets touched | Rescued | Net on rescued | Still lost |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| R1 NHL headwind veto | 182 | 147 / 35 | 80.8% vs 84.7% | 72 | $159.55 | 2 | 0 | $0 | 70 |
| R2 NBA points YES under LOW (`W1` as a veto) | 93 | 67 / 26 | 72.0% vs 83.6% | 71 | $184.04 | 0 | 4 | $113.76 | 67 |
| R3 headwind veto, both sports | 523 | 434 / 89 | 83.0% vs 85.4% | 259 | $590.62 | 2 | 4 | $113.76 | 253 |
| R4 any leg under an extreme crew, \|z\| ≥ 1.5 | 803 | 679 / 124 | 84.6% vs 86.4% | 250 | $552.62 | 2 | 9 | $57.67 | 238 |
| R5 NHL NO Over total under HIGH (BP-88 analogue) | 11 | 10 / 1 | 90.9% vs 85.4% | 20 | $63.93 | 0 | 0 | $0 | 20 |
| R6 any NBA leg under HIGH (post hoc) | 637 | 519 / 118 | 81.5% vs 86.0% | 187 | $482.03 | 2 | 9 | $318.30 | 176 |

What the "rescues" are:

- **R2 and R3** rescue the same 4 tickets.
  - Two $1.01 Dec 1 six-leg tickets (+$0.37 and +$0.38): Adebayo and Dosunmu 10+ points.
  - The $24.99 Dec 25 five-leg ticket (null asks).
  - A $1.50 Dec 25 19-leg Protected ticket (+$113.01).
  - The last two share one leg, Stirtz 5+ points. Ex ante, R2's cell is not out of sample (section 7.3).
- **R4** rescues 9. Three of them have 34–35 legs and lose 24–32 of those legs to the rule, so the "rescued" ticket is a different ticket. Its $57.67 is mostly the Stirtz $1.50 ticket (+$37.88) and one $2.50 35-leg ticket (+$15.16).
- **R6** rescues 9 tickets for +$318.30. It was chosen after seeing the bucket table, and its cell fails the placebo and leave-games-out checks (section 7.1). Its biggest rescues are Oct 31 and Nov 4 19–21-leg longshots (+$107.19, +$79.24, +$48.13, +$31.34). On every one of them the crew pointed *for* the missed leg (TAIL: points floors, a game Over and a team-total Over under HIGH crews). R6 catches them only because it drops every leg in a HIGH game, whatever the direction.
- **R5** (the deployed NHL idea) rescues nothing and removes 10 winners.

**Multiplier efficiency.** Dropping legs from the two won tickets that R3 touches would have cost $3.33 of payout; R4, $4.77. Small, because only 10 tickets won at all. The real cost of every rule is the passed winners. Replacing 434 hitting legs (R3) means finding 434 legs that hit more often than 83%, at the same price, outside the flagged games.

---

## 6. Walk-forward (chronological, information before the slate only) [M]

Blocks by slate date: 1 = Oct 13 – Nov 30, 2 = Dec 1–10, 3 = Dec 11–18, 4 = Dec 19–26. Expanding window: fit on earlier blocks, score the next. Baseline is the ask (on these placed legs the ask is the only price on every row).

### 6.1 Signed offset-logit term, logit p = logit(ask) + b·(sign × z)

| Sport | Test block | Train legs | Test legs | b | Brier at ask | Brier with term |
|---|---:|---:|---:|---:|---:|---:|
| NBA | 2 | 1,649 | 757 | −0.137 | 0.10962 | 0.11029 |
| NBA | 3 | 2,406 | 918 | +0.019 | 0.10244 | 0.10241 |
| NBA | 4 | 3,324 | 1,753 | +0.045 | 0.11172 | 0.11167 |
| NHL | 2 | 556 | 342 | +0.137 | 0.14045 | 0.13963 |
| NHL | 3 | 898 | 250 | +0.218 | 0.11760 | 0.11665 |
| NHL | 4 | 1,148 | 225 | +0.230 | 0.08557 | 0.08691 |

| Pooled | Test legs | Games | Brier gain | SE | z | Dec 26 only |
|---|---:|---:|---:|---:|---:|---:|
| NBA | 3,428 | 93 | −0.00012 | 0.00010 | −1.19 | −0.00022 (301 legs) |
| NHL | 817 | 69 | +0.00026 | 0.00056 | +0.47 | −0.00535 (51 legs) |

The NBA slope flips sign between folds. The NHL slope is stable at 0.14–0.23 per z. At an 85c leg that is 1.7–2.9 points per z, above the 1-point mechanism bound, and the latest fold and the forward day both get worse. This repeats CLA-246, where a term fitted on Dec 8–18 NO legs made Dec 26 worse (0.12126 → 0.12428) [C].

### 6.2 Haircut variants (both chosen after seeing section 3; counted in the ledger)

| Variant | Test legs | Haircuts learned (points) | Brier gain | SE | z |
|---|---:|---|---:|---:|---:|
| NBA HIGH-bucket haircut, all legs | 3,428 (405 HIGH) | −4.4, −2.7, −1.7 | +0.00015 | 0.00018 | 0.88 |
| NHL HIGH-bucket haircut, all legs | 817 (74 HIGH) | −9.4, −9.2, −9.1 | +0.00011 | 0.00070 | 0.16 |
| NBA extreme (\|z\| ≥ 1) minus MID haircut, 85c+ | 1,900 | −5.2, −3.9, −2.4 | −0.00010 | 0.00038 | −0.27 |

Nothing reaches z 1. Brier at the ask is not beaten.

---

## 7. The leads, checked and killed [M]

### 7.1 NBA legs under HIGH crews (−4.7 ± 1.8, 26 games)

| Check | Result |
|---|---|
| Direction | HEAD −2.7, TAIL −3.6; YES −6.6, NO −2.9. Not directional |
| Realised whistle inside HIGH-crew games | realised high (4+ fouls over league) −5.6 ± 2.9; realised normal −3.3 ± 2.4. No mediation |
| Realised high whistle, any crew | −0.7 ± 1.7 against +1.2 for normal. Busy whistles do not sink legs |
| Leave one game out | −5.2 to −3.2. No single game |
| Drop the three worst games (DEN–LAC Dec 21, LAL–MIN Dec 16, PHX–POR Oct 21) | −1.5 ± 1.5 |
| Placebo (each game takes the next game's crew z) | +1.4 ± 1.3 |
| By period | Oct 16–Dec 2 −3.9 ± 4.2 (15 games); Dec 3–25 −4.5 ± 2.2 (10); Dec 26 −8.1 (1) |
| Walk-forward haircut | z 0.88 (section 6.2) |

Three games with heavy leg loads (98, 57 and 21 unique legs) produce the cell. DEN–LAC alone missed 25 against 14.0 expected.

### 7.2 NBA 85c+ legs under any extreme crew (\|z\| ≥ 1)

| Check | Result |
|---|---|
| Extreme vs MID | −2.3 ± 1.2 (865 legs, 52 games) vs +1.8 ± 0.6 (1,650, 129) |
| By period | Oct 16–Dec 2 −2.5 vs +2.8; Dec 3–25 −1.6 vs +1.6; Dec 26 −8.8 vs −0.3 (2 and 6 games) |
| Placebos (shift 1 and shift 3) | −0.2 ± 1.2, −0.3 ± 1.1 |
| Drop the four worst games | −0.4 ± 1.1 |
| Mediation | extreme crew + realised extreme whistle −0.9 ± 1.5; extreme crew + realised normal whistle **−4.0 ± 2.1**; MID crew + realised extreme whistle +2.2 ± 0.9 |
| Walk-forward haircut | z −0.27 |

The same sign shows in every period, which kept this alive longest. But the realised whistle runs backwards: the extreme-crew games that went bad were the ones where the whistle did *not* deviate. Four games carry the difference, and the haircut gains nothing out of sample. Whatever these games share (heavy leg loads on national-TV games are one candidate), it is not the whistle. Logged as `X1`, tag only.

### 7.3 CLA-333 `W1`: points YES under LOW crews

| Period | Legs | Games | Hit | Ask | Diff | SE |
|---|---:|---:|---:|---:|---:|---:|
| Oct 16 – Dec 2 (outside CLA-333's window) | 18 | 6 | 66.7% | 78.9% | −12.3 | 15.2 |
| Dec 3 – Dec 25 (CLA-333's window) | 39 | 10 | 61.5% | 85.6% | −24.1 | 5.1 |
| Dec 26 (forward) | 8 | 1 | 100% | 84.9% | +15.1 | — |
| Same class under HIGH crews (tailwind), Oct 16 – Dec 2 | 7 | 4 | 57.1% | 77.6% | −20.4 | 11.9 |
| Same class under HIGH crews, Dec 3 – Dec 25 | 32 | 8 | 71.9% | 85.0% | −13.1 | 8.2 |
| Same class under MID crews, all periods | 236 | 69 | | | −1.3 to +4.0 | |

Of the 21 `W1` misses with a box, 10 came in games with low realised FTA (4+ under league) and 11 did not. Among `W1` *hits* the share is similar: 16 of 36. **Points floors in extreme-crew games underperform in both crew directions.** `W1` stays a warning only if CLA-333's tie-break is wanted; this brief adds no support for it.

### 7.4 NHL headwind and tailwind (HEAD −7.4, TAIL +6.2)

- HEAD without SEA–SJ Dec 8 is −4.8 ± 4.6. In Oct–Nov it is −10.8 ± 7.6 on 11 games; in December −6.0 ± 3.5 on 7; on Dec 26, 11 of 11 hit.
- TAIL is mostly points NO ceilings under LOW crews. It holds at +6.9 ± 2.0 without the two heaviest dates (Nov 27–28).
- The LOW-minus-MID gap for points NO is +2.5 ± 3.2, close to the 1.4-point mechanism bound and not significant.
- The strongest single number in section 3.2, NHL 85c+ legs under LOW crews at +7.2 ± 1.6 (125 legs, 24 games), is 108 player NO ceilings (points 82, goals 22, assists 4). It holds in Oct–Nov (+5.8 ± 2.1) and December (+8.9 ± 1.8), but the signed walk-forward that would exploit it fails the latest fold. The 21 legs in that cell that a live ticket may still carry (spreads, totals, team totals, moneyline) read +4.8 ± 4.9 on 11 games.
- The walk-forward term fails the latest fold and the forward day (section 6.1).
- **It is moot for live tickets.** Player NO ceilings are banned by standing order ("No player NO ceiling traps"). No NHL Protected series exists, so NHL YES player props cannot go on a Kalshi ticket either [C, CLA-341]. Nothing remains for an NHL player-leg crew rule to act on.

---

## 8. Tail-total and spread boosters [M]

**NHL, placed legs, by our crew bucket:**

| Leg | HIGH | MID | LOW |
|---|---|---|---|
| NO Over total | 6 of 7, 85.7% vs 85.4% | 37 of 47, 78.7% vs 82.9% | 10 of 12, 83.3% vs 86.3% |
| YES Over total | 6 of 6 | 33 of 39 | 5 of 5 |
| Spread NO | 7 of 9 | 35 of 41 | 10 of 13 |

**BP-88 deployed veto, replayed on placed NHL legs (CLA-341 extract, Dec 1–22):**

| Leg | Vetoed | Failed closed | Kept |
|---|---|---|---|
| NO Over total | 2 of 2 hit | 2 of 2 hit | 10 of 12 hit |
| Spread NO | 6 of 7 hit | 1 of 1 hit | 12 of 14 hit |

On placed legs the veto and its fail-closed path removed only winning totals legs. Across 4,011 historical games NO Over 9.5 hits 92.8% under HIGH crews and 92.7% under MID [C, CLA-341]. A perfect whistle forecast is worth at most 0.4 points on that leg [C]. CLA-333's recommendation stands and is Blaine's decision: demote the NHL referee veto to a warning, and fix the name lookup that fails closed on "T.J. Luxmore" and "Frederick L’Ecuyer".

**NBA totals:** 6 YES Over legs under HIGH crews (3 hit), 16 under LOW (15 hit), 9 and 12 NO legs, all hit. Cells of 4–12 games, no rule.

---

## 9. Dabble 16-leg accuracy [M, C]

NHL Dabble legs with crew z (CLA-341 extract), hit minus model p, game-clustered. Pre-registered sign: points, goals, assists and shots +1 for More.

| Cell | Legs | Games | Hit | Model p | Diff | SE |
|---|---:|---:|---:|---:|---:|---:|
| All | 318 | 129 | 68.2% | 69.9% | −1.6 | 2.8 |
| HEAD | 53 | 24 | 64.2% | 67.1% | −2.9 | 6.8 |
| NEUT | 189 | 80 | 70.4% | 70.6% | −0.2 | 3.4 |
| TAIL | 76 | 36 | 65.8% | 70.1% | −4.3 | 6.4 |
| HEAD, legs that made the 16 | 44 | 21 | 63.6% | 63.9% | −0.3 | 7.7 |

NBA Dabble (362 legs, Nov 28–Dec 11): no cell near significance [C, CLA-333 §3.9]. **No Dabble rule.** Slips stay exactly 16 legs; crew whistle never decides which 16.

---

## 10. The other four core sports

| Sport | Placed ticket-legs | Crew data | Verdict |
|---|---:|---|---|
| NFL | 2,411 | referee in `nfl_games.csv` for 65 games of 2026, through Oct 8 only; no penalty counts anywhere on disk; referee persistence in total-minus-close r −0.02 [C, CLA-148] | not joinable to the December tickets; carried null |
| NCAAB | 1,323 | post-game ESPN officials only; no pregame assignments anywhere on disk [C, CLA-238] | any crew rule is unimplementable before tip; NCAAB is also excluded from live tickets |
| NCAAF | 534 | ESPN summaries list no officials (0 of 314) [C] | no data |
| MLB | 9 (one ticket) | umpire terms rejected four times [C] | out of season, nothing to review |

CLA-344's NCAAB lead (NO Over tails when *team* foul rates imply a high whistle, z 2.4) is a team-matchup feature, not a crew feature, and is tracked there.

---

## 11. What to implement: a post-mortem tag, not a selection rule

### 11.1 The tag (shadow only, zero weight)

For every placed leg, the post-mortem records the crew, the crew direction, the realised whistle and a failure cause. It changes no price, stake or selection. Its use is to stop the same mistake being re-litigated: when a ticket dies on a points floor in a "low-whistle" game, the tag says in one field whether the whistle had anything to do with it.

**Exact definitions**

| Field | Definition |
|---|---|
| `crew_z` | CLA-238 (NBA) / CLA-246 (NHL) stage B index, centred and scaled on rated games of the current season strictly before the slate; the pregame crew from `research/context/<date>.json`, scored with the latest snapshot dated before the slate |
| `crew_bucket` | HIGH z ≥ 1.0, LOW z ≤ −1.0, MID otherwise, UNK if no usable crew (fewer than 10 effective games for any referee, or no pregame snapshot) |
| `whistle_sign` | table in section 1 |
| `crew_direction` | HEAD sign × z ≤ −1, TAIL ≥ +1, NEUT between, NOSIGN when the sign is 0, UNK |
| `realized_whistle` | NBA: game FTA minus league season-to-date mean (`fta_resid`); NHL: power-play chances per 60 (`pp_per60`) |
| `realized_direction` | NBA WRONG if sign × fta_resid ≤ −4, RIGHT if ≥ +4; NHL WRONG if (sign +1 and pp60 ≤ 4) or (sign −1 and pp60 ≥ 6), RIGHT for the mirror; NEUTRAL otherwise; NA when the sign is 0 or there is no box |
| `failure_cause_whistle` (misses only) | WHISTLE_CONSISTENT (HEAD and WRONG), CREW_PREDICTED_NOT_REALIZED (HEAD, not WRONG), WHISTLE_UNPREDICTED (not HEAD, WRONG), NOT_WHISTLE, NOSIGN, CREW_UNKNOWN |

### 11.2 Shadow schema `cla427.crew_whistle.pm_leg.v1`

```json
{
  "schema_version": "cla427.crew_whistle.pm_leg.v1", "mode": "shadow",
  "slate_date": "2026-12-25", "sport": "NBA",
  "ticker": "KXNBAPTSPROT-26DEC25OKCMIN-OKCBSTIRTZ14-5", "series": "KXNBAPTSPROT",
  "leg_class": "PTS", "side": "yes", "is_prot": true, "ask": 0.80, "result": 0,
  "n_tickets": 3, "stake_usd": 4.48, "game_id": "401909100",
  "crew_z": -3.2437, "crew_src": "postgame_crew_asof", "crew_bucket": "LOW",
  "whistle_sign": 1, "crew_direction": "HEAD",
  "realized_whistle": {"kind": "fta_resid", "v": -7.3253}, "realized_direction": "WRONG",
  "failure_cause_whistle": "WHISTLE_CONSISTENT",
  "rule_hits": {"R1_nhl_head": false, "R2_nba_pts_yes_low": true, "R3_head_both": true, "R4_extreme_15": true,
                "R5_nhl_total_no_high": false, "R6_nba_high_any": false, "X1_nba_extreme_85": false},
  "promoted": false, "weight": 0, "p_shift": 0, "stake_delta_usd": 0, "action": "LOG_ONLY"
}
```

The file `CLA-427_scripts/shadow_pm427_legs_through_20261226.jsonl` holds 7,675 such rows (every unique NBA/NHL leg-side placed Oct 13 – Dec 26). In live use `crew_src` must read `pregame_snapshot`. The post-game crew is acceptable only for back-filling dates before Dec 8.

### 11.3 Prototype (Python, unexecuted here; the jq in the README is the reference)

```python
SIGN = {  # (sport, leg_class) -> sign for YES; NO is the negative
    ("NBA", "PTS"): 1, ("NBA", "PRA"): 1, ("NBA", "TOTAL"): 1, ("NBA", "TEAMTOTAL"): 1,
    ("NBA", "1HTOTAL"): 1, ("NBA", "1QTOTAL"): 1, ("NBA", "AST"): -1,
    ("NHL", "PTS"): 1, ("NHL", "GOAL"): 1, ("NHL", "AST"): 1, ("NHL", "TOTAL"): 1, ("NHL", "TEAMTOTAL"): 1,
}

def leg_class(series: str) -> str:
    s = series.replace("PROT", "")
    for p in ("KXNBA", "KXNHL"):
        if s.startswith(p):
            return s[len(p):]
    return s

def whistle_sign(sport, cls, side):
    base = SIGN.get((sport, cls), 0)
    return base if side == "yes" else -base

def bucket(z):
    if z is None: return "UNK"
    return "HIGH" if z >= 1.0 else "LOW" if z <= -1.0 else "MID"

def crew_direction(sign, z):
    if z is None: return "UNK"
    if sign == 0: return "NOSIGN"
    x = sign * z
    return "HEAD" if x <= -1.0 else "TAIL" if x >= 1.0 else "NEUT"

def realized_direction(sport, sign, fta_resid=None, pp60=None):
    if sign == 0: return "NA"
    if sport == "NBA":
        if fta_resid is None: return "NA"
        r = sign * fta_resid
        return "WRONG" if r <= -4 else "RIGHT" if r >= 4 else "NEUTRAL"
    if pp60 is None: return "NA"
    if (sign == 1 and pp60 <= 4) or (sign == -1 and pp60 >= 6): return "WRONG"
    if (sign == 1 and pp60 >= 6) or (sign == -1 and pp60 <= 4): return "RIGHT"
    return "NEUTRAL"

def failure_cause(result, sign, bk, cdir, rdir):
    if result == 1: return None
    if sign == 0: return "NOSIGN"
    if bk == "UNK": return "WHISTLE_UNPREDICTED" if rdir == "WRONG" else "CREW_UNKNOWN"
    if cdir == "HEAD": return "WHISTLE_CONSISTENT" if rdir == "WRONG" else "CREW_PREDICTED_NOT_REALIZED"
    return "WHISTLE_UNPREDICTED" if rdir == "WRONG" else "NOT_WHISTLE"
```

Pre-bet use: write `crew_z`, `crew_bucket` and `crew_direction` into the immutable pre-bet snapshot. Post-game use: fill `realized_*` and `failure_cause_whistle` when the box lands, and add a count per cause to the daily post-mortem. No placer or gate reads these fields.

### 11.4 Promotion criteria (for any future crew rule, including `W1` and `X1`)

A crew rule may be proposed to Blaine only if **all** of the following hold on games after Dec 26 (the sealed holdout stays untouched until Backtest 05 is done):

1. **Forward t ≥ 3.0**, game-clustered, on at least 30 forward games inside the flagged cell. With an 85c ask that needs roughly a 6-point shortfall on 300+ legs.
2. **Mechanism consistency.** At least 60% of the cell's misses are `WHISTLE_CONSISTENT`. The cell must not also appear under the opposite crew direction: the opposite cell's diff must be within 1 SE of zero.
3. **Walk-forward Brier gain over the ask (or the mid where quotes are tight)** positive in every fold, with pooled clustered z ≥ 2.
4. **Two-sided ticket test.** On the forward tickets, rescued tickets (at least 2 legs remaining) must exceed tickets touched while winning, and the flagged legs' hit rate must sit at least 3 points under their mean ask.
5. **Size bound.** The implied effect must not exceed 2× the mechanism bound (NBA about 1 point per z on points floors, NHL about 1 point per z on signed props) without an explanation that survives the placebo.
6. The rule never forces a tighter rung on the same player. When a leg is dropped and the safer rung is capped, switch player, per the standing order.

### 11.5 Pre-registered forward tests (log only)

| ID | Cell | Pass condition | Kill condition |
|---|---|---|---|
| F-427a | NBA points YES floors (standard and Protected) under LOW crews (`W1`) | criteria 1–4 above | diff > −2 points after 15 forward games, or the HIGH-crew cell shows the same shortfall |
| F-427b | NBA 85c+ legs under any extreme crew (`X1`) | criteria 1–3, and a mediation check: extreme crew + realised normal whistle must not be the worse half | the placebo shift-1 cell shows the same gap |
| F-427c | Whistle-consistent miss share on all NBA/NHL misses | informational; expected 3–5% | — |

---

## 12. What would have raised hit rates on these tickets (outside this feature) [M]

The crew does not explain the failures. These patterns do, and other briefs own them:

1. **Same-game load.** DEN–LAC on Dec 21 carried 98 unique legs on 31 tickets (247 ticket-legs) and missed 25 against 14.0 expected. LAL–MIN on Dec 16 carried 61 unique legs on 17 tickets. These two games are most of the NBA HIGH-crew "effect". A per-game cap on unique legs across a wave would have limited exactly this damage (the entity, game and wave-overlap caps in the CLA-356–391 leg-rule briefs, and CLA-410 on leg reuse [C]).
2. **Leg reuse.** The Dec 25 Stirtz 5+ points floor (an 80c ask) sat on 7 tickets: the standard market on four ($24.99, $1.46, $1.00, $0.98) and the Protected market on three ($1.50, $1.50, $1.49). That is $32.92 of stake, and all 7 died on it. Ticket instances per unique leg run 1.77–1.96 whatever the crew direction, so reuse is not crew-related. A one-ticket cap per marginal 80c floor is a cheaper fix than any crew veto.
3. **Protected points floors.** The worst Protected cells here (HIGH −12.2 on 3 games, LOW −4.7 on 4) are the known Protected points/rebounds shortfall (CLA-394), concentrated on three slates [C].

---

## 13. Multiple-testing ledger

| Item | Count |
|---|---:|
| Looks this brief (bucket and direction tables, 22 classes × 3 buckets, 85/90c+ and Protected cells, 6 rules, 3 walk-forward variants × 2 sports, period splits, oracle, mediation, placebos, Dabble) | about 140 |
| Cells beyond \|z\| 2 | about 10 (NBA HIGH, NBA extreme 85c+, NHL HEAD, NHL TAIL, NHL LOW 85c+, `W1` in-window, a few class cells) |
| Expected by chance at about 140 looks, if independent | about 7 |
| Survived placebo, leave-games-out, mediation and walk-forward | 0 |
| Promotions | 0 |
| Leg-ledger entries to add | `CLA-427/X1` (NBA extreme crew 85c+ haircut) and `CLA-427/R1–R6` as tested-and-rejected rule versions; `W1` gets one more failed out-of-window look |

---

## 14. Decisions for Blaine

1. **Keep crew whistle out of selection, pricing and stakes.** Recommended; nothing changes in live code. This is the seventh brief to reach the same conclusion.
2. **Add the post-mortem tag (section 11) to the loss-autopsy pipeline as shadow fields.** Recommended. It is research tooling only and does not touch the placer, the gate or any model, but wiring it into the pipeline still needs your yes.
3. **NHL referee veto (BP-88):** unchanged recommendation from CLA-333. Demote it to a warning and fix the name-matching fault that fails closed. On placed legs it blocked 4 winning totals legs and no losers. This is a production change and needs your yes.
4. **Fix the real failure mode instead.** Per-game unique-leg caps and a reuse cap on marginal floors (section 12) would have done more on these tickets than any crew rule. Those rules are owned by the cap and reuse briefs; this one only adds the evidence.

---

## 15. Files

| File | What |
|---|---|
| `CLA-427_scripts/README.md` | programs, field guide, golden values |
| `CLA-427_scripts/gt.jsonl` | NBA/NHL game table with crew z and realised whistle |
| `CLA-427_scripts/tl427.jsonl`, `tl_other.jsonl`, `tl_all.jsonl` | ticket-legs with crew fields (NBA/NHL), other sports, and the union (18,202 rows) |
| `CLA-427_scripts/cf_tickets.json` | two-sided ticket counterfactuals R1–R6 with rescued-ticket lists |
| `CLA-427_scripts/shadow_pm427_legs_through_20261226.jsonl` | 7,675 shadow post-mortem rows, schema `cla427.crew_whistle.pm_leg.v1` |

**Limits.**
- NBA crews are missing for Nov 18–30, Dec 22 and Dec 23 (no ESPN summaries on disk), so 2,551 NBA ticket-legs carry no crew.
- NHL crews before mid-November are unrated.
- The Dec 26 forward day has 8 NBA and 11 NHL pregame crews only.
- Net dollar figures ignore fees and use the ask product, so they are upper bounds where asks are null.
- The Python prototype in section 11.3 was not executed; the jq programs are the reference.
- Right-tail breakout legs (asks under 50c) are too rare on placed tickets under extreme crews to test.
