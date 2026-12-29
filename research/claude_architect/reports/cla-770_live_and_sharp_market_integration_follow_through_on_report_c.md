# CLA-770 — Live and sharp-market integration: follow-through on CLA-733 (failure-mode review of CLA-707 "Current gaps"), pass 2

Claude Architect, Worker 6. Written Dec 28, 2026, about 09:50–10:40 AM PT. Research, spec and prototype only. I placed no bets, sent or accepted no RFQs, opened no SQLite database or `-wal`/`-shm` file, edited no production code, restarted no daemon and made no commit or push. No secrets were read or printed.

**Holdout.** Every graded number comes from games on Dec 1–26, 2026. No result for a game on Dec 27 or later was opened.

**Tools.** Every number comes from inline `jq` over read-only extracts that earlier briefs made (programs in `CLA-770_scripts/README.md`). `python3` needs approval in this runner, so `CLA-770_scripts/cla770_live_layer.py` is a desk-checked port that **has not been executed**.

**Personas.** Devon built the joins and the replays. Maya red-teamed CLA-733 and this pass (§8). Sora wrote the exploration notes (§10).

**Scope.** NBA, NHL and NFL legs appear in the placed-leg file. NCAAB appears only where it is being excluded. There are no MLB or NCAAF rows in the quote-path panel, and nothing from soccer, tennis or UFC.

---

## 0. Bottom line

CLA-733 tested CLA-707's gate and ticket rules on settled data, but it did so at **one moment**: the last quote before tip. It never asked:

- what the live layer (Kalshi steam, sharp-book steam, injury news, in-game state) adds or removes for the legs its strict v3 gate keeps;
- whether its corrections still hold at the time a ticket or Dabble slip is actually built.

This pass answers both on graded December data.

1. **The live/sharp layer cannot see any leg the strict v3 gate keeps.**
   - The v3 gate keeps 335 placed ticket-legs (156 unique legs): `*PROT` anchors at 96c+, game-line NO boosters and core game lines.
   - Every one of the 335 has **no tracker steam, no tracker quote age and no last tracker mid** (0 of 335). The quote-path panel HZ also holds no `*PROT` series and no non-NCAAB game line.
   - The only live inputs on these legs are the placer's own quote at submit and, for NBA anchors, the ESPN teammate-news join.
   - So today any steam gate on a compliant ticket is **NOT_EVALUATED, never PASS** (§3.1). This is the main gap. Spec L770-1 closes it with the placer's own 60-minute quote path, using GET requests only.
2. **The live signals would not have saved any one-miss loss. The static v3 rules catch all of them.** CLA-733 found 18 tickets that lost on exactly one leg (15 distinct legs; one Dec 25 Giannis rebounds `*PROT` leg at 90c accounts for 4 of the tickets). For those 18 missed legs:
   - none was in play or inside the first 20 minutes of the game;
   - none carried news that was public but missing from our snapshot;
   - where tracker steam existed (6 legs) it was 0 to −2c, never a clear move against;
   - the 2 legs with known teammate news were player NO ceilings, which v3 already blocks.

   Every one of the 18 is caught by a static v3 rule (§3.6). **Compliance first; live gates second.**
3. **Re-picking a unit at placement time does not help, and it tends to hurt** (§3.2). This tests A733-1's accuracy pick at build time against a fresh pick at the last quote. The pick changes in 14–17% of units.
   - **Build pick at E (about 6 h out):** in 178 units the build pick hit **97.2%** and the leg that led at placement hit **94.9%** (z −1.15).
   - **Build pick at F (about 11 h out):** 140 units, **94.3% vs 89.3%** (z −1.30).
   - Brier is worse for the re-pick in 3 of 4 half-sample cells.
   - The losing case is the classic one: the build pick fell while another leg rose. In that case the risen leg hit 86.4% and 77.8% (E and F builds) against a last mid near 94–95%.
   - **Shadow rule S770-2 ("sticky pick"):** keep the build pick unless it fails a hard gate at re-quote. Never switch to a leg because it rose. This is not promoted: the z values are below 2 and E-build H2 reverses (+0.45).
4. **Dabble 16 at a realistic build time is calibrated** (§3.4). CLA-733's no-NCAAB shortfall (15.08 real hits against 15.41 expected) was measured on last pre-tip quotes, including games that tip before Blaine's slip would be built. This pass rebuilds the slips at **2:30 PM PT** (the NHL goalie-report time in the standing orders), using only games tipping at 3:00 PM or later and the latest quote available at 2:30 PM.
   - The rebuilt slips average **15.36 real hits against 15.38 expected** (11 full slips of 19 dates, z −0.09).
   - 5 slips went 16/16 against 5.94 expected.
   - A quote-age cap of 180 minutes *hurts*: 10 full slips and 15.00 against 15.33 (z −1.47).
   - **M733-1's "NBA 97c+ shrink" is not supported at build time.** The NBA 97c+ legs placed against 1c-wide books flip from 87.0% (23 legs, last quote) to 100% (22 legs, build quote). That is noise, so M733-1 is re-based on build-time quotes and keeps no ranking effect.
5. **Sora's NBA 97c+ microstructure hypothesis is null on movement, with a weak staleness lean** (§3.3). Sample: 164 legs, 79 games, 95.1% hit against a 97.4% mid.
   - **Moved vs static quotes:** 94.7% vs 95.2%, no difference.
   - **Last quote 60+ minutes before tip:** 93.2% (44 legs, z −1.10), against 95.8% when fresh (120 legs, z −0.86).
   - **1c-wide books:** 92.1% (38 legs, z −1.27).
   - None of these is near significance, so they are recorded as a monitor only.
6. **RFQ markup does not depend on how early the ticket is placed** (§3.5). Sample: 127 pregame fills on 11 dates, with CLA-733's ln maxg control.
   - Lead to the first tip: b +0.115 (t 0.75).
   - Lead spread across games: b −0.136 (t −1.22).
   - ln maxg keeps its sign (+0.242, t 1.79).
   - A733-2 is unchanged, and timing earns no fill premium or discount.
7. **The gap at the start of the game is real, but in-game legs are already blocked** (§3.1).
   - Compliant legs placed 0–20 minutes before tip hit 88.0% against a 91.5% ask (25 legs, z −0.53). Every earlier bucket is at or above the ask.
   - In-play legs that v3 blocks: `*PROT` YES hit 70.4% against 84.3% (27 legs, 3 games), and player NO ceilings 82.4% against 86.0%.
   - In-play game-line NO hit 87.7% against 86.9%, at the ask. So the in-play block costs nothing in accuracy on boosters, but it is not losing money there either.
8. **A width hold would hit anchors hardest.** 27 of the 44 unique placed anchors (61%) were bought against 5–7c-wide books, and all 27 hit (ask 97.3%).
   - The research v3 rule `REQUOTE_WIDE` (width > 4c) would have held all 27. The placer's own `max_spread` of 8c passes them.
   - With 44 of 44 anchors hitting there is no accuracy evidence either way, so this is a **supply** finding.
   - **L770-3:** for `*PROT` 96c+ anchors, a wide book means re-quote once and then place at the ask. It is never a block.

**Verdict.** Nothing is promoted, no live rule changes, and the research-only hold stands. This pass adds:

- three spec items for the live layer on compliant tickets (L770-1 to L770-3);
- two shadow logs (S770-1 for the live state of the compliant sub-ticket, and S770-2 for the sticky pick);
- one re-based monitor (M733-1 → M770-1).

The multiple-testing ledger adds 89 looks with 0 promotions (§9).

---

## 1. What CLA-733 left open, and what this pass tested

| # | CLA-733 item | Live/sharp question | Test | Verdict |
|---|---|---|---|---|
| G1 | S733-1 compliant sub-ticket (v3-strict kept legs) | Which live inputs exist on those legs at placement, and what do they show? | Q1: A1 × l765 join (9,235 of 9,761 ticket-legs) | Steam-blind on 335 of 335. Hit at or above the ask except 0–20 min before tip |
| G2 | A733-1 accuracy-first unit pick | Built hours early, should the pick be redone at the last quote? | Q2, Q2b, Q7: HZ F/E/L paths, paired units, halves | Re-pick is worse in direction (z −1.15 / −1.30); sticky-pick shadow |
| G3 | M733-1: NBA 97c+ about 2 pp under the mid | Is it quote staleness, quote movement or book width (Sora §11)? | Q3 | Movement null; staleness and 1c width lean negative; nothing significant |
| G4 | Dabble 16 without NCAAB: 15.08 vs 15.41 | Does it hold at a real build time (2:30 PM PT, as-of quotes)? Does a staleness cap help? | Q4: 7 variants × 19 dates | Calibrated at build time; the 180-minute cap hurts |
| G5 | A733-2 markup on ln maxg | Do makers charge for placing early (news risk) or late? | Q5: OLS with date-clustered SE | Timing null |
| G6 | T8: 18 one-miss losses all on v3-blocked legs | Would a live gate have caught them earlier or anyway? | Q6 | No live signal on any of the 18 |
| G7 | v3 `BLOCK_INPLAY`, `REQUOTE_WIDE` | What do those rules cost on compliant classes? | Q1 | In-play boosters at the ask; the width hold would idle 61% of anchors |

---

## 2. Data and method

### 2.1 Inputs (read-only; no SQLite)

`R` = `research/claude_architect/reports`.

| Short | Path | Content |
|---|---|---|
| A1 | `R/CLA-696_scripts/a1_legs.jsonl` | 9,761 graded ticket-legs on 263 tickets, Dec 1–25, with the CLA-696 gate action and class (used by CLA-733) |
| L765 | `R/CLA-765_scripts/l765.jsonl` | 10,953 placed legs with placer quote (`mid`, `qc`), tracker steam (`mnow`, `m60`, `age`), ESPN teammate news (`tmN`, `tmK`), news-in-flight (`nkall`), `live020` and placement epoch `T` |
| HZ | `R/CLA-648_scripts/hz648.jsonl` | 81,641 graded quote-horizon rows (F about 11 h, E about 6 h, L = last pre-tip; `ld` = minutes before tip), Dec 3–26. NBA props, NHL props and NCAAB game lines only |
| TIPS | `R/CLA-641_scripts/tips.jsonl` | Kalshi game code → tip time (PT) |
| FILLS, TLL | `R/CLA-641_scripts/fills_rows.jsonl`, `tl_lead.jsonl` | RFQ fills (fill price `P`, Π ask `A`, `n`, `maxg`, `live`) and per-leg minutes before tip at placement |

The A1 × L765 join key is the ticket's middle id segment plus the market: `tk.split("-")[1] + "|" + m` ↔ `ticket + "|" + tk`. 9,235 of the 9,761 A1 legs join, and all 335 v3-kept legs join.

### 2.2 Definitions

- **v3-kept (compliant).** `ANCHOR_OK` (`*PROT` YES, ask ≥ 0.96), `BOOSTER_OK` (game-line NO), and `CORE_OK` on game lines. This is CLA-733's v3-strict set.
- **Unit.** As in CLA-733: game + player token for props, and game + `GL` for game lines.
- **Tight candidate.** 0.90 ≤ ask < 1, bid ≥ 0.30, width ≤ 4c, and 0 < mid ≤ ask (CLA-733 T2).
- **Build pick B.** The highest-mid candidate at horizon E or F. **Placement pick P** is the highest-mid candidate at L, among legs that are tight at both horizons.
- **Dabble build time.** 2:30 PM PT on the slate date. The slip may use only games tipping at or after 3:00 PM.
  - Each leg's as-of quote is the latest HZ horizon row whose quote time (tip − `ld`) is at or before 2:30 PM.
  - Then: best mid per unit, at most 2 legs per game, top 16 by mid, mid ≥ 0.90, no NCAAB. Slips that are not full are SHORT and are never padded.
- **Statistics.**
  - z values are game-clustered (Σ(y − p) / √Σ_g(Σ_g(y − p))²), or clustered by slip for Dabble.
  - Brier = mean (y − p)².
  - H1 = Dec 1–16 and H2 = Dec 17–26.
  - No test fits a parameter and then scores on the same data. Q5's coefficients are descriptive.

---

## 3. Results

### 3.1 Live inputs on the compliant legs (Q1, `q1_kept_live_coverage.json`)

**Coverage at the ticket-leg level (335 v3-kept legs):**

| Gate class | Ticket-legs | Tracker steam / age / last mid | Placer mid at submit | Teammate news joined (`tmK`) | News in flight |
|---|---|---|---|---|---|
| ANCHOR_OK (`*PROT` 96c+) | 109 (all NBA) | **0 / 0 / 0** | 106 | 43 true, 66 null | 0 |
| BOOSTER_OK (game NO) | 126 (NBA 105, NHL 13, NFL 8) | **0 / 0 / 0** | 112 | null on all | 0 |
| CORE_OK game lines | 100 (NBA 52, NHL 45, NFL 3) | **0 / 0 / 0** | 99 | null on all | 0 |

For comparison, the tracker carries steam on 637 `CORE_OK` player NO legs, 620 unprotected YES legs and 1,604 `BOOSTER_ONLY` legs. In other words, **the steam inputs sit on exactly the classes the standing orders forbid, and are missing on every class they allow.**

**Hit rate by placer quote class (unique legs, first placement):**

| Class | Quote at submit | n | Games | Hit | Ask | z vs ask |
|---|---|---|---|---|---|---|
| Anchor | WIDE 5–7c | **27** | 18 | 100 | 97.3 | +3.88 |
| Anchor | OUT_OF_BAND | 8 | 6 | 100 | 99.0 | — |
| Anchor | TIGHT | 6 | 6 | 100 | 96.3 | — |
| Anchor | other | 3 | 3 | 100 | 96.3 | — |
| Booster | TIGHT | 67 | 25 | 86.6 | 87.3 | −0.15 |
| Booster | EMPTY_BOOK | 4 | 2 | 100 | 87.3 | — |
| Core game line | TIGHT | 39 | 19 | 94.9 | 91.9 | +0.74 |
| Core game line | EMPTY_BOOK | 2 | 2 | 100 | 90.0 | — |

The +3.88 for anchors is mechanical: they hit 27 of 27 at a 97.3% ask, so the expected misses were only 0.7. It is not evidence of edge.

**Hit rate by minutes before tip at placement (unique compliant legs):**

| Lead | n | Games | Hit | Ask | z |
|---|---|---|---|---|---|
| 0–20 min | 25 | 10 | **88.0** | 91.5 | −0.53 |
| 20–60 | 22 | 13 | 90.9 | 89.6 | +0.23 |
| 60–180 | 53 | 24 | 94.3 | 91.2 | +0.71 |
| 180+ | 56 | 21 | 94.6 | 92.0 | +0.67 |

**Teammate news on anchors.** With Out/Doubtful teammate news before placement, 18 of 18 hit (ask 97.6%). Without it, 26 of 26 hit (ask 97.3%). News neither hurt nor helped. That is consistent with CLA-708 and CLA-653: news is priced in.

**In-play legs that v3 blocks (unique, by class):**

| Class | n | Games | Hit | Ask | z | First 20 min after tip / later |
|---|---|---|---|---|---|---|
| `*PROT` YES | 27 | 3 | **70.4** | 84.3 | −1.08 | 25.0 (8 legs) / 89.5 (19) |
| Player NO ceiling | 153 | 20 | 82.4 | 86.0 | −1.07 | 78.1 / 83.5 |
| Unprotected YES | 85 | 22 | 84.7 | 87.6 | −0.84 | 80.0 / 85.0 |
| Game-line YES | 40 | 12 | 85.0 | 87.1 | −0.36 | 77.8 / 87.1 |
| Game-line NO | 65 | 21 | 87.7 | 86.9 | +0.31 | 84.6 / 88.5 |

**Reading.**

- The compliant classes have no live inputs. Any pre-bet steam or staleness check on them today would emit `NOT_EVALUATED`, and CLA-650 showed what happens when that is read as `PASS`.
- On these legs the only measurable failure is the last 20 minutes before tip (−3.5 pp, n 25) and the first minutes after it. Both are clock problems, not steam problems. The clock rules are `BLOCK_INPLAY` recomputed at submit (CLA-649, CLA-651) and the CLA-641 rule against legs placed after start.
- The in-play block costs nothing on game-line NO (at the ask), but it is right on everything else. Keep it.

### 3.2 Unit pick: build time against placement time (Q2, Q2b, Q7)

**Paired units where the build pick and the placement pick differ:**

| Build horizon | Units (≥ 2 candidates) | Pick differs | Build pick: mid at build → last / hit | Placement pick: last mid / hit | z (P − B) | Without NCAAB: n, hit B / P, z |
|---|---|---|---|---|---|---|
| E (about 6 h) | 1,264 | 178 (14%) | 95.1 → 94.6 / **97.2** | 95.2 / **94.9** | −1.15 | 84: 96.4 / 95.2, −0.38 |
| F (about 11 h) | 809 | 140 (17%) | 93.8 → 93.0 / **94.3** | 93.9 / **89.3** | −1.30 | 124: 93.5 / 87.9, −1.30 |

**Why the pick flips (Q2b).** Each cell is n, then build-pick hit, then placement-pick hit:

| Cause | E | F |
|---|---|---|
| Build pick fell ≥ 1c, P flat | 42 · 97.6 · 95.2 | 32 · 93.8 · 93.8 |
| P rose ≥ 1c, build pick flat | 65 · 96.9 · 95.4 | 60 · 91.7 · 90.0 |
| **Both (B fell and P rose)** | **22 · 100 · 86.4** | **27 · 100 · 77.8** |
| Tick-level reshuffle | 49 · 95.9 · 98.0 | 21 · 95.2 · 95.2 |

**Walk-forward halves (Q7).** No parameters are fitted, so each half is a clean replication. The Brier column is build pick → placement pick, both scored at the last mid.

| Build | Half | Differ | Hit B / P | z (P − B) | Brier ×10⁴ |
|---|---|---|---|---|---|
| E | H1 | 122 | 98.4 / 94.3 | −1.89 | 182 → 541 |
| E | H2 | 56 | 94.6 / 96.4 | **+0.45** | 530 → 356 |
| F | H1 | 60 | 93.3 / 88.3 | −0.83 | 630 → 1,069 |
| F | H2 | 80 | 95.0 / 90.0 | −1.00 | 490 → 906 |

Over all units (including those where the pick does not change), sticky against re-pick is 95.0 / 94.5 (E-H1), 96.3 / 96.6 (E-H2), 93.2 / 92.4 (F-H1) and 96.1 / 95.2 (F-H2).

**Reading.**

- A leg that rises to the top of its unit between build and placement does not hit at its new mid. This matches CLA-765 (buying again after a rise: −9 pp) and CLA-725 (build mids are less calibrated than last mids, *for the same leg*).
- That second point is not a contradiction. The last mid is the better probability for any given leg. But choosing *which* leg by the last mid is choosing on noise, a winner's-curse selection.
- The effect is not significant (best |z| 1.89, and E-H2 reverses), so this is shadow-only.
- **S770-2 sticky pick:** freeze the unit pick at build time. At placement, re-quote that leg only, and replace it only if it fails a hard gate (mid < 0.90, `*PROT` ask < 0.96, in play, own-player news, or no two-sided book). When a replacement is needed, use A733-1 on the fresh quotes and log `repick_reason`.

### 3.3 NBA 97c+ top band: movement, staleness and width (Q3)

Sample: HZ last quotes, tight, NBA mid ≥ 0.97. All rows are 164 legs in 79 games: 95.1% hit, 97.4% mid, z −1.38, Brier 469 ×10⁻⁴.

| Split | Cell | n | Games | Hit | Mid | z | Brier ×10⁴ |
|---|---|---|---|---|---|---|---|
| Movement (E/F → L, ≥ 1c) | moved | 38 | 29 | 94.7 | 97.4 | −0.72 | 505 |
| | static | 126 | 72 | 95.2 | 97.4 | −1.15 | 458 |
| Last-quote age | 0–60 min before tip | 120 | 69 | 95.8 | 97.4 | −0.86 | 402 |
| | 60+ min before tip | 44 | 34 | **93.2** | 97.4 | −1.10 | 650 |
| Width | 1c | 38 | 29 | **92.1** | 97.7 | −1.27 | 756 |
| | 2–4c | 126 | 71 | 96.0 | 97.3 | −0.74 | 382 |
| Side | NO / YES | 146 / 18 | 72 / 16 | 95.2 / 94.4 | 97.4 / 97.4 | −1.25 / −0.56 | 461 / 535 |

Controls:

- NBA 93–97c: moved 95.0% (n 361) and static 94.1% (n 730), both within 1 pp of the mid.
- NHL 93c+: 95.5% against 94.3% (n 110), with no cell below its mid by more than 0.4 pp.

**Reading.** Sora's hypothesis, that makers' default 98–99c quotes are stale, is not supported on movement. Static and moved quotes behave the same. The two leans are a last quote more than an hour old and a 1c-wide book at 98–99c. They are about −4 to −5 pp, but on 38–44 legs and at |z| ≤ 1.3. They become **M770-1** monitor cells, not rules.

### 3.4 Dabble 16 at the real build time (Q4, `q4_dabble16_build_time.json`)

19 slate dates, no NCAAB, at most 2 legs per game, exactly 16 legs or SHORT.

| Variant | Full 16s | Exp. hits | Real hits | Leg hit / mid | z (slip) | 16/16 real (exp.) | Median quote age |
|---|---|---|---|---|---|---|---|
| L, width ≤ 4, all games (**CLA-733 reproduced**) | 12 | 15.41 | 15.08 | 94.3 / 96.3 | −1.42 | 3 (6.70) | — |
| L, width ≤ 2, all games | 12 | 15.35 | 14.92 | 93.2 / 96.0 | −1.86 | 2 (6.31) | — |
| L, width ≤ 4, games tipping ≥ 3:00 PM | 12 | 15.37 | 15.25 | 95.3 / 96.1 | −0.51 | 5 (6.46) | — |
| **2:30 PM as-of, width ≤ 4** | **11** | **15.38** | **15.36** | **96.0 / 96.1** | **−0.09** | **5 (5.94)** | 137 min |
| 2:30 PM as-of, width ≤ 2 | 11 | 15.35 | 15.36 | 96.0 / 95.9 | +0.12 | 4 (5.76) | 137 |
| 2:30 PM, quote age ≤ 360 min | 11 | 15.37 | 15.36 | 96.0 / 96.1 | −0.02 | 5 (5.86) | 137 |
| 2:30 PM, quote age ≤ 180 min | 10 | 15.33 | **15.00** | 93.8 / 95.8 | −1.47 | 3 (5.13) | 77 |

Slip mix at 2:30 PM: 117 NBA and 59 NHL legs. Only 2 of 176 built legs fell 2c or more between build and last quote (both hit), so a post-build re-check of a Dabble slip has almost nothing to act on.

NBA 97c+ legs on 1c-wide books inside the slips: 23 legs at 87.0% on last quotes (mid 97.7%), but 22 legs at 100% on 2:30 PM quotes (mid 97.5%). These are largely different legs, and the two results contradict each other. That is noise.

Dates that were SHORT at 2:30 PM: Dec 4, 7, 9, 11, 13, 18, 22 and 25.

**Reading.**

- The CLA-733 shortfall comes from building on last quotes, including games that tip before a 2:30 PM slip would exist. Restricting to games tipping at 3:00 PM or later halves it (−0.12 hits), and using as-of quotes removes it (−0.02).
- At the real build time, the mid is a calibrated Dabble leg probability. The slip expects about 15.4 hits, and about 30% of full slips go 16/16 (5 of 11, against 5.9 expected).
- **Do not add a quote-age cap.** The 180-minute cap removes good legs and forces lower-mid fillers. One look, z −1.47.
- SHORT stays the answer on 8 of 19 dates. Never pad.
- **Caveat (Maya):** HZ has only three snapshots per leg, so a "2:30 PM as-of" quote is on median 137 minutes old. A real build reads live quotes. This replay is a conservative lower bound on freshness.

### 3.5 Does placement timing move the RFQ markup? (Q5)

Model: y = ln(fill P / Π ask) on 127 pregame fills (no in-play leg and every leg with a known lead), 11 dates. SEs are date-clustered.

| Term | b | SE (cluster) | t |
|---|---|---|---|
| const | −0.609 | 0.515 | −1.18 |
| ln n | 0.307 | 0.165 | 1.86 |
| ln maxg | 0.242 | 0.135 | 1.79 |
| ln(1 + hours to first tip) | 0.115 | 0.154 | 0.75 |
| Hours between first and last tip | −0.136 | 0.111 | −1.22 |

Mean residual by first-tip lead: 0–60 min +0.007 (74 fills), 60–180 +0.102 (19), 180–360 −0.072 (34).

**Reading.** Makers do not price our timing. Placing early costs nothing at the fill (CLA-648 found the same without the concentration control), so the choice of when to place stays an **accuracy** choice:

- after the injury checks;
- outside the last 20 minutes before tip;
- for NHL, after the goalie reports.

A733-2 keeps only `ln n` and `ln maxg`.

### 3.6 Live context of the 18 one-miss losses (Q6)

| Miss leg (copies) | Class / gate | Lead (min) | Quote at submit | Steam (c) | News |
|---|---|---|---|---|---|
| G. Antetokounmpo REB 7+ `*PROT` at 90c (4 tickets) | prot < 96 | 49–50 | WIDE 5–7c, mid 87.5 | none | no teammate news |
| OKC `BSTIRTZ` PTS 14+ `*PROT` at 80c | prot < 96 | 364 | WIDE, mid 77.5 | none | none |
| 4 player NO ceilings (NHL PTS/AST, NBA PTS/STL) | BOOSTER_ONLY | 24–273 | tight / empty | 0 / none | 2 with known teammate news |
| 5 unprotected YES props (3 with no clock) | unprot / no clock | 56, 397; 3 null | tight / no row | 0 | none |
| 2 NCAAB game legs | NCAAB | 127, 334 | tight | −1, −2 | — |
| 2 other no-clock legs (NBA moneyline, NHL AST) | no clock | — | — | — | — |

Totals: 0 legs in play, 0 with news in flight, 0 with steam against of 3c or more. All 18 are covered by a static v3 rule. The `*PROT` legs under 96c also had placer mids 2.5–3c below the ask, so the CLA-739 twin-mid rule would have flagged them as well.

---

## 4. Specification: the live layer for CLA-733's compliant ticket and Dabble slip

All items are shadow or spec. Nothing goes live without Blaine's yes.

### 4.1 Order at the placement second

```
for each compliant leg (v3-strict kept, one per unit, sticky build pick S770-2):
  0. static v3 rules (CLA-707 + A733-3 fixtures)            -> BLOCK if any fail
  1. clock: in_play = now >= tip_from_schedule (not pool phase)  -> BLOCK_INPLAY
           0 <= minutes_to_tip < 20                          -> HOLD_LATE (place earlier next wave; never chase)
  2. own-player status change since build (ESPN / guardian)  -> BLOCK_OWN_NEWS
     teammate or opponent starter Out within last 20 min     -> HOLD_NEWS (re-quote after 20 min, use new mid)
  3. re-quote (GET, <= 120 s old):
       *PROT anchor: ask < 0.96 -> BLOCK_PROT_UNDER_96; width > 4c -> re-quote once, then place at ask if ask >= 0.96 and width <= 8c (L770-3)
       core / booster: width > 4c -> HOLD_REQUOTE; mid < 0.90 (core) -> BLOCK
  4. Kalshi own-path steam (L770-1): k_move_60 = mid_now - mid_60m (placer cache)
       |k_move_60| >= 0.02 -> REPRICE: p_leg = mid_now (never the build mid); re-run step 3 floors
       no 60-min history -> steam_status = NOT_EVALUATED (never PASS)
  5. sharp book (Odds API, game lines only, L770-2): book_move_aligned = line move since build in the leg's direction
       book_move against >= 1.0 pt (spread/total) and Kalshi mid unchanged (|k_move_60| < 0.01) -> HOLD_REQUOTE 2 min
       after hold: use the new Kalshi mid; no boost, no extra block (CLA-643: mid absorbs DK move)
       book stamp older than 15 min or missing -> sharp_status = STALE / NOT_EVALUATED
  6. p_leg = re-quoted mid; ticket audit = Π p_leg, maxg, markup_log_est, fill_mult_est (A733-2)
```

No step boosts a leg. Every live input only **holds, re-prices or blocks**, because every live/sharp family in the sub-index (CLA-586 to CLA-766) has 0 promotions as an edge.

### 4.2 New features

| Feature | Definition | Source and staleness |
|---|---|---|
| `k_move_60` | Kalshi mid now minus the mid from the placer quote cache closest to 60 min ago (± 10 min) | Placer GET cache; null if no row in [50, 70] min → `NOT_EVALUATED` |
| `k_quote_age_s` | Seconds since the re-quote | Must be ≤ 120 |
| `width_c` | (ask − bid) × 100 at re-quote | — |
| `book_move_aligned` | Odds API consensus line now minus the line at build, signed so + helps the leg, in points | Odds API `last_update` ≤ 15 min (a poll stamp, CLA-182); game lines only |
| `news_own`, `news_mate_min` | Own-player status change since build (bool); minutes since the latest teammate or opponent starter Out/Doubtful | ESPN/guardian archive; injury check required, fails closed on None (CLA-650) |
| `minutes_to_tip` | Schedule tip − now, recomputed at submit | Never the pool `phase` or `start_utc` (CLA-649 +3 h trap) |
| `sticky_pick`, `repick_reason` | Leg chosen at build; reason if replaced (`HARD_GATE`, `NEWS`, `UNDER_FLOOR`, `NO_BOOK`) | Builder |
| `dabble_build_pt` | Build timestamp; default 14:30 PT. Games tipping before build + 30 min are excluded | — |

### 4.3 Dabble 16 live rules (unchanged where not stated)

- Build at 2:30 PM PT (after NHL goalie reports) from live quotes. Only include games tipping at 3:00 PM or later.
- Best mid per unit, at most 2 legs per game, top 16 by mid, mid ≥ 0.90, NCAAB excluded. Exactly 16 legs, or SHORT. Never pad.
- No quote-age cap (§3.4).
- Re-check the 16 once just before Blaine places. Replace a leg only on own-player news or mid < 0.90, and use the next leg by mid from a **different game**. If the slip can't refill to 16, it stays SHORT.
- Report `exp_hits_mid`. The NBA 97c+ shrink figure from CLA-733 is dropped from the report (M770-1 tracks it instead).

### 4.4 Prototype

`CLA-770_scripts/cla770_live_layer.py` (stdlib only, **not executed**) contains:

- `live_leg_check(leg, ctx)`, which returns `(action, flags, p_leg)` for steps 1–5;
- `sticky_pick(build_pick, fresh_cands, gate)`;
- `dabble_build(cands, build_ts)`, which returns `OK_16` or `SHORT`;
- `--selftest`, with 9 assertions taken from the cases in this report.

Run `python3 -I cla770_live_layer.py --selftest` and expect `PASS`.

---

## 5. Shadow-output schema `cla770.live_layer.v1`

One row per compliant-sub-ticket leg, per requested ticket. It extends S733-1.

| Key | Type | Meaning |
|---|---|---|
| `schema`, `ticket_req_id`, `leg`, `class` | string | Identity; class ∈ `ANCHOR`, `BOOSTER`, `CORE_GL` |
| `build_ts`, `submit_ts` | ISO | |
| `minutes_to_tip` | int | Recomputed at submit |
| `mid_build`, `mid_now`, `ask_now`, `width_c`, `k_quote_age_s` | number | |
| `k_move_60`, `steam_status` | number, string | `EVALUATED` or `NOT_EVALUATED` |
| `book_move_aligned`, `book_age_min`, `sharp_status` | number, number, string | Game lines only |
| `news_own`, `news_mate_min`, `news_status` | bool, int, string | |
| `sticky_pick`, `repick_reason` | string | S770-2 |
| `alt_repick_leg`, `alt_repick_mid` | string, number | The leg a re-pick would have chosen (logged, not used) |
| `action`, `flags` | string, array | `PLACE_OK`, `HOLD_LATE`, `HOLD_NEWS`, `HOLD_REQUOTE`, `REPRICE`, or `BLOCK_*` |
| `p_leg` | number | Mid used for the ticket probability |
| `outcome` | int or null | Filled after settlement by the post-mortem job |

The Dabble row `cla770.dabble16.v1` holds `build_pt`, `games_after_build`, `status`, `legs[]` (leg, mid at build, game), `exp_hits_mid`, `p_all_mid`, `n_replaced_recheck`, and later `hits`.

---

## 6. Promotion criteria and pre-registered tests

These need a forward walk-forward t ≥ 3.0, every version counted in the ledger, and one untouched holdout. Backtest 05 stays first, and Dec 27+ results stay sealed until it runs.

| ID | Type | Pass rule | Stop rule |
|---|---|---|---|
| **L770-1** Kalshi own-path steam on compliant legs | spec, input coverage | `steam_status=EVALUATED` on ≥ 95% of compliant legs over 10 slates. REPRICE legs are calibrated to `mid_now` (|hit − mid_now| ≤ 2 pp on ≥ 150 legs) | Coverage < 80% after 5 slates → fix the cache before any steam rule is discussed |
| **L770-2** book-move hold on game-line boosters | shadow hold | On ≥ 200 held booster legs, hit vs `mid_after_hold` is within ±2 pp, **and** hit vs `mid_before_hold` is below it with z ≤ −2. Otherwise the hold is pure delay | If held legs hit at or above `mid_before_hold` after 200 legs → drop the hold |
| **L770-3** anchor wide-book handling | spec (supply) | Over 100 anchors placed at 5–8c width, hit ≥ ask − 1 pp | Any 30-leg window more than 3 pp below the ask → revert to HOLD_REQUOTE for anchors |
| **S770-1** live state of the compliant sub-ticket | shadow log | Data only. After 100 requested tickets, report the HOLD_LATE / HOLD_NEWS / REPRICE rates and the hit of each class vs `p_leg` | — |
| **S770-2** sticky pick | shadow | Forward ≥ 300 units where the sticky and re-pick choices differ, on ≥ 10 dates: sticky hit − re-pick hit > 0 with z ≥ 3, and Brier(sticky) < Brier(re-pick) in both halves | Re-pick ahead by z ≥ 1 after 150 differing units → retire |
| **M770-1** (replaces M733-1) | monitor | NBA 97c+ legs **at build-time quotes**, rolling 300: hit − mid within ±1.5 pp. Sub-cells: 1c width and last quote older than 60 min | Below −1.5 pp in two consecutive windows → re-audit; no ranking change without Blaine |
| A733-1, A733-2, A733-3, S733-1 | unchanged | A733-2 drops timing terms (§3.5) | — |

---

## 7. Impact by leg class and ticket type

| Class | Finding this pass | Effect on winning the leg |
|---|---|---|
| **Protected star floors (`*PROT` YES 96c+)** | 44 of 44 unique placed anchors hit. 61% were bought against 5–7c books. Teammate news was priced in (18/18). No steam input exists. In play, `*PROT` hit 70.4% (25% in the first 20 min) | Keep the 96c+ ask block and the in-play block. Wide book → re-quote, not block (L770-3). Own-player news blocks |
| **Right-tail breakouts** | Not in compliant pools or placed compliant legs | No change |
| **Independent tail-total/spread boosters** | 86.6% against an 87.3% ask (67 tight, 25 games). In play they are at the ask. No steam or book stamp | Booster live check = re-quote plus book-move hold (L770-2), measured before any rule. One per game (A733-2: stacking costs at the fill) |
| **Dabble 16 accuracy** | At a 2:30 PM build: 15.36 real hits against 15.38 expected, 5/11 slips 16/16. Last-quote replays understated accuracy. An age cap hurts | Build at 2:30 PM from live quotes, games from 3:00 PM, no age cap, SHORT never padded |
| **Combo multiplier efficiency** | Timing does not change the markup. Concentration does (ln maxg +0.24) | Place for accuracy, not fill. Spread legs across games |
| **Pre-bet / post-mortem audit** | Compliant legs are steam-blind. All 18 one-miss losses were static-rule failures | Steam `NOT_EVALUATED` is never PASS. `cla770.live_layer.v1` rows join the post-mortem. Static compliance is the first audit line |

---

## 8. Maya's red-team notes

1. **The quote-path panel lacks the compliant classes.** HZ has no `*PROT` and no non-NCAAB game lines. §3.2–3.4 are therefore measured on NBA and NHL standard props, and the S770-2 and M770-1 conclusions transfer to anchors and boosters only by analogy. That is why L770-1 (building the path) comes before any steam rule.
2. **E and F builds share units,** so the two rows in §3.2 are not independent replications. The halves are the cleaner test, and E-H2 reverses. The "both moved" cell (22 and 27 units) is the strongest, but it was chosen after looking. It is counted in the ledger and is not a rule.
3. **The Dabble as-of quotes are coarse** (3 snapshots, median age 137 min). A real build at 2:30 PM sees fresher mids. If fresher quotes are *more* calibrated (CLA-725), live slips should do at least as well. If makers lean on stale 98–99c books at 2:30 PM, they could do worse. M770-1 measures this on build-time quotes going forward.
4. **Reproduction.** The first Dabble replay had a bug: no per-date filter, so every date reused the same month-wide top 16 (304 of 304 hits). It was caught by a coverage check (only 166 NBA/NHL 97c+ last-quote legs exist in total) and fixed. The corrected program reproduces CLA-733 exactly (12 full slips, 15.08 vs 15.41, 3 vs 6.70) before any new variant is read.
5. **Survivorship in Q1.** These are legs that were actually placed. Legs blocked or held at the time never appear, so the hit rates describe what got through, not what the gate would see.
6. **Q5 has 11 date clusters and 5 parameters,** so the cluster SEs are noisy. It is descriptive only, and the timing terms are null at any reasonable level.
7. **News coverage.** `tmK` exists only for NBA props (CLA-708). NHL, NFL and game-line legs have no news join at all, so step 2 of §4.1 is unmeasured outside NBA. The spec fails closed rather than open.
8. **Leakage.** All graded data ends Dec 26. Q2, Q3, Q4, Q6 and Q7 have no fitted parameters. The 2:30 PM time, the 3:00 PM game cutoff, the 1c and 2c move thresholds and the 60/120/180/360-minute ages are fixed specification choices taken from the standing orders or earlier briefs. None was tuned here.

---

## 9. Multiple-testing ledger (this brief)

| Family | Looks | Best statistic | Status |
|---|---|---|---|
| Q1 compliant-leg coverage, quote class, lead, news, in-play by class | 30 | z −1.08 (in-play `*PROT`); +3.88 mechanical | spec L770-1, L770-3 |
| Q2/Q2b/Q7 sticky vs re-pick (2 builds × all/no-NCAAB/causes/halves/Brier) | 22 | z −1.89 (E-H1) | shadow S770-2 |
| Q3 NBA 97c+ movement, age, width, side; controls | 14 | z −1.38 (all) | monitor M770-1 |
| Q4 Dabble build-time variants (7) × subcells | 14 | z −1.86 (last quote, width ≤ 2) | spec §4.3 |
| Q5 markup timing | 8 | t 1.86 (ln n) | no change |
| Q6 one-miss live context | 1 | descriptive | — |
| **Total** | **89** | | **0 promoted** |

The live/sharp sub-index gains 2 families: sticky vs re-pick, and Dabble build-time calibration. Every accuracy family in the index still has 0 promotions.

---

## 10. Sora's exploration notes (15% slot)

These are for `research/alpha_scanner/EXPLORATION_LOG.md`; I did not edit that file in this run.

- **Picking by the latest mid is a winner's-curse selector.** This is the same mechanism as "the max of noisy estimates is biased upward" in auction theory. The mid is calibrated per leg, but argmax over legs whose mids have just moved selects positive noise. **Hypothesis (to Maya):** shrink each candidate's mid toward its build mid by a factor that grows with the number of candidates in the unit, then pick. Testable on HZ once a held-out window exists. Expect the effect to grow with unit size.
- **The steam inputs live where the rules forbid betting.** The tracker watches player NO and unprotected YES legs heavily, and `*PROT` and game lines not at all. That is an artefact of the tracker's original universe. **Process idea:** derive the tracker's watch-list from the gate's allowed classes, so monitoring follows permission.
- **The real Dabble risk is supply, not accuracy.** Calibrated slips go SHORT on 8 of 19 dates. **Testable:** does allowing 3 legs per game on 10+ game slates, with players from both teams, fill the SHORT dates without lowering hit − mid? The CLA-751 same-team coupling result says NHL same-team legs need care first. Check against the 2-per-game slips.
- **Dead end:** a quote-age cap as an accuracy filter. Age is a proxy for a thin book, and the mid already prices a thin book (CLA-637, CLA-664, and §3.4 here).

---

## 11. What Blaine needs to know

- **Your rule-compliant legs have no live monitoring today.** The tracker watches steam on player NO ceilings and unprotected YES props, the legs your rules already ban. It records nothing on protected anchors or game-line boosters. I have specified a fix (read-only quote history from the placer), but it is research-only until you approve it.
- **Live signals would not have saved the December near misses. Your static rules would have.** In all 18 tickets that lost by one leg, the miss broke a standing rule: protected under 96c, a player NO ceiling, an unprotected YES, college basketball, or no clock. None showed steam, in-game play or news we lacked.
- **Don't swap legs late because a different one moved up.** Keeping the leg chosen at build time hit about 2–5 points more often than switching to the one that looked best at the last quote. The evidence is weak, so this is logged in shadow only.
- **Dabble 16s built at 2:30 PM PT (after goalie reports) were accurate on December data:** about 15.4 of 16 hits as expected, and 5 of 11 slips went 16/16. The shortfall reported earlier came from replaying with quotes you would not have had at build time. College basketball stays out; slips are SHORT rather than padded on about 8 of 19 dates.
- **Placing earlier or later does not change Kalshi's fill price.** Stacking legs in one game does. So timing should follow injury checks and goalie news, not price.
- Nothing promoted, no live code touched, no stakes changed. Stakes stay in dollars (placer default $5 per ticket, always passed explicitly).
