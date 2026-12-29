# CLA-305 — Implementation Prototype: follow-through on CLA-262 (booster-leg counts), version 1.1

**Worker:** Claude Architect, Worker 5. **Run:** 2026-12-27, 2:27 PM PT onward. **Status:** research prototype, shadow only.
**Reference input:** `research/claude_architect/reports/cla-262_implementation_prototype_2_booster_leg_counts.md` (GB-145 section 2). **Builds on:** CLA-172, CLA-214, CLA-262.
**Code and outputs:** `research/claude_architect/reports/CLA-305_scripts/`.

**What ran.** Every number in this report came from single-line `jq` programs executed in this session over files on disk. The runner refused `python3` again, so the Python port was written against the executed `jq` stages and has not been run (section 5.2). No database, network call, RFQ, order, production edit or commit.

**Holdout.** The handoff of Dec 27 sets `max_date <= 2026-12-26`. No result for a game dated Dec 27 or later was read. The Dec 27 rows written here use quotes taken before tip and are ungraded.

---

## Executive summary

CLA-262 built a count module (units, rungs, ticket budget, Dabble budget) and left five things open: two wrong keys for game lines, a `swap_candidates` function that never ran, a swap result that was only a pooled counterfactual, no look at what real tickets did with tighter rungs, and no count of protected floors at 96c and above. This brief closes them.

1. **Real tickets did drop to tighter rungs, and those rungs hit 14.6 points less often.** On 900 ladders where one slate's tickets used two or more rungs of the same player or line (39 slates to Dec 26), the safest rung in play hit 88.6% and the tighter rungs 74.9%. The paired difference is +14.6 points (slate-clustered SE 1.35). It is +16.0 for player NO ceilings, +20.9 for player YES floors, +11.6 and +9.6 for line NO and YES, and +13.0 in Dec 21–26. The tighter rungs were about fairly priced (2.9 points under their ask). This is a hit-probability cost, as CLA-262 found on quotes (+13.2).
2. **At ticket level the same audit is a null on history.** 145 of 561 real tickets held a tighter rung ($221.97 staked). Giving each such leg the outcome of the safest rung used in its wave removes 62 of 818 misses, lifts tickets with at most one miss from 6 to 10, and leaves clean tickets at 0. Those tickets averaged 5.6 misses. The rule cannot rescue a ticket that carries that many expected misses.
3. **An executed wave allocator now stands where `swap_candidates` was unexecuted, and it separates the two policies on tickets sized to survive.** Replay on 18 NBA slates, 10 tickets of 10 NO ceilings each, cap of two tickets per leg: switching players gave 113 clean tickets of 180 (113.0 predicted) at a leg hit rate of 95.5% against a 95.2% mid. Dropping to tighter rungs gave 51 clean (71.4 predicted) at 89.2% against 91.0%. The paired clean-rate difference is +34.4 points (SE 4.8), positive on 17 of 18 slates, +29.0 and +41.3 in the two halves. Two other tie-break orders gave +25.6 and +30.0.
4. **Switching players also spreads risk.** Under rung-dropping the worst single player's miss touched 43% of a wave's tickets on average and at least half of them on 4 of 18 slates. Under switching it was 21% and never half. A cap of two tickets per player brings it to 14%.
5. **No policy returned its stake at posted asks.** Per $1 staked, with every leg required: $0.67–0.87 for rung-dropping, $0.91–0.94 for switching, $0.93–0.97 with the player cap. The half-spread costs about 9% on ten legs. The rule buys hit probability and survival, not edge.
6. **Capacity has an exact formula.** Legs placed = min(tickets × legs, Σ over players of min(tickets, player cap, 2 × that player's 90%+ ladders)). It matched the allocator in all eight totals. Ten tickets of ten fit on 17 of 18 NBA slates and 5 of 15 NHL slates. Ten of twenty fit on 10 of 18 NBA slates. A wave that does not fit comes back short; it is never filled from a tighter rung.
7. **Both key defects in version 1 are fixed with exact arithmetic.** Moneyline and spread now share one `margin` unit: NCAAB margin units fall from 867 to 688, and summing version 1 class rows over-counted NCAAB line units by 74% (2,352 against 1,353). Two legs on one variable are either nested (same direction) or a range (opposite directions). On 12,802 opposite-direction NCAAB pairs both legs never missed (141.6 expected if independent). On 10,457 same-direction pairs both hit 9,074 times against 9,023 from min(p) and 8,399 if independent.
8. **On real tickets the corrected budget changes nothing measurable.** 83 of version 1's 99 "range" pairs were not ranges (team totals on two teams, cross-period lines). Brier on a clean ticket is 0.01574 against 0.01573 (independent 0.01572, product of asks 0.01630; 413 tickets, 7 clean).
9. **Production moved the same way today, and the comparison found a defect in my own parse.** The gate's new same-side game-line guard (CoS-104, landed as BP-90) hard-blocks what version 1.1 calls a nested margin pair. Five of the 413 priced historical tickets ($7.18) carry one. Reading that guard showed MLB game codes carry a four-digit time, which my direction parse would have misread; it is fixed and covered by two new fixtures.
10. **Protected floors at 96c and above are countable now.** The 1:52 PM PT pool of Dec 27 held 45 such floors on 42 players in 15 games (41 NBA, 4 NFL); 36 on 34 players within a 4c width. At two tickets per leg that is 84 placements, or 68 with tight quotes.
11. **A Dec 27 allocation is registered, ungraded.** NBA: 10 tickets of 10, expected clean 6.27; NHL: 44 legs on short tickets, expected clean 7.05.

**Recommendation.** Run stages 1, 4, 6 and 6b in shadow beside the builder and the pre-bet audit. Use `switch_player` as the allocator default and show the player-cap variant's concentration figure beside it. Nothing here should block a ticket beyond the standing rules already encoded. Nothing is proposed for live use; promotion criteria are in section 10.

---

## 1. What CLA-262 left open and what was done

| Open item in CLA-262 | Done here | Section |
|---|---|---|
| Moneyline and spread keyed as two units | One `margin` unit; unit-level test | 4.1, 7.1 |
| `range` applied to any two same-series legs on a game | Per-variable direction; nested and range identities; unmeasured pairs labelled | 4.2, 7.2, 7.3 |
| `swap_candidates` never executed | Executed twin (stage 6b) and a wave allocator (stage 6) | 4.4, 4.5, 6, 7.6 |
| Swap result was a pooled counterfactual; no knowledge of real caps | Deterministic allocator replay with three tie-break orders; audit of rungs on real tickets and real waves | 7.4, 7.5, 7.6 |
| Wave capacity was 2 × `units_90`, untested | Exact capacity formula, checked against the allocator | 4.6, 7.7 |
| Count of `*PROT` floors at 96c+ not on disk | Counted from the pre-bet pool | 7.7 |
| Dec 27 forward rows ungraded | Still ungraded, by the holdout rule; one more seed file added | 7.9 |
| Python port not run | Still not run; new port written against the executed stages | 5.2 |

## 2. Scope and standing rules

| Rule in the brief | How version 1.1 encodes it |
|---|---|
| Six core sports only | Unchanged prefix map (NBA, NFL, NHL, NCAAB, NCAAF, MLB). Everything else gets `non_core_sport` |
| Protected Picks on; `*PROT` mandatory on YES player props | Unchanged: `yes_prop_without_prot` is a `rule_block` |
| Dabble slips exactly 16 legs | Unchanged: `not_exactly_16_legs` (CLA-262 stage 5) |
| Capped safer rung: switch player, never a tighter rung | The allocator's `switch_player` pool holds safest rungs only. A wave that cannot be filled is returned short with `short_legs` and `tighter_rungs_not_offered`. `drop_rung` exists only as a replay comparator |
| Hit probability over quote EV | Allocation order and budgets use the mid. Payout appears only as `posted_mult_at_ask` |
| Stakes in dollars | `stake_usd` on ticket rows; replay returns are per $1 |
| Information before the prediction time only | Each quote is the last one logged before that game's tip. No parameter is fitted. Wave shape, floor, cap and the reporting tie-break were fixed before the replay |

The standing rule as recorded in `BLAINE_STANDING_ORDERS.md:534`: never drop to a tighter NO ceiling rung on a player whose safer rung has hit its exposure cap; move to a different player.

**NCAAB.** As in CLA-262, NCAAB rows are counted and marked `ncaab_gate_refuses`; live tickets exclude NCAAB. NCAAB lines are used here only as the one source of quoted game lines for testing line arithmetic.

## 3. Data

| Source (under `research/claude_architect/reports/` unless stated) | Rows | Use |
|---|---:|---|
| `CLA-262_scripts/legs_panel.jsonl` | 34,514 | Stage 1 rows, Dec 3–26, last quote before tip, graded |
| `CLA-206_scripts/tl2.jsonl` | 18,202 | Real ticket legs, 561 tickets, Sep 23–Dec 26, ask and outcome |
| `CLA-262_scripts/shadow_ticket_budget_replay.jsonl` | 413 | Version 1 ticket budgets, for comparison |
| `CLA-262_scripts/shadow_dabble16_replay.jsonl` | 78 | Dabble 16-leg slip budgets |
| `CLA-262_scripts/legs_d27.jsonl` | 1,295 | Dec 27 quotes logged 6:08–8:13 AM PT, before tip, ungraded |
| `CLA-297_scripts/shadow_pool_legs_latest_1352.jsonl` | 471 | Pre-bet pool generated 1:52 PM PT Dec 27 (bid and ask on `*PROT` series); 428 rows before tip |
| `research/live_snipe/preplacement_gate.py` (repo root) | — | Read only, for the cap and the CoS-104 guard |

**Leak control.** Outcomes come from the upstream graders. The allocator replay drops sides with no outcome before allocating (30 of 1,555 NBA units), a small departure from a true as-of pool. The 3,512 ticket legs with no logged ask (older tickets) stay in outcome counts and are left out of ask averages.

**Not on disk.** Displayed size; quotes for `*PROT` series before Dec 27; quoted game lines for NBA, NHL, NFL, NCAAF and MLB.

---

## 4. Version 1.1 definitions

### 4.1 Unit, variable and direction (from the ticker alone)

| Name | Definition |
|---|---|
| `unit_family` | `player` for props. For lines: `margin` (SPREAD, WINMARGIN, GAME, RACE and their period forms), `game_total`, `team_total` |
| `unit` | Props: game code + player token. Lines: game code + `unit_family`. **Change:** `spread` and `moneyline` are one unit |
| `period` | `1H`, `1Q`, `1P` from the series; otherwise `FG` |
| `var` | The random variable a leg is written on. Props: `unit` + stat. Margin: `unit` + period (a RACE market is its own variable). Game total: `unit` + period. Team total: `unit` + period + team |
| `dir` | +1 if the leg hits when the variable is high, −1 if it hits when it is low. Props and totals: YES +1, NO −1. Margin, measured as first-listed team minus second: YES on the first team's moneyline or spread +1; NO −1; reversed for the second team |
| `th` | Threshold: fourth ticker part for props, trailing digits of the token for lines |
| `ladder` | Unchanged in meaning (unit + series + team or stat + side); the text changes for margin lines because the unit changed |

The first-listed team is found by matching the token's letters against the start of the matchup in the game code, after removing the date and an optional four-digit time (`26SEP231905TBNYY` → `TBNYY`). The gate's CoS-104 parser does the same and also resolves ambiguous splits from `away_team` and `home_team`; version 1.1 has no such fallback (section 12).

### 4.2 Exact pair arithmetic on one variable

Every leg is a half-line on its variable. For two legs on the same `var`:

- **Same direction: nested.** One leg implies the other. P(both hit) = min(p_i, p_j). The safer leg adds risk of nothing and payout of nothing; the ticket row counts it in `pairs_nested` and raises `nested_redundant_leg`.
- **Opposite directions: a range.** The legs cannot both miss. P(both hit) = p_i + p_j − 1. If p_i + p_j ≤ 1 the legs cannot both hit and the ticket gets the block `contradictory_pair`.

This covers a player's YES floor with the same stat's NO ceiling, a total NO with a total YES, a moneyline with a spread on either team, and two NO spreads on opposite teams. Version 1's same-ladder collapse is the nested case for one ladder.

Pairs on different variables of one unit:

- Player, different stats: ρ = +0.12 when directions match and −0.06 when they differ (CLA-214, unchanged), factor `1 + ρ sqrt(p_i(1−p_i)p_j(1−p_j)) ÷ (p_i p_j)`.
- Lines, different variables in one unit (two periods; two teams' totals): counted in `pairs_unmeasured_line`, advisory `unmeasured_line_pair`, no adjustment.

A total and a margin leg on one game stay two units (CLA-262 section 7.9: correlation −0.006).

### 4.3 Ticket budget, version 1.1

`exp_miss`, `exp_miss_ask`, `p_clean_indep`, `p_le1_indep`, `p_clean_ask`, `posted_mult_at_ask`, the band counts and the `*PROT` counts are unchanged. Changed or new:

- `n_units` uses the 4.1 units; `n_vars` is new.
- `p_clean_pair = Π over variables P(var) × Π over cross-stat player pairs of the ρ factor`, where `P(var)` is the minimum p in a direction, or `up + down − 1` when both directions are present.
- `pairs_nested`, `pairs_range`, `pairs_same_side`, `pairs_opp_side`, `pairs_unmeasured_line`.
- Advisories added: `nested_redundant_leg`, `moneyline_with_spread_same_game`, `unmeasured_line_pair`, and `gate_cos104_same_side_game_line_stack` (two margin legs in one direction on one game in any period, which the production gate now refuses).
- `rule_blocks` added: `contradictory_pair`.
- `misses` and `unit_misses` are null until every leg is graded.

### 4.4 Wave allocator (stage 6)

Inputs: stage 1 rows for one slate, sport and class; tickets `T`; legs per ticket `L`; `rung_cap` (2, the gate's hard cap); `unit_cap` (none, or 2); mid floor (0.90).

1. Rank each ladder's eligible rungs by mid, highest first, ties by ticker. Rank 1 is the safest rung.
2. **Pool, `switch_player`:** every ladder's safest rung with mid ≥ floor, ordered by mid descending, then by a hash of the ticker, then by ticker. The hash is `h = 7; h = (31·h + code point) mod 1,000,003` over the ticker's characters. It replaces the alphabetical tie-break that CLA-262 found biased toward `KXNBA3PT`.
3. **Deal.** For pool item `j` (from 0) and copy `k` in `0 … rung_cap − 1`: skip if the player is already on `unit_cap` tickets. Otherwise take the tickets that have fewer than `L` legs and no leg on that player, and choose the one with the fewest legs; ties go to the smallest `(i − s0) mod T` with `s0 = (j + k·(1 + ⌊j ÷ T⌋)) mod T`. If no ticket qualifies, the copy is not placed.
4. Tickets may end short. Nothing is filled from a tighter rung.

`drop_rung` is the comparator for replay only: the same deal over a pool that lists every rung of each 90%+ ladder, ladder by ladder in the same order, safest rung first. It is never written to a forward file.

A first draft dealt both copies of a leg to the two emptiest tickets in index order and produced five pairs of identical tickets per wave. The rotating start offset removes that; the replay file has no duplicate ticket.

```python
def wave_alloc(pool, T, L, rung_cap=2, unit_cap=None):
    tickets = [dict(legs=[], units=set()) for _ in range(T)]
    on = Counter()
    for j, c in enumerate(pool):
        for k in range(rung_cap):
            if unit_cap is not None and on[c.unit] >= unit_cap:
                continue
            s0 = (j + k * (1 + j // T)) % T
            ok = [i for i in range(T)
                  if len(tickets[i]["legs"]) < L and c.unit not in tickets[i]["units"]]
            if not ok:
                continue
            i = min(ok, key=lambda i: (len(tickets[i]["legs"]), (i - s0) % T))
            tickets[i]["legs"].append(c); tickets[i]["units"].add(c.unit); on[c.unit] += 1
    return tickets
```

### 4.5 Swap candidates (stage 6b)

`swap_candidates(rows, capped_unit, used_units, exposure)` returns, for the capped player's best eligible side, one row per other player of the same sport and class: that player's best safest rung, ordered by distance in mid rounded to half a cent, then by how many tickets of the wave already hold the player, then by the ticker hash. It never returns the capped player, a player already on the ticket, or a rung of rank above 1. An empty list means the ticket is shortened.

### 4.6 Capacity

For a wave of `T` tickets of `L` legs:

`slots = Σ over players with a 90%+ safest rung of min(T, unit_cap, rung_cap × that player's 90%+ ladders)`; `legs_placed = min(T × L, slots)`.

With `unit_cap = 2` this is CLA-262's `2 × units_90`. With no player cap it is larger, because a player's rebounds and points ceilings are different legs.

---

## 5. Prototype

### 5.1 Stages

| Stage | Input | Output schema | File |
|---|---|---|---|
| 1 `vet` v1.1 | Quote rows `{tk, sd, a, b, size, state}` | Stage 1 row with `unit_family`, `var`, `dir`, `th` | `stage1_vet_v11.jq` |
| 2, 2b, 3, 5 | — | Unchanged from CLA-262; they read the new keys for line classes | `CLA-262_scripts/` |
| 4 `ticket_budget` v1.1 | Ticket legs `{tk, m, s, a[, y]}` | `cla305_ticket_budget_v1_1` | `stage4_ticket_budget_v11.jq` |
| 6 `wave_alloc` | Stage 1 rows | `cla305_wave_alloc_v1`, `cla305_wave_meta_v1` | `stage6_wave_alloc_forward.jq`, `stage6_wave_alloc_replay.jq` |
| 6b `swap_candidates` | Stage 1 rows + capped player | `cla305_swap_candidate_v1` | `stage6b_swap_candidates.jq` |
| Audit | Real ticket legs | Rung tables (section 8.5) | `bt_rung_audit_extract.jq`, `bt_ticket_legs_rung.jq` |

### 5.2 What was executed

| Item | Executed here | Evidence |
|---|---|---|
| Stage 1 v1.1 on 31 fixture quotes | Yes | First 28 rows identical before and after the timed-code fix; three MLB rows in `tests/fixture_expected_vet_v11_timed.jsonl` |
| Stage 4 v1.1 on nine fixture tickets | Yes | `tests/fixture_expected_tickets_v11.jsonl` (F1–F7), `…_timed.jsonl` (F8, F9) |
| Stage 4 v1.1 regression against CLA-262 | Yes | Ticket F1 is CLA-262's six-leg example and returns the same seven values (section 6.2). On 413 real tickets `exp_miss` and `misses` are identical to version 1 on every ticket |
| Stage 6 replay, 36 cells | Yes | `wave_alloc_replay.jsonl`, 5,940 ticket rows |
| Stage 6 forward, Dec 27 | Yes | `shadow_wave_alloc_20261227.jsonl`, 44 rows, ungraded |
| Stage 6b on the fixture | Yes | `tests/fixture_expected_swap_v11.jsonl` |
| Stage 6 forward on the fixture (3 tickets of 2 legs) | Yes, by the forked worker | `tests/fixture_expected_alloc_v11.jsonl` (2 meta rows, 6 ticket rows); matched the worker's hand trace |
| Saved `stage1_vet_v11.jq` and `stage4_ticket_budget_v11.jq` after the late patch | Yes | The forked worker saved both before the timed-code fix and the gate advisory. The main thread patched the two files, then re-entered each patched body inline and re-ran it on the fixtures: the output checksums equal the expected files (31 vet rows, 9 ticket rows) |
| Capacity formula | Yes | Eight of eight totals equal the allocator's placed legs (section 7.7) |
| Python port and its tests | **No** | `python3 -c "print(1)"` was refused at the start of the session and not retried. The port was written by a forked worker against the executed programs; the main thread patched it for the two late changes (timed game codes, the CoS-104 advisory). Its tests assert the `jq` outputs above |

A saved `.jq` file cannot be run from disk in this runner, so each program was pasted inline. The saved files are copies of what ran.

---

## 6. Unit-test examples

### 6.1 Stage 1 v1.1 (executed)

The eighteen CLA-262 quotes keep their class, eligibility, reasons and flags. Rows that change or are new:

| Quote | Unit | Variable | `dir` |
|---|---|---|---:|
| `KXNCAAMBSPREAD-26DEC27DUKEUNC-UNC12` NO | `26DEC27DUKEUNC|margin` (was `…|spread`) | `…|margin|FG` | +1 |
| `KXNCAAMBGAME-26DEC27DUKEUNC-DUKE` YES | same unit | same variable | +1 (nested with the row above: Duke winning implies UNC does not win by 12) |
| `KXNFLGAME-26DEC27BALGB-BAL` YES | `26DEC27BALGB|margin` | `…|margin|FG` | +1 |
| `KXNFLSPREAD-26DEC27BALGB-GB7` NO | same unit | same variable | +1 |
| `KXNFL1HSPREAD-26DEC27BALGB-BAL3` NO | same unit | `…|margin|1H` | −1 |
| `KXNCAAFWINMARGIN-26DEC27TXAMLSU-TXAM14` NO | `26DEC27TXAMLSU|margin` | `…|margin|FG` | −1 |
| `KXNFLTEAMTOTAL-26DEC27BALGB-BAL31` NO and `…-GB28` NO | one unit `26DEC27BALGB|team_total` | two variables (`…|FG|BAL`, `…|FG|GB`) | −1, −1 |
| `KXNFLTOTAL-26DEC27BALGB-58` NO and `…-35` YES | `26DEC27BALGB|game_total` | one variable | −1, +1 (a range) |
| `KXMLBGAME-26JUL041905NYYBOS-NYY` YES | `26JUL041905NYYBOS|margin` | `…|margin|FG` | +1 |
| `KXMLBSPREAD-26JUL041905NYYBOS-BOS3` NO | same unit | same variable | +1 |
| `KXMLBSPREAD-26JUL041905NYYBOS-NYY5` NO | same unit | same variable | −1 |

The three MLB rows carry a time in the game code. Before the fix both teams read as "second-listed", so the NYY moneyline came out −1 and both spread NO legs +1: the nested pair (moneyline with BOS3) would have been scored as a range, and the range pair (BOS3 NO with NYY5 NO) as nested. Real MLB tickers have this form (the example in the gate's code is `KXMLBGAME-26SEP231840MILPHI-MIL`); none of the margin legs with an ask on the 413 priced tickets does, so no number in section 7 moved.

### 6.2 Stage 4 v1.1 (executed; p = ask − 1c)

| Ticket | Legs (ask) | Result |
|---|---|---|
| F1 | CLA-262's six-leg example | `n_units` 3, `n_vars` 4, nested 1, range 1, same-side 1, opposite-side 1, `exp_miss` 0.48, `p_clean_indep` 0.6052, `p_clean_pair` 0.6370, `p_le1_indep` 0.9235, multiple 1.548, block `yes_prop_without_prot`. Identical to CLA-262 section 5.2 |
| F2 | BAL moneyline YES (0.85), GB7 spread NO (0.90), total 58 NO (0.94), total 35 YES (0.93) | 2 units, 2 variables; nested 1, range 1; `p_clean_pair` = 0.84 × (0.93 + 0.92 − 1) = 0.7140 against 0.6396 independent; advisories include `moneyline_with_spread_same_game` and `gate_cos104_same_side_game_line_stack` |
| F3 | Team totals BAL31 NO (0.91), GB28 NO (0.92) | 1 unit, 2 variables, `pairs_unmeasured_line` 1, `p_clean_pair` = independent 0.8190 |
| F4 | BAL moneyline YES (0.85), BAL21 spread NO (0.95) | A range: 0.84 + 0.94 − 1 = 0.7800 |
| F5 | BAL14 spread NO (0.90), GB7 spread NO (0.90) | A range: both cannot miss; 0.7800 against 0.7921 independent |
| F6 | BAL moneyline YES, first-half BAL3 spread NO | Two variables; unmeasured; 0.7308 |
| F7 | Same player, points YES 25+ at 0.40 and points NO 20+ at 0.50 | `contradictory_pair`; `p_clean_pair` 0 |
| F8 | NYY moneyline YES (0.86), BOS3 spread NO (0.90), timed game code | Nested: 0.8500; gate advisory raised |
| F9 | NYY moneyline YES (0.86), NYY5 spread NO (0.93), timed game code | A range: 0.85 + 0.92 − 1 = 0.7700 |

### 6.3 Stage 6b (executed)

Capped player `26DEC26DETCHI|DETATHOMPSON9` (best mid 0.975) on the CLA-262 fixture: rank 1 `KXNBAAST-26DEC26PHXDAL-PHXDBOOKER1-10` NO (mid 0.945, distance 0.03); rank 2 `KXNBAPTS-26DEC26PHXDAL-DALKTHOMPSON31-25` NO (0.92, 0.055). The capped player's own rebounds 8+ and points 20+ rungs are not offered, and `CHITJONES30` is absent because its quote is wider than 4c.

### 6.4 Properties asserted in the test file

No two tickets of an allocation are identical; no ticket holds two legs of one player; no leg is on more than `rung_cap` tickets; with `unit_cap = 2` no player is on more than two; `switch_player` never emits a rung of rank above 1; golden values from section 7.6.

---

## 7. Backtests

Standard errors are clustered by slate date. "Points" are percentage points. No parameter in this section was fitted, so every table is a replay of fixed rules on Dec 3–26 (or earlier) data, not an in-sample fit. Splits by period are given where the sample allows.

### 7.1 The margin unit

NCAAB eligible graded sides in the spread and moneyline families, one best side per unit and slate:

| Keying | Units | Misses | Expected | z |
|---|---:|---:|---:|---:|
| Version 1, per class | 1,074 | 65 | 62.6 | +0.32 |
| Version 1, per family (`spread`, `moneyline`) | 867 | 51 | 46.7 | +0.67 |
| Version 1.1, `margin` | 688 | 33 | 28.5 | +0.87 |

179 games had a best side in both families. Both missed in 3, against 0.70 expected if they were independent.

Distinct units over all eligible sides on the panel:

| Sport | Slates | Sum of class rows (v1) | Distinct v1 units | Distinct v1.1 units |
|---|---:|---:|---:|---:|
| NBA | 18 | 1,555 | 1,555 | 1,555 |
| NHL | 15 | 1,626 | 1,626 | 1,626 |
| NCAAB | 20 | 2,352 | 1,532 | 1,353 |
| NFL | 1 | 8 | 5 | 4 |

Class rows must not be summed across classes: a game total NO and a game total YES are one unit, and so are a moneyline and a spread. For NCAAB the sum overstates capacity by 74%.

### 7.2 The pair identities

NCAAB lines, every pair of eligible graded sides on one game and one variable (full-game total, or full-game margin). 23,259 pairs.

| Families | Kind | Pairs | Both hit | Exact | If independent | Both missed | Exact | If independent |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Total, total | range | 7,247 | 5,556 | 5,566.8 | 5,664.3 | 0 | 0 | 97.5 |
| Total, total | nested | 6,190 | 5,318 | 5,292.3 | 4,860.5 | 494 | 509.7 | 78.0 |
| Moneyline, spread | range | 524 | 442 | 428.8 | 433.1 | 0 | 0 | 4.3 |
| Moneyline, spread | nested | 478 | 423 | 420.1 | 394.1 | 29 | 30.3 | 4.3 |
| Spread, spread | range | 5,031 | 4,178 | 4,140.6 | 4,180.3 | 0 | 0 | 39.7 |
| Spread, spread | nested | 3,789 | 3,333 | 3,310.8 | 3,144.6 | 178 | 193.0 | 26.8 |

- **Range:** 0 double-misses in 12,802 pairs, where independence predicts 141.6.
- **Nested:** 701 double-misses against 733.0 exact and 109.0 under independence. Both-hit counts are within 0.7% of `min(p)`.
- The moneyline-with-spread nested row is the mechanism behind CLA-262's "11 against 1.7".

Pairs within a game share outcomes, so no standard error is attached. The test is for violations of an identity, and there are none. "Exact" is computed from mids and inherits their error.

On real tickets (margin legs with an ask, 209 tickets): 37 ticket-games held two or more margin legs. In the 16 where all legs pointed one way, 12 had all legs hit and 4 had all miss; none split. In the 21 with opposing directions, no pair missed together.

### 7.3 Ticket budget, version 1.1 against version 1

413 real tickets with every leg priced and graded.

| Quantity | Version 1 | Version 1.1 |
|---|---:|---:|
| Units, summed over tickets | 13,094 | 13,079 (11 tickets change) |
| Same-ladder or nested legs | 56 | 56 (on 2 tickets) |
| `range` pairs | 99 | 16 |
| Same-side pairs / opposite-side pairs | 1,487 / 295 | 1,469 / 283 |
| Line pairs with no measured dependence | — | 128, on 32 tickets |
| Tickets with a moneyline and a spread on one game | — | 10 ($23.43 staked; 3 from Dec 21 on) |
| Tickets with a same-direction game-line stack (CoS-104) | — | 5 ($7.18; Nov 3, Nov 11, Dec 23) |
| `contradictory_pair` | — | 0 |
| `exp_miss`, `misses` | — | identical on all 413 |
| Sum of clean forecasts (7 tickets were clean) | 12.65 | 12.70 (independent 12.62) |
| Brier on clean | 0.01573 | 0.01574 (independent 0.01572; product of asks 0.01630) |

The gate row counts a ticket when any two of its margin legs on one game point the same way, including games that also hold an opposing leg; the 16 all-one-way ticket-games of section 7.2 sit on 2 of those 5 tickets.

`p_clean_pair` changes on 40 tickets. With seven clean tickets no pair model can be told from independence. The corrected arithmetic matters for single tickets such as F2 (0.714 against 0.640), not for the historical average.

### 7.4 Real tickets: tighter rungs across one slate's tickets

A ladder here is slate + game + series (with `PROT` folded) + player or team + side. For NO legs the higher threshold is the safer rung; for YES legs the lower one. 8,505 ladders carried a rung; 900 had two or more rungs in play across the slate's tickets.

| Class | Ladders with 2+ rungs | Slates | Safest rung: hit / ask | Tighter rungs: hit / ask | Paired difference (SE) | Ticket-legs on tighter rungs | Lost ticket-legs |
|---|---:|---:|---|---|---:|---:|---:|
| Player NO ceiling | 260 | 19 | 95.4% / 91.9c | 79.5% / 80.3c | +16.0 (2.7) | 444 | 78 |
| Player YES floor | 215 | 18 | 89.3% / 90.1c | 69.0% / 75.1c | +20.9 (2.7) | 338 | 58 |
| Line NO | 201 | 19 | 87.6% / 89.2c | 78.4% / 83.2c | +11.6 (2.3) | 460 | 38 |
| Line YES | 224 | 27 | 80.8% / 86.2c | 72.7% / 77.7c | +9.6 (2.2) | 484 | 38 |
| **All** | 900 | 39 | 88.6% / 89.5c | 74.9% / 79.2c | **+14.6 (1.35)** | 1,726 | 212 |
| Dec 3–26 | 521 | 15 | 91.4% / 91.2c | 77.4% / 82.3c | +14.6 (1.7) | 1,069 | 134 |
| Dec 21–26 | 292 | 5 | 92.5% / 92.2c | 80.1% / 83.7c | +13.0 (2.3) | 530 | 57 |

"Paired difference" is the mean over ladders of the safest rung's outcome minus the mean outcome of that ladder's tighter rungs. Hit rates are over distinct rungs. A "lost ticket-leg" is a ticket holding a tighter rung that missed while the ladder's safest rung hit.

- On the 744 ladders with an ask on every rung, the safest rung hit 0.3 points over its ask and the tighter rungs 2.9 points under theirs.
- December by class: player NO +17.0 (SE 4.0, 174 ladders), player YES +17.8 (2.7, 107), line NO +12.5 (2.4, 155), line YES +9.8 (4.1, 85).
- In 505 of the 900 ladders the safest rung in play was on one ticket only. Most rung-dropping on history was a multiple choice across a 50x–1000x ladder of tickets, not a response to a cap.
- A tighter rung never hit when the safer rung missed (0 of 640 at wave level), so a tighter rung adds no diversification, as CLA-262 noted.

Copies of one leg across a slate, Dec 3–26: 5,271 distinct legs, 1,209 on three or more tickets, 308 on six or more, largest 22. Ticket-legs beyond the second copy: 1,014 of 3,079 (Dec 3–14), 193 of 1,842 (Dec 15–20), 2,061 of 5,774 (Dec 21–26).

### 7.5 Real waves and the ticket-level counterfactual

Tickets placed within ten minutes of each other were chained into waves: 241 waves, 111 of one ticket, largest 18. This clustering is mine; the placer's own wave boundary is not recorded.

- 12,009 wave-ladders; 441 with two or more rungs inside one wave (55 waves). In 82 of the 441 the safest rung was on two or more tickets of the wave, which is the standing rule's literal case.
- 640 ticket-legs sat on a tighter rung: hit 78.3% at an 80.6c ask. The safest rung used in the same wave hit 88.0% at 89.3c. 62 ticket-legs were lost.

| Tighter-rung ticket-legs | n | Hit / ask | Wave's safest rung: hit / ask | Lost |
|---|---:|---|---|---:|
| Safest rung on 2+ tickets (cap-bound) | 200 | 84.0% / 83.9c | 90.0% / 91.4c | 12 |
| Safest rung on 1 ticket | 440 | 75.7% / 78.9c | 87.1% / 88.2c | 50 |
| Player NO ceiling | 142 | 79.6% / 79.9c | 96.5% / 91.5c | 24 |
| Player YES floor | 61 | 75.4% / 72.7c | 91.8% / 89.2c | 10 |
| Line NO | 225 | 78.7% / 84.6c | 84.9% / 89.5c | 14 |
| Line YES | 212 | 77.8% / 78.7c | 84.4% / 87.7c | 14 |
| Before Dec 3 | 250 | 76.8% / 76.3c | 85.6% / 86.8c | 22 |
| Dec 3–14 | 195 | 79.0% / 84.5c | 88.7% / 91.4c | 19 |
| Dec 15–20 | 29 | 55.2% / 71.6c | 72.4% / 78.4c | 5 |
| Dec 21–26 | 166 | 83.7% / 82.9c | 93.4% / 91.4c | 16 |

**Counterfactual.** Give every tighter-rung leg the outcome of the safest rung used in its wave. That outcome stands in for "another player at the safer price", which CLA-262 measured at the same hit rate as the capped rung.

| Tickets holding a tighter rung | Tickets | Staked | Misses, actual → counterfactual | Tickets improved | At most one miss | Clean |
|---|---:|---:|---|---:|---|---|
| All | 145 of 561 | $221.97 | 818 → 756 | 45 | 6 → 10 | 0 → 0 |
| Before Dec 3 | 47 of 284 | $60.88 | 242 → 220 | 17 | 3 → 5 | 0 → 0 |
| Dec 3–14 | 50 of 87 | $56.09 | 293 → 274 | 15 | 2 → 3 | 0 → 0 |
| Dec 15–20 | 10 of 59 | $21.07 | 79 → 74 | 2 | 0 → 0 | 0 → 0 |
| Dec 21–26 | 38 of 131 | $83.93 | 204 → 188 | 11 | 1 → 2 | 0 → 0 |

The leg effect is real and the ticket effect on history is nil, because these tickets averaged 5.6 misses. CLA-262 found 81% of dollars on tickets budgeted above 3.0 misses. Section 7.6 asks what the rule does on tickets small enough to survive.

**Leg copies inside a wave.** Legs on three or more tickets of one wave: 221 of 5,936 before Dec 3 (largest 4), 270 of 1,880 in Dec 3–14 (largest 11), 45 of 1,621 in Dec 15–20, 526 of 3,886 in Dec 21–26 (largest 6; 803 of 5,882 ticket-legs beyond the second copy). Under my ten-minute clustering this is not evidence that the gate's cap failed: several placer calls can fall in one cluster, and the cap's history was not traced.

### 7.6 Wave allocator replay

Panel: NBA and NHL `PROP_CEILING_NO` sides, eligible and graded, Dec 3–26. Shapes fixed in advance: 10 tickets of 10 legs and 10 tickets of 20 legs; cap two tickets per leg; floor 0.90 on the safest rung's mid. Three policies, three tie-break orders, two sports: 36 cells. The reporting cell fixed in advance is NBA, 10 × 10, hash order.

**NBA, 10 tickets × 10 legs, 18 slates, 180 tickets.**

| Policy | Order | Legs | Tighter rungs | Mean mid | Hit | Hit − mid (SE) | Misses per ticket: expected / actual | Clean (predicted) | At most one miss | Posted multiple | Return per $1 |
|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|
| `drop_rung` | hash | 1,762 | 799 | 91.0% | 89.2% | −1.7 (0.8) | 0.89 / 1.06 | 51 (71.4) | 125 | 2.43 | 0.67 |
| | ticker | 1,762 | 801 | 91.0% | 90.1% | −0.9 (0.9) | 0.88 / 0.97 | 69 (71.8) | 133 | 2.41 | 0.87 |
| | ticker, reversed | 1,762 | 796 | 90.9% | 89.4% | −1.5 (1.0) | 0.89 / 1.04 | 58 (71.0) | 126 | 2.43 | 0.77 |
| `switch_player` | hash | 1,740 | 0 | 95.2% | 95.5% | +0.2 (0.7) | 0.46 / 0.44 | 113 (113.0) | 168 | 1.48 | 0.91 |
| | ticker | 1,740 | 0 | 95.2% | 95.5% | +0.2 (0.7) | 0.46 / 0.44 | 115 (113.0) | 166 | 1.48 | 0.94 |
| | ticker, reversed | 1,739 | 0 | 95.2% | 95.1% | −0.1 (0.8) | 0.46 / 0.47 | 112 (113.0) | 164 | 1.48 | 0.91 |
| `switch_player`, player cap 2 | hash | 1,490 | 0 | 95.4% | 95.4% | 0.0 (0.9) | 0.38 / 0.38 | 122 (122.4) | 170 | 1.37 | 0.93 |
| | ticker | 1,490 | 0 | 95.4% | 95.6% | +0.2 (0.9) | 0.38 / 0.37 | 127 (122.4) | 168 | 1.37 | 0.97 |
| | ticker, reversed | 1,490 | 0 | 95.4% | 95.2% | −0.2 (1.0) | 0.38 / 0.40 | 125 (122.4) | 167 | 1.37 | 0.95 |

"Predicted" clean is the sum of each ticket's product of mids. "Return per $1" pays the product of 1 ÷ ask when every leg hits and nothing otherwise; CLA-311 found that tickets under 25x fill at about the product of asks, so at these multiples it is close to a gross fill figure before fees.

Distinct legs, hash order: `switch_player` 871 legs, hit 95.4% against a 95.2% mid, Brier at the mid 0.0438 (0.0439 at the ask). `drop_rung` 884 legs, 89.3% against 91.0%, Brier 0.0922; its 400 tighter rungs hit 83.3% against an 85.0% mid and its safest rungs 94.2% against 95.9%. Player cap: 745 legs, 95.4% against 95.4%, Brier 0.0436.

**Paired by slate, `switch_player` minus `drop_rung`.**

| Cell | Leg hit rate | Clean-ticket rate | At most one miss | Slates up / down | First half / second half (clean) |
|---|---:|---:|---:|---|---|
| NBA 10 × 10, hash | +6.3 (0.7) | **+34.4 (4.8)** | +23.9 (4.4) | 17 / 0 | +29.0 (5.7) / +41.3 (7.9) |
| NBA 10 × 10, ticker | +5.4 (0.8) | +25.6 (4.0) | +18.3 (3.8) | 17 / 0 | +22.0 (4.4) / +30.0 (7.1) |
| NBA 10 × 10, ticker reversed | +5.8 (0.9) | +30.0 (3.6) | +21.1 (5.6) | 17 / 0 | +29.0 (4.8) / +31.3 (5.8) |
| NBA 10 × 20, hash | +4.4 (0.7) | +22.8 (4.6) | +36.7 (5.6) | 16 / 1 | +22.0 (4.4) / +23.8 (9.3) |
| NHL 10 × 10, hash | +1.5 (0.8) | +4.7 (3.1) | +5.3 (2.4) | 3 / 1 | +1.0 (2.3) / +12.0 (7.4) |
| NHL 10 × 20, hash | +1.4 (0.8) | +4.7 (2.7) | +6.0 (3.6) | 4 / 1 | +2.0 (2.5) / +10.0 (6.3) |

Dec 26 alone, NBA 10 × 10, hash: switching 94 of 100 legs, 6 clean, 8 with at most one miss; rung-dropping 90, 2 and 8.

Reading the table:

- **The mids predict most of the gap.** Predicted clean tickets are 113.0 against 71.4. The observed gap is wider (113 against 51) under the hash order and close to predicted under the plain ticker order (115 against 69). Rung-dropping's shortfall against its own mids is therefore not established; the gap between the policies is.
- **NHL shows little** because NHL ladders rarely have a second rung in the band (92 tighter legs of 994). The rule has little to bite on.
- **The player cap adds nothing beyond its shorter tickets.** It placed 250 fewer legs; predicted clean rises from 113.0 to 122.4 and observed from 113 to 122. Paired difference +5.0 points (SE 3.6).
- **Twenty-leg tickets:** `switch_player` 2,956 legs, hit 94.4% against 94.6%, 68 clean (74.0 predicted), 137 with at most one miss, return $0.80. `drop_rung` 3,287 legs, 90.0% against 90.7%, 27 clean (32.2), 71, return $0.73. Player cap: 2,276 legs, 98 clean (95.2), 157, return $0.92.

**Concentration inside a wave (hash order).**

| Cell | Policy | Tickets with 2+ misses | Worst player's miss: mean share of tickets touched | Slates where it touched half or more | Median players used | Mean of the most tickets on one player |
|---|---|---:|---:|---:|---:|---:|
| NBA 10 × 10 | `drop_rung` | 55 of 180 | 43% | 4 of 18 | 23 | 8.3 |
| | `switch_player` | 12 | 21% | 0 | 36 | 5.9 |
| | player cap 2 | 10 | 14% | 0 | 50 | 2.0 |
| NBA 10 × 20 | `drop_rung` | 109 | 47% | 6 | 40 | 9.6 |
| | `switch_player` | 43 | 26% | 0 | 61 | 7.3 |
| | player cap 2 | 23 | 17% | 0 | 67 | 2.0 |
| NHL 10 × 10 | `drop_rung` | 22 of 150 | 21% | 0 of 15 | 27 | 3.7 |
| | `switch_player` | 14 | 17% | 0 | 34 | 2.0 |

CLA-298 found one player's miss on at least half of the slate's stake on 10 of 16 real slates. With no player cap `switch_player` still puts one player on about six of ten tickets through different stats.

### 7.7 Capacity, and protected floors at 96c+

Formula of section 4.6 against legs placed by the allocator:

| Sport, shape | `switch_player`: formula = placed | Player cap 2: formula = placed | Slates that fit: no player cap / cap 2 |
|---|---:|---:|---|
| NBA 10 × 10 | 1,740 = 1,740 | 1,490 = 1,490 | 17 of 18 / 10 of 18 |
| NBA 10 × 20 | 2,956 = 2,956 | 2,276 = 2,276 | 10 of 18 / 5 of 18 |
| NHL 10 × 10 | 964 = 964 | 964 = 964 | 5 of 15 / 5 of 15 |
| NHL 10 × 20 | 1,120 = 1,120 | 1,120 = 1,120 | 1 of 15 / 1 of 15 |

Players with a 90%+ safest rung per slate (graded sides): NBA 12 / 67 / 156 (minimum / median / maximum), NHL 9 / 34 / 163. CLA-262's `wave_slots_cap2_units_90` equals the player-cap-2 column and is the conservative figure.

**Protected floors.** `*PROT` YES legs in the pool generated at 1:52 PM PT on Dec 27 (361 rows; quotes only, no outcomes):

| Ask band | Legs | Players | Games | Mean ask | Mean width | Wider than 4c |
|---|---:|---:|---:|---:|---:|---:|
| 96c and above | 45 (41 NBA, 4 NFL) | 42 | 15 | 97.3c | 3.7c | 9 |
| 90c to under 96c | 151 (127 NBA, 24 NFL) | 103 | 16 | 92.4c | 3.3c | 19 |
| Under 90c | 165 (140 NBA, 25 NFL) | 113 | 16 | 84.8c | 3.3c | 21 |

At two tickets per leg the 96c+ band supplies 84 placements, or 68 if the 4c width cap applies (36 legs on 34 players). Ten tickets can each hold six to eight such floors. One snapshot; the pool mixes 43 rows already in play with 428 before tip, not separated by band here. Evidence on the hit rate of 96c+ floors is unchanged from earlier briefs (92 of 92 in CLA-262; 93 of 93 in CLA-297) and was not re-derived.

### 7.8 Dabble 16-leg slips

Nothing in stage 5 changes. Two descriptive splits on the 54 graded slips of CLA-262:

| Split | Slips | Expected misses | Realised | Slips with 13+ hits (forecast) |
|---|---:|---:|---:|---|
| 16 distinct players | 53 | 5.81 | 5.55 | 14 (9.0) |
| A player used twice | 1 | 6.92 | 4 | 0 (0.04) |
| Most legs from one game ≤ 3 | 31 | 5.52 | 5.03 | 10 (6.5) |
| Most legs from one game ≥ 4 | 23 | 6.24 | 6.17 | 4 (2.5) |

The one-leg-per-player rule is already met on 53 of 54 slips. Slips with four or more legs from one game missed 0.07 fewer legs than expected and the others 0.49 fewer: no sign that game concentration adds misses beyond the leg probabilities, in line with CLA-298's per-event cap result. If a slip does hold two legs on one player's stat, the section 4.2 arithmetic applies to it unchanged.

### 7.9 Dec 27 forward seed (ungraded, sealed)

Quotes logged 6:08–8:13 AM PT, before tip. `shadow_wave_alloc_20261227.jsonl`: 4 meta rows and 40 ticket rows.

| Sport | Policy | Safest rungs at 90%+ | Players | Slots | Legs placed of 100 | Players used | Most tickets on one player | Expected clean tickets | Expected leg misses | Tighter rungs not offered |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | `switch_player` | 173 | 103 | 346 | 100 | 43 | 4 | 6.27 | 4.55 | 81 |
| NBA | player cap 2 | 173 | 103 | 206 | 100 | 50 | 2 | 6.19 | 4.68 | 81 |
| NHL | either | 22 | 22 | 44 | 44 | 22 | 2 | 7.05 | 3.36 | 2 |

The NHL wave is 56 legs short and its ten tickets hold four or five legs each. These rows wait for the holdout to be opened. They draw on the same morning quotes as CLA-262's seed, so the two are one forward day, not two.

---

## 8. Shadow-output schemas

JSON Lines. New field names are final for `v1.1`.

### 8.1 Stage 1 row, version 1.1 — read by every later stage

CLA-262's stage 1 fields, plus:

| Field | Type | Meaning |
|---|---|---|
| `v` | string | `"1.1"` |
| `unit_family` | string | `player`, `margin`, `game_total`, `team_total`, `other` |
| `unit` | string | Section 4.1 (changed for margin lines) |
| `var` | string | Variable key |
| `dir` | +1 or −1 | Direction on the variable |
| `th` | number or null | Threshold |

`cla262_booster_leg_v1` and `cla262_booster_counts_v1` keep their fields. For a class total across a slate, count distinct `unit`, never the sum of class rows (section 7.1).

### 8.2 `cla305_ticket_budget_v1_1` — read by the pre-bet audit

| Field | Type | Meaning |
|---|---|---|
| `ticket`, `ticket_tag`, `slate_date`, `stake_usd` | string, string, string, float | Identity and stake in dollars |
| `n_legs`, `n_units`, `n_vars`, `n_games` | int | Legs, units, variables, games |
| `n_band_80_98`, `n_95_plus`, `n_prot_yes`, `n_prot_floor_below_96c` | int | As in version 1 |
| `p_source` | string | `ask_minus_1c`, or `mid` when bids are supplied (port only) |
| `exp_miss`, `exp_miss_ask` | float | Expected misses |
| `p_clean_indep`, `p_le1_indep`, `p_clean_pair`, `p_clean_ask` | float | Section 4.3 |
| `pairs_nested`, `pairs_range`, `pairs_same_side`, `pairs_opp_side`, `pairs_unmeasured_line` | int | Section 4.2 |
| `max_same_side_legs_on_unit` | int | Largest same-direction stack on one player |
| `posted_mult_at_ask` | float | 1 ÷ Π ask |
| `advisories` | list | `exp_miss_gt_1.68`, `exp_miss_gt_3`, `range_pair`, `nested_redundant_leg`, `yes_floor_with_no_ceiling_same_player`, `same_side_stack_ge_3`, `moneyline_with_spread_same_game`, `gate_cos104_same_side_game_line_stack`, `unmeasured_line_pair`, `prot_floor_below_96c` |
| `rule_blocks` | list | `yes_prop_without_prot`, `non_core_sport`, `prot_no_twin`, `contradictory_pair` |
| `misses`, `unit_misses` | int or null | Filled when every leg is graded |

### 8.3 `cla305_wave_alloc_v1` and `cla305_wave_meta_v1` — read by the parlay builder

Ticket row: `schema`, `asof`, `slate`, `sport`, `cls`, `policy`, `tie_break`, `ticket_ix`, `n_legs`, `short_legs`, `exp_miss`, `p_clean_indep`, `p_le1_indep`, `posted_mult_at_ask`, `n_tighter_rungs` (always 0 in a forward file), `legs` (list of `ticker`, `unit_key`, `ladder_key`, `rung_rank`, `p_count`, `ask`), `misses` (null until graded).

Meta row, one per slate, sport, class and policy: `T`, `L`, `rung_cap`, `unit_cap`, `slots_needed`, `safest_rungs_90`, `units_90`, `slots_rung_cap` (2 × safest rungs), `slots_unit_cap` (the section 4.6 sum), `legs_placed`, `short_legs`, `fits`, `units_used`, `max_tickets_per_unit`, `tighter_rungs_used`, `tighter_rungs_not_offered`, `exp_clean_tickets`, `exp_miss_total`, `graded`.

Sample meta row from today's file (the two expected values are rounded here; the file holds full precision):

```json
{"schema":"cla305_wave_meta_v1","asof":"2026-12-27T08:13:11-08:00","slate":"2026-12-27","sport":"nba","cls":"PROP_CEILING_NO","policy":"switch_player_unit_cap2","tie_break":"hash","T":10,"L":10,"rung_cap":2,"unit_cap":2,"slots_needed":100,"safest_rungs_90":173,"units_90":103,"slots_rung_cap":346,"slots_unit_cap":206,"legs_placed":100,"short_legs":0,"fits":true,"units_used":50,"max_tickets_per_unit":2,"tighter_rungs_used":0,"tighter_rungs_not_offered":81,"exp_clean_tickets":6.19,"exp_miss_total":4.68,"graded":false}
```

The replay file `wave_alloc_replay.jsonl` uses a compact form of the ticket row (`d`, `sport`, `pol`, `tb`, `T`, `L`, `ix`, `n`, `em`, `miss`, `tight`, `mult`, `pc`, `legs` with `tk`, `u`, `rr`, `p`, `a`, `y`).

### 8.4 `cla305_swap_candidate_v1` — read by the parlay builder

`capped_unit`, `capped_best_mid`, `rank`, `ticker`, `side`, `unit_key`, `ladder_key`, `mid`, `ask`, `mid_distance`, `unit_tickets_in_wave`, `rung_rank` (always 1).

### 8.5 Rung audit rows — read by the pre-bet audit and the post-mortem

`ticket_legs_rung.jsonl`, one row per ticket-leg: `tk` (ticket), `ld` (slate), `wv` (wave number), `stake`, `m` (ticker), `s`, `a`, `y`, `sp`, `prot`, `prop`, `th`, `lad` (ladder inside the wave), `rr` (rank among the rungs the wave used, 1 = safest), `nr` (rungs used), `th_safe`, `y_safe`, `a_safe`, `n_safe` (tickets of the wave on the safest rung).

`wave_rung_audit.jsonl`, one row per slate-ladder: `ld`, `lad`, `unit`, `sp`, `s`, `prop`, `bser`, `n_rungs`, `tickets`, `safe` and `tight[]` (each `th`, `n` tickets, `y`, `a`, `stake`, `prot`).

Pre-bet form, for a planned wave before any outcome exists: the same grouping gives `rr`, `nr` and `n_safe`. The audit prints `tighter_rung_in_wave` for every leg with `rr > 1`, and `leg_copies_over_cap` when a leg is on more than two tickets.

### 8.6 Dabble 16-leg builder

`cla262_dabble16_budget_v1`, unchanged.

---

## 9. How each consumer reads the output

| Consumer | Reads | Uses it for |
|---|---|---|
| Parlay builder | `cla305_wave_meta_v1` | Check `fits` before building a wave. If false, cut tickets or legs to `legs_placed`; never fill from a tighter rung |
| | `cla305_wave_alloc_v1` | A proposed deal of safest rungs across tickets, one leg per player per ticket |
| | `cla305_swap_candidate_v1` | When the gate reports a rung at its cap, take rank 1 |
| Pre-bet audit | `cla305_ticket_budget_v1_1` | `rule_blocks`, then advisories, `exp_miss`, `p_le1_indep`, `p_clean_pair`, `stake_usd` |
| | Rung audit, pre-bet form | `tighter_rung_in_wave`, `leg_copies_over_cap`, the wave's worst player share |
| Dabble 16-leg builder | `cla262_dabble16_budget_v1` | Unchanged |
| Post-mortem | `ticket_legs_rung.jsonl` after grading | Lost ticket-legs and the counterfactual of section 7.5; unit z-tests from CLA-262 |

Attachment points, read and not edited (state at about 2:50 PM PT, Dec 27):

- `research/live_snipe/preplacement_gate.py:96` — `HARD_MAX_WAVE_EXPOSURE_PER_LEG = 2`; `validate_wave_exposure` at line 680, effective cap at line 704. The file is 4,219 lines (4,060 when CLA-262 read it this morning; other agents edited it in between).
- `research/live_snipe/preplacement_gate.py:2017-2166` — CoS-104, `validate_same_side_game_line_stacking`: an unconditional block on two or more GAME or SPREAD legs backing the same team direction in one game, across periods, failing closed on tickers it cannot parse. Version 1.1's nested margin pair is the full-game case of this. The gate treats period lines as the same game; version 1.1 labels a cross-period pair `unmeasured_line_pair` and raises the gate advisory.
- `scripts/place_combo.py` 2,767 lines, `research/preflight/prebet_audit.py` 1,567, `research/live_snipe/fast_parlay_placer.py` 1,116. Sized, not opened.

The module holds no state, opens no connection and does not depend on the gate.

---

## 10. Promotion criteria

Nothing here is proposed for live tickets. Research promotion needs a forward cluster-robust t of 3.0 or more, an entry in the multiple-testing ledger, a paper test, and Blaine's approval.

| Output | To shadow logging | To the audit display or builder input | To an enforced rule |
|---|---|---|---|
| Stage 1 v1.1 keys | **Ready.** Fixtures pass in `jq` | After the Python tests have run once and match the fixtures | Not a rule |
| Ticket budget v1.1 | **Ready** | CLA-214's bar, unchanged: 100 forward tickets on 15 slates with true mids, each fifth of `p_le1_indep` within 5 points | Not proposed. Today it does not beat independence (0.01574 against 0.01572) |
| `contradictory_pair` | **Ready** | Arithmetic; display at once | Reasonable as a block: the two legs cannot both hit. Owner decision |
| `gate_cos104_…` advisory | **Ready** | Display only; the gate already enforces it | Already enforced in production |
| Wave allocator, `switch_player` | **Ready.** Today's file is written | Ten further graded slates on which (a) the replayed clean-rate gap over `drop_rung` stays at +15 points or more, (b) clean tickets fall within 2 SE of predicted, (c) the capacity formula equals legs placed, and (d) the pool comes from one build-time snapshot, not last quotes | The standing rule already binds. Promotion means the builder takes its deal from this stage |
| Player cap 2 | Logged as a second policy | Show `max_tickets_per_unit` and the worst-player share beside every wave | Not proposed: its gain is what fewer legs predict, and it fits only 10 of 18 NBA slates at 10 × 10 |
| Swap candidates | **Ready** | With the allocator | With the allocator |
| Rung audit flags | **Ready** | Display at once: they restate a standing rule | The safest-rung rule is already standing. A hard block on `tighter_rung_in_wave` would need the placer's own wave boundary |
| `*PROT` floor capacity at 96c+ | Logged from each pool | 10 pools on 10 slates with the count of players at 96c+ and within 4c | CLA-262's floor-minimum test is unchanged and still short of its bar |
| Dabble budget | Unchanged | Unchanged | Unchanged |

---

## 11. Verdicts against the brief's priorities

| Priority | Finding | Action |
|---|---|---|
| Winning each 90%+ leg | Safest rungs chosen by the allocator hit 95.4% against a 95.2% mid (871 legs, Brier 0.0438). Tighter rungs hit 83.3% against 85.0% | Safest rung only; order by mid |
| Protected star floors | Real waves that used a higher floor on the same player hit 69.0% against 89.3% for the lower floor (215 ladders). 42 players had a floor at 96c+ in today's pool | Same rule for floors: lowest floor only, switch players at the cap; log the 96c+ count from every pool |
| Right-tail breakouts (NO ceilings) | Real tickets: tighter ceiling 79.5% against 95.4% for the safest (260 ladders). Replay: +34.4 points of clean-ticket rate for switching | Allocator default `switch_player` |
| Independent tail totals and spreads | Moneyline and spread are one unit; opposite-direction pairs never both miss (0 of 12,802); a total and a margin leg stay independent | Version 1.1 keys and pair arithmetic; never stack one direction (now also a gate block) |
| Dabble 16-leg accuracy | 53 of 54 slips already use 16 distinct players; game concentration adds no measurable misses | No change |
| Combo multiplier efficiency | Switching posts 1.48x on ten legs against 2.43x for rung-dropping, and returns $0.91 against $0.67 per $1 at posted asks. Neither reaches $1 | Report `posted_mult_at_ask` beside `p_clean_pair`; do not chase the tighter rung's multiple |
| Pre-bet and post-mortem audit | 145 real tickets held a tighter rung; the leg cost is 62 lost ticket-legs, the ticket cost on history is nil because those tickets carried 5.6 misses | Add `tighter_rung_in_wave`, `leg_copies_over_cap` and the lost-leg table |

---

## 12. Not verified, and limits

- **Python was not executed.** The `jq` stages are the executed prototype. The port and its tests are unrun; the two late changes (timed game codes; the CoS-104 advisory) were patched into the port by hand after the forked worker finished. First step for whoever picks this up: `python3 cla305_booster_counts_v11.py --selftest`.
- **The replay is a builder simulation, not a record of bets.** Its tickets are single-sport, single-class, equal-length. Real waves mix classes and ladder the multiples.
- **Last quote, not one build time.** Each replayed leg uses its last quote before its own tip. CLA-298 found the Brier at one build time equal to the last-quote Brier (0.0660) on NO ceilings, so the bias should be small; it was not re-tested here.
- **Graded sides only** entered the replay pool.
- **Return per $1** uses the product of posted asks, with no fee and no RFQ haircut.
- **The tie-break matters for rung-dropping** (51 to 69 clean tickets) and little for switching (112 to 115). Conclusions rest on the gap, which holds under all three orders.
- **Waves on real tickets are my ten-minute clusters.** The cap-bound split and the copies-over-cap counts depend on that.
- **The ticket-level counterfactual** uses the wave's safest rung on the same player as a stand-in for another player at that price.
- **3,512 older ticket legs have no ask.** Ask averages in 7.4 and 7.5 are over legs that have one.
- **Pair identities are tested on NCAAB only.** NBA, NHL, NFL, NCAAF and MLB lines have no quoted sides on disk. The identities are arithmetic and do not depend on the sport, but the parse does: 5 real tickets and 37 ticket-games of margin legs are the only non-NCAAB check.
- **Direction parse.** It matches the token's team letters against the start of the matchup. If one team's code is a prefix of the other's the split is ambiguous; the gate resolves that from `away_team` and `home_team`, and version 1.1 does not. Adopt the gate's `_cos104_parse` when this is ported next to production code.
- **The gate advisory is wider than the gate.** It counts any two margin-family legs in one direction, including RACE and WINMARGIN series; CoS-104 covers GAME and SPREAD series only. It is a display line, not a copy of the production check.
- **Desk-check items from the forked worker, none fixed here.** (1) Stage 6b takes the capped unit's sport and class from that unit's best-mid row across every class, so a unit with eligible rows in two classes can be offered substitutes from the wrong class; the fixture does not exercise this. (2) `tighter_rungs_not_offered` counts every eligible rung of rank two or more on the slate, including ladders whose safest rung is under 90% and ladders the wave never used; today's NBA value of 81 is 486 sides minus 405 ladders. (3) A margin token with no team letters is read as the first-listed team. (4) `TOTALPRECISE` shares a variable with `TOTAL`; that is right only if it is an over/under contract, and no contract description was checked. (5) `1QTEAMTOTAL` and `1PTEAMTOTAL` have no family entry and are refused as `unknown_family`, as in v1.
- **The port is not a line-for-line copy.** It parses numbers with a strict decimal pattern, adds an off-by-default option to use the mid when a ticket-leg carries a bid, and computes `tighter_rungs_used` from the allocation where the forward `jq` writes 0 (correct for the two switch policies, the only ones the forward stage runs). One of its 38 tests asserts a floor (at least 90 legs placed on a synthetic 60-rung wave), not an exact count.
- **Pushes.** A spread or total that lands exactly on a whole-number line is not modelled.
- **Cross-period pairs and two teams' totals** carry no adjustment.
- **The `*PROT` pool count is one snapshot** and includes rows in play.
- **Displayed size** is still not on disk.
- **Dec 27 rows are ungraded** and stay so until the owner opens the holdout.
- **Count of tested versions.** 36 allocator cells with one confirmatory contrast, plus eight descriptive tables; see `ledger_entry_cla305.json`. Nothing is promoted.

---

## 13. Files

All under `research/claude_architect/reports/CLA-305_scripts/`.

| File | Rows | Content |
|---|---:|---|
| `stage1_vet_v11.jq`, `stage4_ticket_budget_v11.jq` | — | Version 1.1 stage programs as executed (with the timed-code fix) |
| `stage6_wave_alloc_replay.jq`, `stage6_wave_alloc_forward.jq`, `stage6b_swap_candidates.jq` | — | Allocator and swap programs as executed |
| `bt_*.jq` | — | Audit and summary programs |
| `cla305_booster_counts_v11.py`, `tests/test_cla305_booster_counts_v11.py` | — | Python port and tests (stdlib only; not executed) |
| `tests/fixture_quotes_v11.jsonl`, `tests/fixture_expected_vet_v11.jsonl` | 28 each | Stage 1 fixture and executed output |
| `tests/fixture_quotes_v11_timed.jsonl`, `tests/fixture_expected_vet_v11_timed.jsonl` | 3 each | MLB timed game codes |
| `tests/fixture_tickets_v11.jsonl`, `tests/fixture_expected_tickets_v11.jsonl` | 20 legs, 7 tickets | Stage 4 fixtures F1–F7 and executed output |
| `tests/fixture_tickets_v11_timed.jsonl`, `tests/fixture_expected_tickets_v11_timed.jsonl` | 4 legs, 2 tickets | F8, F9 |
| `tests/fixture_expected_swap_v11.jsonl` | 2 | Stage 6b output |
| `tests/fixture_expected_alloc_v11.jsonl` | 8 | Stage 6 forward output on the vetted fixture, three tickets of two legs |
| `tests/fixture_quotes_v11_extra.jsonl` | 10 | The line and MLB quotes added to CLA-262's 18 |
| `wave_rung_audit.jsonl` | 8,505 | Slate-ladders with their rungs, copies and outcomes |
| `ticket_legs_rung.jsonl` | 18,202 | Ticket-legs with wave number, rung rank and the wave's safest rung |
| `wave_alloc_replay.jsonl` | 5,940 | Replay tickets, 36 cells |
| `shadow_ticket_budget_replay_v11.jsonl` | 413 | `cla305_ticket_budget_v1_1` on real tickets |
| `shadow_wave_alloc_20261227.jsonl` | 44 | Forward seed, ungraded |
| `ledger_entry_cla305.json` | — | Tested versions and the forward registration |
| `README.md` | — | Builds, check values, traps |
