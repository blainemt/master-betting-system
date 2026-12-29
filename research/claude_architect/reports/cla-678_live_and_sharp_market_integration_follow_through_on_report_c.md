# CLA-678 — Follow-through on CLA-642: the GB-145 "practical rule", live/sharp edition

**Worker:** Claude Architect, Worker 7 · **Written:** 2026-12-28, 07:01–07:30 PT · **Status:** research, spec and shadow prototype only. No orders, no RFQs, no production edits, no SQLite, no daemons touched, no commit, no push.
**Follows:** CLA-642 (`cla-642_live_and_sharp_market_integration_practical_rule_from_the_ex.md`), which turned the four GB-145 bullets into rules R0–R10 and a prototype.
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. NCAAB is a research panel only and stays off live Kalshi tickets.
**Personas:** Devon (builder) wrote §3–§7. Maya (red team) wrote §9 and the verdict lines. Sora's notes are in §10.
**Holdout:** every graded row is on a game before Dec 27, 2026. The NHL box extract ends Dec 21 (0 rows after Dec 26, checked). The Dec 28 pool was read for leg types and quotes only.
**Tooling:** `python3` needs approval in this runner, so every number comes from one-line `jq` programs (bodies in `CLA-678_scripts/README.md`). The new prototype `CLA-678_scripts/cla678_joint_rule.py` has **not been run**. A fork desk-checked CLA-642's unexecuted port by reading it (`CLA-678_scripts/port_desk_check.md`).

---

## 0. Bottom line

CLA-642's main new rule was R7: at most 2 NHL NO-points legs per team on a Kalshi ticket, because teammates' outcomes are positively correlated (ρ +0.119). This follow-through confirms the correlation on independent data, **but shows the cap points the wrong way for the tickets we actually place.** The other rules hold, with fixes to the prototype.

1. **The NHL teammate dependence is real and structural.** On NHL box scores scored against the production points model (a different source from the Kalshi panel), the same-team residual correlation of "points ≤ 1" is:
   - **+0.069 (SE 0.010, 27,320 pairs, 257 games) for Oct 21 – Dec 2**, before the Kalshi panel starts;
   - +0.111 (SE 0.027) for Dec 3 – Dec 21.

   Opposing-team pairs are +0.009 and −0.024, and cross-game pairs are ≈ 0. The mechanism is plain: a player's NO-points leg (≤ 1 point) hit **98.4%** when his own team scored 2 goals or fewer, and **85.5%** when it scored 3 or more. The opposing team's goals barely matter (89.6% vs 90.8%).
2. **Live tickets go into the standard collection, where every leg must hit.** `scripts/place_combo.py:126` posts to `KXMVECROSSCATEGORY-R`. "Protected Picks" in production means `*PROT` on YES props (`PROTECTED_PICKS_YES_DEFAULT = True`, line 1109), not the one-miss collection. When every leg must hit, positive dependence **raises** the chance that all legs hit. On the Kalshi panel, NHL same-team pairs both hit 81.8% of the time against 77.2% under independence (z +2.1, 3,508 pairs). So **a within-ticket team cap lowers ticket survival** at equal mids. It would only help in the one-miss collection, where both-miss is the losing outcome: there it ran 1.48× independent (2.19% vs 1.48%). We do not place into that collection.
3. **A joint probability fixed in advance improves calibration out of sample.** For NHL same-team pairs I froze ρ = 0.069 from the pre-Dec 3 box data and applied it to the Dec 3–26 Kalshi pairs. Scoring the three outcomes (0, 1 or 2 misses), it beat the independence product:
   - Log loss 0.5609 → 0.5548 (game-clustered z −3.19). 3-class Brier 0.3154 → 0.3131 (z −2.95).
   - Same direction in both date halves (z −2.97 and −1.18).
   - The same ρ applied to opposing-team pairs makes log loss **worse** (z +0.98). So the gain is the team dependence, not the NHL legs' general +1.7 pp hit-over-mid level.
4. **Steam and news do not change the dependence, but they do move teammates together.** Kalshi quote moves (first to last pre-game quote) correlate **+0.22** between NHL teammates, against +0.07 for opponents and +0.03 to +0.06 in NBA. Same-team ρ is +0.13 (SE 0.04) when the team's quotes moved 3¢ or more, and +0.10 (SE 0.04) when they were flat. So CLA-642's NHL whole-team news hold (R2) is right: team news re-prices all of a team's legs together. The joint correction applies whether or not the quotes moved.
5. **What replaces the cap (R7′).**
   - **Accept a same-team NHL NO-points add if the maker's credit is at least the survival it buys.** The bar is 1 / (1 + ρ·√(q₁q₂ / p₁p₂)), about **0.991** at the panel's mids, instead of CLA-642's flat 1.00 same-game bar. Makers credited same-game adds at about 0.905 on Dec 26 (CLA-268), far under 0.991. So the rule still builds across games first in practice. What changes is the reason: price, not survival.
   - **Report `p_ticket_joint` next to `p_ticket_indep`** on the audit, for display only.
   - Cross-ticket exposure (the same team on many tickets in a wave) is a separate question. It stays under the existing entity and game caps and the "vary players across tickets" standing order.
6. **The cap never bound anyway.** Dec 23–26 placed tickets carried 21 NHL NO-points legs on 12 tickets, with no team holding 2 or more. Today's 04:31 PT pool has 21 NHL legs, all team totals (14) and spreads (7), and no player points. Neither rule changes a ticket today.
7. **The Dabble team-side shadow cap (CLA-642 R7, Dabble) is retired.** Within-slip same-team-side correlation against the engine p:
   - NBA +0.147 (SE 0.133, 79 pairs) through Dec 11 and +0.153 (SE 0.200, 21 pairs) on the new Dec 12–25 slips.
   - NHL +0.148 (SE 0.133, 75 pairs).

   None is significant. A Dabble slip pays only if all 16 hit (fixed payout table), so positive dependence would raise slip survival. A first-order estimate is +24% relative for one 3-leg same-team-side cluster at p 0.65 and ρ 0.15. Capping would have cost survival. No cap and no stacking preference: keep picking the top 16 by the last mid, exactly 16 legs.
8. **CLA-642's prototype has 29 defects** (desk check, not run): 1 crash, 15 wrong verdicts, 9 spec gaps and 4 cosmetic. Five of the wrong verdicts let a leg through as ELIGIBLE when it should not be:
   - a missing book stamp skips the sharp check;
   - a stale book only adds a note;
   - the build-time `pregame` phase lets an in-play leg pass;
   - a null injury status passes;
   - a YES prop with no player name escapes the `*PROT` check.

   The new prototype closes those five and adds a pool adapter (§6).

Ledger: 3 probability versions tested here; CLA-642's live/sharp running total of 7 becomes **10 tested, 0 promoted**. The joint-ρ model clears the backtest bar (|z| 3.19, Holm-adjusted over 3) but needs a forward test with t ≥ 3.0 before it can be promoted. The live hold stays on.

---

## 1. What CLA-642 claimed, and what is re-checked here

| CLA-642 claim / rule | Re-check in this brief | Verdict |
|---|---|---|
| NHL same-team NO-points ρ +0.119 (A2) | Independent source and earlier dates (P1); mechanism (P6) | **Confirmed.** +0.069 before Dec 3, +0.111 after |
| R7 Kalshi: ≤ 2 NHL NO-points legs per team, justified by "concentration" | Effect of positive ρ on an all-must-hit ticket (P2, P8); how often it bound | **Retired.** Survival goes up, not down. Replaced by a credit bar (R7′) |
| R2 for NHL player legs: hold the whole team on news | Quote co-movement by team (P4); ρ by team move state (P7) | **Confirmed.** Teammate quote moves correlate +0.22 |
| R7 Dabble shadow cap (2 per team-side) | New Dec 12–25 slips, within-slip pairs (P5); payout structure | **Retired.** Not significant, and the direction would hurt an all-16 slip |
| "Ticket joint probability may keep using the product of mids" | Out-of-sample joint model with a fixed prior (P3) plus control (P3b) | **Refined.** Product is conservative; a ρ = 0.069 correction is better calibrated (shadow field) |
| Prototype `cla642_live_rule.py` | Desk check against spec, shadow output and pool fields | 29 defects; v2 adapter and gate in `cla678_joint_rule.py` |
| R1, R4, R5, R6, R8–R10 | Not re-tested (no new graded data; holdout sealed) | Unchanged |

---

## 2. Data

| Source | Rows used | Notes |
|---|---|---|
| `CLA-068_scripts/games.jsonl` + `joined.jsonl` → `CLA-678_scripts/nhl_pg.jsonl` | 12,861 NHL player-games (Oct 21 – Dec 21); 7,855 in the 0.80–0.97 band | Production v3 points pmf (pre-game, as-of) plus realised points and the player's team side. Independent of Kalshi quotes |
| `CLA-635_scripts/st635.jsonl` → `pairs678.jsonl` | NBA 1,346 units / 104 games; NHL 1,302 units / 97 games (Dec 3–26) | CLA-642's unit rule: one leg per player, mid closest to 0.90, mids 0.80–0.97, width ≤ 5¢; residuals against the last pre-game mid |
| `CLA-088_scripts/legs_u.jsonl` | 1,089 Dabble slip legs, 83 slips, Oct 21 – Dec 25 | Engine p (`pf`), team, side. Dec 12–25 rows were not in CLA-642's CLA-055 extract |
| `CLA-588_scripts/fill_legs_y.jsonl` | 66 placed NHL legs, Dec 23–26 | Did the cap ever bind? |
| `data/prewarm_pool/latest_pool.json` | 171 legs, 04:31 PT Dec 28 (unchanged at 07:05) | Leg types only |

Not covered: there are no NHL player legs in-game, and no NFL, NCAAF or MLB player-pair data. The tracker panel has no NHL team-total mids, so the player-NO × team-total-NO dependence (P6) is shown on outcomes, not against prices.

---

## 3. Results

### 3.1 Independent replication of the NHL teammate dependence (P1)

Residual e = 1{points ≤ 1} − P_model(points ≤ 1), using the production pmf. Rows with model probability 0.80–0.97 (a NO on the 2+ points rung). The pair algebra is the same as CLA-642 A2. SEs are clustered by game for within-game pairs and by date for cross-game pairs.

| Period | Player-games | Games | Dates | Hit | Model p | Same team ρ (SE), pairs | Opp team ρ (SE) | Cross-game ρ (SE) |
|---|---|---|---|---|---|---|---|---|
| Oct 21 – Dec 2 | 5,424 | 257 | 35 | 0.902 | 0.915 | **+0.069 (0.010)**, 27,320 | +0.009 (0.011) | +0.008 (0.007) |
| Dec 3 – Dec 21 | 2,431 | 104 | 14 | 0.906 | 0.916 | **+0.111 (0.027)**, 13,538 | −0.024 (0.015) | −0.001 (0.004) |

This uses every dressed player in the band, not only those with a Kalshi ladder. That probably explains why the early estimate (0.069) sits under the Kalshi-panel value (0.119): Kalshi ladders favour top-six forwards and power-play skaters, who share more goals. CLA-340 found same-unit power-play pairs at +0.21. The early period never touches the Kalshi panel's dates, so **0.069 is a legitimate out-of-sample prior**.

**Mechanism (P6).** Rows in the band (7,855):

| Condition | Share of rows | Player NO-points hit |
|---|---|---|
| All | — | 0.903 |
| Own team scored ≤ 2 | 37.4% | **0.984** |
| Own team scored ≥ 3 | 62.6% | **0.855** |
| Own team scored ≤ 3 | 59.0% | 0.963 |
| Own team scored ≥ 4 | 41.0% | 0.817 |
| Opponent scored ≤ 2 / ≥ 3 | — | 0.896 / 0.908 |

An NHL NO-points ceiling is mostly a bet that the player's own team scores few goals. Two such legs on one team are partly the same bet, and a same-team team-total NO (for example "team over 2.5" NO) is strongly tied to both.

**Verdict (Maya):** the dependence is structural, stable in sign across periods and sources, and absent across teams. Confirmed.

### 3.2 What the dependence does to a ticket (P2, P8)

Within-game pairs of unit representatives, Kalshi panel Dec 3–26. "Ind" is the product of last pre-game mids. z is game-clustered.

| Sport | Pair type | Pairs | Games | Both hit: obs / ind (z) | Both miss: obs / ind (ratio, z) |
|---|---|---|---|---|---|
| NBA | opposing team | 4,363 | 104 | 0.818 / 0.809 (+0.68) | 0.0078 / 0.0102 (0.77, −1.44) |
| NBA | same team | 3,823 | 104 | 0.822 / 0.809 (+1.01) | 0.0068 / 0.0101 (0.67, −2.20) |
| NHL | opposing team | 4,913 | 97 | 0.800 / 0.769 (+1.46) | 0.0116 / 0.0151 (0.77, −1.22) |
| NHL | same team | 3,508 | 97 | **0.818 / 0.772 (+2.10)** | **0.0219 / 0.0148 (1.48, +1.36)** |

In NHL, same-team pairs have more of both extremes (both hit, both miss) and fewer split outcomes: one miss 16.1% against 21.3% under independence. That is what positive correlation does. CLA-122 reported the same 1.5× both-miss ratio on its own NHL same-game sample, so the figure is replicated. NBA same-team pairs, if anything, have fewer double misses than independence (0.67×).

**What that means by collection.**

| Collection | Pays when | Effect of a same-team NHL NO pair at equal mids |
|---|---|---|
| Standard `KXMVECROSSCATEGORY-R` (**production**) | every leg hits | P(all) up. Pair factor 1 + ρ·√(q₁q₂/p₁p₂): +0.97% at ρ 0.069, +1.67% at 0.119 (mids 0.877) |
| One-miss `-1MISS-R` (not used; 3–8 legs) | ≤ 1 miss | P(two misses inside the pair) up 1.48× observed, so the protection breaks more often |
| Dabble (fixed payout table, all 16) | every leg hits | P(all) up (§3.5) |

Six-leg illustration, every leg at 0.877:

| Ticket | P(all hit), ρ 0.069 | ρ 0.119 |
|---|---|---|
| 6 legs from 6 games | 0.4550 | 0.4550 |
| 2 same-team pairs + 2 singles (4 games) | 0.4638 (+1.9%) | 0.4703 (+3.4%) |

**The price side.** On Dec 26, makers credited same-game adds at about 90.5% of face (CLA-268). To make up a 9.5% payout shortfall at a fixed ladder target takes about 0.76 of an extra 0.877 leg, which costs a survival factor of 0.905. That is far more than the +1–1.7% the dependence buys. Breakeven credit on the panel's same-team pairs (P8):
- mean p₁p₂ = 0.7720, joint at ρ 0.069 = 0.7791;
- breakeven = **0.991**.

The observed both-hit rate (0.818) would imply 0.944, but that includes the NHL level effect (legs beat their mids by about 1.7 pp), which also shows in opposing-team pairs. Use 0.991.

**Verdict (Maya):** CLA-642's "concentration" argument does not apply to an all-or-nothing ticket. Any one leg missing already kills the ticket, so joint failures cost nothing extra. The within-ticket cap is retired. Building across games first stays, because makers haircut same-game adds, not because same-team legs are riskier.

### 3.3 Out-of-sample joint model (P3, P3b)

NHL same-team pairs, Kalshi panel. Each pair has three outcomes (0, 1 or 2 misses). Probabilities:
- independent: p₁p₂, p₁q₂ + q₁p₂, q₁q₂;
- adjusted: the same with +c, −2c, +c, where c = ρ·√(p₁q₁p₂q₂).

ρ = 0.069 is fixed from P1's pre-Dec 3 period. Nothing was fitted on the panel.

| Set | Pairs | Games | Log loss ind | Log loss ρ 0.069 | Log loss ρ 0.119 (in-sample, reported only) | Brier₃ ind → ρ 0.069 | z (log loss) | z (Brier₃) |
|---|---|---|---|---|---|---|---|---|
| Dec 3–26 | 3,508 | 97 | 0.5609 | **0.5548** | 0.5529 | 0.3154 → 0.3131 | **−3.19** | −2.95 |
| Dec 3–14 | 2,813 | 79 | 0.5691 | 0.5627 | 0.5607 | 0.3201 → 0.3179 | −2.97 | −2.48 |
| Dec 15–26 | 695 | 18 | 0.5280 | 0.5229 | 0.5211 | 0.2967 → 0.2938 | −1.18 | −1.64 |
| **Control:** NHL opposing-team pairs with ρ 0.069 | 4,913 | 97 | 0.5466 | 0.5477 | — | — | **+0.98** (worse) | — |

The control is the important row. NHL legs in this panel hit about 1.7 pp over their mids in every pair type, and a "both hit more often" correction could ride on that. It does not: the same correction on opposing-team pairs loses. The gain comes from the joint structure.

**Verdict (Maya):** passes as a backtest (one pre-specified arm, |z| 3.19 > Holm bar for 3 arms). It is a display and audit field, not a selector, and it is not promoted until a forward test (§8).

### 3.4 Live and sharp signals × team dependence (P4, P7)

Correlation of first-to-last pre-game quote moves (L − F) between the two legs of a within-game pair. Tight quotes at F and L.

| Sport | Pair type | Pairs | Quote-move correlation | Both moved ≥ 2¢ the same way |
|---|---|---|---|---|
| NBA | opposing team | 3,896 | +0.056 | 5.3% |
| NBA | same team | 3,403 | +0.029 | 5.5% |
| NHL | opposing team | 2,409 | +0.069 | 1.3% |
| NHL | same team | 1,725 | **+0.224** | 2.3% |

Same-team ρ by what the team's quotes did before the start (NHL; the panel holds no NHL injury-label changes):

| Team state | Team-games | Legs | Pairs | ρ (SE) | Hit / mid |
|---|---|---|---|---|---|
| any unit moved ≥ 3¢ | 113 | 700 | 2,117 | +0.131 (0.043) | 0.897 / 0.876 |
| flat | 81 | 479 | 1,391 | +0.102 (0.040) | 0.891 / 0.878 |

Two readings:
- **Kalshi re-prices NHL teammates as a block.** Team-level information (goalie, line changes, power-play units) moves all of a team's legs at once. A news or steam trigger on one NHL skater should therefore hold and re-quote the whole team, as CLA-642 R2 said.
- **The outcome dependence is the same with or without steam.** It is a joint property, which a single leg's mid cannot carry. So `p_ticket_joint` uses the same ρ whatever the quote path did. No steam term is needed.

NBA quote moves are nearly independent across teammates, so an NBA news hold covers the game (for re-quoting), and the joint stays the product.

### 3.5 Dabble: the team-side cap re-tested (P5)

Within-slip pairs, residual hit − engine p, team-side = event:team:side. Dec 12–25 rows are new relative to CLA-642.

| League | Period | Legs | Slips | Dates | Hit / engine p | Same team-side ρ (SE), pairs | Other same-event ρ | Cross-event ρ (SE) |
|---|---|---|---|---|---|---|---|---|
| NBA | Oct 21 – Dec 11 | 344 | 48 | 26 | 0.634 / 0.663 | +0.147 (0.133), 79 | −0.047 | +0.059 (0.057) |
| NBA | Dec 12 – 25 (new) | 81 | 9 | 3 | 0.667 / 0.555 | +0.153 (0.200), 21 | −0.141 | +0.068 (0.047) |
| NHL | Oct 21 – Dec 11 | 389 | 41 | 29 | 0.676 / 0.708 | +0.148 (0.133), 75 | +0.137 | +0.025 (0.058) |
| NHL | Dec 12 – 25 (new) | 15 | 5 | 2 | 0.733 / 0.572 | no pairs | — | — |

The sign repeats, but no cell is significant. The new NBA cell has 21 pairs, and the excess over cross-event pairs is about +0.09. Under a payout table that requires all 16 legs, positive dependence raises the slip's chance. First-order, one 3-leg cluster at p 0.65 and ρ 0.15 gives a factor of 1 + 3·ρ·q/p = 1.24. So a cap would have pushed in the wrong direction, if the effect is real at all.

**Verdict (Maya):** retire the Dabble team-side cap. Do not add a stacking preference either: the estimate is engine-relative and noisy. Dabble stays at exactly 16 legs, chosen by the last Kalshi mid where one exists (CLA-645 P6, CLA-668). On NHL slates it is finalised after the 2:30 PM PT goalie reports.

### 3.6 Did the cap ever bind? (fills, pool)

- **Placed, Dec 23–26:** 66 NHL legs, of which 21 were `KXNHLPTS` NO, on 12 tickets in 21 team groups. **No team carried 2 or more.** The builder already spreads NHL across teams.
- **Today, 04:31 PT pool (still the latest file at 07:05):** 21 NHL legs in 7 games, all `KXNHLTEAMTOTAL` (14) or `KXNHLSPREAD` (7). No player points, so both R7 and R7′ do nothing today.

### 3.7 Desk check of CLA-642's prototype (fork, read-only)

`CLA-678_scripts/port_desk_check.md` lists 29 defects in `cla642_live_rule.py`. The ones that let a leg through wrongly, or break the standing orders:

| # | Defect | Effect | Fixed in `cla678_joint_rule.py` |
|---|---|---|---|
| 1 | No adapter: pool has `side_ask`/`side_bid`/`start_utc`, port expects `ask`/`bid`/`start_ts` | Cannot run on the pool | yes (`leg_from_pool`) |
| 2 | Team from `leg.team`, which is null on all 126 player legs | NHL cap counts both teams together; post-mortem labels opposing misses "same team" | yes (team from the ticker's player segment) |
| 3, 4 | Stale book only flags; missing book stamp skips R4 | Game lines pass unchecked (pool never has a stamp) | yes (`SHARP_NOT_EVALUATED` holds) |
| 5 | Trusts the build-time `phase` | An in-play leg can pass with no live p | yes (in-play = phase or now ≥ start) |
| 6 | Null injury status passes | `*PROT` floor with unknown status passes (2 legs today) | yes (`INJURY_NOT_EVALUATED` holds) |
| 7 | `*PROT` read from the flag only; prop detected by player name | A YES prop with no name, or a non-`*PROT` series flagged protected, passes | yes (series must end `PROT` **and** flag true) |
| 8, 9 | Dabble cluster is a hard fail; Kalshi re-quote checks applied to Dabble | Every Dabble slip fails | cap retired; Kalshi checks are Kalshi-only |
| 10 | Venue check is case-sensitive | "Kalshi" skips the Protected Picks and Dabble-16 checks | yes (lower-cased; unknown venue fails) |
| 16 | Null bid crashes the mid/width | One-sided books crash the gate | yes (null bid → wide → BLOCK) |
| 19 | Picks the first rung in kappa order per unit | Can choose a tighter rung first; still never moves tighter after a cap | not in v2 (sequencer unchanged); spec in §4 |

---

## 4. The practical rule, live/sharp edition v2 (spec)

`p_leg` is always the current side mid. Rules not listed are unchanged from CLA-642 §4.

| ID | Rule (v2) | Threshold | Type | Change |
|---|---|---|---|---|
| R0 | Protected Picks on every Kalshi parlay; `*PROT` (series ending `PROT` **and** `protected` true) on every YES player prop; no NCAAB on live tickets; core six only; Dabble exactly 16; dollars | — | hard | stricter `*PROT` test |
| R2 | Game news hold 20 min, then re-quote the game. **NHL player legs: any news or a ≥ 3¢ move on one skater holds and re-quotes every leg on that team** (teammate quotes co-move +0.22). NHL waits for goalies (~2:30 PM PT) | 20 min; 3¢ | construction | team scope confirmed; move trigger added |
| R3 | Own injury tag blocks; **missing status holds** (`INJURY_NOT_EVALUATED`) | — | hard | fail-closed |
| R4 | Game lines need a per-market book `last_update` ≤ 30 min. **Missing stamp = `SHARP_NOT_EVALUATED`, hold**; book moved ≥ 2 pp since our quote → hold and re-quote | 30 min; 2 pp | construction | fail-closed |
| R5 | In-play = `phase != pregame` **or now ≥ start**. In-play legs need a live p stamped ≤ 60 s | 60 s | hard | recompute at submit |
| R6 | New-game-first stacking, one leg per unit, 85–97¢. **Within a unit take the safest in-band rung first** (highest mid), then rank units by kappa. If that rung is at its exposure cap, drop the unit and switch player | 85–97¢ | construction | rung order fixed |
| **R7′** | **No within-ticket team cap.** A same-team NHL NO-points add is a same-game add whose credit bar is the joint breakeven `1 / (1 + Σ ρ·√(qᵢqⱼ/pᵢpⱼ))` with ρ = 0.069, about 0.991. Every other same-game add keeps the 1.00 bar. Cross-ticket exposure stays under the entity/game caps and "vary players across tickets" | 0.991 / 1.00 | construction | **replaces R7 (Kalshi)** |
| R7-D | Dabble team-side cap | — | — | **retired** |
| R8 | Re-quote guard after each add; best maker kept; credit ≥ 0.97 new game, ≥ R7′ bar same game | 0.97 | construction | bar from R7′ |
| **R11** | Audit reports `p_ticket_joint` (NHL same-team NO-points pairs at ρ 0.069) beside `p_ticket_indep`. It is not used to select legs or size stakes | — | shadow | new |

**What v2 means for each leg family in the brief:**

- **Protected star floors (`*PROT` YES).** Stricter `*PROT` check (R0); unknown injury status holds (R3); 96¢+ to count as an anchor (R10, unchanged). The NHL joint does not touch YES floors.
- **Right-tail breakouts.** Unchanged. Never anchors. Price after the 10–20 minute teammate re-price that follows an Out stamp (R2).
- **Independent extreme tail-total and spread boosters.** Cross-game dependence is ≈ 0 in every source, so cross-game boosters remain the cleanest adds (R6). P6 shows that a same-team NHL team-total NO sits on the same outcome as that team's NO-points legs: the player leg hits 98.4% when the team scores ≤ 2. On an all-must-hit ticket that pairing raises survival, but it is a same-game add, so the 1.00 bar applies until a team-total × player ρ is estimated against mids (shadow lead S678-1, §10).
- **Dabble 16-leg accuracy.** Exactly 16 legs, top 16 by the last mid, no team cap (§3.5).
- **Combo multiplier efficiency.** R7′ prices the dependence. At the 0.905 credit seen on Dec 26, same-team adds still lose to cross-game adds. That is why the builder goes across games first.
- **Pre-bet and post-mortem auditing.** The audit carries `p_ticket_joint`. The post-mortem cause `SAME_TEAM_CLUSTER` uses the fixed team key, so opposing-team misses are no longer mislabelled.

---

## 5. Timing on a slate day (PT), with the Odds API feed and live state

| Time | Step | Gate |
|---|---|---|
| Prewarm, every 15 min | Build the pool; tag unit, team (from the ticker for player legs) and game; compute kappa | none |
| On every Odds API 5-minute book update | Game lines: store the per-market `last_update`. If the implied line moved ≥ 2 pp since our Kalshi quote, hold that market. Until the pool carries the stamp, every game line is `SHARP_NOT_EVALUATED` (hold) | R4 |
| On every ESPN/Odds API injury change | Hold the game 20 min (NBA, NFL, NCAAF, MLB). NHL player legs: hold the **team** 20 min, then re-quote all of that team's legs together | R2 |
| On a ≥ 3¢ Kalshi move on one NHL skater | Re-quote every leg on that team before using any of them | R2 |
| About 2:30 PM PT | NHL goalies confirmed; release NHL holds; re-quote; finalise Dabble on NHL slates | R2 |
| T−60 to T−10 min | Last pregame window; quote age ≤ 10 min | R1 |
| After the start | In-play legs only with a live p ≤ 60 s old. In-play is recomputed at submit, not read from the pool | R5 |
| Build | Add leg → re-quote → guard (R7′ bar for NHL same-team NO points) → next; submit ≤ 60 s after the last re-quote | R8, R9 |
| Audit | `p_ticket_indep`, `p_ticket_joint`, pair rows | R11 |
| After settlement | Post-mortem with the fixed team key; append pair outcomes to the forward ledger (§8) | — |

**Live NHL same-team legs (not tested).** In play, one team goal moves up to three teammates' NO-points legs at once. The joint for live same-team legs should come from the team-goal process directly: P(all) = Σ_g P(team scores g more) · Π_i P(player i stays under | g). The ρ approximation should not be used there. CLA-617's pregame-mid Poisson gives P(g). Until that exists, R5's block applies, and any in-play same-team add falls back to the 1.00 bar. That override is in the §6 pseudocode; the prototype's `same_team_credit_bar` does not apply it yet.

---

## 6. Prototype

`CLA-678_scripts/cla678_joint_rule.py` (about 290 lines, standard library, **not executed**):

- `leg_from_pool(d, generated_ts)`: adapter for the prewarm pool (`side_ask`/`side_bid`, ISO `start_utc`, team from the ticker for player legs, `*PROT` = series suffix and flag).
- `gate(leg, now_ts)` / `verdict(leg)`: the CLA-642 gate with the fail-open defects closed (#3–#7, #16). Missing evidence holds; it never passes.
- `pair_rho(a, b)`: 0.069 for NHL `KXNHLPTS` NO legs on different players of the same team in the same game; 0 otherwise.
- `p_ticket_joint(legs)`: product of mids × (1 + Σ pair terms). Exact for one pair, and a second-order Bahadur approximation for larger clusters (within 4·10⁻⁵ of exact on the six-leg example).
- `same_team_credit_bar(ticket, add)`: 0.97 for a new game, the joint breakeven for an NHL same-team NO-points add, 1.00 for any other same-game add.
- `pair_row`, `ticket_row`: shadow rows (§7). `ticket_row` lower-cases the venue, hard-fails unknown venues, Protected Picks off on Kalshi, Dabble ≠ 16 and duplicate units.
- `_selftest()`: golden values from the jq calculator (pair joint 0.776572, bar 0.990415, six-leg 0.454986 → 0.463834).

Pseudocode for the R7′ decision inside the build loop:

```
for cand in ranked_candidates:                 # safest in-band rung per unit, units by kappa
    if cand.unit_key in used_units or cand.unit_key in exposure_capped_units: continue   # switch player
    bar = same_team_credit_bar(ticket, cand)   # 0.97 / 0.991 (NHL same-team NO pts) / 1.00
    if cand.in_play and bar < 1.00: bar = 1.00 # no pregame rho for live legs
    quote = requote(ticket + [cand])
    credit = (quote.mult / prev.mult) * cand.ask
    if quote.best_maker == prev.best_maker and credit >= bar and quote.mult > prev.mult:
        ticket.append(cand); prev = quote
audit = ticket_row(ticket, now, stake_usd, "kalshi", protected_picks_on=True)   # p_ticket_joint shown
```

The in-play override sits in the pseudocode, not in the prototype's `same_team_credit_bar`. The sequencer from CLA-642 is not rewritten here: desk-check items #17–#19 are spec'd above but not coded.

---

## 7. Shadow output

`cla678_pair.v1` (one row per within-game pair on a candidate or placed Kalshi ticket):

| Field | Type | Definition |
|---|---|---|
| `schema` | str | `cla678_pair.v1` |
| `ticker_a`, `ticker_b`, `game_key` | str | the two legs |
| `same_team` | bool | team keys equal (team from the ticker's player segment for player legs) |
| `p_a`, `p_b` | float | current side mids |
| `rho` | float | `pair_rho` (0.069 or 0) |
| `p_both_indep`, `p_both_joint` | float | p_a·p_b and p_a·p_b·(1 + ρ·√(q_a q_b / p_a p_b)) |
| `credit_bar` | float | 1 / pair factor if ρ > 0, else 1.00 |
| `y_a`, `y_b` | int | filled after settlement |

`cla678_ticket_joint.v1` (one row per ticket): `venue`, `n_legs`, `games`, `stake_usd`, `p_ticket_indep`, `p_ticket_joint`, `joint_corr`, `hard_fail`, `verdict`, `evaluated_ts`. After settlement add `survived`, `misses`.

Forward location (shadow only): `research/claude_architect/reports/CLA-678_scripts/forward/`, one file per slate date. Today there are no NHL player-points legs, so no pair rows would be written.

---

## 8. Promotion criteria

Nothing reaches live tickets, Dabble slips or live code until Blaine has seen it and said yes. Each test uses Dec 27+ data only after the holdout seal is lifted, is counted in the multiple-testing ledger, and keeps one untouched holdout week.

| Item | Forward test | Pass bar |
|---|---|---|
| R11 `p_ticket_joint` (ρ fixed at 0.069, no refit) | NHL same-team NO-points pairs on new dates, three-outcome log loss vs independence | ≥ 3,000 new pairs (about 3 weeks of NHL slates), game-clustered t ≥ 3.0; opposing-team control \|z\| < 2; and on placed tickets with a same-team pair, observed survival inside the joint 95% interval |
| R7′ credit bar | Needs a Blaine-approved re-quote log (research workers send no RFQs) | ≥ 30 same-team NHL NO-points adds quoted; report credit distribution and how many clear 0.991; adopt only if accepted adds' fill credit ≥ the bar on ≥ 20 fills |
| R2 NHL team hold | Teammate quote-move correlation on new dates | ≥ 0.15 with t ≥ 3.0 (otherwise fall back to the per-game hold) |
| Port fixes (R3, R4, R5 fail-closed) | Replay the v2 gate on every prewarm pool; count holds that would have been passes under v1 | Engineering check, not a probability arm: hold share and reasons logged for 7 slates before Blaine reviews |
| Dabble | No rule to promote. Keep logging within-slip team-side ρ | Revisit only if ρ ≥ 0.10 with t ≥ 3.0 on ≥ 300 pairs |

---

## 9. Red team (Maya)

1. **Is the box prior really independent?** It uses the production pmf, not Kalshi mids, over Oct 21 – Dec 2. The Kalshi panel starts Dec 3. The production model may share inputs with the market, but the prior is a correlation of residuals, and it was fixed before the test. There is no look-ahead.
2. **Prior vs panel magnitude.** 0.069 (all dressed players) is below 0.119 (Kalshi ladder players). The prior is deliberately the conservative one. In-sample 0.119 scores better (0.5529 vs 0.5548), but it was fitted on the test set, so it is reported, not used.
3. **Level effect.** NHL legs beat their mids by about 1.7 pp in this panel. That inflates "both hit" in every pair type. The opposing-team control removes it as the explanation for P3, but the 0.944 breakeven implied by the raw both-hit rate must not be used.
4. **The second date half is thin.** Dec 15–26 has 18 games (z −1.18). Most of the evidence is Dec 3–14. The forward bar asks for about 3 weeks of new pairs for this reason.
5. **Bahadur truncation.** `p_ticket_joint` is second-order. With three or more same-team legs it ignores higher-order terms. Since R7′ prices each add separately and makers haircut same-game adds, tickets with large same-team clusters should be rare. Recompute exactly from the team-goal process if they become common (§5).
6. **Protected Picks terminology.** This report reads "Protected Picks on" as `*PROT` on YES props in the standard collection, which matches the placer code (lines 126 and 1109 verified today). If Blaine ever moves tickets into the one-miss collection, the both-miss ratio of 1.48× makes a same-team cap correct there. The cap would then return for that collection only.
7. **Cross-ticket concentration is real but out of scope.** A wave of tickets that all carry the same team's legs loses together. That is bankroll variance, handled by entity/game caps and "vary players across tickets", not by a within-ticket cap.
8. **Dabble ρ is engine-relative and the new sample is tiny** (21 NBA pairs, 0 NHL). Retiring the cap rests mainly on the payout structure (all 16 must hit), not on the estimate.
9. **Scope gaps.** No NFL, NCAAF or MLB pair data. NHL team-total × player-NO dependence is shown only against outcomes. No in-play NHL player legs.
10. **Prototype not run.** The self-test golden values are from jq. Desk-check items #11–#15, #17–#29 are only partly addressed (the sequencer is unchanged).

---

## 10. Sora's notes (open exploration, 3 contrarian hypotheses)

1. **S678-1: team-total NO as a pricing hedge, not a booster.** An NHL team's "over 2.5" NO and its skaters' NO-points legs are nearly the same bet (98.4% vs 85.5%, P6). If makers price a team-total NO + same-team player NO pair as near-independent (credit ≥ 0.99), the pair is survival-positive at no price cost. **Testable** with a Blaine-approved quote log: quote the pair and compare credit with the joint from the team-goal process. Shadow only.
2. **Mirror: opposing-team NO points vs the other team's total.** The opposing team's goals barely affect a player's NO (89.6% vs 90.8%), so opposite-side NHL legs are true diversifiers. The book reaction to watch: makers who haircut every same-game add equally give away value on opposing-team pairs (ρ ≈ 0) and charge too little on same-team pairs. **Testable** on the same quote log; this is the second-order book reaction to log.
3. **Hazard view for live NHL legs.** In play, a same-team NO cluster is a bet on the team's goal hazard over the remaining time. A live joint from CLA-617's Poisson would let R5 accept in-play NHL same-team legs with a correct joint instead of blocking them. **Testable** once in-game NHL player quotes are logged; dead end on current files (no in-game NHL player data).

Logged for `research/alpha_scanner/EXPLORATION_LOG.md` / `research/dreamer/CONTRARIAN_BACKLOG.md` by the owner of those files. This brief writes only inside its own folder.

---

## 11. Multiple-testing ledger (this brief)

| # | Version | Data | Result | Promoted |
|---|---|---|---|---|
| 1 | Joint model, NHL same-team NO-points pairs, ρ = 0.069 fixed from the box prior | 3,508 Kalshi pairs, Dec 3–26 | log loss −0.0062, z −3.19; control +0.98 | no (needs forward t ≥ 3.0) |
| 2 | Same, ρ = 0.119 (CLA-642 in-sample) | same | log loss −0.0081 (in-sample, not a test) | no |
| 3 | Dabble team-side cap, re-test on new slips | 1,089 slip legs | ρ not significant; direction would hurt an all-16 slip | no (retired) |
| — | R7 within-ticket NHL cap | construction rule | retired on the payout structure | — |
| — | Quote co-movement, ρ by team state, team-total mechanism | descriptive | — | — |

Running total for the live/sharp follow-through row: CLA-642 had 7 (CLA-635's 3 plus its own 4). This brief adds 3: **10 tested, 0 promoted.**

---

## 12. Reproducibility

Everything is in `research/claude_architect/reports/CLA-678_scripts/`:

| File | Pass / section |
|---|---|
| `nhl_pg.jsonl` | NHL player-game rows with team side (§3.1) |
| `p1_nhl_box_teammate_rho.json` | P1, §3.1 |
| `p6_team_total_vs_player_no.json` | P6, §3.1 |
| `pairs678.jsonl` | within-game unit pairs from st635 (§3.2–3.4) |
| `p2_pair_joint_outcomes.json` | P2, §3.2 |
| `p3_nhl_pair_joint_model_oos.json`, `p3b_opp_team_control.json` | P3/P3b, §3.3 |
| `p4_quote_comove.json`, `p7_nhl_sameteam_rho_by_team_state.json` | P4/P7, §3.4 |
| `p5_dabble_teamside_rho.json` | P5, §3.5 |
| `port_desk_check.md` | §3.7 (fork, read-only) |
| `cla678_joint_rule.py` | §6 prototype (not run) |
| `README.md` | program bodies and check values |

State of the reference files when read: `scripts/place_combo.py` lines 126 and 1109 as quoted; `research/live_snipe/prewarm_pool.py` at 1,290 lines, still writing `sharp_age_min` from the cache (lines 765–860), with no per-market `last_update`.
