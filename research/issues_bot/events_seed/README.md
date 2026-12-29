# Events sidecar for Dec 10 2026 (NBA + NHL), :8787 down

Written by Issues Bot, Wed Dec 9 2026 ~10:20 AM PT.

## Problem
The app on :8787 is down. Its last `sched_log` entry is 2026-12-09 07:27 UTC (Dec 8 11:27 PM PT).
The events table is normally filled by `app.refresh(lg)` (app.py ~175-203), which the scheduler tick calls.
master.db therefore has 0 NBA and 0 NHL events for the Dec 10 PT slate. Data Guardian needs them before 4:00 PM PT Dec 10.

## Normal seeding path (not changed)
`tick()` -> `refresh(lg, force=True)` -> ESPN
`https://site.api.espn.com/apis/site/v2/sports/{sport}/scoreboard?dates=YYYYMMDD` for each day in
`scheduled_dates()` (today..today+1 for NBA/NHL) -> `INSERT OR REPLACE INTO events(...)`.
`event_id` = ESPN event id. `app.fetch()` also writes a `receipts` row to master.db, which is why
`app.refresh()` itself cannot be called out of process.

## Sidecar (built out of process, master.db read-only)
- JSON: `data/events_seed_2026-12-10.json`: rows, counts, sources (URL, fetched_at, sha256, raw file), and the schema.
- SQLite: `research/issues_bot/events_seed/events_seed_2026-12-10.sqlite`: table `events` created from the exact
  `CREATE TABLE events` SQL of master.db (verified identical), plus `seed_sources`.
- Raw ESPN bodies: `espn_raw/` (sha256 recorded in both sidecars). NHL API schedule for the id map: `espn_raw/nhlapi_schedule_2026-12-10_*.json`.
- Builder: `seed_events_sidecar.py --day 2026-12-10 --leagues nba,nhl`. It refuses to overwrite existing outputs.
  It fetches the PT day and the next ESPN date (ESPN dates are US/Eastern), and keeps rows whose start is on the PT day.

| league | sidecar | ESPN (PT Dec 10) | master.db |
|---|---|---|---|
| nba | 13 | 13 | 0 |
| nhl | 11 | 11 | 0 |

Mapping check: replaying the app's field mapping on the ESPN Dec 9 NHL scoreboard reproduces the 3 stored
master.db rows (401892891-3) exactly, apart from updated_at.

## Predictions
`research/issues_bot/sched_tick_fix/run_predict_rerun.py` -> `models/v2/{nba,nhl}/predict_daily.py` does **not** read
master.db `events`. Both take the slate from the ESPN scoreboard (NHL also checks the NHL API schedule), and both
use file caches under data/raw. There is no cached Dec 10 scoreboard yet, so the 10:45 AM rerun fetches it live.
So the predictions do not need the sidecar, and no option was added.
- NBA prediction `event_id` = ESPN id = events.event_id.
- NHL prediction `event_id` = NHL API game id (2026020499..2026020509), **not** the ESPN id (401892894..401892904).
  Map them by start time + home team.
- After the rerun, check coverage (read-only):
  `python3 research/issues_bot/events_seed/check_predictions_vs_sidecar.py data/events_seed_2026-12-10.json 2026-12-10`
- Caveat: `run_predict_rerun.py` redirects only `Path.write_text`. NBA `write_result()` writes `nba_<date>.tmp` and then
  `temp.replace(destination)`, so an NBA rerun **replaces the canonical `data/predictions/nba_<date>.json`** and also writes
  an `nba_<date>_<HHMM>.json` window copy. NHL is redirected to `nhl_<date>_rerun.json` as intended.

## Merge once the app is back
The app re-seeds Dec 10 itself on its first tick after a restart, if it restarts on Dec 9 or Dec 10 PT
(horizon = today + 1). After Dec 10 it only re-polls unfinished earlier days. Merge the sidecar only if rows are still missing.

1. Dry run (master.db opened read-only):
   `python3 research/issues_bot/events_seed/merge_events_sidecar.py research/issues_bot/events_seed/events_seed_2026-12-10.sqlite`
   Dec 9 10:20 AM PT result: 24 sidecar rows, 0 already in master.db, 24 to insert.
2. Apply (a write to protected master.db, so only when allowed): add `--apply`.
   It uses `INSERT OR IGNORE` on event_id, so rows the app already wrote (possibly with live status or scores) are kept.
   It stops if the sidecar and master schemas differ.

Equivalent SQL (sqlite3 CLI is not installed on the box):
```sql
ATTACH 'file:/workspace/master-betting/research/issues_bot/events_seed/events_seed_2026-12-10.sqlite?mode=ro' AS s;
INSERT OR IGNORE INTO main.events SELECT * FROM s.events;
DETACH s;
```
