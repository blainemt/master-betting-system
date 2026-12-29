# CLA-243 helper files: pregame projected PP1 unit changes (NHL-05)

Built 2026-12-27, 7:01–7:45 AM PT. Report: `../cla-243_implementation_prototype_pregame_projected_pp1_unit_changes.md`.

Everything here was computed with inline single-line `jq` (plus `od` for the gzip pages). `python3`, DuckDB, every gzip tool and `jq -f` were refused by the runner. **The Python port and its unittest were written but not executed.** No SQLite database was opened (the capture job's own rows are in `data/lineups.db`, which was not touched).

## Programs (paste the file body inline between single quotes)

| File | Input | Output |
|---|---|---|
| `inflate_gz.jq` | `od -An -v -tu1 data/raw/lineups/dailyfaceoff/<day>/*.html.gz \| jq -s -c` | `dfo/dfo_<day>.jsonl` (see `dfo/README_inflate.md`) |
| `stage_a_games.jq` | `cat data/raw/grading/espn_nhl_*.json \| jq -c` | `stage_a_games.jsonl` (317 games) |
| `stage_b_asof.jq` | `cat sched243.jsonl stage_a_games.jsonl \| jq -s -c` | `stage_b_asof.jsonl` (634 team-game rows + 32 current rows). The cutoff date is the literal `"2026-12-27"` near the start of the program |
| `stage_b2_panel.jq` | `jq -c … stage_b_asof.jsonl` | `panel243.jsonl` (11,412 skater-games with labels and outcomes; validation only) |
| `stage_c_shadow.jq` | `cat sched243.jsonl stage_b_asof.jsonl data/predictions/nhl_<slate>.json data/raw/lineups/runs/*.json dfo/dfo_*.jsonl \| jq -s -c` | `shadow_nhl05_<slate>.jsonl`. The slate date is read from the forecast file |
| `stage_d_legs.jq` | `cat shadow_nhl05_<slate>.jsonl <legs>.jsonl \| jq -s -c` | `legs_nhl05_<slate>.jsonl`. Accepts tracker rows (`ticker`, `side`, `threshold`, `player`, `team`, `logged_at`, `cal_p`, `model_p`) or the short form (`tk`, `sd`, `th`, `pl`, `tm`, `la`, `cp`, `mp`) |
| `stage_e_postmortem.jq` | `cat legs_nhl05_<slate>.jsonl panel243.jsonl \| jq -s -c` | `postmortem_nhl05_<slate>.jsonl` |

`sched243.jsonl` = `../CLA-153_scripts/sched.jsonl` (600 games to Dec 22) plus regular-season games with id above 2026020600 from `data/raw/nhl_v2/schedule/2026-12-2*.json` (673 games, to Jan 3).

## Row dispatch inside the slurped stages

Stages B to E read several files in one `jq -s` call and tell rows apart by a field only one file has: schedule rows have `id` and `h`; game rows have `eid` and `pl`; state rows have `cur`; the forecast file has `model_version`; capture-run files have `day` and `started_at`; page rows have `cap_day`; feed rows have `schema`; leg requests have `tk` or `ticker`; panel rows have `pp5`.

## Outputs worth reusing

- `dfo/dfo_<day>.jsonl`: 21 capture days, 646 team pages with `pp1`, `pp2`, line groups and injury tags per player. `cap_day` is the Pacific date the capture ran; the run time is in `data/raw/lineups/runs/<day>.json`.
- `stage_b_asof.jsonl`: for each team and covered game, the state known before it (`lu` last unit, `bu` base unit, `gap`, `lua`, per-player last-five PP seconds in `R`, last-unit-game PP seconds in `U`) and, in `tonight`, what happened. Delete `tonight` before any pregame use.
- `panel243.jsonl`: reproduces `../CLA-153_scripts/pj.jsonl` labels (11,397 of 11,398 matched rows; primary sample identical).
- `shadow_nhl05_2026-12-27.jsonl`, `legs_nhl05_2026-12-27.jsonl`: tonight's feed and 108 annotated tracked legs, ungraded. Grade them with stage E once the Dec 27 summaries are on disk and stages A, B and B2 have been re-run with the cutoff moved to `2026-12-28`.
- `postmortem_nhl05_2026-12-26.jsonl`: 299 Dec 26 tracked legs, 292 graded.

## Tests

`tests/fx_*` are fixtures (two synthetic teams, six games, one pregame page, one page captured after the start, six leg requests). `tests/out_*` are the stage outputs on them. 24 assertions were run in `jq` and all passed (report, section 6.4). `test_pp1_projected_changes.py` repeats them for the Python port and checks equality with the `out_*` files and, when present, with the full `stage_b_asof.jsonl` and `panel243.jsonl`.

## Runner notes

- A single Bash command of about 11,000 characters holding the stage C program plus a summary program was refused ("Parser aborted"); the same program alone (about 9,500 characters with paths) ran. Keep stage C in its own call.
- `label` is a reserved word in `jq` 1.7; the class function is named `pp1cls`.
- No less-than sign appears in any program: with an output redirect on the same command the harness treats it as a second operation. Comparisons are written larger side first.
- `x // null` turns `false` into `null`. Boolean fields are read without the alternative operator.
