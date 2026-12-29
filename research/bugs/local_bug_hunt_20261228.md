# Local bug hunt 2026-12-28 (scheduled job: bug_hunt)

Scope: research/freebuff_runs logs, last 24h. Research only. No bets, no live code, no DB writes.
Note: the job listed 3 logs. The grep also found tracebacks in `opencode_daemon.out`, `opencode_fbq712.log`, `opencode_fbq836.log` and `opencode_fbq863.log`, so those are included below.

Disk: `/workspace` is 97% full (3.7G free). `opencode_daemon.out` has 21 `ENOSPC` errors, so this is an operational risk.

## Bug 1 (highest): daemon logging crashes on full disk
- Files: `research/freebuff_runs/opencode_daemon.py:83-85` (`log`), `:107` (`save_q`), `:196`, `:278`.
- Evidence: `logs/opencode_daemon.out` shows `OSError: [Errno 28] No space left on device`, then cascading tracebacks. The exception handlers call `log()`, which opens the file and raises again, so the daemon crash-loops.
- Root cause: `log()` has no `OSError` guard, so a logging failure inside an error handler turns into an unhandled crash.
- Patch:
```diff
--- a/research/freebuff_runs/opencode_daemon.py
+++ b/research/freebuff_runs/opencode_daemon.py
@@ def log(*a):
 def log(*a):
-    with open(LOG_PATH, "a") as f:
-        print(now(), *a, file=f, flush=True)
+    try:
+        with open(LOG_PATH, "a") as f:
+            print(now(), *a, file=f, flush=True)
+    except OSError:
+        pass  # disk full: logging must never crash the daemon
```
- Test: `python3 -m py_compile research/freebuff_runs/opencode_daemon.py && echo OK`

## Bug 2: `save_json` leaks the file handle and leaves a truncated tmp file on ENOSPC
- File: `research/freebuff_runs/opencode_usage.py:40-45`.
- Evidence: `opencode_daemon.out` shows `opencode_usage.py line 44 in save_json` raising `ENOSPC`. `json.dump(obj, open(tmp,"w"))` never closes the handle, and a failed write leaves `<p>.tmp.<pid>` behind.
- Root cause: no `with` block and no tmp cleanup on failure.
- Patch:
```diff
--- a/research/freebuff_runs/opencode_usage.py
+++ b/research/freebuff_runs/opencode_usage.py
@@ def save_json(p, obj):
     tmp = p + ".tmp.%d" % os.getpid()
-    json.dump(obj, open(tmp, "w"), indent=1, default=str)
-    os.replace(tmp, p)
+    try:
+        with open(tmp, "w") as f:
+            json.dump(obj, f, indent=1, default=str)
+        os.replace(tmp, p)
+    except OSError:
+        try:
+            os.remove(tmp)
+        except OSError:
+            pass
+        raise
```
- Test: `python3 -m py_compile research/freebuff_runs/opencode_usage.py && echo OK`

## Bug 3: FBQ-853 regression script crashes at `main()` line 916 (root cause NOT confirmed)
- File: `research/freebuff_runs/fbq853_corr_rfq_haircut_regression_correlation_class.py:915-916` (`r = ols_cluster(df, feats)`, then `names = r['names']`). Also called at `:962` and `:1265`.
- Evidence: `logs/FBQ-853_corr_rfq_haircut_regress.log:47-52`. The rendered exception line is truncated ("Show 6 more lines"), so the exception type is unknown.
- Analysis: `ols_cluster` (`:611-633`) always returns a dict that includes `names`. The likely failure is a spec with zero or too few rows after `dropna`. Then `X` is empty, the `pinv`/`se` path yields NaN or empty arrays, and the failure surfaces at the next indexing step. This is a hypothesis, not a confirmed root cause.
- Proposed guard (not applied):
```diff
--- a/research/freebuff_runs/fbq853_corr_rfq_haircut_regression_correlation_class.py
+++ b/research/freebuff_runs/fbq853_corr_rfq_haircut_regression_correlation_class.py
@@ for name, df, feats, desc in specs:
-        r = ols_cluster(df, feats)
+        _d = df.dropna(subset=['y_log_price_over_prod_ask', 'fill_date_et'] + feats)
+        if len(_d) <= len(feats) + 1 or _d['fill_date_et'].nunique() < 2:
+            reg_results[name] = {'description': desc, 'n': int(len(_d)), 'skipped': 'insufficient rows/clusters'}
+            continue
+        r = ols_cluster(df, feats)
```
- Test: rerun to get the full traceback, then confirm it is fixed: `timeout 240 python3 -u research/freebuff_runs/fbq853_corr_rfq_haircut_regression_correlation_class.py 2>&1 | tail -30`. This writes the script's own outputs, so run it only after confirming that is acceptable.

## Bug 4: fbq712 `assign_leg_probs` uses positional index with `.at` on a label-indexed frame
- File: `research/freebuff_runs/fbq712_fbq704_c2_inclusive_boundary_point_mass_no_leg_filter_all_sports.py:273`, `:290`, `:292`.
- Evidence: `logs/opencode_fbq712.log` shows `KeyError: 0` from pandas after an earlier merge/filter. `df.at[i, ...]` uses the loop position as a label, which only works when the index is `0..n-1`.
- Root cause: the function assumes a RangeIndex, but the input frame has a filtered or merged index.
- Patch (resets the index at entry, which also fixes the `.at` calls):
```diff
--- a/research/freebuff_runs/fbq712_fbq704_c2_inclusive_boundary_point_mass_no_leg_filter_all_sports.py
+++ b/research/freebuff_runs/fbq712_fbq704_c2_inclusive_boundary_point_mass_no_leg_filter_all_sports.py
@@ def assign_leg_probs(legs: pd.DataFrame, fammodels: dict) -> pd.DataFrame:
-    df = legs.copy()
+    df = legs.copy().reset_index(drop=True)
```
- Test: `python3 -m py_compile research/freebuff_runs/fbq712_fbq704_c2_inclusive_boundary_point_mass_no_leg_filter_all_sports.py && echo OK`

## Bug 5: fbq836 `detail.head` on a str (`AttributeError`), already guarded in current file
- File: `research/freebuff_runs/fbq836_rt_parlay_right_tail_breakout_yes_legs_ticket_architecture_rfq_haircut.py:386-391`.
- Evidence: `logs/opencode_fbq836.log:73` shows `'str' object has no attribute 'head'`. The current code has an `isinstance(ev, tuple)` guard and `len(detail)>0` checks, so the traceback is from an earlier version of the script.
- Status: stale, no patch needed. Compile check passes. Not re-executed.
- Test: `python3 -m py_compile research/freebuff_runs/fbq836_rt_parlay_right_tail_breakout_yes_legs_ticket_architecture_rfq_haircut.py && echo OK`

## Not repo bugs (agent scratch code, no patch)
- `logs/opencode_fbq864.log`: `TypeError: open() missing required argument 'file'` and `KeyError: 'id'` come from ad-hoc heredoc scripts (for example `s=open().read()`), not from repo code.
- `logs/opencode_fbqd27r1.log`: `'list' object has no attribute 'items'` and `'NoneType' has no attribute 'keys'` come from reading `w1_d27_dominant_results.json`, where `variants` is a list, not a dict. Scratch readers should handle the list form.

## Files changed
- `research/bugs/local_bug_hunt_20261228.md` (new, this report)
- `research/freebuff_runs/__pycache__/*.pyc` (side effect of `py_compile` checks; cache only, no source edits)

No source files were patched. No live code, DBs, recorders, or secrets were touched.
