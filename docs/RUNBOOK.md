> **READ FIRST (all bots):** open [`BLAINE_STANDING_ORDERS.md`](../BLAINE_STANDING_ORDERS.md) section "Never forget" (top of file), then [`research/memory/READ_FIRST.md`](../research/memory/READ_FIRST.md). Blaine's standing orders override anything below.

# Daily operator runbook

Run commands from the repository root. Dates are Pacific unless a report says UTC.
Read [PRODUCT_BRIEF.md](PRODUCT_BRIEF.md) for product intent.

## Daily loop

1. Start: `bash scripts/ensure_running.sh`, then open `/status`. For an offline session disable all launchers with `SCHEDULER=0 RECORDER=0 KALSHI_REFRESH_LOOP=0`; `SCHEDULER=0` alone still permits public-feed recorder/loop traffic; inspect backoff before any refresh.
2. Refresh: when backoff is clear, run `SCHEDULER=0 python3 -m recorder.kalshi_refresh --budget 60`. This reads public quotes; it places no orders.
3. Rebuild: check capture coverage on `/status`, then run `SCHEDULER=0 python3 -m scripts.rebuild_freezes --date YYYY-MM-DD`. An empty board can be the correct result of input or eligibility gates.
4. Grade after finals: `SCHEDULER=0 python3 daily_top50.py --grade --date YYYY-MM-DD`. Use the stored forecast/ticket grading entry points below when needed; missing outcomes remain pending.
5. Read Home → Picks → Top50/Alt50 → Games → Unders → Calibration → Paper → Bankroll → `/hc` → `/outside` → Status. Check timestamps and evidence labels before interpreting probabilities or returns. Verify availability with `bash scripts/smoke_app.sh http://127.0.0.1:8788` against an isolated app.

## Start and inspect

Open [Health / Status](http://127.0.0.1:8787/status) from More for app PID/port,
recorder and Kalshi loop lifetime locks, ladder age/backoff, latest list freezes,
cached Odds API remaining credits and timestamp, pending pick rows by league/event
date (UTC), and the current model registry version. Use `/status?date=YYYY-MM-DD`
for another freeze date. This page only reads stored data and performs a local port
check; it never refreshes feeds, spends credits, places orders, or grades picks.
Missing/locked databases show unavailable status. A held process lock is liveness,
not proof of successful captures. MLB pending rows for 2026-10-29 UTC are classified in
[the grading review](../research/grading/MLB_PENDING_2026-10-29.md); do not
mass-void based on an assumed season end.

`bash scripts/ensure_running.sh` checks the app on port 8787 and starts a missing app,
recorder, and Kalshi refresh loop. Existing recorder and Kalshi lifetime locks prevent
duplicate work. Repeat it from your existing supervisor or cron; it is a one-shot
check, not a daemon. An app-watchdog failure still allows independent recorder and
Kalshi launch checks, then the launcher returns the app failure status. Configure
recurring invocation in the external supervisor to recover later loop exits;
this script alone provides no reboot or continuous supervision. `SCHEDULER=0`
does not disable the Kalshi loop; use `KALSHI_REFRESH_LOOP=0` explicitly.
Check the Kalshi lock and latest capture/backoff on `/status`; use
`python3 -m scripts.freeze_status --date YYYY-MM-DD` for offline freeze readiness.
A held lock with stale captures requires log/backoff review, not repeated rebuilds.

After two consecutive failed HTTP checks to `127.0.0.1:8787/` (10-second timeout,
2 seconds between checks), the launcher recovers a wedged app even if its PID is
alive. It verifies that `data/app.pid` identifies Python running this checkout's
`app.py`, sends SIGTERM to that process only, and waits up to 20 seconds for exit
before starting a fresh app and updating the pidfile. Linux pidfds prevent a reused
PID from receiving the signal. A mismatched PID, unavailable pidfd support, or a
shutdown timeout refuses the restart and logs an error; there is no SIGKILL fallback.
Recorder and `kalshi_refresh_loop` are never terminated by this recovery path.
Check `data/logs/app.log`, `data/logs/recorder.log`, and
`data/kalshi_refresh_loop.log`. Do not dump config.env or environment variables.
Run `python3 -m unittest tests.test_app_watchdog` for isolated recovery tests; these
do not contact the live app, launch feeds, or signal production processes.
For app-only offline development: `SCHEDULER=0 RECORDER=0 PORT=8788 python3 app.py`.
The normal scheduler may use Odds API credits: do not start it during a no-spend
session. Use `SCHEDULER=0` for that session. Do not click manual refresh or load props
through refresh actions without checking their data policy.

The Models page (`/lab`) shows scheduler activity and data/feed status. A running
recorder can still be waiting between slots or backing off a failed source. Inspect
recent `snapshot_run` timestamps, status, and rows_added in `data/snapshots.db`
(read-only SQLite) to distinguish waiting, errors, and successful captures. No rows
can also mean no scheduled eligible games; do not infer feed health from pick count.

## Optional recurring supervisor

Blaine can opt in with `SCHEDULER=0 bash scripts/supervisor_example.sh 600`
from the repository root (foreground, every ten minutes). The optional interval
must be 300–900 seconds; default is 600. An existing external startup hook may
run this same command if recovery after reboot is desired. No service or system
cron is installed. Do not run both this loop and another recurring launcher.
Output appends to `data/logs/supervisor.log`; failures retry at the next interval.
Ctrl-C stops the foreground supervisor; already launched workers continue.

The example holds `data/supervisor_example.lock` with nonblocking `flock` for
its lifetime. A second copy exits successfully. It closes that lock descriptor
in children. Each invocation independently takes `data/ensure_running.lock`;
recorder `<MB_SNAPSHOT_DB>.lock` (default `data/snapshots.db.lock`) and the Kalshi
loop's own lifetime lock prevent duplicate workers. Never delete lock files to
force a launch: locks belong to open descriptors, and a replacement inode can
permit duplicates. A held lock proves a process exists, not fresh data.

`SCHEDULER=0` is the example's default to avoid the app's credit-using scheduler.
Recorder and Kalshi public requests remain enabled unless explicitly disabled
with `RECORDER=0 KALSHI_REFRESH_LOOP=0`. Those flags still allow the launcher to
start/recover the app. Enabling this example is an operator action; validation
of the example requires only `bash -n scripts/supervisor_example.sh`.

## Populate Dabble quotes for Props50

Props50 requires real pregame Dabble player-prop evidence, matching event,
player, supported market, side and latest strike. In
[`top_lists.dabble_quote`](../top_lists.py), the latest capture must be at most
two hours old and contain a captured price. A pasted threshold in `dabble_lines`
can guide Picks but does not establish a priced Dabble quote for Props50.
Never invent a price, multiplier, timestamp, event join or scheduled forecast.

**Offline path (no new capture):** inspect stored inputs first. These queries
open the main database read-only and do not import or start the app:

```bash
python3 - <<'PYTHON'
import sqlite3
with sqlite3.connect('file:data/master.db?mode=ro', uri=True) as c:
    for row in c.execute("SELECT league,event_id,market,player,selection,line,price,fetched_at,receipt_id FROM quotes WHERE book='Dabble' ORDER BY fetched_at DESC LIMIT 30"):
        print(row)
    for row in c.execute("SELECT league,venue,count(*) FROM pick_log WHERE ranking_source='scheduled_pregame' GROUP BY league,venue"):
        print(row)
PYTHON
```

Check capture times against current UTC and event starts. If eligible scheduled
pregame rows and fresh quotes already exist, rebuild only the requested board:
`SCHEDULER=0 RECORDER=0 KALSHI_REFRESH_LOOP=0 python3 daily_top50.py --date YYYY-MM-DD --sport nba --list props50`
(use the actual Pacific slate date and sport). This writes a list freeze from
stored inputs. Inspect `/top50?date=YYYY-MM-DD&list=props50&sport=nba` and the
reported exclusion reasons. Missing/stale evidence remains empty offline;
rebuilding cannot produce new quotes or prospective forecasts. Saved samples
under `research/odds_samples/` are parser fixtures, not today's offers. Do not
reimport them with today's timestamp or copy receipt metadata onto another payload.

**Online path (operator-enabled public capture):** use the existing direct feed
adapter with the app scheduler and recorder disabled for this one-shot process.
This calls only `feeds.tick`, not the broad app `tick()` or Odds API refresh:

```bash
SCHEDULER=0 RECORDER=0 KALSHI_REFRESH_LOOP=0 DIRECT_FEEDS=api.dabble.com python3 - <<'PYTHON'
import app, feeds
app.init()
print('Dabble quote rows stored:', feeds.tick(app))
PYTHON
```

This requires genuine upcoming NBA/NHL/NFL events already stored in `events`,
the Dabble switch enabled in `/lab`, and clear host retry/block deadlines.
[`feeds.tick` / `feeds.store`](../feeds/__init__.py) discover active competitions,
fetch `/frontend-api/competitions/{discovered_id}/sport-fixtures`, parse supported
markets with [`feeds/parsers.py`](../feeds/parsers.py), match stored events, and append
main-database quotes linked to receipts with their actual capture timestamps.
The adapter preserves cache/cadence/backoff; a zero result can mean disabled,
not due, blocked, unmatched, unsupported, or no coverage. Review `/lab`,
`direct_feed_state`, `direct_feed_runs`, receipts and the read-only query above;
do not clear retry deadlines or hardcode competition IDs to force coverage.
This command neither discovers new app events nor fills missing model inputs.

Separately, [`recorder.run`](../recorder/run.py) and
[`recorder.sources.Sources.direct`](../recorder/sources.py) support Dabble capture
at pregame slots with `DIRECT_FEEDS=api.dabble.com`. The recorder stores raw
receipts and `line_snapshot` evidence in `MB_SNAPSHOT_DB`, **not** main-database
`quotes`. If already running, let it reach due slots; another invocation exits
under its lifetime lock. An operator without a running recorder can run
`SCHEDULER=0 RECORDER=0 DIRECT_FEEDS=api.dabble.com python3 -m recorder.run --once`.
This is a multi-source public capture, not a Dabble-only request. Inspect
`snapshot_run` errors and Dabble `line_snapshot` rows; success there alone does
not satisfy Props50's main-database quote gate.

Once real quotes and model inputs are available, normal authorized scheduling
runs [`pregame_freeze.run`](../pregame_freeze.py) at T−6h/T−2h/T−60m and records
`pick_log.ranking_source='scheduled_pregame'` before start. With the app scheduler
disabled, collecting quotes alone will not run that freeze. Do not enable the
credit-using scheduler merely to populate a list during a no-spend session, or
manually relabel/backdate historical rows as scheduled evidence. Preserve an
empty board until the authorized pregame capture/freeze path supplies eligible
rows, then use the offline rebuild command above. Quotes do not prove a standard
entry multiplier; adjusted/unknown payout gates still apply. No command here
places an order, and no path guarantees 50 eligible legs.

## Freeze and grade

**Never rebuild during active Kalshi backoff.** Check `/status` (or
`/status?date=YYYY-MM-DD`) for the backoff deadline, capture age, and latest
freeze counts first. Wait for backoff to expire and check board-specific capture
coverage before rebuilding; fresh captures for other tickers are insufficient.
Do not refresh repeatedly to bypass backoff. Retaining a historical freeze does
not reverify its quotes or make it actionable.

If an empty rebuild replaced a populated Alt 50, restore the saved board offline:
back up `data/master.db` using SQLite's backup API, then inspect
`list_snapshots` for the exact `tag='list:alt50:all'` (or sport-specific tag),
`list_date`, `version`, `id`, and `n`. Choose the most recent known-good populated
snapshot for that same tag/date; never copy another date's board. In one SQLite
transaction, append a new version copying that snapshot's `content_sha`, `n`,
`rows_json`, and `params_json`, using `MAX(version)+1` for that tag/date and the
current UTC `created_at`. Preserve all original versions, especially version 1,
which remains the official grading evidence. Record the source snapshot ID and
restore reason in the operator log. This is a historical restore, not fresh
verification; do not alter prices, timestamps within rows, or eligibility flags.
Confirm the latest count on `/status?date=YYYY-MM-DD` and the rendered rows on
`/top50?date=YYYY-MM-DD&list=alt50&sport=all`. Coordinate with the retain worker
before restoring so concurrent rebuilds cannot replace the restored version.

Use the existing freeze runner if installed: `SCHEDULER=0 python3 -m scripts.rebuild_freezes`.
For explicit offline lists:

- `SCHEDULER=0 python3 daily_top50.py --date YYYY-MM-DD --sport all --list both`
- `SCHEDULER=0 python3 daily_top50.py --date YYYY-MM-DD --sport all --list alt50`
- `SCHEDULER=0 python3 -m unders_list --date YYYY-MM-DD`

Review output and `/top50`; do not overwrite a freeze by editing JSON. Empty lists
are valid evidence of missing inputs or failed eligibility, not permission to pad.
To grade official lists from public final/box data:
`SCHEDULER=0 python3 daily_top50.py --grade --date YYYY-MM-DD`.
For stored forecasts and tickets, run the existing `app.grade_forecasts()` and
`app.grade_tickets()` entry points with SCHEDULER=0. Pick scorecard generation is
`models.pick_tracking.update(app)` (import app explicitly); this can consult settlement
sources. Missing outcomes remain unresolved. Never fabricate grades or retrospectively
backfill a forecast as prospective evidence.

## Kalshi, Unders, Alt 50, and evidence

`SCHEDULER=0 python3 -m recorder.kalshi_refresh --budget 60` refreshes public Kalshi
quotes without orders or Odds API spend. `scripts/kalshi_refresh_loop.sh` repeats
refreshes; the launcher already starts it, so do not add another supervisor. Respect
its lifetime and refresh locks. Availability, quote age, and eligibility still matter.

`/unders` shows forward pregame under calibration and today's frozen list. A market
needs at least 100 forward graded legs and Wilson lower bound at least 60%; inspect
the page for the current policy. No eligible market means collect more evidence,
not lower the threshold. Alt 50 on `/top50` uses captured Kalshi alternate contracts;
check price timestamp, start time, and freeze status before interpreting a row.

`/calibration` separates retrospective model curves, saved 89% cohorts, and forward
under buckets. Cohorts overlap; do not add them. Refresh the saved 89% report with
`SCHEDULER=0 python3 research/cal89/refresh.py` after grading (public data may be read).
`/paper` shows recorded paper angles and the saved CLV report. Generate the latter
with `SCHEDULER=0 python3 scripts/clv_report.py`. Missing closes remain unmeasured;
positive CLV and historical hit rates do not establish profitability. Saved report
timestamps matter. Page loads do not generate these reports or refresh markets.

## Boundaries

- Local commits only. **Never push.**
- **No orders without explicit Blaine yes.** These commands are analytics only.
- **No Odds API spend** during a no-spend task. Avoid broad `tick()`/refresh calls.
- Never print secrets, credentials, environment dumps, or private configuration.
- Do not kill healthy processes. Preserve other workers' changes; skip conflicting
  freeze runners, live_snipe, model_shrink, and NFL grading files.

## Verify UI changes safely

`SCHEDULER=0 python3 -m pytest -q tests/test_evidence_pages.py tests/test_ui_home.py tests/test_app_picks.py tests/test_unders_list.py`

Use an isolated SQLite backup and `SCHEDULER=0 RECORDER=0 PORT=8788` for curl smoke
checks. Leave the healthy app on 8787 alone. Check Home, Picks, Top 50, Gaps, Tickets,
Games, Models, Unders, Calibration, Paper, Cappers, and Ledger for HTTP 200.

Run `bash scripts/smoke_app.sh` against an already-running isolated app on 8788,
or pass a local origin: `bash scripts/smoke_app.sh http://127.0.0.1:8788`.
The script issues only GET requests to the primary routes above plus Status,
discards response bodies, and prints HTTP status and total seconds per route.
It checks every route and exits nonzero on a transport error, timeout, redirect,
or any status other than 200. It does not launch the app or workers. Use the
isolated database setup below to keep page-render bookkeeping out of live data:

```bash
smoke_dir=$(mktemp -d)
python3 - "$smoke_dir/master.db" <<'PYTHON'
import sqlite3
import sys
with sqlite3.connect("file:data/master.db?mode=ro", uri=True) as source:
    with sqlite3.connect(sys.argv[1]) as target:
        source.backup(target)
PYTHON
SCHEDULER=0 RECORDER=0 MB_DATA_DIR="$smoke_dir" MB_DB="$smoke_dir/master.db" PORT=8788 python3 app.py
```

In another terminal, run the smoke script. Stop that isolated foreground app
with Ctrl-C, then remove its temporary directory with `rm -r -- "$smoke_dir"`
in the original shell. Missing saved evidence in the temporary data directory
is expected; this checks page availability, not data freshness or model quality.

Focused regression check:

```bash
SCHEDULER=0 RECORDER=0 python3 -m pytest -q tests/test_parlay_rules.py tests/test_status_page.py tests/test_daily_view_performance.py tests/test_dabble_pricing.py tests/test_alt50.py tests/test_unders_list.py tests/test_live_ui.py
```

Validation on 2026-10-28: the focused subset passed all 95 tests after concurrent changes. The smoke
script returned 200 for all 13 requests using an isolated SQLite backup with
workers disabled. These checks do not settle the pending MLB picks.

Final polish on 2026-10-28: `ensure_running` completed with `SCHEDULER=0
RECORDER=0 KALSHI_REFRESH_LOOP=0`; the live 8787 smoke check passed all 13
requests, and all nine requested routes returned 200. Watchdog tests passed 8/8;
freeze/status tests passed 14/14. The NHL loader now skips cached payloads missing
team/player-stat sections; a fixture check preserved valid skater rows.
Alt50 all-sport snapshot 71 was restored as version 8 (snapshot 74) after empty
version 7, preserving prior versions and original row evidence. The UI rendered
50 rows; this historical board was not reverified. A SQLite backup was saved at
`/tmp/master-betting-pre-restore-5w6s4xif/master.db` before the restore.

Read [Outside models](http://127.0.0.1:8787/outside) from More for saved PAPER / NO-GO evidence, sample counts, source line disagreements, and proof tiers; this page never refreshes sources.

## NFL pending grading

Run `python3 scripts/classify_nfl_pending.py` offline for the 38-row Oct-23 cohort.
Current dry run: 16 missing box stats, 10 wrong-sport markets, 12 awaiting source;
zero proposed grades. See [evidence](../research/grading/NFL_PENDING_2026-10-23.md)
and [apply/quarantine plan](../research/grading/NFL_PENDING_APPLY.md), also linked
from `/status`. Explicit numeric receiving/rushing zeros can be graded; missing
stats or snap participation alone cannot establish zero or DNP. Optional
`--quarantine` appends review flags only, preserving pending outcomes; pending rows
are excluded from win/loss calibration. The flags do not replace settlement guards.

### High-confidence paper scan

Open `/hc?date=2026-10-28` or run `python3 -m hc_scanner --date 2026-10-28` (optional `--db PATH`). Reads only the latest frozen version of each supported Top/Picks/Alt50 list for that exact date, through a read-only SQLite connection. No snapshots means an empty scan; no refresh or live evidence lookup occurs.

Every leg must pass `engine.parlay_rules`: Model ≥89%, ask ≤90¢, model-minus-ask gap ≤15 points, plus lineup/blowout gates; tickets also obey player/game caps and joint/EV floors. Shows the best independent joint-hit estimate for each compatible 2–5-leg size within the top 24 admitted legs, with truncation disclosed. Missing evidence stays missing. Rejection counts can overlap and repeated lists can contribute repeated failures.

For pregame paper scans, an explicit boolean `True` in frozen `pregame_starter` or `in_lineup` supplies lineup confirmation, provided neither field nor `starter` is explicitly `False`. The adapted leg records its source fields in `hc_lineup_evidence`; original snapshot rows are unchanged. Absent/null evidence, strings/numbers, historical starter rates, and `core=True` do not establish confirmation. Live rows retain the shared strict lineup requirement.

Returns at $10 include stake. Kalshi-style decimal estimates use the shared fitted markup and 7% fee estimate; they are not executable quotes. Dabble All-In/Hedge tables are saved standard-pick reference comparisons by number of misses, not confirmed offers for these legs. Joint probabilities assume independence and remain unproven. This scanner writes no tickets and calls no order endpoints; any future logging must use `paper:hc_scan`.
