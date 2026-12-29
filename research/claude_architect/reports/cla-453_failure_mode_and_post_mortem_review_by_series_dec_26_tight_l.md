# CLA-453 — Failure-mode and post-mortem review: by series, Dec 26 (tight liquidity)

Claude Architect worker 2, Dec 27, 2026, 10:40–11:10 PM PT. This is research only. No bets, RFQs, production edits, daemon restarts or commits were made. No SQLite database was opened. Every computation ran as inline `jq` on JSONL files; `python3 -c` needed approval in this runner, so the Python in §8 is a port that has **not been executed**. Programs, intermediate files and check values are in `research/claude_architect/reports/CLA-453_scripts/README.md`.

Holdout: no result for any game on Dec 27, 2026 or later was used. Legs are filtered on the ticker date token (`26DEC26` or earlier), not on `slate_date`. One disclosure: while checking why three Dec 26-labelled tickets were missing from the graded table, one command printed the settlement summary counts of `D26LATE_BIG_PROT_5`. That ticket has 44 of its 45 legs on Dec 27 games. No leg grade was printed, and the numbers are used nowhere in this report.

---

## 1. Summary for Blaine

1. **Tight quotes on placed legs are honest; wide quotes are not.** Across 4,704 unique placed Kalshi legs from Dec 3–26, matched to their own placement-time bid and ask:
   - Tight legs (bid 30c+, width 4c or less): 3,424 legs hit 88.7% against an 89.0c ask (z −0.4).
   - Wide legs, 5–7c: 429 legs hit 83.4% against an 88.8c ask (−5.4 pp, game-clustered z −2.5).
   - Wide legs, 8c+ with a real bid: 115 legs hit 76.5% against 87.9c (−11.4 pp, z −2.75).

   In the 32,368-leg tracker universe, wide legs land on the **mid**, not the ask. An ask-based price floor therefore credits a wide leg with about half its width in probability it does not have.
2. **Inside Protected Picks, width does not matter. Price band does.**
   - Protected YES at 90–95c: tight 83.5% and wide 85.8%, both 6.5–8.8 pp under the ask.
   - Protected YES at 96c+: 101 of 101 priced legs hit, 51 of 51 on Dec 26, at any width.

   The Protected shortfall is the known under-96c gap, not a liquidity effect.
3. **Outside Protected, wide legs are the expensive ones.**
   - Standard (non-Protected) wide legs: 190 legs, efficiency (hit ÷ ask) 0.894 ± 0.040. Each one cut a ticket's realised value by about 11%.
   - Standard tight legs: efficiency 1.002 ± 0.007 on 3,130 legs.
   - A walk-forward veto would have switched on from Dec 22. Out of sample it then covered 133 legs at 81.2% against an 87.0c ask, but 108 of those legs are from Dec 23 alone. Forward t is about 2, below the 3.0 bar.
4. **Dec 26 was not lost to liquidity.** The 38 graded tickets went 0 clean.
   - Priced tickets expected 0.56 clean at the mid and had 216 misses against 186 expected (z ≈ 1.1, game-clustered).
   - The morning standard waves (`D26W2/W3/W4`, `COS089`, `D26_80_100X`) were almost all tight legs. They died with 1–7 misses each, against 1.8–5.9 expected. That is ticket length, not mispricing.
   - The Protected tickets (`D26_PROT_*`, `D26EVE_PROT_*`) died on Protected YES legs under 96c: 99 of their 104 misses.
5. **By series on Dec 26**, the cost came from a few series and from leg reuse:
   - **KXNBAREB NO ceilings:** 42 unique legs at 81% against 84.6c, placed 249 times, 55 missed placements. Before Dec 26 this series ran +2.7 pp on 340 legs, so no as-of rule could have flagged it.
   - **Protected YES series:** KXNBAASTPROT −7.0 pp, KXNBA3PTPROT −10.8 pp and KXNFLRECYDSPROT −21.4 pp.
   - **Reuse:** legs on 8 or more tickets were 16% of unique legs but 45% of missed placements (112 of 248).
6. **Three audit failures made 23% of Dec 26 placements unauditable**, 392 of 1,718:
   - `D26LIVE_*` tickets have no fill row.
   - Three untracked tickets, one manual ticket and `D26_ELYH3Y` carry no bid.
   - `D26_80_500X` and `D26_80_1000X` applied the 80% floor to `model_p`: 47 of 51 legs had 70–79c asks.

   Those model-over-market legs lost to the mid. Across all dates, 393 placed legs with the model 5c+ over the mid hit 77.6%: the mid said 78.9% and the model 87.6%.
7. **Passed winners.** Dec 26's tracker had 161 tight legs at mid 93c+, and they hit 156 times (96.9%). Only 9 were placed; placed tight legs sat at 80–90c mid. But this supply cannot fund big multiples. A whole-slate ticket of tight 93c+ legs (one per player, at most 3 per game) averages 2.8x over 19 days and never reaches 10x. On Dec 26 it gave 6.5x with 2 misses. **A 250x–1,000x Kalshi ticket has to be filled with 80–90c and Protected <96c legs. That is where the excess misses live, so P(clean) is close to 1/multiple whatever the leg rules.**
8. **Fixes.** All are shadow-only until Blaine says yes:
   - F1: block any leg with no logged two-sided quote.
   - F2: apply the probability floor to `p_leg = min(model_p, mid)`, never to the ask or the model alone.
   - F3: log standard wide legs (no veto yet).
   - F4: keep the existing Protected YES ≥ 96c gate.
   - F6: cap leg reuse at 3 earlier placements per slate.
   - Size multiples to the supply. Section 7 has thresholds, a shadow file for Dec 26 (1,718 rows) and promotion criteria.

No rule in this report rescues a Dec 26 ticket at anything near its posted multiple. The combined veto (F1–F5) "rescues" 22 of 38 tickets only by deleting them: what survives is 0–35 legs worth 1.0x–2.1x (§5.3).

---

## 2. Data and method

| Input (read-only) | Use |
|---|---|
| `data/real_kalshi_combos.jsonl` | Placement-time leg quotes. `combo_fill`, `accept_fill`, `accept_fill_reconstructed` and the untyped fill rows that carry `ts_pt` (settlement and correction rows are excluded). The bid comes from `side_bid`, `bid_at_place`, `bid`, `live_bid`, or `yes_bid`/`no_bid` by side. |
| `research/claude_architect/reports/CLA-269_scripts/audit_legs_replay.jsonl` | 10,953 graded placed ticket-legs, 277 tickets, Dec 3–26: result `y`, class, game, ticket |
| `research/claude_architect/reports/CLA-264_scripts/panel_cls.jsonl` | 32,368 graded tracker legs (universe), Dec 3–26, with quote class, width and mid at a tracker snapshot |
| `research/discovery/all_sport_booster_universe.md` | Booster context (no Dec 26 booster ticket was graded) |

**Join.** Each graded leg is keyed on `tag | ticker | side` against the fill rows; 9,606 of 10,953 matched. The 1,347 unmatched are tickets whose ledger row has no leg list (`D26LIVE_*` and some Dec 16–25 `U_*` and `D22_*` tickets). For every matched leg, the ask from the fill row equals the audit ask, so the join is clean.

**Quote class** (identical to CLA-264, applied to the placement quote):
- `NO_BID`: no bid, or bid 0.
- `OUT_OF_BAND`: ask under 80c or over 98c.
- `EMPTY_BOOK`: bid under 30c.
- `WIDE_BID_BACKED`: width 8c or more.
- `WIDE_5_7C`: width 5–7c.
- `TIGHT`: width 4c or less.

Width is `round((ask − bid) × 100)` and mid is `(ask + bid)/2`.

**Statistics:**
- Unique legs are `unique_by(ticker + side)`, keeping the earliest placement.
- Standard errors are clustered by game.
- Efficiency is hit ÷ mean ask: the factor by which a leg multiplies a ticket's realised value when every leg must hit.
- Walk-forward rules learn only from earlier dates.

---

## 3. Leg-level results

### 3.1 Calibration by placement quote class (unique placed legs, Dec 3–26)

| Class | Legs | Games | Hit | Ask | Hit − ask (z) | Mid | Hit − mid (z) | Brier ask / mid |
|---|---|---|---|---|---|---|---|---|
| TIGHT | 3,424 | 313 | 88.7% | 89.0 | −0.3 (−0.4) | 88.1 | +0.6 (+1.0) | 0.0987 / 0.0987 |
| WIDE_5_7C | 429 | 63 | 83.4% | 88.8 | −5.4 (−2.5) | 86.0 | −2.6 (−1.3) | 0.1345 / 0.1322 |
| WIDE_BID_BACKED | 115 | 35 | 76.5% | 87.9 | −11.4 (−2.75) | 82.9 | −6.3 (−1.7) | 0.1929 / 0.1803 |
| EMPTY_BOOK | 120 | 32 | 93.3% | 91.1 | +2.2 (+0.9) | n/a (bid under 30c) | | 0.0634 |
| NO_BID | 56 | 14 | 85.7% | 86.4 | −0.6 | n/a | | 0.1175 |
| OUT_OF_BAND | 560 | 175 | 73.0% | 75.4 | −2.4 (−1.2) | 74.4 | −1.4 | 0.1860 / 0.1853 |

Dec 26 alone (356 unique priced legs):

| Class | Legs | Games | Hit | Ask | Mid |
|---|---|---|---|---|---|
| TIGHT | 198 | 19 | 87.4% | 89.3 | 88.2 |
| WIDE_5_7C | 42 | 9 | 95.2% | 90.3 | 87.6 |
| WIDE_BID_BACKED | 12 | 6 | 83.3% | 92.3 | 87.3 |

Dec 26 alone is too small to say anything about width.

### 3.2 Control for Protected status, side and price band (unique legs)

| Protected | Side | Ask band | Tight: n, hit − ask | Wide: n, hit − ask (z) |
|---|---|---|---|---|
| no | NO | 80–89 | 1,187, +0.7 | 81, −2.1 (−0.4) |
| no | NO | 90–95 | 1,085, +0.8 | 45, −10.3 (−1.7) |
| no | NO | 96+ | 89, −0.5 | — |
| no | YES | 80–89 | 429, −0.7 | **42, −17.7 (−2.3)** |
| no | YES | 90–95 | 334, −2.7 | — |
| yes | YES | 80–89 | 135, −2.6 | 175, −6.0 (−1.5) |
| yes | YES | 90–95 | 133, **−8.8 (−2.4)** | 141, **−6.5 (−2.1)** |
| yes | YES | 96+ | 26, +3.1 (26 of 26 hit) | 38, +2.9 (38 of 38 hit) |

Width has opposite meanings in the two books:
- **Standard markets:** a wide quote marks a leg the market itself prices below its ask, and the placed ones did worse still.
- **Protected markets:** books are structurally about 3.6c wide (CLA-303), so width carries no information. Price band is the signal: under 96c loses 6–9 pp, 96c+ loses nothing.

### 3.3 Universe check (tracker legs, placed or not)

| Group | Class | n | Hit | Ask | Mid |
|---|---|---|---|---|---|
| NBA/NHL standard NO | TIGHT | 7,966 | 88.3 | 88.9 | 88.1 |
| NBA/NHL standard NO | WIDE_5_7C | 247 | 88.3 | 90.5 | 87.7 |
| NBA/NHL standard NO | WIDE_BID_BACKED | 96 | 81.3 | 90.3 | **81.3** |
| NBA/NHL standard YES | WIDE_BID_BACKED | 45 | 80.0 | 87.4 | 76.8 |
| NCAAB NO | WIDE_5_7C | 586 | 89.1 | 91.9 | 89.0 |

In the universe, wide legs are calibrated to the mid (|hit − mid| at most 3 pp, all z under 1.4). The placed wide standard legs, 192 with a mid, hit 78.1% against an 84.0c mid: about 6 pp below even the mid. That extra gap is selection. The placer took wide legs whose model said "high" (§3.5).

### 3.4 Walk-forward probability basis (placed legs, 14 test dates, 3,659 legs)

| Price used | Brier | Difference vs mid (game-clustered SE) |
|---|---|---|
| ask | 0.1043 | mid − ask = −0.00066 (0.00028), z −2.4 |
| mid | 0.1037 | — |
| mid + class offset learned on earlier dates | 0.1045 | +0.00082 (0.00054): worse |
| Wide legs only (548): ask / mid / offset | 0.1471 / 0.1425 / 0.1476 | mid − ask −0.00454 (0.00161), z −2.8 |

**The mid is the leg probability. A fitted width haircut over-corrects.** This agrees with CLA-184, CLA-274 and CLA-303.

### 3.5 Model over market (unique placed legs with model, ask and bid)

| Model − mid | n | Games | Hit | Mid | Model | Hit − mid (z) | Brier mid / model / min |
|---|---|---|---|---|---|---|---|
| 5c+ over | 393 | 143 | 77.6 | 78.9 | **87.6** | −1.3 (−0.5) | 0.1716 / 0.1779 / 0.1716 |
| 2–5c over | 625 | 154 | 88.5 | 86.3 | 89.6 | +2.2 (+1.6) | 0.0976 / 0.0977 / 0.0976 |
| within 2c | 1,373 | 155 | 89.0 | 88.7 | 88.9 | +0.3 | 0.0958 / 0.0958 / 0.0957 |
| model under | 332 | 99 | 89.2 | 90.0 | 86.0 | −0.9 | 0.0949 / 0.0965 / 0.0965 |

When the model says 87.6% and the market says 78.9%, the market wins. A model-only floor (`D26_80_500X` and `D26_80_1000X`) admits exactly these legs.

### 3.6 Leg efficiency (hit ÷ ask) by category, unique placed legs

| Category | Legs | Games | Hit | Ask | Efficiency ± SE | ln(efficiency) per leg |
|---|---|---|---|---|---|---|
| Protected YES 96c+ | 86 | 29 | 100.0 | 97.5 | 1.025 ± 0.005 | +0.025 |
| Standard tight | 3,130 | 311 | 89.1 | 88.9 | 1.002 ± 0.007 | +0.002 |
| Standard, other in-band | 130 | 32 | 93.1 | 90.9 | 1.024 ± 0.024 | +0.024 |
| Standard out of band | 497 | 173 | 73.0 | 74.5 | 0.981 ± 0.027 | −0.019 |
| Protected YES under 96c | 671 | 43 | 81.2 | 87.5 | **0.929 ± 0.027** | −0.074 |
| Standard wide | 190 | 48 | 78.4 | 87.7 | **0.894 ± 0.040** | −0.112 |

A 1,000x Protected ticket carrying 70 Protected YES legs under 96c has a realised value factor of about e^(−0.074×70) ≈ 0.006 from those legs alone.

---

## 4. Dec 26 by series

### 4.1 Series table (unique priced legs on Dec 26; placements count every ticket the leg was on)

| Series, side | Unique | Hit | Ask | Mid | Mean width | Placements | Missed placements | Before Dec 26: n, hit − ask (z) |
|---|---|---|---|---|---|---|---|---|
| KXNBAREB NO | 42 | 81.0 | 84.6 | 83.9 | 1.4 | 249 | **55** | 340, +2.7 (+1.65) |
| KXNBAASTPROT YES | 31 | 83.9 | 90.8 | 90.3 | 3.3 | 158 | 32 | 95, −4.8 (−1.3) |
| KXNBAREBPROT YES | 60 | 90.0 | 92.6 | 90.5 | 4.9 | 327 | 32 | 194, −1.6 |
| KXNBA3PTPROT YES | 21 | 81.0 | 91.7 | 89.9 | 4.5 | 97 | 15 | 105, +0.6 |
| KXNBAPTS NO | 31 | 87.1 | 84.1 | 83.4 | 1.5 | 104 | 11 | 413, +0.3 |
| KXNBAPTSPROT YES | 42 | 85.7 | 88.3 | 87.2 | 3.5 | 129 | 11 | 108, −12.4 (−2.3) |
| KXNFLRECPROT YES | 10 | 90.0 | 88.8 | 88.9 | 4.9 | 45 | 10 | 16, −12.7 |
| KXNFLRECYDSPROT YES | 14 | 64.3 | 85.7 | 89.3 | 4.0 | 51 | 10 | 18, −26.8 |
| KXNBA3PT YES | 14 | 71.4 | 83.1 | 82.6 | 1.1 | 50 | 9 | 135, +2.9 |
| KXNHLSPREAD NO | 9 | 77.8 | 82.8 | 77.9 | 1.0 | 20 | 5 | 34, −6.5 |
| KXNHLPTS NO | 21 | 100 | 90.9 | 89.6 | 2.6 | 21 | 0 | 377, −0.2 |
| KXNHLTOTAL NO | 8 | 100 | 84.5 | 77.1 | 2.3 | 18 | 0 | 31, +3.5 |
| KXNBAPRAPROT YES | 19 | 100 | 86.9 | 87.0 | 5.8 | 49 | 0 | 18, −21.0 |

Full table: `CLA-453_scripts/p5_dec26_by_series.json`.

Reading:
- **KXNBAREB NO is the single biggest Dec 26 cost, and its quotes were tight** (mean width 1.4c). Five rebound ceilings each missed on 8–11 tickets (CLAXTON 10, A. BAILEY 8, B. MILLER 8, W. CARTER 12, D. DANIELS 12). The series had a clean record before Dec 26, so no as-of series rule would have caught it. The fix is exposure: reuse caps and the standing "no player NO ceiling traps" order, which postdates these tickets.
- The Protected series that hurt (AST, 3PT, NFL receiving yards) are all under 96c.
- The tight NHL series (player points NO, total NO) went 29 of 29.
- The series-tight football ladders for Dec 26 were measured by CLA-264 from the only on-disk snapshot of those books: 145 tight sides hit 75.2% against an 88.5c mid, game-clustered SE 8.2 pp. Rungs of one game move together, so cluster on the game.

### 4.2 Dec 26 tickets

| Ticket group (count) | Legs (range) | Misses (range) | Miss composition | Expected misses at ask |
|---|---|---|---|---|
| Morning standard waves: `COS089_*`, `D26_80_100X`, `W2*`, `W2B*`, `W3*`, `W4*`, `80_50X`, `85_50X` (15) | 15–43 | 1–7 | **all tight standard legs** | 1.8–5.9 |
| `D26_80_500X`, `D26_80_1000X` (2) | 24–27 | 7–8 | 13 of 15 are sub-80c asks (model floor) | 5.6–6.2 |
| `D26_PROT_*` (3), `D26EVE_PROT_*` (5) | 51–125 | 5–14 | **all Protected YES under 96c** | 3.6–8.4 |
| `D26_ELYH3Y` | 46 | 7 | Protected YES under 96c, no bid logged | 6.4 |
| `D26LATE_PROT_*` (4, 8:08–8:15 PM) | 15–25 | 3–6 | Protected <96c plus sub-80c legs from games in play | 2.6–5.0 |
| `D26LIVE_PROT_*` (3) | 53–65 | 6–13 | no fill row: unauditable | 5.1–7.3 |
| Untracked and manual (4) | 32–52 | 6–10 | no quote logged | unknown |

Totals:
- The 34 priced tickets expected 0.73 clean at the ask and 0.56 at the mid. Actual: 0.
- They expected 2.21 tickets with at most one miss. Actual: 1.
- Misses were 216 against 186.2 expected at the mid, game-clustered SE 26 (z 1.1).

The dominant loss mechanism is ticket length, which is the CLA-296 identity: expected misses ≈ ln(fair multiple). Leg mispricing is concentrated in Protected YES under 96c.

### 4.3 Reuse on Dec 26

| Tickets carrying the leg | Unique legs | Hit | Placements | Missed placements |
|---|---|---|---|---|
| 1 | 133 | 109 | 133 | 24 |
| 2–3 | 175 | 154 | 449 | 53 |
| 4–7 | 73 | 61 | 389 | 59 |
| 8+ | 75 | 65 | 747 | **112** |

Overall, 456 unique legs filled 1,718 placements, and 67 unique misses produced 248 missed placements. Reuse does not change any one ticket's expected misses. It makes the tickets fail together: one rebound ceiling killed 10 tickets at once.

---

## 5. Two-sided counterfactuals

### 5.1 Missed legs: veto rules applied to all 277 placed tickets (Dec 3–26)

| Rule | Tickets rescued | Rescued to 1 miss or fewer | Legs dropped | Winning legs dropped | Missed legs dropped | ln(multiple) removed |
|---|---|---|---|---|---|---|
| r1 standard wide (width ≥ 5c) | 0 | 20 | 265 | 204 | 61 | 35.4 |
| r6 standard wide YES only | 0 | 20 | 64 | 43 | 21 | 10.2 |
| r2 any wide | 6 | 29 | 1,141 | 930 | 211 | 126.5 |
| r4 Protected YES under 96c | 26 | 46 | 1,877 | 1,540 | 337 | 222.5 |
| r5 = r1 + r4 | 28 | 50 | 2,142 | 1,744 | 398 | 257.8 |
| r3 anything not tight | 38 | 80 | 2,967 | 2,367 | 600 | 461.3 |

Four of the 277 tickets were clean as placed. A "rescue" here means every miss sits in vetoed legs, but each rescue also strips most of the ticket's multiple (§5.3).

### 5.2 Dec 26 flags (shadow rules, §7) on the 38 graded tickets

| Flag | Placements | Unique (hit) | Missed placements | Winning placements | Tickets rescued alone |
|---|---|---|---|---|---|
| F1 unquoted (no bid or no fill row) | 392 | 179 (145) | 70 | 322 | 8 |
| F2 floor breach: `p_leg` under 80c | 115 | 65 (50) | 32 | 83 | 4 |
| F3 standard wide | 10 | 7 (6) | 1 | 9 | 0 |
| F4 Protected YES under 96c | 690 | 171 (142) | 115 | 575 | 10 |
| F5 model 5c+ over mid | 163 | 55 (43) | 44 | 119 | 0 |
| F6 reuse: leg already on 3+ earlier tickets that day | 692 | 148 (126) | 105 | 587 | 6 |

### 5.3 Why "rescued" is not "won"

Under F1–F5 combined, 22 of 38 Dec 26 tickets have zero misses left. But 11 of them have no legs left at all, and the rest keep ln(multiple) of 0.04–0.75 (1.0x–2.1x). No ticket survives at a multiple anyone asked for.

The constructive question is what could have been placed instead.

### 5.4 Passed winners: Dec 26 tracker, tight legs

| Mid band | Universe legs | Hit | Placed (hit) | Passed (hit) |
|---|---|---|---|---|
| 80–85 | 248 | 82.3% | 35 (32) | 213 (172) |
| 85–90 | 245 | 88.2% | 46 (40) | 199 (176) |
| 90–93 | 160 | 91.9% | 30 (28) | 130 (119) |
| 93–95 | 95 | 97.9% | 7 (7) | 88 (86) |
| 95+ | 66 | 95.5% | 2 (2) | 64 (61) |

The 93c+ tight legs were left on the board. But here is what they can fund: a whole-slate ticket built from them, one per player, by mid rank.

| Mid floor, per-game cap | Days | Mean legs | Mean multiple at ask | Max | Days reaching 10x | Clean days | Misses (expected at mid) |
|---|---|---|---|---|---|---|---|
| 93c, 3 | 19 | 26.7 | 2.8x | 6.5x | 0 | 6 | 28 (21.7) |
| 93c, 4 | 19 | 33.4 | 4.0x | 12.3x | 1 | 6 | 37 (27.6) |
| 90c, 3 | 19 | 34.5 | 6.5x | 24.6x | 3 | 4 | 39 (34.1) |
| 90c, 4 | 19 | 44.5 | 13.8x | 68.4x | 9 | 3 | 55 (45.3) |

Dec 26 results:
- 93c with a cap of 3: 51 legs, 6.5x, 2 misses.
- 90c with a cap of 4: 75 legs, 24.8x, 3 misses.

The tracker excludes Protected markets, and Protected YES 96c+ adds supply that went 101 for 101. Even so, multiples of 250x–1,000x cannot be built from legs that are actually 93%+.

**Dabble.** The 16-leg tight list (one per player, at most 4 per game, ranked by mid) hits 257 of 272 legs over 17 days, with 7 of 17 slips clean, at a 96.2c mean mid. Dec 26: 14 of 16. This agrees with CLA-264 and CLA-303. Rank Dabble legs by the mid of a tight Kalshi twin quote.

---

## 6. Failure modes found

| # | Failure | Evidence | Fix |
|---|---|---|---|
| FM1 | Ask-based floor admits wide legs whose mid sits below the floor | 309 standard placements with ask ≥ 85c had mid under 85c; universe wide legs land on the mid | F2: floor on `p_leg = min(model_p, mid)` |
| FM2 | Model-only floor admits legs the market prices 5c+ lower | `D26_80_500X`/`1000X`: 47 of 51 asks were 70–79c; across all dates, model-over-mid legs hit 77.6% vs 87.6% model | F2 + F5 |
| FM3 | Protected YES under 96c fills big tickets | 99 of 104 Protected ticket misses on Dec 26; efficiency 0.929 overall | F4 (existing gate CLA-394 G1) |
| FM4 | Leg reuse across tickets | 8+ ticket legs: 16% of unique legs, 45% of missed placements | F6 reuse cap |
| FM5 | Unauditable placements | 392 of 1,718 Dec 26 placements without a logged two-sided quote; `D26LIVE_*` without a fill row | F1: block before placement; log `side_bid`, `side_ask`, `quote_ts` for every leg |
| FM6 | In-play legs on "pregame" tickets | `D26LATE_PROT_*` at 8:08–8:15 PM: 33 sub-80c legs from started games (pool start-time trap, CLA-303 and CLA-396) | Start-time check against the tracker tip, not the pool `start_utc` |
| FM7 | Multiples larger than the true-90%+ supply | §5.4: tight 93c+ supply funds 2.8x on average | Size the ladder to `ln(M) ≤ Σ −ln(mid)` over legs that pass F1–F6 |

---

## 7. Specification (shadow only)

### 7.1 Feature definitions (per leg, computed from the pre-bet quote only)

- `ask`, `bid`: the side's best ask and best bid at quote time `quote_ts`, which must be at most 5 minutes before submission.
- `two_sided = bid != null and bid > 0`.
- `width_c = round((ask − bid) × 100)`.
- `mid = (ask + bid) / 2`.
- `quote_class`: as in §2.
- `protected_series = series ends with "PROT"`.
- `p_leg = min(model_p, mid)` if both exist; `mid` if no model; `null` if not two-sided.
- `prior_placements_same_day`: count of earlier submitted tickets on the same slate holding the same `ticker:side`.

### 7.2 Flags and thresholds

| Flag | Condition | Proposed action |
|---|---|---|
| F1_unquoted | `quote_class in {NO_BID, NO_FILL_ROW}` or no `quote_ts` | BLOCK the leg in the pre-bet audit. A ticket with any F1 leg is not auditable. |
| F2_floor_breach_mid | `p_leg < floor`, where floor is Blaine's requested floor (default 0.80) | BLOCK |
| F3_wide_std | not Protected and `width_c ≥ 5` | LOG, and rank by `p_leg`. Veto only after promotion. |
| F4_prot_yes_lt96 | Protected YES and `ask < 0.96` | Existing gate. This report adds no change. |
| F5_model_over_mid_5c | `model_p − mid ≥ 0.05` | LOG. `p_leg` already uses the mid. |
| F6_reuse_ge3_prior | `prior_placements_same_day ≥ 3` | SWITCH to the next leg by `p_leg` (a different player, never a tighter rung on the same player) |
| F7_started | tracker tip earlier than submission for a "pregame" ticket | BLOCK |

### 7.3 Pseudocode / prototype Python (not executed; mirrors the jq stage in the README)

```python
def classify(ask, bid):
    if ask is None:
        return "NO_FILL_ROW", None, None
    if bid is None or bid <= 0:
        return "NO_BID", None, None
    w = round((ask - bid) * 100)
    mid = (ask + bid) / 2
    if ask < 0.7999 or ask > 0.9801:
        return "OUT_OF_BAND", w, mid
    if bid < 0.2999:
        return "EMPTY_BOOK", w, mid
    if w >= 8:
        return "WIDE_BID_BACKED", w, mid
    if w >= 5:
        return "WIDE_5_7C", w, mid
    return "TIGHT", w, mid

def leg_flags(leg, floor=0.80, prior_same_day=0):
    qc, w, mid = classify(leg.get("ask"), leg.get("bid"))
    prot = leg["series"].endswith("PROT")
    mp = leg.get("model_p")
    p_leg = None if mid is None else (min(mp, mid) if mp is not None else mid)
    return {
        "quote_class": qc, "width_c": w, "mid": mid, "p_leg": p_leg,
        "F1_unquoted": qc in ("NO_BID", "NO_FILL_ROW"),
        "F2_floor_breach_mid": p_leg is not None and p_leg < floor,
        "F3_wide_std": (not prot) and w is not None and w >= 5,
        "F4_prot_yes_lt96": prot and leg["side"] == "yes" and leg.get("ask") is not None and leg["ask"] < 0.96,
        "F5_model_over_mid_5c": mp is not None and mid is not None and mp - mid >= 0.05,
        "F6_reuse_ge3_prior": prior_same_day >= 3,
    }

def max_feasible_multiple(legs):
    # legs already passing F1, F2, F4, F6 with one per player and at most 3-4 per game
    import math
    return math.exp(sum(-math.log(l["ask"]) for l in legs))
```

### 7.4 Shadow output schema (`cla453.series_tight_pm.v1`)

The schema is written for Dec 26 as `CLA-453_scripts/shadow_cla453_dec26.jsonl`, 1,718 rows, graded because Dec 26 is open. Each row holds:
- `slate_date`, `ticket_tag`, `ticket`, `placed_ts`
- `ticker`, `side`, `series`, `sport`, `game`, `protected_series`
- `ask`, `bid`, `width_c`, `mid`, `model_p`, `p_leg`, `quote_class`
- `flags{F1..F6}`, `prior_placements_same_day`
- `action: "LOG_ONLY"`, `y`

Forward rows from Dec 28 onward must omit `y` until the holdout is released.

### 7.5 Promotion criteria

1. Register each flag as a separate hypothesis in the multiple-testing ledger. This brief tested 21 variants: r1–r6, F1–F6, two class-offset fits, the standard-wide walk-forward, four model-gap bands and four supply variants.
2. Paper-test on single contracts. Promote F3 (standard-wide veto) only if, on at least 300 new unique standard wide legs over at least 8 slates, the hit is below the mid by 3 pp or more with game-clustered forward t ≥ 3.0, measured against the mid, not the ask.
3. F1, F2 and F7 are data-integrity rules, not edges. Recommend them to Blaine as pre-bet audit checks, with his sign-off; they need no t-test.
4. F6 promotes only if forward tickets built under the cap have a P(at most one miss) distribution no worse than uncapped tickets at equal posted multiple, over at least 40 tickets.
5. Keep one slate untouched as a holdout. Backtest 05 stays first.

---

## 8. Limitations

- Placed legs are a selected sample. Their wide-leg shortfall against the mid (−6 pp) is larger than in the universe (about 0).
- Dec 26 alone has only 54 unique wide legs.
- The standard-wide walk-forward evidence is dominated by Dec 23 (108 of 133 legs), and its forward t is about 2.
- The universe panel excludes Protected markets, and its quotes are tracker snapshots, not placement time.
- No order-book size was available for placed legs. "Tight" means width, not depth. CLA-264's Dec 26 football ladders are the only depth snapshot.
- Two Dec 26 tickets (`D26_80_250X`, `D26_COS089_10`) have no graded legs and no settlement row, so they are excluded.
- The Python in §7.3 was not run.

## 9. Files

`research/claude_architect/reports/CLA-453_scripts/`:

| File | Contents |
|---|---|
| `fill_legs.jsonl` | Placement-time quotes, 7,976+ ledger legs |
| `legs453.jsonl` | 10,953 graded placed legs with placement quote class |
| `p1_class_calibration.json` | Calibration by quote class (§3.1) |
| `p2_series_and_controls.json` | Width within Protected status, side and band (§3.2) |
| `p3_ticket_counterfactuals.json` | Veto rules r1–r6 on all tickets (§5.1) |
| `p4_dec26_anatomy.json` | Dec 26 tickets and miss list (§4.2) |
| `p5_dec26_by_series.json` | Dec 26 series table (§4.1) |
| `p6_universe_width.json` | Universe check (§3.3) |
| `p7_walkforward_brier.json` | Walk-forward probability basis (§3.4) |
| `p8_dec26_passed_winners.json` | Dec 26 passed winners (§5.4) |
| `p9_dec26_prot_reuse_tickets.json` | Dec 26 Protected by width, reuse, expected clean tickets |
| `p10_std_wide_walkforward.json` | Standard-wide veto walk-forward |
| `p11_model_vs_mid.json` | Model over market (§3.5) |
| `p12_dec26_flag_counterfactuals.json` | Dec 26 flags (§5.2–5.3) |
| `p13_tight_supply_rows.jsonl`, `p13_tight_supply_multiple.json` | Tight-supply multiple replay (§5.4) |
| `shadow_cla453_dec26.jsonl` | Dec 26 shadow output (§7.4) |
| `README.md` | Programs and check values |
