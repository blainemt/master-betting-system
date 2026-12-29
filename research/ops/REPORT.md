# November 4 scheduler and disk operations

The reliability fixes are written and tested. Disk maintenance completed once
with `--apply`. The alert-only watchdog is running. The app on :8787 and the
snapshot recorder were left running on their existing code. Loading the full
scheduler fix requires a later operator restart; the exact commands are below.

The prior root report is preserved under `research/ops/evidence/`. Usage and
implementation details are in `research/ops/README.md`.

The app log contains explicit scheduler and direct-feed thread crashes from
`sqlite3.OperationalError: database is locked`. Their error handlers then tried
to write `sched_log`, hit another lock error, and escaped the thread. The
tracebacks are in `research/ops/evidence/prior_scheduler_crash.txt`.

This proves a failure path, but does not identify the exact cause of every
November 4 gap. Both live databases were already in WAL mode. At inspection,
`sched_log` had a newer entry at 11:16 AM PT, after the reported 9:41 AM gap.
The old table logs selected jobs rather than every tick, and bulk work runs
sequentially with a 20-minute sleep. Silence cannot distinguish a quiet tick,
a hung job and a dead thread. Ordinary WAL readers do not directly block a
writer; long read transactions retain WAL pages, and competing writers or stale
read-to-write transactions can fail. The evidence does not identify a particular
parallel research process as the lock owner.

The NHL failure is clearer. There were zero November 3 NHL T-3m snapshot-run
rows for all 11 events. Eight games started at 4:00 PM PT. News work from
3:55:39 to 4:01:00 PM crossed their 3:57 PM deadline. Another news pass began
at 4:09:37 PM and did not finish polling until 6:18:08 PM, crossing the 4:27,
4:57 and 5:57 PM deadlines for the remaining games. Slow synchronous news
prevented the next slot checks. Read-only evidence is saved in `evidence/before.json`.

App and recorder connections now have an explicit five-second busy timeout,
WAL, full synchronous durability, and bounded lock retries: four attempts with
0.25, 0.5 and 1-second backoff. Non-lock errors propagate. Stale WAL snapshots
are not retried inside the same transaction. App connections close promptly.
Lab snapshot readers now use explicitly read-only, autocommit connections that
close at context exit. The new research-copy helper uses incremental SQLite
backup from `mode=ro`, includes committed WAL content, verifies the copy, and
refuses existing destinations. Immutable reads are restricted to closed private
copies with a success receipt and no WAL/journal. Existing parallel processes
retain their existing connection settings; no code was injected into them.

Pregame freezes now have an independent minute loop. News, grading, model
iteration and the slower bulk cycle cannot hold that loop. Empty/failed freezes
report errors and remain eligible for retry before start. Successful pregame
passes and bulk ticks also write explicit scheduler log entries.

The recorder now has one separate news worker with its own connection, without
waiting for it in the slot loop. It checks deadlines before starting background
stages and saves the near-start ESPN payload before slower provider work. A
source snapshot does not claim every provider completed, and timestamps are
never backdated. One-shot recorder commands still wait for their background work.

Filesystem error logging at `data/ops/scheduler_errors.jsonl` includes
tracebacks and does not depend on SQLite. Stderr is the fallback if disk logging
fails. Completion heartbeats record PID, last completion, last success, stage
and error. Stage updates cannot make a stuck worker appear recently completed.

The alert-only watchdog is running as PID 1353687. It checks the minute pregame
loop, direct feeds and recorder every minute. It writes
`data/ops/scheduler.alert.json` after over 600 seconds without completion, on a
failed tick, on a missing/invalid heartbeat, or below 15 GB free disk space.
It never sends signals or restarts anything. Its current alert correctly says
the existing app and recorder lack the new instrumentation. The existing
startup launcher also starts this watchdog when next invoked, with a lock
preventing duplicates. No cron or systemd service was installed.

The maintenance run archived 48,535 raw captures: 14,759,026,163 original bytes
became 28 gzip tar archives totaling 1,287,305,806 bytes. Every member's size and
SHA256, and gzip integrity, were verified before originals were removed. Each
original was re-read and rechecked immediately before removal; none changed.
The archives retain original relative paths under `data/raw/.ops_archives/`.

The excess `data/master.db.bak-20261021-sogfix` backup, 335,183,872 bytes, was
removed. The newest master snapshot and `data/backups_pre_x2.tar.gz` package
were retained. Snapshot filenames change with other work; exact execution-time
names are in `evidence/disk_result.json`. Direct savings totaled
13,806,904,229 bytes, about 13.81 GB. Free space at completion was
38,070,431,744 bytes, about 38.07 GB, above the 15 GB alert threshold. Other
jobs continue to change available space.

Maintenance is dry-run by default and takes a whole-run lock with `--apply`.
Both file modification and change times must be older than seven days. Existing
compressed captures, SQLite files, symlinks, hardlinks and control files stay.
It removes no directories. Backup retention uses a narrow master-backup
allowlist, including recognized backup bundles, and rechecks the newest-two
ordering before each removal. Live databases, lists and real-bet paths are
excluded. Disk alerts are written before and after apply, and the watchdog
independently checks space every minute. A later dry run found no excess
backups and four small captures that had since crossed the age threshold.
No second apply was run. Receipts are in `research/ops/evidence/`.

Validation: 175 tests passed, one was skipped, and 16 subtests passed. They
cover actual SQLite lock recovery, concurrent WAL readers/writers, read-only
handle closure, private copies including WAL, independent error logs and
completion freshness, independent pregame scheduling, single-worker news,
urgent T-3m captures, corrupt archives, changing originals, dry-run and repeat
safety, protected paths, backup retention and low-space alerts. Existing app,
freeze, recorder, grading, feed and launcher checks also pass. Tests used
temporary database/data/health paths, without binding :8787 or starting the
production recorder. Results are in `evidence/tests.log`.

App PID 1299125 and recorder PID 1299127 remained present. All 92 existing
`data/real_bets` files retained their original hashes. Eleven existing list
renders changed and one appeared elsewhere during the run; the audit records
them. This task did not write, restore or stage those files. It placed no bets,
pushed nothing, restarted neither protected process, and removed nothing
outside approved old raw captures and the excess master backup.

The running Python processes cache their modules and have no safe reload hook.
Changing source cannot replace their scheduler functions or connections in
memory. A later restart is required for the full fix; the watchdog and disk
maintenance are already effective. These exact commands are documented only
and were NOT executed. The identity checks fail if the old processes changed.

For the app, from `/workspace/master-betting`:

```bash
python3 - <<'PY'
from pathlib import Path
from scripts.app_watchdog import stop_app, start_app
assert Path('/proc/1299125/stat').read_text().split()[21] == '15287507', 'App identity changed; recheck PID'
if not stop_app(1299125):
    raise SystemExit('App stop refused; no replacement started')
start_app()
PY
```

For the recorder, after the app is running on new code, terminate the verified
old recorder and let the app's existing supervisor relaunch it on the new code.
The recorder's database lock prevents duplicate ownership:

```bash
python3 - <<'PY'
import os, signal
from pathlib import Path
pid = 1299127
fd = os.pidfd_open(pid)
try:
    proc = Path('/proc') / str(pid)
    assert (proc / 'cwd').resolve() == Path('/workspace/master-betting')
    assert (proc / 'stat').read_text().split()[21] == '15287511', 'Recorder identity changed; recheck PID'
    assert (proc / 'cmdline').read_bytes().split(b'\0')[1:4] == [b'-m', b'recorder.run', b'--loop']
    signal.pidfd_send_signal(fd, signal.SIGTERM)
finally:
    os.close(fd)
PY
```

After that future activation, monitored heartbeats should appear and the alert
will clear after healthy completions. A slow network provider can still cause
an alert; a timer does not make it successful. No missing historical snapshot
was fabricated, and no frozen list was rerun by this task.
