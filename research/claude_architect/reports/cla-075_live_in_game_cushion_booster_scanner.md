# CLA-075: Live in-game cushion booster scanner (Q2–Q4 / P2–P3), spec and first replay

## Executive summary

1. **Research and spec only.** Nothing was placed, quoted, requested, committed or pushed. No database was opened. No production file was edited. The scanner specified here ("LCB-1") emits shadow candidates and nothing else. It never recommends a cash-out and has no sell output.
2. **The in-game Kalshi ask is already a good probability at 90–99¢.** On 44 archived games with in-game quotes (Dec 9–13) a live leg priced 92–95¢ hit 93.3% (NBA, 584 legs) and 93.9% (NHL, 165 legs). A leg priced 96–98¢ hit 97.0% (NBA, 607) and 98.5% (NHL, 195). So a leg that is truly 97%+ normally costs 97¢ or more and adds about 2–3% to the payout. The 5–8% end of the brief's range (92.5–95¢) holds 97%+ legs only where a state model can pick them out (§2.1).
3. **A simple state model did pick out a better subset of totals legs, on a small sample.** Among totals legs priced 92.5–98¢, those the model put at 98.5%+ went 105 of 105 (NBA, 18 games, mean ask 97.0¢) and 39 of 39 (NHL, 16 games, mean ask 97.5¢). All in-band totals legs hit 96.5% and 96.2%. That is 34 game-level observations with no losing game, which is too few to certify 97% (§2.2).
4. **The same approach failed on NBA spreads.** Spread legs the model put at 98.5%+ went 100 of 106 (94.3%), below their 97.0¢ price. The six misses came from one overtime, one 9–0 run in the last 66 seconds and one 32–12 fourth quarter. **NBA spread legs are excluded from the scanner** until a version with an overtime and late-foul branch passes the gate (§2.2, §3.4).
5. **Cushion sizes that reached 97% at the lower confidence bound** (§2.3, §2.4):
   - NHL NO Over: room for 5 more goals at the end of P2, 4 with 10:00 left, 3 with 5:00 left, 2 with 2:00 left. For NO Over 9.5 that means at most 4, 5, 6 and 7 goals scored at those times (hit 98.9% to 99.8% on 600 games).
   - NBA after three quarters: NO Over with 82+ points of room (98.4%, bound 97.6%); YES Over needing 36 or fewer points (98.4%); a moneyline leader up 21+ (210 of 210). A NO spread needing an 18-point swing also cleared the bound at the quarter break (98.5% to 98.6%), but the class stays excluded because of item 4.
6. **Blowouts do not shrink the cushion a spread needs.** After three quarters the fourth-quarter margin change has a standard deviation of 7.7 to 8.5 points at every lead size, including leads of 21+. What a blowout removes is overtime: no game with a 21+ lead went to overtime, and the 99th percentile of fourth-quarter points drops from 91–95 to 75 (§2.4).
7. **A pulled goalie is the main NHL hazard.** With a net empty, goals arrived at about 0.54 per minute against about 0.10 across all regulation play. A one-goal leader with 5:00 left extended the lead by 2 or more in 8.9% of games, so "NO leader wins by 2.5+" is not a cushion leg (§2.3).
8. **Legs already decided carry no lift.** Once the live score had passed a total, the YES ask was $1.00 in 803 of 805 archived observations. The same is expected for a player floor already cleared. A 100¢ leg lowered the quoted payout in the GB-145 experiment. Cleared floors are excluded as boosters (§2.7).
9. **Feed age forces a shock test.** The archived state feed was a median 56 seconds (NBA) and 79 seconds (NHL) behind the last play, and the two NBA score sources disagreed on 25% of rows. In 79 seconds an NHL goal arrives 13% of the time. Every candidate must still clear 97% after one unseen score against it (§2.8, §4).
10. **Payout lift from a live leg has never been measured.** Pregame independent legs were paid 96.7% to 105.7% of face in GB-145, and three of the four legs priced 97–99¢ lowered the payout in the second round. The only in-game combo quotes on file (Dec 16, large tickets) came back at 7% to 37% of posted. Lift must be measured by a paired quote, which this brief was not allowed to request (§2.9).

**Decisions for the owner** (§7): approve a daily read-only export of in-game Kalshi quotes; decide whether in-game quote probes (create, read, delete, never accept) are allowed for the lift measurement; confirm the hit-rate gate and the dollar caps.

---

- **Author:** Claude Architect (Worker 3), 2026-12-26 (PT).
- **Labels:** **[V]** read in a repo file; **[C]** computed in this session; **[H]** design proposal; **[P]** unverified prior.
- **Extends:** GB-145 (`research/discovery/all_sport_booster_universe.md`, blueprint item 3), CLA-033 (player pace-to-bust radar), CLA-020 (maker pricing), the Live-Game lane (`research/live_game/`).

## 0. Scope, method and limits

**Terms.** *Lift* is the percentage increase in a ticket's payout from adding one leg. *Cushion* is the distance between the current game state and the state in which the leg loses. *Credit* is the share of a leg's standalone odds (1 ÷ ask) that the combo quote actually paid (GB-145's definition).

**What was run [C].** This runner refused Python and DuckDB, so every number comes from single-line `jq` programs over JSON files. Extracts are in `research/claude_architect/reports/CLA-075_scripts/` (Appendix B).

| Source [V] | Content | Used for |
|---|---|---|
| `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` | 600 NHL games, 2026-09-29 to 2026-12-22, every goal with clock and strength code | NHL state tables |
| `reports/CLA-033_scripts/ls_2025_26.jsonl`, `data/raw/nba_v2/summary/*.json` | Quarter scores for 1,233 NBA games (2025-26) and 344 (2026-27) | NBA state tables |
| `research/live_game/capture/2026-12-*.jsonl` | Live state rows every 45 s, Dec 9–26: about 14,700 NBA, 13,300 NHL, 4,570 NFL (plus NCAAB, not used) | Feed age, ESPN win probability, replay states |
| `research/live_game/capture/joined_ladder/batches_2026-12-*.jsonl` | 1,391 Kalshi spread and total ladder snapshots with bid and ask, Dec 9–13 | In-game ask calibration, replay |
| `reports/CLA-062_scripts/gx.jsonl` | Quarter scores for 311 NCAAF games | Football tables |
| `research/discovery/gb145_rfq_experiments/rfq_analysis.json` | 6 base quotes and 34 variants | Credit by leg type |
| `research/live_snipe/dec16_live/place_log.jsonl` | 16 in-game combo attempts | In-game quote ratios |

**Limits.**

- No in-game quote tape exists for player props, NFL or soccer in a readable file. The Live-Game notes record post-start NFL prop rows arriving in a database on Dec 26; that database is off limits here [V: `NOTES_2026-12-26.md`].
- The quote archive covers five dates. 52 games joined to a live state; 44 have quotes from period 2 onward that could be scored. Results in §2.1–2.2 are development evidence, not certification.
- No NFL play-by-play or quarter scores are readable locally. No soccer data is on disk.
- Player-level live states were not analysed here; CLA-033 covers them.
- Intervals are Wilson 95% on counts. Legs in one game are correlated, so game counts are given beside leg counts.
- Web access is withheld in this runner. No outside source was consulted.

## 1. What "97%+ true and 2–8% lift" requires

A leg with ask *a* and credit *c* multiplies the payout by *c ÷ a*. It multiplies the ticket's hit probability by its true probability *p*. Adding it leaves expected return unchanged when *p × c ÷ a = 1*.

| Ask | Lift at 100% credit | Lift at 97% credit | Break-even true *p* at 100% credit | at 97% credit |
|---|---:|---:|---:|---:|
| 98¢ | +2.0% | −1.0% | 98.0% | none (payout falls) |
| 97¢ | +3.1% | 0.0% | 97.0% | none |
| 96¢ | +4.2% | +1.0% | 96.0% | 99.0% |
| 95¢ | +5.3% | +2.1% | 95.0% | 97.9% |
| 94¢ | +6.4% | +3.2% | 94.0% | 96.9% |
| 93¢ | +7.5% | +4.3% | 93.0% | 95.9% |

Three consequences:

- The brief's 2–8% lift is the ask range **92.6¢ to 98.0¢** at full credit.
- A 97% leg must add more than 3.1% to pay for the wins it removes; a 98% leg 2.0%; a 99% leg 1.0%.
- At 97–98¢, a credit shortfall of two or three points erases the whole lift. GB-145's second round showed shortfalls of that size (§2.9).

**In dollars.** A $10 ticket at 20.0x pays $200.00. Suppose its true hit chance is 4.0%, an expected return of $8.00. Add a 97¢ live leg at full credit and the payout becomes $206.19.

| True probability of the added leg | Ticket hit chance | Expected return on $10 | Change |
|---|---:|---:|---:|
| 98.5% | 3.94% | $8.12 | +$0.12 |
| 97.0% (equal to the ask) | 3.88% | $8.00 | $0.00 |
| 95.8% (what the v0 spread legs delivered) | 3.83% | $7.90 | −$0.10 |
| 98.5%, but credit only 97% (payout stays $200.00) | 3.94% | $7.88 | −$0.12 |

The gain is small and depends on both the probability and the credit being right. This is why the brief's priority order matters: the scanner gates on the leg's true hit probability first, and treats quote value only as a floor (§3.1, rule Q4).

## 2. Evidence

### 2.1 In-game Kalshi asks are calibrated at 90–99¢ [C]

Each archived ladder snapshot was joined to the last live state row for that game in the 120 seconds before it (median gap 20 s), then graded on the final score. Rows are both sides of every spread and total rung, period 2 or later. "First" counts each leg-side once, at its first appearance in the bucket.

| League | Ask bucket | First-observation legs | Hit | Mean ask | Games |
|---|---|---:|---:|---:|---:|
| NBA | 80–89¢ | 718 | 82.9% | 84.3¢ | 20 |
| NBA | 90–91¢ | 337 | 89.3% | 90.5¢ | 20 |
| NBA | 92–95¢ | 584 | 93.3% (91.0–95.1) | 93.5¢ | 20 |
| NBA | 96–98¢ | 607 | 97.0% (95.4–98.1) | 97.0¢ | 20 |
| NBA | 99¢ | 441 | 98.6% (97.1–99.4) | 99.0¢ | 20 |
| NHL | 80–89¢ | 179 | 87.2% | 84.4¢ | 24 |
| NHL | 90–91¢ | 80 | 92.5% | 90.6¢ | 23 |
| NHL | 92–95¢ | 165 | 93.9% (89.2–96.7) | 93.5¢ | 24 |
| NHL | 96–98¢ | 195 | 98.5% (95.6–99.5) | 97.1¢ | 24 |
| NHL | 99¢ | 124 | 98.4% (94.3–99.6) | 99.0¢ | 24 |

Mean bid-ask spread was 1.3¢ to 1.8¢ in every bucket except NHL 99¢ (2.9¢).

This agrees with the Live-Game lane's larger forward sample: on 149 NBA games, legs with ask ≥ 75¢ hit 0.890 against a mean ask of 0.889, and the frozen clock model was badly underconfident there (0.786) [V: `research/live_game/forward/dec25_2026-12-25/tables.md`].

**Reading.** Buying a live leg at its ask is close to a fair bet at these prices. A 92–95¢ live leg is a 93% leg. The scanner cannot rely on the band alone.

### 2.2 Replay of a v0 state model on the archived quotes [C]

**Model (v0).** Parameters were fixed before the replay was scored and were not tuned afterwards.

- *NHL totals:* remaining goals are Poisson with a mean read from a table by minutes left and current lead (§2.3), fitted on the 325 games before Nov 15. In a tied game one further goal is certain, so the Poisson applies to the rest.
- *NBA totals:* remaining points are normal, with mean = minutes left × (0.7 × 4.70 + 0.3 × the game's own rate so far) and standard deviation 9.3 × √(minutes left ÷ 12), mixed with an overtime branch (+22 points) at 0.2% to 8% depending on lead and time.
- *NBA spreads:* remaining margin change is normal with standard deviation 8.26 × √(minutes left ÷ 12) and a 0.7-point drift toward the trailing team. No overtime branch.

**Scanner band: ask 92.5¢ to 98¢, regulation play, period 2 onward.** First-observation legs.

| Cell | All legs in band | Model *p* ≥ 97% | Model *p* ≥ 98.5% | Model *p* < 93% |
|---|---|---|---|---|
| NBA totals | 359 / 372 = 96.5% (ask 95.3¢) | 167 / 171 = 97.7% (ask 96.4¢; 19 games, 3 with a miss) | **105 / 105** (ask 97.0¢; 18 games) | 171 / 179 = 95.5% (ask 94.8¢) |
| NHL totals | 127 / 132 = 96.2% (ask 95.7¢) | 63 / 64 = 98.4% (ask 97.2¢; 23 games, 1 with a miss) | **39 / 39** (ask 97.5¢; 16 games) | 50 / 53 = 94.3% (ask 94.9¢) |
| NBA spreads | 375 / 397 = 94.5% (ask 95.4¢) | 203 / 212 = 95.8% (ask 96.6¢; 19 games, 3 with a miss) | **100 / 106 = 94.3%** (ask 97.0¢; 17 games, 2 with a miss) | 138 / 147 = 93.9% (ask 94.7¢) |

Four findings:

1. **Totals.** The 98.5% subset went 144 of 144 across both leagues. As independent legs the lower bound is 97.4%. Counted by game it is 34 games with no miss, a lower bound of 89.8%. The result is encouraging and unproven.
2. **Spreads.** The model was confident and wrong in three games:
   - NOP at BKN, Dec 10: home side up 108–106 with 2.8 seconds left. The game was tied at the horn and BKN won 121–116 in overtime. "NO BKN by 3.5+" was 90¢ against a model 99.8%.
   - CHA at WAS, Dec 12: WAS up 90–87 with 66 seconds left. CHA scored the last nine points and won 96–90 in regulation. "NO CHA by 2.5+ to 5.5+" was 91–98¢ against a model 98.5% to 99.96%.
   - NYK at CHA, Dec 10: CHA up 91–82 with 9:23 left. NYK won 114–103. "NO NYK by 7.5+ to 10.5+" was 97–99¢ against a model 98.6% to 99.5%.
3. **When the model says a leg is much better than its price, trust the price.** Totals legs the model put at 97%+ but priced under 92.5¢ went 29 of 31 (93.5%, mean ask 89.6¢), close to the price and far from the model. Inside the band, the cheaper half (92.5–95.5¢) went 49 of 50 and the dearer half (95.5–98¢) 217 of 221; a leg can appear in both halves at different times.
4. **When the model says a leg is worse than its price, the price was still right.** Legs in the band that the model put under 93% hit 94% to 96%. The market knows things v0 does not (the pregame total, lineups, pace). The model is useful as a filter for the safest states, and should never be used to call the market wrong.

Feed-quality flags did not separate winners from losers in this sample: totals legs at model 97%+ went 79 of 79 on rows with a score mismatch and 204 of 209 without; 109 of 110 with last-play age over 120 s and 201 of 205 under.

### 2.3 NHL state tables [C]

600 games. Final totals include the overtime goal and the shootout goal, as the Kalshi total does. Mean final total 6.35; 46 games (7.7%) reached 10 goals; 137 went past regulation, 47 to a shootout.

**Remaining goals R from each checkpoint (count of 600 games with R at or above k).**

| Checkpoint | Mean R | R ≥ 2 | R ≥ 3 | R ≥ 4 | R ≥ 5 | R ≥ 6 | R ≥ 7 | R ≥ 9 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| End of P1 (40:00 left) | 4.48 | 569 | 518 | 420 | 277 | 165 | 78 | 18 |
| End of P2 (20:00 left) | 2.36 | 427 | 252 | 112 | 40 | 11 | 3 | 0 |
| 10:00 left | 1.44 | 251 | 84 | 20 | 5 | 2 | 0 | 0 |
| 5:00 left | 1.02 | 152 | 27 | 3 | 2 | 0 | 0 | 0 |
| 2:00 left | 0.65 | 69 | 9 | 1 | 0 | 0 | 0 | 0 |

A NO Over leg with room for *c* more goals loses when R ≥ *c* + 1.

| Checkpoint | Smallest room that cleared 97% at the lower bound | Hit (95% interval) | One goal less room |
|---|---|---|---|
| End of P1 | none: even room for 8 gave 97.0% (95.3–98.1) | | |
| End of P2 | 5 goals | 98.2% (96.7–99.0), borderline | 4 goals: 93.3% |
| 10:00 left | 4 goals | 99.2% (98.1–99.6) | 3 goals: 96.7% (94.9–97.8) |
| 5:00 left | 3 goals | 99.5% (98.5–99.8) | 2 goals: 95.5% |
| 2:00 left | 2 goals | 98.5% (97.2–99.2) | 1 goal: 88.5% |

**The brief's example, NO Over 9.5, measured directly.**

| Checkpoint | Goals so far | Games | Lost | Hit (lower bound) | One more goal already scored |
|---|---|---:|---:|---:|---|
| End of P1 | ≤ 1 | 246 | 4 | 98.4% (95.9%) | 2 goals: 172 / 186 = 92.5% |
| End of P2 | ≤ 4 | 379 | 4 | 98.9% (97.3%) | 5 goals: 95 / 101 = 94.1% |
| 10:00 left | ≤ 5 | 388 | 2 | 99.5% (98.1%) | 6 goals: 75 / 75 |
| 5:00 left | ≤ 6 | 434 | 1 | 99.8% (98.7%) | 7 goals: 66 / 66 |
| 2:00 left | ≤ 7 | 476 | 1 | 99.8% (98.8%) | 8 goals: 51 / 52 |

"Low score late" works from the end of P2. At the end of P1 it does not clear the bound.

**YES Over legs have no cushion class.** At the end of P2 at least one more goal came in 571 of 600 games (95.2%). A YES Over that still needs a goal never reaches 97% by then; one that needs none is already priced $1.00 (§2.7).

**Lead matters through the empty net.** Mean R by lead:

| Time left | Tied | Lead 1 | Lead 2 | Lead 3+ |
|---|---:|---:|---:|---:|
| 20:00 | 2.37 | 2.34 | 2.57 | 2.13 |
| 10:00 | 1.50 | 1.49 | 1.54 | 1.25 |
| 5:00 | 1.21 | 1.08 | 1.12 | 0.73 |

Three or more goals in the last 5:00 came in 7.4% of two-goal games (9 of 121) and 6.1% of tied games (7 of 114), against 2.5% of one-goal games (5 of 203).

**Pulled goalie.** 215 goals were scored into an empty net and 116 by the side with the extra attacker, in 36,551 seconds of empty-net time: about **0.54 goals per minute, against 0.10 across all regulation play** and about 0.09 with empty-net time removed (derived from this session's goal flags and CLA-068's time totals). 197 games (33%) had an empty-net goal, matching CoS-051's 33.3% [V in CLA-030 §2].

**Margin change, leader's view.**

| Time left | Lead | Games | Leader did not win | Lead grew by 1+ | by 2+ | by 3+ |
|---|---|---:|---:|---:|---:|---:|
| 10:00 | 1 | 204 | 40 (19.6%) | 86 (42.2%) | 33 (16.2%) | 2 |
| 10:00 | 2 | 127 | 6 (4.7%) | 66 (52.0%) | 11 (8.7%) | 1 |
| 10:00 | 3+ | 154 | 4 (2.6%) | 57 | 8 (5.2%) | 1 |
| 5:00 | 1 | 203 | 31 (15.3%) | 76 (37.4%) | 18 (8.9%) | 2 |
| 5:00 | 2 | 121 | 4 (3.3%) | 66 (54.5%) | 4 (3.3%) | 0 |
| 5:00 | 3+ | 162 | 1 (0.6%) | 43 | 4 (2.5%) | 0 |
| 2:00 | 1 | 209 | 20 (9.6%) | 75 (35.9%) | 10 (4.8%) | 0 |

Spread readings:

- "NO leader wins by (lead + 3) or more", 10:00 or less left: 4 misses in 485, **99.2% (97.9–99.7)**. This is the one NHL spread class that clears the bound.
- "NO leader wins by (lead + 2) or more" with 5:00 left: 91.1% when the lead is 1, 97.2% when it is 2 or more (8 misses in 283, bound below 97%). Not a cushion leg.
- "NO trailing side wins by 1.5+" when trailing by 2 or more with 10:00 or less left: at most 4 misses in 281 (the trailing side won by any margin in 10).

**Poisson check.** Means were fitted on 325 games before Nov 15 and tested on the 275 after.

| Checkpoint | Event | Observed | Expected |
|---|---|---:|---:|
| End of P2 | R ≥ 5 / ≥ 6 / ≥ 7 | 22 / 7 / 2 | 22.1 / 7.8 / 2.4 |
| 10:00 left | R ≥ 4 / ≥ 5 / ≥ 6 | 11 / 3 / 1 | 14.1 / 3.8 / 0.9 |
| 5:00 left | R ≥ 3 / ≥ 4 / ≥ 5 | 11 / 2 / 1 | 19.3 / 4.5 / 0.9 |
| 2:00 left | R ≥ 3 / ≥ 4 | 5 / 0 | 6.8 / 1.3 |

The Poisson tail is calibrated or slightly conservative.

### 2.4 NBA state tables [C]

1,577 games (1,233 in 2025-26, 344 in 2026-27). All figures are measured at the end of the third quarter and include overtime.

**Fourth-quarter margin change (leader's view) and points, by lead, 2025-26.**

| Lead after Q3 | Games | Overtime | Leader lost | Margin change SD | 1% / 99% | Q4+OT points mean | 97% / 99% / max |
|---|---:|---:|---:|---:|---|---:|---|
| 0–5 | 355 | 29 | 132 (37.2%) | 8.2 | −17 / +17 | 56.3 | 80 / 95 / 117 |
| 6–10 | 285 | 16 | 69 (24.2%) | 8.5 | −17 / +19 | 57.4 | 82 / 91 / 104 |
| 11–15 | 217 | 7 | 18 (8.3%) | 8.3 | −19 / +21 | 57.1 | 77 / 86 / 110 |
| 16–20 | 166 | 2 | 4 (2.4%) | 7.8 | −20 / +18 | 55.6 | 74 / 77 / 84 |
| 21–25 | 93 | 0 | 0 | 7.7 | −14 / +14 | 55.2 | 74 / 75 / 81 |
| 26+ | 117 | 0 | 0 | 8.5 | −19 / +17 | 55.5 | 73 / 75 / 88 |

In 2026-27, leaders by 16+ lost 1 of 101 and leaders by 11–15 lost 4 of 58.

**Pooled tails (count of 1,577 games).**

| Margin swing against the leader of at least | 14 | 16 | 18 | 20 | 22 | 25 |
|---|---:|---:|---:|---:|---:|---:|
| Games | 99 | 50 | 24 | 12 | 7 | 3 |
| **Lead grows by at least** | **14** | **16** | **18** | **20** | **22** | **25** |
| Games | 57 | 35 | 22 | 12 | 7 | 0 |

| Q4+OT points at least | 70 | 74 | 78 | 82 | 86 | 90 | 95 | 100 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All games | 154 | 83 | 46 | 26 | 19 | 14 | 9 | 6 |
| Lead 11+ (752 games) | 59 | 30 | 13 | 5 | 4 | 2 | | |
| **Q4+OT points at most** | **30** | **32** | **34** | **36** | **38** | **40** | **42** | |
| All games | 3 | 5 | 11 | 26 | 42 | 75 | 115 | |

**Rules these support, after three quarters.**

| Leg | Condition | Hit (95% interval) |
|---|---|---|
| NO Over T | line minus current total ≥ 82 | 98.4% (97.6–98.9) |
| NO Over T | same ≥ 90 | 99.1% (98.5–99.5) |
| NO Over T, lead 11+ | same ≥ 78 | 98.3% (97.1–99.0) |
| YES Over T | points still needed ≤ 36 | 98.4% (97.6–98.9) |
| YES Over T | points still needed ≤ 34 | 99.3% (98.8–99.6) |
| YES leader wins | lead ≥ 21 | 210 / 210 (98.2–100), 2025-26 |
| YES leader wins | lead 16–20 | 97.6% (94.0–99.1): fails the bound |
| NO trailing side wins by K+ | deficit + K ≥ 18 | 98.5% (97.7–99.0) |
| NO leader wins by K+ | K − lead ≥ 18 | 98.6% (97.9–99.1) |
| either NO spread | swing needed of 16 | 96.8% and 97.8%: fails the bound |

**Blowouts and benched starters.** The margin-change spread is the same at every lead size, so a "starters have sat" spread leg needs the same 18-point cushion as any other. The benefit of a blowout is on totals: no overtime, and a 99th percentile of 75 points instead of 91–95.

**Overtime.** In the 69 overtime games the final margin averaged 4.5; it was 5 or more in 32 (46%), 8 or more in 7 and at most 14. Overtime added 24.6 points on average (8 to 50); 9 games had more than one overtime period.

**Halftime.** Second-half margin change had a standard deviation of 11.3 (1% / 99%: −26 / +28). Second-half points averaged 114.9 with a standard deviation of 14.4 (3% / 97%: 89 / 143; maximum 175). Both scale with √time from the Q4 values, which is what the model assumes.

**ESPN live win probability, from the capture tape.**

| League | Favoured side's stated chance | Observations | Games | Won | Games with a miss |
|---|---|---:|---:|---:|---:|
| NBA | 93–97% | 1,210 | 79 | 94.5% | 4 |
| NBA | 97–99% | 784 | 72 | 97.1% | 3 |
| NBA | 99%+ | 1,815 | 80 | 99.7% | 1 |
| NFL | 93–97% | 430 | 14 | 97.9% | 1 |
| NFL | 97–99% | 204 | 13 | 99.5% | 1 |
| NFL | 99%+ | 498 | 19 | 100% | 0 |

ESPN's number is calibrated at the extremes for the NBA on 102 games. It is already in the capture rows and serves as a free second opinion for moneyline legs.

### 2.5 Football [C, small]

No NFL quarter data is readable. From 311 NCAAF games:

- Fourth-quarter (plus overtime) points averaged 14.5. They reached 21 in 26.7% of games, 28 in 8.7% and 35 in 1.0% (3 games). A NO Over leg needed 35 points of room for 99.0% (lower bound 97.2%).
- Margin change after Q3: 1% / 99% of −18 / +21. A swing of 17+ against the leader happened in 4 games (1.3%); the lead grew by 17+ in 6 (1.9%).
- Leaders by 17+ after Q3 lost 2 of 103. Leaders by 9–16 lost 7 of 78.

These are college games and are not applied to the NFL. The NFL tape has 22 games; its rows carry possession, down, distance, yard line and both timeout counts on every row [V].

### 2.6 Soccer

No soccer match data or quote history is on disk. Section 3.3 gives a model form only [P]. Soccer stays outside the scanner until a tape exists.

### 2.7 Decided legs carry no lift [C]

In the archive, 805 total-rung observations came after the live score had already passed the line. The YES ask was $1.00 on 803 of them (149 of 150 NBA, 654 of 655 NHL). One was 99¢. The one at 97¢ sat on a row where the two score sources disagreed, so the state was wrong and the quote was right.

No in-game prop quotes are on file, so this could not be checked on player floors. By the same mechanism a cleared floor should be quoted at 99¢ to $1.00. GB-145 found that a 100¢ leg cost payout: the best maker did not quote and the ticket fell from about 1.31x to 1.259x [V: universe report §3, finding 3].

**Rule.** A cleared player floor is not a booster. If one shows an ask of 98¢ or less, treat it as evidence that the state feed is wrong (possible stat correction, wrong player, wrong period), and do not emit it.

For a floor not yet cleared, CLA-033 measured that the banked count carries the signal and the pace does not; its radar supplies the probability. Those legs must be `*PROT` when they are YES props (§3.7).

### 2.8 State-feed age on the capture tape [C]

| League | In-game rows | Median age of last play | 75th | 90th | Over 60 s | Over 120 s | Score sources disagree |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | 14,709 | 56 s | 118 s | 223 s | 46% | 25% | 3,703 rows (25.2%) |
| NHL | 13,301 | 79 s | 163 s | 704 s | 69% | 33% | 114 rows (0.9%) |
| NFL | 4,567 | not logged | | | | | none; situation block on every row |

The long tails are timeouts and intermissions. The medians are the working figure: the scanner's view of a game is about a minute old before any of its own processing.

What can happen in that minute:

- NHL: a goal in 79 seconds has probability 13% at the all-play average rate (0.102 per minute) and about 51% with a net empty (0.54 per minute).
- NBA: about 4.4 points are scored in 56 seconds.

### 2.9 What makers have paid [V, C]

**Pregame boosters (GB-145, one evening, one base ticket).**

| Added leg type | Observations | Credit range | Median | Payout went down |
|---|---:|---|---:|---:|
| Independent, round 1 | 11 | 99.0%–101.0% | 99.9% | 0 |
| Independent, round 2 | 7 | 96.7%–105.7% | 97.9% | 3 (legs at 98¢, 98¢, 99¢) |
| Same game, both rounds | 12 | 74.7%–100.7% | 94.0% | 7 |
| 100¢ leg | 1 | 94.5% | | 1 |

The base quote itself moved between 1.282x and 1.350x during the session. That ±2.5% is the same size as the lift a 97–98¢ leg adds, so lift cannot be read from one quote. It needs the base and the variant quoted seconds apart.

**In-game combos (Dec 16).** Of 16 logged attempts, 5 filled, 6 failed at creation (the two inspected were YES-only side errors) and 5 drew quotes at 37%, 33%, 15%, 9% and 7% of posted. CLA-020 concluded "do not use RFQ live" [V: CLA-020 factor table, "In-game" row]. Those were 500x–1000x tickets with many live legs. No small ticket with a single live leg has been quoted.

**The production gate already limits live tickets [V].** `research/live_snipe/preplacement_gate.py` (4,021 lines, last commit `e5fe9f6c9`): a ticket with any live leg may hold at most 10 legs unless the fill is at least 75% of fair (`:117-118`); a live leg with no model source counts as a market-price fallback (`:506-547`); live legs are exempt from the late-news gate (`:3439`).

**The Live-Game lane's standing rule [V].** Every live leg is UNMODELED until a registered rule beats the Kalshi ask out of sample on at least 30 games and 150 first-observation legs in its cell (`research/live_game/LIVE_LEG_STATUS.md`). No cell has passed. LCB-1 is designed to that rule and does not ask to relax it.

## 3. Scanner specification: LCB-1 [H]

### 3.1 Pipeline and qualification rules

Every cycle, for each in-progress game in NBA, NHL and NFL (soccer and NCAAF when a tape exists; never NCAAB):

1. Read the game state from two sources and stamp its age.
2. Read the Kalshi book for that game's eligible series, after the state read.
3. Apply the first-pass cushion rules of §3.4.
4. Compute the model probability for the current state and for the shocked state.
5. Apply rules Q1–Q7.
6. Write a shadow row (§3.8).

| Rule | Requirement |
|---|---|
| Q1 hit probability | *p_lo* ≥ 0.97, where *p_lo* is the lower of the model probability in the current state and in the shocked state (§4), less the cell's measured overconfidence once a shadow sample exists |
| Q2 price | Ask from 92.5¢ to 98.0¢; spread ≤ 3¢; at least 5 contracts shown; both sides allowed by the series (NO is not available on YES-only events) |
| Q3 too-good veto | Reject if the model probability exceeds the ask by more than 5 points. The cause is more often a missing event than a slow market (§2.2, finding 3) |
| Q4 value floor | *p_lo* × measured payout ratio ≥ 1. Until a paired quote exists, the ratio is unknown and the row is shadow only |
| Q5 freshness | All of §3.5 |
| Q6 independence | All of §3.6 |
| Q7 limits | All of §4 |

Q1 is the binding rule. Q4 only stops a leg that lowers expected return; a leg is never added because its quote looks generous.

### 3.2 State features

| Sport | Features | Available on today's tape? |
|---|---|---|
| NHL | Goals each side, period, seconds left, lead; strength state for each side (skaters and goalie flag); goalie pulled; delayed penalty; power-play seconds left; pregame total | Score and clock yes. Strength and goalie flags no: they are in the NHL play-by-play `situationCode`, which the logger does not fetch |
| NBA | Score, period, clock, possession, team fouls and bonus, timeouts left, starters on the floor per side, pregame spread and total, possessions so far, last-play wall clock | Score, clock, fouls, bonus estimate, possession estimate, ESPN win probability yes. Timeouts and starters on floor no |
| NFL | Score, quarter, clock, possession, down, distance, yard line, timeouts each side, two-minute warning, quarterback change, wind | Yes for all but quarterback change and wind |
| Soccer | Goals, minute, announced stoppage time, red cards, penalty or review in progress, pregame expected goals | No tape |

### 3.3 Probability models

**NHL totals (`live_pois_nhl`).** Remaining goals R are Poisson with mean μ(minutes left, lead) from the table below, linearly interpolated, scaled by pregame total ÷ 6.35. With more than 20:00 left, μ = 2.35 + 0.1055 × (minutes left − 20). In a tied game, R = 1 + Poisson(μ − 1). While a net is empty the scanner is blacked out; a later version can use the 0.54-per-minute rate.

| Minutes left | Tied | Lead 1 | Lead 2 | Lead 3+ |
|---|---:|---:|---:|---:|
| 20 | 2.37 | 2.27 | 2.49 | 2.24 |
| 10 | 1.45 | 1.52 | 1.47 | 1.32 |
| 5 | 1.25 | 1.07 | 1.14 | 0.72 |
| 2 | 1.07 | 0.82 | 0.70 | 0.19 |
| 0 | 1.00 | 0 | 0 | 0 |

These are the pre-Nov-15 fit values used in the replay. They differ slightly from the full-sample means in §2.3.

**NHL spreads.** No model. Only the tabulated class "NO leader wins by (lead + 3) or more, 10:00 or less left" is eligible.

**NBA totals (`live_gauss_nba_tot`).** As v0 in §2.2. Version 1 replaces the 0.7 / 0.3 pace blend with the pregame total and refits the overtime probability.

**NBA moneyline.** Lead-and-clock table from §2.4, cross-checked against ESPN's win probability: both must be at or above the threshold.

**NBA spreads.** Excluded. A version 1 needs an overtime branch (margin standard deviation about 5 to 6 in overtime, final margin 5+ in 46% of overtime games) and a late-foul regime for the last three minutes.

**NFL and NCAAF.** Form only: remaining points from a drive-level model conditioned on possession, field position, timeouts and clock; kneel-down states are deterministic. No parameters are proposed without data [P].

**Soccer.** Form only: remaining goals Poisson with a rate from pregame expected goals, a second-half uplift and red-card multipliers [P].

**Players.** Probability comes from the CLA-033 radar. LCB-1 adds only the price, freshness and correlation rules.

### 3.4 Candidate classes and first-pass cushion rules

A state that fails its first-pass rule is not evaluated further.

| Class | First-pass rule | Evidence | Status |
|---|---|---|---|
| NHL NO Over | Room for 5 goals at 20:00 left, 4 at 10:00, 3 at 5:00, 2 at 2:00; no net empty; no power play if the room is exactly at the rule | §2.3; replay 39 / 39 | Shadow |
| NHL NO leader by (lead + 3)+ | 10:00 or less left; no net empty | 481 / 485 | Shadow |
| NHL YES Over, NHL NO leader by (lead + 2) | none | 95.2%; 91.1% | **Excluded** |
| NBA NO Over | Line minus total ≥ 82 at 12:00 left, scaled by time; add 35 if the margin is 6 or less inside the last 5:00 | §2.4; replay 105 / 105 | Shadow |
| NBA YES Over | Points needed ≤ 36 at 12:00 left, scaled by time | §2.4 | Shadow |
| NBA YES leader wins (YES-only series) | Lead ≥ 21 at 12:00 left, or ESPN and table both ≥ 99% | 210 / 210; 99.7% | Shadow |
| NBA NO spread, either direction | none until version 1 | Replay 94.3% | **Excluded** |
| NBA or NFL YES player floor, not yet cleared | CLA-033 radar probability; `*PROT` series only | CLA-033 | Shadow, needs a prop quote tape |
| Any cleared floor or decided total | none | §2.7 | **Excluded** |
| NBA or NHL NO player ceiling | Radar probability; if the safe rung fails Q2, move to another player (§3.7) | CLA-033 | Shadow, needs a prop quote tape |
| NFL, NCAAF, soccer game lines | none until a tape and a fitted model exist | §2.5, §2.6 | **Excluded** |
| NCAAB, any | never | Standing rule | **Excluded** |

### 3.5 Staleness checks on Kalshi quotes

1. **Order of reads.** State first, then the book. The book's read time must be within 5 seconds of the evaluation.
2. **Two-sided book.** Bid and ask both present; spread ≤ 3¢. A one-sided or empty book means the makers have pulled.
3. **Quote moved with the game.** If the state changed since the previous cycle (a score, a penalty, a period change) and the ask did not move at all, mark the quote stale and skip one cycle.
4. **Ladder coherence.** Asks must be monotone across the rungs of the same ladder. A rung out of order is stale.
5. **Last trade.** If the last trade is more than 3¢ from the mid, skip.
6. **Decided-leg test.** If the state says the leg is already decided and the ask is under 99¢, the state is suspect: block the whole game for five minutes (§2.7).
7. **Too-good veto.** Q3.
8. **Halted market.** Any series reporting a non-active status is skipped.

A posted ask is only a reference. The price a combo actually gets is the maker's quote at request time. A stale posted ask therefore produces a phantom lift, which is one more reason Q4 needs a paired quote.

### 3.6 Correlation rules

"Ticket" means the candidate ticket being built. A placed combo is assumed not to be amendable [P], so nothing here touches an open ticket.

| Rule | Requirement | Basis |
|---|---|---|
| C1 same game | No live leg from a game that already has any leg on the ticket, in any series. Games are matched on a canonical key (date and team pair), not on the event ticker | Same-game credit median 94.0%; payout fell in 7 of 12 additions (§2.9) |
| C2 one leg per live game | One live leg per game. Ladder rungs and spread-versus-total pairs in one game are the same bet | Nested events |
| C3 miss budget | The sum of (1 − *p_lo*) over all live legs on a ticket is at most 0.03. That is one leg at 97%, or two at 98.5% | Brief's 97% priority |
| C4 portfolio | A live game may appear on at most one open ticket per wave, and the total stake riding on one live game is capped in dollars (§4) | Existing one-ticket-per-leg wave rule in the gate [V] |
| C5 shared player | No live leg on a player who appears on the ticket in another leg, in any game or series | Same driver |
| C6 same-night stacking | At most two live legs of the same class on one ticket (for example two NHL NO Over legs) | Cross-game dependence measured near zero (CLA-020 table citing CLA-002), but a shared modelling error is common to the class |
| C7 existing gate rules | The NHL correlated-stack rule and the live 10-leg rule in `preplacement_gate.py` apply unchanged | [V] |
| C8 maker check | After the live leg is added, the base ticket's best maker must still quote. If it drops out, remove the leg | GB-145 finding 3 |

### 3.7 Standing rules

- **Protected Picks stays on for every Kalshi parlay** the scanner contributes to. The interaction between a live leg's miss and the ticket's protection was not priced here; CLA-038 is the reference.
- **`*PROT` is mandatory on every YES player prop**, live or not. `*PROT` series exist only for the NBA and NFL, so no NHL YES player prop can be a live booster. Whether `*PROT` markets stay quoted in-game is not verified.
- **Capped rung: switch players.** If a NO-ceiling candidate's safe rung fails Q2 (ask above 98¢, no size, or one-sided), the scanner moves to another player whose safe rung qualifies. It never drops to a tighter rung on the same player.
- **Dabble slips stay at exactly 16 legs.** LCB-1 is Kalshi-only and never adds to, removes from or resizes a Dabble slip.
- **NCAAB is excluded** from every output, although the tape holds NCAAB rows.
- **No cash-outs.** LCB-1 has no sell, hedge or exit output, and its rows are not an input to any exit decision.
- **Probability before quote value.** Q1 binds; Q4 is a floor.
- **Stakes are in dollars** (§4).

### 3.8 Shadow row

```
ts_utc, cycle_id, scanner_version, model_version
game    {league, event_id, game_key, period, sec_remaining, home_score, away_score,
         state_sources_agree, last_play_age_s, flags[net_empty, power_play, bonus, ...]}
leg     {ticker, side, class, line, cushion, p_model, p_shock, p_lo}
book    {yes_bid, yes_ask, no_bid, no_ask, size_at_ask, last, read_ts, book_age_s}
checks  {q1..q7: pass|fail, fail_reasons[], too_good_gap, ladder_monotone}
ticket  {candidate_ticket_id, legs_before, games_on_ticket[], miss_budget_used}
lift    {posted_ratio, paired_quote_ratio (null until probes are approved), best_maker_kept}
outcome {filled at settlement by a separate job: result, final_score}
```

Outcome fields live in a separate file and are joined only at scoring.

## 4. Latency and safety limits [H]

| Limit | Value | Reason |
|---|---|---|
| State age | Last play at most 60 s old in live play; during a stoppage, two consecutive cycles must agree | Median age is already 56–79 s (§2.8) |
| Source agreement | Scoreboard and play-by-play scores must match; if not, evaluate at the worse score or skip | 25% of NBA rows disagree |
| Shock test | Recompute with one unseen event against the leg: NHL +1 goal; NBA +6 points on the total; NFL +8 points; soccer +1 goal. Still ≥ 97% | 13% chance of an unseen NHL goal at median age |
| Book age | ≤ 5 s at evaluation | §3.5 |
| Evaluation to request | ≤ 10 s; otherwise restart the cycle | State moves |
| Quote validity | Accept only a quote received within 5 s, after a re-read of the state | CLA-064 records a 3.55 s accept-to-fill delay |
| Blackouts, NHL | Net empty; delayed penalty; power play when the room is at the minimum; last 2:00 for any spread leg | 0.54 goals per minute |
| Blackouts, NBA | Last 3:00 with a margin of 6 or less for any margin-dependent leg; any review in progress | §2.2 failures |
| Blackouts, NFL / soccer | Two-minute warning, turnover on the previous play; penalty awarded, review, red card in the last five minutes | Design only |
| Live legs per ticket | 1 in the first live phase; miss budget 0.03 thereafter | C3 |
| Legs on a live ticket | ≤ 10, and fill ≥ 75% of fair | Existing gate [V] |
| Stake | $5 per live-boosted ticket; $10 riding on any one live game; $25 per night | First live phase; owner to set |
| Stop rules | Any live-leg miss ends the night. Two misses in the last 50 emitted legs returns the cell to shadow. Kalshi throttling of the pregame recorder stops the scanner first | Recorder priority [V: `CAPTURE_SPEC.md`] |
| Kalshi reads | One markets page per live series per cycle; honour the shared backoff record; no writes of any kind in shadow | [V: `CAPTURE_SPEC.md`] |

## 5. Shadow evaluation [H]

### 5.1 Stages

| Stage | What runs | Kalshi writes | Exit condition |
|---|---|---|---|
| S0 archive replay | §2.2, done for totals and NBA spreads on Dec 9–13 | none | Complete; development only |
| S1 forward shadow | LCB-1 rows from the capture tape and an in-game quote export | none | Gates G1–G3 per cell |
| S2 lift probes | Paired quotes: base ticket and base plus live leg, seconds apart, both deleted | Quote requests only, never accepted. **Needs an owner decision**; this brief was barred from creating them | Gate G4 |
| S3 capped live | One live leg, $5 tickets | Orders, through the existing gate | Owner review after 50 tickets |

### 5.2 Gates

- **G1, the lane's rule.** The cell's model beats the Kalshi ask on a game-clustered Brier interval entirely below zero, on at least 30 games and 150 first-observation legs [V: `LIVE_LEG_STATUS.md`].
- **G2, hit rate.** Counting one leg per game (the first emitted), the Wilson 95% lower bound of the hit rate is at least 97%. That needs 125 games with no miss, 190 with one, 250 with two, or 300 with three [C].
- **G3, price reality.** The emitted legs' mean ask is at most 98¢ and their hit rate exceeds their mean ask.
- **G4, lift.** On at least 40 paired quotes, the median payout ratio is at least 1 + half the posted lift, and the base ticket's best maker stays in at least 90% of pairs.

At roughly ten NBA and NHL games a night, with most games producing one emitted leg in the replay (34 of 44), G2 takes about five to six weeks.

### 5.3 Leak and scoring rules

1. Parameters and thresholds are hashed before a confirmatory slate opens. Dec 9–26 is development data. Confirmatory scoring starts with the Dec 27 2026 slate.
2. A row uses only state and book data stamped at or before its own time. Outcomes are joined afterwards from a separate file.
3. One leg per game for G2. All legs are reported alongside, with game counts.
4. Rows are scored whether or not they pass Q1–Q7, so each rule's effect can be measured. The primary comparison is emitted legs against all legs in the same ask band.
5. The too-good veto, the shock test and each blackout are scored as separate ablations.
6. Results are reported per cell (class × league). A cell is never promoted on a pooled result.
7. A deliberately future-dated canary row is injected into every scoring run; any use of it fails the run.

### 5.4 Benchmarks from the archive

| Benchmark | Value to beat or reproduce |
|---|---|
| Hit rate of all in-band legs | NBA totals 96.5%, NHL totals 96.2%, NBA spreads 94.5% |
| Emitted totals legs at model 98.5%+ | 144 / 144 on 34 games |
| Emitted NBA spread legs | 94.3%: the failure to fix |
| Legs priced under the too-good line | 93.5% (29 / 31) |
| Ask calibration, 96–98¢ | NBA 97.0%, NHL 98.5% |

## 6. Tickets [H]

| ID | Priority | Work | Input | Done when |
|---|---|---|---|---|
| L1 | P0 | Daily read-only export of post-start Kalshi ladder rows (game lines and props) to JSONL, by the lane that owns that store | Owner approval | A day of in-game quotes is readable without a database |
| L2 | P0 | Offline replay script reproducing §2.2 from `CLA-075_scripts/`, with game-clustered intervals | Files on disk | Matches §5.4 to the leg |
| L3 | P1 | NBA spread version 1: overtime branch and late-foul regime; rerun the replay | L2 | Emitted spread legs clear their ask on the archive |
| L4 | P1 | NHL totals version 1: pregame-total scaling; add the NHL spread class | L2 | Poisson check of §2.3 holds on Dec 23 onward |
| L5 | P1 | Logger additions: NHL strength and goalie flags, NBA timeouts and starters on floor. The NBA fields come from a response already fetched; the NHL fields need a new request per cycle | Owner approval | Fields present for a full slate; request budget documented |
| L6 | P1 | Shadow emitter writing §3.8 rows under `research/live_game/` | L1, L5 | A slate of rows with all checks populated |
| L7 | P2 | Paired-quote lift study (stage S2) | Owner decision | G4 evaluated |
| L8 | P2 | NFL quarter and drive data restore; soccer source; prop quote tape joined to the CLA-033 radar | Drive archive; L1 | Tables equivalent to §2.3–2.4 |

## 7. Decisions for the owner

1. **Approve L1**, the read-only quote export. Without it the scanner cannot be scored on props, the NFL or any date after Dec 13.
2. **Decide whether in-game quote probes are allowed** (create, read, delete; never accept). Lift cannot be known without them. Recommendation: allow them at $5 target cost, after G1–G3 pass for a cell.
3. **Confirm G2** (lower bound 97% on one leg per game) as the promotion gate, with quote value as a floor only.
4. **Confirm the first-phase caps:** $5 per ticket, $10 per live game, $25 per night, one live leg per ticket.
5. **Confirm the exclusions:** NBA spread legs, NHL YES Over legs, cleared floors and decided totals, NFL, NCAAF and soccer game lines, all NCAAB.

## 8. Risks and what was not verified

1. **Small quote archive.** Five dates, 44 scoreable games. The totals result rests on 34 games.
2. **One look, no tuning, but still development data.** The replay's thresholds came from the brief and were set before scoring. They have now been seen.
3. **The archive's ladder snapshots come from the pregame recorder's sparse in-game batches**, not from a dedicated poller. Coverage within a game is uneven.
4. **Posted asks are not combo prices.** No live-leg lift has been observed. The Dec 16 evidence is poor and from a different ticket shape.
5. **The 2026-27 NHL sample is high-scoring** (7.7% of games at 10+ goals). Tables may be conservative for NO Over in a lower-scoring stretch and optimistic in a higher one; pregame-total scaling (L4) addresses this.
6. **Empty-net rate** combines this session's goal flags with CLA-068's time totals; delayed-penalty time is included in both.
7. **Player props, `*PROT` in-game availability, NFL and soccer** have no local evidence. Their rows in §3.4 are design only.
8. **Stat corrections** on banked player stats were not measured. CLA-033 found play-by-play and box score rebounds agree on 99.2% of player-games, which bounds the problem loosely.
9. **Protected Picks interaction** with a live leg's miss was not priced.
10. **Line references** to `preplacement_gate.py` are to commit `e5fe9f6c9` (2026-12-26 17:07 PT). Other agents edit that file during sessions.
11. **Nothing here was run against live systems.** The capture logger, recorder and all services were left alone.

## Appendix A: formulas

- Lift of a leg: *c ÷ a − 1*. Break-even true probability: *a ÷ c*.
- NO Over with line L and G goals scored: room *c* = ⌊L⌋ − G; the leg loses when remaining goals R ≥ *c* + 1.
- Poisson tail: P(R ≥ k) = 1 − Σ_{i<k} e^{−μ} μ^i ÷ i!. Tied state: P(R ≥ k) = P(Poisson(μ − 1) ≥ k − 1).
- NBA total: P(final > T) = (1 − π) × [1 − Φ((T − S − m) ÷ σ)] + π × [1 − Φ((T − S − m − 22) ÷ σ)], with S the current total, m the expected remaining points, σ = 9.3 × √(minutes ÷ 12), π the overtime probability.
- NBA margin (v0, excluded from use): P(final margin > K) = 1 − Φ((K − d − drift) ÷ (8.26 × √(minutes ÷ 12))).
- Wilson interval for x misses in n: centre (p̂ + z² ÷ 2n) ÷ (1 + z² ÷ n), half-width z × √(p̂(1 − p̂) ÷ n + z² ÷ 4n²) ÷ (1 + z² ÷ n), z = 1.96.
- Miss budget: Σ (1 − *p_lo*) over live legs ≤ 0.03.

## Appendix B: how the numbers were produced

All files are in `research/claude_architect/reports/CLA-075_scripts/`. `README.md` there gives the extraction, join and model programs and describes each aggregation pass.

| File | Content |
|---|---|
| `nhl_goals.jsonl` | 600 games: final score, overtime and shootout flags, every goal with elapsed seconds, side, empty-net and extra-attacker flags. Check: final total equals goals plus shootout goal in 600 of 600 |
| `nba_ls_2026_27.jsonl` | Quarter scores for 344 games of 2026-27 |
| `states_dec09_14.jsonl` | Slim NBA and NHL live-state rows, Dec 9–14 |
| `batches_slim.jsonl` | The 1,391 Kalshi ladder snapshots with bid and ask per rung |
| `kq_join.jsonl` | 21,921 rung rows joined to state and final result (NBA 16,410 rows, 24 games; NHL 5,511 rows, 28 games) |
| `kq_model.jsonl` | 24,687 leg-side rows with the v0 model probability |
