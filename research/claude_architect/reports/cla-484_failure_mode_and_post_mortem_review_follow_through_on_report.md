# CLA-484 — Follow-through on CLA-457 ("Practical rule from the experiments")

**Role:** Chief Quant & Pre-Live Auditor (Claude) · **Written:** 2026-12-27, 11:25 PM – about 11:50 PM PT · **Mode:** research, spec and prototype only
**Follows:** `research/claude_architect/reports/cla-457_failure_mode_and_post_mortem_review_practical_rule_from_the.md` (written by a worker that could not run Python)
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. No soccer, tennis or UFC rows exist in any input. MLB has no placed legs in the window. NCAAF has 13 ticket-legs.
**Holdout:** every graded number uses games through **Dec 26, 2026**. I read no Dec 27+ outcome, `leg_grades`, `missed_legs` or settlement row. All inputs are earlier report extracts.
**Safety:** I opened no database (no `master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, other `*.db`, `-wal` or `-shm` file). I sent no RFQ or order, made no production edit, took no daemon action and ran no git command that changes state. Python ran in this session. The scripts, outputs and 9 passing tests are in `research/claude_architect/reports/CLA-484_scripts/`.

---

## Executive summary

1. **I ran CLA-457's prototype for the first time. It has five defects.** Three flag counts match CLA-457's jq stage exactly: `*PROT` under 96¢ (1,877), player duplicates (1,127) and 98.5¢+ legs (146). The standard-YES `*PROT`-twin count does not: 1,285 against 584, because the prototype drops the Dec 20 date rule. The audit also returned BLOCK or WARN on **all 277 tickets and PASS on none**, because a missing Protected Picks flag blocks. Its expected-miss budget (P(clean at mid) ≥ 0.35) caps a ticket at about 2.86× fair. That warns on 220 of 223 priced tickets and conflicts with Blaine's 50×–1,000× ladders. A corrected v2 (`cla484_practical_rule_audit_v2.py`) passes 9 tests, including a replay of all 277 tickets.
2. **New two-sided counterfactual: switch each vetoed leg for a same-day leg at the same ask, against random swaps.** The fair multiple stays fixed (mean Δ ln multiple +0.007 to +0.109). **Sub-96¢ `*PROT` YES is the one clean win.** Swapping it would have:
   - removed 328 misses and added 199 (199.0 and 200.7 expected at the ask);
   - lifted per-swap hit − ask by **+7.2 pp (date SE 0.9) against +0.7 for random swaps**;
   - raised clean tickets 4 → 10 (control 4.0) and ≤1-miss tickets 20 → 28 (control 20.1).
3. **One leg per player (P1) is real dependence but a weaker lever than CLA-457 implied.** Two stats of the same player co-missed 37 times in 602 pairs. That is against 9.1 expected at the ask and 16.3 under 2,000 within-date permutations (maximum 30), so p < 0.001. Swapping duplicates gains +8.5 pp per swap (SE 2.3) against +1.4 for random swaps. With sub-96¢ `*PROT` legs excluded, the gain falls to +7.3 (SE 4.7) against +2.0, about z 1.1. Keep P1 as a shadow swap rule, not a promotion candidate.
4. **Standard YES → `*PROT` (P2) and the NCAAB exclusion rescue nothing on accuracy.** P2's swap gain is +4.5 (5.9) against a +3.9 control. NCAAB's is +0.4 (2.6) against +1.7, and it was negative on Dec 3–4. Both are standing orders and both are already enforced in the live placer (`fast_parlay_placer.py:353-365`). They stay as compliance rules, not hit-rate levers.
5. **CLA-457's Dabble findings do not hold up.** The 1,833-row CLA-112 slip table shows:
   - **101 of 113 slips are exactly 16 legs, and all 35 slips from Nov 28 – Dec 11 are.** CLA-457's "24 of 40" came from counting only graded legs.
   - Teammate ρ is 0.17 (date SE 0.16) overall and 0.05 in December.
   - A two-per-team swap removes 4 misses and adds 5.
   - **Retire P9.**
6. **Ticket hit rate is still set by length and multiple, not by these rules.** The best realistic rule set (P1 + P3 swaps) leaves 267 of 277 tickets losing. A new value ratio, `fill_eff(fair) × Π(mid/ask)`, sorts tickets well:
   - ratio ≥ 0.75: 38 tickets, 12 with ≤1 miss (10.6 expected);
   - ratio below 0.5: 124 tickets, 0 with ≤1 miss (1.15 expected).
   It should replace the 0.35 budget as a shadow WARN, and the live top rung (which takes every eligible leg) should be checked against it.
7. **Nothing promotes.** Every gain is in-sample on Dec 3–26, and the 96¢ and one-per-player thresholds were picked by earlier briefs on these same dates. Everything stays shadow-only under the Dec 27 research hold.

---

## 1. What was checked and how

### 1.1 Inputs (read-only)

| File | Rows | Use |
|---|---:|---|
| `CLA-457_scripts/tk457.jsonl` | 277 tickets | Ticket panel: legs, ask `a`, outcome `y`, class, unit (`game|player` or team market), CLA-457 flags, stake, logged fill fields, Protected Picks flag |
| `CLA-457_scripts/legs457.jsonl` | 10,953 | Side (`sd`) per ticket-leg |
| `CLA-453_scripts/legs453.jsonl` | 10,953 | Placement bid `b`, mid, width, quote class. **All 10,953 join** on (ticket, ticker); 9,156 have a bid and mid, 9,481 an ask |
| `CLA-112_scripts/regrade.jsonl` | 1,833 | Dabble slip legs Oct 21 – Dec 26 with team, event, Dabble mid `pm` and regrade (`my` = win/loss/...) |
| `research/live_snipe/fast_parlay_placer.py` | 1,116 lines as read at about 11:30 PM PT | Which rules are live today (read only) |

The panel is the same one CLA-457 used: 277 placed Kalshi tickets on 21 slate dates (Dec 3–26), 10,953 ticket-legs, **$661.14** staked. Held to settlement it returned **$22.69**: 4 clean tickets, cash-outs excluded.

### 1.2 The swap counterfactual (new in this brief)

CLA-457 only **dropped** flagged legs. Dropping shortens the ticket, so its "rescues" mix rule quality with ticket length. It needed a lowest-ask control to separate them. Here each vetoed leg is **replaced**, which holds the payout fixed:

- **Pool:** every unique leg placed on any ticket that slate date (outcome known, chosen without looking at it).
- **Eligible substitute:** not on the ticket; its unit (player, or team market) not on the ticket; not itself vetoed (sub-96¢ `*PROT`, standard YES in a `*PROT` family from Dec 20, NCAAB); ask within **0.02** of the old leg's ask, widened to 0.05 if needed.
- **Choice:** nearest ask, with ties broken by a seeded hash.
- **No substitute:** the old leg stays, so leg count and multiple never fall.
- **Control:** swap the same number of randomly chosen non-vetoed legs per ticket through the same procedure (10 seeds). A rule is credited only with its gain over this control.

Swapping a random leg also gains a little (+0.7 to +3.9 pp), for two reasons. Ticket-legs over-weight legs that were reused across many tickets (reused misses count many times), and the pool runs about 1 pp above its asks. That baseline is why the control is needed.

Statistics: hit − ask per swap, `(y_new − y_old) − (a_new − a_old)`, has a slate-date-clustered SE, `sqrt(D/(D−1) Σ_d u_d²)/n`. Brier is at the ask. Ticket outcomes are clean (0 misses), ≤1 miss and ≤2 misses.

---

## 2. Executing the CLA-457 prototype: parity and defects

`proto457.py` is the CLA-457 §6.3 code copied verbatim. `a3_proto_parity_and_dependence.py` runs it on the 277 tickets with bid and ask joined from CLA-453.

| Count | CLA-457 jq stage | CLA-457 Python (first run) | Match |
|---|---:|---:|---|
| `*PROT` YES under 96¢ | 1,877 | 1,877 | yes |
| Player duplicate legs | 1,127 | 1,127 | yes |
| 98.5¢+ legs | 146 | 146 | yes |
| Standard YES with a `*PROT` twin | 584 | **1,285** | **no** |

| Defect | Evidence | Fix in v2 |
|---|---|---|
| **D1** The twin check is a static list of 11 families with no Dec 20 rule | It flags 723 pre-Dec 20 legs, before `*PROT` series existed. Separately, the jq stage dated 22 legs by the leg's date rather than the ticket's slate date, which gives 584 against 562 by slate date | Mirror the live rule (`fast_parlay_placer.py:359-367`: every YES player prop must be `*PROT` and carry "designated as protected"). Report twin availability as a tag (`:TWIN` / `:NO_TWIN`) when a slate series list is supplied |
| **D2** Absent Protected Picks flag → BLOCK | Verdicts: 257 BLOCK, 20 WARN, 0 PASS. 68 tickets were blocked by this alone | Only an explicit `False` blocks; absent → `LOG_PP_UNKNOWN` |
| **D3** Budget P(clean at mid) ≥ 0.35 | Mid ≤ ask, so it forces fair ≤ 2.86×. Only 3 of 223 tickets pass; median P(clean at mid) is 0.0024 (about 415×). The 100× cap never binds | Replace with `value_ratio = fill_eff(fair) · Π(mid/ask)`, WARN below 0.5 (§5) |
| **D4** Schema lists `p_le1_miss_mid`; code never computes it | — | Poisson-binomial P(0) and P(≤1) at mid |
| **D5** Sub-96¢ `*PROT` is only a WARN; duplicates get no alternative | — | Both become `SWAP_*` with a suggested switch-player substitute (`suggest_swap`) |

A further finding sits behind D2. The live placer **writes `protected_picks: True` as a constant** in every fill record (`fast_parlay_placer.py:852` and `:867`, passed to `build_combo_fill_row`). The ledger flag is an assertion, not a check. What actually protects a leg is the per-leg rule at `:364-367` (`*PROT` series plus "designated as protected" in `rules_secondary`). So P6 should log that leg-level evidence, as the count of YES legs that passed it, rather than trust the ticket flag.

v2 replay on the 277 tickets (`test_cla484_v2.py`, `Replay`): 1,877 sub-96¢ `*PROT`, 1,127 duplicates, 1,318 non-`*PROT` standard YES (the live-rule count), 1,162 NCAAB and 146 at 98.5¢+. Verdicts: **BLOCK 190** (all are standard-YES or NCAAB legs, which today's placer already refuses), **SWAP 67, WARN 16, PASS 4**. No ticket blocks on a missing Protected Picks flag alone.

---

## 3. Leg-level failures, two-sided (swap counterfactual)

### 3.1 Per rule (unique swaps with a filled substitute; ticket counts on all 277)

| Rule swapped | Swaps (unfilled) | Old misses / exp. at ask | New misses / exp. at ask | **Gain per swap, pp (date SE, dates)** | Random-swap control gain | ≤1-miss tickets (control) | Clean (control) | Total misses (control) |
|---|---:|---|---|---|---:|---|---|---|
| As placed | — | — | — | — | — | 20 | 4 | 1,648 |
| P1 player duplicate (all) | 935 (192) | 185 / 97.2 | 94 / 97.6 | **+8.5 (2.3, 8)** | +1.4 | 25 (21.3) | 4 (4) | 1,557 (1,616) |
| P1, duplicates that are not sub-96¢ `*PROT`, twin or NCAAB | 423 (133) | 70 / 35.6 | 27 / 35.7 | +7.3 (4.7, 8) | +2.0 | 23 (20.9) | 4 (4) | 1,605 (1,619) |
| **P3 `*PROT` YES < 96¢** | 1,810 (67) | 328 / 199.0 | 199 / 200.7 | **+7.2 (0.9, 5)** | +0.7 | **28 (20.1)** | **10 (4)** | **1,519 (1,644)** |
| P2 standard YES with a `*PROT` twin | 476 (108) | 83 / 56.9 | 57 / 56.7 | +4.5 (5.9, 6) | +3.9 | 21 (21.0) | 6 (4) | 1,622 (1,621) |
| NCAAB legs | 1,118 (44) | 174 / 142.1 | 167 / 144.2 | +0.4 (2.6, 8) | +1.7 | 20 (23.4) | 5 (4) | 1,641 (1,622) |
| All four together | 3,804 (375) | 649 / 430.4 | 437 / 434.8 | +5.2 (1.4, 12) | +1.4 | 32 (25.6) | 13 (4.3) | 1,436 (1,577) |

Leg calibration for the recommended pair (P1 + P3, `a6_p1p3_swap.json`, 2,143 priced swaps):

| Legs | n | Hit | Mean ask | Hit − ask | Brier at ask |
|---|---:|---:|---:|---:|---:|
| Replaced (vetoed) | 2,143 | 82.0% | 88.7% | **−6.7 pp** | 0.149 |
| Substitutes | 2,143 | 89.4% | 88.6% | +0.8 pp | 0.093 |
| Random-swap control: replaced | — | — | — | +1.4 pp | 0.080 |
| Random-swap control: substitutes | — | — | — | +2.2 pp | 0.077 |

Reading:

- **P3 is the only rule whose swap beats random by a wide margin on every measure.** Hit − ask improves 6.5 pp over control (date SE 0.9, though on only 5 dates). Clean tickets rise 4 → 10. P(≤1 miss) tickets rise 20 → 28 against 20.1. Total misses fall by 125 more than under random swaps.
  - Day by day (unique legs, `a3` §d), legs under 96¢ ran −7.5 (n 283), +2.5 (18), −8.5 (161), −2.2 (56) and −5.0 (170) pp against the ask on Dec 21, 22, 23, 25 and 26.
  - `*PROT` legs at 96¢+ hit **89 of 89**.
- **P1 is driven by the `*PROT` legs inside it.** With them excluded, the 423 swapped duplicates still miss 70 times against 35.6 expected, while their substitutes miss 27 against 35.7. That is a real-looking gap, but the date SE is 4.7 on 8 dates, so net of control it is only about z 1.1.
- **P2's accuracy gain is null.** Standard and `*PROT` versions of a family miss their asks alike, which agrees with CLA-394 (+0.4 pp matched). The order stands because Blaine set it, and the live placer enforces it.
- **NCAAB legs were swapped for legs that missed about as often**, and on Dec 3–4 the NCAAB swap added 24 misses net (9 on Dec 3, 15 on Dec 4). On this panel the exclusion is a policy choice, not an accuracy gain. CLA-460 reached the same conclusion: the NCAAB mid is right, and the overconfidence came from selecting on a noisy model.

### 3.2 Same-player dependence, re-tested

CLA-457 reported ρ 0.317 (date SE 0.090) from a correlation formula. I re-tested it with a permutation that keeps each day's class-by-ask hit rates (`a3` §c).

| | Value |
|---|---:|
| Unique same-player pairs, different stats (ask 0.03–0.995) | 602 (fold A 93, fold B 509) |
| Joint misses observed | **37** (A 7, B 30) |
| Expected at the ask | 9.1 |
| Permutation mean (2,000 shuffles within date × class × 2¢ ask bucket) | 16.3 |
| Permutation 95th / 99.9th percentile / maximum | 23 / 30 / 30 |
| p | < 0.001 |

The permutation mean (16.3) is well above the ask expectation (9.1) because these legs miss more than their asks as a group. Even against that higher baseline the pairs co-miss 2.3× as often. This is real dependence: one bad read on a player costs two legs. It is the mechanism behind the standing switch-player rule.

### 3.3 Ticket-level rescues and passed winners

| Rule | Tickets rescued (lost → clean) | Control | Ticket-legs swapped that had **won** (passed winners) | Swapped legs that lost | Rescues by date |
|---|---:|---:|---:|---:|---|
| P3 | 6 | 0 | 1,482 | 328 | Dec 25 ×5 (`D25_100`, `D25_50`, `D25_1000`, `D25A_50` with one miss each; `D25C_MAX` with three); Dec 26 ×1 (`D26LATE_PROT_250X`, three misses) |
| P1 + P3 | 6 | 0 | 1,869 | 412 | the same six tickets |
| All four | 9 | 0.6 | 3,155 | 649 | adds a Dec 3 two-leg ticket (`QDa`, by the NCAAB swap), a 5-leg manual Dec 25 ticket and `D26W3_90_MAX` |

Passed winners are not lost here. They are swapped for legs at the same ask, so the cost of a wrong veto is the substitute's miss rate (10.6% under P1 + P3) rather than the forgone multiple. That is the reason to prefer swap rules over drop rules. All six P1 + P3 rescues fall on two slates (Dec 25–26), so the ticket-level gain has a sample of two days.

Hindsight dollars (`a5`/`a6`): each ticket's logged multiple, scaled by the change in fair multiple, held to settlement, on $661.14 staked.

| Rule set | Clean tickets | $ back | Control $ back | Largest contributors |
|---|---:|---:|---:|---|
| As placed | 4 | 22.69 | — | — |
| P1 + P3 swaps | 10 | **212.63** | 22.69 | `D25A_50` $100.39 (fair 88.8× after swap); `D26LATE_PROT_250X` $50.65 |
| All four swaps | 13 | 362.54 | 32.72 | adds a 5-leg manual Dec 25 ticket at $96.95 and `D26W3_90_MAX` $51.50 |

These are **upper-bound hindsight numbers**. Two tickets supply 71% of the P1 + P3 dollars, and the substitutes were available somewhere that day but not necessarily at the ticket's placement time (§7).

---

## 4. Dabble: P9 retired, the 16-leg finding corrected

The source is `CLA-112_scripts/regrade.jsonl`: 113 slips, 1,833 legs, Oct 21 – Dec 26. 777 graded core-sport legs carry a mid (548 unique), on 52 slips.

| Check | CLA-457 (CLA-055 extract, Nov 28 – Dec 11) | CLA-484 (CLA-112 slip table) |
|---|---|---|
| Slips exactly 16 legs | "24 of 40" | **101 of 113 overall; 35 of 35 in Nov 28 – Dec 11**. The CLA-055 extract holds graded legs only (34 of 44 slips there show 16) |
| Non-16 slips | — | 11 from Oct 29 – Nov 10 (alt, high-p and candidate cohorts), plus `2026-12-17_dabble_nbaalt_1419` with 8 legs and no cohort label. That one needs a check of whether it was delivered as a slip |
| Leg hit − Dabble mid | — | −3.9 pp (date SE 2.7, 20 dates); 62.0% hit against 65.9% mid |
| Teammate pairs ρ | 0.193 (naive SE 0.094) | **0.17 (date SE 0.16)**, 108 pairs on 14 dates; December 0.05 (0.16, 93 pairs); November 15 pairs only |
| Teammate joint misses / expected | 32 / 23.3 | 16 / 13.8 |
| Different-event ρ | +0.075 | +0.052 (0.045): the slate-level drift again |
| Misses / expected by most legs from one team | 3-per-team 58 / 36.9 | 1: 72 / 62.5 (1.15); 2: 157 / 128.8 (1.22); 3: 58 / 50.3 (1.15); 4+: 10 / 12.0. No gradient |
| P9 swap (third+ leg of a team → same-date leg at pm ± 0.03; slip stays 16) | — | 15 swaps: misses 4 → 5 (expected 6.5 → 6.5); random-swap control 9.25 → 6.5 |

**Verdict:** the teammate lead was a two-week naive-SE artifact. Retire P9. Dabble 16-leg failures are leg-level: CLA-466 found a calibrated floor near 0.92. The 16-leg lint stays.

---

## 5. What actually sets ticket hit rate: value ratio, not the 0.35 budget

`value_ratio = fill_eff(fair_ask) · Π_i (mid_i / ask_i)`, where `fill_eff(F) = exp(−0.33 · max(0, ln(F/100)))` is CLA-457's fitted fill haircut. Using the mid as the leg probability (CLA-274 and CLA-463), this is the expected return per $1 staked at the logged fill. Values come from 223 tickets with full bid and ask (v2 replay):

| value_ratio | Tickets | Median fair | Clean (exp. at mid) | ≤1 miss (exp. at mid) |
|---|---:|---:|---|---|
| < 0.25 | 53 | 1,531× | 0 (0.01) | 0 (0.12) |
| 0.25–0.5 | 71 | 457× | 0 (0.14) | 0 (1.03) |
| 0.5–0.75 | 61 | 98.5× | 0 (0.62) | 1 (3.49) |
| ≥ 0.75 | 38 | 15.8× | 1 (3.89) | **12 (10.61)** |

Deciles of value_ratio: 0.10, 0.20, 0.30, 0.35, 0.45, 0.57, 0.68, 0.74, 0.80.

- The ratio puts 12 of 13 near-miss tickets in its top band. It mostly tracks fair multiple (fill haircut) plus per-leg width.
- At ≥ 0.75, ≤1-miss outcomes are calibrated at the mid (12 against 10.6). Clean outcomes are not (1 against 3.9). This repeats the over-optimism at the mid on long tickets that CLA-463 found.
- **Live implication (not a change):**
  - In `build_wave`, the top rung has no posted target and takes every eligible leg (`fast_parlay_placer.py:574`, `tgt = None`). `build_ladder` does the same (`:484-486`).
  - By construction, the top rung is the ticket with the lowest value ratio in each wave.
  - A shadow WARN when the top rung's ratio is below 0.5 would show how often that happens on released slates.

---

## 6. Live-placer coverage of the CLA-457 fixes (read-only, file as read at about 11:30 PM PT)

| CLA-457 item | Live today? | Where | Note |
|---|---|---|---|
| P2: YES player props must be `*PROT` | **Yes** | `fast_parlay_placer.py:359-367` | Also requires "designated as protected" in `rules_secondary` |
| NCAAB exclusion | **Yes** | `:69-72`, `:353-354` | |
| No player NO ceilings | **Yes** | `:368-370` | 4,922 placed ticket-legs in the panel were `PROP_CEILING_NO`. The live placer would refuse them today, so the panel describes an older construction |
| P3: `*PROT` YES ≥ 96¢ | **No** | `--min-price` defaults to 0.80 (`:1063`) and applies to every leg (`:377-379`) | Queued as CLA-394 G1. Strongest swap evidence here |
| P1: one leg per player | **No** | `dedupe_conflicts` (`:406-448`) caps only totals per game and spreads per team | Shadow only (z ≈ 1.1 net of `*PROT`) |
| P7: wave reuse cap | **Yes, stricter than 40%** | `SHARED_LEG_CAP = 2` (`:81`), enforced in `build_wave` (`:582-608`) | **Exemption** when `model_p − ask ≥ 0.05` (`:82`, `:564-567`). CLA-473 and CLA-475 found model-edge selection at or below random, so the exemption reopens the reuse hole that produced 53% of missed ticket-legs (879 of 1,648) |
| P6: Protected Picks logged | **Cosmetic** | `:852`, `:867` hard-code `True` | Log leg-level evidence instead (§2) |
| P5: expected-miss budget | **No**, and the CLA-457 form should not ship | — | Use the value ratio as a shadow WARN (§5) |
| P9: Dabble team cap | — | — | Retired (§4) |

---

## 7. Caveats and what I could not verify

- **In-sample.** The 96¢ cut (CLA-394) and the one-per-player rule (CLA-457) were chosen on these same Dec 20–26 legs. P3's swap evidence rests on 5 slate dates, with SE clustered on 5 dates. Forward data (Dec 27+) is sealed and was not opened.
- **Substitute availability.** The pool is every leg placed that day. A substitute might have been bought later than the ticket, or in-game. Substitutes were chosen without looking at outcomes, but whether each was quotable at the ticket's placement time is not verified. The ticket timestamps (UUIDv7, CLA-407/459) could tighten this in a follow-up.
- **The pool is our own selection,** not the full Kalshi universe. A live swap would draw from a broader pool that hits at about its mid, so the ~+1 pp pool baseline might not carry over. That is another reason to read gains against the random-swap control.
- **Unfilled swaps** (192 of 1,127 P1 duplicates, 67 of 1,877 P3 legs) kept the old leg. In practice those slots would need a different player or game; the v2 `suggest_swap` returns `None` and logs it.
- **Hindsight dollars** are dominated by two tickets. Fill price is logged on only 99 of 277 tickets, and 137 have no logged multiple, so their fair-at-ask multiple was used with the fill haircut.
- **Dabble** grades come from CLA-112's regrade (box score or event match). 676 legs were `no_box` and 214 `no_ev_no_match`, so only 777 core legs with a mid enter the tests.
- **Line numbers** refer to `fast_parlay_placer.py` at 1,116 lines as read during this session. I could not run `git log` here (the command needed approval), so I have not verified whether the file changed after CLA-457.

---

## 8. Specification

### 8.1 Rules (all shadow-only; nothing changes the placer, gate, Dabble delivery or live model until Blaine says yes)

| Id | Rule | Exact test | Status |
|---|---|---|---|
| **R1 (P3)** | Swap `*PROT` YES < 96¢ | `side == yes and "PROT" in series and ask < 0.96` → `SWAP_PROT_LT96`. Substitute: a same-slate, non-vetoed leg whose unit is not on the ticket, with ask within 0.02 (then 0.05), nearest ask then highest ask. Prefer a `*PROT` rung ≥ 96¢ on a **different** player, never a tighter rung on the same player | Strongest lead. Forward test first |
| **R2 (P1)** | One leg per player | For player units with more than one leg, keep the highest-ask leg and mark the rest `SWAP_PLAYER_DUP`, then swap as in R1. If the player's safer rung is at its exposure cap, switch player | Shadow (z ≈ 1.1 outside `*PROT`) |
| **R3 (P2)** | Every YES player prop is `*PROT` with "designated as protected" | Mirrors `fast_parlay_placer.py:359-367` → `BLOCK_STD_YES_NOT_PROT[:TWIN|:NO_TWIN]` | Live already; compliance lint only |
| **R4 (P6)** | Protected-leg evidence row | Per ticket, log `n_yes_player_legs`, `n_prot_verified` (series has PROT and the rules text matched at quote time) and `pp_request` as sent. BLOCK only on `pp_request is False` or `n_prot_verified < n_yes_player_legs` | Spec; replaces the cosmetic flag |
| **R5 (P5′)** | Value ratio | `value_ratio = fill_eff(1/Π ask) · Π(mid/ask)`, mid = (bid+ask)/2; `WARN_LOW_VALUE_RATIO` if < 0.50; report `p_clean_mid` and `p_le1_miss_mid` | Shadow; check the top rung each wave |
| **R6 (P7 audit)** | Reuse-exemption telemetry | For each wave, log legs above `SHARED_LEG_CAP` that were exempted by `model_p − ask ≥ 0.05`, with their mid, and grade them after release | Shadow telemetry on the live exemption |
| **R7** | Dabble 16-leg lint | `len(slip) == 16` before delivery; no team cap | Keep; P9 retired |

### 8.2 Prototype

`CLA-484_scripts/cla484_practical_rule_audit_v2.py` (standard library). The main entry is `audit_ticket(ticket, pool=None, slate_prot_series=None, wave_copies=None, shared_cap=2)`. Each ticket has `legs`, and each leg has `ticker, side, ask, bid, unit, game, sport`. Pseudocode:

```
reasons = []
if ticket.protected_picks is False: BLOCK_PROTECTED_PICKS_OFF
elif ticket.protected_picks is None: LOG_PP_UNKNOWN
for leg: reasons += intrinsic_veto(leg)            # BLOCK_STD_YES_NOT_PROT, SWAP_PROT_LT96, BLOCK_NCAAB_LIVE_EXCLUSION
for unit with >1 leg and unit is a player: SWAP_PLAYER_DUP on all but the highest-ask leg
if pool given: for each SWAP/BLOCK leg: suggest_swap(old, ticket, pool) -> substitute or None
fair = 1/Π ask; mids = (bid+ask)/2; p_clean_mid, p_le1_mid = PoissonBinomial(mids)
value_ratio = fill_eff(fair) * Π(mid/ask); WARN_LOW_VALUE_RATIO if < 0.5; WARN_FILL_HAIRCUT if fair > 100
wave_copies[leg] > shared_cap -> WARN_WAVE_REUSE
verdict = BLOCK > SWAP > WARN > PASS (shadow only)
```

Tests: `python3 test_cla484_v2.py -v` gives 9 passed. The synthetic cases cover the `*PROT`/standard split, team YES allowed, a missing PP flag logged rather than blocked, duplicate plus sub-96¢ swap (substitute chosen correctly), value-ratio and P(≤1) arithmetic, team-unit parsing, and NCAAB. The two replays reproduce 1,877 / 1,127 / 1,318 / 1,162 / 146 on the 277 tickets, and no ticket blocks on PP absence alone.

### 8.3 Shadow output schemas

**Ticket row `cla484.practical_rule.audit.v2`**: `schema, ticket, label, slate_date, n_legs, n_games, max_legs_per_game, n_player_dup_legs, n_std_yes_not_prot, n_prot_lt96, n_ncaab, n_pad985, fair_mult_ask, p_clean_mid, p_le1_miss_mid, exp_miss_mid, pred_fill_eff, value_ratio, protected_picks, swaps[], n_swaps_unfilled, reasons[], verdict ∈ {PASS, WARN, SWAP, BLOCK}, shadow_only = true`.

**Swap row `cla484.practical_rule.swap.v1`** (one per suggested swap): `ts_pt, ticket, wave_label, reason (SWAP_PROT_LT96 | SWAP_PLAYER_DUP | BLOCK_STD_YES_NOT_PROT | BLOCK_NCAAB_LIVE_EXCLUSION), old_ticker, old_ask, old_bid, old_mid, new_ticker | null, new_ask, new_bid, new_mid, tol_used (0.02 | 0.05), pool_size_eligible, quote_ts_old, quote_ts_new`. Outcomes (`y_old`, `y_new`) are joined only after Blaine releases the slate.

**Wave row `cla484.reuse_exemption.v1`**: `wave_label, slate_date, ticker, copies, shared_cap, model_p, ask, mid, edge, exempted`.

---

## 9. Promotion criteria

1. **R1 (P3 swap)** needs all of:
   - shadow rows on at least **10 released slates after the seal is lifted** and at least 500 swap rows;
   - per-swap `(y_new − y_old) − (mid_new − mid_old)` above the same statistic for random swaps at **date-clustered t ≥ 3.0**, with the same sign in both forward halves;
   - ≤1-miss tickets after the swap above control on a one-sided paired test (p < 0.05);
   - one untouched holdout block of slates before sign-off;
   - Blaine's explicit yes.
2. **R2 (P1)** needs the same, measured on duplicates that are **not** sub-96¢ `*PROT`, with at least 300 swaps. In-sample it is z ≈ 1.1, so expect a long wait.
3. **R5 (value ratio)**: forward ≤1-miss and clean calibration at the mid by band, observed ÷ expected in [0.7, 1.3] on at least 60 tickets per band with ratio ≥ 0.5. Paper-test on single contracts and small tickets first.
4. **R3, R4, R7** are compliance lints that enforce standing orders. They need Blaine's yes and a replay showing zero false blocks on tickets the live placer accepts today.
5. **R6** is telemetry only. It needs no edge test until the exempted legs have 200+ graded rows.
6. **Multiple-testing ledger (this brief): 29 looks.**
   - 6 swap variants against controls;
   - 2 dollar variants;
   - 1 permutation test;
   - 5 P3 date cells;
   - 4 Dabble pair kinds;
   - 4 team-concentration cells;
   - 1 Dabble swap;
   - 4 value-ratio bands;
   - 2 fold splits.

   Only the P3 swap gain (z ≈ 7 on 5 dates) and the same-player permutation (p < 0.001) clear 3. Both had been flagged by earlier briefs before this one tested them.

---

## 10. Reproduction

See `CLA-484_scripts/README.md`. Run the passes in order: a1 → a2 → a3 → a4 → a5 (`a5_combined_swap_legs_dollars.py` with no arguments, then with `P1_dup+P3_prot_lt96 a6_p1p3_swap`) → tests. Outputs:

- `a1_join.json`, `legs484.jsonl` (10,953 joined ticket-legs with bid and mid);
- `a2_substitution_detail.json`, `a2_tickets_all4.jsonl`;
- `a3_parity_dependence.json`;
- `a4_dabble.json`;
- `a5_combined_swap.json`, `a6_p1p3_swap.json`.

Related: CLA-457 (rule under review), CLA-453 (placement quotes), CLA-394 (96¢ G1 gate), CLA-410/424 (leg reuse), CLA-463 (mid beats min(model, mid)), CLA-466 (Dabble floor), CLA-473/475 (model-edge selection null), CLA-112 (Dabble regrade).
