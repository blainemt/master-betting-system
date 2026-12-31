# CLA-838 — Failure-mode and post-mortem review: follow-through on CLA-794 (Dec 28 9:00 AM "Top bets prep" shortlist gates, pass 3)

**Executive summary**
1. **Ticket post-mortem (251 clean settled Kalshi combos, Dec 1–26, 9,775 ticket-legs; 3 tickets that also hold sealed legs are dropped):** 2 leg-graded wins against 8.10 expected at the asks (Poisson P 0.013), the same figure CLA-840 found independently. Every ticket with more than 10 legs lost: **0 of 239**, against 3.82 expected (Poisson P 0.022). Their legs missed 1,377 times against 1,199 expected (+14.9%), and misses ran above expectation in all four date folds. **Ticket length is the biggest failure mode, and no leg gate fixes it.**
2. **The gate is right where it blocks:** blocked tiers hold 97.7% of ticket-leg misses but 92.8% of ticket-legs. Pregame unique legs miss 4.5% in the pass tiers and 14.1% in the blocked tiers. 230 of the 249 clean losing tickets lost only on legs the v2 gate blocks. All 19 clean one-miss near-misses died on a blocked-tier leg.
3. **Two-sided cost:** both clean winning tickets were built entirely from gate-blocked legs (unprotected YES floors and NO ceilings). The pass tier is also thin: 0–70 unique pregame pass legs per date, against 800–1,582 ticket-legs used. Swapping blocked legs for pass legs (CF1 on 108 clean Dec 21–26 tickets: 8.7 expected wins against 1 actual and 3.0 at the asks) cannot be built from the legs that existed. It is an upper bound, not a plan.
4. **The gate's false passes are a spread-NO and in-play problem.** Of 18 unique pass-tier misses, 11 are spread NO and 7 are in-play; none is `*PROT`. Pregame non-spread pass legs hit **0.984 against a 0.933 ask (n 182, 56 games, +5.0 pp, z 3.38)**, positive in all four folds. Pregame spread-NO pass legs hit 0.873 against 0.890 (n 63, −1.7 pp).
5. **Wave duplicates:** 163 missed legs that sat on 3 or more tickets caused 766 of the 1,396 ticket-leg misses (55%). A single 90c `*PROT` rebound leg sank four D25 rungs (50x to 1000x), and one 90c steals NO ceiling sank three D25 wave tickets.
6. **Defect in the CLA-794 prototype:** it assigns the 98c+ filler tier F *before* checking blocks, the reverse of the source report's Stage 1. On the Dec 29 23:53 PT pool, **68 of its 79 F legs are blocked legs (64 NCAAB)**. The v3 prototype (`cla838_gate_shadow_v3.py`, executed, tests pass) fixes this, adds an in-play block, a spread-NO shadow tier and a ticket lint.
7. **Measured progress toward the target:** pregame non-spread pass legs ran at 98.4% (n 182), against 86.4% for all pregame placed legs (n 4,527). That clears 75% main-line accuracy at the leg level. Ticket conversion is 0.8% (2/251, leg-graded). On tonight's pool, the most a gate-only ticket can hold is 16 legs at 2.41x, with P(all) 0.33 at the mid. Nothing here clears forward t ≥ 3, so everything is shadow only.

**Research only.** Nothing was placed. No RFQ was created, no message sent, no SQLite database opened, no production file edited, no daemon touched, and no git command that changes state was run. The CLAUDE.md hard override (Dec 27, 12:36 PM PT) is in force. **Holdout:** no result for a game dated Dec 27 or later was opened. Every graded row is filtered by the ticker game token (`26DEC27`–`26DEC31` excluded) and by date ≤ Dec 26. The Dec 29–30 pool is used for prices only. Session: Dec 30 2026, 3:09 AM PT onward. `python3` ran in this runner; every number comes from the executed scripts in `research/claude_architect/reports/CLA-838_scripts/`.

---

## 0. What this pass adds, and what it reuses

- **Earlier CLA-838 attempts.** Three runs (Dec 29, 23:28–23:39 PT) stopped on a provider lockout without writing a report. They left `CLA-838_scripts/tl838.jsonl`: 9,786 ticket-legs from `CLA-758_scripts/legs758.jsonl`, with CLA-794 v1 (`t1/e1`) and v2 (`t2/e2`) tiers. They also left `t838.jsonl`, a 254-row ticket table. I **verified** `tl838` against CLA-794 before using it. The counts match CLA-794 §2 exactly: X_PROT96 589 pregame + 50 in-play = 639, X_CEIL 2,240 + 212 = 2,452, NCAAB 587 + 47 = 634. There are 5,029 unique legs, and no sealed token is present.
- **CLA-794 (pass 3 of the shortlist validation)** graded legs. **This pass grades tickets.** It adds miss attribution, two-sided counterfactuals, a constructive gate-only ticket replay, wave-duplicate exposure, fold checks on three fix candidates, an executed prototype with defects fixed, and a run on a live pool (prices only).
- **Not repeated:** the R1–R8 rule verdicts, the NHL 6+ panel and the tracker model-gap test (CLA-794 §2–§7) stand as written.

## 1. Data

| Universe | Source (read-only) | Rows | Notes |
|---|---|---:|---|
| T: settled tickets | `CLA-838_scripts/tl838.jsonl` (from `CLA-758_scripts/legs758.jsonl`) | 254 tickets, 9,786 ticket-legs, 5,029 unique legs, Dec 1–26 | leg ask at placement, realized `y`, model p, class, `live`, v1/v2 tier. There is no bid before Dec 26, so v2's mid is a proxy (ask − 0.01), as in CLA-794 |
| P: current pool | `data/prewarm_pool/latest_pool.json` (generated Dec 29 23:53 PT; slates Dec 29–30) | 242 legs | **prices only**, no outcome read. Used to run the prototype and size the largest gate-only ticket |

Ticket outcome = every leg hit. Cash-outs are not counted as wins, which avoids the `legs_all.jsonl` trap.

**Sealed-leg tickets (correction from sibling CLA-842):** three tickets also hold legs on Dec 27+ games: 4Y2WL4CGT (BOWL20_ML), XKABV3R2D (BOWL20_SPREAD80) and CB3VL4OFU (D26LATE_BIG_PROT_5). `legs758` dropped their sealed legs, so `tl838` holds only part of each, and they **must be dropped whole** (`sealed_fix838.py`). The clean base is 251 tickets, 9,775 ticket-legs, **2 wins against 8.10 expected (Poisson P 0.013)**. That matches CLA-840's "2 wins / 8.1" from a separate extract. The long-ticket rows in §2.1 contain none of the three and are unchanged. In the leg-level tables (§2.2 onward) their 11 non-sealed legs stay in, as graded legs. Where a ticket count below says 254, 21 or 3, the clean figures are 251, 19 and 2.

**Money outcome versus leg outcome:** the three D25 wave tickets that lost here on the D. Jones Jr. steals NO leg (§2.3) were cash-outs per CLA-840. CLA-842 says they settled as wins despite that graded miss. This report grades on legs, which is the right basis for leg-selection research but differs from the money ledger for those three tickets. The statistics are: hit, mean ask, gap = 100·Σ(y − ask)/n, a game-clustered z, and Brier against the ask. Folds are F1 Dec 1–10, F2 Dec 11–17, F3a Dec 18–22 and F3b Dec 23–26.

---

## 2. Ticket post-mortem

### 2.1 Calibration at the ticket level (`f838_folds.json → ticket_length`)

| Tickets | n | wins | expected wins (Σ Π ask) | Poisson P(≤ obs) | leg misses: expected → real |
|---|---:|---:|---:|---:|---|
| ≤ 10 legs (all 254) | 15 | 3 | 5.67 | 0.18 | 21.9 → 19 |
| ≤ 10 legs (clean 251) | 12 | **2** | 4.28 | 0.20 | 19.2 → 17 |
| > 10 legs | 239 | **0** | 3.82 | **0.022** | 1,199 → **1,377 (+14.9%)** |
| > 10 legs, by fold F1 / F2 / F3a / F3b | 75 / 53 / 37 / 74 | 0 / 0 / 0 / 0 | 0.82 / 1.05 / 0.20 / 1.75 | — | 363→390, 264→314, 222→285, 350→388 |

The median ticket had 35 legs. Legs on long tickets ran **−1.84 pp against their ask (z −2.16, n 9,684 ticket-legs, 359 games)**. Legs on short tickets ran +2.9 pp (n 102). 185 of 254 tickets had 4 or more misses (`a838_results.json → tickets_by_miss_count`).

**Maya:** the tickets share legs (§5), so the 239 long tickets are not independent trials. The real P of 0/239 is larger than 0.022. The excess misses do repeat in every fold, though. Long tickets did worse than their legs' prices said, and worse than the legs' own realized rates said: CF2 in §4.1 expects 4.31 wins at the blocked legs' walk-forward rates, against 2 actual.

### 2.2 Miss attribution by the v2 gate (`a838_results.json`)

| | PASS (A/B/F) | BLOCK (all X tiers + NCAAB) |
|---|---|---|
| ticket-legs (hit / miss) | 668 / 32 (miss 4.6%) | 7,722 / 1,364 (miss 15.0%) |
| unique legs | 293 / 18 | 4,041 / 677 |
| unique pregame legs | 234 / 11 (**miss 4.5%**) | 3,678 / 604 (**miss 14.1%**) |

Ticket-leg misses by tier: X_CEIL 586, X_PROT96 310, X_UNPROT 222, NCAAB 194, X_LT85 52, **B 27, A 5**. 232 of the 251 losing tickets lost only on blocked-tier legs; 19 had at least one pass-tier miss.

### 2.3 Near-misses (exactly one leg missed): 21 tickets (`d838_detail.json → near_miss`)

| Culprit tier | tickets | example |
|---|---:|---|
| X_CEIL (player NO ceiling, barred by standing order) | 7 | `KXNBASTL-26DEC25DENGSW-DENDJONES5-3:no` at 0.90 sank **3** D25 wave tickets (D25W4_45, D25W4_45_PROT, D25W5_90PLUS; 45–50 legs each) |
| X_UNPROT (unprotected YES, barred) | 5 | Dec 1 T1a/T2a points floors at 0.91–0.92 |
| X_PROT96 (`*PROT` < 96c) | 5 | `KXNBAREBPROT-26DEC25MIABOS-MIAGANTETOKOUNMPO7-8:yes` at 0.90 sank **4** rungs (D25_50, D25_100, D25_500, D25_1000) |
| NCAAB | 2 | Dec 3 total YES, Dec 9 spread NO |
| X_LT85 | 2 | Dec 25 bowl ML at 0.73, bowl spread NO at 0.80 (**both are partial sealed-leg tickets: drop**) |

Every near-miss culprit is a leg the v2 gate blocks *ex ante*. On the clean base there are 19 near-misses with 14 distinct culprit legs, and two of those legs account for 7 tickets (§5).

### 2.4 The winners: what the gate would have thrown away

| Ticket | Legs | Π ask | Tiers |
|---|---:|---:|---|
| T3a (Dec 1) | 6 | 0.530 | all X_UNPROT (NBA rebound/three floors at 0.87–0.94) |
| D26_COS089_10 (Dec 26) | 10 | 0.434 | 7 X_UNPROT + 3 X_CEIL |
| ~~D26LATE_BIG_PROT_5 (Dec 26)~~ | 1 of more | 0.920 | A (NHL ML, LA). **Partial ticket: its other legs are on sealed games. Dropped** |

Both clean winners would not exist under the gate. That is the "passed winners" side of the ledger. Its weight is small: both were short tickets at 1.9x and 2.3x, and the bars that block them (no unprotected YES, no NO ceilings) are standing orders, not gate choices.

---

## 3. False passes: where the pass tier leaks

### 3.1 The 18 unique pass-tier misses (`a838_results.json → false_passes`)

| Class | misses | of which in-play |
|---|---:|---:|
| **SPR_no** (spread NO) | **11** | 3 |
| GT_yes (game total YES) | 3 | 2 |
| TT_yes (team total YES) | 2 | 1 |
| GT_no | 2 | 1 |
| PROT_YES (any band) | **0** | — |

By slate: Dec 21 had 8 misses (4 pregame NBA/NFL spread NO, 2 NHL spread NO, the MEM/NOP total YES and the SAC/ORL total NO). Dec 23 had 7, 6 of them in-play DEN/LAL, IND/PHX and GSW/LAC lines. Dec 26 had 2 (WAS spread NO, MIN team total YES) and Dec 8 had 1 (in-play CHI/PIT total NO).

### 3.2 Pass-tier pregame legs by class and ask band (`r838_replay.json → pass_pre_by_cls_band`)

| Class \| ask band | n | hit | ask |
|---|---:|---:|---:|
| PROT_YES \| 96–97c | 37 | **1.000** | 0.964 |
| PROT_YES \| 98c+ | 46 | **1.000** | 0.984 |
| TT_no \| 85–91 / 92–97 | 14 / 4 | 1.000 / 1.000 | 0.887 / 0.935 |
| GT_no \| 85–91 / 92–97 | 25 / 18 | 0.960 / 1.000 | 0.886 / 0.926 |
| GT_yes \| 85–91 | 19 | 0.947 | 0.882 |
| TT_yes \| 85–91 / 92–97 | 13 / 4 | 0.923 / 1.000 | 0.889 / 0.940 |
| **SPR_no \| 85–91** | **52** | **0.865** | 0.882 |
| SPR_no \| 92–97 | 11 | 0.909 | 0.927 |

### 3.3 Fold checks on the two leak cells (`f838_folds.json`)

| Cell | all: n, games, hit vs ask, gap, z, Brier | F1 | F2 | F3a | F3b |
|---|---|---|---|---|---|
| **Pass, pregame, non-spread** | 182, 56, **0.984 vs 0.933, +5.02 pp, z 3.38**, 0.0193 | +11.0 (3) | +8.8 (13) | +4.1 (40) | +4.8 (126) |
| Pass, pregame, spread NO | 63, 33, 0.873 vs 0.890, −1.68 pp, z −0.36, 0.1094 | +11.5 (2) | +9.6 (9) | **−9.0 (30)** | +2.6 (22) |
| Pass, in-play | 66, 22, 0.894 vs 0.903, −0.92 pp, z −0.23, 0.0948 | +1.1 (17) | +11.3 (4) | +7.0 (10) | **−5.6 (35, 4 games)** |
| Difference: non-spread − spread NO | **+6.70 pp, z 1.37** | | | | |
| Difference: pregame − in-play pass | +4.22 pp, z 0.98 | | | | |

Reading: the strongest cell in this brief is **pregame non-spread pass legs** (z 3.38, positive in all four folds). It is still a period replication on legs placers *chose*, not a forward test. The spread-NO demotion and the in-play block are each **direction-consistent shadow leads at z 1.0–1.4**. They agree with CLA-794 R4 (spread NO −1.6 pp vs total NO +7.2 pp) and CLA-884 (in-play legs on long tickets: fill efficiency 0.20 vs 0.53), but neither is proven on its own.

---

## 4. Two-sided counterfactuals

### 4.1 Replacement (CF1): an upper bound only (`cf_tickets.jsonl`, `a838_results.json → cf_sum`)

Each blocked leg on a ticket is replaced by a pass-tier leg *at the same ask*, so the multiplier is kept. The replacement hits with probability ask × R_pass. R_pass is the realized-to-priced ratio of pregame pass legs on **strictly earlier dates** (walk-forward; at least 30 prior legs, so scoring starts Dec 21). Pass legs already on the ticket keep their realized outcome. 111 tickets (Dec 21–26) qualify.

| Scenario | expected wins (111 tickets) |
|---|---:|
| Actual | **2** |
| Σ Π ask (fair at price) | 4.40 |
| All legs at the blocked walk-forward rate (R_block 0.992–0.995) | 4.01 |
| CF2: blocked legs at their own rate, pass legs realized | 4.31 |
| **CF1: blocked legs replaced at the pass rate** (R_pass 1.110 → 1.017 → 1.018 → 1.041) | **10.21** |
| CF1 sensitivity to R_pass = 0.98 / 0.99 / 1.00 / 1.01 / 1.02 | 3.73 / 4.17 / 4.72 / 5.42 / 6.30 |

**Clean base (the 3 sealed-leg tickets dropped, 108 tickets):** actual 1, Σ Π ask 3.01, all-at-block-rate 2.65, CF2 2.86, **CF1 8.70**. 90 of the 108 had all their pass legs hit. The dropped 1-leg partial ticket alone added 1.0 to both the actual and CF1 columns above.

93 of the 111 tickets had all their pass legs hit. CF1 says the realized losses came from the blocked legs. But CF1 needs a pass-tier substitute for every blocked leg, about 30 per ticket, and **that supply never existed** (§4.2). Its size depends on R_pass, a placed-leg selection ratio: at R = 1.00 (calibrated) it is 4.7, barely above fair.

### 4.2 Supply: pass-tier legs available per date (`d838_detail.json → pass_supply_by_date`)

| Dates | unique pregame pass legs | ticket-legs used | tickets |
|---|---:|---:|---:|
| Dec 1–10 (9 dates) | 0–5 | 7–842 per date | 1–30 |
| Dec 11 | 22 | 866 | 18 |
| Dec 21 / 23 / 25 / 26 | 65 / 41 / 42 / 70 | 1,458 / 894 / 800 / 1,582 | 27 / 16 / 27 / 37 |

The gate's pass pool runs about 1:20 against the leg volume actually placed. Before Dec 18 the `*PROT` series was not being placed, so pass legs were nearly absent.

### 4.3 Constructive replay: gate-only tickets that *could* have been built (`r838_replay.json`)

For each date I took the day's unique pregame placed legs in a selection, kept at most 2 per game (highest est first) and built one k-leg ticket. The outcome is realized. **Within a date the k-tickets are nested (the 4-leg ticket is inside the 6-leg one), so only about 3–6 dates are independent.**

| Selection (game cap 2) | k = 4 | 6 | 8 | 10 | 12 | 15 | mean mult at k = 15 |
|---|---|---|---|---|---|---|---:|
| v2 pass (A/B/F) | 6/6 | 5/5 | 5/5 | 3/4 | 2/3 | 2/3 | 1.58 |
| v2 pass, no spread NO | 5/5 | 5/5 | 4/4 | 4/4 | 3/3 | **3/3** | 1.59 |
| `*PROT` 96c+ and total NO only | 5/5 | 5/5 | 4/4 | 3/3 | 3/3 | **3/3** | 1.59 |
| *blocked:* `*PROT` < 96c | 3/4 | 3/4 | 2/4 | 1/4 | 1/3 | 1/3 | 2.54 |
| *blocked:* unprotected YES | 7/11 | 1/9 | 1/8 | **0/8** | 0/7 | 0/6 | 3.18 |
| *blocked:* NO ceilings | 12/14 | 11/14 | 9/14 | 8/13 | 6/11 | 4/10 | 3.24 |

Two-sided reading: gate-only tickets almost never lose, and dropping spread NO removes the last misses. But they pay **1.1–1.6x**, not 50x. Among the blocked pools, unprotected YES is the worst, `*PROT` < 96c is next, and NO ceilings are the least bad. That matches the leg-level calibration (X_CEIL +0.96 pp pregame, X_UNPROT −0.32, X_PROT96 −5.51). It also explains why the D26 10-leg NO-ceiling + YES ticket could win: at 10 legs, NO ceilings went 8/13. The standing-order bar on NO ceilings stays; this is a description, not a proposal.

---

## 5. Wave-duplicate exposure (`r838_replay.json → dup_*`)

1,129 legs appeared on 3 or more tickets, carrying 5,114 ticket-legs. **163 of them missed, and those misses account for 766 of the 1,396 ticket-leg misses (55%).**

| Tier of the repeated leg | legs on ≥ 3 tickets | missed | ticket-leg misses caused |
|---|---:|---:|---:|
| X_CEIL | 516 | 72 | 336 |
| X_PROT96 | 282 | 44 | 210 |
| X_UNPROT | 89 | 21 | 105 |
| NCAAB | 124 | 17 | 84 |
| X_LT85 | 16 | 5 | 16 |
| B | 22 | 4 | 15 |
| A | 51 | **0** | 0 |
| F | 29 | **0** | 0 |

A rung ladder that repeats one sub-96c leg on every rung turns a single 10% miss into a whole-wave loss, as D25 shows. CLA-293 had flagged wave duplicate exposure; this pass measures its size. In this sample, repeating A and F legs cost nothing.

---

## 6. Fixes that would have raised ticket hit rates (ranked by evidence)

| # | Fix | Evidence (Dec 1–26, walk-forward folds) | Effect on ticket hit rate | Status |
|---|---|---|---|---|
| **X1** | **Ticket length ≤ 10 legs** unless every leg is A/F | > 10 legs: 0/239 vs 3.82 expected; misses +14.9%, excess in all 4 folds; legs on long tickets −1.84 pp (z −2.16) | Moves volume to the only bucket that won (2/12 clean). Costs multiplier: gate-only tickets top out near 2.4x on a 12-game slate (§7.2) | Shadow lint `LONG_TICKET_GT10`; promotion criterion P3 |
| **X2** | **Wave exposure cap:** a non-A/F leg on at most 2 tickets per wave | 55% of ticket-leg misses came from legs repeated on ≥ 3 tickets; A/F repeats 0 misses | D25 rung sweep: 4 rungs lost on one leg, so 2 of them would have kept a chance | Shadow lint `WAVE_DUP_EXPOSURE` |
| **X3** | **Spread NO out of the pass tier below est 0.92** (tier S) | 11 of 18 false passes; SPR_no 85–91 0.865 vs 0.882 (n 52); difference vs non-spread +6.7 pp, z 1.37; with spread NO removed, constructive tickets went 3/3 at k = 15 | Removes the main pass-tier leak | Shadow tier S; criterion P2 |
| **X4** | **In-play block on pass tiers** | 7 of 18 false passes; pass in-play −0.92 pp, F3b −5.6 pp (35 legs, 4 games); CLA-884 eff 0.20 | Small n; same direction as CLA-884 | Shadow flag `INPLAY` |
| **X5** | **Blocks before the F tier** (prototype defect D1, §7.1) | 68 of 79 v2-F legs on the current pool are blocked legs | Keeps NCAAB and sharp-below-mid lines out as "filler" | Fixed in v3 (a code fix, not a model change) |
| keep | `PROT_LT96`, NCAAB exclusion, no unprotected YES, no NO ceilings | X_PROT96 −5.51 pp pregame (z −2.39); every near-miss culprit is a blocked-tier leg | — | unchanged |

---

## 7. Implementation: the CLA-794 prototype desk-checked, v3 executed

### 7.1 Defects in `CLA-794_scripts/cla794_shortlist_gate_shadow.py` (its 4 tests pass: `--test` → ok)

| ID | Line(s) | Defect | Impact |
|---|---|---|---|
| **D1** | 85–94 | `ask >= 0.98 → F` runs **before** `elif flags`. A 98c+ NCAAB, unprotected YES, NO-ceiling, wide or `SHARP_BELOW_MID_LINE` leg becomes filler. The source report puts F after the blocks ("F (98c only)", `llmr-top_bets_prep-20261228-0900.md:247`) | **68 of 79 F legs on the Dec 29 23:53 pool**: 64 NCAAB spread/ML, plus BOS over 101 YES, AUB over 10 YES, UTAH over 14 YES and LOU spread NO (all sharp below the mid), and one in-play NCAAB leg |
| D2 | 48–100 | no phase check: in-play legs can take A/B | 3 in-play legs in the pool (all NCAAB, so blocked anyway) |
| D3 | 89–93 | spread NO can be A/B at 85–91c | 5 v2 A/B spread NO legs in the pool (NHL, NCAAF) |
| D4 | 53–54 | the `NO_QUOTE` return lacks `mid/ask/info/class_group/log_mult` | schema drift for a grader |
| D5 | 81 | the NHL cap is applied to every NHL TT_no at 5.5, not only underdogs | conservative (the unconditional 6+ rate of 9.2–9.8% is above the dog rate of 6.8%). Kept, and documented |
| D6 | 30–31 | `"GAME"` → `ML` drops the side | ML NO legs mislabelled. Fixed (`ML_yes/ML_no`) |

### 7.2 v3 prototype: `CLA-838_scripts/cla838_gate_shadow_v3.py` (executed; `--test` → ok, 13 assert statements)

Run on `data/prewarm_pool/latest_pool.json` (prices only) → `shadow_v3_pool_20261229T2353.jsonl`, summary in `shadow_v3_summary.json`:

| | v2 (the CLA-794 file, run as is → `shadow_v2_cla794_pool_20261229T2353.jsonl`) | v3 |
|---|---|---|
| tiers | F 79, A 18, B 7, X 138 | F 11, A 17, B 3, **S 5**, X 206 |
| changes | — | F→X 68 (D1; 64 NCAAB), A→S 1, B→S 4 (D3: UK +21.5 NO, UTAH +17.5 NO, TOR/BUF/NYI puck line NO at est 0.855–0.915) |
| NHL_DOG6_CAP fired | 1 | 1 (`KXNHLTEAMTOTAL-26DEC30TORLA-TOR6` NO: mid 0.955 → est 0.945) |
| in-play | not checked | 3 legs flagged `INPLAY`, all on the NCAAB AKR/MASS game, so already blocked |

Cross-check: v3's embedded `v2_tier` matches the CLA-794 file's tier on all 242 legs (0 mismatches, `cmp838.py`). One v3 bug was caught and fixed before the final run: the first draft sent spread NO legs with est < 0.85 to S instead of X/LT85.

The largest gate-only ticket on this pool (game cap 2, highest est first; `pool_cap838.json`):

| Pool | legs | games | mult at ask | P(all) at est | expected misses |
|---|---:|---:|---:|---:|---:|
| v3 A + B | 16 | 10 | **2.41x** | **0.326** | 1.08 |
| v3 A + B + F | 21 | 12 | 2.51x | 0.312 | 1.12 |
| v2 A + B, NCAAB removed | 18 | 11 | 3.23x | 0.244 | 1.35 |

In dollars, for a $5 ticket: at the mid, the v3 16-leg ticket returns 5 × 2.41 × 0.326 ≈ **$3.93** expected. At the historical pregame non-spread pass rate (0.984 per leg) it would return 5 × 2.41 × 0.772 ≈ $9.30. The gap between those two figures is exactly what the forward shadow has to settle. **No stake is proposed.**

### 7.3 Shadow row schema `cla838.gate_shadow.v3` (one row per pool leg)

```json
{"schema":"cla838.gate_shadow.v3","ticker":"…","side":"no","game_key":"26DEC30TORLA","sport":"NHL",
 "phase":"pregame","start_utc":"…","pool_generated_pt":"2026-12-29T23:53:32-08:00",
 "cls":"TT_no","class_group":"TOTAL_NO","mid":0.955,"ask":0.96,"width_c":1,"est":0.945,
 "tier":"A","v2_tier":"A","flags":[],"info":["NHL_DOG6_CAP"],"log_mult":0.04082,"outcome":null}
```

Ticket lint (`ticket_lint(rows, exposure)`) for any proposed ticket: `legs`, `non_pass_legs`, `exp_misses_est` = Σ(1 − est), `p_all_est` = Π est, `mult_at_ask`, `over_exposed_legs`, and flags from {`HAS_NON_PASS_LEG`, `LONG_TICKET_GT10`, `WAVE_DUP_EXPOSURE` (a leg already on ≥ 2 tickets this wave), `GAME_CAP_GT2`, `BELOW_TARGET_MULT`}.

### 7.4 Pseudocode (shadow, nightly)

```
for each prewarm pool snapshot P taken ≥ 30 min before the earliest tip of its games:
    rows = [classify(leg) for leg in P.legs]          # v3 tier and v2 tier side by side
    append rows → shadow_v3.jsonl                       # immutable; writer never reads results
for each ticket actually built (dry-run or live, read from the placer's audit snapshot):
    lint = ticket_lint(ticket_rows, wave_exposure)      # recorded, never blocks anything
    append lint → ticket_lint_v3.jsonl; wave_exposure[leg] += 1
grader (separate process, only when Blaine opens post-Dec 26 results for research):
    first pre-tip shadow row per ticker|side; join outcome
    report by tier, class_group, phase: n, games, hit, mean mid, hit − mid, game-clustered z, Brier(mid), Brier(est)
    report tickets by lint flag: n, wins, Σ Π ask, Poisson P(≤ wins)
```

### 7.5 Promotion criteria (all required; Blaine signs off; forward data only)

- **P0:** scoring starts only on game dates Blaine releases after the sealed Dec 27+ window. The Dec 27–28 holdout stays untouched for a final one-shot check.
- **P1 (D1, D4, D6):** code defects. They need Blaine's review only, not a statistical test, because they restore the source rule's stated order.
- **P2 (X3, spread NO to tier S):** ≥ 150 forward pregame pass-eligible spread NO legs in ≥ 60 games, with hit − mid ≤ −1.0 pp *and* (non-spread pass − spread NO) at a game-clustered z ≥ 3.0.
- **P3 (X1, ticket length):** ≥ 100 forward tickets per length bucket. Promote if long tickets' wins / Σ Π ask ≤ 0.5 with Poisson P ≤ 0.01, **counting shared legs as one trial per leg cluster**, or if their leg gap stays below short tickets' at z ≥ 3.0.
- **P4 (X2, wave cap):** on forward waves, the miss-weighted share of repeated non-A/F legs exceeds their leg share at z ≥ 3.0.
- **P5 (X4, in-play):** ≥ 150 forward in-play pass-eligible legs, hit − mid ≤ −2 pp at z ≥ 3.0.
- **P6:** every variant counts in the multiple-testing ledger (this brief: 10 families, 205 cells, `multiple_testing_ledger.jsonl`).

---

## 8. Brief priorities: where each stands

| Priority | Finding in this pass |
|---|---|
| Protected star floors | `*PROT` 96c+ pass legs 83/83 (37 at 96–97c, 46 at 98c+); zero false passes. The sub-96c band is still the largest repeated-leg killer (210 ticket-leg misses from 44 legs) |
| Right-tail breakouts | Player NO ceilings stay barred. They are the least bad blocked pool (§4.3), and their repeated misses caused the most ticket losses (336), because they made up most of the volume |
| Independent extreme tail-total / spread boosters | Pregame total NO pass legs went **60/61** (22/22 at 92–97c; the one miss was the SAC/ORL total NO at 0.88; `pass_pre_by_cls_band`). Spread NO is the leak (55/63). The NHL dog cap fired on 1 leg tonight |
| Dabble 16-leg accuracy | Projection only (no Dabble slip graded here): P(16/16) = 0.772 at the 0.984 pregame non-spread pass rate, 0.495 shrunk (200 pseudo-legs → 0.957), 0.330 at the 0.933 ask, **0.114 at the spread-NO pass rate 0.873**. The v3 16-leg pool ticket is 0.326 at the mid. Transferable rule: one 85–91c spread-type leg in place of a 96c floor costs about a factor of 1.13 per swap on P(16/16) |
| Combo multiplier efficiency | Gate-only tickets: 1.1–1.6x historically, 2.4x max tonight. 50x from legs at 0.933 needs 56 legs, against ~24 available at 2 per game on 12 games. **The leg target (≥ 75%) is met in the pass tier; the multiplier target is not reachable from it.** That is a portfolio-construction problem for the next brief, not a leg problem |
| Pre-bet / post-mortem audit | Ticket lint (§7.3) adds length, exposure and game-cap flags that the leg gate cannot see. The post-mortem now attributes misses by tier and by repeated-leg exposure |

---

## 9. Verified versus not verified

**Verified (executed here):** every table above comes from `analysis838.py`, `detail838.py`, `replay838.py`, `folds838.py`, `pool_cap838.py` and `summ_shadow838.py`. `tl838` matches CLA-794's tier counts. The CLA-794 prototype tests pass. The v3 tests pass. The v3 run on the pool completed. D1 is confirmed against the source report's line 247. The clean ticket base (2 wins / 8.10 expected) matches CLA-840's figure from a separate extract; `sealed_fix838.py` → `sealed_fix838.json`.

**Not verified / hypotheses:**
- Pre-Dec 26 tiers use the proxy mid (ask − 0.01), so the width blocks could not be applied before Dec 26.
- R_pass and every pass-tier hit rate come from legs placers *chose*. Forward pool legs that were not chosen may do worse.
- The Poisson P for long tickets ignores shared legs.
- The D25 duplicate figures assume legs758 grades the same leg identically on every ticket (they share a ticker, so they settle alike).
- I did not check whether the production placer (`fast_parlay_placer.py`) has a ticket-length or wave-exposure guard. This brief reviewed research prototypes only.
- No forward shadow has been run: grepping `research/` shows `cla794` referenced only in its own report, so the CLA-794 shadow was never deployed.

## Appendix: files in `research/claude_architect/reports/CLA-838_scripts/`

`tl838.jsonl`, `t838.jsonl` (earlier attempt, verified), `analysis838.py` → `a838_results.json`, `cf_tickets.jsonl`; `detail838.py` → `d838_detail.json`; `replay838.py` → `r838_replay.json`; `folds838.py` → `f838_folds.json`; `cla838_gate_shadow_v3.py` (`--test`); `shadow_v3_pool_20261229T2353.jsonl`; `summ_shadow838.py` → `shadow_v3_summary.json`; `shadow_v2_cla794_pool_20261229T2353.jsonl` (the CLA-794 file run on the same pool) and `cmp838.py` (the cross-check); `pool_cap838.py` → `pool_cap838.json`; `multiple_testing_ledger.jsonl`. Re-run any of them with `python3 <absolute path>`. They read only these extracts and the pool JSON.
