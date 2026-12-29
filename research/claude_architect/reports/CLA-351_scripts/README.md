# CLA-351 scripts: leg-selection rules, pitch-type chase vs opponent O-swing % (MLB-02)

Report: `../cla-351_leg_selection_rules_pitch_type_chase_vs_opponent_o_swing.md`.

## What ran and what did not

- **Ran (jq, 2026-12-27):** every `.jq` program below, pasted inline between single quotes (`jq -f` is refused in this runner). Each file is a one-line program body with no apostrophe.
- **Did not run:** `mlb02_rules.py` and `test_mlb02_rules.py` (every `python3` form was refused). The goldens in `tests/` came from the jq stages.
- No database was opened and no network call was made.

## Programs (input → output)

| Program | Command shape | Input | Output |
|---|---|---|---|
| `p1_floors_by_band.jq` | `jq -s -c` | `../CLA-256_scripts/shadow_legs_twin_2026.jsonl` (28,034 legs) | `res_p1_floors_by_band.json` |
| `p2_starter_extract.jq` | `jq -s -c` | same leg file | `starters351.jsonl` (4,423 starter rows: safest and tightest 90c+ floor and ceiling) |
| `p3a_slate_capacity.jq` | `jq -s -c` | `starters351.jsonl` | `res_p3a_slate_capacity.json` |
| `p3b_starter_floor_cells.jq` | `jq -s -c` | `starters351.jsonl` | `res_p3b_starter_floor_cells.json` |
| `p4_dependence.jq` | `jq -s -c` | `starters351.jsonl` | `res_p4_dependence_tight.json` |
| `p5_blocks.jq` | `jq -s -c` | `starters351.jsonl` | `res_p5_blocks.json` |
| `p6_halves_ceilings.jq` | `jq -s -c` | `starters351.jsonl` | `res_p6_halves_ceilings.json` |
| `stage_r_rules.jq` | `jq -s -c` | `starters351.jsonl` | `shadow_rules_2026.jsonl` (schema `cla351.mlb02.rules.v1`) |
| `p7_rule_replay.jq` | `jq -s -c` | `shadow_rules_2026.jsonl` | `res_p7_rule_replay.json` |
| `p8_model_width.jq` | `jq -s -c` | `../CLA-256_scripts/k_legs_2026.jsonl` (same legs with `B0`, `B1`) | `res_p8_model_width.json` (model agreement, quote width, reliability by ask cent; 2,002 one-per-starter floors) |
| `stage_l_lint.jq` | `jq -c` (one ticket per line, no slurp) | `tests/fixture_tickets.jsonl` | `tests/golden_lint.jsonl` (schema `cla351.mlb02.lint.v1`) |
| `stage_x_exposure.jq` | `jq -s -c` (one wave) | `tests/fixture_wave.jsonl` | `tests/golden_exposure.jsonl` (schema `cla351.mlb02.exposure.v1`) |

Sensitivity passes (programs were run inline and not saved as files; outputs kept):
`res_s1_top2_tiebreak.json` (Dabble top-2 replay under four tie-breaks), `res_s2_blocks_tiebreak.json` (k-leg blocks with the tie-break reversed, and the count of dates with a tie at the cut), `res_s3_same_game_cluster_se.json` (same-game residual covariance with a date-clustered SE).

## Fixtures

- `tests/fixture_tickets.jsonl`: 13 tickets built from the real 2026-06-16 rows of `shadow_rules_2026.jsonl` (3 FLOOR_96, 9 FLOOR_93, 14 FLOOR_90 starters). Other-kind legs are synthetic (game ids 900000+). The `is_prot` flags are fixture assumptions: no MLB Protected series was verified to exist.
- `tests/fixture_wave.jsonl`: 10 Kalshi tickets at $2.50. Starter 678022 on 4 tickets, his opposing starter 656605 on 1, starter 805673 on 3 (exactly 30%, not a breach).

## Lint semantics worth knowing

- `chase_action` absent or null counts as "none"; only a non-null value other than "none" raises `MLB02_CHASE_GATE`.
- `MLB02_ASK_ANCHOR` also fires when `p_leg` is set and `mid` is null (no anchor to check against).
- `MLB02_PROT_UNDER_96` and `MLB02_DABBLE_UNDER_93` fire on a null ask (nulls are guarded explicitly; in jq `null < 0.96` is true anyway).
- `MLB02_NESTED_RUNG` keys on slate date + game + pitcher; `MLB02_OPPOSING_STARTERS_OK` is informational and never changes the verdict.
- Exposure caps are strict ("above"): a share of exactly 0.30 or 0.40 is not a breach (tolerance 1e-7).

## Traps and defects found

1. **Duplicate leg rows.** The leg table holds 11 duplicated date + game + pitcher + rung keys, all in one game (2026-07-09, game 824816, both starters; two quote rows per rung). None is a floor. Two are ceilings (rung 8 for each starter), so `p2` gives those two starters `nc = 2` with `ctight` and `csafe` taken from different quote rows of the same rung. Ceiling hit rates are unchanged (both outcomes are the same); mean NO ask moves by under 0.0001. Floors and every floor pass are unaffected.
2. **Tie-breaks drive the top-k replays.** Asks sit on a 1c grid, so ranks tie often: 71 of 170 dates tie at the Dabble top-2 cut; 78 / 62 / 80 / 71 dates tie at the k = 2 / 3 / 4 / 6 block cut. The pitcher-id tie-break is arbitrary. Under other tie-breaks the top-2 leg hit rate ranges 93.9% to 94.8% and both-hit 87.9% to 89.8% (product of mids 87.9% to 88.1%); blocks with the tie-break reversed: all-hit 88.9 / 82.9 / 77.7 / 62.3% against 87.7 / 81.7 / 77.1 / 62.3%. Quote these as ranges.
3. **Four starters have a non-monotone ask ladder** (a higher rung quoted above a lower rung). None touches the floor selection: floor rungs are contiguous for every starter and the safest floor is always the lowest listed rung.
4. **Same-game SE.** `p4` uses an i.i.d. SE for the same-game covariance; the date-clustered SE is slightly smaller (correlation 0.015, SE 0.045 against 0.047). No change in reading.
5. **Median convention.** `p3a` reports the lower median (index floor((n-1)/2)).
6. **`kalshi_use` reads the plain-series ask.** Stage R marks `PROT_ONLY` from the standard strikeout quote because no Protected MLB quote is on disk; the lint applies the 96c test to whatever ask the ticket carries.
7. No slate date has a pitcher twice, no game has more than two starter rows, no game appears on two dates, and no chase field is null or exactly zero in `starters351.jsonl`. All floor asks are on the 1c grid, so the half-cent guards (0.8995, 0.9295, 0.9595) cannot misclassify.
