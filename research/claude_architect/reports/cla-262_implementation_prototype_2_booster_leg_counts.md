# CLA-262 — Implementation Prototype: 2. Booster-leg counts

**Worker:** Claude Architect, Worker 6. **Run:** 2026-12-27, 8:26–9:02 AM PT. **Status:** research prototype, shadow only.
**Reference input:** `research/discovery/all_sport_booster_universe.md` section 2 (GB-145). **Builds on:** CLA-172 (walk-forward validation) and CLA-214 (follow-through).
**Code and outputs:** `research/claude_architect/reports/CLA-262_scripts/`.

**What ran.** Every number in this report came from single-line `jq` programs executed in this session over files on disk. The runner refused `python3`, so the Python port (`cla262_booster_counts.py`) and its unit tests were written against the executed `jq` stages and their saved outputs; section 4.3 says exactly what was and was not executed. No database, network call, RFQ, order, production edit or commit.

---

## Executive summary

GB-145 section 2 counted booster legs as market-sides: 1,127 NBA sides at 80%+ on Dec 26, and so on. CLA-172 and CLA-214 showed that a raw side count is not a feature for leg probability. This brief turns what did survive into a working count module with five stages, three shadow schemas and a replay.

1. **The prototype counts units, not sides.** On 18 NBA slates the median slate had 325 NO-ceiling sides in the GB-145 band, 261 ladders and **77 players**. That is 4.2 eligible sides per independent unit. NHL points NO has 1.04 sides per unit. The builder's capacity is the unit count.
2. **The counting probability is the mid, and it is calibrated.** On 16,267 eligible graded sides (22 slates, Dec 3–26, last quote before tip) the hit rate was 89.01% against a mean mid of 88.90% (difference +0.11 points, date-clustered SE 0.23) and a mean ask of 89.88%. Brier at the mid was 0.0951. At 90%+ the hit rate was 93.68% against 93.46% (n = 7,703). A walk-forward class shift made Brier worse by 0.0001, so no shift is applied.
3. **Unit counts predict unit misses.** NBA NO ceilings: 1,525 graded units, 98 misses against 100.3 expected (z = −0.24, dispersion 0.70). NHL: 1,608 units, 169 against 192.9 (z = −1.85, dispersion 1.55).
4. **The "switch player, do not drop a rung" rule is worth 13 points of hit rate per swapped leg.** In 1,285 replayed cases a capped safest rung's next tighter rung hit 81.3%. Other players' safest rungs at the same price hit 94.5% (difference +13.2 points, SE 1.0; +15.6, +12.1 and +9.9 in the first half, the second half and on Dec 26). A substitute existed in 1,290 of 1,291 cases; the median capped rung had 76 other players within 2c of its safety. The tighter rung was not reliably mispriced (−2.0 points against its mid, 0.0 in the second half). The rule is a hit-probability choice and costs payout: 1.047x per leg instead of 1.190x.
5. **Protected floors split at 96c.** Placed `*PROT` YES legs at 96c+ hit 92 of 92. At 90–95c they hit 246 of 286 (86.0% at a 92.3c ask) and at 80–89c 289 of 365 (79.2% at 85.1c). A −5.8c shift fitted on dates to Dec 23 improved Brier on Dec 24–26 from 0.1494 to 0.1451 (235 legs, two large dates). It over-corrected at ticket level on those dates, so it stays a logged shadow value. The audit row flags every floor below 96c.
6. **The ticket count budget reproduces CLA-214 exactly and separates tickets in both halves of the history.** 413 real tickets, $744.67 staked: 24 tickets at 1.68 expected misses or fewer had 7 clean and 19 with at most one miss. 350 tickets above 3.0 expected misses ($601.86) had 0 clean and 13 with at most one miss. Split at Nov 27, the low group was 9 of 12 and 10 of 12 with at most one miss. In Dec 21–26, tickets carrying a floor below 96c missed 585 legs against 498.7 budgeted; tickets without one missed 123 against 125.3.
7. **Dabble 16-leg slips have almost no booster-grade legs.** 54 graded slips averaged 0.98 legs at 80%+ and 2.98 at 70%+. Expected misses were 5.83 per slip against 5.52 realised. Nine slips with eight or more legs at 70%+ had 8 of 9 finishing with 13+ hits; 43 slips with fewer than four such legs had 6 of 43.
8. **A forward-day shadow file is written for today's slate** (Dec 27, quotes to 8:13 AM PT, ungraded): 123 NBA and 75 NHL NO-ceiling units, 125 of them at 90%+, giving 250 safest-rung slots at the gate's cap of two tickets per leg.
9. **One unit definition is wrong in version 1 and is flagged, not fixed.** On NCAAB lines a tail total and an alt spread on the same game are independent (both missed 6 times against 6.3 expected, 1,673 pairs). A moneyline and a spread on the same game are not (11 against 1.7, 294 pairs), yet version 1 keys them as two units. Section 7.9 specifies the change.

**Recommendation:** run the module in shadow beside the builder and the pre-bet audit. Nothing here should block a ticket except the standing rules it already encodes. Promotion criteria are in section 9.

---

## 1. Scope and standing rules

| Rule in the brief | How the prototype encodes it |
|---|---|
| Six core sports only | Series prefix map: `KXNBA`, `KXNFL`, `KXNHL`, `KXNCAAMB`, `KXNCAAF`, `KXMLB`. Anything else, including soccer, tennis, UFC, darts, cricket and women's college basketball (`KXNCAAWB`), gets `non_core_sport` and is never counted |
| Protected Picks on; `*PROT` mandatory on YES player props | A YES prop on a non-`PROT` series gets `yes_prop_without_prot`. It is excluded from counts and listed in `rule_blocks` on a ticket |
| Dabble slips exactly 16 legs | `not_exactly_16_legs` block in the slip row |
| Capped safer rung: switch player, never drop to a tighter rung | `rung_rank`, `is_safest_rung`, `swap_depth` per leg; `swap_candidates()` never returns the capped player or a rung with `rung_rank > 1` |
| Hit probability and calibration over quote EV | Counts and budgets use the mid, never model edge. Payout appears only as `log_capacity_units` and `posted_mult_at_ask` |
| Stakes in dollars | `stake_usd` on ticket rows |
| Information before the prediction time only | Every quote is the last one logged before tip. Shifts and thresholds are fitted on earlier dates only (sections 7.1, 7.4) |

**Scope conflict, flagged and not resolved here.** The brief lists NCAAB among the six core sports. The reference input says NCAAB "stays excluded from Kalshi parlay recommendations", and the gate still refuses NCAAB series. The prototype counts NCAAB and marks each row `kalshi_parlay_eligible: false` and each leg `ncaab_gate_refuses`, so either reading can be applied downstream without a code change.

---

## 2. Data

| Source (all under `research/claude_architect/reports/` unless stated) | Rows | Use |
|---|---:|---|
| `CLA-214_scripts/panel2.jsonl` | 32,773 | Tracker legs, last quote before tip, Dec 3–25 (NBA props, NHL points, NCAAB lines), graded |
| `CLA-214_scripts/d26.jsonl` | 3,022 | Dec 26 graded sides: tracker slice plus quote-log remainder (NBA, NHL, two NFL games) |
| `CLA-206_scripts/tl2.jsonl` | 18,202 | Real ticket legs, 561 tickets, ask and outcome; the only source with `*PROT` and team-market legs |
| `CLA-111_scripts/wf_slips.jsonl` | 78 | Dabble 16-leg slips with a walk-forward engine probability per leg |
| `research/forward_tracker/log.jsonl` (repo root) | 2,858 rows for Dec 27 | Today's quotes before tip, 6:08–8:13 AM PT; ungraded |
| `research/discovery/gb145_rfq_experiments/series_table.json` (repo root) | 167 | GB-145 per-series counts, for comparison only |

Panel for the replay: the Dec 3–25 tracker rows plus all of `d26.jsonl` for Dec 26, 34,514 quoted sides on 22 slates. NBA 16,725, NCAAB 14,626, NHL 2,971, NFL 192.

**Leak control.** Each row is the last quote logged before that game's tip. Outcomes come from the upstream graders (tracker results, Rounds 549 and 550) and were not re-derived. On 38 rows the ticker date differs from the tracker's slate date (late tips); the tracker date is used.

**What the disk does not hold.** No file records displayed size. The tracker has no `*PROT` tickers and no NBA, NHL or NFL team markets before Dec 26. NCAAF and MLB have no quoted sides in the window. Those classes are covered by the classifier and unit tests, and by placed legs where they exist, not by the quote replay.

---

## 3. Feature definitions

### 3.1 Keys (from the ticker alone)

Ticker form: `SERIES-GAMECODE-TOKEN[-THRESHOLD]`, for example `KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-8`.

| Name | Definition |
|---|---|
| `sport` | From the series prefix (section 1). `null` means not a core sport |
| `base_stat` | Series minus the sport prefix, minus a trailing `PROT` |
| `is_prop` | `base_stat` is in the prop list: PTS, REB, AST, 3PT, PRA, STL, BLK, STOCK, 2D, 3D, GOAL, FIRSTGOAL, SOG, SAVES, PASSYDS, PASSTDS, PASSINT, PASSCOMP, PASSATT, REC, RECYDS, RSHYDS, RSHATT, RRYDS, TD, FIRSTTD, KS, HITS, TB, HR, OUTS, HRR, RBI, SB |
| `line_family` | `game_total` (TOTAL, TOTALPRECISE, 1H/1Q/1P TOTAL), `team_total` (TEAMTOTAL), `spread` (SPREAD, 1H/1Q/1P SPREAD, WINMARGIN), `moneyline` (GAME, 1H, 1Q, 1P, RACE) |
| `unit_key` | Props: game code + player token. Lines: game code + `line_family` |
| `ladder_key` | Props: `unit_key` + `base_stat` + side. Lines: `unit_key` + `base_stat` + team letters of the token + side |
| `slate` | From the game code: `26DEC27…` gives `2026-12-27` |

Folding period lines into the full-game family (a first-half total and a game total are one unit) is a definition chosen to under-count, not a measured result. Section 7.9 tests the split between families on NCAAB lines: totals are independent of spreads and moneylines, but a moneyline and a spread on one game are not, and version 1 still keys them as two units.

### 3.2 Class

| Class | Rule |
|---|---|
| `PROT_FLOOR_YES` | Prop, YES, `PROT` series |
| `STD_PROP_YES` | Prop, YES, standard series. Blocked |
| `PROP_CEILING_NO` | Prop, NO, standard series |
| `PROT_NO_TWIN` | Prop, NO, `PROT` series. Not counted (twin of the standard NO) |
| `TAIL_TOTAL_NO`, `TOTAL_FLOOR_YES` | Game or team total, by side |
| `ALT_SPREAD_NO`, `SPREAD_YES` | Spread family, by side |
| `MONEYLINE_YES`, `MONEYLINE_NO` | Moneyline family; NO is blocked on YES-only series (`KXNBAGAME`, `KXNBA1H`, `KXNBA1Q`, `KXNBARACE`) |

### 3.3 Eligibility and counting probability

A side is `ok` when none of these reasons applies: `non_core_sport`, `no_two_sided_quote` (bid missing or zero), `ask_outside_80_98`, `width_over_4c`, `size_under_5` (only when size is supplied), `no_side_on_yes_only_event`, `yes_prop_without_prot`, `prot_no_twin`, `unknown_family`.

Flags, which never exclude: `size_not_checked`, `ncaab_gate_refuses`, `prot_floor_below_96c`, `no_ceiling_98c_plus`.

`p_count` = mid when a bid is known, else ask − 0.01, clamped to 0.01–0.995.

Constants: band 0.80–0.98 on the ask (GB-145); width cap 0.04 (CLA-172, the gate's cap; GB-145 used 0.05); minimum size 5.

### 3.4 Counts, per slate × sport × state × class

| Field | Definition |
|---|---|
| `gb145_sides_80/85/90/95` | Sides with two-sided quote, ask in 80–98c at or above the step, width ≤ 5c. This reproduces the GB-145 definition without the size test |
| `eligible_sides` | `ok` sides (4c width, rule blocks applied) |
| `ladders` | Distinct `ladder_key` among eligible sides |
| `units` | Distinct `unit_key`. Each unit is represented by its best side (highest mid) |
| `units_90`, `units_93`, `units_95` | Units whose best side has mid ≥ 0.90, 0.93, 0.95 |
| `safe_rungs_90` | Ladders whose safest rung has mid ≥ 0.90 |
| `unit_exp_miss`, `unit_var` | Σ(1 − p) and Σ p(1 − p) over best sides |
| `log_capacity_units` | Σ ln(1 ÷ ask) over best sides: the log of the largest independent posted multiple the class can supply |
| `wave_slots_cap2_units_90` | 2 × `units_90`: safest-rung placements available to one wave at the gate's cap of two tickets per leg |
| `rejected` | Count per reason |
| After grading | `graded_units`, `unit_misses`, `unit_exp_miss_graded`, `unit_var_graded` |

Unit-level test for the post-mortem: `z = (unit_misses − unit_exp_miss) ÷ sqrt(unit_var)`, and `dispersion = Σ_slates (misses − expected)² ÷ Σ_slates var`.

### 3.5 Rung and swap fields, per eligible leg

| Field | Definition |
|---|---|
| `rung_rank` | Rank within the ladder by mid, highest first; ties by ticker. 1 is the safest rung |
| `is_safest_rung` | `rung_rank == 1` |
| `unit_best_mid` | Highest mid on the unit in this class |
| `swap_depth` | Other units of the same sport and class whose `unit_best_mid` is at least this unit's − 0.02 |

`swap_candidates(capped_unit)` returns other units of the same sport and class, safest rung only, ordered by distance in `unit_best_mid` and then ticker, skipping units already used on the ticket. It never returns the capped player and never a rung with `rung_rank > 1`. If the list is empty the builder shortens the ticket.

### 3.6 Ticket count budget

Per ticket, with `p_i` as in 3.3:

- `exp_miss = Σ(1 − p_i)`; `p_clean_indep = Π p_i`; `p_le1_indep = Π p_i × (1 + Σ (1 − p_i) ÷ p_i)` (Protected Picks tolerates one miss).
- Pair types on one unit after collapsing each ladder to its lowest `p`: `range` (same stat, opposite sides), `same_side` (other stat, same side), `opp_side` (other stat, opposite sides); `pairs_same_ladder` counts the collapsed rungs.
- `p_clean_pair = Π p (collapsed) × Π over pairs f`, with `f = 1 − (1 − p_i)(1 − p_j) ÷ (p_i p_j)` for a range, and `f = 1 + ρ sqrt(p_i(1 − p_i)p_j(1 − p_j)) ÷ (p_i p_j)` otherwise, ρ = +0.12 same side and −0.06 opposite side (CLA-214).
- Advisories: `exp_miss_gt_1.68`, `exp_miss_gt_3`, `range_pair`, `yes_floor_with_no_ceiling_same_player`, `same_side_stack_ge_3`, `prot_floor_below_96c`.
- `rule_blocks`: `yes_prop_without_prot`, `non_core_sport`, `prot_no_twin`.

The lines 1.68 and 0.69 are not fitted. They are the Poisson means at which the chance of at most one miss, and of no miss, equals one half.

### 3.7 Dabble 16-leg budget

Per slip: `n_legs` with block `not_exactly_16_legs`; `unpriced_legs` when any leg lacks a probability; `non_core_sport`; `n_units` (players), `same_player_extra_legs`, `n_games`, `max_legs_per_game`; booster counts `n_p90`, `n_p80`, `n_p70`, `n_below_60`; `min_p`; `exp_miss`; and the exact Poisson-binomial `p_16_of_16`, `p_ge_15`, `p_ge_14`, `p_ge_13`. The leg probability is supplied by the caller (here CLA-111's walk-forward engine value).

---

## 4. Prototype

### 4.1 Stages

| Stage | Input | Output | File |
|---|---|---|---|
| 1 `vet` | Quote rows `{tk, sd, a, b, size, state}` | One row per side: keys, class, mid, `p`, band, `ok`, reasons, flags | `stage1_vet.jq` |
| 2 `count_rows` | Stage 1 rows | `cla262_booster_counts_v1` | `stage2_counts.jq` |
| 2b `leg_rows` | Stage 1 rows | `cla262_booster_leg_v1` | `stage2b_leg_rows.jq` |
| 3 `swap_replay` | Graded stage 1 rows | One row per capped-rung case | `stage3_swap_replay.jq` |
| 4 `ticket_budget` | Ticket legs `{m, s, a[, y]}` | `cla262_ticket_budget_v1` | `stage4_ticket_budget.jq` |
| 5 `dabble16_budget` | Slip with 16 legs and `p` | `cla262_dabble16_budget_v1` | `stage5_dabble16.jq` |

Python port: `cla262_booster_counts.py` (stdlib only) with `vet`, `count_rows`, `leg_rows`, `swap_candidates`, `swap_replay`, `ticket_budget`, `dabble16_budget`, `unit_z`, and a CLI (`--selftest`, `--replay`, `--tickets`).

### 4.2 Core logic

```python
def vet(q):                                   # q: ticker, side, ask, bid, size=None, state="pre"
    series, game, token = split(q.ticker)
    sport, prefix = sport_of(series)          # None unless one of the six core sports
    fam  = series[len(prefix):]
    prot = fam.endswith("PROT")
    base = fam[:-4] if prot else fam
    is_prop = base in PROP_STATS
    lf   = line_family(base)
    unit = f"{game}|{token}" if is_prop else f"{game}|{lf}"
    ladder = (f"{unit}|{base}|{side}" if is_prop
              else f"{unit}|{base}|{letters(token)}|{side}")
    cls  = classify(is_prop, prot, lf, side)
    two_sided = bid is not None and bid > 0 and ask is not None
    reasons = [...]                           # section 3.3
    p = clamp((ask + bid) / 2 if two_sided else ask - 0.01, 0.01, 0.995)
    return row(ok=not reasons, ...)

def count_rows(legs):                         # group by slate, sport, state, cls
    ok   = [r for r in group if r.ok]
    best = {unit: max(rows, key=mid)}         # one side per unit
    return dict(eligible_sides=len(ok), ladders=..., units=len(best),
                units_90=sum(b.mid >= 0.90 for b in best.values()),
                unit_exp_miss=sum(1 - b.p for b in best.values()),
                wave_slots_cap2_units_90=2 * units_90, ...)

def swap_candidates(leg_rows, capped_unit, used_units=()):
    me = unit_best_mid[capped_unit]
    pool = [r for r in leg_rows
            if r.is_safest_rung and r.sport == sport and r.cls == cls
            and r.unit_key != capped_unit and r.unit_key not in used_units]
    return sorted(pool, key=lambda r: (abs(r.unit_best_mid - me), r.ticker))
```

### 4.3 What was executed

| Item | Executed here | Evidence |
|---|---|---|
| Stages 1, 2, 2b, 3, 4, 5 in `jq` | Yes | Output files in section 12; check values in sections 5 and 7 |
| Stage 4 against an independent reference | Yes | Twelve of twelve CLA-214 check values reproduced (section 7.6) |
| Stage 2 against an independent reference | Yes, approximately | CLA-214: NBA NO 1,524 units, 102 misses against 101.7. Here 1,525 units, 98 against 100.3. The Dec 26 slate now includes the quote-log remainder, which changes the best side on some units |
| `swap_candidates` (ranking of substitutes) | **No.** It exists only in the Python port | The rule it implements was measured by the stage 3 replay; its ordering was hand-checked on the fixture (section 11) |
| Stage 1 on the 18-quote test fixture | Yes | `tests/fixture_expected_vet.jsonl`; every row matches the hand-worked expectation (section 5.1) |
| Python port and its unit tests | **No.** `python3` was refused by the runner, twice | The port mirrors the `jq` stage by stage; its golden tests assert the values in this report. See the port status note in section 11 |

---

## 5. Unit-test examples

### 5.1 Stage 1, one quote each

The eighteen quotes are in `tests/fixture_quotes.jsonl`. The "Result" column is the output of the executed stage 1 (`tests/fixture_expected_vet.jsonl`); the Python test asserts the port returns the same rows.

| Quote (ask/bid in cents) | Result |
|---|---|
| `KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-8` NO 95/93 | `PROP_CEILING_NO`, `ok`, unit `26DEC26DETCHI|DETATHOMPSON9`, mid 0.94, band `95-98` |
| Same player and stat, threshold 10, NO 98/97 | Same unit and ladder, mid 0.975, so this is `rung_rank` 1 and the 8+ rung is rank 2; flag `no_ceiling_98c_plus` |
| `KXNBAPTS-…-DETATHOMPSON9-20` NO 92/91 | `ok`; same unit, different ladder |
| `KXNBAPTS-…-CHITJONES30-20` NO 96/90 | Not `ok`: `width_over_4c` |
| `KXNBAPTS-…-CHINPOWELL24-10` YES 94/93 | `STD_PROP_YES`, not `ok`: `yes_prop_without_prot` |
| `KXNBAPTSPROT-…-CHINPOWELL24-10` YES 94/92 | `PROT_FLOOR_YES`, `ok`, flag `prot_floor_below_96c` |
| `KXNBAREBPROT-26DEC26PHXDAL-DALCFLAGG32-4` YES 97/96 | `PROT_FLOOR_YES`, `ok`, no flag |
| `KXNBAPTSPROT-…-CHINPOWELL24-25` NO 90/89 | `PROT_NO_TWIN`, not `ok`: `prot_no_twin` |
| `KXNHLTOTAL-26DEC26PITCAR-10` NO 94/93 and `-11` NO 97/96, state live | `TAIL_TOTAL_NO`, `ok`, one unit `26DEC26PITCAR|game_total`, counted under `state: live` |
| `KXNHLTOTAL-26DEC26NYIBOS-10` NO 85/84, size 3 | Not `ok`: `size_under_5` |
| `KXNHLPTS-26DEC26PITCAR-PITSCROSBY87-2` NO 88, no bid | Not `ok`: `no_two_sided_quote`; mid is null |
| `KXEPLTOTAL-26DEC27CRYARS-6` NO 97/96 (soccer) | Not `ok`: `non_core_sport`, `unknown_family`; `sport` null, so no count row |
| `KXNCAAWBGAME-26DEC27UCONNND-UCONN` YES 90/89 | Not `ok`: `non_core_sport` |
| `KXNCAAMBSPREAD-26DEC27DUKEUNC-UNC12` NO 93/92 | `ALT_SPREAD_NO`, `ok`, flag `ncaab_gate_refuses`; its count row has `kalshi_parlay_eligible: false` |
| `KXNBAGAME-26DEC26DETCHI-CHI` NO 90/89 | `MONEYLINE_NO`, not `ok`: `no_side_on_yes_only_event` |
| `KXNBAPTS-26DEC26PHXDAL-DALKTHOMPSON31-25` NO 93/91, size not given | `ok`, flag `size_not_checked` |
| `KXNBAAST-26DEC26PHXDAL-PHXDBOOKER1-10` NO 95/94 | `PROP_CEILING_NO`, `ok`; a swap candidate when the `DETATHOMPSON9` unit is capped |

### 5.2 Stage 4, a six-leg ticket (executed)

| # | Leg | Ask |
|---|---|---|
| 1 | `KXNBAPTSPROT-26DEC27CHAMIA-MIABPORTIS95-10` YES | 0.94 |
| 2 | `KXNBAPTS-26DEC27CHAMIA-MIABPORTIS95-25` NO | 0.95 |
| 3 | `KXNBAREB-26DEC27CHAMIA-MIABPORTIS95-12` NO | 0.96 |
| 4 | `KXNBAREB-26DEC27CHAMIA-MIABPORTIS95-10` NO | 0.90 |
| 5 | `KXNHLTOTAL-26DEC27PITCAR-10` NO | 0.93 |
| 6 | `KXNBAAST-26DEC27CHAMIA-CHALBALL1-4` YES | 0.90 |

Output of the executed stage: `n_legs` 6, `n_units` 3, `n_games` 2, `pairs_same_ladder` 1 (legs 3 and 4), `pairs_range` 1 (legs 1 and 2), `pairs_opp_side` 1 (legs 1 and 4), `pairs_same_side` 1 (legs 2 and 4), `max_same_side_legs_on_unit` 2, `n_prot_floor_below_96c` 1, `exp_miss` 0.48, `exp_miss_ask` 0.42, `p_clean_indep` 0.6052, `p_le1_indep` 0.9235, `p_clean_pair` 0.6370, `posted_mult_at_ask` 1.548, advisories `range_pair`, `yes_floor_with_no_ceiling_same_player`, `prot_floor_below_96c`, and `rule_blocks` `["yes_prop_without_prot"]` (leg 6).

Legs 1 and 2 alone: `p_clean_indep` 0.8742 and `p_clean_pair` 0.8700, which is `0.93 + 0.94 − 1` exactly.

### 5.3 Other examples in the test file

- `swap_candidates` for a capped unit never returns that unit, never a `rung_rank > 1` row, and returns an empty list when the class has one unit.
- A 15-leg Dabble slip carries `not_exactly_16_legs`. A 16-leg slip's miss distribution sums to 1; sixteen legs at 0.9 give `p_16_of_16` = 0.9¹⁶ = 0.1853.
- Golden values from the replays (section 7), skipped when an extract is absent.

---

## 6. Shadow-output schemas

All files are JSON Lines. One writer, three readers. Field names are final for `v1`.

### 6.1 `cla262_booster_leg_v1` — read by the parlay builder

| Field | Type | Meaning |
|---|---|---|
| `asof`, `slate`, `tip` | string | Quote time (PT), slate date, tip time |
| `ticker`, `side`, `sport`, `cls`, `state` | string | Leg identity, class (3.2), `pre` or `live` |
| `unit_key`, `ladder_key`, `base_stat` | string | Keys (3.1) |
| `player`, `threshold` | string, number | From the feed when present |
| `ask`, `bid`, `mid`, `width` | float | Quote |
| `p_count` | float | Counting probability (3.3) |
| `band` | string | `80-84`, `85-89`, `90-94`, `95-98` |
| `rung_rank`, `ladder_rungs`, `is_safest_rung` | int, int, bool | Position in the ladder |
| `unit_best_mid`, `swap_depth` | float, int | Section 3.5 |
| `flags` | list | Section 3.3 |
| `kalshi_parlay_eligible` | bool | False for NCAAB (section 1) |
| `prod_cal_p` | float or null | Production calibrated value, carried for audit only |
| `outcome` | 0, 1 or null | Filled by the grader |

Only `ok` sides are written. Sample row from today's file:

```json
{"schema":"cla262_booster_leg_v1","asof":"2026-12-27T08:13:11-08:00","slate":"2026-12-27","tip":"2026-12-27T16:00:00-08:00","ticker":"KXNBA3PT-26DEC27ATLSAS-ATLLDORT0-4","side":"no","sport":"nba","cls":"PROP_CEILING_NO","state":"pre","unit_key":"26DEC27ATLSAS|ATLLDORT0","ladder_key":"26DEC27ATLSAS|ATLLDORT0|3PT|no","base_stat":"3PT","player":"Luguentz Dort","threshold":4,"ask":0.83,"bid":0.82,"mid":0.825,"width":0.01,"p_count":0.825,"band":"80-84","rung_rank":2,"ladder_rungs":2,"is_safest_rung":false,"unit_best_mid":0.925,"swap_depth":99,"flags":["size_not_checked"],"kalshi_parlay_eligible":true,"prod_cal_p":0.8294,"outcome":null}
```

This row is a tighter rung (`rung_rank` 2). The builder must not use it as a fallback for the capped 5+ rung; 99 other players are within 2c of that player's safest rung.

### 6.2 `cla262_booster_counts_v1` — read by the builder (capacity) and the post-mortem

Fields as in section 3.4, plus `schema`, `slate`, `sport`, `state`, `cls`, `sides_quoted`, `games`, `kalshi_parlay_eligible`, `size_checked`.

### 6.3 `cla262_ticket_budget_v1` — read by the pre-bet audit

| Field | Type | Meaning |
|---|---|---|
| `ticket`, `ticket_tag`, `slate_date`, `stake_usd` | string, string, string, float | Identity and stake in dollars |
| `n_legs`, `n_units`, `n_games` | int | Legs, distinct units, distinct games |
| `n_band_80_98`, `n_95_plus`, `n_prot_yes`, `n_prot_floor_below_96c` | int | Legs by band and protected floors |
| `p_source` | string | `mid` or `ask_minus_1c` |
| `exp_miss`, `exp_miss_ask` | float | Expected misses at `p_count` and at asks |
| `p_clean_indep`, `p_le1_indep`, `p_clean_pair`, `p_clean_ask` | float | Section 3.6 |
| `pairs_same_ladder`, `pairs_same_side`, `pairs_range`, `pairs_opp_side`, `max_same_side_legs_on_unit` | int | Same-unit structure |
| `posted_mult_at_ask` | float | 1 ÷ Π ask |
| `advisories`, `rule_blocks` | list | Section 3.6 |
| After settlement: `misses`, `unit_misses` | int | Filled by the grader |

Derived, not stored: `exp_miss_prot_shadow = exp_miss + 0.058 × n_prot_floor_below_96c` (section 7.4).

### 6.4 `cla262_dabble16_budget_v1` — read by the Dabble 16-leg builder

Fields as in section 3.7, plus `schema`, `slip`, `slate_date`, `cohort`, `n_priced`, `leagues`, `graded`, `misses`.

---

## 7. Backtests

Standard errors are clustered by slate date. "Points" are percentage points.

### 7.1 Leg level: is `p_count` calibrated?

Eligible graded sides, last quote before tip.

| Split | Slates | n | Hit | Mean mid | Mean ask | Hit − mid (SE) | Brier at mid |
|---|---:|---:|---:|---:|---:|---:|---:|
| All, Dec 3–26 | 22 | 16,267 | 89.01% | 88.90% | 89.88% | +0.11 (0.23) | 0.0951 |
| Dec 3–14 | 12 | 8,824 | 88.66% | 88.75% | 89.76% | −0.09 (0.31) | 0.0979 |
| Dec 15–25 | 9 | 6,649 | 89.32% | 89.01% | 89.93% | +0.31 (0.36) | 0.0927 |
| Dec 26 | 1 | 794 | 90.43% | 89.75% | 90.64% | +0.67 | 0.0836 |
| Mid ≥ 0.90 | 22 | 7,703 | 93.68% | 93.46% | 94.49% | +0.21 (0.22) | 0.0588 |
| Without NCAAB | 19 | 8,165 | 88.36% | 88.23% | 89.08% | +0.14 (0.40) | 0.1002 |
| Without NCAAB, mid ≥ 0.90 | 19 | 3,340 | 93.50% | 93.22% | 94.12% | +0.28 (0.46) | 0.0607 |

By ask band:

| Band | n | Hit | Mean mid | Hit − mid (SE) | Brier at mid |
|---|---:|---:|---:|---:|---:|
| 80–84c | 3,107 | 81.49% | 81.24% | +0.25 (0.68) | 0.1505 |
| 85–89c | 4,258 | 85.91% | 86.19% | −0.28 (0.41) | 0.1207 |
| 90–94c | 5,236 | 91.62% | 91.08% | +0.54 (0.45) | 0.0766 |
| 95–98c | 3,666 | 95.28% | 95.45% | −0.17 (0.26) | 0.0446 |

By class:

| Sport, class | Slates | n | Hit | Mean mid | Hit − mid (SE) | Brier at mid |
|---|---:|---:|---:|---:|---:|---:|
| NBA `PROP_CEILING_NO` | 18 | 6,449 | 88.15% | 88.34% | −0.19 (0.53) | 0.1012 |
| NHL `PROP_CEILING_NO` | 15 | 1,672 | 89.23% | 87.75% | +1.48 (0.88) | 0.0959 |
| NCAAB `ALT_SPREAD_NO` | 19 | 3,132 | 90.93% | 91.09% | −0.16 (0.52) | 0.0796 |
| NCAAB `TAIL_TOTAL_NO` | 19 | 2,064 | 89.68% | 88.39% | +1.29 (1.41) | 0.0912 |
| NCAAB `TOTAL_FLOOR_YES` | 19 | 2,230 | 87.31% | 88.33% | −1.03 (1.26) | 0.1081 |
| NCAAB `SPREAD_YES` | 19 | 483 | 92.34% | 90.50% | +1.84 (1.95) | 0.0673 |
| NCAAB `MONEYLINE_YES` | 19 | 193 | 89.64% | 90.04% | −0.40 (2.27) | 0.0877 |
| NFL lines, Dec 26 only | 1 | 44 | 86.4% | 89.3% | two games | — |

Two comparisons, both on all 16,267 sides:

- **Ask against mid:** Brier at the ask is 0.0001 higher. The mid is the better counting probability, as CLA-172 found.
- **Walk-forward class shift against mid:** for each slate, a shift per sport-class equal to the mean of (outcome − mid) on earlier slates, shrunk by 200 pseudo-legs. Brier change +0.0001 (SE 0.0001): worse. No class shift is applied.

### 7.2 Unit level: do the counts predict misses?

One best side per unit and slate.

| Sport, class | Slates | Graded units | Misses | Expected | z | Dispersion |
|---|---:|---:|---:|---:|---:|---:|
| NBA `PROP_CEILING_NO` | 18 | 1,525 | 98 | 100.3 | −0.24 | 0.70 |
| — Dec 3–14 | 10 | 645 | 47 | 42.0 | +0.81 | 0.89 |
| — Dec 15–26 | 8 | 880 | 51 | 58.3 | −1.00 | 0.56 |
| NHL `PROP_CEILING_NO` | 15 | 1,608 | 169 | 192.9 | −1.85 | 1.55 |
| — Dec 3–14 | 10 | 1,100 | 127 | 138.8 | −1.08 | 1.03 |
| — Dec 15–26 | 5 | 508 | 42 | 54.1 | −1.76 | 2.85 |
| NCAAB, all line classes | 20 | 2,352 | 171 | 161.9 | +0.75 | 0.74 |
| NCAAB `ALT_SPREAD_NO` | 19 | 664 | 31 | 27.9 | +0.61 | 0.66 |
| NCAAB `TAIL_TOTAL_NO` | 19 | 626 | 51 | 50.7 | +0.05 | 1.01 |
| NCAAB `TOTAL_FLOOR_YES` | 19 | 652 | 55 | 48.6 | +0.96 | 1.32 |

NBA passes the CLA-214 inventory bar on z and dispersion and is two slates short of twenty. NHL is five slates short, and its dispersion of 1.55 is just above the 1.5 bar; the five late slates carry it (2.85).

Sides against units, NO ceilings, per slate:

| | Slates | GB-145 sides 80%+ (min / median / max) | Eligible sides | Ladders (median) | Units | Units at 90%+ | Units at 95%+ | Sides per unit |
|---|---:|---|---|---:|---|---|---|---:|
| NBA | 18 | 61 / 325 / 807 | 61 / 319 / 758 | 261 | 14 / 77 / 188 | 12 / 68 / 161 | 6 / 33 / 74 | 4.2 |
| NHL | 15 | 43 / 83 / 267 | 43 / 83 / 267 | 82 | 42 / 82 / 226 | 9 / 35 / 163 | 0 / 1 / 63 | 1.04 |

### 7.3 The switch-player rule

**Case.** A NO-ceiling ladder whose safest rung has mid ≥ 0.90 and which has a second eligible rung. Suppose the safest rung is at its exposure cap. The builder can (A) take the same player's next rung, or (B) take another player's safest rung.

**Replay.** For each case, option A is the rank-2 rung. Option B is the average over every other player's safest rung in the same sport and slate whose mid is within 0.5c of the capped rung's mid. A first version took the single nearest substitute and broke ties by ticker; because mids sit on a half-cent grid that picked three-point legs almost every time and showed a false +2.3-point edge. The pooled version removes it.

| Sample | Cases | Slates | Capped rung: hit / mid | A, tighter rung: hit / mid | B, other player: hit / mid | B − A (SE) |
|---|---:|---:|---|---|---|---:|
| All | 1,285 | 18 | 93.4% / 94.7% | 81.3% / 83.3% | 94.5% / 94.6% | +13.2 (1.0) |
| Dec 3–14 | 523 | 10 | 91.4% / 94.6% | 77.6% / 83.2% | 93.2% / 94.6% | +15.6 (1.4) |
| Dec 15–25 | 593 | 7 | 94.4% / 94.5% | 83.1% / 83.1% | 95.3% / 94.5% | +12.1 (1.2) |
| Dec 26 | 169 | 1 | 95.9% / 95.5% | 85.8% / 84.1% | 95.7% / 95.4% | +9.9 |
| NBA | 1,225 | 18 | 93.3% / 94.6% | 81.1% / 83.4% | 94.4% / 94.6% | +13.3 (1.1) |
| NHL | 60 | 11 | 95.0% / 95.6% | 85.0% / 81.6% | 96.4% / 95.5% | +11.4 (2.6) |
| Capped rung at 95%+ | 687 | 18 | 95.2% / 96.1% | 84.1% / 84.8% | 95.7% / 96.1% | +11.6 (1.0) |
| Capped rung at 90–94% | 598 | 18 | 91.3% / 93.0% | 77.9% / 81.6% | 93.1% / 93.0% | +15.1 (1.5) |

By stat (NBA, tighter rung against other player): threes 83.1% against 93.8% (563 cases); assists 79.2% against 94.9% (168); points 80.2% against 95.5% (298); rebounds 79.7% against 94.6% (262).

What the replay shows:

- **Hit probability.** The swap keeps the leg at the capped rung's safety. The tighter rung gives up 13 points.
- **Availability.** A substitute within 0.5c existed in 1,285 of 1,291 cases (median pool 33 players). Within 2c the median depth was 76 players, and depth was zero once, on an NHL slate.
- **Not a mispricing.** The tighter rung hit 2.0 points under its own mid overall: −5.6 in the first half, +0.1 in the second, +1.7 on Dec 26. All rank-2 rungs: 81.0% against 83.2% (n = 1,305, SE 1.4). The market prices the tighter rung about right. The rule buys probability, not edge.
- **Payout cost.** Per leg the tighter rung posts 1.190x and the swap 1.047x. Hit rate × posted multiple is 0.967 for the tighter rung and 0.989 for the swap, so the swap is also no worse on that crude measure.
- **No diversification from the tighter rung.** In the first pass the safe and tighter rungs both hit in exactly the tighter rung's 81.1% of cases: a NO ceiling at a lower line never hits when the higher line misses. A third ticket holding the tighter rung fails whenever the two capped tickets fail on that player.

One side observation, not used: capped rungs on ladders with two rungs in the band hit 1.1 points less than the pooled substitutes at the same mid (SE 0.45; +1.8, +0.8 and −0.2 by period).

### 7.4 Protected floors (`*PROT` YES)

Placed legs, unique by ticker and side, with a logged ask: 796 legs on 8 dates. The quote tracker has no `*PROT` tickers, so these are asks, not mids.

| Ask band | Legs | Dates | Hit | Mean ask | Hit − ask |
|---|---:|---:|---:|---:|---:|
| 96c and above | 92 | 5 | 92 (100%) | 97.5c | +2.5 |
| 90–95c | 286 | 6 | 246 (86.0%) | 92.3c | −6.3 |
| 80–89c | 365 | 8 | 289 (79.2%) | 85.1c | −5.9 |
| Below 80c | 53 | 5 | 29 (54.7%) | 71.2c | −16.5 |

Reading the top row with care: 92 of 92 at a 97.5c ask has a 10% chance under the asks themselves, so it does not show that 96c+ floors beat their price. It does show they do not share the shortfall of the lower bands: under a 6-point shortfall, 92 of 92 has a chance of about 0.0003. Of the 92, 84 are NBA and 8 NFL. By period the row is 42 of 42 to Dec 23 and 50 of 50 on Dec 24–26.

**Walk-forward shift.** Fit on dates to Dec 23 (416 legs at 80–95c): hit 82.5% against an 88.3c ask, shift −5.8c. Scored on Dec 24–26 (235 legs, hit 81.7% against 88.25c):

| Probability | Brier, Dec 24–26 |
|---|---:|
| Ask | 0.1494 |
| Ask − 1c | 0.1482 |
| Ask − 5.8c (fitted to Dec 23) | 0.1451 |
| Ask − 3.9c (same fit, shrunk by 200 legs) | 0.1458 |

Dec 25: 0.1497 to 0.1464 (71 legs). Dec 26: 0.1470 to 0.1427 (162 legs). The gain repeats on both large dates, and two dates cannot support a standard error.

**At ticket level the shift over-corrects late.** Thirty Dec 24–26 tickets held 849 floor legs below 96c: 171 misses against 153.4 budgeted and 202.6 with the shift. The same shift fits Dec 21–23 tickets (414 misses against 345.3 budgeted and 404.9 shifted). So the value is logged (`exp_miss_prot_shadow`), not applied.

**What the audit flag isolates.** Dec 21–26, 111 tickets on 5 slates:

| Tickets | n | Misses | Budgeted | Excess |
|---|---:|---:|---:|---:|
| With a floor below 96c | 85 | 585 | 498.7 | +17% |
| Without | 26 (2 slates) | 123 | 125.3 | −2% |

### 7.5 The 98c NO-ceiling flag

CLA-210 reported NO ceilings at 98–99c under-hitting. On eligible sides here:

| Ask | n | Slates | Hit | Mean mid | Hit − mid (SE) |
|---|---:|---:|---:|---:|---:|
| 98c, all | 249 | 17 | 94.4% | 96.8% | −2.5 (1.0) |
| 98c, Dec 3–14 | 74 | 10 | 91.9% | 97.0% | −5.1 (2.1) |
| 98c, Dec 15–26 | 175 | 7 | 95.4% | 96.75% | −1.3 (1.0) |
| 97c | 372 | 18 | 97.0% | 96.0% | +1.1 (0.8) |
| 95–96c | 738 | 19 | 93.4% | 94.5% | −1.2 (0.8) |

The shortfall is concentrated in the first half, and the neighbouring 97c legs over-hit. Pooled, 97–98c legs hit 96.0% against a 96.3% mid. The flag is an advisory in the audit row and nothing more.

### 7.6 Ticket count budget on real tickets

413 tickets with every leg priced and graded, 44 slates, 14,598 legs, $744.67 staked. Mean 35.3 legs and 31.7 units per ticket; median 33 legs; largest 150.

**Parity with CLA-214** (independent build of the same quantity): tickets 413, slates 44, legs 14,598, misses 2,189, budget at ask − 1c 2,149.4, at asks 2,003.5, stake $744.67, clean 7, at most one miss 43, the 24 / 7 / 19 and 350 / 0 / 13 groups, and the Brier values 0.01630 and −0.00058 (SE 0.00047). All twelve match.

| Expected misses | Tickets | Staked | Clean | At most one miss | Mean forecast of at most one miss |
|---|---:|---:|---:|---:|---:|
| ≤ 1.68 | 24 | $42.28 | 7 | 19 (79%) | 0.703 |
| 1.68–3.0 | 39 | $100.52 | 0 | 11 (28%) | 0.256 |
| > 3.0 | 350 | $601.86 | 0 | 13 (3.7%) | 0.029 |

Chronological split at the median slate (Nov 27):

| Period | Group | Tickets | Clean | At most one miss | Forecast count |
|---|---|---:|---:|---:|---:|
| To Nov 26 (22 slates) | ≤ 1.68 | 12 | 5 | 9 | 7.6 |
| | > 3.0 | 93 | 0 | 8 | 3.4 |
| From Nov 27 (22 slates) | ≤ 1.68 | 12 | 2 | 10 | 9.3 |
| | > 3.0 | 257 | 0 | 5 | 6.9 |

Calibration of `p_le1_indep` by fifths (82–83 tickets each): forecast 0.2%, 0.8%, 2.4%, 5.7%, 35.7%; observed 1.2%, 1.2%, 7.3%, 3.6%, 38.6%.

Brier on "clean": product of asks 0.01630; budget 0.01572 (difference −0.00058, SE 0.00047); pair-adjusted 0.01573. The pair adjustment changes nothing measurable (+0.00001), as CLA-214 expected. It stays in the row because the range identity is exact arithmetic.

Structure found on these tickets: 56 same-ladder duplicates, 1,487 same-side pairs, 99 range pairs, 295 opposite-side pairs. 253 of the 413 tickets (50 of the 111 from Dec 21 on) contain at least one YES prop without `*PROT`; the module would have listed each as a `rule_block`.

In dollars: $601.86 of the $744.67 staked on these tickets, 81%, went on tickets budgeted above 3.0 misses. None of the 350 was clean and 13 had at most one miss.

### 7.7 Dabble 16-leg slips

78 slips, each exactly 16 legs, all six-sport leagues (NBA, NHL, NFL, NCAAF). Leg probabilities are CLA-111's walk-forward engine values.

- 24 slips carry `unpriced_legs` and are not budgeted. No slip is blocked for count or sport.
- 54 graded slips, 28 dates, Oct 21–Dec 25: **298 misses against 314.7 expected** (5.52 against 5.83 per slip). Mean squared error of the miss count: 5.63.
- 13 or more hits: forecast count 9.0, observed 14. Brier 0.1333 against 0.1921 for the in-sample base rate (25.9%).
- 16 of 16: forecast count 0.57, observed 0.
- Periods: to Nov 30, 30 slips, 5.41 expected against 5.53; December, 24 slips, 6.35 against 5.50.

Booster-leg counts on a slip:

| Legs at engine p ≥ 0.70 | Slips | Expected misses | Realised misses | Slips with 13+ hits |
|---|---:|---:|---:|---:|
| 8 or more | 9 | 3.04 | 2.89 | 8 |
| 4–7 | 2 | 5.52 | 4.50 | 0 |
| Fewer than 4 | 43 | 6.42 | 6.12 | 6 |

The mean slip had 0.98 legs at 80%+ and 2.98 at 70%+. The count of legs at 70%+ is the Dabble analogue of a booster count. It adds no information beyond `exp_miss`; it is the readable form of it. Nine slips is a small group.

### 7.8 Dec 26 and Dec 27 counts

**Dec 26, last quotes before tip.**

| Sport, class | GB-145 sides 80%+ / 90%+ | Eligible | Ladders | Units | Games | Unit misses / expected |
|---|---|---:|---:|---:|---:|---|
| NBA `PROP_CEILING_NO` | 499 / 286 | 483 | 345 | 98 | 8 | 3 / 4.67 |
| NHL `PROP_CEILING_NO` | 267 / 186 | 267 | 226 | 226 | 11 | 17 / 18.23 |
| NFL lines, 5 classes | 44 / 25 | 44 | 10 | 8 | 2 | 0 / 0.69 |

GB-145 reported 1,127 NBA, 429 NHL and 253 NFL sides at 80%+ for the same date. Those totals include YES sides, `*PROT` series and team markets and were taken at 5:00 PM PT with some games in play (CLA-172 section 3). The sources on disk hold none of the NBA or NHL team markets or `*PROT` quotes, so the table cannot be reproduced row for row. Of the sides that are on disk, 3,022 graded sides reduce to 794 eligible sides and 332 units.

**Dec 27, forward day (ungraded).** Quotes logged 6:08–8:13 AM PT, 19 games.

| Sport, class | Quoted | GB-145 sides 80 / 85 / 90 / 95%+ | Eligible | Ladders | Units | Units at 90 / 93 / 95%+ | Unit expected misses | Safest-rung slots at cap 2 |
|---|---:|---|---:|---:|---:|---|---:|---:|
| NBA `PROP_CEILING_NO` (12 games) | 744 | 486 / 363 / 220 / 60 | 486 | 405 | 123 | 103 / 59 / 30 | 9.10 | 206 |
| NHL `PROP_CEILING_NO` (7 games) | 106 | 85 / 64 / 35 / 11 | 77 | 75 | 75 | 22 / 11 / 3 | 9.93 | 44 |
| NBA `STD_PROP_YES` | 442 | 281 in band | 0 | — | — | — | — | — |

All 445 standard YES props are excluded by the `*PROT` rule. Sixteen NBA legs carry the 98c flag. `swap_depth`: NBA minimum 22, median 85; NHL minimum 6, median 47.

Capacity reading for the builder: 250 safest-rung placements at 90%+ are available to one wave. Ten tickets of twenty NO ceilings need 200 and fit. Fifteen need 300 and do not, so the wave must use fewer tickets or fewer legs, not tighter rungs. With the snapshot taken hours before tip, the afternoon count will differ.

These two files are the seed of the forward test in section 9: `shadow_legs_20261227.jsonl` (563 rows) and `shadow_counts_20261227.jsonl`.

### 7.9 Are line units independent within a game?

The unit key splits game lines into four families. This check asks whether two families on one game behave as two independent units. Sample: NCAAB lines (the only game lines with quotes on disk), one best side per game, family and class, standardised residuals against the mid, pairs within a game.

| Pair within one game | Pairs | Slates | Residual correlation (SE) | Both missed | Both missed if independent |
|---|---:|---:|---:|---:|---:|
| Total with spread | 1,673 | 19 | −0.006 (0.022) | 6 | 6.3 |
| Total with moneyline | 343 | 18 | −0.024 (0.041) | 2 | 2.6 |
| **Moneyline with spread** | 294 | 18 | **+0.344 (0.131)** | **11** | **1.7** |
| Total NO with total YES (a range) | 613 | 18 | −0.093 (0.018) | 0 | 3.6 |
| Spread NO with spread YES | 207 | 19 | +0.041 (0.047) | 1 | 0.6 |

- A tail total and an alt spread on the same game are independent. Counting them as two units is right.
- A total NO and a total YES on one game cannot both miss (0 of 613). The range identity of section 3.6 holds for lines as it does for props.
- **A moneyline and a spread on one game are one bet on the margin.** They missed together 11 times against 1.7 expected. Version 1 keys them as two units (`moneyline` and `spread`), which over-counts capacity and under-states ticket risk when both appear. The count rows are unaffected, because units are counted within a class. The ticket row is affected: it shows no pair for such a ticket.

**Changes specified for v1.1, not made here** (they alter keys in the port, fixtures and tests, and this session could not run the tests):

1. Merge `spread` and `moneyline` into one `margin` family in `unit_key`, and add the advisory `moneyline_with_spread_same_game`.
2. Restrict the `range` pair type to two legs on the same player, or the same game total. Version 1 labels any two same-series legs on one game as a `range`, including two team totals on different teams and two spreads on different teams. Most of those combinations can both miss (two NO spreads on opposite teams are the exception), so the exact both-hit identity does not apply to them. Only `p_clean_pair` is touched; no result in section 7 uses it for a conclusion (the pair-adjusted Brier differs from the independent one by 0.00001).

The evidence is NCAAB only; NBA, NHL and NFL lines need a quote source before the same test can run there.

---

## 8. How each consumer reads the output

| Consumer | Reads | Uses it for |
|---|---|---|
| Parlay builder | `cla262_booster_leg_v1`, `cla262_booster_counts_v1` | Candidate pool = rows with `is_safest_rung`. When the gate reports a rung at its wave cap, call `swap_candidates` and take the first unit not on the ticket. Check tickets × legs against `wave_slots_cap2_units_90` before building a wave |
| Dabble 16-leg builder | `cla262_dabble16_budget_v1` | Hard check of 16 legs; show `exp_miss`, `n_p70`, `p_ge_13` beside the slip |
| Pre-bet audit | `cla262_ticket_budget_v1` | Print `rule_blocks` (standing rules), then advisories, `exp_miss`, `p_le1_indep` and `stake_usd` |
| Post-mortem | Count rows with graded fields; ticket rows with `misses` | Unit z and dispersion per sport-class; budget against realised misses; `prot_floor_below_96c` split |

Attachment points, read and not edited:

- Wave exposure cap: `research/live_snipe/preplacement_gate.py:87-96` (`HARD_MAX_WAVE_EXPOSURE_PER_LEG = 2`), key built at lines 429–431 from player, base series, line and side, so a `*PROT` floor and its standard twin share one key. `validate_wave_exposure` starts at line 680.
- File sizes at 8:42 AM PT Dec 27: gate 4,060 lines (as in CLA-214's note), `scripts/place_combo.py` 2,745 (as in CLA-106's note), `research/preflight/prebet_audit.py` 1,567. The audit file was sized and not opened.

The module reads quote dictionaries and returns rows. It holds no state, opens no connection and has no dependency on the gate.

---

## 9. Promotion criteria

| Output | To shadow logging | To the audit display or builder input | To an enforced rule |
|---|---|---|---|
| Leg and count rows | **Ready.** Today's files are written | 20 graded slates per sport-class with 150+ units: unit z within ±2 using `max(1, dispersion)`, dispersion under 1.5. NBA NO stands at 18 slates, z −0.24, 0.70. NHL NO at 15 slates, −1.85, 1.55. Quotes must carry game state, and size when a source exists | Not proposed: a count is not a rule |
| `swap_candidates` | **Ready** | Already the standing rule. Confirm on 10 further slates that the pooled substitute beats the tighter rung by 8+ points and that depth is zero in under 1% of cases. Today: +13.2 (SE 1.0), 1 of 1,291 | The standing rule already binds. Promotion means the builder calls this function instead of hand selection |
| Wave capacity | **Ready** | Log planned tickets × legs against `wave_slots_cap2_units_90` for 10 waves; promote when no wave that fits the count needed a tighter rung | Not proposed |
| Ticket budget | **Ready** | CLA-214's bar, unchanged: 100 forward tickets on 15 slates with true mids, each fifth within 5 points, and the ≤ 1.68 group at 60%+ on "at most one miss". Replay: 79% (9 of 12, then 10 of 12) | Brier beats the product of asks by 2 SE on 300+ forward tickets. Today 1.2 SE |
| `prot_floor_below_96c` flag | **Ready** | 15+ dates and 1,000+ floor legs with the 80–95c band at least 3 points under its ask and the 96c+ band within 2 points of its ask. Today: 8 dates; 651 legs at 80–95c (−6.1 points) and 92 at 96c+ (+2.5) | A floor minimum of 96c would need the same test plus a check that enough 96c+ floors exist per slate. GB-145 counted 31 NBA `*PROT` YES sides at 90%+ on Dec 26; the count at 96c+ is not on disk |
| `exp_miss_prot_shadow` | Logged | Brier gain of 0.001+ at 2 SE on dates after Dec 26, at leg and at ticket level. Today: leg −0.0043 on two dates; ticket level over-corrects | Not proposed |
| `no_ceiling_98c_plus` flag | Logged | Shortfall of 2+ points at 2 SE on 10 further slates. Today: fading (−5.1 then −1.3) | Not proposed |
| Dabble budget | **Ready** | 30 further graded slips: realised misses within 10% of `exp_miss` in total, and `p_ge_13` Brier below the base rate | Only the 16-leg check binds, and it already does |

---

## 10. Verdicts against the brief's priorities

| Priority | Finding | Action |
|---|---|---|
| Winning each 90%+ leg | The mid is calibrated at 90%+ (93.68% against 93.46%, n = 7,703). No count or class shift improves it | Count and budget at the mid |
| Protected star floors | 96c+ floors: 92 of 92. Below 96c: 86.0% at 92.3c and 79.2% at 85.1c | Flag every floor below 96c; log the shadow shift |
| Right-tail breakouts (NO ceilings) | Safest rungs at 90%+ hit their mid (93.5% against 93.3%, n = 3,257). The next rung down hits 81% | Safest rung only; swap players at the cap |
| Independent tail totals and spreads | NCAAB line classes are calibrated at unit level (171 misses against 161.9). A total and a spread on one game are independent; a moneyline and a spread are not (section 7.9). NBA, NHL and NFL team markets have 44 quoted sides on disk | Classifier and counts are ready; merge moneyline and spread into one unit in v1.1; evidence for the other sports waits for a quote source |
| Dabble 16-leg accuracy | Expected misses 5.83 against 5.52 realised; 0.98 legs per slip at 80%+ | Show `exp_miss` and `n_p70` on every slip |
| Combo multiplier efficiency | `log_capacity_units` gives the posted multiple available from independent units. The swap costs 1.190x against 1.047x per leg | Report capacity; do not chase the tighter rung's multiple |
| Pre-bet and post-mortem audit | Budget groups separate real tickets in both halves; 81% of dollars went to tickets above 3.0 expected misses | Add the ticket row to the audit |

---

## 11. Not verified, and limits

- **Python was not executed in this session.** The runner refused `python3`. The `jq` stages are the executed prototype. The port's golden tests assert this report's values and will show any divergence the first time they run. See the status note at the end of this section.
- **Displayed size ≥ 5** is not on disk. Every count carries `size_checked: false`.
- **Game state.** All replay quotes are before tip, so the `live` state is exercised only by unit tests.
- **Class coverage.** Quote-level evidence covers NBA prop NO, NHL points NO (plus goals and assists on Dec 26), NCAAB lines and two NFL games. `*PROT` floors are covered by placed legs at asks only. NCAAF and MLB have no rows.
- **Outcomes** were taken from the upstream graders and not re-derived from box scores.
- **Ticket legs have no bid**, so the ticket budget uses ask − 1c.
- **"Clean" and "at most one miss" are leg counts**, not profit. Cash-outs, partial fills and the exact Protected Picks payout terms are not modelled.
- **The swap replay is a counterfactual.** It averages over every same-price substitute. It does not replay which substitute the builder would have picked, and it does not know which rungs were in fact capped on a given day.
- **The exposure cap** is read from gate constants. Whether a production wave applies further caps was not checked.
- **`*PROT` evidence rests on five large dates** in one week.
- **Dec 27 rows are ungraded** and were taken hours before tip.
- **The NCAAB scope conflict** (section 1) needs a decision from the owner of the standing rules.
- **Moneyline and spread on one game are keyed as two units in version 1** although section 7.9 shows they move together. Until v1.1, read `n_units` on a ticket holding both as one too many.
- **The `range` label is exact for player props and game totals only.** For two team totals or two spreads on different teams of one game, version 1 applies the same identity and `p_clean_pair` is wrong for that pair (section 7.9, change 2).
- No RFQ was sent, so the maker-side price of swapping players against dropping a rung was not measured.

**Port status.** `cla262_booster_counts.py` is 560 lines and `tests/test_cla262_booster_counts.py` is 402 lines with 27 tests: 20 hand-checkable examples, 2 parity tests against the executed stage 1 output on the fixture, and 5 golden-value tests against the replays. Neither file has been run: `python3 -c` was refused at the start of the session and `python3 cla262_booster_counts.py --selftest` was refused once at 8:55 AM PT, and neither was retried. I read the port against the executed `jq` stage by stage, including the tie rules of `max_by` and `min_by` and the group ordering, and found no difference in logic. I also worked the rung-rank, swap-depth and swap-candidate expectations by hand from the fixture and they agree with the test file. Two deliberate extensions go beyond the `jq`: `ticket_budget` uses the mid when a bid is supplied (the replay legs had none), and it leaves `misses` null until every leg is graded. First step for whoever picks this up: `python3 cla262_booster_counts.py --selftest`, then `--tickets` and `--replay`, and compare with sections 7.2 and 7.6.

---

## 12. Files

All under `research/claude_architect/reports/CLA-262_scripts/`.

| File | Rows | Content |
|---|---:|---|
| `cla262_booster_counts.py` | 560 lines | Python port of the five stages (stdlib only; not executed here) |
| `tests/test_cla262_booster_counts.py` | 402 lines | 27 tests: unit examples, fixture parity, golden values |
| `tests/fixture_quotes.jsonl`, `tests/fixture_expected_vet.jsonl` | 18 each | Fixture quotes and the executed stage 1 output for them |
| `stage1_vet.jq` … `stage5_dabble16.jq`, `bt_leg_calibration.jq` | — | The executed program bodies |
| `legs_panel.jsonl` | 34,514 | Stage 1 output, Dec 3–26, with outcomes |
| `shadow_counts_replay.jsonl` | 167 | Stage 2 output per slate × sport × class, graded |
| `swap_replay.jsonl`, `res_swap.json` | 1,291 | Stage 3 cases and summary |
| `shadow_ticket_budget_replay.jsonl` | 413 | Stage 4 output on real tickets, graded |
| `shadow_dabble16_replay.jsonl` | 78 | Stage 5 output on Dabble slips |
| `res_leg_calibration.json` | — | Section 7.1 tables |
| `legs_d27.jsonl` | 1,295 | Stage 1 output for today's quotes |
| `shadow_legs_20261227.jsonl` | 563 | `cla262_booster_leg_v1`, forward day |
| `shadow_counts_20261227.jsonl` | 4 | `cla262_booster_counts_v1`, forward day |
| `README.md` | — | Builds, check values, traps |
