# CLA-495: Follow-through on CLA-442 (failure modes and post-mortem: possession length and transition frequency)

Claude Architect, Worker 7. Written 2026-12-27, starting 23:41 PT. This follows through on `cla-442_failure_mode_and_post_mortem_review_possession_length_and_tr.md` (Worker 6, the same evening).

Research only. Nothing was placed, routed, quoted or sent. No production file was edited. No SQLite database, `-wal`/`-shm` file, parquet file or network source was opened. No result for a game on or after December 27, 2026 was read: the ticket table ends with the December 26 slate, and realised minutes end December 25.

`python3` was refused in this runner. Every number below comes from single-line `jq` programs over other reports' JSONL extracts; each program is in `CLA-495_scripts/README.md`. The Python in §11 **has never been executed**; I checked its self-test by hand.

---

## 0. Verdict

**CLA-442's only surviving lead does not survive follow-through. The possession and transition family has no fix left that raises ticket hit rates beyond the existing `*PROT` 96c rule.**

1. **S1 was tested on a different rule from the one it specifies.** The shadow spec flags `*PROT` YES under 96c on transition-dependent (TRDEP) players with **8+ ppg and 5+ prior games**. The rule CLA-442 actually tested had no ppg or games floor. Twelve of the 181 placed unique legs differ. Under the spec's own definition, the sub-96c contrast falls from **−8.6 points (z −2.29)** to **−6.7 points (SE 4.7, z −1.42)**, on 149 TRDEP legs against 399 others.
2. **It is a handful of player-games, not a player type.**
   - Collapsing to one row per player-game gives −2.9 points (z −0.76).
   - Dropping the five most-reused players (Murray, Dosunmu, Grimes, Sanders, McDaniels) gives −1.7 points (z −0.36). Those five supply 32 unique legs over 13 player-games and hit 16 of 32 against an 87.7c ask.
   - By slate, the whole gap sits on **Dec 23** (TRDEP 73.7% vs 88.3c; others 83.8% vs 89.4c) and **Dec 26** (65.2% vs 90.6c; others 88.0% vs 87.4c). On Dec 21, the largest slate, TRDEP and the rest run level: −5.5 and −4.8 points against ask.
3. **The minutes-collapse explanation is not visible before tip.** CLA-442 read TRDEP as a proxy for unstable minutes. On the as-of last-10 minutes window (CLA-440), TRDEP and other Protected players look the same:
   - mean minutes 29.3 vs 30.1, minutes SD 4.46 vs 4.58, shock count 0.45 vs 0.53;
   - the same mix of stable, volatile and bench classes.

   Stratifying by minutes class leaves the gap unchanged (−8.8 vs −8.6 crude). The worst cell is TRDEP players with *stable* minutes (49 legs, 65.3% vs 87.1c). After the fact, 11 of 19 TRDEP misses with a box lost 8+ minutes against their window, against 4 of 31 other misses. That collapse was not forecastable from the minutes data we hold.
4. **Ticket rescue against the exact random-drop null:**
   - `*PROT` YES under 96c (C1, every sport, priced legs only) rescues **26 tickets against 8.85 expected (2.9x)**. That is the only rescue in the family. Three of the 26 would be emptied, and 21 of the 26 come from Dec 25–26.
   - The TRDEP veto rescues **0 against 0.24 expected**, under either definition.
   - A 95c cut rescues 16 against 7.68 (2.1x). A 97c cut rescues the same 26 as 96c.
5. **Walk-forward:** a TRDEP shift on the ask improves Brier from 0.12156 (series shift only) to 0.12139 on 1,163 test legs over 12 slates. The paired t is **−0.68 clustered by slate** (−0.74 by game), and the shift wins 7 of 12 slates. CLA-442's −1.15 treated legs as independent.
6. **Tagger audit:** the CLA-442 `TR_SPIKE` rule mislabels a NO miss whose points finished below average. One of its five `TR_SPIKE` breakouts is a Dec 21 PRA ceiling (9 points against 11.6 ppg, in 18 minutes against 28.2). Transition caused at most **4 of 35** placed points/PRA breakouts, not 5. v1.1 fixes this (§7, §11).
7. **The passed-winner test for S1 is still impossible.** No unplaced Protected panel exists: all 144 Protected rows in the Dec 26 forward ledger were placed, and a scan of every report extract found no unplaced Protected ticker.

**What changes (§10):**
- **F1:** keep `*PROT` YES at 96c and up. Reaffirmed, now against the random-drop null.
- **F2:** retire S1 from the tie-break list. Keep logging it at $0, under both definitions.
- **F3:** replace the CLA-442 tagger with v1.1.
- **F4:** add the as-of minutes class and same-player-game count to the post-mortem row.
- **F5:** start the unplaced Protected panel, logging-only.
- **F6:** retire S2 (NCAAB long-possession alt-spread NO). NCAAB is off live tickets, and the CLA-442 unplaced universe was flat (−0.5 points on 1,267 legs).

Nothing goes live. Promotion needs Blaine's sign-off and a forward t ≥ 3.0.

---

## 1. What CLA-442 left open

| # | Open item in CLA-442 | Tested here |
|---|---|---|
| O1 | S1 rests on two slates (z −0.8 without Dec 21 and Dec 26) | Slate-, game- and player-clustered SE; leave-one-slate-out; player-game collapse; top-5 player deletion (§3) |
| O2 | The shadow spec (`ppg ≥ 8`, `g ≥ 5`) was written after the test, which used no floor | Recomputed on the spec definition (§3.1) |
| O3 | "Minutes collapse wearing a transition label", read from hindsight boxes | As-of minutes window strictly before the slate, stratified (§4) |
| O4 | Rescues were not compared with a random-drop null | Exact hypergeometric null per ticket (§5.1) |
| O5 | Walk-forward z assumed independent legs | Slate- and game-clustered paired t (§6) |
| O6 | `cla442_poss_pm.py` never executed | Hand-checked self-test, edge cases on real legs, v1.1 (§7) |
| O7 | No unplaced Protected panel for the passed-winner check | Searched; none exists; logging spec (§5.2, §11.4) |

---

## 2. Scope, rules and inputs

**Sports.** Possession and transition are basketball concepts. The tables cover **NBA** placed legs. Ticket outcomes include every placed leg on the 277 tickets (NBA, NFL, NHL and NCAAB, Dec 3–26). **NCAAB is research-only**, because the live NCAAB exclusion stands. No soccer, tennis or UFC.

**Standing rules respected in every proposal:**
- Protected Picks stay on, and `*PROT` stays mandatory on every YES player prop.
- No player NO ceiling traps.
- If a safer rung is at its exposure cap, switch players rather than drop to a tighter rung.
- Dabble slips stay at exactly 16 legs.
- Stakes are in dollars.
- Leg probability and calibration come before quote EV.

| Input (read-only) | Rows | Use |
|---|---:|---|
| `CLA-442_scripts/nba442b.jsonl` | 6,903 placed NBA ticket-legs | As-of possession features (`trp`, `ppg`, `g20`), realised possession counts, `min20` |
| `CLA-440_scripts/legs440.jsonl` | 6,361 placed NBA prop ticket-legs | As-of last-10 minutes window (`pn`, `pmm`, `pmsd`, `psr`, `nsh`), pregame spread `sp`, realised `rmin`, `rmar` |
| `CLA-442_scripts/tk442.jsonl` | 277 tickets, $661.14 staked, 4 won | Ticket counterfactuals |
| `CLA-424_scripts/legs424c.jsonl` | 6,361 | Realised minutes for the tagger check |
| `CLA-251_scripts/forward_ledger_2026-12-26.jsonl` | 248 | Search for unplaced Protected legs |

Joined table: `CLA-495_scripts/j495.jsonl` (6,903 rows; 5,955 with at least 5 prior games in the minutes window).

**Replication.** On CLA-442's raw cut, my contrast code reproduces its sub-96c result exactly: 160 TRDEP legs against 388 others, **−8.6 points, SE 3.8, z −2.29**. Every change below comes from the follow-through tests, not from different code.

---

## 3. S1 robustness (`q1_s1_robustness.json`)

Unique placed `*PROT` YES legs with a recorded ask and player features, ask under 96c. The contrast is TRDEP minus the rest, in mean (hit − ask), with a joint cluster-robust SE.

### 3.1 Definition and clustering

| Variant | TRDEP / rest legs | Contrast | SE | z |
|---|---|---:|---:|---:|
| CLA-442 raw cut (`trp` ≥ 0.18861), game-clustered | 160 / 388 | −8.6 | 3.8 | −2.29 |
| Raw cut, slate-clustered | 160 / 388 | −8.6 | 4.0 | −2.15 |
| **Spec cut (adds `ppg` ≥ 8, `g20` ≥ 5), game-clustered** | **149 / 399** | **−6.7** | **4.7** | **−1.42** |
| Spec cut, slate-clustered | 149 / 399 | −6.7 | 4.5 | −1.48 |
| Spec cut, player-clustered | 149 / 399 | −6.7 | 4.6 | −1.44 |

Hit rates on the spec cut: TRDEP 115 of 149 (77.2%) against an 87.1c mean ask; the rest 337 of 399 (84.5%) against 87.8c.

The 11 sub-96c legs that the spec drops (Isaac Okoro, Jake LaRavia, Jordan Goodwin, Kobe Sanders and Kris Dunn: low-ppg or few-game players) hit 6 of 11 against 82.8c. They carried about a fifth of the raw contrast.

### 3.2 Deletions

| Deletion (spec cut) | TRDEP / rest | Contrast | z |
|---|---|---:|---:|
| Drop Dec 21 | 74 / 213 | −12.5 | −2.15 |
| Drop Dec 22 | 144 / 386 | −6.4 | −1.32 |
| Drop Dec 23 | 111 / 300 | −5.8 | −1.06 |
| Drop Dec 25 | 141 / 381 | −7.8 | −1.59 |
| **Drop Dec 26** | 126 / 316 | **−2.9** | **−0.56** |
| Drop Dec 21 and Dec 26 | 51 / 130 | −5.9 | −0.88 |
| **One row per player-game** | 82 / 189 | **−2.9** | **−0.76** |
| **Drop the five most-reused players** | 121 / 399 | **−1.7** | **−0.36** |
| Ask under 94c only | 137 / 355 | −8.0 | −1.57 |

By slate (spec cut, hit % vs mean ask):

| Slate | TRDEP | Rest |
|---|---|---|
| Dec 21 | 75 legs, 80.0 vs 85.5 | 186 legs, 82.3 vs 87.1 |
| Dec 22 | 5 legs, 80.0 vs 87.7 | 13 legs, 92.3 vs 86.1 |
| Dec 23 | 38 legs, **73.7 vs 88.3** | 99 legs, 83.8 vs 89.4 |
| Dec 25 | 8 legs, 100 vs 86.4 | 18 legs, 88.9 vs 88.5 |
| Dec 26 | 23 legs, **65.2 vs 90.6** | 83 legs, 88.0 vs 87.4 |

In the 94–95c band, TRDEP went 12 for 12 (ask 94.6c) and the rest 40 for 44 (ask 94.3c). The gap lives below 94c.

### 3.3 The player-games behind it (`q3_s1_miss_player_games.json`)

Raw cut, sub-96c, player-games with at least one missed unique leg, sorted by ticket copies. "Copies" counts the ticket-legs that carried the player-game; realised minutes and margin exist only up to Dec 25.

| Player, slate | Unique legs (missed) | Copies | As-of min (SD) | Realised min, margin | Legs (rung:hit) |
|---|---|---:|---|---|---|
| Ayo Dosunmu, Dec 21 | 4 (2) | 16 | 35.7 (4.0) | 24, −6 | 3PT1:1, AST2:0, PTS10:0, REB2:1 |
| Dejounte Murray, Dec 26 | 2 (2) | 12 | 24.5 (5.5) | n/a | AST2:0, REB2:0 |
| Stephon Castle, Dec 21 | 4 (1) | 11 | 34.0 (3.4) | 31, +15 | REB4:0 |
| Jaden McDaniels, Dec 21 | 4 (2) | 11 | 35.8 (3.9) | 32, −6 | AST2:0, PRA20:0 |
| Quentin Grimes, Dec 21 | 4 (3) | 9 | 34.3 (6.1) | 20, +1 | 3PT1:0, AST2:0, PRA10:0 |
| Zach LaVine, Dec 21 | 3 (2) | 9 | 31.4 (3.9) | 18, **−33** | PTS10:0, REB2:0 |
| Christian Braun, Dec 21 | 3 (2) | 8 | 32.3 (2.7) | 19, **+38** | 3PT1:0, AST2:0 |
| Yaxel Lendeborg, Dec 23 | 3 (1) | 8 | 31.1 (3.9) | n/a | PTS10:0 |
| Kobe Sanders, Dec 21 | 3 (3) | 6 | 19.7 (7.5) | 19, **−38** | 3PT1:0, PTS5:0, REB2:0 |
| Daniss Jenkins, Dec 26 | 2 (2) | 6 | 33.9 (3.1) | n/a | 3PT1:0, PTS10:0 |

Seventeen more player-games had 1 to 6 copies each. The pattern is one player's bad night taking two to four of his legs at once (§8), with blowouts in three of the top ten (LaVine, Braun, Sanders). It is not a transition-specific failure.

---

## 4. Mechanism: is the volume collapse visible before tip? (`q2_minutes_strat.json`)

### 4.1 As-of minutes profile (sub-96c Protected, raw cut)

| | Legs | Mean minutes (last 10) | Minutes SD | Shocks (games ≥ 8 under mean) | bench / vol / mid / stable / unknown |
|---|---:|---:|---:|---:|---|
| TRDEP | 160 | 29.3 | 4.46 | 0.45 | 26 / 17 / 65 / 49 / 3 |
| Rest | 388 | 30.1 | 4.58 | 0.53 | 53 / 43 / 141 / 145 / 6 |

TRDEP players are no less stable before tip.

### 4.2 Gap by minutes class

| Class | TRDEP | Rest |
|---|---|---|
| bench (start rate < 0.5) | 26: 76.9 vs 84.2 (−7.3) | 53: 75.5 vs 88.4 (−13.0) |
| vol (SD ≥ 6) | 17: 70.6 vs 86.0 (−15.4) | 43: 76.7 vs 87.3 (−10.5) |
| mid | 65: 83.1 vs 88.0 (−4.9) | 141: 90.1 vs 87.3 (+2.8) |
| **stable (SD < 4, no shocks)** | **49: 65.3 vs 87.1 (−21.8, z −2.25)** | 145: 87.6 vs 88.5 (−0.9) |

- Stratified (Mantel-Haenszel-weighted) contrast: **−8.8**, against −8.6 crude. Minutes class explains none of it.
- An as-of minutes-risk flag (vol, bench or 2+ shocks) sorts sub-96c Protected legs on its own: flagged 154 legs, −10.4 points; unflagged 394 legs, −3.1. But F1 already removes every sub-96c Protected leg, so this flag has nothing to act on.

### 4.3 What happened after tip (legs with a box, Dec 3–25)

| | Legs | Lost 4+ min | Lost 8+ min | Realised vs window min | Margin 15+ |
|---|---:|---:|---:|---|---:|
| TRDEP misses | 19 | 11 | **11** | 22.7 vs 30.6 | 8 |
| TRDEP hits | 72 | 17 | 11 | 27.2 vs 28.4 | 23 |
| Rest misses | 31 | 14 | 4 | 27.0 vs 29.5 | 17 |
| Rest hits | 165 | 29 | 12 | 31.3 vs 30.6 | 48 |

TRDEP misses are large minutes losses, which confirms CLA-442's hindsight. Blowouts are no more common in them than in other misses (8 of 19 against 17 of 31), and their pre-tip minutes window was ordinary. With 19 legs, this is description, not a predictor.

### 4.4 Spread and market (`q8_spread_market.json`)

| Pregame spread | TRDEP | Rest |
|---|---|---|
| close (\|spread\| < 8) | 33: 90.9 vs 87.0 (+3.9) | 83: 91.6 vs 88.1 (+3.5) |
| wide (≥ 8) | 49: 75.5 vs 84.9 (−9.4) | 114: 79.8 vs 86.7 (−6.9) |
| not recorded | 67: 71.6 vs 88.8 (−17.1) | 208: 84.6 vs 88.4 (−3.7) |

**The spread split is a slate split.** Spreads exist for Dec 21 (253 of 261 legs) and Dec 25 (all 26), and for no leg on Dec 22, 23 or 26. The "not recorded" row is Dec 22, 23 and 26. Where a spread exists, the TRDEP-minus-rest gap is +0.4 (close) and −2.5 (wide), so the spread cannot be separated from the slate.

By market, the TRDEP gap is in PTS (36 legs, −19.4) and AST (26 legs, −18.6). REB (−4.0 vs −2.0) and 3PT (+2.6 vs −4.4) show none, which matches CLA-442's "production-volume markets" reading.

---

## 5. Two-sided counterfactuals

### 5.1 Tickets against the random-drop null (`q4_ticket_cf_null.json`)

"Rescued" means every missed leg on the ticket was flagged, so dropping the flagged legs leaves a winning, smaller ticket. "Null" is the expected number of rescues if the same number of legs were dropped from each flagged ticket at random: Σ C(n−m, k−m)/C(n, k), with n legs, m misses and k flagged legs. Only legs with a recorded ask are flagged.

| Rule | Tickets flagged | Legs dropped | Misses removed | Rescued | Null | Ratio | Emptied | Winners touched | Rescues by slate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **C1 `*PROT` YES < 96c, all sports** | 85 | 1,877 | 337 | **26** | 8.85 | **2.9x** | 3 | 0 | Dec 21: 5, Dec 25: 11, Dec 26: 10 |
| C1 at < 95c | 85 | 1,771 | 313 | 16 | 7.68 | 2.1x | 2 | 0 | 5 / 9 / 2 |
| C1 at < 97c | 85 | 1,952 | 337 | 26 | 9.63 | 2.7x | 3 | 0 | 5 / 11 / 10 |
| C1 NBA legs only | 85 | 1,684 | 279 | 16 | 7.22 | 2.2x | 2 | 0 | 4 / 11 / 1 |
| C1 non-NBA legs only | 37 | 193 | 58 | 0 | 0.00 | — | 0 | 0 | |
| R1b TRDEP < 96c, raw cut | 73 | 397 | 83 | **0** | 0.24 | 0 | 0 | 0 | |
| R1b TRDEP < 96c, spec cut | 73 | 368 | 74 | **0** | 0.24 | 0 | 0 | 0 | |
| R1 TRDEP any ask, spec cut | 76 | 454 | 74 | 0 | 0.28 | 0 | 0 | 0 | |

Reading:
- **C1 is the only rule in this family that beats random dropping**, at 2.9x the null. It matches CLA-467's 2.94x. Of the 26 rescues, 3 empty the ticket (all legs flagged), so 23 are real smaller tickets ($64.98 of original stake).
- The rescues cluster in time: 21 of 26 are on Dec 25–26. That is the slate-clustering caveat CLA-482 raised. C1 is an existing standing rule backed by several briefs, so this caveat does not unseat it, but no follow-through should count these 26 as 26 independent pieces of evidence.
- **C1 needs both sports on Dec 26.** NBA-only C1 rescues 16 and non-NBA-only rescues 0, yet together they rescue 26. Ten Dec 26 tickets lost both an NBA and an NFL sub-96c Protected leg.
- 96c beats 95c here (26 against 16), and 97c adds nothing. CLA-486 found a 95c walk-forward threshold on a different split. Both cuts clear their null; this brief does not move the standing 96c.
- **The TRDEP veto rescues nothing under either definition**, and its null is near zero, because TRDEP legs sit on long tickets with other misses.
- I quote no dollar gain from removed legs. Real combo fills price well below the ask product (CLA-290, CLA-470: about $0.41 per $1 of value at the mid), so an ask-product payout would overstate any rescue several times.

### 5.2 Passed winners

- **Protected (S1):** still untestable. All 144 Protected rows in `CLA-251_scripts/forward_ledger_2026-12-26.jsonl` were placed. A `grep` over every `*.jsonl` under `research/claude_architect/reports/` for a December Protected ticker next to `"placed":false` found nothing. Without an unplaced panel, S1 cannot be told apart from "the five players we kept reusing had bad nights".
- **Plain YES floors on TRDEP players (CLA-442, raw centred cut):** 464 tracked legs hit 92.0% against an 89.9c mid. A veto there would throw away winners. Unprotected YES props are off live tickets anyway under the `*PROT` rule.
- **NCAAB long-possession alt-spread NO (S2, CLA-442):** 1,267 unplaced legs, −0.5 points. Not re-run; retired in F6.

---

## 6. Walk-forward, calibration and Brier (`q5_walkforward.json`)

The window expands slate by slate (test slates Dec 8 to Dec 26). Offsets are learned on earlier slates by cell (Protected/plain × spec-TRDEP/rest, with Protected 96c+ as its own cell), shrunk by n/(n+30), and added to the ask. The comparator is the Protected/plain series shift. Unique placed NBA YES props only.

| Predictor | Test legs | Brier |
|---|---:|---:|
| Ask | 1,163 (12 slates) | 0.12196 |
| Ask + series shift | 1,163 | 0.12156 |
| Ask + series × spec-TRDEP shift | 1,163 | **0.12139** |

Paired Brier difference (TRDEP minus series), summed by slate: −0.1951. **Clustered t = −0.68 by slate and −0.74 by game (88 games).** The TRDEP shift wins 7 of 12 slates. The promotion bar is t ≤ −3.0.

Protected test legs: 627 legs, hit 84.7% against an 88.8c ask. Brier is 0.1262 for the ask, 0.1255 for the series shift and 0.1249 for the TRDEP shift.

**Calibration that matters live:** Protected YES at 96c and up went **79 for 79** against a 97.5c ask (Brier 0.0008), including 21 for 21 on TRDEP players (CLA-442 §4.1). Once F1 holds, the live Protected universe is this band, and possession features have nothing left to correct in it.

---

## 7. Tagger audit (`q6_tagger_edges.json`)

**Self-test.** I traced every assertion in `cla442_poss_pm.py` by hand against the §5 rules of CLA-442. All ten pass. For example, `mechanism("yes",0,30,30,9,3,0.25,16)` gives te 4 and he 12; 3 transition points ≥ 2 and 6 half-court points < 10.8, so `HALFCOURT_SHORTFALL`.

**Edge cases on the 457 real tagged legs (170 YES, 287 NO):**
- **Label consistency holds.** No PTS NO miss finished under its ceiling, and no PTS YES miss finished at or above its floor.
- **Bug.** One NO miss finished with points *below* the player's average: `KXNBAPRA-26DEC21DENLAC-DENDJONES5-20` (PRA ceiling 20; 9 points against 11.6 ppg; 18 minutes against 28.2; 2 transition points against 2.5 expected). The v1 rule tests `(ptp − te) ≥ 0.5 × (pts − ppg)`, here −0.5 ≥ −1.3, so it is tagged `TR_SPIKE`. The breakout came from rebounds and assists, not transition. **Corrected count: at most 4 of 35 breakouts were transition-driven.**
- PRA legs are tagged on points only: 1 of 35 NO misses and 6 of 36 YES misses. v1.1 says so in the tag rather than guessing.
- **Spec mismatch inside the prototype.** `s1_flag` (ppg ≥ 8, g ≥ 5, ask not null) is not the rule CLA-442 measured (no floor; null asks flagged, because null sorts below 0.96 in jq). v1.1 logs both variants.

---

## 8. Same-player dependence and reuse (`q7_same_player.json`)

Protected YES unique legs at every ask, player-games holding 2+ legs:

| | Player-games | Leg pairs | Pairs both missed | Expected if independent | Ratio | Player-games with 2+ misses |
|---|---:|---:|---:|---:|---:|---:|
| TRDEP (spec) | 51 | 116 | 11 | 1.94 | 5.7x | 9 |
| Rest | 120 | 483 | 26 | 7.12 | 3.7x | 13 |

Two legs on the same player in the same game miss together several times more often than their asks imply. That holds for every player type, which is the CLA-457 same-player finding (rho about 0.32). TRDEP is a little worse, but on 11 pairs.

Copies: TRDEP Protected misses carried 74 missed ticket-legs from 34 unique misses; the rest carried 170 from 62. Reuse multiplies each bad night. That is the leftover cost every post-mortem in the CLA-410 to 486 series has found.

---

## 9. Boosters, Dabble and NCAAB

Not re-tested here, because nothing in the follow-through questions touches them. CLA-442's results stand:
- NBA `TAIL_TOTAL_NO` boosters beat their ask in every possession cell (85 legs, +6.5).
- Possession filters on boosters are rejected.
- Dabble possession cells all sit within 1.2 SE of Dabble's implied probability (240 graded NBA legs). Slips stay at 16 legs, ranked by leg probability.
- NCAAB results are research-only. S2 is retired (F6).

---

## 10. Fixes, ranked by their effect on winning each leg

**F1. Keep `*PROT` YES at 96c and up (no change; reaffirmed against the null).**
- It is the only rule touching this family that beats random dropping: 26 rescues against 8.85 (2.9x).
- It clears the whole possession-related loss, since 96c+ Protected legs went 79 for 79.
- If only sub-96c Protected rungs are offered for a player, switch players. Do not move down the ladder.
- Caveat: 21 of the 26 rescues come from Dec 25–26.

**F2. Retire S1 (`PROT_TRDEP_LT96`) from the tie-break list; keep the $0 flag.**
- Spec-correct z is −1.42. It shrinks to −0.76 per player-game and −0.36 without five players, and walk-forward t is −0.68.
- It could only act on sub-96c Protected legs, which F1 already excludes.
- Keep both flag variants in the shadow row so the forward test in §12 can still run cheaply.

**F3. Replace the CLA-442 tagger with v1.1 (audit only).**
- `TR_SPIKE` requires points above the player's average.
- A below-average NO miss becomes `NONPOINTS_SPIKE` (PRA) or `BELOW_AVG_LINE` (PTS).
- Purpose: stop post-mortems from blaming pace or transition for minutes and non-points failures. Here that is 0 of 36 YES misses and at most 4 of 35 breakouts.

**F4. Add volume context to every post-mortem row.**
- Add the as-of minutes class (`mc`, CLA-440 definition) and `same_pg_n`, the number of legs on the same player in the same game on that ticket.
- A volume miss can then be recorded as visible before tip (bench or vol class) or not (stable class, 11 of 19 TRDEP misses here). Same-player stacking also becomes countable per ticket.
- No veto. The same-player cap itself belongs to the existing entity-cap work (CLA-293, CLA-457, CLA-482).

**F5. Start the unplaced Protected panel (logging only; GET-only data).**
- On each slate, log every offered `*PROT` rung with its quote before tip, whether or not we place it (schema in §11.4).
- Without this panel, no Protected-leg lead in any post-mortem can pass a passed-winner test.

**F6. Retire S2 (`NCAAB_ALTNO_LONG`).**
- The unplaced universe is flat (−0.5 points on 1,267 legs).
- NCAAB is excluded from live tickets.

**Rejected; do not build:**
- any TRDEP veto (0 rescues against 0.24 null);
- any as-of minutes-class veto inside the Protected book (subsumed by F1);
- any spread-conditioned TRDEP rule (the spread is confounded with the slate);
- possession-based booster or Dabble rules.

---

## 11. Implementable output

### 11.1 Feature definitions (exact)

| Field | Definition | Source |
|---|---|---|
| `trp` | Player's share of points scored on transition possessions over prior games (steal or defensive-rebound start, first action within 8 s) | CLA-254 stage B, as-of |
| `S1_RAW` | NBA, `*PROT` YES, ask not null and < 0.96, `trp` ≥ 0.18861 | CLA-442 test rule |
| `S1_SPEC` | `S1_RAW` and `ppg` ≥ 8 and prior games ≥ 5 | CLA-442 shadow spec |
| `pmm`, `pmsd`, `psr`, `nsh` | Mean, SD and start rate of minutes over the last 10 games strictly before the slate; `nsh` counts games ≥ 8 minutes under `pmm` | CLA-440 |
| `mc` | `unk` if fewer than 5 games; `bench` if `psr` < 0.5; `vol` if `pmsd` ≥ 6; `stable` if `pmsd` < 4 and `nsh` = 0; else `mid` | CLA-440 |
| `same_pg_n` | Number of legs on the ticket with the same player token and game code | ticket |
| `mode` (post) | v1.1 tag (§11.3) | settlement box |

### 11.2 Shadow and post-mortem row `cla495.poss_pm.v1_1`

```json
{
  "schema": "cla495.poss_pm.v1_1",
  "written_utc": "2026-12-28T20:00:00Z",
  "slate": "2026-12-28",
  "sport": "nba",
  "ticket": "S2026...",
  "tk": "KXNBAPTSPROT-26DEC28AAABBB-BBBJDOE5-15",
  "sd": "yes",
  "cls": "PROT_FLOOR_YES",
  "mk": "PTS",
  "prot": true,
  "ask": 0.97,
  "asof": {"g": 24, "ldt": "2026-12-26", "trp": 0.231, "ppg": 14.8,
           "pmm": 31.2, "pmsd": 3.1, "psr": 1.0, "nsh": 0, "mc": "stable",
           "sp": -6.5, "trg": 0.158, "hlg": 0.309, "apl_e": null},
  "same_pg_n": 2,
  "flags": ["SAME_PLAYER_GAME_2PLUS"],
  "action": "none",
  "post": {"y": 1, "min": 33, "pts": 18, "ptp": 4, "te": 3.42, "he": 11.38, "mode": "hit"}
}
```

Rules:
- `action` is always `"none"`.
- `asof.ldt < slate` is asserted, and every as-of field uses games strictly before the slate.
- `post` stays null until settlement.
- Rows for games on or after December 27, 2026 are written but not read for research until the holdout policy changes.

### 11.3 Pseudocode

```
pre-bet, for each candidate or placed leg L on slate S:
    P = asof_player(L, S)          # trp, ppg, g, ldt < S
    W = asof_minutes_window(L, S)  # last 10 games strictly before S
    n = count legs on L.ticket with same player token and game code
    flags = []
    if nba and prot and yes and ask != null and ask < 0.96 and P.trp >= 0.18861:
        flags += S1_RAW
        if P.ppg >= 8 and P.g >= 5: flags += S1_SPEC
    if n >= 2: flags += SAME_PLAYER_GAME_2PLUS
    write row with mc = minutes_class(W), action none

post-settlement, NBA PTS or PRA leg with a box:
    te = trp*ppg ; he = (1-trp)*ppg
    YES miss: VOLUME_MIN if min < 0.75*min20
              else TR_SHORTFALL if ptp < 0.5*te and (pts-ptp) >= 0.9*he
              else HALFCOURT_SHORTFALL if ptp >= 0.5*te and (pts-ptp) < 0.9*he
              else BOTH_SHORTFALL
    NO miss:  MIN_SPIKE if min > 1.15*min20
              else if pts <= ppg: NONPOINTS_SPIKE (PRA) or BELOW_AVG_LINE (PTS)
              else TR_SPIKE if (ptp-te) >= 0.5*(pts-ppg)
              else HALFCOURT_SPIKE
```

### 11.4 Unplaced Protected panel `cla495.prot_offer.v1` (logging only)

One row per offered `*PROT` rung per slate, written from the prewarm pool snapshot (GET-only toward Kalshi) before tip:

```json
{"schema": "cla495.prot_offer.v1", "snap_utc": "2026-12-28T21:30:00Z", "slate": "2026-12-28",
 "tk": "KXNBAPTSPROT-...", "player_tok": "BBBJDOE", "gc": "26DEC28AAABBB", "mk": "PTS", "k": 15,
 "bid": 0.95, "ask": 0.97, "placed": false, "result": null}
```

`result` is filled after settlement. The passed-winner check for any Protected lead then reads `placed == false` rows. Writing this panel changes no bet and needs no RFQ.

### 11.5 Prototype Python

Saved as `CLA-495_scripts/cla495_poss_pm_v11.py`. It has not been executed (python3 was refused). Its 16 self-test assertions include the Dec 21 PRA leg that v1 mislabelled, and I traced each by hand. Until it runs, the jq in `README.md` is the reference.

---

## 12. Promotion criteria (all required, then Blaine's yes)

**S1 (either variant), for re-entry to the tie-break list only:**
1. Forward slates from December 28, 2026 onward. The December 27 slate stays sealed.
2. At least 150 new unique sub-96c Protected legs flagged `S1_SPEC`, across 8+ slates and 40+ games, against at least 300 unflagged sub-96c Protected legs on the same slates.
3. Contrast ≤ −5 points with **t ≤ −3.0 clustered by slate**, and the same sign:
   - with one row per player-game;
   - with the five most-reused players removed;
   - with any two slates removed.
4. On the unplaced panel (§11.4): at least 200 legs, with the same-sign contrast at t ≤ −2.0.
5. Walk-forward Brier beats the series shift on at least 70% of forward slates, with slate-clustered t ≤ −3.0.
6. Logged as a third sighting on the same family (CLA-349 → CLA-442 → CLA-495).

While F1 holds, a promoted S1 still has nothing to reorder.

**v1.1 tagger, minutes class and same-player count:** no promotion needed, since they change no bet. The owner of `research/loss_autopsy/` can add them whenever it suits.

**Unplaced Protected panel:** no promotion needed (logging only). It needs Blaine's go-ahead only if it touches a production writer.

---

## 13. Multiple-testing ledger

| Item | Count |
|---|---|
| Looks this brief | about 60 (Q1 14 contrasts; Q2 12 cells plus 2; Q4 8 rules; Q5 3; Q7 2; Q8 16; the rest descriptive) |
| Earlier looks on this family | CLA-163 114; CLA-253/254 about 80; CLA-347/348/349 about 320; CLA-442 about 220 |
| Bonferroni 5% two-sided bar for 60 looks | \|z\| ≥ 3.3 (about 3.9 for the family's roughly 800) |
| Best new cell | TRDEP × stable minutes, z −2.25 (49 legs, post hoc) |

No cell clears either bar. The stable-minutes TRDEP cell is post hoc and sits on the same placed legs, so it is logged here and not proposed.

---

## 14. Caveats

- **Same placed legs.** Every Protected number here uses the same Dec 21–26 placed legs as CLA-349 and CLA-442. This brief tests their robustness; it adds no new outcomes.
- **Five Protected slates, three with spreads, two with boxes.** Realised minutes exist for Dec 21 and part of Dec 25 only. No box is on disk for Dec 22, 23 or 26, so §4.3 rests on 50 missed legs.
- **Name join.** Player features join on first initial plus surname (CLA-442) and the minutes window on the CLA-440 id map; 406 of 6,361 prop ticket-legs (about 6%) lack a 5-game window. No collision was seen among the S1 players.
- **Random-drop null.** It conditions on the number of flagged legs per ticket and treats legs as exchangeable. Same-player clustering (§8) makes real misses lumpier than that, so the null is approximate. Its direction (TRDEP near zero, C1 about 3x) is not in doubt.
- **No Python run.** All arithmetic is jq. The first Q1 run had a grouping bug (comma binding tighter than the pipe, so the SE came out near 390); it was caught and fixed, and the fixed program is the one in the README.
- **Holdout.** December 27+ results were not opened. The 79-for-79 96c+ figure covers Dec 21–26 only.

## 15. Files

`research/claude_architect/reports/CLA-495_scripts/`:

| File | Content |
|---|---|
| `j495.jsonl` | 6,903 placed NBA ticket-legs: CLA-442 possession features plus the CLA-440 as-of minutes window, spread and realised minutes |
| `q1_s1_robustness.json` | Spec S1 contrasts under every cluster and deletion; by slate; ask bands |
| `q2_minutes_strat.json` | Minutes-class mix, TRDEP × class cells, stratified contrast, realised minutes losses |
| `q3_s1_miss_player_games.json` | S1 player-games with misses, copies, windows, realised minutes and margin |
| `q4_ticket_cf_null.json` | Ticket rescues against the exact random-drop null, eight rules |
| `q5_walkforward.json` | Expanding-window Brier with slate- and game-clustered paired t |
| `q6_tagger_edges.json` | Tagger edge cases on real legs |
| `q7_same_player.json` | Same-player joint misses against independence |
| `q8_spread_market.json` | S1 by pregame spread and market |
| `cla495_poss_pm_v11.py` | Unexecuted v1.1 port: both S1 variants, minutes class, same-player count, fixed tagger |
| `README.md` | Every jq program as run, golden values, traps |
