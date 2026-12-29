# CLA-461 — Failure-Mode and Post-Mortem Review: Source status

Claude Architect, Worker 5. Written 2026-12-27, 22:53–23:25 PT. Research only. I placed no orders, sent no RFQs, opened no SQLite database and changed no production code. Every number below comes from inline `jq` run over JSONL/JSON files. Python was refused in this runner. The programs and extracts are in `research/claude_architect/reports/CLA-461_scripts/` (see its `README.md`).

## 0. Bottom line

1. **Source-status failures did not cost us tickets in December.** I replayed 294 graded Kalshi tickets placed Dec 1–26 ($676.35 stake, 5 winners). Source-status flags sit on 52.2% of ticket-legs and 53.5% of misses. That is an enrichment of 1.02, which means no enrichment. No source-status rule reaches |z| ≥ 3 at the leg level. Across 15 tested rules the Bonferroni bar is z ≈ 2.9, and none of them clears it either. This agrees with CLA-182, CLA-209, CLA-272, CLA-300, CLA-370, CLA-373 and CLA-398. Staleness, change age, model age, tracker coverage and "phase unknown" are telemetry, not vetoes.
2. **Voids never decided a ticket.** 56 of the 294 tickets held a void leg, and every one of them also held at least one miss. Only one had exactly one miss. 25 tickets held a `*PROT` protected-exit void, and every one of those had two or more misses. On disk, a void costs multiplier on a ticket that was going to lose anyway. The mean was ln-multiplier 0.128 per void ticket, about a 12% smaller multiple, and it would only have mattered on a winner.
3. **The placement-time availability label catches few voids, and it misses mainly because we place early.** There were 52 NBA void ticket-legs (40 unique legs, 18 player-games). The ESPN tier at placement flagged 4 of them: 3 Doubtful and 1 fresh Questionable. Of the other 48, 22 were protected exits on players who were not listed (unforecastable), 6 were placed on a snapshot more than 180 minutes old (5 DNP, 1 protected exit), and 20 were non-protected voids on players not listed at placement. Using the tier at placement as a veto would have removed 4 voids and passed over 16 winners: 8 Probable and 8 Questionable legs hit. Only Out/Doubtful is clean: 3 voids, 0 passed winners.
4. **After-start legs are the one family with a consistent negative sign, but it is weak and not stable.** 510 unique legs were bought after the scheduled start with no live price. They ran −2.6 pp against the ask (SE 1.6, z −1.56, 66 games). The first half of December was +2.2 pp (n 57) and the second half −3.2 pp (n 453). A shift fitted on the early half made the walk-forward Brier worse (0.13532 → 0.13727). The "tipping" cell, 0–15 minutes after the start, at −7.8 pp is essentially one slate (Dec 23: 113 of 140 ticket-legs, 5 games).
5. **The pre-bet audit carries no information as built.** I joined 52 unique graded legs from the 26 Dec 26 receipts. Every leg returned BLOCK on `calibrated` and `price_proxy`, 51 of 52 returned BLOCK on `open_market`, and `sharp` was UNVERIFIED on all of them. The 43 hits and 9 misses sit in the same cell. An audit that always says BLOCK cannot separate missed legs from winners, and it gets ignored: Dec 26 tickets were placed after BLOCK receipts. **This is the main fixable source-status failure.**
6. **Fixes, ranked by impact on winning legs.** Detail is in §11.
   - **FX-1:** make the audit's checks able to PASS, then make BLOCK binding for phase and availability only.
   - **FX-2:** refresh the injury snapshot to ≤ 180 minutes before any NBA build, and must-swap Out/Doubtful (switch player, never a tighter rung).
   - **FX-3:** keep the width ≥ 5c veto. It is the only shift here that improved walk-forward Brier (0.15682 → 0.15141, 53 test legs).
   - **FX-4:** fix the post-mortem source gaps. 13.2% of December ticket-legs have no recorded ask, and 11.5% of graded Dabble 16-slip legs are "ungraded_nobox".
   - None of these is promotable on hit-rate evidence. Each is a seatbelt or data-integrity fix. I have no promotion request.

## 1. Scope, and what "Source status" means here

The brief comes from the `## Source status` heading of `research/discovery/2026-12-26_discovery.md`. That section only says that the Reddit RSS feeds returned placeholders, web search was refused, and the arXiv listing was reachable. `auto_replenish.py` turns every heading into a brief (see the memory note `source-status-null-and-tracker-quote-status-extracts`). The literal content is about scout coverage and has nothing to post-mortem on tickets. The scout-level reading is:

- **Scout source status.** Reddit is unreachable and web search is refused, so the 12-26 discovery pass has no social or web sources. No ticket used a discovery-sourced rule from that day, so there is no ticket impact to measure.

As earlier lenses of the same heading did, I test the nearest leg-level reading: **the status of the inputs behind each placed leg at placement time**. That covers player availability source, game phase source (scheduled start compared with placement time), quote source (tracker coverage, change age, look age, width), model snapshot age, the pre-bet audit receipt, and grading-source completeness. For each one I ask whether a bad status caused missed legs or lost tickets, and what a veto would have cost in passed winners.

Scope is the core 6 sports. The placed December tickets contain NBA, NHL, NCAAB, NFL and NCAAF legs. MLB is off-season, and the 9 MLB legs on disk are from September–October tickets outside the replay window. Four `cwbb` legs (women's college basketball, on Oct–Nov tickets) are outside the core 6. They are outside the Dec 1–26 replay and I excluded them.

**Holdout.** I read no settlement for any game on Dec 27, 2026 or later. I excluded 32 of the 604 unique graded combos because they hold a leg whose ticker date is on or after 26DEC27. **Disclosure:** while inspecting the field layout of `data/real_kalshi_combos.jsonl`, one command printed the grade of one Dec 27 NBA game-line leg (the last `leg_grades` row in the file). It was not used in any number here, and every later pass filtered by ticker date first.

## 2. Data and joins

| Extract (in `CLA-461_scripts/`) | Source | Rows |
|---|---|---|
| `combos.jsonl` | `data/real_kalshi_combos.jsonl` `leg_grades` rows, latest per combo ticker, no leg dated ≥ Dec 27 | 572 tickets |
| `money_rows.jsonl` | same file, fill/settlement/regrade events | stake and revenue per combo |
| `tickets.jsonl` | combos + money | 572 |
| `tl.jsonl` | ticket-legs joined to `CLA-300_scripts/shadow_placed_ticket_legs_v4.jsonl` by ticket id and `ticker:side` | 18,336 ticket-legs (11,151 matched to v4 status) |
| `tl2.jsonl` | + ticket placement as-of (v4 `asof_utc`), event start (v4 `tip_utc` per event), recomputed minutes to start, player key | 18,336 |
| `nba_avail.jsonl` | NBA player legs + ESPN snapshot tier at placement (CLA-300 stage L2 program, unchanged) | 6,638 |
| `tl3.jsonl` | + placement tier `tp`, phase `ph` (v4, else derived), void kind `vk` | 18,336 |
| `rc26.jsonl` | `research/preflight/receipts/2026-12-26/*.json` | 26 receipts |

Why the join was rebuilt:

- **The CLA-300 v4 per-leg status table holds no void legs.** It inherits CLA-185's void-less placed table; this is trap 2 in CLA-300's README. So per-leg outcomes, including voids, come from `leg_grades`. Status comes from v4 where it matches. For the 73 December void legs I re-derived phase from the ticket as-of and the event start, and I computed availability at placement myself by running the CLA-300 L2 stage on `espn_labels.jsonl`.
- **The replay universe** is the 294 tickets that have a v4 placement as-of and are dated Dec 1–26: 11,224 ticket-legs, 1,702 misses and 73 voids. Every stake is known, from fills or the v4 `placed_stake_usd`.
- **The leg-level universe** is 5,905 unique `ticker:side` legs. 5,005 of them have an ask and did not void. The other 900 lack an ask (§9).

Conventions: a leg hits when `outcome == "hit"`. Δ is hit rate minus ask in percentage points. SE and z are clustered by game, using the event segment of the ticker. "Early" means games on or before Dec 15 and "late" means Dec 16–26. B452 is CLA-452's baseline fix: drop `*PROT` YES legs under 96c and drop all NCAAB legs.

## 3. Failure-mode taxonomy

| Family | Flag (exact definition) | Where it comes from |
|---|---|---|
| Availability | `tp` = ESPN tier at placement from the latest snapshot at or before the as-of, used only if the snapshot is ≤ 180 min old. Values: OUT, DOUBTFUL, Q_FRESH (note < 24 h), Q_OLD, PROBABLE, NOT_LISTED. `OLD` if the latest snapshot is > 180 min old | `espn_labels.jsonl` (CLA-300) |
| Phase | `ph` = pre if start − as-of > 0; tipping if −15 < start − as-of ≤ 0 min; live if ≤ −15 min; unknown if there is no start time | v4 `phase` / `min_to_tip` |
| Coverage | `SPORT_NOT_TRACKED` (NFL, NCAAF, MLB: tracker never logged them); `NO_TRACKER_QUOTE` | v4 flags |
| Quote freshness | `LOOK_STALE_90M` (no logger run in 90 min); `CHG_LT35` = quote changed ≤ 35 min before placement; `WIDE5` = tracker width ≥ 4.5c (i.e. 5c+ on the tick grid) | v4 |
| Model freshness | `MODEL_OLD6H` = model snapshot ≥ 6 h old at placement | v4 `model_age_h` |
| Audit | receipt check value per leg (`calibrated`, `open_market`, `price_proxy`, `sharp`, `core_sport`, `dup_no`) | `research/preflight/receipts/2026-12-26/` |
| Grading source | ask missing on the fill/grade record; Dabble `ungraded_nobox` | `leg_grades`, `CLA-088_scripts/legs_u.jsonl` |

## 4. Leg-level calibration by flag (unique legs, Dec 1–26)

File: `p2_unique_leg_cells.jsonl`.

| Flag | n | games | hit | ask | Δ pp | SE | z | Brier at ask | early Δ (n) | late Δ (n) | Δ net of B452 (n) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| all placed legs | 5,005 | 368 | 0.858 | 0.867 | −0.9 | 0.6 | −1.46 | 0.1158 | −0.5 (1,943) | −1.1 (3,062) | +0.3 (3,754) |
| tipping (0–15 min after start) | 103 | 7 | 0.816 | 0.894 | −7.8 | 3.5 | −2.22 | 0.1544 | −40.5 (2) | −7.2 (101) | −6.2 (63) |
| live, no live price | 407 | 63 | 0.860 | 0.872 | −1.2 | 1.8 | −0.69 | 0.1186 | +3.7 (55) | −2.0 (352) | −2.1 (316) |
| any after start | 510 | 66 | 0.851 | 0.877 | −2.6 | 1.6 | −1.56 | 0.1258 | +2.2 (57) | −3.2 (453) | −2.8 (379) |
| phase unknown | 712 | 57 | 0.813 | 0.818 | −0.5 | 2.1 | −0.25 | 0.1414 | +1.6 (418) | −3.5 (294) | +2.2 (559) |
| sport not tracked | 946 | 70 | 0.830 | 0.833 | −0.3 | 1.7 | −0.17 | 0.1326 | +1.6 (418) | −1.8 (528) | +2.7 (626) |
| no tracker quote | 1,188 | 152 | 0.873 | 0.879 | −0.6 | 1.2 | −0.53 | 0.1041 | −0.6 (235) | −0.6 (953) | +0.1 (1,029) |
| look stale 90 min | 186 | 11 | 0.849 | 0.862 | −1.2 | 3.1 | −0.39 | 0.1209 | −1.4 (99) | −1.0 (87) | −1.2 (186) |
| width ≥ 5c | 65 | 35 | 0.815 | 0.888 | −7.2 | 5.4 | −1.34 | 0.1527 | −6.0 (12) | −7.5 (53) | −7.0 (38) |
| changed ≤ 35 min before | 761 | 200 | 0.837 | 0.864 | −2.7 | 1.5 | −1.82 | 0.1304 | −4.5 (241) | −1.8 (520) | −2.1 (545) |
| model ≥ 6 h old | 984 | 135 | 0.876 | 0.863 | +1.3 | 1.2 | +1.04 | 0.1017 | +0.5 (587) | +2.4 (397) | +1.3 (908) |
| ESPN snapshot > 180 min old (NBA) | 309 | 22 | 0.845 | 0.871 | −2.6 | 2.4 | −1.08 | 0.1326 | −0.5 (64) | −3.1 (245) | +1.0 (118) |

How to read the table:

- The overall December drag of −0.9 pp disappears once sub-96c `*PROT` and NCAAB legs are removed (+0.3 pp, n 3,754). That is CLA-452's result, and source status adds nothing on top of it.
- Only three flags have a negative sign in both halves and net of B452: after-start, width ≥ 5c and changed ≤ 35 min. None of them reaches |z| 2 net of B452.
- "Changed ≤ 35 min" is CLA-209's closed freshness reversal. It shrinks from −4.5 to −1.8 pp, as CLA-209 found.
- The old-snapshot cell's −2.6 pp becomes +1.0 net of B452. It was a `*PROT` < 96c composition effect.

## 5. Two-sided ticket replay

Each rule drops its flagged legs from each ticket. A lost ticket counts as **rescued** if every one of its misses was flagged. A **winner touched** is a winning ticket that held a flagged leg; dropping that leg would have lowered its multiple, or removed the ticket if all its legs were flagged. "After B452" counts tickets rescued only when the rule is added to B452.

There were 294 tickets and 5 winners. B452 alone rescues 36. File: `p1_rule_replay.json`.

| Rule | ticket-legs | hit / miss / void | Δ pp (ticket-leg) | tickets touched | lost tickets rescued | winners touched | extra rescues on top of B452 |
|---|---|---|---|---|---|---|---|
| tipping | 212 | 173 / 34 / 5 | −5.7 | 15 | 1 | 0 | 3 |
| live, no live price | 941 | 801 / 140 / 0 | −3.5 | 55 | 9 | 1 | 8 |
| any after start | 1,153 | 974 / 174 / 5 | −3.9 | 60 | 15 | 1 | 15 |
| phase unknown | 1,702 | 1,362 / 327 / 13 | −2.4 | 123 | 38 | 4 | 41 |
| sport not tracked | 1,944 | 1,584 / 360 / 0 | −2.3 | 121 | 44 | 4 | 44 |
| no tracker quote | 2,934 | 2,537 / 397 / 0 | −0.9 | 171 | 18 | 1 | 30 |
| look stale | 861 | 740 / 121 / 0 | −1.9 | 34 | 6 | 1 | 14 |
| width ≥ 5c | 146 | 116 / 30 / 0 | −10.1 | 77 | 1 | 0 | 0 |
| changed ≤ 35 min | 1,660 | 1,376 / 284 / 0 | −3.9 | 125 | 9 | 0 | 11 |
| model ≥ 6 h | 1,704 | 1,462 / 242 / 0 | 0.0 | 176 | 15 | 0 | 28 |
| Out/Doubtful at placement | 3 | 0 / 0 / 3 | — | 1 | 0 | 0 | 0 |
| + fresh Questionable | 12 | 6 / 2 / 4 | — | 7 | 0 | 0 | 0 |
| any listed at placement | 23 | 16 / 3 / 4 | — | 16 | 0 | 0 | 0 |
| snapshot > 180 min | 754 | 651 / 97 / 6 | −4.1 | 50 | 7 | 5 | 3 |
| B452 (reference) | 3,053 | 2,515 / 517 / 21 | −5.2 | 189 | 36 | 1 | — |

**Most "rescues" are abstentions, not repairs.**

- **After-start.** All 15 tickets "rescued" by the after-start rule were placed wholly after the start: `D16_LIVE_*`, `D23N_*`, `D26LATE_PROT_*` and `FX3`. For those tickets the rule means "do not place the ticket". It does not mean "swap one leg". Not one lost ticket had an after-start leg as its only miss (`p4_ticket_status.json`, `as_one_miss_is_as = []`).
- **Phase unknown and not tracked.** The same applies here. Those "rescues" are whole NFL, NCAAF and untracked tickets. These tickets won 4 times against 2.15 expected at the ask (`p5_ticket_roi_by_phase.json`), so abstaining from them would have cost us the better half of December's winners.

**Passed winners.**

- The after-start rule would have removed one winner: `D16_LIVE_HI2`, 9 legs, all bought live, $2.50 stake, $6.66 back.
- The snapshot-age rule touches 5 of the 5 December winners.
- The Out/Doubtful must-swap touches no winner and no miss. It only removes voids.

**Ticket ROI by placement-phase mix.** File: `p5_ticket_roi_by_phase.json`. The last column is Σ Π(ask) over tickets whose legs all have an ask.

| Mix | tickets | won | stake | returned | ROI | expected wins at ask |
|---|---|---|---|---|---|---|
| all legs pre-start | 140 | 0 | $263.66 | $0.00 | −100% | 4.83 (139 priced) |
| pre + phase unknown | 52 | 0 | $131.60 | $0.00 | −100% | 0.22 (41 priced) |
| all phase unknown (mostly NFL/NCAAF) | 42 | 4 | $104.56 | $70.21 | −32.9% | 2.15 (22 priced) |
| mixed pre + after start | 45 | 0 | $134.85 | $0.00 | −100% | 0.17 (33 priced) |
| all after start | 15 | 1 | $41.68 | $6.66 | −84.0% | 0.58 (13 priced) |

The all-pre-start group went 0 for 140 against 4.83 expected at the ask. A Poisson tail of e^−4.83 gives 0.8%. Using −0.9 pp per leg over a median of 34 legs, the expectation shrinks to about 3.4, and the tail to about 3%. That is the leg drag and correlation story of CLA-452 and CLA-455. Source status does not explain it, because these are the tickets with the *cleanest* status.

## 6. Voids: availability-source post-mortem

### 6.1 What the voids were

Of the 128 void ticket-legs on graded tickets, 73 fall in December. Only NBA voids can be checked against an injury label.

| NBA void kind (December, ticket-legs) | ticket-legs | unique legs | player-games | tier at placement | tier at tip − 60 (joined) | median minutes from placement to start |
|---|---|---|---|---|---|---|
| DNP ("Confirmed DNP", "Cancelled") | 16 | 11 | 7 | 10 not listed, 5 old snapshot, 1 Questionable | 3 OUT, 3 not listed (10 unjoined) | 445 |
| player left, scored void ("…OUT in Q2 or later") | 12 | 8 | 6 | 3 Doubtful, 9 not listed | 3 OUT, 1 Q, 5 not listed (3 unjoined) | 58 |
| `*PROT` protected exit ("protected pre-tipoff fair price") | 23 | 7 | 4 | 22 not listed, 1 old snapshot | 23 not listed | 86 |
| other | 1 | 1 | 1 | not listed | not listed | 185 |

Outcomes for NBA player legs by tier at placement (6,638 ticket-legs; `nba_avail.jsonl`):

| Tier at placement | ticket-legs | hit | miss | void |
|---|---|---|---|---|
| NOT_LISTED (fresh snapshot) | 5,861 | 4,995 | 824 | 42 |
| snapshot > 180 min old | 754 (740 NL, 8 PROB, 4 OUT, 2 Q) | 651 | 97 | 6 |
| DOUBTFUL | 3 | 0 | 0 | 3 |
| QUESTIONABLE fresh | 9 | 6 | 2 | 1 |
| QUESTIONABLE old | 3 | 2 | 1 | 0 |
| PROBABLE | 8 | 8 | 0 | 0 |

### 6.2 Two-sided counterfactual

- **Must-swap Out/Doubtful** (CLA-370 SS-1). It removes 3 voids and passes 0 winners. Ticket effect: 0 rescues, because the one ticket involved also had misses. This rule is free and stays.
- **Should-swap fresh Questionable.** Removes 1 void and 2 misses, and passes 6 winners. With n = 9 it is a coin-flip rule. CLA-370's history (34 of 90 voided, and the rest settled 49 of 53 at mid 0.90) is the better evidence. Keep it as a swap hint, never as a drop.
- **Old snapshot at placement.** 754 ticket-legs on 50 tickets were bought when the newest ESPN snapshot was more than 180 minutes old. They include 4 legs on players that the old snapshot listed OUT, and 3 of those hit (the label was stale). Their −4.1 pp at the ticket-leg level is `*PROT` < 96c composition (+1.0 pp net of B452). **The failure is that we built without a fresh label, not that the label was wrong.** The fix is FX-2: refresh first.
- **Protected exits** cannot be predicted from any label: all 23 were on players not listed. They are Protected Picks working as designed. In each case the player started and then left, and the leg was voided at the pre-tipoff fair price instead of missing. Every one of the 25 tickets that held a protected-exit void had two or more other misses, so Protected Picks saved no December ticket. It also cost nothing. Kalshi treats a void as proportional removal (CLA-398: the one void-only combo paid 89.8%), and a protected exit replaces a likely miss.

### 6.3 Multiplier cost of voids

- The 56 void tickets lost a mean ln-multiplier of 0.128 to voided legs, which is about 12% of the multiple.
- That loss only matters on a ticket that would otherwise win, and no December void ticket came within one miss except one.
- The expected-value cost is therefore about P(win) × 12% of stake × multiple. That is cents across the month.

**Voids are a multiplier-efficiency problem, not a hit-rate problem.** They do not justify placing later. CLA-373 found that early placement after an injury check is safe, because 4 of 864 unlisted-at-tip−360 player-games voided.

## 7. Phase source: legs bought after the start

- The after-start cell is NBA −3.0 pp (383 priced unique legs) and NHL −3.6 (76), against NCAAB +2.1 (51). File: `p7_phase_detail.json`.
- The tipping cell is one slate: Dec 23 holds 113 of the tipping unique legs. They span 5 NBA games and the tags `D23L_*` and `D23N_*`. Dec 16, 17 and 22 contribute 25 legs, most with no ask recorded.
- Width ≥ 5c is not an in-play artifact: 46 of the 68 wide unique legs were bought pre-start.
- Walk-forward (`p6_walkforward_brier.json`, fit on Dec 1–15, test on Dec 16–26):

| Flag | fit n | fitted shift | test n | test Δ | Brier at ask | Brier, fitted shift | Brier, fixed −3 pp |
|---|---|---|---|---|---|---|---|
| after start | 57 | +2.2 | 457 | −3.4 | 0.13532 | 0.13727 (worse) | 0.13419 |
| tipping | 2 | −40.5 | 101 | −7.2 | 0.15032 | 0.25620 (worse) | 0.14691 |
| width ≥ 5c | 12 | −6.0 | 53 | −7.5 | 0.15682 | **0.15141 (better)** | 0.15321 |
| changed ≤ 35 min | 241 | −4.5 | 544 | −1.6 | 0.11474 | 0.11538 (worse) | 0.11470 |
| snapshot > 180 min | 64 | −0.5 | 257 | −3.0 | 0.12491 | 0.12465 | 0.12403 |
| look stale | 99 | −1.4 | 87 | −1.0 | 0.14538 | 0.14531 | 0.14571 |

A fixed −3 pp haircut on after-start legs, chosen after looking at the data, would help Brier slightly. Combined with CLA-272 (−3.5, SE 2.0), CLA-370 (−1.9, SE 1.7) and this run (−2.6, SE 1.6), the sign is consistent across three overlapping looks, but these are not independent samples.

**Verdict:** enforce the existing "no leg after the scheduled start without a live price" BLOCK (FX-1) as a seatbelt. It costs nothing in expected value, because the legs are at best fair. It would have removed one December winner ($4.16 net), and it would have spared $41.68 of all-after-start stake. Do not build a selector or a haircut on it.

## 8. Audit source: the receipts

The Dec 26 receipts and the graded legs (`rc26.jsonl`) join on 52 unique legs from 26 receipts. Only 4 receipts have exactly the same leg set as a graded ticket; the other 22 are rung variants or were re-cut before placement.

| Check | Values on the 52 graded legs | hit / miss |
|---|---|---|
| `calibrated` | BLOCK 52 | 43 / 9 |
| `price_proxy` | BLOCK 52 | 43 / 9 |
| `open_market` | BLOCK 51, PASS 1 | 43 / 8 and 0 / 1 |
| `sharp` | UNVERIFIED 52 | 43 / 9 |
| `core_sport` | PASS 52 | 43 / 9 |
| `dup_no` | PASS 14, not run 38 | 11 / 3 and 32 / 6 |
| scoreboard state | pre 51, none 1 | pre: 8 of 51 missed; none: 1 of 1 missed |

All 26 Dec 26 receipts and all 32 Dec 27 receipts say BLOCK (`PREBET_RECEIPTS.jsonl`). CLA-373 traced `calibrated` to `calibrated_model_p` failing on every leg. A check that fails on every leg has no discrimination: its two-sided counterfactual is "veto everything or nothing". Because it always fires, people learned to place past it. CLA-209 found four `D26LATE_PROT_*` tickets placed 30–110 s after receipts that returned BLOCK. **This is the post-mortem's main finding for the auditing priority. The audit's source status is broken, not the legs'.**

## 9. Miss attribution and post-mortem source gaps

File: `p3_miss_attribution.json`. December replay: 11,224 ticket-legs, 1,702 misses, 73 voids.

| Flag | share of ticket-legs | share of misses | enrichment | voids |
|---|---|---|---|---|
| any source-status flag | 52.2% | 53.5% | 1.02 | — |
| after start | 10.3% | 10.2% | 1.00 | 5 |
| phase unknown | 15.2% | 19.2% | 1.27 | 13 |
| sport not tracked | 17.3% | 21.2% | 1.22 | 0 |
| no tracker quote | 26.1% | 23.3% | 0.89 | 0 |
| look stale | 7.7% | 7.1% | 0.93 | 0 |
| width ≥ 5c | 1.3% | 1.8% | 1.36 | 0 |
| listed at placement | 0.2% | 0.2% | 0.86 | 4 |
| ask missing | 13.2% | 16.1% | 1.22 | 10 |

- The enrichments of 1.2–1.3 for unknown phase and untracked sports are price, not status. Those legs carry lower asks (0.818 and 0.833 against 0.867), and they hit at their ask (§4).
- The miss rate is 14.7% on clean ticket-legs and 15.6% on flagged ones.
- **Ask missing** is a data-integrity failure in the post-mortem source: 1,482 December ticket-legs (13.2%) have neither a `side_ask` on the grade row nor an `ask_paid` in v4. Every hit-versus-ask and multiplier figure is blind on those legs.
- **Dabble.** Of 1,028 graded 16-slip legs in `CLA-088_scripts/legs_u.jsonl`, 118 (11.5%) are `ungraded_nobox`, 3 are `ungraded`, 3 are `unresolved` and 2 are void. One leg in nine on Dabble cannot be scored at all. That blinds any 16-leg accuracy post-mortem far more than any status flag does. Dabble voids are rare (2 of 1,028), so availability is not where Dabble accuracy is lost.

## 10. Effect on the brief's priorities

| Priority | What source status explains | Fix |
|---|---|---|
| Protected star floors (`*PROT` YES) | Protected exits caused 23 of 52 NBA void ticket-legs, all on unlisted players and none decisive. The `*PROT` drag (<96c) is price, not status | Keep `*PROT` mandatory and keep the 96c floor (CLA-394/452). No status rule |
| Right-tail breakouts | No status flag is enriched on ceiling or right-tail legs (no cell with n ≥ 30 deviates) | None |
| Tail-total and spread boosters | Game lines carry no availability status. After-start game lines are in the −2.6 pp cell | FX-1 seatbelt |
| Dabble 16-leg accuracy | 11.5% of graded legs cannot be graded (no box score) | FX-4: box-score fallback for grading (ESPN `didNotPlay` + minutes, CLA-300) |
| Combo multiplier efficiency | Voids waste about 12% of the multiple on 19% of tickets, never decisively | FX-2 (refresh, then must-swap Out/Doubtful). Do not place later |
| Pre-bet and post-mortem audit | The audit always BLOCKs and gets ignored; 13% of ticket-legs have no ask | FX-1 and FX-4 |

## 11. Fixes, concrete

### FX-1 — Make the audit able to PASS, then make two checks binding

- **Diagnosis.** Every leg BLOCKs on `calibrated` and `price_proxy`, and 51 of 52 on `open_market`.
- **Spec.**
  - `calibrated`: PASS when `p_leg = min(model_p, mid)` exists, or when `mid` alone exists. The mid is the leg probability (CLA-274/396). BLOCK only when there is no executable two-sided quote at audit time.
  - `price_proxy`: PASS when `ask − bid ≤ 0.04` (width under 5c). WARN at width ≥ 5c, and BLOCK on Kalshi `*PROT`/standard YES legs with width ≥ 5c (ties to FX-3).
  - `open_market`: compare `market_status == "active"` at audit time with the event start time. Do not compare it with settlement.
  - **Binding BLOCKs** (placement refuses without `--override-reason`): (a) `now ≥ start_utc − 0 min` and no live price, the after-start rule; (b) an ESPN tier of OUT or DOUBTFUL on a snapshot ≤ 180 min old (FX-2).
  - Every other check is WARN only.
- **Promotion criteria.** Replay the last 7 slates of receipts. A BLOCK rate under 5% of legs means the check discriminates. In shadow, BLOCKed legs must hit at least 2 pp under their mid over ≥ 150 BLOCKed legs. Otherwise demote the check to WARN.

### FX-2 — Fresh availability before any NBA build; must-swap Out/Doubtful

- **Feature definitions.**
  - `snap_age_min = (asof − latest_snapshot_ts)/60`
  - `tier` = row for `team + first initial + surname` (drop Jr/II/III; retry without a trailing PG/SG/SF/PF), else NOT_LISTED
  - `q_fresh = note_age_h < 24`
- **Rule.**
  - If `snap_age_min > 180`, fetch a new snapshot before the build. If none can be fetched, mark every NBA player leg `AVAIL_UNVERIFIED`; it can still be placed.
  - OUT or DOUBTFUL means must-swap: replace with the same stat and side on a different player whose mid is no more than 0.5c lower. If that player's safer rung is at its exposure cap, switch to yet another player rather than dropping to a tighter rung.
  - A fresh Questionable is a swap hint only.
- **Evidence.** 3 voids removed, 0 winners passed. Out of 864 unlisted player-games, 4 voided later (CLA-373), so early placement stays.

### FX-3 — Width ≥ 5c veto on pre-start legs (existing CLA-125 rule)

- 65 unique legs ran −7.2 pp (SE 5.4). It is the only fitted shift that improved walk-forward Brier, by 0.0054 on 53 legs.
- Keep it as a veto. Swap to a different player or market with width ≤ 4c.
- **Promotion.** Not promotable alone: z −1.34 is below 3. It already exists as a CLA-125 rule; this run is a fourth confirming look.

### FX-4 — Post-mortem source completeness

- Write `side_ask`, `bid`, `mid`, `start_utc` and `asof_utc` into every fill record. At present 1,482 of 11,224 December ticket-legs (13.2%) have no ask.
- Grade Dabble legs from the ESPN box with the `didNotPlay` and minutes fallback when the primary box is missing; 118 of 1,028 legs are `ungraded_nobox`.
- **Acceptance.** ≥ 99% of new ticket-legs carry an ask, and ≥ 98% of Dabble legs are graded within 24 h.

### Not fixes (telemetry only)

Phase unknown, sport not tracked, no tracker quote, look stale, change age and model age all stay telemetry. Each is within ±2.7 pp of the ask net of B452, and none passes walk-forward.

## 12. Shadow-output schema (`cla461.source_status_postmortem.v1`)

One row per ticket-leg, written after settlement:

```json
{
  "schema": "cla461.source_status_postmortem.v1",
  "ticket": "S2026…", "combo": "KXMVE…", "tag": "D26LATE_PROT_100X",
  "slate": "2026-12-26", "asof_utc": "…Z", "start_utc": "…Z", "min_to_start": -12,
  "ticker": "KXNBAPTSPROT-…", "side": "yes", "sport": "nba", "prot": true,
  "ask": 0.93, "bid": 0.91, "width": 0.02, "ask_missing": false,
  "phase": "pre|tipping|live|unknown",
  "avail": {"tier": "NOT_LISTED", "snap_age_min": 75, "q_fresh": null, "verified": true},
  "quote": {"tracked": true, "look_age_min": 12, "change_age_min": 40},
  "model_age_h": 2.5,
  "audit": {"receipt_id": "…", "verdict": "BLOCK", "binding_blocks": [], "warns": ["PRICE_WIDE"]},
  "outcome": "hit|miss|void", "void_kind": null,
  "flags": ["AFTER_START", "WIDE5", "SNAP_OLD", "AVAIL_OUT_DOUBTFUL", "ASK_MISSING"],
  "decisive_miss": false,
  "action": "none", "stake_usd": 0
}
```

One row per ticket:

```json
{"schema": "cla461.ticket_status_postmortem.v1", "ticket": "…", "n_legs": 34, "n_miss": 3,
 "n_void": 1, "void_ln_mult": 0.08, "won": false, "flagged_misses": 1,
 "rescued_if_flag_dropped": false, "rescue_is_abstention": false,
 "binding_block_ignored": false, "action": "none", "stake_usd": 0}
```

`decisive_miss` = the leg is the ticket's only miss. `rescue_is_abstention` = every leg of the ticket was flagged.

## 13. Prototype (untested; Python was refused in this runner)

```python
"""cla461_source_status_pm.py — post-mortem shadow writer. Research only; never places or blocks."""
import json, math, sys

AFTER_START_MIN = 0      # start - asof <= 0 min means after start
TIPPING_WINDOW = 15      # minutes after start
SNAP_MAX_MIN = 180
WIDE = 0.045             # 5c+ on the tick grid

def phase(min_to_start):
    if min_to_start is None: return "unknown"
    if min_to_start > AFTER_START_MIN: return "pre"
    return "tipping" if min_to_start > -TIPPING_WINDOW else "live"

def leg_flags(r):
    f = []
    ph = phase(r.get("min_to_start"))
    if ph in ("tipping", "live") and not r.get("live_price"): f.append("AFTER_START")
    w = r.get("width")
    if w is not None and w >= WIDE: f.append("WIDE5")
    av = r.get("avail") or {}
    if r.get("sport") == "nba" and r.get("player_key"):
        if av.get("snap_age_min") is None or av["snap_age_min"] > SNAP_MAX_MIN: f.append("SNAP_OLD")
        elif av.get("tier") in ("OUT", "DOUBTFUL"): f.append("AVAIL_OUT_DOUBTFUL")
    if r.get("ask") is None: f.append("ASK_MISSING")
    return ph, f

def ticket_row(legs):
    misses = [l for l in legs if l["outcome"] == "miss"]
    flagged = [l for l in legs if l["flags"]]
    vln = sum(math.log(1 / l["ask"]) for l in legs if l["outcome"] == "void" and l.get("ask"))
    return {"schema": "cla461.ticket_status_postmortem.v1", "ticket": legs[0]["ticket"],
            "n_legs": len(legs), "n_miss": len(misses),
            "n_void": sum(l["outcome"] == "void" for l in legs), "void_ln_mult": round(vln, 4),
            "won": len(misses) == 0, "flagged_misses": sum(bool(l["flags"]) for l in misses),
            "rescued_if_flag_dropped": bool(misses) and all(l["flags"] for l in misses),
            "rescue_is_abstention": len(flagged) == len(legs),
            "binding_block_ignored": any(set(l["flags"]) & {"AFTER_START", "AVAIL_OUT_DOUBTFUL"} for l in legs),
            "action": "none", "stake_usd": 0}

def main(path_in, path_out):
    rows = [json.loads(x) for x in open(path_in) if x.strip()]
    by_t = {}
    with open(path_out, "w") as out:
        for r in rows:
            ph, f = leg_flags(r)
            r.update({"schema": "cla461.source_status_postmortem.v1", "phase": ph, "flags": f,
                      "action": "none", "stake_usd": 0})
            by_t.setdefault(r["ticket"], []).append(r)
        for t, legs in by_t.items():
            n_miss = sum(l["outcome"] == "miss" for l in legs)
            for l in legs:
                l["decisive_miss"] = l["outcome"] == "miss" and n_miss == 1
                out.write(json.dumps(l) + "\n")
            out.write(json.dumps(ticket_row(legs)) + "\n")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
```

The jq equivalents that produced every number are in `CLA-461_scripts/README.md`.

## 14. Promotion criteria (for any rule from this report)

1. **Forward data.** Shadow only on slates from Dec 28 onward. The Dec 27 holdout stays sealed.
2. **Leg evidence.** Forward t ≥ 3.0 game-clustered on the vetoed legs against their mid, with ≥ 150 vetoed unique legs over ≥ 6 slates and the same sign in each third.
3. **Two-sided.**
   - Swapped legs must have rescued more tickets than they cost winners.
   - Swapped legs must have hit at or above their mid; the CLA-300 swap engine reached 84.6% against 0.830.
   - A rule that "rescues" only by abstaining from whole tickets is not promotable as a leg rule.
4. **Audit checks (FX-1).** BLOCK rate under 5% before binding, and every override logged.
5. **Sign-off.** Blaine sees and approves before anything touches live placers, Dabble slips or models.

## 15. Multiple-testing ledger (this run)

- 15 rule definitions (§5) × 5 splits (all, early, late, net of B452, net-late) on unique legs.
- 6 walk-forward Brier tests.
- 1 audit-check table.
- 1 miss-attribution table.

That is 15 tested hypotheses. None reaches the Bonferroni z of 2.94. The largest |z| was 2.22 (tipping, one slate). I picked the after-start fixed −3 pp haircut after seeing the data, so it does not count as evidence.

## 16. Limits

- 294 tickets with 5 winners: ticket-level P&L comparisons are anecdotes. The leg-level cells carry the evidence.
- The phase of 73 void legs was derived from the ticket as-of and event start. 13 of them have no start time and count as phase unknown.
- The ESPN snapshot join is NBA-only. NFL availability is in CLA-370 (`nfl_legs_labeled.jsonl`); NFL voids were untestable there and I did not re-run it.
- The v4 match covers 11,151 of 18,336 ticket-legs. The October–November tickets have no status and were left out of the replay.
- Dec 26 receipts join to only 52 graded unique legs.
- I did not check the Kalshi void payout rule text; there was no web access.

## 17. Reproduction

Run from `/workspace/master-betting`. Every program is single-line `jq` and is listed in `CLA-461_scripts/README.md` in the order P0–P8. It took about 25 tool calls and 13 minutes of analysis.
