# CLA-054 — Weakest-Link Pruner: identifying and replacing the lowest-survival leg before placement

Claude Architect (Worker 8), Sat Dec 26 2026 PT. Research and specification only. No database, WAL or SHM file was opened, no production code was edited, no daemon was touched, nothing was placed, and nothing was pushed. The only files written are this report and one derived extract under `research/claude_architect/reports/CLA-054_scripts/`.

## Executive summary

1. **A pruner cannot find the leg that will lose. It can find the leg that is most worth replacing.** On 214 graded placed tickets (Dec 1–25), the lowest-ask leg was a miss on 47 tickets against 36.1 expected by chance, and within-ticket ranking by ask has an AUC of only 0.58. On the 17 tickets that lost by exactly one leg, the killer was the lowest-ask leg twice and inside the lowest three four times (chance: 3.8).
2. **Historical tickets were not one leg away.** The 224 graded tickets averaged 37.5 legs and 5.4 misses; 71% had four or more misses. Replacing every replaceable leg with its next-safer rung changed the number of zero-miss tickets from 1 to 1. No pruning policy rescues tickets built this way. The pruner is a per-slot quality tool and a constraint enforcer; it only changes ticket outcomes on tickets that are already mostly lock legs.
3. **The one swap that works is the same-family safer rung, and it is fairly priced.** On 217 unique placed legs with a listed safer rung, the placed rung hit 77.9% at a 0.805 ask and the next-safer rung hit 91.7% at 0.927. The safer rung survived 30 of 48 misses (62.5%); the two asks implied 62.7%. Per swap: survival ×1.18, fair multiple ×0.87, expected value ×1.02 (×1.00 on NO legs alone).
4. **Model edge over ask is the wrong weakness score.** Ranking by `model − ask` gap picked legs that hit 80–82%, no better than random at k = 5 (121 tickets with a flagged miss vs 123.3 expected). Across unique legs, ask ranks misses better than calibrated model probability (AUC 0.652 vs 0.637).
5. **Exposure, not leg choice, did most of the damage.** 134 missed legs that sat on three or more tickets produced 586 of 1,174 ticket-leg misses (50%). 654 of 3,307 player-stat-side families (20%) were on more than two tickets in a slate. In 83 families placed at two or more rungs, the safest rung hit 81 times; 18 of the 21 tighter-rung misses happened while the safest rung of the same family won, across 15 tickets.
6. **The spec ranks legs by one quantity, `WL_i`**: the leg's conditional log-failure on the ticket (`−ln c_i`, which includes correlation), plus a penalty for probability uncertainty and a penalty for unresolved injury news. Under independence `−ln c_i = −ln p_i` and the shares add up exactly to `−ln P(ticket wins)`.
7. **Replacement is a constrained search with three generators** — same-family safer rung (wave-synchronous), best cross-family pool leg, or drop — and twelve hard constraints. The constraints encode the family cap, the rule that a capped player never falls back to a tighter NO rung, Dabble's exactly-16 requirement (replace only, never drop; no slip if the pool runs out), and Protected Picks always-on for YES props.
8. **Payout multiple and survival trade one-for-one at market prices**, so "preserving the multiple" by adding a compensating leg gives the survival back: a safer rung plus a 0.83 add survives 72.8% where the original tight leg survived 75.1%. The spec therefore has three modes. In survival mode the multiple is an output with a floor. In target mode a swap must keep the fair multiple inside a band and is ranked by survival per unit of price, `ln(p̃/ask)`. Dabble mode ranks by the CLA-019 value index.
9. **Every decision is logged** with the full candidate list and a rejection code per candidate, so the nightly counterfactual loop can grade both the leg removed and the leg added.
10. **Not verified.** Every number here is exploratory on December data that other studies have already examined. The tracker lists a safer rung for only 359 of 8,194 placed ticket-legs, the replacement asks are last pre-tip snapshots and not placement-time quotes, no joint (copula) engine was run, the per-leg uncertainty and news terms are untested priors, and the verbatim Dec 25 4:50 PM Protected Picks directive was not located.

---

## 0. Scope, labels, data and session limits

**Evidence labels** (same as CLA-007).

| Label | Meaning |
|---|---|
| **[V]** | Verified by reading the cited file in this session |
| **[X]** | Exploratory computation run in this session on derived files that earlier studies have already examined. Descriptive, not out-of-sample |
| **[C]** | Closed-form arithmetic |
| **[H]** | Design choice or hypothesis that must pass §8 before it is trusted |
| **[P]** | Prior from general knowledge, not checked against repo data |

**Terms.** A *rung* is one threshold of a player-stat ladder. A *family* is (player, base stat series, side) across all rungs, with the `PROT` suffix stripped. For a NO leg on "N+", a *safer* rung is a higher N; for YES, a lower N. A *wave* is every ticket built for one slate. `ask` is the price of the side bought. A ticket's *fair multiple* is `1 / Π ask`.

**Data used [V].**

| File | Use |
|---|---|
| `research/loss_autopsy/legs_all.jsonl` | 8,440 placed ticket-legs on 224 tickets, 20 slate dates Dec 1–25 2026; 7,189 hit, 1,203 miss, 48 void; NBA 5,016, NHL 1,829, NCAAB 1,173, NFL 422 |
| `research/forward_tracker/log.jsonl` + `results.jsonl` | Listed rungs, last pre-tip ask and settled outcome for the replacement leg. Extract: 18,135 NBA/NHL player-prop legs (`CLA-054_scripts/ft_last_pretip.jsonl`) |
| `research/loss_autopsy/legs_context.jsonl`, `legs_causal_tags.jsonl` | Pregame context flags (2,079 unique graded legs); post-game cause tags (Dec 25 only) |
| `data/real_bets/dabble_ledger.csv` | 391 Dabble leg rows in 24 slip groups |
| CLA-007, CLA-002, CLA-019, CLA-038 reports; `BLAINE_STANDING_ORDERS.md` lines 62, 96, 333, 453, 467, 484, 515 | Rules, formulas and prior evidence |

**How the numbers were produced.** `python3` and `duckdb` are not available to this runner, so every [X] number is a `jq` aggregation over the JSON/CSV files above (Appendix B). [C] values marked "jq" were computed with `jq -n`; those marked "hand" were not machine-checked.

**Limits.**

- The placed-ticket panel is 20 dates, and its legs repeat across tickets. Ticket-level counts are not independent observations. No confidence intervals were computed; §8 specifies them.
- The tracker logs a filtered pool, so a "next-safer rung" was found for 359 of 8,194 priced graded ticket-legs (4.4%). The reasons for absence (not listed, priced above 0.98, or filtered out of the tracker) were not separated.
- Replacement asks are the tracker's last pre-tip snapshot. They are a proxy for what an RFQ would have paid at placement.
- The ledger flags four tickets as won; leg grades show one ticket with zero graded misses. I did not reconcile the other three (voids, cash-outs or reconstruction are the likely causes).
- CLA-053 (veto bridge) was in progress and CLA-055 (Dabble 16-leg optimizer) was queued when this was written. §9 states the interface each needs from this spec.

---

## 1. What the graded tickets say [X]

### 1.1 Tickets were several legs away from winning

| Misses per ticket | 0 | 1 | 2 | 3 | 4–5 | 6–7 | 8–10 | 11–15 |
|---|---|---|---|---|---|---|---|---|
| Tickets (of 224) | 1 | 21 | 25 | 18 | 52 | 64 | 31 | 12 |

Mean 37.5 graded legs and 5.37 misses per ticket. 65 tickets (29%) had three or fewer misses.

| Ticket class by mean ask | Tickets | Mean legs | Mean misses | 0 / 1 / 2 / 3 misses |
|---|---|---|---|---|
| ≥ 0.90 | 51 | 58.2 | 5.92 | 1 / 4 / 4 / 4 |
| 0.85–0.90 | 85 | 39.7 | 4.74 | 0 / 11 / 14 / 2 |
| < 0.85 | 79 | 23.5 | 5.94 | 0 / 3 / 6 / 11 |
| ask missing | 9 | 22.0 | 3.22 | 0 / 3 / 1 / 1 |

The high-ask tickets were not safer in outcome because they were longer: 58 legs at about 0.90 each lose as many legs as 24 legs at about 0.76.

### 1.2 Can a score find the legs that lose?

214 tickets with at least six priced graded legs. "Flagged" is the k weakest legs by the score.

| Score (weakest = lowest) | k | Flagged hit | Rest hit | Tickets with a flagged miss | Chance | Tickets with every miss flagged | Chance |
|---|---|---|---|---|---|---|---|
| Ask | 1 | 78.0% | 85.9% | 47 | 36.1 | 2 | 1.25 |
| Ask | 3 | 75.4% | 86.6% | 106 | 88.5 | 6 | 4.21 |
| Ask | 5 | 76.0% | 87.1% | 139 | 123.3 | 8 | 8.10 |
| Calibrated p | 1 | 77.6% | 85.9% | 48 | 36.1 | 1 | 1.25 |
| Calibrated p | 3 | 77.1% | 86.4% | 100 | 88.5 | 4 | 4.21 |
| Shrunk p (CLA-007 §5.1, ask as `p_mkt`) | 1 | 77.1% | 85.9% | 49 | 36.1 | 1 | 1.25 |
| Shrunk p | 3 | 75.6% | 86.5% | 105 | 88.5 | 5 | 4.21 |
| min(ask, calibrated p) | 3 | 77.1% | 86.4% | 99 | 88.5 | 5 | 4.21 |
| Largest gap (model − ask) | 1 | 80.4% | 85.8% | 42 | 36.1 | 2 | 1.25 |
| Largest gap | 3 | 81.8% | 86.0% | 83 | 88.5 | 5 | 4.21 |
| Largest gap | 5 | 81.8% | 86.3% | 121 | 123.3 | 8 | 8.10 |

"Chance" is the exact hypergeometric expectation for k random legs on the same tickets. Ties in a score are broken by file order.

Readings:

- Ask, calibrated p and shrunk p all flag legs that hit 8–11 points worse than the rest. They agree with each other; none is clearly best.
- The gap score is the weakest and is at chance by k = 5. A large model edge does not mark a leg as fragile, and it does not mark it as safe either.
- Dropping the three weakest legs would have turned every miss into a non-miss on 6 tickets against 4.2 at random. Pure deletion is not a rescue tool.
- Concordance (probability that a missed leg scores below a hit leg): 0.580 within tickets by ask; 0.652 across unique legs within a date by ask and 0.637 by calibrated p. Most of the ranking power is between tickets, not inside one.

This differs from CLA-007 §2.2 (g), where no score beat random. That test used simulated tickets drawn only from sub-85c legs, where every leg is equally fragile. Real tickets mix bands, so the lowest-priced leg is identifiable. It is still a 75–78% leg, not a 50% leg.

### 1.3 Tickets that lost by exactly one leg

17 tickets with one miss and at least six priced legs. Rank 1 is the lowest ask.

| | Value |
|---|---|
| Killer was the lowest-ask leg | 2 of 17 |
| Killer was among the three lowest | 4 of 17 (chance 3.76) |
| Mean rank percentile of the killer | 0.44 (0.50 is random) |
| Mean ask of the killer / of the ticket's lowest-ask leg | 0.867 / 0.827 |

Killer ranks: 11/19, 7/10, 2/7, 11/15, 13/18, 2/18, 6/8, 1/6, 6/15, 29/45, 8/19, 8/50, 13/36, 1/6, 13/17, 9/19, 31/45.

On the tickets where a pruner could have mattered most, the leg that lost was an ordinary leg. A k = 3 pruner on these 17 tickets would have touched the killer four times.

### 1.4 Rung substitution on the placed tickets

For each placed leg, the next-safer listed rung of the same family was looked up in the tracker (last pre-tip ask, settled result). A leg is *swappable* when that rung exists, its ask is above the placed ask and at most 0.98, and its outcome is known. 359 placements on 104 tickets qualify (302 NO, 57 YES). A safer rung never lost where the placed rung won (0 violations in 359).

**Unique legs** (217 legs, 13 dates, 173 NBA and 44 NHL):

| Group | n | Placed rung: hit / ask | Safer rung: hit / ask | Misses rescued | Market-implied rescue |
|---|---|---|---|---|---|
| All | 217 | 77.9% / 0.805 | 91.7% / 0.927 | 30 of 48 (62.5%) | 62.7% |
| NO | 177 | 78.5% / 0.801 | 91.0% / 0.927 | 22 of 38 (57.9%) | 63.5% |
| NO, placed ask < 0.85 | 117 | 74.4% / 0.761 | 88.9% / 0.913 | 17 of 30 | 63.4% |
| NO, placed ask ≥ 0.85 | 60 | 86.7% / 0.879 | 95.0% / 0.956 | 5 of 8 | 63.9% |

Market-implied rescue is `1 − (1 − ask_safer)/(1 − ask_placed)` at the group means. Per swap, all legs: survival ×1.178, fair multiple ×0.868, expected value ×1.022, and `η = Δln P / (−Δln M) = 1.16`. NO legs alone: survival ×1.158, multiple ×0.864, expected value ×1.000. CLA-007 found ×1.22, ×0.83 and ×1.01 on 2,743 tracker pairs. The swap buys survival at the market's own exchange rate.

**Ticket-level arms** (214 tickets; swaps counted per placement):

| Arm | Swaps | Swapped slots: hit before → after | Slot ask before → after | Mean misses per ticket | Zero-miss tickets | Fair multiple retained (geo-mean over tickets) |
|---|---|---|---|---|---|---|
| As placed | 0 | — | — | 5.481 | 1 | 1.000 |
| Lowest ask among swappable, k = 1 | 104 | 71.2% → 83.7% | 0.779 → 0.921 | 5.421 | 1 | 0.920 |
| Lowest ask among swappable, k = 3 | 231 | 78.4% → 89.6% | 0.785 → 0.924 | 5.360 | 1 | 0.835 |
| Largest log gain among swappable, k = 3 | 231 | 75.8% → 89.2% | 0.787 → 0.929 | 5.336 | 1 | 0.833 |
| Three weakest legs overall, swapped where possible | 70 | 68.6% → 82.9% | 0.751 → 0.909 | 5.435 | 1 | 0.938 |
| Every swappable leg | 359 | 77.2% → 90.3% | 0.804 → 0.926 | 5.262 | 1 | 0.784 |
| Random k swappable legs (exact expectation), k = 1 to 5 | — | — | — | — | 1.0 | — |

By class, swapping every swappable leg: mean ask ≥ 0.90, 43 swaps, 83.7% → 97.7%, misses 5.92 → 5.80; 0.85–0.90, 102 swaps, 81.4% → 94.1%, misses 4.79 → 4.63; below 0.85, 214 swaps, 73.8% → 86.9%, misses 5.94 → 5.58, multiple retained 0.615.

Readings:

- The slot-level effect is large and stable: 12–14 points per swapped slot in every arm.
- The ticket-level effect is nil. Even the upper bound removes 0.22 misses from tickets that average 5.5.
- The single lowest-ask leg had a listed safer rung on only 32 tickets. Those 32 slots hit 53.1% at a 0.733 mean ask. This is a small, placement-weighted sample; it is the one place where "weakest overall" looked worse than its price.
- A value ticket loses 38% of its fair multiple when every swappable leg moves up a rung. Rung substitution turns a 500X ticket into a 300X ticket. §5 deals with that.

### 1.5 Family exposure and tighter rungs

Player props only; a family-slate is one (player, base series, side) on one slate date.

| | Value |
|---|---|
| Family-slates / placements | 3,307 / 6,189 |
| Family-slates on more than two tickets | 654 (19.8%) |
| Placements above a family cap of two | 1,697 (27.4%) |
| Most tickets for one family on one slate | 15 |
| Family-slates placed at two or more rungs | 83 |
| Safest rung of those families: hit / mean ask | 81 of 83 (97.6%) / 0.897 |
| Tighter-rung placements: count / mean ask / missed | 156 / 0.770 / 21 |
| Tighter-rung misses where the family's safest rung hit | 18 of 21, on 15 tickets |

Fifteen tickets took a miss on a tighter rung of a family whose safer rung was on the same wave and won. This is the behaviour CLA-007 §1.2 (hole 1) described for Dec 26, measured on Dec 1–25.

### 1.6 Leg reuse

4,626 unique priced legs, 637 missed, producing 1,174 ticket-leg misses. The 134 missed legs that sat on three or more tickets produced 586 of them (49.9%). One missed leg sat on 13 tickets. A pruner that works one ticket at a time cannot see this; the wave-level sole-killer mass in §3.2 is there to rank it.

### 1.7 Correlation: co-miss by pair type

Unique NBA and NHL prop legs per date, all pairs within a date. Lift is the both-miss rate divided by the product of the two marginal miss rates for that pair type.

| Pair type | Sides | Pairs | Both missed | Both-miss rate | Expected | Lift |
|---|---|---|---|---|---|---|
| Same player, different stat | YES–YES | 250 | 30 | 12.0% | 4.8% | 2.49 |
| Same player, different stat | NO–NO | 239 | 7 | 2.9% | 1.4% | 2.03 |
| Same player, different stat | NO–YES | 292 | 1 | 0.3% | 1.7% | 0.21 |
| Same player, same stat (two rungs) | YES–YES | 63 | 4 | 6.3% | 1.4% | 4.50 |
| Teammates | NO–NO | 8,485 | 166 | 1.96% | 1.26% | 1.55 |
| Teammates | YES–YES | 2,711 | 109 | 4.02% | 3.80% | 1.06 |
| Teammates | NO–YES | 5,007 | 74 | 1.48% | 1.58% | 0.94 |
| Opponents | NO–NO | 10,606 | 163 | 1.54% | 1.39% | 1.10 |
| Opponents | YES–YES | 3,059 | 58 | 1.90% | 2.11% | 0.90 |
| Different games | NO–NO | 165,885 | 2,043 | 1.23% | 1.17% | 1.05 |
| Different games | YES–YES | 35,959 | 915 | 2.54% | 2.43% | 1.05 |

Pairs within a date share legs, so these are not independent and carry no interval. Readings:

- Same-player pairs fail together, as CLA-002 §1.1 already records (latent ρ 0.22–0.58).
- Teammate NO–NO pairs co-miss 1.55× as often as independence predicts (binary φ ≈ +0.07). Two unders on the same team fail together when the game runs hot. CLA-002's v1 artifact has NBA teammates same stat at −0.039, measured on a different leg population; this cell needs its own estimate before the joint engine is trusted on NO-heavy tickets.
- Opponent and cross-game pairs are near independence. The cross-game lift of 1.05 is the slate-level factor.
- On 104 of the 196 tickets with two or more misses, at least two misses came from the same game.

Positive co-miss raises a single ticket's win probability relative to the independent product (CLA-002 §1.2) and concentrates losses across tickets. So within a ticket a same-team NO partner is not a reason to prune; across a wave it is a reason to keep the pair together on one ticket.

### 1.8 Injury and news context

**Pregame flags** on unique placed legs (`legs_context.jsonl`):

| Flag | Side | Flag true: n / hit / mean ask | Flag false: n / hit / mean ask |
|---|---|---|---|
| Teammate already out (`f5`) | NO | 21 / 95.2% / 0.896 | 572 / 87.2% / 0.885 |
| Opponent late out (`f13`) | NO | 48 / 93.8% / 0.895 | 360 / 88.6% / 0.889 |
| Environment (`f7`) | YES | 173 / 72.3% / 0.821 | 505 / 83.4% / 0.828 |
| Matchup (`f1`) | NO | 234 / 82.9% / 0.857 | 809 / 87.3% / 0.865 |
| Matchup (`f1`) | YES | 35 / 65.7% / 0.724 | 429 / 83.9% / 0.824 |
| Funnel (`f9`) | NO | 310 / 83.5% / 0.855 | 733 / 87.4% / 0.867 |

- A teammate who is already ruled out did not hurt NO legs in this sample (small n). Known absences are in the price.
- The Dec 26 failure was different: two 34-minute starters were Day-To-Day at placement and ruled out afterwards (CLA-007 §1.2, hole 2). No flag in this file measures *unresolved* status at placement. The news term in §2.3 is built on that, and it is untested.
- The YES environment flag and the NO matchup and funnel flags sit 2–10 points under their ask. They are candidates for the uncertainty term, not rules. `PREREG_context_signals_2026-12-16.md` governs them and I did not re-test them.

**Post-game cause tags**, Dec 25 only (33 unique missed legs, 306 unique hit legs): "injury usage shift" was tagged on 12 misses (36%) and 15 hits (5%); "blowout minutes" on 8 misses (24%) and 36 hits (12%); 14 misses (42%) were exact one-unit misses. These tags were assigned after the outcome and cover one slate, so they are a reason to build the news term, not evidence that it works.

### 1.9 Dabble slips

`dabble_ledger.csv`: 24 slip groups (19 with exactly 16 legs), 391 leg rows, 215 wins, 172 losses, 3 voids, 1 unresolved. Cohorts mix delivered slips (237 rows) with archived and offered variants.

- Leg hit rate 55.6%. Mean 7.2 misses per slip. The best slips had two misses; none was within one leg.
- On 19 slips with a model probability on every leg, the lowest-model-p leg hit 12 of 19 (63.2%) against 55.6% for the rest; the three lowest hit 61.4% against 54.8%. Model probability does not rank legs inside a slip. This matches CLA-019 finding 4 (the slips' problem is price, not leg selection) and its Phase 0 rule (use the market's no-vig price as the probability).

### 1.10 Design consequences

| Finding | Consequence for the spec |
|---|---|
| The loser cannot be identified (§1.2, §1.3) | Rank by expected failure contribution and accept a swap only on a measured gain. Never claim a ticket was "fixed" |
| Deletion does nothing; substitution moves slots 12–14 points (§1.4) | The safer rung of the same family is the first candidate. Drop is the last resort |
| Substitution is fairly priced (§1.4) | The multiple falls by what survival gains. Multiple preservation must be an explicit mode with its own ranking |
| Gap is uninformative; ask beats model (§1.2) | Probability is market-anchored (`p_surv`). Model edge is never a weakness or strength score |
| Reuse and multi-rung families carry half the damage (§1.5, §1.6) | Constraints are wave-level. Ranking includes wave-level sole-killer mass |
| Same-player and teammate NO pairs co-miss (§1.7) | Use conditional probability `c_i`, not `p_i`. Do not prune aligned pairs apart |
| Known outs are priced; unresolved statuses are not measured (§1.8) | The news term keys on unresolved status and time to lock |
| Model p does not rank Dabble legs (§1.9) | Dabble mode uses `q` and the CLA-019 value index |

---

## 2. Leg-level quantities

Every leg `i` on a candidate ticket carries four numbers. All inputs are timestamped before placement.

### 2.1 Calibrated hit probability `p_i`

| Venue | Definition | Source |
|---|---|---|
| Kalshi | `p_i = p_surv,i = min(p_shrunk, p_emp, p_stress) − pen_TR`, with `p_shrunk = p_mkt + clip(0.5·(p_cal − p_mkt), −0.03, +c_up)` | CLA-007 §5.1 |
| Kalshi, if endpoint E1 of CLA-007 fails | `p_i = p_mkt,i = (ask + bid)/2` | CLA-007 §12.3 |
| Kalshi `*PROT` YES leg | `p_i` from the standard sibling's quotes when the protected book's spread exceeds 0.04; the leg bought is still the protected one (§4.4) | CLA-038 §0 (protected books are about 6× wider) |
| Dabble | `p_i = q_i − 0.005`, `q` the no-vig price of the chosen side | CLA-019 §4.3, §6.4 |

The pruner never uses raw `model_p` or `p_cal` as the probability, and never ranks on `model − ask`.

### 2.2 Uncertainty `σ_i` and the lower bound `p_i^L` [H]

Uncertainty is carried on the logit scale so it composes with CLA-002 §8.

```
σ_cal,i = 1 / sqrt( n_cell · h_cell · (1 − h_cell) )          binomial error of the calibration cell that produced p_i
                                                               (cell = sport × side × ask band; h_cell its realized hit rate)
σ_dis,i = 0.5 · | logit(p_cal,i) − logit(p_mkt,i) |            half the model-market disagreement
σ_sp,i  = ( logit(ask_i) − logit(bid_i) ) / sqrt(12)          quote uncertainty, uniform inside the spread
σ_ctx,i = 0.10 · (number of adverse context flags on the leg)  [P]; flags from §1.8, capped at 3

σ_i     = clip( sqrt( σ_cal² + σ_dis² + σ_sp² + σ_ctx² ), 0.15, 0.60 )
p_i^L   = expit( logit(p_i) − 1.2816 · σ_i )                   10th percentile, as CLA-002 §8
```

Reference values [C, jq]: `p = 0.93, σ = 0.25 → p^L = 0.906`; `0.90, 0.25 → 0.867`; `0.90, 0.40 → 0.844`; `0.80, 0.35 → 0.719`; Dabble `0.57, 0.20 → 0.506`.

Why each term: `σ_cal` is small in dense bands and large in thin ones, so a leg from a 48-observation cell is not treated like one from a 1,800-observation cell. `σ_dis` makes a leg where model and market disagree uncertain in both directions, which is what §1.2 supports (gap predicts nothing about direction). `σ_ctx` is the hook for the pre-registered context signals and stays at zero until one of them passes its own test.

### 2.3 Injury and news sensitivity `NS_i` [H]

The question is how much of the leg's probability depends on information that has not arrived yet.

```
U_i      = players q ≠ leg's player, in the leg's game (either team), projected_minutes ≥ 20,
           status ∈ {Questionable, Doubtful, Day-To-Day, GTD} at the newest injury snapshot
π_q      = probability q sits:  Doubtful 0.85, Questionable 0.45, Day-To-Day / GTD 0.35          [P]
π_u,i    = 1 − Π_{q ∈ U_i} (1 − π_q)                          probability at least one of them sits
p_stress = stressed side probability, CLA-007 §6.3–6.4          (re-forecast with U_i forced OUT, or the k_vac fallback)
own_i    = 1 if the leg's own player is listed Questionable / Doubtful / Day-To-Day / GTD, else 0

p_news,i = (1 − π_u,i) · p_i + π_u,i · min(p_i, p_stress,i)
NS_i     = ln p_i − ln p_news,i  +  0.05 · own_i · [side = NO]                                   ≥ 0
```

- `NS_i = 0` when nobody relevant is unresolved. A teammate already ruled out contributes nothing, because the forecast and the price already contain him (§1.8).
- A YES leg whose own player is unresolved is not a news-sensitivity case. It is ineligible (existing own-player injury filter, `scripts/slate_planner.py:1082-1093`, cited in CLA-007 §1.2).
- Time to lock is handled by re-running the pruner, not by a decay factor: the pruner is run at build time and again at the last injury refresh before placement, and `U_i` shrinks as statuses resolve.
- STEAM (CLA-007 §7.2: our side got 4c or more cheaper with no newer forecast) is not folded into `NS_i`. It is a hard exclusion (§4.2, H9), because it is news the market has and the forecast does not.

### 2.4 Correlation contribution `c_i`

```
c_i  = P( leg i hits | every other leg on the ticket hits ) = P_win(T) / P_win(T \ i)
D_i  = [ (1 − c_i)/c_i ] / [ (1 − p_i)/p_i ]                   CLA-002 §8: how the rest of the ticket changes this leg's miss odds
```

- With the CLA-002 engine: both come from the block-conditional estimator at the conservative band end `ρ_lo`.
- Without it (today): `c_i = p_i · Π_{j ∈ same game as i} L_ij`, with `L_ij = Φ₂(Φ⁻¹p_i, Φ⁻¹p_j; ρ_ij) / (p_i p_j)` for the pair cells of `data/parlay_corr_v1.json`, and `L_ij = 1` for opponents and cross-game pairs. This is a pairwise approximation and is exact for at most two legs per game.
- Fully independent fallback: `c_i = p_i`, `D_i = 1`.

`D_i > 1` means the leg fights the ticket (for example a NO–YES pair on one player, lift 0.21 in §1.7 seen from the hit side). `D_i < 1` means it is aligned.

---

## 3. Marginal contribution to ticket failure

### 3.1 Definitions

For ticket `T` with win probability `P_win(T)`:

| Quantity | Formula | Meaning |
|---|---|---|
| Leave-one-out gain | `G_i = P_win(T \ i) / P_win(T) = 1 / c_i` | Factor by which survival rises if leg `i` is deleted |
| Log contribution | `ℓ_i = −ln c_i` | Leg `i`'s share of `−ln P_win` |
| Failure share | `φ_i = ℓ_i / Σ_j ℓ_j` | Normalized share; sums to 1 |
| Sole-killer probability | `SK_i,T = P_win(T) · (1 − c_i)/c_i` | Probability the ticket loses with `i` as the only miss |
| Wave sole-killer mass | `SK_i = Σ_{t ∋ i} SK_i,t` | Expected number of wave tickets lost to `i` alone (CLA-002 §8) |

Under independence `ℓ_i = −ln p_i` and `Σ ℓ_i = −ln P_win` exactly, so the decomposition is additive and order-free. Under dependence the `ℓ_i` do not sum to `−ln P_win` (aligned legs double-count the shared risk), which is why `φ_i` is normalized and why a swap is always scored by re-evaluating the ticket (§5), not by subtracting scores.

### 3.2 The weakest-link score

```
WL_i = −ln c_i  +  λ_σ · ( ln p_i − ln p_i^L )  +  λ_N · NS_i            λ_σ = 0.5,  λ_N = 1.0      [H]

p̃_i  = exp(−WL_i)                         robust conditional survival of the leg
P̃(T) = exp( −Σ_i WL_i )                   robust ticket survival: the pruner's objective
```

The three terms answer three separate questions: how likely is this leg to fail given the rest of the ticket; how wrong could that number be; how much of it rests on news that has not arrived. `λ_σ = 0.5` charges half of the distance to the 10th percentile. `λ_N = 1` charges the full expected news loss, because `p_news` is already an expectation.

Legs are ranked by `WL_i` descending. The *weak set* is

```
W = { legs with a mandatory flag (§4.2 H9) }  ∪  { the k legs with the highest WL },     k = max(3, #{ i : p̃_i < floor_class })
```

### 3.3 Worked example [C, hand for the table; jq for the ticket figures]

A 20-leg ticket: 17 legs at 0.93 and 3 at 0.78, independent.

- `P_win = 0.1382`. Each 0.78 leg carries 12.6% of `−ln P_win`; each 0.93 leg 3.7%. The three weak legs are 15% of the legs and 37.7% of the failure.
- Sole-killer probability: 0.0390 for each weak leg, 0.0104 for each strong one.
- Replacing the three with 0.92 legs gives `P_win = 0.2268` (×1.64) and multiplies the fair multiple by 0.61.

Four legs scored (no same-game partners, so `c = p`):

| Leg | `p` | `σ` | `p^L` | News | `−ln c` | `0.5·ln(p/p^L)` | `NS` | `WL` | `p̃` |
|---|---|---|---|---|---|---|---|---|---|
| A | 0.93 | 0.25 | 0.906 | none | 0.0726 | 0.0131 | 0 | 0.0857 | 0.918 |
| B | 0.90 | 0.40 | 0.844 | none | 0.1054 | 0.0324 | 0 | 0.1378 | 0.871 |
| D | 0.90 | 0.25 | 0.867 | one Day-To-Day starter, `p_stress` 0.80 → `p_news` 0.865 | 0.1054 | 0.0186 | 0.0397 | 0.1637 | 0.849 |
| C | 0.80 | 0.35 | 0.719 | none | 0.2231 | 0.0537 | 0 | 0.2768 | 0.758 |

Legs B and D have the same probability. D ranks weaker because of the unresolved starter, and B ranks weaker than a plain 0.90 leg because model and market disagree about it.

### 3.4 Tie-breaks for the weak ranking

Applied in order when two legs' `WL` differ by less than 0.005:

1. Higher wave sole-killer mass `SK_i` (the leg on more tickets, or on tickets more likely to win).
2. Higher `NS_i` (news can still be acted on; the other terms cannot).
3. Lower ask.
4. Higher market tail ratio `TR = (1 − ask_next) / (1 − ask)` (CLA-007 §2.2 d).
5. A listed safer rung exists (a cheap fix is available).
6. Later tip time (more time for adverse news).
7. Ticker, ascending (determinism).

---

## 4. Replacement candidates and hard constraints

### 4.1 Candidate generators

For each weak leg `w`, weakest first:

| ID | Candidate | Notes |
|---|---|---|
| `c1` | The next-safer listed rung of `w`'s own family, then the one after it, up to the class ask ceiling | Family count on the wave is unchanged. Evidence: §1.4 |
| `c2` | The best pool leg from a family and player not on the ticket, by `p̃` evaluated in the context of `T \ w` | Draws first from games with the fewest legs on this ticket |
| `c3` | Drop `w` (ticket gets one leg shorter) | Not available in Dabble mode. Only when `p̃_w` is below the class floor or `w` carries a mandatory flag |

`c1` is *wave-synchronous*: when family `f` moves to rung `r` on one ticket, every other wave ticket holding `f` is proposed the same move in the same pass. Otherwise the swap leaves a tighter rung of the same family on another ticket, which is the two-rung state §1.5 shows losing 18 times.

### 4.2 Hard constraints

A candidate that fails any of these is rejected with the code shown. None is a soft penalty.

| # | Constraint | Code | Source |
|---|---|---|---|
| H1 | Leg on at most 2 wave tickets (leg key and canonical player-market key) | `leg_cap` | `preplacement_gate.py:95-96` via CLA-007 §1.2 [V there] |
| H2 | Family on at most 2 wave tickets across all rungs | `family_cap` | CLA-007 §8.1 rule 1 |
| H3 | No candidate rung is tighter than the leg it replaces, nor tighter than any rung of its family on the wave | `tighter_rung` | CLA-007 §8.1 rule 2 |
| H4 | **Capped-player rule.** If a family is at its cap, or its safer rung is at the leg cap, no rung of that family is a candidate for any further ticket. The tighter rung is never a fallback | `capped_family_no_fallback` | Brief; CLA-007 hole 1 |
| H5 | One rung per family per ticket; one leg per player per ticket where the class requires it | `family_duplicate`, `player_duplicate` | CLA-007 §8.1 rule 4, §10.1 |
| H6 | Player on at most 3 wave tickets across families (warning-only until decision D5 of CLA-007) | `player_cap_warn` | CLA-007 §8.3 |
| H7 | CoS-094 low-count NO quarantine: a capped low-count NO leg sits on one ticket per slate | `cos094` | CLA-002 §9.4 [V there] |
| H8 | **Protected Picks always-on.** A YES player-prop candidate is the `*PROT` market whenever one is listed for that player, stat and line. A protected leg is never swapped for its standard sibling | `prot_required`, `prot_downgrade` | Standing orders lines 467, 515; CLA-038 §0 item 6 |
| H9 | Mandatory exclusions: STEAM, BLIND (`model − ask ≥ 0.12`), own-player unresolved status on a YES leg, spread above 0.04 with no standard sibling to price from | `steam`, `blind`, `own_status`, `spread` | CLA-007 §7 |
| H10 | Class rules: ask band, `p_surv` floor, veto and flag columns of the ticket's class | `class_rule` | CLA-007 §10.1 |
| H11 | **Dabble exactly 16.** Leg count after any action is 16. Drop is not a legal action. One leg per player; at most one leg per team per stat type; no `GAP15_BLOCK` or `GAP10_WATCH` leg; not in `app_not_offered.json` | `dabble_16`, `dabble_gate` | Standing orders lines 62, 96, 333; CLA-019 §4.2, §6.5 |
| H12 | Same-game dependence: no `NEST` or moneyline-spread pair; no pair with `ρ_lo < −0.15`; a replacement may not break up an aligned same-game pair unless both legs leave | `dependence` | CLA-002 §9.2, §9.3 |

Per-game leg caps are not introduced. Rule 7 is untouched.

### 4.3 The capped-player rule, stated exactly

Wave state before the pass: `cnt_leg[k]`, `cnt_fam[f]`, and `anchor[f]` = the lowest rung safety of family `f` on the wave (safety is the signed line: `+N` for NO, `−N` for YES).

```
admissible(r, ticket t, replacing w):
    f = fam(r)
    if f == fam(w):                                   # in-place rung change on a ticket that already holds f
        require safety(r) > safety(w)                 # strictly safer; never a downgrade
        require cnt_leg[r] + 1 <= 2                    # H1 on the new rung, after sync moves are counted
        # cnt_fam[f] is unchanged
    else:                                             # a new family for this ticket
        require cnt_fam[f] + 1 <= 2                    # H2
        require cnt_leg[r] + 1 <= 2                    # H1
        require safety(r) >= anchor[f] if f on wave    # H3
        require r is the safest rung of f inside the class band      # CLA-007 §8.1 rule 3
    if cnt_fam[f] >= 2 and t does not hold f:  reject (capped_family_no_fallback)       # H4
```

Dec 26 illustration [V inputs from CLA-007 §1.1–1.2]: Clingan REB NO sat at 16+ on two tickets and at 14+ on two more. Under H2 the family is full after the two 16+ tickets, so 14+ is not admissible on the 500X and 1000X tickets (H4), and 16+ is not admissible there either (H1 and H2). The pruner's only legal actions for that slot are `c2` or `c3`. Under family cap 2, the synchronous move in §4.1 is always feasible when a safer rung is listed: the family is on at most two tickets, and both move to the same rung.

### 4.4 Protected Picks always-on

- The family key strips `PROT`, so a protected leg and its standard sibling share every cap (CLA-007 §8.2 asks OpenCode to confirm `_base_series` does this).
- The pruner may replace a protected leg with another protected leg, or with a NO leg, or drop it. It may never propose the standard sibling of a YES leg to gain multiple or a tighter spread. CLA-038 handles overpriced protected cells the same way: replace the leg, never switch protection off.
- A protected first-half exit settles the leg at fair price and scales the payout; the ticket stays alive (CLA-038 §2.1, combo behaviour not verified there). The log therefore carries `p_alive = p_i + π_1H`, with `π_1H` the first-half-only exit probability, next to `p_i`. Ranking uses `p_i`.
- Each pass records the wave's reconciled `protected_picks` setting, as the Dec 26 coaching lesson requires (line 515).
- NO legs are outside the rule as I read lines 467 and 515 ("eligible pregame YES props"). The verbatim Dec 25 4:50 PM directive was not found in the lines I searched; if it covers NO legs, H8 extends by changing one predicate.

### 4.5 Dabble: exactly 16, replace only

- The weak set is at most three legs per pass. Every action is a one-for-one replacement from the current board.
- If a mandatory-flag leg has no admissible replacement, the output is `NO_SLIP`. A 15-leg slip is never produced.
- The slip's all-hit total must be re-read in the app after any change (CLA-019 §6.5 step 4); the pruner's proposal is marked `REQUOTE_REQUIRED`.

---

## 5. Swap scoring and acceptance

### 5.1 Quantities for a proposed action `a` (replace `w` with `r`, or drop `w`)

```
Δln P̃(a) = ln P̃(T') − ln P̃(T)                       robust survival gain; T' re-evaluated in full
Δln P(a) = ln P_win(T') − ln P_win(T)                 plain survival gain (p_i, with dependence)
Δln M(a) = ln ask_w − ln ask_r                        change in fair multiple;  = ln ask_w for a drop
Δln EV   = Δln P + Δln M                              change in fair expected value
η(a)     = Δln P̃ / (−Δln M)                           survival bought per unit of multiple given up
v_i      = ln( p̃_i / ask_i )                          survival per unit of price ("value ratio")
```

At market-calibrated prices `Δln EV = 0` and `η = 1`. Realized [X]: `η = 1.16` and `Δln EV = +0.022` on 217 unique legs (§1.4); `η = 1.08` on CLA-007's 2,743 pairs.

### 5.2 Three modes

| | `SURVIVAL` | `TARGET` | `DABBLE_16` |
|---|---|---|---|
| Used for | `LOCK_FIRST` tickets; the 10/15/20/25 ladder | 100X–1000X `VALUE_FIRST` tickets | Dabble 16-pick slips |
| Objective | Maximize `P̃(T)` | Maximize `P̃(T)` subject to the multiple band | Maximize slip value index |
| Weak ranking | `WL_i` descending | `v_i` ascending among legs with `WL_i` above the ticket median | `s_i = ln μ̂_i + κ·p_i` ascending, `κ = 1.37` (CLA-019 §6.2) |
| Accept a swap when | `Δln P̃ ≥ 0.02` and `Δln EV ≥ −0.01` | `Δln P̃ ≥ 0.02`, `Δln EV ≥ −0.01`, and `M_fair(T') ≥ (1 − τ)·M*`, `τ = 0.10` | `Δ Σ s_i ≥ 0.02` and `Δ Σ ln p_i ≥ 0`; then re-quote |
| Multiple | Output, with floor `M_fair ≥ M_min,class` | Target `M*` with tolerance `τ`; RFQ fill must still be ≥ 60% of fair | Read from the app |
| Drop allowed | Yes, if `p̃_w < floor` or mandatory flag | Only for a mandatory flag | Never |
| Legs touched per pass | `k = max(3, legs under floor)` | Same, limited by the multiple budget | At most 3 |

The 0.02 threshold is CLA-007's (a swap must raise survival by 2% in relative terms; a 0.80 leg for a 0.82 leg just clears it). The `−0.01` expected-value guard stops the pruner from buying survival at a worse exchange rate than the market's, which is what swapping into the 0.96+ band does (hit − ask = −1.9 points there, CLA-007 §2.2 a).

### 5.3 Payout-multiple preservation

**The budget.** A `TARGET` ticket starts with slack `B = ln M_fair(T) − ln((1 − τ)·M*)`. Each accepted swap spends `−Δln M`. When the next swap does not fit, the pruner tries the alternatives below in order and stops when none is admissible.

1. **A smaller step.** The nearest safer rung that fits the remaining budget.
2. **A cross-family leg at a similar price with a better value ratio** (`c2` with `ask_r ≤ ask_w / e^{B}` and `v_r ≥ v_w + 0.02`). This is the multiple-neutral swap: same price, better leg.
3. **A paired action.** Swap `w → r` and add a new leg `r2`, accepted only if the package as a whole satisfies §5.2: `ln p̃_r + ln p̃_r2 − ln p̃_w ≥ 0.02` with the multiple inside the band.
4. **Leave the leg** and log `multiple_floor`.

**Why step 3 rarely passes [C from X].** At market prices a package with the same price product has the same survival. With realized band rates (CLA-007 §2.2 a, c):

| Slot | Price product | Realized survival |
|---|---|---|
| Tight NO rung alone (ask 0.765) | 0.765 | 75.1% |
| Safer rung (0.919) plus an added leg at 0.83 | 0.763 | 91.5% × 79.6% = 72.8% |
| Two legs near 0.875 | 0.766 | 86.1% × 86.1% = 74.1% |

Restoring the multiple with an extra leg gives back all of the survival the swap bought, and a little more. So a 500X ticket that is pruned by rung substitution either becomes a lower-multiple ticket or is not pruned. The spec does not hide this: when the budget blocks a swap that `SURVIVAL` mode would accept, the log records the survival forgone (`dlnP_blocked`).

**Where the price budget is best spent [X, from CLA-007 §2.2 a].** Realized hit ÷ ask by NO ask band: 0.70–0.75 1.004; 0.75–0.80 1.022; **0.80–0.85 0.970**; 0.85–0.90 0.989; 0.90–0.95 1.001; 0.95+ 0.980. At a fixed multiple the worst legs are in 0.80–0.85 and above 0.95. `v_i` with a walk-forward band calibration reproduces this ordering; that is the `TARGET`-mode definition of the weakest link.

**RFQ interaction.** The fair multiple is not the fill. After the last accepted swap the ticket is re-quoted; `fill / fair ≥ 0.60` must still hold or the proposal is withdrawn and logged `under_target` (standing orders line 515). The pruner never relaxes the floor.

### 5.4 Tie-breaks among candidates

When two admissible candidates' `Δln P̃` differ by less than 0.005:

1. `c1` before `c2` before `c3`.
2. Smaller loss of multiple.
3. Lower family and player exposure on the wave after the swap.
4. The game with fewer legs on this ticket.
5. Narrower spread.
6. Lower `NS`.
7. Ticker, ascending.

### 5.5 Invariants and stopping

After the pass a ticket must satisfy:

| | Invariant |
|---|---|
| I1 | `min p̃_i ≥ floor_class` (0.90 Lock, 0.75 Value on `p_surv`; Dabble has no floor) |
| I2 | Fragility ratio `max WL / mean WL ≤ 2.0` (Lock only). Example [C, jq]: nineteen 0.92 legs and one 0.80 leg give 2.33 on `1 − p`, so that ticket fails until the leg is replaced |
| I3 | Every constraint H1–H12 holds for every leg, including legs the pruner did not touch |
| I4 | `SURVIVAL`: `M_fair ≥ M_min`. `TARGET`: `M_fair ≥ (1 − τ)·M*`. `DABBLE_16`: exactly 16 legs |
| I5 | `P̃(T') ≥ P̃(T)`. The pruner never returns a ticket it scores lower than its input |

Stop when no admissible action clears the acceptance rule, or after `2k` evaluated weak legs, or when the budget is spent. If I1–I4 cannot be met, the output is `NO_TICKET` (Kalshi) or `NO_SLIP` (Dabble). Both are valid results.

---

## 6. Pseudocode

```
function PRUNE_WAVE(tickets, pool, wave_state, cfg):
    # tickets: built tickets for one slate, each with class, mode and (for TARGET) target multiple
    # pool:    survival pool with p, sigma, NS inputs, flags, family key, rung safety, asks, quote and injury timestamps
    # wave_state: cnt_leg, cnt_fam, cnt_player, anchor, protected_picks setting
    assert pool.quote_time and pool.injury_snapshot_time are newer than cfg.max_age
    order = tickets sorted by class (LOCK_FIRST first), then by P_win descending     # locks get first call on family slots
    log = []
    for T in order:
        log.append( PRUNE_TICKET(T, pool, wave_state, cfg) )
    SYNC_FAMILIES(order, wave_state, log)                                            # §4.1: one rung per family across the wave
    for T in order: assert INVARIANTS(T, wave_state, cfg) or mark T as NO_TICKET
    return proposals, log

function PRUNE_TICKET(T, pool, W, cfg):
    S0 = SCORE(T)                                              # P_win, P̃, M_fair, per-leg c, p^L, NS, WL, v, SK
    mandatory = { i in T : STEAM(i) or BLIND(i) or OWN_STATUS(i) or not PROT_OK(i) }
    if T.mode == DABBLE_16:   ranked = legs by s_i ascending
    elif T.mode == TARGET:    ranked = legs with WL above the ticket median, by v_i ascending
    else:                     ranked = legs by WL descending
    ranked = apply tie-breaks of §3.4
    k = max(3, count(i : p̃_i < floor(T.class)));   if T.mode == DABBLE_16: k = 3
    weak = mandatory  +  first k of ranked not in mandatory
    budget = (T.mode == TARGET) ? ln M_fair(T) − ln((1 − cfg.tau) · T.target) : +inf
    record = new LogRecord(T, S0, ranked, weak)

    for w in weak:
        cands = []
        for r in SAFER_RUNGS(w, pool, T.class):   cands.append( (c1, r) )            # nearest first
        for r in CROSS_FAMILY(w, T, pool, top = cfg.n_c2):   cands.append( (c2, r) )
        if T.mode != DABBLE_16 and (w in mandatory or p̃_w < floor(T.class)):  cands.append( (c3, None) )

        best = None
        for (kind, r) in cands:
            reason = FIRST_FAILED_CONSTRAINT(kind, r, w, T, W, cfg)                  # H1..H12, §4.3
            if reason:  record.reject(w, kind, r, reason);  continue
            T2 = T with w replaced by r (or removed)
            S2 = SCORE(T2)                                                           # full re-evaluation, common random numbers
            dP̃ = ln S2.P̃ − ln S0.P̃;   dP = ln S2.P − ln S0.P;   dM = ln S2.M − ln S0.M
            if T.mode == DABBLE_16:
                ok = (S2.sum_s − S0.sum_s >= 0.02) and (S2.sum_lnp >= S0.sum_lnp)
            else:
                ok = (dP̃ >= 0.02 or w in mandatory) and (dP + dM >= −0.01) and (−dM <= budget)
                if not ok and −dM > budget and T.mode == TARGET:
                    pkg = PAIRED_ADD(T2, pool, W, cfg)                               # §5.3 step 3
                    if pkg passes §5.2:  T2, S2 = pkg;  ok = true
            if not ok:  record.reject(w, kind, r, WHY(dP̃, dP, dM, budget));  continue
            if best is None or BETTER(S2, best, tie-breaks §5.4):  best = (kind, r, T2, S2)

        if best:
            apply best to T;  update W (cnt_leg, cnt_fam, cnt_player, anchor);  budget += best.dM
            record.accept(w, best);   S0 = best.S2
        elif w in mandatory:
            record.fail(w, "mandatory_leg_no_replacement");   return record.close(NO_TICKET or NO_SLIP)
        else:
            record.keep(w)
    return record.close( PROPOSE if any accepted else NO_CHANGE )

function SCORE(T):
    if joint engine available:   P_win, c_i from CLA-002 block-conditional estimator at rho_lo
    else:                        c_i = p_i · Π same-game pair lifts;   P_win = chain product
    WL_i = −ln c_i + 0.5·(ln p_i − ln p_i^L) + 1.0·NS_i
    return { P: P_win, P̃: exp(−Σ WL_i), M: 1/Π ask_i, per-leg fields, SK_i over the wave }

function SYNC_FAMILIES(tickets, W, log):
    for each family f on two wave tickets at different rungs:
        r* = the safest rung of f currently on the wave
        for each ticket t holding a tighter rung of f:
            propose t: tighter → r*  through the same acceptance test;
            if rejected:  propose c2 or c3 for that slot;  log "family_rung_split_unresolved" if all fail
```

The pruner is a pure function of its inputs. It writes proposals and logs only; it never edits a ticket file, never calls a trading API, and its output goes through the unchanged placement gate.

---

## 7. Logging

One JSON line per ticket per pass, written to `research/weakest_link/<slate_date>/pruner_log.jsonl`. Nothing is inferred into the file; unknown values are null. The values in the example below are illustrative, not from a real ticket.

```json
{"run_id": "2026-12-27T09:05:11-08:00_a1b2", "spec": "CLA-054", "config_sha256": "…", "stage": "SHADOW_PAPER",
 "slate_date_et": "2026-12-27", "ticket_id": "D27_LOCK_20", "venue": "kalshi", "ticket_class": "LOCK_FIRST", "mode": "SURVIVAL",
 "target_multiple": null, "tau": null, "pass": "build|pre_placement_refresh",
 "inputs": {"pool_file": "…", "pool_sha256": "…", "quote_time_min": "…", "quote_time_max": "…", "injury_snapshot": "…",
            "joint_engine": "independent|pairwise_v1|cx_v2", "wave_state_sha256": "…", "protected_picks_setting": "on"},
 "before": {"n_legs": 20, "p_win": 0.164, "p_robust": 0.121, "p_mkt_product": 0.171, "fair_multiple": 5.8,
            "min_p_robust": 0.758, "fragility_ratio": 2.33, "n_mandatory": 0},
 "legs": [{"ticker": "…", "side": "no", "family": "…", "rung_safety": 14, "ask": 0.80, "bid": 0.78, "p": 0.80, "p_cal": 0.84,
           "sigma": 0.35, "p_low": 0.719, "ns": 0.0, "unresolved": [], "c": 0.80, "d": 1.0, "wl": 0.2768, "v": -0.054,
           "sk_ticket": 0.041, "sk_wave": 0.079, "wave_tickets": 2, "flags": ["TRAP_NO"], "rank": 1, "in_weak_set": true}],
 "candidates": [{"for": "…", "kind": "c1", "ticker": "…", "ask": 0.92, "p": 0.915, "wl": 0.101, "dlnP_robust": 0.176,
                 "dlnP": 0.134, "dlnM": -0.140, "dlnEV": -0.006, "eta": 1.26, "admissible": true, "reject_code": null,
                 "tie_break_rank": 1, "accepted": true},
                {"for": "…", "kind": "c2", "ticker": "…", "admissible": false, "reject_code": "family_cap"}],
 "actions": [{"type": "replace", "out": "…", "in": "…", "sync_group": "family:…"}],
 "after": {"n_legs": 20, "p_win": 0.188, "p_robust": 0.144, "fair_multiple": 5.0, "min_p_robust": 0.849, "fragility_ratio": 1.4},
 "blocked": [{"for": "…", "reject_code": "multiple_floor", "dlnP_blocked": 0.11}],
 "invariants": {"I1": true, "I2": true, "I3": true, "I4": true, "I5": true},
 "decision": "PROPOSE|NO_CHANGE|NO_TICKET|NO_SLIP|REQUOTE_REQUIRED",
 "settlement": {"out_leg_result": null, "in_leg_result": null, "ticket_result_as_built": null, "ticket_result_as_pruned": null}}
```

**Reject codes** (closed list): `leg_cap`, `family_cap`, `tighter_rung`, `capped_family_no_fallback`, `family_duplicate`, `player_duplicate`, `player_cap_warn`, `cos094`, `prot_required`, `prot_downgrade`, `steam`, `blind`, `own_status`, `spread`, `class_rule`, `dabble_16`, `dabble_gate`, `dependence`, `gain_below_threshold`, `ev_guard`, `multiple_floor`, `stale_quote`, `stale_injury`, `no_outcome_model`.

Rules:

- Every candidate evaluated is logged, accepted or not. A pass with no candidates logs why (`no_safer_rung_listed`, `pool_exhausted`).
- The `settlement` block is filled by the nightly grader, for the leg removed as well as the leg added. This gives CLA-015's two-sided loop its "passed winner" and "kept loser" counts without re-deriving anything.
- A daily roll-up `research/weakest_link/<slate_date>/summary.md` reports swaps by kind, reject-code counts, survival and multiple before and after, forgone survival under `multiple_floor`, and constraint violations (which must be zero).
- The log holds tickers and prices only. No account identifiers, balances or credentials.

---

## 8. Backtest design on graded historical tickets

Markdown, CSV and JSON only. No database is needed for any step.

### 8.1 Panels

| Panel | Source | Role |
|---|---|---|
| P1 placed tickets | `research/loss_autopsy/legs_all.jsonl` (Dec 1–25); `data/real_bets/*_receipt.json` and `2026-12-26_D26*.json` for later slates | Tickets as built, placement asks, leg grades, final stat (`actual`) |
| P2 replacement pool | `research/forward_tracker/log.jsonl` + `results.jsonl`: last snapshot **at or before the ticket's `placed` time** per (ticker, side) | Listed rungs, asks, bids, model and calibrated p, outcomes |
| P3 build-time pool | `research/slate_planner/<date>_leg_pool.csv` and the preflight markdown | What the builder could see; cross-family candidates |
| P4 context | `legs_context.jsonl`; `research/availability/<date>.md`; prediction JSON statuses | `U_i`, own-player status, context flags at placement |
| P5 Dabble | `data/real_bets/dabble_ledger.csv`; `research/dabble_tracking/slips/*.json`; board snapshots | Slips, backups listed in each slip file, prices |

This session used the last pre-tip snapshot for P2 (Appendix B). The registered run must use the placement-time snapshot; otherwise the replacement ask can include news that arrived after the ticket was built.

### 8.2 Arms

| Arm | Description |
|---|---|
| A0 | Tickets as placed |
| A1 | Constraints only: H1–H5 enforced, violating legs replaced by `c2` at random among admissible legs |
| A2 | Rung substitution only (`c1`), weak set by `WL` |
| A3 | Full pruner (`c1`, `c2`, `c3`), `SURVIVAL` mode |
| A4 | Full pruner, `TARGET` mode at each ticket's tagged multiple |
| C1 | Random-swap control: same number of swaps as the arm, random legs, same candidate generator and constraints. Exact expectation where it has a closed form (§1.2, §1.4), 2,000 draws otherwise |
| C2 | Naive control: drop the k lowest-ask legs |
| C3 | Upper bound: swap every swappable leg |
| S1–S4 | Score ablations of A3: ask only; `−ln c` only; plus uncertainty; plus news |

Lock-class tickets barely exist in P1 (CLA-007 §11.2: none on Dec 26). For the ticket-level endpoint the arms are also run on **rebuilt** tickets: one 20-leg ladder-style ticket per date from the P2 pool using CLA-007 §2.2 (f)'s builders, then pruned.

### 8.3 Endpoints (to be frozen before the run)

| ID | Question | Metric | Pass |
|---|---|---|---|
| W1 | Does the weak ranking carry information? | Within-ticket concordance of `WL` between missed and hit legs; S1–S4 compared | `WL` AUC ≥ 0.58 and not below ask-only by more than 0.01; each added term must not lower it |
| W2 | Do swaps improve the slots they touch, beyond chance? | Hit(in) − hit(out) on swapped slots, arm minus C1 | ≥ +3 points with a slate-clustered interval excluding 0 |
| W3 | Is survival bought at a fair price? | Mean `Δln EV` per accepted swap at realized outcomes; `η` | `Δln EV ≥ −0.01` (interval lower bound ≥ −0.03) |
| W4 | Do tickets improve? | Misses per ticket; share with zero and with at most one miss; A3 vs A0 and vs C1, on rebuilt lock tickets | Zero-miss share up by ≥ 3 points absolute on 20-leg tickets and above C1 (this is CLA-007 E5) |
| W5 | Are constraints airtight? | Count of H1–H12 violations in any output; count of tighter-rung fallbacks on capped families | Exactly 0 |
| W6 | What does the multiple band cost? | Survival forgone under `multiple_floor`; realized multiple retained | Reported, no threshold; feeds the owner decision in §10 |
| W7 | Dabble | Change in `Σ s_i` and in leg hit rate on swapped slots vs the slip file's listed backups chosen at random | Hit(in) − hit(out) ≥ 0 with the interval's lower bound ≥ −3 points; exactly 16 legs in every output |
| W8 | News term | Hit − `p` for legs with `π_u > 0` vs matched legs with `π_u = 0`; calibration of `p_news` | Legs with `π_u > 0` under-perform `p` by ≥ 2 points and `p_news` is within 1.5 points of realized |

Uncertainty: bootstrap over slate dates, 2,000 resamples, seed fixed. Legs are de-duplicated to unique (date, ticker, side) for leg-level endpoints and tickets are resampled whole for ticket-level ones. Holm across W1–W4 at 0.05.

### 8.4 Power [C]

- W2 at the observed sizes: 77.9% vs 91.7% on 217 unique legs is far beyond noise for the raw difference, but the test is against the random control, which uses the same generator and gets the same 12–14 points. The detectable arm-minus-control difference with 217 legs per arm is about 8 points at 80% power; 3 points needs roughly 1,500 unique swapped legs. December supplies 217. W2 therefore reads out on F1–F2 sportsbook ladders (CLA-007 §12.1) and on the prospective log.
- W4: 13 rebuilt tickets per builder exist for December (CLA-007 §2.2 f). A 3-point change in a zero-miss share near 10% needs about 1,800 tickets per arm. W4 is a prospective, shadow-log endpoint. On December data it can only be reported.
- W5 needs no sample: it is a property test over every output.
- W8: the tracker has about 145 graded lock-band NO legs per date (CLA-007 §12.2); the share with an unresolved 20-minute player in the game is unknown and is the first output of the run.

### 8.5 Leakage and exposure rules

1. Every input to a decision is time-stamped at or before the ticket's `placed` time. The replacement ask, the injury snapshot and the model output all come from that cut.
2. `actual`, `result`, `minutes`, `final`, `dnp` and every post-game tag are outcome fields and may appear only in grading.
3. `l10_reach` and the other history fields in `legs_all.jsonl` are used only if the builder confirms they exclude the game being graded.
4. Dec 1–25 is exposed: this report, CLA-007 and the loss-autopsy studies have all looked at outcomes. Thresholds (`λ_σ`, `λ_N`, 0.02, 0.01, `τ`, `k`, `π_q`) are frozen at the commit that starts the registered run. Confirmation uses slates from Dec 27 2026 onward.
5. Nov 28–29 are excluded, as in FBQ-746.
6. A swap whose replacement has no settled outcome is dropped from both arm and control, and the count is reported.
7. Variants of W42, W43 and the leg-level `p_cal > ask` gate are not re-tested as selectors (CLA-007 §12.3).

### 8.6 Kill rules

| If this fails | Then |
|---|---|
| W1 for the uncertainty or news term | That term's weight is set to 0; the ranking falls back to `−ln c` |
| W2 or W3 | The pruner is reduced to constraints plus rung substitution on request (CLA-007's E5 kill) |
| W4 | No claim that the pruner improves ticket outcomes; it stays as a constraint and logging layer |
| W5 | Not shippable at any stage until fixed |
| W7 | Dabble mode proposes nothing; CLA-055 owns slip construction |
| W8 | `λ_N = 0`; VACANCY remains a logged flag |

### 8.7 What the exploratory pass already shows

§1 is a first, unregistered pass through arms A0, A2 (ask-ranked), C1, C2 and C3 on P1. Summary: W1-like concordance 0.58 by ask; slot gain 12–14 points in arm and control alike; `Δln EV` about +0.02; zero ticket-level effect; C2 at chance. It used pre-tip asks, had no cross-family candidates, and had no uncertainty, news or dependence terms. It supports building the constraint layer and rung substitution now and treats everything else as a hypothesis.

---

## 9. Implementation tickets

All ship as UNWIRED code and shadow logs. None edits the live gate or placement scripts.

| ID | Engine | Deliverable | Acceptance |
|---|---|---|---|
| FB-WL-1 | Freebuff | Registered backtest of §8 on P1–P4 with placement-time snapshots; arms A0–A4, C1–C3, S1–S4 | Tables for W1–W6 with slate-clustered intervals; counts of swappable legs by reason for non-swappability; reproduces §1.2 and §1.4 within rounding when run with pre-tip asks |
| FB-WL-2 | Freebuff | Uncertainty cells: `n_cell`, `h_cell` by sport × side × ask band, walk-forward; `σ` distribution; W1 ablation | Frozen cell file; reliability of `p^L` (share of cells whose realized rate falls below `p^L` should be near 10%) |
| FB-WL-3 | Freebuff | News panel: per leg, unresolved ≥ 20-minute players at placement, later status, `p_stress` where a re-forecast exists; W8 | `π_q` estimated per status with intervals, replacing the [P] values |
| FB-WL-4 | Freebuff | Pair-lift table for NO-heavy pools (teammates NO–NO, same player different stat), binary φ converted to latent ρ per CLA-002 §6.4 | Cells with n ≥ 500 pairs, game-clustered intervals; feeds `parlay_corr_v2.json` |
| OC-WL-1 | OpenCode | `parlay_lab/lockfirst/pruner.py` per §6: `SCORE`, `PRUNE_TICKET`, `PRUNE_WAVE`, `SYNC_FAMILIES`, three modes | Unit tests: reproduces §3.3 values; Dec 26 fixture never proposes Clingan 14+ on a third ticket and reports `capped_family_no_fallback`; I5 holds on 1,000 random tickets; pure function (inputs unchanged) |
| OC-WL-2 | OpenCode | Constraint module H1–H12 with reject codes; property tests | Zero violations over randomized waves; a YES prop with a listed protected market is never proposed as standard; Dabble output is always 16 legs or `NO_SLIP` |
| OC-WL-3 | OpenCode | Logger and nightly settlement join (§7) | Schema validated; every evaluated candidate present; settlement block filled for removed and added legs |
| OC-WL-4 | OpenCode | CLI: `python -m parlay_lab.lockfirst.pruner --wave <dir> --pool <csv> --mode auto` printing proposals only | Matches CLA-007 §9.4's interface; exit code non-zero on any invariant failure |

**Interfaces to neighbouring briefs.** CLA-053 (veto bridge) supplies the STEAM, VACANCY and ceiling flags this spec consumes as H9 and `NS` inputs. CLA-055 (Dabble optimizer) should call `PRUNE_TICKET` in `DABBLE_16` mode as its final pass and own slip construction and the app quote. CLA-056 (nightly counterfactuals) reads the `settlement` block.

**Rollout.** UNWIRED now. SHADOW_PAPER once OC-WL-1 to 3 pass: proposals are printed beside every preflight and nothing changes at placement; at least 10 slates and 300 logged swaps. Any live use needs W2–W5 to pass on prospective data and the owner's sign-off. The constraint checks H2–H4 are the exception already argued in CLA-007 §12.4: they repair an existing rule and need unit tests and a replay, not a backtest.

---

## 10. Decisions for the owner

| # | Decision | Recommendation |
|---|---|---|
| D1 | A pruned `TARGET` ticket cannot keep both its multiple and its survival gain (§5.3). Which gives way? | Keep the 10% band. Log the survival forgone. Let the Lock ladder carry the survival objective |
| D2 | Should a wave-synchronous rung change be allowed to alter a ticket the pruner was not asked about? | Yes, as a proposal in the same pass; the alternative is a known two-rung split |
| D3 | Does Protected Picks always-on cover NO legs? | Treat as YES-only until the Dec 25 4:50 PM wording is confirmed |
| D4 | Dabble: is `NO_SLIP` acceptable when a flagged leg has no replacement? | Yes. Line 333 fixes the slip at 16 legs; it does not require a slip every day |
| D5 | `k`: the brief's "weakest link" is one leg; CLA-007 uses three | Three, with the 0.02 gain test deciding how many swaps actually happen |

Nothing here changes the $5 or $1 stake rules, adds a per-game leg cap, or relaxes the 60% fill-to-fair floor.

---

## 11. Not verified, and risks

- **All [X] numbers.** Twenty December dates, already examined by other studies, no intervals, legs repeated across tickets.
- **Swappable coverage.** 359 of 8,194 ticket-legs. The 217 unique legs may not represent legs whose safer rung is unlisted or priced above 0.98.
- **Replacement prices.** Last pre-tip tracker asks, not placement-time RFQ prices. Combo RFQ fills at 55–100% of fair were not modelled.
- **Ticket-win reconciliation.** Four tickets flagged won against one with zero graded misses.
- **Uncertainty and news terms.** `σ` components, `λ_σ`, `λ_N`, `π_q` and `σ_ctx` are untested. `p_stress` needs the offline re-forecast of CLA-007 OC-LF-4, which does not exist yet.
- **Dependence.** No joint engine was run. The pair-lift fallback is exact only for two legs per game, and the teammate NO–NO cell disagrees in sign with the v1 artifact's nearest cell.
- **Co-miss table.** Mixed NBA and NHL, placed legs only (selected by our own builder), pair-type marginals rather than leg-level expected values.
- **Context flags and cause tags.** Flags are governed by an existing pre-registration I did not re-run; cause tags are post-hoc and cover one date.
- **Dabble.** The ledger mixes delivered and non-delivered variants, carries no market price, and has 19 usable slips. The payout law and tier scaling remain as CLA-019 left them.
- **Protected Picks.** The Dec 25 4:50 PM directive's wording, NFL protected rule text and combo settlement at fair price are unverified (the last two per CLA-038).
- **Gate helpers.** `_base_series` and `_norm_line_token` behaviour is assumed as in CLA-007 §8.2.
- **Code line references** are quoted from CLA-007 and CLA-002; I did not re-open the gate source in this session.

---

## Appendix A — thresholds

| Symbol | Value | Used in | Status |
|---|---|---|---|
| `z` for `p^L` | 1.2816 (10th percentile) | §2.2 | CLA-002 §8 |
| `σ` clip | 0.15 to 0.60 | §2.2 | [H] |
| `σ_ctx` per flag, cap | 0.10, 3 flags | §2.2 | [P]; 0 until a context signal passes |
| `π_q` | Doubtful 0.85, Questionable 0.45, Day-To-Day/GTD 0.35 | §2.3 | [P]; FB-WL-3 |
| Unresolved-player minutes | ≥ 20 projected | §2.3 | CLA-007 §7.3 |
| Own-status NO penalty | 0.05 | §2.3 | [P] |
| `λ_σ`, `λ_N` | 0.5, 1.0 | §3.2 | [H] |
| Weak-set size `k` | max(3, legs under floor); Dabble 3 | §3.2 | CLA-007 §9.2 |
| Tie window | 0.005 in `WL` or `Δln P̃` | §3.4, §5.4 | [H] |
| Swap gain threshold | 0.02 in `Δln P̃` (Dabble: `Δ Σ s`) | §5.2 | CLA-007 §9.2 |
| Expected-value guard | `Δln EV ≥ −0.01` | §5.2 | [H]; realized +0.02 [X] |
| Multiple tolerance `τ` | 0.10 | §5.2 | [H], D1 |
| Fill-to-fair floor | 0.60 | §5.3 | Standing orders line 515 [V] |
| Fragility ratio | ≤ 2.0 | §5.5 | CLA-007 §9.2 |
| Class floors on `p̃` | 0.90 Lock, 0.75 Value | §5.5 | CLA-007 §10.1 |
| Leg cap, family cap, player cap | 2, 2, 3 (warn) | §4.2 | CLA-007 §8 |
| `ρ_lo` pair ban | < −0.15 | H12 | CLA-002 §9.2 |
| Dabble `κ`, haircut | 1.37, 0.005 | §2.1, §5.2 | CLA-019 §6.2, §6.4 |
| Max replacement ask in the backtest | 0.98 | §1.4 | [H] |

## Appendix B — how the exploratory numbers were produced

All with `jq` (1.x) over the files in §0; no Python, DuckDB or database.

- **Ticket panel, detection, sole killer, concordance, reuse, co-miss (§1.1–1.3, §1.6, §1.7).** `jq -s` over `legs_all.jsonl`, legs with `result` in {hit, miss}, grouped by `combo`. Detection tables use tickets with at least six priced legs (214). Chance values are hypergeometric: `C(n−m, k−m)/C(n, k)` for "every miss flagged" and `1 − C(n−m, k)/C(n, k)` for "any miss flagged". Unique legs are keyed by slate date, ticker and side.
- **Tracker extract.** `grep` for NBA and NHL rows of `forward_tracker/log.jsonl`, keeping player rows with `logged_at < tip`, then the latest row per `leg`: 18,135 legs, saved as `CLA-054_scripts/ft_last_pretip.jsonl` (fields: leg, time, ask, bid, model p, calibrated p).
- **Rung substitution (§1.4).** The three files are concatenated and slurped. Family key = series with `PROT` stripped + event + player token + side; rung = last ticker token. Next-safer rung = smallest listed rung above (NO) or largest below (YES). Replacement outcome = tracker result for that ticker and side, falling back to `actual` against the rung. Swappable = replacement ask present, above the placed ask, at most 0.98, outcome known.
- **Family exposure (§1.5).** Family = player + market with `PROT` stripped + side, per slate date; safest rung = highest `thr` for NO, lowest for YES.
- **Context and cause tags (§1.8).** `legs_context.jsonl` de-duplicated by date, ticker and side; `legs_causal_tags.jsonl` de-duplicated the same way (Dec 25 only).
- **Dabble (§1.9).** `jq -R -s` over `dabble_ledger.csv`, split on commas (no quoted commas were seen in the fields used).
- **Closed-form values** marked "jq" in §2.2, §3.3, §5.3 and §5.5 were computed with `jq -n`. The four-leg table in §3.3 was computed by hand.

## Appendix C — files written

- `research/claude_architect/reports/cla-054_weakest_link_pruner__identifying_and_replacing_t.md` (this report)
- `research/claude_architect/reports/CLA-054_scripts/ft_last_pretip.jsonl` (derived extract: last pre-tip tracker snapshot per NBA/NHL prop leg; no secrets, no account data)
