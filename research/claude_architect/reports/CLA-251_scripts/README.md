# CLA-251 scripts: bench-depth minutes stability (catalog NCAAB-03), shadow prototype

Built 2026-12-27. Python 3 standard library only. Reads JSON / JSONL, opens no database, calls no network or trading API, and writes only into this folder. Everything here was executed in the session that wrote it (Python 3.13.5).

`R` = `research/claude_architect/reports`, `S` = `R/CLA-251_scripts`. Run from the repo root.

```
python3 -B -m unittest discover -v -s S -p "test_*.py"          # 25 tests
python3 -B S/bench_minutes_stability.py selftest --box R/CLA-147_scripts/g147.jsonl --ref R/CLA-161_scripts/nba_bench_state.jsonl
python3 -B S/bench_minutes_stability.py shadow --box R/CLA-147_scripts/g147.jsonl \
    --targets R/CLA-236_scripts/targets_2026-12-27.jsonl --slate 2026-12-27 --out S/shadow_nba_2026-12-27.jsonl
python3 -B S/backtest_cla251.py        # backtest_results.json, forward ledger, post-mortem misses
python3 -B S/followup_checks.py        # followup_results.json
python3 -B S/demo_consumers.py         # demo_audit_output.json
```

`-B` keeps Python from writing a `__pycache__` folder.

## Inputs

| Argument | Layout |
|---|---|
| `--box` | Slim games: `{id, dt (UTC ISO), teams:[{a, s, ha}], players:[{t, id, n, s, min}]}`. To build it from raw ESPN summaries, call `load_espn_summary(path)` on each `data/raw/nba_v2/summary/<event>.json` (returns `None` for an unfinished game) |
| `--targets` | One JSON line per player per scheduled game: `{id, nm, t, opp, g, dt}` (ESPN athlete id, name, team, opponent, event id, tip UTC) |
| `--slate` | Slate date `YYYY-MM-DD`; only games with an earlier slate date are used |

## Module map (`bench_minutes_stability.py`)

| Function | Use |
|---|---|
| `BoxIndex.from_games(games)`, `BoxIndex(team_rows, "NCAAB")` | Build the as-of index |
| `index.team_state(team, slate)`, `index.player_state(id, slate)`, `index.state_as_of(id, slate)` | State from strictly earlier games |
| `flags(ps, b)` | `is_starter`, `flag_vol_starter` (SD ≥ 6.0), `flag_deep_rot` (`n10m` ≥ 9.6) |
| `player_row`, `game_row`, `build_shadow`, `validate_row` | Shadow rows, schema `cla251.bench_minutes_stability.v1` |
| `index_rows`, `find_row` | Consumer lookup by player id, then by name key |
| `annotate_leg`, `audit_ticket` | Advisory flags plus standing-rule checks (\*PROT on Kalshi YES props, Dabble exactly 16 legs). Never blocks on a bench flag |
| `pick_replacement` | Different-player replacement at a similar ask; never a tighter rung on the same player. Unused in v1 |
| `postmortem_tags` | `MIN_HIGH`, `MIN_LOW`, `MIN_NORMAL`, `BLOWOUT`, `VOL_STARTER`, `DEEP_ROT`, miss labels |
| `ncaab_team_rows` | Adapter for `CLA-069_scripts/pbp_game_2027.jsonl` + `CLA-044_scripts/analysis_2027.jsonl` |

## Outputs in this folder

| File | Rows | Content |
|---|---|---|
| `shadow_nba_2026-12-27.jsonl` | 436 | 424 player rows, 12 game rows. Provisional: the box folder has no games for Dec 22–24 or Dec 26 |
| `forward_ledger_2026-12-26.jsonl` | 248 | Graded Dec 26 legs with frozen flags (promotion ledger seed) |
| `postmortem_placed_misses_dec01_dec25.jsonl` | 270 | Missed placed NBA legs with minutes tags |
| `backtest_results.json`, `followup_results.json` | — | Every number in the report |
| `demo_audit_output.json` | — | Pre-bet audit and post-mortem of one 46-leg Dec 25 ticket |
| `test_output.txt` | — | Verbose test run |

## Traps met

- `research/loss_autopsy/legs_all.jsonl`: join by `player_id`. A name join matches nothing on Dec 15, 17, 18, 21, 22 and 23 (907 of 1,466 unique NO legs matched), which is what produced the placed-ticket "reversal" in CLA-161.
- `CLA-236_scripts/fwd26_legs.jsonl` has rows without `ser`, `ask` or `id`; filter before use.
- The NBA summary folder has holes (Nov 18–30, Dec 22–24, Dec 26). Check `team_stale_days` before trusting a row.
- Game rows for a slate come from the targets' `(g, t, opp)`; a target file without `opp` yields no game rows.
