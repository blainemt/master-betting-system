# Local bug hunt 2026-12-18 (job: bug_hunt)

Scope: 3 log files listed by the job. Only 3 candidates were available, so the "top 5" is 2 findings.
Read-only review. No bets, trading APIs, git operations, or protected/live files touched.

## Bug 1 (real): CFB window acquisition aborts the whole run on one failed ESPN fetch

Log: `research/codex_manager/nfl_served_haircut/sandbox/data/logs/cfb_daily_collect.log` (1 real traceback, pass `Mon Dec 14 03:21:41 PST 2026`; later passes succeed)

Traceback tail (log line 280 onward, partly clobbered):
```
File "models/v2/cfb/data.py", line 373, in <module>  acquire_window(...)
File "models/v2/cfb/data.py", line 280, in acquire_window
    boards = list(pool.map(lambda x: fetch(*x), jobs))
  ... concurrent.futures ... raise self._exception
File "/usr/lib/python3.13/concurrent/futures/thread.py", line 59, in run
```
The exception type is lost because the log line was cut mid-write (see Bug 3).

Root cause: `_fetch()` (models/v2/cfb/data.py ~L33-45) retries 3 times on `requests.RequestException`/`ValueError` and then re-raises. `acquire_window()` calls `list(pool.map(...))` over all scoreboard days, so the first day that exhausts its retries propagates out of `pool.map`. The whole window is lost, including the other 17 successful boards, and no panel rebuild or summary fetch runs for that pass. A single transient ESPN error (timeout/5xx) therefore fails the entire daily collect.

Patch (diff only, NOT applied: `models/v2/cfb/data.py` is live model code, outside the allowed `research/` scope):
```diff
--- a/models/v2/cfb/data.py
+++ b/models/v2/cfb/data.py
@@ -278,4 +278,11 @@
     with cf.ThreadPoolExecutor(max_workers=4) as pool:
-        boards = list(pool.map(lambda x: fetch(*x), jobs))
+        futs = [(name, pool.submit(fetch, name, url)) for name, url in jobs]
+    boards, board_errors = [], []
+    for name, fut in futs:
+        try:
+            boards.append(fut.result())
+        except (requests.RequestException, ValueError) as e:
+            board_errors.append(f'{name}: {e!r}')
+    if board_errors:
+        print('cfb window board fetch failures', len(board_errors), board_errors, flush=True)
```
Note: the hunk header line numbers are approximate; regenerate against the current file before applying. Effect: one failed day is logged and skipped instead of aborting the run. Missing days are re-attempted on the next 4h pass because nothing is cached for them.

Test (after applying):
`python3 -m py_compile models/v2/cfb/data.py && python3 -c "import ast,sys; ast.parse(open('models/v2/cfb/data.py').read()); print('ok')"`

## Bug 2 (false positive in the job's own input): "Traceback" counts are mostly quoted transcript text

Logs: `research/freebuff_runs/logs/cron_bug_hunt.oc.log` (job reported 7; the matching lines are JSON event-stream lines and tool output that quote earlier Python tracebacks), `research/freebuff_runs/logs/opencode_fbq106.log` (job reported 2; the 8 matches are inside JSON `"output"` strings).

Root cause: the scanner greps for the substring `Traceback` anywhere in the line. These are agent transcripts stored as JSON, so the matches are quoted text, not crashes. No real Python traceback was found in either file in the last 24h.

Patch: the scanner script was not in the provided paths, so I could not write a diff for it. Fix the matcher to require a column-0 line that is exactly `Traceback (most recent call last):` and to skip lines beginning with `{` (JSON). Shell form:
`grep -n '^Traceback (most recent call last):' <log> | wc -l`

Test: `grep -c '^Traceback (most recent call last):' research/freebuff_runs/logs/opencode_fbq106.log` (expect 0 with a JSON-aware scanner; the raw substring count is 8).

## Bug 3 (observation, not patched): interleaved writes corrupt the CFB daily log

Log: `research/codex_manager/nfl_served_haircut/sandbox/data/logs/cfb_daily_collect.log` line 280-298. The traceback is spliced mid-line with `cfb daily collect loop start Tue Dec 15 21:06:11 PST 2026 interval=14400s`, which means two writers appended to the same file without coordination (or a truncate/rotate race). Root cause is likely a duplicate loop launcher, which I did not verify. The loop script is outside the paths I was allowed to change. Recommended: confirm only one `cfb daily collect loop` process is alive and give each loop its own log, or use `flock`. Test: `pgrep -af "cfb daily collect" | wc -l` (expect 1).

## Files changed
- `research/bugs/local_bug_hunt_20261218.md` (new, this report)

No other files were changed. The CFB patch above is a proposal only.
