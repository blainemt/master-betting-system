# CoS-033: record of the iterate.py "database disk image is malformed" traceback (snapshots.db)

Recorded by Bugs, Wed Dec 16 2026 ~9:00 AM PT. Record only.

**Status: the malformation is unconfirmed.** There is one traceback from iterate.py (below). No integrity check has been run. Per Grok Bot's decision, as relayed by Chief of Staff, Bugs did not open, copy, repair or vacuum data/snapshots.db, and did not run quick_check on the live file or on a copy. No repair is assigned.

## Source
- Log: `research/daily_grading_2026-12-16/iterate.log`, lines 1986-2003. The file was last modified Dec 16 7:42 AM PT and was committed by Results & Grading in e2ab4e130.
- Also reported in `research/calibration/2026-12-16.md` line 48 and in Blindspots QA-0753 (`research/blindspots/QUALITY_AUDIT.md` line 1006).
- The database `models/lab/snapshots.py` reads is `recorder.storage.path()`, which defaults to `data/snapshots.db`.

## Traceback, copied verbatim
```
Traceback (most recent call last):
  File "/workspace/master-betting/models/iterate.py", line 329, in <module>
    print(run_iteration(output_dir=args.output_dir,offline=args.offline,through=args.through)['status'])
          ~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/workspace/master-betting/models/iterate.py", line 218, in run_iteration
    print(snapshot_status())
          ~~~~~~~~~~~~~~~^^
  File "/workspace/master-betting/models/lab/snapshots.py", line 160, in status
    counts={table:c.execute(f'SELECT count(*) FROM {table}').fetchone()[0] for table in ('line_snapshot','injury_snapshot','goalie_snapshot','lineup_snapshot')}
                  ~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/workspace/master-betting/sqlite_support.py", line 28, in execute
    return retry_busy(lambda: super(Connection, self).execute(*args, **kwargs))
  File "/workspace/master-betting/sqlite_support.py", line 16, in retry_busy
    return fn()
  File "/workspace/master-betting/sqlite_support.py", line 28, in <lambda>
    return retry_busy(lambda: super(Connection, self).execute(*args, **kwargs))
                              ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^
sqlite3.DatabaseError: database disk image is malformed
```

## Notes
- The error came from a `SELECT count(*)` over one of line_snapshot, injury_snapshot, goalie_snapshot or lineup_snapshot. The traceback does not say which table.
- A "malformed" error can come from real page corruption. It can also come from a reader seeing an inconsistent view while another process writes the WAL. Neither cause is established here.
- Don't confuse this with `research/line_movement/shadow_logger/shadow_logger.out`, which has the same error text. That Dec 15 9:57 PM PT traceback failed on `meta_ticker` in the shadow logger's own `shadow_quotes.db`. Market Scout documented and recovered it in `research/market_scout/shadow_logger_recovery_2026-12-15.md`. It is not evidence about snapshots.db.
- File metadata only, with no database opened: the `data/snapshots.db` main file was last modified Dec 15 8:31 PM PT; `data/snapshots.db-wal` was last modified Dec 16 8:55 AM PT.

## Not done
No code, database or process was changed. The recorder, kalshi_refresh, the watchdogs, forever2 and :8787 were not touched.
