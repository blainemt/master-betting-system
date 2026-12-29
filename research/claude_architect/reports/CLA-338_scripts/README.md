# CLA-338 scripts: leg-selection rules from pregame projected PP1 unit changes (NHL-05)

Research and shadow only. Nothing here places a bet, sends an RFQ, changes a probability or a stake, or touches production code. Every stage R row carries `action: "LOG_ONLY"`, `applied: false`, `stake_usd_change: 0`.

**Python was refused in this runner, so `pp1_change_rules.py` and `test_pp1_change_rules.py` are an unexecuted draft.** The jq programs produced every output in this folder and are the reference.

`jq -f` was also refused, so each program was pasted inline as one line. The `.jq` files hold the same text with line breaks between pipeline stages. A blank line separates two programs saved in one file (run each block as its own call).

Report: `research/claude_architect/reports/cla-338_leg_selection_rules_pregame_projected_pp1_unit_changes.md`.

## Files

Paths below use `S` = this folder, `R` = `research/claude_architect/reports`.

### Programs

| File | Blocks | Reads | Writes or prints |
|---|---|---|---|
| `build_pt338.jq` | 1 build, 2 summary | CLA-243 games, as-of state, capture runs, parsed pages | `pt338.jsonl`; block 2 prints the golden counts |
| `build_legs338.jq` | 1 build, 2 diagnostic | `pt338.jsonl` + CLA-242 `shadow_legs_all.jsonl` | `legs338.jsonl`; block 2 prints join and grading checks |
| `build_panel338.jq` | 1 build, 2 Dec 26 grade fix | `pt338.jsonl` + CLA-153 `kl153.jsonl` + CLA-243 Dec 26 post-mortem + `legs338.jsonl` | `panel338.jsonl` |
| `pass_pair_phi.jq` | 1 | `pt338.jsonl` | pair phi inside and across projected units |
| `pass_mechanism.jq` | 1 | `pt338.jsonl` | power-play time and share, on-unit rate and rung rates by class; also by realised unit, same-day vs night-before page, fresh vs stale last unit |
| `pass_totals.jq` | 1 (corrected version) | `pt338.jsonl` team-game rows | team goals by unit-change state; game totals against the closing total by number of changes |
| `pass_leg_cells.jq` | 1 (pooled, game-clustered errors) | `panel338.jsonl` | hit rate, mid, ask, Brier by class cell |
| `pass_prod_calibration.jq` | 1 | `pt338.jsonl` + CLA-153 `pj.jsonl` | production forecast calibration by class |
| `pass_dabble_calls.jq` | 1 line-level, 2 by-class | `pt338.jsonl` + CLA-242 `slip_in_dabble.jsonl` | Dabble legs by PP1 call |
| `pass_dabble_model.jq` | 1 | `pt338.jsonl` + CLA-088 `legs_u.jsonl` | Dabble legs against model probability |
| `pass_joint_lift.jq` | 1 | `pt338.jsonl` | joint-hit ratio for same-side and opposite-side pairs |
| `pass_walk_forward.jq` | 1 | `panel338.jsonl` | walk-forward Brier: mid, ask, class offsets, member offsets |
| `pass_placed_ticket_pairs.jq` | 1 | `pt338.jsonl` + CLA-242 `placed_nhl_parsed.jsonl` | same-unit pairs on placed tickets |
| `pass_postmortem_unit_surprise.jq` | 1 post-mortem, 2 total-goals base rate | block 1 `panel338.jsonl`; block 2 CLA-243 `stage_a_games.jsonl` | NO legs by projected vs realised unit; 10+ goal base rate |
| `passes_after_fork.md` | 4 | given per block in the file | page age, split halves, base rates, Dabble rule replay (saved by the main thread) |
| `make_fx_tickets_2026-12-27.jq` | 1 | none (`jq -n`) | `fx_tickets_2026-12-27.jsonl` |
| `stage_r_rules.jq` | 1 | leg rows + ticket rows | rule rows (version 1, the fixed stage) |
| `stage_r_rules_v0.jq` | 1 | same | the original stage, kept for comparison |
| `pp1_change_rules.py` | n/a | same as stage R | Python port of stage R. **Never run** |
| `test_pp1_change_rules.py` | n/a | `tests/` | parity and 35 checks for the port. **Never run** |

The input lists for the build and analysis passes were rebuilt from the row selectors in each program (`has("cur")`, `.kd == "pl"`, `.src == "trk"` and so on) and from the source table in the report. The saved files hold the program bodies only.

Not saved: the one-off Dec 27 listing calls (team state, tracked legs, NHL legs on placed tickets). They print annotations only and grade nothing.

### Data

| File | Rows | Content |
|---|---|---|
| `pt338.jsonl` | 12,046 | 634 team-game rows (`kd: "tg"`) + 11,412 player rows (`kd: "pl"`) |
| `legs338.jsonl` | 2,888 | CLA-242 legs joined to player rows (710 placed, the rest tracked) |
| `panel338.jsonl` | 2,656 | 1,647 tracked + 299 Dec 26 + 710 placed leg rows |
| `fx_tickets_2026-12-27.jsonl` | 4 | example tickets on tonight's tracked legs |
| `out_rules_2026-12-27.jsonl` | 36 | stage R version 1 on tonight's legs and the 4 example tickets (32 leg rows + 4 ticket rows) |
| `out_rules_2026-12-27_v0.jsonl` | 36 | the same run with the original stage, kept for comparison |
| `tests/fx_legs.jsonl` | 16 | synthetic leg rows, teams AAA and BBB, slate 2030-01-01 |
| `tests/fx_tickets.jsonl` | 17 | synthetic tickets T01 to T17 |
| `tests/fx_tickets_edge_null.jsonl` | 2 | T18 (`legs: null`) and T19 (empty, numeric and colon-free leg ids) |
| `tests/out_stage_r.jsonl` | 84 | version 1 on the three fixture files: 65 leg rows + 19 ticket rows |
| `tests/out_stage_r_v0.jsonl` | 79 | original stage on `fx_legs` + `fx_tickets` (it crashes on T18) |
| `tests/v0_null_legs_stderr.txt` | n/a | the original stage's error on `legs: null` |
| `tests/assertions_result.json` | 35 checks | `{total, passed, failed, results: [{name, pass}]}`; 35 of 35 pass |

The brief asked for 10 to 14 fixture legs. 16 are used so that the upper-case side, null market, ambiguous name and carry-forward cases each get their own row.

## Run order

In a shell that allows `jq -f`, replace `'<file>'` with `-f S/<file>` (one block per file). In this runner the block text was pasted between the quotes.

```
# 1. player and team-game table
cat R/CLA-243_scripts/stage_a_games.jsonl R/CLA-243_scripts/stage_b_asof.jsonl \
    data/raw/lineups/runs/*.json R/CLA-243_scripts/dfo/dfo_*.jsonl \
  | jq -s -c '<build_pt338.jq block 1>' > S/pt338.jsonl
jq -s -c '<build_pt338.jq block 2>' S/pt338.jsonl

# 2. leg tables
cat S/pt338.jsonl R/CLA-242_scripts/shadow_legs_all.jsonl \
  | jq -s -c '<build_legs338.jq block 1>' > S/legs338.jsonl
cat S/pt338.jsonl R/CLA-153_scripts/kl153.jsonl \
    R/CLA-243_scripts/postmortem_nhl05_2026-12-26.jsonl S/legs338.jsonl \
  | jq -s -c '<build_panel338.jq block 1>' > S/panel338_raw.jsonl
jq -c '<build_panel338.jq block 2>' S/panel338_raw.jsonl > S/panel338.jsonl

# 3. analysis passes (print only)
jq -s -c '<pass_pair_phi.jq>' S/pt338.jsonl          # also mechanism, totals, joint_lift
jq -s -c '<pass_leg_cells.jq>' S/panel338.jsonl      # also walk_forward, postmortem block 1
cat S/pt338.jsonl R/CLA-153_scripts/pj.jsonl | jq -s -c '<pass_prod_calibration.jq>'
cat S/pt338.jsonl R/CLA-242_scripts/slip_in_dabble.jsonl | jq -s -c '<pass_dabble_calls.jq block 1>'
cat S/pt338.jsonl R/CLA-088_scripts/legs_u.jsonl | jq -s -c '<pass_dabble_model.jq>'
cat S/pt338.jsonl R/CLA-242_scripts/placed_nhl_parsed.jsonl | jq -s -c '<pass_placed_ticket_pairs.jq>'
jq -s -c '<pass_postmortem_unit_surprise.jq block 2>' R/CLA-243_scripts/stage_a_games.jsonl

# 4. stage R, daily (after CLA-243 stages A to D)
jq -n -c '<make_fx_tickets_2026-12-27.jq>' > S/fx_tickets_2026-12-27.jsonl
cat R/CLA-243_scripts/legs_nhl05_<slate>.jsonl tickets_<slate>.jsonl \
  | jq -s -c '<stage_r_rules.jq>' > S/out_rules_<slate>.jsonl

# 5. stage R fixtures and checks
jq -s -c '<stage_r_rules.jq>' S/tests/fx_legs.jsonl S/tests/fx_tickets.jsonl \
    S/tests/fx_tickets_edge_null.jsonl > S/tests/out_stage_r.jsonl
jq -s -c '<assertion program>' S/tests/out_stage_r.jsonl > S/tests/assertions_result.json

# 6. Python port (not run here)
python3 S/pp1_change_rules.py LEGS.jsonl TICKETS.jsonl > out_rules.jsonl
python3 S/pp1_change_rules.py --selftest S/tests
cd S && python3 -m unittest -v test_pp1_change_rules.py
```

The intermediate name `panel338_raw.jsonl` is illustrative: here the grade fix was applied to the panel in a second call and only `panel338.jsonl` was kept. The assertion program is not saved as a file; its 35 check names are in `tests/assertions_result.json` and are repeated one for one in `test_pp1_change_rules.py`.

A ticket row is `{"ticket_id": "...", "kind": "kalshi_combo" | "dabble16", "stake_usd": 2.5, "legs": ["<ticker>:<side>", ...]}`.

## Input sources

| Source | Used by |
|---|---|
| `R/CLA-243_scripts/stage_a_games.jsonl` (317 games), `stage_b_asof.jsonl` (666 rows) | `build_pt338.jq`, total-goals base rate |
| `R/CLA-243_scripts/dfo/dfo_*.jsonl` (21 capture days) and `data/raw/lineups/runs/*.json` (capture finish times) | `build_pt338.jq` |
| `R/CLA-242_scripts/shadow_legs_all.jsonl` (2,996 rows; the 108 Dec 27 rows are dropped) | `build_legs338.jq` |
| `R/CLA-153_scripts/kl153.jsonl` (2,136 graded tracked legs) | `build_panel338.jq` |
| `R/CLA-243_scripts/postmortem_nhl05_2026-12-26.jsonl` (299 legs) | `build_panel338.jq` |
| `R/CLA-153_scripts/pj.jsonl` (11,412 player-games) | `pass_prod_calibration.jq` |
| `R/CLA-242_scripts/placed_nhl_parsed.jsonl`, `slip_in_dabble.jsonl`; `R/CLA-088_scripts/legs_u.jsonl` | placed-ticket and Dabble passes |
| `R/CLA-243_scripts/legs_nhl05_2026-12-27.jsonl` (108 legs, ungraded) | stage R |

No SQLite file was opened. Dec 27 legs are annotated only; no Dec 27 result was opened or graded.

## Golden values

| Check | Value |
|---|---|
| `pt338.jsonl` rows | 12,046 = 634 team-game rows + 11,412 player rows |
| Team-games with a pregame page within 30 hours | 266 |
| Of those, both units defined (last unit and tonight's unit) | 248 |
| Class counts (player rows, page within 30 hours, unit known) | `STAY` 1,094; `PROMOTED` 119; `DEMOTED` 120; `OFF` 3,131 |
| `panel338.jsonl` graded pregame legs | 1,576 = 1,284 tracked + 292 Dec 26 |
| Walk-forward test legs | 974 |
| Stage R on fixtures | 16 legs + 19 tickets in, 84 rows out (65 leg + 19 ticket) |
| Stage R on Dec 27 | 108 legs + 4 tickets in, 36 rows out (32 leg + 4 ticket) |
| Saved `stage_r_rules.jq` text re-run on fixtures | byte-identical to `tests/out_stage_r.jsonl` |
| Assertions | 35 of 35 pass |

## Stage R: what changed from the original

`stage_r_rules_v0.jq` is the stage as first run. `stage_r_rules.jq` fixes eight defects found with the fixtures.

| # | Defect in the original | Fix | Fixture |
|---|---|---|---|
| D1 | `legs: null` stops the whole run (`Cannot iterate over null`) | missing list read as empty | T18 |
| D2 | A leg id listed twice counted as a rung stack and as extra pairs | groups, pairs, stacks and exposures use unique leg ids; new `n_unique_legs`, `duplicate_legs`, rule `DUPLICATE_LEG`; a Dabble slip with a repeat fails the 16 check | T11 |
| D3 | YES on a plain series escaped `YES_PLAYER_PROP_NOT_PROT` when the leg did not join (ambiguous name, or not in the leg file) | the code is raised when the leg is in the leg file or the series is a `KXNHL` player-prop series; a team-total YES stays clean | T12, T13 |
| D4 | `market: null` made a points or assists leg unlinked | market read from the series name when missing | T17 |
| D5 | Upper-case side (`:NO`) did not join | side lower-cased on both sides of the join | T16 |
| D6 | Leg-pair counts rise with rung stacks (two rungs on one player count as two pairs with a teammate) | leg-pair fields kept as they were; new `same_side_unit_player_pairs` and `opposite_side_unit_player_pairs` count each player pair once | T04, real ticket 3 |
| D7 | A leg-level `SHADOW_VETO` was invisible on the ticket row | new `leg_rule_counts` on the ticket row | T15 |
| D8 | Empty or non-string leg id would stop the run | ids coerced to text, missing parts read as empty | T19 |

Checked and already correct in the original: a `...-WSHAPROTAS21-1` style ticker on a plain series gives `is_prot_series: false` (T09); a goals leg inside a unit creates no pair (T08); `flags: null` is handled (T01); no boolean is turned into null by `//`.

**Effect on the Dec 27 output:** none on existing fields. All 36 rows are identical on every field the original wrote. Five ticket-row fields are new: `n_unique_legs`, `duplicate_legs`, `same_side_unit_player_pairs`, `opposite_side_unit_player_pairs`, `leg_rule_counts`. Example: `EX_500X_CONFLICT` keeps 3 same-side and 5 opposite-side leg pairs and now also reports 2 and 4 player pairs.

## Traps met

- **Runner.** `python3`, `jq -f`, `--slurpfile`, `--rawfile` and `"$(cat file)"` are refused. A `cd` followed by a redirect is refused; use absolute paths. Keep each jq program on one line, under about 10,000 characters, with no apostrophes.
- **`//` on booleans.** `false // x` gives `x`. Stage R never applies `//` to a boolean; `confirmed`, `touched`, `linked_stat` and `is_prot_series` are always true or false.
- **Series, not ticker.** `is_prot_series` tests the text before the first hyphen. A player code such as `APROTAS21` contains `PROT` and must not count.
- **Linked stats.** Only points and assists legs form unit pairs. Goals and shots legs get an `exposure_group` but are left out of pairs, the unit cap and `effective_exposures`.
- **Rung stacks are not pairs.** Two rungs on one player are one exposure; they raise `same_player_rung_stacks`, not the pair counts.
- **Leg pairs and player pairs differ.** Use the player-pair fields to count distinct teammates; the leg-pair fields are kept for continuity with the first run.
- **Not-joined legs.** A leg missing from the leg file has `pp1_call: "UNKNOWN"` and no group. It can still raise the standing `*PROT` code.
- **Dabble.** `dabble_16_ok` is null for Kalshi tickets, and false for a slip with a repeated leg even when it lists 16.
- **Dec 26 grades.** A Dec 26 post-mortem row with `won: null` gets `w` from box points in block 2 of `build_panel338.jq`, only where points are present. 292 of the 299 rows end up in the graded pregame set.
- **Tracked legs.** Only 1,647 of the 2,136 `kl153.jsonl` rows carry the last-pregame quote field (`lsh`) and enter the panel.
- **Join keys differ between Dabble passes.** `pass_dabble_calls.jq` joins 394 legs and the rule replay in `passes_after_fork.md` joins 389; see the note at the end of that file.
- **Holdout.** Dec 27 rows are annotations. Do not grade them from this folder.
