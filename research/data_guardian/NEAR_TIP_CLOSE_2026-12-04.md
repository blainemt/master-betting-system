# Near-tip (T-30 to tip) NBA lines, 2026-27 — coverage and tooling (Data Guardian, Dec 4 2026 5:50 AM PT)

Requested by Codex Manager's finding on `game_lines.db` (`fetched_at` is the only timestamp; latest `espn_field=='close'` row is post-tip for 310/324 games).
All checks read-only (`mode=ro&immutable=1`; snapshots.db read as of its last checkpoint, WAL ignored, so data runs to ~Dec 4 5:27 AM PT).

## A. Sources (310 NBA games with tip already passed in snapshots.db `event_snapshot`)
Latest row at or before tip per game, per source. "Within 30" counts games whose latest pregame row is <= 30 min before tip.

| source (recorder `line_snapshot`) | markets | games with any pregame row | within 30 min | within 60 min | median min before tip (games with any pregame row) |
|---|---|---:|---:|---:|---:|
| Pinnacle | ML, spread, total | 256 | 177 | 223 | 11.7 |
| FanDuel | ML, spread, total | 256 | 175 | 222 | 13.1 |
| Bovada | ML, spread, total | 255 | 179 | 224 | 10.9 |
| Kalshi (game ML / spread / total ladders) | all 3 | 279 / 272 / 272 | 167 / 170 / 169 | 217 / 219 / 219 | 14.7 / 14.2 / 14.2 |
| ESPN odds (DraftKings) | ML, spread only (no TOTAL stored) | 294 | 163 (ML) / 165 (spread) | 223 | 14.2 |

* The recorder (snapshots.db) is already a real near-tip source going forward: it takes book snapshots at slots T-6h, T-2h, T-60m, T-15m, T-3m before each tip (`slot` column). Season-wide coverage is partial because T-15m/T-3m slots came later (Pinnacle slot counts across games: T-6h 252, T-2h 248, T-60m 217, T-15m 141, T-3m 66). For Dec 1-3 games Pinnacle was within 30 min on 28 of 29 games.
* Sportsbook feeds in snapshots.db (Bovada/FanDuel/Pinnacle/Dabble/Underdog) last row Dec 3 6:55 PM PT: expected, no NBA games since then (they run in tip windows). Not a gap.
* The 38 close-tagged near-tip rows in game_lines.db (23 explicitly `is_close=1`, `last_observed_pregame_within_15m`) are DraftKings via ESPN summary.
* `data/odds_hist.db` and `pm.db`: mtime Oct 28 (stale, not queried). Kalshi price history lives in the same snapshots.db (counted above).
* Caveat: snapshots.db is 38 GB; per-game queries use index `(league,event_id,fetched_at)` and take seconds. Script: `close_coverage_snapshots.py`.

## B. Redundant capture: `nba_close_capture.py`
ESPN scoreboard carries full DraftKings lines (spread + prices, total + prices, ML) free; ESPN's field is named `close` but is just the current line, so it only means close when fetched near tip. Script appends to `data/_guardian_close_capture/<sport>/<PT tip date>.jsonl` (new files only), 2-3 GETs per run, skip-if-recent, flock. The Odds API fallback exists behind `--oddsapi` (3 credits/call, only if ESPN lacks odds); not exercised because ESPN had odds.

Suggested cron (Pacific; does nothing outside tip windows):
```
CRON_TZ=America/Los_Angeles
*/5 9-19 * * * cd /workspace/master-betting && /usr/bin/flock -n /tmp/guardian-close-capture.lock /usr/bin/python3 research/data_guardian/nba_close_capture.py --min-gap 3 >> /tmp/guardian-close-capture.log 2>&1
```
(every 15 min from 3-8 PM works too: `*/15 15-19`, but yields close lead of ~0-15 min; weekend NBA tips can be as early as 9-10 AM PT, hence 9-19.) NHL/NCAAB/NFL: `--sport nhl|ncaab|nfl` supported by the same script; NHL and NCAAB have the same near-tip problem and a single cron per sport costs almost nothing; NFL tips are weekly (Sun/Mon/Thu) so add only on those days.

## C. `close_select.py` (rule: last close-tagged fetch at or before tip, per game and market; no post-tip fallback)
```
NBA season 2026: 324 games with an ESPN close-tagged row
games with a pregame close (any market): 229/324; all 3 markets: 229/324; none: 95
minutes before tip (game-level): n=229 min=5.1 p25=44.2 median=72.1 p75=178.1 p90=313.9 max=1597.2
games with selected close within  15 min of tip: 23/324
games with selected close within  30 min of tip: 38/324
games with selected close within  60 min of tip: 86/324
games with selected close within 120 min of tip: 143/324
games with selected close within 360 min of tip: 221/324
```
So the rule fixes the post-tip contamination (229 games get a true pregame row, 95 get none) but only 38 are within 30 min. For a near-tip close on the other games join the recorder's Pinnacle/FanDuel/Kalshi rows from snapshots.db (177 / 175 / 166-170 games within 30 min).
