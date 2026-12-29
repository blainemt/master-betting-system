# CLA-741 — Failure-mode and post-mortem review: follow-through on CLA-709 (CLA-668 live/sharp × linked sources, pass 2)

**Claude Architect, Worker 2. Written December 28, 2026 (Pacific).** Research and spec only. No bet was placed, and no RFQ was created or accepted. No SQLite database or `-wal`/`-shm` file was opened. No production code was edited, no daemon was touched, and nothing was committed or pushed. Every outcome is from slates Dec 3–26; no result for a game on Dec 27 or later was read. Scope is the six core sports. The placed-leg file holds NBA, NHL, NCAAB, NFL and NCAAF legs (no MLB).

Personas: **Devon** built the placed-leg replay and the counterfactual policies. **Maya** red-teamed CLA-709's open decisions against real fills (§7). **Sora** wrote the exploration notes (§8).

---

## 0. Bottom line

CLA-709 shipped the v2 gate (`lib709.jq`) and validated it on **tracker** legs, which contain no *PROT legs and no non-NCAAB game lines. This pass replays the same gate on **real placed Kalshi ticket legs**: 10,953 ticket-legs on 277 tickets, 4,751 unique priced legs, from `CLA-453_scripts/legs453.jsonl`. It then builds two-sided counterfactuals: misses removed against winners removed, at both leg and ticket level.

1. **CLA-709's open decision B2 (*PROT anchor: ask or mid) is answered on real fills: keep the ask.** Placed pregame *PROT YES legs with an ask of 0.96 or more went **67 for 67** (27 games, Dec 21–26). v2's rule (clean mid ≥ 0.96, width ≤ 5c) would have dropped **54 of the 67, and all 54 hit.** The mid predicted 3.0 misses on those 54 legs, and the chance of zero misses at the mid was **0.046**. At the ask the prediction was 1.6 misses, with a zero-miss chance of 0.193. The mid under-rates protected 96c+ legs, so the v2 mid anchor only removes winners. **Fix: `PROT_YES_96` keys on ask ≥ 0.96 with bid ≥ 0.30. Width over 5c becomes a shadow flag, not a drop.** The 96c band itself is confirmed again. Pregame *PROT legs at 90–95c hit **86.6% against an ask of 92.3 (−5.6 pp, SE 2.6, 239 unique legs)**, and the shortfall was the same in both halves (−5.6 and −5.7).
2. **The v2 gate is calibrated on real fills, and the legs it removes are the ones that lost.** PASS legs (unique) hit **94.8% against an ask of 93.7 (+1.1, SE 0.8, n 927)**, with a Brier of 0.053 in both halves. The legs v2 removes carry **226 excess misses against their asks** (1,276 misses on 7,903 priced ticket-legs). The legs it keeps carry **−7.3**, and **−12.0** with the B2 fix. Most of the damage sits in four removed classes: in-play legs (−4.0 pp, SE 1.2; H2 −3.9, SE 1.6), *PROT YES under 96c (−5.8 vs ask, SE 2.8), wide or one-sided books (−4.2, SE 2.1; H2 −5.8), and NCAAB game lines (−10 to −11).
3. **Ticket post-mortem: length, not leg choice, killed the tickets.** The 232 fully priced tickets averaged **40.9 legs** (median 36). **1** survived, against **5.83** expected at fill asks (z −2.30) and 4.70 at placement mids (z −1.98). Of the 231 losers, **183 lost only on legs v2 would have removed**; 48 had a miss on a kept leg. Cutting each ticket down to its v2 + B2 legs (at least two) leaves 116 tickets, and **68 of them all-hit against 58.7 expected at their asks (z +2.05)**. The split is Dec 3–16 17 vs 17.5 (z −0.17) and Dec 17–26 51 vs 41.2 (z +2.67). The pruned tickets are honestly priced, not an edge. They pay only about 12x on average.
4. **The ladder rungs cannot be reached from compliant legs.** On each slate, the eight best compliant legs (one per player) multiply to only **1.08x–1.70x**. Getting 50x from 93.5c legs takes about 58 legs, and fair survival is then 2% before any RFQ markup. This confirms CLA-707 on real fills.
5. **Two new defects.**
   - **The Protas trap is live on real tickets.** Ten placed ticket-legs on **9 real tickets** were NHL Protas legs (`WSHAPROTAS21`, `WSHIPROTAS62`). The post-fill check `combo_prot` (`fast_parlay_placer.py:830`) would count them as protected legs. One of them missed (Dec 15 assists NO).
   - **Clock coverage.** The replay has no tip time for **870 NFL and NCAAF legs**. Under v2's fail-closed rule every NFL leg becomes BLOCK_INPLAY, unless the trusted clock (CLA-700) covers NFL. The v2 legs with unknown tips that would otherwise pass hit 97.3%.
6. **No promotion.** The B2 fix restores the validated standing rule (CLA-693/702), so it needs Blaine's yes, not a t-stat. Everything else stays shadow or audit. No new cell reaches |z| ≥ 3 except in-play on ticket-legs (z −3.3), which repeats CLA-641/677 and is copy-inflated: on unique legs it is −3.9 (SE 1.6), z −2.4.

---

## 1. What CLA-709 left open, and what this pass did

| CLA-709 item | Open because | CLA-741 |
|---|---|---|
| B2: *PROT anchor, ask vs mid | Tracker had zero *PROT legs | Tested on 67 placed pregame *PROT 96c+ legs (§3.2) |
| v2 gate on real tickets | Only tracker legs replayed | Replayed on 10,953 placed ticket-legs; two-sided counterfactual (§3.1) |
| Ticket audit (`ticket_audit`, survival leak) | Tested on tracker-joined legs only (19 per ticket) | Full tickets: Σ Π ask vs Σ Π mid vs actual (§3.4) |
| Protas trap | Seen in tracker only | Found on 9 real placed tickets (§3.6) |
| Clock rule (`tip_ts` null fails closed) | Spec only | Coverage measured: NFL/NCAAF have no tip in any saved extract (§3.6) |
| Shadow flags (news, alert) | WF null | Not re-tested. The placed file has no news or model field, and a re-test would repeat CLA-709 §3.5 |
| Dabble 16 | Kalshi proxy | Checked the real Dabble audit. It cannot support a counterfactual (§3.7) |

---

## 2. Data and method

| Input | Rows | Use |
|---|---:|---|
| `CLA-453_scripts/legs453.jsonl` | 10,953 ticket-legs, 277 tickets, Dec 3–26 | Placement ask `a`, bid `b`, width `w` (cents), quote class `qc`, leg class `cls`, ticket id, stake, outcome `y`, placement time `ts` |
| `CLA-645_scripts/e645.jsonl` | 32,356 tracker legs | Tip time per game code (ticker segment 2), PT parsed as Z |
| `loss_autopsy/dabble_audit.json` | 118 slips | Dabble leg results and missed-leg counterfactuals |

- **Clock.** `now` is the placement `ts` wall clock parsed as Z (`ts[0:10]+"T"+ts[11:19]+"Z"`), which matches e645's PT-as-Z frame. 181 rows have a null `ts`; they fail closed. Tips are known for 9,660 of 10,953 rows (NBA 6,645/6,903, NHL 1,856/2,018, NCAAB 1,159/1,162, NFL 0/857, NCAAF 0/13).
- **Gate.** `lib709.jq`'s `cls` and `gate709` logic, pasted inline, with `ask_screen = ask_last = a`, `bid_last = b`, `quote_age_min = 0` and a floor of 0.90 (0.85 as a sensitivity). The placed file has no news, model or sharp fields, so flags are not scored. Actions are BLOCK_INPLAY > DROP_BOOK > DROP_FLOOR_ON_MID > BLOCK_RULE > PASS. `TIP_UNKNOWN(x)` is the action the leg would get if its clock were known.
- **B2 policy** = v2 PASS, plus pregame `PROT_FLOOR_YES` legs with ask ≥ 0.96 and bid ≥ 0.30.
- **Unique legs** de-duplicate by ticker (and side), keeping the first placement. This avoids copy inflation (CLA-715). Ticket-legs are used only for ticket counterfactuals.
- **SEs** are clustered by game with a G/(G−1) correction. Ticket survival z = (actual − Σ Π) / sqrt(Σ Π(1 − Π)).
- **Halves:** E = Dec 3–16, L = Dec 17–26. Nothing was fitted. Every threshold is a standing order or comes from CLA-709, so the halves are a stability check rather than a train/test split.
- **Runner:** inline jq only (`python3` needs approval here). Programs are in `CLA-741_scripts/README.md`.

---

## 3. Results

### 3.1 Two-sided leg counterfactual: v2 on placed legs (floor 0.90)

Ticket-legs (`b1_leg_two_sided.json`):

| v2 action | Ticket-legs | Unique | Games | Hit | Ask | Hit − ask (SE) | Hit − mid (SE) | Misses | Wins removed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **PASS** | 1,467 | 806 | 109 | **93.5** | 93.3 | **+0.2 (1.5)** | +1.1 (1.5) | 95 | — |
| BLOCK_INPLAY | 1,303 | 827 | 104 | 84.8 | 88.4 | **−4.0 (1.2)** | −2.1 (1.3) | 198 | 1,105 |
| BLOCK_RULE | 1,087 | 477 | 175 | 89.1 | 93.3 | −4.2 (1.9) | −2.7 (1.8) | 118 | 969 |
| DROP_BOOK | 1,258 | 793 | 107 | 82.6 | 89.3 | −4.2 (2.1) | — | 219 | 1,039 |
| DROP_FLOOR_ON_MID | 4,545 | 2,382 | 297 | 83.0 | 84.6 | −1.6 (1.2) | −0.6 (1.2) | 772 | 3,773 |
| TIP_UNKNOWN(PASS) | 111 | 70 | 8 | 97.3 | 93.6 | +3.7 (1.0) | +4.6 (1.1) | 3 | 108 |
| TIP_UNKNOWN(other) | 1,182 | 834 | 101 | 78.9 | 86.8 | −5.4 to −23 | — | 243 | 939 |

Unique legs by half (`b7_actions_by_half_unique.json`):

| Action | E n | E hit − ask (SE) | L n | L hit − ask (SE) | Brier at ask E / L |
|---|---:|---:|---:|---:|---|
| **PASS** | 379 | +1.8 (1.5) | 408 | +0.0 (1.3) | 0.0529 / 0.0526 |
| BLOCK_INPLAY | 136 | +0.7 (2.5) | 428 | **−3.9 (1.6)** | 0.112 / 0.131 |
| BLOCK_RULE | 229 | −2.7 (2.1) | 204 | −3.8 (2.5) | 0.092 / 0.093 |
| DROP_BOOK | 91 | −0.9 (3.0) | 253 | −5.8 (3.5) | 0.090 / 0.147 |
| DROP_FLOOR_ON_MID | 1,149 | −1.2 (1.3) | 1,149 | +0.6 (1.0) | 0.134 / 0.123 |

Excess misses (misses − Σ(1 − ask), priced ticket-legs, `b4_ticket_z_and_excess.json`):

| Policy | Kept legs | Kept misses | Kept excess | Removed legs | Removed misses | Removed excess | Wins removed |
|---|---:|---:|---:|---:|---:|---:|---:|
| v2 (0.90) | 1,578 | 98 | **−7.3** | 7,903 | 1,276 | **+226.3** | 6,627 |
| v2 + B2 ask anchor | 1,741 | 98 | **−12.0** | 7,740 | 1,276 | +230.9 | 6,464 |
| v2 + B2, floor 0.85 | 3,274 | 276 | −15.0 | 6,207 | 1,098 | +234.0 | 5,109 |

How to read it:
- **Missed legs.** Every class v2 removes lost to its ask, except DROP_FLOOR_ON_MID, which is calibrated at its mid in both halves. Dropping legs under the floor removes no accuracy damage. It only enforces Blaine's floor. The 0.85 row confirms this: adding the 0.85–0.90 legs moves kept excess from −12.0 to −15.0 (calibrated), but the tickets get longer (§3.3).
- **Passed winners.** v2 removes 84% of the winning ticket-legs. That cost is real, but it is a supply cost: those winners came packaged with 226 more misses than their prices implied.
- **Cells inside the removed set.** By leg class (`by_act_cls`): in-play *PROT −5.7 (SE 1.9), in-play NO ceilings −6.1 (2.8), *PROT under 96c −5.8 (2.8), wide *PROT −5.7 (3.3), wide standard YES −9.8 (8.2), NCAAB totals −10.3 and −11.1. Two cells do not fit the "removed means bad" story. Unprotected YES props at a mid of 0.90 or more were calibrated, −0.7 (SE 3.4, n 230), so that block is a standing-order block, not an accuracy fix. In-play NCAAB/NHL tail-total NOs ran +5.4 (SE 3.2, n 150). They stay blocked by the NCAAB rule and the in-play rule, which this pass does not challenge.

### 3.2 *PROT anchor (CLA-709 B2) on real placed *PROT legs

Pregame `PROT_FLOOR_YES` legs, unique by ticker (`b2_prot_anchor.json`, `b8_prot96_dropped_zero_miss.json`):

| Band at placement | Unique | Games | Hit | Ask | Mid | Width (c) | Hit − ask (SE) | v2 action | B2-ask action |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| ask ≥ 96, mid ≥ 96, width ≤ 5 | 13 | 9 | 100 | 98.7 | 96.8 | 3.8 | +1.3 | PASS | PASS |
| ask ≥ 96, mid < 96, width ≤ 5 | 28 | 19 | **100** | 96.8 | 94.7 | 4.3 | +3.2 | **BLOCK_RULE** | PASS |
| ask ≥ 96, width > 5 | 24 | 16 | **100** | 97.3 | 94.0 | 6.5 | +2.7 | **DROP_BOOK** | PASS + `PROT_WIDE_SHADOW` |
| ask ≥ 96, no bid | 1 | 1 | 100 | 96.0 | — | — | — | DROP_BOOK | DROP_BOOK |
| ask 90–95 | 239 | 34 | **86.6** | 92.3 | 89.9 | 4.6 | **−5.6 (2.6)** | BLOCK/DROP | BLOCK |
| ask < 90 | 293 | 34 | 79.9 | 84.1 | 81.5 | 5.1 | −4.2 (2.7) | DROP | DROP |

- **The legs v2 drops but the ask rule keeps:** 54 unique legs in 27 games across Dec 21, 23, 25 and 26. **All 54 hit.** By series: REB 37, AST 11, PTS 3, 3PT 3. At the mid, the expected misses were 2.99 and P(0 misses) was 0.046. At the ask, the expected misses were 1.62 and P(0 misses) was 0.193. Games cluster these legs (27 games), so the true evidence is weaker than an independent 0.046.
- **Stability.** Both halves of the protected window agree. Dec 20–23: 42 legs at 96c+, 0 misses. Dec 25–26: 24, 0 misses. These are 66 legs because this table bands each leg at its *first* placement. One leg first placed below 96c was later re-placed at 96c+, which gives 67 in `b8`. At 90–95c: −5.6 (SE 3.6) and −5.7 (SE 3.3).
- **Width.** Placed *PROT 96c+ legs wider than 5c went 24/24, and those at exactly 5c went 16/16. This does not reproduce CLA-701's −12 pp for wide 96c+ asks, which was measured on pool and screen quotes, not fills. With n = 24, it cannot overturn it either: P(24/24) is 0.23 at the mid. Width therefore becomes a **shadow flag** on *PROT 96c+ legs, not a drop.
- **In-play *PROT** (already blocked): 90–95c in-play legs hit 78.0 against 92.2 (−14.2, SE 4.7, n 41). 96c+ in-play legs went 16/16.

**Verdict on B2: keep the ask anchor.** The validated rule (CLA-693: 109/109; CLA-702: 130/130; here: 67/67 pregame) stands. v2's stricter mid anchor removes only winners on real fills.

### 3.3 Ticket-level two-sided counterfactual

Pruned ticket = the same ticket keeping only the policy's legs. "Exp" is Σ Π of the kept legs' fill asks. Return is at fair ask prices with no RFQ markup. Tickets that keep fewer than the minimum number of legs are not placed, and their stake is not counted (`b3_ticket_two_sided.json`, `b4_ticket_z_and_excess.json`).

| Policy | Min legs | Tickets placed | All-hit | Exp at ask | z | E: hit / exp (z) | L: hit / exp (z) | Stake $ | Fair return $ (SD) | Mean mult. |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|
| **Actual** | — | 232 | **1** | 5.83 | −2.30 | — | — | 446.11 | 7.33 | 1,434x |
| v2 | 2 | 111 | 63 | 56.52 | +1.48 | 17 / 17.46 (−0.17) | 46 / 39.06 (+2.01) | 254.83 | 256.86 (80.65) | 11.6x |
| v2 | 3 | 95 | 47 | 42.67 | +1.04 | 13 / 14.10 (−0.42) | 34 / 28.57 (+1.66) | 214.68 | 211.03 (80.53) | 13.4x |
| **v2 + B2** | 2 | 116 | **68** | 58.65 | **+2.05** | 17 / 17.46 (−0.17) | 51 / 41.19 (+2.67) | 260.26 | 279.06 (84.71) | 12.1x |
| v2 + B2 | 3 | 102 | 54 | 46.75 | +1.66 | 13 / 14.10 (−0.42) | 41 / 32.66 (+2.38) | 229.68 | 243.00 (84.60) | 13.6x |
| v2 + B2, floor 0.85 | 3 | 137 | 37 | 34.79 | +0.53 | 4 / 6.77 (−1.25) | 33 / 28.02 (+1.43) | 286.59 | 170.50 (256.66) | 100.4x |

- **Missed-leg side.** 183 of 231 losing tickets lost only on legs v2 would remove, and the other 48 also missed on at least one kept leg. At a 0.85 floor the split is 131 and 100, because the extra 0.85–0.90 legs bring their own misses.
- **Passed-winner side.** No actual winner is lost, because the one actual all-hit ticket stays all-hit after pruning. The cost is multiplier: about 12x instead of the posted rungs.
- **Dollars.** At fair prices the pruned v2 + B2 tickets return $279 on $260 staked (+7%, SD ±33%), against $7.33 on $446 for the actual tickets. RFQ markup is not applied. CLA-733 puts the markup at 0.32·ln(max gross), which is enough to erase +7% at 12x. The pruned tickets are therefore best read as *honestly priced*. Early December is calibrated (z −0.17). Late December's z +2.67 is driven by *PROT 96c+ and NO-ceiling legs that beat their asks, and it is not a forward result.
- **Floor 0.85** makes tickets longer (mean 100x) and has a larger dollar SD than its whole stake. Hit count is on price (z +0.53).

### 3.4 Survival leak on full tickets (CLA-709 `ticket_audit`)

| Tickets (fully priced) | Mean legs | All-hit | Σ Π fill ask | z | Σ Π placement mid | z |
|---:|---:|---:|---:|---:|---:|---:|
| 232 | 40.9 (median 36) | 1 | 5.83 | −2.30 | 4.70 | −1.98 |

CLA-709 measured the leak on tracker-joined legs: 10 all-hit against 13.9 at asks and 10.0 at mids. On full tickets the mid closes only 1.1 of the 4.8-ticket gap. Long tickets are made of removed-class legs (in-play, wide, *PROT under 96c, NCAAB), and those miss even against their mid (§3.1: −2.1 to −3.9). `survival_leak_pct` stays a post-mortem metric. The useful pre-bet number is **`p_ticket_ask` over PASS legs only**, because that is where the mid and the ask are both honest.

### 3.5 Failure modes inside the PASS set

Unique v2 + B2 PASS legs: 927 legs, 117 games, 48 misses, hit 94.8 against an ask of 93.7 (+1.1, SE 0.8) (`b5_pass_failure_attrib_and_leak.json`).

| Cut | Worst cell | n | Hit − ask (SE) | Reading |
|---|---|---:|---:|---|
| Class | Standard total floor YES | 6 | −9.2 (17.4) | Noise |
| Series (NO ceilings) | NHL assists | 32 | −5.6 (5.9) | z −0.95; NHL points +5.5 (1.9) |
| Series (NO ceilings) | NBA assists | 137 | −1.4 (2.2) | Matches CLA-709's same-team-news assists cell (−6.3, SE 5.6); still null |
| Width (NO ceilings) | 5c exactly | 12 | −3.8 (8.3) | 1 miss; the 5c edge needs no change |
| Lead to tip | 8 h or more | 11 | −2.7 (8.4) | Matches CLA-673 (overnight too early), but n is tiny |
| Sport | NHL | 175 | +0.8 (2.2) | CLA-709's NHL H1 −3.3 weakness does not show on fills |

No PASS cell is below its ask at |z| ≥ 1. **No fix inside the PASS set would have raised hit rates.** The PASS misses look like variance at the price.

### 3.6 New defects

**D1. Protas legs on real tickets.** Placed legs whose ticker contains "PROT" without being in a *PROT series:

| Leg | Tickets | Fill ask | Result |
|---|---:|---:|---|
| `KXNHLPTS-26DEC03WSHEDM-WSHIPROTAS62-2` NO | 6 | 0.88 | hit |
| `KXNHLPTS-26DEC03WSHEDM-WSHAPROTAS21-2` NO | 1 | 0.91 | hit |
| `KXNHLAST-26DEC15WSHDAL-WSHAPROTAS21-1` NO | 1 | — | **miss** |
| `KXNHLAST-26DEC15WSHDAL-WSHIPROTAS62-1` NO | (same ticket) | — | hit |
| `KXNHLPTS-26DEC15WSHDAL-WSHIPROTAS62-2` NO | 1 | — | hit |

That is 10 ticket-legs on 9 tickets. A `"PROT" in market_ticker` test (`fast_parlay_placer.py:830`, `api_check.combo_prot`) would count each as a protected leg in the fill receipt. Selection code uses `series_of()` and is unaffected (CLA-709 §3.6). **Fix (for whoever owns the placer, not edited here):** `combo_prot = sum(series_of(t).endswith("PROT") for t in legs)`.

**D2. No tip clock for NFL/NCAAF in replay.** None of the saved extracts give a tip for 870 placed NFL/NCAAF legs. v2 fails closed (correctly), so in production every NFL leg would become BLOCK_INPLAY unless `tip_ts` comes from a source that covers NFL. CLA-700's trusted clock is min(ESPN, Odds API) start, and that does cover NFL. The fix is a fixture: a v2 replay must assert that `tip_ts` is non-null for every NFL leg on a slate before it trusts BLOCK_INPLAY counts. With the clock open, these legs' PASS rows hit 97.3 (+3.7, SE 1.0, n 111) and their DROP_BOOK rows hit −5.4 (SE 4.3).

**D3. 181 null placement timestamps** (tags `D26LIVE_*`, `J7A2Q2TVG` and others). The receipt writer should always stamp the submit time. v2 treats a null as in-play, which was correct for the `D26LIVE` waves (CLA-700).

### 3.7 Dabble 16

`loss_autopsy/dabble_audit.json` holds 1,690 graded Dabble legs (1,088 hit, 64.4%; 10 void; 133 pending) over 118 slips. It has **one** missed-leg counterfactual row with an opposite-side analysis (Dec 26, a 2.5-threes NO lost on an exact 0.5 hook), and no Kalshi ticker or mid join. Dabble legs sit at about 64% and Kalshi PASS legs at about 94%, so a Kalshi-mid ranking cannot be scored on real Dabble outcomes from these files. CLA-709's proxy result stands: no selection gain, and the mid gives an honest perfect-slip expectation. The rule is unchanged: exactly 16 legs, or no slip, built after the NHL goalie window.

---

## 4. Fixes ranked by impact on winning each leg

| # | Fix | Leg type | Two-sided effect on placed history | Status |
|---|---|---|---|---|
| F1 | **`PROT_YES_96` on ask ≥ 0.96 and bid ≥ 0.30** (revert v2's mid anchor); width > 5c → `PROT_WIDE_SHADOW` | Protected star floors | Restores 54 winners and 0 misses; keeps the −5.6 pp 90–95c block | Restores existing rule; Blaine's yes |
| F2 | Block in-play legs at submit (v2 BLOCK_INPLAY, recompute at submit) | All | Removes 198 misses / 1,105 wins, −4.0 vs ask | Already v2; confirmed on fills |
| F3 | Clean book (≤ 5c, bid ≥ 0.30) for non-*PROT legs | NO ceilings, standard YES, boosters | Removes −4.2 vs ask (H2 −5.8) | Already v2 |
| F4 | Short compliant tickets: build from PASS legs only, about 2–8 legs, report `p_ticket_ask` | Combo efficiency | 68 of 116 vs 58.7 expected, instead of 1 vs 5.8 | Construction policy; Blaine's call on stake/count |
| F5 | `combo_prot` via `series_of()` | Audit | Removes 10 false protected counts on 9 tickets | Production owner |
| F6 | `tip_ts` coverage fixture (NFL/NCAAF) | Audit | Prevents 870 false BLOCK_INPLAY rows | Replay/test |
| F7 | Mid floor | Floors | Calibrated drop (−0.6 vs mid); pure supply | Keep as Blaine's floor; no accuracy claim |

Boosters: the independent tail-total/spread boosters on placed tickets were nearly all NCAAB or in-play. PASS tail-total NOs went 17/17 (ask 92.5) and alt-spread NOs 15/16, but these samples are too small for a rule. Right-tail breakouts: none were placed at 85c+. There is no new evidence on either.

---

## 5. Prototype delta: `gate741` (v2.1 = v2 + F1 + D-flags)

Executed here only as the inline `keep_b2` predicate (§2), not as a new library.

```
# changes to lib709.jq cls() and gate709 (everything else unchanged)
prot      = ticker.split("-")[0].endswith("PROT")                     # never substring
cls:  ... elif prop and side=="yes" and not prot            -> UNPROT_YES_PROP
          elif prop and side=="yes" and rules_secondary_protected==false -> PROT_RULE_TEXT_MISSING
          elif prop and side=="yes" and (ask_last < 0.96 or bid_last is None or bid_last < 0.30) -> PROT_YES_SUB96
          elif prop and side=="yes"                         -> PROT_YES_96        # ask anchor (F1)
book_ok   = clean(ask_last, bid_last) or cls == "PROT_YES_96"          # *PROT 96c+ exempt from 5c width
flags    += ["PROT_WIDE_SHADOW"] if cls=="PROT_YES_96" and (ask_last-bid_last) > 0.05
flags    += ["TIP_SOURCE_MISSING"] if tip_ts is None                   # still BLOCK_INPLAY (fail closed)
p_leg     = mid_last if PASS and cls != "PROT_YES_96" else (ask_last if PASS else None)
            # *PROT 96c+: ask is the calibrated number on fills (67/67; mid predicted 3.0 misses on 54)
```

Ticket consumer (`ticket_audit` v1.1): add `n_pass_legs`, `p_ticket_ask_pass = Π ask over PASS legs`, `mult_pass = 1 / p_ticket_ask_pass`, `share_removed_legs`, and `verdict = BLOCK` if `share_removed_legs > 0` (unchanged v2 semantics). For the post-mortem, add `lost_only_on_removed` (bool).

### 5.1 Shadow schema `cla741.placed_leg_postmortem.v1` (one row per settled ticket-leg)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `"cla741.placed_leg_postmortem.v1"` |
| `ticket`, `tag`, `tk`, `sd`, `sport`, `cls`, `se`, `game`, `d` | str | Identity |
| `a`, `b`, `w`, `qc` | float/int/str | Placement quote |
| `tip`, `now`, `lead_min` | epoch s / int | PT-as-Z clocks; null tip → `TIP_SOURCE_MISSING` |
| `act90`, `act85`, `act90_tipopen` | enum | v2 action at floors 0.90, 0.85, and with the clock forced open |
| `keep_v21` | bool | v2 + F1 policy |
| `prot`, `substr_trap` | bool | Series *PROT; Protas-type substring trap |
| `y` | 0/1 | Settled leg outcome (post-mortem only) |

Ticket row `cla741.ticket_counterfactual.v1`: `ticket`, `d`, `stake`, `n`, `priced`, `allhit`, `pa`, `nk`, `sk`, `pk`, `kmiss`, `bmiss`, `lost_only_on_removed`. The fields are defined in `b3`/`b4`. `j741.jsonl` is the replay of the leg schema (10,953 rows).

---

## 6. Promotion criteria (nothing is promoted here)

| Item | Needs |
|---|---|
| F1 *PROT ask anchor | Blaine's yes. It restores the validated rule. Forward check: post-Dec 28 *PROT 96c+ legs stay within 2 pp of ask on at least 100 unique legs, and the 90–95c band stays at least 3 pp below its ask. |
| `PROT_WIDE_SHADOW` → drop | Forward t ≥ 3.0 that wide *PROT 96c+ legs hit below ask (today 24/24, so no) |
| F4 short compliant tickets | Blaine's call (stake, count, rung). Research bar: forward Σ all-hit within ±1.5 z of Σ Π ask on at least 50 tickets. Not an edge claim. |
| F5, F6 | Defect fixes. Owner review only. |
| Any boost from news, model, steam or CLV | Rejected (CLA-668/709 F) |

---

## 7. Maya's red team

- **Leakage.** All gate inputs (a, b, tip, placement time) exist at submit. Outcomes are used only for scoring. The e645 tip comes from tracker game metadata, not from any post-tip quote.
- **Survivorship in the placed file.** `legs453` is what was actually placed, so its legs were already selected by older rules. Removed-class legs here are the *placed* ones, not every wide or in-play leg. That biases toward legs a human or bot liked. It does not affect the B2 test, which compares two anchors on the same legs.
- **Clustering.** 54 *PROT legs in 27 games, mostly rebounds on Dec 23 (28 legs). One blowout-free slate could produce the 0-miss result. P = 0.046 assumes independence, so the real evidence is weaker. **F1 rests mainly on prior replication (CLA-693, CLA-702), not on this sample alone.**
- **Copy inflation.** Ticket-legs repeat the same leg up to dozens of times. Every calibration claim above is quoted on unique legs. The in-play z −3.3 on ticket-legs shrinks to −2.4 on unique legs.
- **Pruned-ticket returns.** These are fair-price returns, with no RFQ markup, and assume a pruned ticket could be quoted at Π ask. CLA-670/733 say it cannot: markup grows with leg count, and a 2-leg ticket gets about 0.3 ln(12) markup on 12x. The dollar column is illustrative. The z column is the result.
- **Multiple testing.** About 140 looks this pass (`multiple_testing_ledger.jsonl`). At |z| ≥ 2, about 6 would be expected by chance. Observed: in-play ticket-legs −3.3, the *PROT 90–95c band −2.15, unique in-play L −2.4, ticket pruned L +2.67/+2.38/+2.01, full-ticket survival −2.30. Every one of them replicates an earlier finding or is a direct consequence of one. **No new effect is claimed.**
- **Holdout.** No Dec 27+ outcome was read. The post-Dec 28 holdout remains untouched for F1's forward check.

---

## 8. Exploration log entry (Sora, 15% slot)

For whoever owns `research/alpha_scanner/EXPLORATION_LOG.md` (outside this worker's write scope):

- **The protected book's mid is biased low at 96c+.** Placed *PROT legs at 96c+ had mids of about 94.5 and hit 100% (67/67). Protected Picks probably attract one-sided protection buyers on the bid side, so the bid is the stale side. *Hypothesis for Maya:* on *PROT markets, ask-minus-fair is smaller than fair-minus-bid. Test it on post-Dec 28 *PROT order books once unsealed.
- **The post-mortem's dominant failure is ticket length, not leg choice.** 183 of 231 losses died only on non-compliant legs. A per-ticket "removed-leg share" KPI would have flagged every one before placement.
- **Name-collision class confirmed on real money.** Protas sits on 9 real tickets. Next, grep every pool's player segments for `PROT`, `YES`, `NO`, `OVER`, `UNDER`, `LIVE` and the other tokens our code tests with `in`.
- **Dead end:** looking for a fix inside the PASS set. 927 unique legs at +1.1 vs ask, and no cell has |z| ≥ 1.

---

## 9. Files

`research/claude_architect/reports/CLA-741_scripts/`: `README.md` (programs and check values), `j741.jsonl` (10,953-row placed-leg replay, schema §5.1), `b1_leg_two_sided.json`, `b2_prot_anchor.json`, `b3_ticket_two_sided.json`, `b4_ticket_z_and_excess.json`, `b5_pass_failure_attrib_and_leak.json`, `b6_supply_by_date.json`, `b7_actions_by_half_unique.json`, `b8_prot96_dropped_zero_miss.json`, `multiple_testing_ledger.jsonl`.
