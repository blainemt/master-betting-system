# CLA-336 scripts — arena / official-scorer SOG bias, leg-selection rules

Research and shadow only. Nothing here places a bet, edits production code, opens a database or reads a result for games on or after 2026-12-27.

## What ran and what did not

- **Ran (inline jq, bodies saved here as one-line `.jq` files):** the extract, every analysis pass, the rule stage (v1 and v2), the slip lint (v1 and v2), the grader (v1 and v2), all fixture goldens.
- **Did not run:** `cla336_rules.py` and `test_cla336_rules.py`. Every `python3` form is refused in this runner. The jq goldens in `tests/` are the reference; run `python3 cla336_rules.py --selftest` in a normal shell before relying on the port.
- In this runner `jq -f` is refused, so each body was pasted inline. In a normal shell use `jq <flags> -f <file.jq> <inputs>` as below.

## Inputs (all read-only, all JSON/JSONL)

| Input | Used by |
|---|---|
| `../CLA-151_scripts/sk.jsonl` (12,861 skater-games, production SOG pmf + outcome, Oct 21–Dec 21) | `build_legs336.jq` |
| `../CLA-241_scripts/forecast_gen_times.jsonl`, `game_start_times.jsonl` | `build_legs336.jq` (strictly pre-game flag) |
| `../CLA-151_scripts/wf_feat.jsonl` (3,224 games, as-of rink effects) | `an_T_totals.jq` |
| `../CLA-151_scripts/dab.jsonl` (149 Dabble SOG legs) | `an_D_dabble.jq`, `an_D2_dabble_pairs.jq` |
| `../CLA-241_scripts/shadow_nhl03_<date>.jsonl` (pre-game feed, schema `cla241.nhl03.v1`) | `stage5_rules*.jq` |
| `../CLA-241_scripts/postmortem_nhl03_20261226.jsonl` (box grades, Dec 26) | `an_F_forward_dec26.jq`, `stage7_grade*.jq` |

## Commands (normal shell; run from this folder)

```bash
A=../CLA-151_scripts; B=../CLA-241_scripts
cat $B/forecast_gen_times.jsonl $B/game_start_times.jsonl $A/sk.jsonl | jq -c -n -f build_legs336.jq > legs336.jsonl
jq -s -c -f an_A_calibration.jq  legs336.jsonl > res_A_calibration.jsonl
jq -s -c -f an_B_dependence.jq   legs336.jsonl > res_B_dependence.jsonl
jq -s -c -f an_C_rink_cells.jq   legs336.jsonl > res_C_rink_cells.jsonl
jq -s -c -f an_C2_thirds_wf.jq   legs336.jsonl > res_C2_thirds_wf.jsonl
jq -s -c -f an_S1_thin_floor.jq  legs336.jsonl > res_S1_thin_floor.json
jq -s -c -f an_D_dabble.jq       $A/dab.jsonl  > res_D_dabble.json
jq -s -c -f an_D2_dabble_pairs.jq $A/dab.jsonl          # printed only
jq -s -c -f an_T_totals.jq       $A/wf_feat.jsonl > res_T_totals.json
jq -s -c -f an_F_forward_dec26.jq $B/postmortem_nhl03_20261226.jsonl > res_F_forward_dec26.json

# rule stage (one row per skater candidate leg), slip lint, grader
jq -s -c -f stage5_rules_v2.jq $B/shadow_nhl03_20261227.jsonl > rules336_v2_20261227.jsonl
cat slips.jsonl | jq -c -f stage6_sliplint_v2.jq > sliplint.jsonl
cat rules336_v2_20261226.jsonl $B/postmortem_nhl03_20261226.jsonl | jq -c -n -f stage7_grade_v2.jq > rules336_pm_v2_20261226.jsonl
jq -s -c -f an_G_grade_summary.jq rules336_pm_v2_20261226.jsonl > res_G_grade_v2_20261226.json

# Python port (UNEXECUTED here)
python3 cla336_rules.py --feed $B/shadow_nhl03_20261227.jsonl --out /tmp/rules.jsonl
python3 cla336_rules.py --slip tests/fixture_slips.jsonl
python3 cla336_rules.py --rules rules336_v2_20261226.jsonl --postmortem $B/postmortem_nhl03_20261226.jsonl
python3 cla336_rules.py --selftest        # add --stage-version v1 to the other forms for the original behaviour
```

## v1 versus v2 stage bodies

`stage5_rules.jq`, `stage6_sliplint.jq`, `stage7_grade.jq` are the bodies exactly as first run (they produced `rules336_20261226.jsonl`, `rules336_20261227.jsonl`, `rules336_pm_20261226.jsonl`, `sliplint_examples.jsonl`). The `_v2` bodies fix the defects below; schema strings are unchanged.

| # | Stage | Defect in v1 | v2 behaviour | Real-data effect |
|---|---|---|---|---|
| 1 | 5 | Floor = highest rung with P >= 0.85, so a skater with 1+ at 0.96 and 2+ at 0.86 is labelled `FLOOR_85` at 2+ and loses anchor status | `FLOOR_90` = highest rung with P >= 0.90, else `FLOOR_85`; the 2+ rung becomes `OVER_80` | Dec 26: one skater (Matthew Schaefer) moves from `FLOOR_85` k=2 to `FLOOR_90` k=1 plus `OVER_80` k=2 (565 -> 566 rows; graded `FLOOR_90` 40 -> 41, which now equals pass F). Dec 27: none |
| 2 | 5 | `game_dir_rank` sorts on the rounded probability, so 4-decimal ties are broken by name | Sorts on the raw probability, then player, athlete id, k | Rank changes on 10 rows (Dec 27: 2 `FLOOR_85`, 8 `UNDER_92`) and 22 rows (Dec 26: 4 `FLOOR_85`, 2 `FLOOR_90`, 16 `UNDER_92`); no other field |
| 3 | 5 | `null <= -0.008` is true in jq, so a road skater with a missing home-rink value gets `S2_ROAD_LOW_HOME_RINK_CEILING` | Null guard | None on Dec 26/27 (no null rink values) |
| 4 | 5 | A qualifying under rung without `p_yes_tilt_own82`, or a row without `rungs`, stops the whole slate with a jq error | Tilt echoed as null; missing `rungs` treated as empty; rungs with null `p_yes` skipped | None |
| 5 | 5 | Thresholds compare the raw probability but the row prints the rounded one (0.89996 prints 0.9 and is `FLOOR_85`) | Not changed; documented. Compare on `role`, not on `p_model` | None |
| 6 | 6 | Only the exact label `shots_on_goal` counts as a SOG leg, so `SOG` / `Shots on Goal` slips pass every SOG rule | Label normalised (letters only, lower case; `sog` or contains `shotsongoal`) | Example slips unchanged |
| 7 | 6 | A SOG pair with p = 0 divides by zero; a slip without `legs` or with a missing `p` stops the stream | Guards; new code `L0_LEG_MISSING_P`, product reported as null | Example slips unchanged |
| 8 | 6 | A missing `p` counts as below 0.80 and below 0.92 (`null < number`); two null player names count as the same player | Null `p` reported once as `L0`; null names ignored by `L6` | Example slips unchanged |
| 9 | 7 | A numeric `athlete_id` fails as an object key | Key through `tostring` on both sides; `k` null gives `leg_hit` null | None (ids are strings) |

Not defects, checked: `(1 - 0.08) >= 0.92` is true in jq and in IEEE doubles, so the under threshold has no float edge at 0.92; exactly 0.90 is `FLOOR_90`; exactly 0.93 is not S1; a rink value of exactly 0.008 is `high`; DNP and missing-box legs grade to `leg_hit: null` (void), including a DNP row that carries `actual_sog: 0`; `false` fields are echoed as `false`, not null.

Still open: the feed lists roster candidates, so the rule stage emits rows for skaters who later do not dress (103 of 566 rows on Dec 26); the stage cannot know this before lineups.

## Files

- Programs: `build_legs336.jq`, `an_A_calibration.jq`, `an_B_dependence.jq`, `an_C_rink_cells.jq`, `an_C2_thirds_wf.jq`, `an_D_dabble.jq`, `an_D2_dabble_pairs.jq`, `an_F_forward_dec26.jq`, `an_S1_thin_floor.jq`, `an_T_totals.jq`, `an_G_grade_summary.jq`, `stage5_rules.jq`, `stage5_rules_v2.jq`, `stage6_sliplint.jq`, `stage6_sliplint_v2.jq`, `stage7_grade.jq`, `stage7_grade_v2.jq`.
- Real-data outputs: `legs336.jsonl`, `res_A_calibration.jsonl`, `res_B_dependence.jsonl`, `res_C_rink_cells.jsonl`, `res_C2_thirds_wf.jsonl`, `res_S1_thin_floor.json`, `res_D_dabble.json`, `res_T_totals.json`, `res_F_forward_dec26.json`, `rules336_20261226.jsonl`, `rules336_20261227.jsonl`, `rules336_pm_20261226.jsonl` (v1); `rules336_v2_20261226.jsonl`, `rules336_v2_20261227.jsonl`, `rules336_pm_v2_20261226.jsonl`, `res_G_grade_v2_20261226.json` (v2); `slip_example_A.json`, `slip_example_B.json`, `sliplint_examples.jsonl`.
- Fixtures and goldens (`tests/`): `fixture_feed.jsonl` (13 synthetic skaters, 3 games), `fixture_postmortem.jsonl`, `fixture_slips.jsonl` (7 slips), `expected_rules.jsonl`, `expected_grade.jsonl`, `expected_sliplint.jsonl` (v1 bodies), the same three with `_v2`, and the v2-only defect set `defect_feed.jsonl`, `defect_postmortem.jsonl`, `defect_slips.jsonl`, `expected_defect_rules_v2.jsonl`, `expected_defect_grade_v2.jsonl`, `expected_defect_sliplint_v2.jsonl`.
- Port: `cla336_rules.py`, `test_cla336_rules.py` (unexecuted).
