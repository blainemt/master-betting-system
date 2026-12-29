# CLA-373 — Leg-Selection Rules: Source status this run

Claude Architect, Worker 7. Written 2026-12-27, 8:34–9:05 PM PT. Research and spec only: no bets, no RFQs, no database opened, no production file edited, nothing committed. Every dollar figure below is a historical or placed stake, not a recommendation. `python3` was refused in this runner, so every number comes from inline `jq` passes, whose programs are saved in `CLA-373_scripts/README.md`. The Python prototype in section 8 has **not** been run.

**Holdout respected.** No Dec 27 result was opened. For the Dec 27 slate I read only fill rows (`event == "combo_fill"`), pre-bet receipts and ESPN injury snapshots, all written before tip. I did not read any Dec 27 `settlement`, `leg_grades` or regrade row.

---

## 1. Verdict and rules in one page

"Source status this run" is a section heading in the Dec 24 discovery scout file. It records which web sources answered that day (Reddit served a placeholder, Hacker News returned no hits, arXiv timed out once and throttled once). It makes no betting claim. The queue turns every heading into a brief, and this is the sixth lens on that heading (earlier ones: CLA-182, CLA-185, CLA-209, CLA-272, CLA-275, CLA-300). At leg level the topic reads as: **was every input behind this leg present, current and trustworthy when the leg was picked?** That is the reading I turn into rules.

The evidence has said the same thing for six briefs, and this run's data agrees:

- **The bid/ask midpoint is the leg probability.** Data-freshness flags (model age, how long since the quote last changed, logger gaps, no tracker quote, sport not tracked) do not predict misses. They are telemetry, not vetoes.
- **Four status conditions do carry content, and each becomes a hard rule:**
  1. **Game started or about to start** (from scheduled start to 15 minutes after): veto.
  2. **Empty book** (bid under 30c and quote 8c or more wide): veto.
  3. **Player OUT or DOUBTFUL** on a recent snapshot: veto. **QUESTIONABLE with a fresh note, or day-to-day:** switch to a different player.
  4. **Any YES player prop that is not `*PROT`:** veto (standing order).
- **New this run:**
  - (a) Placement time before the game is not a selector. Placed legs hit within about 1 point of the ask in every pre-game band from 0–15 minutes to 6 hours or more before start.
  - (b) A player not listed six hours before tip almost never becomes a void: 4 of 864 player-games still not listed at tip − 60 voided, and 1 of 4 that were newly listed. So placing early, after an injury check, costs about 0.1 point of void risk per player. Early placement is safe.
  - (c) The pre-bet audit returned BLOCK on **all 32 of 32** Dec 27 receipts, including the 28 placed tickets ($80.88). The cause is one data-health check, `calibrated_model_p`, which fires on all 2,485 audited legs. So BLOCK currently carries no information.
  - (d) The audit marked `player_status` UNVERIFIED on 1,645 of 1,928 player legs. An ESPN snapshot 0–149 minutes old was on disk at every placement, and it showed **0 listed players** among the 1,427 placed NBA player ticket-legs.
  - (e) Three placed players (Stephon Castle, Kris Murray, Baba Miller: 5 unique legs on 14 ticket-legs and up to 7 tickets) were not listed at 12:21–12:35 PM and showed as QUESTIONABLE on the 1:45 PM snapshot. Cash-out is locked off, so nothing can be done. Under `*PROT` the risk is a void or a protected fair-price settlement, not a miss. I logged them as a forward check and did not look at their outcomes.
  - (f) The rules have no hit-rate evidence for a per-player exposure cap. But one player's status change reaches up to 23 of 28 tickets in a wave, and 50 of 148 placed players sat on half or more of the Dec 27 tickets. I propose a variance cap in shadow only.

**Nothing is promoted.** The four vetoes are data-validity guards already implied by standing orders or by earlier briefs. Section 9 gives the criteria for keeping or retiring each one.

---

## 2. Scope, data and method

### 2.1 Sources used

| Source | What it holds | Rows used | Dates |
|---|---|---:|---|
| `CLA-300_scripts/shadow_placed_ticket_legs_v4.jsonl` | Every placed ticket-leg with status (GREEN/AMBER/RED), flags, phase, minutes to tip, ask paid, result | 11,130 ticket-legs, 294 tickets; 5,123 unique legs with an ask | Dec 1–26 |
| `CLA-300_scripts/pgx.jsonl` | NBA player-games with ESPN tier at tip − 360, − 180 and − 60, and box-score "played" flag | 905 with a box match | Dec 3–25 |
| `CLA-300_scripts/combo_grades.jsonl` | Graded combos (ticket outcome) | 572 unique tickets, 14 winners | to Dec 26 |
| `data/real_kalshi_combos.jsonl`, `event == "combo_fill"`, `slate_date == "2026-12-27"` | Dec 27 placed tickets with per-leg bid, ask, width, start, player, placer `injury_status` | 28 tickets, 2,085 ticket-legs, 459 unique legs | Dec 27, fills only |
| `research/preflight/receipts/2026-12-27/*.json` | Pre-bet audit receipts | 32 receipts, 2,485 legs | Dec 27 |
| `data/raw/nba_v2/injuries/2026-12-27_T{0001,1116,1345,1445}.json` | ESPN injury snapshots | 462 label rows (4 snapshots) | Dec 27, before placements |

Earlier results I reuse without re-deriving them are cited to their brief (CLA-182, 185, 209, 272, 275, 300, 359, 363).

### 2.2 Definitions (frozen before outcomes were read)

| Feature | Definition |
|---|---|
| `min_to_start` | Scheduled start (`start_utc` on the leg, or tracker tip) minus placement time, in minutes. Negative means after start |
| `phase` | `pre` if `min_to_start` > 0; `tipping` if −15 ≤ `min_to_start` ≤ 0; `live` if below −15 (same as CLA-275) |
| `width` | ask − bid on the side bought |
| `empty_book` | bid missing or under 0.30, **and** width ≥ 0.08 (CLA-213/CLA-275) |
| `espn_tier` | Tier parsed from the latest ESPN snapshot at or before as-of. OUT / DOUBTFUL / QUESTIONABLE_FRESH (note under 24 h old) / QUESTIONABLE_OLD / PROBABLE / DTD_OTHER / NOT_LISTED. Used only if the snapshot is 180 minutes old or less (CLA-300 stage L1b/L2) |
| `p_ref` | Latest pre-game mid, (bid + ask) / 2 |
| Hit − ask | Leg hit (result equals side) minus ask paid. SE clustered by game (event token in the ticker) |

Unique-leg tables keep the first ticket-leg row for each (leg, slate) pair. Ticket-leg tables weight each leg by the number of tickets that carried it.

---

## 3. Evidence

### 3.1 Placed legs by status class (unique legs, Dec 1–26)

| Status class | Legs | Games | Hit | Ask | Hit − ask (pp) | SE |
|---|---:|---:|---:|---:|---:|---:|
| GREEN (tracked, pre-game, fresh) | 2,713 | 297 | 0.864 | 0.872 | −0.8 | 0.8 |
| AMBER: no tracker quote (tracked sport) | 1,070 | 132 | 0.871 | 0.879 | −0.8 | 1.2 |
| AMBER: sport not tracked (NFL, NCAAF, MLB) | 1,012 | 78 | 0.821 | 0.832 | −1.1 | 1.6 |
| AMBER: tipping window (0–15 min after start) | 52 | 4 | 0.846 | 0.911 | −6.5 | 1.7 |
| RED: after start, no live price | 269 | 45 | 0.862 | 0.891 | −2.8 | 1.8 |

Reading:
- "Unverified" legs (no tracker quote, or a sport the tracker never logged) hit the same distance under the ask as GREEN legs. A missing source is not a reason to drop a leg.
- Legs bought after start under-hit. Earlier briefs measured this on different de-duplications at −3.5 (CLA-272), −4.5 (CLA-275) and −6.2 (CLA-185). The size is unstable, but every estimate is negative. The rule does not depend on the size anyway: a pre-game ticket priced on a pre-game probability should not buy a game in progress.

**Per ticket-leg on ladder tickets** (each leg counted once per ticket that carried it):

| Ladder tag | Tickets | Legs per ticket | Tickets with a RED leg | GREEN hit / ask | RED hit / ask | Won | Staked |
|---|---:|---:|---:|---|---|---:|---:|
| 100 | 27 | 35.1 | 5 | 0.866 / 0.876 | 0.798 / 0.883 | 0 | $52.94 |
| 250 | 24 | 46.9 | 8 | 0.882 / 0.884 | 0.852 / 0.901 | 0 | $48.56 |
| 500 | 31 | 46.9 | 7 | 0.842 / 0.873 | 0.860 / 0.899 | 0 | $63.24 |
| 1000 | 25 | 54.7 | 7 | 0.868 / 0.885 | 0.837 / 0.897 | 0 | $56.97 |

RED legs on ladder tickets ran 4–9 points under their ask on three of the four rungs. None of the 107 ladder tickets won.

### 3.2 Placement timing before the game (unique placed legs)

| Minutes to start at placement | Legs | Games | Slates | Hit | Ask | Hit − ask | SE |
|---|---:|---:|---:|---:|---:|---:|---:|
| 360 or more | 480 | 65 | 7 | 0.833 | 0.847 | −1.3 | 1.9 |
| 180–360 | 1,195 | 139 | 13 | 0.860 | 0.869 | −0.8 | 1.2 |
| 60–180 | 1,251 | 181 | 12 | 0.865 | 0.878 | −1.3 | 1.1 |
| 15–60 | 695 | 88 | 11 | 0.886 | 0.893 | −0.6 | 1.3 |
| 0–15 before | 285 | 28 | 8 | 0.916 | 0.898 | +1.7 | 1.7 |
| 0–15 after (tipping) | 79 | 5 | 1 | 0.810 | 0.893 | −8.3 | 3.0 |
| More than 15 after | 405 | 63 | 9 | 0.862 | 0.872 | −1.0 | 1.7 |

There is no pre-game gradient: every band is within one SE or so of −1 point. Placing early is not penalised, which matches the standing preference for early pregame tickets. The tipping window is the worst cell, but it rests on one slate and five games. I keep the existing BLOCK at start time (the audit already blocks `start <= now`) and extend it to start + 15 minutes, because the start time on a leg can be off. The Dec 26 pool carried start + 3 h (CLA-303).

### 3.3 Availability: how often status changes after an early check (NBA, Dec 3–25)

ESPN tier at tip − 360 and at tip − 180, against tip − 60, with box-score voids (did not play):

| Tier at tip − 360 → tier at tip − 60 | Player-games | Voids |
|---|---:|---:|
| NOT_LISTED → NOT_LISTED | 864 | 4 |
| NOT_LISTED → QUESTIONABLE | 4 | 1 |
| QUESTIONABLE → NOT_LISTED | 13 | 0 |
| QUESTIONABLE → QUESTIONABLE | 12 | 0 |
| PROBABLE → NOT_LISTED | 3 | 1 |

The tip − 180 table is nearly the same (867/4, 3/1, 8/0, 14/0, 5/1).

- **An early "not listed" stays good.** Of players not listed six hours out, 5 of 868 voided (0.58%), against 0.70% for players not listed at tip − 60 (CLA-300: 10 of 1,432). A void that only a later snapshot could have caught happened once in 868.
- **An early QUESTIONABLE label is weak.** All 25 such player-games played. The strong void signal is a *fresh* QUESTIONABLE note close to tip (CLA-300: 9 of 20) and OUT/DOUBTFUL (15 of 16). So the swap rule should read the latest snapshot, and an early Q is a hint to re-check, not a veto.
- Trap: `placed_nba_avail.jsonl` (CLA-300) has no voids at all, because it inherits the void-free `placed.jsonl`. Use box-score `played` flags (`pgx.jsonl`) to count voids.

### 3.4 This run: the Dec 27 slate, pre-bet inputs only (results sealed)

| Check | Result |
|---|---|
| Tickets placed | 28 (target 50x: 4, 100x: 6, 250x: 6, 500x: 6, 1000x: 6), $80.88 staked |
| Legs per ticket | 100x: 45–77; 250x: 56–97; 500x: 68–116; 1000x: 73–129 |
| Unique legs / ticket-legs | 459 / 2,085 (NBA 1,845, NFL 197, NHL 43) |
| Legs placed after start | 0. Closest: 4 minutes before start (OKC–HOU, 12:40 PM PT) |
| Legs placed 0–30 min before start | 238 ticket-legs on 7 games, mostly the 2:42 PM wave 15–17 min before 3:00 PM starts. Allowed (section 3.2) |
| Empty-book legs (bid under 30c) | 0 |
| Width over 5c | 16 unique legs (27 ticket-legs), all exactly 6c wide. Vetoed by CLA-363's width rule |
| YES player props that are not `*PROT` | 0 |
| NCAAB legs | 0 |
| Placer `injury_status` | "Not listed" 1,420, "Active" 129, missing 536 (game legs) |
| ESPN tier at placement (NBA player ticket-legs) | 1,427 of 1,427 NOT_LISTED; snapshot age 0–149 min (all under 180) |
| Players listed later the same day | Castle (SAS; 3 unique legs on 7 tickets), Murray (MEM; 1 leg on 6 tickets), Miller (LAC; 1 leg on 1 ticket). Not listed at 12:21–12:35 PM; QUESTIONABLE on the 1:45 PM snapshot; starts 3.5–5.8 h after placement |
| Pre-bet audit verdict | BLOCK on 32 of 32 receipts, including all 28 placed tickets |
| Audit BLOCK reasons (leg level) | `calibrated_model_p` 2,485 of 2,485 legs (1,775 "raw model_p only", 710 "no probability recorded"); `unscreened_price_proxy` 710; duplicate-NO and contradiction checks on DN_ tickets that were not placed |
| Audit UNVERIFIED reasons | `sharp_consensus` on every leg ("no sharp-book payload"), although 38 placed legs carry `sharp_p` with `prob_source: sharp`; `player_status` 1,645 of 1,928 player legs; NHL goalies 38 of 46; officials, pace, weather and RFQ log on every ticket |
| Player concentration | 50 of 148 players on 14 or more of 28 tickets; the top two (Podziemski, Lendeborg) on 23 |
| Same market bought YES and NO across tickets | 0 (the receipt contradictions were on DN_ tickets that were not placed) |

**What this means for rules:**
1. The source status the placer wrote (`injury_status`, start, bid/ask, `sharp_p`) was good enough to apply every veto in section 4, and today's tickets pass the four hard vetoes. The only failure is the 6c width rule.
2. The audit does not read those placer fields. It reports UNVERIFIED for inputs the leg already carries, and BLOCK for a check that fails on every leg. A BLOCK that fires 100% of the time cannot stop a bad leg. CLA-209 showed BLOCKed tickets were placed anyway.

### 3.5 Results carried forward (not re-derived)

| Finding | Source |
|---|---|
| The mid is calibrated on allowed legs in every price band and fold; it beats the ask and production `cal_p` on Brier | CLA-275 (29,716 legs) |
| Freshness flags: 0 of 8 (CLA-272) and 11 of 12 (CLA-275) walk-forward cell shifts beat the raw mid | CLA-182, 272, 275 |
| Empty book: 127 legs asked 95.3c, `cal_p` 83.6%, hit 49.6% | CLA-275 |
| ESPN tier void table at tip − 60: OUT/DOUBTFUL 15 of 16, QUESTIONABLE fresh 9 of 20, QUESTIONABLE old 0 of 14, PROBABLE 0 of 6, not listed 10 of 1,432; walk-forward void Brier z −3.3 | CLA-300 |
| Swap engine: replacement found for 335 of 336 flagged legs at +0.6 pp mid; replacements voided 1.2% | CLA-300 |
| Quotes that fell 2c+ after first sight: the later quote was right (88.1% hit vs 91.6% first quote) | CLA-185 |
| Width over 5c and 98c+ are walk-forward vetoes | CLA-363 |
| `*PROT` YES under 96c under-hits (forward z −2.8) | CLA-359 (not a source rule; listed for the ticket lint) |
| A void on a Kalshi combo settles scalar (Oct 29: 16 hits + 1 void paid $4.41 of $4.91); `*PROT` exits settle at the protected pre-game fair price | CLA-300 |
| Dabble re-tiers a slip on fewer legs when a leg voids | CLA-112 |

---

## 4. Leg-selection rules

The rule IDs are prefixed SS (source status). "Hard" means the leg is never placed. "Swap" means the builder must replace the leg with a different player. "Telemetry" means the value is logged and never changes selection.

### 4.1 Inclusion thresholds (every leg, every ticket)

| ID | Rule | Threshold | Why |
|---|---|---|---|
| SS-I1 | Leg probability is the latest pre-game mid | `p_ref = (bid + ask) / 2` from a fetch at most 10 minutes before placement (`fetch_ok == true`) | Mid calibrated (CLA-275); later quote beats first quote (CLA-185) |
| SS-I2 | Re-quote at placement and re-rank on the new mid | If `p_ref` fell 2c or more since selection, re-rank the leg. If it fell below the ticket's floor (for example 0.85), drop it and refill from the pool | CLA-185 |
| SS-I3 | A two-sided book is required | bid ≥ 0.30 and width ≤ 0.05 | Empty book (CLA-275), width (CLA-363) |
| SS-I4 | A start time is required | `start_utc` present, from the Odds API commence time or the Kalshi event. If two sources disagree by more than 30 minutes, use the earlier one | Pool start + 3 h trap (CLA-303) |
| SS-I5 | Availability label is required for player legs | NBA: ESPN snapshot ≤ 180 min old at as-of (≤ 60 min for Dabble). NFL: `injuries_current` snapshot from the same day. NHL: skater label if present, else the placer `injury_status`. Missing → telemetry `AVAIL_UNVERIFIED`, **not** a veto | Unverified legs hit like GREEN (3.1) |

### 4.2 Vetoes (hard)

| ID | Condition | Action | Evidence | Status |
|---|---|---|---|---|
| SS-V1 | `min_to_start` ≤ 0, up to 15 minutes after start, on a pre-game ticket | BLOCK | RED −2.8 pp (SE 1.8, n 269); tipping −8.3 (SE 3.0, one slate); range −3.5 to −6.2 in earlier briefs | Guard. Must bind the placer: today BLOCK does not stop placement |
| SS-V2 | `empty_book` | BLOCK | 49.6% hit vs 95.3c ask (n 127) | Guard |
| SS-V3 | `espn_tier` ∈ {OUT, DOUBTFUL} on a snapshot ≤ 180 min old | BLOCK the player for the whole wave | 15 of 16 voided | Guard |
| SS-V4 | YES player prop that is not `*PROT`, or a Kalshi combo with `protected_picks != true` | BLOCK the ticket | Standing order | Standing order |
| SS-V5 | Sport not in {NBA, NFL, NHL, NCAAF, MLB}; NCAAB on a live ticket | BLOCK | Standing order | Standing order |
| SS-V6 | width > 0.05 | BLOCK (CLA-363 rule; same input) | CLA-363 walk-forward | Keep under CLA-363 |

### 4.3 Swap rules (never a tighter rung)

| ID | Condition | Action |
|---|---|---|
| SS-S1 | `espn_tier` QUESTIONABLE_FRESH, DTD_OTHER, or tracker label Day-To-Day/Questionable with no recent snapshot | Replace with a different player: same stat and side, GREEN, pre-game, not capped, mid no more than 0.5c below. Same series first, then any series. If none is found, drop the leg |
| SS-S2 | The safer rung of the replacement player is at its exposure cap | Move on to the next player. Never take a tighter rung on the same player (standing order) |
| SS-S3 | A floor replacement | Must be the `*PROT` twin of the market |
| SS-S4 | QUESTIONABLE_OLD or PROBABLE | Keep the leg and re-check the snapshot at placement (an early Q voided 0 of 25) |

### 4.4 Telemetry only (logged, never select or veto)

Model snapshot age, quote change age, last logger look, `NO_TRACKER_QUOTE`, `SPORT_NOT_TRACKED`, `sharp_consensus` UNVERIFIED, minutes to start while pre-game, the scout's web-source status, and the tracker `src` field. Each has been null against the mid in at least two walk-forward tests, or has no leg-level variation.

### 4.5 Exposure caps and independence

Source failures are **shared**, not independent. One stale snapshot, one wrong start time or one late scratch hits every leg and ticket that reads it. Three requirements follow.

| ID | Requirement | Threshold | Evidence status |
|---|---|---|---|
| SS-X1 | Apply status checks at **player** and **game** level across the whole wave, not per leg | One status per player per wave; one start time per game key | Logic. The Dec 27 Castle case touched 7 tickets at once |
| SS-X2 | Per-player wave share cap (variance control) | A player on at most 60% of a wave's tickets. When the cap binds, switch players (SS-S2) | **Shadow.** There is no hit-rate evidence; on Dec 27 the top players sat on 82% (23 of 28) |
| SS-X3 | Per-ticket void budget | Expected voids = Σ void_p over player legs. Report it; keep it ≤ 0.6 on 1000x tickets. Not a veto: a Kalshi void settles scalar | Shadow. At 0.72% per not-listed player, P(no void) is 0.805 for 30 player legs, 0.648 for 60, 0.522 for 90 |
| SS-X4 | No market bought on both sides across tickets in one wave | BLOCK the second ticket | Already in the audit (`no_cross_ticket_contradictions`); 0 on Dec 27 fills |
| SS-X5 | Snapshot independence | Each wave records which snapshot timestamp and fetch it used. Two waves on one slate that use different snapshots must re-run SS-V3 and SS-S1 for every shared player | Logic (3.3, 3.4) |

### 4.6 Dabble 16-leg slips (Blaine places them)

| ID | Rule |
|---|---|
| SS-D1 | Exactly 16 legs, always. A void re-tiers the slip to 15 legs, so availability is stricter than on Kalshi |
| SS-D2 | Finalise after the NHL goalie and injury reports (about 2:30 PM PT) with an NBA snapshot ≤ 60 minutes old. No OUT, DOUBTFUL, QUESTIONABLE (any age) or DTD_OTHER player; swap per SS-S1 |
| SS-D3 | No leg in a game starting within 15 minutes of finalisation (SS-V1); every leg two-sided per SS-I3 |
| SS-D4 | Report P(all 16 stand) = Π(1 − void_p) on the slip card |

P(all 16 stand) from the CLA-300 void table:

| Slip mix | P(all 16 stand) |
|---|---:|
| 16 not listed | 0.891 |
| 15 not listed + 1 PROBABLE | 0.881 |
| 15 not listed + 1 QUESTIONABLE (old note) | 0.885 |
| 15 not listed + 1 QUESTIONABLE (fresh note) | 0.685 |
| 15 not listed + 1 OUT | 0.501 |

A single fresh-Q player costs 21 points of "all 16 stand". A PROBABLE or old-Q player costs about 1.

---

## 5. Impact by leg type

| Leg type | What source status does | Rule that matters |
|---|---|---|
| Protected star floors (`*PROT` YES) | Late scratch → void. Start and exit → protected fair price. Neither is a miss, so availability rules protect payout tier and variance, not hit rate | SS-V3/S1; SS-I3 (several 6c-wide PROT floors on Dec 27) |
| Right-tail breakouts / NO ceilings | Thin high rungs are where a 95c ask sits on a 20c bid | SS-V2 empty book; SS-I3 |
| Tail-total / spread boosters | Game-level legs; start-time errors move every booster in the game at once | SS-I4, SS-V1 at game-key level (SS-X1) |
| Dabble 16-leg accuracy | Voids re-tier the slip | SS-D2 stricter availability; SS-D4 |
| Combo multiplier efficiency | Dropping a GREEN or unverified leg for "freshness" removes a calibrated leg and forces more legs per ticket (36 at 100x, 54 at 1000x at an 0.88 average) | SS-4.4: freshness is telemetry |
| Pre-bet / post-mortem audit | BLOCK at 100% hides real vetoes | Section 7: split audit outcomes into VETO and DATA_GAP |

---

## 6. Worked examples

### 6.1 A 1000x ticket with legs near the start (Dec 27 shape)

The ticket has 88 legs at an average ask of about 0.92. Three NBA legs sit in a 12:40 PM game and are placed at 12:36 PM (4 minutes before start, like the OKC–HOU legs).
- They are pre-game (`min_to_start` 4 > 0), so SS-V1 lets them through, and section 3.2 shows no penalty for 0–15 minutes before.
- If the same three legs went in at 12:45 PM (5 minutes after start), SS-V1 would block them. At the tipping-cell shortfall (0.810 vs 0.893, a factor of 0.907 per leg), three such legs scale the ticket's win chance by 0.907³ = 0.746: a quarter of the ticket's value lost before any modelling.
- The builder refills from the pool with legs in later games.

### 6.2 A 250x ticket with a 6c-wide `*PROT` floor

`KXNBAREBPROT-26DEC27PHILAC-PHIABONA30-2` YES: bid 0.90, ask 0.96, width 6c. It sat on three Dec 27 tickets.
- SS-I3/SS-V6 block it.
- The builder looks for another PHI or LAC rebound `*PROT` floor at a mid of at least 0.925 (the 0.93 mid minus 0.5c) with width ≤ 5c.
- If Bona's safer rung (2+) is capped, the builder must not move to a tighter rung on Bona. It switches players (SS-S2).

### 6.3 A 100x ticket and a player listed after placement

Stephon Castle `*PROT` points 10+ YES was placed at 12:25 PM. Castle was not listed on the 11:16 AM snapshot (69 minutes old, valid) and became QUESTIONABLE at 1:45 PM.
- At placement, every rule passed.
- Afterwards, with cash-out off, the outcomes under `*PROT` are a play (normal grading), a scratch (void, scalar settlement) or a start-and-exit (protected fair price).
- Section 3.3 puts the chance that an early not-listed player becomes listed and then voids at about 1 in 868. The rule does not chase it. It records the case in the post-mortem (`post_status_change`), and later waves on the slate re-run SS-S1 for Castle (SS-X5).

### 6.4 A 500x ticket and the audit BLOCK

All six Dec 27 500x tickets carried audit BLOCK because no leg had a calibrated probability on file.
- Under section 7, `calibrated_model_p` becomes DATA_GAP: the mid is the leg probability (SS-I1), so a missing `cal_p` is not a defect.
- Those tickets would then show VETO 0 and DATA_GAP n. A real VETO (a started game, an empty book, an OUT player) would stand out and would stop the placer.

### 6.5 A Dabble slip on an NBA plus NHL night

The board at 2:40 PM has 16 legs. One is a QUESTIONABLE player with a note from 1:30 PM (fresh).
- P(all 16 stand) is 0.685.
- SS-D2 swaps him for a same-stat, same-side, not-listed player at a mid no more than 0.5c lower, and P(all 16 stand) rises to 0.891.
- The slip stays at exactly 16 legs. Blaine places it.

---

## 7. Pre-bet audit and post-mortem: proposed outcome split (spec)

The audit (`research/preflight/prebet_audit.py`, not edited) should report two separate lists.

- **VETO** (binds the placer): SS-V1 through SS-V6, SS-X4.
- **DATA_GAP** (never binds): `calibrated_model_p`, `unscreened_price_proxy` when the mid is present and the book is two-sided, `sharp_consensus`, `player_status` when no snapshot exists, NHL goalies (until a goalie rule is promoted), officials, pace, weather, RFQ log.
- Before marking `player_status` UNVERIFIED, read the leg's own `injury_status` and the latest ESPN snapshot. Before marking `sharp_consensus` UNVERIFIED, read the leg's own `sharp_p` and `sharp_age_min`.

Post-mortem fields for each settled ticket: number of VETO legs placed (should be 0), number of DATA_GAP legs, voids by `espn_tier` at placement, `post_status_change` players (tier at placement against tier at tip − 60), and the hit − mid of each status class.

---

## 8. Prototype (Python, NOT executed; the jq programs in the README did run)

```python
# cla373_source_rules.py -- shadow only; never places orders
from datetime import datetime, timezone

VOID_P = {"OUT": .4416, "DOUBTFUL": .4416, "QUESTIONABLE_FRESH": .2364,
          "QUESTIONABLE_OLD": .0134, "PROBABLE": .0176, "DTD_OTHER": .276,
          "NOT_LISTED": .0072, None: .0099}
CORE = {"nba", "nfl", "nhl", "ncaaf", "mlb"}            # ncaab: research only

def ts(s):  # accepts ...Z, +00:00, missing seconds
    s = s.replace("Z", "+00:00")
    if len(s) == 22: s = s[:16] + ":00" + s[16:]
    return datetime.fromisoformat(s)

def leg_status(leg, asof, snap, dabble=False):
    """leg: placer leg dict; snap: {"ts": datetime, "tiers": {(team,key): tier}} or None"""
    veto, swap, tel = [], [], []
    bid, ask = leg.get("side_bid"), leg.get("side_ask")
    width = None if bid is None or ask is None else round(ask - bid, 4)
    mts = (ts(leg["start_utc"]) - asof).total_seconds() / 60
    if leg["sport"].lower() not in CORE: veto.append("SS_V5_SPORT")
    if -15 <= mts <= 0 or (mts < -15 and not leg.get("live_ticket")): veto.append("SS_V1_STARTED")
    if (bid is None or bid < .30) and (width is None or width >= .08): veto.append("SS_V2_EMPTY_BOOK")
    elif width is not None and width > .05: veto.append("SS_V6_WIDE")
    if leg["side"] == "yes" and leg.get("player") and "PROT-" not in leg["ticker"]:
        veto.append("SS_V4_NOT_PROT")
    tier = None
    if leg.get("player") and snap and (asof - snap["ts"]).total_seconds() <= (3600 if dabble else 10800):
        tier = snap["tiers"].get((leg["team"], leg["player_key"]), "NOT_LISTED")
    elif leg.get("player"):
        tel.append("AVAIL_UNVERIFIED")
    if tier in ("OUT", "DOUBTFUL"): veto.append("SS_V3_OUT")
    elif tier in ("QUESTIONABLE_FRESH", "DTD_OTHER") or (dabble and tier == "QUESTIONABLE_OLD"):
        swap.append("SS_S1_SWAP_PLAYER")
    p_ref = None if bid is None or ask is None else (bid + ask) / 2
    return {"schema": "cla373.leg_rules.v1", "ticker": leg["ticker"], "side": leg["side"],
            "min_to_start": round(mts), "width": width, "p_ref": p_ref, "espn_tier": tier,
            "void_p": VOID_P.get(tier, .0099) if leg.get("player") else 0.0,
            "veto": veto, "swap": swap, "telemetry": tel,
            "decision": "VETO" if veto else "SWAP" if swap else "ALLOW",
            "action": "none", "stake_usd": 0}

def ticket_rollup(rows, venue, n_tickets_in_wave=None, player_tickets=None):
    exp_void = sum(r["void_p"] for r in rows)
    p_all_stand = 1.0
    for r in rows: p_all_stand *= (1 - r["void_p"])
    flags = []
    if venue == "dabble" and len(rows) != 16: flags.append("DABBLE_NOT_16")
    if any(r["decision"] == "VETO" for r in rows): flags.append("HAS_VETO_LEG")
    if player_tickets and n_tickets_in_wave:
        hot = [p for p, n in player_tickets.items() if n > .6 * n_tickets_in_wave]
        if hot: flags.append("SS_X2_PLAYER_SHARE_SHADOW")
    return {"schema": "cla373.ticket_rules.v1", "n_legs": len(rows),
            "n_veto": sum(r["decision"] == "VETO" for r in rows),
            "n_swap": sum(r["decision"] == "SWAP" for r in rows),
            "exp_voids": round(exp_void, 3), "p_all_stand": round(p_all_stand, 3),
            "flags": flags, "verdict": "VETO" if "HAS_VETO_LEG" in flags or "DABBLE_NOT_16" in flags else "OK",
            "action": "none", "stake_usd": 0}
```

The swap step is CLA-300 stage F (`CLA-300_scripts/stage_f_swap.jq`), unchanged.

### 8.1 Shadow-output schema

**`cla373.leg_rules.v1`** (one row per candidate or ticket-leg): `asof_utc, wave, ticket_tag|null, venue, sport, ticker, side, prot, player, team, player_key, start_utc, start_source, min_to_start, bid, ask, width, p_ref, fetch_ok, quote_fetch_age_min, espn_snap_utc, espn_snap_age_min, espn_tier, placer_injury_status, void_p, veto[], swap[], telemetry[], decision (ALLOW|SWAP|VETO), swap_to_ticker|null, action:"none", stake_usd:0`.

**`cla373.ticket_rules.v1`**: `asof_utc, wave, ticket_tag, venue, target_multiple, n_legs, n_veto, n_swap, n_data_gap, exp_voids, p_all_stand, max_player_wave_share, snap_utc_by_sport{}, flags[], verdict, action:"none", stake_usd:0`.

**`cla373.postmortem.v1`** (after settlement, never for sealed slates in research): `ticket_tag, n_veto_placed, voids_by_tier{}, post_status_change[] (player, tier_at_place, tier_t60), hit_minus_mid_by_class{}`.

---

## 9. Promotion and retirement criteria

These rules are data-validity guards, so promotion means "binds the placer", decided by Blaine.

| Rule | Keep / promote if | Retire if |
|---|---|---|
| SS-V1 started game | Already a standing guard. Next 150 unique after-start legs: hit − ask ≤ −2 pp, game-clustered | Hit − ask within ±1 pp on 300 new legs from 10+ slates |
| SS-V2 empty book | Next 40 empty-book legs at 80c+ asks, 10+ slates: hit 15+ pp under the ask (z ≤ −3) (CLA-275 criterion) | Within 5 pp of the ask |
| SS-V3 / SS-S1 availability | Walk-forward void Brier gain z ≤ −3 on a new 20-slate block; listed players who play still hit at or above the mid | Void gain z > −1 |
| SS-X2 player share cap | Only after ticket-level evidence: wave variance reduction with no loss of P(win) in a 30-wave replay, forward t ≥ 3.0 | Default: stays shadow |
| Audit VETO/DATA_GAP split | Replay of Dec 1–26 receipts: VETO fires on ≤ 10% of tickets, and every started-game or empty-book leg is caught | — |
| Telemetry items | Any one could return as a selector only with forward t ≥ 3.0 against the mid, logged in the multiple-testing ledger | — |

**Forward check registered (sealed):** the five Dec 27 legs on Castle, Murray and Miller, and the 238 ticket-legs placed 0–30 minutes before start. Once the holdout is opened: count voids and protected exits among the five legs (prior: about 0.24 expected voids per fresh-Q player-game), and hit − ask for the near-start legs (prior: within ±2 pp).

Every version tested in this brief counts in the multiple-testing ledger: seven timing bands, five status classes and two availability transition tables. None is a promotion candidate.

---

## 10. Limitations

- NBA dominates every availability number. NFL snapshots (`data/raw/nfl_v4/injuries_current_*.json`) and NHL skater labels are untested. MLB had no placed legs in this window.
- The tipping-window cell rests on one slate. The after-start shortfall changes size with each de-duplication (−1.0 to −6.2). The veto rests on design, not on the estimate.
- Ticket-level outcomes have 14 winners in 572 graded tickets and 0 in 107 ladder tickets, so no rule here can be judged on ticket wins.
- `pgx.jsonl` snapshots at tip − 360 are often stale (the snapshot can be 15 h old), so "not listed at 6 h" partly means "not listed on the previous evening".
- The Dec 27 start times come from the placer's legs. Three games show `23:00Z` without seconds (a second start source). They were not checked against a scoreboard, because the Dec 27 scoreboard files would also hold results.
- The Python in section 8 was not executed.

## 11. Files

`research/claude_architect/reports/CLA-373_scripts/`:
- `espn_labels_dec27.jsonl`: 462 tiered label rows from four Dec 27 snapshots.
- `d27_legs.jsonl`: 2,085 Dec 27 placed ticket-legs, pre-bet fields only.
- `d27_legs_status.jsonl`: the same rows plus `min_to_start`, `snap_age_min` and `espn_tier` at placement.
- `README.md`: every jq program used, with flags and check values.
