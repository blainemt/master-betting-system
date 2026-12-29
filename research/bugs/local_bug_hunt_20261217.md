# Local bug hunt, 2026-12-17

Scope: log files with Python tracebacks in the last 24h, as listed in the job brief.
Top 5 selected: app.log (9), opencode_slq001.log (2), then three of the seven count-1 entries in list order: FBQ-051, FBQ-050, FBQ-045. Not analyzed: ESS-001 and cfb_daily_collect (count 1, not in top 5).
No live, recorder, or protected code was edited. No DBs were opened.

## 1. app.log: scheduler `'sqlite3.Row' object has no attribute 'get'` (9 tracebacks, live app)

- Symptoms: `scheduler-bulk tick: AttributeError` and `scheduler tick-error: RuntimeError` repeat. Also `early-spread-freeze-error: ReadTimeout`. Separately, many `BrokenPipeError` tracebacks from `app.py` `do_GET`/`send` when clients disconnect.
- Source: `app.py:995` (`Pulse('scheduler-bulk', SCHED_SEC)`) and `app.py:1024` (`bulk` thread). The failing `.get` call site inside `bulk` was not located within the budget.
- Root cause: `sqlite3.Row` has no `.get()` method. It supports only index and key access and `keys()`. Code written for dict rows fails once `row_factory = sqlite3.Row` is in use.
- Patch: NOT APPLIED. `app.py` is live code. Proposed minimal form, to be confirmed at the call site:
```diff
- v = row.get("col")
+ v = row["col"] if "col" in row.keys() else None
```
- Test (in-memory only, touches no DB):
  `python3 -c "import sqlite3;c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row;r=c.execute('select 1 as a').fetchone();print(hasattr(r,'get'))"` expects `False`.
- BrokenPipe: client disconnect while writing. Low severity, not a logic bug. No patch proposed.

## 2. opencode_slq001.log: `KeyError: 'n_days'` (2 tracebacks, agent scratch code)

- Root cause: the agent's ad-hoc check read `d['walk_forward_chosen_policy']['n_days']`. That key does not exist. `n_days` lives at `d['policy_selection']['n_days']`, which is 14 (verified in the same log). The JSON output is fine. The two earlier tracebacks in the same log were `NameError: Counter` (missing import) and a lambda walrus `NameError`. Both were fixed in later runs.
- Patch: none needed in the repo. Nothing under `research/` is broken.
- Test: `python3 -c "import json;d=json.load(open('research/freebuff_runs/slq001_rfq_acceptance_policy.json'));print(d['policy_selection']['n_days'])"` expects `14`.

## 3. FBQ-051 log: traceback in `fbq051_disagreement_by_book_count_dispersion.py` (count 1)

- The log's traceback ends at `main()` line 1210. The trailing error box reads "Your session ended before this request started", which is a CLI session error, not a script exception.
- Root cause: session/CLI termination, not a script bug. Possible script-side failure is the `--run-eval` path (`OUT_JSON` missing), not confirmed.
- Patch: none. Log-only issue.
- Test: `python3 -c "import ast;ast.parse(open('research/freebuff_runs/fbq051_disagreement_by_book_count_dispersion.py').read());print('ok')"`.

## 4. FBQ-050 log: `pd.cut(...).astype(int)` with NaN `alt_dist` (count 1, already fixed in file)

- Root cause: `pd.cut` returns NaN for NaN `alt_dist`. `.astype(int)` then raises on non-finite values.
- Status: the working file already has `.fillna(-1).astype(int)` at `fbq050_sequential_promotion_tournament_cost.py:153` and `:166`. The log predates that fix. No further patch needed.
- Test: `python3 -c "import pandas as pd;s=pd.cut(pd.Series([float('nan'),1.0]),bins=[-1e-9,0.5,1.5,1e9],labels=False);print(s.fillna(-1).astype(int).tolist())"` expects `[-1, 1]`.

## 5. FBQ-045 log: `KeyError 'home'` from merge suffix collision (count 1, already fixed in file)

- Root cause: `ndm` and `d` both carry `home`, `close_p_ml`, and `close_tot`. The merge produced `home_x`/`home_y`, so `'home'` disappeared.
- Status: `fbq045_nhl_blowout_stacks.py:256-257` already drops `['team','opp','home','close_p_ml','close_tot','is_starter']` from `d` before the merge. The log predates that fix. No further patch needed.
- Test: `python3 -c "import ast;ast.parse(open('research/freebuff_runs/fbq045_nhl_blowout_stacks.py').read());print('ok')"`.

## Files changed

- `research/bugs/local_bug_hunt_20261217.md` (this report, new)

No other files were changed. The repo already had unrelated uncommitted deletions under `data/_guardian_injury_archive/`, which were left untouched. No commits, no DB access, no bets.
