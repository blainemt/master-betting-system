# CLA-305 scripts: booster-leg counts, version 1.1

Support files for `../cla-305_implementation_prototype_follow_through_on_report_cla_262_im.md` (follow-through on CLA-262, GB-145 section 2).

Shadow and research only: no database, no network call, no RFQ, no order, no production edit. Everything was computed on 2026-12-27 with single-line inline `jq`.

**The Python was not executed.** The runner refused `python3` at the start of the session, so `cla305_booster_counts_v11.py` and `tests/test_cla305_booster_counts_v11.py` have never run. Every number here and in the report came from the `jq` programs. The expected files under `tests/` are `jq` outputs, so the parity tests will show any difference between the port and the `jq` the first time they run.

**Holdout lock.** No result for a game dated Dec 27, 2026 or later was read. `shadow_wave_alloc_20261227.jsonl` is built from quotes logged before tip and stays ungraded (`misses: null`, `graded: false`) until the owner opens that date.

Paths that start with `CLA-` are under `research/claude_architect/reports/`.

## Files

| File | Rows | Content |
|---|---:|---|
| `cla305_booster_counts_v11.py` | — | Stdlib-only port: `vet_v11`, `ticket_budget_v11`, `ticket_budget_rows`, `wave_alloc`, `wave_meta`, `wave_ticket_rows`, `forward_rows`, `replay_rows`, `swap_candidates_v11`; CLI `--selftest`, `--replay`, `--tickets`, `--forward`. Not executed |
| `tests/test_cla305_booster_counts_v11.py` | — | unittest: fixture parity with the `jq` outputs, hand-checkable examples, allocator invariants, golden replay values. Not executed |
| `tests/fixture_quotes_v11.jsonl` | 28 | The 18 CLA-262 fixture quotes plus `fixture_quotes_v11_extra.jsonl` (10 line and MLB quotes) |
| `tests/fixture_expected_vet_v11.jsonl` | 28 | Stage 1 v1.1 output on those quotes (executed) |
| `tests/fixture_tickets_v11.jsonl` | 20 | Ticket-legs for seven fixture tickets F1–F7 |
| `tests/fixture_expected_tickets_v11.jsonl` | 7 | Stage 4 v1.1 output on them (executed) |
| `tests/fixture_quotes_v11_timed.jsonl`, `tests/fixture_expected_vet_v11_timed.jsonl` | 3, 3 | MLB quotes whose game code carries a start time, and stage 1 v1.1 output on them (executed) |
| `tests/fixture_tickets_v11_timed.jsonl`, `tests/fixture_expected_tickets_v11_timed.jsonl` | 2 tickets, 2 | Tickets F8 (nested margin pair) and F9 (range) on a timed game code, and stage 4 v1.1 output (executed) |
| `tests/fixture_expected_swap_v11.jsonl` | 2 | Stage 6b output for the capped unit `26DEC26DETCHI|DETATHOMPSON9` (executed) |
| `tests/fixture_expected_alloc_v11.jsonl` | 8 | Stage 6 output on the vetted fixture with three tickets of two legs (executed; see below) |
| `stage1_vet_v11.jq` | 1 line | Stage 1 v1.1: v1 plus the `margin` unit, `var`, `dir`, `th`, `unit_family` |
| `stage4_ticket_budget_v11.jq` | 1 line | Stage 4 v1.1: per-variable nested and range arithmetic |
| `stage6_wave_alloc_replay.jq` | 1 line | Wave allocator, replay form (three policies, three tie-breaks, two shapes) |
| `stage6_wave_alloc_forward.jq` | 1 line | Wave allocator, forward form (`cla305_wave_meta_v1`, `cla305_wave_alloc_v1`) |
| `stage6b_swap_candidates.jq` | 1 line | Ordered substitutes for a capped unit (`cla305_swap_candidate_v1`) |
| `bt_*.jq` | 1 line each | Analysis programs (list below) |
| `wave_rung_audit.jsonl` | 8,505 | One row per slate × ladder on real tickets: safest rung used and tighter rungs used, with ticket counts, asks, outcomes |
| `ticket_legs_rung.jsonl` | 18,202 | Every real ticket-leg with its wave (placement times within 10 minutes), rung rank within the wave, and the safest rung's outcome and ask |
| `wave_alloc_replay.jsonl` | 5,940 | Replay tickets: 18 NBA and 15 NHL slates × 3 policies × 3 tie-breaks × 2 shapes |
| `shadow_wave_alloc_20261227.jsonl` | 44 | Forward seed for Dec 27 (4 meta rows, 40 ticket rows), ungraded |
| `shadow_ticket_budget_replay_v11.jsonl` | 413 | Stage 4 v1.1 rows (`cla305_ticket_budget_v1_1`) for the real tickets with every leg priced |

## How each file was built

A saved `.jq` file cannot be run from disk in this runner (`jq -f` and module loading are refused). Each body was pasted inline between single quotes; `<x.jq>` below means the body of that file.

- `tests/fixture_quotes_v11.jsonl`: `cat CLA-262_scripts/tests/fixture_quotes.jsonl tests/fixture_quotes_v11_extra.jsonl`.
- `tests/fixture_expected_vet_v11.jsonl`: `jq -c '<stage1_vet_v11.jq>' tests/fixture_quotes_v11.jsonl`.
- `tests/fixture_expected_tickets_v11.jsonl`: `jq -s -c '<stage4_ticket_budget_v11.jq>' tests/fixture_tickets_v11.jsonl`.
- `tests/fixture_expected_vet_v11_timed.jsonl` and `tests/fixture_expected_tickets_v11_timed.jsonl`: the same two commands with the timed file appended as a second input; the timed rows are the last 3 and the last 2 of the output.
- `shadow_ticket_budget_replay_v11.jsonl`: `jq -s -c '<stage4_ticket_budget_v11.jq>' CLA-206_scripts/tl2.jsonl`.
- `tests/fixture_expected_swap_v11.jsonl`: `jq -s -c '<stage6b_swap_candidates.jq>' tests/fixture_expected_vet_v11.jsonl`.
- `tests/fixture_expected_alloc_v11.jsonl`: `jq -s -c '<stage6_wave_alloc_forward.jq>' tests/fixture_expected_vet_v11.jsonl` with five substitutions, because the fixture rows carry `slate` and no `d`: `group_by([.slate, .sport])` and `slate: $g[0].slate`; `alloc($csw; 3; 2; 2; $P.ucap)`; `T: 3, L: 2`, `slots_needed: 6`, `short_legs: (6 - …)`, `fits: (… == 6)`, `[3, $P.ucap, (2 * .)]`, ticket `short_legs: (2 - …)`; `asof: null`.
- `wave_alloc_replay.jsonl`: `jq -s -c '<stage6_wave_alloc_replay.jq>' CLA-262_scripts/legs_panel.jsonl`.
- `shadow_wave_alloc_20261227.jsonl`: `jq -s -c '<stage6_wave_alloc_forward.jq>' CLA-262_scripts/legs_d27.jsonl` (quotes logged 6:08–8:13 AM PT, each before its own tip).
- `wave_rung_audit.jsonl`: `jq -s -c '<bt_rung_audit_extract.jq>' CLA-206_scripts/tl2.jsonl`.
- `ticket_legs_rung.jsonl`: `jq -s -c '<bt_ticket_legs_rung.jq>' CLA-206_scripts/tl2.jsonl`.

Analysis programs and their inputs:

| Program | Input | Output |
|---|---|---|
| `bt_rung_audit_summary.jq` | `wave_rung_audit.jsonl` (`-s`) | Slate-level rung use: all, December, Dec 21–26, by class |
| `bt_rung_copies_slate.jq` | `wave_rung_audit.jsonl` (`-s`) | Copies of one rung per slate against two |
| `bt_wave_rung_summary.jq` | `ticket_legs_rung.jsonl` (`-s`) | Rung drops inside a wave and the ticket-level counterfactual |
| `bt_wave_overcap.jq` | `ticket_legs_rung.jsonl` (`-s`) | Legs on more than two tickets of one wave, by period |
| `bt_margin_unit.jq` | `CLA-262_scripts/legs_panel.jsonl` (`-s`) | NCAAB margin units under v1 and v1.1 keys |
| `bt_pair_identity.jq` | `CLA-262_scripts/legs_panel.jsonl` (`-s`) | Nested and range identities on NCAAB totals and margins |
| `bt_units_cross_class.jq` | `CLA-262_scripts/legs_panel.jsonl` (`-s`) | Units per sport: by class, distinct v1, distinct v1.1 |
| `bt_pool_prot_floors.jq` | `CLA-297_scripts/shadow_pool_legs_latest_1352.jsonl` (`-s`) | Protected floors by ask band in the 1:52 PM PT pool (quotes only) |
| `bt_alloc_summary.jq` | `wave_alloc_replay.jsonl` (`-s`) | Per sport, shape, policy, tie-break; first row counts duplicate tickets |
| `bt_alloc_paired.jq` | `wave_alloc_replay.jsonl` (`-s`) | Slate-paired differences, switch minus drop |
| `bt_alloc_concentration.jq` | `wave_alloc_replay.jsonl` (`-s`) | Unit concentration per wave (hash tie-break) |
| `bt_v1_v11_compare.jq` | `cat CLA-262_scripts/shadow_ticket_budget_replay.jsonl shadow_ticket_budget_replay_v11.jsonl \| jq -s -c` | v1 against v1.1 ticket rows |

`bt_v1_v11_compare.jq` and `bt_wave_overcap.jq` were written by the file-saving fork from a description of the main thread's programs and each was run once by the fork; their check values below are from those runs. Every other `.jq` file is the body of a command run by the main thread, copied character for character.

Array columns of `bt_alloc_summary.jq`: sport, legs per ticket, policy, tie-break, slates, tickets, full tickets, legs, tighter-rung legs, mean probability, hit rate, date-clustered SE of hit minus probability, expected misses per ticket, realised misses per ticket, clean tickets, predicted clean tickets, tickets with at most one miss, mean posted multiple at asks, mean of (clean × posted multiple).

Array columns of `bt_alloc_concentration.jq`: sport, legs per ticket, policy, slates, tickets with two or more misses, mean share of a wave's tickets hit by its worst single unit, slates where that share is one half or more, median units used, mean of the most tickets on one unit, slates with a short wave, legs short.

## Check values (jq outputs)

| Quantity | Value |
|---|---|
| Stage 1 v1.1, fixture | 28 rows. `KXNCAAMBSPREAD-…-UNC12` NO and `KXNCAAMBGAME-…-DUKE` YES: one unit `26DEC27DUKEUNC|margin`, one `var`, both `dir` +1. `KXNFL1HSPREAD-…-BAL3` NO: same unit, `var` `…|margin|1H`, `dir` −1. Two NFL team totals: one unit, two `var` |
| Stage 4 v1.1, fixture | F1 6 legs, 3 units, 4 variables, nested 1, range 1, same side 1, opposite 1, expected misses 0.48, clean 0.6052 independent and 0.6370 paired, at most one miss 0.9235, posted 1.548 (equal to CLA-262 section 5.2). F2 0.6396 and 0.7140. F3 0.8190 both, one unmeasured pair. F4 0.7896 and 0.78. F5 0.7921 and 0.78. F6 0.7308 both, one unmeasured pair. F7 paired 0, block `contradictory_pair` |
| Timed game codes and the gate advisory | Stage 1: the 28 untimed fixture rows are byte-identical before and after the time strip; the three timed MLB rows come out `dir` +1, +1, −1. Stage 4: F8 (timed, nested) paired 0.85 with `gate_cos104_same_side_game_line_stack`; F9 (timed, range) paired 0.77 without it; F2 carries the advisory. On the 413 real tickets the advisory fires on 5 ($7.18 staked; Nov 3, Nov 11, Dec 23) and no other column moves |
| Stage 4 v1.1 against v1, 413 real tickets | Units 13,094 to 13,079 (11 tickets change). Range pairs 99 to 16. Same-ladder 56, nested 56 (2 tickets). Same-side 1,487 to 1,469; opposite 295 to 283. Unmeasured line pairs 128 on 32 tickets. Moneyline with spread on one game: 10 tickets. Contradictory pairs: 0. Expected misses identical. `p_clean_pair` differs on 40 tickets. Brier on clean: asks 0.016298, independent 0.015719, v1 pair 0.015729, v1.1 pair 0.015737. Sum of clean forecasts: 12.617 independent, 12.655 v1, 12.699 v1.1, against 7 clean tickets |
| Margin unit, NCAAB, graded eligible lines | Units by class 1,074 (65 misses against 62.61, z +0.32); v1 family units 867 (51 against 46.65, z +0.67); v1.1 margin units 688 (33 against 28.47, z +0.87). Games with a moneyline unit and a spread unit: 179; both missed 3 against 0.70 expected |
| Units across classes | NBA 1,555 / 1,555 / 1,555 (sum by class / distinct v1 / distinct v1.1); NHL 1,626 on all three; NCAAB 2,352 / 1,532 / 1,353; NFL 8 / 5 / 4 |
| Pair identities, NCAAB, all pairs on one variable | Total, range: 7,247 pairs, both missed 0 (independence predicts 97.5), both hit 5,556 against 5,566.8 exact and 5,664.3 independent. Total, nested: 6,190 pairs, both hit 5,318 against 5,292.3 and 4,860.5; both missed 494 against 509.7 and 78.0. Moneyline with spread, range: 524 pairs, both missed 0 (4.3); both hit 442 against 428.8 and 433.1. Moneyline with spread, nested: 478 pairs, both hit 423 against 420.1 and 394.1; both missed 29 against 30.3 and 4.3. Spread with spread, range: 5,031 pairs, both missed 0 (39.7); both hit 4,178 against 4,140.6 and 4,180.3. Spread with spread, nested: 3,789 pairs, both hit 3,333 against 3,310.8 and 3,144.6; both missed 178 against 193.0 and 26.8 |
| Rung use by slate, real tickets | 8,505 slate-ladders, 900 with two or more rungs on 39 slates. Ticket-legs: 1,886 on the safest rung used, 1,726 on tighter rungs (1,089 rungs). Unique rungs: safest hit 0.8856 at a 0.8952 ask, tighter 0.7493 at 0.7921. Tighter rung missed while the safest hit: 212 ticket-legs. Safest rung on two or more tickets in 395 ladders, on one ticket in 505. December: 521 ladders, 15 slates, 0.9136 against 0.7739. Dec 21–26: 292 ladders, 5 slates, 0.9247 against 0.8006 |
| Rung use by slate, by class | Prop NO: 260 ladders, safest 0.9538 (ask 0.9193), tighter 0.7948 (0.8026). Prop YES: 215, 0.8930 (0.9012), 0.6897 (0.7507). Line NO: 201, 0.8756, 0.7838. Line YES: 224, 0.8080, 0.7273 |
| Rung copies per slate, Dec 3–26 | 5,271 rungs; 1,209 on more than two tickets, 308 on more than five, largest 22, mean 2.03. Ticket-legs above two: 1,014 of 3,079 (Dec 3–14), 193 of 1,842 (Dec 15–20), 2,061 of 5,774 (Dec 21–26) |
| Waves | 18,202 ticket-legs, 561 tickets, 241 waves (111 of one ticket, 56 of two, 35 of three; largest 18). 640 ticket-legs sit on a tighter rung than another ticket of the same wave |
| Rung drops inside a wave | 12,009 wave-ladders, 441 with two or more rungs (55 waves); the safest rung was on two or more tickets in 82. Tighter ticket-legs: 640, hit 0.7828 at a 0.8060 ask; the safest rung in the same wave hit 0.8797 at 0.8928; 62 lost while the safest rung hit; 0 cases of a tighter rung hitting when the safer one missed. With the safest rung on two or more tickets: 200, hit 0.84 against 0.90. Otherwise: 440, 0.7568 against 0.8705 |
| Ticket-level counterfactual | 145 of 561 tickets held a tighter rung ($221.97 staked). Clean 0 and 0 with the safest rung substituted; at most one miss 6 and 10; 45 tickets improve; misses 818 to 756. Dec 21–26: 38 tickets ($83.93), at most one miss 1 and 2, misses 204 to 188 |
| Legs on more than two tickets of one wave | Before Dec 3: 155 waves, 5,936 wave-legs, 221 above two, 236 of 7,176 ticket-legs above the cap, largest 4. Dec 3–14: 25 waves, 1,880, 270, 828 of 3,176, largest 11. Dec 15–20: 27 waves, 1,621, 45, 45 of 1,895, largest 3. Dec 21–26: 36 waves, 3,886, 526, 803 of 5,882, largest 6 |
| Allocator replay, NBA, 10 × 10, hash | Drop: 180 tickets, 1,762 legs, 799 on tighter rungs, probability 0.9096, hit 0.8922, 51 clean (71.4 predicted), 125 with at most one miss, posted 2.43. Switch: 1,740 legs, 0.9523, 0.9546, 113 clean (113.0), 168, posted 1.48. Switch with unit cap two: 1,490 legs, 0.9541, 0.9544, 122 clean (122.4), 170, posted 1.37. Duplicate tickets: 0 |
| Allocator replay, other cells | NBA 10 × 20, hash: drop 3,287 legs, 27 clean (32.2), 71; switch 2,956 legs, 68 clean (74.0), 137; unit cap two 2,276 legs, 98 clean (95.2), 157. NHL 10 × 10, hash: drop 994 legs (92 tighter), 87 clean; switch 964 legs, 94 clean (94.2). Clean counts across the three tie-breaks, NBA 10 × 10: switch 112–115, drop 51–69 |
| Paired by slate, NBA 10 × 10, hash, switch minus drop | Leg hit rate +0.0627 (SE 0.0068, 18 slates); clean rate +0.3444 (0.048); at most one miss +0.2389 (0.0436); 17 slates up, 0 down; Dec 3–14 +0.29 (0.057), Dec 15–26 +0.4125 (0.079). Dec 26: switch 94 of 100 legs, 6 clean; drop 90, 2 clean. Other tie-breaks: clean +0.2556 and +0.30 |
| Concentration, NBA 10 × 10, hash | Drop: 55 tickets with two or more misses, worst unit on 43% of a wave's tickets, 4 slates at one half or more, 23 units, 8.3 tickets on the busiest unit. Switch: 12, 21%, 0, 36, 5.9; short on 1 slate (60 legs). Unit cap two: 10, 14%, 0, 50, 2.0; short on 8 slates (310 legs) |
| Stage 6b, fixture | Capped `26DEC26DETCHI|DETATHOMPSON9` (best mid 0.975): rank 1 `KXNBAAST-…-PHXDBOOKER1-10` (mid 0.945, distance 0.03), rank 2 `KXNBAPTS-…-DALKTHOMPSON31-25` (0.92, 0.055) |
| Stage 6, fixture (3 tickets of 2 legs) | 4 safest rungs at 90%+ on 3 units; ticket 0 rebounds 10 and assists 10; ticket 1 rebounds 10 and points 25; ticket 2 assists 10 and points 25; `slots_unit_cap` 7 without a unit cap and 6 with it; one tighter rung not offered |
| Dec 27 seed (ungraded) | NBA: 173 safest rungs at 90%+ on 103 units; ten tickets of ten fit; 43 units used and at most 4 tickets on one unit (50 and 2 with the unit cap); 6.27 expected clean tickets (6.19); 81 tighter rungs not offered. NHL: 22 units, 44 of 100 places filled, 56 short |
| Protected floors in the 1:52 PM PT pool (quotes only) | 471 rows, 361 protected YES floors: 165 below 90c (113 units), 151 at 90c to under 96c (103 units), 45 at 96c and above (42 units, 15 games; 41 NBA and 4 NFL). Of the 45, 36 have a width of 4c or less, on 34 units |

## Traps

- **Duplicate tickets from a fixed deal order.** The first allocator gave each copy to the least-loaded ticket with ties to the lowest index. Copies one and two of every rung then landed on tickets 0 and 1, then 2 and 3, and so on, so a ten-ticket wave was five tickets twice (every clean count was even). The saved stage starts copy `k` of candidate `j` at ticket `(j + k × (1 + floor(j / T))) mod T`. `bt_alloc_summary.jq` prints `dup_ticket_pairs`; it is 0.
- **MLB game codes carry a start time.** `KXMLBGAME-26SEP231905TBNYY-NYY`: date, four digits of time, then the teams. Testing `game[7:]` against the team letters reads both teams as second-listed and turns a nested margin pair into a range. Stages 1 and 4 and the port strip `^[0-9]{4}` first. The fork saved both stage files before this fix; the main thread patched the two files, the port and the tests afterwards, and re-ran both patched bodies against the fixtures.
- **The gate advisory is not the gate.** `gate_cos104_same_side_game_line_stack` fires when two margin legs of one game point the same way. Production CoS-104 (`preplacement_gate.py`, `validate_same_side_game_line_stacking`) covers GAME and SPREAD series only; the advisory also counts RACE and WINMARGIN, and it is display-only.
- **Timestamps with a space.** Some `ts` values in `tl2.jsonl` read `2026-12-25 16:50:59`. `fromdateiso8601` rejects them; replace the space with `T` first.
- **`index` inside a pipe.** `($cfg.used_units|index(.unit))` evaluates `.unit` against the array. Bind the row first: `. as $r | … index($r.unit)`.
- **Holdout lock.** Dec 27 rows are quotes only. Do not join them to results.
- **`jq` programs cannot run from a file here.** `jq -f`, `jq -L … import` and `jq "$(cat file)"` are refused. Paste the body inline; keep apostrophes, `#`, the substring `git` and the bare word `env` out of programs. One command above roughly 10,000 characters is refused.
- **`max_by` and `min_by` ties.** `max_by` returns the last maximal element and `min_by` the first minimal one. The port uses `max_by_last` and `min_by_first`.
- **Rounding.** `jq` `round` is half away from zero. The port uses `jq_round`.
- **Slate-level and wave-level counts differ.** The gate's cap of two tickets per leg applies to one wave. A slate holds several waves, so a rung on more than two tickets across a slate is not by itself a breach. Waves here are tickets placed within 10 minutes of each other, which is an approximation of the placer's own grouping.
- **Alphabetical tie-break (from CLA-262).** Mids sit on a half-cent grid, so a ticker tie-break picks one stat almost every time. The allocator's default tie-break is a hash of the ticker; `tk` and `tkd` are kept to show the spread.

## Reading notes on the saved programs

- `tighter_rungs_not_offered` in `cla305_wave_meta_v1` counts every eligible rung of rank two or more on the slate, on any ladder, including ladders whose safest rung is under 90%. It is not limited to ladders the wave used.
- `slots_rung_cap` and `slots_unit_cap` are upper bounds. The first ignores the rule of one leg per unit per ticket.
- `stage6b_swap_candidates.jq` takes the capped unit's sport and class from that unit's best-mid eligible row. If a unit has eligible rows in two classes, pass rows of one class.
- A margin leg's `dir` is set relative to the first team in the game code, tested with `startswith` on the letters of the token after an optional four-digit start time is stripped. A token with no letters is treated as the first team.
- `TOTALPRECISE` shares a variable with `TOTAL`. That is right only if it is an over/under contract; it was not checked against a contract description.
- The replay drops rows without an outcome before allocating, so its candidate set is the graded subset of each slate.

## Where the port differs from the jq

- `ticket_budget_v11(legs, use_mid_when_bid=True)` uses the mid when a leg carries a bid. The default mirrors the `jq` (ask minus 1c).
- `wave_meta` computes `tighter_rungs_used` from the allocation; the forward `jq` writes the constant 0 because it runs only the two switch policies.
- `forward_rows` takes `asof`, `T`, `L`, `cap` and the slate field as arguments; the `jq` has them as literals.
- `replay_rows` and `forward_rows` never grade: `misses` in `cla305_wave_alloc_v1` rows is always null.
