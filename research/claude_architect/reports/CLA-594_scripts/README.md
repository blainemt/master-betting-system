# CLA-594 scripts: NFL-04 time-to-throw x pressure, live and sharp-market integration

All scripts are Python 3 stdlib + pandas/pyarrow (stage 1 only). Run from any directory; paths are absolute.
No database was opened. `data/odds_api_historical/checkpoint.sqlite` was not touched.

| Stage | File | Reads | Writes |
|---|---|---|---|
| 0 | (inline, see report §2) | `data/odds_api_historical/game_snapshots/sport=nfl/*.parquet` (1,199 files) | `nfl_snap_all.parquet` (2,858,126 rows, selected columns) |
| 1 | `s1_build_nfl_lines_fast.py` (imports constants from `s1_build_nfl_lines.py`; the non-vectorised `s1_build_nfl_lines.py` timed out and wrote nothing) | `nfl_snap_all.parquet`, `data/raw/nfl_games.csv` | `nfl_lines.jsonl` = `nfl_lines_v2.jsonl` (823 games, 802 joined to nflverse ids) |
| 2 | `s2_analysis.py` | `nfl_lines_v2.jsonl`, `../CLA-130_scripts/{tf,legs_qb}.jsonl`, `../CLA-315_scripts/nfl_graded_legs.jsonl`, `data/raw/nfl_games.csv` | `results_s2.json`, `team_game_moves.jsonl` (1,596 team-games) |
| 3 | `s3_timing.py` | `nfl_lines_v2.jsonl`, `team_game_moves.jsonl` | `results_s3.json` |
| 4 | `s4_live_halves.py` | `data/raw/grading/espn_nfl_*.json` (89 files; 80 games used) | `halves.jsonl`, `results_s4.json` |
| 5 | `s5_injury_stamp_audit.py` | same ESPN files (header date + injuries block only) | `results_s5.json` |
| 6 | `s6_replay_rates.py` | `team_game_moves.jsonl` | `results_s6.json` |
| proto | `nfl04_live_gate.py`, `test_nfl04_live_gate.py` | none | none (12 unit tests, all pass) |

Seal: every stage drops games with an ET game day on or after 2026-12-27 before touching a result. Stages 4-5 open each ESPN
file to read its header date and skip sealed games without reading plays (UTC date test, so a few late Dec 26 PT games are skipped too).

Line conventions: `sp` is the book home spread (negative = home favoured); nflverse `spread_line` has the opposite sign.
Horizons: `e` = last snapshot at least 40 h before kickoff, `b` = last snapshot at least 2 h before kickoff (median 17.1 h
because archive cadence is sparse), close = last snapshot before kickoff. Implied team total `itt = tl/2 - sp/2` (home),
`tl/2 + sp/2` (away).

Re-run order: stage 0 one-liner, then 1, 2, 3, 4, 5, 6, then `python3 test_nfl04_live_gate.py`.
