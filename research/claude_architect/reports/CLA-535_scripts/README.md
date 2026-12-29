# CLA-535 scripts: cross-sport transfer of charted transition / half-court possession types

Built 2026-12-28 01:16–01:40 PT. Python 3 (numpy) ran in this session; every number in the report came from these files.
Run from any directory; all paths are absolute. No SQLite database, `-wal`/`-shm` or box-store snapshot was opened.
Holdout: each extractor skips games whose Pacific date is 2026-12-27 or later **before reading plays** (`HOLD`
constant at `s1_nhl_extract.py:20`, `s3_nfl.py:12`, `s4_ncaaf.py:9`).

| File | Role | Output |
|---|---|---|
| `probe_nhl.py`, `probe_nfl.py` | structure probes of ESPN NHL / NFL summaries | stdout |
| `s1_nhl_extract.py` | NHL attempt classifier (rush4, rush8, turnover-rush, forecheck, rebound, settled) from `data/raw/grading/espn_nhl_*.json` | `nhl_types_games.jsonl` (317 games, Oct 28–Dec 26 PT) |
| `diag_nhl.py` | time-gap / previous-event-zone diagnostic for S1 | stdout |
| `s2_nhl_analysis.py` | shares, persistence, totals link, walk-forward vs CLA-068 production SOG/points pmfs, walk-forward vs Kalshi mid on CLA-152 `legs_trk.jsonl` | `res_nhl535.json`, `s2_stdout.txt` |
| `print_nhl.py` | compact printer for `res_nhl535.json` | stdout |
| `s3_nfl.py` | NFL situation-neutral tempo + ESPN "No Huddle" tag share + sudden-change drives; totals link vs nflverse close; CLA-081 rung score tests | `nfl_tempo_games.jsonl` (95 games), `res_nfl535.json`, `s3_stdout.txt` |
| `s4_ncaaf.py` | NCAAF neutral tempo vs DraftKings close in ESPN summaries | `res_ncaaf535.json` |
| `s5_nfl_nh_cells.py` | NFL game no-huddle index terciles, early/late split | `res_nfl_nh_cells535.json` |
| `cla535_shadow.py` | shadow writer, schema `cla535.ptype_xsport.v1` (`--selftest` passes) | `shadow_cla535_2026-12-26.jsonl` (32 NHL + 32 NFL team rows) |

Run order: `s1 → s2`, `s3 → s5`, `s4`, then `cla535_shadow.py --asof 2026-12-26 --out …`.

## Golden values
- S1: 317 games; 26,418 unblocked attempts; 17,357 SOG (box 17,349); 2,004 goals; rush8 7.51%, rush4 2.10%, rebound 10.23%, forecheck 4.86%, settled 82.8%; 16 attempts with no attack direction.
- S2: 230 lined games with both teams ≥5 prior covered games; production panel 14,319 rows; Kalshi legs joined 1,468 of 1,879 (unjoined 411).
- S3: 95 games (8 skipped as holdout); 11,752 snaps, 920 "No Huddle" tags, mean neutral gap 37.8 s; 56 games joined to the close.
- S4: 314 games; 95 lined games with as-of tempo for both teams.

## Traps met
- `research/nhl/cos050_cos051_2026-12-22/phys/pbp/` (the NHL API play-by-play used by CLA-068/513/514) was offloaded by backup_bot at 00:20 PT Dec 28 and is no longer on disk. ESPN grading summaries (half the schedule) were used instead.
- ESPN NHL `Blocked` plays carry the **blocking** team in `team.id`; S1 takes the shooting team from the box-score roster.
- ESPN NHL `clock` counts **up** (elapsed); ESPN NFL/NCAAF `clock` counts **down**.
- A Python heredoc containing braces next to quotes and a multi-part `jq` summary were refused by the shell checker; write scripts to files and run them by absolute path.
