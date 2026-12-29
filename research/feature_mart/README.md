# Shared Feature Mart

Pre-computed, read-only research inputs for fast Agent37/local loads.
All dates are ET slate dates `<= 2026-12-26` (Dec 27+ holdout is never read).

## Core odds tables (`research/feature_mart/`)

| File | Rows source | Notes |
|---|---:|---|
| `events.parquet` | `odds_hist.db:events` | UTC commence time + `slate_date_et` |
| `prop_lines/sport=<sport>/part-0.parquet` | `odds_hist.db:prop_lines` | real book quotes; implied + no-vig fair probs + vig |
| `odds_event_summary.parquet` | aggregate per event | counts of quotes/books/markets/players |
| `runs.parquet`, `ledger.parquet` | `odds_hist.db` | audit metadata |
| `manifest.json` | build metadata | row counts, SHA-256, load timings |

`data/odds_hist.db` is opened only with `uri=True` and `?mode=ro` + `PRAGMA query_only=ON`.
`master.db`, `pm.db`, `snapshots.db` are never opened.

Load example (one sport partition, typically < 1 s):
```python
import pyarrow.parquet as pq
tbl = pq.read_table("research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet")
```

## Free PBP / stint / lineup cache (`research/feature_mart/pbp/`)

| Sport | Files | Key fields |
|---|---|---|
| NBA | `nba_plays.parquet`, `nba_stints.parquet`, `nba_player_box.parquet`, `nba_games.parquet` | quarter rotation stints, Q1/Q4 minutes, usage/FGA/REB/AST per minute |
| NFL | `nfl_plays.parquet`, `nfl_snaps.parquet`, `nfl_opportunity.parquet`, `nfl_team_opportunity.parquet` | snaps, targets, carries, air yards, `pass_oe` (PROE), red-zone/target shares, route proxy |
| NHL | `nhl_plays.parquet`, `nhl_shifts.parquet`, `nhl_player_toi.parquet`, `nhl_player_opportunity.parquet`, `nhl_goalie_saves.parquet`, `nhl_empty_net.parquet` | EV/PP/SH TOI, shot attempts/SOG, saves, empty-net intervals |
| MLB | `mlb_pitches.parquet`, `mlb_plate_appearances.parquet`, `mlb_pitcher_game.parquet`, `mlb_batter_game.parquet`, `mlb_games.parquet` | pitch counts, times through order, K%/BB%/hard-hit%, bullpen usage |
| All | `opportunity_volume.parquet`, `opportunity_volume_stats.json` | North-Star opportunity-volume baseline (MAE / tail calibration) |

Sources are 100% free public endpoints (ESPN public API, nflverse GitHub releases,
official NHL API, MLB StatsAPI). No credentials or paid feeds are used.
`pbp/manifest.json` records exact windows, row counts, SHA-256 and warnings.
