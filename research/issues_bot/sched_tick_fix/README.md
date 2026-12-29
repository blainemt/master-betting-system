# Scheduler tick failure "'sqlite3.Row' object has no attribute 'get'" (Dec 8 2026)

## Root cause
`models/nba_event_forecasts.py` — `player_for_event()` lines 32-34 (`event.get('home_abbr')`, `event.get('league')`, `event.get('event_id')`)
and `participation_block()` lines 93-95 (`event.get(...)`). Both are reached through `lock_set(event, ...)` (line 129).
`app.lock_forecasts()` (app.py:816-823) builds `evs` from `c.execute("SELECT * FROM events ...")` on a `db()` connection whose
`row_factory = sqlite3.Row` (sqlite_support.py:58) and passes that Row to `models.registry.lock_set` -> `v2_lock_set` -> `nba_event_forecasts.lock_set`.
sqlite3.Row has no `.get`. (registry.participation_rejection already does `event = dict(e)`; the NBA module never did.)
Introduced by commit 591749990 (Grok Bot, Nov 10 2026 01:22, "dabble16 round 89: bind shared NBA registry forecasts to exact games"). Not a working-tree change:
models/registry.py, nba_event_forecasts.py and app.py have no uncommitted diff.
It only fires when an event is inside LOCK_WINDOW_MIN (150) of tip and an NBA payload for the date has players, so ticks fail intermittently
(sched_log `tick-error` entries since at least Nov 28; last successful bulk tick 7:33 AM PT Dec 8 per Data Guardian). `tick()` calls
`lock_forecasts()` before grade_forecasts/grade_tickets/cappers.grade/iterate/update_data+v2-predict, so every later job is skipped each time it raises.

## Fix (NOT applied; needs the :8787 swap by Blaine)
`nba_event_forecasts_row_get.patch` — one line: `event = dict(event)` at the top of `lock_set`. `git apply --check` passes.
Apply in the repo, then restart :8787 (the app imports the module at startup).

## Out-of-process runs (untracked helpers here)
- `run_predict_rerun.py <nhl|nba> <date>` — runs models/v2/<lg>/predict_daily.py, redirecting NHL output to `data/predictions/nhl_<date>_rerun.json`.
- `run_lock_forecasts_fixed.py [lock] [data] [grade]` — imports app (no server), monkeypatches `nba_event_forecasts.lock_set` to dict(event), calls the same app functions.
- `probe_tick_steps.py` — runs tick steps one by one with tracebacks (paper_leads step is very slow while the box is I/O starved).

## Grade tonight's games after they are final (standalone)
`cd /workspace/master-betting && nice -n 10 ionice -c2 -n7 python3 research/issues_bot/sched_tick_fix/run_lock_forecasts_fixed.py grade`
(= app.grade_forecasts(); `grade_tickets` / `cappers.grade` via probe_tick_steps.py grade_tickets cappers_grade).
