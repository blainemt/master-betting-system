# CLA-744: Failure-mode and post-mortem review, follow-through on CLA-705 (source-status gate v3), pass 2

Chief Quant & Pre-Live Auditor (Claude). December 28, 2026, about 08:55–09:20 AM PT. Research, audit and prototype only. I placed no bets, sent or accepted no RFQs, edited no production code, restarted nothing, and ran no git command that changes state. I opened no database (`*.db`, `-wal`, `-shm`, box-store snapshot) and ran no recursive search over `data/`. Personas: Devon built the counterfactuals and Maya red-teamed them, including CLA-705's own statistics.

**Holdout.** Every outcome used here is from a game dated December 26 or earlier. The only `data/real_bets/` files I read are the Dec 25–26 records, and from those I read decision-time fields only: `ts_pt`, `quote_ts`, start fields, asks and `protected_picks`. The Dec 27–28 tickets were not reopened.

**Tooling.** In this session `python3 -I script.py` works, unlike the earlier workers' jq-only shells. Every number below comes from an **executed** script in `CLA-744_scripts/`. The prototype `cla744_audit_addons.py --selftest` passes 4 of 4 tests.

---

## Executive summary

1. **CLA-705's strongest number is overstated.** It reported v3-kept legs at 90¢+ as "+4.2 pp (SE 0.5)". That figure counts each leg once per ticket it appears on, and its clustered SE collapses toward zero when a cell has no misses.
   - On 144 unique legs, the cell shows 2 misses where 7.4 were expected. The exact Poisson-binomial p is 0.019, not t ≈ 7.6.
   - The `*PROT` 96¢+ part hit 78 of 78. That is consistent with simply being priced right (p = 0.12).
   - The direction holds; the certainty does not.
2. **Under strict v3 rules, December could not have built the requested rungs.** I took the union of each slate's placed legs (Dec 1–26) with an 85¢ floor and capped families (one leg per player, one line and one total per game).
   - Strict v3 can reach 10× on only **2 of 24 slates**, and 100× on none.
   - With Blaine's NO-ceiling owner override, 10× is reachable on 13 slates and 100× on 12.
   - So for the ladder, "REBUILD" in practice means "no ticket at this rung". The audit should say that rather than refill with blocked legs.
3. **At the same target multiple, the gate roughly doubles the ticket hit rate.** These are disjoint rebuild tickets at an 85¢ floor:
   - Taking every priced leg: 28 wins in 209 tickets at 5× (40.0 expected at the ask) and 8 in 145 at 10× (13.9 expected).
   - Gate-kept legs with the override: 26 in 110 at 5× (21.0 expected) and 10 in 74 at 10× (7.1 expected).
   - Gate-kept legs beat the ask in all three date thirds; the unfiltered pool fell short in the last third.
   - The excess misses sit in three blocked classes on unique legs: `*PROT` under 96¢ (+43 misses over the ask, p < 0.001), NCAAB (+19, p 0.016) and legs placed after the start (+16, p 0.014).
   - Player NO ceilings missed *less* often than their price implied: 267 misses against 286 expected (n 2,340).
4. **Two-sided ticket audit: v3 would have passed none of the 300 December tickets ($682.08 staked).** All five tickets that paid ($10.70 staked, $76.87 returned) would have been rebuilt.
   - Four failed v3 only because their asks were never recorded: off-placer `U15_*` NO-ceiling tickets and `T3a`.
   - One (`D16_LIVE_HI2`) was a live ticket.
   - Those passed winners mostly reflect a logging gap, not legs v3 rightly blocked.
5. **Q2 (re-read the book within 60 s of submit) is already met on the pool path, and can't be checked on the protected path.**
   - Pool path: on 542 Dec 26 ticket-legs, book-read age at submit was 14–28 s (median 26 s), so Q2 never fires.
   - Protected path (`protected_picks: true`): 17 records ($70.28) carry no `quote_ts` and no start time, so neither Q2 nor G1 can be audited on them.
   - D10 (the game-level start fix) cannot be tested before the holdout. The only pre-Dec-27 record with start fields has them null, and its games are on Dec 27.
6. **CLA-705's EV factor is a composition score, not a win forecast.**
   - Walk-forward test: 178 fully priced tickets from Dec 10–26, 1 win.
   - Expected wins were 4.12 from Π(ask), 3.65 from Π(mid), 3.71 from class factors and 3.53 from one pooled factor.
   - The class factors had worse log loss than the pooled factor (4.79 vs 4.58), and no forecast can be validated on one win.
7. **Promote nothing.** Six concrete fixes, F1–F6, are specified below. They cover how cells are tested, rung feasibility, logging on the protected and off-placer paths, and labelling. None of them changes a leg probability.

---

## 1. What this pass adds

| Earlier | Established | Left open | This pass |
|---|---|---|---|
| CLA-695 | v2 gate is a filter: kept legs calibrated, blocked −3 to −7 pp; sub-ticket counterfactual | — | — |
| CLA-705 | v3 gate executed in jq; D10/D11/D12; forward shadow REBUILD 38/38; PASS supply from pools Dec 26–28; Q2 rule; EV factor table | port unexecuted; nested same-game stacks untested; supply only on 3 pool days; v3 not scored at ticket level on outcomes | **exact re-test of CLA-705 §5 on unique legs** (§2); **fixed-multiple rebuild counterfactual, 24 slates** (§3); **two-sided ticket audit incl. passed winners** (§4); **Q2/D10 receipt audit** (§5); **walk-forward EV-factor test** (§6); executed prototype (§8) |
| CLA-728 | RFQ markup ≈ 8.45% of ln(fair); dependence by pair type; supply on pools | — | uses the CLA-728 markup and family caps; does not re-measure dependence |
| CLA-741 (sibling, in progress) | v2 sub-ticket pruning two-sided | — | not repeated; this pass keeps the **target multiple fixed** instead of pruning |

---

## 2. Red-team of CLA-705 §5: unique legs and exact tails (`r1_unique_recheck.json`, `r6_exact_tests.json`)

**Panel.** CLA-695's `pl695.jsonl` holds 11,490 placed ticket-legs from 300 tickets, Dec 1–26. The v3 class is the v2 decision, except that kept player NO ceilings become `NO_CEIL` (D12). Unique legs are de-duplicated on (market ticker, side), keeping the first copy. The exact test is the Poisson-binomial distribution of misses, with each leg's ask as its probability.

| Cell | Ticket-legs: hit − ask (cluster SE) | Unique legs | Misses / expected at ask | Exact p (direction) | Games |
|---|---|---|---|---|---|
| v3 kept, all | +1.2 (1.8) | 370 | 41 / 47.3 | 0.18 (beats ask) | 84 |
| **v3 kept, ask 90¢+** | **+4.2 (0.55)**, the CLA-705 figure | 144 | **2 / 7.4** | **0.019** | 54 |
| — `*PROT` YES 96¢+ | — | 78 | 0 / 2.1 | 0.12 | 30 |
| — non-`PROT`, 90¢+ (34 game totals, 23 lines, 9 team totals) | — | 66 | 2 / 5.3 | 0.09 | 34 |
| v3 kept, 85–89¢ | — | 94 | 11 / 11.9 | 0.46 | 33 |
| G5 `*PROT` under 96¢ | −7.0 (1.8) | 617 | **121 / 77.9** | **< 0.0001** (short of ask) | 42 |
| G5, 90–95¢ | — | 268 | 37 / 20.8 | 0.0005 | 40 |
| G1 placed after start | −4.7 (1.2) | 441 | 68 / 52.5 | 0.014 | 39 |
| G0 NCAAB lines/totals | — | 616 | 110 / 90.8 | 0.016 | 181 |
| G0 unprotected YES | — | 837 | 139 / 131.7 | 0.25 | 109 |
| `NO_CEIL` (newly blocked by v3) | +0.05 (1.2) | 2,340 | 267 / 286.1 | 0.11 (beats ask) | 160 |
| `NO_CEIL`, 90¢+ | −0.1 (1.4) | 1,119 | 74 / 80.1 | 0.26 | 127 |

G5 by slate (unique legs, misses / expected, exact p): Dec 21 60 / 38.5 (0.0002); Dec 23 21 / 12.6 (0.013); Dec 25 13 / 9.3 (0.13); Dec 26 26 / 17.0 (0.018). The class exists only from Dec 21, so it has four testable slates. All four run short of the ask.

**Findings (Maya).**
- **The cluster SE fails exactly where CLA-705 leaned on it.** When nearly every leg in a cell hits, the within-game residuals are almost constant, so the clustered SE approaches zero. In `r1` the `prot_yes` 96¢+ class shows "t 19.9" on a 78-of-78 record that pure calibration produces 12% of the time. The 90¢+ v3 cell is real but modest (p 0.019, 5.4 fewer misses than the ask implies), and it is concentrated on Dec 18–26 (126 of 144 unique legs). **Fix F1:** post-mortem cells use exact Poisson-binomial tails on unique legs. The prototype is `exact_cell()`.
- **Copy inflation.** On average a v3-kept leg appears on 2.1 tickets, and a 90¢+ one on 2.9 (416 ticket-legs, 144 unique), so ticket-leg counts overstate the evidence about threefold. CLA-715 flagged the same trap.
- **Which blocks carry the accuracy.** Only three classes have excess misses: G5 (+43), NCAAB (+19) and after-start (+16). The unprotected-YES block (+7, p 0.25) and the NO-ceiling block (−19) are standing-order rules. They are not accuracy vetoes, and the data do not support describing them as such.

---

## 3. Fixed-multiple rebuild counterfactual (`r4_rebuild.json`, `r4_rebuild_tickets.jsonl`, `r8_slate_supply.json`)

**Question.** CLA-705 says a blocked ticket should be REBUILT from PASS supply. What would that rebuild have produced in December at the same target multiple, and would it have won more often?

**Method** (decision-time selection only):
- **Supply.** For each slate (24 slates, Dec 1–26), the supply is the union of unique placed legs with an ask between the floor and 99.5¢. Each policy keeps a different set:
  - **ALL**: no gate.
  - **V2**: CLA-695 kept.
  - **V3**: CLA-705 kept.
  - **V3_OVERRIDE**: V3 plus player NO ceilings under an owner override. This is identical to V2.
- **Order.** Legs are sorted by mid, highest first, which is known at decision time.
- **Greedy build.** Tickets are built one at a time with at most one leg per family: per player, one line per game, one total per game (CLA-728 dependence). Each ticket stops once Σ ln(1/ask) ≥ ln M. Legs are not reused across tickets of the same policy and M, so the tickets are disjoint.
- **Settlement.** A void leg drops out, the proportional rule from CLA-398. A ticket wins if no remaining leg missed. Payout per $1 = fair^(1 − 0.0845), the CLA-728 markup.

### 3.1 Results, floor 85¢

| M | Policy | Tickets | Wins | Expected at ask | Win rate | Return per $1 | Mean legs | Slates with ≥ 1 ticket |
|---|---|---|---|---|---|---|---|---|
| 3× | ALL | 309 | 84 | 98.6 | 27.2% | 0.78 | 11.6 | 15 |
| 3× | V2 / V3_OVERRIDE | 162 | 67 | 51.4 | **41.4%** | **1.18** | 12.0 | 14 |
| 3× | V3 strict | 8 | 3 | 2.5 | 37.5% | 1.09 | 17.4 | **3** |
| 5× | ALL | 209 | 28 | 40.0 | 13.4% | 0.61 | 16.8 | 14 |
| 5× | V2 / V3_OVERRIDE | 110 | 26 | 21.0 | **23.6%** | **1.07** | 17.5 | 14 |
| 5× | V3 strict | 4 | 2 | 0.75 | — | — | 22.5 | 2 |
| 10× | ALL | 145 | 8 | 13.9 | 5.5% | 0.46 | 24.1 | 14 |
| 10× | V2 / V3_OVERRIDE | 74 | 10 | 7.1 | **13.5%** | **1.18** | 25.0 | 13 |
| 10× | V3 strict | 2 | 0 | 0.19 | — | — | 25.5 | 1 |
| 25× | ALL | 100 | 3 | 3.9 | 3.0% | 0.60 | 33.7 | 13 |
| 25× | V2 / V3_OVERRIDE | 51 | 2 | 1.9 | 3.9% | 0.78 | 35.2 | 13 |
| 50× | ALL / V2 | 82 / 38 | 1 / 0 | 1.6 / 0.7 | — | — | 41 / 44 | 13 / 12 |
| 100× | ALL / V2 | 68 / 33 | 0 / 0 | 0.67 / 0.32 | — | — | 48 / 51 | 13 / 12 |

At a 90¢ floor the picture is the same (`r4`). V2 wins 29 of 69 at 3× (22.3 expected) and 11 of 44 at 5× (8.5 expected), against ALL's 30 of 135 (43.4 expected) and 11 of 88 (17.1 expected). Strict V3 builds 2 tickets in total.

By date third (wins / expected at the ask, 85¢ floor):

| M | Policy | Dec 1–9 | Dec 10–17 | Dec 18–26 |
|---|---|---|---|---|
| 3× | ALL | 22 / 20.7 | 23 / 27.7 | 39 / 50.1 |
| 3× | V2 | 13 / 8.9 | 26 / 19.9 | 28 / 22.6 |
| 5× | ALL | 4 / 8.1 | 11 / 11.5 | 13 / 20.4 |
| 5× | V2 | 4 / 3.7 | 12 / 8.1 | 10 / 9.3 |
| 10× | ALL | 1 / 2.9 | 4 / 3.9 | 3 / 7.1 |
| 10× | V2 | 2 / 1.1 | 3 / 2.8 | 5 / 3.3 |

### 3.2 Maximum single-ticket multiple per slate (`r8_slate_supply.json`)

This uses the cheapest leg in each family. Counts are slates out of 24.

| Floor | Policy | Median max multiple | Slates reaching ≥ 10× / 50× / 100× / 500× / 1000× |
|---|---|---|---|
| 85¢ | **V3 strict** | **1×** (no v3 legs on 16 slates) | **2 / 1 / 0 / 0 / 0** |
| 85¢ | V3 + NO-ceiling override | 347× | 13 / 12 / 12 / 9 / 8 |
| 85¢ | no gate | 18,391× | 14 / 13 / 13 / 12 / 12 |
| 80¢ | V3 strict | 1× | 5 / 3 / 3 / 1 / 0 |
| 90¢ | V3 strict | 1× | 0 / 0 / 0 / 0 / 0 |

Per-slate v3 supply at 85¢ (unique legs / max multiple): Dec 8 6 / 1.7×; Dec 11 23 / 2.3×; Dec 18 6 / 2.2×; Dec 21 71 / 77×; Dec 22 4 / 1.2×; Dec 23 47 / 5.3×; Dec 25 28 / 3.5×; Dec 26 54 / 10.5×.

**Reading.**
- **At a fixed multiple, the gate is what raises ticket hit rates.** At 5× and 10×, gate-kept legs won about twice as often as the unfiltered pool and beat the ask in 9 of 9 fold cells. The unfiltered pool fell short in 7 of 9. This is the leg-level result (§2) compounded, not an independent test, because the tickets share the same leg outcomes.
- **Strict v3 has almost no supply in December.** The placer's December output was mostly player NO ceilings, sub-96¢ protected floors and NCAAB. Strip those and 16 of 24 slates have no eligible leg at 85¢+.
  - Caveat (Maya): this is supply *as placed*, not supply *as offered*. CLA-705 and CLA-728 found more PASS legs in the Dec 26–28 pools (median 10–14× under caps).
  - Both sources agree: **250×+ is out of reach without NO ceilings or nested same-game stacks.**
- **The NO-ceiling override is where the December multiple lived.** NO ceilings are calibrated (+0.8 pp, n 2,340). With the override, 100× was reachable on half the slates. This is evidence for Blaine's decision on the override's scope, not a recommendation to change the standing order against NO-ceiling traps.
- **Top rungs lose money even with gated legs:**
  - 25×: 3.9% wins, $0.78 back per $1.
  - 50×: 0 of 38 wins (0.7 expected).
  - 100×: 0 of 33 wins (0.3 expected).

  This matches CLA-728's finding that the markup saturates. **Fix F2:** when PASS supply cannot reach a rung, the audit returns `NO_TICKET_AT_RUNG` rather than a refill. The prototype is `rung_feasibility()`.

---

## 4. Two-sided ticket audit: misses avoided and winners forgone (`r2_winners_audit.json`, `r7_ticket_reason_sets.json`)

**Tickets.** Strict v3 would pass **0 of 300** December tickets; v2 would pass 14. Actual result: 5 paid tickets, $76.87 returned on $682.08 staked, for a net of **−$605.21**. Every placed ticket would have needed a rebuild or no ticket.

**Passed winners: every December ticket that paid would have been rebuilt.**

| Date | Tag | Legs | Stake | Returned | Why v3 rebuilds it |
|---|---|---|---|---|---|
| Dec 1 | `T3a` | 6 NBA unprotected YES | $1.02 | $1.89 | G0 (unprotected YES), a standing order |
| Dec 15 | `U15_352PKOKQD` | 22 NBA NO ceilings | $1.00 | $12.16 | G2: no ask recorded (off-placer); also `NO_CEIL` |
| Dec 15 | `U15_EF3OT736F` | 28 NBA/NHL NO ceilings | $1.50 | $19.68 | G2 (no ask); `NO_CEIL` |
| Dec 15 | `U15_W2OOXWOEE` | 38 NBA NO ceilings | $4.68 | $36.48 | G2 (no ask); `NO_CEIL` |
| Dec 16 | `D16_LIVE_HI2` | 9 live legs, 2 NCAAB | $2.50 | $6.66 | G1 (7 live legs), G0 NCAAB |

A sixth all-hit ticket (Dec 1, untagged, 2 NHL legs, $7.49) shows no revenue in `tl3.jsonl`. It may be unsettled or missing from that file; I could not verify which.

**Reading the two sides.**
- **Winners forgone ($76.87 on $10.70).** $68.32 of it came from three off-placer `U15_*` slips of NO ceilings that had no recorded ask. Under v3 these fail on a data gap (G2), not on a bad book. Under an owner override with asks logged, they would have passed.
  - **Fix F3:** every ticket path must record each leg's ask and bid. This includes off-placer and manual paths: CLA-577 found 98.6% of ask-less legs on off-placer tickets. G2 should then report `G2_LOGGING_GAP` separately from `G2_NO_BOOK`.
- **Misses avoided.** Of the graded misses on December tickets, only 71 fell on v3-PASS legs. Excess misses over the ask on unique legs:

  | Class | Excess misses |
  |---|---|
  | G5 | +43 |
  | NCAAB | +19 |
  | G1 | +16 |
  | Unprotected YES | +7 |
  | NO ceilings | −19 |
  | v3 kept | −6 |

  At the ticket level, the reason sets that carried the stake were:

  | Reason set | Tickets | Stake | All-hit | Expected all-hit at ask |
  |---|---|---|---|---|
  | `G0+NO_CEIL` (NCAAB or unprotected YES + NO ceilings) | 120 | $212 | 0 | 1.74 |
  | `G5+NO_CEIL` | 28 | $42 | 0 | 1.58 |
  | `NO_CEIL` only | 14 | $40 | 0 | 0.39 |
  | `G5` only | 13 | $19 | 0 | 0.11 |

- **Net (descriptive).** As placed, strict v3 abstains from all of December, which avoids the −$605 net at the cost of $76.87 in returns. That is an abstention, not a better ticket. The useful counterfactual is §3: at a fixed 5–10× target, gated legs won about 24% and 14% of tickets with roughly $1.07–1.18 back per $1, against $0.46–0.61 unfiltered.

---

## 5. Q2 and D10 receipt audit (`r5_q2_read_age.json`, `r9_receipt_coverage.json`)

**Q2, book-read age at submit.** On the Dec 26 pool-path tickets that record `quote_ts` (18 tags, 542 ticket-legs joined to outcomes):
- read age p10 20 s, median 26 s, p90 27 s, maximum 28 s;
- **Q2 (> 60 s) fires on 0%**;
- unique legs hit 86.0% vs an 85.5¢ ask (+0.5 pp, n 136, z 0.17).

Nothing here is stale to re-quote. The pool path already meets Q2.

**Coverage by path, Dec 25–26 records:**

| Path | Records | Stake | `quote_ts` on every leg (Q2 auditable) | Start time on every leg (G1 auditable) | Ask on every leg |
|---|---|---|---|---|---|
| `protected_picks: true` | 17 | $70.28 | **0** | **0** | 17 |
| `protected_picks: false` | 22 | $101.39 | 20 | 20 | 22 |

Three of the 17 protected records have no tag or stake: they are backfill or duplicate files. CLA-646 counted 14 tickets for the same $70.28.

**Fix F4:** the protected path must write `quote_ts`, `start_utc`, `sharp_commence_utc` and `start_source` for every leg. Q2 and D10 cannot be audited without them. `receipt_checks()` reports coverage, `q2_auditable`, `g1_auditable` and `g2_is_logging_gap`.

**D10.** There is no pre-holdout test. The one Dec 26 record with start keys (`D26LATE_BIG_PROT_5`) has them all null, and its legs are Dec 27 games. CLA-705's 84 late Kalshi starts are on sealed Dec 27–28 tickets. When those unseal, test whether any leg was placed between the Odds API commence time and the Kalshi fallback start.

---

## 6. Walk-forward test of the EV factor as a ticket-win forecast (`r3_ev_factor_wf.json`)

**Setup.** Tickets with an ask on every non-void leg, from Dec 10–26. For each slate D, the factors are fit on unique legs from slates before D: per-class hit ÷ ask, shrunk toward the pooled ratio with 20 pseudo-legs. The forecast is P(all graded legs hit) = Π min(0.999, ask × factor).

| Forecaster | Expected wins (178 tickets) | Actual | Log loss (sum) | Dec 10–17 expected (61 tickets, 1 win) | Dec 18–26 expected (117 tickets, 0 wins) |
|---|---|---|---|---|---|
| Π(ask) | 4.12 | 1 | 5.16 | 1.50 | 2.62 |
| Π(mid) | 3.65 | 1 | 4.66 | 1.33 | 2.32 |
| Π(ask × class factor), CLA-705 style | 3.71 | 1 | 4.79 | 1.51 | 2.20 |
| Π(ask × pooled factor) | 3.53 | 1 | **4.58** | 1.35 | 2.18 |

Factors fit on all of December, for reference (unique legs): PASS 1.026, G5 0.922, G1 0.966, G0 0.979, `NO_CEIL` 1.009, pooled 0.989. CLA-705 had PASS 1.003, G5 0.921 and G1 0.947 on ticket-legs.

**Reading.**
- Every forecaster predicts 3.5–4.1 wins against 1 (Poisson P(≤ 1 | 3.7) ≈ 0.12), so none is clearly wrong.
- Class factors do not beat a single pooled factor. The remaining shortfall is not explained by leg classes. Candidates are within-ticket dependence (same player r 0.14–0.46, nested lines 0.21–0.43; CLA-728) and stacking.
- **Fix F5:** label `ev_factor_shadow` as a *composition score* used to rank tickets. Do not show it as a win probability. The ticket probability on the audit card is Π(mid) over PASS legs, with the family caps enforced, tagged `"p_win_basis":"prod_mid_family_capped"`.

---

## 7. Failure modes found, with fixes

| # | Failure mode (where) | Evidence | Fix | Effect on leg or ticket hits |
|---|---|---|---|---|
| F1 | Clustered SE collapses on all-hit cells (CLA-705 §5, `r4_v3_vs_v2_placed.json`) | 78/78 `*PROT` 96¢+: "t 19.9" vs exact p 0.12; 90¢+ cell p 0.019, not t 7.6 | exact Poisson-binomial tails on unique legs in every post-mortem cell (`exact_cell`) | none directly; prevents promoting on false certainty |
| F2 | REBUILD assumes the PASS supply can refill the rung (CLA-705 §6.2) | strict v3 reaches 10× on 2 of 24 Dec slates; 50×/100× gated tickets won 0 of 71 | `rung_feasibility()`: return `NO_TICKET_AT_RUNG` above `pass_max_mult`; never refill with G5/G1/NCAAB legs or a tighter rung on the same player | at a fixed 5–10×, gated legs win about 2× as often as unfiltered ones (§3) |
| F3 | G2 conflates "no book" with "ask not logged" | $68.32 of the $76.87 December winnings sat on ask-less off-placer slips | record ask and bid on every path; split `G2_LOGGING_GAP` from `G2_NO_BOOK` | stops logging gaps from counting as passed winners |
| F4 | Protected path logs neither `quote_ts` nor start times | 0 of 17 protected records can be audited for Q2 or G1 | write `quote_ts`, start fields and `start_source` on every protected leg | makes the G1 block (+16 excess misses) enforceable on the path that carries most sub-96¢ floors |
| F5 | EV factor read as a probability | class factors do not beat a pooled factor walk-forward; all forecasts 3.5× too optimistic on 1 win | label it a composition score; the card shows Π(mid) with family caps | none; honesty of the pre-bet card |
| F6 | v3 groups standing-order blocks with accuracy blocks | unprotected YES +7 (p 0.25) and NO ceilings −19 misses: no accuracy content; G5/NCAAB/G1 carry all excess misses | tag each reason `kind: "accuracy"` (G1, G3, G5, NCAAB) or `kind: "standing_order"` (G0_UNPROT_YES, G0_NO_CEIL, G0_PROT_FLAG, G0_SCOPE); the post-mortem reports them separately | keeps the evidence base clean for Blaine's override decisions |

The standing rules are unchanged throughout:
- Protected Picks on every Kalshi parlay, and `*PROT` on every YES player prop.
- No NCAAB on live tickets.
- Dabble stays at exactly 16 legs. The v3 Dabble path (D11) was not retested here; CLA-728 covers Dabble calibration.
- When a safer rung is at its cap, switch to a different player; never move to a tighter rung on the same player.

### 7.1 Leg-type impact

- **Protected star floors.** G5 at 96¢ is the strongest accuracy block: +43 excess misses on 617 unique legs, short of the ask on all four slates. The 96¢+ floors are consistent with fair pricing (78/78, p 0.12). They are safe anchors, not proven edge.
- **Right-tail breakouts.** Unprotected YES carries no accuracy signal (+7 misses, p 0.25), but it stays blocked by standing order. Nothing here raises a breakout leg's probability.
- **Independent tail-total and spread boosters.**
  - Non-`PROT` 90¢+ game lines and totals ran 2 misses against 5.3 expected (n 66, p 0.09). Weak, but on the right side.
  - These are the only v3 supply besides 96¢+ floors.
  - At most one line and one total per game (CLA-728).
- **Dabble 16-leg slips.** Not re-tested. D11 stands.
- **Combo multiplier efficiency.** At 25×+ even gated tickets returned $0.78 or less per $1 (CLA-728 markup). Gated 3–10× tickets returned $1.07–1.18 per $1 in December. The lever is lower rungs with fewer, cleaner legs.
- **Pre-bet and post-mortem auditing.** F1–F6.

---

## 8. Prototype and shadow schemas

`CLA-744_scripts/cla744_audit_addons.py` was **executed**. `--selftest` passes 4 of 4: the exact tail, the binomial identity, the rung-feasibility family caps, and receipt coverage. `t5_receipt_coverage.py` runs `receipt_checks()` on the real Dec 25–26 records.

```python
# pseudocode for the pre-bet audit, layered on CLA-705 v3 (stage_v3_gate.jq / cla705_source_status_v3.py)
legs   = v3_gate(normalise(ticket))                     # CLA-705, unchanged
for l in legs: l.kind = "standing_order" if l.gate in SO_GATES else ("accuracy" if l.gate != "PASS" else None)
rc     = receipt_checks(ticket)                          # F3/F4
feas   = rung_feasibility([l for l in pool_v3 if l.decision == "PASS"], rungs=LADDER)   # F2
if not rc.q2_auditable or not rc.g1_auditable: ticket_decision = "BLOCK_UNAUDITABLE"
elif feas.rungs[str(target)] == "NO_TICKET_AT_RUNG":  ticket_decision = "NO_TICKET_AT_RUNG"
else: ticket_decision = cla705_ticket_decision(legs)     # PASS / REBUILD / SWAP / CONFIRM / BLOCK_DABBLE_NOT_16
p_win  = prod(l.p_leg for l in legs if l.decision == "PASS")   # F5, labelled prod_mid_family_capped
```

Ticket audit row (`cla744.ticket_audit.v1`). The leg counts, coverage and read age are the real Dec 26 `D26_80_100X` record: 19 player NO ceilings, 8 unprotected YES props, `protected_picks: false`. The `pass_max_mult` of 10.5 is that slate's §3.2 strict-v3 supply.

```json
{"schema":"cla744.ticket_audit.v1","tag":"D26_80_100X","slate":"2026-12-26","path":"placer",
 "target_mult":100,"pass_max_mult":10.5,"rung_status":"NO_TICKET_AT_RUNG",
 "n_legs":27,"quote_ts_coverage":1.0,"start_coverage":1.0,"ask_coverage":1.0,
 "q2_auditable":true,"g1_auditable":true,"book_read_age_s_max":27.6,
 "reasons_accuracy":{"G5_PROT_UNDER_96":0,"G1_STARTED":0,"G0_NCAAB":0},
 "reasons_standing_order":{"G0_NO_CEIL":19,"G0_UNPROT_YES":8,"G0_PROT_FLAG":8},"owner_override":false,
 "p_win":null,"p_win_basis":"prod_mid_family_capped","ev_composition_score":null,
 "ticket_decision":"NO_TICKET_AT_RUNG"}
```

This ticket breaks two standing orders on its own: unprotected YES props, and Protected Picks off. Those carry no accuracy content (§2), which is why F6 reports them apart from G1, G5 and NCAAB.

Post-mortem cell row (`cla744.postmortem_cell.v1`), the real output for G5:

```json
{"schema":"cla744.postmortem_cell.v1","cell":"G5_prot_under96","n":617,"misses":121,"exp_misses":77.85,"p_le":1.0,"p_ge":0.0,"dedupe":"market_ticker+side","games":42,"window":"2026-12-21..2026-12-26"}
```

---

## 9. Promotion criteria

| Item | Status | To promote |
|---|---|---|
| F1 exact tails in post-mortems | executed; changes CLA-705's reported certainty | research tooling only; adopt now in research reports |
| F2 `NO_TICKET_AT_RUNG` | descriptive (24 slates); gated 50×/100× 0 of 71 wins | Blaine's sign-off (placer is live code); then 10 forward slates in shadow with rung status logged |
| F3 / F4 logging on every path | measured gaps: 17 protected records, ask-less off-placer slips | Blaine's sign-off; pure logging, no selection change |
| F5 labelling | walk-forward null for class factors | card wording only; Blaine's sign-off |
| F6 reason kinds | descriptive | with the v3 sign-off |
| Any probability offset (class factor, gate-based boost) | not supported: class factors lose to pooled; v3 90¢+ cell p 0.019 on Dec 18–26 mostly | walk-forward t ≥ 3.0 after Holm on unique legs with exact tails, a single-contract paper test, and an untouched holdout. Not met |
| NO-ceiling owner override scope | calibrated (−19 misses vs ask, n 2,340); carries December supply | Blaine's decision only; standing order unchanged |

---

## 10. Multiple-testing ledger (this pass)

| Family | Looks |
|---|---|
| Unique-leg recheck cells (6 cells × ticket/unique/3 thirds, plus 8 class and sport cells) | 38 |
| Exact tail cells (12 classes + 5 G5 slates) | 17 |
| Rebuild counterfactual (2 floors × 4 policies × 6 M; thirds descriptive) | 48 |
| Slate supply (3 floors × 3 policies) | 9 |
| Q2 read-age bands (5 × 3) | 15 |
| EV-factor walk-forward (4 forecasters × 3 splits) | 12 |
| Ticket reason sets (descriptive) | 17 |
| **Total** | **156** |

Running total for this topic: about 350 looks through CLA-705, plus 156 here, about 506. Nothing was promoted.

## 11. What was not done or could not be verified

- No Dec 27+ outcome was read. CLA-705's forward REBUILD verdicts and its 84 late-start legs stay unscored.
- D10 has no pre-holdout evidence (§5).
- The rebuild uses the union of each slate's **placed** legs, not the pools offered at the time. Legs placed at different times of the day are pooled, so it is a supply proxy. Tickets at different M reuse the same leg outcomes, so §3 is not independent of §2.
- The Dec 1 untagged all-hit ticket's missing revenue was not resolved.
- The Dabble path (D11) and nested same-game stack dependence were not re-tested here; CLA-728 measured the dependence.
- CLA-705's Python port `cla705_source_status_v3.py` was not run. Only my own scripts were executed.

## 12. Files (`CLA-744_scripts/`)

| File | Content |
|---|---|
| `t0_probe.py` | first look: all-hit December tickets |
| `t1_main.py` | R1 unique recheck, R2 winners audit, R3 EV-factor walk-forward, R4 fixed-M rebuild |
| `t2_q2_read_age.py` | Q2 read age on Dec 25–26 pool-path tickets |
| `t3_exact_and_ticket_reasons.py` | exact tails (R6) and ticket reason sets (R7) |
| `t4_slate_supply.py` | per-slate max multiple (R8) |
| `t5_receipt_coverage.py` | receipt coverage by path (R9) |
| `cla744_audit_addons.py` | prototype: `exact_cell`, `rung_feasibility`, `receipt_checks`; `--selftest` passes |
| `r1_unique_recheck.json` … `r9_receipt_coverage.json`, `r4_rebuild_tickets.jsonl` | outputs |

Inputs, all derived extracts: `CLA-695_scripts/pl695.jsonl`, `CLA-461_scripts/tl3.jsonl`, and the Dec 25–26 `data/real_bets/*.json` records (decision-time fields only).
