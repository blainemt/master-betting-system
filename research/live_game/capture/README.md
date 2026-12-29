# capture/ — in-game state logger (paper only)

| File | Role |
|---|---|
| `capture_ingame.py` | Public-ESPN logger. Writes `YYYY-MM-DD.jsonl` (PT date), schema `live_state_v1`, append-only. |
| `join_quotes.py` | As-of join of those snapshots to Kalshi game-line quote batches in `data/master.db` (read-only). Writes `joined/YYYY-MM-DD.jsonl`, `joined/coverage_latest.json`. |
| `run.sh` | `start | stop | status | ensure | join`. `ensure` is idempotent (cron every 5 min); `join` runs from cron every 10 min. |
| `capture.pid`, `supervisor.pid`, `capture.lock` | pidfile + flock; a second copy exits immediately. |
| `logs/` | stdout logs per day. |

## What a state row has
`fetched_at` (UTC, stamped after the HTTP response), event/league/teams/start, status, period, clock, `sec_remaining`, home/away score, margin, total.
NBA/NFL/NHL also get the ESPN summary: last-play wall clock + age, ESPN win probability, ESPN odds block if present, and (NBA) team fouls by period from the
play-by-play, `penalty_est` (estimate: opponent period fouls >= 5, ignores the last-2-minutes rule), technical/flagrant counts, box-score possession estimate
`FGA + 0.44 FTA - OREB + TOV` per team, count of injury/ejection play-text matches (regex heuristic, with the last 6 texts) and the pregame "Out" list size.
NFL gets ESPN `situation` (possession, down, distance) when present. **NCAAB rows are scoreboard-only** (score, period, clock): no fouls/possession.

## Cadence and politeness
45 s while any game is live or starts within 20 min; 300 s otherwise (scoreboards only). >= 0.6 s between HTTP calls, <= 24 summary calls per cycle,
429/503 => 180 s backoff. Scoreboards: NBA, NFL, NHL, NCAAB (`groups=50&limit=400`) for today (ET) and, before 7 AM ET, yesterday.
A trailing final row is written once per game that was seen live.

## Kalshi: no poller (deliberate)
Per the Dec 9 assignment this logger never calls Kalshi. Prices come from `master.db` `quotes` (written by the recorder), which has only a few in-game
batches per game (INVENTORY.md: median 3 unique minutes per game; e.g. BOS@ATL Dec 8 had in-game batches at 01:44Z and 02:14Z). The join therefore has coverage limits; see `joined/coverage_latest.json`.
NCAAB has no Kalshi rows in `master.quotes`, so NCAAB snapshots are logged with `join_status=no_kalshi_source_in_master_db`.

## Stop / restart
`research/live_game/capture/run.sh stop` (touches STOP, kills supervisor + logger). `run.sh start` restarts. Safe to run twice.
