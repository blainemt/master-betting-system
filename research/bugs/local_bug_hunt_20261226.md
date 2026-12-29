# Local bug hunt — 2026-12-26

Scope: top 5 entries from the scheduled `bug_hunt` list (the 6th entry, `01_FBQ-676_decomp_nfl_rush_rec_y.log`, was out of scope).

## Summary

| # | Log | Count | Real Python traceback? | Result |
|---|-----|-------|------------------------|--------|
| 1 | `research/freebuff_runs/logs/fbq665_run_final3.log` | 1 | Yes | **Bug 1 — fixed** (patch applied) |
| 2 | `research/freebuff_runs/logs/opencode_fbq684.log` | 2 | No | False positive, no patch |
| 3 | `research/freebuff_runs/logs/cron_bug_hunt.oc.log` | 1 | No | False positive, no patch |
| 4 | `research/freebuff_runs/logs/02_FBQ-681_anytime_valid_multi_a.log` | 1 | No | False positive, no patch |
| 5 | `research/freebuff_runs/logs/01_FBQ-687_nba_f3_live_q3_over_c.log` | 1 | No | False positive, no patch |

The counts in the list came from text matches of the word "Traceback". In the opencode session logs (JSON event streams and agent narration), that word appears inside agent text and tool-call payloads, not as Python stack traces. A check for `^Traceback (most recent` or `^  File "/` returned 0 for logs 2–5.

## Bug 1 — `AttributeError: 'NoneType' object has no attribute 'loc'` (fbq665)

File: `research/freebuff_runs/fbq665_hawkes_ladder_lag.py`, `main()`.

Traceback (from the log):
```
File ".../fbq665_hawkes_ladder_lag.py", line 2526, in <module>
File ".../fbq665_hawkes_ladder_lag.py", line 2467, in main
    topdec_ladder_snapshots=int(dlad.loc[dlad["hw_topdec"], "ladder_id"].nunique()),
AttributeError: 'NoneType' object has no attribute 'loc'
```

Root cause: before the F1/F2 historical steam-lag step, `main()` releases large frames for memory (`df = None`, `dlad = None`, around line 2440). Later, when building `hawkes_res` (line 2467), the code still reads `dlad`, which is now `None`. The crash happens after the expensive arms have already run, so the whole run is lost.

Fix: compute the count before the frames are released and reuse the value.

Patch (unified diff):
```diff
--- a/research/freebuff_runs/fbq665_hawkes_ladder_lag.py
+++ b/research/freebuff_runs/fbq665_hawkes_ladder_lag.py
@@ -2440,6 +2440,7 @@
-    df = None
-    dlad = None
+    topdec_n = int(dlad.loc[dlad["hw_topdec"], "ladder_id"].nunique())
+    df = None
+    dlad = None
     pre = None
@@ -2467 +2468 @@
-        topdec_ladder_snapshots=int(dlad.loc[dlad["hw_topdec"], "ladder_id"].nunique()),
+        topdec_ladder_snapshots=topdec_n,
```
(Hunk line numbers are approximate; the edit was applied in place. Diff format is illustrative.)

Test (syntax check; the full run takes about 1000 s):
```
cd /workspace/master-betting/research/freebuff_runs && python3 -m py_compile fbq665_hawkes_ladder_lag.py && grep -n "topdec_n" fbq665_hawkes_ladder_lag.py
```

Note: the full script was not re-run, so the runtime fix is unverified. A full re-run is needed to confirm.

## Bugs 2–5 — no code defect

- `opencode_fbq684.log`: the "Traceback" matches are in session narration and tool payloads. No code change.
- `cron_bug_hunt.oc.log`: same as above, and the earlier scan output is quoted in its own transcript. No code change.
- `02_FBQ-681_anytime_valid_multi_a.log`: no Python traceback lines. No code change.
- `01_FBQ-687_nba_f3_live_q3_over_c.log`: the one mention is agent narration about a piped-command `KeyError` that was later re-run. The re-run passed (`RC=0`, `"result": "PASS"`, no failures). No code change.

Test for these (confirms the zero-traceback result):
```
cd /workspace/master-betting/research/freebuff_runs/logs && grep -cE '^Traceback \(most recent|^  File "/' opencode_fbq684.log 02_FBQ-681_anytime_valid_multi_a.log 01_FBQ-687_nba_f3_live_q3_over_c.log cron_bug_hunt.oc.log
```

## Files changed

1. `research/freebuff_runs/fbq665_hawkes_ladder_lag.py` (patch above)
2. `research/bugs/local_bug_hunt_20261226.md` (this report)

Side effect: `py_compile` may have written a `__pycache__` entry for `fbq665_hawkes_ladder_lag`. A glob `rm` of `__pycache__/fbq665_hawkes_ladder_lag*.pyc` was also run to clean it up. That glob could have matched a pre-existing cache file, which is generated output and safe to regenerate.

Not touched: live, recorder, or protected code; the sqlite DBs; live models; other agents' processes. The unrelated `git status` deletions under `data/_guardian_injury_archive/` were left as they were.
