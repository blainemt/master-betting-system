# CLA-370 — Leg-Selection Rules: Source status

Claude Architect, Worker 4. Written 2026-12-27, 8:16–8:50 PM PT. Research and spec only. No bet, RFQ, database, production file or daemon was touched. History used: slates through 2026-12-26. No result for a game on or after 2026-12-27 was opened.

## 1. Verdict

"Source status" is a section heading in `research/discovery/2026-12-26_discovery.md` (lines 35–38). It records that the Reddit RSS feeds returned placeholders, web search was refused that run, and the arXiv listing was reachable. None of that is about legs. The auto-replenisher turns every heading into a brief, so this is the sixth lens on the heading. Four earlier briefs (CLA-182, CLA-209, CLA-272, CLA-300) read it at leg level as the status of the inputs behind each leg: availability labels, quote and model age, game phase and which sports a feed covers. This report turns their findings, plus three new checks, into rules a builder can apply.

**The rules, in order of evidence:**

1. **SS-1 Availability veto (NBA, measured).** A player ESPN lists as Out or Doubtful in a snapshot no older than 180 minutes is a must-swap. At a mid of 0.85 or more, all 63 such legs voided (Dec 3–26). A player listed Questionable with a note under 24 hours old is a should-swap. 34 of 90 such legs voided (38%), and the 53 that settled hit 92.5% against a mean mid of 0.900. Everyone else passes. Passing legs voided 40 times in 6,374 (0.63%) and hit at their mid in each of the three date blocks: 88.6% against 87.4% in the 0.85–0.90 band, 92.5% against 92.2% at 0.90–0.95 and 95.8% against 96.1% at 0.95 and up.
2. **SS-2 Snapshot freshness (NBA, measured).** The label counts only if the snapshot is at most 180 minutes old when the ticket is built. Otherwise re-fetch, or mark the leg `UNVERIFIED`. With an older snapshot the "clear" group voids 1.8% instead of 0.7%.
3. **SS-3 Staleness flags are telemetry, not vetoes (measured null, four times).** Model age, time since the quote last changed, and quote width never beat the raw mid. That held in 13 of 13 flag-by-sport cells, 0 of 8 walk-forward cell shifts and the Dec 26 forward day. Do not drop or demote a leg for any of them.
4. **SS-4 Phase gate (process rule; small measured cost).** A pre-game ticket holds no leg past its scheduled start. When the pre-bet audit returns `BLOCK`, the ticket is not placed. Unique legs bought after the start hit 1.9 points under their ask (SE 1.7, 432 legs, 63 games), against 0.8 under (SE 0.7) for pre-game legs. That is not significant on its own. The rule exists because the audit's verdict has to mean something: four Dec 26 tickets were placed after receipts that said `BLOCK`.
5. **SS-5 Coverage tiers (new NFL check).** Only NBA has a tested availability label. The ESPN NFL feed on disk keeps only the **25 newest entries per team** (every team, every one of 25 snapshots). An older Out or IR entry drops out of the list without ever being cleared: 9 of 72 Out or IR players from Dec 23 had vanished by Dec 26. So "not listed" in NFL means "no recent update", not "cleared". The NFL label could not be tested on voids. Placed NFL legs inside the snapshot window had 0 voids, and none was on an Out or Doubtful player. NHL, NCAAF and MLB have no availability label on disk.
6. **SS-6 Single-player exposure cap (design rule).** On Dec 26 one player sat on 27 of 35 tickets, about $149 of $188.78 staked (79%). A late scratch would have hit four-fifths of the day's stake at once. Cap any one player's share of a wave's stake by label status (section 5.6).
7. **SS-7 Dabble.** A Dabble slip is always exactly 16 legs, with no must-swap or should-swap player and every swap made like for like. With 16 unlisted players the chance that nobody is absent is 89%. One fresh-Questionable player drops it to about 49%.
8. **SS-8 `*PROT` and void kinds.** `*PROT` stays on every YES player prop. It is the only cover for a player who starts and then leaves, which no pre-game label can see. 7 NBA and 4 NFL `*PROT` legs settled at "protected pre-tipoff fair price" through Dec 26, none of them on a listed player. Post-mortems keep the two kinds of void apart.

**What is new in this brief:**
- The NFL feed truncation and what it means for the label.
- An NFL label table on 1,153 placed legs. The "Active" (recently cleared) group ran 5.2 points under its ask (SE 3.4). That is a shadow lead only.
- The rule-group calibration table by price band and date block.
- The concentration audit.
- After-tip legs measured at the unique-leg level with game clusters.

**Promotion.** Nothing here is promoted. SS-1 and SS-2 are the candidates. They change no price and no probability; they only swap players who are likely to void. They still need Blaine's yes and a forward record (section 9).

## 2. The literal heading

The section reads, in full:
- The Reddit RSS feeds (r/Kalshi, r/algotrading) returned HTML placeholders; nothing was used; prefetch stays at 403/skip.
- Web search was refused that run.
- The arXiv listing for "prediction market calibration" (210 results) was reachable.

Rule SS-0 for discovery inputs: a claim from a source whose status line says "placeholder" or "refused" is not evidence for a leg rule. Only claims later tested against settled legs count. No leg in any pool traces to those feeds, so this rule changes nothing today.

## 3. Data, tooling and what ran

- **Python was refused** (`python3 -c` returned "requires approval"). Every number comes from inline jq programs, saved verbatim as P1–P8 in `CLA-370_scripts/README.md`. The Python in section 8 was never executed.
- **Reused unchanged:**
  - `CLA-300_scripts/shadow_hist_t60_v4_nba.jsonl`: 15,686 NBA tracker legs at tip − 60 min, Dec 3–26, with the frozen v4 cells (`void_cell`, `swap_priority`), `p_ref` (tracker mid), leg `result` (1 = the leg hit) and `void`.
  - `CLA-300_scripts/shadow_placed_ticket_legs_v4.jsonl`: 11,130 placed ticket-legs, Dec 1–26. It contains no void legs, so voids come from the next file.
  - `CLA-300_scripts/combo_grades.jsonl`: 737 graded combo rows with per-leg hit, miss or void.
- **New extracts** in `CLA-370_scripts/`:
  - `nfl_labels.jsonl`: 20,000 entries from the 25 ESPN NFL snapshots, Nov 25 to Dec 28.
  - `nfl_ticket_legs.jsonl`: 2,712 NFL ticket-legs.
  - `nfl_legs_labeled.jsonl`: 1,153 unique NFL prop legs with the label in force at 12:00 UTC (4 AM PT) on the game date.
- **Leakage.** Every label is the snapshot in force at or before the decision time. NBA labels are taken at tip − 60 min, NFL labels at 4 AM PT on game day. The rule thresholds (Out or Doubtful; Questionable under 24 h; 180 min) were fixed in CLA-300, and their walk-forward void Brier is reported there. The calibration table in section 4.1 applies those frozen rules to all of history. It is a description of the rules, not a new fit.

## 4. Results

### 4.1 NBA: what each rule group does to 85%+ legs

Legs at mid ≥ 0.85, phase pre-game, tip − 60 min, Dec 3–26 (P6). Hit rate, mean mid and Brier are on settled legs. Brier uses the mid as the forecast.

| Rule group | Band | Legs | Voided | Settled | Hit | Mean mid | Brier |
|---|---|---:|---:|---:|---:|---:|---:|
| MUST_SWAP (Out or Doubtful) | 0.85–0.90 | 35 | 35 | 0 | — | — | — |
| | 0.90–0.95 | 21 | 21 | 0 | — | — | — |
| | 0.95+ | 7 | 7 | 0 | — | — | — |
| SHOULD_SWAP (Questionable, fresh note; tracker-only listed cells) | 0.85–0.90 | 43 | 16 | 25 | 0.880 | 0.872 | 0.1041 |
| | 0.90–0.95 | 38 | 12 | 25 | 1.000 | 0.920 | 0.0066 |
| | 0.95+ | 9 | 6 | 3 | 0.667 | 0.957 | 0.3052 |
| PASS | 0.85–0.90 | 2,945 | 19 | 2,926 | 0.8855 | 0.8742 | 0.1014 |
| | 0.90–0.95 | 2,565 | 14 | 2,551 | 0.9247 | 0.9217 | 0.0695 |
| | 0.95+ | 864 | 7 | 857 | 0.958 | 0.9613 | 0.0403 |

PASS legs by date block:

| Slates | Mid band | Legs | Voided | Hit | Mean mid | Brier |
|---|---|---:|---:|---:|---:|---:|
| Dec 3–10 | 0.85–0.90 | 942 | 5 | 0.894 | 0.875 | 0.0952 |
| | 0.90+ | 1,003 | 7 | 0.933 | 0.931 | 0.0627 |
| Dec 11–18 | 0.85–0.90 | 1,050 | 14 | 0.884 | 0.874 | 0.1026 |
| | 0.90+ | 1,213 | 14 | 0.936 | 0.932 | 0.0597 |
| Dec 19–26 | 0.85–0.90 | 953 | 0 | 0.878 | 0.874 | 0.1063 |
| | 0.90+ | 1,213 | 0 | 0.931 | 0.932 | 0.0641 |

Reading:
- **The veto removes voids, not misses.** Must-swap legs never settle, so their hit rate is undefined. Should-swap legs that settle hit 49 of 53 against a mean mid of 0.900, so the label carries no miss signal. That matches CLA-300 §5.6, where listed players who play hit at or above their mid.
- **PASS legs are calibrated to the mid** in every band and every block, to within 2 points. So the rule needs no probability adjustment for passing legs. Rank them by mid, as the standing CLA-184 and CLA-274 results already say.
- **The void rate on passing legs falls over time** (12, 28, then 0 voids per block). That does not mean the rule improved. The late-December snapshot timing was steady, and a short block can easily have no voids.
- Walk-forward void Brier for the tier table, from CLA-300 at the player-game level: 0.01719 against a base rate of 0.02220, z −3.3, on 1,234 test player-games. On the one forward day (Dec 26) both labels beat the base rate. The day had a single void: Anthony Davis, Questionable at tip − 60 and ruled out seven minutes later.

### 4.2 NBA: snapshot age decides whether the label works (from CLA-300 §5.5)

| Decision time | Snapshot age | Listed: voided / player-games | Clear: voided / player-games |
|---|---|---:|---:|
| tip − 180 | ≤ 180 min | 9 / 22 (41%) | 4 / 597 (0.7%) |
| tip − 180 | > 180 min | 6 / 35 (17%) | 15 / 835 (1.8%) |
| tip − 360 | ≤ 180 min | 5 / 14 (36%) | 4 / 238 (1.7%) |
| tip − 360 | > 180 min | 9 / 46 (20%) | 16 / 1,191 (1.3%) |

The snapshots on disk cluster about 75 minutes before each tip window. An early build therefore needs its own fetch (SS-2).

### 4.3 NFL: the feed and the placed legs (new)

**Feed structure (P5).** Every one of the 25 snapshots holds exactly 800 entries, 25 for each of the 32 teams, sorted newest first. In the Dec 26 18:37 UTC snapshot, the oldest entry kept per team ranges from Dec 8 to Dec 23 (median Dec 18). That snapshot shows 580 Active, 104 Out, 61 Injured Reserve, 53 Questionable and 2 Doubtful.

Of 72 Out or IR players in the Dec 23 snapshot, 9 were gone by Dec 26, and not because they had been marked Active. "Active" here is a status ESPN gives a player who was on the report and has been cleared.

Snapshot timing is sparse: Nov 25–30, Dec 10, Dec 16–17, then Dec 23–28. Most December slates have a snapshot several days old or none at all.

**Placed NFL prop legs by label (P3, P4).** Unique legs (ticker and side) that settled, with a known ask and a snapshot in force:

| Label at 4 AM PT game day | Legs | Player-games | YES legs | Hit | Mean ask | Hit − ask (pp) | SE, player-game clusters | Brier (ask) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Active (listed, then cleared) | 222 | 106 | 60 | 0.757 | 0.809 | −5.2 | 3.4 | 0.1637 |
| Not listed | 173 | 97 | 49 | 0.821 | 0.816 | +0.5 | 2.9 | 0.1385 |
| Questionable | 20 | 4 | 2 | 0.800 | 0.855 | −5.4 | 8.2 | 0.1490 |
| Out or Doubtful | 0 | 0 | — | — | — | — | — | — |

- **Voids.** Of all 1,153 unique NFL prop legs, 8 voided. Four are one player's `*PROT` protected exit on Dec 20 (not listed at the time). Four are anytime-TD legs from Oct 18 and Nov 15, before the first snapshot on disk. So the label's power to predict voids is untestable in NFL. The NBA rule is carried over by analogy only.
- **"Active" lead.** Recently cleared NFL players ran 5.7 points below unlisted ones (difference SE about 4.5, z about −1.3). It is not significant and was found after looking, so it is logged as a shadow lead (ledger row L3). The NBA analogue (Probable, or Questionable with an old note) shows nothing (CLA-300 §5.6).
- **The builder already avoids Out players.** No placed NFL leg inside the snapshot window was on an Out or Doubtful player. The rule costs nothing as a guard.

### 4.4 Phase: legs bought after the scheduled start (P8, plus CLA-272)

Placed ticket-legs Dec 1–26, collapsed to unique legs, clustered by game:

| Phase at placement | Unique legs | Games | Hit | Mean ask | Hit − ask (pp) | SE (pp) |
|---|---:|---:|---:|---:|---:|---:|
| After start ("live") | 432 | 63 | 0.856 | 0.875 | −1.9 | 1.7 |
| Pre-game | 3,906 | 308 | 0.867 | 0.876 | −0.8 | 0.7 |

- At the ticket-leg level for Dec 18–26, after-start legs hit 85.0% against an 89.8% ask (507 ticket-legs). Pre-game legs hit 87.2% against 88.9% (3,945).
- Many after-start legs sit on tickets labelled `D16_LIVE_*`, so they were meant to be live. Others are on `D18_80P_*` pre-game ladders.
- CLA-272 counted 466 unique legs placed 15 minutes or more after tip with no live tag: 3.5 points under the ask (SE 2.0), across 45 tickets and $140.92, none of which won.
- The evidence is consistent and weak. SS-4 rests mainly on audit integrity.

### 4.5 Coverage of placed ticket-legs by availability source

| Sport | Ticket-legs | Player legs | ESPN label | Tracker label only | No label | Phase known (pre / live / tipping) |
|---|---:|---:|---:|---:|---:|---:|
| NBA | 7,053 | 6,565 | 5,817 | 198 | 550 | 6,484 |
| NHL | 2,022 | 1,773 | 0 | 0 | 1,773 | 1,819 |
| NFL | 795 | 716 | 0 | 0 | 716 | 0 |
| NCAAB | 1,253 | 0 | — | — | — | 1,159 |
| NCAAF | 7 | 0 | — | — | — | 0 |

- NFL and NCAAF legs have no phase on disk at all, because the tracker never logged them. Their phase must come from the schedule at build time.
- NHL player legs carry no label. Placed NHL standard props had 0 voids in 77 unique legs (CLA-300 §5.8), so the gap costs little in voids. It does matter for goalie-dependent legs; see SS-5.

### 4.6 Concentration on one player (P7)

| Slate | Tickets | Stake | Most tickets sharing one player |
|---|---:|---:|---:|
| Dec 17 | 22 | $67.63 | 8 |
| Dec 21 | 36 | $64.70 | 20 |
| Dec 23 | 30 | $40.47 | 17 |
| Dec 25 | 32 | $90.17 | 19 |
| Dec 26 | 35 | $188.78 | 27 (one player, about $149) |

- Across 2,113 player-slates on placed tickets: 168 players sat on 10 or more tickets in a slate, and 420 on 5 to 9.
- CLA-300 found one Dec 25 player on five tickets. ESPN had him Out at tip − 60 while the tracker said "Not listed"; all five tickets lost.
- Six player-slates carried a should-swap label at some placement. The largest is Lauri Markkanen on Dec 26: five tickets, $35.85. One of his nine ticket-legs was placed while his note was fresh Questionable, and the other eight after ESPN dropped him from the list. He played, and all nine legs hit.

## 5. The rules

All rules apply per candidate leg at build time `T_build` and are re-checked at placement time `T_place`. Times are UTC in code and PT in prose.

### 5.1 Feature definitions

| Feature | Definition |
|---|---|
| `snap_ts` | Fetch time of the newest availability snapshot for the sport with `snap_ts ≤ T_build` |
| `snap_age_min` | `(T_build − snap_ts) / 60` |
| `tier` | NBA: parsed from the ESPN status and note text (CLA-300 stage L1b): OUT, DOUBTFUL, QUESTIONABLE, PROBABLE, DTD_OTHER, or NOT_LISTED. NFL: the ESPN `status` field (Active, Questionable, Doubtful, Out, Injured Reserve), carried forward per player as the newest status in **any** snapshot ≤ `T_build` (truncation fix); NOT_LISTED only if the player never appears |
| `note_age_h` | NBA only: `(T_build − note_time) / 3600`, from the note's own timestamp |
| `cell` | MUST if tier ∈ {OUT, DOUBTFUL} or NFL status ∈ {Out, Doubtful, Injured Reserve}; SHOULD if (tier = QUESTIONABLE and `note_age_h` < 24) or tier = DTD_OTHER or NFL status = Questionable or (label source = tracker only and tracker label ∈ {Day-To-Day, Questionable, other listed}); PASS otherwise |
| `label_ok` | `snap_age_min ≤ 180` (NBA). NFL: `snap_age_min ≤ 2,160` (36 h), because snapshots are sparse; NHL / NCAAF / MLB: always false (no source) |
| `phase` | `pre` if `T_place` is earlier than the scheduled start minus 2 min; `tipping` within ±2 min; `live` after. Start time comes from the schedule feed, not the tracker |
| `player_key` | sport + team code + first initial + surname, letters only. JR/SR/II/III/IV and trailing position tokens (PG/SG/SF/PF) are stripped. Kalshi JAC → ESPN JAX, WAS → WSH |
| `wave_stake_share(p)` | Σ stake of tickets in the wave holding any leg on player `p`, divided by the wave's total stake |

### 5.2 Rule table

| ID | Applies to | Rule | Action | Evidence |
|---|---|---|---|---|
| SS-1a | NBA, NFL player legs | `cell = MUST` and `label_ok` | **Veto; swap player** (same stat, same side, unflagged player, mid no more than 0.5c lower; CLA-300 stage F) | 63/63 NBA 85%+ legs voided |
| SS-1b | NBA, NFL player legs | `cell = SHOULD` and `label_ok` | **Swap if a replacement exists**; else keep on at most **one ticket per wave** and never on Dabble | 34/90 voided; settled legs hit at mid |
| SS-1c | all player legs | `cell = PASS` | Keep. Probability = mid (no adjustment) | Table 4.1: calibrated in every block |
| SS-2 | NBA | `snap_age_min > 180` | Re-fetch the snapshot before the build; if not possible, mark `UNVERIFIED`. Unverified legs count against SS-6 at the stricter cap | Clear-group void rate 0.7% → 1.8% |
| SS-3 | all | model age ≥ 6 h, quote unchanged ≥ 90 min, width ≥ 5c, first listing | **No action**: write to telemetry only | 13/13, 0/8, forward day null |
| SS-4 | pre-game tickets | any leg with `phase ∈ {tipping, live}` at `T_place`, or audit verdict `BLOCK` | **Do not place the ticket**; rebuild without the leg | −1.9 pp (SE 1.7); integrity |
| SS-5a | NFL | label from carried-forward status (truncation fix) | As SS-1, with `label_ok` at 36 h | Truncation measured; voids untestable |
| SS-5b | NHL | no label source | Allowed. For Dabble and any goalie-dependent leg, finalise after the 2:30 PM PT goalie and injury reports (standing order) | 0 voids in 77 placed standard props |
| SS-5c | NCAAF, MLB | no label, no tracker | Phase from the schedule only; `audit_check = UNVERIFIED`, counted under SS-6 | Coverage gap |
| SS-5d | NCAAB | excluded from live tickets by standing order | No change | — |
| SS-6 | every Kalshi wave | `wave_stake_share(p)` ≤ cap: **0.40** if PASS with `label_ok`; **0.20** if PASS without `label_ok` (NHL, NFL > 36 h, MLB, unverified NBA); one ticket if SHOULD; 0 if MUST | When a player is at the cap, the next ticket **switches to a different player** rather than a tighter rung of the same player | Dec 26: 79% on one player |
| SS-7 | Dabble | exactly 16 legs; 0 MUST, 0 SHOULD players; at most 2 legs per player; NHL slips finalised after 2:30 PM PT | A swap replaces like for like so the count stays 16 | 16 clear players: 89% none absent |
| SS-8 | Kalshi YES player props | `*PROT` series required | Non-`*PROT` YES prop → reject the leg | Standing order; 11 protected exits |
| SS-9 | post-mortem | each void is classed as `absence` (did not play) or `protected_exit` (settlement text "protected pre-tipoff fair price"); each absence records `cell` and `snap_age_min` at placement | Logged | Two kinds measured in CLA-300 |

**Independence requirement (shadow, untested).** When a SHOULD player is kept on a ticket, do not also hold legs on that player's teammates in the same game on that ticket. A late scratch moves teammates' usage, so their legs are not independent of the void. No test of this effect was run here. CLA-330's lead (teammate assist floors when the creator sits) points the same way. The rule stays shadow-only until it is measured.

### 5.3 What the rules do to each target

| Target | Rule effect |
|---|---|
| Protected star floors (`*PROT` YES) | SS-1 removes stars who are ruled out before tip. `*PROT` covers in-game exits. A swapped floor needs its `*PROT` twin (`swap_needs_prot_twin`) |
| Right-tail breakout legs (YES on high rungs; NO ceilings are not used as traps) | Same void rule. No ceiling-specific rule. The standing ban on player NO ceiling traps is unchanged |
| Extreme tail-total and spread boosters | Game legs carry no player label. One input applies: if a team's top-usage player is MUST at build time, re-price the booster from the post-news mid, because CLA-114 found Kalshi lags ESPN by 10–20 minutes. Do not place the booster inside that lag. Shadow only |
| Combo multiplier efficiency | A void cost one ticket 10% of its payout (one observation, Oct 29). Swapping costs no price (replacement mid +0.6 points, ask −0.3; CLA-300 §5.7). SS-6 is a seatbelt, not a source of edge |
| Pre-bet audit | SS-4 makes `BLOCK` binding. The audit writes `cell`, `snap_age_min`, `label_src` and `phase` per leg |
| Post-mortem | SS-9 keeps absences and protected exits apart, and logs the label at placement |

### 5.4 Ladders: 100x, 250x, 500x, 1000x

Legs needed at a mean leg price `q` are about `ln M / ln(1/q)`:

| Rung | q = 0.85 | q = 0.90 |
|---|---:|---:|
| 100x | 28 | 44 |
| 250x | 34 | 52 |
| 500x | 38 | 59 |
| 1000x | 43 | 66 |

The chance that no leg is voided by an absence depends on the number of distinct players `k`. With all players PASS and `label_ok`, at a void rate of 0.72% per player-game, it is `0.9928^k`:

| Distinct players k | P(no absence) |
|---:|---:|
| 10 | 0.930 |
| 16 | 0.891 |
| 20 | 0.865 |
| 30 | 0.805 |

Each SHOULD player multiplies this by about 0.55 (raw rate), and each MUST player by about 0.06. So on every rung:
- **100x and 250x:** 0 MUST and 0 SHOULD players.
- **500x and 1000x:** 0 MUST and at most one SHOULD player, and only if no replacement exists within 0.5c of mid.

Long tickets already lose to misses far more often than to voids. Adding a coin-flip availability risk to one leg halves the chance that the ticket survives with every leg settled.

### 5.5 Pseudocode

```
for leg in candidates:
    lab  = availability_label(leg.player_key, T_build)       # carried-forward for NFL
    ok   = label_ok(leg.sport, lab.snap_age_min)
    cell = classify(lab, ok)                                 # MUST / SHOULD / PASS / UNVERIFIED
    leg.phase = phase_from_schedule(leg.game, T_place)
    leg.telemetry = staleness_flags(leg)                     # SS-3: never used below
    if leg.is_yes_player_prop and not leg.is_prot: reject(leg, "SS-8")
    if leg.phase != "pre" and ticket.kind == "pregame": reject(leg, "SS-4")
    if cell == MUST: swap_or_drop(leg, "SS-1a")
    if cell == SHOULD: swap_if_possible(leg, "SS-1b")         # else keep_limit = 1 ticket / wave

for ticket in wave:                                          # SS-6 exposure
    for p in players(ticket):
        cap = 0.40 if cell(p) == PASS and ok(p) else 0.20
        if cell(p) == SHOULD: cap = one_ticket
        if share_after_adding(p, ticket) > cap:
            switch_player(p, same stat & side, never a tighter rung of p)

if venue == dabble: assert len(slip) == 16 and no MUST/SHOULD players   # SS-7
if audit(ticket).verdict == BLOCK: do_not_place(ticket)                  # SS-4
```

## 6. Worked examples

**Example 1 — the Dec 26 concentration.** One NBA player sat on 27 of 35 tickets, about $149 of $188.78. Under SS-6 his cap is 40% of the wave's stake, about $75. The build would have switched him out of about 14 tickets. Each replacement keeps the same stat and side on a different player and never moves to a tighter rung of the same player. The cost is zero expected hit rate, because PASS legs sit at their mid. The gain is that a single late scratch touches at most 40% of the stake instead of 79%. He played, so on Dec 26 the rule would have changed which legs were bought, not the result.

**Example 2 — a label that changes through the day (Markkanen, Dec 26).** At the 19:45 UTC wave his ESPN note was a fresh Questionable, so he is SHOULD and stays on at most one ticket. At the 21:47 and 22:16 UTC waves ESPN no longer listed him, so he is PASS and the 40% cap applies. Re-checking the label at every wave is the point: under the rules he ends on up to five tickets, all after he was cleared. All nine of his legs hit.

**Example 3 — a fresh Questionable ruled out before tip (Anthony Davis, Dec 26).** Listed Questionable at tip − 60, ruled out seven minutes later. SS-1b swaps him at build time when a same-stat replacement within 0.5c exists. The CLA-300 history found one for 335 of 336 such legs. If the ticket was built earlier with a snapshot older than 180 minutes, SS-2 forces a re-fetch at placement, and that fetch would have read Questionable (fresh), so the same swap applies.

**Example 4 — a 16-leg Dabble NBA slip.** The draft has 16 legs on 13 players, one of them Questionable with a 6-hour-old note. P(no absence) = 0.9928^12 × 0.55 ≈ 0.50, against 0.91 for 13 clear players. SS-7 replaces his legs with the same stat on unlisted players, so the slip keeps 16 legs and at most 2 per player. On an NHL slate the same slip waits for the 2:30 PM PT goalie and injury reports before it is final.

**Example 5 — an NFL floor on a recently cleared player.** A receiver shows "Active" (cleared Friday) in the newest snapshot and his YES receiving-yards floor is offered at 0.84. SS-1c passes him. The `*PROT` series is required (SS-8). The shadow flag `NFL_RECENT_ACTIVE` is written (ledger L3), and the leg counts toward the 20% SS-6 cap if the snapshot is over 36 hours old. A receiver missing from the newest snapshot but marked Out on Dec 23 is MUST under the carried-forward label, not NOT_LISTED.

**Example 6 — a booster on a game with a late scratch.** An NBA game's top-usage player turns MUST 40 minutes before tip, and the pool holds an extreme-total NO booster on that game. The booster has no player label, so SS-1 does not touch it. The shadow input in section 5.3 waits for the post-news mid, because Kalshi lags ESPN by 10–20 minutes (CLA-114). The booster is re-priced, or dropped if its post-news mid is under the rung's floor.

## 7. Shadow-output schema

JSON lines; suggested path `research/shadow/source_status/<slate>/cla370_leg_rules.jsonl`. Every row carries `action: "none"` and `stake_usd: 0` until promotion.

`cla370.leg_rule.v1`, one row per candidate leg per wave:

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla370.leg_rule.v1` |
| `asof_utc`, `wave_label` | str | build time and wave |
| `sport`, `ticker`, `side`, `cls` | str | leg identity; `cls` ∈ floor / ceil / game / booster |
| `player_key` | str or null | section 5.1 |
| `p_mid`, `ask`, `width` | num | quote at build |
| `label_src` | str | `espn_snapshot` / `espn_carried` / `tracker` / `none` |
| `tier`, `note_age_h`, `snap_age_min`, `label_ok` | | section 5.1 |
| `cell` | str | MUST / SHOULD / PASS / UNVERIFIED |
| `phase` | str | pre / tipping / live / unknown |
| `rules_fired` | list | e.g. `["SS-1a","SS-6"]` |
| `decision` | str | keep / swap / drop / reject |
| `swap_to` | str or null | replacement ticker |
| `telemetry` | list | SS-3 flags (never used in a decision) |
| `shadow_flags` | list | `NFL_RECENT_ACTIVE`, `SHOULD_TEAMMATE_STACK`, `BOOSTER_POSTNEWS_WAIT` |
| `action`, `stake_usd` | | `"none"`, `0` |

`cla370.wave_exposure.v1`, one row per player per wave: `player_key`, `cell`, `label_ok`, `tickets`, `stake_on_player`, `wave_stake`, `share`, `cap`, `over_cap` (bool), `switched_tickets`.

`cla370.postmortem.v1`, one row per settled leg: `ticker`, `side`, `outcome` ∈ hit / miss / void, `void_kind` ∈ absence / protected_exit / null, `cell_at_place`, `snap_age_min_at_place`, `phase_at_place`, `ticket_ids`.

## 8. Prototype (Python, not executed — Python was refused in this runner)

```python
"""cla370 source-status leg rules. Shadow only; never places orders."""
from dataclasses import dataclass, field

LABEL_MAX_AGE_MIN = {"nba": 180, "nfl": 2160}       # others: no source
MUST_NBA = {"OUT", "DOUBTFUL"}
MUST_NFL = {"Out", "Doubtful", "Injured Reserve"}
CAP_OK, CAP_UNVERIFIED = 0.40, 0.20
VOID_P = {"PASS": 0.0072, "SHOULD": 0.45, "MUST": 0.94}   # raw NBA rates, Dec 3-25

@dataclass
class Leg:
    sport: str; ticker: str; side: str; cls: str
    player_key: str | None; p_mid: float; is_yes_prop: bool; is_prot: bool
    phase: str; tier: str | None = None; note_age_h: float | None = None
    snap_age_min: float | None = None; label_src: str = "none"
    rules: list = field(default_factory=list); decision: str = "keep"

def label_ok(leg):
    lim = LABEL_MAX_AGE_MIN.get(leg.sport)
    return lim is not None and leg.snap_age_min is not None and leg.snap_age_min <= lim

def cell(leg):
    if leg.player_key is None:
        return "PASS"
    if not label_ok(leg):
        return "UNVERIFIED"
    t = leg.tier or "NOT_LISTED"
    if leg.sport == "nba":
        if t in MUST_NBA: return "MUST"
        if (t == "QUESTIONABLE" and (leg.note_age_h or 99) < 24) or t == "DTD_OTHER": return "SHOULD"
        return "PASS"
    if leg.sport == "nfl":
        if t in MUST_NFL: return "MUST"
        if t == "Questionable": return "SHOULD"
        return "PASS"
    return "UNVERIFIED"

def leg_rules(leg, ticket_kind):
    if leg.is_yes_prop and not leg.is_prot:
        leg.rules.append("SS-8"); leg.decision = "reject"; return leg
    if ticket_kind == "pregame" and leg.phase != "pre":
        leg.rules.append("SS-4"); leg.decision = "reject"; return leg
    c = cell(leg)
    if c == "MUST":
        leg.rules.append("SS-1a"); leg.decision = "swap"
    elif c == "SHOULD":
        leg.rules.append("SS-1b"); leg.decision = "swap_if_possible"
    return leg

def player_cap(c):
    return {"PASS": CAP_OK, "UNVERIFIED": CAP_UNVERIFIED, "SHOULD": "one_ticket", "MUST": 0.0}[c]

def p_no_absence(cells):
    p = 1.0
    for c in cells:                       # one entry per distinct player
        p *= 1 - VOID_P.get(c, VOID_P["PASS"])
    return p

def dabble_ok(slip):
    return len(slip) == 16 and all(cell(l) not in ("MUST", "SHOULD") for l in slip)
```

Test cases a port must pass:
1. NBA OUT with a 30-minute snapshot → MUST.
2. NBA OUT with a 200-minute snapshot → UNVERIFIED. The leg is not silently cleared: it re-fetches, then counts under the 20% cap.
3. NBA QUESTIONABLE with a 30-hour note → PASS.
4. NFL player missing from the newest snapshot but Out in an earlier one → MUST (carried forward).
5. A YES prop on a non-`*PROT` series → reject, SS-8.
6. A pre-game ticket leg 5 minutes after the start → reject, SS-4.
7. Sixteen PASS players → `p_no_absence` = 0.891.
8. A 15-leg Dabble slip → `dabble_ok` is False.

## 9. Promotion criteria

Nothing is promoted without Blaine's explicit yes.
- **SS-1 and SS-2 (NBA).** Forward-only, from Dec 27 onward and kept sealed until the run is scored:
  - at least 20 forward MUST or SHOULD player-games;
  - forward void Brier of the frozen tier table better than the tracker-label table, with the paired z ≤ −3.0 on the combined forward sample;
  - replacement legs hitting within 1 SE of their mid on at least 100 forward replacements;
  - no fall in hit rate for PASS legs relative to the mid.
- **SS-5a (NFL).** Needs at least 10 forward NFL voids with snapshots under 36 hours before any claim. Until then it runs as a guard (it fires on 0 placed legs, so it costs nothing).
- **SS-4.** A process rule. It needs only Blaine's yes to make the audit's `BLOCK` binding, since there is no hit-rate edge to promote.
- **SS-6.** A risk rule. Promote on Blaine's yes once a forward week shows the switch costs no more than 0.5 points of mean mid per switched leg.
- **Shadow leads** (L3, the teammate stack, the booster post-news wait): each needs a pre-registered forward test with t ≥ 3.0 and one untouched holdout slate.

## 10. Multiple-testing ledger (this brief)

| Row | Test | Result | Status |
|---|---|---|---|
| L1 | NFL label → void (P3) | 0 testable voids inside snapshot coverage | untestable |
| L2 | NFL Not listed hit − ask | +0.5 pp (SE 2.9), n 173 | null |
| L3 | NFL Active (recently cleared) hit − ask | −5.2 pp (SE 3.4), n 222; difference from Not listed z ≈ −1.3 | shadow lead, post hoc |
| L4 | NFL Questionable hit − ask | −5.4 pp (SE 8.2), 4 player-games | too small |
| L5 | NBA frozen-rule replay by band and block (P6) | PASS calibrated; MUST 63/63 void | descriptive (thresholds from CLA-300) |
| L6 | After-start vs pre-game, unique legs (P8) | −1.9 (SE 1.7) vs −0.8 (SE 0.7) | not significant |
| L7 | Concentration audit (P7) | max 27 of 35 tickets on one player | descriptive |

Seven rows; one post hoc lead, none significant under any correction. Earlier rows for the same heading are in CLA-182, CLA-209, CLA-272 and CLA-300.

## 11. Limits

- **NBA evidence.** It is 22 slates, Dec 3–26. The fresh-Questionable cell has 20 player-games and the forward record is one day with one void.
- **NFL label.** Read at 4 AM PT on game day from sparse snapshots, not at kickoff. Evening games and Thursday slates carry older labels. The 36-hour `label_ok` is a design choice, not a measurement.
- **Void legs.** `shadow_placed_ticket_legs_v4.jsonl` contains none, so the phase and concentration tables describe settled legs only. Void counts come from `combo_grades.jsonl`.
- **Void payout.** Kalshi combo payout after a void is known from one ticket (89.8% of maximum). The Dabble void convention is mixed (see the Dabble settlement audit note) and is not modelled here. SS-7 treats an absence as a loss.
- **Caps.** The SS-6 values (0.40 and 0.20) are not fitted. They should be checked against the same-player dependence results (CLA-346, CLA-356) before use.
- **Missing sources.** No NHL, NCAAF or MLB availability source exists on disk, so those sports get phase and exposure rules only.

## 12. Files

- Report: `research/claude_architect/reports/cla-370_leg_selection_rules_source_status.md`
- Scripts and extracts: `research/claude_architect/reports/CLA-370_scripts/` (`README.md` with programs P1–P8, `nfl_labels.jsonl`, `nfl_ticket_legs.jsonl`, `nfl_legs_labeled.jsonl`)
- Inputs reused: `CLA-300_scripts/shadow_hist_t60_v4_nba.jsonl`, `shadow_placed_ticket_legs_v4.jsonl`, `combo_grades.jsonl`; `data/raw/nfl_v4/injuries_current_2026*Z.json`
