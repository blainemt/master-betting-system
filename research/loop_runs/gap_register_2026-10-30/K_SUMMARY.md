# K — capture infrastructure and remaining blockers

2026-10-30, reviewed around 18:30 PT. **Captures are running. No probability,
ranking, list, real bet, or live-model changes; no promotion.** Statistical gains,
confidence intervals, and ECE are not measurable for a capture-only change.
The common calibration standard remains unchanged for every sport and both sides.

| Item | n / games / dates | Metric gains with 95% CI | ECE before → after (More/Less) | Decision/status |
|---|---|---|---|---|
| Full-game Dabble, all four sports | Latest verified pass 12,618 side/strike rows: NFL 4,508; NBA 1,106; CFB 5,476; NHL 1,528. Initial coverage 13/4/30/7 fixtures respectively; starts Oct30–Nov2 PT | N/A, no outcomes tested | N/A → N/A, both sides | RUNNING; native selections, prices and raw variant fields retained; missing explicit multipliers remain null |
| NBA/NHL game lines | 108/180 observed-pregame quotes across 6/10 games in isolated DB by 18:29 PT; three successful rounds; Oct30–31 slate coverage. Additional retrospective rows are separately labeled | N/A | N/A → N/A | RUNNING existing script, isolated NEW database; ML/spread/total where published; no invented team totals |
| NFL/CFB real game lines and summaries | 12 NFL games (Nov1 PT), 26 CFB games (Oct30–31 PT); 266 combined quote/summary rows in latest completed sweep | N/A | N/A → N/A | RUNNING; scoreboard plus summary receipts, including actual posted lines |
| NHL PP1/PP2 and starting goalies | 218 rows / 10 Oct31 PT games: 198 PP memberships + 20 goalies; live successful receipt 18:29 PT | N/A | N/A → N/A | RUNNING; confirmed/projected labels scoped conservatively. PP membership is projected; goalie confirmation does not confirm skaters |
| NHL forward lines / D pairs | 0 parsed units; 1 public depth-chart probe receipt | N/A | N/A → N/A | BLOCKED: page explicitly reserves detail for subscribers; no bypass. Display order is not treated as line/pair membership |
| NBA starters and inactives | Existing recorder reused; 2,650 stored lineup observations / 9 games in initial imported window. Source-specific status and injury receipts retained | N/A | N/A → N/A | RUNNING existing recorder; tomorrow's confirmations await publication. Injury statuses do not imply official inactive designation |
| NFL projected starting QBs | 69 depth-chart starter/backup rows / 12 Nov1 PT games; 24 team depth charts | N/A | N/A → N/A | RUNNING; first QB is projected, never announced/confirmed. Bounded four-team refresh batches, 30m per-team age |
| NFL official injury report | 320 player status rows per verified report receipt, Oct30; team-wide rather than game-specific | N/A | N/A → N/A | RUNNING 15m checks; archived Wed/Thu receipts already in recorder remain RO. No fabricated historical reports |
| NFL official game-day inactives / announced QBs | 0 verified official inactive-list rows | N/A | N/A → N/A | INCOMPLETE: no verified public official inactive-list endpoint found in existing adapters. Summary/roster/news receipts accumulate, but injury report and depth chart are not a substitute |
| Kalshi player-prop history | Existing NBA/NHL/NFL ladders reused; supplemental football pass 10,601 raw markets: 4,912 NFL + 5,689 CFB, including game markets | N/A | N/A → N/A | RUNNING raw capture. Supplemental event tickers have unverified scheduled-start joins and are rejected by as-of loader until joined. No claim that CFB player props are offered; catalog discovery captures those present |
| PrizePicks projections / Goblin / Demon | 0 successful rows | N/A | N/A → N/A | BLOCKED HTTP 403; six-hour backoff, no auth or bypass. Parser retains odds_type if future public response succeeds |
| NBA 1Q | Existing PID 789338; healthy when inventoried; original 20m capture cadence retained | N/A | N/A → N/A | REUSED, untouched. A <=15m closing receipt is not guaranteed at that cadence; loader never invents one |
| Closing observations | Captures continue before scheduled start; exact available count grows with upcoming starts | N/A | N/A → N/A | Last observed pregame within 15m is loader-selectable. No claim every market has already produced a closing receipt |

Counts are capture observations, not independent evaluation contracts. Imported
recorder history can repeat a source contract across slots; do not use observation
counts as effective sample size. K_COVERAGE.json retains source/sport counts and
scheduled UTC dates; individual records retain actual receipt UTC/PT. The machine
health file is authoritative for later freshness, not this point-in-time table.

## Running processes and operations

- NEW supervisor PID **835639**, `nohup python3 -u scripts/capture_gap_loop.py --loop`.
- NEW isolated game-line worker PID **826404**, existing
  `scripts/capture_game_lines.py --db data/raw/gap_capture/game_lines.sqlite3
  --cache-dir data/raw/gap_capture/game_lines_raw --loop --interval 300`.
- Logs: `logs/K_capture.log` and `logs/K_game_lines.log` in this report directory.
- Health: `data/raw/gap_capture/HEALTH.json`; status:
  `python3 scripts/capture_gap_loop.py --status`.
- Stop ONLY these new workers: `kill 835639 826404`. Their PID receipts are
  `data/raw/gap_capture/K_capture.pid` and `K_game_lines.pid`.
- Existing recorder 103032, Kalshi refresh loop 161940, Dabble 1Q 789338,
  grade poller 790573 and app 583845 were left running. The near-tip NHL script
  was not launched because it also rebuilds shared live/paper artifacts; its pure
  source/parsing helpers were reused instead.

Supervisor uses an exclusive flock, independent source schedules, bounded error
backoff, robots-aware existing transport, six-hour 403 backoff, atomic health/state
files, content-addressed raw bodies, timestamped receipt files and immutable
normalized snapshot files. Requests are sequential within each new worker; the
two new workers perform at most two concurrent requests. Existing healthy raw
Dabble and lineup receipts are reused. Shared databases are opened `mode=ro`;
only NEW databases below `data/raw/gap_capture/` are writable. A worker outage is
reported in health; the supervisor does not restart protected processes.

Actual cadence includes request duration: main props/roles/football target 5m,
PrizePicks/Kalshi 10m, injuries 15m, QB depthcharts 30m per team (four requests per
pass), recorder mirror/worker health 1m. Backoff and slow public responses can
extend these intervals; use receipt ages in grading. There are no guarantees of
future source availability.

## Loader and provenance

Ownership rules require the loader to be NEW `scripts/capture_gap_load.py`, rather
than editing model folders. Example:

```python
from scripts.capture_gap_load import load, load_game_lines, join_event
rows = load('data/raw/gap_capture', '2026-10-31T01:30:00Z', max_age_seconds=900)
close = load('data/raw/gap_capture', '2026-11-01T04:00:00Z', closing=True)
lines = load_game_lines('data/raw/gap_capture/game_lines.sqlite3',
                        '2026-11-01T04:00:00Z', closing=True)
```

Timezone-aware receipt time must be strictly before cutoff and scheduled start.
Missing start, explicit postgame status and retrospective line rows are excluded.
New strikes supersede older strikes per source/event/player/market/side/variant;
simultaneous alternate strikes remain distinct. Explicit withdrawals retire an
identity. Absence alone does not prove withdrawal; optional age filtering limits
stale last observations. Missing snapshots remain missing. Injury joins require
exact native team identity and preserve original receipt time. No fuzzy join or
Kalshi expiration-time-as-start shortcut is used.

`K_PREREG.md` records the capture-only protocol and future evaluation gates.
`K_HEALTH_AT_REVIEW.json` and `K_COVERAGE.json` are review snapshots; rerun
`python3 scripts/capture_gap_report.py` to refresh coverage/file manifest while
workers keep appending. Manifest excludes files created by concurrent waves.
No shared hook was required. No model test failed or promotion was attempted, so
no negative-result or promotion changelog entry was appended.

## Verification and correctness fixes

Starting full suite: **1708 passed, 1 skipped, 58 subtests passed** (107.88s).
Nine new capture/loader tests pass. Final full suite: **1785 passed, 1 skipped,
58 subtests passed** (89.09s), recorded in `logs/K_pytest_end.log`. Concurrent
waves added tests between the starting and final runs.
Tests cover strict timestamps/timezones, stale receipts, strike supersession,
simultaneous variants, explicit withdrawal, retrospective-line exclusion,
closing windows, conservative team joins, football real-line capture, and NHL
Tomorrow-date/goalie-versus-skater confirmation scope.

During bring-up, fixed only NEW K code: duplicate market keyword in ESPN quote
normalization; CFB-only `groups=80` filter incorrectly applied to NFL; Tomorrow
page date context derived from its explicit selected filter and receipt ET date;
source event identities loaded on restart before a throttled recorder refresh;
expired HTTP backoff errors cleared; QB polling bounded so it cannot monopolize
near-start capture. Original raw pages and timestamps were preserved.

Outstanding: official NFL inactive/announced-QB feed; paid forward/D pair detail;
PrizePicks block; supplemental Kalshi event-start joins and confirmed CFB prop
availability; future near-start receipts and future OOS outcomes. No gap is
represented as validated merely because capture has begun.
