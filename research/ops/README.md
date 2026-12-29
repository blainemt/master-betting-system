# Operations

Run from `/workspace/master-betting`. These tools never place bets or restart services.

For Drive offload of cold files when disk is tight, see `DRIVE_OFFLOAD.md`. The offload script only stages chunks; an agent with the Drive connector uploads, verifies, and deletes.

`python3 research/ops/disk_maintenance.py` is a dry run and writes nothing.
`python3 research/ops/disk_maintenance.py --apply` makes verified archive copies
of eligible raw files. **It never removes originals or database backups.** It
holds a nonblocking lock for the whole run, so an overlapping daily invocation
exits without acting. A daily external runner can invoke that exact command;
this change does not install cron or systemd.

Raw files must have both modification and change times older than seven days.
Already compressed captures, SQLite files, symlinks, hardlinks, locks, partial
files and control files stay in place. No directory is removed. Verified gzip
tar archives and their SHA256 manifests live in `data/raw/.ops_archives/`, with
original relative paths under `captures/`. If compression or verification
fails, originals stay. A partial archive is retained for inspection. Old capture
paths remain available after archiving. Age alone does not establish whether a
file is dispensable: NHL names, NFL weekly stats, game histories and boxscores
are active model dependencies. The November 4 removal policy broke those
consumers and was disabled by `rawdata_restore_20261105`. Source modification times and
file modes are preserved in the tar members.

The backup allowlist covers `data/master.db.bak-*`,
`data/master.db.backup*`, `data/master.db.box-store-snap-*`,
`data/backups*/master_*.db`, and `data/backups_pre_*.tar.gz` bundles that
contain a master backup. The report shows a proposed retention plan using file
modification time, newest first; deletion is disabled. The plan never matches
`master.db`, its WAL/SHM files, other live databases, lists, real bets or unrelated
archives. A compressed backup bundle counts as one backup package.

`python3 research/ops/restore_raw.py --evidence NEW_FOLDER` inventories the local
archive manifests without changing raw data. Add `--apply` to restore missing
members with streaming SHA256 verification and exclusive publication. Existing
paths, including newer refreshed inputs, are preserved. It rejects symlink and
traversal destinations, checks free space, and saves compressed per-file receipts.
It never fetches retired data sources, rewrites lists or changes services.

The apply receipt is `data/ops/disk_maintenance.json`. The dedicated disk alert
is `data/ops/disk.alert.json`; it is active below 15,000,000,000 free bytes
(15 decimal GB). The watchdog independently checks free space every minute.

`python3 research/ops/watchdog.py` checks once; `--loop` checks every minute.
Its lock prevents duplicate watchdogs. It only writes
`data/ops/scheduler.alert.json`, plus its PID file and log output. A recovered
alert remains as a JSON file with `active: false`. It never sends signals,
restarts anything, freezes lists or captures data. `scripts/ensure_running.sh`
also launches this alert-only watchdog when that existing launcher is next used.
Do not invoke the launcher's app recovery path merely to start this watchdog.

The watchdog checks the scheduler's pregame loop, direct feed loop and recorder.
Each reports its last completed tick, last successful tick, current stage, PID
and error. Stage updates cannot refresh completion freshness. A running worker
with no completion for more than 600 seconds, a failed last tick, a missing or
invalid heartbeat, or low disk space produces an alert. Missing heartbeats from
old processes explicitly say that instrumentation may await restart. The bulk
scheduler also writes `scheduler-bulk.heartbeat.json`; its 20-minute cadence is
kept separate from the minute pregame heartbeat. Slow news has its own
`recorder-news.heartbeat.json`. Errors and full tracebacks are appended and
fsynced to `data/ops/scheduler_errors.jsonl`, with stderr as a fallback if disk
logging fails. `MB_OPS_DIR` can isolate all heartbeat/error files for tests.

For a brief research query, use:

```python
from sqlite_support import readonly
with readonly('data/master.db') as connection:
    rows = connection.execute('SELECT * FROM events').fetchall()
# Perform analysis/network work after closing the connection.
```

For a long scan, create one private, consistent copy per research cohort:

```bash
python3 research/ops/readers.py data/master.db research/my_run/master-copy.db
python3 research/ops/readers.py data/snapshots.db research/my_run/snapshots-copy.db
```

Then use `with research.ops.readers.immutable_copy(path) as connection:`.
The source is opened with `mode=ro`; the incremental SQLite backup includes
committed WAL content and is verified with `quick_check`. Existing destinations
are never overwritten or deleted. A failed copy is retained without a success
receipt. Only closed private copies with a receipt and no WAL/journal can be
opened immutable. Never put `immutable=1` on a live database: that ignores its
WAL. Live `mode=ro` alone does not prevent a long SELECT from retaining old WAL
pages. Do not keep an explicit `BEGIN` open during analysis or network work.
Existing parallel processes keep their existing connection settings; no tool
here injects code into them.

The app and recorder use a 5-second SQLite busy timeout, persistent WAL, full
synchronous durability and bounded exponential lock retries (four attempts,
0.25/0.5/1-second backoff). Non-lock errors propagate; a stale WAL read snapshot
is not retried inside its transaction. Main app connections and research context
managers close promptly. Scheduler errors are logged outside SQLite even when
the database logger also fails. Pregame freezes run in a dedicated minute loop;
the 20-minute bulk cycle and feed collector cannot hold that loop while doing
news, grading, model iteration or network work. Failed/empty freezes stay
eligible for retry and produce errors.

The recorder puts news polling/detection/opportunity work on one independent
worker with its own connection, without waiting for it in the slot loop. It
checks upcoming deadlines before starting background stages. Near-start ESPN
payloads are saved before the slower full provider capture. Those source rows
do not claim that every provider completed, and timestamps are never backdated.
The one-shot recorder modes still wait for their background work.

The app and recorder cache their Python modules and have no safe reload hook.
The new watchdog can run immediately; instrumentation and scheduling changes
need a later operator restart. See the root `REPORT.md` for the exact commands
and reason. This task does not execute those commands.
