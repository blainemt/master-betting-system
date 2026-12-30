# CLA-873: Live and sharp-market integration, follow-through on CLA-806 (pass 3)

**Worker:** Claude Architect, Worker 2 (Architect/Professor). **Written:** Dec 30, 2026, 01:18 to about 02:05 AM PT.

**Builds on:** `cla-806_implementation_prototype_follow_through_on_report_cla_772_li.md` ("CLA-806"). CLA-806 executed `cla806.live_fill_gate.v2` (stage A leg tagger and stage B ticket gate) on 10,953 placed December legs and 264 tickets. This pass does not repeat CLA-806's fill-model, padding, S1-swap or flag tables. It does four new things:

1. It **repairs the clock** under CLA-806's live checks. It finds and fixes an 8-hour placement-clock defect that hid every Dec 26 start.
2. It **re-tests the live-state, staleness, steam and news layers** on the repaired panel. The new splits are game fraction, live tape age, exact half-cent steam, and news × phase.
3. It **adds stage C**, an executed jq overlay (`cla873.live_overlay.v1`) that runs between CLA-806's stages A and B, with fixtures and expected outputs.
4. It writes the **timing contract** for joining the Odds API feed, Kalshi quotes, ESPN injuries and in-game state before placement.

**Scope and safety.** Research, spec and prototype only. The Dec 27 research-only hold applies. I placed no bets, sent or accepted no RFQs, touched no Dabble slip, edited no production code, touched no daemon and made no git change. I opened no SQLite database (not even `odds_hist.db`), no `-wal`/`-shm` file and no parquet file, and made no network call. Sports: NBA, NFL, NHL, NCAAF, and NCAAB as information only (never on live tickets). There are no placed MLB legs in December. No soccer, tennis or UFC.

**Holdout.** Every graded outcome is from a game on or before Dec 26, 2026. The NHL scoreboard glob includes Dec 27–31 fixtures, which I used only as start-time join keys, and no leg matches them. I read only `combo_fill` order times from `real_kalshi_combos.jsonl`, never a Dec 27+ settlement.

**Tools.** The runner refuses `python3`, so I used inline one-line `jq` only. The jq stage is the executed prototype. Programs and check values are in `CLA-873_scripts/README.md`.

---

## 1. Summary

1. **New defect D1: the placement clock `T` is Pacific time mislabelled as UTC on Dec 23 (343 rows), Dec 25 (565) and Dec 26 (1,372).**
   - **How it was found.** Joining ESPN and nflverse start times to CLA-806's legs gave 1,046 NBA and NFL rows whose implied lead differs from the stored lead by exactly **480 minutes**. Every one of them is on Dec 23 or Dec 25.
   - **Which clock is right.** Kalshi `order.created_time` (true UTC) agrees with the stored lead on **1,432 of 1,432** Dec 23/25 rows. `T` was parsed from `ts_pt` with its `−08:00` offset dropped. For example, ticket D23N_100's `T` reads 19:39 UTC, but the order was created at 03:37 UTC the next day. The 19:39 is the Pacific wall-clock time.
   - **Dec 26 is the worst case.** All 1,718 Dec 26 legs have **no stored lead**, so CLA-806 tagged them START_UNKNOWN and never ran F4 or L3 on them.
   - **What the repair recovers.** With the order clock, 1,539 of the 1,718 Dec 26 rows get a lead, and **200 of them were in play** at placement. Across the panel, unknown starts fall from 2,310 to **623** rows, and from 50 tickets to 15.
   - **Any T-keyed window is suspect on those dates.** This covers steam windows, news windows and schedule joins. CLA-806's NEWS_IN_FLIGHT and steam fields came from upstream extracts (`l765`/`j650`) whose clock I could not re-derive here. Treat them as unverified on Dec 23–26.
2. **Ticket impact of the repair (replay mode).**
   - 15 tickets move from REBUILD to BLOCK, 12 of them on Dec 26. No OK ticket changes.
   - The newly visible live legs on those tickets missed **28 times against 27.95 expected** at the gate price. The repair changes *which tickets are legal* (F4), not the leg accuracy of those tickets.
3. **The in-play loss is specific to *PROT YES and alt-spread NO legs early in the game.** "Early" means the first 25% of nominal game length. Cells below are contract × phase, non-NCAAB, game-clustered.

   | Live cell | n (games) | Hit vs price | Gap (t) | Brier |
   |---|---|---|---|---|
   | First 25% of game, *PROT YES / alt-spread NO | 115 (9) | 78.3 / 87.9 | **−9.6 (−2.11)** | 0.167 |
   | First 25% of game, other legs | 249 (19) | 84.3 / 84.9 | −0.6 (−0.26) | 0.126 |
   | Minute 0–20, *PROT/alt, Dec 23–26 | 78 (6) | 80.8 / 87.9 | −7.1 (−4.43) | 0.157 |
   | All live, Dec 23–26 | 370 (23) | 85.9 / 86.9 | −1.0 (−0.58) | 0.118 |
   | All pregame, Dec 23–26 | 1,295 (41) | 88.0 / 86.9 | +1.1 (0.89) | 0.102 |

   - A walk-forward haircut on early-phase live legs loses: Brier 0.1389 against 0.1386 at the price. **The remedy is a block on the *PROT/alt class (L3, extended as a shadow label to the first 25%), not a reprice.**
   - L3's test cell grows from CLA-806's 49 contracts to 78, but still from only 6 games. It cannot meet the ≥ 15-game bar.
4. **New lead S873-1, live stale tape.** These are in-play legs whose last Kalshi tracker quote was more than 60 minutes old at placement.

   | Cell | n (games) | Gap vs fresh placer mid (t) |
   |---|---|---|
   | Stale, all periods | 190 (25) | **−4.7 (−1.8)** |
   | Stale, Dec 3–22 | 131 | −4.3 |
   | Stale, Dec 23–26 | 59 | −5.6 |
   | Fresh-tape in-play legs of the same classes | 333 (42) | +5.0 (2.26) |
   | Stale pregame legs | 953 (112) | +3.0 |

   - The sign is the same in both halves, and the effect reverses pregame. Staleness matters only once the game state is moving.
   - It is all non-*PROT classes, because *PROT legs have no tracker age at all.
   - Shadow label only.
5. **Steam is mostly blind, and CLA-806 counted it with a half-cent rounding bug.**
   - Kalshi 60-minute steam exists on 38% of placed rows. On Dec 23–26 pregame legs it is missing on **83%** (2,344 of 2,827).
   - It is missing on **100% of pregame *PROT YES** (2,068 of 2,068).
   - CLA-806 computed `round(100·Δmid)`, and jq rounds 2.5 up to 3. So 5 of 20 "≥ 3c against" contracts and 12 of 30 "≥ 3c for" contracts were really 2.5c moves. Stage C uses exact half-cent units (`dm_half_c ≤ −6`).
   - Fixed this way, the steam reprice fires on **3** placed legs in December, and true ≥ 2.5c-against pregame cells hold 16 legs (−16.4 / −4.2 pp). **Kalshi steam cannot carry a gate on this data. Book steam from the Odds API feed has to be joined, and until it is, the label must read STEAM_NOT_EVALUATED, never PASS.**
6. **News is null again on placed legs.** NEWS_IN_FLIGHT pregame: 150 legs, +1.5 pp (t 0.38). Live: 34 legs, −2.5 (t −0.3). News stays a hold and re-quote trigger.
7. **Deliverables:**
   - `stage_c_live_overlay.jq`, executed on all 10,953 legs and on 9 fixtures.
   - The `cla873.live_overlay.v1` schema.
   - The timing contract (§6).
   - Promotion criteria (§8).

   No accuracy cell clears the multiple-testing bar (§9). **Nothing here goes live without Blaine's yes.**

---

## 2. What is new relative to CLA-806

| Question | CLA-806 | This pass |
|---|---|---|
| Is the placement clock right? | Assumed | **No on Dec 23/25/26.** 8 h offset proved against Kalshi order time; repaired panel `legs873.jsonl` |
| Unknown starts | 2,310 legs labelled START_UNKNOWN, mostly data gaps | 623 after repair; schedule keys for NBA, NHL and NFL with Kalshi team-code maps |
| L3 / in-play | 49 test legs, 5 games, minute 0–20 only | 78 test legs, 6 games; game-fraction cells; class split; walk-forward haircut |
| Staleness | P1 (tracker age > 90 min) retired as an accuracy signal | Age × phase: harmful only in play (S873-1) |
| Steam | Cells of 13 + 5 legs | Exact half-cent recount, rounding defect, coverage by class |
| Ticket replay | 63 OK / 159 REBUILD / 42 BLOCK | 63 / 144 / 57 under the repaired clock |
| Odds API / news timing | "Not verified" | Timing contract with staleness thresholds and fail-closed rules (§6) |

Conventions are CLA-806's:
- The price is the gate's `p_leg_c`: the placer mid in integer cents, falling back to the mid, then the ask.
- "Train" is Dec 3–22 and "test" is Dec 23–26.
- t-statistics are game-clustered, and Brier is scored at `p_leg_c/100`.
- **Dedupe is one row per slate-contract per phase bucket, at its earliest placement in that bucket.** CLA-806 used contract-first only, which counts a contract bought pregame and re-bought live as pregame.
- NCAAB is excluded from every accuracy cell.

---

## 3. Clock audit and repair (`legs873a/b`, `clock873`, `legs873`)

### 3.1 Schedule join

- **Keys.** I built start-time keys `sport|yyMONdd + TEAM1TEAM2` in both team orders. The date is in ET.
- **Code maps to Kalshi:**
  - NBA: GS→GSW, NO→NOP, NY→NYK, SA→SAS, UTAH→UTA, WSH→WAS.
  - NHL: UTAH→UTA.
  - NFL: nflverse LA→LAR, JAX→JAC.
- **Match rates.** Every NBA and NFL leg matched, and NHL matched 1,858 of 2,018.

Where a stored lead exists, the comparison is:

| Sport | Rows with both | Agree within 1 min | Differ by exactly 480 min | Other |
|---|---|---|---|---|
| NBA | 5,216 | 4,328 | 888 | 0 |
| NFL | 514 | 356 | 158 | 0 |
| NHL | 1,754 | 1,754 | 0 | 0 |

All 1,046 rows at 480 minutes are on Dec 23 or Dec 25.

### 3.2 Which clock is true

Kalshi `order.created_time` (UTC, `Z` suffix) exists for 179 tickets, all from Dec 23–26.

| Date | Rows with order clock | T − order time = 0 | T − order time = −480 min | Stored lead vs order-clock lead |
|---|---|---|---|---|
| Dec 23 | 867 | 524 | 343 | 867/867 agree |
| Dec 25 | 565 | 0 | 565 | 565/565 agree |
| Dec 26 | 1,372 | 0 | 1,372 | no stored lead on any of 1,718 rows |

So the stored `lead` is right and `T` is wrong on those rows. `T` was parsed from `ts_pt` (for example `2026-12-23T19:39:19-08:00`) with the offset dropped. This is the same class of trap as the e645 and `paths.jsonl` −28,800 s clocks in earlier briefs. **It is a new instance in CLA-806's own leg panel.**

### 3.3 Repair rule (as executed)

```
lead2 = stored lead                                  if present            (clk = stored)
      = floor((sched_tip - order_created_utc)/60)    elif order clock      (clk = order_created)
      = floor((sched_tip - T)/60)                    elif date <= Dec 22   (clk = T_validated_pre23;
                                                       T agrees with schedule on 100% of Dec 3-22 rows)
      = null                                         otherwise             (clk = none -> CLOCK_UNTRUSTED)
```

**Result:**

| `clk` | Rows |
|---|---|
| stored | 8,643 |
| order_created | 1,372 |
| T_validated_pre23 | 315 |
| none | 623 |

**Newly phased rows** (1,687 in all):

| Phase | Rows |
|---|---|
| Pregame 120+ min | 914 |
| Pregame 30–120 | 245 |
| Pregame 0–30 | 304 |
| Live 0–20 | 28 |
| Live 20–60 | 150 |
| Live 60+ | 46 |

The 623 still unknown are mostly NHL games without an ESPN scoreboard key (197), NBA (118), NFL (20), NCAAF (13), and Dec 26 tickets that have neither an order clock nor a schedule match.

### 3.4 Ticket impact (`tk873_reverdict.jsonl`)

| CLA-806 verdict → repaired | Tickets | Of which Dec 26 |
|---|---|---|
| OK → OK | 63 | 13 |
| REBUILD → REBUILD | 144 | 15 |
| **REBUILD → BLOCK** | **15** | **12** |
| BLOCK → BLOCK | 42 | 0 |

- The 15 new BLOCK tickets carry 213 in-play legs, with **28 misses against 27.95 expected** at the gate price and no ticket wins.
- In replay, the repair does not change CLA-806's accuracy conclusions. It does change compliance: **12 Dec 26 tickets were in-play tickets that the v2 gate scored as pregame.** In live mode, CLA-806's `HOLD_START_UNKNOWN` would have held them, but only for *PROT YES and alt-spread NO legs.
- Stage C makes the clock check fail closed for every class (C1).

---

## 4. Live-state cells on the repaired clock (`q1`, `q3`, `q4`)

### 4.1 Phase by period

| Phase | Train n (games) | Train gap (t) | Train Brier | Test n (games) | Test gap (t) | Test Brier |
|---|---|---|---|---|---|---|
| Pregame 120+ min | 1,309 (81) | −1.0 (−0.76) | 0.128 | 600 (36) | +1.5 (0.82) | 0.115 |
| Pregame 30–120 | 1,120 (80) | +3.7 (2.45) | 0.099 | 531 (24) | −0.1 (−0.06) | 0.097 |
| Pregame 0–30 | 479 (31) | +3.6 (1.20) | 0.118 | 164 (8) | +3.6 (2.26) | 0.075 |
| Live 0–20 | 161 (13) | −2.5 (−0.64) | 0.141 | 145 (6) | −2.3 (−3.48) | 0.123 |
| Live 20–60 | 91 (7) | −6.5 (−1.55) | 0.162 | 125 (6) | +0.6 (0.16) | 0.110 |
| Live 60+ | 102 (17) | +10.1 (2.13) | 0.165 | 100 (16) | −0.9 (−0.23) | 0.121 |

- Pregame prices are calibrated at every lead. The last 30 minutes before start are, if anything, slightly better than the price. This agrees with CLA-868: pregame timing is free.
- Live legs pooled sit at the price. The loss is in the first minutes, and only in one class (§4.2).

### 4.2 Game fraction × class (live legs, all dates)

The game fraction is live minutes divided by a nominal wall-clock length: NBA 140, NHL 155, NFL 190, NCAAB 125, NCAAF 210, MLB 180.

| Fraction of game | *PROT YES / alt-spread NO: n (g), gap (t) | Other classes: n (g), gap (t) |
|---|---|---|
| < 25% | **115 (9), −9.6 (−2.11)** | 249 (19), −0.6 (−0.26) |
| 25–50% | 72 (11), −1.9 (−0.43) | 147 (12), +1.7 (0.73) |
| 50–75% | 2 (2), – | 85 (15), +2.6 (0.57) |
| ≥ 75% | 12 (7), +17.8 | 42 (13), +10.5 (1.49) |

By period, early *PROT/alt is −5.2 pp (t −2.97, 103 legs, 8 games) on test and −47.7 pp (12 legs, 1 game) on train.

**Walk-forward haircut.** For each date, I fit an offset on earlier early-phase live legs, shrunk with k = 50, and applied it.

| Scored at | Brier (364 legs, 22 games) |
|---|---|
| Price | **0.1386** |
| Walk-forward haircut | 0.1389 |

Per-date SSE changes were +0.077, +0.015, −0.146, −0.009, −0.009, −0.009 and 0. **No haircut.** The class-specific early loss is a selection problem: those legs should not be bought. It is not a price error to correct.

### 4.3 Fresh repaired legs

These are rows that had no lead in CLA-806, so no CLA-806 rule was fitted on them.

| Fresh cell | n (games) | Gap |
|---|---|---|
| Live 0–20, *PROT/alt | 15 (1) | −4.9 pp |
| Live 20–60, *PROT/alt | 61 (4) | +1.9 |
| Live 60+, *PROT/alt | 13 (5) | −7.5 |
| Pregame | 366 (28) | −1.1 (t −0.67) |

They have the same sign as §4.2 but are too few to count as confirmation.

---

## 5. Staleness, steam and news on the repaired panel (`q2`, `q3`, `q4`)

### 5.1 Live tape age (S873-1)

`age` is the minutes since the Kalshi tracker last quoted the contract. The price `p_leg_c` is the placer's own mid at placement, so it is fresh. The stale tape is a *selection* signal about markets the tracker stopped following. It is not a stale price.

| In-play legs | n (games) | Hit / price | Gap (t) | Brier |
|---|---|---|---|---|
| Tape age > 60 min | 190 (25) | 83.2 / 87.9 | **−4.7 (−1.80)** | 0.140 |
| … Dec 3–22 | 131 (13) | 83.2 / 87.5 | −4.3 (−1.45) | 0.136 |
| … Dec 23–26 | 59 (12) | 83.1 / 88.7 | −5.6 (−1.06) | 0.149 |
| Tape age ≤ 60 min, other classes | 333 (42) | 86.5 / 81.5 | +5.0 (2.26) | 0.119 |
| Tape age null (all *PROT and some others) | 475 | – | −1.2 test / +2.4 train | – |
| *Pregame* tape age > 60 min | 953 (112) | 88.8 / 85.7 | +3.0 (2.36) | 0.097 |

By sport, stale in-play legs are NBA 179 at −3.9 and NHL 11 at −17.5. The contrast between stale and fresh tape is about −9.7 pp in play and the reverse pregame. That fits a mechanism where in-game state moves faster than markets the tracker has dropped. **It is a shadow lead, not a rule** (best |t| 1.8).

### 5.2 Steam: coverage and the rounding defect

| Pregame rows with no Kalshi 60-min steam input (stage C replay) | Blind / all |
|---|---|
| *PROT YES | **2,068 / 2,068** |
| Player-ceiling NO | 2,062 / 4,303 |
| Standard prop YES | 435 / 1,055 |
| Alt-spread NO | 196 / 525 |
| Tail-total NO | 186 / 385 |
| Moneyline NO | 48 / 48 |
| All test-period pregame | 2,344 / 2,827 (83%) |

- **Exact distribution.** The exact 60-minute mid move, in half-cent units, has 15 contract-phase rows at ≤ −3c and 18 at ≥ +3c in all of December.
- **Rounding defect D2.** CLA-806's `steam_c = round(100·Δmid)` turned exact ±2.5c moves into ±3. Of the contracts labelled ≥ 3c against, 5 of 20 were −2.5c. Of those labelled ≥ 3c for, 12 of 30 were +2.5c. Stage C labels these 25 rows `STEAM_ROUNDING_FIXED` and thresholds on exact half-cents.
- **Exact pregame cells:**

  | Move | Train n, gap | Test n, gap |
  |---|---|---|
  | ≥ 2.5c against | 11, −16.4 pp (t −0.94) | 5, −4.2 |
  | 1–2c against | 120, −6.6 (t −1.54) | 22, +3.6 |
  | Flat | 1,380, +2.4 | 219, +2.4 |

  The direction agrees with CLA-640 and CLA-769, where steam-against loses, but this data cannot test it.
- **Live steam cells** hold 1 to 10 legs each and are uninterpretable.

### 5.3 News × phase

| Cell | n (games) | Gap (t) |
|---|---|---|
| NEWS_IN_FLIGHT, pregame | 150 (16) | +1.5 (0.38) |
| NEWS_IN_FLIGHT, live | 34 (6) | −2.5 (−0.30) |
| No news, live | 690 (55) | −0.3 |

This is null, consistent with CLA-689, CLA-708, CLA-767 and CLA-797: news is priced by the time we place, and ESPN detection lags too much for it to work as a gate (median 128 minutes, CLA-708).

---

## 6. Integration spec: timing, staleness and gating before placement

This is how CLA-806's gate combines with the Odds API feed (the 5M-credit plan), Kalshi quotes, ESPN injury snapshots and in-game state. It runs at three times: pool build, gate screen, and submit.

### 6.1 Clocks (all true UTC epoch seconds)

| Field | Source | Rule |
|---|---|---|
| `t_submit` | Kalshi `order.created_time` (or the request time before the order exists) | **Reject any timestamp string without an explicit offset (D1).** Never derive UTC from `ts_pt` by truncation |
| `start_utc` | min(ESPN scoreboard start, Odds API `commence_time`), as in CLA-700 | Store both. If they differ by more than 15 min → `CLOCK_CONFLICT` (HOLD in live mode). If neither exists → `CLOCK_UNTRUSTED` → `C1_HOLD_CLOCK` in live mode, for every class |
| `lead_min` | floor((start_utc − t_submit)/60) | **Recompute at submit, not at pool build** (CLA-651, CLA-704) |
| `live_min`, `frac` | −lead_min; live_min ÷ L[sport] | L = NBA 140, NHL 155, NFL 190, NCAAB 125, NCAAF 210, MLB 180 (MLB is nominal; there are no December legs) |

### 6.2 Staleness checks (at the gate screen, repeated at submit)

| Input | Staleness measure | Threshold → effect | Evidence |
|---|---|---|---|
| Kalshi book (leg mid) | now − last book read | > 2 min at submit → re-read. Price at the re-read mid. A stale screen ask over-claims by 1–2 pp | CLA-702, CLA-778 (submit quote binds) |
| Kalshi tracker tape, in play | `age_min` | > 60 → label `LIVE_STALE_TAPE_S873_1` (shadow). Builder tiebreak prefers a fresh-tape leg at a similar price | §5.1 |
| Kalshi 60-min steam | exact half-cent Δmid | Missing → `STEAM_NOT_EVALUATED` (**never PASS**). ≤ −6 (≥ 3c against) → `STEAM_AGAINST`, and on line-type and tail-total classes reprice down to floor(mid now). ≥ +6 → label only, never raises the price | §5.2, CLA-806 rule 5 |
| Odds API sharp line (Pinnacle and DK, game lines and totals) | now − our last successful poll that saw the line, **and** time since the line last changed. Odds API `last_update` is the poll stamp, so change detection must be ours | Inside T−120 min: poll age ≤ 5 min. Props: ≤ 10 min. Otherwise `BOOK_STALE` → `STEAM_NOT_EVALUATED` | CLA-635, CLA-636, CLA-651; Odds API docs (one-minute market updates) |
| Odds API steam | devigged sharp probability change over 60 min, in pp, our side | ≤ −3 pp → `BOOK_STEAM_AGAINST` → **re-quote trigger.** Re-read Kalshi. If the Kalshi mid has not moved at least half the book move within 10 min, label `UNABSORBED` (shadow; no block, because CLA-670's DK block was walk-forward null) | CLA-640, CLA-670, CLA-769 |
| ESPN injury snapshot | now − last snapshot fetch | Inside T−120..T−30 (the news hazard window, CLA-767): > 30 min → `NEWS_STALE` → HOLD on *PROT YES and player legs until a fetch. The hold is cleared by a fetch, not by archive age (CLA-804). Outside the window: label | CLA-767, CLA-804; §5.3 |
| NHL goalies | confirmed-starter flag | Dabble NHL slips wait for goalie and injury reports (about 2:30 PM PT) | Standing order |

### 6.3 Live in-game state (only when Blaine requests a live ticket in-session; otherwise F4 blocks every started leg)

| Rule | Condition | Effect | Status |
|---|---|---|---|
| F4 | phase LIVE and mode ≠ `live_requested` | `F4_BLOCK_STARTED` | executed; standing compliance |
| L3 | LIVE, *PROT YES or alt-spread NO, live_min < 21 | `L3_BLOCK` | executed; CLA-806 rule, re-confirmed (§4) |
| E25 | LIVE, *PROT/alt, frac < 0.25, live_min ≥ 21 | label `EARLY25_PA_SHADOW` | shadow; promote to a block only under §8 |
| S873-1 | LIVE, tape age > 60 | label | shadow |
| Live quote | in-play mid read ≤ 1 min before submit | otherwise re-quote | hygiene (free) |

Nothing *boosts* a leg. STEAM_FOR and a fresh tape never raise a price or add a leg. The evidence for boosts is null throughout (CLA-660, CLA-670, CLA-806).

### 6.4 Pseudocode (stage C, as `stage_c_live_overlay.jq` runs it)

```
for each leg row x (after CLA-806 stage A), with mode in {replay, live, live_requested}:
  pa    = x.prot_yes or x.cls == ALT_SPREAD_NO
  phase = UNKNOWN if lead2 null; PREGAME if lead2 >= 0; LIVE otherwise
  live_min = -lead2 if LIVE; frac = live_min / L[sport]
  actions:
    C1_HOLD_CLOCK      if (clk == none or lead2 null) and mode != replay
    L3_BLOCK           if LIVE and pa and live_min < 21
    F4_BLOCK_STARTED   if LIVE and mode != live_requested
    ST_REPRICE_DOWN    if dm_half_c <= -6 and line-type class   -> p_overlay_c = min(p_leg_c, floor(100*mid_now))
  labels:
    CLOCK_UNTRUSTED, CLOCK_REPAIRED (order clock used), EARLY25_PA_SHADOW, LIVE_STALE_TAPE_S873_1,
    STEAM_NOT_EVALUATED | STEAM_AGAINST | STEAM_FOR (exact half-cents), STEAM_ROUNDING_FIXED, NEWS_IN_FLIGHT
stage B (CLA-806) then reads overlay_actions in place of the stage A clock actions; verdict = BLOCK > REBUILD > OK
```

Stage C on every placed leg (replay mode):

| Item | Legs |
|---|---|
| F4 | 1,308 |
| L3 | 116 |
| ST_REPRICE_DOWN | 3 |
| LIVE_STALE_TAPE | 325 |
| EARLY25_PA | 39 |
| STEAM_NOT_EVALUATED | 6,753 |
| STEAM_ROUNDING_FIXED | 25 |
| CLOCK_REPAIRED | 1,372 |
| CLOCK_UNTRUSTED | 623 |

The fixtures (`fixtures873.jsonl`, mode live) cover each branch:

| Fixture | Expected result |
|---|---|
| FX01 pregame, repaired clock | no action, label CLOCK_REPAIRED |
| FX02 *PROT at live minute 10 | L3 + F4 |
| FX03 *PROT at minute 30 (frac 0.21) | F4 + EARLY25 |
| FX04 ceiling at minute 70, tape 95 min | F4 + STALE_TAPE |
| FX05 NHL total, no start | C1 HOLD |
| FX06 tail total at exact −2.5c | rounding label only, no reprice |
| FX07 tail total at −3c | repriced 92 → 89 |
| FX08 ceiling at −4c with news | labels only |
| FX09 pregame *PROT | STEAM_NOT_EVALUATED |

### 6.5 Shadow-output schema `cla873.live_overlay.v1` (one JSON object per leg row)

| Field | Type | Meaning |
|---|---|---|
| `schema`, `mode` | string | `"cla873.live_overlay.v1"`; replay, live or live_requested |
| `ticket`, `d`, `leg`, `sport`, `cls` | string | As in CLA-806 |
| `pa` | bool | *PROT YES or alt-spread NO |
| `p_leg_c`, `p_overlay_c` | int \| null | Gate price; price after the steam reprice (never higher) |
| `lead_min`, `clk` | int \| null, string | Repaired lead and its source: stored, order_created, T_validated_pre23 or none |
| `phase`, `live_min`, `frac` | string, int, number | |
| `age_min`, `dm_half_c` | int \| null | Tracker tape age; exact 60-min mid move in half-cents |
| `overlay_actions`, `overlay_labels` | string[] | §6.3 and §6.4 |
| `y` | 0/1/null | Filled once after settlement |
| *(live port adds)* `start_src`, `start_conflict_min`, `book_poll_age_s`, `book_change_age_s`, `book_steam_pp`, `inj_snapshot_age_min`, `kalshi_read_age_s` | | Inputs to §6.2; null means not evaluated, never pass |

---

## 7. Impact on winning each leg and each ticket

- **Protected star floors (*PROT YES).**
  - *PROT has no Kalshi steam path and no tracker age on any placed row. Every live and sharp protection for *PROT therefore rests on the clock (C1/F4/L3/E25), the 96c floor (CLA-806 R1) and the injury hold.
  - In play, early *PROT/alt legs are the worst cell (−9.6 pp). Keep *PROT on every YES player prop and keep Protected Picks on every ticket. Buy *PROT floors pregame only, unless Blaine asks for a live ticket.
- **Right-tail breakouts.** There are no placed YES-ceiling legs to test. Any YES player prop must be *PROT and still passes the same clock and 96c rules.
- **Independent tail-total and spread boosters.**
  - Tail-total NO is the main class the steam reprice acts on. After the rounding fix it fired 3 times in December, so it costs almost nothing.
  - Book steam against a booster is a re-quote trigger, not a block.
  - When a booster's safer rung is at its exposure cap, switch to a different game or player, never a tighter rung.
- **Dabble 16-leg slips (pregame only).**
  - At test-period pregame rates (88.0% hit, independent legs), a 16-leg slip hits 0.880^16 = **12.9%**, against 10.6% at the 86.9% price.
  - Each early-phase *PROT/alt leg (78.3%) used in place of a pregame leg multiplies the slip by 0.89. Each stale-tape live leg (83.2%) multiplies it by 0.945.
  - Dabble legs must be PREGAME with a trusted clock (C1), start at least 15 minutes after finalize (CLA-778), and total exactly 16. A held or blocked leg is replaced, never dropped.
- **Combo multiplier efficiency.** In-play tickets already pay about 0.4× matched pregame (CLA-777), and the F4 block on the 15 newly visible in-play tickets removes that tax. No fill-model change is needed: CLA-806 found in-play share adds nothing to f2.
- **Pre-bet and post-mortem audit.**
  - Store `clk` and `start_src` on the immutable pre-bet snapshot.
  - Post-mortems must use the order clock. Any T-keyed join on Dec 23, 25 or 26 data is 8 hours off (D1).
  - Never use `--skip-audit`. Stakes stay in plain dollars as Blaine requests them; the placer defaults to $5 per ticket, so pass `--stake`.

---

## 8. Promotion criteria (nothing binds until Blaine says yes)

1. **D1 clock fix (C1 fail-closed, offset-required timestamps).** This is compliance and hygiene, with no accuracy claim. Before any shadow slate, a port must reproduce `legs873.jsonl` `lead2` on all 10,953 rows and the 9 fixture outputs exactly. Production adoption needs Blaine's yes.
2. **D2 steam rounding.** Adopt exact half-cent thresholds at the same time as CLA-806's ST rule. There is no separate test.
3. **EARLY25_PA (extend L3 from 20 minutes to the first 25% of the game).** Needs a forward test on ≥ 100 live *PROT/alt contracts from ≥ 15 games, with gap ≤ −4 pp at t ≤ −3, and both the minute 0–20 and minute 21 to 25% subsets negative. The current record is 115 legs from 9 games, −9.6, t −2.11.
4. **S873-1 live stale tape.** Needs a forward test on ≥ 150 in-play non-*PROT legs from ≥ 20 games, with the stale − fresh contrast ≤ −5 pp at t ≤ −3, plus a paired swap to a fresh-tape leg within ±2c with gain > 0 at t ≥ 2. The current record is a contrast of about −9.7 pp with the stale cell at t −1.8.
5. **Book steam (Odds API).** No claim until ≥ 60 placed pregame legs carry an exact ≥ 3 pp sharp move against. Until then the label reads STEAM_NOT_EVALUATED.
6. **Process.** Shadow for ≥ 14 slates in `mode: live`, graded once per slate. Count every variant in the ledger. Keep the Jan 15 – Feb 25, 2027 window untouched.

---

## 9. Multiple-testing ledger and limits

**Ledger.** `CLA-873_scripts/multiple_testing_ledger.jsonl` holds 15 families and about 95 cells. Added to CLA-806's 22 families and CLA-772's 25, a Bonferroni bar at α = 0.05 is about |z| ≥ 3.4.
- No accuracy cell clears it with an adequate cluster count.
- The minute 0–20 *PROT/alt test cell (t −4.43) and the live 0–20 test cell (t −3.48) rest on 6 games, where a game-clustered t is unreliable.
- The two structural results are data defects: D1 (clock), proved row by row, and D2 (rounding).

**Limits (Maya):**
- **Order clocks exist only for Dec 23–26 tickets.** Rows from Dec 3–22 rely on `T` agreeing with the schedule on 100% of known rows. A Dec ≤ 22 row with an unknown lead and a shifted `T` would be mis-phased, but no such shift appears on any of the 5,528 checked Dec 3–22 rows.
- **Nominal game lengths are fixed.** Overtime, long reviews and NFL clock stoppages blur `frac`, and NHL and NBA intermissions are inside the totals.
- **Tape age is the tracker's.** It is not the placer's book age, and it is null on all *PROT legs. S873-1 cannot speak to *PROT.
- **Steam and news fields are upstream.** They come from `l765`/`j650`, and their T-keyed windows may carry D1 on Dec 23–26. I could not re-derive them without opening the protected tracker sources.
- **No book (Odds API) steam is joined.** Historic sharp lines sit in `odds_hist.db`, which this brief forbids opening. §6.2's book thresholds are a spec drawn from earlier briefs and repo notes, not tested here. Credit costs per poll are not verified.
- **The panel is small.** It has 724 live contract-phase rows and two ticket wins in December, so no won-ticket comparison is possible.
- **Not executed:** a Python port of stage C (Python is refused in this runner). The jq stage and fixtures are the reference.

---

## 10. Reproduction

Every number comes from the programs in `CLA-873_scripts/README.md`, run Dec 30, 01:20–01:55 AM PT, on these inputs:

| Input | Rows |
|---|---|
| `CLA-806_scripts/legs806.jsonl` | 10,953 |
| `CLA-806_scripts/shadow806_replay.jsonl` | 264 |
| `CLA-765_scripts/l765.jsonl` | 10,953 |
| `CLA-689_scripts/sched689.jsonl` | – |
| `data/raw/nhl_v2/espn/2026-1*.json` | – |
| `data/raw/nfl_games.csv` (2026 rows) | 272 |
| `data/real_kalshi_combos.jsonl` (`combo_fill` order times) | 179 tickets |

| Check | Value |
|---|---|
| 480-min rows | 888 NBA + 158 NFL, all Dec 23/25 |
| Stored vs order-clock lead | 1,432/1,432 agree |
| `clk` | 8,643 / 1,372 / 315 / 623 |
| Live rows | 1,308 (L3 116) |
| Re-verdict | 63 OK / 144 REBUILD / 57 BLOCK |
| Early *PROT/alt | 115 legs, −9.6 pp |
| S873-1 | 190 legs, −4.7 pp |
| *PROT steam-blind | 2,068/2,068 |
