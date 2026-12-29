# CLA-244 helper files: NHL penalty-drawing prototype (catalog row NHL-06)

Built 2026-12-27, 7:01 to about 7:35 AM PT, by Claude Architect worker 2.

**What ran and what did not.** Every stage ran as single-line inline `jq` on real files and on the fixtures in `tests/`. `python3` is refused in the research runner, so `penalty_draw_rate.py` and `test_penalty_draw_rate.py` were **not executed**. `jq -f` is refused too, so the `stage_*.jq` files are saved copies of the programs that were pasted inline; they were not run from file. No database was opened, no production file was edited, no network call was made.

`S/` = this folder. `PBP/` = `research/nhl/cos050_cos051_2026-12-22/phys/pbp/`, `BOX/` = `research/nhl/cos050_cos051_2026-12-22/phys/box/`.

## Run order

Paste each program body between single quotes. The cutoff in stage B and the slate date in stage C are literals at the top of the program (`"2026-12-27" as $cut`, `"2026-12-27" as $slate`); `jq --arg` is refused here. The Python port takes both as arguments.

| Step | Command shape | Output |
|---|---|---|
| A1 | `cat PBP/*.json \| jq -c '<stage_a1_nhl_pbp.jq>'` | `stage_a1_pen.jsonl` (600 games) |
| A2 | `cat data/raw/grading/espn_nhl_40189*.json \| jq -c '<stage_a2_espn.jq>'` | `stage_a2_espn.jsonl` (317 games) |
| box | `cat BOX/*.json data/raw/nhl_box/202602060[1-9].json data/raw/nhl_box/202602061[01].json \| jq -c '<stage_a_box.jq>'` | `stage_a_box.jsonl` (611 games) |
| B | `cat S/stage_a1_pen.jsonl S/stage_a2_espn.jsonl S/stage_a_box.jsonl \| jq -s -c '<stage_b_state.jq>'` | `stage_b_asof.jsonl` (611 game rows, 21,995 skater rows, 1 state row); `grep '"k":"state"'` gives `state244_<cutoff>.json` |
| C | `cat S/state244_2026-12-27.json data/raw/nhl_v2/schedule/2026-12-27.json <targets.jsonl> <tracker legs.jsonl> \| jq -c -n '<stage_c_shadow.jq>'` | `shadow_nhl06_2026-12-27.jsonl` (7 game, 323 player, 108 leg rows) |
| D | `jq -c '<stage_d_postmortem.jq>' S/fwd26_legs.jsonl` | `postmortem_nhl06_2026-12-26.jsonl` (293 rows) |

Python equivalents (unexecuted): `python3 penalty_draw_rate.py a1 PBP/*.json`, `a2 …`, `box …`, `b --cutoff 2026-12-27 --pen … --box …`, `c --slate … --state … --schedule … --targets … --legs …`, `d legs.jsonl`, and `--selftest`.

Stage C inputs borrowed from a sibling brief: `../CLA-239_scripts/targets_slate_2026-12-27.jsonl` (323 skaters from the production forecast: NHL game id `g`, NHL player id `id`, name, team) and `../CLA-239_scripts/trk_pts_2026-12-27.jsonl` (108 forward-tracker Kalshi points legs logged 6:08 AM PT). In production the builder passes its own candidate list in the same shape.

## Files

| File | Rows | Content |
|---|---:|---|
| `stage_a1_pen.jsonl` | 600 | Per game from NHL play-by-play: `gid, src, d, h, a, hg, ag, np, pp_h, pp_a` (power-play seconds), `ppo_h, ppo_a` (net power-play chances), `P` (every penalty: `t` second, `sd` committing side, `ty`, `k`, `dur`, `cb`, `db` player ids, `u` units, `c` coincidental flag). Same numbers as `CLA-154_scripts/pen.jsonl` |
| `stage_a2_espn.jsonl` | 317 | Same shape from ESPN summaries (Oct 28 to Dec 26): `eid`, `off_h, off_a` (ESPN official power-play opportunities), penalties carry name keys `cbn, dbn` instead of ids |
| `stage_a_box.jsonl` | 611 | Skater rows per game: id, side, name, name key, ice seconds, goals, assists, shots, PIM, power-play goals, position |
| `stage_b_asof.jsonl` | 22,607 | As-of game rows (`k: "g"`), skater rows (`k: "p"`) and the final state row. Fields as in `CLA-154_scripts/feat.jsonl` plus `src`, `lo_r` (league chances per team-game over the last 150 games), `unres` (ESPN names not found in the box), `R.off_h/off_a` |
| `state244_2026-12-27.json` | 1 | State for tonight: 611 games through Dec 26, 32 teams, 834 skaters |
| `state244_2026-12-26.json` | 1 | State with a Dec 26 cutoff (600 games); used for the leak test |
| `shadow_nhl06_2026-12-27.jsonl` | 438 | Shadow feed for tonight (schema in the report, section 7) |
| `fwd26_legs.jsonl` | 299 | Dec 26 Kalshi NHL points legs (last pre-game quote from `../CLA-240_scripts/ft_dec26.jsonl`) joined to the as-of features and graded from the box; 293 joined |
| `postmortem_nhl06_2026-12-26.jsonl` | 293 | Post-mortem rows with tags |
| `penalty_draw_rate.py`, `test_penalty_draw_rate.py` | | Python port and unittest file. **Not executed** |
| `tests/fixture_*` | | Hand-built inputs: one play-by-play game, two ESPN summaries, two boxes, a state, a schedule, targets, legs, graded legs |
| `tests/out_stage_*.jsonl` | | jq outputs on the fixtures; the Python tests assert equality with these |
| `tests/assertions_result.json` | | 25 jq assertions on the fixture outputs, all true |

## Checks run in this session

| Check | Result |
|---|---|
| Stage A1 against `CLA-154_scripts/pen.jsonl` | Identical totals: 4,543 penalties, 4,111 units, 604 coincidental units, 3,559 net chances, 371,877 power-play seconds |
| Stage A2 against ESPN official opportunities | Exact on 609 of 634 team-games, within one on 632; 1,788 against 1,785 in total |
| Stage A2 against stage A1 (306 games in both) | Team chances equal on 609 of 612 team-games. Skater draw counts equal on 10,981 of 11,016 skater-games, take counts on 10,985. ESPN recovers 1,491 of 1,531 drawn events and 1,573 of 1,616 taken events |
| Stage B against `CLA-154_scripts/feat.jsonl` | All 21,599 skater rows have the same prior counts and realised values. Expected chances differ by at most 0.011 per side on the 463 games with 8 earlier games per team; the difference is the by-date fix below |
| Leak test | A state rebuilt with a Dec 26 cutoff reproduces every Dec 26 as-of row exactly (11 games, 396 skaters, largest difference 0) |
| One league mean per date | True on all 84 dates |
| Fixture assertions | 25 of 25 |

## Differences from the CLA-154 build

1. **By-date state.** CLA-154 updated the league mean after every game, so a later game on the same date saw earlier games of that date. Stage B emits all games of a date from the state at the start of the date. The only large change is on Oct 2 (league mean 3.00 here, 3.55 there).
2. **ESPN adapter.** `data/raw/nhl_pbp` is archived, so new dates have no NHL play-by-play on disk. ESPN summaries in `data/raw/grading/` and NHL boxes in `data/raw/nhl_box/` are fetched daily; stage A2 reads them. The play-by-play row wins when both exist.
3. **Rolling level `lo_r`** and the calibrated fields `xo_cal`, `p_draw_1plus`, `p_take_1plus` (48,000-second shrinkage).

## Traps met

- `jq --arg` and `jq -f` are refused; a single Bash command above roughly 12,000 characters failed with "Parser aborted", so stages A and B on the fixtures ran as two calls.
- `(0 - .x // 0)` parses as `(0 - .x) // 0` and fails on null.
- An object value of the form `(expr) == 0` needs outer parentheses inside `{…}`.
- ESPN `clock.displayValue` is time elapsed in the period, not time remaining.
- ESPN abbreviations differ for four teams (SJ, TB, NJ, LA). ESPN dates are UTC start times; subtracting eight hours gives the North American game date.
- Six of 299 Dec 26 legs had no box row (the skater did not play). They are left ungraded.
- Two ESPN files for one game would be counted twice by stage B. None exist on disk; the Python port has the same behaviour.
