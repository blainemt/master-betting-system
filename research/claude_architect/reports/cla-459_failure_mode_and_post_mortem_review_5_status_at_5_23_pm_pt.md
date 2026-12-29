# CLA-459: Failure-Mode and Post-Mortem Review of "5. Status at 5:23 PM PT"

**Author:** Claude Architect, Worker 4 · **Written:** Sun Dec 27 2026 (PT) · **Status:** research and spec only.

**Guardrails.** No SQLite database was opened: not `master.db`, `pm.db` or `snapshots.db`, no `-wal`/`-shm` file, and not `odds_hist.db`. No order, RFQ, production-code edit, daemon action, commit or push. The **research-only hold of Dec 27, 12:36 PM PT** applies. Nothing here enters a live ticket or a Dabble slip until Blaine has seen it and said yes.

**Holdout.** Only Dec 26 results were read. Every NHL grading file was first opened for its header date alone, and its score was read only after the date confirmed a Dec 26 PT game. `D26LATE_BIG_PROT_5` (9:09 PM) holds Dec 27 legs, so it is excluded and stays sealed.

**Runner.** `python3` needed approval and was not used. Every number comes from inline `jq` over JSONL already on disk. The Python in §7 is an **unexecuted** prototype. Extracts and programs are in `research/claude_architect/reports/CLA-459_scripts/` (see the README there).

**Evidence tags.** **[M]** measured in this run · **[R]** taken from a named repo report · **[S]** spec or design proposal.

---

## 0. Bottom line

1. **What the topic is.** §5 of `research/discovery/all_sport_booster_universe.md` (GB-145) is two lines of queue status. At 5:23 PM PT on Dec 26, CLA-072 to CLA-078 had been picked up and FBQ-821 was waiting for a slot. The section makes no betting claim. Its real content is a timestamp: at 5:23 PM every booster and multiplier rule in GB-145 §1–4 was still untested. Earlier reports covered this heading as a walk-forward (CLA-180), a prototype (CLA-270) and leg rules (CLA-365). This report is the post-mortem: **what happened to the real tickets placed in the hours after the status note, while the rules were still "running"?**
2. **The window.** Order ids are UUIDv7, so the placement time can be decoded from them. Ten tickets were placed after 5:23 PM, between 6:36 and 9:09 PM PT. Nine are graded on Dec 26 games: **$44.83 staked, 9 of 9 lost**, with 345 ticket-legs, **65 missed against 40.1 expected** at the ask on the 315 priced placements [M]. The first tickets ever to carry game-line "booster" legs appeared in this window. None of the 28 earlier Dec 26 tickets in the leg file had any; the first was J433 at 4:53 PM. The GB-145 hypothesis went live within about 75 minutes of being written.
3. **The booster rule that went live was not the one GB-145 wrote.** GB-145 described independent extreme tails at 85–99¢, one per game, kept off games already on the ticket. What was placed:
   - **Game-line legs at 90¢+ hit 18 of 18 unique legs** (mean ask 92.0¢, 52 placements, 0 misses) [M].
   - **At 85–90¢: 9 of 12** (ask 87.3¢). **Under 85¢ or moneyline: 13 of 18** (ask 78.0¢, Brier 0.173 against 0.088 for the 85¢+ non-moneyline legs) [M].
   - 8 of the 11 games on these tickets carried **4 or more game-line legs from the same game**, and 6 of the 9 tickets had 2–9 game-line legs in games where they also held `*PROT` player legs [M]. Example: UTA@LA (LA won 4–0) had 13 unique legs on one ladder. Four of them missed together on the same game script.
4. **`*PROT` YES under 96¢ is still the largest single drag,** as in CLA-296, CLA-365 and CLA-452 [R]. In the window, sub-90¢ `*PROT` YES legs hit **91 of 129 placements (70.5%) against an 84.2¢ ask**. That is 38 of the 65 misses. `*PROT` YES at 96¢+ hit **16 of 16** [M]. The sub-96¢ legs came from just two games. **MEM@LAC alone carried 201 of the 345 placements and 40 of the 65 misses.** The game was a 122–100 road blowout, and the floors that missed were LAC rotation players plus MEM bench players [M].
5. **42% of the window's placements were in-game legs** (146 of 345). The live-cushion scanner (GB-145 §4.3) has never been validated, and these legs missed 30 times against 19.2 expected [M]. Pregame legs missed 35 against 20.4 [M], so being in-game does not explain the shortfall. It is still a status breach: the rule had no verdict at all.
6. **GB-145's own named example legs, graded on Dec 26 finals: 25 of 27 hit** (mean ask 95.8¢) [M]. Both misses were **NHL NO Over 9.5**: PIT@CAR (8–2) and CBJ@WSH (6–4), each with exactly 10 goals. One of the two, CBJ@WSH, was on a real ticket (`J433D7LNP`, 4:53 PM). Every other named leg hit: 21 of 21 at 97.1¢. These are the passed winners. They were safe, but each adds only about 3% to the multiple.
7. **Counterfactual.** Three fixes would have left all 9 tickets with **zero misses**: drop sub-96¢ `*PROT` YES, drop game-line legs under 85¢ or moneylines, and keep one game-line leg per game, off player games. They would also have cut the posted multiples from **17–2,635x to 1–2x** [M]. Under R1 (the 96¢ rule) alone, 3 of 9 tickets come out clean, at 3x, 4x and 5x. So no rule set rescues these rungs. The pool of admissible legs on Dec 26 evening could not reach 100x–1000x. The correct action was **skip the rung and report it**, as CLA-365 §4.5 specifies [R].
8. **Fix that would have raised hit rates: make the status binding.** A leg whose governing rule has no verdict before placement goes to shadow, not to the ticket. Rules K1–K6 (§6) and the gate prototype (§7) implement this. **Nothing is promoted.** Each rule's forward evidence is below t = 3.0, apart from the 96¢ `*PROT` rule that is already on record (CLA-452: late z −2.81 for under 96¢, +4.98 for 96¢+ [R]).

---

## 1. Scope and data

- **Sports.** Core six only. EPL legs that appear in GB-145's RFQ experiments are out of scope and are ignored here. NCAAB does not appear in any window ticket.
- **Tickets.** `data/real_kalshi_combos.jsonl` (JSONL ledger, not a database). The 41 Dec 26 tickets carry UUIDv7 order ids. The first 48 bits are Unix milliseconds, and subtracting 8 h gives Pacific time (`d26_tickets.jsonl`).
- **Legs and outcomes.** `CLA-453_scripts/shadow_cla453_dec26.jsonl` holds 1,718 placed Dec 26 ticket-legs, all graded, none on Dec 27+. Where a row has no ask (the untracked backfill tickets), the leg's mean ask on other Dec 26 tickets is used as `a2`. 6 window placements remain unpriced.
- **Finals.** `data/raw/grading/espn_*` for the Dec 26 event ids: 11 NHL, 5 NBA, 1 NFL (`d26_finals.jsonl`).
- **Prior evidence.** CLA-270 (job timeline, rule status), CLA-365 (leg rules, capacity), CLA-452 (walk-forward splits of the same fixes), CLA-453 (Dec 26 by series).

**Windows.** `day` = placed before 4:30 PM (25 tickets). `eve_pre` = 4:31–4:53 PM: D26EVE_PROT_* and J433, placed while GB-145 was being written. `post` = 6:36–8:15 PM: 9 graded tickets placed after the 5:23 PM status.

## 2. Timeline: status against placements

| Time (PT, Dec 26) | Event | Source |
|---|---|---|
| 4:31–4:50 PM | D26EVE_PROT_MAX/100X/250X/500X/1000X placed: `*PROT` YES only, NBA+NFL, 5 games | [M] order ids |
| 4:53 PM | `untracked_J433D7LNP` ($8.95): first ticket with game-line legs, including **CBJ@WSH NO Over 9.5** | [M] |
| 5:00–5:03 PM | GB-145 snapshot; 5:06–5:19 PM RFQ experiments | GB-145 |
| 5:22–5:23 PM | CLA-072 to 078 picked up; FBQ-821 waiting (the §5 status) | GB-145 §5; CLA-270 [R] |
| ≈5:49 PM | CLA-073 backtest gives the tail-total rule a conditional verdict | CLA-270 [R] |
| 6:36, 6:43 PM | untracked `32KXFZM2M` (52 legs), `ODN7H3D7K` (40 legs) | [M] |
| 6:50 PM | D26LIVE_PROT_1000X / 500X / 100X_B (65 / 58 / 53 legs) | [M] |
| 8:08–8:15 PM | D26LATE_PROT_500X / 1000X / 250X / 100X (21 / 25 / 15 / 16 legs); the pre-bet audit logged BLOCK | [M]; CLA-270 §7 [R] |
| 9:09 PM | D26LATE_BIG_PROT_5 (Dec 27 legs; sealed) | [M] |
| Dec 27, 1:35 AM | First verdict on the `*PROT` secure-ask rule (G06) | CLA-270 [R] |

All 9 graded window tickets were placed while G06 had no verdict. Every leg on them placed in-game also depended on the live-cushion rule, which still has no verdict today [R CLA-270].

## 3. Two-sided failure analysis

### 3.1 Leg class by window (placements, then unique legs)

Placement level. "Exp miss" is Σ(1 − ask) over the priced placements [M]:

| Window | Class | Placements | Hit | Hit % | Ask | Exp miss | Miss |
|---|---|---|---|---|---|---|---|
| post | `*PROT` YES 96¢+ | 16 | 16 | 100 | 97.2 | 0.5 | 0 |
| post | `*PROT` YES 90–96¢ | 55 | 50 | 90.9 | 92.8 | 4.0 | 5 |
| post | `*PROT` YES under 90¢ | 129 | 91 | **70.5** | 84.2 | 20.4 | **38** |
| post | `*PROT` YES unpriced | 6 | 3 | 50 | — | — | 3 |
| post | Total NO (game + team) | 54 | 53 | **98.1** | 88.2 | 4.6 | 1 |
| post | Total YES (floors) | 39 | 33 | 84.6 | 87.4 | 4.9 | 6 |
| post | Spread NO | 39 | 30 | 76.9 | 85.7 | 4.3 | 9 |
| post | Moneyline YES | 6 | 3 | 50 | 80.7 | 1.2 | 3 |
| eve_pre | `*PROT` YES 96¢+ | 87 | 87 | 100 | 98.2 | 1.6 | 0 |
| eve_pre | `*PROT` YES 90–96¢ | 169 | 140 | 82.8 | 92.2 | 13.1 | 29 |
| eve_pre | `*PROT` YES under 90¢ | 132 | 112 | 84.8 | 86.7 | 17.6 | 20 |
| day | `*PROT` YES 96¢+ | 102 | 102 | 100 | 97.9 | 2.2 | 0 |
| day | `*PROT` YES 90–96¢ | 226 | 196 | 86.7 | 92.4 | 17.2 | 30 |
| day | Player NO ceilings | 413 | 344 | 83.3 | 87.0 | 53.7 | 69 |

Unique legs, game-clustered z, and Brier at the ask (post window) [M]:

| Class | Unique legs | Games | Hit % | Ask | Hit − ask (pp) | z | Brier |
|---|---|---|---|---|---|---|---|
| `*PROT` YES under 90¢ | 37 | 2 | 75.7 | 83.4 | −7.7 | −1.20 | 0.188 |
| `*PROT` YES 90–96¢ | 12 | 1 | 91.7 | 92.2 | −0.6 | −1.00 | 0.082 |
| `*PROT` YES 96¢+ | 6 | 3 | 100 | 96.9 | +3.1 | +1.25 | 0.001 |
| Total NO | 17 | 9 | 94.1 | 86.7 | +7.4 | +1.62 | 0.047 |
| Total YES | 14 | 8 | 85.7 | 86.9 | −1.2 | −0.15 | 0.125 |
| Spread NO | 13 | 7 | 69.2 | 83.8 | −14.6 | −1.06 | 0.196 |
| Moneyline YES | 2 | 2 | 50 | 80.7 | −30.7 | −0.85 | 0.259 |

Reading:
- **Missed legs.** The losses sit in sub-90¢ `*PROT` floors, spread NO and moneylines.
- **Winners.** Total NO legs and 96¢+ `*PROT` floors.
- **Sample.** This is one evening. No single class reaches |z| = 2 at unique-leg level. The value of the window is that every class lines up with the prior out-of-sample record (§6).

### 3.2 Game-line "boosters" by price band and ladder depth (post window, unique legs) [M]

| Band | Unique legs | Hit | Ask | Placements | Missed placements |
|---|---|---|---|---|---|
| 90¢+ | 18 | 18 | 92.0 | 52 | 0 |
| 85–90¢ | 12 | 9 | 87.3 | 29 | 9 |
| under 85¢ | 17 | 12 | 77.3 | 34 | 10 |
| unpriced (no fill row) | 15 | 15 | — | 24 | 0 |

| Game-line legs from the same game on the window's tickets | Unique legs | Hit | Ask | Games |
|---|---|---|---|---|
| 1–3 | 5 | 5 | 89.3 | 3 |
| 4 or more (same-game ladder) | 57 | 49 | 85.2 | 8 |

The under-85¢ legs were near-line NHL legs. Examples: NO LA wins by 1.5+ at 61¢, NO Over 5.5/6.5 at 73–81¢, VGK moneyline at 62–76¢, and NO MEM 1H by 20.5+ at 76¢. None of them is the extreme tail GB-145 §2 counted (80–98¢, tight, with the ask acting as a floor on probability). The sub-85¢ legs put a booster label on what are coin-flip-adjacent legs.

### 3.3 In-game placements [M]

Scheduled starts come from the ESPN headers. NHL games at 4:00 PM, the 5:00 PM NBA and NFL games, and the 7:00 PM NHL games were all live when some window tickets were placed.

| State at placement | Placements | Priced | Misses | Expected misses |
|---|---|---|---|---|
| in-game | 146 | 129 | 30 | 19.2 |
| pregame | 190 | 180 | 35 | 20.4 |
| start unknown (NCAAF bowl) | 9 | 6 | 0 | 0.5 |

In-game legs by class: sub-96¢ `*PROT` YES hit 36 of 49 (73.5%, ask 82.7¢). In-game total NO hit 29 of 30 (ask 86.2¢). In-game spread NO hit 17 of 24 (ask 83.9¢). The in-game tickets do no worse than the pregame ones. Placing in-game is therefore not the cause of the misses. It still breaks status: GB-145 §4.3 is a research item, and the measurement it needs (live payout lift) was never made [R CLA-365].

### 3.4 Game concentration [M]

| Game | Window placements | Unique legs | Missed placements | Unique misses |
|---|---|---|---|---|
| MEM@LAC (MEM won 122–100) | 201 | 58 | **40** | 10 |
| WAS@MIN (WAS won 17–10) | 31 | 14 | 13 | 6 |
| UTA@LA (LA won 4–0) | 24 | 11 | 9 | 4 |
| VGK@SJ (SJ won 4–3) | 22 | 10 | 3 | 1 (VGK moneyline) |
| all other 7 games | 67 | 31 | 0 | 0 |

- **MEM@LAC.** Nine unique `*PROT` YES floors missed. LAC players: K. Wagler 10+ pts, 2+ ast and 1+ 3PM; B. Ingram 2+ ast and 2+ reb; K. Sanders 5+ pts. MEM players: J. Wells 5+ pts, C. Boozer 2+ ast, C. Coward 3+ 3PM. The losing side's role players and the winner's bench all came in under their floors in a 22-point road blowout. This is the blowout minutes mechanism already logged in CLA-441 [R]. MEM@LAC legs were placed about 3.5 times each on average (201 placements of 58 unique legs), so one game script cost 40 missed placements across 9 tickets.
- **UTA@LA.** The four misses were NO LA by 1.5+ and 2.5+ (two legs), NO LA team total over 3.5, and UTA team total YES over 1.5. They share one script: an LA shutout win. The same-game ladder turned a single outcome into four misses.

### 3.5 Passed winners and passed losers: GB-145's named Dec 26 menu [M]

Graded on Dec 26 finals (`d26_finals.jsonl`). Asks are GB-145's 5:00 PM snapshot.

| Group | Legs | Hit | Mean ask | Misses |
|---|---|---|---|---|
| NHL NO Over 9.5 (PIT@CAR 94, TB@FLA 97, UTA@LA 92, VGK@SJ 92, CBJ@WSH 92, NYI@BOS 85) | 6 | 4 | 92.0 | PIT@CAR 10 goals, CBJ@WSH 10 goals |
| Other NHL (YES Over 2.5 UTA@LA 98; NO TB by 1.5+ 98; NO MTL by 4.5+ 97; NO CBJ team over 5.5 96) | 4 | 4 | 97.3 | — |
| NBA (NO Over 235.5 TOR@ORL; NO Over 241.5 NOP@BKN; YES Over 192.5 and NO Over 251.5 MEM@LAC; NO Over 254.5 DET@CHI; NO TOR team over 123.5; NO CHI by 24.5+; NO MEM by 34.5+; NO NOP by 11.5+) | 9 | 9 | 97.9 | — |
| NFL WAS@MIN (NO WAS by 14.5+ / 15+; NO MIN by 23.5+; NO Over 64.5; YES Over 22.5; YES MIN team over 7.5) | 6 | 6 | 95.7 | — |
| NCAAF MINN@UCF (NO Over 63.5; NO MINN by 17.5+) | 2 | 2 | 95.5 | — |
| **All** | **27** | **25** | **95.8** | 2 |

Not graded: the Marshall bowl leg and the NHL 1P spread (no final on disk).

- **Passed losers.** Ten goals in 2 of 11 NHL games is unusual but not alarming. At the exact 2024-25 base rate of 7.4% Over 9.5 [R CLA-084], P(2 or more of 11) is about 19%. Still, GB-145 itself required goalie, xG and referee filters before using this leg. None were applied, and J433 placed CBJ@WSH at 4:53 PM, before GB-145 was even finished. CLA-365 already keeps NHL NO Over 9.5 shadow-only [R]. This night supports that rule and is not evidence against it.
- **Passed winners.** The non-NHL-9.5 menu went 21 of 21 at 97.1¢. These were the legs GB-145 actually recommended. The window tickets passed on them and took near-line legs at 61–85¢ instead.
- **Why the switch happened.** The menu legs are worth about +3% of multiple each. The near-line legs gave the ladders their multiple: the 18 sub-85¢ or moneyline unique legs carry about 1/0.78¹⁸ ≈ 88x of posted multiple, and the same count at 97¢ gives 1.7x. That is the capacity problem from §5, not a selection mistake that could be fixed for free.

### 3.6 GB-145's RFQ base ticket and its same-game additions [M]

- **Base.** The 4 base `*PROT` legs went 4 for 4: Powell 10+ pts at 96¢, Coward 10+ pts at 95¢, Flagg 4+ reb at 92¢, and Hockenson 2+ rec.
- **Same-game DET@CHI additions** (5 graded): Ausar Thompson 4+ reb `*PROT` **missed** (93/91¢ in the RFQs) and Jenkins 1+ 3PM `*PROT` **missed** (88/85¢). Claxton 2+ reb `*PROT` at 99¢, NO CHI by 24.5+ and NO Over 254.5 hit.
- **Independent additions** (10 graded): the only misses were the two NHL NO Over 9.5 legs above.
- **Takeaway.** Same-game additions were cut in price (GB-145 §3), and in this sample the sub-96¢ ones also missed. That is 2 of 5 against 2 of 10 for independent legs. The sample is tiny, but the direction agrees with the haircut evidence.

## 4. Failure modes

| ID | Failure mode | Evidence | Fix |
|---|---|---|---|
| FM1 | **The status was not binding.** Legs were placed under rules that had no verdict, or only a conditional one (G06 secure ask; G13 booster definition; live cushion). The pre-bet audit logged BLOCK on the D26LATE tickets and they were placed anyway. | §2; CLA-270 §7 [R] | K4 status gate (§6, §7) |
| FM2 | **Booster label drift.** Game-line legs under 85¢ and moneylines were treated as boosters. | Under 85¢ or ML: 13 of 18 at 78.0¢, Brier 0.173; 90¢+: 18 of 18 | K2 band 0.90–0.99, no moneylines |
| FM3 | **Same-game booster ladders,** against GB-145's own rule. | 8 of 11 games had 4+ game-line legs; UTA@LA lost 4 legs on one script | K2: one game-line leg per game, none in games with player legs |
| FM4 | **Sub-96¢ `*PROT` YES floors concentrated in one blowout game.** | 129 placements at 70.5% against 84.2¢; MEM@LAC carried 40 of 65 misses | K1 (96¢), K5 per-game cap |
| FM5 | **Unvalidated in-game legs.** | 146 of 345 placements in-game; 30 misses against 19.2 expected | K3: pregame only until the live scanner has a verdict |
| FM6 | **The rung was filled by relaxing the vetoes.** Without FM2 and FM4 legs, the admissible pool could not reach 100x+. | §5: the fixed tickets come to 1–24x | K6: skip the rung and report |

## 5. Counterfactual ticket replay (9 graded window tickets) [M]

Rules: R1 drops `*PROT` YES under 96¢ or unpriced. R2 also drops game-line legs that are unpriced, under 85¢ or moneylines. R3 also keeps at most one game-line leg per game (the highest ask) and none in a game that has a `*PROT` leg on the same ticket. "Mult" is 1/Π(ask), with 0.90 for an unpriced leg.

| Ticket | Base legs / misses / mult | R1 | R1+R2 | R1+R2+R3 | Hits removed by R1–R3 |
|---|---|---|---|---|---|
| D26LATE_PROT_100X | 16 / 4 / 25x | 11 / 2 / 7x | 6 / 0 / 2x | 5 / 0 / 1x | 7 |
| D26LATE_PROT_250X | 15 / 3 / 17x | **7 / 0 / 4x** | 2 / 0 / 1x | 2 / 0 / 1x | 10 |
| D26LATE_PROT_500X | 21 / 4 / 54x | 10 / 2 / 8x | 3 / 0 / 1x | 3 / 0 / 1x | 14 |
| D26LATE_PROT_1000X | 25 / 6 / 303x | 11 / 4 / 15x | 2 / 0 / 1x | 2 / 0 / 1x | 17 |
| D26LIVE_PROT_100X_B | 53 / 6 / 224x | 28 / 3 / 13x | 27 / 3 / 12x | 9 / 0 / 2x | 38 |
| D26LIVE_PROT_500X | 58 / 12 / 1,038x | 31 / 4 / 24x | 27 / 3 / 12x | 9 / 0 / 2x | 37 |
| D26LIVE_PROT_1000X | 65 / 13 / 2,635x | 31 / 4 / 24x | 27 / 3 / 12x | 9 / 0 / 2x | 43 |
| untracked 32KXFZM2M | 52 / 10 / 425x | **16 / 0 / 5x** | 1 / 0 / 1x | 1 / 0 / 1x | 41 |
| untracked ODN7H3D7K | 40 / 7 / 120x | **10 / 0 / 3x** | 1 / 0 / 1x | 1 / 0 / 1x | 32 |

- The expected number of clean base tickets at the ask was about **0.13** of 9. Losing all 9 was the likely outcome (about 87%) even with perfectly calibrated legs. **The tickets were long-shot rungs, priced roughly fair, and they lost.** The excess misses (65 against 40) are real, but they come from the specific classes in §3.
- R1 alone gives 3 clean tickets, at 3x, 4x and 5x. R1–R3 gives 9 clean tickets at 1–2x. **No fix rescues the requested rungs.**
- Under the CLA-365 capacity table [R], a 100x rung needs about 140x posted and 1000x needs about 1,530x. With K1–K3 on Dec 26 evening, the admissible pool topped out near 24x. The right output was "100X–1000X skipped; admissible pool reaches 24x" and the $44.83 stays unspent.
- **Two-sided cost.** R1–R3 removed 239 hit placements to remove 65 missed ones. In dollars that is not a free fix. It replaces a $44.83 near-certain loss with no bet, or with small rungs the request never asked for.

Program (single line; paste inline from the repo root):
```
jq -c 'fromjson? // empty' research/claude_architect/reports/CLA-459_scripts/d26_legs.jsonl | jq -s -c 'def gl: (.c|startswith("gl")); def r1: (.c=="prot_yes" and (.a2==null or .a2<0.96)) | not; def r2: (gl and (.a2==null or .a2<0.85 or (.c|test("ml")))) | not; def summ($L): {n:($L|length), miss:($L|map(select(.y==0))|length), mult:(($L|map(.a2 // 0.9)|reduce .[] as $x (1; . * $x)) as $p | if $p>0 then (1/$p|round) else null end)}; map(select(.win=="post")) | group_by(.ticket_tag) | map(. as $T | ($T|map(select(.c=="prot_yes"))|map(.game)|unique) as $pg | ($T|map(select(r1))) as $A | ($A|map(select(r2))) as $B | (($B|map(select(gl|not))) + ($B|map(select(gl and (.game as $g|$pg|index($g)|not)))|group_by(.game)|map(max_by(.a2)))) as $C | {tag:$T[0].ticket_tag, base:summ($T), r1:summ($A), r12:summ($B), r123:summ($C)}) | .[]'
```

## 6. Rules, with chronological evidence

Each rule lists its out-of-sample record before Dec 26 (CLA-452 walk-forward splits [R]). It then gives the Dec 26 window result as a forward check, because the GB-145 rule text was frozen at 5:23 PM, before those games.

| Rule | Definition | Before Dec 26 (out of sample) | Dec 26 window (forward) | Status |
|---|---|---|---|---|
| **K1** `*PROT` secure ask | Admit `*PROT` YES only if `ask ≥ 0.96` and `mid ≥ 0.955`; unpriced counts as fail | Under 96¢, Dec 16–26: 80.9% vs 87.4¢, n 687, z −2.81; 96¢+: 88 of 88, z +4.98 [R CLA-452] | Under 96¢: 141 of 184 placements; 96¢+: 16 of 16 | On record (CLA-365 K2). Enforce. |
| **K2** Booster band | Game-line leg admitted as a booster only if it is a total or team-total NO, or a total YES floor, with `0.90 ≤ ask ≤ 0.99` and width ≤ 5¢. No moneylines. Spread NO stays **shadow**. At most **1 per game**, and none in a game that has a player leg on the ticket. | Tail-total NO 85¢+: early 95.8% vs 90.1¢ (n 48), late 96.6% vs 89.1¢ (n 59, z 2.44). 80–85¢ early: 71.0% vs 81.7¢. Spread NO 85¢+ late: 83.3% vs 88.8¢ (n 66) [R] | 90¢+ game-line: 18 of 18 unique; 85–90¢: 9 of 12; spread NO: 9 of 13 | Shadow. Forward t on totals about 2.4–2.9; needs 3.0. |
| **K3** Pregame only | Reject any leg whose game has started at placement (scheduled start ≤ placement time) | No validation exists [R CLA-270, CLA-365] | 146 in-game placements; 30 misses vs 19.2 expected | Enforce as a status rule, not an edge |
| **K4** Status binding | A leg whose governing rule has no verdict at placement time goes to **shadow**. A ticket with a BLOCK audit is not placed. | CLA-270 rule timeline [R] | 9 of 9 graded window tickets broke this | Spec. Process rule, needs Blaine's sign-off. |
| **K5** Per-game cap | At most 6 legs from one game per ticket. Across a wave, at most 25% of a wave's unique legs from one game. | Leg reuse and game clustering cost [R CLA-452, CLA-453] | MEM@LAC: 201 of 345 placements, 40 of 65 misses | Shadow. Thresholds chosen on this window, so it needs fresh slates. |
| **K6** Rung capacity | If the K1–K5 admissible pool cannot reach `rung × haircut` (1.40 / 1.45 / 1.61 / 1.53 for 100 / 250 / 500 / 1000x), output `SKIP_AND_REPORT`. Never relax a veto to fill a rung. | CLA-365 §4.5 [R] | Admissible pool peaked at about 24x | On record. Enforce. |

**Brier, window unique legs [M]:**
- Game-line 85¢+ non-moneyline: 0.088 (n 29). Under 85¢ or moneyline: 0.173 (n 18).
- `*PROT` YES under 90¢: 0.188. `*PROT` YES 96¢+: 0.001.

**Multiple-testing ledger (this report).** Seven looks were tried on the window data: the 85¢ floor, the 90¢ floor, one-per-game, no player game, in-game split, the per-game cap at 6, and the 25% wave share. Every threshold except K1's 96¢ (fixed before this report) was chosen with this window in view. **The window cannot serve as the forward test for those thresholds.** The first clean forward test is the first slate after Blaine lifts the hold, scored by the shadow gate. The untouched holdout stays Dec 27+.

**Dabble 16-leg slips.** No Dabble slip falls in this window in the ticket ledger, so there is no Dabble counterfactual here. The standing evidence still applies: rank Dabble legs by probability, with mid ≥ 0.965 hitting about 95% (CLA-393 [R]). Slips stay at exactly 16 legs, and on NHL slates they wait for the ~2:30 PM goalie report. K2's one-per-game and NHL NO Over 9.5 shadow rules carry over to Dabble team-level legs.

## 7. Prototype: status-window gate (shadow only)

File: `CLA-459_scripts/cla459_status_window_gate.py`. Unexecuted; run its `--selftest` where Python is allowed.

**Features (exact definitions).**
- `cls`: `prot_yes` if the series name contains `PROT` and side = yes. Otherwise `gl_ml` for a `*GAME` series. `gl_tail_{side}` for series containing `SPREAD`, `TOTAL` or `WINMARGIN`. Otherwise `prop_no` / `std_yes`.
- `ask`: best ask at build time. `p_leg = min(ask, mid)`; mid is the leg probability [R CLA-184, CLA-274].
- `in_game`: `placed_at ≥ scheduled_start`.
- `gl_rank`: rank of the leg's ask among that game's game-line legs on the ticket (1 = highest).
- `rule_status_at_placement`: the rule's verdict status if `verdict_t ≤ placed_at`, else `untested`.

**Vetoes (block):**
- V0: player NO ceiling, or YES prop without `*PROT`.
- V1: `*PROT` YES with an ask under 0.96 or unpriced.
- V2: game-line ask outside 0.90–0.99, or a moneyline.
- V3: unpriced game-line leg.
- V4: game-line leg in a game that also has a player leg on the ticket.
- V5: second game-line leg from the same game.
- V6: in-game leg.

**Shadow flag:** S1, rule untested or rejected at placement.

**Ticket decision.** `PLACEABLE` only if `1/Π p_leg(kept) ≥ rung × haircut`. Otherwise `SKIP_AND_REPORT`.

Pseudocode:
```
for leg in candidate_ticket:
    leg.cls, leg.rule = classify(leg)
    leg.status = rule_status(leg.rule, as_of=placed_at)        # verdict must predate placement
    leg.flags = vetoes(leg, ticket_context) + status_flags(leg.status)
    leg.gate  = block if any V* else shadow if any S* else allow
kept = [l for l in legs if l.gate != block]
posted = 1 / prod(min(l.ask, l.mid) for l in kept)
decision = PLACEABLE if posted >= rung * HAIRCUT[rung] else SKIP_AND_REPORT   # never relax vetoes
write shadow rows (leg rows + ticket row); place nothing
```

**Shadow schema.**
- `cla459.status_window.leg.v1`: `ticker, side, game, cls, ask, p_leg, rule_id, rule_status_at_placement, in_game, flags[], gate`.
- `cla459.status_window.ticket.v1`: `placed_at, rung, n_in, n_kept, n_block, posted_mult_kept, posted_needed, p_clean_kept, decision, never_relax_vetoes_to_fill`.
- After settlement the grader appends `y` per leg and `n_missed_kept`, `n_missed_blocked` per ticket. That allows the two-sided score: misses avoided against winners removed.

## 8. Promotion criteria

No rule here changes a live ticket, a Dabble slip or live code until Blaine has seen it and said yes. For the shadow rules (K2, K5) to be proposed:

1. **Forward period.** At least 10 slates scored by the shadow gate after the hold lifts, with Dec 27+ results opened only through that forward run.
2. **Blocked-leg shortfall.** Blocked legs hit below their `p_leg` by ≥ 3 pp, game-clustered **t ≥ 3.0**.
3. **Kept-leg calibration.** Kept legs stay calibrated: |hit − p_leg| ≤ 1.5 pp, and Brier no worse than the ask on kept legs.
4. **Two-sided ticket check.** In a replay of each slate's real tickets, misses avoided per hit removed are reported, and clean-ticket count at a fixed requested rung does not fall.
5. **Ledger.** Every variant is counted in the multiple-testing ledger.

K1 and K6 are already on record; K3 and K4 are process rules for Blaine to accept or reject directly.

## 9. Limitations

- One evening, 9 graded tickets, 11 games. Unique-leg z values stay under 2 for every class.
- Start times are ESPN scheduled times. A leg placed within minutes of the start could be misclassified as pregame or in-game.
- The untracked tickets' asks are filled from the same leg's other Dec 26 placements, not their own fill time.
- GB-145's named-menu asks are from 5:00 PM and may have moved by placement.
- The CLA-452 walk-forward late window (Dec 16–26) includes Dec 26, so the "before Dec 26" column partly overlaps the window. The clean Dec 16–20 week is small (n 3–6 per rule).

## 10. Files

All in `research/claude_architect/reports/CLA-459_scripts/`:
- `d26_tickets.jsonl`: 41 Dec 26 tickets with Pacific placement times from the UUIDv7 order ids.
- `d26_legs.jsonl`: 1,718 placed legs with window, class and filled ask.
- `d26_finals.jsonl`: Dec 26 finals for 17 games.
- `cla459_status_window_gate.py`: unexecuted prototype with a self-test.
- `README.md`: programs and conventions.
