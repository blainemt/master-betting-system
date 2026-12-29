# CLA-132 scripts: QB scramble rate vs man coverage

Built 2026-12-26 (PT) by Claude Architect Worker 5. Research only. Everything here was produced with
single-line `jq` programs; Python, DuckDB and gzip were refused in the runner, so the compressed play-by-play
and the participation parquet (the only man/zone labels on disk) were **not** read.

## Files

| File | Rows | One row per | Notes |
|---|---:|---|---|
| `pt.jsonl` | 3,842 | team-game 2020 to 2026 week 16 | `data/raw/nfl_v2/v3/pbp_teams.csv` as JSONL: `g`, `tm`, `df`, `plays`, `pp`, `db` (team `qb_dropback`) |
| `qg.jsonl` | 4,602 | QB with any pass, sack or carry in a game | from `CLA-066_scripts/pg.jsonl` + `pt.jsonl`: `att`, `sk`, `car`, `ry`, `py`, team `tdb`/`tatt`/`tsk`, `raw` = `tdb - tatt - tsk` (twin scrambles, team level), `sh` share of team attempts+sacks, `scr` = max(raw, 0) x `sh` |
| `pff_pass.jsonl` | 1 per PFF passer | PFF passing snapshot of 2026-12-26 | `att`, `db`, `sk`, `scr`, `spk`; used only to validate the twin |
| `qf.jsonl` | 3,155 | full-game QB start (at least 10 attempts and 75% of team attempts+sacks) with 4+ prior qualifying games | strictly prior features: `sr8`, `db8`, `ry8`, `rymd`, `car8`, `py8`, `pymd`, `att8`, `osa8`, `osk8`, `oqry8`, plus `fav`, `tot`, `day` from `CLA-081_scripts/gm.jsonl` |
| `qf2.jsonl` | 3,155 (3,027 with `oadj8`) | same | adds `oadj8` (opponent-adjusted defence scramble index), `oadjraw`, `nd2`, `exscr` |
| `qpart.jsonl` | 164 | partial game by the previous week's primary passer | same features, `part: 1`, `sh`; used as a pessimistic sensitivity for floors |
| `wf.jsonl` | 6 coef + 18,768 | first walk-forward (base without rung terms) | kept for transparency; its apparent gain from the scramble term was a base misfit |
| `wf2.jsonl` | 6 coef + 19,688 | walk-forward used in the report | `kind: "coef"` rows per fold (`S` = test season; `S: 2027` = all-data fit) and `kind: "p"` rows: `k` rung, `y`, `p0` base, `p1` +`zs`, `p3` +`zs`,`zo`,`zs*zo`, `part` |
| `qb_py_floor.jsonl` | 14,202 | QB passing-yard floor rows | `grep '"pos":"QB"'` of `CLA-105_scripts/fl105.jsonl` |
| `kx16_qb_scored.jsonl` | 135 | Kalshi QB rushing rung quote, Week 16 snapshot | `yb`, `ya`, `mid`, frozen-model `p0`, `p3`, features |
| `cla132_scramble_man_proto.py` | - | - | prototype of the exact man/zone feature, the twin and the shadow row. **Never executed** |

## Feature definitions (all strictly before the game being predicted)

- Order key `t = season * 100 + week`. A window is the last 8 games with `t` below the current game, from the
  current or previous season; at least 4 are required.
- `scr` (twin): team `qb_dropback` minus team pass attempts minus team sacks, floored at 0, split across the
  team's quarterbacks by share of attempts plus sacks.
- `sr8` = (sum of `scr` + 5) / (sum of `att + sk + scr` + 100) over the QB's window of games with `att + sk >= 10`.
- `oadj8` = (scrambles allowed + 10) / (expected + 10) over the defence's window, where expected = opposing team
  dropbacks x the opposing starter's own as-of `sr8`.
- `osa8` = (scrambles allowed + 7.5) / (dropbacks faced + 150); `oqry8` = QB rushing yards allowed per game.
- `zs = (sr8 - 0.0507) / 0.0214`, `zo = (oadj8 - 1) / 0.1765` (missing index -> 0), `zq = (oqry8 - 18.15) / 7.68`.
- Ladder vector for rung `k`: `[1, lr, lr^2, lm, c8, lk, lr*lk, zs, zo, zs*zo]` with
  `lr = ln((k+3)/(max(ry8,0)+3))`, `lm = ln((k+3)/(max(rymd,0)+3))`, `c8 = ln(1+car8) - 1.45`, `lk = ln(k/25)`.

## Programs (run from the repo root; each is one line in the report appendix order)

1. `pt.jsonl`: `jq -R -c 'split(",") | select(.[0] != "game_id") | {src:"pt", g:.[0], tm:.[1], df:.[2], plays:(.[4]|tonumber), pp:(.[6]|tonumber), db:(.[7]|tonumber)}' data/raw/nfl_v2/v3/pbp_teams.csv`
2. `qg.jsonl`: `cat pt.jsonl CLA-066_scripts/pg.jsonl | jq -n -c 'reduce inputs as $r ({pt:{}, T:{}, Q:{}}; ...)'` builds the
   team dropback map, team attempt and sack sums and the QB rows, then emits one row per QB with `raw`, `scr`, `sh`.
3. `qf.jsonl`: `cat CLA-081_scripts/gm.jsonl qg.jsonl | jq -s -c '...'` (windows via `map(select(.t < $r.t and .s >= $r.s - 1)) | .[-8:]`).
4. `qf2.jsonl`: `cat qf.jsonl qg.jsonl | jq -s -c '...'` (second stage: expected scrambles need each earlier game's as-of `sr8`).
5. `qpart.jsonl`: `cat gm.jsonl qf2.jsonl qg.jsonl | jq -s -c '...'` with the previous-game primary passer map `$P`.
6. `wf2.jsonl`: `jq -s -c '<newton + solve from CLA-108 P2> ...' qf2.jsonl qpart.jsonl` (background, about 3 minutes).
   Train on full starts of seasons before `S`; score full and partial rows of season `S`.
7. Evaluation passes: `jq -s -c` over `wf2.jsonl` with `group_by(.s * 100 + .w)` cluster sums for standard errors.
8. Passing floors: `cat qf2.jsonl qb_py_floor.jsonl | jq -s -c '...'` keyed on `g + "|" + pid`.
9. Tail totals: `grep -h -E '"s":202[1-6]' CLA-105_scripts/nfl_legs105.jsonl | cat - qf2.jsonl | jq -s -c '...'` keyed on `g`.
10. Kalshi ladder: `grep -h '"S":2027' wf2.jsonl | cat - CLA-108_scripts/kx16.jsonl qf2.jsonl qg.jsonl | jq -s -c '...'`.

## Traps met in this run

- A ladder base without rung terms (`lk`, `lr*lk`) over-predicted the 50+ and 60+ rungs by 4 to 5 points and made
  the scramble term look useful (Brier change -0.00055, t -1.7). With rung terms the change is +0.00002. Fit the
  base properly before crediting an add-on.
- The score test `sum((y - p0) * zs)` is negative at high rungs partly because only mobile QBs have any
  probability there and the base still over-predicts those rungs. Read it with the walk-forward Brier, not alone.
- `qf.jsonl` keeps only games the QB finished as the main passer. That condition is known after the game, so
  absolute floor hit rates from it are upper bounds; `qpart.jsonl` gives the pessimistic side.
- The Kalshi snapshot (`20261226T1820`) includes two Dec 26 games that had already kicked off; they are excluded.
- Refused by the runner: `python3 -c`, `perl -e`, `gzip -dc`, `sed -n 's/..//p'` inside a pipeline.
