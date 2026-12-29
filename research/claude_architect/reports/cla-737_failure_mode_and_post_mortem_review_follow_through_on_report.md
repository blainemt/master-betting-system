# CLA-737 — Failure-mode and post-mortem review: CLA-712 v2 live gate on the tickets we actually placed

Claude Architect, worker 4. December 28, 2026, 08:44–09:20 PT. Research, spec and prototype only.

**Safety record.** No SQLite database was opened. No order, RFQ or quote request was sent. No daemon was touched, and no production code was edited (two production lines were read with `grep`). No secret or environment variable was read. Every graded row is dated **Dec 3–26, 2026**, so the Dec 27+ holdout stays sealed. `python3` is refused in this runner, so **every number here comes from an inline jq program that was executed**. The programs are in `CLA-737_scripts/README.md`. The v2.1 gate (`CLA-737_scripts/stage_gate_v2_1.jq`) ran on 8 fixtures (all pass) and on the full placed-leg panel. No Python port was written for this pass. The CLA-712 Python port is still unexecuted.

---

## 0. Bottom line

CLA-712 validated its v2 gate on **tracker legs**, and its own census showed that 0% of those legs could go on a live Kalshi ticket. This pass runs the **exact CLA-712 v2 jq stage** on the **10,953 ticket-legs we actually placed** (277 tickets, Dec 3–26), using the bid and ask on each placement record. It then builds two-sided counterfactuals at leg level and ticket level.

1. **What actually happened.**
   - 232 tickets have every leg priced and graded. They averaged 40.9 legs, at a median fair multiplier of 228×.
   - Held to settlement, **1 won, against 5.83 expected at the asks** (actual/expected (A/E) 0.17; date-clustered z −2.42 over 15 dates).
   - Across 9,481 priced ticket-legs there were **219 more misses than the asks implied**.
2. **Where the excess misses came from.** Each excess miss is attributed to the first gate that fires, in CLA-712 order:

   | gate | share of excess misses |
   |---|---:|
   | G0 in-play or unverified start | 48% |
   | G3 *PROT YES under 96c | 31% |
   | G9 unprotected YES prop | 18% |
   | G8 NCAAB | 15% |
   | G2 wide book | 5% |
   | **G10 player NO ceiling** | **−14%** |
   | G1 no bid, G2 one-sided | −2% |
   | legs no gate touches | −2% |

   G10 removes legs that missed less often than their asks implied.
3. **Failure mode 1: G2_ONE_SIDED drops winners.**
   - On placed books, the 120 one-sided legs (bid 3–19c) hit **93.3% against a 91.1c ask (+2.2 pp, SE 2.6)**: 112 winners and 8 losers.
   - Tail-total NO legs in this group hit 97.7% against an 89.7c ask (+8.0, SE 2.5, 43 legs, 30 games).
   - CLA-712's tracker cell had the opposite sign (−43.9 vs the screen ask). That cell held legs that collapsed into a one-sided book before tip. A placement-time one-sided book is a thin book, and its ask is the information.
   - The v2 gate also takes G3 on the ~50c "mid" of such a book, so it drops the leg twice.
4. **Failure mode 2: G2_WIDE is right only for YES props.**
   - Wide YES props: **−6.5 pp vs ask (SE 2.3, 401 legs)**. Width 9–15c on *PROT YES is −21.1 (SE 9.1); on standard YES it is −25.5 (SE 8.2).
   - Wide NO ceilings are −2.8 (SE 5.3) vs the ask and +0.6 vs the mid.
   - So: drop wide YES props; price the other classes at the mid.
5. **Ticket counterfactuals.** Each variant removes the gated legs from the tickets that were placed. A/E above 1 means fewer misses than the asks implied.

   | variant | live tickets | mean legs | A/E | z (date-clustered) |
   |---|---:|---:|---:|---:|
   | actual | 232 | 40.9 | 0.17 | −2.42 |
   | hard rules only (G0, G8, *PROT under 96c) | 175 | 27.3 | 1.43 | +0.76 |
   | v2.1 compliance (hard rules + wide YES + G9 + G10) | 71 | 6.1 | 1.15 | +0.60 |
   | v2 as written | 21 | 4.2 | 1.25 | +1.01 |

   - **Every gated variant removes the excess.** None shows an edge over the asks: no z reaches 1.5, and tickets share legs.
   - At Kalshi scope the gate leaves tickets so short (median 1.3–2.2×) that most are not worth building.
   - **The gate prevents losses; it does not find winners.**
6. **Other checks.**
   - **`rq_priority` does not predict outcomes on placed legs.** Against the ask: rq 0 +1.2, rq 1 −0.9, rq 2 +0.5 (SE about 1.5). This confirms its role is scheduling only.
   - **G4 drift.** Legs whose mid fell 2c or more hit −2.2 vs the ask but +0.1 vs the current mid. Reprice them; do not block them.
   - **G0 changes sign between windows:** +3.2 before Dec 16, −3.4 after. The later window has 8× the legs, so keep the BLOCK.
7. **Protas mislabel (CLA-712 §6a): no outcome impact.** All 10 placed Protas ticket-legs were standard **NO ceilings** (Dec 3 and Dec 15): 9 won, 1 lost. No Protas YES leg was ever placed. G10 now blocks these legs regardless. The `leg_is_prot` series fix stays a hygiene item, not a hit-rate item.
8. **Dabble.** The v2 `dabble` product had nothing to act on in the 704 graded legs (Oct 21–Dec 11): they carry no Kalshi book, and none is NCAAB.
   - Its `dabble_16_ok` check **would have flagged 9 of 41 slips** (sizes 14, 15, 19 and 20).
   - None of the 41 slips hit all legs.
   - The biggest Dabble leak is NHL "less" legs: **−10.3 pp vs model p (SE 4.1, 221 legs)**. That is a pricing-engine issue, not a gate issue.
9. **Prototype v2.1** (`cla737.thread_live_gate.v2_1`, executed jq). It changes G2/G3 and nothing else:
   - **ASK_ONLY.** When bid < 30c on a non-YES-prop leg, `p_leg = ask` and the leg is FLAGged for re-quote. It is not dropped.
   - **Wide books.** DROP only for YES props; other classes are priced at the mid.
   - **G3** compares the floor with `p_leg`, not with a meaningless mid.
   - **One-sided YES props still DROP**, because *PROT needs 96c and a tight book.
   - Replay in research mode at a 0.90 floor: legs that pass hit +0.1/−0.3 vs the ask (KEEP/FLAG), and Brier(p_leg) equals Brier(ask). The 50 legs v2 dropped and v2.1 restores hit 93.2% and 100%.
   - Shadow only, until Blaine signs off.

---

## 1. Scope, data and definitions

**What CLA-712 left open** (its §11 red team):
- every number was on tracker legs that the standing orders would block;
- *PROT staleness was untested;
- the live impact of the Protas mislabel was unknown.

This pass closes all three with the placed-ticket record, which is the one dataset that holds Kalshi-eligible legs (*PROT YES floors, game lines, tail totals) together with an at-placement book.

| input (read-only) | rows | use |
|---|---:|---|
| `reports/CLA-711_scripts/pl711.jsonl` | 10,953 | placed ticket-legs Dec 3–26: ticket, leg class, ask `a` and bid `b` at placement (CLA-465 placement snapshot via CLA-557/650), lead to tip in minutes, outcome `y`; placement time `tp` on the e645 PT-as-Z clock (CLA-711) |
| `reports/CLA-645_scripts/e645.jsonl` | 32,356 | first tracker quote per leg (screen) for WIDE_SCREEN, EARLY_SCREEN and G4 drift; used only if `t0 ≤ tp` (as-of) |
| `reports/CLA-712_scripts/programs/stage_gate_v2b.jq` | — | the gate definitions, pasted verbatim |
| `reports/CLA-055_scripts/legs_graded.jsonl` | 704 | graded Dabble legs (Oct 21–Dec 11) |
| `research/live_snipe/preplacement_gate.py:943`, `fast_parlay_placer.py:830` | — | `grep` only, to confirm the CLA-712 *PROT substring lines are unchanged |

**Mapping placed legs to gate input** (`in737.jsonl`):
- `ticker, side` from the leg.
- `mk`:
  - `player_*` for PROT_FLOOR_YES, STD_PROP_YES and PROP_CEILING_NO;
  - `total` for TAIL_TOTAL_NO and TOTAL_FLOOR_YES;
  - otherwise the e645 market, else `game`.
- `tip = tp + 60·lead`, and `start_verified = (lead != null)`.
- `t_quote = now = tp` when both bid and ask are on the record. The book is the placement snapshot, so quote age is 0; when it is missing, G1 REQUOTE.
- The screen is the e645 first quote at or before placement.
- `news` and `book` are null, so G5 and G6 are NOT_EVALUATED on every leg (CLA-711: placed legs carry no news or book stamps).

**Product and floor.** The `kalshi` product applies G8–G10. The `research` product logs G8 and does not apply G9/G10. The floor is 0.90 (CLA-712's replay value). A 0.85 floor is shown as a sensitivity because the research priority is 85%+ and 90%+ legs.

**Units and statistics.**
- Leg tests run on **unique legs** (`unique_by(ticker:side)` after `sort_by(tp)`) to avoid the copy-inflation trap (CLA-715): a leg can sit on up to 13 tickets.
- Ticket tests run on ticket-legs.
- SE is game-clustered unless marked.
- "tr" = Dec 3–15 and "te" = Dec 16–26. The rules have **fixed thresholds** (nothing is fitted), so tr/te is a stability check, not a fit/test split.
- Ticket A/E = observed all-hit tickets ÷ Σ Π ask over the legs kept. Its z is (Σ_d (O_d − E_d)) / √(Σ_d (O_d − E_d)²) over dates.

**Ticket-level caveats.**
- Tickets **share legs**, so ticket counts are not independent. That is why z is clustered by date.
- Π ask is a proxy for the RFQ price. Real combo prices carry a haircut (CLA-290/311).
- `ticket_won` in `legs_all.jsonl` counts cash-outs as wins, so every ticket result here is **held to settlement**, from leg `y`.

---

## 2. Leg level: what each CLA-712 v2 gate removed (kalshi, floor 0.90)

**Universe:** 4,751 unique priced and graded legs over 336 games. They hit 86.1% against a mean ask of 87.4 (−1.3 pp, SE 0.6) and against the mid +1.1 (SE 0.7).

**v2 as written, by action:**

| action | unique legs | games | hit | ask | y − ask (SE) | y − mid (SE) | winners cut | losers cut |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| KEEP | 36 | 20 | 94.4 | 93.0 | +1.4 (3.9) | +2.3 (4.0) | — | — |
| REQUOTE (no bid on record) | 8 | 3 | 100 | 91.1 | +8.9 (1.1) | — | 8 | 0 |
| DROP | 693 | 64 | 83.0 | 86.4 | −3.4 (2.2) | −1.1 (2.2) | 575 | 118 |
| BLOCK | 4,014 | 331 | 86.5 | 87.5 | −0.9 (0.6) | +1.4 (0.7) | 3,474 | 540 |

**By reason.** A leg can carry several reasons, so these cells overlap.

| reason | legs | hit | y − ask (SE) | y − mid (SE) | W / L cut | read |
|---|---:|---:|---:|---:|---:|---|
| G0 in-play / too late | 1,028 | 84.5 | **−2.7 (1.2)** | +1.3 (1.4) | 869 / 159 | real; window flip (§2a) |
| G0 start unverified (lead unknown) | 489 | 84.3 | −2.7 (1.6) | −0.2 (1.8) | 412 / 77 | real |
| G1 no bid on record | 125 | 83.2 | −4.6 (3.2) | — | 104 / 21 | noisy |
| **G2 one-sided (bid < 30c)** | 120 | **93.3** | **+2.2 (2.6)** | +43.3 | **112 / 8** | **cuts winners** (§3) |
| G2 wide (> 5c; > 4c *PROT YES) | 503 | 82.1 | **−6.2 (1.9)** | −2.7 (1.9) | 413 / 90 | real, YES props only (§4) |
| G3 floor 0.90 on mid | 3,142 | 83.0 | −1.5 (0.8) | +1.3 (0.9) | 2,607 / 535 | price choice, calibrated |
| G3 *PROT YES under 96c | 664 | 82.7 | **−5.7 (2.0)** | −3.3 (2.0) | 549 / 115 | real (CLA-715 −5.0) |
| G4 drift ≥ 2c against (log) | 396 | 82.6 | −2.6 (2.1) | +1.8 (2.7) | — | reprice |
| G8 NCAAB | 550 | 82.7 | −2.6 (1.9) | +1.7 (2.2) | 455 / 95 | real vs ask |
| G9 YES prop not *PROT | 647 | 84.4 | −2.4 (1.6) | −1.4 (1.6) | 546 / 101 | real vs ask |
| **G10 player NO ceiling** | 2,360 | 88.5 | **+0.5 (0.8)** | +2.4 (0.9) | 2,089 / 271 | **cuts calibrated legs** |

**Legs where exactly one gate fires** (G4, G5 and G6 log entries ignored). These isolate each rule:

| sole reason | legs | hit | y − ask (SE) |
|---|---:|---:|---:|
| G10 NO ceiling | 746 | 94.2 | +0.8 (1.0) |
| G3 floor on mid | 204 | 84.3 | +1.8 (2.9) |
| G9 not *PROT | 153 | 92.8 | +0.4 (2.3) |
| G8 NCAAB | 138 | 87.7 | −5.2 (2.9) |
| G3 *PROT under 96c | 53 | 77.4 | **−16.2 (7.0)** |
| G0 in-play | 15 | 93.3 | +0.9 (5.6) |
| G1 no bid | 8 | 100 | +8.9 (1.1) |
| G2 wide | 4 | 100 | +1.0 (0.0) |
| none (KEEP) | 36 | 94.4 | +1.4 (3.9) |

**Reading.**
- Where a gate fires alone, only *PROT under 96c and NCAAB are clearly negative.
- G9 is negative vs the ask in the marginal table (−2.4) but flat alone (+0.4). Its marginal loss comes from overlap with wide books and the 96c rule.

### 2a. Stability by window (fixed thresholds)

| reason | tr legs, y − ask (SE) | te legs, y − ask (SE) |
|---|---|---|
| G0 in-play | 111, **+3.2 (1.8)** | 917, **−3.4 (1.3)** |
| G2 one-sided | 120, +2.2 (2.6) | 0 |
| G2 wide | 0 | 503, −6.2 (1.9) |
| G3 *PROT under 96c | 0 | 664, −5.7 (2.0) |
| G3 floor 0.90 | 1,094, −1.3 (1.3) | 2,048, −1.5 (1.1) |
| G8 NCAAB | 411, −2.2 (2.3) | 139, −3.9 (3.5) |
| G9 not *PROT | 230, −2.1 (1.8) | 417, −2.5 (2.3) |
| G10 NO ceiling | 835, −0.8 (1.6) | 1,525, +1.2 (0.9) |

- *PROT YES and wide-book placements exist only in te: the first placed *PROT YES leg is dated Dec 20 (2,626 ticket-legs, 2,040 with a bid on the record).
- One-sided placements exist only in tr. So the two G2 findings each rest on **one window**. Neither can be promoted on this evidence alone (§9).

---

## 3. Failure mode 1: G2_ONE_SIDED on placement books

| one-sided cell (bid 3–19c) | legs | games | hit | ask | y − ask (SE) |
|---|---:|---:|---:|---:|---:|
| ALT_SPREAD_NO | 20 | 16 | 90.0 | 91.5 | −1.4 (6.3) |
| MONEYLINE_NO | 8 | 8 | 100 | 93.4 | +6.6 (1.3) |
| PROP_CEILING_NO | 49 | 2 | 89.8 | 91.9 | −2.1 (3.7) |
| TAIL_TOTAL_NO | 43 | 30 | **97.7** | 89.7 | **+8.0 (2.5)** |
| all | 120 | 32 | 93.3 | 91.1 | +2.2 (2.6) |

**Why the sign is the opposite of the tracker result.**
- CLA-712 measured one-sided books at the **last pre-tip tracker quote**. Those were legs that collapsed between screen and tip (hit 53%).
- On a placement record, the book is one-sided at the moment we bought. Makers were showing only the ask on the side we took, mostly on NO tails and NO game lines with deep favourites.
- That ask carried the information: the legs hit at or above it.
- The v2 mid ((ask + bid)/2 ≈ 50c) is meaningless here, so G3 fires as well and the leg is dropped twice.

**Counterfactual.** Under v2, these 120 legs leave 58 tickets' worth of placements. In the ticket-leg waterfall (§5) they carry **−2.3 excess misses** (8 misses where the asks implied 10.3). Dropping them removes only winners and multiplier.

**Fix (v2.1).** Non-YES-prop leg with `bid_c < 30`:
- reason `G2_ASK_ONLY_PRICED_AT_ASK`, flag `ASK_ONLY`;
- `p_leg = ask`;
- G3 compares the floor with the ask;
- drift is not computed;
- action FLAG, which puts the leg first in the re-quote queue.

YES props with a one-sided book still **DROP** (`G2_ONE_SIDED_YES_PROP`). The *PROT YES rule needs 96c and a tight book (CLA-652/696/702), and no one-sided YES placement exists to test against.

---

## 4. Failure mode 2: G2_WIDE works only for YES props

| class × placement width | legs | hit | ask | y − ask (SE) | y − mid (SE) |
|---|---:|---:|---:|---:|---:|
| PROT_FLOOR_YES 6–8c | 329 | 85.1 | 88.9 | −3.8 (2.2) | −1.0 (2.2) |
| PROT_FLOOR_YES 9–15c | 39 | 66.7 | 87.8 | **−21.1 (9.1)** | −16.1 (9.1) |
| STD_PROP_YES 6–8c | 22 | 72.7 | 85.0 | −12.3 (7.7) | −8.9 (7.7) |
| STD_PROP_YES 9–15c | 10 | 60.0 | 85.5 | −25.5 (8.2) | −20.8 (8.1) |
| PROP_CEILING_NO 6–8c | 65 | 84.6 | 87.4 | −2.8 (5.3) | +0.6 (5.3) |
| PROP_CEILING_NO 9–15c | 21 | 85.7 | 88.9 | −3.1 (7.9) | +2.1 (7.9) |
| game / total, all widths | 9 | — | — | n too small | — |
| *PROT YES at exactly 5c (v2 cuts at > 4c) | 177 | 88.1 | 89.3 | −1.1 (2.1) | +1.4 (2.1) |

- In v2.1 the YES-prop wide cell (`G2_WIDE_YES_PROP`) is **401 legs, −6.5 pp vs ask (SE 2.3)**, so it stays a DROP.
- For YES props, the wide-book loss is larger than the half-spread: the leg underperforms the mid as well (9–15c: −16 to −21).
- NO ceilings lose against the ask but hold at the mid, which is plain half-spread. So for non-YES legs, v2.1 prices at the mid (`G2_WIDE_PRICED_AT_MID`) instead of dropping. This matters only for game lines and totals, because NO ceilings are blocked on Kalshi anyway.
- The 4c *PROT width cut cannot be judged from the 5c cell (−1.1, SE 2.1). Keep 4c.

---

## 5. Post-mortem waterfall: where the excess misses on placed tickets came from

All 9,481 priced and graded ticket-legs (money-weighted by ticket copies). Each excess miss is attributed to the first gate that fires, in CLA-712 order.

| first gate | ticket-legs | unique legs | tickets | misses | expected (Σ 1 − ask) | excess | share | winners cut |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| G0 phase (in-play or unverified) | 2,622 | 1,148 | 93 | 399 | 294.0 | **+105.0** | **48.0%** | 2,223 |
| G8 NCAAB | 997 | 492 | 86 | 170 | 137.9 | +32.1 | 14.7% | 827 |
| G3 *PROT YES under 96c | 1,089 | 475 | 60 | 183 | 116.1 | **+66.9** | **30.6%** | 906 |
| G2 wide | 117 | 95 | 29 | 27 | 15.5 | +11.5 | 5.3% | 90 |
| G9 YES prop not *PROT | 673 | 470 | 79 | 136 | 95.7 | +40.3 | 18.4% | 537 |
| G1 no bid | 84 | 77 | 2 | 6 | 8.9 | −2.9 | −1.3% | 78 |
| G2 one-sided | 111 | 58 | 4 | 8 | 10.3 | −2.3 | −1.0% | 103 |
| G10 player NO ceiling | 3,404 | 1,903 | 161 | 390 | 420.2 | **−30.2** | **−13.8%** | 3,014 |
| G3 floor 0.90 on mid | 290 | 205 | 54 | 53 | 50.1 | +2.9 | 1.3% | 237 |
| none (KEEP/FLAG) | 94 | 36 | 27 | 2 | 6.4 | −4.4 | −2.0% | 92 |
| **total** | **9,481** | | | | | **+219.0** | 100% | |

**Efficiency: excess misses removed per 100 winning ticket-legs cut.**

| gate | per 100 winners cut |
|---|---:|
| G2 wide | 12.8 |
| G3 *PROT under 96c | 7.4 |
| G9 | 7.5 |
| G0 | 4.7 |
| G8 | 3.9 |
| G3 floor 0.90 | 1.2 |
| G1 | negative |
| G2 one-sided | negative |
| G10 | negative |

**Reading for Blaine.**
- **Pregame only, *PROT YES at 96c+, and *PROT on every YES prop** account for 97% of the excess misses (48 + 31 + 18). NCAAB adds 15%. The shares sum above 100% because G10, G1 and the one-sided legs are net negative.
- The NO-ceiling ban is a standing order and it stays. On this record it **cost** hit-rate-neutral legs: 390 misses where the asks implied 420.
- No change is proposed. This is the price of the order, recorded for the next standing-order review.

---

## 6. Ticket-level two-sided counterfactuals

Each variant removes the gated legs from the tickets as placed and keeps tickets with at least 2 legs left. **Obs** = all-hit tickets. **Exp** = Σ Π ask of the legs kept. **$** = settlement P&L at a uniform $5 per ticket and a fair Π-ask payout. This is an illustration only: real stakes varied and real combo prices carry an RFQ haircut.

| variant | live tickets | mean legs | median fair × | obs | exp | A/E | z (dates) | $ at $5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| V0 actual | 232 | 40.9 | 227.7 | 1 | 5.83 | **0.17** | **−2.42** (15) | −$1,145 |
| D hard rules only (G0, G8, *PROT under 96c) | 175 | 27.3 | 36.9 | 21 | 14.70 | 1.43 | +0.76 (12) | −$114 |
| C v2.1 minus G10 (+ wide YES, G9) | 175 | 23.2 | 18.5 | 24 | 18.44 | 1.30 | +0.58 (12) | −$38 |
| E NO-ceiling ban only | 220 | 22.5 | 13.4 | 33 | 31.99 | 1.03 | +0.27 (15) | −$363 |
| B v2.1 compliance (C + G10) | 71 | 6.1 | 2.2 | 38 | 32.97 | 1.15 | +0.60 (7) | +$38 |
| A v2 as written | 21 | 4.2 | 1.3 | 20 | 15.99 | 1.25 | +1.01 (3) | +$34 |
| F v2.1 compliance + floor 0.90 on mid | 23 | 5.3 | 1.3 | 22 | 16.31 | 1.35 | +1.32 (4) | +$88 |

**Ticket rescue counts.** Losing tickets whose every miss is removed while at least 2 legs remain:

| run | losing tickets | rescued | emptied (< 2 legs) | still losing |
|---|---:|---:|---:|---:|
| v2.1 research, 0.90 | 231 | 40 | 128 | 64 |
| v2.1 kalshi, 0.90 | 231 | 20 | 211 | 1 |
| v2.1 kalshi, 0.85 | 231 | 31 | 189 | 12 |

**Reading.**
1. **The gate removes the actual tickets' excess misses.** Every variant moves A/E from 0.17 to about 1.0–1.4.
   - No variant beats the asks significantly. The best date-clustered z is 1.3, on 4 dates.
   - The positive dollar figures in rows A, B and F come from 20–38 short tickets at about 1.3–2.2×. That is noise around zero, not an edge.
2. **The hit rate rises mainly because tickets get shorter.** At Kalshi scope, 211 of 231 losing tickets have fewer than 2 eligible legs left.
   - The binding constraint on live tickets is **supply of eligible legs** (*PROT YES at 96c+, pregame, not NCAAB). The gate thresholds are not what binds.
   - This repeats CLA-712's census, now on the tickets actually placed.
3. **The hard rules alone remove most of the damage** while keeping 175 tickets of 27 legs (A/E 1.43). For tickets already in flight, this is the order to enforce first:

   | rank | rule | share of excess misses |
   |---:|---|---:|
   | 1 | G0 pregame | 48% |
   | 2 | *PROT 96c | 31% |
   | 3 | *PROT on every YES prop (G9) | 18% |
   | 4 | NCAAB off (G8) | 15% |
   | 5 | wide YES props | 5% |
4. **Same-player tighter-rung check: no history to test.** No placed ticket carried two rungs of the same player and market, so the v2 ticket-row check `same_player_rungs` had nothing to catch. It stays as a guard.

---

## 7. Other CLA-712 claims, re-tested on placed legs

**`rq_priority` and the screen flags.** Unique legs that pass the hard rules, with an as-of screen (1,747):

| cell | legs | hit | y − ask (SE) | y − mid (SE) |
|---|---:|---:|---:|---:|
| rq 0 | 802 | 89.4 | +1.2 (1.4) | +2.0 (1.4) |
| rq 1 | 550 | 84.7 | −0.9 (1.6) | −0.1 (1.6) |
|   EARLY_SCREEN only | 178 | 85.4 | −2.4 (1.8) | −1.7 (1.8) |
|   WIDE_SCREEN only | 372 | 84.4 | −0.2 (2.2) | +0.7 (2.2) |
| rq 2 | 395 | 88.4 | +0.5 (1.6) | +2.4 (1.9) |
| placed ≥ 12 h before tip | 51 | 78.4 | −3.5 (5.1) | −2.1 (5.1) |
| placement width > 3c | 179 | 91.1 | +0.5 (2.1) | — |

- No tier trend: rq 2 is no worse than rq 0. CLA-712 kept `rq_priority` as a re-quote ordering that never changes `p_leg`, and this holds on real placements. Do not turn it into a veto.
- EARLY_SCREEN alone (−2.4, SE 1.8) and placements 12 h+ out (−3.5, SE 5.1) point the same way as CLA-725: builds made more than 8 h out lose the floor more often. Track them in shadow.

**G4 drift (hard-rule-clean legs with a screen).**

| drift since screen | legs | y − ask (SE) | y − current mid (SE) |
|---|---:|---:|---:|
| down ≥ 2c | 266 | −2.2 (2.4) | **+0.1 (3.2)** |
| flat | 1,254 | +0.9 (1.2) | +1.7 (1.2) |
| up ≥ 2c | 221 | +0.6 (1.7) | +1.4 (1.8) |

Legs that drifted are calibrated to the **current** mid. This agrees with CLA-711 and CLA-725, and with CLA-712's "log, reprice, never block".

**Protas `leg_is_prot` mislabel.**
- `preplacement_gate.py:943` and `fast_parlay_placer.py:830` still contain the `"PROT" in` substring tests, unchanged since CLA-712.
- Placed exposure was 10 ticket-legs, all standard NO ceilings:
  - `KXNHLPTS-26DEC03WSHEDM-WSHIPROTAS62-2` and `WSHAPROTAS21-2` (Dec 3), 7 tickets, all won;
  - `KXNHLAST-26DEC15WSHDAL-*PROTAS*` and `KXNHLPTS-26DEC15WSHDAL-WSHIPROTAS62-2` (Dec 15), 3 legs, one assist NO missed.
- The mislabel could only have changed the calibration-cell key of these NO legs. No YES decision was exposed.
- Fixture F07 confirms that v2.1 reads the series (`KXNHLPTS`, not PROT) and BLOCKs the leg under G10.

---

## 8. Dabble 16: what the v2 `dabble` product would and would not have done

The source is 704 graded Dabble legs on 41 slips (Oct 21–Dec 11, CLA-055 extract). They have no Kalshi book, so G1–G4 cannot run.

| check | result |
|---|---|
| G8 NCAAB block | inert: 0 NCAAB legs (NBA 321, NHL 293, NFL 40) |
| `dabble_16_ok` | **would flag 9 of 41 slips**: two of 14 legs, five of 15, one of 19, one of 20 |
| all 16 legs hit | 0 of 41 slips; misses per slip ranged 2–12 (median about 6) |

**Calibration of model p** (y − p, SE clustered by event):

| league × side | legs | hit | p | y − p (SE) |
|---|---:|---:|---:|---:|
| NHL less | 221 | 59.7 | 70.0 | **−10.3 (4.1)** |
| NHL more | 72 | 63.9 | 59.8 | +4.1 (6.4) |
| NBA less | 274 | 58.0 | 62.8 | −4.7 (4.5) |
| NBA more | 47 | 61.7 | 60.7 | +1.0 (8.1) |
| NFL less | 24 | 70.8 | 85.0 | −14.1 (9.4) |
| NFL more | 16 | 62.5 | 55.3 | +7.2 (9.8) |

The Dabble failure is the probability engine overrating "less" legs, NHL most of all. A gate that checks a Kalshi book cannot fix it. This goes to the Dabble engine queue, with the exactly-16 count enforced by `dabble_16_ok`. The Dabble rows predate the 2:30 PM PT NHL goalie-report rule, so recheck NHL "less" after that rule.

---

## 9. Gate specification v2.1 (shadow until Blaine signs off)

v2.1 is CLA-712 v2b with **only G2/G3 changed**. Every other gate, threshold, order and field is unchanged. Prices are compared in integer cents.

| gate | v2 | v2.1 | evidence |
|---|---|---|---|
| G2 one-sided, non-YES-prop (`bid_c < 30`) | DROP `G2_ONE_SIDED` | KEEP + reason `G2_ASK_ONLY_PRICED_AT_ASK`, flag `ASK_ONLY` → FLAG; `p_leg = ask` | 120 placed legs +2.2 (2.6); tail NO +8.0 (2.5) |
| G2 one-sided, YES prop | DROP | DROP `G2_ONE_SIDED_YES_PROP` | *PROT 96c tight rule; untested otherwise |
| G2 wide (> 5c; > 4c *PROT YES), YES prop | DROP `G2_WIDE` | DROP `G2_WIDE_YES_PROP` | −6.5 (2.3), 401 legs |
| G2 wide, other classes | DROP | KEEP + reason `G2_WIDE_PRICED_AT_MID`; `p_leg = mid` | NO ceilings +0.6 vs mid; 6 game/total legs 100% |
| G3 floor | `mid_c < floor` | `p_c < floor`, where `p_c = ask_c` if ASK_ONLY, else `mid_c` | one-sided mids ≈ 50c are not prices |
| G3 *PROT YES | `mid_c < 96` | `p_c < 96` (YES props are never ASK_ONLY, so this equals the mid) | unchanged |
| G4 drift | always | not computed when ASK_ONLY | no mid to drift |
| `rq_priority` | number of flags | number of flags excluding ASK_ONLY | ASK_ONLY means "re-quote first", not risk |

**Pseudocode delta:**

```
a, b = cents(q.ask), cents(q.bid); m = (a + b) / 2
ask_only  = b < 30 and leg_class != "prop_yes_floor"
oneside_y = b < 30 and leg_class == "prop_yes_floor"
p = a if ask_only else m
if oneside_y:   R += DROP(G2_ONE_SIDED_YES_PROP)
elif ask_only:  R += KEEP(G2_ASK_ONLY_PRICED_AT_ASK); flags += ASK_ONLY
elif a - b > (4 if is_prot_yes else 5):
    R += DROP(G2_WIDE_YES_PROP) if leg_class == "prop_yes_floor" else KEEP(G2_WIDE_PRICED_AT_MID)
if p < round(100*floor): R += DROP(G3_BELOW_FLOOR)
if is_prot_yes and p < 96: R += DROP(G3_PROT_YES_UNDER_96)
p_leg = p / 100
```

**Executed fixtures** (`fixtures_v2_1.jsonl` → `fixtures_v2_1_out.jsonl`; kalshi product, floor 0.90). **8 of 8 pass** on both action and `p_leg`:

| id | case | action | p_leg |
|---|---|---|---:|
| F01 | ask-only tail-total NO at 92c | FLAG (ASK_ONLY, WIDE_SCREEN) | 0.92 |
| F02 | ask-only at 89c | DROP G3 | 0.89 |
| F03 | *PROT YES 99/94 (5c wide) | DROP G2_WIDE_YES_PROP | 0.965 |
| F04 | game YES 97/91 | KEEP G2_WIDE_PRICED_AT_MID | 0.94 |
| F05 | *PROT YES 97/95 | KEEP | 0.96 |
| F06 | *PROT YES 97/10 | DROP (one-sided YES, G3, 96c) | 0.535 |
| F07 | Protas standard NO ceiling | BLOCK G10 | 0.90 |
| F08 | ask-only spread NO, flat screen | FLAG, no drift computed | 0.93 |

**Replay on placed legs** (`out737_v21.jsonl`; unique legs):

| config | KEEP | FLAG | DROP | BLOCK | pass: y − ask | pass: Brier p_leg vs ask | tickets ≥ 2 legs, A/E (z) |
|---|---:|---:|---:|---:|---|---|---|
| research 0.90 | 707 | 416 | 2,586 | 1,028 | +0.1 (1.0) / −0.3 (1.3) | 0.0594 vs 0.0593; 0.0695 vs 0.0695 | 104, 0.97 (−0.25) |
| research 0.85 | 1,371 | 857 | 1,481 | 1,028 | +0.6 (0.9) / −0.5 (1.0) | 0.0763 vs 0.0762 | 130, 1.02 (+0.07) |
| kalshi 0.90 | 36 | 2 | 691 | 4,014 | +1.4 (3.9) | 0.0524 vs 0.0521 | 21, 1.25 (+1.01) |
| kalshi 0.85 | 112 | 6 | 611 | 4,014 | +2.4 (3.0) | 0.0743 vs 0.0736 | 43, 1.15 (+0.56) |

**Research 0.90 by window:**

| window | pass | DROP | BLOCK |
|---|---|---|---|
| tr | 442 legs, −0.9 (1.3) | −1.6 (1.4) | +3.2 (1.8) |
| te | 681 legs, +0.5 (1.1) | −1.0 (1.2) | −3.4 (1.3) |

**What v2.1 changes vs v2.** In research mode at 0.90 it **restores 50 legs** that v2 dropped:
- 44 ask-only legs: hit 93.2%, −0.7 vs ask (SE 3.0);
- 6 wide game/total legs priced at the mid: hit 100%, +4.2 (SE 0.9).

It drops nothing that v2 kept. Ask-only legs that v2.1 still drops (G3 on the ask, 25 legs) hit 92% at an 86.5c ask. They are below Blaine's floor by price, not by accuracy.

**Leak found in the pass set.** Research-mode pass legs include `total_yes` at −12.7 (SE 6.2) at 0.90. All but 2 of the 50 are **NCAAB** total floors; Dec 8 alone has 7 misses in 28. G8 blocks them on every live product, so no gate change is needed. It is worth knowing if NCAAB is ever reopened.

---

## 10. Shadow-output schema `cla737.thread_live_gate.v2_1`

This is a superset of `cla712.thread_live_gate.v2` (CLA-712 §8). Changed or added fields:

| field | type | meaning |
|---|---|---|
| `schema` | str | `cla737.thread_live_gate.v2_1` |
| `ask_only` | bool | `bid_c < 30` on a non-YES-prop leg with a fresh quote |
| `p_leg` | float | ask if `ask_only`, else mid; null unless fresh |
| `clv_vs_screen_ask_c` | float | `p_c − screen ask_c` |
| `drift_c` | float/null | null when `ask_only` |
| `reasons` | list | adds `G2_ASK_ONLY_PRICED_AT_ASK`, `G2_ONE_SIDED_YES_PROP`, `G2_WIDE_YES_PROP`, `G2_WIDE_PRICED_AT_MID`, `G3_BELOW_FLOOR`; removes `G2_ONE_SIDED`, `G2_WIDE`, `G3_BELOW_FLOOR_ON_MID` |
| `flags` | list | adds `ASK_ONLY` |
| `rq_priority` | int | count of WIDE_SCREEN and EARLY_SCREEN only (0–2) |
| post-mortem `miss_attr` | enum | nightly join. The first matching code wins, in this order: `PHASE` (G0), `SCOPE_NCAAB` (G8), `PROT96` (G3 *PROT), `WIDE_YES` (G2), `SCOPE_PROT` (G9), `NO_BID` (G1), `ASK_ONLY`, `SCOPE_NOCEIL` (G10), `FLOOR` (G3), `CLEAN`. §5 is the baseline table |

**Consumers.**
- **Parlay builder:** reads `action ∈ {KEEP, FLAG}`, `p_leg` and `rq_priority`, and puts `ASK_ONLY` legs first in the re-quote queue.
  - Protected Picks stays on for every ticket.
  - *PROT stays mandatory on every YES player prop (G9 reads the series).
  - If a safer ceiling rung is at its exposure cap, the builder switches player. It never moves to a tighter rung.
- **Pre-bet audit:** writes the v2.1 leg rows and the ticket row into the immutable snapshot. `G5_NOT_EVALUATED` and `G6_NOT_EVALUATED` never read as a pass.
- **Post-mortem:** the nightly jq stage writes `miss_attr` by leg identity, and the §5 waterfall is recomputed daily. This needs no Grok usage.

---

## 11. Promotion criteria

**v2.1 G2/G3 change.** It needs Blaine's sign-off before touching the placer, prewarm or live tickets. Promote only when all of these hold:
1. Shadow rows from the first slate after sign-off, for at least two weeks. Dec 27+ stays sealed for research.
2. **ASK_ONLY:** at least 150 unique non-YES-prop legs across at least 40 games and at least 2 windows, with `y − ask ≥ −1.0 pp` and a game-clustered 95% CI excluding −3 pp. It is a relaxation, so the burden is on showing no harm. Today's evidence is 120 legs in one window (tr).
3. **Wide pricing:** at least 100 non-YES wide legs (game, total) with |y − mid| ≤ 2 pp. **Wide YES DROP:** forward t ≤ −3.0 vs ask. Today −6.5/2.3 = −2.8.
4. Brier(p_leg) ≤ Brier(ask) on KEEP/FLAG legs. Today this is equal in every configuration.
5. Fixture parity: `fixtures_v2_1_out.jsonl` reproduced by any port, once Python is approved.

**Hard rules G0, G3 *PROT 96c, G8 and G9.** No change is proposed. They are standing orders, and this pass attributes 97% of the placed-ticket excess misses to the first three (§5).

**`rq_priority`.** Scheduling only. No t-stat is needed, and it is not promoted as a veto (§7).

**Multiple-testing ledger (this brief): about 130 cells in 11 families.**

| family | cells | best \|z\| | survives Holm (about 3.55 at 130 cells)? |
|---|---:|---:|---|
| Q1 actions and reasons (marginal and sole) | 28 | 3.3 (G2 wide) | no |
| Q3 one-sided, wide, *PROT 5c, window split | 33 | 3.2 (tail NO one-sided) | no |
| Q4 waterfall | 10 | descriptive | n/a |
| Q5 rq, flags, early, width, drift | 12 | 1.4 | no |
| Q6 Dabble by league and side | 9 | 2.5 (NHL less) | no |
| Q7 ticket variants | 7 | 2.4 (actual vs asks) | no |
| Q8 v2.1 replay, 4 configs | 24 | — | no |
| Q9 v2.1 two-sided change | 7 | 2.8 (wide YES) | no |
| Q10 same-player rungs | 1 | n/a (0 cases) | n/a |
| Q11 windows and rescue | 8 | 2.6 (G0 te) | no |

No cell clears Holm. The rules below rest on mechanism plus earlier briefs, not on this pass's p-values:
- G0, *PROT 96c and NCAAB: CLA-715, CLA-696, CLA-702.
- The two v2.1 G2 changes stay in shadow under the criteria above.

---

## 12. Red team (Maya)

- **One window per G2 finding.** One-sided placements are all Dec 3–15; wide and *PROT placements are all Dec 16–26. A change in how the placement snapshot recorded bids could produce either pattern. Check `fillmeta`/`legs465b` bid provenance by date before promotion.
- **Placement-record book ≠ fresh orderbook GET.** The `a`/`b` on placement records come from the placement snapshot (CLA-465 → CLA-557/650). G1 is therefore satisfied by construction (quote age 0). A live G1 test still needs the 120-second rule run at submit.
- **The one-sided tail-total NO cell** (43 legs, 30 games) could be a few deep-favourite slates. It is a relaxation candidate, not a booster signal. Boosters stay limited to vetted independent extreme tail totals, filtered by goalies, xG and referees.
- **Ticket counterfactuals are not re-built tickets.** Removing legs does not model the legs Blaine would have added in their place, such as switching players under the exposure cap. Π ask also ignores the RFQ haircut. Read A/E as excess-miss accounting, not as achievable P&L.
- **No random-drop placebo here.** Sibling brief CLA-738 (same morning) found that dropping random legs also rescues tickets, and that only the 96c *PROT rule beats its placebo (32 vs 15.4, Dec 25–26). That fits the "shorter tickets" reading in §6: the A/E gains of variants A–F are not evidence that a gate picks winners.
- **Ticket overlap.** 232 tickets on 15 dates share legs heavily. Date clustering is the honest unit, and 3–7 dates in the Kalshi-scope variants is far below the 15-date floor (CLA-202 trap). The positive dollar rows are noise.
- **G10 cost** (−30 excess misses) does not argue for lifting the NO-ceiling ban. The ban targets right-tail traps and rung-tightening, not average calibration. It is recorded for completeness only.
- **Dabble data age.** The graded legs end Dec 11 and predate both the exactly-16 rule's enforcement and the 2:30 PM PT NHL goalie wait.

## 13. EE² notes

- **Horizontal.**
  - NFL has 857 placed ticket-legs. Most are BLOCKed for unknown lead or as NO ceilings.
  - NFL and NCAAF *PROT floors need the same placement-book audit once the Dec 27+ seal lifts for forward data.
  - MLB starts in 2027 in shadow.
- **Vertical.** v2.1 row → audit snapshot → nightly `miss_attr` → §5 waterfall. The waterfall is the KPI: share of excess misses that are not CLEAN.
- **Mirror.** The inverse of "drop thin books" is "the ask is informative when makers show one side". Track ASK_ONLY legs' y − ask weekly. If makers start posting one-sided stale asks, the sign will flip and the shadow will show it.
- **Second-order effects.** If RFQ makers learn that the builder re-quotes ASK_ONLY legs first, they may widen those quotes. Log the ask change between screen and fill for ASK_ONLY legs.
- **Automation.** The v2.1 stage and the waterfall are both single inline jq programs (README). They can run nightly on Freebuff or DAEX at no Grok cost.

## 14. Files

All under `research/claude_architect/reports/CLA-737_scripts/`:

| file | contents | executed? |
|---|---|---|
| `in737.jsonl` | 10,953 placed ticket-legs mapped to gate input | yes |
| `out737_k90.jsonl` | CLA-712 v2 gate output (kalshi, 0.90) on placed legs | yes |
| `stage_gate_v2_1.jq` | v2.1 gate definitions (paste inline; `jq -f` is refused here) | yes |
| `fixtures_v2_1.jsonl`, `fixtures_v2_1_out.jsonl` | 8 fixtures and their results (8/8 pass) | yes |
| `out737_v21.jsonl` | v2.1 output for kalshi/research × 0.90/0.85 | yes |
| `q1_leg_reasons.json` | §2 tables | yes |
| `q2_ticket_cf.json`, `q7_ticket_variants.json` | §6 ticket counterfactuals | yes |
| `q3_drop_rules.json` | §3, §4, §2a | yes |
| `q4_excess_waterfall.json` | §5 | yes |
| `q5_rq_flags_placed.json` | §7 | yes |
| `q6_dabble_g8.json` | §8 | yes |
| `q8_v21_replay.json`, `q9_v21_twosided.json`, `q11_v21_window_rescue.json` | §9 | yes |
| `q10_same_player_rungs.json` | §6 item 4 | yes |
| `README.md` | input mapping, the programs, and the check values | — |
