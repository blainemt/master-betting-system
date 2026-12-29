# CLA-239 scripts: NHL shot-attempt-to-SOG conversion (NHL-01), shadow prototype

Run from the repo root. Everything here reads JSON, JSONL and CSV-derived extracts and writes only into this folder. No SQLite database, parquet file or network source was opened.

## What ran and what did not

`python3` and `jq -f` are refused in the worker session (2026-12-27).

| File | Executed here? | How |
|---|---|---|
| `stage_a_shot_events.jq`, `stage_b_asof_state.jq`, `stage_c_shadow.jq`, `stage_d_leg_flags.jq` | Yes, as inline one-line programs | The saved files are the executed programs re-flowed over several lines. To run one, join its lines and paste the body inside single quotes (no apostrophes, no comments) |
| `tests/assertions.jq` (46 assertions) | Yes, inline: 46 of 46 pass (`tests/assertions_result.json`) | `jq -c -n '<assertions.jq>' tests/expected_stage_a.jsonl tests/expected_stage_b.jsonl tests/expected_stage_b_future.jsonl tests/expected_stage_c.jsonl tests/expected_stage_d.jsonl` (it tells the files apart with `input_filename`) |
| `nhl_shot_conversion.py`, `test_nhl_shot_conversion.py` | **No** | Port of the four stages, a row validator and 25 unittest cases. Run `python3 nhl_shot_conversion.py --selftest` and `python3 -m unittest test_nhl_shot_conversion -v` first; both compare against the jq outputs in `tests/` |

`R=research/claude_architect/reports`, `OUT=$R/CLA-239_scripts`, `PBP=research/nhl/cos050_cos051_2026-12-22/phys` (type the paths out; shell variables are refused in the runner).

## Run order

```
cat $PBP/pbp/*.json | jq -c '<stage_a_shot_events.jq>' > $OUT/stage_a_games.jsonl
cat $PBP/box/*.json data/raw/nhl_box/20260206[01][0-9].json | jq -c '<box builder, below>' > $OUT/box_rows_all.jsonl
cat data/predictions/nhl_2026-1[0-2]-[0-3][0-9].json | jq -c '<prod builder, below>' > $OUT/prod_all.jsonl
cat data/raw/nhl_v2/schedule/2026-12-27.json data/predictions/nhl_2026-12-27.json | jq -c -n '<slate target builder, below>' > $OUT/targets_slate_2026-12-27.jsonl
cat $OUT/stage_a_games.jsonl $R/CLA-068_scripts/mp2025.jsonl $OUT/box_rows_all.jsonl $OUT/targets_slate_2026-12-27.jsonl | jq -s -c '<stage_b_asof_state.jq>' > $OUT/stage_b_asof.jsonl
cat $OUT/stage_b_asof.jsonl $OUT/prod_all.jsonl | jq -s -c '<stage_c_shadow.jq>' > stage_c_all.jsonl      (45 MB; split, then removed)
    slate rows:   jq -c 'select(.slate_date == "2026-12-27")'                       > $OUT/shadow_nhl01_2026-12-27.jsonl
    replay rows:  jq -c 'select(.outcome_sog != null) | {d: .slate_date, g: .event_id, id: .player_id, pos: .position, y: .outcome_sog, st: .status, fl: .flags, cr: .features.conv_ratio, rb: .features.opp_block_idx, lb: .features.sog_pg_roll, ld: .features.twin_mean, ld0: .features.twin_mean_noopp, sm: .sog.prod_mean, gen: .prod_generated_utc, start: .start_utc, R: (.sog.rungs | map([.k, .p_prod, .p_twin, .p_blend]))}' > $OUT/replay_compact.jsonl
grep -h "KXNHLPTS-26DEC27" research/forward_tracker/log.jsonl > $OUT/trk_pts_2026-12-27.jsonl
cat $OUT/shadow_nhl01_2026-12-27.jsonl $OUT/trk_pts_2026-12-27.jsonl | jq -s -c '<stage_d_leg_flags.jq>' > $OUT/shadow_legs_nhl01_2026-12-27.jsonl
```

Stage A over 600 files: under a minute. Stage B: about a minute. Stage C over 22,319 rows: about a minute. D: seconds.

Box builder:

```
(.id | tostring) as $g | .gameDate as $d | .startTimeUTC as $st | .awayTeam.abbrev as $a | .homeTeam.abbrev as $h | (.playerByGameStats // {}) as $P | (["awayTeam", "homeTeam"][] as $side | ($P[$side] // {}) as $T | (($T.forwards // []) + ($T.defense // []))[] | {bx: 1, g: $g, d: $d, start: $st, id: (.playerId | tostring), nm: .name.default, t: (if $side == "awayTeam" then $a else $h end), opp: (if $side == "awayTeam" then $h else $a end), ha: (if $side == "awayTeam" then "away" else "home" end), pos: (if .position == "D" then "D" else "F" end), sog: .sog, toi: .toi, pts: .points})
```

Prod builder:

```
.generated as $gen | .date as $d | .players | [.[]] | .[] | select(.markets.player_shots_on_goal.pmf != null) | {src: "prod", d: $d, gen: $gen, id: (.athlete_id | tostring), g: (.event_id | tostring), sm: .markets.player_shots_on_goal.mean, sp: .markets.player_shots_on_goal.pmf, fa: .markets.player_shots_on_goal.features_asof}
```

Slate target builder (dispatches on a field only one input has):

```
reduce inputs as $r ({ev: {}, pl: [], gen: null}; if ($r | has("gameWeek")) then reduce ($r.gameWeek[] | .date as $dd | .games[] | . + {dd: $dd}) as $e (.; .ev[($e.id | tostring)] = {d: $e.dd, start: $e.startTimeUTC, a: $e.awayTeam.abbrev, h: $e.homeTeam.abbrev}) else (.gen = $r.generated | .pl = ($r.players | [.[]] | map({id: .athlete_id, nm: .display, t: .team, g: .event_id, sm: .markets.player_shots_on_goal.mean, sp: .markets.player_shots_on_goal.pmf, fa: .markets.player_shots_on_goal.features_asof, pm: .markets.player_points.mean}))) end) | . as $S | $S.pl[] | . as $p | $S.ev[$p.g] as $e | select($e != null) | {tg: 1, d: $e.d, g: $p.g, id: $p.id, nm: $p.nm, t: $p.t, opp: (if $p.t == $e.h then $e.a else $e.h end), ha: (if $p.t == $e.h then "home" else "away" end), start: $e.start, pgen: $S.gen, sm: $p.sm, sp: $p.sp, fa: $p.fa, pm: $p.pm}
```

## Row classes in stage B

`tg` 1 = slate target; 2 = box row for a game with no play-by-play on disk (Dec 26: games 2026020601–611); 3 = box row for a game that is on disk. Box rows are the targets for the replay, so `y` is the official SOG, not the play-by-play count. A slate target and a box row with the same game and player collapse to one row.

Stage B compact fields: `c` = [games, SOG, missed, opponent-blocked, teammate-blocked] before the date; `mp` = prior season [gp, SOG, missed, blocked, attempts]; `ot` / `tt` = opponent / own team sums (`sf mf bf tbf` for, `sa ma ba tba` against); `lg` = league sums; `gmax` = newest game date in the state; `miss_t` / `miss_o` = earlier box-only games of the team / opponent; `f` = features (report section 4.3).

## Files

| File | Rows | Content |
|---|---:|---|
| `stage_a_games.jsonl` | 600 | Stage A game rows, 2026-09-29 to 2026-12-22 |
| `box_rows_all.jsonl` | 22,032 | Official skater box rows, 611 games (game 2026020600 is read from both folders; stage B drops duplicates) |
| `prod_all.jsonl` | 17,505 | Production v3 SOG pmf rows, 52 slates (Oct 21–Dec 28) |
| `targets_slate_2026-12-27.jsonl` | 323 | `tg: 1` rows with the production pmf attached |
| `stage_b_asof.jsonl` | 22,319 | 21,600 history, 396 Dec 26, 323 slate |
| `shadow_nhl01_2026-12-27.jsonl` | 323 | Stage C, schema `cla239.nhl01.v1` |
| `trk_pts_2026-12-27.jsonl`, `shadow_legs_nhl01_2026-12-27.jsonl` | 108 | Tracker rows and stage D leg rows, schema `cla239.nhl01.leg.v1` |
| `replay_compact.jsonl` | 21,996 | Every box player-game through stage C: `d g id pos y st fl cr rb lb ld ld0 sm gen start R` (`R` = rungs as `[k, p_prod, p_twin, p_blend]`); 13,256 rows have a production pmf |
| `dabble_sog_replay.jsonl` | 148 | `CLA-149_scripts/dab_sog.jsonl` joined by date and name key: flag, production and blend probability of the offered line |
| `res_V1_box_reconcile.json` | | Play-by-play SOG vs box (the pass also counts the 36 duplicate rows of game 600) |
| `res_V2_parity_cla149.json`, `res_V3_ld0_by_fold.json` | | Parity with CLA-149 `wf.jsonl` and `tb.jsonl` |
| `res_P1_count_logloss.jsonl` | | Report 7.2 (units of 1e-4 per row) |
| `res_P2_arm_tables.jsonl` | | Report 7.3, own-selection tables |
| `res_P6b_paired_precise.jsonl`, `res_P6_paired_and_contrasts.jsonl` | | Report 7.3 paired Brier (units of 1e-6) and 7.5 contrasts |
| `res_P4_calibration.jsonl` | | Report 7.4 |
| `res_P3_flags.jsonl` | | Report 7.5 |
| `res_P5_walkforward_shift.jsonl` | | Report 7.6 (Brier differences in units of 1e-2, two decimals) |
| `res_D1_dabble_sog.json` | | Report 7.7 |
| `tests/fixture_pbp_game.json` | 1 game | 15 plays, one per classification branch |
| `tests/fixture_stage_b_inputs.jsonl` | 17 | 3 games, 3 priors, 6 box rows (2 for a game with no play-by-play), 5 slate targets |
| `tests/fixture_future_games.jsonl` | 3 | Games on and after the slate date (leak canary input) |
| `tests/fixture_legs.jsonl` | 4 | Tracker rows: a repeated leg, a joined leg, an unknown player quoted after tip |
| `tests/expected_stage_a.jsonl`, `expected_stage_b.jsonl`, `expected_stage_b_future.jsonl`, `expected_stage_c.jsonl`, `expected_stage_d.jsonl` | 1, 11, 11, 11, 3 | jq outputs on the fixtures; the goldens the Python tests compare against |

## Scoring helpers (input `replay_compact.jsonl`, `jq -s -c`)

```
def fold: if .d < "2026-11-01" then "pre" elif .d <= "2026-11-13" then "F1" elif .d <= "2026-11-25" then "F2" elif .d <= "2026-12-09" then "F3" elif .d <= "2026-12-22" then "F4" else "H" end;
def cs(f): length as $n | ((map(f) | add) / $n) as $m | (group_by(.d) | map((map(f) | add) - length * $m)) as $D | ($D | length) as $C | {n: $n, m: $m, se: (if $C > 1 then ((($D | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n) else null end)};
def legs($i): . as $r | ($r.R | map(select(.[$i] != null and .[$i] >= 0.90)) | max_by(.[0])) as $f | ($r.R | map(select(.[$i] != null and (1 - .[$i]) >= 0.90)) | min_by(.[0])) as $c | [(if $f then {ty: "F", k: $f[0], p: $f[$i], hit: (if $r.y >= $f[0] then 1 else 0 end)} else empty end), (if $c then {ty: "C", k: $c[0], p: (1 - $c[$i]), hit: (if $r.y < $c[0] then 1 else 0 end)} else empty end)];
```

`$i` = 1 production, 2 twin, 3 blend. Flag tables use `legs(1)` on rows with `.sm != null`. Contrast standard errors use per-date sums of `(v − m1)/n1` for flagged rows and `−(v − m0)/n0` for the rest.

## Traps met

- 8.27% of `blocked-shot` events are `teammate-blocked`. They belong in the player's blocked share (the MoneyPuck prior includes them) and not in the opponent's block index.
- The production forecast file for 21 slates is stamped at or after that game's start (4,601 of 13,256 joined rows). `features_asof` is earlier than the slate date on every row, so no outcome leaks, but use `gen < start` when a pre-game file is required.
- Production pmf arrays vary in length (4 to 21 entries); never index a fixed support.
- One fixture ceiling sits exactly on 0.90 (pmf prefix sum). jq and Python agree only if the prefix is summed left to right.
- jq `round` is half away from zero; Python `round` is half to even. The port uses `floor(x + 0.5)`.
- `data/raw/nhl_box` has the Dec 26 box scores but no play-by-play exists for them on disk, so the Dec 27 slate rows for BOS, CBJ, MTL, NJD and NYI are one game stale.
- `date` showed about half the elapsed time I assumed at every check.
