# CLA-696 — Walk-forward validation: follow-through on CLA-648 "Current gaps" × live/sharp (pass 2)

Claude Architect, Worker 4. Written Dec 28, 2026, 7:27–8:00 AM PT. Research, specification and prototype only. I placed no bets and sent no RFQs. I opened no SQLite database, edited no production code, restarted no daemons, and made no commit or push.

**Holdout.** No result for a game on or after Dec 27, 2026 was opened. Every graded input ends Dec 25–26. The Dec 26–28 prewarm pools were read for quotes and clocks only (§3.8).

**Personas.** **Devon** built the replays. **Maya** red-teamed them (§7). **Sora** wrote the exploration notes (§9).

---

## 0. Bottom line

CLA-648 specified a leg gate (`cla648.gap_live.v1`) from the four "Current gaps". Pass 1 (CLA-673) fixed its clock (D1) and anchor window (D2/D3). Neither pass checked the question this brief asks: **does the gate itself improve realized hit rate and calibration?** This pass replays the gate chronologically on real placed tickets and on the tracker panel. It reuses none of CLA-648's or CLA-673's tables.

1. **The gate separates calibrated legs from the legs that lose tickets.** I replayed the gate on 8,391 graded placed ticket-legs (Dec 1–25, 263 tickets).
   - **Legs the gate passes** hit 92.6% against a 92.8c ask (gap −0.2 pp, game-clustered z −0.13, 1,821 rows, 102 games).
   - **Legs it blocks** hit 83.0% against 85.4c (−2.3 pp, z −2.21, 6,570 rows).
   - The result holds in both chronological halves. Gate-pass legs had 4.4 excess misses on 988 legs in Dec 1–16 and −1.0 on 833 legs in Dec 17–25.
2. **Almost all of the known ticket shortfall sits in blocked legs.** Per ticket, gate-pass legs add **+0.02** misses beyond their asks; blocked legs add **+0.69** (222 tickets). This splits CLA-295's "+0.60 vs asks" into its parts. Four rules account for 188 excess misses:
   - `*PROT` YES under 96c: +71.7;
   - unprotected YES props: +44.6;
   - in-play legs: +38.5;
   - NCAAB: +33.4.

   Sub-90c player NO ceilings (blocked as BOOSTER_ONLY) hit *above* their asks, for −33.8 misses.
3. **Ticket survival is calibrated only on gate-pass legs.**
   - **Actual tickets:** 2 of 221 won, against 7.26 expected at the asks (z −2.44). Zero tickets passed the full gate; every one carried at least one blocked leg.
   - **Same tickets cut to their gate-pass legs:** 50 of 111 would have won, against 51.9 expected (z −0.47). That is 20 vs 21.2 in Dec 1–16 and 30 vs 30.7 in Dec 17–25.
   - The pruned tickets are shorter, so this shows calibration, not the payout that was available (§7.1).
4. **The `*PROT` 96c cutoff survives a leave-one-date-out walk-forward.** Each held-out date (Dec 21, 23, 25) picked 0.95 as the lowest cutoff with hit ≥ ask on the other dates.
   - Held-out legs at or above the cutoff went **58 of 59** at a ~96.9c ask.
   - Held-out legs below it went 372 of 461 (80.7%) at ~87.1c.
   - At single cents, 0.95 went 14 of 15, 0.96 went 13 of 13, and 0.94 went 37 of 42. **Keep 96c.** The data does not justify loosening it.
5. **"Place early" is confirmed for both threshold tickets and Dabble 16s.** This is new: it measures selection, not price calibration.
   - **Threshold selection:** 90c+ tight legs picked at T−3h hit 93.3% against 93.5 (5,327 legs). Picked at the last quote, they hit 93.4% against 93.6.
   - **Re-quote at submit:** the 7.6% that fell out by the last quote hit at their new mid (90.4 vs 90.5). Dropping them raises the kept set by +0.3 pp.
   - **Dabble-style 16s:** built at T−3h they scored 150 hits against 153 expected (10 slips, no NCAAB). Built at the last quote they scored 152. An early build with a last-quote swap made only 4 swaps in 10 slips.
6. **One new shadow lead, below the bar.** Placed NBA player NO ceilings at 85–89c ask hit **+3.3 pp** above ask in Dec 1–16 (z 1.97) and **+3.9 pp** in Dec 17–25 (z 1.74).
   - The tracker universe in that band runs only +1.1–1.2 pp over its mid in both halves.
   - This is the known NO-ceiling family (CLA-602/608/609). It replicates out of time in direction but not at t ≥ 3. It becomes shadow **S696-1**; standing rules are unchanged.
7. **Independent game-line NO boosters behave as priced.** These are spread, total and team-total NO legs, non-NCAAB, pregame, unique legs.
   - 85–89c: 63 of 72 against ~87.3c.
   - 90–94c: 35 of 36 against ~92c, with p ≈ 0.21 for at most one miss.
   - In pools inside 12 h, NHL games carry 0.66–0.73 booster-grade NO legs each and NFL games 0.33–0.40. NBA games carry almost none (0.00–0.09) but have about 3.8 core game-line legs each.

**Verdict: nothing is promoted.** The gate is **validated as a process and calibration filter**: its pass set is calibrated in both halves, and its block set holds the realized losses. It is not an edge, because the pass set hits at its asks. One prototype defect is fixed (null asks, §4). The ledger adds about 70 looks with 0 promotions (§8).

---

## 1. What pass 1 settled and what this pass adds

| Item | CLA-648 | CLA-673 (pass 1) | CLA-696 (this pass) |
|---|---|---|---|
| Gate realized accuracy | not tested; spec only | clock leak counted on pools (no results) | **Replayed on 8,391 graded placed ticket-legs, by half (§3.1–3.2)** |
| Ticket survival | G3 markup only | — | **Actual vs gate-pruned survival against asks (§3.2)** |
| `*PROT` cutoff | 96c+ 47/47, 90–95c −7.2 | anchor availability by horizon | **Leave-one-date-out cutoff choice (§3.3)** |
| NO ceilings | not split | — | **Placed vs universe by band and half (§3.4)** |
| Tail/spread boosters | spec | — | **Placed unique legs by type, band, phase (§3.5); availability per game (§3.8)** |
| "Place early" | markup and calibration by horizon | anchor window 60–720 min | **Selection effect: threshold and Dabble 16 built early vs late, re-quote drop (§3.6–3.7)** |
| Prototype | unexecuted | unexecuted delta | **New port with a null-ask fix; unexecuted (§5)** |

---

## 2. Sources and method

### 2.1 Inputs (read-only)

| Short name | Path under `research/claude_architect/reports/` | Rows | Used for |
|---|---|---|---|
| TLL | `CLA-641_scripts/tl_lead.jsonl` | 9,761 ticket-legs, 263 tickets, Dec 1–25 | ask, hit, lead to start, `prot`, series |
| PLJ | `CLA-641_scripts/pl_join.jsonl` | 4,470 (4,390 with a mid) | tracker mid and width at placement |
| FILLS | `CLA-641_scripts/fills_rows.jsonl` | 230 | fill price `P` per combo (joined, descriptive only) |
| HZ | `CLA-648_scripts/hz648.jsonl` | 81,641 quote rows | first, T−3h and last pre-tip quotes of 32,365 graded tracker legs (NBA props, NHL points, NCAAB game legs) |
| POOLJ | `CLA-673_scripts/pool_join.jsonl` | 24,577 pool rows | verified minutes to start (`m0`) and quotes; no results |

New outputs are in `CLA-696_scripts/` (README lists every program verbatim):

- `a1_legs.jsonl` (gated ticket-legs);
- `a2`–`a4` tables;
- `b1_legs.jsonl` (per-leg horizon table);
- `b2`, `b3` tables;
- `cla696_gate_replay.py` (unexecuted port).

### 2.2 Gate as replayed

The gate below is CLA-648 §4.2 as amended by CLA-673 D1. Rules apply in order and the first match wins.

1. `sp == cbb` → BLOCK_NCAAB.
2. No start → BLOCK_NO_CLOCK.
3. Verified minutes to start < 2 → BLOCK_INPLAY. Verified minutes are tracker lead, plus 10 for NBA, because ESPN scheduled + 10 is the actual NBA start (CLA-649).
4. YES player prop not on a `*PROT` series → BLOCK_UNPROT_YES.
5. `*PROT` YES under 96c → BLOCK_PROT_UNDER_96. At 96c or above → ANCHOR_OK.
6. Placement width over 4c, where known → HOLD_WIDE.
7. Leg probability p is the placement mid where PLJ has one, else the ask.
   - Game-line NO with 0.85 ≤ p < 0.90 → BOOSTER_OK.
   - p ≥ 0.90 → CORE_OK.
   - Else → BOOSTER_ONLY. Under CLA-648 §4.3 this leg is not allowed on a ticket, so it counts as blocked.

Classes: `prot_yes`, `prop_no_ceiling` (player NO), `prop_yes_unprot`, `game_no` (spread, total and team-total NO, i.e. boosters), and `game_yes`.

### 2.3 Statistics and walk-forward design

- **Halves.** H1 = Dec 1–16 and H2 = Dec 17–25/26, the same split as CLA-648.
  - The gate's thresholds were fixed before this brief (CLA-276/296/641/644/648), so H1 and H2 are both out-of-sample for the gate as written.
  - The exception is the 96c cutoff, which CLA-296 drew from Dec 21–26 data. It is re-tested leave-one-date-out (§3.3).
- **Clustered z.** z = Σ(y − p) / √Σ_g(Σ_{i∈g}(y − p))², clustered by game. Ticket-legs repeat across tickets; clustering by game absorbs that.
- **Excess misses.** Σ(1 − hit) − Σ(1 − ask) = Σ(ask − hit).
- **Ticket calibration.** Realized wins against Σ Π ask, with SD = √Σ Π(1 − Π) under independence. A ticket wins when every leg hits (standard collection; CLA-678).
- **Brier** is reported on the leg tables.
- **Tools.** Inline jq only. `python3` needed approval, so the port has not been run.

---

## 3. Results

### 3.1 Gate replay on placed ticket-legs: realized hit by action

8,391 graded rows with an ask. Gap is hit minus ask in percentage points.

| Action | rows | games | hit | ask | gap | z | Brier | H1 n / gap / z | H2 n / gap / z |
|---|---|---|---|---|---|---|---|---|---|
| ANCHOR_OK (`*PROT` ≥ 96c) | 109 | 22 | 100 | 97.5 | +2.5 | 3.73 | 0.0008 | — | 109 / +2.5 / 3.73 |
| CORE_OK | 1,586 | 101 | 92.7 | 93.0 | −0.3 | −0.17 | 0.0678 | 964 / −0.8 / −0.31 | 622 / +0.5 / 0.43 |
| BOOSTER_OK (game NO 85–89) | 126 | 27 | 85.7 | 87.1 | −1.4 | −0.23 | 0.1227 | 24 / +12.9 / 1.54 | 102 / −4.8 / −0.65 |
| **All gate-pass** | **1,821** | **102** | **92.6** | **92.8** | **−0.2** | **−0.13** | **0.0676** | | |
| BLOCK_PROT_UNDER_96 | 1,058 | 31 | 81.9 | 88.7 | −6.8 | −2.20 | 0.1500 | — | 1,058 / −6.8 / −2.20 |
| BLOCK_UNPROT_YES | 721 | 61 | 79.6 | 85.8 | −6.2 | −1.50 | 0.1522 | 416 / −9.1 / −1.54 | 305 / −2.2 / −0.40 |
| BLOCK_INPLAY | 620 | 39 | 80.8 | 87.0 | −6.2 | −1.95 | 0.1534 | 154 / −6.3 / −1.40 | 466 / −6.2 / −1.56 |
| BLOCK_NCAAB | 1,175 | 184 | 83.5 | 86.3 | −2.8 | −1.18 | 0.1335 | 1,062 / −2.6 / −0.99 | 113 / −5.1 / −1.26 |
| BLOCK_NO_CLOCK | 546 | 38 | 80.6 | 80.2 | +0.4 | 0.19 | 0.1391 | 367 / +3.0 / 1.46 | 179 / −4.9 / −0.96 |
| HOLD_WIDE | 39 | 12 | 84.6 | 89.9 | −5.3 | −0.61 | 0.1371 | 4 / — | 35 / +2.1 / 0.40 |
| BOOSTER_ONLY (blocked from tickets) | 2,411 | 136 | 85.4 | 84.0 | +1.4 | 0.92 | 0.1191 | 1,316 / 0.0 / −0.02 | 1,095 / +3.1 / 1.55 |
| **All blocked or held** | **6,570** | **360** | **83.0** | **85.4** | **−2.3** | **−2.21** | 0.1353 | | |

How CORE_OK splits by price source:

| CORE_OK price source | rows | hit | ask | placement mid |
|---|---|---|---|---|
| tracker mid at placement (gate rule as written) | 669 | 93.1 | 92.8 | 91.9 |
| ask only (no tracker quote) | 917 | 92.4 | 93.1 | — |

**Reading.**

- **Gate-pass legs are calibrated to the price paid, in both halves.** CORE_OK is −0.8 pp in H1 and +0.5 pp in H2. The pass set's Brier of 0.0676 is about half the block set's 0.1353; part of that comes from price level, but the calibration gap does not.
- **Each block rule removes legs that lose against their asks.** Three rules have a consistent sign in both halves: under-96c `*PROT`, in-play and NCAAB.
  - Unprotected YES props are −9.1 pp in H1 and −2.2 pp in H2; same sign, smaller in H2.
  - No single block cell reaches |z| 3 at the game level. Pooled, the blocked set is z −2.21.
- **CORE_OK on the mid beats CORE_OK on the ask.** When the floor is checked on the tracker mid, legs hit 1.2 pp *above* the mid, and the ask-only CORE legs hit 0.7 pp below their ask. This agrees with CLA-652/685 (floor on the mid, not the ask).
- **BOOSTER_OK has too few rows to judge (126 rows, 27 games).** H1 and H2 have opposite signs. See §3.5 for the unique-leg view.
- **BOOSTER_ONLY is not a loss class.** These are mostly player NO ceilings under 90c, and they hit 1.4 pp above ask. The gate keeps them off tickets because of ticket length and survival, not miscalibration (§3.4).

### 3.2 Ticket level: where the shortfall lives

Expected vs realized misses per ticket (222 tickets; ticket-leg rows with a null ask or result dropped):

| Half | tickets | gate-pass legs | expected misses | realized | excess | blocked legs | expected | realized | excess |
|---|---|---|---|---|---|---|---|---|---|
| H1 (Dec 1–16) | 125 | 988 | 74.6 | 79 | +4.4 | 3,319 | 504.5 | 572 | **+67.5** |
| H2 (Dec 17–25) | 97 | 833 | 56.0 | 55 | −1.0 | 3,251 | 455.4 | 542 | **+86.6** |
| per ticket | | | | | **+0.02** | | | | **+0.69** |

Excess misses by action (all rows):

| Action | rows | tickets touched | excess misses | per 100 legs |
|---|---|---|---|---|
| BLOCK_PROT_UNDER_96 | 1,058 | 62 | **+71.7** | +6.8 |
| BLOCK_UNPROT_YES | 721 | 83 | **+44.6** | +6.2 |
| BLOCK_INPLAY | 620 | 37 | **+38.5** | +6.2 |
| BLOCK_NCAAB | 1,175 | 103 | **+33.4** | +2.8 |
| CORE_OK | 1,586 | 97 | +4.4 | +0.3 |
| HOLD_WIDE | 39 | 20 | +2.1 | +5.3 |
| BOOSTER_OK | 126 | 34 | +1.8 | +1.4 |
| BLOCK_NO_CLOCK | 546 | 39 | −2.2 | −0.4 |
| ANCHOR_OK | 109 | 19 | −2.8 | −2.5 |
| BOOSTER_ONLY | 2,411 | 175 | −33.8 | −1.4 |

Ticket survival against the asks:

| Ticket set | tickets | won | expected at asks (Σ Π ask) | SD | z |
|---|---|---|---|---|---|
| Actual tickets (every ask present) | 221 | 2 | 7.26 | 2.16 | −2.44 |
| — H1 / H2 | 124 / 97 | 2 / 0 | 5.26 / 2.00 | | |
| — up to 10 legs / over 10 legs | 12 / 209 | 2 / 0 | 4.19 / 3.07 | | |
| **Same tickets cut to gate-pass legs** | 111 | **50** | **51.9** | 4.05 | **−0.47** |
| — H1 / H2 | 54 / 57 | 20 / 30 | 21.17 / 30.73 | | |
| — by gate-pass legs kept: 1–2 / 3–5 / 6–10 / 11+ | 17 / 25 / 10 / 59 | 16 / 18 / 5 / 11 | 15.12 / 18.95 / 5.54 / 12.29 | | |

No placed ticket would have passed the full gate: all 263 carry at least one blocked or BOOSTER_ONLY leg. Blocks by ticket count:

- BOOSTER_ONLY: 192 tickets;
- NCAAB: 114;
- unprotected YES: 93;
- `*PROT` under 96c: 76;
- no clock: 60;
- in play: 49;
- wide: 23.

**Reading.**

- **The ticket shortfall is a leg-composition problem.**
  - The legs the gate passes are priced right (+0.02 misses per ticket).
  - The legs it blocks carry 0.69 extra misses per ticket, which turns an all-hit probability of Π ask into roughly half of that (e^−0.69 ≈ 0.50).
  - The four standing/process blocks explain more than all of it. Sub-90c NO ceilings give back 34 misses.
- **Calibration is restored when only gate-pass legs remain, in both halves.**
  - Across every bucket of legs kept, realized/expected is 0.89–1.06.
  - **This is not a P&L claim.** A pruned ticket is a different, shorter ticket at a different RFQ price. CLA-670 measured multiplicative RFQ markup (P/A 1.02 → 2.26), so the multiplier would have been lower.
- **For winning each leg,** the gate is the right filter: what passes is what the price says it is.

### 3.3 `*PROT` cutoff: leave-one-date-out walk-forward

Unique `*PROT` YES legs (earliest placement), pregame by verified clock. There are 3 dates with pregame `*PROT` placements: Dec 21, 23 and 25. For each held-out date, the rule is to choose the lowest cutoff in {0.90, 0.92, 0.94, 0.95, 0.96, 0.97, 0.98} with ≥ 10 training legs and hit ≥ ask on the other dates. That cutoff is then applied to the held-out date.

| Held-out date | chosen cutoff | train legs ≥ cutoff | held-out ≥ cutoff: hit / n (ask) | held-out < cutoff: hit / n (ask) |
|---|---|---|---|---|
| Dec 21 | 0.95 | 43 | 16 / 16 (95.4) | 213 / 268 (86.3) |
| Dec 23 | 0.95 | 25 | 34 / 34 (97.6) | 115 / 142 (89.0) |
| Dec 25 | 0.95 | 50 | 8 / 9 (95.9) | 44 / 51 (87.3) |
| **Pooled** | | | **58 / 59 (98.3%)** | **372 / 461 (80.7%)** |

At single cents (unique pregame legs, all 3 dates):

| Ask | legs | hit | games |
|---|---|---|---|
| 0.94 | 42 | 37 (88.1%) | 21 |
| 0.95 | 15 | 14 (93.3%) | 11 |
| 0.96 | 13 | 13 | 10 |
| 0.97 | 9 | 9 | 7 |
| 0.98+ | 22 | 22 | 12 |

**Reading.**

- The walk-forward cutoff lands at 0.95 on every fold. This is just under the live 0.96 rule, and the held-out selections hit above ask.
- The 0.95 cent itself hits at its price (93.3% vs 95). Including it adds legs at fair value, not edge.
- Below 0.95 the held-out legs lose 6.4 pp against their asks.
- **Keep 0.96.** Loosening to 0.95 would admit about 15 legs per 3 slates at fair price and lower each ticket's all-hit probability. Standing practice requires t ≥ 3 to loosen any rule, and three dates cannot give that.

### 3.4 Player NO ceilings: placed vs universe

Unique placed legs (earliest placement), pregame, cells with ≥ 20 legs:

| Ask band | Half | Sport | legs | games | hit | ask | z | placement mid (n) |
|---|---|---|---|---|---|---|---|---|
| 90c+ | H1 | NBA | 387 | 40 | 93.3 | 92.2 | 0.73 | 91.2 (319) |
| 90c+ | H2 | NBA | 360 | 38 | 92.8 | 94.0 | −0.87 | 91.1 (200) |
| 90c+ | H1 | NHL | 121 | 16 | 90.9 | 92.4 | −0.51 | 90.6 (38) |
| 90c+ | H2 | NHL | 88 | 5 | 93.2 | 92.5 | 0.17 | 90.7 (20) |
| **85–89c** | **H1** | **NBA** | **266** | **40** | **90.6** | **87.3** | **1.97** | 86.4 (241) |
| **85–89c** | **H2** | **NBA** | **192** | **35** | **91.1** | **87.2** | **1.74** | 86.2 (153) |
| 85–89c | H1 | NHL | 146 | 29 | 86.3 | 87.1 | −0.27 | 86.5 (105) |
| 85–89c | H2 | NHL | 42 | 7 | 88.1 | 87.8 | 0.11 | 86.3 (14) |
| 80–84c | H1 | NBA | 65 | 18 | 69.2 | 82.4 | −1.78 | 81.7 |
| 80–84c | H1 | NHL | 66 | 24 | 90.9 | 82.4 | 2.18 | 81.6 |

Tracker universe, player NO at a tight last mid of 0.85–0.90:

| Half | Sport | legs | games | hit | mid |
|---|---|---|---|---|---|
| H1 | NBA | 882 | 60 | 88.5 | 87.4 |
| H2 | NBA | 607 | 52 | 88.6 | 87.4 |
| H1 | NHL | 305 | 82 | 87.5 | 87.5 |
| H2 | NHL | 87 | 23 | 90.8 | 87.6 |

**Reading.**

- **90c+ NO ceilings (CORE_OK) hit at their price** in both halves and both sports, with |z| ≤ 0.9. These legs are fine on tickets under the gate.
- **NBA 85–89c placed NO ceilings beat their asks in both halves** (+3.3 and +3.9 pp, z 1.97 and 1.74; about z 2.6 if the halves are combined naively).
  - The universe in the same band is only +1.1 pp over mid. So most of the gap is a *placement selection* effect: whatever chose these legs (model/pool ranking) picked better-than-average 85–89c NO legs.
  - This is the NO-ceiling family already shadowed in CLA-602 (big-out teammates), CLA-608 (low creators, WF t ≤ 2.55) and CLA-609 (VSC_out).
- **Mirror check.** NHL 85–89c NO ceilings are flat in both halves (−0.8 and +0.3 pp), and NHL 80–84c is +8.5 in H1 alone (24 games). The lead is NBA-specific.
- **Verdict:** shadow **S696-1** (§6). The standing order stands: no NO-ceiling traps, and no tighter rung on the same player.
  - These legs stay BOOSTER_ONLY, i.e. off Kalshi tickets, until S696-1 passes and Blaine says yes.
  - Their realized rate (90.6–91.1%) is what a ticket would get. That is not high enough to change survival math by much.

### 3.5 Independent tail-total and spread NO boosters (placed, unique legs, non-NCAAB)

Unique legs, pregame by verified clock:

| Sport / type | 85–89c hit / n (ask) | 90–94c hit / n (ask) | under 85c hit / n (ask) |
|---|---|---|---|
| NBA spread NO | 32 / 36 (87.6) | 10 / 10 (92.2) | 22 / 30 (81.5) |
| NBA total NO | 17 / 19 (86.8) | 9 / 9 (92.2) | 20 / 23 (81.6) |
| NBA team total NO | 8 / 8 (87.0) | 4 / 4 (91.8) | — |
| NHL spread NO | 2 / 4 (86.7) | 3 / 4 (91.3) | 11 / 14 (76.1) |
| NHL total NO | — | 7 / 7 (92.1) | 7 / 8 (77.9) |
| NFL spread / total / team total NO (and game NO under 85c) | 4 / 5 (≈ 87.5) | 2 / 2 (91) | 3 / 4 (≈ 77) |
| NHL game NO (moneyline) | — | — | 2 / 2 (66) |
| **Pooled** | **63 / 72 (87.5% vs ~87.3)** | **35 / 36 (97.2% vs ~92.0)** | **65 / 81 (80.2%)** |

In-play game-line NO legs (32 unique, all small cells) are already blocked by L1′ and are not shown.

**Reading.**

- Pregame booster-band legs (85–89c) hit at their price. The 90–94c band went 35 of 36: under a 92c null, at most one miss has p ≈ 0.21. That is consistent with fair pricing plus luck. It is not an edge.
- These legs come from about 40 games on 3–6 dates. There are too few to walk forward by sport.
- **Rule unchanged:** one booster per game, independent games, pregame, tight quote, mid ≥ 0.85. The "extreme" tail-total boosters in the standing order (for example NHL NO Over 9.5) have only 7 placed unique legs here (7 of 7). Their evidence stays with CLA-298/619/643.

### 3.6 "Place early": threshold selection at T−3h vs the last quote

Legs with both a T−3h quote (≥ 180 min before tip) and a last pre-tip quote (0–179 min), both two-sided. Selection is mid 0.90–0.995 and width ≤ 4c.

| Set | legs | games | hit | mid at selection | gap | z | Brier |
|---|---|---|---|---|---|---|---|
| Picked at T−3h (S_E) | 5,327 | 777 | 93.3 | 93.5 | −0.2 | −0.54 | 0.06183 |
| S_E scored at its last mid | 5,327 | 777 | 93.3 | 93.6 | −0.2 | −0.62 | 0.06180 |
| Picked at the last quote (S_L) | 6,065 | 817 | 93.4 | 93.6 | −0.2 | −0.64 | 0.06135 |
| S_E kept at re-quote (still ≥ 0.90, tight) | 4,921 | 769 | 93.6 | 93.7 | −0.1 | −0.38 | 0.05976 |
| **S_E dropped at re-quote** | **406** | 275 | **90.4** | 91.4 at T−3h / **90.5 at last** | −1.0 / −0.1 | −0.68 / −0.05 | 0.0869 |
| S_L legs not in S_E (late additions) | 1,144 | 514 | 92.6 | 92.7 | −0.2 | −0.20 | 0.06803 |

By class (S_E, then the dropped subset scored at T−3h and at the last mid):

| Class / sport | S_E legs | gap (z) | dropped legs | dropped hit | gap vs T−3h mid | gap vs last mid |
|---|---|---|---|---|---|---|
| Game NO / NCAAB | 2,124 | −0.6 (−0.88) | 143 | 88.1 | −3.9 (z −1.44) | −3.0 (z −1.13) |
| Game YES / NCAAB | 838 | −0.2 (−0.20) | 62 | 88.7 | −2.3 | −1.5 |
| Player NO / NBA | 1,578 | +0.3 (0.50) | 98 | 92.9 | +1.3 | +2.3 |
| Player NO / NHL | 316 | +1.6 (1.02) | 47 | 93.6 | +3.1 | +4.0 |
| Player YES (standard) / NBA | 471 | −1.6 (−1.25) | 56 | 91.1 | +0.2 | +1.4 |

Chronological halves for S_E: H1 3,736 legs at −0.4 pp (z −0.95), with 296 dropped at −0.9. H2 1,591 legs at +0.3 pp (z 0.48), with 110 dropped at −1.4.

**Reading.**

- **Picking early and picking late give the same hit rate** (93.3 vs 93.4) at the same mid. Picking early costs no accuracy for a threshold rule. This extends CLA-648 §2.2 from price calibration to selection.
- **The re-quote at submit is worth +0.3 pp on the kept set.** The dropped legs are not "losers": they hit at their *new* mid (−0.1). They simply moved below the floor.
  - For NCAAB game NO legs the drop matters most (−3.9 vs the stale T−3h mid). NCAAB is off live tickets anyway.
  - For player NO legs the dropped legs hit *above* both mids. A downward move on a NO ceiling over-reacts slightly, which agrees with CLA-648's placed-drift table (fell 2c+ → +4.8 vs last mid). The floor rule still says drop them, and nothing here is significant.
- **Standard (unprotected) NBA YES props run −1.6/−1.9 pp** as a class at both horizons. This independent replication on the tracker panel supports the standing rule that YES props must be `*PROT`.

### 3.7 "Place early" for Dabble 16s (Blaine places these himself)

Dabble-style slips are approximated from Kalshi mids:

- One slip per date, built greedily by mid from candidates at mid 0.85–0.97 with width ≤ 4c.
- At most one leg per player or team entity, and at most two legs per game.
- Only dates where all three builds reach exactly 16 legs are counted.

| Build | slips | hits | expected (Σ mid) | 16/16 | ≥ 15 | swaps |
|---|---|---|---|---|---|---|
| No NCAAB: at T−3h | 10 | 150 | 153.0 | 4 | 7 | — |
| No NCAAB: at last quote | 10 | 152 | 153.0 | 3 | 9 | — |
| No NCAAB: T−3h + last-quote swap | 10 | 150 | 152.8 | 4 | 7 | 4 |
| With NCAAB: at T−3h | 18 | 277 | 278.5 | 10 | 16 | — |
| With NCAAB: at last quote | 18 | 274 | 278.6 | 8 | 15 | — |
| With NCAAB: T−3h + swap | 18 | 277 | 278.5 | 10 | 16 | 5 |

Per-date hits (no NCAAB; T−3h / last / swap):

| Date | Dec 3 | Dec 5 | Dec 6 | Dec 8 | Dec 10 | Dec 12 | Dec 16 | Dec 17 | Dec 23 | Dec 26 |
|---|---|---|---|---|---|---|---|---|---|---|
| Hits | 14/16/14 | 16/15/16 | 15/15/15 | 14/15/14 | 13/15/13 | 15/15/15 | 15/14/15 | 16/16/16 | 16/15/16 | 16/16/16 |

**Reading.**

- Build horizon makes no measurable difference: ±2–3 hits over 160–288 legs. Every build lands within 1 to 4.6 hits under its expected count (Σ mid), with no build consistently ahead.
- The swap rule fires about once per 2–4 slips and changed no outcome in aggregate.
- Practical rule: **freeze Dabble 16s whenever the news and goalie gates allow** (NHL about 2:30 PM PT). Re-check quotes and injuries inside 15 minutes of lock, and swap only legs that fail a gate, so the slip stays exactly 16 legs.
- **Limits.** These are Kalshi tracker legs (NBA props, NHL points, NCAAB game legs), not Dabble's own board. The slips are a proxy for selection timing, not Dabble prices.

### 3.8 Core and booster availability per game by horizon (Sora's mirror, from pass 1)

Pool rows (Dec 26–28 quotes, no results). Non-`*PROT`, non-NCAAB, bid ≥ 0.30, width ≤ 4c, verified minutes ≥ 2. Core means mid 0.90–0.995; booster means a game-line NO at mid 0.85–0.90.

| Sport | Verified minutes | run-games | core legs / game | booster legs / game | share of games with ≥ 1 core or booster game-line leg |
|---|---|---|---|---|---|
| NBA | 0–60 / 60–180 / 180–360 / 360–720 | 56 / 95 / 135 / 103 | 3.8 each | 0.05 / 0.09 / 0.04 / 0.00 | 100% |
| NBA | 720+ | 349 | 2.8 | 0.03 | 88.5% |
| NFL | 0–720 (four buckets) | 175 | 3.1–3.6 | 0.33–0.40 | 100% |
| NFL | 720+ | 215 | 3.4 | 0.21 | 100% |
| NHL | 0–720 (four buckets) | 214 | 1.0–1.2 | 0.66–0.73 | 100% |
| NHL | 720+ | 587 | 0.1 | 0.58 | 62.9% |
| NCAAF | 360–720 / 720+ | 6 / 124 | 2.8 / 2.4 | 0 / 0.18 | 100% |

In pools, every non-`*PROT` core leg is a game-line leg: spreads, team totals, totals and moneylines. Standard player props are not pooled.

**Reading.**

- **Core legs are not the binding constraint inside 12 h.** Every NBA, NFL and NHL game has at least one core or booster game-line leg.
- Independence is what binds. Several core legs in one game (for example spread NO plus team-total NO) are one bet on game script. So the usable count is **one core or booster leg per game**. That gives about as many independent non-anchor legs as there are games on the slate.
- NBA games almost never offer an 85–89c booster-band NO. NBA boosters are core-priced (90c+) or nothing.
- NHL is the natural booster sport: about 0.7 booster-band NO legs per game. CLA-673 found that NHL pools carry no `*PROT` props, so an NHL-only Kalshi ticket still has no anchor.

---

## 4. Changes to the live/sharp integration (deltas to CLA-648 §3–4 and CLA-673 §5)

| Input or rule | Evidence here | Change |
|---|---|---|
| Gate pass set (ANCHOR, CORE, BOOSTER) | Calibrated to the ask in both halves (§3.1–3.2) | **Validated, no threshold change.** p_leg = current tight mid |
| CORE floor source | Floor on the mid: +1.2 over mid. Ask-only: −0.7 vs ask (§3.1) | Floor on the mid (or min(model, mid)), never the ask alone. Agrees with CLA-652/685 |
| `*PROT` floor | LODO picks 0.95; held-out 58/59 (§3.3) | **Keep 0.96** |
| **Null ask** | jq `null < 0.96` is true: 1,316 null-ask rows would be mislabelled | **New D5:** a missing ask or bid → BLOCK_NO_QUOTE, checked before any price comparison. The same trap exists wherever a Python port compares `None` after coercion. CLA-261 noted the jq form |
| Re-quote at submit | Drops 7.6% of T−3h picks; kept set +0.3 pp (§3.6) | Unchanged (CLA-648 L2); now quantified |
| Build time | No selection cost from early builds, for thresholds or 16s (§3.6–3.7) | Unchanged: build 60–720 min (NBA, CLA-673 D2), place once the gates pass |
| Booster count | One independent game-line leg per game is available (§3.8) | **New D6:** count independent legs per game, not core legs. At most one core-or-booster game-line leg per game unless it is a `*PROT` anchor |
| NO ceilings 85–89c | NBA placed +3.3/+3.9, below the bar (§3.4) | Shadow S696-1 only; stays BOOSTER_ONLY |
| **Ticket audit** | The shortfall is +0.69 misses per ticket from blocked legs (§3.2) | **New A696:** every pre-bet snapshot records expected misses split into pass and blocked legs; the post-mortem reports realized vs expected for each part |

Sharp-book steam, injury news and live state are unchanged from CLA-648 §3 and CLA-673 §4:

- steam is a veto only;
- hold a game for 20 minutes after an availability change;
- no in-play legs on pregame tickets, using the verified clock.

---

## 5. Implementable output

### 5.1 Feature definitions (additions)

| Feature | Definition |
|---|---|
| `verified_min_to_start` | (best_start_utc − T_submit)/60. NBA best start = ESPN scheduled + 10 min (CLA-649/673) |
| `p_leg` | Tight current mid: width ≤ 4c, bid ≥ 0.30, age ≤ 120 s. Else null |
| `quote_ok` | ask and bid both non-null. Else BLOCK_NO_QUOTE (D5) |
| `indep_unit` | game key for game-line legs; game key + player for props |
| `exp_miss_pass` | Σ(1 − p_leg) over legs whose action ends in `_OK` |
| `exp_miss_blocked` | Σ(1 − ask) over legs that are not `_OK` (must be 0 on a compliant ticket) |
| `s696_tag` | NBA player NO, ask 0.85–0.899, pregame, tight. Shadow only |

### 5.2 Pseudocode (ticket audit A696, runs at T_build and at T_submit; the T_submit result binds)

```
for leg in ticket.legs:
    if leg.ask is None or leg.bid is None: action = BLOCK_NO_QUOTE        # D5
    else: action = gate_v2(leg)                       # CLA-648 L0-L5 + CLA-673 L1' and L5'
units = group legs with action in {CORE_OK, BOOSTER_OK} by indep_unit
if any unit has more than 1 game-line leg: keep the highest p_leg, mark the rest DUP_GAME_UNIT   # D6
exp_pass    = sum(1 - p_leg for OK legs)
exp_blocked = sum(1 - ask for non-OK legs)
ticket_verdict = PASS if exp_blocked == 0 and at least one ANCHOR_OK
                 else NO_PROTECTED_ANCHOR if exp_blocked == 0
                 else BLOCK
write the immutable pre-bet snapshot {exp_pass, exp_blocked, actions, verified clocks}
post-mortem: realized misses split by pass/blocked; flag if pass-set excess > +0.5 over 10 tickets
```

### 5.3 Prototype

`CLA-696_scripts/cla696_gate_replay.py` holds pure functions:

- `leg_action`;
- `ticket_audit`;
- `replay`;
- a `--selftest` with 15 leg cases and 7 ticket checks.

It ports stage A1/A3 and adds D5. It also maps a non-core sport to BLOCK_SPORT. **It has not been executed**, because python3 needed approval in this runner. Run `python3 -I cla696_gate_replay.py --selftest` and expect `PASS`.

On `a1_legs.jsonl` the port should reproduce the jq actions on every row with a non-null ask. The 1,316 null-ask rows become BLOCK_NO_QUOTE; all report tables already exclude them. The desk-check found no other difference.

### 5.4 Shadow-output schema `cla696.gate_replay.v1` (one line per ticket)

| Key | Type | Meaning |
|---|---|---|
| `schema` | string | `cla696.gate_replay.v1` |
| `tk`, `d` | string | Combo ticker, slate date |
| `n_legs`, `n_ok`, `n_anchor` | int | Leg counts |
| `actions` | object | Count per gate action |
| `ticket_verdict` | string | PASS, NO_PROTECTED_ANCHOR or BLOCK |
| `first_block` | string/null | First blocking action in leg order |
| `ok_exp_miss`, `ok_real_miss` | number | Expected (at ask or mid) and realized misses on gate-pass legs |
| `blocked_exp_miss`, `blocked_real_miss` | number | The same for blocked legs (must be 0 / null on a compliant live ticket) |
| `p_ok_product_at_ask` | number | Π ask over gate-pass legs |

Leg-level lines keep CLA-673's `cla673.gap_live.v2` schema, plus `quote_ok`, `indep_unit` and `s696_tag`.

---

## 6. Promotion criteria and pre-registered tests

Nothing here goes live without Blaine's yes. Accuracy items need a forward walk-forward t ≥ 3.0, every version counted in the ledger, and one untouched holdout. Backtest 05 stays first, and the Dec 27+ results stay sealed until it is.

| ID | Type | Hypothesis / requirement | Pass rule | Fail / stop rule |
|---|---|---|---|---|
| **P696-A** | process (Blaine sign-off, no t-stat) | Ticket audit A696 plus D5 null-quote block plus D6 one unit per game | On the next 10 requested tickets: `blocked_exp_miss` = 0 on 10 of 10; every leg has a non-null two-sided quote at submit; at most one game-line core or booster leg per game | Any violation → stop and report |
| **M696-1** | monitor | Gate-pass legs stay calibrated forward | Over the next 20 tickets, pass-set realized − expected misses within ±0.25 per ticket (date-clustered) | Excess > +0.5 per ticket over 10 tickets → re-audit thresholds |
| **S696-1** | accuracy, shadow | NBA placed player NO ceilings at 85–89c ask hit above ask | Next 12 NBA slates after the holdout opens: ≥ 300 unique legs on ≥ 8 dates; game-clustered z ≥ 3 vs ask *and* vs the last tight mid; gap > 0 on ≥ 70% of dates; an expanding-offset Brier t ≥ 3 | z < 1 after 150 legs, or gap ≤ 0 vs mid pooled → close (join the CLA-602/608 family closure) |
| S648-3 | monitor (unchanged) | `*PROT` 96c+ tight anchors hit ≥ ask − 1 pp | ≥ 60 legs | Two misses in the first 40 → re-audit |
| S648-1, S648-2 | unchanged (CLA-673 re-sizing) | — | — | — |

---

## 7. Maya's red-team notes

1. **Pruned-ticket calibration is not a payout.** The 50/111 vs 51.9 result shows that gate-pass legs are priced right *jointly*, including same-ticket correlation. A pruned ticket has fewer legs and a lower RFQ multiple, so the result cannot be read as "the gate would have won $X". I report no dollar counterfactual because the RFQ price of a pruned ticket was never quoted. Using fill `P` would be wrong.
2. **Repeated legs.** Ticket-legs repeat the same market across tickets: 8,391 rows hold far fewer unique legs. Game-clustered z handles within-game dependence. The unique-leg tables (§3.3–3.5) give the same signs.
3. **Is the block set's loss just price level?** The blocked set is cheaper (85.4c vs 92.8c), and low-priced legs might be noisier. But the *calibration gap* (hit − ask) is what differs: −2.3 vs −0.2. BOOSTER_ONLY, the cheapest class (84.0c), is +1.4. Price level does not explain the loss. The loss sits in four specific rules.
4. **The `*PROT` rule is partly in-sample.** CLA-296 drew the 96c rule from Dec 21–26. The leave-one-date-out check has only 3 folds and 59 selected held-out legs; that is a stability check, not a t ≥ 3 test. The rule is kept on prior evidence and the 47/47 record, not on this fold alone.
5. **In-play clock.** In-play status uses the tracker tip (ESPN scheduled) + 10 min for NBA. A few NBA legs bought 0–10 minutes after the scheduled tip are counted as pregame. Shifting them would move the in-play cell, not the pass set.
6. **The S696-1 selection effect is opaque.** I do not know which ranking chose these placed 85–89c NO legs. If the ranking used information after placement (for example a later model file), the lead would be look-ahead. TLL placement asks are pre-trade, but the selection *rule* is not reconstructed. That is why S696-1 must be re-run on a pre-registered selection, such as the S648-1 zero-reach tag or the CLA-608 low-creator flag.
7. **The Dabble proxy has few slips** (10–18). The test can only rule out large horizon effects (more than about 0.3 hits per slip). It cannot rule out small ones.
8. **Leakage.** All quotes are pre-tip or carry a pre-outcome timestamp. Placement mids come from tracker rows at or before the placement time (CLA-641 construction). No Dec 27+ result was read.

---

## 8. Multiple-testing ledger (this brief)

| Family | Looks | Best statistic | Status |
|---|---|---|---|
| Gate replay by action × half | 30 | z 3.73 (ANCHOR_OK; known) | process validated |
| Class × action | 23 | z 2.01 (game NO CORE, small) | descriptive |
| Ticket excess and survival (actual, pruned, halves, length) | 10 | z −2.44 (actual) / −0.47 (pruned) | process validated |
| `*PROT` LODO cutoff + cent detail | 8 | 58/59 held-out | rule kept (0.96) |
| NO ceilings by band × half × sport (+ universe) | 20 | z 1.97 (NBA 85–89 H1) | shadow S696-1 |
| Booster types × band × phase | ~15 cells | p 0.21 | rule unchanged |
| Horizon threshold selection (sets, classes, halves) | 19 | z −1.44 | closed (no horizon cost) |
| Dabble 16 horizon (3 builds × 2 universes) | 6 | ±3 hits | closed |
| Availability per game | 17 | descriptive | process D6 |
| **Total** | **about 150** | | **0 promoted** |

Running total for the live/sharp sub-index: CLA-648 added 10 families and CLA-673 one. This brief adds 4 accuracy families (gate replay, `*PROT` LODO, NO-ceiling band, horizon selection). All have 0 promotions.

---

## 9. Sora's exploration notes (15% slot)

These are for `research/alpha_scanner/EXPLORATION_LOG.md`. I did not edit that file in this run.

- **Mirror of the shortfall.** The same four rules that hold the ticket losses (under-96 `*PROT`, unprotected YES, in-play, NCAAB) are standing orders Blaine already set. The realized cost of breaking them in December is about 188 excess misses over 263 tickets. That is a concrete compliance KPI for the org-chart reviews: "excess misses from blocked legs per ticket", target 0.
- **Testable hypothesis (to Maya): placed-leg selection beats the universe in the NBA 85–89c NO band.** Reconstruct the December ranking that chose those legs from pool and model files stamped before placement. Score the same ranking on unplaced legs. If the unplaced top-ranked legs also beat their mids, the ranking carries information; if not, S696-1 is a selection artifact.
- **Survival framing for ticket audits.** e^−excess is a clean ticket-level loss metric: e^−0.69 ≈ 0.50 means blocked legs halved every ticket's chance. A rolling per-ticket "survival tax" from the post-mortem would flag drift faster than leg hit rates, because it adds evidence across legs.
- **Dead end:** horizon-dependent selection for Dabble or threshold tickets. Early and late picks are equally accurate at equal mids (§3.6–3.7).

---

## 10. What Blaine needs to know

- **The gate works as a filter.** Legs it passes hit at the price paid: 92.6% against 92.8c across 1,821 placed ticket-legs, steady in both halves of December.
  - The legs it blocks are where the tickets lost: under-96c `*PROT`, unprotected YES props, in-play legs and NCAAB.
  - Those legs added about 0.7 extra misses per ticket, roughly halving every ticket's chance to cash.
- **Cut to only gate-passing legs,** the December tickets would have won about as often as the asks implied (50 against 51.9 expected). As placed, they won 2 against 7.3 expected.
  - The pruned tickets would have paid smaller multiples, so this is not a profit claim.
- **Keep the 96c `*PROT` floor.** A walk-forward check lands on 95–96c, and the 95c legs hit only at their price.
- **Building early costs nothing.** Kalshi legs and Dabble 16s picked 3+ hours out hit the same as legs picked at the last quote. Re-quoting at submit trims about 8% of legs that slipped below the floor.
- **No edge found, nothing promoted, no stake changes.** Stakes stay in dollars.
- **Three process items need your yes:**
  1. block legs with a missing quote;
  2. at most one game-line core or booster leg per game;
  3. record expected misses for pass and blocked legs in every pre-bet snapshot.
