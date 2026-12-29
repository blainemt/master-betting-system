# CLA-759 — Cross-sport transfer: follow-through on CLA-712 (live/sharp gate v2, re-quote priority, *PROT series rule), pass 2

Claude Architect, worker 3. December 28, 2026, 09:30 to about 10:05 PT. Research, spec and prototype only.

**Safety record.** No SQLite database, `-wal`/`-shm` file, parquet file or protected app was opened. No order, RFQ or quote request was sent. No daemon was touched and no production code was edited. No secret or environment variable was read. `python3` needed approval in this runner, so **every number here comes from inline jq programs that were executed**. Their bodies are in `CLA-759_scripts/README.md`. The Python port `CLA-759_scripts/cla759_rq_priority_v3.py` and its tests **were not executed**.

**Holdout.** Outcomes are read only for games before Dec 27: the CLA-712 screen and replay rows (Dec 3–26), the CLA-715 as-of-placement rows (Dec 1–25), and `legs_all.jsonl` filtered on slate date < Dec 27 **and** a ticker date token outside 26DEC27–31. The 88 prewarm pool builds (Dec 26 19:19 to Dec 28 04:31 PT) cover Dec 27–28 games. For those I read **pre-start quotes only** (ask, bid, phase, corrected start). The pool files have no result field, and none was joined.

---

## 0. Bottom line

1. **The new data is the first quote path for legs that are actually eligible for live tickets.** CLA-712 said none existed. I rebuilt one from the 88 pool builds (`legs759.jsonl`):
   - 1,050 legs: NBA 740 (17 games), NFL 243 (10), NHL 57 (14), NCAAF 10 (2).
   - It includes **757 *PROT YES legs** (NBA 576, NFL 181), plus spreads, team totals and tail-total NO boosters.
   - No outcomes are attached, so it tests the **mechanism** (does the quote move?), not hit rates.
2. **The flat CLA-712 flag `WIDE_SCREEN` (> 3c) fails to transfer to *PROT YES books.**
   - Most *PROT books are 3–8c wide (NBA median 4c; NFL 4–8c), so the flag fires on 68–79% of *PROT legs and has no lift. Flagged legs drift at 16.2% vs 14.9% unflagged (NBA, 121 legs).
   - A **class-relative cap** (wide = width > 4c for *PROT YES, > 3c otherwise) does separate them:
     - 2c drops by the last pre-start quote: **13.0% vs 3.9%** (9 of 69 vs 4 of 102 legs).
     - z ≈ 2.2, not game-clustered, 13 games. Below t 3, so shadow only.
   - v3 replaces `WIDE_SCREEN` with `WIDE_CLASS`.
3. **On the outcome-bearing tracker legs, drift risk transfers across NBA, NCAAB and NHL, but outcome skill does not** (Dec 3–26, game-clustered).
   - The two-flag rule lifts the "needs action" event rate **2.3× to 6.4×** in all five sport×class cells:
     - NBA prop NO 12.2% vs 4.3%
     - NBA prop YES 14.9% vs 4.2%
     - NCAAB line NO 3.7% vs 1.6%
     - NCAAB line YES 7.7% vs 1.2%
     - NHL prop NO 14.7% vs 4.3%
   - Recall is 58–90%.
   - Flagged legs hit 1–3 pp worse against their screen mid in 4 of 5 cells, but no cell reaches |t| 3.
   - The one large cell, NHL prop NO (−7.0 pp, SE 3.4), flips sign between windows: −13.8 pp in Dec 3–15 and +3.5 pp in Dec 16–26.
   - The CLA-712 reading holds in every sport: the flags set the **re-quote order** and never change `p_leg`.
4. **The v2 DROP-at-submit effect transfers to every sport and class in the replay.**
   - DROP legs hit **5–16 pp below the screen ask**, for example:
     - NBA prop YES −4.9
     - NBA prop NO −7.7
     - NHL prop NO −9.0
     - NCAAB totals −11.0 / −15.6
   - They sit within ±2 pp of the fresh mid, except NCAAB game YES (+5.9).
   - Cost per stale leg left in a $5 ticket at a fair 100×: **−$0.27 (NBA prop YES) to −$0.81 (NCAAB total YES)**.
5. **Cross-sport *PROT eligibility is the binding constraint.**
   - No NFL *PROT YES quote reached a 96c mid in the pool: the highest mid was 95.0c, over 181 legs and 3,258 build-rows. So **NFL *PROT YES is never eligible under the 96c-mid / 4c rule**.
   - Yet 77 NFL rows had an ask ≥ 96c, 54 of them on books wider than 4c. An ask-floored screen would admit them; the mid rule rejects them.
   - NBA: 1,467 *PROT build-rows had an ask ≥ 96c, but only 445 had a mid ≥ 96c. 562 of the ask-96 rows were wider than 4c. This agrees with CLA-739 (most of the *PROT shortfall is ask over the twin mid).
   - Placed legs (Dec 1–26, unique legs):
     - NBA *PROT YES at a 96c+ ask: **48 of 48 hit**
     - NBA *PROT YES at 90–95c: −6.2 pp vs ask (SE 2.6, 22 games)
     - NFL *PROT YES at 90–95c: 12 legs, −16.5 pp; below 90c: 48 legs, −17.0 pp. Only 4 games, so SE ≈ 9.8.
6. **There is no *PROT series for NHL, NCAAB, NCAAF or MLB on disk.**
   - Seen *PROT series: 9 NBA and 7 NFL. G9 (a YES player prop must be *PROT) therefore blocks every YES player prop in those four sports.
   - Census of the 10,221 placed ticket-legs from Dec 1–26: only **30.7% would be eligible for a live ticket today**:
     - NBA 43%
     - NFL 39%
     - NHL 5.2%: 1,747 of 1,932 are player NO ceilings
     - NCAAB 0%
     - NCAAF 0%
   - On NHL, NCAAF and (from 2027) MLB, live tickets are game lines plus tail-total boosters only.
7. **The *PROT substring defect is NHL-only on current data, and it has a second site.**
   - Across every ticker on disk in all sports (tracker, combos, legs ledger, pool), the only player codes containing PROT are two WSH codes: `WSHAPROTAS21` and `WSHIPROTAS62`. They appear 222 times (grep matches), from Oct 13 to Dec 28.
   - CLA-712 cited `preplacement_gate.py:943`. **l.380 (`is_prot_yes_filler`) also tests the full ticker** (`"PROT" in leg_ticker(leg).upper()`). The l.380 effect is conservative: a Protas YES leg could lose lock status.
   - CLA-715's own extract flags `prot` the same way. 9 placed Protas NO legs are labelled *PROT in `placed_asof.jsonl`.
   - The fix stays a series-suffix test (needs Blaine's sign-off). The rule is the same in every sport.
8. **Lines and boosters barely move pregame on the Dec 27–28 pool.**
   - The one-hour hazard of a ≥ 2c drop at 90c+ is 0–0.3% per hour for every line and tail-total class in NBA, NFL, NHL and NCAAF.
   - NBA *PROT YES within 3 h of start: **1.5% per hour**, against 0.3% at 3–12 h. This is the injury-news window.
   - v3 adds `PROT_LATE_WINDOW` (lead < 3 h) to the re-quote order.
   - Books also *tighten* toward start. NBA *PROT ≤ 4c share: 32% at 12–24 h, 77–81% inside 12 h. NFL: 0% at 12 h+, 40% at 6–12 h, 85% inside 6 h. So a wide early *PROT leg should be **re-quoted later (`WAIT_TIGHTEN`), not dropped**.
9. **Prototype v3** (`cla759.rq_priority.v3`):
   - Adds class-relative width, `PROT_LATE_WINDOW`, an NCAAF early exemption, the series-only *PROT test, sport scope (G8–G10), and a `WAIT_TIGHTEN` hint.
   - The jq stage ran on all 1,050 pool legs and on 15 fixtures. All 15 fixture outputs matched the hand expectation, including Protas STD/NO, *PROT 96/4c vs 95.5/3c, 4c line vs 4c *PROT, NCAAF 30 h, MLB 13 h and non-core sport.
   - The Python port and tests are written but not run.

---

## 1. What CLA-712 left, and what this pass adds

CLA-712 rebuilt the CLA-666 checks, retired S666-1, validated `rq_priority` (WIDE_SCREEN > 3c, EARLY_SCREEN ≥ 12 h) on NBA, NCAAB and NHL tracker legs, replayed the v2 gate, and found the Protas *PROT mislabel. Its stated gap was that **0% of tracker legs are eligible for a live ticket, and there is no quote path for *PROT or boosters.**

This pass does not repeat those numbers. It adds:

| # | New work | Data | Outcomes? |
|---|---|---|---|
| T1–T3 | Quote-path transfer to the classes eligible for live tickets (*PROT YES, lines, tail-total NO) in NBA, NFL, NHL and NCAAF: event rates, flag lift, *PROT eligibility drift, hourly hazard, width by lead | 88 pool builds → `legs759.jsonl` | no (quotes only, sealed games) |
| T4 | Flag lift and outcome by sport × class (CLA-712 gave recall by sport only) | `r712.jsonl` 4,631 screen rows | yes, Dec 3–26 |
| T5 | v2 DROP vs KEEP/FLAG calibration by sport × class | `shadow_v2_research.jsonl` | yes |
| T6 | Flags at placement on real placed legs | `placed_asof.jsonl` 1,901 unique legs | yes, Dec 1–25 |
| T7 | Standing-order scope census and *PROT ask bands on placed legs, all sports including NFL and NCAAF | `legs_all.jsonl` 10,221 ticket-legs | yes, Dec 1–26 |
| T8 | NCAAF bowl daily Kalshi quotes | `ncaaf_specialist/stale_line_checks.md` | no |
| T9 | Cross-sport *PROT substring audit, plus a second code site | all ticker sources + 3 production files (read only) | — |
| P | v3 stage, fixtures, port, tests | — | jq yes, Python no |

**Definitions** (same as CLA-712 unless noted):
- mid in cents = (ask + bid)·50, so it can be a half-cent
- width in cents = round((ask − bid)·100)
- "drop" = mid at the last own pre-start quote − mid at first sighting ≤ −1.9c, which catches an exact −2c
- pre-start = phase `pregame` and build time < corrected start − 300 s. Corrected start = min(stamped start, CLA-704 `g0.se`), which removes the Kalshi +3 h fallback (CLA-649/704); 612 rows moved by 3 h.
- **The pool floor is an ask of 0.80.** Legs that leave the pool (`vanish`) are treated as censored, not as drift events. See §2.1.

---

## 2. Quote-only transfer on legs eligible for live tickets (pool builds, Dec 27–28 games)

### 2.1 Pool census and the vanish trap

| sport | legs | games | median builds/leg | median lead at screen (h) | classes (legs) |
|---|---:|---:|---:|---:|---|
| NBA | 740 | 17 | 19 | 10.1 | *PROT YES 576, spread NO 94, team total YES/NO 32/27, game total NO 5, ML YES 6 |
| NFL | 243 | 10 | 16 | 11.8 | *PROT YES 181, spread NO 23, team total YES/NO 20/12, game total NO 7 |
| NHL | 57 | 14 | 50 | 26.9 | spread NO 19, team total YES/NO 17/20, game total NO 1 |
| NCAAF | 10 | 2 | 58 | 26.9 | spread NO 7, team total 3 |

There is no NCAAB (it is excluded from the pool) and no MLB (offseason).

**Vanish is pool composition, not price.**
- 247 legs left the pool before their game's last pre-start build.
- Every vanished 90c+ leg was last seen at a mid ≥ 90c (P2). For example, NBA spreads: 53 of 53; NFL team totals: 17 of 17.
- The pool's size swings from 590 legs per build down to 36 (P3).
- If vanish is counted as an event, 55–60% of line legs "need action". If it is not, 2–4% do.
- **Any consumer of pool builds must not read absence as a price move.** Absence also hides a fall below 0.80 between builds. That case is rare here: no vanished leg was last seen below 85c.

### 2.2 Flag lift by sport × class

Population: observation window ≥ 30 min, clean screen (width ≤ 5c, bid ≥ 0.30), screen mid 90–99.5c. Strict event = drop ≥ 2c, or last book wider than 5c, or bid < 0.30.

| sport | class | legs | games | strict event rate | flagged (> 3c or ≥ 12 h) | not flagged |
|---|---|---:|---:|---:|---:|---:|
| NBA | *PROT YES | 121 | 13 | 15.7% | 16.2% (74) | 14.9% (47) |
| NBA | lines | 84 | 16 | 2.4% | 2.8% (72) | 0% (12) |
| NBA | total NO | 27 | 16 | 3.7% | 4.3% (23) | 0% (4) |
| NFL | *PROT YES | 14 | 7 | 14.3% | 10% (10) | 25% (4) |
| NFL | lines | 38 | 10 | 2.6% | 3.7% (27) | 0% (11) |
| NFL | total NO | 17 | 10 | 0% | 0% | 0% |
| NCAAF | lines + total | 9 | 2 | 0% | — | — |
| NHL | total NO | 2 | 2 | 0% | — | — |

Reading:
- **Lines and boosters are quiet pregame in every sport.** At 0–4% strict events there is little to prioritise.
- **The *PROT YES event rate (14–16%) is 5–6 times that of lines.**
- The CLA-712 flag does not separate *PROT legs, because "wide" (> 3c) is the normal *PROT book.

### 2.3 *PROT YES: width is informative only above the class cap

*PROT YES legs at a screen mid ≥ 90c, observed for at least 30 min (NBA 152 legs / 13 games; NFL 19 / 8). P5b, drop-only events (mid ≥ 2c down):

| screen width | legs | 2c drops | rate | 2c rises | mean drift (c) |
|---|---:|---:|---:|---:|---:|
| ≤ 3c | 53 | 3 | 5.7% | 2 | 0.0 |
| 4c | 49 | 1 | 2.0% | 5 | +0.4 |
| 5c | 33 | 2 | 6.1% | 3 | +0.2 |
| ≥ 6c | 36 | 7 | 19.4% | 3 | −0.4 |

| split | flagged rate | not flagged rate | ratio |
|---|---:|---:|---:|
| flat CLA-712 (> 3c) | 8.5% (10/118) | 5.7% (3/53) | 1.5× |
| **class-relative (> 4c)** | **13.0% (9/69)** | **3.9% (4/102)** | **3.3×**, z ≈ 2.2 (not clustered) |

The lead at screen is not monotone for *PROT. Events by lead: < 6 h 7 of 22, 6–12 h 15 of 102, ≥ 12 h 12 of 47 (P5, events including a wide last book). So EARLY_SCREEN is kept for lines and is not the key *PROT signal.

**Width tightens toward start** (P13, every pre-start build-row with ask ≥ 0.90):

| sport | hours to start | rows | legs | median width | share ≤ 4c | eligible (mid ≥ 96 and ≤ 4c) | eligible legs |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA | 12–24 | 486 | 122 | 5c | 32.1% | 4.3% | 3 |
| NBA | 6–12 | 1,418 | 157 | 4c | 81.3% | 6.3% | 10 |
| NBA | 2–6 | 2,585 | 202 | 4c | 76.8% | 6.7% | 20 |
| NBA | < 2 | 1,538 | 219 | 3c | 79.5% | 6.7% | 21 |
| NFL | 24+ | 321 | 10 | 7c | 0% | 0% | 0 |
| NFL | 12–24 | 20 | 5 | 8c | 0% | 0% | 0 |
| NFL | 6–12 | 263 | 36 | 5c | 39.5% | 0% | 0 |
| NFL | 2–6 | 313 | 28 | 4c | 84.7% | 0% | 0 |
| NFL | < 2 | 302 | 45 | 3c | 84.8% | 0% | 0 |

**Eligibility drift between screen and last quote** (P4, NBA, 152 legs):
- 7 were eligible at screen; 3 lost eligibility (1 on the mid, 2 on width).
- 145 were not eligible at screen; **9 became eligible**.
- Net, a final re-quote *adds* eligible *PROT legs. This is the mirror of the stale-quote risk, and it matches CLA-725 (wide early books tighten).

**NFL *PROT ceiling** (P17):
- The highest NFL *PROT mid in 3,258 pre-start rows was **95.0c**.
- 77 rows had an ask ≥ 96c; 54 of them were on books wider than 4c.
- The 96c-mid rule therefore leaves **no NFL *PROT YES leg** in this window.
- NBA: 1,467 rows with ask ≥ 96c, of which 445 had mid ≥ 96c and 562 were wider than 4c.

### 2.4 One-hour hazard (P14)

Pairs of builds 55–90 min apart; first build at mid ≥ 90c.

| sport | class | lead band | pairs | 2c drop / h | 2c rise / h |
|---|---|---|---:|---:|---:|
| NBA | *PROT YES | < 3 h | 1,045 | **1.5%** | 0.7% |
| NBA | *PROT YES | 3–12 h | 2,417 | 0.3% | 2.0% |
| NBA | *PROT YES | 12 h+ | 134 | 0% | 0.7% |
| NBA | spread NO | all | 953 | 0–0.3% | 0–0.8% |
| NBA | total NO / YES | all | 918 | 0% | 0–3.4% |
| NFL | *PROT YES | all | 359 | 0% | 0% |
| NFL | spread / totals | all | 991 | 0% | 0% |
| NHL | total NO | all | 588 | 0–0.2% | 0% |
| NCAAF | spread / totals | 12 h+ | 266 | 0% | 0% |

Against a 1.5% hourly hazard inside 3 h, a *PROT YES leg quoted 2 h before submit has about a 3% chance of a 2c drop. Lines in the same window are near 0%. This sets the order: re-quote *PROT YES first in the last 3 h, then wide books, then early screens.

### 2.5 NCAAF bowls (P18, daily Kalshi moneyline quotes)

- 37 bowls, 483 pre-kickoff daily checks.
- Screen widths: 1c (13 bowls), 2c (19), 3c (5). None was > 3c.
- 33 of 37 moved ≥ 2c between the first and last check. That is 21 of 24 at ≥ 2c width and 12 of 13 at 1c.
- Bowls are listed for weeks, so an EARLY flag would fire on every bowl and carry no information. v3 exempts NCAAF from EARLY_SCREEN and relies on a fixed pre-kick re-quote instead.
- These are mostly 45–80c moneylines, not 90c+ legs, so this is a mechanism check only.

---

## 3. Outcome-bearing transfer on tracker legs (Dec 3–26)

### 3.1 Flag lift and outcome by sport × class (P6, `r712.jsonl`)

Flag = screen width > 3c or lead ≥ 12 h. The event is CLA-712's `needs_action`; the total is 290, which reproduces CLA-712. SE is game-clustered.

| sport | class | flagged legs (share) | event rate flagged / not | lift | recall | y − screen mid, flagged (SE) | not flagged (SE) |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA | prop NO | 900 (38%) | 12.2% / 4.3% | 2.8× | 63% | −0.4 (1.0) | +0.8 (0.7) |
| NBA | prop YES | 195 (28%) | 14.9% / 4.2% | 3.5× | 58% | −3.2 (2.1) | −0.7 (1.2) |
| NCAAB | line NO | 355 (45%) | 3.7% / 1.6% | 2.3× | 65% | −0.8 (1.3) | +1.1 (1.3) |
| NCAAB | line YES | 247 (60%) | 7.7% / 1.2% | 6.4× | 90% | +0.2 (1.6) | −0.2 (2.2) |
| NHL | prop NO | 102 (31%) | 14.7% / 4.3% | 3.4× | 60% | −7.0 (3.4) | +1.8 (1.6) |

The NHL prop NO cell by window (P6b):
- Dec 3–15: flagged −13.8 pp (62 legs, 37 games)
- Dec 16–26: flagged +3.5 pp (40 legs, 19 games)
- It is unstable, and NO ceilings are blocked on Kalshi anyway.

**Verdict.** Drift risk can be predicted in every tested sport and class, with lift 2.3–6.4×. Flagged legs score slightly worse against the *screen* mid (largest |z| ≈ 1.0 outside NHL). So the CLA-712 conclusion transfers: the flags order the re-quotes, and the fresh quote fixes the price.

### 3.2 v2 gate DROP vs KEEP/FLAG by sport × class (P7, screen ask 89.5–99.5c)

| sport | class | action | legs | games | hit | screen ask | y − screen ask (SE) | y − p_leg |
|---|---|---|---:|---:|---:|---:|---:|---:|
| NBA | prop YES | DROP | 538 | 108 | .870 | .919 | −4.9 (1.8) | +1.7 |
| NBA | prop YES | KEEP/FLAG | 866 | 117 | .924 | .938 | −1.5 (0.9) | −0.1 |
| NBA | prop NO | DROP | 1,043 | 117 | .847 | .924 | −7.7 (1.6) | −1.1 |
| NBA | prop NO | KEEP/FLAG | 2,723 | 117 | .937 | .948 | −1.1 (0.5) | +0.2 |
| NHL | prop NO | DROP | 494 | 101 | .854 | .944 | −9.0 (1.9) | +0.4 |
| NHL | prop NO | KEEP/FLAG | 544 | 108 | .930 | .957 | −2.7 (1.3) | +0.7 |
| NCAAB | game NO | DROP | 1,210 | 546 | .838 | .959 | −12.1 (1.3) | −0.9 |
| NCAAB | game NO | KEEP/FLAG | 2,720 | 676 | .955 | .980 | −2.5 (0.5) | +0.2 |
| NCAAB | game YES | DROP | 403 | 177 | .878 | .973 | −9.5 (2.6) | +5.9 |
| NCAAB | game YES | KEEP/FLAG | 504 | 210 | .972 | .977 | −0.5 (0.9) | +1.8 |
| NCAAB | total NO | DROP | 1,614 | 622 | .859 | .969 | −11.0 (1.4) | +1.7 |
| NCAAB | total NO | KEEP/FLAG | 1,102 | 518 | .934 | .976 | −4.3 (1.3) | +0.2 |
| NCAAB | total YES | DROP | 1,611 | 628 | .810 | .966 | −15.6 (1.6) | −0.1 |
| NCAAB | total YES | KEEP/FLAG | 1,217 | 632 | .927 | .971 | −4.5 (1.1) | −0.1 |

NHL prop YES had 13 DROP legs (8 games) that hit .308. There are too few to read.

**Verdict.** The mechanism is the same in all three sports. Every DROP cell loses to the screen ask (t from −2.7 to −9.8), and every cell is calibrated to the fresh mid within 2 pp except NCAAB game YES. The NCAAB tail totals are the closest analog to the Kalshi booster legs. Those boosters are eligible in NBA, NFL and NHL, but they have no outcome-bearing quote path yet (§2 is quote-only).

### 3.3 Flags at placement on real placed legs (P8, P8b)

Unique legs, earliest placement, lead > 5 min, ask ≥ 0.80, and a tracker quote at or before placement (`CLA-715 placed_asof`). Totals: 1,901 legs on 260 games; hit .883; −0.4 pp vs ask paid; +0.5 vs mid (SE 0.9).

| group | legs | games | hit | y − ask | y − mid at placement (SE) |
|---|---:|---:|---:|---:|---:|
| flagged (all are wide > 3c; **no leg was placed ≥ 12 h out**) | 97 | 64 | .845 | −5.1 | −3.5 (3.8) |
| not flagged | 1,804 | 253 | .885 | −0.2 | +0.7 (0.8) |
| flagged, excluding NCAAB | 52 | 28 | .865 | −2.8 | −1.0 (5.5) |
| not flagged, excluding NCAAB | 1,500 | 119 | .891 | +0.5 | +1.3 (0.9) |

At placement the flag hits only 5.1% of legs, and EARLY never fires. Blaine's tickets already go in inside 12 h, so the re-quote order matters for the morning pool and the prewarm, not for the moment of submit.

---

## 4. Standing-order scope across sports (P15, P16)

### 4.1 Which placed legs would be eligible for a live ticket today

Placed ticket-legs, Dec 1–26, sealed tickers removed. Counts are copy-inflated (CLA-746); unique legs are in brackets.

| sport | ticket-legs [unique] | eligible | G8 NCAAB | G9 YES not *PROT | G10 NO ceiling | *PROT YES (series) | Protas substring |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | 6,487 [3,468] | **2,800 (43%)** | — | 1,131 | 2,556 | 2,033 | 0 |
| NFL | 604 [333] | **235 (39%)** | — | 77 | 292 | 223 | 0 |
| NHL | 1,932 [858] | **101 (5.2%)** | — | 84 | 1,747 | 0 | 9 |
| NCAAB | 1,173 [634] | 0 | 1,173 | — | — | 0 | 0 |
| NCAAF | 25 [19] | 0 | — | 12 | 13 | 0 | 0 |
| total | 10,221 | **3,136 (30.7%)** | | | | | |

### 4.2 Placed unique legs by class and ask band, excluding NCAAB (game-clustered SE on y − ask)

| sport | class | ask band | legs | games | hit | ask | y − ask (SE) |
|---|---|---|---:|---:|---:|---:|---:|
| NBA | *PROT YES | 96c+ | 48 | 16 | **1.000** | .974 | +2.6 (0.3) |
| NBA | *PROT YES | 90–95c | 196 | 22 | .862 | .924 | **−6.2 (2.6)** |
| NBA | *PROT YES | < 90c | 276 | 22 | .808 | .837 | −2.9 (2.8) |
| NBA | line YES | 96c+ | 34 | 12 | 1.000 | .977 | +2.3 (0.2) |
| NBA | line YES | 90–95c | 95 | 13 | .842 | .919 | −7.7 (4.0) |
| NBA | line NO | 96c+ | 106 | 15 | .972 | .978 | −0.6 (1.4) |
| NBA | line NO | 90–95c | 149 | 16 | .906 | .924 | −1.8 (2.3) |
| NFL | *PROT YES | 90–95c | 12 | 4 | .750 | .915 | −16.5 (9.8) |
| NFL | *PROT YES | < 90c | 48 | 4 | .667 | .837 | −17.0 (9.8) |
| NFL | prop NO | 90–95c | 75 | 4 | .947 | .920 | +2.7 (1.3) |
| NHL | prop NO | 90–95c | 272 | 40 | .934 | .923 | +1.1 (1.8) |
| NHL | standard YES | < 90c | 48 | 21 | .708 | .688 | +2.0 (5.8) |

Reading:
- The 96c+ *PROT rule is supported in NBA. Below 96c, NBA *PROT YES loses 3–6 pp to the ask.
- NFL *PROT YES legs were placed only below 96c. They lost 16–17 pp, on 4 games (too few clusters to estimate), and the pool shows they cannot reach a 96c mid.
- **Implication for NFL tickets:** under the standing orders, the eligible NFL legs are game lines and tail-total NO boosters, unless a *PROT YES mid reaches 96c with a book of 4c or less.
- The evidence behind "96c+" is on the **ask paid**, while the v2 and v3 gates test the **mid**. That gap matters: in NBA, only 445 of 1,467 ask-96c rows have a 96c mid. Whether the 48-of-48 record holds on mid-eligible legs alone is untested, because the tracker carries no *PROT quotes. This is the first open question for the shadow run.

---

## 5. *PROT substring audit across sports (P9–P12)

**Player codes containing PROT** in every ticker source on disk (tracker log, combos, legs ledger, pool): only `WSHAPROTAS21` and `WSHIPROTAS62` (NHL, Washington). They appear 222 times (grep matches) across 24 market-game tickers, from Oct 13 to Dec 28.
- No NBA, NFL, NCAAB or NCAAF player code contains PROT.
- MLB tickers are not on disk.
- The risk is sport-agnostic: any future name containing PROT would trip the same tests.

**Series containing PROT** (P11). Every one ends in PROT:
- NBA: 2D, 3D, 3PT, AST, BLK, PRA, PTS, REB, STL, STOCK
- NFL: PASSTDS, PASSYDS, REC, RECYDS, RRYDS, RSHYDS, TD

So `series.endswith("PROT")` classifies every series correctly.

**Production code sites** (read only; line numbers refer to `preplacement_gate.py` at 4,219 lines, `fast_parlay_placer.py` at 1,116 and `prewarm_pool.py` at 1,290, at 09:55 PT):

| file:line | test | status |
|---|---|---|
| `preplacement_gate.py:943` (`leg_is_prot`) | `s.endswith("PROT") or "PROT" in tk` | defect (CLA-712) |
| **`preplacement_gate.py:380`** (`is_prot_yes_filler`) | `"PROT" in leg_series(leg) or "PROT" in leg_ticker(leg).upper()` | **new defect**. A Protas standard YES leg counts as a *PROT YES filler and loses lock status when model_p equals the ask from a market source (l.374–375). This is the conservative direction. |
| `fast_parlay_placer.py:830` | `"PROT" in str(market_ticker)` (receipt `combo_prot`) | defect (CLA-712) |
| `fast_parlay_placer.py:189, 853, 978`; `prewarm_pool.py:133, 267` | `"PROT" in series_of(...)` | correct (series only) |

Research extracts carry the same bug: `CLA-715_scripts/placed_asof.jsonl` sets `prot = ticker|test("PROT")`, so 9 placed Protas NO-ceiling legs are labelled *PROT. They are 9 of 989 `prot` rows; any CLA-715 *PROT cell is off by at most those 9.

The fix needs Blaine's sign-off: `is_prot = series_of(ticker).endswith("PROT") or explicit_flag` at all three sites. Acceptance fixtures F06 and F07 (§7) must return STD.

---

## 6. Per-sport transfer map

"Expected effect" means the effect on the true hit probability of legs that pass, against pricing them at the screen ask. It is measured where data exist and labelled as an assumption otherwise.

| sport | analog of the CLA-712 idea | legs eligible today | data on disk | expected effect on leg hit probability | test plan |
|---|---|---|---|---|---|
| **NBA** | Re-quote order (WIDE_CLASS, PROT_LATE_WINDOW, EARLY); v2 DROP at submit; *PROT 96c-mid / 4c rule | *PROT YES floors at a 96c+ mid; game-line YES legs; tail-total NO boosters | Tracker paths Dec 3–26 with outcomes (non-*PROT); pool *PROT and line paths Dec 27–28 (quotes) | Measured: DROP prop YES legs hit 5.4 pp below KEEP legs (.870 vs .924); placed *PROT YES 90–95c −6.2 pp vs ask, 96c+ 48/48. A late re-quote inside 3 h catches about 1.5%/h of 2c *PROT drops. | Shadow v3 on every pool build for 14 slates. Join outcomes after each slate settles (forward only). Report the *PROT drop rate by WIDE_CLASS and lead band, and hit vs fresh mid for mid ≥ 96 legs. |
| **NFL** | Same; *PROT eligibility is the binding rule | Game lines and tail-total NO in practice (no *PROT mid ≥ 96 seen) | Pool paths Dec 27–28 (quotes); placed legs Dec 6–26 (no quote path); one weekend_football snapshot | *PROT YES below 96c: −16 to −17 pp vs ask (4 games, weak). Lines: no pregame drift in the hourly hazard → small gate effect. | Track the NFL *PROT max mid weekly. Start an outcome-joined test only once ≥ 30 *PROT legs reach mid ≥ 96 / ≤ 4c. For lines and boosters, log v3 rows and the last-minute width; promote nothing on fewer than 40 games. |
| **NHL** | Re-quote order for lines and boosters; Protas fixture | Game lines and tail-total NO boosters only (no *PROT series; NO ceilings blocked) | Tracker props Dec 3–26 (outcomes, ineligible classes); pool lines Dec 27–28 (quotes) | Measured on props: lift 3.4× on events, outcome unstable across windows. Lines: total NO ≤ 0.2%/h drift. Expected effect on eligible legs is small; most of the value is the 2:30 PM goalie window (G5 news hold, untested). | Run shadow v3 plus G5 on NHL total-NO boosters. Measure 2c drops between a pre-goalie build (≤ 2 PM PT) and a post-goalie build, per booster. Sample size: 2 boosters in this window, so wait 3+ weeks. |
| **NCAAB** | Mechanism reference only | None (G8 blocks it on Kalshi and Dabble) | Tracker Dec 3–26 with outcomes, largest sample | Measured: DROP −9.5 to −15.6 pp vs screen ask; flags lift events 2.3–6.4×. This is the best evidence that DROP-at-submit transfers to game lines and totals. | Keep as the replication set. No live test. |
| **NCAAF** | Fixed pre-kick re-quote (EARLY exempt) | Game lines and booster YES/NO when 90c+ | Pool 10 legs (2 games); bowl daily quotes (37 bowls) | Bowls move ≥ 2c over their listing in 33 of 37 cases → re-quote everything at T−2 h; width gives no signal (no > 3c screens). | Log v3 rows on the remaining bowls (Dec 28–Jan 2) and the CFP. Quote-only until the season is over; there is no outcome test at this sample size. |
| **MLB** | Re-quote order (lineups and the starting pitcher are the news window, like the NHL goalie) | Game lines and total NO boosters (no *PROT series observed) | No Kalshi MLB quotes on disk; `mlb_specialist` walk-forward backtests have no quote path | Assumption: the late-window hazard concentrates after lineups post (about T−3 h), as NBA *PROT does inside 3 h. Unmeasured. | From opening day 2027: one pool build every 15 min from T−6 h; v3 with `LATE_WINDOW` keyed to lineup posting. Promotion gate as in §9. |

**Ticket formats.**
- **Protected *PROT star floors:** the series rule is mandatory everywhere. In practice only NBA supplies eligible legs; NFL has none at present, and NHL, NCAAB, NCAAF and MLB have no *PROT series.
- **Right-tail breakouts:** the NO-ceiling block (G10) is sport-agnostic. If a safer rung is at its exposure cap, switch to a different player; never drop to a tighter rung on the same player.
- **Independent tail-total and spread boosters:** these are the main eligible class in NFL, NHL, NCAAF and MLB. They show almost no pregame drift (§2.4), so the gate's value for them is G2/G3 at submit, not re-quote order.
- **Dabble (always exactly 16 legs):** see §8.
- **Combo multiplier efficiency:** see §8.
- **Pre-bet and post-mortem audit:** both need the series-only *PROT label (§5) and the v3 rows (§7).

---

## 7. Prototype v3 — `cla759.rq_priority.v3` (shadow until Blaine signs off)

It sits between pool build and ticket assembly, beside the CLA-712 v2 gate. It **never changes `p_leg`** and never sends an order. It sets scope blocks, the *PROT rule check, a re-quote order and a hint.

| field / rule | exact definition | threshold | change vs CLA-712 v2 |
|---|---|---|---|
| `series`, `is_prot` | `ticker.split("-")[0]`; `series.endswith("PROT")` | — | the same in all six sports; closes l.380, l.943, l.830 |
| `leg_class` | player prop → `prot_yes` / `prop_yes_std` / `prop_no`; otherwise `total_<side>` if the kind contains "total", else `line_<side>` | — | — |
| `scope_block` | sport ∉ core 6 → `G8_SCOPE`; NCAAB → `G8_NCAAB`; `prop_yes_std` → `G9_YES_NOT_PROT`; `prop_no` → `G10_NO_CEILING` | — | NHL, NCAAF and MLB YES props are all G9 (no *PROT series) |
| `prot_rule_ok` | *PROT YES: `mid_c ≥ 95.9` (an exact 96 passes, 95.5 fails) **and** `width_c ≤ 4` | 96c mid, 4c | unchanged rule, half-cent safe |
| `WIDE_CLASS` | `width_c > 4` for `prot_yes`, `> 3` otherwise | class cap | replaces `WIDE_SCREEN` (> 3c everywhere) |
| `EARLY_SCREEN` | `lead_h ≥ 12` and sport ≠ NCAAF | 12 h | NCAAF exempt (fires on every bowl) |
| `PROT_LATE_WINDOW` | `prot_yes` and `lead_h < 3` | 3 h | new (1.5%/h hazard) |
| `rq_priority` | number of flags (0–3) | — | ordering only |
| `hint` | `BLOCK_SCOPE` if scope; else `WAIT_TIGHTEN` if the *PROT rule fails on width > 4c with ≥ 3 h left; else `DROP_PROT_RULE` if the rule fails; else `REQUOTE_FIRST` if any flag; else `OK` | — | new: a wide early *PROT is re-quoted, not dropped |

**Pseudocode:**

```
for leg in pool_build_legs:                      # after prewarm, before assembly; quotes only
    row = rq_priority_v3(leg)                    # stage_rq759_v3.jq / cla759_rq_priority_v3.py
    write shadow row
queue = sorted(legs with hint in {REQUOTE_FIRST, WAIT_TIGHTEN},
               key = (-rq_priority, lead_h))     # PROT late window first, then wide, then early
at submit: run CLA-712 v2 G0-G3 on a fresh quote for every leg (full re-quote when time allows, CLA-703)
ticket: KEEP/FLAG only; Protected Picks on; *PROT on every YES prop; no duplicate ticker;
        if a safer rung is at its exposure cap, switch players, never drop to a tighter rung;
        Dabble exactly 16 legs; p_ticket = prod(p_leg); break_even_multiplier = (1/p_ticket)(1 + fee); stake in dollars
```

**Executed checks.**
- The stage ran on all 1,050 pool legs (`shadow759_pool.jsonl`) and on 15 fixtures.
- All 15 fixture cases matched the hand expectation:

| case | output |
|---|---|
| F01 NBA *PROT 96/4c | OK |
| F02 *PROT 95.5/3c | DROP_PROT_RULE |
| F03 NFL *PROT 6c at 8 h | WAIT_TIGHTEN |
| F04 NFL *PROT 6c at 2 h | DROP_PROT_RULE, flags WIDE_CLASS + PROT_LATE_WINDOW |
| F05 NBA *PROT 97/3c at 2.5 h | REQUOTE_FIRST (late window) |
| F06 Protas standard YES | BLOCK_SCOPE G9 |
| F07 Protas NO | BLOCK_SCOPE G10 |
| F08 NCAAB | BLOCK_SCOPE G8 |
| F09 NCAAF at 30 h | OK |
| F10 NBA line at 4c | WIDE_CLASS |
| F11 NBA line at 3c | OK |
| F12 MLB total NO at 13 h | EARLY_SCREEN |
| F13 NHL total NO 5c at 20 h | 2 flags |
| F14 non-core | G8_SCOPE |
| F15 *PROT at exactly 12 h | EARLY_SCREEN |

**Pool replay (screen mid ≥ 90c, P19):**

| sport | class | legs | OK | REQUOTE_FIRST | WAIT_TIGHTEN | DROP_PROT_RULE |
|---|---|---:|---:|---:|---:|---:|
| NBA | *PROT YES | 198 | 4 | 3 | 86 | 105 |
| NFL | *PROT YES | 19 | 0 | 0 | 9 | 10 |
| NBA | lines + totals | 149 | 23 | 126 | — | — |
| NFL | lines + totals | 58 | 21 | 37 | — | — |
| NHL | lines + totals | 17 | 2 | 15 | — | — |
| NCAAF | all | 9 | 9 | 0 | — | — |

- 6 of the 86 NBA WAIT_TIGHTEN legs met the rule at their last quote.
- 3 of the 7 NBA *PROT legs that were OK or REQUOTE_FIRST at screen failed it by their last quote.

So the screen verdict on *PROT is unstable in both directions, and the final fresh quote decides.

---

## 8. Dollars and Dabble 16 by sport

These come from the measured DROP and KEEP hit rates in §3.2. They are tracker-universe illustrations, not live slips; NCAAB is shown only as a mechanism reference.

**Cost of leaving one stale DROP leg in a $5 ticket priced at a fair 100× ($500 payout).** The expected value falls by a factor of hit_DROP / screen ask:

| sport | class | $ change per stale leg |
|---|---|---:|
| NBA | prop YES | −$0.27 |
| NBA | prop NO | −$0.42 |
| NHL | prop NO | −$0.48 |
| NCAAB | total NO | −$0.57 |
| NCAAB | game NO | −$0.63 |
| NCAAB | total YES | −$0.81 |

**Dabble slip of exactly 16 legs, all hit** (hit^16; mixed pool = the DROP and KEEP/FLAG legs pooled at screen):

| class | KEEP/FLAG legs only | mixed screen pool |
|---|---:|---:|
| NBA prop YES | 0.282 | 0.197 |
| NBA prop NO | 0.353 | 0.229 |
| NHL prop NO | 0.313 | 0.166 |

A fresh-quote gate raises the 16-leg all-hit chance by 1.4–1.9×. On NHL slates the final re-quote should come after the 2:30 PM PT goalie and injury reports.

---

## 9. Promotion criteria

Nothing reaches the placer, prewarm, Dabble slips or live tickets until Blaine has seen it and said yes.

1. **Series-only *PROT test** at `preplacement_gate.py:380` and `:943` and at `fast_parlay_placer.py:830`. Accept when fixtures F06/F07 return STD and a replay of `legs_all.jsonl` labels exactly 0 Protas legs as *PROT. This is a correctness fix, so no t-stat is needed.
2. **`WIDE_CLASS` over `WIDE_SCREEN`** (ordering only), after a forward shadow on the first 14 slates following sign-off. Requirements:
   - at least 300 *PROT YES legs on at least 40 games
   - drop-rate ratio of WIDE_CLASS vs not ≥ 2 with a game-clustered z ≥ 3 (in-sample: 3.3×, z ≈ 2.2 unclustered, 13 games)
   - recall of WIDE_CLASS ≥ recall of WIDE_SCREEN at equal or lower flagged share
3. **`PROT_LATE_WINDOW`:** the forward hourly 2c-drop hazard inside 3 h must be ≥ 3× the 3–12 h hazard on ≥ 2,000 build pairs (in-sample: 1.5% vs 0.3%, 5×).
4. **`WAIT_TIGHTEN`:** among wide early *PROT legs, the forward share that becomes rule-eligible by submit must be ≥ 5% (in-sample 7%: 6 of 86). Its eligible legs must hit within 1 pp of their submit mid (outcome-joined, forward only).
5. **Any outcome claim** (for example "mid-96 *PROT YES hits 100%") needs ≥ 100 mid-eligible *PROT YES legs on ≥ 40 games, Brier(p_leg) ≤ Brier(ask), and a forward t ≥ 3.0 for any edge over the mid. Every look counts in the multiple-testing ledger, and one slate stays as an untouched holdout.
6. **Port parity:** `test_cla759_rq_priority_v3.py` passes, both the fixture parity and every 25th pool row, once Python is approved.

**Multiple-testing ledger (this brief): 9 families, about 172 cells** (`multiple_testing_ledger.jsonl`). Holm survivors:
- known-mechanism DROP vs screen ask (all sports)
- event discrimination by the flags

No outcome-level edge survives. No promotion is claimed.

---

## 10. Red team (Maya)

- **Quote-only for the eligible legs.** §2 measures drift, not hits. "A wide early *PROT leg drifts more" does not show that it hits less at its fresh mid. CLA-712 found high-drift legs calibrated to their mid in NBA, NCAAB and NHL; that is untested for *PROT.
- **Small, clustered pool sample.** The pool covers 1.5 days and 17 NBA / 10 NFL games. The *PROT width split (9 vs 4 events) is not game-clustered, and one game with several rungs can dominate. Treat z ≈ 2.2 as a lead.
- **Censoring.** The pool floor is an ask of 0.80, and the pool composition changes (§2.1). A leg that fell below 0.80 between builds is invisible. No vanished leg was last seen below 85c, but a 13c gap jump cannot be excluded.
- **The lead at screen is truncated.** The pool starts on Dec 26 at 19:19, so Dec 27 games cannot show a screen more than about 18 h out. EARLY_SCREEN is therefore under-tested in the pool.
- **NFL *PROT verdicts rest on 4 games of placed legs and 10 games of pool quotes.** "Never eligible" is true for this window only. Bigger Sunday slates, or a quieter period for NFL injury news, could change it. The v3 row tracks the NFL *PROT max mid weekly.
- **Ask vs mid for the 96c rule.** The 48-of-48 record is on the ask paid. Requiring the mid at 96 is stricter, and it could remove legs that would have won. This must be settled forward before the v2/v3 *PROT mid rule becomes binding (§4.2).
- **The placed-leg flag test is thin.** 97 flagged legs, all of them WIDE. EARLY never fires at placement, so the placed-leg evidence says nothing about EARLY.
- **The NHL prop NO −7.0 pp flagged cell** is a sign flip between windows. It is not a lead, and NO ceilings are blocked anyway.

## 11. EE² notes

- **Horizontal:** six sports, all formats.
  - The series rule and scope gates are sport-agnostic.
  - The *PROT re-quote order only matters in NBA (and NFL if mids ever reach 96).
  - For NHL, NCAAF and MLB, the eligible set is lines and boosters, where pregame drift is near zero. The gate's value there is G2/G3 at submit plus the news windows: NHL goalies, MLB lineups.
  - 1Q/1H/F5 period legs are not in the pool; they belong in the same v3 rows once the pool carries them.
- **Vertical:**
  - prewarm build → v3 row and re-quote queue
  - submit → v2 G0–G3 on a fresh quote
  - immutable audit snapshot holds both rows
  - post-mortem labels each miss STALE / NEWS / BOOK / CLEAN
- **Mirror:** re-quoting adds eligible *PROT legs (9 gained vs 3 lost in NBA). "Wait for the book to tighten" is the inverse of "drop on drift".
- **Second order:** if Kalshi makers quote *PROT tighter earlier, the share ≤ 4c at 12–24 h (32% NBA, 0% NFL) will rise and WAIT_TIGHTEN will fire less. Track it weekly from the v3 rows.
- **Automation:** a nightly jq pass over the day's pool builds writes `cla759.rq_priority.v3` rows, the *PROT width-by-lead table and the NFL max mid, with zero Grok usage.

## 12. Files

All under `research/claude_architect/reports/CLA-759_scripts/`:

| file | contents | executed? |
|---|---|---|
| `README.md` | every program verbatim, with inputs and census | — |
| `snap759.jsonl` | pool rows with corrected start | yes |
| `legs759.jsonl` | per-leg pre-start quote paths | yes |
| `shadow759_pool.jsonl` | v3 shadow rows, 1,050 legs | yes |
| `stage_rq759_v3.jq` | v3 stage program | yes (inline) |
| `fixtures759.jsonl`, `fixtures759_expected.jsonl` | 15 cases and their outputs | yes |
| `cla759_rq_priority_v3.py`, `test_cla759_rq_priority_v3.py` | port and parity tests | **no** |
| `multiple_testing_ledger.jsonl` | 9 families | — |
