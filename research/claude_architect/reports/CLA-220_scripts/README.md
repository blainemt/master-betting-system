# CLA-220 scripts: NFL-04 time-to-throw vs opponent pressure (shadow prototype)

Written 2026-12-27 (PT). Research only. Report: `../cla-220_implementation_prototype_time_to_throw_vs_opponent_pressure.md`.

Nothing here opens a database, calls a trading API or edits production code. Every output row carries `promoted: false` and `decision_used: false`.

## What ran and what did not

| Piece | State |
|---|---|
| jq pipeline (stages A, B, C) | **Executed** in this session, inline. It is the tested reference |
| `tests/assertions.jq` (17 fixture assertions) | **Executed** inline: 17 of 17 passed |
| Golden checks on the real 2026 output (9) | **Executed**: 9 of 9 passed |
| `*.jq` files | Copies of the inline programs. `jq -f` is refused in the parallel runner, so the files themselves were not run |
| `ttt_pressure_shadow.py`, `test_ttt_pressure_shadow.py` | **Not executed** (every `python3` call was refused). First job: run the tests |

## Files

| File | Rows | What it is |
|---|---:|---|
| `stage_a_parse.jq` | | Stage A: games CSV + weekly player CSVs into `{gm, tg, q}` |
| `stage_b_windows.jq` | | Stage B: strictly-prior last-8 windows per offence per game |
| `stage_c_shadow.jq` | | Stage C: features, tags, shadow row (`cla220.nfl04.v1`) |
| `stage_a.json` | 272 games, 1,026 team-games, 92 QBs | Stage A output for season 2026 (2025 and 2026 weekly files) |
| `stage_b_windows.jsonl` | 544 | Stage B output, generated-at 2026-12-27T13:45:00Z |
| `shadow_offence_2026.jsonl` | 544 | Stage C output, every 2026 offence-game. Golden file for the Python parity test |
| `shadow_slate_2026w16.jsonl` | 20 | Rows for the ten week-16 games not kicked off at generation time |
| `ttt_pressure_shadow.py` | | Python port, standard library only (unexecuted) |
| `test_ttt_pressure_shadow.py` | | unittest file: 17 fixture cases, helper cases, jq-golden parity, full-season parity (unexecuted) |
| `tests/fixture_stage_a.json`, `tests/fixture_windows.jsonl` | | Synthetic fixtures for stages B and C |
| `tests/out_stage_b.jsonl`, `tests/out_stage_c.jsonl` | 6, 5 | jq outputs on the fixtures (goldens) |
| `tests/assertions.jq` | | The 17 assertions |
| `bt1_sack_under.json` | | Walk-forward test of the sack-under delta (full precision) |
| `bt23_tag_tests.json` | | Clustered contrasts and walk-forward flag shifts for QB and receiver tags |
| `bt2_qb_p90.jsonl`, `bt3_rc_p90.jsonl` | 10,887 and 16,589 | Slim 90%+ leg extracts from CLA-130 (regenerable, 5 MB) |

## Run it

Where `jq -f` is allowed (from the repo root; `D=research/claude_architect/reports/CLA-220_scripts`):

```
cat data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv data/raw/nfl_week_2025.csv data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv | jq -R -n -c -f D/stage_a_parse.jq > D/stage_a.json
jq -c -f D/stage_b_windows.jq D/stage_a.json > D/stage_b_windows.jsonl
jq -c -f D/stage_c_shadow.jq D/stage_b_windows.jsonl > D/shadow_offence_2026.jsonl
jq -c 'select(.kicked_off == false and .week == 16)' D/shadow_offence_2026.jsonl > D/shadow_slate_2026w16.jsonl
```

Tests:

```
jq -c -f D/stage_b_windows.jq D/tests/fixture_stage_a.json > D/tests/out_stage_b.jsonl     (with $NOW set to 2026-11-10T00:00:00Z)
jq -c -f D/stage_c_shadow.jq D/tests/fixture_windows.jsonl > D/tests/out_stage_c.jsonl
cat D/tests/out_stage_b.jsonl D/tests/out_stage_c.jsonl | jq -s -c -f D/tests/assertions.jq
python3 -m unittest research/claude_architect/reports/CLA-220_scripts/test_ttt_pressure_shadow.py
```

In the parallel runner each program body was pasted inline in single quotes instead of `-f`. Two values are edited by hand in the jq files: the season (`2026 as $S` in stage A) and the generation time (`$NOW` in stage B). The daylight-saving dates in stage B's `kutc` are the 2026 dates; the Python port uses the time-zone database instead.

Weekly CSV columns used (0-based, checked against the 2026 header): 0 `player_id`, 3 `position`, 4 `position_group`, 6 `season`, 7 `week`, 9 `game_id`, 10 `team`, 11 `opponent_team`, 13 `attempts`, 17 `sacks_suffered`, 21 `passing_air_yards`, 32 `carries`, 70 `def_sacks`, 72 `def_qb_hits`. Games CSV: 0 `game_id`, 1 `season`, 3 `week`, 4 `gameday`, 6 `gametime`, 7 `away_team`, 8 `away_score`, 9 `home_team`, 20 `espn`, 26 `spread_line`, 29 `total_line`, 37 to 40 quarterback ids and names.

## Golden values (2026-12-27 run)

- Stage A: 272 games, 1,026 team-games, 92 quarterbacks, latest stat week 2026 week 16 (four games).
- Stage B: 544 rows; 460 kicked off; 62 with a missing prior game (30 in week 17, 32 in week 18).
- Stage C status: OK 405, NO_QB_HISTORY 83, NO_LISTED_STARTER 32, STALE_INPUTS 24.
- Kicked-off rows: `sack_under_tag` RISK 120, NEUTRAL 216, CLEAN 52, UNKNOWN 72; `QB_SLOW_HOLD_CEIL` 70; `SLOW_VS_HEAT` 63.
- Slate (week 16, 20 rows): OK 15, NO_QB_HISTORY 5.
- Parity with `CLA-130_scripts/tf.jsonl`: 456 of 456 team-games equal on all 13 window sums and on the starter id.
- Parity with an earlier independent CLA-220 build (deleted after the check): 544 of 544 windows equal; maximum feature difference 0 at four decimals.
- Fixture rows (stage C): T1 `qsk_z` 2.2362, `hold_z` 0.6639, delta -0.2729; T2 -1.932, -1.9789, +0.3353; T3 `hold_z` 2.1435, `def_qbhit_z` 2.266, `hxd` 4.857.

## Analysis programs (all read CLA-130 leg files; run from the repo root)

Shared definitions used below:

```
def cl: if . < 0.000001 then 0.000001 elif . > 0.999999 then 0.999999 else . end;
def lg: cl | (. / (1 - .)) | log;
def sgm: 1 / (1 + ((0 - .) | exp));
def fit2: . as $R | reduce range(0; 10) as $i ([0, 0]; . as $c | (reduce $R[] as $r ([0,0,0,0,0]; (($r.o + $c[0] + $c[1] * $r.x) | sgm) as $p | ($p * (1 - $p)) as $w | [.[0] + ($r.y - $p), .[1] + ($r.y - $p) * $r.x, .[2] + $w, .[3] + $w * $r.x, .[4] + $w * $r.x * $r.x])) as $g | ($g[2] * ($g[4] + 0.01) - $g[3] * $g[3]) as $det | if ($det | fabs) < 0.000000000001 then $c else [$c[0] + (($g[4] + 0.01) * $g[0] - $g[3] * $g[1]) / $det, $c[1] + ($g[2] * $g[1] - $g[3] * $g[0]) / $det] end);
```

`fit2` is CLA-130's two-parameter offset logit (intercept and slope on a fixed offset, ten Newton steps, ridge 0.01 on the slope). With `x = 0` on every row it fits the intercept only.

### bt1: sack-under delta, expanding walk-forward (`bt1_sack_under.json`)

Input `CLA-130_scripts/legs_df2.jsonl` (27,939 defender under-0.5-sacks legs, 2022 to 2026; `p0` is CLA-130's position-specific walk-forward baseline). For each test season S in 2023 to 2026: fit `[a, b]` on legs with season < S using offset `logit(p0)` and `x = F.zq` (the opposing starter's `qsk_z`); score season S with `p1 = sgm(logit(p0) + a + b * zq)`. The S = 2027 fit (all legs) gives the frozen coefficients `a = 0.0534`, `b = -0.1459`. Outputs: fold coefficients, pooled and per-season Brier with a week-clustered t, tag cells (RISK / NEUTRAL / CLEAN) overall, at `p0 >= 0.9`, by position group and by season, and 2.5-point calibration buckets on `p1` and `p0`.

Cluster SE: `d_i = (y - p1)^2 - (y - p0)^2`; clusters are season-weeks; `var(mean d) = sum_c (S_c - n_c * dbar)^2 / n^2 * m / (m - 1)`.

### bt23: tags on quarterback and receiver legs (`bt23_tag_tests.json`)

Extracts:

```
jq -c 'select(.ty != "mech" and .F.hold != null and .p0 >= 0.9) | {fam: ("qb_" + .ty), mk, k, s, wk: (.s * 100 + .w), g, tm, y, p: .p0, hold: .F.hold, dpr: .F.dpr, olp: .F.olp}' CLA-130_scripts/legs_qb.jsonl > bt2_qb_p90.jsonl
jq -c 'select(.F.hold != null) | if .i <= 2 and .p0 >= 0.9 then {fam: "rc_floor", mk, k: .i, s, wk: (.s * 100 + .w), g, tm, y, p: .p0, hold: .F.hold, dpr: .F.dpr, olp: .F.olp} elif .i >= 4 and .p0 <= 0.1 then {fam: "rc_ceil", mk, k: .i, s, wk: (.s * 100 + .w), g, tm, y: (1 - .y), p: (1 - .p0), hold: .F.hold, dpr: .F.dpr, olp: .F.olp} else empty end' CLA-130_scripts/legs_rc.jsonl > bt3_rc_p90.jsonl
```

`rc_ceil` is the NO side of the 75+ / 100+ yard and 6+ / 8+ reception rungs where the CLA-081 over-probability is 0.10 or less.

For a family and a flag the program reports: flagged and unflagged n, hit rate and mean probability; the residual gap (flagged minus unflagged) with a week-clustered z by linearisation; the same by season; and a walk-forward flag shift. The shift: for each test season after the first, fit an intercept-only recalibration and an intercept-plus-flag recalibration on earlier seasons inside the 90%+ zone, score the test season with both, and report the Brier difference (flag model minus intercept-only) with a week-clustered t. Specs run: `qb_floor` x SLOW_VS_HEAT, `qb_ceil` x (hold >= 1), `rc_floor` x SLOW_VS_HEAT, `rc_floor` x (dpr >= 0.5), `rc_floor` x (hold >= 0.5), `rc_floor` x (dpr >= 0.5 and hold < 0.5), `rc_ceil` x (hold >= 1), `rc_ceil` x SLOW_VS_HEAT.

### Real-leg replays

Dabble sack-under legs (30 unique legs, Nov 15 to 25): rows of `CLA-088_scripts/legs_u.jsonl` with `lg == "nfl"` and `stat == "sacks"`, joined to `shadow_offence_2026.jsonl` on `espn_event_id == ev` and `defence == team`, graded from `CLA-130_scripts/def.jsonl` on a letters-only lower-case name plus `game_id` (hit when sacks < 0.5).

Kalshi legs (164 unique ticker + side, Dec 14 to 25): rows of `research/loss_autopsy/legs_all.jsonl` with `sport == "nfl"` and ticker matching `^KXNFL(PASS|REC)`. Ticker `KXNFLPASSCOMP-26DEC14PITJAC-JACTLAWRENCE16-15` splits on `-`: part 1 is date plus `kalshi_teams` (away then home), part 2 starts with the player's team code. Join: `kalshi_teams` equal and the player segment starts with the Kalshi code of `offence` (`JAX` is `JAC`, `LA` is `LAR`). 164 of 164 joined.

## Traps met

- `jq -f`, `python3 <anything>` and `duckdb` are refused in the parallel runner; a redirected jq pass prints nothing, so chain a small summary after it with `&&`.
- The stage B fixture needs `$NOW` set before the fixture kickoffs (2026-11-10) or test B9 fails.
- `sack_under_lo_delta` uses `qsk_z` only, while the RISK tag also fires on `hold_z >= 1`. A hold-only RISK row can therefore carry a near-zero delta (fixture T3). Both are intended: the tag is the veto candidate, the delta is the continuous shadow probability.
- The games file lists the actual starter for played games and a projected starter for future ones. A late quarterback change needs a re-run with the corrected id.
- Week 17 and 18 rows are STALE_INPUTS or NO_LISTED_STARTER until week 16 stats and starters land.
- The clock in this runner ran about half as fast as it felt; `date` showed 18 minutes at the point the write-up began.
