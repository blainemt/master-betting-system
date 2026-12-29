# CLA-298 scripts: booster engine v2 (follow-through on CLA-269)

Support files for `../cla-298_implementation_prototype_follow_through_on_report_cla_269_im.md`.

Shadow and research only: no network call, no database, no RFQ, no order, no production file touched.

**Holdout.** Rows dated 2026-12-27 are ungraded (`y` is null, `clean` is null) and must stay so until the owner opens the holdout. Nothing here read an outcome for that date. `tests/` asserts that the Dec 27 tickets carry no graded leg.

## What ran and what did not

- **Ran:** every stage and every summary as a single-line inline `jq` program on 2026-12-27, about 2:05 to 2:30 PM PT. All numbers here and in the report come from those runs.
- **Did not run:** `cla298_booster_engine_v2.py` and `tests/test_cla298_booster_engine_v2.py`. The runner refused `python3 -c "print(1)"` at the start of the session. The port was written by reading the jq; the jq stages are the reference until someone runs `python3 cla298_booster_engine_v2.py --selftest` and `python3 -m unittest tests/test_cla298_booster_engine_v2.py -v` from this folder.
- A saved `.jq` file cannot be executed from disk here (`jq -f` and module loading are refused). To reproduce a stage, paste the file body between single quotes after `jq -c` or `jq -s -c`.

Paths that start with `CLA-` are under `research/claude_architect/reports/`.

## Files

| File | Rows | Content |
|---|---:|---|
| `stage0_asof_select.jq` | 1 line | One quote per leg as of one slate build time (first tip of the slate minus 30 and minus 180 minutes) |
| `stage1_rescore_v2.jq` | 1 line | Joins build-time quotes to CLA-269 leg rows and scores them again. Schema `cla298.booster_engine.leg.v2` |
| `stage2_build_v2.jq` | 1 line | Pool, least-loaded assembly with an optional quote-age rule and a dollar cap per unit that counts held exposure. Schema `cla298.booster_engine.ticket.v2`. Config list A1, A1S, A2S, A5S, LIVE2_K1, LIVE2_K5 |
| `stage4_audit_v2.jq` | 1 line | Pre-bet audit that reads ledger legs or engine ticket rows. Schema `cla298.booster_engine.audit.v2` |
| `stage4b_exposure.jq` | 1 line | Dollars and tickets riding on each unit per slate. Rows carry `exposure: 1` and feed stage 2 |
| `bt_*.jq` (17 files) | 1 line each | Summary programs. `bt_requote_migration.jq` and `bt_d27_overlap.jq` were saved by the main thread; the other 15 by the helper |
| `cla298_booster_engine_v2.py` | 610 lines | Standard-library port of stages 0, 1, 2, 4 and 4b. **Not executed** |
| `tests/test_cla298_booster_engine_v2.py` | 319 lines | unittest file, groups (a) to (g). **Not executed** |
| `ft_slim.jsonl` | 103,384 | Pre-tip quote rows for non-NCAAB legs from the forward tracker log (Dec 3–27): `l, tk, sd, a, b, t, tip, sp` |
| `asof_quotes.jsonl` | 32,496 | Stage-0 output: 18,741 rows at lead 30 (20 slates) and 13,755 at lead 180 (16 slates) |
| `asof_legs.jsonl` | 32,349 | Stage-1 output: 18,607 rows at lead 30 and 13,742 at lead 180 |
| `asof_legs_l30.jsonl` | 18,607 | The lead-30 rows of `asof_legs.jsonl` |
| `shadow_tickets_asof.jsonl` | 907 | Stage-2 tickets, six configs, both leads. The 32 Dec 27 rows (`LIVE2_K1`, `LIVE2_K5`) are ungraded |
| `exposure_real.jsonl` | 2,521 | Stage-4b output for 277 real tickets (21 slates) |
| `shadow_tickets_exposure.jsonl` | 199 | Stage-2 tickets under configs AX10 and AX5 with `exposure_real.jsonl` as held exposure |
| `shadow_audit_v2.jsonl` | 1,184 | Stage-4 rows: 277 real tickets and 907 engine tickets |
| `ledger_entry_cla298.json` | | Proposed multiple-testing ledger entry (main thread) |
| `tests/fixture_asof_in.jsonl`, `tests/fixture_asof_expected.jsonl` | 10, 7 | Hand-made quotes on one slate with two games, and the stage-0 output |
| `tests/fixture_rescore_in.jsonl`, `tests/fixture_rescore_expected.jsonl` | 15, 8 | Eight build-time quotes and seven CLA-269 leg rows for Dec 16, and the stage-1 output |
| `tests/fixture_switch_player_in.jsonl`, `tests/fixture_switch_player_expected.jsonl` | 8, 6 | Seven synthetic legs plus one held-exposure row, and the stage-2 output under U0, U1, U2 |
| `tests/fixture_audit_in.jsonl`, `tests/fixture_audit_expected.jsonl` | 14, 6 | Legs of two real tickets and four engine ticket rows, and the stage-4 output |
| `tests/fixture_exposure_in.jsonl`, `tests/fixture_exposure_expected.jsonl` | 31, 15 | Legs of three real Dec 25 tickets that share units, and the stage-4b output |

## How each output was built

- `ft_slim.jsonl`: `grep -v '"sport":"ncaab"' research/forward_tracker/log.jsonl | jq -c 'select(.tip != null and .logged_at != null and .ask != null and .logged_at < .tip) | {l: .leg, tk: .ticker, sd: .side, a: .ask, b: .bid, t: .logged_at, tip: .tip, sp: .sport}'`. Quotes only; the log holds no outcomes.
- `asof_quotes.jsonl`: `jq -s -c '<stage0_asof_select.jq>' ft_slim.jsonl`.
- `asof_legs.jsonl`: `cat asof_quotes.jsonl CLA-269_scripts/eng_legs_panel.jsonl CLA-269_scripts/shadow_legs_20261227.jsonl | jq -s -c '<stage1_rescore_v2.jq>'`. Keys, class, module and outcome come from the CLA-269 row; price fields come from the build-time quote. A leg with no quote at or before the build time is absent.
- `asof_legs_l30.jsonl`: `jq -c 'select(.lead == 30)' asof_legs.jsonl`.
- `shadow_tickets_asof.jsonl`: `jq -s -c '<stage2_build_v2.jq>' asof_legs.jsonl`.
- `exposure_real.jsonl`: `jq -s -c '<stage4b_exposure.jq>' CLA-269_scripts/audit_legs_replay.jsonl`.
- `shadow_tickets_exposure.jsonl`: `cat asof_legs_l30.jsonl exposure_real.jsonl | jq -s -c '<stage2 with the AX config list>'`.
- `shadow_audit_v2.jsonl`: `cat CLA-269_scripts/audit_legs_replay.jsonl shadow_tickets_asof.jsonl | jq -s -c '<stage4_audit_v2.jq>'`.
- Fixtures: `tests/fixture_asof_in.jsonl` was typed by hand. `tests/fixture_rescore_in.jsonl` holds the rows of seven Dec 16 legs picked from `asof_quotes.jsonl` (lead 30, plus the lead-180 row of the first leg) and `CLA-269_scripts/eng_legs_panel.jsonl`. `tests/fixture_audit_in.jsonl` holds the legs of real tickets `S2026KMZ2JKG2G3275DN4` and `S2026JA5MVF4SDIZGPESG`, engine tickets `2026-12-04-A1S-L30-3`, `2026-12-26-A1S-L30-6` and `2026-12-11-A1-L30-0`, and a copy of the first engine ticket renamed `…-LIVEFIX` whose first leg has its tip moved to 15:00, before the 15:30 build time. `tests/fixture_exposure_in.jsonl` holds the legs of real tickets `S2026JA5MVF4SDIZGPESG`, `S2026A46XB5RWHA2TJND7` and `S2026N2NCITETZXATGNHN`. Every expected file is the output of the saved stage pasted inline on its input file.

### Alternative config lists for stage 2

The saved file carries the main list. The other two runs replace only the bracketed list after the `trow` definition:

- Exposure replay: `[{id: "AX10", rank: "kappa", T: 8, B: 0.69, C: 1, L: 16, graded: true, minlegs: 4, max_age: 120, stake: 5, unit_cap: 10}, {id: "AX5", …, unit_cap: 5}]`.
- Switch-player fixture: `[{id: "U0", rank: "kappa", T: 2, B: 0.69, C: 1, L: 16, graded: false, minlegs: 1, max_age: 120, stake: 5, unit_cap: null}, {id: "U1", …, unit_cap: 10}, {id: "U2", …, unit_cap: 15}]`.

With `unit_cap` set, a leg may go to at most `min(C, floor((unit_cap − held dollars on its unit) / stake + 0.000001))` tickets. At zero the unit is counted in `capped_units_skipped` and contributes no leg. The pool holds only each player's safest rung, so a capped player is replaced by a different player and never by a tighter rung.

## Was the saved text the text that ran?

Two checks per stage file, both run after the files were saved.

| Saved file | Text check: `cmp - file <<< '<body>'` | Re-run of the pasted body, compared with `cmp` |
|---|---|---|
| `stage0_asof_select.jq` | same | on `ft_slim.jsonl`: identical to `asof_quotes.jsonl` |
| `stage1_rescore_v2.jq` | same | on the three-file input: identical to `asof_legs.jsonl` |
| `stage2_build_v2.jq` | same | on `asof_legs.jsonl`: identical to `shadow_tickets_asof.jsonl` |
| same, AX config list | | on `asof_legs_l30.jsonl` + `exposure_real.jsonl`: identical to `shadow_tickets_exposure.jsonl` |
| same, U config list | | on `tests/fixture_switch_player_in.jsonl`: identical to `tests/fixture_switch_player_expected.jsonl` |
| `stage4_audit_v2.jq` | same | on the two-file input: identical to `shadow_audit_v2.jsonl` |
| `stage4b_exposure.jq` | same | on `CLA-269_scripts/audit_legs_replay.jsonl`: identical to `exposure_real.jsonl` |

All seven re-runs were byte-identical; no stored output was overwritten. The 15 `bt_*.jq` files saved by the helper were copied from the executed text and not re-run from the saved copy. All 22 `.jq` files: one line each, no apostrophe, no hash character, no backslash (checked with `jq -R -s` over the concatenated files).

## Check values (jq outputs; test group (f) asserts them from the saved files)

| Quantity | Value |
|---|---|
| Stage 0 | 18,741 rows at lead 30 on 20 slates; 13,755 at lead 180 on 16 slates |
| Stage 1, lead 30 | 18,607 rows, 16,945 graded: core 3,756, filler 4,519, watch 223, out 10,109. Dec 27: core 237, filler 320, watch 12, out 726 |
| Stage 1, lead 180 | 13,742 rows: core 2,572, filler 3,329, watch 181, out 7,660 |
| Stage 2, lead 30 (tickets, clean) | A1 136, 83. A1S 128, 74. A2S 127, 68. A5S 125, 96 |
| Stage 2, lead 180 | A1 96, 56. A1S 88, 48. A2S 88, 51. A5S 87, 63 |
| Stage 2, Dec 27 (ungraded) | `LIVE2_K1` lead 30: 8 tickets, 66 legs, build time 11:30 AM PT. `LIVE2_K5` lead 30: 8 tickets, 32 legs |
| Stage 2 with held exposure | AX10 116 tickets, 66 clean, 449 capped units skipped on 9 slates. AX5 83 tickets, 47 clean |
| Stage 4b | 2,521 unit rows on 21 slates |
| Stage 4 | Real tickets: BLOCK 190, WARN 87, PASS 0. A1S lead 30: 128 PASS (one at raw expected misses 0.6900000000000001). A1 lead 30: 51 PASS, 85 WARN (`stale_quote_legs`). Dec 27 tickets: 8 PASS per config |
| Switch-player fixture | U0 ticket 0: `KXNBAAST-G4-DDD4-10`, `KXNBAPTS-G3-CCC3-25`, `KXNBAPTS-G1-AAA1-30` (expected misses 0.215, P(clean) 0.7998, 1.2303x, $6.15 on $5). U1: player AAA1 gets no leg, `capped_units_skipped` 1. U2 equals U0 |
| As-of fixture | 7 rows: 4 at lead 30, 3 at lead 180 |
| Audit fixture | PASS, BLOCK (`live_leg_unmodeled`), WARN (`stale_quote_legs`), PASS through the tolerance, WARN (real), BLOCK (real, `ncaab_on_kalshi`) |

## Traps

- **Build time has no offset.** `tb` is a PT clock string such as `2026-12-16T15:30:00`, produced by reading the PT stamp as if it were UTC and formatting it back. Compare it with `tip[0:19]`, never with the full `tip` string. All stamps in the December log are `-08:00`; a log that crosses a clock change needs real offsets.
- **`null < number` is true in jq.** Guard `.a != null` before a price test. `rescore` does; a caller that filters on `age_min` should use `(.age_min // 0)`.
- **`max_by` keeps the later row on a tie** and `min_by` the first (checked inline: two rows with equal keys return the second and the first). Stage 0 therefore keeps the last-listed of two quotes with the same timestamp. The port's `max_by_last` does the same.
- **The slate is the PT date of the tip**, and the first tip is taken over every non-NCAAB leg in the log for that date. A slate with an early game (for example 10:00 AM) is built at 9:30 AM for all of its games.
- **A stale row is a replay artefact.** `age_min` above 120 means the tracker stopped logging the leg at least two hours before the build time. A live builder re-quotes every leg, so stage 1 logs `stale_quote_120m` as a monitor and stage 2 applies the age rule only when the config sets `max_age`.
- **Exposure dollars are per unit, not per ticket.** A 40-leg ticket adds its stake to each unit it holds, so the column sums to far more than the money staked.
- **Team-total units are not split by team in stage 4b.** It keys line legs on the ledger `unit` and folds spread and moneyline into `game|margin`; CLA-269 stage 1 splits team totals by team.
- **Budget tolerance.** Stage 2 admits a leg while expected misses stay at or below `B + 0.000001`; stage 4 v2 now warns only above `0.69 + 0.000001`, so an engine ticket passes its own audit.
- **Runner refusals met here.** `python3 -c`; `printf '%s' '<jq body>'` (refused because the operand holds `$name[...]`); use a here-string instead: `cmp - file <<< '<body>'`.

## Where the port differs from the jq

- Functions take one slate or one list and return lists; the jq stages stream rows.
- `rescore` takes the haircut and the stale threshold as parameters (defaults 0.06 and 120).
- `audit_ticket` takes the miss budget and the tolerance as parameters (defaults 0.69 and 0.000001).
- `build` reads the first ungraded date from the constant `FORWARD_DATE`; the jq has the literal `"2026-12-27"`.
- Key order inside rows is not preserved by design; the tests compare parsed values, with a 1e-9 tolerance on floats.
- No discrepancy was found by reading the port against the jq. That is an inspection, not a test: groups (a) to (g) have not been run.

## Test groups (`tests/test_cla298_booster_engine_v2.py`)

(a) Stage 0 on the hand-made quotes: build times 15:30 and 13:00, the last quote at or before each, a leg first quoted after the build time is absent, a quote exactly at the build time is kept, ties keep the later row. (b) Stage 1 on the Dec 16 fixture: core, filler, watch, wide quote, ask below 80c, carried `yes_prop_needs_prot`, stale monitor, plus hand cases for a live leg and a protected floor at 94c and 97c. (c) Switch-player fixture: U0, U1, U2 as in the table above. (d) Audit fixture: verdicts, the budget tolerance, the stale warning, the live-leg block. (e) Exposure fixture and the joint margin unit. (f) Golden values read from the saved outputs. (g) Full-file parity of the port with every saved output, skipped when an input is absent.
