# CLA-302 — Implementation Prototype: Follow-through on CLA-266 (marginal effect of adding one leg)

Worker 4, 2026-12-27 (started 2:19 PM PT). Reference input: `cla-266_implementation_prototype_marginal_effect_of_adding_one_leg_b.md`. Builds on CLA-176, CLA-207 and CLA-266.

Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Research and shadow output only. Nothing here opens a database, places an order, sends an RFQ or edits production code.

**Holdout.** No result for any game dated December 27 or later was read. From today's 23 placement receipts I used only pre-bet fields: tag, time, stake, fee, contracts, posted and fill multiple, and each leg's ticker, side, ask, bid, type, phase and start time. Every hit rate, calibration figure and Brier score in this report ends on December 26.

## 1. What this adds and what it found

CLA-266 left four things open: its price formula had no forward test, its "large tickets hit less" effect had no explanation, its leg feed had no protected-leg quotes, and its Python port had never been checked. This brief closes the first three with data and the fourth by desk check.

**What ran.** `python3` is refused in this runner. Every number below came from single-line inline `jq` programs on files on disk; they are saved as `.jq` files in `research/claude_architect/reports/CLA-302_scripts/`. The Python files in that folder were written against the `jq` outputs and **have not been executed**.

1. **The CLA-266 price formula passed its first forward test on multi-sport tickets and failed on NBA-only tickets.** The formula (paid price per contract = product of the leg asks + a dollar floor `f`, with `f` = $0.001525) was filed at 9:20 AM PT. Blaine's 23 tickets ($68.73 staked) were placed between 12:21 and 1:45 PM PT. Mean absolute error in log paid multiple: 1.167 for "every leg pays its full 1/ask", 0.243 for the formula, 0.234 with CLA-266's same-day update, 0.305 for the eight-parameter regional curve refit through December 26. On the 15 multi-sport protected tickets the same-day formula was within 0.071. On the 8 NBA-only tickets it was off by 0.540: those tickets filled at better prices than predicted.

2. **The payout cap is real and it bound today.** CLA-266 said no ticket can be paid more than `1/f`. The three multi-sport 1000X tickets posted 21,195x, 33,979x and 38,301x and each filled at 526.3x ($0.0019 per contract). Their 500X siblings filled at 500x, 625x and 526x. The $8.23 staked on those three 1000X tickets wins $1,190, $1,190 and $1,667. The 500X tickets in the same families win $1,190, $1,389 and $1,591, on leg sets that are 3 to 10 times more likely to survive at the mid prices.

3. **A one-line pre-bet check would have flagged all three.** New function `rung_plan`: for target multiple `T` the credit left at the target is `1 − f·T`; at or below zero the target is above the cap. Walk-forward on 175 earlier fills that carried a target (12 test days, floor from earlier days only): targets flagged above the cap reached 95% of target on 9 of 41 (22%), with a median paid multiple of 0.71 of target. Targets flagged fine reached it on 51 of 78 (65%). Today 13 of 13 fine targets were reached and 2 of 5 above-cap targets were (both NBA-only).

4. **"Large tickets hit less" is about which legs get picked, not about ticket size.** Through December 26, legs at 90¢+ that only ever sat on tickets under 1,000x posted hit 92.8% against a 92.9¢ ask (n 1,476). Legs that reached any ticket of 1,000x or more hit 3.0 points under their ask. The ones also used on smaller tickets missed by the same margin there (−3.6 points on 897 ticket-legs) as on their large tickets (−3.5 on 960). Most of the gap is protected floors, and it sits in December 10–25; December 26 showed none. No ticket-size haircut is warranted. `SIZE_INEFFICIENT` stays a price label.

5. **A protected leg's own mid can stand in for a missing twin quote.** CLA-266 took a protected floor's probability from its standard twin's mid and returned nothing when the twin was not tracked. On today's tickets 66 protected legs had both: own mid minus twin mid averaged +0.24¢, 64 of 66 were within 1¢, all within 2¢. With that fallback, the 882 ticket-legs v1 would have left without a probability get one, and 217 of them are protected floors asked 90¢+ whose own mid is under 90¢.

6. **Three variants were tested and rejected**: a floor split by one sport against several (worse overall walk-forward, 0.381 against 0.351; better on one-sport tickets only), a floor split by share of YES legs (0.375 against 0.351), and pricing off the product of mids (0.437 on today's fills). All are in the multiple-testing ledger (section 10).

7. **The CLA-266 Python port reads as faithful.** A line-by-line desk check found seven defects, none of which changes a number CLA-266 reported: two wrong values on inputs outside its tests (upper-case sport names and the ledger label `cbb`), one misleading total, three crashes on edge inputs and one rounding difference. A corrected copy is saved. It has not been run either.

**Recommendation.** Add `rung_plan` to the placer's pre-bet receipt as a shadow field now. Whether to stop building rungs flagged above the cap is Blaine's decision, because it lowers the headline multiple; the evidence is 31 of 38 earlier 1000X-class targets and 3 of 5 today falling short. Everything else stays in shadow until graded forward data exist (section 13).

## 2. Inputs

| Input | Rows used | Dates | Use |
|---|---|---|---|
| `data/real_bets/2026-12-27_D27_*.json` | 23 tickets, 1,689 ticket-legs, 450 unique legs | Dec 27, placed 12:21–1:45 PM PT | Forward price test, rung pairs, pre-bet audit (pre-bet fields only) |
| `research/forward_tracker/log.jsonl`, slots 12:00 and 1:00 PM | 384 standard YES quotes | Dec 27, logged 12:14 and 1:07 PM PT | Twin quotes for protected legs |
| `data/prewarm_pool/pool_20261227T1411.json` | 426 pre-game legs | Dec 27, 2:11 PM PT | Leg feed v2 |
| `CLA-079_scripts/obs.jsonl` | 409 priced core-sport combos; 341 at 20x posted or more (20 days) | Oct 21 – Dec 26 | Floor history, walk-forward variants, rung rule |
| `CLA-175_scripts/tl.jsonl` | 4,532 unique slate-legs at 80¢+ on fully priced tickets | 18 slates, Nov 30 – Dec 26 | Size-effect decomposition |
| `CLA-297_scripts/graded_bidask_legs.jsonl` | 405 placed legs with a recorded bid | Dec 25–26 | Own-mid calibration check |
| `CLA-266_scripts/*` | | | Reference programs, port under desk check |

## 3. Definitions added in v2

Prices are dollars per contract. `ln` is the natural log. `A` is the product of the asks already on the ticket, `a` the candidate's ask, `f` the dollar floor.

| Item | Definition |
|---|---|
| `p_hat` for a `*PROT` YES leg | `min(twin mid, ask)` when the standard twin is quoted with bid above 0 and width at most 5¢ (`p_src = "twin_mid"`); otherwise `min(own mid, ask)` (`p_src = "prot_mid"`). v1 returned null in the second case. |
| `PROT_MID_LT90` | New label: protected floor asked 90¢+, no usable twin, own mid under 90¢. Sits after `PROT_TWIN_LT90` in the label order. `PROT_TWIN_MISSING` is retired. |
| `max_base_posted_eff60` | Largest posted multiple of the ticket at which adding this leg still buys 0.60 of log payout per unit of log survival. With `e = p_hat^(−0.6)`: zero if `a·e ≥ 1`, else `(1 − a·e) / (f·(e − 1))`. |
| `rung_plan(targets, f)` | For each target `T`: `paid_cap = 1/f`; `credit_at_target = 1 − f·T`; `needed_posted = 1/(1/T − f)` when `1/T > f`, else null; verdict `OK` (credit 0.60 or more), `SIZE_INEFFICIENT` (between 0 and 0.60), `TARGET_ABOVE_CAP` (0 or less). |
| Ticket audit | Per placed ticket: posted, paid, `paid_hat = 1/(A + f)`, independent-leg survival at `p_hat`, expected misses, label counts, count of legs with `eff` under 0.60, mean break-even. |
| Rung pair | For adjacent rungs of one ticket family: legs added and dropped, `Δln(paid) / Δln(posted)`, survival of the added and dropped legs at their mids. |

Unchanged from CLA-266: `mid`, `width`, the class rule, `kappa_mid`, `WIDE_QUOTE` (wider than 5¢), `MAKER_CHECK` (ask 99¢+), `ADD_INEFFICIENT` (`kappa_mid` under 0.60), `breakeven_p`, `eff`, the same-day floor update `(n·median_today + prior)/(n + 1)`, and the Kalshi blocks (`NCAAB_EXCLUDED`, `YES_PLAYER_NEEDS_PROT`, `YES_PLAYER_NO_PROT_SERIES`, `OUT_OF_SCOPE`).

Worked values at the prior floor, $0.001525 (cap 655.7x), and at $0.0019 (cap 526.3x), which is the price four of today's tickets filled at and close to the same-day floor after the first six fills ($0.00195):

| Target | Credit at target, prior | Posted needed, prior | Credit at target, $0.0019 | Posted needed, $0.0019 | Verdict (prior / $0.0019) |
|---|---|---|---|---|---|
| 50x | 0.924 | 54x | 0.905 | 55x | `OK` / `OK` |
| 100x | 0.848 | 118x | 0.810 | 124x | `OK` / `OK` |
| 250x | 0.619 | 404x | 0.525 | 476x | `OK` / `SIZE_INEFFICIENT` |
| 500x | 0.238 | 2,105x | 0.050 | 10,000x | `SIZE_INEFFICIENT` / `SIZE_INEFFICIENT` |
| 1,000x | −0.525 | none | −0.900 | none | `TARGET_ABOVE_CAP` / `TARGET_ABOVE_CAP` |

A 92¢ leg with a 91¢ mid is worth adding up to 298x posted at the prior floor and up to 239x at $0.0019. A 98¢ leg with a 96¢ mid never is (`max_base_posted_eff60` = 0).

## 4. Forward price test on the 23 December 27 fills

Programs `stage_e_extract_tickets.jq` and `stage_e_price_forward.jq`. The price is `1 / fill_multiple` (before fees, the same convention as `obs.jsonl`). The product of asks reproduces each receipt's logged posted multiple on all 23. Error is the absolute log difference between predicted and paid price.

| Tickets | n | Full credit (price = product of asks) | Floor, prior $0.001525 | Floor, same-day update | CLA-297 constant $0.001036 | Regional curve refit through Dec 26 |
|---|---|---|---|---|---|---|
| All | 23 | 1.167 | 0.243 | 0.234 | 0.311 | 0.305 |
| Multi-sport protected (families A, B, C90) | 15 | 1.487 | 0.124 | 0.071 | 0.295 | 0.252 |
| NBA only (families NO90, YES90) | 8 | 0.567 | 0.465 | 0.540 | 0.341 | 0.405 |
| Under 300x posted | 9 | 0.186 | 0.124 | 0.135 | 0.138 | 0.149 |
| 300–3,000x posted | 7 | 0.684 | 0.401 | 0.404 | 0.397 | 0.317 |
| 3,000x posted and over | 7 | 2.911 | 0.236 | 0.191 | 0.447 | 0.494 |

- The first two formula columns were fixed before the tickets existed. The CLA-297 constant and the full-credit column reproduce that brief's figures (0.311 and 1.167) from an independent extraction.
- The regional curve is my refit of CLA-176's four-region straight lines on all 409 rows through December 26 (slopes 0.99, 0.94, 0.57, 0.18). It predicted 1,003–1,116x for the three multi-sport 1000X tickets; they paid 526x.
- CLA-266 warned that the floor was too harsh above 3,000x posted. Today it was not: bias −0.014 on 7 tickets at the prior.
- Signed error at the prior: the formula's price was 10% too low on multi-sport tickets (bias −0.103) and 54% too high on NBA-only tickets (bias +0.435).

Realized floor (paid price minus product of asks):

| Family | Tickets | Realized floor, range | Composition |
|---|---|---|---|
| Multi-sport protected A, B, C90 | 15 | $0.00127 to $0.00334, median $0.00187 | NBA + NFL + NHL; 82% YES legs, mostly protected floors |
| NBA YES90 | 4 | $0.00074 to $0.00187 | NBA only; all YES (protected floors and team legs) |
| NBA NO90 | 4 | −$0.00062 to +$0.00015 | NBA only; all NO (180 player ceilings, 89 team legs) |

The all-NO NBA family filled at or under the product of its asks at every rung. That is 4 tickets from one minute of one afternoon. I tested the two obvious generalisations on history and neither holds up (section 10).

Per ticket, in placement order. "Predicted" uses the same-day floor known at that moment. "To win" is the receipt's contract count in dollars.

| Ticket | Time (PT) | Legs | Posted | Predicted | Paid | Stake | To win |
|---|---|---|---|---|---|---|---|
| PROT_A_50X | 12:21:02 | 39 | 70x | 63x | 59x | $2.50 | $137 |
| PROT_B_50X | 12:21:21 | 38 | 68x | 60x | 63x | $2.49 | $145 |
| PROT_B_100X | 12:21:41 | 45 | 158x | 122x | 125x | $2.49 | $291 |
| PROT_B_250X | 12:22:00 | 56 | 537x | 286x | 263x | $2.48 | $610 |
| PROT_A_100X | 12:22:22 | 45 | 144x | 115x | 108x | $2.49 | $250 |
| PROT_A_250X | 12:22:44 | 59 | 557x | 273x | 256x | $2.48 | $595 |
| PROT_B_500X | 12:24:21 | 76 | 3,001x | 438x | 625x | $2.38 | $1,389 |
| PROT_A_500X | 12:25:32 | 68 | 5,007x | 479x | 526x | $2.42 | $1,190 |
| PROT_C90_50X | 12:27:34 | 46 | 68x | 61x | 56x | $3.49 | $181 |
| PROT_C90_100X | 12:27:56 | 57 | 154x | 119x | 110x | $3.48 | $357 |
| PROT_C90_250X | 12:28:32 | 77 | 651x | 285x | 286x | $3.45 | $921 |
| PROT_C90_500X | 12:30:44 | 116 | 7,385x | 485x | 500x | $3.40 | $1,591 |
| PROT_C90_1000X | 12:34:38 | 124 | 21,195x | 509x | 526x | $3.39 | $1,667 |
| PROT_A_1000X | 12:35:12 | 73 | 38,301x | 517x | 526x | $2.42 | $1,190 |
| PROT_B_1000X | 12:35:36 | 88 | 33,979x | 524x | 526x | $2.42 | $1,190 |
| NBA_NO90_100X | 1:39:01 | 49 | 119x | 97x | 128x | $3.48 | $417 |
| NBA_NO90_250X | 1:39:28 | 59 | 295x | 191x | 313x | $3.42 | $1,000 |
| NBA_NO90_500X | 1:39:55 | 73 | 538x | 270x | 588x | $3.35 | $1,842 |
| NBA_NO90_1000X | 1:40:31 | 88 | 2,853x | 454x | 2,000x | $3.12 | $5,833 |
| NBA_YES90_100X | 1:44:12 | 77 | 177x | 134x | 143x | $3.49 | $467 |
| NBA_YES90_250X | 1:44:40 | 97 | 886x | 337x | 333x | $3.40 | $1,061 |
| NBA_YES90_500X | 1:45:08 | 110 | 1,787x | 415x | 625x | $3.33 | $1,944 |
| NBA_YES90_1000X | 1:45:36 | 129 | 6,167x | 499x | 1,111x | $3.37 | $3,500 |

Four of the multi-sport tickets filled at exactly $0.0019 and none below $0.0016. For that kind of ticket the floor behaved today as a literal minimum price.

## 5. What each rung bought

Program `stage_e_rung_pairs.jq`, output `stage_e_rung_pairs.jsonl` (18 rows). Adjacent rungs of a family are not nested: the placer rebuilds each rung, so legs are both added and dropped. Credit is `Δln(paid) / Δln(posted)`. Survival columns multiply the mids of the legs added and of the legs dropped, treating legs as independent.

| Family | Rungs | Legs (low → high) | Added / dropped | Posted | Paid | Credit | Survival of added legs | Survival of dropped legs |
|---|---|---|---|---|---|---|---|---|
| PROT_A | 50 → 100 | 39 → 45 | 12 / 6 | 70x → 144x | 59x → 108x | 0.84 | 0.217 | 0.534 |
| PROT_A | 100 → 250 | 45 → 59 | 18 / 4 | 144x → 557x | 108x → 256x | 0.64 | 0.118 | 0.606 |
| PROT_A | 250 → 500 | 59 → 68 | 37 / 28 | 557x → 5,007x | 256x → 526x | 0.33 | 0.0054 | 0.0476 |
| PROT_A | 500 → 1000 | 68 → 73 | 37 / 32 | 5,007x → 38,301x | 526x → 526x | 0.00 | 0.0028 | 0.0227 |
| PROT_B | 50 → 100 | 38 → 45 | 18 / 11 | 68x → 158x | 63x → 125x | 0.83 | 0.095 | 0.247 |
| PROT_B | 100 → 250 | 45 → 56 | 15 / 4 | 158x → 537x | 125x → 263x | 0.61 | 0.148 | 0.608 |
| PROT_B | 250 → 500 | 56 → 76 | 53 / 33 | 537x → 3,001x | 263x → 625x | 0.50 | 0.0012 | 0.0118 |
| PROT_B | 500 → 1000 | 76 → 88 | 70 / 58 | 3,001x → 33,979x | 625x → 526x | −0.07 | 0.0001 | 0.0006 |
| PROT_C90 | 50 → 100 | 46 → 57 | 13 / 2 | 68x → 154x | 56x → 110x | 0.84 | 0.311 | 0.828 |
| PROT_C90 | 100 → 250 | 57 → 77 | 21 / 1 | 154x → 651x | 110x → 286x | 0.66 | 0.147 | 0.905 |
| PROT_C90 | 250 → 500 | 77 → 116 | 42 / 3 | 651x → 7,385x | 286x → 500x | 0.23 | 0.032 | 0.753 |
| PROT_C90 | 500 → 1000 | 116 → 124 | 19 / 11 | 7,385x → 21,195x | 500x → 526x | 0.05 | 0.155 | 0.467 |
| NBA_NO90 | 100 → 250 | 49 → 59 | 21 / 11 | 119x → 295x | 128x → 313x | 0.98 | 0.111 | 0.303 |
| NBA_NO90 | 250 → 500 | 59 → 73 | 40 / 26 | 295x → 538x | 313x → 588x | 1.06 | 0.020 | 0.048 |
| NBA_NO90 | 500 → 1000 | 73 → 88 | 36 / 21 | 538x → 2,853x | 588x → 2,000x | 0.73 | 0.021 | 0.139 |
| NBA_YES90 | 100 → 250 | 77 → 97 | 22 / 2 | 177x → 886x | 143x → 333x | 0.53 | 0.146 | 0.907 |
| NBA_YES90 | 250 → 500 | 97 → 110 | 16 / 3 | 886x → 1,787x | 333x → 625x | 0.90 | 0.317 | 0.812 |
| NBA_YES90 | 500 → 1000 | 110 → 129 | 21 / 2 | 1,787x → 6,167x | 625x → 1,111x | 0.47 | 0.156 | 0.833 |

Reading, for the multi-sport protected families:

- 50 → 100: the added legs were paid 83–84% of their posted value in all three families.
- 100 → 250: 61–66%.
- 250 → 500: 23–50%.
- 500 → 1000: −7% to +5%. Family B's 1000X ticket pays $199 less than its 500X ticket.

The NBA-only families kept 47–106% at every step. That is the pricing difference from section 4 seen rung by rung.

## 6. The rung rule, walk-forward

Program `wf_rung_reach.jq`. History: fills in `obs.jsonl` that logged a target of 20x or more, on the 6th day onward. For each, `f` is the median of paid price minus product of asks over all earlier days (rows at 20x posted or more). The verdict uses nothing from the fill's own day. "Reached" means paid at least 95% of the target.

| Verdict at the earlier-days floor | Fills | Days | Reached target | Median paid / target | Median posted / target | Price error (log) |
|---|---|---|---|---|---|---|
| `OK` | 78 | 12 | 51 (65%) | 1.06 | 1.44 | 0.270 |
| `SIZE_INEFFICIENT` | 56 | 12 | 29 (52%) | 0.98 | 1.75 | 0.379 |
| `TARGET_ABOVE_CAP` | 41 | 11 | 9 (22%) | 0.71 | 1.85 | 0.493 |
| of which targets of 1,000x or more | 38 | 11 | 7 (18%) | 0.60 | 1.86 | 0.475 |

December 27, verdict at the prior ($0.001525), which was fixed before placement:

| Target | Verdict | Tickets | Reached | Median paid / target | Median posted / target |
|---|---|---|---|---|---|
| 50x, 100x, 250x | `OK` | 13 | 13 | 1.18 | 1.54 |
| 500x | `SIZE_INEFFICIENT` | 5 | 5 | 1.18 | 6.0 |
| 1,000x | `TARGET_ABOVE_CAP` | 5 | 2 (both NBA only) | 0.53 | 21.2 |

- The verdict orders the outcomes on both samples: 65%, 52% and 22% reached in history; 13 of 13, 5 of 5 and 2 of 5 today.
- Above the cap the formula is too pessimistic about the level in history (median predicted 0.45 of target, paid 0.71). The verdict is a ranking, and `paid_hat` above the cap should be read as a lower bound except on multi-sport protected tickets, where it was accurate today.
- The 500X rungs reached their target today only by posting 3,001–7,385x on the multi-sport families. `needed_posted` at $0.0019 says 10,000x for an exact 500x fill.
- By 12:22:44 PM six fills had set the same-day floor at $0.00195 and the cap at 513x. A check at that moment would have shown the 1000X target as unreachable for the three multi-sport families before any of them was built. The verdict at the prior, fixed that morning, already said the same.

## 7. Pre-bet audit of the 23 tickets (sealed)

Programs `stage_f_loo.jq`, `stage_f_label_v2.jq`, `stage_f_ticket_audit.jq`. Outputs `stage_f_d27_loo.jsonl` (1,689 rows, `cla302.marginal_loo.v2`) and `stage_f_d27_ticket_audit.jsonl` (23 rows, `cla302.ticket_audit.v1`). Unlike CLA-266's ledger replay, the receipts carry each leg's bid, so `eff` here uses a real mid instead of standing in credit for it.

Each leg is scored against the other legs of its own ticket with the same-day floor known at placement.

| Rung | Ticket-legs | Not `ADD_OK` | of which protected floor under 90¢ mid | `eff` under 0.60 | Mean credit | Mean break-even hit rate | Mean `p_hat` |
|---|---|---|---|---|---|---|---|
| 50X | 123 | 27 | 27 | 5 | 0.895 | 91.2% | 88.9% |
| 100X | 273 | 55 | 45 | 53 | 0.788 | 93.0% | 89.9% |
| 250X | 348 | 70 | 55 | 325 | 0.492 | 95.6% | 90.0% |
| 500X | 443 | 82 | 61 | 443 | 0.203 | 98.3% | 90.1% |
| 1000X | 502 | 92 | 69 | 502 | 0.062 | 99.5% | 89.6% |

- On the 500X and 1000X tickets every leg is size-inefficient. A leg on a 1000X ticket has to hit 99.5% to pay for itself and is priced at 89.6%.
- Labels over the 1,689 ticket-legs: `ADD_OK` 1,363, `PROT_MID_LT90` 217, `PROT_TWIN_LT90` 40, `ADD_INEFFICIENT` 46, `WIDE_QUOTE` 16, `MAKER_CHECK` 7. Over the 450 unique legs: 377, 39, 10, 11, 8 and 5.
- 49 unique protected floors asked 90¢+ carry a mid under 90¢ (own or twin), out of 162 protected legs asked 90¢+. CLA-266 measured that class at 80.2% on 106 placed legs through December 26.

Per ticket. Survival multiplies `p_hat` over the legs as if independent, and the value per $1 is survival × to-win ÷ stake. Legs from one game are positively correlated, so both columns understate the level; the comparison between rungs of one family is the useful part.

| Ticket | Legs | Games | Expected misses | Survival at `p_hat` | Value per $1 staked | Legs with `eff` under 0.60 |
|---|---|---|---|---|---|---|
| PROT_A_50X | 39 | 16 | 4.5 | 0.78% | $0.43 | 1 |
| PROT_A_100X | 45 | 16 | 5.4 | 0.31% | $0.31 | 4 |
| PROT_A_250X | 59 | 18 | 6.9 | 0.061% | $0.15 | 59 |
| PROT_A_500X | 68 | 20 | 8.9 | 0.0068% | $0.03 | 68 |
| PROT_A_1000X | 73 | 18 | 10.8 | 0.0008% | $0.004 | 73 |
| PROT_B_50X | 38 | 16 | 4.5 | 0.80% | $0.47 | 3 |
| PROT_B_100X | 45 | 17 | 5.4 | 0.30% | $0.35 | 6 |
| PROT_B_250X | 56 | 17 | 6.7 | 0.075% | $0.18 | 56 |
| PROT_B_500X | 76 | 15 | 8.9 | 0.0073% | $0.04 | 76 |
| PROT_B_1000X | 88 | 18 | 11.1 | 0.0007% | $0.003 | 88 |
| PROT_C90_50X | 46 | 15 | 4.7 | 0.74% | $0.38 | 1 |
| PROT_C90_100X | 57 | 16 | 5.6 | 0.28% | $0.29 | 8 |
| PROT_C90_250X | 77 | 16 | 7.3 | 0.045% | $0.12 | 77 |
| PROT_C90_500X | 116 | 16 | 10.4 | 0.0018% | $0.009 | 116 |
| PROT_C90_1000X | 124 | 16 | 11.4 | 0.0006% | $0.003 | 124 |
| NBA_NO90_100X | 49 | 11 | 5.1 | 0.46% | $0.55 | 0 |
| NBA_NO90_250X | 59 | 11 | 6.1 | 0.17% | $0.49 | 36 |
| NBA_NO90_500X | 73 | 11 | 6.9 | 0.071% | $0.39 | 73 |
| NBA_NO90_1000X | 88 | 11 | 8.7 | 0.011% | $0.21 | 88 |
| NBA_YES90_100X | 77 | 11 | 6.1 | 0.17% | $0.23 | 35 |
| NBA_YES90_250X | 97 | 11 | 7.9 | 0.027% | $0.08 | 97 |
| NBA_YES90_500X | 110 | 11 | 8.8 | 0.011% | $0.06 | 110 |
| NBA_YES90_1000X | 129 | 11 | 10.4 | 0.0020% | $0.02 | 129 |

Totals: 172.4 expected misses over the 23 tickets, 1,328 of 1,689 ticket-legs with `eff` under 0.60, stake-weighted value $0.21 per $1 under independence. Every ticket carries at least 4.5 expected misses; CLA-296 found that none of 169 earlier tickets with four or more expected misses finished clean.

This table is a sealed forecast. It is not graded here and should be graded only after the holdout is released.

Two things in the receipts for the owner's attention, which I did not act on: all 23 carry `prebet_audit_verdict: BLOCK` (CLA-297 noted the audit blocks every ticket), and the NBA_NO90 family is 269 NO legs, 180 of them player ceilings tagged `owner_requested_high_ceiling_no`, while the runbook's construction rule says no player NO ceiling traps.

## 8. Why legs on large tickets hit less (through December 26)

Program `stage_h_size_composition.jq` on `CLA-175_scripts/tl.jsonl`: fully priced tickets from November 30 to December 26, legs asked 0.80 to 0.995. A leg's outcome is the same on every ticket that holds it, so I grouped each slate's unique legs by where they were used: only on tickets under 1,000x posted, only on tickets of 1,000x or more, or both. Standard errors are clustered by slate.

Unique legs asked 90¢+:

| Where the leg was used | Legs | Slates | Mean ask | Hit rate | Brier (ask) | Hit − ask (SE) |
|---|---|---|---|---|---|---|
| Only tickets under 1,000x | 1,476 | 17 | 0.9288 | 92.8% | 0.0663 | −0.1 (0.6) |
| Both sizes | 416 | 10 | 0.9293 | 89.9% | 0.0910 | −3.0 (1.3) |
| Only tickets of 1,000x+ | 324 | 12 | 0.9247 | 89.5% | 0.0941 | −3.0 (1.8) |

At 80¢+ the three rows are +0.3 (0.6, n 2,863), −4.4 (1.3, n 750) and −2.4 (1.6, n 919), with Brier 0.0897, 0.1247 and 0.1244.

The same legs counted once per ticket (90¢+):

| Ticket size | Leg group | Ticket-legs | Hit rate | Mean ask | Hit − ask |
|---|---|---|---|---|---|
| Under 1,000x | Only-small legs | 2,300 | 92.5% | 0.9288 | −0.4 |
| Under 1,000x | Shared legs | 897 | 89.2% | 0.9276 | −3.6 |
| 1,000x+ | Shared legs | 960 | 89.6% | 0.9307 | −3.5 |
| 1,000x+ | Only-large legs | 398 | 90.2% | 0.9252 | −2.3 |

The shared legs miss by the same 3.5 points on either ticket size. The ticket's size adds nothing once the leg is known.

By class (90¢+, hit − ask with SE, unique legs; class names as stored in `tl.jsonl`):

| Class | Only small | Both | Only large |
|---|---|---|---|
| Protected YES floor | −1.5 (0.9), n 113 | −4.2 (1.7), n 220 | −12.3 (9.9), n 41 |
| Player NO ceiling | +0.6 (0.8), n 828 | −1.9 (1.9), n 130 | −0.3 (1.9), n 207 |
| Tail total or spread | −1.0 (1.1), n 239 | +0.1 (3.7), n 53 | −3.7 (3.5), n 42 |
| Standard YES prop | −0.9 (1.6), n 282 | −13.0 (17.5), n 10 | −4.5 (6.0), n 32 |

By chronological fold (90¢+, hit − ask with SE):

| Fold | Only small | Both | Only large |
|---|---|---|---|
| Nov 30 – Dec 9 | −0.9 (0.9), n 383 | n 3 | +2.9 (1.7), n 22 |
| Dec 10–17 | +0.7 (0.5), n 458 | −5.3 (1.2), n 108 | +1.7 (3.3), n 47 |
| Dec 18–25 | −0.6 (1.0), n 577 | −3.0 (2.0), n 194 | −4.9 (3.6), n 241 |
| Dec 26 | +4.6, n 58 | −0.3, n 111 | +5.7, n 14 |

Reading:

- CLA-266's 4-point shortfall on tickets of 1,000x or more is a leg-selection effect. Large tickets need many legs, the builder reaches further down the pool and into protected floors, and those legs run under their ask wherever they are placed.
- More than half of the shared legs are protected floors (220 of 416), and they are the one class with a shortfall outside its standard error. That is the same protected-floor shortfall CLA-207 and CLA-296 measured; it is not a new effect.
- The effect is not stable in time. It is absent on December 26 and the only-large group was above its ask before December 18.
- A leg used on five or more tickets of a slate ran −3.1 (SE 2.0, n 193) against −0.6 (0.9, n 1,314) for a leg used once. Legs the builder likes most did no better, which fits the model-overconfidence finding of CLA-100. It is not significant and is not a rule.

Decision: no hit-rate adjustment by ticket size goes into the prototype.

## 9. Protected legs: own mid against twin mid

CLA-266's tracker feed had no protected quotes. The placement receipts and the prewarm pool do: bid and ask on the `*PROT` ticker itself.

**Agreement (December 27 quotes only, no outcomes).** Program `prot_own_vs_twin.jq`. Of the 251 unique protected YES legs on today's tickets, 66 had a standard twin in the tracker slot logged 6 to 38 minutes before placement.

| Quantity | Value |
|---|---|
| Mean protected ask / protected mid / twin mid | 0.9120 / 0.8950 / 0.8926 |
| Own mid − twin mid, mean | +0.24¢ |
| Mean absolute difference | 0.45¢ |
| Within 1¢ / within 2¢ | 64 of 66 / 66 of 66 |
| Mean protected width | 3.4¢ |
| Asked 90¢+ with mid under 90¢: by twin / by own mid / by both | 11 / 11 / 9 |

The protected book is wide (3.4¢ against about 1¢ on standard legs) but centred on the twin. The other 185 protected legs had no tracked twin: the tracker carries no NFL and only standard YES quotes at 80¢ or more.

**Calibration (graded, December 25–26).** Program `prot_own_mid_panel.jq` on the 405 placed legs for which CLA-297 recovered a bid. Standard errors clustered by game.

| Legs | n | Games | Hit rate | Mean ask | Mean `min(mid, ask)` | Brier (ask) | Brier (mid) | Hit − ask (SE) | Hit − mid (SE) |
|---|---|---|---|---|---|---|---|---|---|
| All | 405 | 23 | 87.2% | 0.8537 | 0.8432 | 0.1081 | 0.1081 | +1.8 (1.9) | +2.8 (1.9) |
| Protected YES floors | 72 | 5 | 84.7% | 0.8692 | 0.8492 | 0.1288 | 0.1279 | −2.2 (5.4) | −0.2 (5.5) |
| Protected, ask 90¢+, own mid 90¢+ | 18 | 5 | 88.9% | 0.9478 | 0.9286 | 0.1019 | 0.1010 | −5.9 (8.9) | −4.0 (9.0) |
| Protected, ask 90¢+, own mid under 90¢ | 10 | 4 | 90.0% | 0.9090 | 0.8865 | 0.0884 | 0.0880 | −0.9 (8.1) | +1.3 (8.2) |
| Other legs | 333 | 23 | 87.7% | 0.8503 | 0.8419 | 0.1036 | 0.1039 | +2.7 (1.8) | +3.5 (1.8) |
| Wider than 5¢ | 18 | 6 | 77.8% | 0.8572 | 0.8136 | 0.1544 | 0.1433 | −7.9 (8.5) | −3.6 (8.4) |

Reading: the agreement result is strong and needs no outcomes. The calibration panel is two slates and 72 protected legs from five games; it does not contradict the own mid and cannot confirm it. The `PROT_MID_LT90` label rests on its 9-of-11 agreement with the twin rule and on the twin rule's own record (80.2% on 106 placed legs in CLA-266). Ten graded legs say nothing either way.

`*PROT` stays mandatory on every YES player prop. The label marks which protected floors do not belong in a 90%+ slot.

## 10. Rejected variants and the multiple-testing ledger

Every variant scored in this brief is listed in `multiple_testing_ledger.jsonl` (14 rows). The three price variants below were thought of after I had seen today's fills, so today's numbers for them are not a test; the history walk-forward is.

| Variant | Walk-forward on history (rows at 20x+, 6th day onward) | December 27 | Verdict |
|---|---|---|---|
| Floor by scope: one sport against several, own median when 8 or more earlier rows | All 199 rows: 0.381 against pooled 0.351. One-sport rows (38, 10 days): 0.268 against 0.384, bias +0.23 against +0.36. Multi-sport rows (161): 0.407 against 0.343. | 0.147 against 0.243 (post hoc) | Rejected as a general rule. One-sport discount kept as a lead (P11). |
| Floor by YES share: half or more YES legs against fewer | 0.375 against 0.351; worse in both groups | not scored | Rejected |
| Product of mids + floor | not run | 0.437 against 0.243 | Rejected |
| Same-day update restricted to the same scope | not run | 0.186 against 0.234 (post hoc) | Not adopted; the order of today's tickets decides it |

History medians behind the scope split: paid price minus product of asks was $0.00185 on multi-sport combos (208 rows, 17 days) and $0.00083 on one-sport combos (133 rows, 14 days); since December 18, $0.00112 and $0.00064. Today's multi-sport median of $0.00187 matches the first figure, and both one-sport families came in below the pooled prior, so the direction repeated. The level moves too much from day to day for a fixed split to beat the pooled median.

## 11. Leg feed v2 from the prewarm pool

Program `stage_g_pool_feed.jq`, output `stage_g_pool_feed_20261227T1411.jsonl` (schema `cla302.leg_feed.v2`). Source: the pool the placer reads, generated 2:11:48 PM PT, pre-game legs only.

| Count | Legs |
|---|---|
| All | 426 (NBA 348, NFL 38, NHL 34, NCAAF 6) |
| Class: protected YES floor / tail NO / total YES / team YES | 335 / 64 / 25 / 2 |
| `ADD_OK` / `WIDE_QUOTE` / `PROT_MID_LT90` / `ADD_INEFFICIENT` / `MAKER_CHECK` | 327 / 38 / 38 / 20 / 3 |
| Kalshi blocks | 0 (the pool already excludes NCAAB and holds no standard YES player prop) |
| Protected floors asked 90¢+ | 181, of which 38 `PROT_MID_LT90` |
| `ADD_OK` and asked 90¢+ | 171 (109 protected floors) |
| of those, still efficient at 20x / 100x / 250x / 500x / 1,000x posted | 169 / 153 / 64 / 0 / 0 |
| Median `max_base_posted_eff60` of those | 229x |
| Median width, protected / other | 3¢ / 1¢ |

This fills the three gaps CLA-266 named in its own feed: protected legs carry their own quote, game-line legs are present, and wide quotes appear (38 of them).

At the prior floor no leg in the pool is still efficient at 500x posted, and 64 of the 171 are at 250x.

## 12. Shadow-output schemas and how each consumer reads them

All files are JSON lines, UTF-8, one record per line, under `research/claude_architect/reports/CLA-302_scripts/` in this prototype. Where a production writer would put them is the owner's choice.

### `cla302.leg_feed.v2` (one row per pool leg per snapshot)

| Field | Type | Meaning |
|---|---|---|
| `asof` | string | Pool generation time |
| `leg`, `ticker`, `side`, `sport`, `series`, `game`, `player`, `leg_type`, `start_utc` | | Identity; `leg` = `ticker:side` is the join key; `sport` is lower case |
| `ask`, `bid`, `mid`, `width` | number | The leg's own book |
| `cls`, `prot_yes` | string, bool | Class |
| `p_hat`, `p_src` | number, `"mid"` / `"twin_mid"` / `"prot_mid"` | Leg hit probability and its source |
| `kappa_mid`, `label`, `kalshi_block` | | Sections 3 |
| `best_p`, `prob_source` | | The pool's own model or sharp probability, passed through for the audit; not used in `p_hat` |
| `f_used`, `f_src` | number, string | Dollar floor and where it came from |
| `max_base_posted_eff60` | number | Section 3 |
| `ladder` | array of 6 | `{base_posted, credit, gain_hat_pct, breakeven_p, eff}` at 5, 20, 100, 250, 500, 1,000x |

### `cla302.rung_plan.v1` (one row per target per ladder build)

`target`, `f_used`, `paid_cap`, `credit_at_target`, `needed_posted` (null above the cap), `posted_over_target`, `verdict`.

### `cla302.marginal_loo.v2` (one row per placed ticket-leg, written at placement)

`d`, `tag`, `ts`, `leg`, `sport`, `series`, `game`, `player`, `leg_type`, `ask`, `bid`, `mid`, `width`, `twin_mid`, `p_hat` (v1 definition, null without a twin), `p_audit` (v2 probability), `p_src`, `label` (v1), `label_v2`, `f_used`, `base_posted`, `credit_hat`, `gain_hat_pct`, `naive_gain_pct`, `breakeven_p`, `eff`, `margin_pp`, `size_label`.

### `cla302.ticket_audit.v1` (one row per placed ticket)

`d`, `tag`, `ts`, `n_legs`, `n_games`, `stake_usd`, `fee_usd`, `win_usd`, `posted`, `paid`, `f_used`, `paid_hat`, `ln_err` (log of `paid_hat / paid`), `surv_ask`, `surv_p`, `exp_miss`, `ev_per_usd`, `labels`, `n_size_ineff`, `mean_credit`, `mean_breakeven`, `mean_p`, `mean_ask`, `mean_margin_pp`, `n_twin`, `n_prot_mid`.

### `cla302.rung_pair.v1`, `cla302.price_forward.v1`

Rung pair: `fam`, `pair`, `n_lo`, `n_hi`, `added`, `dropped`, `posted_lo`, `posted_hi`, `paid_lo`, `paid_hi`, `dln_posted`, `dln_paid`, `credit`, `add_mean_ask`, `add_surv_mid`, `drop_surv_mid`, `stake_hi`, `win_lo_usd`, `win_hi_usd`. Price forward: `tag`, `fam`, `n`, `posted`, `paid`, `mids_mult`, `diff`, `fd`, `e_rule`, `e_f`, `e_fd`, `e_c297`, `e_mid_f`.

### `cla302.dabble_slip_audit.v1`

`n_legs` (always 16), `expected_hits`, `p_all16`, `weakest_leg`, `n_flagged`, `duplicate_players`, `action` (`OK`, `REJECT_DUPLICATE_PLAYER`, `REVIEW_FLAGGED`). Any slip that is not exactly 16 legs is an error.

### Consumers

- **Parlay builder.** Before building a ladder call `rung_plan(targets, f)` with the day's floor (`floor_for_day(prior, today's paid-minus-posted values)`) and log the rows. While building a rung, join candidates to the feed on `leg`, skip rows with a `kalshi_block`, and stop considering a candidate once the ticket's posted multiple exceeds its `max_base_posted_eff60`. In shadow mode nothing is refused; the fields are logged.
- **Protected Picks.** A standard YES player prop arrives with `YES_PLAYER_NEEDS_PROT` and must be swapped for its `*PROT` ticker; the protected leg then gets its probability from its own mid. Nothing in the prototype relaxes that rule.
- **Exposure caps.** Unchanged from CLA-266: a candidate whose player is already on the ticket returns `SAME_PLAYER`, so when a ceiling rung is capped the builder takes a different player and never a tighter rung of the same one.
- **Dabble 16-leg builder.** Dabble has no RFQ floor, so only the leg fields apply: rank by `p_hat` where a Kalshi quote exists for the same line and run `dabble_slip_audit`, which refuses any slip that is not exactly 16 legs or repeats a player.
- **Pre-bet audit.** Write one `cla302.ticket_audit.v1` row and the per-leg rows at placement. Show, in dollars for the ticket's stake: to-win, `paid_hat` against the quote, expected misses, the count of legs not `ADD_OK` and the count with `eff` under 0.60.
- **Post-mortem.** After the holdout is released, join `cla302.marginal_loo.v2` to graded legs and report hit rate against `breakeven_p` by `size_label` and by `label_v2`.

## 13. Promotion criteria

Status of CLA-266's rules, and three new ones. Rules that need graded outcomes from December 27 onward cannot move while the holdout is sealed.

| Id | Item | Evidence added here | Status |
|---|---|---|---|
| P1 | `p_hat` as the audit's leg probability | None (needs outcomes) | Sealed |
| P2 | `WIDE_QUOTE` veto for 90%+ slots | 18 placed wide legs on Dec 25–26 (all asks): 77.8% against 85.7¢ | Unchanged; needs 300 new legs |
| P3 | Protected floor under 90¢ mid out of 90%+ slots | Own-mid version agrees with the twin version on 9 of 11; 49 such legs on today's tickets | Sealed; escalate to the Bet Placer, do not auto-tighten |
| P4 | Dollar-floor price in the builder | 23 of the 150 required fills, 1 of 10 slates: same-day error 0.234 (bar 0.26), under the regional curve (0.305) | On track, not met |
| P5 | `SIZE_INEFFICIENT` as a stop on adding legs | Price side only: 500 → 1000 rungs bought −7% to +5% of posted on multi-sport tickets | Needs outcomes; owner's decision |
| P6 | Same-game term | None | Unchanged |
| P7 | Dabble swap | None | Audit-only |
| P8 | `ADD_INEFFICIENT` / `MAKER_CHECK` | None | Value labels |
| P9 (new) | `rung_plan` verdict `TARGET_ABOVE_CAP` as a placer pre-check (re-target the rung to `0.6 / f` or skip it) | History: 9 of 41 reached, median paid 0.71 of target. Today: 2 of 5, median 0.53 | Promote when 30 new above-cap fills on 5 or more slates show at most 30% reaching 95% of target and median paid at most 0.75 of target, with the verdict taken at the same-day floor. Kill when half or more reach target on 30 fills. Owner's decision: it caps the headline multiple. |
| P10 (new) | Own mid as `p_hat` for a protected leg without a twin | Agreement 0.45¢ on 66 legs; calibration −0.2 (5.5) on 72 legs | Promote when 300 graded protected floors with a recorded bid on 5 or more slates show Brier (own mid) at or under Brier (ask) and hit − own mid within ±2 points (SE at most 1.5). Kill beyond ±4 points. |
| P11 (new) | Lower floor for one-sport tickets | History bias of the pooled floor +0.36 (38 fills, 10 days); today +0.44 (8 fills) | Promote when 40 new one-sport fills on 5 or more slates keep a pooled-floor bias of +0.20 or more and the scope floor has the lower error on 60% of days. Kill when the bias falls under +0.10. |

Promotion of anything into live tickets still requires a forward t-statistic of 3.0 or more on single-contract paper tests and Blaine's approval. Nothing here meets that bar; these are audit and logging fields.

Before any use, both Python modules must pass their unit tests on a machine that runs Python.

## 14. Prototype files

In `research/claude_architect/reports/CLA-302_scripts/`:

| File | What it is | Ran? |
|---|---|---|
| `stage_e_extract_tickets.jq` → `stage_e_d27_tickets.jsonl` | Pre-bet projection of the 23 receipts | Yes |
| `stage_e_price_forward.jq` → `stage_e_price_forward.jsonl` | Forward price test | Yes |
| `stage_e_rung_pairs.jq` → `stage_e_rung_pairs.jsonl` | Rung pairs | Yes |
| `twin_quotes.jq` → `twin_quotes_d27.jsonl` | 384 standard YES quotes from two tracker slots | Yes |
| `stage_f_loo.jq`, `stage_f_label_v2.jq` → `stage_f_d27_loo.jsonl` | Leave-one-out record per ticket-leg | Yes |
| `stage_f_ticket_audit.jq` → `stage_f_d27_ticket_audit.jsonl` | Sealed pre-bet audit, one row per ticket | Yes |
| `stage_g_pool_feed.jq` → `stage_g_pool_feed_20261227T1411.jsonl` | Leg feed v2 | Yes |
| `stage_h_size_composition.jq` | Size-effect decomposition | Yes |
| `wf_rung_reach.jq`, `wf_floor_scope.jq`, `wf_floor_yes_share.jq`, `cmp_regional_fit.jq`, `stage_e_scope_floor_d27.jq` | Walk-forward and comparator programs | Yes |
| `prot_own_vs_twin.jq`, `prot_own_mid_panel.jq` | Protected-leg checks | Yes |
| `core_v2.jq` → `tests/vectors_v2.json` | Reference functions and unit-test vectors (20 leg cases, 2 rung plans, 3 efficiency caps, 3 floor cases, 4 Dabble cases, 2 tickets, 1 rung pair, 1 price row) | Yes, as two halves with identical definitions (the file is over the runner's single-command size) |
| `multiple_testing_ledger.jsonl` | 14 tested variants | |
| `desk_check_cla266_port.md` | Defect list for the CLA-266 port | Reading only |
| `cla302_marginal_leg.py`, `test_cla302_marginal_leg.py` | Corrected copy of the CLA-266 port (487 lines) and 25 tests | **No** |
| `cla302_followthrough.py`, `test_cla302_followthrough.py` | Self-contained port of the v2 functions (628 lines) with vector tests and five disk-parity tests against the stage F, stage G, rung-pair and price files | **No** |
| `README.md` | Invocation lines, golden values, traps | |

Desk check of the CLA-266 port, in short (details and line numbers in `desk_check_cla266_port.md`):

| Defect | Kind | Effect on CLA-266's numbers |
|---|---|---|
| Sport test is lower-case only, so pool and receipt legs ("NBA") come out `OUT_OF_SCOPE`. The `jq` reference has the same test. | Wrong value | None (tracker sports are lower case) |
| Ledger label `cbb` gives `OUT_OF_SCOPE` instead of `NCAAB_EXCLUDED` | Wrong label | None (both block the leg) |
| `ticket_summary` leaves legs without `p_hat` out of expected survival without saying so | Misleading | None reported |
| `loo_leg` divides by zero at an ask of 1.00 | Crash | None (legs filtered under 0.995) |
| `rfq_marginal` fails on a variant with no quotes | Crash | None (no such row) |
| `build_feed` fails to sort a row with no `leg` | Crash | None |
| Rounding helper differs from `jq` for a value just under a half | Cosmetic | None |

Unit-test examples (reference values from inline `jq`):

| Case | Input | Expected |
|---|---|---|
| Rung plan, prior | `f` 0.001525, target 250 | credit 0.6187, needed posted 404.0, `OK` |
| Rung plan, prior | target 1,000 | credit −0.525, needed posted null, `TARGET_ABOVE_CAP`, cap 655.7 |
| Rung plan, today | `f` 0.0019, target 500 | credit 0.05, needed posted 10,000, `SIZE_INEFFICIENT`, cap 526.3 |
| Efficiency cap | ask 0.92, `p_hat` 0.91, `f` 0.001525 | 297.8 |
| Efficiency cap | ask 0.98, `p_hat` 0.96 | 0 |
| Efficiency cap | ask 0.92, `p_hat` 0.91, `f` 0.0019 | 239.0 |
| Protected leg, no twin | ask 0.92, bid 0.89 | `p_hat` 0.905, `p_src` `prot_mid`, `kappa_mid` 0.8353, `ADD_OK` |
| Protected leg, no twin | ask 0.91, bid 0.87 | mid 0.89, `PROT_MID_LT90` |
| Leave-one-out, first row of `stage_f_d27_loo.jsonl` | NHL spread NO, ask 0.88, bid 0.86, base 61.56x, `f` 0.001525 | credit 0.9090, gain 12.32%, break-even 0.8903, `eff` 0.8344, `SIZE_OK` |
| Ticket audit, PROT_A_1000X | 73 legs, `f` 0.00191 | posted 38,301, `paid_hat` 517.0, paid 526.3, expected misses 10.79 |
| Dabble slip | 15 legs | error |

Core logic as run:

```
p_hat(leg):
    if PROT YES and twin quoted tight:  return clip(min(twin_mid, ask)), "twin_mid"
    if PROT YES:                        return clip(min(mid, ask)),      "prot_mid"
    return clip(min(mid, ask)), "mid"

label(leg):  first of
    WIDE_QUOTE       width > 0.0505
    MAKER_CHECK      ask >= 0.99
    PROT_TWIN_LT90   PROT YES, twin usable, ask >= 0.90, twin_mid < 0.90
    PROT_MID_LT90    PROT YES, no twin,     ask >= 0.90, mid < 0.90
    ADD_INEFFICIENT  ln(ask)/ln(p_hat) < 0.60
    ADD_OK

max_base_posted_eff60(ask, p, f):
    e = p ** -0.6
    return 0 if ask * e >= 1 else (1 - ask * e) / (f * (e - 1))

rung_plan(targets, f):
    for T in targets:
        credit = 1 - f * T
        needed = 1 / (1 / T - f) if 1 / T > f else None
        verdict = "OK" if credit >= 0.60 else "SIZE_INEFFICIENT" if credit > 0 else "TARGET_ABOVE_CAP"

loo(ticket_legs, f):
    A = product(ask);  for each leg:  Ab = A / ask
        g = ln((Ab + f) / (A + f));  credit = g / -ln(ask)
        breakeven = exp(-g);  eff = g / -ln(p_hat)
```

## 15. Limits

- **Python was not executed.** The `jq` programs produced every number. Both ports may contain errors that only running the tests will show.
- **One forward day.** The 23 fills are five ticket families placed in two bursts on one afternoon. They count as one date. The multi-sport result rests on 15 tickets and the NBA-only miss on 8.
- **Rungs are not nested.** The placer rebuilds each rung, so a rung pair compares two tickets, not one ticket with legs added. The credit column is a ticket-level ratio. `rung_pair` has no guard for two rungs with the same posted multiple (division by zero in both the `jq` and the port).
- **Field names differ between the stage F file and the port.** In `stage_f_d27_loo.jsonl`, `p_hat` and `label` keep CLA-266's definitions and the v2 values are in `p_audit` and `label_v2`. In `core_v2.jq` and `cla302_followthrough.py`, `p_hat` and `label` are the v2 values. The parity test maps the names.
- **Survival and value per $1 assume independent legs** and take the mid as the probability. Same-game legs are positively correlated, so the levels are too low. Protected floors under a 90¢ mid have run about 8 points under their mid, which pushes the other way.
- **The floor is a daily and, on today's evidence, a per-scope quantity.** The prior missed NBA-only tickets by a factor of 1.5 on average. Two attempts to model that from history failed (section 10).
- **Above the cap the formula ranks but does not price** on history (median predicted 0.45 of target against 0.71 paid).
- **The size decomposition is descriptive.** It shows where the shortfall sits; it does not produce a tradable flag, and the shortfall was absent on December 26.
- **Own-mid calibration rests on 72 graded protected legs from five games.**
- **Twin quotes exist for 66 of 251 protected legs** (NBA only, tracked standard YES at 80¢+). The tracker slot was 6 to 38 minutes older than the placement.
- **MLB, NCAAB and NCAAF** have no leg on today's tickets and only six pool legs (NCAAF); the class and block rules cover them, the numbers do not.
- "Protected Picks" follows the ledger's meaning (`*PROT` on every YES player prop), as in CLA-207.
