# CLA-886: Live and Sharp-Market Integration — follow-through on CLA-796 (Dec 24 "Findings" implementation, pass 3)

**Worker:** Claude Architect, Worker 4 · **Written:** Dec 30, 2026, 02:36–03:15 AM PT · **Status:** research only.

I placed no bets, sent or accepted no RFQs, opened no SQLite database, edited no production file, restarted no daemon, and committed or pushed nothing. Every graded row is for a game on or before Dec 26, 2026 (checked by ticker date token: 0 sealed legs in the panel). The Dec 29 11:53 PM pool was read for **prices only**. The Dec 27+ holdout stays sealed.

**Scope.** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. NCAAB is measured as research and blocked for live tickets. Protected Picks stays on for every Kalshi parlay, `*PROT` is mandatory on every YES player prop, and Dabble slips are exactly 16 legs or no slip. If a safer ceiling rung is capped, the builder switches player; it never steps to a tighter rung.

**What CLA-796 left open.** It concluded that the ticket overstatement is a level effect equal to the half-spread, and gave the rule "ticket joint probability = Π mid, with 1 − 1.15·(1 − ask) only when a leg has no bid". It could not score that rule on placed tickets, because its ledger had no bid (its red-team note 4), and it said nothing about game phase, quote state, steam or news. This pass scores the rule directly and adds the live layer.

**Scripts and data:** `research/claude_architect/reports/CLA-886_scripts/` (start with `README.md`). Python is refused in this runner, so every number below comes from inline jq. The stage in §6 was executed; no Python port was written.

---

## 0. Bottom line

1. **The "ticket haircut" is not a property of tickets. It is a property of which legs are on the ticket and when they were placed.**
   - Placed ticket-legs with an ask (9,481 legs, 232 tickets, Dec 3–26) miss 219 more times than their asks imply (1,374 against 1,155.0; date-clustered z 4.85).
   - All of that excess sits in legs that the standing orders or a start-time check already exclude: sub-96¢ `*PROT` (+95.2), unprotected YES props (+41.9), NCAAB (+31.5), early in-play (+31.3), later in-play (+18.1) and unknown start (+18.4). Those six buckets sum to +236.4.
   - The pregame remainder is at or under its ask: player NO ceilings −7.2 (496 against 503.2) and compliant legs −10.4 (57 against 67.4).
   - Live state (in-play plus unknown start) carries **31%** of the excess on 14% of the legs.
2. **CLA-796's "Π mid" rule has a defect: a junk bid makes the mid meaningless.**
   - Pregame legs quoted wider than 10¢ have a mean mid of 53.2¢ and hit 86.9% (61 unique legs). The mid under-claims them by 33.7 pp.
   - Scored on all 232 tickets with a miss-count score, the raw-mid rule is *worse* than the raw ask (590.4 against 514.4). It wins only after Dec 16, when junk bids became rare.
   - In the Dec 11–26 walk-forward window alone, the raw mid beats the ask at z −2.63 or −3.17, depending on how nine multi-date tickets are dated (§3.2). The full-sample loss is why it is not promoted.
   - **Fix (one a-priori version, shadow):** `p_joint_lo = max(mid, ask − 2.5¢)`. It scores 494.6 on the full sample (z −2.33 against the ask) and is never much worse than either anchor in either half.
3. **On compliant pregame legs the ask does not overstate.**
   - Compliant means 96¢+ `*PROT` YES, tails and moneylines, non-NCAAB, placed before the start. 628 ticket-legs on 84 tickets: 57 misses against 67.4 expected at the ask and 81.2 at the mid.
   - 51 of the 84 compliant remainders were clean. Π ask predicted 42.1, the capped mid 37.6 and the raw mid 35.5.
   - After Dec 16 (530 legs, 7 dates) the count is 57 against 58.4 at the ask (z −0.20). The earlier 98 legs had no miss.
   - **Implementable rule:** report a band, not a point: `[Π p_joint_lo, Π ask]`. The ask side is the better-scoring end on compliant legs so far, but the gap is 5 to 10 misses, so neither end is rejected.
4. **No phase, class or early-live multiplier survives the walk-forward.** Six fitted versions were tried on 172 test tickets over 10 dates.
   - A phase-split haircut on the ask (pregame 1.13, in-play 1.42) does not beat the single global haircut (miss-count z −1.32).
   - Class multipliers on the mid *lose* to the plain mid (z +2.30), even though the in-sample class gaps are large (sub-96¢ `*PROT` 1.37, YES props 1.34, NO ceilings 0.85).
   - An early in-play multiplier on the mid is null (z −1.43).
   - The in-play ask haircut of 1.42 is mostly the wider live book: in-play books average 11.0¢ wide against 4.0¢ pregame, and in-play misses run 0.975 of what the mid implies.
5. **Certification by game phase (the CLA-796 table, split on the repaired clock).**
   - Pregame legs as a whole are certified at their mid: 2,752 unique legs, hit 90.3%, lower bound 0.891 against a mean mid of 0.885 (ask 0.905).
   - 96¢+ `*PROT` YES pregame is **64 of 64**, lower bound 0.956 against a mean mid of 0.949. It is certified at the mid and still 1.8 pp short of its 0.974 ask. About 46 more clean legs would certify it at the ask.
   - The first quarter of a game fails: 204 unique legs on 15 games hit 82.8% against a 91.2¢ ask and an 87.1¢ mid. The lower bound is 0.777.
   - Later in-play legs hit at the ask (90.9% against 91.0¢) on wide books. That is a description, not a licence to place in play.
6. **Steam and news add no reprice.** Against the placement mid, pregame legs with news in flight run +0.7 pp (t 0.19, 138 legs), legs whose Kalshi mid fell 2¢+ in the last hour run −3.4 pp (t −0.46, 27 legs), and the 15 steam-against legs run −14.8 pp (t −1.15). All are too thin or null. They stay re-quote triggers.
7. **Dabble:** same-game leg pairs inside the 32 graded 16-leg slips co-miss at ρ = +0.023 (t 0.49, 425 pairs). Cross-game pairs are at +0.011 (t 0.68, 3,415 pairs). The slip overdispersion of 1.24 is a slate-wide level error, not same-game clustering, so CLA-796's cap of 3 per game has no outcome support and no outcome evidence against it.
8. **Executed deliverable:** `stage_886_live_joint.jq` (schema `cla886.live_joint_leg.v1`). It ran on the Dec 29 11:53 PM pool (242 legs) and on a 17-leg fixture pool where every gate fires as designed. On the real pool it put **all 57 `*PROT` legs on HOLD**, because their injury stamp was 1,411 minutes old.
9. **Verdict: 0 promotions.** One shadow change to CLA-796's engine (the capped mid and the band), one process gate restated (no in-play or unverified-start leg enters a joint line), and three closed families (phase haircut, class multiplier, early-live multiplier).

---

## 1. What earlier passes did and what this one adds

| Earlier brief | Did | This pass |
|---|---|---|
| CLA-796 | Leg-count effect on realized misses, walk-forward global haircut (z −2.97), certification table, Dabble cap; said "use Π mid" | Scores Π mid on placed tickets with the placement bid. Finds the junk-bid defect. Splits the haircut and the certification table by phase |
| CLA-868 | Horizon and phase calibration on tracker legs (no `*PROT`, no in-play quotes); early in-play loss | Nothing repeated. Uses placed legs, ticket-level scores, and `*PROT` |
| CLA-873 | Repaired the placement clock; leg-level phase cells against the gate price | Reuses its clock (`legs873.jsonl`). Adds ticket joint-probability rules, the decomposition and the certification split |
| CLA-737, CLA-741 | One-sided placement books hit near the ask; 96¢+ `*PROT` keeps the ask anchor | Confirms both at ticket level and turns them into one anchor rule |
| CLA-702, CLA-696 | Gate replays: blocked legs hold the ticket shortfall | Agrees. Adds the exact split of the excess by live state and a proper ticket score |

---

## 2. Data

| Input | Rows used | Dates | Use |
|---|---:|---|---|
| `CLA-873_scripts/legs873.jsonl` | 10,953 placed ticket-legs, 277 tickets | Dec 3–26 | Phase (`ph`, `frac`), placement ask and bid, labels, outcome |
| `research/loss_autopsy/legs_all.jsonl` | 9,140 shared rows | Dec 1–26 | Ask cross-check: equal on 9,140 of 9,140 |
| `CLA-055_scripts/legs_graded.jsonl` | 32 slips of exactly 16 legs | Oct 21–Dec 11 | Dabble pair correlation |
| `data/prewarm_pool/latest_pool.json` | 242 legs (NCAAB 135, NBA 81, NHL 16, NCAAF 10) | Generated Dec 29, 11:53 PM PT | Stage run, prices only |

**Panel (`panel886_raw.jsonl`).**
- 9,481 ticket-legs have an ask, on 232 tickets (the other 45 tickets have no stored price). 9,156 of those have a positive bid.
- Phase on legs with an ask: pregame 8,149, in play 991, unknown start 341.
- "Early in play" means placed in the first 20 minutes after the start or in the first 25% of nominal game time.
- Classes follow CLA-796: `PROT_YES` (split at a 96¢ ask into P96 and PLO), `NO_CEIL`, `YES_PROP`, `TAIL` (alt spreads, tail totals, team totals), `ML`.

**Leakage controls.**
- Walk-forward fits use only tickets dated before the test date. The test starts on the 6th date (Dec 11) and covers 10 dates through Dec 26.
- Standard errors are clustered by date for ticket tests and by game for unique-leg tests.
- Unique-leg tables count each contract once per phase, at its earliest placement.
- The two parameter-free rules (raw mid with a 1.15 fallback, capped mid) need no fit, so they are scored on all 232 tickets.

**Coverage.** MLB has no December legs. NCAAF has 13 legs. The panel differs from CLA-796's (251 tickets, 9,779 legs from Dec 1): it starts Dec 3 and adds 341 legs whose ask is only in the CLA-650 join.

---

## 3. Results

### 3.1 The haircut by game phase

h_ask = Σ misses / Σ(1 − ask). h_mid = Σ misses / Σ(1 − mid), on legs with a bid.

| Phase at placement | Legs | Misses | Expected at ask | h_ask | Legs with bid | Expected at mid | h_mid | Mean width |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 9,481 | 1,374 | 1,155.0 | 1.190 | 9,156 | 1,334.4 | 0.996 | 4.7¢ |
| Pregame | 8,149 | 1,151 | 999.9 | 1.151 | 8,004 | 1,141.4 | 0.996 | 4.0¢ |
| In play | 991 | 167 | 117.6 | 1.420 | 987 | 171.3 | 0.975 | 11.0¢ |
| Unknown start | 341 | 56 | 37.6 | 1.491 | 165 | 21.7 | 1.151 | 3.7¢ |

| Finer phase | Legs | Misses | h_ask | h_mid | Mean width |
|---|---:|---:|---:|---:|---:|
| 120+ min before start | 4,487 | 690 | 1.199 | 1.104 | 2.4¢ |
| 30–120 min before | 2,688 | 353 | 1.087 | 0.903 | 4.7¢ |
| 0–30 min before | 974 | 108 | 1.081 | 0.770 | 9.7¢ |
| First 20 min of play | 237 | 46 | 1.724 | 1.278 | 7.9¢ |
| 20–60 min of play | 438 | 69 | 1.602 | 1.091 | 9.2¢ |
| 60+ min of play | 316 | 52 | 1.087 | 0.722 | 15.8¢ |

By share of the game elapsed (in-play legs): under 25% h_ask 1.903 and h_mid 1.283 (321 legs); 25–50% 1.281 and 0.945 (453); 50–75% 1.044 and 0.806 (119); 75%+ 1.212 and 0.591 (98).

**Reading.**
- Pooled, the mid is unbiased on placed ticket-legs (0.996). This is the direct check CLA-796 could not make.
- The pooled figure hides offsetting errors. Pregame h_mid by class: sub-96¢ and 96¢+ `*PROT` together 1.253, YES props 1.266, tails 1.040, NO ceilings 0.845, moneylines 0.625.
- h_mid falls as books widen (0.77 in the last half hour, 0.72 late in games). On a wide book the outcome sits near the ask, not the mid.
- The first quarter of a game is the one state where legs miss more than even the mid implies (h_mid 1.28).

### 3.2 Walk-forward ticket joint-probability rules

172 test tickets, 10 test dates (Dec 11–26), 7,515 legs, 1,060 misses, 1 clean ticket. Leg probabilities are clipped to [0.005, 0.995].

Two scores:
- **Clean log loss**: log loss of the all-hit indicator (CLA-796's score). With 1 clean ticket it mostly rewards predicting fewer clean tickets.
- **Miss-count score** (new): −log of the Poisson-binomial probability of the observed number of misses on the ticket. It uses the whole miss distribution, so it is far less fragile.

| Rule | Σ P(clean) | Clean log loss | z vs ask | Miss-count score | z vs ask | φ |
|---|---:|---:|---:|---:|---:|---:|
| R0 raw ask | 4.018 | 5.061 | — | 385.27 | — | 1.387 |
| R1 global haircut on ask (h 1.12–1.17) | 2.649 | 3.804 | −3.20 | 367.17 | −1.72 | — |
| R2 mid, fitted-haircut fallback | 3.182 | 4.271 | −4.09 | 363.72 | −2.63 | 0.945 |
| R2f mid, fixed 1.15 fallback (CLA-796 as written) | 3.185 | 4.274 | −4.12 | 363.62 | −2.72 | — |
| R3 phase haircut on ask (pre 1.13, live 1.42) | 2.680 | 3.847 | −3.49 | 365.58 | −2.00 | — |
| R4 phase multiplier on mid | 3.623 | 4.555 | −1.94 | 374.93 | −1.21 | — |
| R5 class multiplier on mid (96¢ `*PROT` split) | 3.908 | 4.744 | −0.48 | 390.03 | +0.30 | 1.278 |
| R6 class × phase multiplier on mid | 3.884 | 4.731 | −0.73 | 382.74 | −0.19 | 1.189 |
| R8 early in-play multiplier on mid (fit 1.28) | 3.168 | 4.257 | −4.14 | 362.77 | −2.69 | 0.926 |

Head to head (date-clustered z, negative favours the first rule):
- R3 against R1 (does a phase split help the haircut?): clean log loss +0.76, miss count −1.32. **No.**
- R5 against R2: miss count **+2.30** (better on 2 of 10 dates). R6 against R2: +2.19. **Class multipliers lose.**
- R8 against R2: miss count −1.43, clean log loss −1.13. **Null.**
- R2 against R1: clean log loss +2.22 (the haircut wins), miss count −0.83 (the mid wins). The two scores disagree, so the global haircut and the mid are not separated.

**Strict-dating check (`w1b_wf_rows_lastdate.jsonl`).** Nine tickets span two or three dates. The table above dates a ticket by its first leg. Re-run with every ticket dated by its last leg (so no training ticket holds a test-date leg), the totals barely move, but the date-clustered z values do, because those nine tickets change cluster:

| Rule | Miss-count score | z vs ask (first-leg dating) | z vs ask (last-leg dating) |
|---|---:|---:|---:|
| R1 global haircut | 366.64 | −1.72 | −2.46 |
| R2 mid, fitted fallback | 363.64 | −2.63 | **−3.17** |
| R3 phase haircut | 365.08 | −2.00 | −2.83 |
| R5 class multiplier on mid | 389.06 | +0.30 | +0.28 |
| R9 capped mid (scored on the same window) | 365.53 | — | −3.17 |

- The rankings and every head-to-head verdict are unchanged: R3 against R1 is z −1.39, and R5 against R2 is z +2.38.
- In this Dec 11–26 window the raw mid is slightly better than the capped mid (z +2.34 for capped minus raw). On the full sample the order reverses (§3.3).
- A z that moves from −2.63 to −3.17 when nine tickets change cluster is not a pass of the 3.0 bar. It shows how fragile a 10-cluster z is. The full-sample test in §3.3 is the one that decides the raw mid.

Within-ticket overdispersion at the mid is 0.945. Misses are independent once the level is right, in play as well as pregame:

| In-play share of the ticket | Tickets | Legs (in play) | Misses | Expected at ask | Expected at mid | φ at ask | φ at mid | Clean |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| None | 119 | 4,843 (0) | 682 | 573.0 | 633.9 | 1.337 | 1.007 | 0 |
| Under half | 35 | 2,047 (376) | 266 | 213.1 | 249.7 | 1.462 | 0.717 | 0 |
| Half or more | 18 | 625 (523) | 112 | 88.2 | 96.1 | 1.529 | 1.154 | 1 |

Even all-pregame tickets missed 7.6% more than their mids implied in this window. §3.4 shows where that comes from.

### 3.3 The junk-bid defect and the capped mid

The parameter-free rules scored on all 232 tickets (15 dates, 9,481 legs, 1,374 misses, 1 clean):

| Rule | Σ P(clean) | Clean log loss | Miss-count score | Expected misses | φ |
|---|---:|---:|---:|---:|---:|
| R0 raw ask | 5.826 | 7.664 | 514.36 | 1,155.1 | 1.330 |
| R2f raw mid, 1.15 fallback | 4.679 | 6.456 | **590.44** | 1,376.5 | 2.854 |
| R9 capped mid: max(mid, ask − 2.5¢) | 4.751 | 6.530 | **494.61** | 1,268.3 | — |

- R2f against R0: clean log loss z −5.24, miss count z **+0.78** (worse).
- R9 against R0: miss count z **−2.33**. R9 against R2f: miss count z −1.00, clean log loss z +1.53.

| Half | Tickets | Misses | Expected at ask | Expected at mid | Score: ask | Score: raw mid | Score: capped mid |
|---|---:|---:|---:|---:|---:|---:|---:|
| Before Dec 16 | 84 | 468 | 400.1 | 525.7 | 180.1 | 275.1 | 177.3 |
| Dec 16–26 | 148 | 906 | 755.0 | 850.8 | 334.3 | 315.4 | 317.3 |

**Why the raw mid fails early.** Unique two-sided legs, non-NCAAB, against the placement mid (game-clustered t):

| Phase | Width | Legs | Games | Hit | Mid | Ask | Hit − mid (t) | Hit − ask |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Pregame | ≤ 2¢ | 2,423 | 158 | 87.6 | 86.5 | 87.2 | +1.1 (1.58) | +0.5 |
| Pregame | 3–5¢ | 827 | 104 | 88.4 | 87.4 | 89.3 | +1.0 (1.02) | −0.9 |
| Pregame | 6–10¢ | 234 | 43 | 78.6 | 83.7 | 87.3 | −5.1 (−1.46) | −8.7 |
| Pregame | > 10¢ | 61 | 7 | 86.9 | 53.2 | 91.2 | +33.7 (5.78) | −4.3 |
| In play | ≤ 2¢ | 333 | 34 | 82.0 | 85.1 | 85.7 | −3.1 (−1.03) | −3.7 |
| In play | 3–5¢ | 146 | 28 | 85.6 | 87.0 | 88.9 | −1.4 (−0.43) | −3.3 |
| In play | 6–10¢ | 71 | 19 | 84.5 | 87.7 | 91.3 | −3.1 (−0.87) | −6.7 |
| In play | > 10¢ | 49 | 23 | 81.6 | 62.6 | 91.5 | +19.0 (3.24) | −9.9 |

- A bid more than 10¢ under the ask is not a market. The mid there is an average of a price and a placeholder.
- Tight pregame legs (5¢ or less, 3,250 unique legs) hit about 1 pp above their mid and within 1 pp of their ask.
- 6–10¢ pregame legs are the weak cell: 5.1 pp under the mid and 8.7 pp under the ask. Most are sub-96¢ `*PROT`.
- The 2.5¢ cap was chosen before scoring, as half of CLA-796's 5¢ wide-quote threshold. It counts as one tested version.

### 3.4 Where the excess sits (live-state decomposition)

Each ticket-leg with an ask goes to the first bucket it matches, top to bottom. Excess = misses − Σ(1 − ask). z is date-clustered.

| Bucket | Legs | Tickets | Misses | Expected at ask | Excess | h_ask | z | Expected at mid (legs with bid) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 Unknown start | 341 | 16 | 56 | 37.6 | +18.4 | 1.491 | 5.65 | 21.7 |
| 2 Early in play | 321 | 33 | 66 | 34.7 | +31.3 | 1.903 | 2.94 | 51.5 |
| 3 Later in play | 670 | 39 | 101 | 82.9 | +18.1 | 1.218 | 2.56 | 119.9 |
| 4 Pregame NCAAB | 1,006 | 87 | 170 | 138.5 | +31.5 | 1.228 | 1.26 | 160.0 |
| 5 Pregame `*PROT` YES under 96¢ | 1,541 | 71 | 261 | 165.8 | **+95.2** | 1.575 | 12.54 | 192.2 |
| 6 Pregame unprotected YES prop | 864 | 101 | 167 | 125.1 | +41.9 | 1.335 | 1.55 | 131.1 |
| 7 Pregame player NO ceiling | 4,110 | 187 | 496 | 503.2 | −7.2 | 0.986 | −0.19 | 579.7 |
| 8 Pregame compliant, wide or no bid | 108 | 29 | 2 | 7.2 | −5.2 | 0.279 | −3.11 | 12.5 |
| 9 Pregame compliant, tight | 520 | 78 | 55 | 60.2 | −5.2 | 0.913 | −0.51 | 66.0 |
| **All** | **9,481** | **232** | **1,374** | **1,155.0** | **+219.0** | **1.190** | **4.85** | **1,334.4** |

- Buckets 1–6 hold +236.4 of the +219.0. Buckets 7–9 hold −17.6.
- Buckets 1–3 (live state) hold +67.9, which is 31% of the total, on 1,332 legs.
- Sub-96¢ `*PROT` alone is 43% of the excess, and its misses are 32% above even the mid (254 against 192.2 on legs with a bid). The mid does not rescue that class.
- NO ceilings hit at their ask. The mid over-predicts their misses by 84. They stay banned by the standing order regardless; this only explains why class multipliers on the mid do not transfer.

**Compliant pregame legs (buckets 8 and 9) by type:**

| Type | Legs | Misses | Expected at ask | z |
|---|---:|---:|---:|---:|
| `*PROT` YES 96¢+ | 216 | 0 | 5.4 | — |
| Tail total NO | 155 | 9 | 19.9 | −3.63 |
| Alt spread NO | 165 | 30 | 24.6 | +0.57 |
| Team total floor YES | 64 | 10 | 10.3 | −0.08 |
| Spread YES | 6 | 2 | 1.4 | +1.00 |
| Moneyline | 22 | 6 | 5.9 | — |
| **All compliant** | **628** | **57** | **67.4** | — |

By ask band: under 85¢ 38 against 35.0; 85–90¢ 17 against 20.4; 90–96¢ 2 against 6.7; 96¢+ 0 against 5.4.

Ticket score on the compliant remainder (84 tickets, 51 clean remainders):

| Rule | Σ P(clean) | Clean log loss | Miss-count score | Expected misses | φ |
|---|---:|---:|---:|---:|---:|
| Raw ask | 42.06 | 37.87 | 75.23 | 67.4 | 0.993 |
| Raw mid | 35.50 | 51.40 | 88.51 | 81.2 | 1.117 |
| Capped mid | 37.64 | 43.60 | 80.81 | 75.7 | — |

The mid against the ask: miss-count z +1.58. The capped mid against the ask: z +2.31. Neither reaches 3, and the direction favours the ask.

**What this changes in CLA-796.** Its example tickets showed Π ask overstating Π mid by 8.6–8.7%. On compliant legs that gap has not shown up in outcomes: the ask end of the band has been the accurate one so far. The ticket line should therefore show both ends.

### 3.5 Certification by game phase

Unique placed legs, non-NCAAB, ask 85¢+, known phase (3,208). Lower bound = one-sided 95% Wilson on n / deff, with deff = max(observed game design effect, sport deff from CLA-780, 1).

| Cell | n | Games | Ask | Mid | Hit | deff | n_eff | Lower bound | LB − ask | LB − mid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Pregame, all | 2,752 | 138 | 0.905 | 0.885 | 0.903 | 1.39 | 1,982 | 0.891 | −1.4 pp | **+0.6** |
| Early in play, all | 204 | 15 | 0.912 | 0.871 | 0.828 | 1.16 | 177 | 0.777 | **−13.5** | −9.4 |
| Later in play, all | 252 | 39 | 0.910 | 0.863 | 0.909 | 1.25 | 202 | 0.870 | −4.0 | +0.7 |
| `*PROT` 96¢+, pregame | 64 | 26 | 0.974 | 0.949 | 1.000 | 1.09 | 59 | 0.956 | −1.8 | **+0.7** |
| `*PROT` 96¢+, early in play | 15 | 3 | 0.987 | 0.964 | 1.000 | 1.16 | 13 | 0.827 | −16.0 | −13.7 |
| `*PROT` 96¢+, later in play | 22 | 4 | 0.982 | 0.910 | 1.000 | 1.15 | 19 | 0.876 | −10.6 | −3.4 |
| `*PROT` under 96¢, pregame | 435 | 39 | 0.900 | 0.878 | 0.846 | 1.16 | 375 | 0.813 | −8.7 | −6.5 |
| `*PROT` under 96¢, early in play | 66 | 8 | 0.903 | 0.879 | 0.773 | 1.11 | 59 | 0.672 | **−23.1** | −20.7 |
| Tail, pregame | 126 | 34 | 0.888 | 0.862 | 0.921 | 1.45 | 87 | 0.859 | −2.9 | −0.3 |
| Tail, early in play | 20 | 4 | 0.874 | 0.849 | 0.850 | 1.17 | 17 | 0.662 | −21.2 | −18.7 |
| Tail, later in play | 64 | 24 | 0.898 | 0.791 | 0.906 | 1.72 | 37 | 0.798 | −10.0 | +0.7 |
| NO ceiling, pregame | 1,719 | 135 | 0.906 | 0.885 | 0.916 | 1.38 | 1,247 | 0.902 | −0.4 | +1.7 |
| NO ceiling, early in play | 101 | 11 | 0.915 | 0.855 | 0.832 | 1.30 | 78 | 0.751 | −16.4 | −10.4 |
| YES prop, pregame | 408 | 64 | 0.898 | 0.889 | 0.890 | 1.14 | 358 | 0.859 | −3.9 | −3.0 |
| YES prop, later in play | 66 | 15 | 0.900 | 0.887 | 0.848 | 1.12 | 59 | 0.757 | −14.3 | −13.0 |

**How to read it.**
- **`CERT_AT_MID`** (lower bound ≥ mean mid): pregame as a whole, pregame NO ceilings, pregame 96¢+ `*PROT`, later in-play as a whole.
- **No cell is certified at its ask.** Pregame NO ceilings are 0.4 pp short and pregame 96¢+ `*PROT` 1.8 pp short.
- **96¢+ `*PROT`, pregame:** to certify at a 0.974 ask with no miss, n_eff must reach 0.974 × 2.706 / 0.026 ≈ 101. It is 59 now, so about 46 more clean legs. CLA-796's pooled count (93 of 93 from Sep 23, any phase, n_eff 83, target 106) is a different panel; both say the same thing.
- **Early in play fails.** On n_eff 177 the hit rate is 8.4 pp under the ask (about z −3.0) and 4.3 pp under the mid (about z −1.5). In-play 96¢+ `*PROT` is 37 of 37 but from one date, so it proves nothing (lower bounds 0.83–0.88).
- The bound is an evidence measure. It labels cells; it does not change `p_joint`.

### 3.6 Steam, tape age and news against the placement mid

Unique pregame legs with a bid, non-NCAAB. Hit − mid, game-clustered t.

| Condition | Legs | Games | Hit | Mid | Hit − mid (t) |
|---|---:|---:|---:|---:|---:|
| Kalshi mid down 2¢+ in the last 60 min | 27 | 20 | 81.5 | 84.9 | −3.4 (−0.46) |
| Down under 2¢ | 346 | 100 | 85.0 | 86.3 | −1.3 (−0.58) |
| Flat | 885 | 110 | 88.8 | 86.1 | +2.7 (2.54) |
| Up under 2¢ | 414 | 93 | 88.2 | 86.5 | +1.6 (0.98) |
| Up 2¢+ | 35 | 18 | 88.6 | 85.6 | +3.0 (0.61) |
| No path (all `*PROT`) | 1,838 | 125 | 86.7 | 85.7 | +1.0 (0.83) |
| `STEAM_AGAINST` label | 15 | 10 | 66.7 | 81.4 | −14.8 (−1.15) |
| `STEAM_FOR` label | 22 | 13 | 90.9 | 86.3 | +4.6 (0.66) |
| `NEWS_IN_FLIGHT` label | 138 | 16 | 87.0 | 86.2 | +0.7 (0.19) |
| Stale tracker quote label | 649 | 98 | 88.6 | 86.2 | +2.4 (1.87) |
| No label | 2,776 | 162 | 87.0 | 85.9 | +1.1 (1.26) |

- The direction is ordered (down-moves below the mid, flat and up-moves above), but no cell with a negative gap is beyond |t| 1.2. Down-moves of 2¢+ are 27 legs.
- News in flight is null on 138 legs.
- In play, legs whose tracker tape was over 60 minutes old run −8.2 pp against the mid (t −2.68, 109 legs, 16 games). This is the same data as CLA-873's lead S873-1 on a different price basis, so it is a consistency check, not a replication.
- Every `*PROT` leg has no steam input. The steam fields in this panel are Kalshi's own mid path, not a sharp book. The sharp-book evidence is in CLA-869, CLA-872 and CLA-875 and is not re-tested here.

**Consequence.** Steam and news gate by forcing a re-read of the quote. They never move `p_joint` by an offset, and they never boost a leg.

### 3.7 Dabble 16-leg slips

32 graded slips of exactly 16 legs (Oct 21–Dec 11). Pair statistic: standardized residual product against Dabble's own p, slip-clustered.

| Pair type | Pairs | ρ | t |
|---|---:|---:|---:|
| Same game | 425 | +0.023 | 0.49 |
| Cross game | 3,415 | +0.011 | 0.68 |

- A common ρ of about 0.012 across 16 legs gives φ ≈ 1 + 15 × 0.012 = 1.18, close to CLA-796's 1.24. The slip overdispersion is a slate-level error in the engine's level, in line with CLA-879.
- Same-game pairs are not measurably worse than cross-game pairs. The cap of 3 per game stays a structural guard with no outcome support either way.
- There is no timed Dabble data, so nothing here tests in-play or steam on Dabble. The live rules for Dabble in §5 are process rules.

### 3.8 Stage run on the Dec 29 11:53 PM pool (prices only)

`shadow886_pool_d29_2353.jsonl`, 242 legs, leads of 517 to 1,157 minutes (an overnight build for the Dec 30 slate).

| Class | Legs | PASS | WARN | HOLD | BLOCK |
|---|---:|---:|---:|---:|---:|
| `*PROT` YES 96¢+ | 3 | 0 | 0 | 3 | 0 |
| `*PROT` YES under 96¢ | 54 | 0 | 0 | 54 | 0 |
| Tail | 174 | 49 | 0 | 0 | 125 |
| Moneyline | 11 | 1 | 0 | 0 | 10 |

- **Every `*PROT` leg is on HOLD for a stale injury stamp.** All 57 carry `injury_fetched_at` 1,411 minutes before the pool was generated. 56 say "Not listed" and 1 has no status. The stamp is the forecast file's, not a fresh read.
- BLOCK is 135 NCAAB legs (3 of them already in play).
- Books: 217 tight (5¢ or less), 25 at 6–10¢, none wider. 9 of the 6–10¢ books are `*PROT` (switch player).
- Only 3 of 57 `*PROT` legs are at 96¢+, consistent with CLA-880's flat 9–10% share.
- No start-time conflicts. Sharp age is not trusted on 154 legs (the pool's `sharp_age_min` is the cache file age). Steam is not evaluated on any leg, because the pool carries no earlier mid.

**Ticket band on these prices** (an illustration, not a recommendation; no bet was placed): the six best PASS legs, one per game (five NBA alt-spread NO legs at 98¢ over 97¢, one NCAAF team total at 99¢ over 98¢): Π capped mid **0.868**, Π ask **0.895**. The band is 3.1% wide.

---

## 4. The live layer: features, thresholds and timing

### 4.1 Per-leg fields (schema `cla886.live_joint_leg.v1`)

| Field | Definition | Threshold or rule |
|---|---|---|
| `width_c` | round(100 × (ask − bid)), integer cents; null with no bid | Integer cents avoid the float trap at exact 5¢ |
| `book` | `NO_BID`; `JUNK_BID` if width > 10¢; `WIDE` if 6–10¢; else `TIGHT` | §3.3 |
| `mid` | (ask + bid) / 2, 4 dp; null with no bid | Telemetry |
| `p_joint_lo` | max(mid, ask − 2.5¢) with a bid; 1 − 1.15 × (1 − ask) without | Replaces CLA-796's `p_leg` in ticket math |
| `p_joint_hi` | ask | Upper end of the band |
| `lead_min` | floor((trusted start − now) / 60); trusted start = earliest of `start_utc`, `game_tip_utc`, `sharp_commence_utc` | `occurrence_utc` is never used (the +3 h trap) |
| `phase886` | `UNK` if `start_source` is not the Odds API commence time or the ESPN schedule; `LIVE` if the pool says live or lead < 1 min; else `PRE` | Fail closed |
| `start_conflict` | start sources differ by more than 30 min | WARN |
| `inj_age_min` | now − `injury_fetched_at`, minutes | Player legs only |
| `steam_hc` | (mid − `prev_mid`) in half-cents, from a 60-minute-old snapshot joined upstream | Null means not evaluated |
| `cls` | `P96`, `PLO`, `TAIL`, `ML`, `NO_CEIL`, `YES_PROP`. `*PROT` is detected on the series suffix plus `protected` plus YES side | Avoids the player-name trap |

### 4.2 Gates (first match by severity sets the action)

| Flag | Fires when | Action | Evidence |
|---|---|---|---|
| `BLOCK_LIVE` | `phase886` = LIVE | BLOCK | Early in play: lower bound 0.777 against a 0.871 mid; +49.4 excess misses in play |
| `BLOCK_START_UNVERIFIED` | `phase886` = UNK | BLOCK | Unknown start: h_ask 1.49, z 5.65 |
| `BLOCK_INJ_OUT` | status Out or Doubtful | BLOCK | Standing injury check |
| `BLOCK_NCAAB_LIVE`, `BLOCK_UNPROT_YES_PROP`, `BLOCK_PLAYER_NO` | Standing orders | BLOCK | +31.5 and +41.9 excess; NO ceilings banned by order |
| `HOLD_INJ_STALE` | player leg, stamp missing or older than 360 min | HOLD until re-fetched | All 57 `*PROT` legs in §3.8; CLA-871 found the 6 h rule passed 2 Out players on Dec 29, so the submit check below is tighter |
| `HOLD_INJ_QUESTIONABLE` | Questionable, day-to-day or game-time | HOLD | Process rule |
| `HOLD_JUNK_BID` | no bid, or width > 10¢ | HOLD until a real bid appears | Mid meaningless; hit 4.3 pp under the ask |
| `HOLD_REQUOTE_STEAM_DN` | `steam_hc` ≤ −4 (mid down 2¢+ in 60 min) | HOLD: re-read, then price at the new quote | §3.6 direction, null size; CLA-877 threshold |
| `WARN_SWAP_PLAYER_WIDE_PROT` | `*PROT` at 6–10¢ wide | WARN: switch player, never a tighter rung | 6–10¢ pregame −8.7 pp against the ask |
| `WARN_WIDE_6_10` | other legs at 6–10¢ | WARN | Same |
| `WARN_PROT_BELOW_96` | `*PROT` ask under 96¢ | WARN (CLA-796 flag kept) | +95.2 excess, z 12.5 |
| `WARN_START_CONFLICT` | start sources disagree | WARN | CLA-700, CLA-704 |
| `INFO_SHARP_AGE_UNTRUSTED`, `INFO_STEAM_NOT_EVALUATED` | sharp price present; no earlier mid | Telemetry | CLA-635, CLA-801 |

There is **no boost** flag. Nothing in §3 supports raising a leg above its ask or ranking it up on steam or news.

### 4.3 Ticket line (schema `cla886.live_joint_ticket.v1`)

```python
def ticket_886(legs, now, pool_generated):
    if any(l.action == "BLOCK" for l in legs): return verdict("BLOCK")
    if any(l.action == "HOLD" for l in legs):  return verdict("HOLD_REQUOTE")
    if minutes(now - pool_generated) > 20:     return verdict("HOLD_POOL_STALE")   # re-run the pool
    p_lo = prod(l.p_joint_lo for l in legs)      # capped mid
    p_hi = prod(l.ask for l in legs)             # ask
    return {
        "p_joint_lo": p_lo, "p_joint_hi": p_hi, "band_ratio": p_hi / p_lo,
        "n_legs": len(legs), "n_games": n_games(legs),
        "min_lead_min": min(l.lead_min for l in legs),
        "max_inj_age_min": max(l.inj_age_min for l in player_legs(legs)),
        "n_cert_at_mid": count(l for l in legs if cert_state(l) == "CERT_AT_MID"),
        "verdict": "WARN" if any(l.action == "WARN" for l in legs) else "PASS",
    }
```

- Sizing and rung choice must use `p_joint_lo`. `p_joint_hi` is shown so the reader sees how much of the band the price itself explains.
- A ticket with any in-play leg gets no joint line at all. φ on in-play-majority tickets is 1.15 on 18 tickets, which is too thin to price.
- `cert_state` comes from the §3.5 table by class and phase: `CERT_AT_ASK`, `CERT_AT_MID` or `UNPROVEN`. It is a label with no sizing effect.

### 4.4 Timing and staleness (all Pacific Time)

| Step | When | Check | Source |
|---|---|---|---|
| Screen | Any time from the night before | Informational only; no joint line is final | Mids are calibrated at every pregame horizon (CLA-868) |
| Injury read | NBA after the afternoon report; NHL goalies about 2:30 PM | Player legs need a stamp no older than 360 min to leave HOLD | §3.8 |
| Build | 8 h to 30 min before the earliest start on the ticket | Pool no older than 20 min; every leg `PRE` on the trusted clock; no junk bid | CLA-679 window; CLA-801 (18% of 96¢ anchors fail within 20 min) |
| Steam poll | Each Odds API cycle (5 min) and each pool rebuild | Compare with the snapshot 60 min earlier; a 2¢+ drop holds the leg for a re-read. `last_update` is a poll stamp, so book age is measured snapshot to snapshot | CLA-880 price watch; source-status note |
| Submit | Within 60 s of the last quote read | Recompute `phase886` and `book` on the fresh quote; player legs need an injury stamp no older than 60 min; rebuild if `p_joint_lo` fell more than 2% since the build | Submit quote binds (CLA-778) |
| After placement | Next morning | Post-mortem by the §3.4 buckets; update the §3.5 table weekly | §7 |

Dabble: finalize after the goalie and injury reports, with every game starting at least 15 minutes after finalization (CLA-778). Rank on Dabble's own no-vig p. A slip is exactly 16 legs or it is not built. Dabble has no bid, so the capped-mid rule does not apply there.

---

## 5. Impact on winning each parlay leg

| Area | What this pass changes | Evidence |
|---|---|---|
| Protected star floors | 96¢+ pregame is the only `*PROT` cell certified at its mid (64 of 64). Sub-96¢ misses 32% more than even the mid implies. Wide `*PROT` books mean switch player. A stale injury stamp holds the leg | §3.4, §3.5, §3.8 |
| Right-tail breakouts | Not addressed by these Findings. Player NO ceilings stay banned; they hit at their ask pregame (496 against 503.2) and 8.3 pp under it early in play | §3.4, §3.5 |
| Extreme tail-total and spread boosters | Tail-total NO legs miss 9 against 19.9 expected at the ask (z −3.63, 155 ticket-legs, post hoc, shadow lead only). Alt-spread NO is at its ask (30 against 24.6). Junk-bid tails wait for a real bid | §3.4 |
| Dabble 16-leg accuracy | Same-game co-miss is null (ρ 0.023). The overdispersion is slate-wide. Game cap unchanged | §3.7 |
| Combo multiplier efficiency | Ticket math shows a band. On compliant pregame legs Π ask has not overstated (51 clean remainders against 42.1 predicted), so the 8.6% haircut CLA-796 showed on its examples is the conservative end, not the expected one | §3.4 |
| Pre-bet audit | 14 flags, one action per leg, a ticket verdict, and a 20-minute pool-age rule. Executed on a real pool and 17 fixtures | §3.8, §6 |
| Post-mortem | A fixed nine-bucket split of excess misses by live state and compliance | §3.4 |

---

## 6. Prototype and tests

**Stage:** `stage_886_live_joint.jq`. Input: a pool file with `generated_pt` and `legs[]` in the production pool's shape, optionally with `prev_mid` per leg. Output: one `cla886.live_joint_leg.v1` row per leg. It reads only the fields named in §4.1 and makes no network call.

**Fixtures** (`fixture_pool886.json` → `fixture_expected886.jsonl`, executed; synthetic legs, no real market):

| Fixture | Expected | Got |
|---|---|---|
| FX01 96¢+ `*PROT`, tight, injury stamp 30 min old | PASS, `p_joint_lo` 0.96 | Same |
| FX02 96¢+ `*PROT`, stamp 2,018 min old | HOLD_INJ_STALE | Same |
| FX03 `*PROT` 94¢ over 87¢ | WARN: below 96 and switch player; `p_joint_lo` 0.915 (cap binds over mid 0.905) | Same |
| FX04 tail 92¢ over 15¢ | HOLD_JUNK_BID; `p_joint_lo` 0.895, not the 0.535 mid | Same |
| FX05 tail with no bid | HOLD_JUNK_BID; 1 − 1.15 × 0.07 = 0.9195 | Same |
| FX06 pool phase live | BLOCK_LIVE | Same |
| FX07 pool says pregame, start 30 min ago | BLOCK_LIVE (lead −30) | Same |
| FX08 start only from `occurrence_utc`, no source | BLOCK_START_UNVERIFIED | Same |
| FX09 status Out | BLOCK_INJ_OUT | Same |
| FX10 status Questionable | HOLD_INJ_QUESTIONABLE | Same |
| FX11 mid 0.955 after 0.98 an hour earlier | HOLD_REQUOTE_STEAM_DN (−5 half-cents) | Same |
| FX12 player NO ceiling | BLOCK_PLAYER_NO | Same |
| FX13 unprotected YES prop | BLOCK_UNPROT_YES_PROP | Same |
| FX14 NCAAB tail | BLOCK_NCAAB_LIVE | Same |
| FX15 start sources 70 min apart | WARN_START_CONFLICT; lead from the earlier one (300) | Same |
| FX16 unprotected YES prop on a player whose name contains "Protas" | Classed YES_PROP, BLOCK | Same |
| FX17 tail 98¢ over 97¢, clean | PASS, 0.975 | Same |

**Not built:** a Python port, and the ticket function of §4.3 as code (its arithmetic was run inline for §3.8). Stage code that joins `prev_mid` is CLA-880's `stage_k60_pool_v2.jq`; it was not re-run here.

---

## 7. Promotion criteria (all required, plus Blaine's sign-off before anything reaches live code, parlays or Dabble slips)

1. **Capped-mid band in ticket math.**
   - On at least 10 new forward dates and 150 tickets, the miss-count score of `p_joint_lo` must beat the raw ask at date-clustered t ≥ 3.0, and must not lose to the raw mid.
   - Today: z −2.33 against the ask on 15 dates, z −1.00 against the raw mid. **Shadow only.**
   - On compliant-only tickets, record both ends. If Π ask keeps scoring better than `p_joint_lo` at t ≥ 3.0 over 150 compliant tickets, the guard switches to the ask for compliant legs. Today: z +2.31 on 84 ticket remainders.
2. **`BLOCK_LIVE` and `BLOCK_START_UNVERIFIED`** are process rules under the standing order to prefer pregame tickets. Relaxing either needs a later-in-play cell with a lower bound at or above its ask on at least 5 forward dates. Today the best is 4.0 pp short.
3. **`CERT_AT_ASK` for pregame 96¢+ `*PROT`** needs n_eff ≥ 101 with no miss, or the Wilson bound at or above the mean ask. Today n_eff is 59 and the bound is 0.956. A label only.
4. **Any steam or news reprice** needs a forward cell at game-clustered t ≥ 3.0 with at least 150 legs. Today the largest negative cell is 15 legs at t −1.15.
5. **Tail-total NO lead** (9 misses against 19.9, post hoc): pre-register as a single forward test on tail-total NO legs at 85¢+, pregame, non-NCAAB, tight book. Paper only.
6. **Closed, do not re-test without new data:** phase-split haircut, class multiplier on the mid, class × phase multiplier, early in-play multiplier, phase multiplier on the mid.
7. Every forward test is clustered (date for tickets, game for legs), counted in the ledger, and scored on games after Dec 26 only when the holdout is opened once for the final check.

---

## 8. Multiple-testing ledger entry

```json
{"id":"CLA-886","date":"2026-12-30","family":"findings_2026-12-24_impl_pass3_live_layer_on_cla796",
 "versions_walk_forward":7,
 "versions_detail":{"R1_global_h":1,"R2_mid_fitted_fallback":1,"R3_phase_h":1,"R4_phase_mult_mid":1,"R5_class_mult_mid":1,"R6_class_phase_mult_mid":1,"R8_early_live_mult_mid":1},
 "versions_parameter_free_full_sample":2,
 "parameter_free_detail":{"R2f_mid_1.15_fallback":1,"R9_capped_mid_2.5c":1},
 "descriptive_only":{"phase_h_cells":13,"class_phase_cells":15,"width_cells":8,"steam_news_age_cells":18,"excess_buckets":9,"compliant_cells":14,"cert_cells":40,"dabble_pair":2,"pool_shadow":1},
 "best_forward":{"what":"R9 capped mid vs raw ask, miss-count score, 232 tickets","z":-2.33},
 "worst":{"what":"R5 class multiplier vs plain mid","z":2.30},
 "promotions":0,
 "status":"shadow: capped-mid band, live joint stage; closed: phase haircut, class multiplier, early-live multiplier; lead: tail-total NO pregame (post hoc)"}
```

With CLA-780's 34 and CLA-796's 3, the Dec 24 Findings family stands at 46 walk-forward or scored versions. Nothing clears a corrected bar.

---

## 9. Red-team notes (Maya) and limits

1. **Same December data as the siblings.** No new graded games exist, because the Dec 27+ holdout is sealed. Every result here is a new cut of Dec 3–26 placed legs, not a forward replication. The in-play cells overlap CLA-868, CLA-873 and CLA-875.
2. **Where the bid comes from.** `b` is the bid stored with each placed leg in the CLA-650 join. I did not trace it to the placer's own write, so "placement mid" may be a pool-screen quote some minutes before the order on part of the panel.
3. **The 2.5¢ cap is one a-priori choice.** It was not tuned, but it was also not tested against other caps. Its z of −2.33 rests on 15 date clusters and is driven by the first half, where junk bids were common.
4. **Ten date clusters.** The walk-forward z values (−4.09, −2.63, +2.30) come from 10 dates. With 9 degrees of freedom, |z| 2.3 is about p 0.05.
5. **One clean ticket.** Clean log loss is close to uninformative here, which is why the miss-count score was added. The miss-count score assumes independent legs; φ at the mid is 0.945, so that holds on this panel.
6. **Multi-date tickets.** 9 of 232 tickets span two or three dates and are dated by their first leg in the main tables. For the Dec 25 test date, those 9 tickets (first-dated Dec 23) are in the training set and contain Dec 25 legs. The strict re-run in §3.2 removes that overlap: scores move by under 0.6 points, but the mid-against-ask z moves from −2.63 to −3.17. I report both and treat neither as a pass.
7. **Compliant remainder is a subset of tickets that were built for other reasons.** 216 of its 628 legs are 96¢+ `*PROT` from 4 dates. The "ask does not overstate" result is 57 misses on 530 legs after Dec 16 and no miss on 98 legs before; it is not a certified edge.
8. **Tail-total NO at z −3.63 is post hoc.** It is one of 13 compliant cells looked at, on 7 dates, with reused legs across tickets. It is listed as a lead only.
9. **Bucket order matters in §3.4.** A leg that is both in play and sub-96¢ `*PROT` counts as in play. A different order moves excess between buckets 2–3 and 5 but leaves the split between buckets 1–6 and 7–9 unchanged.
10. **Steam here is Kalshi's own path.** No Odds API book series was joined in this pass. `*PROT` legs have no steam input at all.
11. **Stage limits.** The 360-minute injury threshold is taken from the existing rule, not fitted. The stage trusts the pool's `start_source` labels. It has no Python port and no unit-test file beyond the 17 executed fixtures.
12. **Dabble pairs** use 32 slips ending Dec 11. A same-game ρ of 0.023 with t 0.49 cannot exclude a ρ of about 0.10.

---

## 10. Files

`research/claude_architect/reports/CLA-886_scripts/`:
- `README.md`: inputs, programs, check values
- `panel886_raw.jsonl`: 10,953 placed ticket-legs with ask, bid, class, phase, labels, outcome
- `q1_h_by_phase.json`: §3.1
- `w1_wf_rows.jsonl`, `w2_wf_rows.jsonl`: §3.2 per-ticket scores
- `w1b_wf_rows_lastdate.jsonl`: §3.2 strict-dating check
- `w3_full_rows.jsonl`: §3.3 and the compliant remainder
- `q3_live_cert.json`: §3.5
- `q4_mid_resid_width_steam_news.json`: §3.3 width table and §3.6
- `q5_excess_by_live_bucket.json`: §3.4
- `q6_dabble_pair_rho.json`: §3.7
- `stage_886_live_joint.jq`, `fixture_pool886.json`, `fixture_expected886.jsonl`: §6
- `shadow886_pool_d29_2353.jsonl`: §3.8
- `multiple_testing_ledger.jsonl`: §8
