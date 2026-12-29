# CLA-269 scripts: all-sport booster engine prototype

Support files for `../cla-269_implementation_prototype_4_blueprint_all_sport_booster_engin.md` (GB-145 section 4, "Blueprint: all-sport booster engine").

Shadow and research only: no network call, no database, no RFQ, no order, no production file touched.

## What ran and what did not

- **Ran:** every stage and every backtest as a single-line inline `jq` program on 2026-12-27. All numbers here and in the report come from those runs.
- **Did not run:** `cla269_booster_engine.py` and `tests/test_cla269_booster_engine.py`. The runner refused `python3 -c "print(1)"` twice in this session (once at the start, once before the port was written). The port and its tests are unexecuted; the jq stages are the reference until someone runs `python3 cla269_booster_engine.py --selftest` and `python3 -m unittest tests/test_cla269_booster_engine.py -v` from this folder.
- A saved `.jq` file cannot be executed from disk here (`jq -f` and module loading are refused). Each body was pasted inline between single quotes.

Paths that start with `CLA-` are under `research/claude_architect/reports/`.

## Files

| File | Rows | Content |
|---|---:|---|
| `stage1_score.jq` | 1 line | Leg scoring: module, engine probability, tier, blocks, monitors. Input is a CLA-262 stage-1 (`vet`) row. Schema `cla269.booster_engine.leg.v1` |
| `stage2_build.jq` | 1 line | Pool (safest rung per ladder, one leg per unit, ranked), least-loaded ticket assembly, ticket rows, with the eight replay configs. Schema `cla269.booster_engine.ticket.v1` |
| `stage3_audit_legs.jq` | 1 line | Ask-only scoring (`vet0` then `score0`) of the legs of real placed tickets |
| `stage4_audit.jq` | 1 line | Pre-bet audit, one row per ticket. Schema `cla269.booster_engine.audit.v1` |
| `stage5_dabble16.jq` | 1 line | Dabble 16-leg selector, one row per slate. Schema `cla269.booster_engine.dabble16.v1` |
| `bt_leg_calibration.jq` | 1 line | Leg-level hit rate, calibration and Brier by scope, tier, fold, sport and module |
| `bt_pool_diagnostics.jq` | 1 line | Pool calibration by kappa band, quote width and class, both scopes |
| `bt_ticket_summary.jq` | 1 line | Ticket replay summary per config and fold, with slate-level dispersion |
| `bt_prot_walkforward.jq` | 1 line | Walk-forward haircut test for protected YES floors |
| `bt_prot_haircut_state.jq` | 1 line | Haircut state at the Dec 26 close and hits by cent |
| `bt_audit_summary.jq` | 1 line | Audit replay summary by verdict, miss-budget band and reason |
| `bt_dabble16_summary.jq` | 1 line | Summary over `shadow_dabble16_replay.jsonl` |
| `cla269_booster_engine.py` | 878 lines | Stdlib-only Python port of the five stages. **Not executed** |
| `tests/test_cla269_booster_engine.py` | about 540 lines | unittest file, groups (a) to (g). **Not executed** |
| `eng_legs_panel.jsonl` | 34,514 | Stage-1 rows for the CLA-262 panel (Dec 3–26, 22 slates), graded |
| `shadow_legs_20261227.jsonl` | 1,295 | Stage-1 rows for the Dec 27 slate (quotes 06:08–08:13 PT), ungraded, with `t` and `tip` |
| `shadow_tickets_replay.jsonl` | 1,049 | Stage-2 ticket rows, eight configs, 17 slates each (N2: 16) |
| `shadow_tickets_20261227.jsonl` | 16 | Stage-2 rows for Dec 27, configs `LIVE_K1` and `LIVE_K5`, ungraded: the forward-test seed |
| `audit_legs_replay.jsonl` | 10,953 | Stage-3 rows: every leg of 277 real tickets, Dec 3–26 |
| `shadow_audit_replay.jsonl` | 277 | Stage-4 rows for those tickets |
| `shadow_dabble16_replay.jsonl` | 39 | Stage-5 rows, one per Dabble slate (written by the main thread after the event-key fix) |
| `tests/fixture_vetted_in.jsonl` | 18 | Copy of `CLA-262_scripts/tests/fixture_expected_vet.jsonl` (stage-1 input) |
| `tests/fixture_expected_score.jsonl` | 18 | Stage-1 jq output on that fixture |
| `tests/fixture_pool_in.jsonl` | 3,022 | Dec 26 rows of `eng_legs_panel.jsonl` (stage-2 input) |
| `tests/fixture_expected_tickets.jsonl` | 16 | Stage-2 jq output on that fixture, configs K1 and K3 |
| `tests/fixture_audit_legs.jsonl` | 15 | Legs of three real tickets from `audit_legs_replay.jsonl` |
| `tests/fixture_expected_audit.jsonl` | 3 | Their stage-4 rows |
| `tests/fixture_dabble_in.jsonl` | 23 | `CLA-111_scripts/wf_legs.jsonl` rows dated 2026-11-03 (11 with no event id) |
| `tests/fixture_expected_dabble.jsonl` | 1 | The stage-5 row for that slate |

## How each file was built

- `eng_legs_panel.jsonl`: `jq -c '<stage1_score.jq>' CLA-262_scripts/legs_panel.jsonl`.
- `shadow_legs_20261227.jsonl`: `jq -c '<stage1 defs>; score + {t: .t, tip: .tip}' CLA-262_scripts/legs_d27.jsonl` (the same defs; only the last expression differs).
- `tests/fixture_expected_score.jsonl`: `jq -c '<stage1_score.jq>' CLA-262_scripts/tests/fixture_expected_vet.jsonl`.
- `shadow_tickets_replay.jsonl`: `jq -s -c '<stage2_build.jq>' eng_legs_panel.jsonl`.
- `shadow_tickets_20261227.jsonl`: `jq -s -c '<stage2 defs>; [<LIVE_K1>, <LIVE_K5>] as $cfgs | <same tail>' shadow_legs_20261227.jsonl`. The live run swaps the config list for `{id: "LIVE_K1", scope: "kalshi", rank: "kappa", T: 8, B: 0.69, C: 1, L: 16, graded: false, minlegs: 4}` and `{id: "LIVE_K5", …, B: 0.357, …}`; `graded: false` keeps ungraded legs in the pool.
- `tests/fixture_pool_in.jsonl`: `jq -c 'select(.d == "2026-12-26")' eng_legs_panel.jsonl`.
- `tests/fixture_expected_tickets.jsonl`: `jq -s -c '<stage2 defs>; [<K1>, <K3>] as $cfgs | <same tail>' tests/fixture_pool_in.jsonl`.
- `audit_legs_replay.jsonl`: `jq -c '<stage3_audit_legs.jq>' CLA-206_scripts/tl2.jsonl`.
- `shadow_audit_replay.jsonl`: `jq -s -c '<stage4_audit.jq>' audit_legs_replay.jsonl`.
- `tests/fixture_audit_legs.jsonl`, `tests/fixture_expected_audit.jsonl`: `jq -c 'select(.ticket == "S2026KMZ2JKG2G3275DN4" or .ticket == "S2026Q4YEAVWZLCCJNAY2" or .ticket == "S2026JA5MVF4SDIZGPESG")'` on the two files above.
- `shadow_dabble16_replay.jsonl`: `jq -s -c '<stage5_dabble16.jq>' CLA-111_scripts/wf_legs.jsonl`.
- `tests/fixture_dabble_in.jsonl`, `tests/fixture_expected_dabble.jsonl`: `jq -c 'select(.date == "2026-11-03")'` on `CLA-111_scripts/wf_legs.jsonl` and on `shadow_dabble16_replay.jsonl`.
- Summaries: `jq -s -c '<bt_leg_calibration.jq>' eng_legs_panel.jsonl`; `jq -s -c '<bt_pool_diagnostics.jq>' eng_legs_panel.jsonl`; `jq -s -c '<bt_ticket_summary.jq>' shadow_tickets_replay.jsonl`; `jq -s -c '<bt_prot_walkforward.jq>' CLA-261_scripts/replay_in_prot.jsonl`; `jq -s -c '<bt_prot_haircut_state.jq>' CLA-261_scripts/replay_in_prot.jsonl`; `jq -s -c '<bt_audit_summary.jq>' shadow_audit_replay.jsonl`; `jq -s -c '<bt_dabble16_summary.jq>' shadow_dabble16_replay.jsonl`.

## Was the saved text the text that ran?

The stage files were typed into this folder after the runs, so each saved body was pasted inline once more and its output compared byte for byte (`cmp`) with the output of the original run:

| Saved file | Re-run on | Result |
|---|---|---|
| `stage1_score.jq` | the 18-row fixture | identical to `tests/fixture_expected_score.jsonl` |
| `stage2_build.jq` (config list cut to K1, K3) | the Dec 26 rows | 16 rows identical to the Dec 26 K1 and K3 rows of `shadow_tickets_replay.jsonl` |
| `stage3_audit_legs.jq` | all of `CLA-206_scripts/tl2.jsonl` | 10,953 rows identical to `audit_legs_replay.jsonl` |
| `stage4_audit.jq` | the three-ticket fixture | identical to the three rows of `shadow_audit_replay.jsonl` |
| `stage5_dabble16.jq` | all of `CLA-111_scripts/wf_legs.jsonl` | 39 rows identical to `shadow_dabble16_replay.jsonl` |
| `bt_dabble16_summary.jq` | `shadow_dabble16_replay.jsonl` | ran once as saved; values below |

The other `bt_*.jq` files were saved from the executed text and not re-run from the saved copy. `bt_leg_calibration.jq` and `bt_pool_diagnostics.jq` ran before the final stage-1 change (protected floors priced at mid from 96c and at ask − 6c below it); the panel holds no protected-floor row, so their outputs do not depend on that change.

All twelve `.jq` files: one line each, no apostrophe, no hash character (checked with `jq -R -s` over the concatenated files: 12 lines, 0 and 0).

## Check values (jq outputs; test group (f) asserts the ones it can read from the saved output files)

| Quantity | Value |
|---|---|
| Stage 1, panel | 34,514 rows; core 8,025, filler 7,381, watch 943, out 18,165; `kalshi_ok` 8,192; 22 slates; 34,125 graded |
| Stage 1, fixture | 18 rows: core 8, watch 1, filler 1, out 8 |
| Stage 1, Dec 27 | 1,295 rows. NBA: core 204, filler 266, watch 16, out 700. NHL: core 35, filler 50, out 24. 19 games with a core leg |
| Leg calibration, Kalshi scope | core 3,779 legs on 19 slates: hit 0.9293, p 0.9229, +0.65 pp (date-clustered SE 0.47), Brier 0.0655 at p and at ask. Filler 4,271: 0.8396 against 0.8410. Watch (98c) 265: 0.9434 against 0.9676, −2.42 pp (SE 1.15). Pool, one leg per unit: 2,162 legs, 0.9339 against 0.9295 |
| Leg calibration, NCAAB shadow | core 4,182: 0.9228 against 0.9230; watch 675: 0.9748 against 0.9675. Pool 1,337: 0.9327 against 0.9411 (−0.84 pp, SE 0.61) |
| Stage 2 replay (tickets, clean) | K1 136, 79. K2 135, 87. K3 136, 64. K6 136, 80. K4 136, 63. K5 134, 96. N1 118, 63. N2 118, 65. 1,049 rows in all |
| Stage 2, K1 detail | 17 slates; 7.669 legs per ticket; expected misses 0.586, actual 0.537 (SE 0.076); P(clean) 0.548, clean 0.581 (SE 0.059); ticket Brier 0.234 (product of asks 0.232); at most one miss 123 of 136 against 0.886; posted multiple 1.765x; $680 staked, $681.00 returned at posted |
| Stage 2, copy cap | slates with no clean ticket: cap 1 (K1) 0 of 17, cap 2 (K6) 0 of 17, cap 4 (K3) 5 of 17. Dispersion of clean counts: 1.842, 2.096, 4.062 |
| Stage 2, NCAAB shadow | N1 (kappa rank): expected misses 0.503, actual 0.636 (SE 0.062). N2 (p rank): 0.501 against 0.559 (SE 0.056) |
| Stage 2, Dec 26 fixture | K1 8 tickets, 5 clean. K3 8 tickets, 0 clean |
| Stage 2, Dec 27 | `LIVE_K1`: 8 tickets, 65 legs, expected misses 5.41 in total, summed P(clean) 3.9411, summed P(at most one miss) 6.8648. `LIVE_K5`: 8 tickets, 32 legs, summed P(clean) 5.5438 |
| Stages 3 and 4 | 10,953 ticket-legs, 277 tickets, 21 slates: BLOCK 190, WARN 87, PASS 0; 4 clean; $661.14 staked, $149.01 returned. Reasons: `miss_budget_exceeded` 231, `same_game_legs` 265, `yes_prop_without_prot` 135, `legs_outside_engine_tiers` 131, `ncaab_on_kalshi` 104, `prot_floor_below_96c` 85, `unpriced_legs` 45, `tail_98c_legs` 7. 232 fully priced tickets: 1,343.69 expected misses against 1,374 |
| Protected YES floors | 652 unique pre-tip legs, Dec 21–26. 96c and above: 77 of 77. Below 96c: 473 of 575; ask minus hit 0.0602 at the Dec 26 close. Walk-forward haircut by date: 0.0533, 0.0561, 0.0615, 0.0628, 0.0642. Brier at 90–95c: ask 0.1230, ask − 3c 0.1203, walk-forward 0.1199 |
| Stage 5 | 39 rows, 30 built, 9 blocked. 480 selected legs, 331 hits, expected 322.1133 (the row file's per-slate `exp_hits`, each rounded to 4 places, sum to 322.1137). Brier 0.2077, constant-rate 0.2141. Structural unders 112 of 132; other 219 of 348. 15 slates with more than 16 candidates: selected 162 of 240, not selected 223 of 376. 12 slips at 13 or more hits against a summed `p_13plus` of 6.8941. Unknown event ids on three slates: Nov 3 (11 of 23), Nov 10 (25 of 39), Nov 11 (42 of 42) |

## Traps

- **`module` is a jq keyword.** `def module:` fails with "unexpected module, expecting IDENT". The function is `modof` and the output field is `mod`.
- **An empty event id is a string.** jq `//` replaces only `null` and `false`, so `.ev // "x"` leaves `""` in place and every such leg lands in one pseudo-event that hits the cap of 4. The first stage-5 draft did this (and pooled null ids under `"x"`); it blocked a slate whose 42 candidates all lacked an event id. Key such legs by player: `if ((.ev // "") == "") then ("noev:" + .player) else .ev end`. The port does the same in `_event_key`.
- **Budget tolerance differs between stage 2 and stage 4.** The assembly admits a leg while the ticket's expected misses stay at or below `B + 0.000001`; the audit warns when the sum is strictly above 0.69. Float addition leaves 6 of the 787 engine tickets built at B = 0.69 a hair above it (largest 0.6900000000000006), so the audit would stamp those `miss_budget_exceeded`. Give the audit the same tolerance when it reads engine tickets (`audit_ticket(legs, miss_budget=0.69 + 0.000001)`); the test for an engine ticket does this. The jq stage 4 was left as run.
- **`0 - null` fails in jq.** The pool sorts on `0 - .kappa`; every core-tier leg has a kappa, so it never fired, but a caller that widens the pool to other tiers must guard it.
- **Rounding.** jq `round` is half away from zero; Python `round` is half to even. The port uses `jq_round`, written from `floor` and the exact fractional part so that 0.49999999999999994 rounds to 0.
- **`//` keeps zero.** An outcome `y` of 0 is kept by `($r.y // null)`. The port's `alt()` does the same; a plain Python `or` would turn 0 into `None`.
- **Tie-breaks.** Safest rung: sort by (−p_engine, −kappa, ticker), first element. Pool rank: (−kappa, −p_engine, ticker), or (−p_engine, −kappa, ticker) for rank `p`. Ticket choice: least loaded by (expected misses, slot index), first `C`. jq `sort_by` is stable and compares arrays element by element; the port's `sort_by` and `group_by` reproduce that order.
- **Runner limits met here.** `python3 -c` refused; `jq -f` refused; a `jq … | jq …` pipe was avoided (write a file, then read it); `cmp` and `rm` inside this folder worked.

## Where the port differs from the jq

- `score()` takes the haircut as a parameter (`prot_haircut`, default 0.06); the jq stage has it as the constant `prot_haircut`.
- `prot_haircut_state()` clamps the expanding mean to 0.03–0.08 and returns 0.03 below 30 earlier legs. `bt_prot_walkforward.jq` used the same mean with no clamp; its five values (0.0533 to 0.0642) lie inside the clamp.
- `audit_leg()` covers `vet0 | score0` in one function and returns only the scored fields; the ticket fields (`ticket`, `d`, `y`, `stake`, `contracts`) are added by the caller.
- `audit_ticket()` accepts both audit rows (`prot_below_96` field) and `score()` rows (`prot_below_96` in `monitors`), and takes the miss budget as a parameter.
- `dabble16_select()` handles one slate and filters on `p` only unless `graded_only=True`; `dabble16_replay()` reproduces the jq stage (graded legs, one row per date).
- `ticket_row()` returns `None` for a slot with fewer than `minlegs` legs; the jq `select` drops it. Slot indices in `ticket_id` are kept, as in the jq.
- No discrepancy between the port and the jq outputs was found by reading the two side by side. That is an inspection result, not a test result: the parity tests in group (g) compare the port with every saved output file and have not been run.

## Test groups (`tests/test_cla269_booster_engine.py`)

(a) `score` against the 18 fixture rows. (b) Hand-checkable cases: 92c/91c NO ceiling gives p 0.915, kappa ln(0.92)/ln(0.915) = 0.9387, core; protected floor at 94c gives p 0.88, filler; at 97c/96c gives p 0.965, core; 98c NO ceiling is watch; NCAAB spread NO is core with `kalshi_ok` false; spread and moneyline share the `margin` unit; `prot_haircut_state` default, mean and clamp. (c) Assembly on the Dec 26 slate, K1 and K3: ticket ids, leg tickers, `exp_miss`, `p_clean`, `p_le1`, `mult_posted`, whole rows, copy caps. (d) Audit on three real tickets, and an engine ticket passing its own audit. (e) Dabble: exactly 16 from 20, the event cap, one leg per player, a block at 15, empty and null event ids keyed by player, the structural-under tie-break, the hit distribution, the Nov 3 fixture slate. (f) Golden values read from the saved outputs. (g) Full-file parity of the port with every saved output (skipped when an input from a sibling folder is absent).
