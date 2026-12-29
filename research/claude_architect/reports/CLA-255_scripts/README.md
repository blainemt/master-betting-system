# CLA-255 scripts: CSW % shadow prototype

Everything here that produced a number is a single-line `jq` program. `python3` was refused in the research runner, so `csw_shadow.py` and `test_csw_shadow.py` have **never been executed**; they port the jq stages and the tests assert equality with the jq goldens.

`jq -f` is refused in the runner: paste a `.jq` file's body as the program text. Run from the repository root. `D` below is this folder; type the path in full (shell variables are refused).

## Order of operations

| Step | Command shape | Output |
|---|---|---|
| decode | see `README_decode.md` (two stages per file, `od -An -v -tu1` into jq) | `pg_2023.jsonl` … `pg_2026.jsonl` |
| A (one day of raw pitches) | `jq -s -c '<stageA_pitch_to_pg.jq>' ../CLA-070_scripts/sc_slim.jsonl` | `stageA_pg_20250704.jsonl` |
| A2 | `jq -s -c '<stageA2_role.jq>' D/pg_2023.jsonl D/pg_2024.jsonl D/pg_2025.jsonl D/pg_2026.jsonl` | role-flagged rows (not kept; rebuilds in seconds) |
| B | `jq -s -c '<stageB_asof.jq>' <role-flagged rows>` | `asof.jsonl` (17,839 rows) |
| WF | `jq -s -c '<wf_fold.jq>' D/asof.jsonl`, once per fold; the fold year is the literal `2026 as $Y` | `wf_fold_2024.json`, `wf_fold_2025.json`, `wf_fold_2026.json` |
| score | `jq -s -c '<wf_score.jq>' D/wf_fold_2024.json D/wf_fold_2025.json D/wf_fold_2026.json`; same for `wf_regions.jq` | `res_wf_score.json`, `res_wf_regions.json` |
| C | `cat D/wf_fold_2025.json D/asof.jsonl \| jq -c -n '<stageC_shadow.jq>'`; the slate date is the literal `"2026-09-27" as $D` in the file (the saved output used `"2025-07-04"`) | `shadow_mlb01_20250704.jsonl` |
| D | `jq -s -c '<stageD_postmortem_tags.jq>' D/asof.jsonl` | `res_postmortem_tags.json` |

`pm_mlb01_20250704.jsonl` joins the shadow rows to `stageA_pg_20250704.jsonl` on `game_pk` + pitcher and applies the tag rule of report section 3.6 (program in the session log; the rule is identical to `stageD_postmortem_tags.jq` and `postmortem_row` in the Python port).

## Checks that passed

- Stage A day totals 4,424 rows / 723 called / 454 swinging / 19 blocked / 47 foul tips, equal to CLA-070's independent extract.
- Stage A rows equal the decoded `pg_2025.jsonl` rows for 2025-07-04 on pitches, called, whiff, swing, pa, k, bb: 121 of 121.
- Stage B fixture: seven rows equal hand arithmetic (`tests/golden_stageB.jsonl`).
- Decoded tables: row counts equal page headers; no nulls; no duplicate pitcher-games.
- `wf_fold.jq` smoke test on `tests/synth_asof.jsonl`.

## Arms in the fold files

`p[0]` B0, `p[1]` A1 `csw_s`, `p[2]` A2 `cs_s` + `sw_s`, `p[3]` A3 `csw_s` + `csw_trend`, `p[4]` A4 `whiff_s`, `p[5]` A5 `whiff_s` + `csw_s`. `meta.pois` holds the six mean-level fits in the same order; `meta.rungs[].coef` the rung-level fits.
