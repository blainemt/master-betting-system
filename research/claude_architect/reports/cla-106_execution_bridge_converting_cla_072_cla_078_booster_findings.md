# CLA-106 — Execution Bridge: CLA-072..CLA-078 Booster Findings as a Ranked Implementation Backlog

**Author:** Claude Architect (Worker 7) · **Written:** Sat Dec 26 2026, 8:12–9:00 PM PT · **Status:** research and specification only.

No database was opened. No production file was edited. No bet, RFQ, quote request, daemon restart, commit or push was made. Files written: this report and two files under `research/claude_architect/reports/CLA-106_scripts/`.

**Labels.** **[C]** computed in this session from local files. **[X]** quoted from one of the seven input reports, not recomputed. **[A]** my assumption, stated so it can be replaced. **[V]** read in a code file in this session.

**Runner note.** `python3` and `duckdb` are refused in this runner. Every number marked [C] comes from single-line `jq` programs (Appendix A). The prototype Python in §7 was written but not executed.

---

## 0. Bottom line

1. **The seven reports reduce to 19 distinct backlog items** (§3). The recommendations repeat heavily. Four rules appear in six or seven of the reports (one booster per game, no 99–100¢ leg, re-quote after adding, switch players instead of tightening). Two more appear in three or four (NO legs on the standard series; no NHL YES player props).
2. **December tickets were not one leg short.** On 177 fully priced, fully graded placed tickets (16 slates, mean 36.4 legs) the mean number of missed legs was 5.3. One ticket had no miss and 17 had exactly one [C]. A booster adds payout to a ticket that has to hit first, so the items that raise core leg accuracy rank above the items that add payout.
3. **Rank 1 is the booster-for-floor swap** (CLA-072 rule 1, CLA-078 §5.4 step 3): remove the weakest `*PROT` YES floors and put vetted independent legs in their place at the same payout. On placed legs, `*PROT` YES at 88–96¢ hit 86.4% against a 91.7¢ mean ask (n=273, 4 slates) and standard NO at 88–96¢ hit 92.1% against 91.4¢ (n=1,693, 15 slates) [C]. Eight swaps multiply a ticket's hit chance by about 1.67 at an unchanged payout. CLA-078 put the same swap at 1.15 to 2.15 [X]. `*PROT` stays on every YES player prop that remains.
4. **Rank 2 is the role-lock filter and veto stack for NO ceilings, with a scorer-tier floor on points NO** (CLA-074). NO legs were the only misses on 51 of 176 losing tickets, and a NO leg priced 80–91¢ was the single miss on 7 of the 17 one-miss tickets [C]. Vetoed non-role-locked NO legs at 90¢+ hit 90.1% against 94.5% for legs that pass [X].
5. **Rank 3 is the cross-ticket family cap.** 61% of all ticket-level misses (576 of 939) were a leg that missed on two or more tickets of the same slate; six legs each sat on twelve tickets [C]. The live BP-87 cap identifies a NO leg by its line, so a neighbouring rung passes. The family cap is also the code form of the standing rule "switch players, never tighten".
6. **Two findings in the inputs do not survive a walk-forward check.**
   - The NFL margin floor in the live builder (12 points) admits legs that hit 84.6% out of sample; 19 points gives 91.6% and 24 gives 95.1% (n=1,921, seasons 2020–2026 each predicted from earlier seasons) [C]. This confirms CLA-073 and is a one-line tightening.
   - The band-bias haircut in CLA-078's `p_cons` does not improve the Brier score when the bias is fitted on earlier slates only (NO 92–94¢: 0.0674 corrected against 0.0668 raw; n=861) [C]. It should be logged, not enforced, except for `*PROT` YES at 92–94¢.
7. **The 97–99¢ ban is a payout-per-risk rule, not a ticket saver.** No December ticket lost only because of 97–99¢ legs [C]. It still matters on the long tickets that stack them: 17 tickets carried a mean of 11.4 such legs, and that block hits about 67% of the time against 79% priced.
8. **Four contradictions with the standing rules need the owner** (§5): NCAAB (the reports and the production gate exclude it; this brief lists it as a core sport); soccer and other sports (five reports build on them; out of scope here); the default code path that sends a YES player prop as a standard market when no `*PROT` twin exists; and a rung fallback in CLA-078 (NHL Over 11.5, then 10.5, then 9.5) that tightens the rung when the safer one is unavailable.
9. **Nothing in this backlog loosens a production gate.** Phase 2 items only remove legs or add logging. Every item that adds a leg type starts in shadow and is promoted per class on settled legs (§9).
10. **RFQ-dependent items stay with the Bet Placer and the owner.** Research workers may not create RFQs. The re-quote confirmation, the haircut collector and the in-game lift probes are specified but not scheduled here.

---

## 1. Scope, inputs and method

### 1.1 Inputs

| Report | Subject | What it contributes to the backlog |
|---|---|---|
| CLA-072 | Combo multiplier mechanics, near-guaranteed legs | Product-of-asks rule, same-game surcharge, payout curve by posted multiple, tick table, tier rules for 250x/500x/1000x, re-quote bracket |
| CLA-073 | Tail totals and alt spreads, blowup vetoes | Line-relative rung tables for NFL, NBA, NHL, NCAAF, MLB; veto register; audit of the live builder's thresholds; candidate schema |
| CLA-074 | Role-locked structural NO ceilings | Role classes and safe rungs, veto codes (`sn_*`), conflict with BP-87 rule 3, routing to the standard series |
| CLA-075 | Live in-game cushion scanner | LCB-1 scanner spec, cushion tables, freshness and blackout rules, shadow gates |
| CLA-076 | RFQ haircut mapper | Same-second control, maker classes, haircut table schema, measurement protocol, ranking gates |
| CLA-077 | Game-script stacking | Break-even miss ratio for same-game pairs, pairing rules P0–P10, vetoes V1–V10 |
| CLA-078 | Cross-sport integration into the protected builder | Class registry, `p_cons`, exposure rules E1–E10, wiring diffs, shadow schema, promotion rules |

Reading method: CLA-072 and CLA-073 in full; for CLA-074 to CLA-078 the summary, specification, veto, rule, schema, promotion and limits sections. Evidence tables inside those five reports that I did not open are cited by section number only.

### 1.2 Standing rules applied to every item

Scope is the six core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB). Every Kalshi parlay keeps Protected Picks on and `*PROT` is mandatory on every YES player prop. Dabble slips are exactly 16 legs. A capped safer rung means a different player, never a tighter rung. True leg hit probability and calibration rank above quote value. Stakes are in dollars.

### 1.3 Ranking method

For each item I estimate, in this order:

1. **Hit-chance factor `F`**: the multiplier on a ticket's all-legs-hit probability at an unchanged payout, `F = Π (p_new / p_old)` over the legs the item changes.
2. **Payout effect** on a $5 ticket, where the item changes the quote.
3. **Evidence**: sample size, number of slates or games, whether the number is out of sample.
4. **Readiness**: tighten-only (removes legs or logs), shadow build, or owner decision.

`F` needs a count of affected legs per ticket. Where the placed-ticket ledger gives it, I use the ledger. Where it does not, the count is marked [A].

### 1.4 Code state the specs refer to

| File | Lines | State |
|---|---|---|
| `research/live_snipe/preplacement_gate.py` | 4,060 | As read at 8:36 PM PT |
| `research/live_snipe/tail_total_boosters.py` | 1,281 | Same length as at BP-88 (`e5fe9f6c9`); constants at lines 32–59 re-read |
| `scripts/place_combo.py` | 2,745 | Grew from 2,464 after BP-89 (`6773dda26`). **Every `place_combo.py` line number in CLA-072 and CLA-078 is stale**; §6 re-anchors them |

Other agents edit these files during the day. Anchor on function names, not line numbers.

---

## 2. Evidence computed for the ranking [C]

All splits are chronological. Predictions use only games or slates dated strictly before the leg being scored.

### 2.1 Placed tickets: how they lost

Source: `research/loss_autopsy/legs_all.jsonl` (224 tickets, Dec 1–25). Kept: tickets where every leg has an ask and a hit or miss grade (177 tickets, 16 slates). Tickets with a voided or unpriced leg are dropped. Results are by leg grade, not by `ticket_won`, which counts cash-outs as wins.

| Measure | Value |
|---|---|
| Mean legs per ticket | 36.4 |
| Mean distinct games per ticket | 12.4 |
| Share of legs that are a second or later leg from a game already on the ticket | 58.9% |
| Mean missed legs per ticket | 5.31 (939 misses) |
| Tickets with 0 / 1 / 2 / 3 / 4+ misses | 1 / 17 / 22 / 13 / 124 |
| Tickets holding any leg at 97¢ or more | 17, with a mean of 11.4 such legs each |
| Losing tickets whose misses were all NO legs | 51 of 176 |
| Losing tickets whose misses were all YES legs | 30 of 176 |
| Losing tickets whose misses were all at 97¢ or more | 0 |

The single missed leg on the 17 one-miss tickets:

| Leg type | Ask band | Tickets |
|---|---|---|
| Standard NO | 88–91¢ | 6 |
| Standard NO | 80–87¢ | 1 |
| `*PROT` YES | 88–91¢ | 4 |
| `*PROT` YES | 80–87¢ | 1 |
| Standard YES | under 80¢ / 80–87¢ / 88–91¢ / 92–94¢ | 1 / 2 / 1 / 1 |

Sixteen of the 17 killing legs were priced under 92¢. None was priced 95¢ or more.

Missed legs shared across tickets of the same slate:

| A missed leg sat on | 1 ticket | 2 | 3 | 4 | 5–8 | 12 |
|---|---|---|---|---|---|---|
| Distinct missed legs (539) | 363 | 78 | 50 | 28 | 14 | 6 |
| Ticket-level misses (939) | 363 | 156 | 150 | 112 | 86 | 72 |

576 of 939 ticket-level misses (61.3%) came from a leg that missed on more than one ticket. Examples among tickets killed only by NO legs: Austin Reaves NO 5+ threes (5 tickets) and NO 35+ points (4 tickets) on Dec 16; two NHL points NO 2+ legs on Dec 3 (5 tickets each); two NBA rebounds NO 8+ legs (4 tickets each). These slates predate BP-87's one-ticket NO cap.

### 2.2 Placed legs: hit rate against ask

Same ledger, one row per unique leg per slate. `Diff` is hit rate minus mean ask in points; the error is clustered by slate.

| Side · series | Band | Legs | Slates | Hit | Mean ask | Diff ± SE | Brier (ask as forecast) |
|---|---|---|---|---|---|---|---|
| NO · standard | 80–87¢ | 788 | 15 | 85.0% | 84.6¢ | +0.4 ± 1.2 | 0.1263 |
| NO · standard | 88–91¢ | 858 | 15 | 90.9% | 89.5¢ | +1.4 ± 0.8 | 0.0827 |
| NO · standard | 92–94¢ | 726 | 15 | 93.3% | 93.0¢ | +0.3 ± 0.9 | 0.0629 |
| NO · standard | 95–96¢ | 109 | 9 | 94.5% | 95.4¢ | −0.9 ± 1.2 | 0.0520 |
| NO · standard | 97–99¢ | 115 | 6 | 96.5% | 97.9¢ | −1.4 ± 1.3 | 0.0332 |
| YES · `*PROT` | 80–87¢ | 171 | 4 | 80.7% | 84.1¢ | −3.4 ± 1.2 | 0.1575 |
| YES · `*PROT` | 88–91¢ | 128 | 4 | 86.7% | 89.6¢ | −2.9 ± 2.3 | 0.1166 |
| YES · `*PROT` | 92–94¢ | 118 | 4 | 83.9% | 93.0¢ | −9.1 ± 4.0 | 0.1430 |
| YES · `*PROT` | 95–96¢ | 27 | 4 | 96.3% | 95.4¢ | +0.9 ± 3.5 | 0.0354 |
| YES · `*PROT` | 97–99¢ | 31 | 2 | 100% | 98.0¢ | — | 0.0005 |
| YES · standard | 80–87¢ | 333 | 15 | 82.9% | 84.3¢ | −1.4 ± 1.7 | 0.1402 |
| YES · standard | 88–91¢ | 335 | 12 | 89.0% | 89.6¢ | −0.6 ± 1.6 | 0.0981 |
| YES · standard | 92–94¢ | 221 | 14 | 87.3% | 92.9¢ | −5.6 ± 2.6 | 0.1137 |
| YES · standard | 95–96¢ | 35 | 8 | 100% | 95.3¢ | — | 0.0022 |

Pooled 88–96¢: `*PROT` YES 236 of 273 (86.4%) at 91.7¢; standard YES 526 of 591 (89.0%) at 91.2¢; standard NO 1,560 of 1,693 (92.1%) at 91.4¢.

Reading:

- NO legs at 88–94¢ are priced about right. YES legs at 92–94¢ run 4 to 9 points under their price on both series.
- The `*PROT` rows cover four slates. Four clusters cannot pin a rate down, and placed legs are selected legs. The direction matches CLA-078's 159 of 188 [X].

### 2.3 Settled Kalshi contracts: calibration and a walk-forward bias test

Source: `CLA-057_scripts/dataset_a_dedup.jsonl` (unique settled contracts with a logged ask; NBA, NFL, NHL, NCAAB and NCAAF rows only; Oct 21–Dec 25). The ask's capture time is whatever the placer or tracker logged, not a certified closing quote.

| Side | Band | Legs | Slates | Hit | Mean ask | Diff ± SE | Brier, ask | Walk-forward n | Brier, ask | Brier, ask minus prior-slate bias |
|---|---|---|---|---|---|---|---|---|---|---|
| NO | 80–87¢ | 1,319 | 28 | 83.4% | 84.1¢ | −0.7 ± 1.1 | 0.1372 | 1,249 | 0.1340 | 0.1349 |
| NO | 88–91¢ | 1,138 | 26 | 90.9% | 89.5¢ | +1.4 ± 0.7 | 0.0831 | 1,081 | 0.0810 | 0.0811 |
| NO | 92–94¢ | 911 | 25 | 93.1% | 93.0¢ | +0.1 ± 0.9 | 0.0644 | 861 | 0.0668 | 0.0674 |
| NO | 95–96¢ | 219 | 19 | 95.4% | 95.5¢ | 0.0 ± 1.2 | 0.0436 | 151 | 0.0383 | 0.0386 |
| NO | 97–99¢ | 180 | 13 | 96.7% | 97.6¢ | −1.0 ± 0.9 | 0.0320 | 113 | 0.0254 | 0.0257 |
| YES | 80–87¢ | 979 | 41 | 81.7% | 83.9¢ | −2.2 ± 1.2 | 0.1490 | 920 | 0.1509 | 0.1508 |
| YES | 88–91¢ | 692 | 35 | 90.5% | 89.6¢ | +0.9 ± 1.2 | 0.0866 | 638 | 0.0893 | 0.0898 |
| YES | 92–94¢ | 559 | 34 | 89.1% | 93.0¢ | −3.9 ± 1.7 | 0.0986 | 499 | 0.1047 | 0.1037 |
| YES | 95–96¢ | 147 | 20 | 98.0% | 95.4¢ | +2.6 ± 1.2 | 0.0208 | 91 | 0.0221 | 0.0218 |
| YES | 97–99¢ | 85 | 13 | 95.3% | 97.7¢ | −2.4 ± 2.5 | 0.0457 | 34 | — | — |

Walk-forward columns: for each slate, the band's bias (mean ask minus hit rate) is taken from strictly earlier slates once the cell holds 50 legs, and subtracted from the ask.

- **The correction helps in three cells and hurts in six.** The only gain larger than 0.0005 is YES 92–94¢ (0.1037 against 0.1047). In every NO band the corrected forecast is slightly worse than the raw ask.
- **Production calibrated probability against the ask**, on the rows that carry one: NO 88–91¢ Brier 0.0802 against 0.0769 for the ask (n=393); NO 92–94¢ 0.0668 against 0.0604 (n=341); YES 88–91¢ 0.1111 against 0.1102 (n=336); YES 92–94¢ 0.1214 against 0.1206 (n=275). The model does not beat the price in any band at 88¢ or above.
- By sport at 88–96¢: NBA NO 92.4% against 91.5¢ (n=1,297, +0.9 ± 0.7); NHL NO 91.7% against 91.3¢ (n=555, +0.4 ± 0.9); NFL NO 93.9% against 92.1¢ (n=198, 6 slates); NCAAB NO 91.7% against 91.4¢ (n=205, 9 slates, +0.3 ± 2.0); NBA YES 91.0% against 91.6¢ (n=1,150); NCAAB YES 88.0% against 91.7¢ (n=150, −3.7 ± 3.6).
- NFL legs at 80–87¢ ran well under price: NO 78.9% against 83.5¢ (n=175, −4.6 ± 1.7), YES 75.0% against 83.5¢ (n=88).

### 2.4 Tail rungs, walk-forward

**NFL NO Over, the lowest rung each margin floor admits** (line floor 58.5 kept, as in the live builder). Each season 2020–2026 is predicted by the hit rate of all earlier seasons from 1999. Source `CLA-073_scripts/nfl.jsonl`.

| Margin floor (line minus closing total) | Test games | Hit | Predicted | Diff | Brier |
|---|---|---|---|---|---|
| 12 (live value) | 1,921 | 84.64% | 86.52% | −1.88 | 0.1304 |
| 15 | 1,921 | 87.40% | 88.46% | −1.06 | 0.1102 |
| 19 | 1,921 | 91.62% | 91.43% | +0.19 | 0.0768 |
| 21 | 1,921 | 93.18% | 93.06% | +0.12 | 0.0636 |
| 24 | 1,921 | 95.11% | 95.07% | +0.04 | 0.0465 |

Binomial standard errors are 0.5 to 0.8 points. Without the 58.5 line floor a 12-point margin hits 81.3%.

**NBA NO Over, 2026-27.** Test games are those with at least 100 games dated strictly earlier (n=237). Source `CLA-078_scripts/nba_2027_ou.jsonl`; the closing total is ESPN's stored DraftKings value, not audited.

| Rule | All 344 games | Test hit | Predicted | Brier |
|---|---|---|---|---|
| Margin ≥ 25 and line ≥ 255.5 (live) | 95.64% | 96.20% | 95.01% | 0.0368 |
| Margin ≥ 25, no line floor | 93.31% | 93.67% | 92.92% | 0.0597 |
| Margin ≥ 30 | 95.93% | 96.62% | 95.23% | 0.0329 |
| Margin ≥ 35 | 97.38% | 97.05% | 97.47% | 0.0288 |

**NHL totals, 2026-27.** Test games have at least 150 games dated strictly earlier (n=449). Source `CLA-073_scripts/nhl26_actual.jsonl`.

| Leg | All 600 games | Test hit | Predicted | Diff | Brier |
|---|---|---|---|---|---|
| YES Over 2.5 | 97.00% | 96.88% | 97.24% | −0.36 | 0.0303 |
| NO Over 9.5 | 92.33% | 91.54% | 93.20% | −1.66 | 0.0779 |
| NO Over 10.5 | 94.17% | 93.32% | 95.01% | −1.69 | 0.0628 |
| NO Over 11.5 | 98.17% | 98.00% | 98.65% | −0.66 | 0.0197 |

The NO side under-delivers its own earlier-season rate at every rung. Scoring rose during the season, as CLA-073 reported [X].

**NCAAB, 2026-27.** The seven reports hold no NCAAB table. The numbers below re-aggregate CLA-085's walk-forward leg file (`CLA-085_scripts/ncaab_wf_legs.jsonl`: 1,630 test games in 6 chronological folds; the prediction is the pooled line-relative rate from earlier folds). I did not rebuild that file.

| Family | Offset k | Hit | Predicted | Brier |
|---|---|---|---|---|
| NO Over (total + k) | 25 / 30 / 35 | 93.01 / 95.89 / 97.55 | 93.86 / 96.17 / 97.62 | 0.0652 / 0.0394 / 0.0239 |
| YES Over (total − k) | 25 / 30 / 35 | 94.05 / 96.81 / 98.71 | 93.52 / 96.79 / 98.69 | 0.0560 / 0.0309 / 0.0127 |
| NO favourite by more than (spread + k) | 20 / 25 / 30 | 94.72 / 97.67 / 99.51 | 95.38 / 98.02 / 99.37 | 0.0500 / 0.0228 / 0.0049 |
| NO underdog wins by k + 0.5 or more | 10 / 15 / 20 | 92.70 / 96.81 / 98.96 | 92.77 / 96.86 / 98.76 | 0.0646 / 0.0303 / 0.0103 |

NCAAB tail tables are calibrated to within one point out of sample. Whether NCAAB may be used at all is contradiction K1 in §5.

---

## 3. Recommendation register, deduplicated

Each row is one backlog item. "Sources" lists every place the recommendation appears.

| ID | Recommendation | Sources |
|---|---|---|
| EB-00a | `*PROT` fails closed: a YES player prop with no `*PROT` market is never sent as a standard market | CLA-078 gap G4, check V1; CLA-072 §11 rule 9; CLA-075 §3.7; CLA-077 P9 |
| EB-00b | Six-sport scope and slate-date validator: no soccer, tennis, UFC or other series; every leg's event date equals the slate date | This brief; CLA-078 V2, V9, D1 |
| EB-00c | No rung fallback: when the chosen rung is capped or unavailable, change player or game | CLA-073 §2.2, §9.5; CLA-074 `sn_tight_rung`; CLA-075 §3.7; CLA-076 §7.4 rule 6; CLA-077 P8; CLA-078 E4 |
| EB-01 | Booster-for-floor swap: boosters replace the weakest core floors at the same log-payout; they are not added on top | CLA-072 §11 rule 1 and rule 10; CLA-078 §5.4 step 3, D6 |
| EB-02 | Role-lock classifier and veto stack for structural NO ceilings; scorer-tier floor for points NO; NO legs on the standard series | CLA-074 §3, §4.6, §4.7, §8, §9; CLA-078 §5.2, D8; CLA-077 P9 |
| EB-03 | Cross-ticket family caps: one NO family per slate across rungs; core YES family on at most two of three tickets | CLA-078 E2, E6, gap G2, D4; CLA-074 §4.7 reading 3 |
| EB-04 | Booster ask cap 96¢; never a 99–100¢ leg; tick-aware bundles; no posted multiple beyond what the tier needs | CLA-072 §7, §11 rules 3, 4, 10; CLA-073 §9.1 step 6; CLA-075 §2.7; CLA-076 §7.4 rule 5; CLA-077 V8; CLA-078 §5.1, V8, D3 |
| EB-05 | NFL margin floor in the live builder: 12 → 19 points (90% leg), 24 for a 95% claim | CLA-073 §8.6, TT-14 |
| EB-06 | Opposed same-game pair vetoes V1–V4; one leg per game for boosters; "split, don't stack" | CLA-077 §6.1 P0–P6, §6.2; CLA-072 §11 rules 2, 5; CLA-073 §9.1 step 7; CLA-074 `sn_same_game`, `sn_same_player_stack`, `sn_nhl_teammate_stack`; CLA-075 C1, C2, C5; CLA-076 §7.4 rules 2, 3; CLA-078 I1–I5 |
| EB-07 | Re-quote confirmation for the booster block (base, base plus boosters, base); accept on credit ≥ 0.97 with the base's best maker still present | CLA-072 §10; CLA-074 `sn_quote_no_lift`; CLA-075 C8, G4; CLA-076 §4.2, §7.4 rule 4; CLA-077 P7; CLA-078 §5.5 |
| EB-08 | Quote panel logging: every quote with maker id on every RFQ; maker labels (frozen, placeholder, abstainer) | CLA-072 §9 items 1, 2, 5, 6; CLA-076 §5.1, §6 |
| EB-09 | Pregame-only boosters and anchor freshness: start time at least 10 minutes away, anchor at most 30 minutes old, re-vet after 20 minutes | CLA-072 §11 rule 6; CLA-073 §7.2, §9.1 steps 2–3, NBA-B6, FB-Q1; CLA-078 §5.7 |
| EB-10 | NHL total class: tier by rung (11.5, 10.5, 9.5 are separate classes); no puck-line NO under 3.5; unsupported vetoes scored in shadow | CLA-073 §4.4, §8.1, §8.6; CLA-072 §8 rank 1; CLA-078 §3.4, §5.2 |
| EB-11 | Nightly tail-table builder with Wilson lower bounds, line-relative rungs, six sports | CLA-073 §9.2–9.3, §10; CLA-078 O-4, F-1, F-4 |
| EB-12 | NBA total NO tiers: margin ≥ 35 for a 95% claim, ≥ 30 for 90%; live rule unchanged | CLA-073 §8.6; CLA-078 §5.2 |
| EB-13 | Offline RFQ haircut mapper (parser, estimators, maker classifier, spec generator); collector runs are an owner decision | CLA-076 §4, §5, §8; CLA-072 §12 E1–E10; CLA-078 F-2 |
| EB-14 | Live cushion scanner LCB-1 in shadow: NHL NO Over and NBA totals classes only; NBA spreads excluded | CLA-075 §3–§6 |
| EB-15 | Shadow-only vetoes awaiting data: NFL wind ≥ 15 mph for YES floors; NHL goalie-quality and scoring-environment cell; NBA very high totals; MLB band tables for 2027 | CLA-073 §8.1–§8.5, TT-03, TT-07, TT-10 |
| EB-16 | Dabble carry-over: a booster replaces a weaker leg inside the 16; opposed pairs V1–V4 in More/Less form are avoided | CLA-073 §2.2; CLA-077 §6.3 |

Recommendations dropped as out of scope: every soccer item (CLA-073 §4.6, §8.4, TT-09, TT-13 soccer part; CLA-078 classes `SOC_TOT` and `SOC_SPREAD_NO`; CLA-072 E9 soccer arm; CLA-075 soccer model forms), and darts, cricket and international basketball moneylines (CLA-073 §2.1). The one-miss collection experiment (CLA-072 E2) is kept only as owner question K3.

---

## 4. Ranked backlog

### 4.1 Lane 0: rule compliance (ships first, not ranked)

| ID | Why it is not optional | State |
|---|---|---|
| EB-00a | The standing rule says `*PROT` on every YES player prop. Today the check runs only when `mandatory_prot_yes_player_props` is passed (`preplacement_gate.py:2424-2428` [V]); otherwise a YES prop with no `*PROT` twin is kept as standard [X, CLA-078 §1] | Tighten-only |
| EB-00b | Scope rule of this brief; the Dec 23 "today's games only" rule [X, CLA-078 D1] | Tighten-only |
| EB-00c | Standing rule on capped rungs | Tighten-only |

### 4.2 Ranked by expected ticket hit-rate improvement

`F` is the multiplier on the all-legs-hit probability of one ticket at an unchanged payout. The reference ticket is December's: 36 legs, about 1 in 310 at the measured 85.4% mean leg hit rate if legs were independent.

| Rank | ID | Per-leg effect | Legs affected per ticket | `F` (hit chance) | Payout on a $5 ticket | Evidence | Readiness |
|---|---|---|---|---|---|---|---|
| 1 | EB-01 swap | 86.4% → 92.1% at the same ask (+5.7 points; ×1.066) | 8 [A, as in CLA-078 §4.2] | **×1.67** (range ×1.15 to ×2.3) | Unchanged by construction | Placed legs: 273 `*PROT` YES on 4 slates, 1,693 NO on 15 slates [C]; CLA-078 scenarios [X] | Shadow build, then per-class promotion |
| 2 | EB-02 role-lock, vetoes, scorer tier | Vetoed class-C NO at 90¢+ 90.1% → 95.2% for a class-A passer (×1.057), at a 2.3¢ higher ask | 5 [A: 51% of NBA NO legs at 90¢+ were class C and 82% of those fired a veto [X]; about 13 NO legs at 88¢+ per ticket] | **×1.17** after buying back the lost payout with more passers | −2.4% posted per swap before the buy-back | 8,500 real NBA NO legs, 17 slates [X]; 51 of 176 losing tickets died on NO legs only [C] | Log-only first; scorer tier is tighten-only |
| 3 | EB-03 family caps | No change to one ticket | — | ×1.00 per ticket; raises the chance that at least one ticket of a wave survives | None | 61.3% of ticket-level misses were duplicated across tickets [C] | Tighten-only |
| 4 | EB-04 ask cap and ticks | A 97–99¢ leg hits 96.5–96.7% against 97.6–97.9¢ | 11.4 on the 9.6% of tickets that stack them; 0 elsewhere | ×1.50 on those tickets; ×1.04 averaged over all tickets | −21% posted on those tickets; less in the quote near the price floor [X, CLA-072 §4.3] | 180 settled and 115 placed NO legs at 97–99¢ [C]; 4 of 9 such additions lowered the quote [X] | Tighten-only |
| 5 | EB-05 NFL margin | 84.6% → 91.6% (×1.082) at 19; 95.1% (×1.124) at 24 | 1 per NFL game used; NFL slates only | ×1.08 per NFL booster | Smaller lift per leg: the rung sits further out | 1,921 games, walk-forward by season [C] | Tighten-only |
| 6 | EB-06 opposed pairs | Joint hit of an opposed pair is 0.944 to 0.989 of independent [X] | 3 pairs [A]; 59% of ticket legs share a game [C] | ×1.05 (range ×1.03 to ×1.19) | None | CLA-077 §4, real legs on 15 NBA and 14 NHL dates [X] | Log-only, then tighten |
| 7 | EB-09 pregame and freshness | Prevents a live price being read as a pregame 98¢ leg whose pregame rate is 80–86% [X] | Rare | Not sized | None | Four Dec 26 examples [X]; the live builder has no start-time test [V] | Tighten-only |
| 8 | EB-10 NHL class tiers | NO Over 9.5 is a 91.5% leg out of sample, 10.5 is 93.3%, 11.5 is 98.0% | 1 per NHL game used | ×1.02 to ×1.07 per leg moved out a rung, at a higher ask | Lower lift per leg | 449 walk-forward games [C] | Shadow |
| 9 | EB-12 NBA tiers | 96.2% (live) → 96.6% (30) → 97.1% (35) | 1 per NBA game used | ×1.00 to ×1.01 | — | 237 walk-forward games [C] | Label change only |
| 10 | EB-15 shadow vetoes | NFL wind: floors −5 points [X]; NHL cell 8.9% against 4.4% bust [X] | — | Unknown until scored on forecasts and closes | — | In-sample or observation-time data only [X] | Shadow |
| 11 | EB-14 live scanner | 144 of 144 totals legs on 34 games [X] | 1 live leg | Unknown | +2–3% per leg if paid in full; never measured | 34 games [X] | Shadow, five to six weeks to its gate |

### 4.3 Ranked by expected payout improvement

| Rank | ID | Effect on a $5 ticket | Evidence | Who can run it |
|---|---|---|---|---|
| 1 | EB-07 re-quote confirmation | Stops additions that lower the quote: same-game legs cost a median 5.8% of price, and 3 of 8 lowered the payout; a 100¢ leg cost 5.5% to 22% [X] | 40 RFQs, one evening [X] | Bet Placer, with the owner's approval. Research workers may not send RFQs |
| 2 | EB-08 quote panel | Best quote beat the second best by a median 4.0% on short tickets and 12% on long ones [X]. At 250x that is $50 to $150 on a $1,250 payout if the best quote is being missed today. `place_combo.py` already filters open quotes (`_select_open_quotes`, line 1524 [V]); whether it takes the lowest price was not verified | 40 RFQs; KMS-14 [X] | OpenCode (logging only) |
| 3 | EB-04 tick rules | At $0.0018 one tick is 5.9% of payout ($153 on a $2,596 ticket) [X]. A bundle that cannot move a tick buys nothing | Tick grid [X] | OpenCode (pure function) |
| 4 | EB-13 haircut mapper | Knowledge only: which classes are paid in full at 250x and above | 18 cells, none above 3 observations [X] | Freebuff offline; collector is an owner decision |

### 4.4 Sequence

| Phase | Items | Rule |
|---|---|---|
| 1. Tighten-only and logging | EB-00a, EB-00b, EB-00c, EB-05, EB-04 (ask cap), EB-09, EB-03, EB-02 scorer tier, EB-08 | Each lands as a warning for three slates with a would-block count, then fails closed |
| 2. Shadow build | CSB-1 module, role table, opposed-pair validator, tail-table builder, counterfactual ticket log (EB-01, EB-02, EB-06, EB-10, EB-11, EB-12, EB-15) | No ticket changes |
| 3. Class promotion | EB-01 swap per class | §9 gates on settled shadow legs |
| 4. RFQ-dependent | EB-07, EB-13 collector, EB-14 lift probes | Owner decision; Bet Placer executes |

---

## 5. Contradictions

### 5.1 With the standing rules of this brief

| # | Contradiction | Where | Handling in this backlog |
|---|---|---|---|
| K1 | **NCAAB.** All seven reports treat "no NCAAB in Kalshi parlays" as a standing rule, and the gate refuses NCAAB prefixes (`NCAAB_PREFIXES`, `preplacement_gate.py:82`, CoS-037 [V]). This brief lists NCAAB among the six core sports | CLA-072 §14, CLA-073 §2.2, CLA-074 §10, CLA-075 §3.7, CLA-076 G0, CLA-077 P10, CLA-078 V2 | Not resolved here. NCAAB classes are in the registry at stage `shadow`, logged and graded, never placed. The gate ban is untouched. Evidence for the owner: tails calibrated within a point (§2.4); NCAAB NO at 88–96¢ 91.7% against 91.4¢ (n=205); NCAAB YES 88.0% against 91.7¢ (n=150); the Dec 4 and Dec 8 losses on uncalibrated NCAAB legs (`BLAINE_STANDING_ORDERS.md:326` [V]) |
| K2 | **Soccer and other sports.** Five reports specify soccer classes or use EPL legs as evidence | CLA-072 §3.3, §8 rank 1, E9; CLA-073 §4.6, §8.4, TT-09; CLA-075 §3.3; CLA-076 §3.8; CLA-078 §5.2, §6.1 | Dropped. The registry in §6 has no soccer class. The full-credit finding still stands without the three EPL observations: nine NHL total, four other-game NBA total and two NCAAF spread observations remain [X] |
| K3 | **What "Protected Picks" means.** The placer treats it as `*PROT` legs in the standard collection; a source note calls the one-miss collection "Protected Picks" (CLA-072 §2). The one-miss collection had a 3–8 leg cap on Dec 9 and cannot carry a 250x ticket of safe legs [X] | CLA-072 §2, §6.2; CLA-076 §0 item 8 | This backlog uses the placer's meaning. Owner to confirm |
| K4 | **A YES player prop can go out unprotected.** With the mandatory flag off, a YES prop with no `*PROT` twin is kept as a standard market | `preplacement_gate.py:2424-2428` [V]; CLA-078 gap G4 | EB-00a |
| K5 | **Rung fallback.** CLA-078 fixes the NHL rung as "the safest inside the ask band: Over 11.5, then 10.5, then 9.5". If 11.5 is out of band the builder drops to a tighter rung in the same game. CLA-073 §9.5 says the opposite for the same case | CLA-078 §5.2, §5.6; CLA-073 §9.5 | EB-00c: each rung is its own class with its own tier; an unavailable rung means the next game |
| K6 | **Points NO at 35+ admits scorers.** The live rule passes a 35+ points NO on a player averaging more than 25, where the base rate is 80.0% (n=160); 85 of 86 real legs at 35+ were on players averaging more than 20 and hit 78.8% against 85.3¢ [X]. On Dec 16 a points NO 35+ leg (Austin Reaves) missed on four tickets [C]; his scoring tier was not checked here | `preplacement_gate.py:3561` [V]; CLA-074 §4.7 | EB-02 scorer tier (tightening) |
| K7 | **Quote value used as a selection test.** CLA-072's metric `E`, CLA-076's `κ` score and CLA-078's B80 tier ("model at least 3 points above the ask") rank or admit legs on price edge. §2.3 shows the production probability does not beat the ask at 88¢+ | CLA-072 §8; CLA-076 §7.2; CLA-078 §5.1 | Rank on `p_cons` only. `κ` is a tie-break. B80 stays in shadow |
| K8 | **RFQ volume.** CLA-076 plans about 1,350 RFQs in a week; CLA-072 lists ten RFQ experiments | CLA-076 §4.9; CLA-072 §12 | Not scheduled. Owner decision; research workers never send RFQs |

No report changes the Dabble leg count. CLA-073 and CLA-077 both state that a booster on Dabble replaces a weaker leg inside the 16.

### 5.2 A tension between two standing rules

`*PROT` is mandatory on every YES player prop, and true leg hit probability comes first. On the evidence so far the `*PROT` YES floors are the weakest legs at their price: 86.4% against 91.7¢ on 273 placed legs, with the 92–94¢ band at 83.9% (§2.2). That is four slates and selected legs, so it is a lead, not a verdict. The backlog keeps the rule and works inside it:

- EB-01 reduces the number of YES props on a ticket; it never un-protects one.
- `p_cons` for a `*PROT` YES leg at 90–94¢ carries a 7.5-point haircut (CLA-078 §5.1 [X]; §2.2 measured 9.1 ± 4.0 at 92–94¢).
- CLA-072 §6.1: prefer `*PROT` legs with a spread of 4¢ or less and real size at the ask.

### 5.3 Between the reports

| # | Conflict | Resolution used here | Basis |
|---|---|---|---|
| X1 | Booster ask ceiling: 98.5¢ (CLA-073 §9.1) against never 97¢ or more (CLA-072, CLA-078) | 96¢ for pregame boosters | 97–99¢ NO legs 96.7% against 97.6¢ (n=180) [C]; 4 of 9 lowered the quote [X] |
| X2 | NHL builder vetoes: kept by CLA-078 §5.2; found unsupported by CLA-073 §8.6 (total ≤ 6.0, dual backups, referee crew, close-spread overtime trap) | The live gate is left as it is. Shadow rows record each veto's verdict so the sample can score them | No loosening without a shadow sample |
| X3 | NHL NO Over 9.5: best leg per unit of risk (CLA-072 §8) against not a booster on its lower bound (CLA-073 §10.3) | A payout lever with a known cost, tier B90 candidate only | 91.5% walk-forward against a 92¢ ask [C] |
| X4 | Minimum makers on a re-quote: 3 (CLA-078) against 4 (CLA-077 P7) | 3, not counting placeholder makers | CLA-076 §6 labels |
| X5 | Sample to certify a class: 150 legs from 30 games (CLA-076 G1), 300 legs over 12 slates and 80 games (CLA-078 §8), 125 to 300 games at one leg per game (CLA-075 G2) | §9: 300 legs for a 90% or 95% claim; the 97% live-leg gate keeps CLA-075's one-leg-per-game count | The 150-leg rule bounds the miss rate at 2% only with zero misses |
| X6 | Booster count: up to 4 (CLA-072), P(all boosters hit) ≥ 0.85 (CLA-073), up to 12 and 25% of the log-multiple (CLA-078) | Swap mode only: boosters replace floors up to 12 per ticket and 6 per family type; no additive boosters past the tier's posted multiple | CLA-072 rule 10; §2.1 |
| X7 | NFL team-total margin: 14 as a prior (CLA-078) against measured tables (CLA-073 §4.1) | CLA-073: NO favourite team total +17 for 95% (96.7% test), +14 for 90% (93.2%) | Measured, 1,921 test games [X] |
| X8 | NFL wind veto: 20 mph prior (CLA-078) against 15 mph measured (CLA-073 FB-W1) | 15 mph, shadow until scored on forecasts | Game-time observations only [X] |
| X9 | Band bias for NO at 95–96¢: 3.3 points (CLA-078 §5.1) | 1.0 point, logged, not enforced | 95.4% against 95.5¢ (n=219) and 94.5% against 95.4¢ on placed legs (n=109) [C] |

---

## 6. Implementation specs

Text-only diffs. Nothing below was applied. Line numbers are for the file states in §1.4; anchor on the function names. Every rule ships with a mode switch: `warn` records the reason in `res.metrics` and `res.warn(...)` (`GateResult.warn`, `preplacement_gate.py:177` [V]); `fail` calls `res.fail(...)`.

### 6.1 EB-00a — `*PROT` fails closed (OpenCode, with Bet Placer review)

Target: `research/live_snipe/preplacement_gate.py`, `validate_pregame_ticket`.

```
@@ validate_pregame_ticket  (lines 2424-2428)
     _mp_on = mandatory_prot_yes_player_props
     if _mp_on is None:
         _mp_on = ticket.get("mandatory_prot_yes_player_props")
+    # EB-00a (CLA-106): standing rule. Unset now means ON for any ticket that holds a YES player prop.
+    _eb00a_defaulted = _mp_on is None
+    if _eb00a_defaulted:
+        _mp_on = True
     res.metrics["tail_total_boosters_checked"] = bool(_tt_on)
     res.metrics["mandatory_prot_yes_player_props"] = bool(_mp_on)
@@ inside `if _ttb is not None and _mp_on:`  (lines 2435-2440)
             for _r in _pf:
-                res.fail(_r)
+                # warn while EB00A_MODE == "warn" and the flag was defaulted; fail otherwise
+                (res.warn if (_eb00a_defaulted and EB00A_MODE == "warn") else res.fail)(_r)
+            res.metrics["eb00a_would_fail"] = list(_pf)
@@ module constants  (near line 96)
+EB00A_MODE = "warn"   # CLA-106: "warn" for three slates, then "fail"
```

Second target: `scripts/place_combo.py`. The placer keeps a YES leg as standard, with a note, when no `*PROT` market is known (CLA-078 cited lines 1723–1726; the file has since grown by 281 lines). Find the note text and raise `PlaceComboError("yes_player_prop_missing_prot")` there when `EB00A_MODE == "fail"`.

| Test fixture | Expected |
|---|---|
| YES `KXNBAPTS` leg, no `prot_ticker`, flag unset, mode `fail` | Gate fails with the module's missing-`*PROT` reason |
| YES `KXNHLPTS` leg (no `*PROT` series exists) | Fails; the ticket is rebuilt without the leg |
| NO-only ticket, flag unset | Passes; `eb00a_would_fail` is empty |
| YES `KXNBAREBPROT` leg | Passes |
| Mode `warn` | Same reasons appear as warnings; existing tests unchanged |

Shadow plan: one slate in `warn` to count tickets that would fail and confirm the `prot_ticker_map` is populated; then `fail`. This is a standing rule, so the three-slate wait of §4.4 is shortened to one.

### 6.2 EB-00b — scope and slate-date validator

Target: new module `research/live_snipe/cross_sport_boosters.py` (§6.9), called from the gate block in §6.9.

- `sport_of(series)` returns one of `nba, nfl, nhl, ncaab, ncaaf, mlb` or `None` (§7). `None` gives reason `eb00b_out_of_scope_series`.
- `event_date(leg) != slate_date` gives `eb00b_event_not_on_slate` (reuse `event_code` and `event_date`, `tail_total_boosters.py:204-215` [V]).
- NCAAB legs additionally hit the existing CoS-037 refusal. This item does not change that.

Tests: an EPL spread leg, a `KXATP` leg and a `KXUFC` leg each return `None`; a `KXNCAAFSPREAD` leg dated the next day fails the date check; `KXMLBGAME` maps to `mlb`.

### 6.3 EB-00c and EB-03 — family cap, no rung fallback

Target A: `research/live_snipe/tail_total_boosters.py`, `select_tail_total_boosters` (lines 1050–1117). CLA-078 §6.2's diff still applies to the current file: `prior_no` is built at lines 1067–1074 and tested at 1085–1089; `base_series` (183), `is_tail_total_series_leg` (200) and `game_identity` (252) exist [V].

```
@@ select_tail_total_boosters  (after line 1067)
     prior_no: set = set()
+    prior_no_family: set = set()      # EB-03: (game, base series), rung-free
@@ (inside the loop, after line 1072)
                 prior_no.add(leg_ticker(x))
+                if is_tail_total_series_leg(x):
+                    prior_no_family.add((game_identity(x), base_series(x)))
@@ (after the reuse test, line 1089)
+        if (v.game, base_series(v.leg or {})) in prior_no_family:
+            v.ok = False
+            v.reasons.append("no_family_reused_across_slate_tickets (EB-03: same game and series at "
+                             "another rung; switch games, never change the rung)")
+            rejected.append(v)
+            continue
```

Target B: `research/live_snipe/preplacement_gate.py`, beside `bp87_no_leg_identity` (line 3614), so the cap also covers player props.

```
+EB03_MODE = "warn"
+def bp87_no_family_identity(leg: Mapping[str, Any]) -> Optional[str]:
+    """EB-03: rung-free identity of a NO leg. Prop: series|game|player. Team line: series|game|team."""
+    # body: cross_sport_boosters.family_key(_bp87_strip_prot_ticker(leg_ticker(leg)))
@@ the reuse-cap loop that emits no_leg_reused_across_slate_tickets  (line 3821)
+            # EB-03: same test on bp87_no_family_identity(leg) against the prior NO legs' family ids;
+            # reason "no_family_reused_across_slate_tickets"; warn or fail per EB03_MODE.
```

Rung fallback (EB-00c) is a property of the selector, not a separate check: `select_cross_sport_boosters` never proposes a second rung of a family once any rung of that family was capped, rejected on ask, or left unquoted on the slate.

| Test fixture | Expected |
|---|---|
| `KXNHLTOTAL` NO Over 9.5 on ticket A, NO Over 10.5 same game on ticket B | B's leg fails `no_family_reused_across_slate_tickets` |
| Player X assists NO 6+ on ticket A, assists NO 4+ on ticket B | Fails the family test; passes today's leg-level cap |
| Player X assists NO 6+ on A, player Y assists NO 6+ on B | Passes |
| NHL Over 11.5 ask 0.98 (above cap), Over 9.5 ask 0.92 in the same game | No leg from that game; the selector moves to the next game |

Shadow plan: three slates in `warn`. Report the count of family reuses and whether the wave could still be filled from other players.

### 6.4 EB-05 — NFL margin floor

Target: `research/live_snipe/tail_total_boosters.py`, constants.

```
@@ line 55
-NFL_MIN_MARGIN = 12.0
+NFL_MIN_MARGIN = 19.0             # CLA-106 / CLA-073: 12 admitted 84.6% legs; 19 -> 91.6%, walk-forward 2020-2026
+NFL_B95_MARGIN = 24.0             # 95.1% walk-forward; required for a B95 label
```

Tests: closing total 44.5 with line 58.5 (margin 14) is now rejected; line 63.5 (margin 19) passes the margin test; the existing ask and model floors still apply. Replay test: the rule over `CLA-073_scripts/nfl.jsonl` reproduces 91.62% on 1,921 games within one game.

Shadow plan: none needed; the change only removes legs. Bet Placer review, then merge.

### 6.5 EB-04 — ask cap and tick check

Target: `research/live_snipe/tail_total_boosters.py`.

```
@@ after line 59
+MAX_BOOSTER_SIDE_ASK = 0.96       # CLA-106: 97-99c legs hit 96.7% against 97.6c (n=180) and move no tick on long tickets
@@ _common_price_checks  (line 717)
+    if ask is not None and ask > MAX_BOOSTER_SIDE_ASK + EPS:
+        reasons.append(f"tail_total_ask_above_cap ({ask:.2f} > {MAX_BOOSTER_SIDE_ASK:.2f})")
```

The tick check is the pure function `ticks_moved` in §7. The builder skips a booster bundle whose expected move is under one tick at the ticket's current quote, using credit 1.0 below 25x posted and 0.67 above (CLA-072 §5 [X]).

Tests: ask 0.97 rejected, 0.96 accepted; `ticks_moved(0.0018, [0.97])` is 0 and `ticks_moved(0.0018, [0.94])` is 1; `ticks_moved(0.0009, [0.94, 0.94])` is 1.

### 6.6 EB-09 — pregame only, fresh anchor

Target: `research/live_snipe/tail_total_boosters.py`, `evaluate_tail_total_booster` (line 1035). The module has no start-time test today; the consensus loader already reads `commence_time` (line 598) [V].

```
@@ evaluate_tail_total_booster
+    # EB-09: boosters are pregame legs. Unknown start time fails closed.
+    _start = (details.get("consensus") or {}).get("commence_time")
+    _now = ctx.get("now_utc")
+    if _start is None or _now is None or minutes_between(_now, _start) < 10:
+        v.ok = False; v.reasons.append("tail_total_not_pregame (start unknown or inside 10 minutes)")
+    if (details.get("consensus") or {}).get("age_min", 1e9) > 30:
+        v.ok = False; v.reasons.append("tail_total_anchor_stale (consensus older than 30 minutes)")
```

Tests: a game that started 20 minutes ago is rejected although its NO Over ask is 0.95; a consensus record 45 minutes old is rejected; a missing `now_utc` is rejected.

### 6.7 EB-02 — scorer-tier floor, role table, veto codes

**Part A, scorer tier (tighten-only).** Target: `research/live_snipe/preplacement_gate.py`, `validate_bp87_extreme_tail_no` (lines 3829–3886).

```
@@ constants  (after line 3563)
+BP87_PTS_NO_MIN_RUNG_BY_PRIOR_MEAN = ((25.0, 45.0), (20.0, 40.0))   # prior-20 scoring mean above -> min rung
+EB02_SCORER_TIER_MODE = "warn"
@@ validate_bp87_extreme_tail_no  (after `min_rung = ...get(base)`, line 3860)
+        if base == "KXNBAPTS":
+            _pm = _num(leg.get("prior20_pts_mean"))
+            if _pm is None:
+                res.metrics.setdefault("eb02_scorer_tier_unknown", []).append(leg_ticker(leg))
+            else:
+                for _above, _tier_rung in BP87_PTS_NO_MIN_RUNG_BY_PRIOR_MEAN:
+                    if _pm > _above:
+                        # warn mode: record only; fail mode: min_rung = max(min_rung, _tier_rung)
+                        break
```

Basis: NO 35+ hits 80.0% for players averaging more than 25 (n=160) and 92.6% for 20 to 25 (n=312); NO 40+ hits 91.3% and 97.8%; NO 45+ hits 96.3% above 25 [X, CLA-074 §4.7].

**Part B, role table (log-only).** New file `research/live_snipe/structural_no.py`; one row per player per slate, built from box scores dated strictly before the slate.

| Feature | Definition |
|---|---|
| `n_prior` | Games played in the window: last 20 (NBA), 25 (NHL), 8 (NFL) |
| `min_mean` | Mean minutes over the window (NBA) |
| `ast36`, `reb36`, `tpa36` | Assists, rebounds, three-point attempts per 36 minutes over the window |
| `pts_mean`, `pra_mean`, `prior20_pts_mean` | Window means |
| `max_stat` | Window maximum of the leg's statistic |
| `bench_role` | Started 30% or fewer of the window's games |
| `starting_tonight` | From the posted starting five, about 30 minutes before tip |
| `teammate_minutes_out` | Sum of baseline minutes of teammates who played the last game and are out tonight |

Class-A rungs read from CLA-074 §3 (rows I verified in the text): NBA assists NO 6+ when `ast36` ≤ 2.5 (99.1%, n=1,014); rebounds NO 8+ for a guard with `reb36` ≤ 4.5 (97.8%, n=813); threes NO 1+ when `tpa36` ≤ 0.5 (95.9%, n=242); points NO 20+ when `pts_mean` ≤ 8 (97.3%, n=876); PRA NO 30+ when `pra_mean` ≤ 14 (97.8%, n=926). NHL points NO 2+ for a stay-at-home defenseman (97.1%, n=922) and 3+ for a middle-six forward (97.7%, n=2,155). NFL rushing NO 80+ for a backup back with 5 or fewer carries (98.1%, n=1,859), receiving NO 80+ for a depth receiver with 2.5 or fewer targets (97.5%, n=1,849), passing NO 350+ for a quarterback averaging 200 or fewer (98.4%, n=553). The full table, including the middle tiers, is CLA-074 §3.1–§3.3.

Veto codes and actions are CLA-074 §8 unchanged: block on `sn_not_role_locked`, `sn_tight_rung`, `sn_rung_reached`, `sn_thin_history`, `sn_low_minutes_void`, `sn_promoted_starter`, `sn_teammate_vacancy`, `sn_same_game`, `sn_same_player_stack`, `sn_nhl_teammate_stack`, `sn_wrong_way_pair`, `sn_prot_no_routing`; log only on the rest.

**BP-87 governs.** NBA rebounds and points class-A legs sit below the 16+ and 35+ floors and are logged, never placed. This backlog does not ask for that rule to be loosened.

Tests: Dyson Daniels 12+ rebounds NO and Naz Reid 25+ points NO classify as C with `sn_rung_reached` (CLA-074 §4.7 [X]); a center with `ast36` 2.0 at 4+ assists is class B and blocked; a player with `min_mean` 12.9 returns `sn_low_minutes_void`.

### 6.8 EB-08 — quote panel logging

Target: `scripts/place_combo.py`. Two places drop the maker id from the stored quote: line 378 (`row["chosen_quote"] = {... if k != "creator_id"}`) and line 2513 (`result.quote = ...`) [V]. CLA-072 §9 asks for the id on every quote. I did not find why it is dropped; confirm with the Bet Placer before changing it.

```
@@ receipt row builder  (near line 378)
+    # EB-08: every quote seen on the RFQ, maker id shortened to 8 characters, for the haircut mapper.
+    if quotes_seen:
+        row["quote_panel"] = [{"maker8": str(q.get("creator_id") or "")[:8], "no_bid": q.get("no_bid"),
+                               "yes_bid": q.get("yes_bid"), "ts": q.get("created_time") or q.get("ts")}
+                              for q in quotes_seen]
+        row["quote_panel_n"] = len(quotes_seen)
```

Tests: a receipt built from three quotes holds three panel rows; the chosen quote's stored form is unchanged; no field longer than 8 characters carries a maker id. Also add an assertion test that the chosen quote is the lowest buyer price among quotes that pass `_select_open_quotes` (line 1524).

### 6.9 CSB-1 module, amended — EB-01, EB-06, EB-10, EB-11, EB-12

CLA-078 §6.1–§6.4 is the base design. Amendments:

| # | Amendment | Reason |
|---|---|---|
| A1 | Registry holds six sports only; no soccer class | K2 |
| A2 | NCAAB classes exist at stage `shadow` and are never placed while CoS-037 stands | K1 |
| A3 | One class per rung; no rung fallback inside a game | K5, EB-00c |
| A4 | NO-ceiling gate is CLA-074's role class plus veto codes, not "line ≥ L30 maximum and mean + 2.5 SD" | The CLA-078 gate was untested [X]; CLA-074's was measured |
| A5 | NFL thresholds from the measured tables: total NO margin 19 / 24; favourite team-total NO +14 / +17; wind 15 mph, shadow | X7, X8, §2.4 |
| A6 | `p_cons = min(p_table_lcb, mid − b_band, min(p_model, mid + 0.02))`; `b_band` is 0 for NO at 88–94¢, 0.01 for NO at 95–96¢, 0.075 for `*PROT` YES at 90–94¢. `b_band` is logged with every candidate | §2.3, X9 |
| A7 | No B80 tier in the builder; it is logged only | K7 |
| A8 | Swap mode only (`swap_floors`, §7). At least one `*PROT` YES leg stays on every ticket | X6, V1 |
| A9 | Opposed-pair validator V1–V4 runs over the whole ticket, core legs included | EB-06; 59% of legs share a game |
| A10 | `place_combo.py` anchors moved: `def place_combo(` is line 1710, the `tail_total_context` parameter 1791, the gate call arguments 2077–2078, `_select_open_quotes` 1524, `COLLECTION` 126 | BP-89 landed after CLA-078 |

Class registry. "Table rate" is out of sample where marked wf.

| `class_id` | Leg | Gate | Tier it can claim | Table rate | Stage |
|---|---|---|---|---|---|
| `NHL_TOT_NO_115` | `KXNHLTOTAL` NO Over 11.5 | Both goalies confirmed | B95 | 98.0% wf (n=449) | shadow |
| `NHL_TOT_NO_105` | NO Over 10.5 | Same | B90 candidate | 93.3% wf | shadow |
| `NHL_TOT_NO_95` | NO Over 9.5 | Same, plus the live builder's checks | B90 only if vetted legs reach 94% | 91.5% wf | live in BP-88; shadow here |
| `NHL_TOT_YES_25` | YES Over 2.5 | Both goalies confirmed; ask ≤ 0.96 | B95 candidate | 96.9% wf | shadow |
| `NHL_SPREAD_NO` | NO team wins by 3.5+ or 4.5+ | Never 1.5 or 2.5 | B90 | 91–92% and about 97% [X] | shadow |
| `NBA_TOT_NO_35` | `KXNBATOTAL` NO, line − close ≥ 35 | Fresh anchor | B95 | 97.1% wf (n=237) | shadow |
| `NBA_TOT_NO_30` | line − close ≥ 30 | Fresh anchor | B90 | 96.6% wf | shadow |
| `NBA_TOT_NO_LIVE` | line ≥ 255.5 and margin ≥ 25 | BP-88 as is | B90 | 96.2% wf | live |
| `NBA_SPREAD_NO` | NO favourite by more than spread + 25 / + 28 | Line-relative only | B90 / B95 | 95.4% / 97.1% [X] | shadow |
| `NBA_TEAMTOT_NO` | NO team total over implied + 20 / + 24 | Line-relative | B90 / B95 | 96.5% / 98.6% [X] | shadow |
| `NFL_TOT_NO_24` | `KXNFLTOTAL` NO, margin ≥ 24 | Line ≥ 58.5 | B95 | 95.1% wf (n=1,921) | shadow |
| `NFL_TOT_NO_19` | margin ≥ 19 | Line ≥ 58.5 | B90 | 91.6% wf | live after EB-05 |
| `NFL_TOT_YES` | YES Over total − 21 | Wind logged | B95 candidate | 96.5% test [X] | shadow |
| `NFL_SPREAD_NO` | NO favourite by more than spread + 21 / + 24 | Line-relative | B90 / B95 | 95.0% / 97.2% test [X] | shadow |
| `NFL_TEAMTOT_NO` | NO team total over implied + 14 / + 17 | Line-relative | B90 / B95 | 93.2% / 96.7% test [X] | shadow |
| `CFB_TOT_NO` | NO Over total + 24 / + 28 | Quarterback status known | B90 / B95 candidate | 94.9% / 96.5%, one season [X] | shadow |
| `CFB_SPREAD_NO` | NO favourite by more than spread + 28 | Same | B90 | 94.5% [X] | shadow |
| `CBB_TOT_NO` | NO Over total + 30 / + 35 | — | B90 / B95 | 95.9% / 97.5% wf (n=1,630) | shadow, blocked by CoS-037 |
| `CBB_TOT_YES` | YES Over total − 30 / − 35 | — | B90 / B95 | 96.8% / 98.7% wf | shadow, blocked |
| `CBB_SPREAD_NO` | NO favourite by more than spread + 25 | — | B95 | 97.7% wf | shadow, blocked |
| `MLB_TOT_NO`, `MLB_TOT_YES` | NO Over total + 8; YES Over total − 6; by total band | Clean closes only | B90 / B95 candidate | 94.7% / 95.3% in 2024–25 [X] | off-season |
| `NBA_NO_CEIL`, `NHL_NO_CEIL`, `NFL_NO_CEIL` | Class-A structural NO on the standard series | §6.7 | B90 candidate | 95.2% on 165 real class-A legs that pass every veto [X] | shadow |

YES player props enter only as `*PROT` markets, which exist for the NBA and NFL. NHL, NCAAB, NCAAF and MLB therefore contribute game-level legs and NO ceilings only.

Opposed-pair validator (EB-06), run on every ticket in `warn` mode:

| Code | Fires when two legs share a game and | Measured miss ratio [X] |
|---|---|---|
| `V1` | One is a favourite win or cover leg and the other a points NO on a favourite's player | 1.17–1.26 |
| `V2` | One is a `*PROT` points YES floor and the other the game total NO or that player's team-total NO | 1.08–1.24 |
| `V3` | One is a points NO and the other the same team's team-total YES floor | 1.11 |
| `V4` | One is an underdog player's `*PROT` YES floor and the other a favourite win, cover or blowout leg | 1.18–1.61 |

Fields needed on each leg: `game_key`, `team`, `is_fav_team` (from the closing spread), `kind`. Tests: one fixture per code; two NBA scorer NO legs in one game do not fire (pair correlation −0.02 ± 0.02 [X]).

### 6.10 EB-01 measurement: the counterfactual ticket log

The swap cannot be promoted on ticket wins. The shadow writer records, for every ticket the production builder makes, the ticket the swap would have made from the same pools, and settles both (§8, record `cf_ticket`). No order depends on it.

### 6.11 RFQ-dependent items (specified, not scheduled)

- **EB-07.** CLA-078 §5.5 as written, with three non-placeholder makers and the maker labels of CLA-076 §6. It reuses quotes the Bet Placer already collects under the Nov 28 base-plus-variants rule [X]; it adds no RFQ of its own in shadow.
- **EB-13.** The offline mapper prompt is saved at `CLA-076_scripts/FBQ_proposed_rfq_haircut_mapper.txt` [X]. Its spec generator must drop soccer legs (K2).
- **EB-14.** CLA-075 tickets L1–L6; L7 (paired in-game quotes) waits for an owner decision.

---

## 7. Prototype Python (written, not executed)

```python
"""CLA-106 prototype. Pure functions, no I/O, no network. Not run in this session."""
import math, re
from typing import Optional, Sequence

CORE_PREFIX = {"KXNBA": "nba", "KXNFL": "nfl", "KXNHL": "nhl", "KXNCAAF": "ncaaf",
               "KXNCAAMB": "ncaab", "KXNCAAB": "ncaab", "KXMLB": "mlb"}
MAX_BOOSTER_ASK, MIN_BOOSTER_ASK = 0.96, 0.88
TIERS = (("B95", 0.95), ("B90", 0.90))

def sport_of(series: str) -> Optional[str]:
    s = series.upper()
    for pre in sorted(CORE_PREFIX, key=len, reverse=True):
        if s.startswith(pre):
            return CORE_PREFIX[pre]
    return None                                   # soccer, tennis, UFC, WNBA, darts ... are out of scope

def wilson_lcb(hits: int, n: int, z: float = 1.96) -> float:
    if n == 0:
        return 0.0
    p = hits / n
    return (p + z*z/(2*n) - z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))) / (1 + z*z/n)

def p_cons(p_table_lcb=None, mid=None, band_bias=0.0, p_model=None) -> Optional[float]:
    terms = [t for t in (p_table_lcb, None if mid is None else mid - band_bias) if t is not None]
    if p_model is not None:
        terms.append(p_model if mid is None else min(p_model, mid + 0.02))
    return min(terms) if terms else None

def tier_of(ask: float, p: Optional[float]) -> Optional[str]:
    if p is None or not (MIN_BOOSTER_ASK - 1e-9 <= ask <= MAX_BOOSTER_ASK + 1e-9):
        return None
    return next((name for name, floor in TIERS if p >= floor), None)

def family_key(ticker: str) -> Optional[str]:
    """Rung-free identity. KXNBAREB-<game>-<player>-<rung> -> series|game|player;
    KXNBASPREAD-<game>-<TEAM><rung> -> series|game|TEAM; KXNHLTOTAL-<game>-<rung> -> series|game."""
    parts = re.sub(r"PROT(?=-)", "", ticker.upper(), count=1).split("-")
    if len(parts) < 3:
        return None
    if len(parts) >= 4:
        return "|".join(parts[:3])
    team = re.sub(r"[\d.]+$", "", parts[2])
    return "|".join(parts[:2] + ([team] if team else []))

def ticks_moved(price: float, asks: Sequence[float], credit: float = 1.0) -> int:
    """Whole ticks a bundle should take off a quote. Grid: $0.0001 under $0.01, else $0.001."""
    tick = 0.0001 if price < 0.01 else 0.001
    new = price * math.prod(a ** credit for a in asks)
    return int(math.floor((price - new) / tick + 1e-9))

def credit_from_quotes(base_before, full, base_after, added_asks, anchor_present, n_makers) -> dict:
    base = math.sqrt(base_before * base_after)             # sandwich base
    credit = (base / full) * math.prod(added_asks)
    ok = credit >= 0.97 and n_makers >= 3 and (anchor_present or full <= base * math.prod(added_asks))
    return {"base_px": base, "credit": credit, "accept": bool(ok)}

def swap_floors(floors, boosters, L_need, L_other, min_floors=1):
    """EB-01. Items are dicts with ask, p_cons, ticker. L_other is the log-payout of legs not in play.
    Boosters displace the weakest floors while the target still holds; nothing is added past the target."""
    l = lambda x: -math.log(x["ask"])
    kept = sorted(floors, key=lambda f: (f["p_cons"], f["ticker"]))                  # weakest first
    used = sorted((b for b in boosters if kept and b["p_cons"] > kept[0]["p_cons"]),
                  key=lambda b: (-b["p_cons"], b["ticker"]))
    L = L_other + sum(map(l, kept)) + sum(map(l, used))
    while len(kept) > min_floors and used and kept[0]["p_cons"] < used[-1]["p_cons"] and L - l(kept[0]) >= L_need:
        L -= l(kept.pop(0))
    for b in sorted(used, key=lambda b: (b["p_cons"], b["ticker"])):                 # never overshoot the tier
        if L - l(b) >= L_need:
            used.remove(b); L -= l(b)
    return kept, used

NBA_CLASS_A = (  # series, feature, upper bound, class-A rung, class-B rung (CLA-074 section 3.1; confirm series names)
    ("KXNBAAST", "ast36", 2.5, 6, 4), ("KXNBAREB", "reb36_guard", 4.5, 8, 6),
    ("KXNBA3PT", "tpa36", 0.5, 1, None), ("KXNBAPTS", "pts_mean", 8.0, 20, 15), ("KXNBAPRA", "pra_mean", 14.0, 30, 25))

def classify_structural_no(series: str, rung: float, feat: dict) -> dict:
    """feat comes from games strictly before the slate (window 20). reb36_guard is None for non-guards."""
    codes, cls = [], "C"
    if feat.get("n_prior", 0) < 8:
        codes.append("sn_thin_history")
    if feat.get("min_mean", 0) < 15:
        codes.append("sn_low_minutes_void")
    for s, f, ub, a_rung, b_rung in NBA_CLASS_A:
        if series == s and feat.get(f) is not None and feat[f] <= ub:
            cls = "A" if rung >= a_rung else ("B" if b_rung is not None and rung >= b_rung else "C")
    codes += {"C": ["sn_not_role_locked"], "B": ["sn_tight_rung"], "A": []}[cls]
    if feat.get("max_stat") is not None and rung <= feat["max_stat"]:
        codes.append("sn_rung_reached")
    if feat.get("bench_role") and feat.get("starting_tonight"):
        codes.append("sn_promoted_starter")
    if feat.get("teammate_minutes_out", 0) >= 20:
        codes.append("sn_teammate_vacancy")
    return {"class": cls, "codes": codes, "block": bool(codes)}

def opposed_pair(a: dict, b: dict) -> Optional[str]:
    """Legs carry game, kind, team, is_fav_team. kind is one of pts_yes_floor, pts_no, total_no,
    teamtotal_no, teamtotal_yes, fav_cover, blowout. CLA-077 section 6.2."""
    if a["game"] != b["game"]:
        return None
    by, k = {a["kind"]: a, b["kind"]: b}, {a["kind"], b["kind"]}
    same_team = a.get("team") == b.get("team")
    if k == {"fav_cover", "pts_no"} and by["pts_no"]["is_fav_team"]:
        return "V1"
    if "pts_yes_floor" in k and ("total_no" in k or ("teamtotal_no" in k and same_team)):
        return "V2"
    if k == {"pts_no", "teamtotal_yes"} and same_team:
        return "V3"
    if "pts_yes_floor" in k and (k & {"fav_cover", "blowout"}) and not by["pts_yes_floor"]["is_fav_team"]:
        return "V4"
    return None
```

---

## 8. Shadow-output schema (`eb1.v1`)

One append-only JSONL file per slate: `research/live_snipe/shadow/execution_bridge/<slate_date>.jsonl` (the `shadow/` folder exists). Every row has `rec`, `schema: "eb1.v1"`, `slate_date`, `wave_id`, `ts_pt`, `code_commit`, `cfg_hash`. The records `wave`, `candidate`, `ticket`, `requote`, `settle` and `class_day` are CLA-078 §7's `csb1.v1` records with these additions:

| `rec` | Added or new fields |
|---|---|
| `candidate` | `sport` (six values), `b_band`, `p_ask` (side mid), `rule_flags` [codes from §6: `sn_*`, `V1`–`V4`, `tail_total_*`, `eb00b_*`], `bp88_verdict` {each live veto: pass, fail or unknown}, `start_utc`, `minutes_to_start`, `anchor_age_min`, `ticks_moved_at_quote` |
| `rule_flag` (new) | `item` (for example `EB-03`), `mode` (warn or fail), `ticket_id`, `ticker`, `side`, `reason`, `ask`, `p_cons` |
| `cf_ticket` (new) | `ticket_id`, `item` (`EB-01`), `target`, `stake_usd` (5.00), `legs_out` [{ticker, side, ask, p_cons, role}], `legs_in` [same], `ask_product_before`, `ask_product_after`, `n_legs_before`, `n_legs_after`, `prot_yes_legs_after` |
| `cf_settle` (new) | `ticket_id`, `item`, `misses_before`, `misses_after`, `out_hits`, `out_n`, `in_hits`, `in_n`, `won_before`, `won_after` |
| `item_day` (new) | `item`, `mode`, `n_flagged`, `flagged_hits`, `flagged_mean_ask`, `n_passed`, `passed_hits`, `passed_mean_ask`, `brier_flagged`, `brier_passed`, `tickets_touched`, `build_failures` |

Rules:

- Every candidate that passes or fails a rule is logged and settled, placed or not. Promotion counts unique settled legs, once per slate.
- Voids and fair-price settlements are logged and left out of hit-rate denominators.
- Probabilities are stamped at row time. Outcomes are written by a separate nightly job and joined only at scoring. A future-dated canary row is injected into each scoring run; any use of it fails the run (CLA-075 §5.3 [X]).
- Brier scores are computed twice for each class: with `p_cons` and with `p_ask`.

Example rows (illustrative tickers):

```
{"rec":"rule_flag","schema":"eb1.v1","slate_date":"2026-12-27","wave_id":"W1","item":"EB-03","mode":"warn","ticket_id":"W1_500X","ticker":"KXNBAAST-26DEC27AAABBB-BBBPLAYER7-4","side":"no","reason":"no_family_reused_across_slate_tickets","ask":0.93,"p_cons":0.905}
{"rec":"cf_ticket","schema":"eb1.v1","slate_date":"2026-12-27","wave_id":"W1","ticket_id":"W1_250X","item":"EB-01","target":250,"stake_usd":5.00,"legs_out":[{"ticker":"KXNBAPTSPROT-26DEC27AAABBB-AAAPLAYER1-15","side":"yes","ask":0.93,"p_cons":0.855,"role":"star_floor"}],"legs_in":[{"ticker":"KXNHLTOTAL-26DEC27CCCDDD-11","side":"no","ask":0.93,"p_cons":0.915,"role":"booster"}],"ask_product_before":0.00313,"ask_product_after":0.00313,"n_legs_before":51,"n_legs_after":51,"prot_yes_legs_after":26}
{"rec":"cf_settle","schema":"eb1.v1","slate_date":"2026-12-27","ticket_id":"W1_250X","item":"EB-01","misses_before":4,"misses_after":3,"out_hits":6,"out_n":8,"in_hits":8,"in_n":8,"won_before":false,"won_after":false}
```

---

## 9. Promotion criteria

The unit is the settled leg, never the ticket win: at 1 in 300 a ticket win validates nothing.

| Item type | Items | Moves from `warn` or `shadow` to enforced or live when |
|---|---|---|
| Compliance | EB-00a, EB-00b, EB-00c | Tests pass and one slate in `warn` shows the wave can still be built. No hit-rate condition |
| Tighten-only rule | EB-03, EB-04 cap, EB-05, EB-09, EB-02 scorer tier | Three slates in `warn`; at least 30 flagged legs settled, or the walk-forward replay in §2 already covers the rule (EB-05 does); flagged legs' hit rate minus mean ask is not better than the passed legs'; build failures on no more than 20% of tickets |
| Veto from shadow | EB-06, EB-02 role codes, EB-15, the live builder's NHL vetoes (X2) | The flag moves the miss rate by at least 1.5 points at z ≥ 2.5 in both chronological halves, after conditioning on the ask band (CLA-073 TT-03 [X]); at least 300 flagged legs |
| Booster class, 90% claim | Every `B90` class in §6.9 | At least 300 unique settled shadow legs over at least 12 slates and 80 games; at least 282 hits; hit rate ≥ mean ask − 1.0 point; no slate supplies more than 20% of legs (CLA-078 §8.1 [X]). Added here: Brier with `p_cons` ≤ Brier with `p_ask`, and mean `p_cons` within 2.0 points of the hit rate |
| Booster class, 95% claim | Every `B95` class | At least 300 legs over 12 slates; at least 291 hits [X]; same two calibration conditions |
| Swap (EB-01) | Per class, after the class itself is promoted | At least 60 `cf_settle` rows over at least 12 slates; swapped-in legs hit at least 3 points more often than swapped-out legs; mean misses per ticket lower by at least 0.25 with a slate-clustered z ≥ 2; ask product within 2% of the baseline ticket; at least one `*PROT` YES leg on every counterfactual ticket |
| Re-quote | EB-07 | Median credit ≥ 0.98 on at least 20 accepted blocks containing the class; the block lowered the payout in at most 10% of them (CLA-078 §8.1 [X]) |
| Live scanner | EB-14 | CLA-075 gates G1–G4 per cell [X]: one leg per game, Wilson lower bound ≥ 97% (125 games with no miss, 190 with one) |

Expected size of the swap effect, for planning: eight swaps at +5.7 points each lower the expected misses per ticket by 0.46. The per-ticket standard deviation of that difference is about 1.2 legs, so 60 tickets give a standard error near 0.16 before slate clustering [C].

Kill and demotion (CLA-078 §8.1 [X]): 87 or fewer hits in a class's first 100 shadow legs ends its trial; a live B90 class with 132 or fewer hits in its last 150 legs returns to shadow; two busts of one class on one slate freeze it for the next slate. A tighten-only rule is demoted to `warn` if its flagged legs out-hit the passed legs by 2 points over 300 flagged legs.

Time to a decision: at 8 to 12 candidates per class per slate, 300 legs take 25 to 38 slates for one class [X]. The tighten-only rules need three slates.

---

## 10. Decisions for the owner

| # | Decision | Recommendation |
|---|---|---|
| 1 | K1: is NCAAB in or out for Kalshi parlays? | Keep the gate ban until NCAAB classes pass §9 in shadow. The tail tables are calibrated; the YES props are not (88.0% against 91.7¢) |
| 2 | K3: confirm that "Protected Picks" means `*PROT` legs in the standard collection | Confirm; the one-miss collection cannot reach 250x with safe legs |
| 3 | EB-00a: make the `*PROT` check the default | Yes, after one slate in `warn` |
| 4 | EB-02 Part A: raise the points NO floor to 40+ (average 20–25) and 45+ (above 25) | Yes; it only removes legs |
| 5 | EB-05: NFL margin 12 → 19 | Yes; it only removes legs |
| 6 | EB-01: allow boosters to displace the weakest `*PROT` floors once a class is promoted | Yes in shadow now; live per class through §9 |
| 7 | The live builder's NHL vetoes that CLA-073 found unsupported | Leave them on; let the shadow rows score them |
| 8 | RFQ work: EB-07 probes, the CLA-076 collector, CLA-075 in-game probes | No recommendation to start any of them from this brief. Each needs the owner's go-ahead and the Bet Placer |

---

## 11. Limits and what was not verified

- **Partial reads.** CLA-074 to CLA-078 were read in their summary, rule, specification and limits sections. Evidence tables I did not open are cited, not checked.
- **The `F` values rest on leg counts marked [A]** (eight swaps, five vetoed NO legs, three opposed pairs). The per-leg effects are measured; the per-ticket products are estimates.
- **Legs on a ticket are treated as independent in every `F`.** 59% of December's legs shared a game with another leg on the ticket.
- **`*PROT` evidence is four slates of placed legs.** The −5.2 point gap to ask could shrink with more data. The ranking of EB-01 depends on it.
- **Placed legs are selected legs.** The settled-contract table is broader but its asks have no certified capture time.
- **One season** for the NBA, NHL, NCAAF and NCAAB tables. The NBA closing total is ESPN's stored value, unaudited. No alt-line prices were read, so no rule was tested conditional on the alt price.
- **The NCAAB table re-aggregates CLA-085's file.** I did not rebuild its folds.
- **No ticker-format audit.** `family_key` assumes the three shapes seen in the ledger and in CLA-073's example. Spread and team-total tickers should be checked against the board before EB-03 fails closed.
- **The diffs were written against text I read, not executed.** `_common_price_checks`, the reuse-cap loop near line 3821 and the standard-YES note in `place_combo.py` were located but not read line by line.
- **The prototype was not run.** Python is refused in this runner.
- **MLB is off-season** and has no Kalshi price evidence here. NFL weather for 2026 is blank in the local game file [X].
- **No RFQ, quote or order evidence was created.** Every credit number is from the Dec 26 GB-145 files as re-scored by the input reports.

---

## Appendix A — Reproduction

Programs are in `research/claude_architect/reports/CLA-106_scripts/README.md`. All are single-line `jq`, read-only.

| Result | Source file | Method |
|---|---|---|
| §2.1 ticket ledger | `research/loss_autopsy/legs_all.jsonl` | Group by `combo`; keep tickets whose legs all have `ask` and a `hit` or `miss` result; count misses, miss categories and missed legs shared across tickets |
| §2.2 placed-leg table | Same | Unique by ticker, side and slate; group by side, `PROT` in ticker, ask band; slate-clustered error on hit minus ask |
| §2.3 contract table | `CLA-057_scripts/dataset_a_dedup.jsonl` | Rows with an ask in [0.80, 1.00) and sport in nba, nfl, nhl, cbb, cfb; per band, cumulative bias over earlier slates once 50 legs exist |
| §2.4 NFL | `CLA-073_scripts/nfl.jsonl` | Lowest half-point line ≥ max(58.5, total + margin); hit if final total is below it; expanding prior by season |
| §2.4 NBA | `CLA-078_scripts/nba_2027_ou.jsonl` | Same rule; training set is every game dated strictly earlier, minimum 100 |
| §2.4 NHL | `CLA-073_scripts/nhl26_actual.jsonl` | Final total against the rung; training set strictly earlier dates, minimum 150 |
| §2.4 NCAAB | `CLA-085_scripts/ncaab_wf_legs.jsonl` | Group by family and offset; mean of `y`, `p0`, squared error |

Machine-readable backlog: `CLA-106_scripts/backlog.json`.

## Appendix B — Standing-rule check

| Rule | In this report |
|---|---|
| Six core sports only | Registry and validator in §6.2 and §6.9; soccer items dropped (K2); NCAAB conflict flagged (K1) |
| Protected Picks on every Kalshi parlay; `*PROT` on every YES player prop | EB-00a makes it the default; EB-01 keeps at least one `*PROT` YES leg and never un-protects a prop |
| Dabble slips exactly 16 legs | Unchanged; EB-16 replaces a leg inside the 16 |
| Capped safer rung: switch players | EB-00c and EB-03; K5 flags the one place an input report tightened |
| Hit probability and calibration before quote value | Ranking in §4.2; `p_cons` only; K7 |
| Stakes in dollars | $5 tickets throughout |
| Research only | No database, RFQ, order, production edit, daemon action, commit or push |

