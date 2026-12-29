# CLA-746 — Failure-mode and post-mortem review: the CLA-702 v3 gate on the tickets we actually placed (pass 2)

**Worker:** Claude Architect, Worker 6 · **Date:** 2026-12-28, 08:57 AM PT onward
**Builds on:**
- CLA-702 (v3 leg gate `cla702.gate_leg.v3`, its T2 placed-leg table and the unexecuted `gate702.py`);
- CLA-675 (pass 1 of the thread);
- CLA-737 (the CLA-712 v2 gate on placed tickets; I reuse its placement join `in737.jsonl` and do not repeat its v2 findings);
- CLA-715, CLA-735 (copy inflation) and CLA-734 (ladder infeasible under v2.2).

**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. The placed panel holds NBA, NCAAB, NFL, NHL and NCAAF rows. It has no MLB rows (off-season) and no soccer, tennis or UFC rows.

**Compliance:**
- Research, spec and prototype only.
- I placed no bets, sent no RFQs and opened no SQLite, `-wal` or `-shm` file.
- I edited no production code, restarted nothing, and did not commit or push.
- I read no secret or environment variable.
- Every graded row is from a Dec 3–26, 2026 slate, so the Dec 27+ holdout stays sealed.

**Method:**
- `python3` is refused in this runner, so every number comes from inline `jq` that actually ran. The programs are in `CLA-746_scripts/README.md`.
- A forked reviewer desk-checked `gate702.py` against the jq stage. It traced by hand, re-ran the jq on the fixtures, and ran 11 probe rows through the jq (`CLA-746_scripts/desk_check_gate702.md`).
- No Python was executed.

**Personas:** Devon (Builder) re-ran the rules. **[Maya]** (Red-Team Auditor) owns the failure modes. **[Sora]** (Open Explorer) owns the mirror and inverse notes.

---

## 0. Bottom line

CLA-702 reported that on the 232 placed Kalshi tickets of Dec 3–26, "the v3 rules would have dropped 52% of legs, and those legs carried 59% of misses". This pass re-runs **the v3 rules in their real stage order** on the same 10,953 placed ticket-legs. That means adding the rules T2 left out: R0 live, R0a unverified tip, R11a non-`*PROT` YES, R11b player NO ceiling and R12 over 98c. It then corrects for copy inflation and builds two-sided counterfactuals at leg and ticket level.

1. **Failure mode A: the 52% figure is wrong. v3 as written drops or holds 96.7% of placed ticket-legs.**
   - Only **359 ticket-legs (217 unique contracts, 61 games, 7 of 22 slates)** survive.
   - CLA-702's T2 left out R0, R0a and R11, which cover 8,022 of the 10,953 legs whatever the order.
   - Survivors hit **87.7% against an 86.8c ask (+0.9 pp, game-clustered SE 2.8)**.
   - On unique contracts they hit **87.1 against 85.1 (+2.0, SE 2.5)**, and Brier(ask) 0.1083 equals Brier(mid) 0.1089.
   - The gate is calibrated where it admits, but it admits almost nothing (Q1, Q9).
2. **Failure mode B: copy inflation overstated every CLA-702 T2 effect.**
   - 9,481 priced ticket-legs are only **4,751 unique contracts (2.0×)**.
   - The headline "219 excess misses" is **59.6 on unique contracts (3.7×)**, because losing contracts were re-used on many tickets.
   - On unique contracts:

     | Cell | Unique contracts | Games | Gap vs ask (SE) | CLA-702 figure (ticket-legs) |
     |---|---:|---:|---|---|
     | `*PROT` YES under 96c | 318 | 30 | **−4.3 (2.2)** | −6.1 |
     | Wide or one-sided book | 163 | 32 | −8.1 (4.8) | −8.2 |
     | In-play (R0) | 532 | 64 | −2.9 (1.8) | — |
     | NCAAB | 499 | 159 | −3.1 (2.1) | — |

   - The *PROT 96c+ "130 of 130" is **106 unique contracts on all phases**, and **23 unique contracts that were pregame with a clean book** (23/23).
   - 23/23 only bounds the true hit rate above **87.8%** at 95% confidence. All 106/106 bound it above 97.2%, but that set includes in-play legs (Q3).
3. **Failure mode C: the ladder is infeasible under v3 at Blaine's 85–90% floors.**
   - v3 survivors exist on only 7 of 22 slates. At a 90c floor, the best one-per-contract ticket on those slates is **1.1–5.9×** (Q7).
   - At an 85c floor it is 2.2–10.6×, plus one slate (Dec 21) at 551×.
   - Under v3 Kalshi rules the rebuilt tracker pool offers about **5 eligible legs per slate**: 94 `*PROT`-twin floors over 18 slates. Every other admitted leg is NCAAB or a player NO ceiling.
   - **No slate could have built a 50× rung at a 90c floor.** CLA-734 found the same for v2.2. v3 does not fix it.
4. **Ticket counterfactual (Q4, 232 fully priced tickets).**

   | Variant | Tickets left | Mean legs | Median multiplier | Tickets ≥ 50× | Wins / expected at asks | A/E |
   |---|---:|---:|---:|---:|---|---:|
   | Actual | 232 | 40.9 | 227.7× | 190 | 1 / 5.83 | 0.17 |
   | Standing orders only (R0, NCAAB, R11a, R11b, R5) | 95 | 9.2 | 2.1× | 0 | 56 / 45.1 | 1.24 |
   | **v3 as written** | **70** | **5.1** | **1.7×** | **0** | 42 / 39.3 | 1.07 |
   | v3 without R0a | 86 | 5.8 | 1.7× | 0 | 55 / 49.0 | 1.12 |
   | v3 with wide-book drop on YES props only (CLA-737 v2.1 style) | 72 | 5.2 | 1.9× | 0 | 44 / 39.9 | 1.10 |

   - Each gated variant turns A/E 0.17 into roughly 1.1. **The gate stops the leakage. It does not create an edge, and it leaves only near-even-money tickets.**
   - **Passed winner:** the only ticket that won (`D16_LIVE_HI2`: 9 legs, 2.9×, $2.50 stake) had **no** v3-surviving leg because its legs were in play. v3 would have stopped it.
   - **Rescues:** of the 231 losers, 161 would not exist under v3 (no surviving leg). 42 would have become small winners (median 1.4×), and 28 would still have lost on a surviving leg.
5. **Failure mode D: v3 rules that throw away winners when they fire alone (sole-flag test, Q2).**

   | Rule | Legs where it is the only rule that fires | Result vs ask | What it tells us |
   |---|---|---|---|
   | R0a unverified tip | 137 | 94.9 vs 92.8 (+2.1, SE 1.9) | The hold costs winners when the only problem is a missing record field |
   | R1a, wide or one-sided book | 61 priced | about 100 vs 94.3 | Agrees with CLA-737's ASK_ONLY finding |
   | R11b player NO ceiling | 3,262 | 88.7 vs 87.6 (+1.0, SE 1.5) | Standing order; costs 34 winners against the asks |
   | R1b mid floor | 34 unique contracts | +0.6 (SE 5.9) | Redundant on placed data |

   Rules that remove real losers when they fire alone:

   | Rule | Sole-flag legs | Gap vs ask (SE) |
   |---|---:|---|
   | R5 (`*PROT` under 96c) | 727 | −6.0 (2.6) |
   | R11a (non-`*PROT` YES) | 620 | −6.5 (4.1) |
   | NCAAB | 962 | −3.8 (2.8) |
   | R0 (live) | 115 | −3.6 (4.7) |

6. **Failure mode E: audit-record gaps, not leg quality.**
   - **No recorded lead:** 2,310 ticket-legs (21%) have no lead time in the CLA-737 join, so R0a holds them. 1,718 of these are the whole Dec 26 slate. Only 98 can be filled from another leg on the same Kalshi game code (Q5).
   - **No recorded ask:** 1,472 ticket-legs (13%; 1,181 unique) were placed with no ask on record. They hit **81.4%**, and `*PROT` YES legs in this group hit 81.4% (430 legs).
   - **Missing floor:** the requested probability floor and rung target are not on any placement record.
   - The v3 gate needs all three fields. Without them it can only hold.
7. **Failure mode F: the port is not safe to wire.** The desk check found **20 defects in `gate702.py` and its tests: 1 crash, 7 fail-open, 4 wrong verdict and 8 hygiene**. Four of them could put a banned leg on a live ticket:
   - **D1:** a venue string other than exactly `kalshi` turns off the NCAAB, player-NO and non-`*PROT` bans.
   - **D2:** `prot_twin:true` on Kalshi classes a standard YES prop as `*PROT`.
   - **D9:** the exposure-cap key never matches the ledger's key, so the cap never applies.
   - **D10:** when the safest rung is held or dropped, the assembler takes a **tighter rung of the same player**. That breaks the switch-player rule.
   - **D17:** CLA-702's promotion check 6 ("byte-identical to `gate_expected.jsonl`") cannot pass, because jq and Python print numbers differently.
8. **One shadow lead, not a rule.**
   - v3-surviving `TAIL_TOTAL_NO` and `ALT_SPREAD_NO` boosters at 90c+ hit **33 of 34 unique contracts (97.1% against a 92.1c ask, +5.0, SE 3.0, 17 games, 4 dates)**.
   - The exact binomial tail at the ask is P ≈ 0.24, and the test window alone is +2.3 (SE 5.2).
   - This replicates the direction of CLA-298 and CLA-737 (tail-total NO lead). It stays a shadow flag.

**Promotions: 0.** The proposed changes (§7) are all audit, record and safety fixes. None is a probability offset. **Multiple-testing ledger: about 120 looks this pass** (§9).

---

## 1. Inputs, definitions and leakage controls

| Input (read-only) | Rows | Use |
|---|---:|---|
| `CLA-737_scripts/in737.jsonl` | 10,953 ticket-legs, about 277 tickets, Dec 3–26 | Placement bid and ask (`a_rec`, `b_rec`), `lead_rec` (minutes from placement to tip), class `cls0`, outcome `y`, placement epoch `tp` |
| `CLA-453_scripts/legs453.jsonl` | 10,953 | Ticket stake (dollars), tag, placer |
| `CLA-702_scripts/shadow_research_rebuilt.jsonl` | 8,924 | The v3 tracker replay (for Kalshi-eligible supply) |
| `CLA-702_scripts/gate702.py`, `test_gate702.py`, `programs/stage_b_gate_v3.jq`, `fixtures/*` | — | Desk check |

Definitions:

- **Panel** `p746.jsonl`: one row per ticket-leg, with the v3 flags and a first-fire verdict `v`.
  - Prices are integer cents (`ac`, `bc`, `wc = ac − bc`, `m2 = ac + bc`), the same as stage B.
  - **Priced** means an ask is on the record (9,481 rows).
- **v3 Kalshi rule order** (stage B, `venue = kalshi`):
  1. R0a: `lead` null → HOLD_TIP
  2. R0: `lead ≤ 0` → BLOCK_LIVE
  3. R0n: NCAAB → BLOCK_SPORT
  4. R11a: `STD_PROP_YES` → DROP_NOT_PROT
  5. R11b: `PROP_CEILING_NO` → DROP_PLAYER_NO
  6. R1a: no ask, no bid, bid < 30c, or width > 5c → DROP_BOOK. A placed record cannot be re-quoted, so the one-hold step is skipped.
  7. R5: `PROT_FLOOR_YES` and ask < 96c → DROP_PROT_BAND
  8. R12: ask > 98c → DROP_ASK_GT98
  9. R1b: mid < floor → DROP_REQUOTE
  10. Otherwise KEEP

  R10, R9, R6 and R7 need re-quote, pool, news and sharp-book stamps, which placed records do not carry (CLA-711). They are not evaluated.
- **Floor proxy:** the ticket's minimum ask in cents, floored to 5c. Placement records do not store Blaine's requested floor (failure mode E).
- **Unique contract:** (ticker, side) at its first placement (`sort_by(tp) | unique_by`).
- **Statistics:**
  - gap = mean(y − p) in pp;
  - SE is game-clustered, √Σ_g(Σ(y − p − μ))² / N, with the Kalshi game code as the cluster;
  - Brier = mean (y − p)²;
  - excess misses = Σ(ask − y);
  - `drag` = ln(hit) − mean ln(ask): the per-leg log change in ticket fair value. Negative means the class makes a parlay worth less than its price.
- **Windows:** train is Dec 3–16 and test is Dec 17–26. **No threshold was fitted this pass.** Every cut is a standing rule or the CLA-702 v3 constant.

**[Maya]** Ticket-legs are not independent. The same contract sits on up to 16 tickets (median 1), and legs in one game are correlated. I therefore report leg cells on both ticket-legs (for the money path) and unique contracts (for evidence), and every SE is game-clustered.

## 2. Q1/Q9 — v3 in its real order on placed legs

### 2.1 Ticket-leg weighted (`q1_v3_first_fire.json`)

| First-fire verdict | Ticket-legs | Priced | Unique contracts | Games | Hit | Mean ask | Gap vs ask (SE) | Excess misses | Train n · gap | Test n · gap |
|---|---:|---:|---:|---:|---:|---:|---|---:|---|---|
| **KEEP** | 359 | 359 | 223 | 63 | 87.7 | 86.8 | +0.9 (2.8) | −3.2 | 82 · +8.5 | 277 · −1.3 |
| R0a HOLD_TIP | 2,310 | 1,729 | 857 | 94 | 85.5 | 89.2 | −3.6 (1.4) | 63.0 | 2 · — | 1,727 · −3.7 |
| R0 BLOCK_LIVE | 1,140 | 845 | 841 | 97 | 83.0 | 87.7 | −4.6 (1.8) | 39.1 | 282 · −2.0 | 563 · −5.9 |
| R0n NCAAB | 1,057 | 1,006 | 522 | 177 | 83.4 | 86.2 | −3.1 (2.7) | 31.5 | 897 · −2.9 | 109 · −4.7 |
| R11a non-`*PROT` YES | 851 | 703 | 622 | 78 | 78.0 | 85.7 | −6.5 (3.8) | 45.4 | 398 · −9.7 | 305 · −2.2 |
| R11b player NO | 3,721 | 3,659 | 2,005 | 132 | 88.3 | 87.8 | +0.6 (1.4) | −21.8 | 2,172 · −0.8 | 1,487 · +2.6 |
| R1a book | 682 | 347 | 451 | 52 | 79.6 | 89.0 | −5.7 (3.7) | 19.9 | 14 · — | 333 · −6.5 |
| R5 `*PROT` < 96c | 763 | 763 | 342 | 30 | 83.1 | 89.0 | −5.9 (2.5) | 44.7 | 0 | 763 · −5.9 |
| R12 > 98c | 13 | 13 | 5 | 5 | 100 | 99.0 | +1.0 | −0.1 | 0 | 13 · +1.0 |
| R1b mid floor | 57 | 57 | 34 | 20 | 80.7 | 81.6 | −0.9 (6.8) | 0.5 | 2 · — | 55 · −1.4 |
| **All** | 10,953 | 9,481 | 5,524 | 414 | 85.0 | 87.8 | −2.3 (0.8) | 219.0 | 3,849 · −2.1 | 5,632 · −2.5 |

- Excess misses by first-fire rule: R0a 63.0, R11a 45.4, R5 44.7, R0 39.1, NCAAB 31.5, R1a 19.9, R11b −21.8, KEEP −3.2. That accounts for all 219.
- CLA-737's waterfall for v2 was G0 48%, G3 31%, G9 18% and G8 15%. v3 gives the same picture under its own rule names.

### 2.2 Unique contracts (`q9_unique_first_fire.json`)

| Verdict | Unique contracts | Games | Hit | Ask | Gap vs ask (SE) | Gap vs mid | Brier(ask) | Brier(mid) |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| **KEEP** | 217 | 61 | 87.1 | 85.1 | **+2.0 (2.5)** | +2.8 | 0.1083 | 0.1089 |
| R0 live | 532 | 64 | 84.6 | 87.4 | −2.9 (1.8) | +2.1 | 0.1281 | **0.1445** |
| R0a tip unknown | 489 | 37 | 84.3 | 87.0 | −2.7 (1.6) | −0.2 | 0.1233 | 0.1159 (382 with mid) |
| R0n NCAAB | 499 | 159 | 82.0 | 85.1 | −3.1 (2.1) | −1.0 | 0.1406 | 0.1473 |
| R11a | 495 | 61 | 85.5 | 87.4 | −2.0 (1.9) | −1.0 | 0.1204 | 0.1194 |
| R11b | 1,999 | 131 | 89.0 | 88.2 | +0.8 (0.9) | +2.8 | 0.0933 | 0.0973 |
| R1a | 163 | 32 | 79.8 | 87.9 | **−8.1 (4.8)** | −4.1 | 0.1563 | 0.1669 |
| R5 | 318 | 30 | 83.3 | 87.7 | **−4.3 (2.2)** | −2.3 | 0.1388 | 0.1376 |
| R1b | 34 | 20 | 82.4 | 81.7 | +0.6 (5.9) | +1.5 | 0.1401 | 0.1403 |
| R12 | 5 | 5 | 100 | 99.0 | +1.0 | — | — | — |
| **All** | 4,751 | 336 | 86.1 | 87.4 | −1.3 (0.6) | +1.1 | 0.1136 | 0.1178 (4,626 with mid) |

KEEP by window and ask band, on unique contracts:

| Cell | n | Games | Hit | Ask | Gap (SE) |
|---|---:|---:|---:|---:|---|
| Train | 21 | 5 | 100 | 91.1 | +8.9 |
| Test | 196 | 56 | 85.7 | 84.4 | +1.3 (2.7) |
| Ask < 80c | 23 | 11 | 73.9 | 67.2 | +6.7 (8.5) |
| 80–89c | 142 | 49 | 85.9 | 84.9 | +1.0 (3.3) |
| 90–95c | 37 | 18 | 94.6 | 92.0 | +2.6 (3.9) |
| 96c+ | 15 | 13 | 100 | 96.8 | +3.2 |

Reading:

- **KEEP is calibrated to its ask in every band** (all |z| < 1). Mid and ask give the same Brier on clean books (0.1089 against 0.1083). `p_leg = mid` is safe where v3 admits legs.
- **[Maya] The mid is worse than the ask on in-play books** (Brier 0.1445 against 0.1281). Over all placed legs the mid's Brier is 0.004 worse. That is the opposite of the tracker result ("mid is leg p"), and it comes from the legs v3 blocks.
  - So a blocked leg must stay blocked. **Repricing an in-play or wide leg at its mid would make it worse.**
  - This qualifies CLA-737's proposal to price wide NO ceilings at the mid. Wide R1a books are also worse at the mid on placed data (0.1669 against 0.1639).
- **Copy inflation:** the totals row shows −1.3 pp and 59.6 excess misses on unique contracts, against −2.3 pp and 219 on ticket-legs.
  - The money loss is real, because each copy was paid for.
  - The evidence base is about a quarter as large as CLA-702 T2 implied.

## 3. Q2 — Two-sided marginal and sole-flag cells

`q2_marginal_sole.json`.

- **Marginal:** every leg on which the rule fires, whatever else also fires.
- **Sole:** legs on which only that rule fires. This is the rule's own contribution, and it shows any winners it drops that no other rule would have dropped.

| Rule | Marginal priced n | Marginal winners / losers dropped | Marginal gap vs ask (SE) | Marginal excess misses removed | Marginal ln-multiplier removed | Marginal drag (pp) | **Sole priced n** | **Sole gap vs ask (SE)** | **Sole excess misses** |
|---|---:|---|---|---:|---:|---:|---:|---|---:|
| R0a tip | 1,729 | 1,975 / 335 | −3.6 (1.4) | 63.0 | 201.4 | −3.9 | 137 | **+2.1 (1.9)** | −2.9 |
| R0 live | 845 | 946 / 194 | −4.6 (1.8) | 39.1 | 113.3 | −5.1 | 115 | −3.6 (4.7) | 4.2 |
| NCAAB | 1,084 | 979 / 183 | −2.7 (2.5) | 29.5 | 162.8 | −2.8 | 962 | −3.8 (2.8) | 36.9 |
| R11a | 967 | 1,051 / 267 | −4.7 (2.9) | 45.9 | 151.6 | −5.3 | 620 | −6.5 (4.1) | 40.3 |
| R11b | 4,536 | 4,310 / 612 | −0.4 (1.2) | 18.8 | 606.0 | −0.2 | 3,262 | **+1.0 (1.5)** | **−34.0** |
| R1a | 1,243 | 2,252 / 463 | −4.8 (1.5) | 59.4 | 139.1 | −5.3 | 61 | **+5.7 (1.3)**, about 100% hit | −3.5 |
| R5 | 1,877 | 1,540 / 337 | **−6.9 (1.7)** | **129.7** | 222.5 | **−7.9** | 727 | −6.0 (2.6) | 43.7 |
| R12 | 146 | 146 / 0 | +0.9 | −1.4 | 1.4 | +0.9 | 13 | +1.0 | −0.1 |
| R1b | 762 | 633 / 129 | −2.8 (1.9) | 21.3 | 118.0 | −3.1 | 57 | −0.9 (6.8) | 0.5 |
| None (KEEP) | 359 | — | +0.9 (2.8) | −3.2 | 52.3 | +1.5 | — | — | — |

Winners and losers count all marginal legs, priced or not.

Reading by the brief's priorities:

- **Most efficient rule: R5 (`*PROT` YES under 96c).**
  - It removes the most excess misses of any rule (129.7) and has the worst drag (−7.9 pp of log fair value per leg).
  - It stays bad when it fires alone (−6.0, SE 2.6, 727 legs).
- **R11a is a strong second.** It is a standing order and confirmed.
- **R1a works only through overlap.**
  - Its marginal cell is bad (−4.8), but the 61 priced legs where it fires alone hit about 100% against 94.3.
  - So in v3, R1a mostly re-catches legs that are already live, already NCAAB or already non-`*PROT`.
  - Narrowing R1a to YES props (variant V4, §5) costs nothing on these data.
- **R11b drops winners.**
  - Alone it is +1.0 (3,262 legs, 34 fewer misses than the asks imply).
  - It is a standing order ("no player NO ceiling traps"), so no change is proposed. CLA-737 found the same for v2's G10.
  - **[Sora] Mirror:** the ceiling trap is about which rung is chosen (tight ceilings and capped players), not about the side. Blaine has kept the ban, so this is logged only.
- **R0a, the unverified tip, drops winners when it fires alone** (+2.1, 137 legs). The hold exists because a field is missing, not because the leg is bad. The fix is to record the tip (§7, item F3), not to drop the rule.
- **R12 is harmless and pointless.** The 146 legs at 99c add 1.4 of ln-multiplier in total, about ×4 spread over the whole month.

## 4. Q3 — The `*PROT` 96c band on unique, pregame, clean-book contracts

`q3_prot_band.json`. `PROT_FLOOR_YES` only.

| Ask band | All ticket-legs: n · unique · hit · gap | Pregame (lead > 0): n · gap (SE) | Pregame, clean book (width ≤ 5c, bid ≥ 30c), **unique**: n · games · hit · ask · gap (SE) |
|---|---|---|---|
| ≤ 89c | 839 · 419 · 78.8 · −6.0 | 481 · −5.8 (2.8) | 186 · 28 · 79.6 · 84.1 · **−4.5 (2.7)** |
| 90–93c | 763 · 237 · 84.9 · −6.7 | 390 · −6.9 (4.0) | 112 · 24 · 85.7 · 91.5 · **−5.8 (3.4)** |
| 94–95c | 275 · 93 · 84.0 · −10.4 | 147 · −9.9 (5.2) | 44 · 19 · 88.6 · 94.3 · **−5.6 (5.5)** |
| 96–97c | 129 · 49 · 100 · +3.6 | 50 · +3.6 | 12 · 11 · 100 · 96.3 · +3.7 |
| 98c+ | 190 · 57 · 100 · +1.4 | 59 · +1.6 | 11 · 8 · 100 · 98.5 · +1.5 |

*PROT YES under 96c, by phase: in play 127 legs at −9.2 (SE 8.0); pregame 1,018 at −6.8 (2.6); tip unknown 732 at −6.6 (1.4).

- **The band holds after every control.** Under 96c it is −4.5 to −5.8 pp against the ask in every pregame, clean-book, unique cell, and the effect is not driven by in-play legs.
- **94–95c is not safe:** 39 of 44 hit against 94.3. There is no case for lowering the band to 94c.
- **[Maya] The 96c+ evidence is thinner than "130 of 130" suggests:**
  - All phases: 106 unique contracts, all hit. The 95% lower bound on the hit rate is **97.2%**.
  - Pregame, clean book: 23 unique contracts. The 95% lower bound is **87.8%**.
  - The band is a standing order and well supported as a **veto below 96c**. That 96c+ legs are near-certain still rests on a small sample. Keep counting unique contracts in the shadow.

## 5. Q4 — Ticket-level two-sided counterfactual

`q4_ticket_variants.json`. These are the 232 tickets on which every leg is priced and graded, over 15 slates. In each variant the ticket keeps only its surviving legs, and its price is the product of their asks. "P&L at fair" is stake × (win / Π ask − 1). It is an accounting device, not the real combo payout (Kalshi RFQ prices differ; CLA-311).

| Variant | Tickets | Legs | Median multiplier | ≥ 50× | Expected wins | Wins | A/E | Stake | P&L at fair | Rescued (lost → won) | Rescued stake | Rescued median multiplier |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| V0 actual | 232 | 40.9 | 227.7× | 190 | 5.83 | 1 | 0.17 | $446.11 | −$438.78 | 0 | — | — |
| V1 standing orders only | 95 | 9.2 | 2.1× | 0 | 45.09 | 56 | 1.24 | $173.43 | +$25.12 | 56 | $103.12 | 1.4× |
| **V2 v3 as written** | **70** | **5.1** | **1.7×** | **0** | 39.28 | 42 | **1.07** | $85.37 | +$3.31 | 42 | $50.33 | 1.4× |
| V3 v3 without R0a | 86 | 5.8 | 1.7× | 0 | 48.96 | 55 | 1.12 | $148.38 | +$16.83 | 55 | $98.36 | 1.4× |
| V4 v3, R1a on YES props or unpriced legs only | 72 | 5.2 | 1.9× | 0 | 39.88 | 44 | 1.10 | $90.11 | +$14.13 | 44 | $55.07 | 1.4× |

Under V2:

- **Passed winners at ticket level:** the one winning ticket (`D16_LIVE_HI2`: 9 legs, 2.9×, $2.50) had no surviving leg, because its legs were in play.
- **Missed legs at ticket level (231 losers):**
  - 161 would not exist (no surviving leg).
  - 42 would have won as KEEP-only sub-tickets (median 1.4×).
  - 28 would still have lost on a KEEP leg.
- **Correction to CLA-702 §4.1:** its "60 tickets lost only on dropped legs" becomes 203 under full v3. 161 of those are tickets v3 would never have built, so the "$130.50 rescued" upper bound does not carry over.

**[Maya]** The A/E values of 1.07–1.24 are not edges. The tickets share legs, the multipliers are 1.4–2×, and the expected-win counts are inflated by near-certain sub-tickets. The table supports one claim: **the leakage (A/E 0.17) came from the legs the rules remove.** It does not support "v3 tickets make money".

## 6. Q5–Q8 — Supply, record gaps and the booster lead

### 6.1 Ladder feasibility (Q6, Q7, and the CLA-702 tracker replay)

The best ticket each slate's v3-surviving legs could build, using one leg per unique contract:

| Slate | Surviving contracts (all asks) | Classes | Best multiplier, all asks | At an 85c floor: contracts · best | At a 90c floor: contracts · best |
|---|---:|---|---:|---|---|
| Dec 11 | 22 | alt spread NO, tail-total NO | 8.3× | 22 · 8.3× | 16 · 3.8× |
| Dec 17 | 30 | game lines, totals | 39,355× (includes asks under 80c) | — | — |
| Dec 18 | 26 | game lines, totals | 104.8× | 6 · 2.2× | 1 · 1.1× |
| Dec 21 | 79 | all Kalshi-eligible classes | 29,563× | 59 · 550.7× | 24 · 5.9× |
| Dec 23 | 46 | game lines, totals, `*PROT` | 544.2× | 26 · 10.6× | 12 · 1.4× |
| Dec 24 | 1 | total floor | 1.2× | — | — |
| Dec 25 | 19 | game lines, totals, `*PROT` | 10.8× | 18 · 8.7× | 3 · 1.2× |

- The 15 other slates have no surviving leg.
- The big multipliers (Dec 17 and Dec 21) come only from legs priced under 80c, which are below the 85–90% research floors.
- **Arithmetic of the ladder.** A ticket needs ln(M) / ln(1/p) legs at price p:

  | Rung | Legs at 90c | Legs at 95c | Legs at 96c |
  |---|---:|---:|---:|
  | 50× | 37 | 76 | 96 |
  | 100× | 44 | 90 | 113 |
  | 1,000× | 66 | 135 | 170 |

  No slate offered 37 v3-surviving contracts at 90c+. The most was 24.
- **On the CLA-702 tracker rebuild** (`venue=research`, then Kalshi rules applied by class), the admitted classes were:
  - NBA player NO 2,420 and NHL player NO 432, blocked by R11b;
  - NCAAB 2,156, blocked by R0n;
  - `*PROT`-twin floors at 96c+: **94 legs over 18 slates**.

  The tracker does not log NBA or NHL game lines or tail totals, so the Kalshi-eligible supply visible to research is about 5 legs per slate.
- **[Maya] Conclusion:** under v3, a 50×–1000× Kalshi ladder at an 85–90% floor cannot be built from legs the gate admits. The ladder must either drop its rung targets or take legs that the evidence says leak. This is a choice for Blaine, not something the gate can settle. **The placer must never fill a rung by relaxing the gate.**

### 6.2 Record gaps (Q5 and the unpriced legs)

| Gap | Ticket-legs | Unique | Notes |
|---|---:|---:|---|
| No lead or tip on the join | 2,310 | 857 | All 1,718 Dec 26 ticket-legs lack a lead, across every placer that day (GB-141, GB-144, bet-placer, `fast_parlay_placer.py`, D26LIVE, manual). Backfill from a same-game leg (median of tp + 60·lead; no game's implied tips spread more than 30 minutes) recovers 98 legs. Those are pregame: 66 priced legs hit 86.4 against 81.7 |
| No ask on record | 1,472 | 1,181 | Hit 81.4% overall. By class: `*PROT` YES 430 legs at 81.4, standard YES 351 at 76.1, moneyline YES 121 at 66.9 |
| No requested floor or rung target | all | — | R1b can only use a proxy; the ladder check cannot run after the fact |

- **[Maya]** Legs placed with no ask on record are their own failure mode. They are 13% of ticket-legs, and that group's `*PROT` YES hit rate (81.4%) matches the under-96c band. The pre-bet snapshot rule ("immutable pre-bet snapshots") was not met on those legs.
- A ticket should not be placeable unless every leg has a stored ask, bid, `tip_ts` and `tip_source`.

### 6.3 Booster lead (Q8, unique contracts, first placement)

| Cell | n | Games | Dates | Hit | Ask | Gap (SE) | Brier(ask) |
|---|---:|---:|---:|---:|---:|---|---:|
| KEEP boosters at 90c+ | **34** | 17 | 4 | **97.1** | 92.1 | **+5.0 (3.0)** | 0.0317 |
| … `TAIL_TOTAL_NO` | 19 | 14 | 3 | 100 | 92.3 | +7.7 | 0.0061 |
| … `ALT_SPREAD_NO` | 15 | 12 | 3 | 93.3 | 91.9 | +1.5 (6.7) | 0.0641 |
| … NBA / NHL / NFL | 22 / 10 / 2 | — | — | 100 / 90.0 / 100 | — | +7.8 / −2.0 / +9.0 | — |
| … train (1 date) / test (3 dates) | 16 / 18 | 5 / 12 | — | 100 / 94.4 | 92.1 / 92.1 | +7.9 / +2.3 (5.2) | — |
| KEEP boosters under 90c | 114 | 50 | 6 | 84.2 | 83.6 | +0.6 (3.5) | 0.1344 |
| NCAAB boosters at 90c+ | 121 | 95 | 7 | 91.7 | 92.3 | −0.5 (2.5) | 0.0758 |
| In-play or tip-unknown boosters at 90c+ | 53 | 42 | 6 | 96.2 | 93.0 | +3.3 (2.6) | 0.0382 |

- 33 of 34 at a 92.1c ask has a binomial upper tail of P ≈ 0.24. The 1-date train cell carries most of the gap.
- **Status: shadow flag `S746_BOOSTER90`** (§8). It replicates the sign seen in CLA-298 (z 1.9) and CLA-737 (one-sided tail-total NO +8.0). It does not reach t ≥ 3.
- NCAAB boosters at 90c+ are calibrated (−0.5), which supports the NCAAB exclusion being about scope, not price.
- **[Sora] Inverse:** the same booster classes under 90c are only at their ask (+0.6). Any edge is concentrated at the extreme tail, which fits the "extreme tail-total booster" standing order. The research question for the shadow is whether the 90c+ NO tail is systematically priced 2–5c low because makers widen protectively on low-volume alternate lines.

## 7. Fixes that would have raised ticket hit rates (spec; Blaine sign-off needed for all)

Ranked by effect on legs that are placed and win. None changes a leg probability.

| ID | Fix | Evidence | Effect on the Dec 3–26 placed record |
|---|---|---|---|
| F1 | **Rung-feasibility pre-check (stage L, CLA-734) before every ticket.** If Π(1/ask) over v3-placeable legs (one per entity, safest rung) is below the requested rung, return `RUNG_INFEASIBLE` and report it. Never back-fill with HOLD or DROP legs | §6.1 | 190 of 232 tickets were ≥ 50×. Under v3 none could have been built at a 90c floor. Their 1 win against 5.83 expected (A/E 0.17) is the loss this check prevents |
| F2 | **Fix port defects D1, D2, D3, D9 and D10 before any shadow or live wiring.** Normalise and whitelist `venue`; reject `prot_twin` when `venue = kalshi`; HOLD_BOOK on a null bid; key the exposure cap on `game|player|stat` (as in the legs453 `unit`/`ladder` keys); if the safest rung is not placeable, **skip the entity** | `desk_check_gate702.md` | Closes four ways a banned or tighter-rung leg could reach a live ticket |
| F3 | **Placement-record completeness gate.** A leg is placeable only if its pre-bet snapshot stores `ask`, `bid`, `tip_ts`, `tip_source ∈ {espn, league}`, `lead_min`, `floor_requested` and `rung_target`. Otherwise HOLD_AUDIT | §6.2 | 1,472 unpriced ticket-legs (hit 81.4%) and 2,310 tip-unknown ticket-legs would have been held. Sole-R0a winners (137) could be released once the tip is recorded |
| F4 | **Same-game tip sharing.** Before HOLD_TIP, copy `tip_ts` from any verified leg on the same Kalshi game code. For the 98 recoverable legs, no game's implied tips spread more than 30 minutes | §6.2 | Small: 98 legs |
| F5 | **R1a scope (v3.1).** DROP_BOOK on wide or one-sided books only for YES props and unpriced legs. Other classes with bid < 30c get ASK_ONLY: `p_leg = ask`, flagged for re-quote, as in CLA-737 v2.1 | §3; Q4 V4 | +2 tickets, A/E 1.10 against 1.07. Restores 61 sole-book legs that hit about 100% |
| F6 | **No mid repricing for blocked books.** An in-play or wide leg stays blocked and is never repriced at the mid | §2.2 Brier | Prevents a 0.016 Brier loss on in-play legs |
| F7 | **Unique-contract evidence rule.** Every leg-level promotion or rule statistic is computed on unique (ticker, side) at first placement, with game-clustered SE. Ticket-leg weighting is reported only for money | §2.2 | Removes the 2.0× leg and 3.7× excess-miss inflation |
| F8 | **Fix CLA-702 promotion check 6.** Compare parsed values with a 1e-9 float tolerance, not bytes (D17) | desk check | Makes the parity gate passable |

Kept as is: R5 (96c `*PROT` band, confirmed §4), R0, R0n, R11a, and R11b (standing order, though it drops winners). R1b is redundant on placed data but stays as floor compliance once F3 stores the floor. R12 is harmless.

### 7.1 v3.1 delta pseudocode (spec only; nothing was edited)

```
def gate_leg_v31(x):
    venue = (x.venue or "").strip().lower()
    if venue not in {"kalshi", "dabble", "research"}: return BLOCK("BLOCK_VENUE")       # D1
    if venue == "kalshi" and x.prot_twin: return BLOCK("BLOCK_TWIN_ON_KALSHI")         # D2
    if missing(x.ask_place) or missing(x.bid_place):
        return HOLD("HOLD_BOOK") if x.book_holds < 1 else DROP("DROP_BOOK")            # D3, no crash
    if x.tip_ts is None: x.tip_ts = same_game_tip(x.game)                              # F4
    if venue == "kalshi" and not record_complete(x): return HOLD("HOLD_AUDIT")         # F3
    v = gate_leg_v3(x)                                                                 # CLA-702 stage B order
    if v.rule == "R1a" and leg_class(x) not in {"prot_yes_floor", "player_yes_std"} \
       and x.width_c <= 5 and x.bid_place < 0.30:                                      # F5
        return FLAG("ASK_ONLY", p_leg=x.ask_place, requote=True)
    return v

def assemble_kalshi_ticket_v31(rows, rung_target, stake_usd, exposure):
    assert isinstance(stake_usd, (int, float)) and not isinstance(stake_usd, bool) \
           and math.isfinite(stake_usd) and stake_usd > 0                              # D14
    by_entity = group(rows, key=lambda r: (r.game, r.player_or_line, r.stat_family))  # D9
    legs = []
    for ent, rungs in by_entity:
        safest = max(rungs, key=lambda r: r.p_leg)        # over ALL rungs, placeable or not
        if not safest.placeable or exposure.at_cap(ent):  # D10: switch player, never a tighter rung
            continue
        legs.append(safest)
    m_max = prod(1 / l.ask_place for l in legs)
    if m_max < rung_target: return Ticket(status="RUNG_INFEASIBLE", m_max=m_max)       # F1
    ...choose the shortest subset with prod(1/ask) >= rung_target, highest p_leg first...
    return Ticket(protected_picks=True, legs=chosen, stake_usd=stake_usd)              # Protected Picks always on
```

Dabble is unchanged. `dabble_finalize` should hard-code 16 legs (D13), dedupe by leg and entity (D12), and require `venue == "dabble"` (D15). The graded Dabble legs (CLA-055, ending Dec 11) carry no book, so v3 cannot be tested on them. CLA-737 §8 covered what can be tested.

## 8. Shadow schema `cla746.placement_audit.v1`

One row per leg per placement attempt. Proposed path: `research/live_tracker/shadow/cla746_audit_<slate_date>.jsonl`. This brief wrote nothing there.

| Field | Type | Meaning |
|---|---|---|
| `schema`, `ticket_tag`, `leg`, `ticker`, `side`, `sport`, `leg_class`, `entity_key` | str | Identity. `entity_key = game|player_or_line|stat_family` |
| `ask`, `bid`, `width_c`, `mid`, `quote_ts` | num/int | Pre-bet snapshot (immutable) |
| `tip_ts`, `tip_source`, `lead_min`, `tip_backfilled` | int, str, int, bool | F3, F4 |
| `floor_requested`, `rung_target`, `stake_usd` | num | From Blaine's request |
| `v3_action`, `v3_rule`, `v31_action`, `v31_rule`, `flags` | str, str, str, str, [str] | Flags include `S746_BOOSTER90` (class tail-total or alt-spread NO, ask ≥ 0.90, KEEP), `ASK_ONLY`, `HOLD_AUDIT` |
| `record_complete` | bool | F3 |
| `unique_first` | bool | First placement of this (ticker, side). Evidence is computed on these rows only (F7) |
| `y` | 0/1/null | Filled at grading |

Ticket row `cla746.ticket_audit.v1`:

| Field | Meaning |
|---|---|
| `ticket_tag`, `rung_target` | Ticket identity and requested rung |
| `m_max_placeable` | Best multiplier from placeable legs |
| `rung_feasible` | Whether `m_max_placeable` reaches the rung |
| `n_legs`, `exp_miss` (Σ(1 − p_leg)), `p_all` (Π p_leg), `ask_product` | Ticket shape and price |
| `protected_picks` | Always true; asserted on the order payload |
| `skipped_entities_cap`, `skipped_entities_not_placeable` | Entities passed over |
| `placeable` | Ticket status |
| `miss_class` | Set at grading: `CALIBRATED_MISS`, `PHASE`, `NCAAB`, `NOT_PROT`, `PLAYER_NO`, `BOOK`, `PROT96`, `AUDIT_GAP` or `RUNG_FILL` |

## 9. Promotion criteria and multiple-testing ledger

**Ledger, about 120 looks this pass:**

| Pass | Looks |
|---|---:|
| Q1 | 30 |
| Q2 | 19 |
| Q3 | 25 |
| Q4 | 5 |
| Q5 | 2 |
| Q6/Q7 | 10 |
| Q8 | 16 |
| Q9 | 16 |

Running total for the CLA-645 → 675 → 702 → 746 thread: about 520. **0 promotions; no probability offset proposed.**

**F1–F8 are process and safety fixes.** They need Blaine's sign-off, not an alpha test. Before any wiring, a 7-slate shadow on the Dec 27+ window (once grading is unsealed) must show all of the following:

1. Zero placed legs with `record_complete = false`.
2. `rung_feasible = false` on every ticket where `m_max_placeable` < `rung_target`, and no such ticket placed.
3. v3.1 KEEP, ADD_LATE and ASK_ONLY legs within ±2 pp of their `p_leg` on **unique** contracts, game-clustered SE ≤ 1.5.
4. DROP_PROT_BAND (`*PROT` < 96c) unique contracts at least 3 pp below their ask.
5. The F2 port fixes pass probe rows P1–P7 in `CLA-746_scripts/dc_probe_inputs.jsonl`, and the fixture parity check passes with the D17 tolerance.

**`S746_BOOSTER90` (shadow only).** Promotion to a booster preference needs:

- at least 150 unique contracts over at least 15 dates, all after Dec 27;
- forward t ≥ 3.0 against the ask, game-clustered;
- a Brier gain against the ask on at least 70% of dates;
- single-contract paper tests first;
- an untouched holdout.

It is nowhere near that today.

## 10. Impact on each priority

- **Protected star floors.**
  - The 96c band is confirmed on unique, pregame, clean-book contracts. Every under-96c band is −4.5 to −5.8 pp, and 94–95c is not safe.
  - 96c+ is 106/106 on unique contracts, with a 95% lower bound of 97.2% on all phases and 87.8% on the 23 pregame clean-book contracts.
  - If the safest rung is capped, held or under 96c, **switch player** (F2/D10).
- **Right-tail breakouts.** No placed-leg signal. Nothing in v3 or this pass boosts breakout legs.
- **Independent extreme tail-total and spread boosters.**
  - `S746_BOOSTER90` is 33 of 34 unique contracts at 92c. That is suggestive, not significant.
  - Boosters under 90c are only at their ask.
- **Dabble 16-leg accuracy.**
  - No new graded Dabble data (it ends Dec 11, with no book).
  - The port fixes D12 (dedupe) and D13 (exactly 16) protect slip construction.
- **Combo multiplier efficiency.**
  - R5 has the worst log-value drag (−7.9 pp per leg) and is the most efficient rule.
  - Under v3 the ladder is infeasible at 85–90% floors (F1). Blaine has to choose between short, calibrated tickets and long, leaking ones.
- **Pre-bet and post-mortem auditing.**
  - 13% of placed ticket-legs had no ask on record and 21% had no tip.
  - F3 and the `cla746` schema make every loss classifiable. Never use `--skip-audit` on live tickets.

## 11. Limits and traps

- **Phase depends on `in737` `lead_rec`.** It is null for the whole Dec 26 slate, so R0a there reflects the join's coverage, not necessarily the placers. The production fix (F3) is the same either way.
- **Placed records carry no news, sharp-book or re-quote stamps** (CLA-711), so R6, R7, R9 and R10 were not evaluated.
- **The floor proxy is the ticket's minimum ask floored to 5c.** R1b counts are proxies.
- **Ticket P&L "at fair" uses Π ask**, not the RFQ combo price.
- **All windows are pre-Dec 27.** The test window (Dec 17–26) holds 6 of the 7 KEEP slates (4 of the 5 that have 90c+ KEEP legs). The train window is Dec 11 alone. Every KEEP sub-cell has at most 61 games.
- **The desk check traced the Python by hand.** It was not executed.
- **Production line numbers were not re-read this pass.** Port line numbers refer to `CLA-702_scripts/gate702.py` as found on 2026-12-28 at about 09:00 PT.
