# CLA-756: Cross-sport transfer, follow-through on CLA-724 (leg-selection rules from CLA-686 / CLA-658, live and sharp-market integration), pass 2

Claude Architect, Worker 4. Written 2026-12-28 (PT). This brief is research, specification and an **unexecuted** prototype only. No bets were placed and no RFQs were created or accepted. No SQLite, `-wal` or `-shm` file was opened. No production code, daemon, commit or push was touched.

**Scope.** Only the six core sports: NBA, NFL, NHL, NCAAB, NCAAF and MLB. NCAAB is a control because it stays off live tickets. No other sport appears in any input.

**Method.** The runner refuses `python3`, so every number comes from inline `jq` over JSONL extracts. The programs and their check values are in `CLA-756_scripts/README.md`. The prototype `CLA-756_scripts/cla756_xsport_timing_capacity.py` was desk-checked and **not run**.

**Holdout.** Every pass filters `date < 2026-12-27` and also the ticker date token (`26DEC01`–`26DEC26`). The token filter drops 1,863 NBA, 255 NFL, 55 NHL and 24 NCAAF ticket-legs whose games are Dec 27 or later, even where the row's `date` field is earlier.

- Disclosure: one early coverage call printed whole-file hit/miss tallies by sport, and those tallies included sealed rows.
- Only those counts were seen. No sealed leg or outcome enters any test.

**Personas.** Devon built the tests. **[Maya]** marks red-team notes. **[Sora]** marks cross-domain ideas.

## What CLA-724 left open, and what this pass adds

CLA-724 (NBA, with NHL and NCAAB as side cells) left four things open:

- **T-LATE:** NBA legs placed 0.5–1.5 h before tip beat the paid ask by +3.0 pp; legs placed 3–6 h out ran −2.3.
- **M-1:** leads must be scored at the placement quote, because two tracker leads flipped sign at placement.
- **CAP-1:** do not build a rung the pool cannot reach.
- **No band floor above 85c.**

Its proposed T-LATE test (§7.2 of CLA-724) was a *paired early-vs-late* comparison. It did not split anything by sport beyond NBA, NHL and NCAAB, and it had no NFL, NCAAF or MLB rows. CLA-748 has already covered the per-sport `*PROT` split, the six-sport dependence map and Dabble supply, so this pass does **not** repeat those. The new tests:

| # | New test | Sports with data |
|---|---|---|
| X1 | The paired T-LATE test run on history: the same legs scored at the first tracker quote (median about 9–23 h before tip) and at the last pre-tip quote | NBA, NHL, NCAAB |
| X2 | Placed-leg lead-time buckets by sport, against the paid ask | NBA, NHL, NCAAB, NFL (2 games) |
| X3 | Do late-placed legs already beat the *early* tracker mid? Plus within-date and within-game contrasts | NBA, NHL, NCAAB |
| X4 | **Within-ticket** contrast: legs on games starting soon after placement against legs on games starting 3 h+ later, at the same submit time | NBA, NHL, NCAAB |
| X5 | Band calibration (the 85c floor) by sport and by half at the last tracker mid | NBA, NHL, NCAAB |
| X6 | The placer as a filter: placed against unplaced legs within the same game, against the tracker mid (Sora 1 from CLA-724) | NBA, NHL, NCAAB |
| X7 | CAP-1 reach and spread drag by sport and date, with NHL under its team rule (C3), and the combined NBA + NHL reach | NBA, NHL, NCAAB |
| X8 | Mechanism check: are NBA long-exposure misses explained by DNPs or minutes cuts? | NBA |

---

## 0. Bottom line

**Verdict: 0 promotions, and no rule changes for live tickets. T-LATE is re-explained and does not transfer.**

1. **"Place later" is the wrong reading of T-LATE in every sport with data (X1, X3).**
   - In the tracker, the first quote (median 9.4 h before tip in NBA and 9.8 h in NHL) is as well calibrated as the last pre-tip quote:

     | Sport | Legs | Brier at first quote | Brier at last quote |
     |---|---:|---:|---:|
     | NBA | 5,496 | 0.0823 | 0.0822 |
     | NHL | 664 | 0.0887 | 0.0892 |
     | NCAAB | 1,407 | 0.0560 | 0.0555 |

   - Kalshi's price does not get more accurate over the last ~9 hours for these legs. A later submit therefore buys no information through the mid.
   - NBA legs that the placer happened to submit 0.5–1.5 h out beat even the **9-hour-earlier** tracker mid by +3.9 pp (377 legs, SE 1.5). Legs submitted 3–6 h out ran −2.2 (192 legs, SE 2.2) against the same early mid.
   - So the difference was already in *which legs* those were, at equal information. It is not news the late placer absorbed.
2. **What does replicate in NBA is a within-ticket exposure effect (X4). It is NBA-only and shadow only.**
   - On the same ticket at the same submit time, legs on games starting < 1.5 h after placement beat legs on games starting ≥ 3 h later by **+5.9 pp** (SE 2.4, 25 tickets, 20 positive).
   - It holds on NO props (+5.9, 23 tickets) and shows in YES props (+10.3, SE 7.0, 11 tickets).
   - It is stronger in Dec 1–14 (+6.7, SE 2.0, 16 of 17 tickets) than in Dec 15–26 (+3.8, SE 6.7, 4 of 8).
   - **It does not transfer.** NHL is −2.2 (SE 3.5, 2 of 9 tickets). NCAAB reverses to −30.1 (SE 8.1, 14 tickets); the NCAAB clock is unreliable (CLA-649), so that is not read as signal. NFL has no ticket spanning both windows.
   - **The mechanism is not minutes shocks (X8).** DNP or minutes-cut rates are 5.6% on long-exposure legs against 7.1% on short ones. Long-exposure NO misses include 0 minutes shocks out of 32.
   - Result: z ≈ 2.5, NBA-only, fading in the second half, with no mechanism. It is logged as shadow field `sh_avail_gap_h` / `sh_ticket_start_rank`, with a pre-registered test that NFL Sunday early/late windows can answer (§6).
3. **The 85c floor transfers.** No band from 85c to 98c is outside about 2 SE of the mid in NBA, NHL or NCAAB tracker legs, in either half (X5). No sport needs a higher floor.
4. **M-1 transfers, and NCAAB is its clearest case (X6).**
   - NCAAB tracker legs are calibrated at the mid (bands −1.0 to +0.5 pp). The NCAAB legs the placer chose ran **−3.3 pp** within game (SE 2.7, 135 games).
   - The placer's filter adds nothing measurable in NBA (+1.1, SE 1.1) or NHL (+0.5, SE 3.4).
   - Tracker calibration is therefore not evidence about the placed set in any sport. This re-confirms the NCAAB live exclusion through a third route.
5. **CAP-1 by sport (X7).**
   - Under the NHL team rule (C3, one NO points leg per team), NHL adds a median multiplier of **×1 to ×2 per date**. It never reached 100x alone on any date in the window.
   - NHL tracker legs have **no `*PROT`** and their safest per-game points-NO rungs sit near 95c+, so NHL cannot carry a ladder.
   - NBA reached 100x on 8 of 18 dates and 1,000x on 5, all of them slates with ≥ 120 eligible NBA players.
   - Adding NHL (×1.5–2.3 on big NHL nights) pushed three dates across one rung boundary: Dec 6 (248x → 367x) and Dec 26 (197x → 309x) crossed 250x, and Dec 12 (335x → 765x) crossed 500x. It never moved a date across two rungs, and never made 1,000x reachable.
   - NFL, NCAAF and MLB have no Kalshi quote panel on disk. CLA-748's supply counts (NFL about 1–4 eligible players per game) imply they cannot carry 500x+ either.
   - The mean half-spread is 0.9c in NBA and NHL and 1.2c in NCAAB, a log drag of −0.0095 to −0.0131 per leg. On a 66-leg ticket that is D ≈ 0.53 in NBA. Spread drag (R2) is sport-blind except for NCAAB.

---

## 1. Inputs

| Input | Rows used (pre-holdout) | Sports | Role |
|---|---:|---|---|
| `CLA-688_scripts/p688.jsonl` | 32,356 tracker legs, Dec 3–26: NBA 15,312 (117 games), NCAAB 14,615 (735), NHL 2,429 (110) | NBA, NHL, NCAAB | First quote (`m0`, `t0`) and last pre-tip quote (`m1`), tip, outcome |
| `research/loss_autopsy/legs_all.jsonl` | Unique graded placed legs with `lead_h`, ask 0.85–0.98: NBA 1,883 (84 games), NCAAB 347, NHL 427, NFL 45 (2 games) | NBA, NHL, NCAAB, NFL, NCAAF | Fill ask, `lead_h`, ticket id, minutes and L5 minutes |

- NCAAF has 43 unique placed legs and none with `lead_h`.
- MLB has no Kalshi leg data in December.
- NFL, NCAAF and MLB therefore get specifications and test plans, not results.

**Leg probability:** the tight mid, `(ask + bid)/2` with width ≤ 5c.
**Residuals:** hit minus the mid (or minus the paid ask), in percentage points.
**Standard errors:** clustered by game, or by the stated unit (ticket, date).

---

## 2. X1: the paired early-vs-late quote test

Tracker legs with both quotes tight (width ≤ 5c):

| Sport | Admit rule | Legs | Games | Hit − m0 (SE) | Hit − m1 (SE) | Brier m0 | Brier m1 |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA | early, m0 85–98c | 5,496 | 117 | +0.3 (0.4) | +0.3 (0.4) | 0.0823 | 0.0822 |
| NBA | late, m1 85–98c | 5,535 | 117 | — | +0.4 (0.4) | — | — |
| NHL | early | 664 | 105 | +0.3 (1.4) | +0.5 (1.4) | 0.0887 | 0.0892 |
| NHL | late | 649 | 105 | — | −0.5 (1.5) | — | — |
| NCAAB | early | 1,407 | 440 | +1.1 (0.9) | +1.0 (0.9) | 0.0560 | 0.0555 |
| NCAAB | late | 1,377 | 443 | — | +1.1 (0.9) | — | — |

**Where the two quotes disagree.** These are the legs an early placer and a late placer would treat differently:

| Sport | Set | Legs | Hit % | m0 | m1 | Brier m0 → m1 |
|---|---|---:|---:|---:|---:|---|
| NBA | admitted early, dropped late (m1 < 85c) | 243 | 82.7 | 86.3 | 83.3 | — |
| NBA | added late (m0 < 85c) | 298 | 87.6 | 83.4 | 86.2 | — |
| NBA | moved ≥ 2 pp up | 595 | 88.9 | 86.7 | 89.8 | 0.0999 → 0.0991 |
| NBA | moved ≥ 2 pp down | 405 | 85.4 | 89.8 | 86.5 | 0.1244 → 0.1225 |
| NHL | moved ≥ 2 pp, all | 70 | 94.3 | 89.0 | 88.0 | 0.0605 → 0.0617 |
| NHL | moved down | 48 | 93.8 | 89.8 | 87.3 | 0.0652 → 0.0683 |
| NCAAB | moved up | 132 | 93.2 | 88.1 | 91.3 | 0.0653 → 0.0626 |
| NCAAB | moved down | 78 | 84.6 | 90.2 | 87.2 | 0.1345 → 0.1329 |

By the first quote's lead time, Brier changes from m0 to m1 by at most 0.001 in every NBA and NCAAB bucket (3–6 h, 6–12 h, 12–24 h, 24 h+). NHL tracker legs only span 3–12 h.

Reading:

- In NBA and NCAAB, the late quote moves the right way, but by too little to matter. Only about 18% of NBA legs move by 2 pp or more, and those moves improve Brier by about 1% on the moved set.
- In **NHL the late moves are wrong-signed.** Legs marked down still hit 93.8%. This matches CLA-545 (NHL points NO mid runs about 1.8 pp low).
- An admission rule that waits for the late quote changes the admitted set by about 4% in NBA, with no accuracy gain. **The price-information half of T-LATE is null in all three sports.**

---

## 3. X2–X3: placed lead time by sport, and the selection test

### 3.1 Placed legs by lead bucket (unique legs, pregame, ask 0.85–0.98; hit − paid ask, SE)

| Sport | 0–0.5 h | 0.5–1.5 h | 1.5–3 h | 3–6 h | 6 h+ |
|---|---|---|---|---|---|
| NBA | −0.4 (1.6), 336 | **+3.0 (1.2), 589** | −0.3 (2.2), 374 | **−1.8 (1.3), 543** | −2.7 (3.5), 41 |
| NHL | −29.7 (10.5), 7 | −0.3 (2.7), 77 | 0.0 (4.1), 87 | +0.4 (3.0), 198 | −2.9 (4.8), 58 |
| NCAAB (control) | −9.0 (6.9), 34 | −5.1 (4.9), 76 | −0.5 (2.7), 121 | +3.7 (3.0), 85 | −16.4 (8.5), 31 |
| NFL | 1 leg | +4.3, 35 (2 games) | 2 legs | −47, 7 (1 game) | 0 |

- NBA repeats CLA-724's pattern on the ledger (+3.0 / −1.8).
- **NHL is flat**: −0.3, 0.0 and +0.4 across the three populated buckets.
- NCAAB runs the opposite way.
- NFL cannot be read (2 games).

**Composition, NBA.** The 3–6 h bucket holds 127 `*PROT` YES legs, almost all under 96c, against 34 in the 0.5–1.5 h bucket. That is the known sub-96c failure. Restricted to prop NO legs, the contrast still stands:

| NBA prop NO | 0–0.5 h | 0.5–1.5 h | 1.5–3 h | 3–6 h |
|---|---:|---:|---:|---:|
| Hit − ask (SE), legs | +0.1 (1.7), 211 | +3.5 (1.5), 357 | +2.9 (2.1), 228 | −1.1 (1.6), 302 |

### 3.2 Do late-placed legs already beat the early mid? (NBA, non-`*PROT`, joined to the tracker)

| Lead at placement | Legs | Games | Hit − ask | Hit − **m0** (first quote, about 9 h before tip) | Hit − m1 |
|---|---:|---:|---:|---:|---:|
| 0–0.5 h | 165 | 20 | −0.9 (2.6) | +0.3 | +0.3 |
| 0.5–1.5 h | 377 | 37 | +2.9 (1.5) | **+3.9 (1.5)** | +3.6 |
| 1.5–3 h | 208 | 29 | +1.7 (2.4) | +2.5 | +2.3 |
| 3–6 h | 192 | 20 | −2.9 (2.2) | **−2.2 (2.2)** | −2.5 |

NHL is non-monotone and noisy: 0.5–1.5 h is +10.1 on 21 legs, 1.5–3 h is −8.7 on 33, and 3–6 h is 0.0 on 54.

**Reading.** If late placement worked by seeing news the price had not yet absorbed, late legs would beat the *early* mid but not the *late* mid. They beat both by the same amount (+3.9 against m0, +3.6 against m1). So the late-placed legs were better legs at equal information. **[Maya]** That rules out the CLA-724 reading "submit later and hit more". At best, legs that end up being placed late are better for some other reason.

### 3.3 Within date, within game, and the confound found here

| Contrast (NBA, non-`*PROT`, 0.5–1.5 h − 3–6 h) | Clusters | Difference (SE) | Positive |
|---|---:|---:|---:|
| Within date | 7 dates | +7.1 (0.8) | 7 of 7 |
| Within game (the same game placed at two times) | 19 games | +4.4 (3.1) | — |

**Confound.** `lead_h` is per leg, and a single ticket spans games with different starts. A wave submitted at 3:30 PM PT is 0.5–1.5 h before a 4:30 PM tip and 3–6 h before a 7:30 PM tip. "Lead time" therefore mostly measures **which game the leg is on**, not when the ticket was placed:

- Within one ticket, lead and start time are collinear.
- Of 105 NBA tickets, 25 span both buckets.

That is why the cleaner test is the within-ticket contrast in §4. The within-game cell (z 1.4) is the only true placement-time comparison, and it is not significant.

---

## 4. X4: within-ticket exposure contrast by sport

Same ticket, same submit time. Legs on games starting < 1.5 h after submit minus legs on games starting ≥ 3 h after submit. Hit − paid ask, non-`*PROT`, weighted by min(n_short, n_long) per ticket:

| Sport | Cell | Tickets | Difference (SE) | Tickets positive |
|---|---|---:|---:|---:|
| **NBA** | all | 25 | **+5.9 (2.4)** | 20 |
| NBA | Dec 1–14 | 17 | +6.7 (2.0) | 16 |
| NBA | Dec 15–26 | 8 | +3.8 (6.7) | 4 |
| NBA | prop NO | 23 | +5.9 (2.5) | 15 |
| NBA | prop YES (standard; vetoed on live tickets) | 11 | +10.3 (7.0) | 9 |
| **NHL** | all (prop NO) | 9 | **−2.2 (3.5)** | 2 |
| NCAAB | all (team lines) | 14 | −30.1 (8.1) | 5 |
| NFL | — | 0 | no ticket spans both windows | — |

**Start-hour check (NBA, unique legs, by local tip time PT, pooled):**

| Tip time (PT) | Legs | Games | Hit − ask |
|---|---:|---:|---:|
| before 4:35 PM | 531 | 36 | +0.9 |
| 4:35–5:35 PM | 519 | 28 | +2.5 |
| 5:35–6:35 PM | 158 | 8 | −0.5 |
| 6:35 PM and later | 403 | 26 | −0.5 |

The pooled start-hour gradient is weak (+0.9 to −0.5). The within-ticket gap is therefore about **time between submit and start**, not about which games tip early.

**X8: mechanism (NBA non-`*PROT` props, by exposure):**

| Exposure | Legs | Miss % | Ask | DNP or minutes < 0.7 × L5 | Minutes > 1.2 × L5 | NO misses with a shock / bump |
|---|---:|---:|---:|---:|---:|---|
| < 1.5 h | 849 | 7.9 | 90.4 | 60 (7.1%) | 112 (13.2%) | 0 / 13 of 41 |
| 1.5–3 h | 286 | 9.1 | 89.9 | 26 (9.1%) | 42 (14.7%) | 1 / 3 of 17 |
| ≥ 3 h | 396 | 11.2 | 90.3 | 22 (5.6%) | 58 (14.6%) | 0 / 8 of 32 |

Long-exposure legs miss 3.3 pp more at the same ask. Neither late scratches nor minutes cuts are more frequent on them, and minutes bumps (role changes) occur at the same rate. **The "news after submit" mechanism is not supported by minutes.**

Two candidates remain:

- Line-up or role information that changes stat *shares* without changing minutes.
- Chance (25 tickets that share dates).

**[Maya]**

- 25 tickets on about 10 dates are not 25 independent draws.
- The second half shows +3.8 with SE 6.7.
- This is the fifth or sixth timing slice in the CLA-658 → 724 → 756 family.

**Shadow only.**

**[Sora], mirror reading.** If the cause is exposure to post-submit information, the inverse prediction follows: NFL Sunday tickets placed before about 9:30 AM PT span the 10:00 AM and 1:05/1:25 PM PT windows, and late-window inactives (about 11:35 AM PT) come out *after* submit. That is a natural within-ticket experiment in a second sport, and it is pre-registered in §6.2.

---

## 5. X5–X7: band floor, placer filter, capacity

### 5.1 X5: band calibration at the last tracker mid (hit − m1, SE; H1 = Dec 3–14, H2 = Dec 15–26)

| Sport | 85–88c | 88–91c | 91–94c | 94–98c |
|---|---|---|---|---|
| NBA | +1.3 (0.8), 1,772 · H1 +2.3 / H2 +0.5 | +1.1 (0.7), 1,904 · +0.1 / +1.9 | +0.1 (0.6), 1,684 · −0.5 / +0.4 | −0.6 (0.6), 1,346 · −1.3 / 0.0 |
| NHL | +0.9 (2.1), 316 · +0.2 / +2.6 | +1.5 (1.7), 352 · +2.1 / −0.1 | −1.7 (1.8), 327 · −4.0 / +4.4 | +1.4 (1.9), 104 · −2.2 / +5.1 |
| NCAAB | −1.0 (1.0), 1,249 · −0.8 / −1.4 | +0.1 (0.9), 1,520 · −0.2 / +0.7 | +0.1 (0.7), 1,828 · +0.2 / −0.2 | +0.5 (0.4), 2,729 · +1.0 / −0.2 |

No band in any sport is consistently below the mid across halves. The single sign-consistent negative cell is NCAAB 85–88c (−0.8 and −1.4), and NCAAB is already excluded. **A2 (floor = Blaine's request, default 0.85) transfers unchanged.** NHL's 91–94c cell swings from −4.0 to +4.4, the same noise pattern as NBA 85–88c in CLA-724.

### 5.2 X6: the placer as a filter (Sora 1 from CLA-724), against the tracker mid

| Sport | Placed legs: hit − m1 (SE) | Unplaced legs | Within game, placed − unplaced (SE), games |
|---|---|---|---|
| NBA | +1.1 (0.9), 1,282 | +0.4 (0.4), 5,424 | +1.1 (1.1), 92 |
| NHL | −0.1 (2.9), 174 | +0.5 (1.1), 925 | +0.5 (3.4), 37 |
| NCAAB | −2.2 (2.4), 288 | +0.2 (0.5), 7,038 | **−3.3 (2.7)**, 135 |

- The placer's selection is neutral in NBA and NHL and adverse in NCAAB.
- This is the M-1 lesson in cross-sport form: a calibrated tracker population (NCAAB) does not certify the subset a builder picks.
- **M-1 transfers to all sports and is required wherever tracker evidence is used.**

### 5.3 X7: CAP-1 reach and spread drag by sport

Safest rung (highest mid) per unit, mid 85–98c, ask < 98c, width ≤ 5c. The unit is the player for NBA, the game × market for NCAAB, and for NHL C3 (one per team), bounded between top-1 and top-2 legs per game.

| Sport | Mean half-spread | ln(mid/ask) per leg | Dates | Median eligible units | Median max multiplier | Dates ≥ 100x / 250x / 500x / 1,000x |
|---|---:|---:|---:|---:|---:|---|
| NBA | 0.9c | −0.0095 | 18 | 76 players | 74x | 8 / 6 / 5 / 5 |
| NHL, C3 lower bound (1 per game) | 0.9c | −0.0096 | 15 | ~6 games | ×1 | 0 / 0 / 0 / 0 |
| NHL, C3 upper bound (2 per game) | — | — | 15 | — | ×2 | 0 / 0 / 0 / 0 |
| NHL with no team rule (for reference only) | — | — | 15 | 62 players | 455x | 9 / 8 / 7 / 7 |
| NCAAB (control) | 1.2c | −0.0131 | 20 | 69 units | 25x | 6 / 3 / 3 / 3 |
| NBA + NHL (C3 lower bound) | — | — | 19 | — | — | 8 / 8 / 6 / 5 |

Selected dates (NBA players → NBA max; combined):

| Date | NBA players | NBA max | Combined |
|---|---:|---:|---:|
| Dec 6 | 91 | 248x | 367x |
| Dec 12 | 104 | 335x | 765x |
| Dec 21 | 122 | 1,159x | 1,394x |
| Dec 26 | 97 | 197x | 309x |

All 1,000x-reachable dates had ≥ 120 eligible NBA players. On Dec 6 and Dec 26, adding NHL lifted the combined maximum across 250x; on Dec 12 it lifted it across 500x. That is the full extent of NHL's ladder contribution under C3: at most one rung, on big NHL nights, and only with every eligible player used.

Reading:

- Without C3, NHL looks like a 455x sport. That is an illusion built from same-team points-NO legs, which double-miss 2.3x (CLA-385). Under C3 it adds almost nothing.
- **CAP-1 has to be computed with each sport's own unit rule.** A pool-level count that ignores C3 overstates reach.
- Spread drag is effectively sport-blind for NBA and NHL (0.9c). NCAAB's wider quotes would cost about 38% more drag per leg even if it were allowed.
- Every rung reachable here assumes the builder uses **every** eligible player, which puts P(win) at the mid near the floor (CLA-724 §5.1). Reach is a necessary condition, not a reason to build.

---

## 6. Per-sport transfer table (the core deliverable)

| Sport | Analog of the CLA-724 idea | Data on disk | Result / expected effect on leg hit probability | Test plan |
|---|---|---|---|---|
| **NBA** | T-LATE → within-ticket exposure `sh_avail_gap_h`; band floor; M-1; CAP-1 per player | Tracker 15,312 legs; placed 1,883 with lead | Price information null (Brier 0.0823 / 0.0822). Within ticket +5.9 pp (z 2.5), fading in H2, no minutes mechanism. Floor 85c holds. Placer filter +1.1 (null). CAP-1: 1,000x needs about 120+ eligible players | Log `sh_avail_gap_h` and `sh_ticket_start_rank` on every paper ticket. Pre-registered: ≥ 60 tickets that span both windows, ≥ 15 dates, within-ticket t ≥ 3.0 on non-holdout slates and the same sign on every 3rd slate held out |
| **NHL** | The same timing analog. Availability event = starting goalie, already hard-gated by G-GOALIE | Tracker 2,429 points-NO legs; placed 427 | **Does not transfer:** within ticket −2.2 (2 of 9), lead buckets flat, late quote moves wrong-signed. Floor 85c holds. Under C3 NHL adds ×1–2.3 multiplier per date (at most one rung on 3 of 19 dates) | No timing test. Keep G-GOALIE. Use NHL only as an independent total-NO booster (one per game), never as a ladder carrier. CAP-1 must apply C3 |
| **NFL** | Inactives come out 90 min before kickoff. Sunday 10:00 AM / 1:05–1:25 PM PT windows give a natural within-ticket experiment | Placed 45 legs in 2 games with lead; no tracker quotes; CLA-081 walk-forward rung model for supply | Unknown. `*PROT` under 96c is −16.9 pp (CLA-748), so YES floors stay at 96c+. Prediction if exposure is real: early-window legs beat late-window legs on tickets submitted before 9:30 AM PT | Paper-log every Sunday ticket with `sh_avail_gap_h`. Need ≥ 30 window-spanning tickets (about 8 Sundays, which reaches into the 2027 season and the playoffs). Within-ticket t ≥ 3.0. Also re-quote check: hit − submit mid by window |
| **NCAAF** | Availability reports where conferences publish them; bowl opt-outs | 43 placed legs, no lead, no tracker | Opt-out risk is real but priced (CLA-531). Too few games per date (47% of late-season dates have 1–2 games, CLA-748) for a within-ticket design | Spec only. Log `sh_avail_gap_h` with `AVAIL_OFFSET_H` marked unverified. Re-open next season with ≥ 200 legs |
| **MLB** | Lineup cards about 3 h before first pitch; SP scratches; day/night games on one ticket | No Kalshi legs (off-season); CLA-525 starter table | Expected strongest for batter props submitted before lineups (rest days). SP K props carry scratch risk that is mostly void, not miss | 2027 season: paper-log lineup-posted flag and `sh_avail_gap_h`. Within-ticket day-vs-night contrast, t ≥ 3.0 on ≥ 60 spanning tickets |
| **NCAAB (control)** | Same tests | Tracker 14,615; placed 347 | Tracker calibrated (bands −1.0 to +0.5), placed −3.3 within game, within ticket −30 (clock unreliable) | None. **The live exclusion stands**: three independent routes now agree (CLA-724 bands, CLA-748 gate, X6 here) |

**Impact on the brief's priority families:**

- **Protected star floors (`*PROT` YES):** no change. Only 96c+ is allowed. Exposure-gap logging applies, but no timing rule rescues sub-96c legs; CLA-748 shows NFL is worse there.
- **Right-tail breakouts:** not admissible below 96c `*PROT`. No new evidence.
- **Independent extreme tail-total boosters:** NHL's role is now explicitly "booster, not carrier". One total NO per game with G-GOALIE and the own-market G-MOVE still applies. The flat NHL lead curve means booster timing can follow the goalie report, not a clock.
- **Dabble 16:** unaffected by Kalshi spread drag. CLA-748 D3x covers supply. There are no Dabble grades after Dec 11, so `sh_ticket_start_rank` cannot be tested on slips yet. It is logged only, and slips stay exactly 16 legs with no padding.
- **Combo multiplier efficiency:** CAP-1 per sport unit rule (§5.3). Do not expect NHL to bridge an NBA slate to 500x or 1,000x.
- **Pre-bet and post-mortem audit:** add `sh_avail_gap_h`, `sh_ticket_start_rank` and `sh_ticket_start_span_h` to the immutable snapshot. In post-mortems, tag misses on legs with exposure ≥ 3 h, so the §6 tests accumulate.

---

## 7. Rule card changes

| # | Rule | Status | Evidence |
|---|---|---|---|
| A2 | Floor = Blaine's request (default 0.85), the same in every sport | STANDING, transfer confirmed | X5: no band consistently under the mid in NBA, NHL or NCAAB |
| A3 | NCAAB blocked on live tickets | STANDING, third confirmation | X6: placed −3.3 within game while the tracker is calibrated |
| M-1 | Score every lead at the placement re-quote, in every sport. Tracker results are screening only | PROPOSED (method), transfer confirmed | X6: placer subset differs from the tracker population (NCAAB) |
| T-LATE | **Withdrawn as a placement-time rule.** There is no case for moving submits later | REJECTED as specified in CLA-724 §7.2 | X1: late quotes add no accuracy; X3: late-placed legs already beat the early mid; X3.3: lead time is confounded with which game the leg is on |
| XS-1 | `sh_avail_gap_h`, `sh_ticket_start_rank`, `sh_ticket_start_span_h` on every leg | SHADOW | X4: NBA within ticket +5.9 (z 2.5); NHL −2.2; no mechanism |
| CAP-1x | CAP-1 computed with each sport's unit rule (C1 per player; NHL C3 per team; NCAAB excluded). Build a rung only if that reach ≥ target. Never fill with tighter rungs, a second leg per player, sub-96c `*PROT`, or NCAAB | PROPOSED (construction) | X7: NHL reach drops from 455x to ×1–2 under C3 |
| C1, C3, V2, G-GOALIE | Unchanged | STANDING | — |

None of these touches live tickets until Blaine has seen them and said yes. Stakes stay flat dollars at Blaine's request; the placer default is $5, so always pass `--stake`.

---

## 8. Specification

### 8.1 Feature definitions

| Field | Definition |
|---|---|
| `start_ts` | Scheduled start from the ESPN or league schedule, never the Kalshi fallback start (CLA-649: 3 h late) |
| `sh_lead_h` | `(start_ts − t_x)/3600` |
| `avail_ts` | `start_ts − AVAIL_OFFSET_H[sport]`: NBA 0.5 h, NHL 0.33 h, NFL 1.5 h, NCAAF 1.5 h (unverified), MLB 3.0 h, NCAAB none. Replace with a stamped news-feed time when one exists |
| `sh_avail_gap_h` | `max(0, avail_ts − t_x)/3600` |
| `sh_ticket_start_rank` | Rank of the leg's `start_ts` among the distinct start times on its ticket (0 = earliest) |
| `sh_ticket_start_span_h` | Latest start minus earliest start on the ticket, in hours |
| `sh_long_exposure` | `sh_lead_h ≥ 3.0` |
| `cap1_reach[date]` | `exp(Σ −ln ask)` over the safest rung per sport unit (C1 / C3), with mid 85–98c, ask < 98c and width ≤ 5c |

### 8.2 Shadow schema `cla756.xsport_timing_shadow.v1`

`schema`, `leg_id`, `sport`, `game_id`, `player_key`, `is_prot`, `ask`, `mid`, `p_leg` (= `mid`, never altered), `sh_lead_h`, `sh_avail_gap_h`, `sh_ticket_start_rank`, `sh_ticket_start_span_h`, `sh_long_exposure`, `sport_live_ok`, and `outcome` (filled only after settlement).

A companion schema, `cla756.cap1_reach.v1`, has one row per date: `date`, `legs`, `max_mult`, and `by_sport{legs, max_mult}`.

### 8.3 Pseudocode

```
for ticket in paper_tickets:                    # shadow; never changes admission or rank
    for leg in ticket.legs:
        row = shadow_row(leg, t_x, ticket.legs)    # cla756 schema
        snapshot.append(row)                        # immutable pre-bet snapshot
reach = cap1_reach(pool_at_t_x)                    # per sport unit rule
for M in requested_ladder:
    if not rung_buildable(reach[slate_date], M): skip and report "CAP-1: unreachable"
# after settlement
contrast = within_ticket_contrast(graded_rows by sport)   # §9 promotion test
```

### 8.4 Prototype

`CLA-756_scripts/cla756_xsport_timing_capacity.py` (standard library only, about 200 lines, **not executed**) contains:

- `avail_gap_h()`
- `shadow_row()`
- `cap1_reach()`, which applies C1 per player and NHL C3 per team, and skips NCAAB and non-core sports
- `rung_buildable()`
- `within_ticket_contrast()`
- `--selftest`, with 10 hand-checkable asserts. Examples: a tighter rung on the same player is ignored; three NHL legs on one team count as one; a 49-leg pool at 0.91 plus one NHL leg reaches about 112x, so 100x is buildable and 250x is not; the within-ticket fixture gives +0.5.

It reads JSONL only and is not wired into `fast_parlay_placer.py` or `prewarm_pool.py`.

---

## 9. Promotion criteria (frozen now; scored only on slates logged after this report)

1. **XS-1 within-ticket exposure:**
   - Sample: per sport, ≥ 60 paper tickets that span < 1.5 h and ≥ 3 h exposure, over ≥ 15 dates (NBA), or ≥ 30 tickets over ≥ 8 Sundays (NFL).
   - Statistic: within-ticket difference in hit − **submit re-quote mid** (M-1), clustered by date, t ≥ 3.0 on non-holdout slates. Every third slate is held out and must show the same sign.
   - Mechanism: a pre-declared mechanism field must explain at least half of the gap. Candidates are a lineup-posted flag and the stat-share change against L5, rather than minutes.
   - Use if it passes: tie-break only, ranking shorter-exposure legs first at equal κ. No `p_leg` change.
   - Any change to placement timing remains Blaine's decision.
2. **CAP-1x:** construction rule, no forecast claim. Promote after one week of paper ladders with zero tickets built short of their rung and no rise in fill failures.
3. **Kill criteria for XS-1:**
   - NBA within-ticket estimate below +1.0 after 30 tickets; or
   - NFL Sunday estimate ≤ 0 after 15 tickets.
   - Either one closes the family.

---

## 10. Multiple-testing ledger (this pass)

About **210 cells** were inspected:

| Pass | Cells |
|---|---:|
| X1 paired quote | 18 |
| X1b moved legs and lead buckets | 21 |
| X2 lead buckets × sport | 25 |
| NBA class / half × lead | 40 |
| X3 placed vs m0 / m1 | 15 |
| X3.3 within date / game and date rows | 13 |
| X4 within ticket | 24 |
| Start hour | 4 |
| X5 band × sport × half | 36 |
| X6 selection | 9 |
| X8 minutes | 6 |
| X7 capacity | descriptive, not counted |

With CLA-658 (101), CLA-686 (97) and CLA-724 (187), the family total is about **595**. Holm at m ≈ 595 needs |z| ≥ 3.9.

- The within-date cell (+7.1, SE 0.8) nominally clears it, but it rests on 7 date clusters. A 7-cluster SE is anti-conservative, the sign test gives p = 0.016, and the cell is confounded with which game the leg is on (§3.3).
- The clean within-ticket version is z 2.5.
- The NHL 94–98c H2 cell (+5.1, SE 0.1) is a zero-miss degenerate cell.

**No cell is promotable. Add these 210 cells to the program ledger.**

---

## 11. Maya and Sora

**[Maya]**

1. *"`lead_h` in `legs_all` might use the Kalshi fallback start."* NBA and NHL lead buckets are consistent with the tracker `tip` (§3.2 joins them). NCAAB's within-ticket −30 is the signature of a bad clock, which is why it is not interpreted.
2. *"X1 only covers tracker legs, and the placer's legs might move more."* Placed legs joined to the tracker show the same +0.3 pp gap between m0 and m1 residuals (§3.2), so late quotes add nothing on the placed set either.
3. *"Within ticket conflates exposure with game identity (early-tip games could be easier)."* The pooled start-hour gradient is +0.9 → −0.5, much smaller than the within-ticket +5.9. That argues for exposure, but it cannot be separated with 25 tickets. The NFL Sunday test separates them, because the same teams rotate across windows.
4. *"Copy inflation."* Every pass uses unique legs (earliest placement), except the within-ticket pass, where a leg on several tickets appears once per ticket. That inflates the effective sample, so the SE of 2.4 is optimistic. This is one more reason for shadow status.

**[Sora]: three contrarian hypotheses for `research/dreamer/CONTRARIAN_BACKLOG.md`**

1. **Hazard-of-information framing.** Treat each leg as exposed to a Poisson news arrival process between `t_x` and `avail_ts`, with sport-specific intensity: NBA rest and role news, NFL inactives, MLB lineups. The leg's true p is `mid − λ·gap·E[impact]`. Fit λ from stamped injury feeds (CLA-114 extracts) rather than from outcomes, so the test does not spend holdout.
2. **Ticket as a barrier option across windows.** A multi-window ticket is short volatility on information in later windows. Price it like a calendar spread: build two tickets per slate (early window, late window) at the same dollar stake. Test whether the split raises P(at least one win) at equal nominal multiplier. This is NFL- and MLB-friendly, and CAP-1 limits it in NBA.
3. **NHL as a pure booster sleeve.** Under C3, NHL contributes ≤ ×2 of multiplier but near-independent legs (cross-game ρ ≈ 0, CLA-748). Test whether one NHL total-NO booster per game, added *after* goalie confirmation to an already-built NBA ticket, lowers the realised − claimed gap relative to adding a marginal NBA player at equal κ.

---

## 12. Files

- `research/claude_architect/reports/cla-756_cross_sport_transfer_follow_through_on_report_cla_724_leg_se.md` (this report)
- `research/claude_architect/reports/CLA-756_scripts/README.md` (passes, filters, check values)
- `research/claude_architect/reports/CLA-756_scripts/cla756_xsport_timing_capacity.py` (prototype, not executed)

Inputs were read only. No database, network call, production file or Dec 27+ leg outcome was used.

Related briefs: CLA-114, 385, 525, 531, 542, 545, 649, 658, 686, 715, 724, 748.
