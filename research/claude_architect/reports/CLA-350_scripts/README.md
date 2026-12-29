# CLA-350 scripts: CSW % leg-selection rules

Everything here that produced a number is a single-line `jq` program. `python3` and `jq -f` were refused in the research runner, so **`csw_leg_rules.py` and `test_csw_leg_rules.py` have never been executed**; they are a desk-written port, and the tests assert equality with the golden files the jq stages wrote.

To run a `.jq` file, paste its body as the program text (single quotes around it; the bodies contain no apostrophes). Run from the repository root with full paths. `D` below stands for this folder.

## Inputs (all read-only, all written by earlier briefs)

| File | What it is |
|---|---|
| `../CLA-255_scripts/asof.jsonl` | 17,839 starter rows, 2023-2026, strictly-prior CSW, called-strike, swinging-strike, strikeout-rate and batters-faced features plus realized outcomes |
| `../CLA-256_scripts/k_legs_2026.jsonl` | 28,034 real 2026 Kalshi strikeout quotes (pre-game bid, ask, mid, result) |
| `../CLA-063_scripts/games_pp.jsonl` | 2023-2025 game table (probable pitchers, final score) |

## Programs, command shape and output

| Program | Command shape | Output |
|---|---|---|
| `join_legs.jq` | `jq -c -s '<body>' ../CLA-255_scripts/asof.jsonl ../CLA-256_scripts/k_legs_2026.jsonl` | `legs350.jsonl` (28,034 rows; 26,098 with an as-of row) |
| `pass_a_tiers.jq` | `jq -s -c '<body>' D/legs350.jsonl` | `res_a_tiers.jsonl` |
| `pass_b_slopes.jq` | `jq -s -c '<body>' D/legs350.jsonl` | `res_b_slopes.jsonl` |
| `pass_c_outcome_rungs.jq` | `jq -s -c '<body>' ../CLA-255_scripts/asof.jsonl` | `res_c_outcome_rungs.json` |
| `pass_d_independence_real.jq` | `jq -s -c '<body>' D/legs350.jsonl` | `res_d_independence_real.json` |
| `pass_e_floor_cells.jq` | `jq -s -c '<body>' D/legs350.jsonl` | `res_e_floor_cells.json` |
| `pass_f_monthly_wf.jq` | `jq -s -c '<body>' D/legs350.jsonl` | `res_f_monthly_wf.json` |
| `pass_g_game_dependence.jq` | `cat ../CLA-063_scripts/games_pp.jsonl ../CLA-255_scripts/asof.jsonl \| jq -c -n '<body>'` | `res_g_game_dependence.json` |
| `pass_h_two_key.jq` | `jq -s -c '<body>' D/legs350.jsonl` | `res_h_two_key.jsonl` |
| `pass_h2_width_cents.jq` | `jq -s -c '<body>' D/legs350.jsonl` | `res_h2_width_cents.jsonl` |
| `pass_i_month_outcomes.jq` | `jq -s -c '<body>' ../CLA-255_scripts/asof.jsonl` | `res_i_month_outcomes.jsonl` |
| `pass_j_postmortem.jq` | `jq -s -c '<body>' D/legs350.jsonl` | `res_j_postmortem.json` |
| `stage_rules_leg.jq` | `jq -c -s '<body>' D/legs350.jsonl` | `shadow_mlb01_rules_2026_replay.jsonl` |
| `stage_rules_leg_v2.jq` | `jq -c -s '<body>' D/legs350.jsonl` | `shadow_mlb01_rules_2026_replay_v2.jsonl` |
| `pass_k_replay_summary.jq` | `jq -s -c '<body>' D/shadow_mlb01_rules_2026_replay.jsonl` | `res_k_replay_summary.json` |
| `pass_l_pick_tiers.jq` | `jq -s -c '<body>' D/shadow_mlb01_rules_2026_replay.jsonl` | `res_l_pick_tiers.json` |
| sims block of `pass_l_pick_tiers.jq` | same, on the v2 replay | `res_sims_v2.json` |
| `stage_ticket_lint.jq` | `jq -c '<body>' D/tests/fixture_tickets.json` (one JSON object, no `-s`) | `tests/golden_ticket_lint.jsonl` |

## Notes on which output is current

- **Width cells.** `pass_e_floor_cells.jq` and `pass_h_two_key.jq` compare a float width (`ask - bid` against `0.03`). `0.92 - 0.89` is `0.030000000000000027`, so exact 3-cent quotes fall in the wrong cell. Their width cells and the "RULE" rows of pass H are **superseded by `pass_h2_width_cents.jq`**, which rounds widths to whole cents. The other cells of pass E and pass H do not use width and stand.
- **`res_k_replay_summary.json`** was written from an intermediate stage run whose rank sort used the swinging-strike tier as a third key. Its verdict table and pick cells equal the final stage (same picks); its `sims` block does not. Use the `sims` block of `res_l_pick_tiers.json` (final v1 stage) or `res_sims_v2.json` (v2 stage).
- **Stage v1 against v2 on the real 2026 legs.** Same verdict and same pick on every row. Rank differs on 10 rows in 4 slates (2026-06-02, 06-23, 07-27, 09-22), and 4 picks gain the tag `SAFER_RUNG_WIDE`. `res_sims_v2.json` holds the top-k simulation on the v2 ranks.

## Stage defects found on the fixture (all fixed in v2 only)

| Defect in `stage_rules_leg.jq` | Fixture row that shows it | Real 2026 rows affected |
|---|---|---|
| Empty input stops with "Cannot iterate over null" | `[]` | none (every run had rows) |
| A null `tr` with a reading is tagged `CSW_TREND_DOWN` (jq orders null below numbers) | 2026-09-12, game 900010, pitcher 113 | 0 |
| Rank sort uses the float mid, so `0.9249999999999999` sorts after `0.925` and width no longer breaks the tie | 2026-07-18, game 900006, pitcher 114 ranks 5 behind a 3-cent-wide leg at rank 4 | 10 ranks in 4 slates |
| A missing bid or ask stops the stage (`null - null`) | `tests/fixture_legs_extra.jsonl`, pitcher 116 | 0 |
| When the safer rung of a pitcher fails only on quote width, the next rung is picked with no marker | `tests/fixture_legs_extra.jsonl`, pitcher 115 | 4 picks (all four hit) |

v2 compares the probability floor and the class cuts in whole cents or tenths of a cent, guards the null trend, returns nothing on an empty slate, labels a leg with a missing quote `NO_QUOTE` / `LOG_ONLY`, and adds the tag `SAFER_RUNG_WIDE`. It keeps the schema name and adds a `stage: "v2"` field.

Input note: `legs350.jsonl` holds 11 duplicated leg keys (same slate, game, pitcher and rung; 22 rows). None is a pick.

## Ticket lint (`stage_ticket_lint.jq`)

Input is one object `{"wave": [ticket, ...]}`; each ticket has `ticket_id`, `ladder`, `stake_usd`, `legs`. Output is one `cla350.mlb01.csw_rules.ticket.v1` row per ticket and one `cla350.mlb01.csw_rules.wave.v1` row. Codes: BLOCK `K_YES_NOT_PROT`, `K_NO_SIDE`, `TWO_RUNGS_ONE_PITCHER`, `K_FLOOR_NO_READING`, `K_FLOOR_WITH_YES_OVER_SAME_GAME`; WARN `K_FLOOR_SAME_GAME_DEPENDENT`, `K_FLOOR_BUDGET`, `BOOKED_P_NOT_MID`, `PITCHER_OVER_CAP`, `GAME_OVER_CAP`; INFO `OPPOSING_STARTERS`.

- A game total "wins on a high score" when it is YES on an over or NO on an under; the second form is a logical extension of the brief, which named only YES over.
- `KXMLBKSPROT` in the fixture is a placeholder. No MLB Protected strikeout series is recorded anywhere in the repository.
- Caps are compared without division (`usd * 4 > wave_usd`), and booked probability against the mid in tenths of a cent.
- The saved file carries two null guards added after the first golden was written (a missing `pitcher` cannot form a two-rung group; a missing `pitcher_side` cannot match a missing `team_side`). The guarded program was re-run on the fixture and its output is byte-identical to `tests/golden_ticket_lint.jsonl`.

## Tests folder

| File | Content |
|---|---|
| `tests/fixture_legs.jsonl` | 17 constructed legs over three slates (pass, no reading, under the floor, 3-cent and 4-cent widths, two passing rungs, rung 4, September, mid ladder, tail at bid 15c, equal mids, float-noise mid, null trend, a slate with no pass) |
| `tests/golden_stage_rules_leg.jsonl` | `stage_rules_leg.jq` on that fixture (contains the v1 defects above) |
| `tests/fixture_legs_extra.jsonl` | 3 more legs: wide safer rung with a tight next rung, and a leg with no quote |
| `tests/golden_stage_rules_leg_v2.jsonl` | `stage_rules_leg_v2.jq` on both fixture files, in that order |
| `tests/fixture_tickets.json` | 6 constructed tickets at $2.50 |
| `tests/golden_ticket_lint.jsonl` | `stage_ticket_lint.jq` on that wave |

## Python port

`csw_leg_rules.py` (`leg_rules(rows, version=1 or 2)`, `lint_ticket`, `lint_wave`) and `test_csw_leg_rules.py` (14 unittest cases against the goldens). **Never executed.** `jq_round` reproduces jq's half-away-from-zero rounding; Python's own `round` would not.
