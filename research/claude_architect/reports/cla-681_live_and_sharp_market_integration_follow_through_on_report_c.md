# CLA-681 — Live and Sharp-Market Integration: follow-through on CLA-637 ("By sport")

**Claude Architect, written Dec 28, 2026, 07:00–08:10 PT. Research only.** I placed no bets, created or accepted no RFQs, edited no production code, restarted nothing, opened no SQLite database, and read no outcome for a game dated Dec 27, 2026 or later. Every number below comes from Python scripts in `CLA-681_scripts/` that read JSONL files only. The input files are `research/forward_tracker/log.jsonl` and `results.jsonl`, `CLA-114_scripts/ev.jsonl` and `data/real_kalshi_combos.jsonl`. Unlike CLA-637, this runner let me execute Python scripts, so the v2 gate prototype **was executed** as an as-of replay.

---

## Executive summary

1. **CLA-637's "one-sided book = fastest news signal" is wrong. These are empty books.**
   - 86 of 87 NBA and 24 of 24 NHL one-sided legs were *never* two-sided at any point in their tracker history.
   - In 72% of them the other side's implied ask is also ≥ 85¢. Median ask_yes + ask_no is $1.85: nobody is making the market.
   - Across all 155 such legs the hit rate is **0.49**.
   - None has an own-player ESPN status event within −3 h/+1 h of the quote. That is 0 of 71 on covered NBA dates, against 14 of 7,337 for tight books.
   - The veto is right, but the reason is "unpriced", not "news". The tracker logs both sides only because its `cal_p` is anchored on the ask (`research/forward_tracker/logger.py:95,195`).
2. **CLA-637's research veto "width > 5¢" was too strict.** Two-sided books 5–10¢ wide are calibrated at the mid: NBA +1.15 pp (169 legs), NCAAB −0.70 pp (720). Only books wider than 10¢ lose a usable anchor; there the truth sits between the mid and the ask. The v2 gate keeps the 5–10¢ legs, about 890 more at T−30, at a calibrated mid.
3. **At realistic decision times, quote age is not a hazard in two-sided books in any tested sport.**
   - Replay at T−360/180/90/30 min: two-sided tight quotes older than 4 h hit −1.54 to +0.05 pp vs the as-of mid in NBA, all |z| ≤ 1.12. NHL and NCAAB are ≥ 0.
   - CLA-607/608/611/627's age gradients disappear by market once widths are filtered. The one survivor is NBA **points** with a last quote more than 6 h before tip: −8.86 pp, z −2.30, 79 legs. That fits the tracker's own dropout selection. Age stays a REQUOTE trigger, never a veto or a price shift.
4. **S637-2 (NHL points NO, falling mid) does not hold up as a separate lead. Fold it into S544-2.**
   - It depends on the bucket boundary: strict (−3, −1)¢ gives +8.50 pp, z 4.66; CLA-637's float boundary gives +6.21 pp, z 3.39.
   - It depends on the horizon: +7.64 pp (z 3.99) at T−30, but **+1.64 pp (z 0.57) at T−90**.
   - It is not monotone across buckets. Split into an early and a late move, it is +1 to +5 pp in every bucket, which is the general NHL points NO under-pricing of about +2–3 pp (S544-2).
5. **Exposure on real tickets is nil for empty books.**
   - None of 2,681 tight + 59 wide placed legs (games before Dec 27) came from an empty or one-sided book.
   - The 21 graded wide placed ticket-legs (about 12 unique legs, 4 games) hit 0.43. They are all player NO ceilings from Dec 16, a class banned since.
   - `prewarm_pool.py:344` and `fast_parlay_placer.py:380,917` already drop spread > 8¢ on refreshed quotes. CLA-637 was wrong to list pool builds as exposed.
6. **Promotions: 0. No live rule changes.**
   - v2 is a corrected shadow gate and replay tool: EMPTY/OS/WX books are VETO as unpriced, 5–10¢ books PASS at the mid, age only triggers a REQUOTE, recovered books PASS.
   - Standing rules are unchanged: Protected Picks on every ticket, `*PROT` on every YES prop at 96¢+, NCAAB off live tickets, Dabble exactly 16 legs, switch player rather than drop to a tighter rung, auto-cash-out OFF.
   - **Operational flag for Blaine:** `data/real_kalshi_combos.jsonl` records **24 live fills after the Dec 27 12:36 PT research-only override**: 14 on Dec 27 (13:39–20:06 PT) and 10 on Dec 28 (04:32–06:43 PT, `D28_OPEN_*` and `D28_CONV_*`), all through `fast_parlay_placer.py` with pre-bet verdict BLOCK. I read counts and labels only, no outcomes. I cannot tell from disk who authorized them.

---

## 1. What CLA-637 left open and what this brief does

CLA-637 (`research/claude_architect/reports/cla-637_live_and_sharp_market_integration_by_sport.md`) ended with five open items. This brief takes each one:

| CLA-637 open item | Where | CLA-681 test | Section |
|---|---|---|---|
| One-sided book "news veto" (§4.2: 155 legs hit 34–80%) | §0.4, §4.2 | Is it news, or an empty book? Path history, other-side ask, ESPN event join | 3.1 |
| Width veto > 5¢ in research | §6.1 | Hit vs mid / ask / bid by width class | 3.3 |
| "Re-run CLA-607/608/611/627/629 age gradients with width ≤ 5¢" | §6.5.4 | By market × age × width, and an as-of horizon replay | 3.4 |
| S637-2 NHL drift reversion (shadow, WF z −1.09) | §4.3 | Boundary, horizon, side, rung, player concentration, early/late split | 3.5 |
| Prototype unexecuted; "validate before use" | §6.3 | v2 written, **executed** as an as-of replay at T−30 and T−90 | 5.3 |
| Exposure "research anchors, pool builds, audits, manual/Dabble" | §4.2 | Code re-read; placed-leg book-state audit | 3.6 |

Falsifiable forms, fixed before running:

- **H1 (empty book).** If one-sided books are news, most should have been two-sided before they flipped, and own-player or teammate status events should cluster just before the flip. If they are empty books, they were never two-sided, both sides rest high, and the hit rate is near 50%.
- **H2 (width).** If width itself is a hazard, 5–10¢ two-sided books hit below their mid (z ≤ −2).
- **H3 (age at decision).** At an as-of decision time, two-sided quotes more than 4 h old hit below the as-of mid (z ≤ −2) in some sport.
- **H4 (S637-2).** The NHL falling-mid reversal is robust to bucket boundary, horizon (T−90) and an early/late split, and survives a WF switch rule.

---

## 2. Data and controls

| Source | Rows | Use |
|---|---|---|
| `research/forward_tracker/log.jsonl` → `CLA-681_scripts/paths681.jsonl` | 220,855 pre-tip quotes; 32,356 settled legs (NBA 15,312; NCAAB 14,615; NHL 2,429) | Full per-leg quote path `[t, ask, bid]` in true UTC epoch, plus player, team and outcome. This exactly reproduces CLA-637's row and leg counts. |
| `research/forward_tracker/results.jsonl` | finalized yes/no | Outcomes. All tips are before Dec 27. |
| `research/claude_architect/reports/CLA-114_scripts/ev.jsonl` | 1,528 non-clear ESPN NBA status events | News join. Covered dates only: 21 PT dates; Dec 9, 22, 23, 24 and 26 are absent (the CLA-653 trap). |
| `data/real_kalshi_combos.jsonl` | 2,294 records | Placed-leg `side_ask`/`side_bid` at placement. Outcomes come only from `results.jsonl` and only for game dates before Dec 27. |

**Conventions.**
- `mid(a, b) = (a+b)/2` if bid ≥ 0.30, else the ask (the old CLA-470 anchor). It is kept for comparability.
- Book state:
  - EMPTY: bid < 0.30 and 1 − bid ≥ 0.80.
  - OS: bid < 0.30, otherwise.
  - T5: two-sided, width ≤ 5¢.
  - W10: two-sided, 5–10¢.
  - WX: two-sided, > 10¢.
- Scope: anchor between 0.80 and 0.99.
- Clustered z: z = Σres / sqrt(Σ_g(Σ_g res)²), by ESPN game. Date clustering (PT tip date) is reported where it matters.
- The as-of replay uses only quotes with `logged_at ≤ tip − H`.

**Leakage controls.** Tips are before Dec 27. Each as-of quote uses only rows logged before the decision time. The walk-forward switch rule (§3.5) switches on only from prior dates. However, the S637-2 cell itself was **chosen by CLA-637 on these same legs**, so every S637-2 number here is a re-cut, not out-of-sample evidence.

**Tool limits.**
- `rm` and commands containing `$?` or shell variables were refused (no approval surface). A first scratch file, `CLA-681_scripts/hello.py`, could not be deleted, so it now holds a harmless tabulation script.
- `python3 script.py` worked.

---

## 3. Results

### 3.1 One-sided books are empty books, not news (H1 → empty book)

**Path history (`res681.json` A1):**

| Sport | One-sided at last pre-tip quote | Never two-sided before | Hit | Anchor (= ask) | Hit − anchor (z_game) | Bid quartiles | First quote → tip (min, median) |
|---|---|---|---|---|---|---|---|
| NBA | 87 (16 games) | **86** | 0.345 | 0.929 | −58.4 (−2.75) | 0.02 / 0.06 / 0.13 | 171 |
| NHL | 24 (9 games) | **24** | 0.458 | 0.972 | −51.3 (−2.50) | 0.02 / 0.02 / 0.03 | 410 |
| NCAAB | 44 (16 games) | 37 | 0.795 | 0.951 | −15.6 (−1.32) | 0.03 / 0.11 / 0.21 | 1,428 |

- The one NBA leg that *was* two-sided before going one-sided had a prior mid of 0.645, which was already below scope.
- The 7 NCAAB legs with a prior two-sided quote hit 0.714 against a prior mid of 0.702, which is calibrated.
- **There is no "flip after news" population to measure.**

**Both sides rest high (`res681b_stdout.txt` (a)):**
- 108 of the 155 legs have the other side of the same ticker logged too. In 60 of those the other side is also one-sided.
- When both sides are logged, ask_yes + ask_no quartiles are $1.79 / $1.85 / $1.94.
- The implied other-side ask (1 − bid) has quartiles 0.86 / 0.94 / 0.98, and **72.3%** of legs have both asks ≥ 0.85.
- Across all 155, the hit rate is **0.490**. Paired sides make some of that mechanical (one side of a ticker must lose), which is what an unpriced book looks like.

Why the tracker logs both sides: the logger keeps a side when `max(model_p, cal_p) ≥ 0.70` (`logger.py:10,195`). `cal_p = cal_prob(p, ask, …)` is an ask-anchored blend (`logger.py:95`), so a resting 93¢ ask on both sides lifts `cal_p` on both.

**ESPN news join (NBA, covered dates only; A4).** The window is −3 h to +1 h around the leg's reference quote: the first one-sided quote for OS legs, the last quote otherwise.

| Last book state | Legs | Own-player status event in window | Own-player event at any time for that game | Teammate (≥ 20 min/g) event in window |
|---|---|---|---|---|
| T5 | 7,337 | 14 (0.2%) | 445 (6.1%) | 2,636 (35.9%) |
| OS/EMPTY | 71 | **0** | 6 (8.5%) | 36 (50.7%) |

The teammate share is higher, but the 71 legs sit in about 12 games, so it rests on about a dozen game-level observations. I do not read it as evidence. Own-player news, the mechanism CLA-637 described, is absent.

**Verdict.**
- H1 resolves to **empty book**. The leg probability is undefined; it is not "low because of news".
- Operationally, CLA-637's actions change in three ways:
  - Use VETO `book_empty`, not HOLD/news.
  - Do not fall back to the ask in research anchors (CLA-470): treat the leg as unpriced and drop it from calibration panels.
  - For Dabble cross-checks, an empty Kalshi book carries **no** information. It is neither a warning nor a confirmation.

### 3.2 Recovery and persistence

**Recovered books.** These were EMPTY/OS at some quote, then two-sided tight at the last quote (A2):

| Sport | Legs | Hit − last mid (z) |
|---|---|---|
| NBA | 95 | +0.50 (0.29) |
| NCAAB | 1,277 | +0.65 (0.49) |
| NHL | 12 | +8.71 (2.35) |

The as-of T−30 replay gives NBA 21 legs at −8.74 (z −1.0), NCAAB 1,418 at +0.88 and NHL 13 at +8.62. The NBA cells disagree in sign and are tiny.

**There is no evidence for a memory penalty.** Once the book is two-sided, use the current mid. The v2 gate logs a `recovered_book` flag.

**Persistence across horizons (A3 transition counts).** An empty book almost never fills before tip:
- NBA OS→OS: 39 of 39 from T−360, and 53 of 55 from T−90.
- NHL: 13 of 16 from T−360.
- NCAAB: 40 of 69 stay OS; the rest mostly become WX (> 10¢).

No leg went from T5 at any horizon to OS at the last quote: **0** in every sport and horizon. Two-sided books do not collapse into one-sided ones before tip in this sample. The "makers pull bids on news" scenario was never observed here.

### 3.3 Width: 5–10¢ two-sided books are fine; > 10¢ loses the anchor (H2 rejected)

Last pre-tip quote, 0.80–0.99 (`res681b_stdout.txt` (b)):

| Sport | State | Legs (games) | Hit − mid (z) | Hit − ask (z) | Hit − bid (z) |
|---|---|---|---|---|---|
| NBA | T5 | 9,298 (117) | +0.05 (0.13) | −0.83 (−2.19) | +0.92 (2.43) |
| NBA | W10 | 169 (54) | **+1.15 (0.41)** | −2.33 (−0.80) | +4.62 (1.66) |
| NBA | WX | 28 (16) | +4.75 (0.91) | −2.75 (−0.56) | +12.25 (1.92) |
| NHL | T5 | 1,516 (110) | +1.84 (1.81) | +0.97 (0.96) | +2.72 (2.61) |
| NCAAB | T5 | 9,247 (718) | +0.06 (0.14) | −1.13 (−2.53) | +1.25 (2.80) |
| NCAAB | W10 | 720 (257) | **−0.70 (−0.46)** | −4.20 (−2.65) | +2.80 (1.85) |
| NCAAB | WX | 250 (101) | +6.50 (2.61) | **−2.34 (−1.03)** | +15.34 (4.76) |

- **Up to 10¢ wide, the mid is the right probability. Above 10¢, the truth sits between the mid and the ask, closer to the ask.**
- The NHL +1.84 on T5 is the S544-2 NHL points NO under-pricing; see §3.5.
- The live placer never sees books wider than 8¢ (`--max-spread 0.08`).
- In research, v2 keeps W10 at the mid and vetoes WX as unpriced. CLA-637's "width > 5¢ → VETO" would have thrown away 102 NBA and 781 NCAAB calibrated legs at T−30 (A3).

### 3.4 Quote age at decision time, and the width re-check of CLA-607/608/611/627 (H3 rejected)

**As-of replay (A3).** The decision is made at T−H with the newest quote available then. Rows are two-sided tight books split by the quote's age at that moment. Each cell shows hit − as-of mid in pp (z_game, legs).

| H (min before tip) | NBA T5, age ≤ 240 | NBA T5, age > 240 | NHL T5, age > 240 | NCAAB T5, age > 240 | EMPTY/OS at H: NBA / NHL / NCAAB |
|---|---|---|---|---|---|
| 360 | +0.17 (0.41, 5,817) | −1.54 (−1.12, 485) | +13.2 (3.19, 22) | +0.13 (0.12, 1,114) | −75.0 / −42.3 / −21.0 |
| 180 | +0.19 (0.44, 6,174) | −0.97 (−0.91, 839) | +4.92 (2.12, 177) | +0.67 (0.79, 1,151) | −75.0 / −50.5 / −19.5 |
| 90 | +0.01 (0.03, 7,333) | +0.05 (0.06, 1,047) | +0.25 (0.11, 242) | +0.57 (0.67, 1,181) | −68.0 / −47.2 / −17.9 |
| 30 | +0.16 (0.41, 8,214) | −0.52 (−0.57, 1,013) | +2.09 (1.02, 244) | +1.02 (1.33, 1,066) | −59.2 / −51.3 / −15.6 |

A two-sided tight quote that is hours old at decision time is as good as a fresh one in every tested sport and horizon. **Age is a REQUOTE trigger, because re-quoting costs nothing, never a veto or a shift.**

**Width re-check by market (A5).** The unit is the last pre-tip quote, which is what CLA-607/608/611/627 measured. Each cell shows hit − last mid in pp (z_game); the age bucket is the time from the last quote to tip.

| NBA market (brief it maps to) | > 360 min, all widths | > 360 min, T5 only | 90–240, T5 | 240–360, T5 |
|---|---|---|---|---|
| Points (607 drives/paint, 608 self-creation, 611 FT) | −15.31 (−2.84, 88) | **−8.86 (−2.30, 79)** | −1.00 (−0.66, 480) | −0.70 (−0.23, 114) |
| Rebounds (602, 624) | −8.09 (−1.41, 116) | +0.69 (0.27, 104) | −0.79 (−0.59, 545) | +0.91 (0.42, 163) |
| Assists (627 possession) | −8.32 (−1.90, 110) | −0.30 (−0.10, 98) | +0.04 (0.02, 400) | +1.11 (0.38, 106) |
| Threes (605) | −6.24 (−1.38, 83) | −1.77 (−0.46, 77) | +2.06 (1.49, 473) | −0.63 (−0.19, 118) |
| NHL points (613–622) | −6.47 (−1.64, 116) | +0.77 (0.23, 100) | +1.32 (0.91, 513) | +2.06 (0.84, 131) |

- The width filter removes most of the "> 6 h old" losses. **NBA points is the one survivor** (−8.86, z −2.30, 79 legs in 41 games), and it is consistent with CLA-608's points-only gradient.
- These are legs whose last tracker quote came more than 6 h before tip, so the tracker *stopped logging* them. The logger drops a leg when its model falls below 0.70 or the player goes Out/Doubtful (`logger.py:10,83`), so this is likely dropout selection rather than staleness. The as-of replay, which has no dropout selection, shows no NBA age effect.
- Action: keep the REQUOTE trigger (> 20 min). Mark a points leg whose tracker or pool row is more than 6 h old as `requote_required`, so it is never priced from that row.
- At |z| 2.3 with 278 looks this is far from any threshold.
- **MLB (CLA-629, > 90 min REQUOTE, z 3.7) is still not width-checked.** The tracker holds no MLB legs, and I found no on-disk MLB quote path with bids. It stays a REQUOTE trigger, which is harmless.

### 3.5 S637-2 (NHL points NO, falling mid): fragile; fold into S544-2 (H4 rejected)

**Boundary sensitivity.** The cell is NHL points NO, last quote ≤ 90 min before start, ≥ 120 min of history, drift between −3¢ and −1¢.

| Bucket definition | Legs (games) | Hit − last mid | z_game |
|---|---|---|---|
| Strict −3 < d < −1 (cents, rounded) | 130 (64) | +8.50 | 4.66 (date z 3.20) |
| Including d = −1.0 | 195 (81) | +7.69 | 4.47 |
| CLA-637 float comparison (−0.03 < d < −0.01) | 202 (81) | +6.21 | 3.39 (this exactly reproduces CLA-637) |

**Neighbouring buckets (strict; NHL NO).**

| Drift | Hit − last mid (legs, z) |
|---|---|
| ≤ −3¢ | +2.20 (148, 0.79) |
| (−3, −1)¢ | **+8.50 (130, 4.66)** |
| [−1, +1]¢ | +2.10 (364, 1.32) |
| (+1, +3)¢ | −1.33 (36, −0.26) |

The pattern is not monotone. A genuine "falling mid reverses" mechanism should show at least as strongly at ≤ −3¢.

**Horizon (executed v2 replay, `score681_h30.json` / `score681_h90.json`).** The flag computed from as-of quotes at T−30 gives +7.64 pp (z 3.99, 146 legs). At **T−90** it gives **+1.64 pp (z 0.57, 137 legs)**, and the inclusive version gives +3.08 (z 1.53).

**Early/late split (`s637_2_timing.py`).** This uses NHL NO legs with ≥ 60 min of quotes before T−90 and a last quote within 90 min of start, scored against the last mid.
- Late move (T−90 → last):
  - (−3, −1)¢: +1.10 (41 legs)
  - flat: +2.95 (630, z 2.24)
  - up > 1¢: +4.94 (41)
- Early move (first → T−90):
  - ≤ −3¢: +4.49 (141)
  - (−3, −1)¢: +3.83 (133)
  - flat: +3.29 (403, z 2.16)
  - up > 1¢: −6.91 (40)
- The only large cell, "early flat, late (−3, −1)", is 20 legs at +12.32.
- **The lift is the baseline NHL points NO under-pricing** (about +2–3 pp everywhere, S544-2), not a drift effect.

**Other cuts.**
- The cell is NO only (NHL YES points has 61 legs in total) and rungs 2+ (111 legs) and 3+ (19).
- It spans 111 players. Dropping the top 5 gives +9.32 (z 4.80), so it is not concentrated.
- Halves: +7.46 (z 3.29) to Dec 14, +10.95 (z 3.65 game, 1.69 date) after.
- Placebos are null: NBA all sides +1.03 (z 0.69, 520 legs); NCAAB −1.95 (z −1.02, 431).

**Walk-forward switch rule.** The rule: for NHL NO in (−3, −1)¢, use the first mid, switched on only when it helped on prior dates. It scores ΔBrier −0.000624 per leg, z −4.94, over 528 legs, with 98 switched on 14 dates. That looks strong, but it is mostly mechanical: on a cell that hits 97%, any higher p lowers Brier. The cell was also selected on all dates by CLA-637, so the walk-forward does not remove the selection leak.

**Verdict.**
- **Retire S637-2 as a separate lead and merge it into S544-2** (NHL points NO under-priced, 80–85¢ and above).
- Forward-test S544-2 directly: hit − mid on NHL points NO rung ≥ 2, last quote ≤ 90 min, by game.
- Player NO ceilings are not Kalshi-eligible (`fast_parlay_placer.py:369-370`). The only uses are Dabble "less" ranking and future research.

### 3.6 Exposure: placed legs and code paths

**Code (verified by reading).**

| Path | Guard | Lines |
|---|---|---|
| Pool build | `build_candidates` drops `spread > max_spread` (default 0.08). A missing bid becomes 0.0, so spread = ask and the leg is rejected. | `research/live_snipe/prewarm_pool.py:238-239,286,344-345,1270` |
| Placer | Refreshes every leg's market (`fetch_markets` → `refresh_leg`), then `standing_rule_problems` drops spread > 0.08. | `research/live_snipe/fast_parlay_placer.py:315-339,380-381,908,917,1065` |
| Tracker (research) | `cal_p` is ask-anchored, so empty books are logged on both sides with high `cal_p`. | `research/forward_tracker/logger.py:95,195` |

The real exposure is **research panels and anchors that use the CLA-470 ask fallback**, plus Dabble cross-checks. CLA-637 also listed pool builds, but they are guarded. It listed manual placement too; the fills file shows no manual leg from an empty book (below).

**Placed legs, game dates before Dec 27 (A7).**

| Book state at placement | Ticket-legs | Graded (`results.jsonl`) | Hit − mid |
|---|---|---|---|
| T5 | 3,936 (all placers) | 2,681 (181 games) | −1.64 (z −1.12) |
| W10 | 42 | 21 (4 games) | −42.4 (z −1.6) |
| WX | 17 | 5 | +19.6 |
| EMPTY / OS | **0** | — | — |
| No quote fields (GB-141/144 executors, older) | 3,764 | — | — |

**The 59 wide ticket-legs fall into three groups:**
- Dec 16 player NO ceilings (`D16_NOALT*`, `D16_NO3PT*`, `D16_NOSTLBLK`): a class now banned.
- Dec 16 in-game `D16_LIVE_*` tickets.
- Three Dec 26 evening `D26LATE_PROT_*` tickets at 20:08–20:15 PT, with `*PROT` YES legs at 77–89¢, so below the 96¢ research floor, and spreads of 6–8¢.

The 21 graded W10 ticket-legs are repeats of about 12 player-NO legs. Their loss belongs to the player-NO-ceiling class and is not evidence about width. **The empty-book trap never reached a real ticket.**

### 3.7 Operational observation (not research; counts only)

From `data/real_kalshi_combos.jsonl` (records with `placed` and `live` true, `ts_pt ≥ 2026-12-27T12:36`):

| Date | Fills | First / last (PT) | Labels | Requested stakes | Pre-bet verdict |
|---|---|---|---|---|---|
| Dec 27 | 14 | 13:39 / 20:06 | `D27_NBA_NO90_*`, `D27_NBA_YES90_*`, `D27_PM_PROT_*`, 1 untracked | $2.50, $3.50 | BLOCK (13), none (1) |
| Dec 28 | 10 | 04:32 / 06:43 | `D28_OPEN_*`, `D28_CONV_*` (50X–1000X) | $5.00 | BLOCK (10) |

`CLAUDE.md` still carries the Dec 27 12:36 PM hard override (research only, no live Kalshi bets). The pre-bet audit is advisory and always BLOCKs (CLA-297), so BLOCK by itself is not a stop.

I am not judging these fills. Blaine may have authorized them through Grok Bot. I flag them because the brief covers pre-bet auditing and the override is on disk.

One Dec 28 record (`D28_CONV_250X`) carries a `*PROT` assist leg at `side_ask` 0.66. That is far below the 96¢ research floor and below the placer's default `--min-price 0.80`, so that run must have lowered `--min-price`. I read no outcomes for these tickets.

---

## 4. How the by-sport topic combines with sharp-book steam, injury news and live state

This updates CLA-637 §5. All actions are PASS / REQUOTE / HOLD / VETO. **Nothing shifts the leg probability**, and the probability is always the *current two-sided Kalshi mid*.

### 4.1 Timeline (PT; every sport unless stated)

| Window | Odds API feed | Injury / lineup news | Kalshi book | Action |
|---|---|---|---|---|
| T−24 h to T−6 h (pool pre-build) | Featured lines (h2h/spreads/totals) are useful only as an alarm: NFL/NCAAF ITT drop ≥ 2.5 → HOLD (QB change, CLA-591). | Log only. | Empty books are common early (NCAAB first quote → tip median 1,428 min). | EMPTY/OS/WX → VETO `unpriced` (not a news hold). Recheck at the next build. |
| T−6 h to T−90 min (main build) | Use the pool's book p only as `book_unverified`-flagged context. `sharp_age_min` is the cache-file mtime (`prewarm_pool.py:589,598,606`), and no `last_update` field is parsed anywhere in `prewarm_pool.py` (grep: 0 hits). | NBA: an Out for the player or a teammate stamped after the quote → REQUOTE. NHL: goalie confirmation → HOLD on team-goal/total legs only (CLA-653: player points do not move). MLB: lineup/probable pitcher → HOLD. | Two-sided quotes of any age PASS at the as-of mid (§3.4). | REQUOTE if the quote is > 20 min old. |
| T−90 to T−10 (final build/placement) | Featured line move since the last build → REQUOTE that game's legs (steam passes 1:1 into the mid; CLA-635/655). | Same; HOLD 20 min after a stamp. This is *insurance*: CLA-653 measured no accuracy loss for quotes 0–20 min after an Out (+1.8 pp, 244 legs). | Refresh every leg (the placer already does, `fast_parlay_placer.py:917`). | Re-run all standing rules on the refreshed book. If a veto fires, switch player or game, never a tighter rung. Re-quote the whole ticket after any swap. |
| In-game | Not used. | — | NBA/NHL/MLB research rows: tape ≤ 60 s (NHL ≤ 20 s), quote ≤ 20 s, NHL 90 s freeze after a goal. | NFL/NCAAF/NCAAB in-game → VETO. NBA/NHL/MLB in-game legs stay research-only: live legs hit ~85% whatever the ask (CLA-644), and in-play placement costs −4.1 pp (CLA-641). |

**Odds API 5M plan budget** (*unverified estimate; the cost formula is general knowledge, credits ≈ markets × regions per call*):
- Featured markets: 3 markets × 2 regions per sport-poll, 6 sports, every 5 min, 24 h ≈ 10k credits/day.
- Player props: for example NBA, 10 events × 4 markets × 1 region every 5 min for the last 6 h ≈ 2.9k credits/day per sport.
- Either way this is far under 5M/month (`research/FREE_ODDS_SOURCES.md:234`). Credits are not the binding constraint.
- **The binding constraint is that the pool records no per-book update time.** Until `bookmakers[].markets[].last_update` is parsed and stored per leg, every sharp-age gate is cache age. CLA-182 also found the Odds API `last_update` behaves like a poll stamp (prior finding, not re-verified here).
- So book steam stays a REQUOTE trigger only.

### 4.2 By-sport card (v2 changes in bold)

| Sport | Book-state gate | Sharp steam | News | Live | Leg-class notes |
|---|---|---|---|---|---|
| NBA | **EMPTY/OS/WX → VETO unpriced; W10 → PASS at mid** | DK/consensus move → REQUOTE props in that game | Out after quote → REQUOTE; HOLD 20 min (insurance) | Research only | `*PROT` YES 96¢+. **Points rows > 6 h old → `requote_required`** (§3.4) |
| NHL | same | DK total line moves in only 17.7% of games (CLA-637), so read the juice; REQUOTE | Goalie → HOLD on team-goal/total legs | Research only; tape/quote ≤ 20 s, goal freeze | No `*PROT` series. **S637-2 retired → S544-2 shadow.** NO Over 9.5 boosters keep goalie/xG/ref filters |
| NFL | same | ITT drop ≥ 2.5 → HOLD; total drop ≥ 1.5 → S600 flag | QB stamp → HOLD 20 min; never backtest on ESPN NFL stamps | **VETO** | `*PROT` YES 96¢+; NFL level note (+1.29 vs close, CLA-637) is untested |
| NCAAF | same | ITT alarm inherited (no study) | Opt-out/QB → HOLD (*unverified timing*) | **VETO** | No `*PROT`; bowl spread NO caution |
| MLB | same | Kalshi K-ladder: last pre-game mid | Lineup/pitcher → HOLD | Research only | > 90 min REQUOTE (CLA-629, still not width-checked) |
| NCAAB | same (research only) | Research only | — | VETO | **Off live tickets.** Placebo arm |

---

## 5. Implementable output

### 5.1 Feature definitions (v2)

| Feature | Definition | Threshold / action |
|---|---|---|
| `book_state` | EMPTY: bid < 0.30 and 1 − bid ≥ 0.80. OS: bid < 0.30 otherwise. T5: width ≤ 0.05. W10: 0.05 < width ≤ 0.10. WX: width > 0.10. NO_QUOTE | EMPTY/OS/WX/NO_QUOTE → VETO `book_*`; T5/W10 → PASS on mid |
| `p_leg` | (ask + bid)/2 for T5/W10; **None** otherwise (no ask fallback) | — |
| `was_empty_earlier` | Any earlier quote of the leg was EMPTY/OS | Log flag `recovered_book`; no penalty |
| `quote_age_s` | Decision time − leg quote time | > 1,200 → REQUOTE (never VETO) |
| `requote_required` | NBA points pool/tracker row older than 6 h | REQUOTE before any pricing |
| `news_last_ts` | Latest ESPN/official stamp for own player, teammates or opposing starters | After `quote_ts` → REQUOTE; within 1,200 s of now → HOLD |
| `itt_move`, `total_move` | Current − open (Odds API consensus) | NFL/NCAAF ITT ≤ −2.5 → HOLD; total ≤ −1.5 → flag S600 |
| `book_move_since_quote` | Featured line changed since the leg's last Kalshi quote | REQUOTE |
| `book_age_s` | now − max per-book `last_update` (**to be added to the pool**; today only cache mtime exists) | > 600 s → `book_unverified` (log only) |
| `goalie_confirmed`, `lineup_confirmed` | NHL starter / MLB lineup posted | HOLD until true |
| `in_game`, `tape_age_s`, `live_quote_age_s`, `since_goal_s` | Live state; `in_game` recomputed at submit time (CLA-651) | NFL/NCAAF/NCAAB VETO; others HOLD when stale |
| `kalshi_drift` | Current mid − first mid (≥ 2 h of history) | NHL NO rung ≥ 2: log `S637_2_strict` / `S637_2_incl` (retired, kept for audit) |

### 5.2 Pseudocode (pre-bet, shadow)

```
for leg in pool(slate):                                   # core 6 only; NCAAB rows research-only
    standing_rules(leg)                                   # Protected Picks on; *PROT on YES props; PROT YES >= 0.96;
                                                          # no player NO on Kalshi; one booster per game
    st = book_state(leg.ask, leg.bid)
    if st in {EMPTY, OS, WX, NO_QUOTE}: VETO("book_"+st)  # unpriced, not news: switch player/game, never a tighter rung
    if leg.in_game: sport live row (NFL/NCAAF/NCAAB VETO; else tape/quote age, NHL goal freeze -> HOLD)
    if confirmations missing (NHL goalie for team legs, MLB lineup): HOLD
    if news within 20 min: HOLD;  if NFL/NCAAF itt_move <= -2.5: HOLD
    if quote_age > 20 min or news_after_quote or book_move_since_quote or requote_required: REQUOTE -> rerun all
    p = mid                                                # the only probability; no steam/news/age shift
    flags = {recovered_book, S637_2_*, S600_total_drop, book_unverified}   # log only
    write_shadow(leg, action, p, reasons, flags, live_effect="none")
after placement: immutable pre-bet snapshot = shadow row + fill; post-mortem joins outcome and tags each miss
    with one of {BOOK_EMPTY, STALE_QUOTE, NEWS_AFTER_QUOTE, ITT_ALARM, LIVE_TAPE_STALE, IN_PLAY, NONE}
Dabble (16 legs, Blaine places): rank by the matching two-sided Kalshi mid where one exists; an EMPTY Kalshi book
    is "no information" (fall back to the Dabble engine); replace, never remove, a vetoed leg; finish with exactly 16.
```

### 5.3 Prototype (executed)

`CLA-681_scripts/cla681_gate_v2.py`: standard library only, no network, no orders, no SQLite, no credentials.

- `gate(leg, now)` returns `(action, p_leg, reasons, flags)`. The `CFG` dict holds the §4.2 thresholds per sport.
- `--replay paths681.jsonl --horizon-min H` replays the tracker as of tip − H. A requote is simulated as taking the newest quote at that time.
  - Tracker NBA YES props are standard series, so the replay treats them as their `*PROT` twin (CLA-303: PROT mid = standard mid).
  - **The `prot_yes_sub96` cell therefore does not test the protected-contract rule.**
- `--pool` scores a live pool that already carries the §5.1 fields. `--score` prints hit − `p_leg` by sport × action × reason and flag, with game-clustered z.

Replay results (`score681_h30.json`, `score681_h90.json`). Vetoed rows are scored against the old CLA-470 anchor.

| Cell | T−30: legs, hit − p (z) | T−90: legs, hit − p (z) |
|---|---|---|
| NBA PASS | 6,357, +0.11 (0.26) | 5,730, +0.15 (0.32) |
| NCAAB PASS (research only) | 9,939, +0.01 (0.02) | 9,702, +0.13 (0.30) |
| NHL PASS | 1,508, +1.97 (1.93) | 1,483, +1.89 (1.83) |
| NBA VETO `book_empty` | 49, −73.96 (−2.46) | 35, −72.94 (−1.98) |
| NHL VETO `book_empty` | 23, −49.26 (−2.35) | 25, −45.12 (−2.34) |
| NCAAB VETO `book_empty` | 33, −18.03 (−1.34) | 35, −20.66 (−1.47) |
| NCAAB VETO `book_wx` | 270, +7.01 (2.94) | 303, +6.55 (3.15) |
| NHL flag `S637_2_strict` | 146, +7.64 (3.99) | 137, +1.64 (0.57) |
| NBA VETO `prot_yes_sub96` (proxy; see above) | 3,015, −0.24 (−0.35) | 2,709, −0.56 (−0.78) |

- Passed legs are calibrated at the mid in NBA and NCAAB at both horizons. NHL PASS shows the S544-2 NO under-pricing.
- The WX veto discards legs that hit *above* their mid: the veto is about an unknown anchor, not risk. Placement already excludes > 8¢.

### 5.4 Shadow-output schema (`cla681.live_sharp_by_sport.v2`)

```json
{
  "schema": "cla681.live_sharp_by_sport.v2",
  "built_at": 1799000000,
  "ticker": "KXNBAPTSPROT-27JAN03DETCHI-CHIJGIDDEY3-10",
  "side": "yes", "sport": "nba", "game_key": "27JAN03DETCHI",
  "ask": 0.97, "bid": 0.96,
  "book_state": "T5",
  "p_leg": 0.965,
  "quote_age_s": 340,
  "kalshi_drift": 0.012,
  "was_empty_earlier": false,
  "action": "PASS",
  "reasons": [],
  "shadow_flags": [],
  "live_effect": "none",
  "outcome": null,
  "anchor_for_scoring": 0.965
}
```

For live pools, extend the row with CLA-637's `news`, `book` (now with `book_age_s` from per-book `last_update`), `live` and `confirm` blocks, plus `requote_required` and `miss_tag`. `p_leg` is `null` whenever `book_state` is EMPTY, OS, WX or NO_QUOTE.

### 5.5 Promotion criteria

Nothing goes live without Blaine's explicit yes. The Dec 27 research-only hold applies, and the Dec 27+ results stay sealed.

1. **Book-state rule for research anchors and panels.** This is a correctness fix, not an edge: drop EMPTY/OS/WX rows from calibration panels instead of using the ask.
   - Proposed with Blaine's sign-off on the evidence here: 155 legs at hit 0.49 against an ask of about 0.94, never two-sided.
   - It needs no t ≥ 3 gate because it changes no live decision. The placer already enforces ≤ 8¢.
2. **W10 PASS in research** (reversing CLA-637's > 5¢ veto). Confirm forward: ≥ 300 W10 legs over ≥ 60 games with |hit − mid| ≤ 2 pp (t > −1). No live change, since the placer allows up to 8¢.
3. **S544-2 (absorbing S637-2).** Forward only, on the first unsealed slates after Blaine lifts the seal.
   - ≥ 400 NHL points NO legs (rung ≥ 2, last quote ≤ 90 min) over ≥ 60 games and ≥ 15 dates.
   - Hit − mid ≥ +2 pp with game-clustered t ≥ 3.0, the same sign in both halves, and the NBA/NCAAB placebo null.
   - Use: Dabble "less" ranking only. It never reaches a Kalshi ticket, because player NO is banned.
4. **NBA points `requote_required`.** Already harmless (it is a REQUOTE). Re-test forward with the as-of replay; drop it if the as-of > 6 h cell is |t| < 1 after 200 legs.
5. **Per-book `last_update` in the pool** (code change for Blaine to approve). Prerequisite for any sharp-age gate. Until then `book_unverified` stays log-only.
6. **Ledger.** Record family `live_sharp_by_sport_followthrough` (§7). S637-2 is retired into S544-2, and no new survivor is added.

---

## 6. Impact on winning each leg

| Goal | Effect |
|---|---|
| Protected star floors (`*PROT` YES, NBA/NFL) | No probability change. An empty or one-sided book on the 96¢+ rung is unpriced: switch to another player's 96¢+ rung, never a tighter rung on the same player. Requote after any teammate Out. |
| Right-tail breakouts | No steam or age boost in any sport (§3.4; CLA-637 §4.3). |
| Independent extreme tail-total/spread boosters | One per game. Requote after a featured-line move. Prefer flat-line games when asks are equal (CLA-637 NCAAB variance note). NHL boosters keep goalie confirmation. |
| Dabble 16-leg accuracy | Use the two-sided Kalshi mid as the cross-check where one exists. **Empty Kalshi books are not a warning**: fall back to the Dabble engine, do not veto on them. For NHL "less", S544-2 is the shadow ranking aid. Always exactly 16 legs; replace, never drop. |
| Combo multiplier efficiency | Unchanged. Placer refresh plus the ≤ 8¢ spread filter already excludes empty books. Requote the whole ticket after any swap (GB-145). |
| Pre-bet / post-mortem audit | Add `book_state`, `p_leg` (null if unpriced), `quote_age_s`, `was_empty_earlier`, `requote_required` and `miss_tag` to the immutable snapshot. Re-run research calibration panels with EMPTY/OS/WX rows removed. Stakes stay as Blaine requests, in dollars. |

---

## 7. Multiple-testing ledger (family `live_sharp_by_sport_followthrough`)

| Block | Looks |
|---|---|
| `analyze681.py` (A1 states, A2 recovered, A3 horizons, A5 age × width × market, A6 S637-2 cuts, A7 placed) | 183 (listed in `res681.json` → `ledger`) |
| `analyze681b.py` (empty-book share, wide-book anchors 27, S637-2 buckets/rungs/players 8, boundary 3) | 39 |
| `s637_2_timing.py` | 10 |
| v2 replay score cells (T−30 and T−90) | 46 |
| **Total** | **278**; Bonferroni 5% two-sided needs \|z\| ≥ 3.74 |

**Cells over 3.74:**
- S637-2 strict at the last quote (z 4.66 game, 3.20 date), its walk-forward switch (−4.94) and its T−30 flag (3.99 strict, 4.25 inclusive).
  - All are re-cuts of a cell that CLA-637 chose on the same legs.
  - All fail at T−90 and in the early/late split.
  - **Not promotable.**
- NCAAB WX hit − bid (4.76) is descriptive: the bid was never a candidate anchor.

---

## 8. Limitations and what I could not verify

- **Coverage.** The tracker covers NBA props, NCAAB lines and NHL points only. NFL, NCAAF and MLB book-state and age claims are inherited from earlier briefs or marked unverified. MLB's CLA-629 quote-age result is still not width-checked.
- **ESPN coverage.** `ev.jsonl` has no Dec 9, 22, 23, 24 or 26 rows and no NHL events, so the news join is NBA-only and partial. It also measures ESPN item stamps, not Kalshi book events.
- **Empty-book counts are small:** 155 legs in about 41 game clusters. The conclusion (never two-sided, both asks high, coin-flip outcomes) rests on structure, not on a test statistic.
- **Tracker selection.** The logger only sees legs where `max(model_p, cal_p) ≥ 0.70` and the player is not Out/Doubtful. Dropout-driven "staleness" cannot be separated from model or status exits without a pool-side record.
- **Replay simplifications.** A requote is simulated as the newest as-of quote, and news, book-move and live fields are absent from the tracker. So the replay tests only the book-state, age and drift parts of the gate. NBA YES rows are standard-series proxies for `*PROT`.
- **Placed legs.** 3,764 placed ticket-legs carry no quote fields. Outcomes exist only for legs whose tickers the tracker settled.
- **Operational fills (§3.7).** I cannot see from disk who authorized them.
- **Odds API.** The cost estimate in §4.1 is general knowledge. The per-book `last_update` semantics come from CLA-182 and were not re-checked here.

---

## 9. Files

- Report: `research/claude_architect/reports/cla-681_live_and_sharp_market_integration_follow_through_on_report_c.md`
- `research/claude_architect/reports/CLA-681_scripts/`:
  - `build_paths681.py` → `paths681.jsonl`: 32,356 settled legs with full pre-tip quote paths, player, team and outcome, in true UTC epoch.
  - `analyze681.py` → `res681.json` (A1–A7 and the 183-look ledger).
  - `analyze681b.py` → `res681b_stdout.txt` (empty-book test, wide-book anchors, A5 table, S637-2 composition, placed wide legs, post-hold fill counts).
  - `s637_2_timing.py` (early/late drift split; output quoted in §3.5).
  - `cla681_gate_v2.py` (executed prototype) → `shadow681_h30.jsonl`, `shadow681_h90.jsonl`, `score681_h30.json`, `score681_h90.json`.
  - `hello.py` (scratch tabulation of markets and ESPN event types; it could not be deleted, see §2).
- Production code was read, not modified: `research/live_snipe/prewarm_pool.py`, `research/live_snipe/fast_parlay_placer.py`, `research/forward_tracker/logger.py` (line numbers as read at about 07:10 PT, Dec 28).
