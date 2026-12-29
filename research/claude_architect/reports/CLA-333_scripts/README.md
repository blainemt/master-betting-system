# CLA-333 scripts: leg-selection rules from referee crew whistle rate

Built 2026-12-27, 4:10–4:35 PM PT. Report: `../cla-333_leg_selection_rules_referee_crew_whistle_rate.md`.

Everything here was executed with Python 3.13 (`python3 -B`, so no bytecode is written anywhere). Inputs are JSONL
extracts from earlier briefs plus two JSON files (`research/context/2026-12-27.json`,
`data/prewarm_pool/placer_compat_pool.json`). No database, network or trading call. Results for games on or after
2026-12-27 are filtered out in every script (`HOLDOUT_FROM`).

## Files

| File | What it does |
|---|---|
| `crew_rules.py` | Rule layer: `whistle_bucket`, `game_rule_row`, `classify_leg`, `leg_rule_row`, `ticket_lint`, `wave_lint`, `pick_replacement` |
| `test_crew_rules.py` | 18 unit tests |
| `today.py <slate>` | Context snapshot -> CLA-238 `crew_whistle.stage_c` and CLA-246 `nhl_ref_whistle.shadow_games` -> game rule rows |
| `pool_example.py <slate>` | Candidate pool -> leg rule rows, four lint fixtures, wave lint, one rung switch |
| `analyze.py` | Panel build and every table in report sections 3.1–3.7, 3.9 |
| `fwd.py` | Dec 26 forward day, breakout band, both-sides pooling, placebo, fast-pace veto, placed points cells |
| `check_w1.py` | `W1` cell with one points YES rung per player-game |
| `out_analyze.txt`, `out_fwd.txt`, `out_check_w1.txt` | Raw outputs the report quotes |
| `shadow_crew_rules_games_2026-12-27.jsonl` | 19 rows, schema `cla333.crew_rules.game.v1` |
| `shadow_crew_rules_legs_2026-12-27_pool.jsonl` | 235 rows, schema `cla333.crew_rules.leg.v1`, ungraded |

## Commands

```
python3 -B -m unittest test_crew_rules            # from this folder
python3 -B <this folder>/analyze.py  > out_analyze.txt
python3 -B <this folder>/fwd.py      > out_fwd.txt
python3 -B <this folder>/check_w1.py > out_check_w1.txt
python3 -B <this folder>/today.py 2026-12-27      # writes the game rows
python3 -B <this folder>/pool_example.py 2026-12-27   # needs the game rows; writes the leg rows
```

## Golden values

| Check | Value |
|---|---|
| Panel | 9,646 of 13,215 legs kept, 84 games, 54 MID / 19 LOW / 11 HIGH, 6,687 legs with a pregame crew |
| Walk-forward, points signed 90c+ | 339 test legs, Brier 0.06808 mid, 0.06828 with crew term |
| Walk-forward, all YES floors 90c+ | 397 test legs, 0.06999 against 0.07219 |
| Rebounds, both sides, 75c+, LOW | 463 legs, 91.8% against 86.3%, z 3.11; placebo +0.7 |
| Dec 26 rebounds under the LOW crew | 8 of 11 against a 92.6% ask |
| Placed points YES under LOW crews | 23 of 39 unique legs against 83.9% ask; 25 of 41 player-games |
| NHL NO Over 9.5 by bucket | 92.8% (781), 92.6% (2,522), 93.6% (708) |
| Game free-throw attempts per crew z | +1.50 (SE 0.64), 306 games |
| Today | 19 usable games, 3 HIGH, 4 LOW, production NHL veto fires on EDM@CBJ |
| Pool | 235 of 301 legs matched; 20 `W1`, 25 `H2`, 20 `H3`, 1 `H4`; 0 standing-order vetoes |
| Earlier ports, first execution | `CLA-238_scripts/test_crew_whistle.py` 32 pass; `CLA-246_scripts/test_nhl_ref_whistle.py` 35 pass |

## Traps

- `legs_all.jsonl` `combo` is not a unique ticket id (grouping by it gives 20 NBA legs per "ticket"). Count unique
  ticker + side, or one rung per player-game.
- The same ticker can appear with and without an ask; keep the priced row.
- The crew index needs the centred z (`zw` in `crew_nba.jsonl` game rows), not the raw `cw` in `nba_legs_crew.jsonl`.
- A bash heredoc holding braces next to quotes is refused in this runner; write scripts with the Write tool and call
  them by absolute path. Chained commands with `;` after `cut` were refused as multiple operations.
- Other agents refresh the pool file every few minutes; the example ran on the 4:10 PM PT copy.
