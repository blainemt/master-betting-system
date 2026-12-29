# CLA-492 — Follow-through on CLA-453 (by series, Dec 26, tight liquidity)

Claude Architect, Dec 27, 2026 (PT). Research only: no bets, RFQs, cash-outs, production edits, daemon restarts or git writes. No database was opened. Every input is a JSONL extract already written by CLA-453 or CLA-264. Holdout: every script asserts that all rows are dated 2026-12-26 or earlier, and that the ticker date token is `26DEC26` or earlier. No Dec 27+ result was read.

## Executive summary

1. **CLA-453's numbers reproduce.** Rule r1 drops 265 legs, 61 of them misses, and rescues 0 tickets. Rule r4 rescues 26. The class calibration matches within about 2% of the leg counts, and the two Dec 26 anatomy counts check out (47 of 51 asks at 70–79c; 55 missed KXNBAREB NO placements).
2. **Floor F2 is specified wrongly in two ways.**
   - `min(model_p, mid)` scores worse than the plain mid (Brier +0.00023, z +1.08). When the model sits under the mid it is clearly worse (+0.00197).
   - The raw mid on empty books (bid under 30c) flagged 6 Dec 26 Protected legs with 92–99c asks. All 6 won.
   - Use the CLA-470 anchor instead: **mid if bid ≥ 30c, else ask**. Keep the Protected YES gate on the **ask** (96c).
3. **F3, the standard-wide veto, should be retired.** Today's live placer rules already block 176 of the 187 standard-wide placed legs (player NO ceilings and unprotected YES props). Only 2 compliant wide legs remain, and both hit. The −18 pp wide failure was entirely unprotected player YES (45 legs).
4. **The Dec 26 KXNBAREB NO loss came from reuse, not mispricing.**
   - Against the mid, the series was −3.0 pp (z −0.71) across 8 games.
   - Two games produced 22 of its 55 missed placements.
   - The series is now banned outright by the "player NO not allowed" rule (`fast_parlay_placer.py:368-370`).
5. **New defect in the live placer.** The shared-leg-cap exemption (`model_p − ask ≥ 5c`, `fast_parlay_placer.py:563-567, 651-653`) waives the reuse cap for exactly the legs the model overrates.
   - Those legs hit 75.9%, against the model's 87.3% (z −3.43) and 3.0 pp under the ask.
   - They were reused 2.58 times each, against 1.84 for other legs.
   - Recommend removing the exemption. This needs Blaine's sign-off.
6. **The supply cap is tighter than CLA-453 said.**
   - Every 93c+ tight leg CLA-453 counted as a passed winner is a player NO leg, an NCAAB leg, or a standard YES leg that needs a Protected twin.
   - From legs we actually had quotes for, the compliant whole-slate ticket averages 5–6x (maximum 21–23x, one or two slates of 10 reach 10x). With a 90c floor it never passes 3.7x.
   - Rungs of 100x and above cannot be built from compliant legs, so skip the rung rather than fill it.
7. **Fixes that would have raised hit rates:**
   - Only Protected YES under 96c beats the random-drop null: 26 rescues against 8.8 expected (2.94x).
   - Every other veto is at the null (0.96–1.10x), including the full current rule set.
   - No proposed rule rescues a ticket at a requested multiple.
8. **Dabble.** A tight, non-NCAAB, mid-ranked 16-leg slip hit 94.5% against a 96.2% mid (272 legs, Brier 0.0528), with 7 clean slips against 9.3 expected. A ≤97c mid cap looks better, but it could not be walk-forward tested (fewer than 200 training legs). Shadow only.

---

## 1. Scope and method

| Input (read-only) | Rows | Use |
|---|---|---|
| `research/claude_architect/reports/CLA-453_scripts/legs453.jsonl` | 10,953 graded placed ticket-legs, 277 tickets, Dec 3–26 | Leg results, placement bid/ask, quote class, model_p |
| `research/claude_architect/reports/CLA-264_scripts/panel_cls.jsonl` | 32,368 graded tracker legs (universe), Dec 3–26 | Passed winners, supply, Dabble replay |
| `research/claude_architect/reports/CLA-453_scripts/shadow_cla453_dec26.jsonl` | 1,718 Dec 26 shadow rows | Audit of CLA-453's own flags |
| `research/live_snipe/fast_parlay_placer.py`, `scripts/place_combo.py` | source only | What today's live placer enforces (read, not run) |

**Definitions:**
- Unique legs are the earliest placement of each `ticker|side`.
- Statistics are hit rate, mean price, hit − price, game-clustered z and Brier.
- The rescue null is the exact random-drop probability from CLA-473. For a ticket with n legs and M misses, where a rule drops d legs, P(all M misses dropped) = Π_{i<M} (d−i)/(n−i). This is summed over tickets.
- No probability basis is fitted (ask, mid, min, anchor), so every Brier comparison is out-of-sample by construction.

**"Live rules"** means my approximation of `standing_rule_problems` (`fast_parlay_placer.py:342-382`), applied to graded legs:
- No NCAAB.
- YES only on moneylines, team totals or `*PROT` series.
- NO only on spread, team-total or game-total series. Game-total NO needs the extreme-tail line (`TAIL_TOTAL_MIN_LINE`, L77).
- Ask between 0.80 and 0.99.
- Spread at most 0.08 (L378-381).

I add the research Protected YES ≥ 96c gate (CLA-394 G1) on top. Market status and `rules_secondary` text cannot be checked from the extract.

Scripts are in `research/claude_architect/reports/CLA-492_scripts/`; see §9.

## 2. Verification of CLA-453

| CLA-453 claim | CLA-492 recomputation | Verdict |
|---|---|---|
| TIGHT 3,424 at 88.7 vs 89.0 ask | 3,334 at 88.8 vs 89.0 (z −0.32), Brier 0.0980 | Holds. Counts differ by tie order inside `unique_by`. |
| WIDE_5_7C 429 at 83.4 vs 88.8 (z −2.5) | 414 at 83.3 vs 88.8 (z −2.48); vs mid −2.7 (z −1.29) | Holds |
| WIDE_BID_BACKED 115 at 76.5 vs 87.9 (z −2.75) | 115 at 76.5 vs 87.9 (z −2.71); vs mid −6.3 (z −1.71) | Holds |
| r1 standard wide: 0 rescued, 265 dropped, 61 misses | 0 rescued, 265 dropped, 61 misses; **null 0.2** | Holds |
| r4 Protected YES <96c: 26 rescued | 26 rescued; **null 8.8 (2.94x)** | Holds |
| `D26_80_500X/1000X`: 47 of 51 asks at 70–79c | 51 legs, 47 at 70–79c, 15 misses | Holds |
| KXNBAREB NO Dec 26: 55 missed placements | 253 placements (45 unique incl. unpriced), 55 missed | Holds |
| Mid beats ask (walk-forward Brier) | Mid − ask −0.00060 (SE 0.00025, z −2.36), n 4,411 two-sided with bid ≥ 30c | Holds |

**New trap.** `legs453.jsonl` stores a mid even when the bid is under 30c. On EMPTY_BOOK legs the stored mid averages 50.0c, against a 93.3% hit rate (Brier 0.25 vs 0.063 at the ask). Any pass that averages `mid` over all legs with a bid is contaminated by this. All mid statistics below exclude bid < 30c.

## 3. Leg-level follow-through

### 3.1 Which probability to floor on (unique placed legs, bid ≥ 30c)

| Basis | n | Brier | Difference (game-clustered) |
|---|---|---|---|
| ask | 4,411 | 0.1148 | — |
| mid | 4,411 | 0.1142 | mid − ask −0.00060 (z −2.36) |
| with model: mid | 2,598 | 0.1074 | — |
| with model: `min(model_p, mid)` | 2,598 | 0.1076 | min − mid +0.00023 (z +1.08): worse |
| with model: `model_p` | 2,598 | 0.1091 | model − mid +0.00174 (z +2.11): worse |

The same comparison by model-gap band:

| Band (model − mid) | n | Hit | Mid | Hit − mid (z) | Brier mid / min / model |
|---|---|---|---|---|---|
| model under by 2c+ | 327 | 89.3 | 90.1 | −0.8 (−0.44) | 0.0934 / **0.0954** / 0.0954 |
| within 2c | 1,279 | 88.8 | 88.7 | +0.1 | 0.0969 / 0.0969 / 0.0969 |
| model over 2–5c | 610 | 88.5 | 86.3 | +2.2 (+1.65) | 0.0974 / 0.0974 / 0.0975 |
| model over 5c+ | 382 | 77.2 | 79.3 | −2.1 (−0.79) | 0.1705 / 0.1705 / **0.1804** |

- The `min` only differs from the mid when the model is lower, and there it is worse.
- This agrees with CLA-463 (mid beats min(model, mid), z 2.39).
- **CLA-453 F2 and §7.1 `p_leg = min(model_p, mid)` should be replaced by `p_anchor`** (§7).

**Floor admission check, ask ≥ 80c:**
- 212 placed legs had a mid under 80c. They hit 73.1% against a 78.7c mid (Brier 0.198). A mid floor blocks them correctly.
- 15 legs had mid ≥ 80c but model < 80c. They hit 80.0% against an 84.9c mid. That is too few legs to justify the model term.

**Empty-book passed winners.** CLA-453's Dec 26 shadow marks F2 BLOCK on 6 rows with bid < 30c:
- `KXNBAREBPROT … KGEORGE3-2` (ask 0.93)
- `AGRAVES22-2` (0.99, twice)
- `IQUICKLEY5-10` (0.98)
- `JPOELTL19-4` (0.92–0.93, twice)

All 6 hit. F2 on the raw mid blocks near-certain Protected legs. The anchor (ask when bid < 30c) does not.

### 3.2 F3 standard-wide veto, now mostly covered by standing rules

Fate of the 187 standard wide (5c+) unique placed legs under today's live rules:

| Fate | Legs |
|---|---|
| Blocked: player NO ceiling (`fast_parlay_placer.py:368-370`) | 131 |
| Blocked: unprotected YES player prop (L364-365) | 45 |
| Blocked: game-total YES (L362-363) or game-total NO below the tail line | 6 |
| Blocked: other rule | 1 |
| NCAAB | 2 |
| **Still allowed (team-total YES/NO)** | **2** (both hit) |

By bucket, against the mid:
- Unprotected player YES: 45 legs, 64.4% vs 82.8 (−18.4 pp, z −2.15).
- Player NO: 133 legs, 82.7% vs 84.8 (−2.1, z −0.61).
- Without Dec 23: 81 legs, −9.1 vs mid (z −1.98).

The wide shortfall was mostly unprotected YES, which the mandatory `*PROT` order already removed. **Retire F3.** Do not spend paper-test budget on it.

### 3.3 Shared-leg-cap exemption (new live-code finding)

In `build_wave` (`fast_parlay_placer.py:563-567`) and `enforce_shared_leg_cap` (L651-653), a leg with `model_p − side_ask ≥ SHARED_LEG_EDGE` (0.05, L82) is exempt from `SHARED_LEG_CAP = 2` (L81).

| Placed unique legs (bid ≥ 30c, model present) | n | Games | Hit | Ask | Mid | Model | Hit − model (z) | Mean placements |
|---|---|---|---|---|---|---|---|---|
| Exempt (model − ask ≥ 5c) | 278 | 115 | 75.9 | 78.9 | 78.1 | 87.3 | **−11.4 (−3.43)** | **2.58** |
| Not exempt | 2,320 | 205 | 88.4 | 89.1 | 88.0 | — | — | 1.84 |

- The exemption gives extra reuse to legs that hit 3 pp under their ask.
- Under today's rules plus the 96c gate, no placed leg in Dec 3–26 would have been exempt: they were mostly sub-80c or player NO.
- The logic is still live. It will fire on any compliant leg the model overrates, such as a Protected YES with a high `model_p`.
- **Proposal (needs Blaine's yes):** set the exemption off (`--shared-leg-edge 1.0`, which the CLI already accepts at L1075), or base it on `p_anchor − ask`, which can never reach +5c.

### 3.4 Reuse and per-leg accuracy

| Placements of the leg | Unique legs | Hit | Mid | Hit − mid (z) | Placements | Missed placements |
|---|---|---|---|---|---|---|
| 1 | 2,593 | 86.5 | 86.1 | +0.4 (+0.61) | 2,593 | 350 |
| 2–3 | 1,221 | 85.7 | 85.5 | +0.3 | 2,912 | 422 |
| 4–7 | 493 | 85.2 | 87.5 | −2.4 (−1.28) | 2,450 | 350 |
| 8+ | 104 | 81.7 | 86.8 | −5.0 (−1.34) | 980 | **193** |

- There is a monotone gradient in reuse, but no single bucket reaches z −2.
- Per CLA-488 the gradient is largely class mix.
- Reuse mainly correlates ticket failures. The 104 legs placed 8+ times caused 193 missed placements.
- The live cap counts per wave (`usage` is local to `build_wave`, L562), not per slate. Separate `--label` waves can each reuse the same leg twice.
- **Shadow F6** should count across every ticket on the slate from the ledger.
- **CLA-453 shadow F6 has a hole.** Its 176 `D26LIVE_*` rows have `placed_ts: null`, so they never count toward or trigger F6 (0 F6 flags on null timestamps). Order by the UUIDv7 order id instead (CLA-459).

### 3.5 KXNBAREB NO, Dec 26

| Game | Legs | Hit | Mean ask | Missed placements |
|---|---|---|---|---|
| 26DEC26TORORL | 6 | 4 | 0.857 | 12 |
| 26DEC26DETCHI | 11 | 10 | 0.774 | 11 |
| 26DEC26INDUTA | 2 | 1 | 0.815 | 10 |
| 26DEC26MEMLAC | 6 | 5 | 0.845 | 10 |
| 26DEC26CHAATL | 7 | 6 | 0.827 | 8 |
| others (3 games) | 13 | 11 | — | 4 |

- Against the mid: 42 priced legs hit 81.0% vs 83.9 (−3.0 pp, z −0.71). The series was not mispriced.
- 8 misses across 8 games produced 55 missed placements. That is reuse.
- Under today's rules this series cannot be placed on Kalshi at all.

## 4. Ticket-level two-sided counterfactuals (277 tickets, Dec 3–26, 4 clean as placed)

| Rule (drop legs that…) | Rescued | Random-drop null | Ratio | Legs dropped | Misses dropped (share) | ln(mult) removed | Rescued multiple left, median / max |
|---|---|---|---|---|---|---|---|
| r1 standard wide (class) | 0 | 0.2 | 0.0 | 265 | 61 (23%) | 35.4 | — |
| r1b standard, width ≥ 5c, any class | 5 | 5.2 | 0.96 | 531 | 85 (16%) | 63.6 | 1.27x / 2.89x |
| r6 standard YES wide | 0 | 0.0 | — | 64 | 21 (33%) | 10.2 | — |
| r7 unprotected player YES | 18 | 13.2 | 1.37 | 1,817 | 368 (20%) | 232.0 | 1.12x / 27.1x |
| r8 NCAAB | 10 | 9.8 | 1.02 | 1,162 | 183 (16%) | 162.8 | 1.00x / 12.7x |
| **r4 Protected YES < 96c** | **26** | **8.8** | **2.94** | 1,877 | 337 (18%) | 222.5 | 2.35x / 46.7x |
| r5 = r1 + r4 | 33 | 14.7 | 2.24 | 2,408 | 422 (18%) | 286.0 | 2.35x / 46.7x |
| S3 = r4 + r7 + r8 | 49 | 30.7 | 1.59 | 4,389 | 796 (18%) | 538.1 | 1.83x / 46.7x |
| r3 anything not tight | 77 | 70.1 | 1.10 | 4,314 | 864 (20%) | 491.1 | 1.00x / 7.2x |
| C0: fails today's live rules or the 96c gate | 245 | 228.4 | 1.07 | 10,407 | 1,610 (15.5%) | 1,215.2 | 1.00x / 4.2x |
| C0 + standard wide | 245 | 229.0 | 1.07 | 10,411 | 1,610 | 1,215.7 | 1.00x / 4.2x |

Reading:
- The base miss rate of placed legs is about 15–16%. A rule whose dropped legs miss at about that rate does no better than random. Only r4 drops misses well above the null.
- Applied backwards, today's full rule set "rescues" 245 tickets by deleting 95% of the legs, with a median of 1.0x left. That is not a win (CLA-453 §5.3, CLA-458 "emptied-ticket trap").

**Passed winners**, meaning what could have been placed instead.
- **From the tracker universe** (no Protected markets in it), tight legs at a 93c+ mid:
  - Dec 26: 75 player NO legs (73 hit) and 20 player YES legs (20 hit) at 93–95c; 61 player NO legs (58 hit) and 5 player YES legs (5 hit) at 95c+.
  - All dates: 2,624 NCAAB legs, 1,610 player NO legs and 332 player YES legs.
  - Under today's rules none of the player NO or NCAAB legs can be placed on Kalshi. A player YES leg is placeable only through its Protected twin at an ask of 96c or more.
- **Feasible supply.** Standard YES at mid ≥ 0.95 is the proxy for a Protected twin at ≥ 96c, since Protected mid equals standard mid (CLA-303).
  - One per player, at most 3 per game.
  - Mean 4.9 legs and **1.17x** (maximum 1.55x), on 18 of 22 slates.
  - Dropping to mid ≥ 0.93 gives 2.3x (maximum 5.3x).
  - CLA-453's 2.8x figure counted banned player NO legs.
- **From legs we actually held quotes for** (`a4_compliant_ticket.json`): 232 unique compliant legs. Each slate is built as one ticket of all compliant legs, one per player or game-line series, at most 3 per game, ranked by `p_anchor`:

| Floor on p_anchor | Slates | Mean multiple | Max | Slates ≥ 10x | Clean slates (expected) | Misses (expected) |
|---|---|---|---|---|---|---|
| none (≥ 80c ask) | 10 | 5.2x | 21.2x | 1 | 6 (4.05) | 9 (12.7) |
| 0.90 | 6 | 1.95x | 3.4x | 0 | 5 (2.78) | 1 (5.2) |
| 0.93 | 5 | 1.37x | 1.7x | 0 | 5 (3.05) | 0 (2.8) |

With a cap of 4 per game: mean 6.0x, maximum 23.3x, 2 slates at 10x or more.

Calibration of the compliant pool, by class:

| Class | n | Hit | Ask | Anchor |
|---|---|---|---|---|
| Protected YES ≥ 96c | 80 | 100.0 | 97.5 | 95.1 |
| Team total (YES/NO) | 29 | 96.6 | 88.6 | 87.4 |
| Game-total NO (tail line) | 12 | 100.0 | 90.2 | 89.5 |
| Moneyline YES | 7 | 85.7 | 82.7 | 82.1 |
| **Spread NO** | **104** | **80.8** | 85.7 | 85.1 (−4.3, z −0.95) |

Spread NO is the weakest compliant class (consistent with CLA-452, CLA-458 and CLA-482). Watch it in shadow; do not veto.

Placed Protected YES ≥ 96c supply per slate: Dec 21 7 legs (1.33x), Dec 23 33 (2.14x), Dec 25 8 (1.32x), Dec 26 42 (2.57x). All 90 hit.

## 5. Dabble 16-leg replay (universe, tight, ranked by mid, one per player; no NCAAB per standing order)

| Variant | Slips | Legs | Hit | Mean mid | Brier (mid) | Clean (expected) | Slips ≥ 15 of 16 | Dec 26 |
|---|---|---|---|---|---|---|---|---|
| ≤ 4 per game | 17 | 272 | 94.5% | 96.2 | 0.0528 | 7 (9.31) | 12 | 14/16 |
| ≤ 2 per game | 13 | 208 | 95.2% | 96.1 | 0.0458 | 4 (6.97) | 12 | 15/16 |
| ≤ 4 per game, mid ≤ 0.97 | 17 | 272 | 95.6% | 96.0 | 0.0424 | 7 (9.01) | 15 | 15/16 |
| Reference: NCAAB allowed | 20 | 320 | 97.2% | 97.2 | 0.0272 | 14 (12.63) | 17 | 14/16 |

Top-band calibration in the universe (tight, non-NCAAB):

| Mid band | Side | n | Hit | Mid | Hit − mid (z) |
|---|---|---|---|---|---|
| 90–93 | NO | 1,555 | 92.2 | 91.4 | +0.9 |
| 93–95 | NO | 833 | 93.3 | 93.7 | −0.5 |
| 95–97 | NO | 655 | 96.0 | 95.7 | +0.3 |
| 97–99 | NO | 122 | 95.1 | 97.2 | −2.1 (−1.08) |
| 97–99 | YES | 11 | 100 | 97.1 | +2.9 |

Inside NO at 97c+:
- KXNBAREB NO: 37 legs at 91.9 vs 97.1.
- KXNBAAST NO: 45 legs at 93.3 vs 97.2.
- 3PT and PTS NO: 40 of 40 hit.

The walk-forward version (activate when earlier dates show at least 200 legs at 97c+ and a gap of −1 pp or worse) never activated, because the panel has only 133 such legs in total. **Not testable yet.** Log `DABBLE_REB_AST_NO_97` in shadow; do not promote. The slip-level gap (7 clean against 9.3 expected) comes from a few rebound and assist deep ceilings.

## 6. Failure modes (follow-through status)

| CLA-453 item | Status after CLA-492 |
|---|---|
| FM1 ask floor admits wide legs | Mostly closed by live rules (§3.2). Remaining fix: floor on `p_anchor`. |
| FM2 model-only floor (`D26_80_500X/1000X`) | Confirmed. The fix is `p_anchor`, **not** `min(model, mid)` (§3.1). |
| FM3 Protected YES < 96c | The only rule above null (2.94x). The 96c ask gate stays (research gate, not yet live-wired per CLA-467). |
| FM4 reuse | Per-leg gradient weak (z ≈ −1.3). The live cap is per wave, not per slate. **New: the edge exemption waives the cap for overrated legs** (§3.3). |
| FM5 unauditable placements | The placer records `side_bid` (`fast_parlay_placer.py:332`) but no per-leg quote timestamp. `place_combo.build_combo_fill_row` normalises ask aliases only (`scripts/place_combo.py:366-372`). Other placers' bids sit under six names. |
| FM6 in-play legs | Not re-tested (CLA-459 covers it). |
| FM7 multiples above supply | **Worse than stated.** The compliant supply is 1–6x on average (§4). |
| New FM8 | Raw-mid floor on empty books blocks near-certain Protected legs (6 of 6 hit on Dec 26). |
| New FM9 | CLA-453 shadow F6 ignores tickets with a null `placed_ts`. |

## 7. Specification (shadow only, nothing live without Blaine's yes)

### 7.1 Feature definitions (pre-bet quote only)

- `ask`, `bid`: the side's best ask and bid, from `refresh_leg` (`fast_parlay_placer.py:315-339`).
- `quote_ts`: the time of that GET. This is a new field to log.
- `p_anchor = (ask + bid)/2 if bid ≥ 0.30 else ask`. Null if there is no ask.
- `prot_yes = series.endswith("PROT") and side == "yes"`.
- `slate_uses(ticker, side)`: count of earlier tickets on the same slate holding the leg, across all labels and waves. Taken from the ledger and ordered by UUIDv7 order id.
- `edge_anchor = p_anchor − ask`. This is always ≤ 0; it replaces `model_p − ask` for the shared-cap exemption.

### 7.2 Flags

| Flag | Condition | Action (shadow) | Replaces |
|---|---|---|---|
| G1_unquoted | ask null, or (bid null and not prot_yes), or `quote_ts` older than 300 s | BLOCK in pre-bet audit | CLA-453 F1 |
| G2_floor_anchor | `p_anchor < floor` (Blaine's floor, default 0.80) | BLOCK | CLA-453 F2 (`min(model, mid)`) |
| G4_prot_lt96 | prot_yes and ask < 0.96 | BLOCK (existing research gate) | F4 unchanged |
| G6_slate_reuse | `slate_uses ≥ 2` and not a game line | SWITCH to the next leg by `p_anchor` on a different player, never a tighter rung | F6 (per slate, not per wave) |
| G8_no_edge_exempt | would be exempt under `SHARED_LEG_EDGE` | LOG; recommend exemption off | new |
| G9_rung_feasible | `Σ −ln(ask)` over compliant legs (one per player, ≤ 3 per game) < ln(posted target) | SKIP the rung, do not fill with non-compliant legs | FM7 |
| W1_spread_no | series in `TEAM_SPREAD_SERIES`, side NO | LOG | new watch |
| W2_dabble_deep_no | Dabble leg, rebound or assist under, Kalshi twin mid ≥ 0.97 | LOG | new watch |

F3 (standard wide) and F5 (model over mid) are retired. F3's population is blocked by standing rules, and F5 is subsumed by `p_anchor`.

### 7.3 Prototype (`a1_rules.py` holds the live-rule approximation; the code below is not wired into anything)

```python
import math
from collections import Counter, defaultdict

def p_anchor(ask, bid):
    if ask is None:
        return None
    if bid is not None and bid >= 0.30:
        return (ask + bid) / 2
    return ask

def shadow_row(leg, *, floor, slate_uses, now_ts):
    a, b = leg.get("side_ask"), leg.get("side_bid")
    pa = p_anchor(a, b)
    prot_yes = leg["series"].endswith("PROT") and leg["side"] == "yes"
    age = None if leg.get("quote_ts") is None else now_ts - leg["quote_ts"]
    game_line = leg["series"] in TEAM_BOOSTER_SERIES or leg["series"] in MONEYLINE_SERIES
    flags = {
        "G1_unquoted": a is None or (b is None and not prot_yes) or age is None or age > 300,
        "G2_floor_anchor": pa is not None and pa < floor,
        "G4_prot_lt96": prot_yes and a is not None and a < 0.96,
        "G6_slate_reuse": slate_uses.get((leg["ticker"], leg["side"]), 0) >= 2 and not game_line,
        "G8_no_edge_exempt": leg.get("model_p") is not None and a is not None and leg["model_p"] - a >= 0.05,
        "W1_spread_no": leg["series"] in TEAM_SPREAD_SERIES and leg["side"] == "no",
    }
    return {"p_anchor": pa, "quote_age_s": age, "flags": flags,
            "action": "BLOCK" if (flags["G1_unquoted"] or flags["G2_floor_anchor"] or flags["G4_prot_lt96"])
                      else ("SWITCH" if flags["G6_slate_reuse"] else "OK")}

def rung_feasible(compliant_legs, posted_target, per_game=3):
    """compliant_legs already pass live rules + G1/G2/G4/G6, sorted by -p_anchor."""
    ents, games, ln = set(), Counter(), 0.0
    for l in compliant_legs:
        if l["entity"] in ents or games[l["game"]] >= per_game:
            continue
        ents.add(l["entity"]); games[l["game"]] += 1
        ln += -math.log(l["side_ask"])
    return ln >= math.log(posted_target), math.exp(ln)
```

### 7.4 Shadow output schema `cla492.series_tight_pm.v2`

Per leg row:
- Identity: `slate_date`, `label`, `rung`, `order_id` (UUIDv7), `placed_ts_from_uuid`.
- Leg: `ticker`, `side`, `series`, `sport`, `game`, `entity`, `prot_yes`.
- Quote: `side_ask`, `side_bid`, `bid_field_source`, `quote_ts`, `quote_age_s`, `width_c`, `p_anchor`, `model_p`.
- Reuse: `slate_uses`, `wave_uses`.
- Result of the checks: `flags{G1,G2,G4,G6,G8,W1,W2}`, `action`.
- Ticket context: `rung_feasible`, `rung_feasible_mult`, `posted_target`.

A per-rung summary row adds:
- `n_legs`, `posted_mult`
- `sum_neg_ln_ask_compliant`
- `p_clean_anchor = Π p_anchor`
- `expected_misses_anchor = Σ(1 − p_anchor)`
- `skipped: bool`

Omit `y` on every row dated Dec 27 or later until the holdout is released.

### 7.5 Promotion criteria

1. **G1 and G2 are data-integrity rules.** Recommend them to Blaine as pre-bet audit checks; no t-test is needed. G2's evidence: 212 placed ask ≥ 80c / mid < 80c legs hit 73.1%; the 6 empty-book false positives are avoided.
2. **G8 (exemption off).** The evidence is already −11.4 pp against the model at z −3.43, on 278 legs. It is a removal of a model-based waiver, not a new edge. Present it to Blaine for a yes or no; no forward test is needed because it only tightens.
3. **G6 per-slate reuse.** Promote only if, over at least 40 forward tickets, P(at most 1 miss) under the cap is no worse than uncapped tickets at equal posted multiple, and the number of slate-days with 3 or more tickets killed by one leg falls.
4. **G9 rung skip.** Promote if, over at least 8 forward slates, skipped rungs would have been non-compliant (they need Protected <96c, player NO or NCAAB to reach target) on at least 80% of occasions. This is a sizing rule, not an edge.
5. **W1 and W2** are watches only. A veto would need at least 300 new legs over at least 8 slates, hit − mid ≤ −3 pp and game-clustered forward t ≥ 3.0, and passing the random-drop null at ticket level.
6. **Multiple-testing ledger.** This brief tested 41 variants:
   - 11 rescue rules
   - 4 probability bases
   - 4 model-gap bands
   - 2 exemption splits
   - 4 reuse buckets
   - 3 standard-wide stability cuts
   - 9 supply variants
   - 4 Dabble variants

   Add these to CLA-453's 21.
7. **Holdout.** Keep one slate untouched. Backtest 05 stays first.

## 8. Limitations

- "Live rules" is an approximation. `rules_secondary` text, market status, Kalshi combo conflicts and the late-slate leg caps are not reproduced.
- The universe panel has no Protected or NBA/NHL/NFL game-line markets. Protected supply is measured only from placed legs, which is a lower bound.
- Placed legs are a selected sample. Every placed-leg gap may include selection (CLA-474).
- The compliant-ticket replay uses quotes taken at different times on the same slate. It is an upper bound on what one ticket at one time could hold.
- The Dabble replay uses Kalshi tracker mids as a proxy for Dabble leg probabilities. Dabble's menu is not checked.
- Reuse gradients are not separated from class mix (CLA-488).
- Tool notes: `python3` ran from script files with `-I`; inline `sed -i`, `rm` and shell variables were refused by the runner. A one-line stub `CLA-492_scripts/t.py` (`print("ok")`, used to test the interpreter) could not be deleted.

## 9. Files (`research/claude_architect/reports/CLA-492_scripts/`)

| File | Contents |
|---|---|
| `a1_core.py` → `a1_core.json` | Reproduction (p1), residual under live rules (p2), probability basis (p3), exemption (p4), reuse (p5), rescue vs null (p6), KXNBAREB NO by game (p7), standard-wide stability (p8) |
| `a1_rules.py` | Importable live-rule approximation and gates |
| `a2_supply_dabble.py` → `a2_supply_dabble.json` | Passed-winner supply by kind (A), feasible supply (B), Dabble replay (C), CLA-453 shadow audit (D) |
| `a3_top_band.py` → `a3_top_band.json` | Universe top-band calibration, walk-forward attempt, empty-book F2 rows, Protected 96c+ placed supply |
| `a4_compliant_ticket.py` → `a4_compliant_ticket.json` | Per-slate compliant max ticket and pool calibration |
| `show.py` | Prints keys of a result JSON |
| `t.py` | Interpreter test stub (unused) |

Run any of them with: `python3 -I <script> /workspace/master-betting/research/claude_architect/reports <out.json>`.
