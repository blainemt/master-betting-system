# CLA-689 — Walk-forward validation: follow-through on CLA-653 (live and sharp-market integration, "Top gaps we are NOT doing yet"), pass 2

Claude Architect, Worker 8. Written 2026-12-28, 07:17 to about 07:45 AM PT. Research, spec and prototype only.

**What I did not do.** I placed no orders and created or accepted no RFQs. I opened no SQLite database, `-wal`/`-shm` file or parquet file. I edited no production code, restarted nothing, and made no git commits.

**Holdout.** I read no graded result for any game on or after 2026-12-27:
- Injury snapshots are cut at capture time < Dec 27 00:00 PT.
- Forecast files are read for Dec 1–26 only.
- Graded legs come from `CLA-645_scripts/e645.jsonl`, which ends on Dec 26.

**Runner limits.** `python3` needed approval here and was not used. Every number comes from inline `jq` (programs verbatim in `CLA-689_scripts/README.md`). `CLA-689_scripts/cla689_news_steam_gate_v2.py` is a port that **has never been executed**.

**Personas.**
- **Devon** rebuilt the injury-event log and ran the forward test.
- **Maya**'s objections are inline (*Maya:*) and collected in §9.
- **Sora**'s exploration note is §10.

---

## 0. Verdict

**REJECT S653-2. Keep S653-1 in shadow only, and expect it never to reach promotion. Add one new post-hoc shadow lead (S689-1). Promote nothing.**

CLA-653's two new leads were pre-registered news-attribution flags on NBA legs whose mid fell 2c or more between the screen and the placement quote:
- **S653-1:** no-news AGAINST legs under-hit their mid.
- **S653-2:** news-explained AGAINST legs over-hit their mid.

They rested on Dec 3–21 only, because the CLA-114 event log had no rows for Dec 22–26. This pass rebuilt the log for those dates from the raw ESPN snapshots. Dec 22–26 is now a true forward window for both leads.

1. **The rebuilt log reproduces CLA-653 in sample.**
   - On Dec 3–21, 11,354 legs keep their news class unchanged. The new log only adds news to 110 more (98.3% exact agreement, §3).
   - The in-sample cells come back at −4.7 pp (no news, 127 legs) and +5.2 pp (same-team news, 91 legs). CLA-653 had −4.3 and +4.1.
2. **Forward (Dec 22–26, 1,361 screened legs, 31 games), the news split did not replicate on CLA-653's own definition.**
   - No-news AGAINST: **−1.6 pp** (41 legs, SE 5.5). The sign is right; the size is a third.
   - Same-team AGAINST: **−3.2 pp** (45 legs, 9 games, SE 6.6). The sign is **wrong**.
   - The no-news minus news difference was −9.9 in sample and **+1.6** forward.
   - Walk-forward offsets on flagged legs **lost** to the mid forward: Brier 0.13366 against 0.13225.
3. **On the clock a live gate would actually use, the split holds in sign but stays weak.**
   - Here an event counts only if a snapshot had captured it by the placement quote.
   - No-news AGAINST: −5.8 pp (52 legs). Same-team AGAINST: +3.7 pp (29 legs). Difference −9.5, z ≈ −1.05.
   - Offset Brier: 0.13182 against 0.13225 on 100 flagged legs, better on 3 of 4 dates.
   - This variant was chosen after the first forward look. It is counted in the ledger and is not evidence on its own.
4. **For 90%+ legs, a 90c floor on the placement mid already does S653-1's job.**
   - Every bit of the S653-1 deficit sits on legs whose placement mid fell **below 90c**: −6.1 pp in sample, −3.8 forward.
   - AGAINST legs still at 90c+ at placement hit at or above their mid: no-news +0.7 (26 legs) and +7.7 (8 of 8).
   - The replace-leg simulation agrees. Swapping a flagged leg for a flat, no-news leg in another game at an equal or higher mid gains 6.3 pp forward, but 5.1 pp of that is just the higher mid.
   - **Rule consequence:** apply Blaine's probability floor to the **placement mid** (CLA-645 R1, CLA-652). S653-1 then adds about 1 pp at most.
5. **New shadow lead S689-1: up-steam at 90c+ overshoots.**
   - The cell: NBA legs screened at 90c+ whose mid then **rose** 2c or more.
   - They hit **88.6% against a 94.2 placement mid (−5.6 pp, SE 3.1, 114 legs, 61 games)**: −4.5 in sample, −8.2 forward.
   - The sign is the same in all four markets, on both sides, in both halves, and with or without news.
   - Flat 90c+ legs are calibrated (−0.1 / 0.0).
   - Post-hoc, z ≈ −1.8 among 181 cells, so it is a shadow lead only. It does not appear in NHL or NCAAB.
6. **Other CLA-653 claims, checked forward:**
   - **NHL goalie window.** Null again. Player-points mids quoted before and after 14:30 PT have the same Brier forward: 0.12781 against 0.12766, 43 legs.
   - **Fresh news at the placement quote.** In sample, legs 0–20 minutes after an Out event hit +1.9 pp. Forward, −2.6 (153 legs, 5 games, SE 2.7). Noise either way; the R6 hold stays a process rule with no accuracy claim.
   - **New infrastructure finding:** with the current snapshot cadence, a live gate almost never *knows* about news 0–20 minutes old. That bucket holds 23 legs in sample and **0 forward**. R6 cannot fire unless the injury feed is polled about every 5 minutes, as CLA-653's G2 already specified.

**Net for winning legs.**
- On 90c+ NBA legs, the placement mid is calibrated forward: +0.4 pp (90–95c) and −0.4 pp (95c+).
- The levers that move hit rate are still the ones already specified:
  - re-quote and apply the floor at placement;
  - *PROT YES needs 96c+;
  - no NCAAB legs on live tickets.
- S653-2 is retired. S653-1 and S689-1 are log-only.

---

## 1. Scope and compliance

- **Sports.** NBA carries the news tests. NHL (goalie window, calibration) and NCAAB (calibration of tail totals and spreads, research-only) come from the same e645 legs. NFL, NCAAF and MLB have no tracker quote paths in e645, so they are not tested here. No soccer, tennis, UFC or other sport appears.
- **Standing rules carried into every rule below:**
  - Protected Picks on every Kalshi parlay. `*PROT` on every YES player prop, with a 96c+ placement ask (CLA-184/274/296).
  - No NCAAB legs on live tickets.
  - Dabble slips are exactly 16 legs. A flagged leg is replaced, never dropped.
  - If a safer ceiling rung is at its exposure cap, switch to a different player; never step to a tighter rung.
  - Stakes in dollars. Every shadow row carries `shadow_stake_usd: 0.0`.
- **Leakage control.**
  - News qualification uses projected minutes read **before** the event: production forecast files, and tracker `proj_min` from the 7 or 14 days before. It does not use the realised box score; CLA-114's "fresh Out" filter did.
  - Coverage uses only snapshots captured before the placement quote.
  - The forward window, Dec 22–26, was never scored with news classes before this brief.
  - Walk-forward offsets use expanding windows fitted on earlier dates only.
- **Metrics.** Hit rate, hit minus placement mid (`r`, the calibration residual), Brier score, and legs/games/dates. SEs are clustered by game.

## 2. What is new in this pass

CLA-653 left three things open:

| # | CLA-653 open item | This pass |
|---|---|---|
| 1 | Its event log stopped on Dec 21, so "no news" on Dec 22–26 meant "unknown" | Rebuilt the Out-event log from `data/raw/nba_v2/injuries` (142 snapshots through Dec 26, 18:15 PT). Qualified events by forecast minutes. Added a live-knowable "seen" clock and a 4-hour coverage bit |
| 2 | S653-1/2 needed forward data | Dec 22–26 forward test of the frozen definitions, plus walk-forward Brier (§4.1–4.2) |
| 3 | Promotion paths for 90%+ legs, floors, ceilings, boosters | Floor interaction (§4.3), up-steam (§4.4), calibration of all bands, sides and sports forward (§4.6), NHL window forward (§4.5) |

## 3. Data and the rebuilt event log

| File | Rows | Built from |
|---|---:|---|
| `st689.jsonl` | 16,637 | ESPN NBA injury snapshots, Nov 25 – Dec 26. Fields: capture time, team, athlete id, status, ESPN item stamp |
| `ev689c.jsonl` | 325 | Out transitions: status Out, and absent or not Out in the previous snapshot. Each has its next scheduled game (ESPN scoreboards), forecast minutes `fpm` and tracker minutes `pmn` |
| `n689.jsonl` | 15,312 | Every NBA leg in e645, with news counts on two clocks, 30-minute-player counts, and the coverage bit |

**Definitions.** Unchanged from CLA-653 unless noted.

- **Qualifying Out event:** an Out transition for a player with `max(fpm, pmn) ≥ 20`. Of 325 transitions, 154 player-games qualify.
- **Stamp clock (CLA-653):** the ESPN item stamp `d` falls in (screen quote, placement quote].
- **Seen clock (new, live-knowable):** as the stamp clock, plus the snapshot that first showed the event was captured by the placement quote.
- **Coverage (new):** at least one snapshot in the 4 hours before the placement quote (`cov4h > 0`). It replaces CLA-653's "game appears in `ev.jsonl`", which cannot be computed live.
- **Screen set:**
  - clean books at both quotes (width ≤ 5c, bid ≥ 0.30);
  - screen mid ≥ 0.85 and screen ask ≤ 0.99;
  - covered.
- **Steam:** AGAINST if the mid fell 2c or more; WITH if it rose 2c or more.
- **Windows:** IS = Dec 3–21 (14 dates, 86 games, 3,429 screened legs). OOS = Dec 22–26 (4 dates, 31 games, 1,361 screened legs).

**Parity with CLA-653 (Dec 3–21 legs, `README` H).**

| CLA-653 class → CLA-689 class | Legs |
|---|---:|
| none → none | 8,606 |
| opp → opp | 1,283 |
| same → same | 1,355 |
| none → opp | 67 |
| none → same | 43 |

No leg loses a news class. The rebuilt log is a superset of CLA-653's on the in-sample legs.

At event level, 109 of CLA-114's 148 qualifying events match exactly. The rest are mostly the minutes rule (box b10 against forecast minutes) and snapshot de-duplication. *Maya:* this is good enough for a frozen-definition replay. A live log built the same way would differ again, so the gate needs its own coverage bit, not a borrowed one.

## 4. Results

### 4.1 Forward test of S653-1 / S653-2 (`q1_forward_news_cells.json`)

Screen set, stamp clock (CLA-653's definition):

| Window | Steam | News | Legs | Games | Hit | Screen ask | Place mid | Hit − place mid (SE) | Brier (mid) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| IS | against | none | 127 | 42 | 81.9 | 91.1 | 86.6 | **−4.7 (3.6)** | 0.14823 |
| IS | against | opp | 41 | 18 | 87.8 | 91.4 | 87.2 | +0.6 (6.5) | 0.10344 |
| IS | against | same | 91 | 23 | 91.2 | 91.2 | 86.0 | **+5.2 (3.5)** | 0.08030 |
| IS | flat | none | 2,190 | 83 | 91.4 | 91.9 | 90.9 | +0.5 (0.7) | 0.07760 |
| IS | with | none | 141 | 46 | 91.5 | 89.6 | 90.9 | +0.6 (2.2) | 0.07637 |
| IS | with | same | 48 | 20 | 85.4 | 89.6 | 91.1 | −5.7 (5.4) | 0.12813 |
| **OOS** | against | none | 41 | 16 | 85.4 | 90.8 | 86.9 | **−1.6 (5.5)** | 0.12144 |
| **OOS** | against | opp | 14 | 9 | 85.7 | 91.6 | 87.5 | −1.8 (8.4) | 0.12049 |
| **OOS** | against | same | 45 | 9 | 82.2 | 91.1 | 85.4 | **−3.2 (6.6)** | 0.14575 |
| OOS | flat | none | 825 | 30 | 91.2 | 91.8 | 90.9 | +0.3 (1.2) | 0.08017 |
| OOS | flat | opp | 153 | 11 | 89.5 | 92.3 | 91.4 | −1.9 (2.2) | 0.09466 |
| OOS | flat | same | 167 | 12 | 92.2 | 91.7 | 90.7 | +1.5 (2.6) | 0.07019 |
| OOS | with | none | 72 | 20 | 88.9 | 90.0 | 91.6 | −2.7 (3.2) | 0.10033 |
| OOS | with | same | 25 | 9 | 84.0 | 88.9 | 90.7 | −6.7 (5.8) | 0.13839 |

All 18 cells are in the JSON.

**Pre-registered tests (CLA-653 §10), forward window only:**

| Test | Expected sign | OOS estimate | SE | z | Pass? |
|---|---|---:|---:|---:|---|
| S653-1 residual (no-news AGAINST) | − | −1.6 | 5.5 | −0.29 | No |
| S653-2 residual (same-team AGAINST) | + | −3.2 | 6.6 | −0.48 | No (wrong sign) |
| No-news minus same-team | − | +1.6 | 8.6 | +0.19 | No (wrong sign) |
| Walk-forward Brier gain on flagged legs | offset < mid | 0.13366 against 0.13225 | — | — | No |

**Live-knowable clock (seen), AGAINST legs only:**

| Window | News (seen) | Legs | Games | Hit − place mid (SE) |
|---|---|---:|---:|---:|
| IS | none | 151 | 47 | −2.3 (3.4) |
| IS | opp | 36 | 16 | −1.1 (7.2) |
| IS | same | 72 | 19 | +4.1 (4.3) |
| OOS | none | 52 | 20 | −5.8 (5.7) |
| OOS | opp | 19 | 7 | −2.2 (6.2) |
| OOS | same | 29 | 7 | +3.7 (7.0) |

**Pooled, both windows (`q6`):**

| Clock | None | Opp | Same |
|---|---|---|---|
| Stamp | −4.0 (3.1), 168 legs | 0.0 (5.2), 55 legs | +2.5 (3.3), 136 legs |
| Seen | −3.2 (2.9), 203 legs | −1.5 (5.1), 55 legs | +4.0 (3.6), 101 legs |

All AGAINST legs together: IS −0.4 pp (259 legs), OOS −2.3 pp (100 legs, SE 3.9).

**Reading.**

- On the frozen stamp definition, the forward window gives no support to S653-2. The same-team AGAINST legs are 44 NO ceilings out of 45, in 9 games, and three games hold 7 of the 8 misses (`oos_same_by_game`).
- S653-1 kept its sign, at a third of the size.
- The seen clock is the definition a live gate can compute: it cannot know about an event the feed has not yet captured. On that clock the split holds in both windows. The cause is mechanical: a leg whose news was stamped but not yet captured moves from "news" to "none".
- That also means S653-1 on the seen clock partly measures **"news we had not seen yet"**. That is a feed-latency effect, not a market under-reaction.

*Maya:* the seen variant was picked after the stamp variant failed. One forward look, two definitions, and the better one quoted would be exactly the garden of forking paths. Both are in the ledger. The verdict uses the pre-registered stamp result.

### 4.2 Walk-forward Brier (`q2`, `q2b`)

The offsets are expanding-window cell means, shrunk by n/(n+k) and fitted on earlier dates. They are applied only to flagged legs (none_against and news_against).

| Arm | Test window | Flagged legs | Brier, mid | Brier, offset | Days better / worse | Offsets in force on Dec 22 |
|---|---|---:|---:|---:|---:|---|
| Stamp, k = 100 | Dec 10–26 | 273 | 0.13691 | 0.13814 | 5 / 7 | none −2.6 pp |
| Stamp, k = 100 | Dec 22–26 | 100 | 0.13225 | 0.13366 | 2 / 2 | — |
| Stamp, k = 0 | Dec 22–26 | 100 | 0.13225 | 0.13510 | — | — |
| Seen, k = 100 | Dec 10–26 | 273 | 0.13691 | 0.13780 | 6 / 6 | none −1.4 pp |
| Seen, k = 100 | Dec 22–26 | 100 | 0.13225 | 0.13182 | 3 / 1 | — |

Over the whole expanding window (Dec 10–26), both clocks **lose** to the mid. The best case is 0.0004 Brier on 100 legs. That is below the kill threshold CLA-653 set for its own gap-6 test (0.0005 on 400+ legs).

### 4.3 The 90c placement floor absorbs S653-1 (`q7`)

AGAINST legs, split at a placement mid of 0.90:

| Window | Place mid | News | Legs | Hit | Place mid | Hit − place mid (SE) |
|---|---|---|---:|---:|---:|---:|
| IS | < 90 | none | 101 | 79.2 | 85.3 | **−6.1 (4.5)** |
| IS | < 90 | same | 74 | 90.5 | 84.6 | +5.9 (4.2) |
| IS | ≥ 90 | none | 26 | 92.3 | 91.6 | +0.7 (5.0) |
| IS | ≥ 90 | same | 17 | 94.1 | 91.8 | +2.3 (6.1) |
| OOS | < 90 | none | 33 | 81.8 | 85.6 | **−3.8 (7.0)** |
| OOS | < 90 | same | 36 | 80.6 | 83.6 | −3.1 (6.7) |
| OOS | ≥ 90 | none | 8 | 100.0 | 92.3 | +7.7 |
| OOS | ≥ 90 | same | 9 | 88.9 | 92.5 | −3.6 (12.5) |

**Replace-leg simulation (`q6.replace_sim`).** Each flagged no-news AGAINST leg is swapped for the average flat, no-news leg in a different game on the same date, with a placement mid at least as high:

| Clock | Window | Flagged | Replaceable | Hit gain (pp) | Of which, higher mid (pp) | Net of mid (pp) |
|---|---|---:|---:|---:|---:|---:|
| Stamp | IS | 127 | 122 | +10.5 | +5.6 | +4.9 |
| Stamp | OOS | 41 | 41 | +6.3 | +5.1 | **+1.2** |
| Seen | IS | 151 | 146 | +8.5 | +5.7 | +2.8 |
| Seen | OOS | 52 | 52 | +10.9 | +5.4 | +5.5 |

**Reading.**

- A leg that was 89–90c at screening and has drifted to 86–87c should already fail a 90% floor applied at the **placement** mid.
- Most of what S653-1 "finds" is that the floor was applied to the stale screening quote. CLA-645 measured the same thing as "−5.4 pp against the screen ask".
- With the floor on the placement mid, S653-1 has no measurable effect on 90%+ legs: 34 legs, +2.3 pp pooled.
- **Implementable rule (process, needs Blaine's sign-off, not a t-test):** every probability floor (85% or 90%, at Blaine's request) is checked against the placement-time mid after the T−10 minute re-quote, never against the screen.

### 4.4 New shadow lead S689-1: up-steam on 90c+ legs overshoots (`q7`, `q8`)

Screen set with screen mid ≥ 0.90, by steam:

| Window | Steam | Legs | Games | Hit | Place mid | Hit − place mid (SE) |
|---|---|---:|---:|---:|---:|---:|
| IS | against | 123 | 46 | 91.1 | 89.2 | +1.8 (2.8) |
| IS | flat | 1,697 | 86 | 93.5 | 93.3 | +0.1 (0.6) |
| IS | **with** | 79 | 43 | 89.9 | 94.4 | **−4.5 (3.5)** |
| OOS | against | 42 | 20 | 90.5 | 90.2 | +0.3 (5.2) |
| OOS | flat | 665 | 31 | 92.8 | 93.3 | −0.6 (1.1) |
| OOS | **with** | 35 | 18 | 85.7 | 93.9 | **−8.2 (6.3)** |

Decomposition of the 114 WITH legs (both windows):

| Cut | Legs | Games | Hit | Place mid | Hit − place mid (SE) |
|---|---:|---:|---:|---:|---:|
| All | 114 | 61 | 88.6 | 94.2 | **−5.6 (3.1)** |
| NO ceilings | 100 | 54 | 89.0 | 94.3 | −5.3 (3.3) |
| YES floors | 14 | 11 | 85.7 | 94.1 | −8.4 (9.6) |
| No news | 67 | 41 | 91.0 | 94.1 | −3.0 (3.8) |
| Opponent news | 27 | 13 | 81.5 | 94.8 | −13.3 (8.8) |
| Same-team news | 20 | 14 | 90.0 | 94.1 | −4.1 (6.1) |
| Place mid 95+ | 36 | 27 | 91.7 | 96.0 | −4.4 (5.6) |
| Place mid < 95 | 78 | 50 | 87.2 | 93.4 | −6.2 (3.8) |
| Points / assists / rebounds / threes | 36 / 24 / 35 / 19 | — | — | — | −5.2 / −6.9 / −2.8 / −10.1 |
| Dec 3–13 / Dec 14–26 | 41 / 73 | — | — | — | −4.0 / −6.5 |

For comparison, flat legs at 95c+ are at 0.0 (694 legs) and below 95c at −0.1 (1,668 legs).

Across sports, on the broader screen (m0 ≥ 0.85, no coverage filter, `q4.screen_steam`):

| Sport | WITH, IS | WITH, OOS |
|---|---|---|
| NBA | −1.7 (278 legs) | −2.2 (126) |
| NCAAB | +2.6 (79) | +1.0 (19) |
| NHL | +4.7 (19) | none |

**Reading.**

- Up-moves into the 94c area on NBA props carry no information; the legs hit about their screen-time probability.
- Mechanism (hypothesis): thin books at 92–96c reprice on one-sided taker flow. CLA-681 found that one-sided books at these prices are unpriced.
- This is in tension with CLA-645 ("90c+ legs calibrated to the last mid in every steam bucket"). CLA-645 selected on the **last** mid, so a 90c+ WITH bucket there mixes legs that started at 88c with legs that started at 92c.
- *Maya:* this cell was found by looking, not pre-registered. Its z is −1.8 in a 181-cell pass, far below a Holm bar of about 3.6 (two-sided 0.05/181). Same-sign agreement across four markets is weak evidence: the markets share games and slates.
- **Shadow use only:** log `S689_1_UPSTEAM90`, and score `p_shadow = min(m_screen, m_place)` against the mid.

### 4.5 NHL goalie-confirmation window, forward (`q5`)

NHL player-points legs, tip at 15:30 PT or later, clean books at both quotes:

| Window | First quote | Last quote | Legs | Games | Hit | Mid first | Mid last | Hit − first mid (SE) | Brier first | Brier last |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| IS | before 14:30 | after 14:30 | 777 | 80 | 80.4 | 80.3 | 79.9 | +0.1 (1.9) | 0.14849 | 0.14870 |
| OOS | before 14:30 | after 14:30 | 43 | 10 | 83.7 | 80.9 | 80.5 | +2.8 (5.1) | 0.12781 | 0.12766 |
| OOS | before 14:30 | before 14:30 | 82 | 9 | 75.6 | 77.9 | 77.7 | −2.3 (4.1) | 0.16898 | 0.16856 |

The mean absolute move is about 1c in every cell. CLA-653's conclusion stands forward:
- The goalie hold (G4) belongs only on NHL team-goals legs.
- Kalshi player points may be priced before confirmation.
- The Dabble 2:30 PM PT wait stays for all NHL legs (standing rule).

### 4.6 News recency at the placement quote, forward (`q3`)

Clean last book, last mid 0.85–0.99, covered:

| Window | Minutes since latest Out event (stamp) | Legs | Games | Hit − last mid (SE) |
|---|---|---:|---:|---:|
| IS | 0–20 | 232 | 9 | +1.9 (2.5) |
| IS | 20–60 | 517 | 14 | +1.1 (1.6) |
| IS | 180+ | 1,486 | 36 | −0.9 (0.8) |
| IS | none | 1,829 | 46 | +0.9 (0.7) |
| OOS | 0–20 | 153 | 5 | −2.6 (2.7) |
| OOS | 20–60 | 141 | 7 | +3.0 (1.8) |
| OOS | 180+ | 639 | 15 | −0.4 (1.5) |
| OOS | none | 552 | 17 | +0.2 (0.6) |

On the **seen** clock, the 0–20 minute bucket holds 23 legs in sample and **none** forward. Snapshot spacing was:

| Date | Snapshots |
|---|---:|
| Dec 21 | 5 |
| Dec 22 | 3 |
| Dec 23 | 7 |
| Dec 24 | 1 |
| Dec 25 | 6 |
| Dec 26 | 7 |

At that cadence, R6's 20-minute hold can almost never be triggered by our own feed. **Infrastructure gap (ranked 2 in CLA-653): poll the injury feed every 5 minutes from T−6 h for every game with a candidate leg.** Until then, R6 is a manual check.

### 4.7 Calibration of 90%+ legs, floors, ceilings and tail totals, forward (`q4`)

Clean last book, last mid 0.85–0.99, all three tracker sports:

| Sport | Window | Band | Legs | Games | Hit | Place mid | Place ask | Hit − mid (SE) | Hit − ask | Brier |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | IS | 85–90 | 2,338 | 86 | 88.7 | 87.4 | 88.2 | +1.2 (0.7) | +0.4 | 0.10067 |
| NBA | IS | 90–95 | 1,972 | 86 | 92.3 | 92.1 | 93.0 | +0.2 (0.6) | −0.7 | 0.07120 |
| NBA | IS | 95+ | 724 | 86 | 96.1 | 96.1 | 97.2 | 0.0 (0.7) | −1.0 | 0.03722 |
| NBA | OOS | 85–90 | 732 | 31 | 88.1 | 87.4 | 88.4 | +0.7 (1.0) | −0.3 | 0.10408 |
| NBA | OOS | 90–95 | 745 | 31 | 92.6 | 92.2 | 93.1 | +0.4 (1.0) | −0.5 | 0.06853 |
| NBA | OOS | 95+ | 234 | 31 | 95.7 | 96.2 | 97.3 | −0.4 (1.3) | −1.6 | 0.04094 |
| NHL | IS | 85–90 | 494 | 99 | 87.2 | 87.5 | 88.3 | −0.2 (1.9) | −1.0 | 0.11132 |
| NHL | IS | 90–95 | 446 | 97 | 91.9 | 92.0 | 92.9 | −0.1 (1.4) | −1.0 | 0.07456 |
| NHL | OOS | 85–90 | 58 | 11 | 89.7 | 87.6 | 88.4 | +2.1 (3.0) | +1.2 | 0.09218 |
| NHL | OOS | 90–95 | 66 | 11 | 98.5 | 92.5 | 93.3 | +6.0 (1.6) | +5.1 | 0.01845 |
| NCAAB* | IS | 90–95 | 2,576 | 592 | 92.1 | 92.2 | 93.5 | −0.1 (0.6) | −1.4 | 0.07241 |
| NCAAB* | OOS | 90–95 | 408 | 84 | 91.4 | 92.4 | 93.3 | −1.0 (1.6) | −1.9 | 0.07884 |
| NCAAB* | OOS | 95+ | 437 | 81 | 98.6 | 97.0 | 97.8 | +1.7 (0.6) | +0.8 | 0.01395 |

\*NCAAB is research only and never on live tickets.

By side (selected cells with 30+ legs; the full table is `q4.by_side`):

| Leg type | IS: legs, hit − mid (SE) | OOS: legs, hit − mid (SE) |
|---|---|---|
| NBA points YES floors | 262, +0.8 (1.8) | 108, −0.9 (3.3) |
| NBA rebounds YES floors | 574, +1.3 (1.0) | 201, −0.5 (1.8) |
| NBA threes NO ceilings | 1,034, +1.1 (0.9) | 337, +2.2 (1.5) |
| NBA assists NO ceilings | 754, −0.4 (0.9) | 235, +2.4 (1.4) |
| NBA points NO ceilings | 922, 0.0 (0.9) | 302, −1.3 (1.5) |
| NHL points NO ceilings | 963, −0.2 (1.3) | 135, +4.2 (1.7) |
| NCAAB* total NO (tail-total booster shape) | 1,619, +0.2 (1.3) | 265, +2.4 (3.1) |
| NCAAB* total YES | 1,593, −0.2 (1.1) | 252, −5.1 (3.6) |
| `*PROT` legs (NHL only) | 12 legs in total, +4.5 (8.4) | — |

**Reading.**

- The placement **mid** is the leg probability forward in every NBA band. The **ask** overstates by 0.5–1.6 pp, most at 95c+.
- That is the "mid is the leg probability" rule again, now on a window no earlier brief scored.
- The NHL forward window is 11 games on a holiday slate: +6.0 pp on 90–95c is luck-sized, not a signal.
- NCAAB total YES −5.1 (z ≈ −1.4) and total NO +2.4 match the earlier finding that the over tail is already priced. They change nothing, because NCAAB stays off live tickets.
- There are too few `*PROT` legs in e645 (12) to say anything new. The 96c+ rule rests on CLA-286.

## 5. Impact on each priority

| Priority | What changes |
|---|---|
| **Protected star floors** | Nothing new. YES floors are calibrated to the mid forward. Any `*PROT` YES floor whose mid drifted under 96c already fails R5. S689-1 applies to YES floors too (−8.4 pp on 14 legs), so log it. If the safer rung is capped, switch players |
| **Right-tail breakouts / NO ceilings** | NO ceilings carried S653-2's in-sample overshoot, and it **did not replicate** (44 of 45 forward legs were NO ceilings; −3.6 pp). Retire the "keep teammate NO ceilings after news" preference. NO ceilings that steamed **up** past 92c carry S689-1 (−5.3 pp on 100 legs); log it |
| **Independent extreme tail-total / spread boosters** | No new evidence. NCAAB totals (research only) are calibrated at 95c+ forward. NHL team-goals boosters keep the G4 goalie hold. Gap 6 (per-book move stamps) is still the blocker for any sharp-book booster gate |
| **Dabble 16-leg accuracy** | Finalise from the post-news re-quote, with the floor on the placement mid. About 4% of 90c+ screened legs carry S689-1, so about 0.7 legs per 16-leg slip, worth about 0.04 expected hits per slip. Log only; a flagged leg is replaced in shadow, never dropped. Exactly 16 legs |
| **Combo multiplier efficiency** | Unchanged: no in-play legs, prefer single-sport tickets, stakes in dollars at Blaine's request. S689-1 implies a ticket's mid-product overstates its hit probability by about 6% per flagged leg. That is a pre-bet audit field, not a sizing input |
| **Pre-bet / post-mortem audit** | New fields: `news_class_seen` next to `news_class_stamp`, `snap_age_min`, `S689_1_UPSTEAM90`, `F_BELOW_90_AFTER_DRIFT`. A post-mortem can now separate "lost on a leg that drifted below the floor" from "lost at a calibrated price" |

## 6. Gate rules, revised (shadow; evaluated after CLA-645 R0–R7 and CLA-653 G1–G7)

No rule changes `p_leg = m_place`.

| Id | Condition | Action | Change against CLA-653 |
|---|---|---|---|
| **R1-floor** (process) | Blaine's probability floor (for example 0.85 or 0.90) is checked against `m_place` after the T−10 min re-quote | Fail → re-screen or switch player (same rung or a safer one, never tighter) | New emphasis. This is where S653-1's effect lives |
| **G2-seen** | Screened leg, `m_place − m_screen ≤ −0.02`, `news_covered` | `S653_1_NONEWS_AGAINST` if no qualifying event on the **seen** clock; `S653_2_NEWS_AGAINST` otherwise; `S653_NEWS_UNKNOWN_AGAINST` if not covered | Seen clock replaces the stamp clock. S653-2 is marked **FAILED_FIRST_FORWARD**, with no keep-preference |
| **G2-floor** | G2 flag and `m_place < 0.90` | `F_BELOW_90_AFTER_DRIFT`, log only | New |
| **S689-1** | Screened leg, `m_screen ≥ 0.90`, `m_place − m_screen ≥ +0.02` | `S689_1_UPSTEAM90`; log `p_shadow = min(m_screen, m_place)` | New, post-hoc |
| **G8 feed cadence** | Latest injury snapshot is more than 10 minutes older than `t_place` for an NBA game with a candidate leg | `F_INJURY_FEED_STALE`; R6 cannot be cleared automatically | New. It makes the R6 gap visible |
| Qualifying event | Out transition with `max(forecast projected minutes, tracker proj_min) ≥ 20`, read before the event | — | Replaces box-score `b10`, which is not available live |

### Timing protocol (PT): CLA-653 §6 unchanged, plus:

- Poll ESPN NBA injuries every 5 minutes from T−6 h. Store capture time and item stamp separately.
- At T−10 min: re-quote, then apply the floor to `m_place`, then G2-seen, S689-1 and G8.

## 7. Prototype

`CLA-689_scripts/cla689_news_steam_gate_v2.py` is standard library only and unexecuted. It contains:

- `out_events_from_snapshots()`: the transition rule of `README` B.
- `news_class(leg, events, clock)`: the stamp and seen clocks.
- `covered()`: the 4-hour snapshot bit.
- `evaluate()`: the shadow row, with flags `S653_1_NONEWS_AGAINST`, `S653_2_NEWS_AGAINST`, `S653_NEWS_UNKNOWN_AGAINST`, `F_BELOW_90_AFTER_DRIFT`, `S689_1_UPSTEAM90` and `R5_PROT_UNDER_96`.
- `replace_preference()`: another game, a different player, a flat no-news leg at a mid at least as high.
- `brier()` and `game_clustered_se()`.

Core logic:

```python
def news_class(leg, events, clock):
    ev = [e for e in events
          if e.game_id == leg.game_id and e.proj_min >= 20.0
          and leg.t_screen < e.stamp <= leg.t_place
          and (clock == "stamp" or e.seen <= leg.t_place)]
    if any(e.team == leg.team for e in ev):
        return "same_team"
    return "opp_team" if ev else "no_news"

steam = "against" if drift <= -0.02 else ("with" if drift >= 0.02 else "flat")
if screened and steam == "against":
    flags.append({"no_news": "S653_1_NONEWS_AGAINST",
                  "unknown": "S653_NEWS_UNKNOWN_AGAINST"}.get(nc_seen, "S653_2_NEWS_AGAINST"))
    if m1 < 0.90:
        flags.append("F_BELOW_90_AFTER_DRIFT")
if screened and steam == "with" and m0 >= 0.90:
    flags.append("S689_1_UPSTEAM90")
p_leg = m1   # never adjusted
```

*Maya on the port:* the jq that produced the numbers joins legs to events by ESPN game id and Kalshi team code. The port expects the same normalised inputs; it does not parse raw ESPN or Kalshi payloads. A parity test against `n689.jsonl` is the first thing to run once `python3` is allowed.

## 8. Shadow output schema `cla689.news_steam.v2`

One JSON line per candidate leg per placement re-quote. Proposed path: `research/live_tracker/shadow/cla689_news_steam_<date>.jsonl`. Nothing has been written there.

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla689.news_steam.v2` |
| `leg`, `sport`, `side`, `is_prot_yes` | str, str, str, bool | Ticker:side, core-6 sport, side, protected YES prop |
| `t_screen`, `t_place` | int | Epoch seconds UTC |
| `mid_screen`, `mid_place`, `drift`, `steam` | num, num, num, str | Kalshi mids, move, `against` / `flat` / `with` |
| `news_covered` | bool | An injury snapshot in the 4 h before `t_place` |
| `snap_age_min` | int | Minutes from the latest injury snapshot to `t_place` (G8) |
| `news_class_stamp`, `news_class_seen` | str | `no_news` / `same_team` / `opp_team` / `unknown` on each clock |
| `flags` | [str] | `S653_1_NONEWS_AGAINST`, `S653_2_NEWS_AGAINST` (status `FAILED_FIRST_FORWARD`), `S653_NEWS_UNKNOWN_AGAINST`, `F_BELOW_90_AFTER_DRIFT`, `S689_1_UPSTEAM90`, `F_INJURY_FEED_STALE`, `R5_PROT_UNDER_96` |
| `p_leg` | num | `mid_place` (never adjusted) |
| `p_shadow_s689` | num/null | `min(mid_screen, mid_place)` when S689-1 fires |
| `action`, `shadow_stake_usd` | str, num | `log_only`, 0.0 |
| `y` | 0/1/null | Filled at grading |

## 9. Promotion criteria, kill rules and multiple-testing ledger

**Ledger.** This pass tested 181 cells (`CLA-689_scripts/multiple_testing_ledger.jsonl`). With CLA-653's 100, the topic's running count is 281. **Nothing is promoted.**

| Pass | Cells |
|---|---:|
| Q1 forward news cells | 33 |
| Q2 walk-forward arms | 6 |
| Q2b walk-forward day counts | 4 |
| Q3 news age | 23 |
| Q4 calibration buckets | 63 |
| Q5 NHL window | 6 |
| Q6 pooled cells, concentration, replace simulation | 12 |
| Q7 floor interaction | 18 |
| Q8 up-steam decomposition | 16 |

**S653-2: retired.** It failed the first forward look on its pre-registered definition, with the wrong sign on both the residual and the difference. It can be reopened only as a new hypothesis, with a new ledger entry.

**S653-1: kept in shadow, seen clock.**
- Promotion needs forward t ≥ 3.0 on legs whose placement mid is **at or above Blaine's floor**. That is the only place it could add to the R1-floor rule.
- On 34 such legs so far the residual is +2.3 pp, the wrong sign.
- **Kill:** drop S653-1 once 150 forward covered no-news AGAINST legs at `m_place ≥ 0.90` show hit − mid above −1.0 pp. At about 2 such legs per NBA slate, that is roughly 75 slates.
- Below the floor it is redundant with R1-floor.

**S689-1: new shadow lead, pre-registered here.**
- Definition: exactly as in §6.
- Forward data from the first date Blaine unseals; Dec 27+ stays sealed until then.
- Primary metric: hit − `m_place` on flagged legs, game-clustered.
- Promotion needs forward **t ≥ 3.0**, about 300 flagged legs at the observed −5.6 pp and 33 pp per-leg SD. At about 6–9 flagged NBA legs per slate, that is 35–50 slates.
- Also required:
  - a walk-forward Brier gain of `min(m_screen, m_place)` over `m_place` on at least 60% of forward dates;
  - one untouched holdout slate;
  - single-contract paper tests first;
  - Blaine's explicit yes.
- **Kill:** drop it if 150 forward flagged legs show hit − `m_place` above −1.5 pp.

**R1-floor and G8:** process rules. They need Blaine's sign-off, not a t-test.

**Maya's six gates, as applied:**

| Gate | Result |
|---|---|
| Fees | None involved (no price) |
| Leakage | Minutes before the event, snapshots before the quote, Dec 27+ sealed |
| Sample size | Forward cells of 41–52 legs; called underpowered throughout |
| Proxy price | Mid, not ask, as the target |
| Multiple testing | 181 cells logged; Holm bar about 3.6 |
| Holdout | Dec 22–26 used once for S653-1/2; S689-1 still needs an unseen window |

## 10. Sora — exploration note (logged for `research/alpha_scanner/EXPLORATION_LOG.md`; I did not edit that file)

- **The two clocks are a free natural experiment.** Legs whose news was stamped before placement but captured after it show what the market does with news our feed missed. A test: within no-news-on-seen AGAINST legs, compare those with a stamped-but-unseen event against those with none. If the first group carries the deficit, S653-1 is a feed-latency artefact and dies; if not, it is a market effect. That is 11 legs so far (52 seen-clock no-news legs minus 41 stamp-clock ones, forward), too few now. Send to Maya once 100+ exist.
- **Up-steam overshoot may be a maker-inventory signature.** A thin 92–96c book that moves up 2c on one-sided flow looks like the RFQ-maker optimism tax (CLA-653 gap 7) seen from the taker side. Cross-domain analogue: overnight drift in options implied volatility after one-sided retail call buying. Testable hypothesis: S689-1's deficit is larger when the up-move came with a **widening** book. That needs intermediate quotes from `research/forward_tracker/log.jsonl` (CLA-054 `ft_last_pretip.jsonl`), not just first and last.
- **Open, not tested:** 171 of the 325 Out transitions fail the 20-minute rule or have no minutes record before the event. Whether low-minute scratches explain part of S653-1 (CLA-653 §11 suspected it) can be tested by moving the bar to 10 minutes. That is one more ledger entry, worth running only once the forward sample reaches 100+ legs.

## 11. Limits and traps

- **Forward window size.** Four dates and 31 games over a holiday slate (one Dec 24 snapshot, no Dec 24 games). Every OOS cell has SE ≥ 5 pp.
- **Event qualification.** Minutes are forecast or tracker projections, not realised box scores. 109 of CLA-114's 148 events match exactly. The leg-level class parity is 98.3%.
- **Snapshot cadence** drives both the coverage bit and the seen clock. A denser feed would reclassify legs.
- **Selection.** The tracker drops Out and Doubtful legs, so the injured player's own legs are missing (as in CLA-653).
- **Quote timing.** First and last tracker quotes stand in for screen and placement times (CLA-645 §11).
- **S689-1** was found post hoc in this pass.
- **Seen clock.** It was chosen after the stamp clock failed forward; both are reported.
- **Sports.** NFL, NCAAF and MLB have no tracker quote paths in e645, so this pass says nothing new about them.
- **Prototype.** The Python was never run.
- **Schedule file.** It contains Dec 27–28 fixtures (ids and tip times only, no results), used only for next-game lookup.

## 12. Reproduction

All programs are in `research/claude_architect/reports/CLA-689_scripts/README.md`. Outputs beside it:

- `st689.jsonl`, `ev689_raw.jsonl`, `pm689.jsonl`, `ev689b.jsonl`, `sched689.jsonl`, `ev689c.jsonl`, `n689.jsonl`
- `q1_forward_news_cells.json`
- `q2_walkforward_brier.json`, `q2b_walkforward_flagged_days.json`
- `q3_news_age_forward.json`
- `q4_buckets_all_sports.json`
- `q5_nhl_goalie_window_forward.json`
- `q6_pooled_concentration_replace.json`
- `q7_floor90_interaction.json`
- `q8_upsteam90_decomp.json`
- `multiple_testing_ledger.jsonl`
- `cla689_news_steam_gate_v2.py`
