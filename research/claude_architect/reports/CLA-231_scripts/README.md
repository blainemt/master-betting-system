# CLA-231 scripts: wide-open 3PA frequency (NBA-04) shadow prototype

Built 2026-12-27 by Claude Architect Worker 5. Read-only on `data/`. Report:
`../cla-231_implementation_prototype_wide_open_3pa_frequency_6_ft.md`.

**What ran and what did not.** Python was refused in this runner (`python3 -c "print(1)"` needs approval), and so
was `jq -f`. Every number and every output file here came from the five jq programs below, pasted inline between
single quotes. `cla231_wide_open_3pa.py` and its unittest file are a port of those programs and have **never been
executed**. First step wherever Python runs: `python3 -m unittest test_cla231_wide_open_3pa -v` from this folder.

## Files

| File | Rows | What it is |
|---|---|---|
| `stage_a_shot_classes.jq` | | ESPN summary -> one game row (box line + three-point shot classes, for and allowed) |
| `stage_b_asof_upcoming.jq` | | game rows + scoreboards + injuries + clock -> strictly prior features for a coming slate |
| `stage_b_history.jq` | | same features for every past player-game, with the outcome (walk-forward input) |
| `stage_c_shadow_rows.jq` | | as-of rows + coefficients (+ optional quotes) -> shadow rows, schema `cla231.nba04.v1` |
| `stage_d_exact_merge.jq` | | shadow rows + NBA Stats closest-defender snapshots -> exact 6+ ft fields (fixture only) |
| `ga231.jsonl` | 344 | stage A output: `{gid, date (Pacific), tip (epoch), T: [team rows with f / al], P: [player rows]}` |
| `feat231.jsonl` | 7,079 | stage B history output: `hg, pmin, pt3, pm, r3, mu3, wosh, wost, push, wo36, o36, t36, fg3, dg, das, dat, dash`, outcomes `y3, ymin, ytpa, ys3` |
| `wf231_v2.json` | 1 | six chronological folds (`Z`, `w0`, `w1`, `dd`, `te` rows with `pp, p0, p1, q0[], q1[], z[]`) plus `final`; baseline mean `pm * t36 / 36 * fg3` |
| `wf231.json` | 1 | same with the makes-per-minute baseline (`mu3` field); kept for comparison only |
| `coef231.json` | 1 | `.final` of `wf231_v2.json`: the coefficients behind today's file |
| `clock_run.json` | 1 | `{now, horizon_s}` used for the Dec 27 run |
| `asof_upcoming.jsonl` | 313 | stage B upcoming output for Dec 27 |
| `shadow_nba04_2026-12-27.jsonl` | 3,756 | **the shadow file**: 313 players x 6 rungs x 2 sides, 79 keys |
| `res_real_legs.json` | 1 | out-of-fold shadow probabilities vs the mid on 2,573 real Kalshi threes legs |
| `res_prot_replay.json` | 1 | replayed pipeline vs 99 graded placed `KXNBA3PTPROT` legs (Dec 21 to 25) |
| `res_dabble.json` | 1 | out-of-fold shadow probabilities on 96 graded Dabble threes legs |
| `cla231_wide_open_3pa.py`, `test_cla231_wide_open_3pa.py` | | Python port and 29 unittest methods. Never executed |
| `tests/fixture_a_summary.json`, `expected_a.jsonl` | | synthetic ESPN summary and stage A golden row |
| `tests/fixture_b_inputs.jsonl`, `expected_b.jsonl` | | game rows, clock, scoreboard, injuries (one stream) and stage B golden rows |
| `tests/fixture_c_inputs.jsonl`, `expected_c.jsonl` | | coefficients, as-of rows, quotes and stage C golden rows (48) |
| `tests/fixture_d_snapshots.jsonl`, `expected_d.jsonl` | | synthetic tracking snapshots and stage D golden rows |
| `tests/clock_replay_12{21,22,23,25}.json`, `replay_12*.jsonl` | | replay clocks (first tip minus 60 s) and stage B outputs |
| `tests/coef_fold5.json` | | fold 5 coefficients (trained on dates before Dec 17) used for the replays |
| `tests/quotes_1221.jsonl` | 305 | Dec 21 last pre-tip threes quotes in forward-tracker layout (from `CLA-053_scripts/nba_panel_box.jsonl`) |
| `tests/replay_shadow_1221_1225.jsonl` | 10,380 | stage C output for the four replayed slates |

## Commands (each `<...>` is the body of the named `.jq` file pasted inline)

```
# A. all summaries -> ga231.jsonl
cat data/raw/nba_v2/summary/*.json | jq -c '<stage_a_shot_classes.jq>' > ga231.jsonl

# B (history). walk-forward features
jq -s -c '<stage_b_history.jq>' ga231.jsonl > feat231.jsonl

# B (upcoming). one stream; the program tells the inputs apart by a field only one of them has
jq -n -c '{now: (now | floor), horizon_s: 86400}' > clock_run.json
cat ga231.jsonl clock_run.json data/raw/nba_v2/scoreboard/2026-1*.json data/raw/nba_v2/injuries/<latest>.json \
  | jq -n -c '<stage_b_asof_upcoming.jq>' > asof_upcoming.jsonl

# C. shadow rows (append a forward-tracker style quotes file to the stream when one exists)
cat asof_upcoming.jsonl coef231.json | jq -n -c '<stage_c_shadow_rows.jq>' > shadow_nba04_<slate>.jsonl

# D. only when closest-defender snapshots exist
cat shadow_nba04_<slate>.jsonl snapshots.jsonl | jq -n -c '<stage_d_exact_merge.jq>' > shadow_nba04_<slate>_exact.jsonl
```

Dispatch fields: game row `gid`; clock `now`; scoreboard `events`; anything else is the injury file. Stage C:
coefficients `w1`; as-of row `slate`; quote `ticker`. Stage D: shadow row `schema_version`; snapshot `src`.

The walk-forward fit (about two minutes, run in the background) is the CLA-141 program P5 with three changes:
eligibility `hg >= 5 and dg >= 5 and pm >= 12`, baseline mean `pm * t36 / 36 * fg3`, control `zt = z(dat)`, and
folds `dates[8 + f * floor((n_dates - 8) / 6)]`. Feature order in `q0`, `q1`, `z`, `dd`:
`["dat","das","dash","wo36","wosh","o36","t36","xwo"]`.

## Golden values

| Check | Value |
|---|---|
| Stage A totals | 344 games, 7,578 player-games, 25,872 attempts (heaves dropped), 17,138 set jumpers, 6,935 strict twin, box 25,876 3PA / 9,193 3PM |
| Parity with `CLA-141_scripts/pgx.jsonl` | player-games, attempts, set jumpers, box lines identical; strict twin 6,935 vs 7,107 (corner cut `y <= 9` here, `y <= 10` with missing coordinates counted there) |
| Stage B history | 7,079 rows, 4,555 eligible, 47 dates, 0 rows whose last input date is not earlier than the game |
| Fixture assertions | A 10 of 10, B 17 of 17, C 22 of 22, D 9 of 9 |
| Replay parity (Dec 21) | 217 played, 262 listed, 206 in both; 17 features equal to 1e-9 for 205; the other is a player listed under his previous team |
| Final coefficients | `w0 = [-0.0505, 0.9002]`, `w1 = [-0.0506, 0.9010, 0.0692]`, `dd[das][1] = 0.0109` |
| Dec 27 file | 3,756 rows, 12 games, 313 players, 1,966 rated, 46 INFO / 3,458 WARN / 252 BLOCK, 23 `YES_FLOOR_90`, 0 non-zero weights |

## Traps

- ESPN summaries on disk stop at Dec 21 for most teams (Dec 22, 23 and 26 have none, Dec 25 has 2 of 5; there is
  also a hole between Nov 13 and Dec 1). Stage B counts this per team from the scoreboards and stage C raises
  `STALE_BOX_TEAM` / `COVERAGE_GAP_TEAM`. Scoreboard files include preseason: filter `season.type == 2`.
- `data/raw/nba_v2/scoreboard/<date>.json` is captured before the games, so every event reads
  `STATUS_SCHEDULED`; decide "should be final" from the tip time, not from the status.
- The loss-autopsy ledger's `slate_date` is the ticket date, not the game date; `line` is null on some rows and
  `2.0` (which jq prints as `"2.0"`) on others; `player` is null on the Dec 23 rows; names carry diacritics
  (`Luka Dončić`) that ESPN names do not. Join a Kalshi leg on the ticker: date token, player code
  (first initial + surname) and trailing rung. Codes collide for players sharing initial and surname
  (5 of 99 legs here); those legs get no row.
- A player traded since his last game is listed under his old team until he plays for the new one.
- `jq` `tostring` keeps `2.0`; coerce with `tonumber` from the ticker instead.
- A jq program with a bare `$G` divisor of zero aborts the whole pass: guard `se == 0` when a region has one date.
- Slate date is a fixed UTC minus 8 hours. Fine for NBA tips; wrong label by a day for nothing on this schedule.

## Timing

About 35 minutes of wall clock and roughly 45 tool turns; the two fits ran in the background (about two minutes each).
