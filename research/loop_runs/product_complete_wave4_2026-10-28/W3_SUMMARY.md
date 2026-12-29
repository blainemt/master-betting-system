# Worker 3 — recurring supervisor and Dabble populate runbook

Completed 2026-10-28 in /workspace/master-betting.

- Added scripts/supervisor_example.sh: opt-in foreground loop, 600-second default, validated 300–900-second interval, separate nonblocking flock lifetime lock, closed child lock descriptors, failure logging and retry. Calls existing ensure_running.sh; SCHEDULER defaults to 0. No cron/service installation.
- Added RUNBOOK supervisor activation, shutdown, logging, lock ownership and public-worker controls.
- Added exact offline read-only inspection and Props50 rebuild commands; documented latest-strike, captured-price, two-hour freshness and scheduled pregame requirements.
- Added Dabble-only online feeds.tick example preserving stored receipts, cache, cadence and backoff. Documented independent recorder.run / Sources.direct evidence path and the snapshots.db versus master.db.quotes distinction. Manual paste and fixtures cannot substitute for priced prospective evidence.
- Added README links to both runbook sections.

Validation: bash -n scripts/supervisor_example.sh passed. Five invalid intervals (299, 901, nope, 0300, oversized integer) each returned exit 2 before launch. Reviewed commands against feeds/__init__.py, feeds/parsers.py, recorder/run.py, recorder/sources.py, top_lists.py and pregame_freeze.py. No valid supervisor invocation or capture command was executed; no workers started, no feeds fetched, no quotes/list data changed by this worker. No orders, pushes or system cron installation.

Only the assigned docs, example script, README pointer and this summary were edited. Existing unrelated workspace changes were preserved.
