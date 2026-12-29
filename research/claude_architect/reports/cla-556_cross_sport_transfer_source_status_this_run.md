# CLA-556 — Cross-Sport Transfer: "Source status this run"

**Worker:** Claude Architect, Worker 7. **Date:** 2026-12-28, 02:10–02:40 PT. **Mode:** research, spec and prototype only.
- No bets or RFQs.
- No SQLite database opened.
- No production code edited.
- No settlement for games on or after 2026-12-27 used.

**Reference input:** `research/discovery/2026-12-24_discovery.md`, section "Source status this run" (lines 27–31).

**Programs and extracts:** `research/claude_architect/reports/CLA-556_scripts/`.
- `README.md` holds every jq body exactly as run (Q1–Q17).
- `source_status_xs.py` is a prototype that was never executed. Python was refused in this runner.

---

## 0. Bottom line

1. **The topic is a section heading, not a hypothesis.**
   - `auto_replenish.py` turns every discovery heading into a brief (see CLA-182).
   - The literal section says the web scout's sources failed: Reddit placeholder HTML, Hacker News 0 hits, an arXiv API timeout and a throttle.
   - Nothing in it is sport-specific, so it does not "transfer" across sports.
   - I state that, cover it in one table (§1), and test the nearest leg-level reading. For each sport, that reading is: **which data sources a leg had at placement, and whether a missing or stale source changes leg hit probability or ticket value.**
2. **Source coverage differs a lot by sport.** This is the only cross-sport fact here that changes what we can audit:

   | sport | quote tracker | ask recorded | phase (start time) | availability feed |
   |---|---|---|---|---|
   | NBA | 69% | 88% | 88% | ESPN snapshots |
   | NHL | 54% | 79% | 83% | none |
   | NFL | 33% | 62% | 91% | ESPN, capped at 25 per team |
   | NCAAB | 95% | 94% | 88% | none needed (no player props) |
   | NCAAF | 1% | 12% | 38% | none |
   | MLB | 0% | 0% | — | offseason |

   NBA and NHL phase coverage counts the box-based start times added this run (§3). NCAAF and MLB legs cannot be calibration-audited at all.
3. **Missing or stale sources do not predict misses in any sport.** Every test is |z| < 2.2 against the ask, and the one window that reaches z −2.1 reverses in the earlier windows. Zero promotions.
   - **Untracked vs tracked legs, December, paired within date × series:**
     - NBA +8.6 pp (SE 6.6)
     - NHL +9.6 (SE 6.4)
     - NFL −4.9 (SE 11.2)
     - All of these are tiny cells (§5.2).
   - **Stale NBA injury snapshot (over 180 min):** −2.6 pp vs ask, settled n 309. Not significant (§5.3).
   - **After-start legs with no live tag, now measured in all five ticketed sports:**
     - Dec 16–26: −4.5 pp (SE 2.1, 579 legs, 37 games).
     - Dec 1–15: 0.0 (SE 3.2).
     - Oct–Nov: **+2.8** (SE 3.5).
     - My pooled estimate is −2.6 (SE 1.7, z −1.55).
     - The walk-forward Brier change from an after-start offset is −0.00003, which is nothing (§6).
4. **NHL voids cannot be predicted from any source we hold.**
   - NHL NO props have the highest void rate in the book: 22 of 1,482 unique legs, 1.5%.
   - A schedule-based "dressed in the previous game" signal is null. 10 of the 10 voids with a known previous game had dressed for it, and 0 of 12 returning players voided (§5.4).
   - NHL voids are same-day scratches. Only a same-day lineup source (morning skate / projected lines) could catch them, and none is readable or early enough on disk.
5. **Voids barely cost multiplier.** They waste 0.57% (NBA), 0.70% (NHL) and 0.15% (NFL) of total log-multiplier, and CLA-398 showed a void is removed proportionally. This is not a profit lever; swap rules stay where they are (§5.5).
6. **Output.**
   - A per-leg shadow schema `cla556.source_status_xs.v1` (§8).
   - Rules SX-1…SX-5 (§7).
   - Two are process controls for Blaine to decide on, not research promotions:
     - Bind the existing "game already started" BLOCK.
     - Refuse legs whose phase cannot be determined (NCAAF and part of NHL today).
   - The rest are telemetry.
   - **No change to live tickets, Dabble slips or live models is proposed for promotion.**

---

## 1. The literal content, briefly

The scout's own "Source status" lines across the four discovery runs on disk:

| run | Reddit | Hacker News | arXiv | web search | usable pages |
|---|---|---|---|---|---|
| 2026-12-17 | 403 in prefetch; old.reddit JSON placeholder | — | used (2 papers) | — | Kaggle writeups |
| 2026-12-24 | r/Kalshi top.json placeholder; prior 403/throttle blocks | 0 hits on 2 queries | 1 timeout and 1 throttle on the export API; abs page used | — | 4 of 6 fetches |
| 2026-12-26 | .rss placeholders | — | search page reachable (210 results) | throttled | — |
| 2026-12-27 | all 10 seed subs blocked or placeholder | — | search pages 0 hits | — | — |

- Reddit has been unusable in 4 of 4 runs.
- arXiv works through the abs and search pages, not the export API.
- None of these sources is sport-specific. No sport has its own scout source, so "transfer across sports" has no literal meaning here.
- The practical fix is upstream: the scout should write source status as structured JSON (for example `discovery/<date>_source_status.json`) instead of a `##` heading, so the heading loop in `auto_replenish.py` stops turning it into six briefs. That is a queue-hygiene ticket and is outside this brief's write scope.

---

## 2. Leg-level reading and data used

**Question.** For each core sport, which sources does a placed leg rely on? I use five:
- **(a) Quote:** the forward tracker (`research/forward_tracker/log.jsonl`) via the v4 status join.
- **(b) Ask:** the side ask recorded on the ticket.
- **(c) Phase:** the start time, so the leg can be called pre-game or in-game.
- **(d) Availability:** an injury, lineup or roster label at placement.
- **(e) Grading:** a box score to confirm DNP and voids.

When one of these is missing or stale, does the leg's hit rate move against the ask, does the void rate move, or does the ticket's multiplier efficiency move?

**Panel.** `reports/CLA-461_scripts/tl3.jsonl` holds 18,336 graded ticket-legs from `leg_grades` rows in `data/real_kalshi_combos.jsonl`.
- 572 tickets, Sep 23 – Dec 26, 2026, voids included.
- Combos with any leg dated Dec 27 or later were already dropped.
- Placement time comes from the UUIDv7 order id (`oid_ms`).

New this run:
- **NFL:** kickoffs from `data/raw/nfl_games.csv` (date and time only, rows ≤ Dec 26).
- **NCAAF:** kickoffs from `data/raw/cfb/games.jsonl`.
- **NHL:** start times and dressed rosters from 307 ESPN boxes (`data/raw/grading/espn_nhl_*.json`).
- **NBA:** tip times from ESPN summaries.

### 2.1 Source coverage by sport (ticket-legs)

| sport | ticket-legs | unique legs | ask present | tracker (v4) | availability label | phase known (v4) | phase known (after this run) | voids (kinds) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 10,284 | 5,809 | 9,037 (87.9%) | 7,074 (68.8%) | ESPN tier joined 6,638 (64.5%) | 6,530 (63.5%) | 9,036 (87.9%)¹ | 78 (DNP 43, left Q2 12, PROT exit 23) |
| NHL | 3,754 | 1,926 | 2,949 (78.6%) | 2,022 (53.9%) | **none** | 1,833 (48.8%) | 3,132 (83.4%)¹ | 39 (all DNP) |
| NFL | 2,428 | 1,468 | 1,510 (62.2%) | 795 (32.7%) | ESPN `injuries_current`, 25 newest per team (CLA-370) | 0 | 2,217 (91.3%) | 11 (DNP 6, PROT exit 5) |
| NCAAB | 1,323 | 708 | 1,239 (93.7%) | 1,253 (94.7%); tracker stopped Dec 23 | not needed (game lines only) | 1,159 (87.6%) | same | 0 |
| NCAAF | 534 | 351 | 62 (11.6%) | 7 (1.3%) | **none** | 0 | 205 (38.4%; 28 by fuzzy match) | 0 |
| MLB | 9 | 9 | 0 | 0 | none | 0 | 0 | 0 |

¹ NBA and NHL gain phase from ESPN start times (Q14). On legs that have both labels, the box phase agrees with v4 on 3,217 of 3,273 NBA legs (98.3%; all 56 disagreements are v4 "pre" against box "kick" at the tip boundary) and on 1,305 of 1,305 NHL legs. Of 9,036 NBA legs with box or v4 phase, 2,506 are new (Oct 20 – Dec 25); NHL adds 1,299 (Oct 28 – Dec 2). The "after this run" column counts the union of v4 and box phase.

**Reading.**
- Only NBA has all five sources.
- NHL has no availability source.
- NFL's availability feed drops older Out/IR players because it keeps only the 25 newest entries per team (CLA-370).
- NCAAF lacks ask, tracker and, for most games, a start time. It cannot be calibration-audited after the fact.
- MLB is out of season and sits on no December ticket.

---

## 3. Phase source by sport (new join)

| sport | ticket-legs phased | pre | kick (−15 to 0 min) | live (≤ −15 min) | why the rest are unknown |
|---|---:|---:|---:|---:|---|
| NFL | 2,217 of 2,428 | 1,981 | 79 | 157 | 211 legs lack an order id; every game code matched a kickoff |
| NCAAF | 205 of 534 | 183 | 9 | 13 | 184 game codes have no ESPN game (FCS, or code mismatch such as MIZZ, BUFF, ORST) |
| NBA (box only) | 6,281 matched to a tip | — | — | — | combined with v4 in §6 |
| NHL (box only) | 2,609 matched to a start | — | — | — | only 307 boxes, about 73% of games |

- NFL is now fully phase-checkable for any leg with an order id.
- NCAAF is not. A kickoff source keyed by Kalshi event code would close this. For example, the Kalshi event's scheduled start, which the pre-bet audit already reads through `scoreboard.state`.

---

## 4. Per-sport transfer map

For each sport: the analog of "source status", data availability, the expected effect on leg hit probability, and the test plan. Measured numbers are in §5–§6.

### NBA (reference sport)
- **Analog.** ESPN injury snapshot tier and age at placement, tracker change age and look age, and whether the game has started.
- **Data.** Complete: tracker, ESPN snapshots about 75 min before tips, box DNP, and UUIDv7 placement times.
- **Effect.**
  - Out or Doubtful with a fresh snapshot is a void predictor (CLA-300: 15 of 16 voided). Fresh Questionable voided 9 of 20.
  - Staleness flags are null for misses (CLA-182/209/272).
  - Stale snapshot: −2.6 pp, n 309, not significant (§5.3).
  - After-start, by window: +1.7 (Oct–Nov), +3.4 (Dec 1–15), −3.1 (Dec 16–26). Unstable.
- **Test plan.** Forward-log `cla556.source_status_xs.v1` on every leg. Re-test the void tiers on Dec 28+ once Blaine unseals them for research.

### NHL
- **Analog.** Same-day scratch risk, goalie confirmation and phase.
- **Data.**
  - No availability feed.
  - `data/raw/lineups/` holds DailyFaceoff/RotoWire `.html.gz`, fetched about 6:18 PM PT: unreadable here and too late to use.
  - 307 ESPN boxes give dressed rosters and start times.
- **Effect.**
  - NHL NO props void 1.5% of the time, the highest rate in the book.
  - Prior-game dressed status has no content (§5.4).
  - After-start, by window: −25.0 (n 14), −8.8 (n 26), −3.6 (n 58). The direction is consistent but the samples are tiny.
- **Test plan.**
  - Add a readable same-day lineup source, such as a morning-skate projected-lines snapshot before 2:30 PM PT.
  - Then test a void tier the CLA-300 way: label at start − 60 min, then the void rate.
  - Promotion would need ≥ 30 voids forward.

### NFL
- **Analog.** ESPN injury status (Questionable / Doubtful / Out / IR), carried forward because the feed is capped; also inactives and phase.
- **Data.**
  - `data/raw/nfl_v4/injuries_current_*.json`, a few snapshots a week, 25 newest per team.
  - Kickoffs from `nfl_games.csv`.
  - Placement times from order ids.
- **Effect.**
  - Voids are rare: 9 of 1,176 unique props, 0.8%.
  - "Active" (listed, then cleared) legs ran −5.2 pp vs ask in CLA-370 (SE 3.4, post hoc).
  - After-start: +13.1 (Oct–Nov, n 49, SE 7.6) against −12.1 (Dec 16–26, n 90, SE 10.6). The sign flips.
- **Test plan.**
  - Capture inactives about 90 min before kickoff. NFL inactives are the true availability source and they are public before kickoff.
  - Join to *PROT exits.
  - Re-test after-start once 300+ unique NFL in-game legs exist.

### NCAAB
- **Analog.** Line freshness and tracker outage days, since tickets carry no player props.
- **Data.** Tracker coverage 95% until it stopped on Dec 23 (itself a source gap); `data/cbb/summaries`.
- **Effect.**
  - Voids are 0.
  - Recently changed rungs ran −3.9 pp (CLA-209 shadow lead).
  - Pre-game legs ran −3.1 pp vs ask (SE 2.1).
  - NCAAB is excluded from live tickets by standing order, so this has no live use.
- **Test plan.** Research only. Keep the NCAAB exclusion. Add a check that the tracker is alive per sport (rows in the last 60 min) as telemetry.

### NCAAF
- **Analog.** Kickoff, bowl opt-out lists and the ask at placement.
- **Data.** The weakest of any sport: ask on 11.6% of legs, tracker on 1.3%, kickoff on 38%.
- **Effect.** Cannot be measured. There are 49 unique pre-game legs with an ask (−6.0 pp, SE 7.0).
- **Test plan.**
  - The placer must record the ask on every NCAAF leg.
  - Add an NCAAF kickoff source keyed to Kalshi codes.
  - Re-test once 300+ unique legs with an ask exist.
  - Until then, NCAAF legs on Kalshi tickets cannot be audited after the fact (SX-4).

### MLB
- **Analog.** Probable-pitcher confirmation and the posted lineup card. This is the MLB equivalent of an injury tier.
- **Data.**
  - Stats API schedules 2023–25 (`research/freebuff_runs/fbq530_work/raw/sched_*.json`) carry probable pitchers but no time-stamped snapshots, so pitcher changes cannot be dated.
  - 9 legs on Sep 23, with no ask.
- **Effect.** Unknown. A scratched starter is the largest single source of MLB K-prop and outs-prop busts, and how Kalshi settles those is not verified here.
- **Test plan.**
  - Before Opening Day 2027, snapshot probable pitchers and lineups hourly from T − 6 h.
  - Measure the change rate and the K-floor hit rate after a change.
  - Pre-register a must-swap on "probable changed within 3 h".

---

## 5. Measured results

### 5.1 Hit − ask by sport and phase (unique legs with an ask; v4 phase for NBA/NHL/NCAAB, schedule phase for NFL/NCAAF; all dates)

| sport | phase | n | games | hit | ask | hit − ask (pp) | SE (game-clustered) | z | Brier at ask |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | pre | 2,747 | 90 | 0.878 | 0.885 | −0.7 | 0.8 | −0.87 | 0.1032 |
| NBA | after start | 432 | 27 | 0.856 | 0.886 | −3.0 | 1.7 | −1.76 | 0.1247 |
| NHL | pre | 660 | 59 | 0.859 | 0.855 | +0.4 | 1.8 | 0.22 | 0.1147 |
| NHL | after start | 84 | 16 | 0.798 | 0.850 | −5.2 | 4.5 | −1.16 | 0.1502 |
| NFL | pre | 782 | 78 | 0.788 | 0.811 | −2.3 | 1.6 | −1.44 | 0.1528 |
| NFL | after start | 139 | 16 | 0.770 | 0.802 | −3.2 | 7.4 | −0.43 | 0.1700 |
| NCAAB | pre | 499 | 159 | 0.820 | 0.851 | −3.1 | 2.1 | −1.48 | 0.1407 |
| NCAAB | after start | 56 | 24 | 0.911 | 0.887 | +2.4 | 3.5 | 0.69 | 0.0757 |
| NCAAF | pre | 49 | 20 | 0.816 | 0.876 | −6.0 | 7.0 | −0.86 | 0.1502 |
| NCAAF | after start | 2 | 1 | 1.000 | 0.910 | +9.0 | — | — | — |
| **all** | pre | 4,737 | 406 | 0.853 | 0.865 | −1.1 | 0.6 | −1.83 | 0.1174 |
| **all** | after start | 713 | 84 | 0.837 | 0.866 | −2.8 | 1.9 | −1.47 | 0.1324 |

- No cell reaches |z| 2.
- The after-start minus pre difference is −1.7 pp (SE about 2.0).
- On this panel, NBA, NHL and NCAAB phases come only from the tracker era (December).

### 5.2 Quote-source coverage: tracked vs untracked legs (December, unique legs with an ask)

| sport | tracked n / hit − ask | untracked n / hit − ask | paired within date × series (cells, legs) | tracked − untracked |
|---|---|---|---|---|
| NBA | 3,381 / −0.6 (SE 0.7) | 47 / −6.4 (SE 8.6) | 10 cells, 228 legs | +8.6 pp (SE 6.6) |
| NHL | 804 / +0.3 (SE 1.5) | 13 / −3.4 (SE 11.8) | 3 cells, 29 legs | +9.6 (SE 6.4) |
| NFL | 279 / −4.6 (SE 4.5) | 10 / −18.1 (SE 21.8) | 4 cells, 32 legs | −4.9 (SE 11.2) |
| NCAAB | 634 / −3.0 (SE 2.0) | 0 | — | — |

- By December almost every leg on NBA, NHL and NCAAB tickets was tracked, so "untracked" is too rare to test.
- Before December, untracked legs are mostly NFL and NCAAF. CLA-461 found their tickets won 4 times against 2.15 expected, with no sign of harm.
- **Quote-source coverage is telemetry.**

### 5.3 Availability source age, NBA (unique player legs, ESPN tier at placement)

| tier at placement | unique legs | voids | void % | settled n | settled hit − ask (pp) |
|---|---:|---:|---:|---:|---:|
| NOT_LISTED (snapshot ≤ 180 min) | 3,112 | 19 (DNP 8, left Q2 5, PROT exit 6) | 0.6 | 2,787 | −0.5 |
| OLD (snapshot > 180 min) | 424 | 4 | 0.9 | 309 | −2.6 |
| not joined (no as-of) | 1,474 | 13 | 0.9 | 1,319 | +0.5 |
| DOUBTFUL | 3 | 3 (all left Q2) | 100 | 0 | — |
| Q_FRESH | 8 | 1 | 12.5 | 1 | — |
| Q_OLD / PROBABLE | 9 | 0 | 0 | 4 | — |

- A stale availability source raises the void rate only from 0.6% to 0.9% and does not hurt settled legs significantly.
- What matters is the tier (CLA-300/370), not the snapshot's age.
- The three DOUBTFUL legs that were placed all voided. The existing must-swap rule SS-1 (CLA-370) would have swapped them. It is not yet enforced at placement.

### 5.4 NHL: does a schedule-based availability source catch voids?

There is no NHL injury feed, so I built the cheapest substitute: was the player dressed in his team's previous game (0.5–3.5 days earlier, from ESPN boxes)? Q9–Q11 cover 1,434 NHL player-games on tickets.

**Key check.**
- 913 player-games have their own game's box.
- 10 voids, all absent from that box.
- 0 voids were dressed.
- 899 settled player-games were dressed.
- 4 settled player-games were not found, a 0.4% name-key miss.

| previous-game status | player-games | voids | void % |
|---|---:|---:|---:|
| DRESSED_LAST | 752 | 10 | 1.3 |
| MISSED_LAST (returning player) | 12 | 0 | 0 |
| NO_PRIOR (box coverage gap; all before about Nov 1 or a missing box) | 670 | 11 | 1.6 (Nov+ only: 0 of 319) |

- **Null.** Every NHL void with a known previous game was a player who dressed for it.
- The 12 returning players all played.
- NHL voids are same-day scratches (illness, maintenance days, late lineup changes), so no prior-game or season-long source can see them.
- **This is the NHL transfer of the NBA void finding: the mechanism exists (1.5% void rate), but the source that would detect it does not exist on disk.**

### 5.5 Void cost to combo multiplier efficiency

| sport | ticket-legs with ask | void ticket-legs | tickets with a void / tickets | void share of total ln(1/ask) |
|---|---:|---:|---:|---:|
| NBA | 9,025 | 73 | 48 / 356 | 0.57% |
| NHL | 2,949 | 24 | 18 / 207 | 0.70% |
| NFL | 1,508 | 3 | 3 / 129 | 0.15% |
| NCAAB | 1,239 | 0 | 0 / 115 | 0 |
| NCAAF | 62 | 0 | 0 / 11 | 0 |

- Kalshi removes a voided leg proportionally: the one void-no-miss combo paid 89.8% (CLA-398).
- So a void is roughly EV-neutral and wastes under 1% of multiplier in every sport.
- Availability sources matter for keeping the multiplier, not for hit probability. The ceiling on what they can recover is about 0.6% of log-payout.

---

## 6. The after-start question across sports and time

The one source-status signal with any size in earlier briefs is a leg bought after its game started, with no live tag:
- CLA-182: NBA 84.4% vs a 0.896 ask.
- CLA-272: −3.5 pp.
- CLA-370: −1.9 pp.

This run adds NFL and NCAAF phase from schedules, and NBA and NHL phase before December from ESPN start times. That gives a time-split test.

### 6.1 By window (unique legs with an ask; phase = box, else v4, else schedule)

| window | phase | n | games | slates | hit | ask | hit − ask (pp) | SE |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Oct–Nov | pre | 2,056 | 283 | 24 | 0.844 | 0.836 | +0.9 | 0.9 |
| Oct–Nov | after start | 164 | 32 | 6 | 0.780 | 0.752 | **+2.8** | 3.5 |
| Dec 1–15 | pre | 1,364 | 80 | 8 | 0.847 | 0.847 | 0.0 | 1.1 |
| Dec 1–15 | after start | 94 | 18 | 3 | 0.904 | 0.904 | **0.0** | 3.2 |
| Dec 16–26 | pre | 2,542 | 108 | 10 | 0.873 | 0.879 | −0.6 | 0.9 |
| Dec 16–26 | after start | 579 | 37 | 8 | 0.829 | 0.874 | **−4.5** | 2.1 |

After-start by sport and window:

| window | NBA | NHL | NFL |
|---|---|---|---|
| Oct–Nov | +1.7 (n 101) | −25.0 (n 14) | +13.1 (n 49) |
| Dec 1–15 | +3.4 (n 68) | −8.8 (n 26) | — |
| Dec 16–26 | −3.1 (n 429) | −3.6 (n 58) | −12.1 (n 90) |

NCAAF has 2 after-start legs.

**Pooled.** My hand pooling of the three after-start rows, weighted by n, gives −2.6 pp (SE about 1.65, z about −1.55).

### 6.2 Reading

- The Dec 16–26 deficit is real in that window: 7 of 8 slates were negative, and it held outside NBA (−8.0, n 165, in the slightly different 594-leg sample of the Q17 file).
- It did **not** exist in Oct–Nov or Dec 1–15.
- Only NHL is negative in every window, and its samples are 14, 26 and 58 legs.
- Late-December in-game buying was concentrated on a few slates: Dec 21 (−15.6, 64 legs) and Dec 23 (−3.6, 244 legs). That looks like a slate or composition effect, not a stable mispricing of in-game asks.
- This matches CLA-209's verdict on the "freshness reversal": it was a window effect.

### 6.3 Walk-forward (Q17: fit Dec 1–15, test Dec 16–26)

- **Train.** 1,541 unique legs (70 after start). After-start offset −0.2 pp, pre −1.3 pp.
- **Test.** 3,253 legs (594 after start). Test after-start −4.5 pp.
- **Brier:**
  - at the ask: 0.11406
  - with the after-start offset: 0.11403 (Δ −0.00003)
  - with both offsets: 0.11399 (Δ −0.00007)
- Nothing generalises: the training window had no after-start deficit to learn.

**Verdict.** After-start is **not an accuracy edge or a promotable veto** on hit-rate grounds. Blocking after-start legs is still right as a **process control**:
- these legs are bought without the model's pre-game inputs;
- the pre-bet audit already returns BLOCK "game already started";
- four D26LATE tickets were placed through that BLOCK (CLA-209).

That is a placement-discipline decision for Blaine, not a research promotion.

---

## 7. Rules (spec; none promoted)

| id | rule | scope | type | evidence |
|---|---|---|---|---|
| **SX-1a** | If `phase ∈ {kick, live}` and the leg has no live tag, the existing audit BLOCK becomes binding | all sports | process control (needs Blaine's yes) | §6: no accuracy gain or loss shown; the D26LATE breach is a discipline gap |
| **SX-1b** | If `phase == unknown` (no start time from v4, box or schedule), BLOCK | NCAAF (62% of legs today), NHL games without a box, any leg without an order id | process control | §3; a leg that cannot be phase-checked cannot be audited |
| **SX-2** | NBA Out/Doubtful with snapshot ≤ 180 min: swap the player (SS-1); NFL Out/Doubtful/IR, carried forward: swap | NBA, NFL props | existing rule (CLA-370), unchanged | 3/3 DOUBTFUL placed legs voided (§5.3) |
| **SX-3** | Untracked quote, stale snapshot, tracker outage, missing ask: log only | all | telemetry | §5.2, §5.3; CLA-182/209/272 |
| **SX-4** | NCAAF leg without a recorded ask or kickoff: flag `UNAUDITABLE`; keep it off Kalshi tickets until the placer records both | NCAAF | data-hygiene request | §2.1: ask on 11.6% of NCAAF legs |
| **SX-5** | NHL player prop with no same-day lineup confirmation: flag `NO_AVAIL_FEED` (telemetry). Prior-game dressed status is **not** a veto | NHL | telemetry | §5.4 null |

Standing rules are untouched:
- Protected Picks on every Kalshi parlay, and *PROT on every YES player prop.
- No NCAAB legs on live tickets.
- Dabble slips are exactly 16 legs.
- If the safer rung is capped, switch players.

**Dabble 16-leg accuracy.** Blaine places Dabble slips. Here, source status means confirming availability and goalies before finalizing (NHL after about 2:30 PM PT).
- 11.5% of graded Dabble legs are `ungraded_nobox` (CLA-461). That is a grading-source gap, not a selection signal.
- SX-2 applies: never put a fresh Out/Doubtful player on a 16-leg slip.
- SX-5 applies: hold NHL skater legs until lineups are posted.

---

## 8. Shadow-output schema `cla556.source_status_xs.v1`

One JSON row per candidate or placed leg, written beside the pre-bet audit receipt.

| field | type | definition |
|---|---|---|
| `schema` | str | `"cla556.source_status_xs.v1"` |
| `ticket_id`, `leg` | str | ticket id; `market_ticker:side` |
| `sport`, `leg_class` | str | nba/nhl/nfl/ncaab/ncaaf/mlb; `game_line` / `prop_yes` / `prop_no` |
| `ask` | float/null | side ask at placement |
| `src_quote_tracked` | bool | a tracker row exists for the leg at or before as-of |
| `src_ask_present` | bool | `ask != null` |
| `src_phase` | str | `v4` / `box` / `schedule` / `schedule_fuzzy` / `none` |
| `kickoff_utc`, `min_to_start` | str/int | start time; (start − placement)/60 |
| `phase` | str | `pre` (> 0), `kick` (−15, 0], `live` (≤ −15), `unknown` |
| `avail_feed` | str/null | `espn_injury_snapshot` (NBA), `espn_injury_top25` (NFL), `statsapi_probable_pitcher` (MLB), null (NHL/NCAAB/NCAAF) |
| `avail_tier`, `avail_snap_age_min` | str/int | NBA tier per CLA-300; NFL carried-forward status per CLA-370 |
| `prev_game_dressed` | str/null | NHL: `DRESSED_LAST` / `MISSED_LAST` / `NO_PRIOR` (telemetry; null signal) |
| `flags` | list | `PHASE_UNKNOWN`, `AFTER_START_NO_LIVE_TAG`, `ASK_MISSING`, `QUOTE_UNTRACKED`, `AVAIL_OUT_DOUBTFUL`, `AVAIL_SNAPSHOT_OLD`, `NO_AVAIL_FEED`, `UNAUDITABLE` |
| `action` | str | `TELEMETRY` / `SWAP` / `BLOCK_PHASE` / `BLOCK_UNKNOWN_PHASE` (shadow only) |
| `coverage_score` | int 0–4 | count of {quote, ask, phase, availability feed} present |

**Pseudocode** (the full prototype is in `CLA-556_scripts/source_status_xs.py`, not executed):

```
for leg in candidate_legs:
    ko  = v4_tip(leg) or box_start(leg) or schedule_kickoff(leg.sport, leg.game_code) or fuzzy(leg)
    ph, mtt = phase(ko, uuid7_ms(leg.order_id) or now_ms)
    flags = []
    if ph == unknown:                         flags += PHASE_UNKNOWN;           action = BLOCK_UNKNOWN_PHASE
    elif ph in (kick, live) and not live_tag: flags += AFTER_START_NO_LIVE_TAG; action = BLOCK_PHASE
    if leg.sport == nba and tier in (OUT, DOUBTFUL) and snap_age <= 180: flags += AVAIL_OUT_DOUBTFUL; action = SWAP
    if leg.sport == nfl and carried_status in (Out, Doubtful, IR):       flags += AVAIL_OUT_DOUBTFUL; action = SWAP
    if ask is null: flags += ASK_MISSING
    if not tracked: flags += QUOTE_UNTRACKED
    if feed(leg.sport) is null and leg is a prop: flags += NO_AVAIL_FEED
    write row(schema v1)
```

**Swap engine.** Reuse CLA-300 `stage_f_swap.jq`: same stat and side, a different unflagged player, mid no more than 0.5c below. Respect the switch-player rule and the per-player wave cap.

---

## 9. Promotion criteria (pre-registered)

None of the following is met today. All are counted in the multiple-testing ledger as this brief's tested versions:
- after-start × 3 windows
- tracked vs untracked × 3 sports
- NBA snapshot-age tier
- NHL previous-game dressed

That is 8 looks.

1. **Accuracy veto (any SX flag as a hit-rate veto).** All of these must hold:
   - forward t ≤ −3.0 on unique legs, game-clustered, on slates after the freeze date;
   - the same sign in ≥ 3 of 5 ticketed sports, each with ≥ 100 legs;
   - a negative walk-forward Brier Δ (better than the ask) in ≥ 2 consecutive folds;
   - one untouched holdout slate block.
   - **Status:** after-start fails all four (t −1.55 pooled, sign flips by window, Brier Δ −0.00003).
2. **Void-avoidance swap (availability tier).** All of these must hold:
   - void Brier z ≤ −3 walk-forward;
   - ≥ 30 forward voids in the sport;
   - the replacement leg's hit − mid not below −1 pp.
   - **Status:** NBA meets the void test in sample (CLA-300, z −3.3) but has 1 forward void. NHL and NFL have no source.
3. **Process controls (SX-1a/1b, SX-4).** These are not research promotions. They need Blaine's explicit yes because they change placement behaviour, even though they only make an existing audit check binding.

---

## 9b. Reconciliation with the sibling brief CLA-553

CLA-553 covered the same heading ("Source status", without "this run") and finished while this run was in progress. I read its memory note before finishing.

**Where it agrees with this report:**
- Freshness flags are null in walk-forward tests in NBA, NCAAB and NHL.
- Availability matters only as a void predictor, and only NBA has a decision-time feed.
- NHL voids are lineup scratches on NO legs.
- 0 promotions.

**What this run adds:**
1. **CLA-553's proposed football phase fix, executed.** CLA-553 had NFL/NCAAF phase "unknown 100%" and proposed joining order time to kickoffs. I joined UUIDv7 order time to `nfl_games.csv` (all NFL game codes matched; 91% of legs phased) and to `cfb/games.jsonl` (38% of NCAAF legs).
2. **A time-split after-start test across five sports.** It shows the Dec 16–26 deficit is absent in Oct–Nov and Dec 1–15 (§6).
3. **The NHL "dressed in the previous game" substitute is null (§5.4).** This complements CLA-553's finding that ESPN NHL summary injuries are post-game lists.
4. **The multiplier cost of voids by sport (§5.5).**

The two shadow schemas are separate (`cla553.…` and `cla556.…`). If one is built, merge them: CLA-553's per-sport void priors plus this brief's phase source fields and `prev_game_dressed`.

## 10. What this brief did not do

- It did not open `master.db`, `pm.db`, `snapshots.db` or any SQLite or -wal/-shm file.
- No web access was used. The runner withholds it, and §1 is read from the scout files on disk.
- It did not read any Dec 27+ settlement. The kickoff tables keep start times only, through Dec 26.
- Python was refused, so the prototype was not executed. Parity targets for a future run are `fb_phase2.jsonl`, `bk_phase.jsonl` and `nhl_pg_prev.jsonl`.
- MLB and NCAAF availability could not be tested. No time-stamped snapshots exist, and NCAAF has no kickoff for 62% of its legs.

## 11. Files

| path | content |
|---|---|
| `CLA-556_scripts/README.md` | all programs Q1–Q17 as run, definitions, traps |
| `CLA-556_scripts/ko_nfl.jsonl`, `ko_cfb.jsonl`, `ko_nba.jsonl`, `ko_nhl.jsonl` | start-time tables (≤ Dec 26) |
| `CLA-556_scripts/fb_phase2.jsonl` | 2,962 NFL/NCAAF ticket-legs with schedule phase |
| `CLA-556_scripts/bk_phase.jsonl` | 14,038 NBA/NHL ticket-legs with box phase and v4 phase |
| `CLA-556_scripts/xs_legs.jsonl` | unified cross-sport leg file |
| `CLA-556_scripts/nhl_dressed.jsonl`, `nhl_pg_prev.jsonl` | NHL dressed rosters (307 games) and 1,434 ticket player-games with previous-game status |
| `CLA-556_scripts/res_after_start_windows.jsonl` | §6.1 table |
| `CLA-556_scripts/source_status_xs.py` | shadow writer prototype (unexecuted) |
