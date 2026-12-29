# Odds API historical backfill (GB-140)

Resumable, checkpointed, credit-budgeted harvester for Blaine's 5M-credit/month Odds API plan.
Zero Grok tokens: plain Python (stdlib + pyarrow). The API key comes from `$ODDS_API_KEY` and is never logged or written.

Isolated output: `/workspace/master-betting/data/odds_api_historical/`. It never writes `master.db`, `odds_hist.db`,
`game_lines.db`, `snapshots.db`, `pm.db`, or any WAL/SHM file.

## Run

```sh
cd /workspace/master-betting
# full plan, resumable (re-running skips everything already on disk / checkpointed)
setsid nohup nice -n 10 ionice -c2 -n7 python3 research/odds_api_backfill/harvest_historical_odds.py \
  --phases 1,2,3 --max-spend 2400000 --floor 1500000 \
  >> research/odds_api_backfill/harvest.log 2>&1 < /dev/null &

# small verification chunk
python3 research/odds_api_backfill/harvest_historical_odds.py --phases 1 --sports nba --p1-start 2026-12-20 --p1-end 2026-12-20
```

Flags: `--max-spend` (ceiling on credits spent by this harvester across all runs), `--phase-caps phase1=250000,phase2=1000000,phase3=1150000`,
`--floor` (stop if API remaining would drop below), `--sports`, `--phases`, `--game-regions` (default `us,eu`, which includes Pinnacle),
`--min-interval` (seconds between calls), `--p1-start/--p1-end` (Pacific slate days).
A lock file (`data/odds_api_historical/harvest.lock`) prevents two copies from running at once.
HTTP 429/5xx and network errors get exponential backoff; 401/403 stops the run. Failed requests are retried on the next run.

## Layout

| Path | Contents |
|---|---|
| `events/sport=<s>/events.parquet` | discovered events: event_id, commence_time, home_team, away_team |
| `game_snapshots/sport=<s>/snap_<ts>.parquet` | featured `h2h`, `spreads`, `totals` from every book in us+eu at one snapshot |
| `targets/sport=<s>/game_snapshot_targets.parquet` | maps each event + role (`open`, `t60`, `close`) to the snapshot that serves it |
| `event_odds/sport=<s>/kind=<k>/<event_id>.parquet` | per-event markets: props, prop ladders (`*_alternate`), `alternate_spreads`, `alternate_totals` |
| `checkpoint.sqlite` | one row per API request: status, cost, remaining, snapshot timestamp |
| `manifest.json` | progress summary: credits by phase/sport/kind, remaining, status |

`kind` values: `close` (T-1m, props + ladders + alt game lines), `open` (opening props + alt game lines; starts at T-24h, or T-96h for football,
and walks forward to T-12h/8h/6h/3h/1h when the event is not listed yet or props are not posted), `close_alts` (Phase 2: alternate spreads/totals at close).
An event with no data gets a marker row with `market IS NULL`; filter `WHERE market IS NOT NULL`.

Roles: `close` = snapshot at or before commence-60s; `t60` = commence-60m; `open` = commence-24h (commence-96h for NFL/NCAAF).

## Query with DuckDB

```python
import duckdb
c = duckdb.connect()
root = "/workspace/master-betting/data/odds_api_historical"

# Closing Pinnacle spread/total/moneyline per NBA event
c.sql(f"""
  SELECT t.event_id, t.commence_time, g.market, g.outcome, g.point, g.price
  FROM '{root}/targets/sport=nba/game_snapshot_targets.parquet' t
  JOIN read_parquet('{root}/game_snapshots/sport=nba/*.parquet') g
    ON g.snapshot_ts = t.snapshot_ts AND g.event_id = t.event_id
  WHERE t.role = 'close' AND g.bookmaker = 'pinnacle'
""")

# Closing NBA player points ladder (all books)
c.sql(f"""
  SELECT * FROM read_parquet('{root}/event_odds/sport=nba/kind=close/*.parquet')
  WHERE market IN ('player_points','player_points_alternate')
""")

# Open vs close line movement, all sports
c.sql(f"""
  SELECT t.sport, t.role, g.bookmaker, g.market, count(*)
  FROM read_parquet('{root}/targets/sport=*/game_snapshot_targets.parquet', hive_partitioning=true) t
  JOIN read_parquet('{root}/game_snapshots/sport=*/*.parquet', hive_partitioning=true) g
    ON g.sport = t.sport AND g.snapshot_ts = t.snapshot_ts AND g.event_id = t.event_id
  GROUP BY ALL
""")
```

Progress: `cat data/odds_api_historical/manifest.json`, `tail research/odds_api_backfill/harvest.log`.

See `PLAN.md` for the credit budget.
