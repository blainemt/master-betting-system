# Local bug hunt 2026-12-22 (job: bug_hunt)

Scope: 4 log files from the job input (the input listed 4 files, so "top 5" is capped at 4 candidates).
Method: read-only. Log tails and source windows only. No DB opened, no live/protected code touched, no bets, no git writes.

## Input caveat (false-positive counts)
The `.log` files are JSONL agent transcripts, so "Traceback" hits are mostly quoted tool output and repeat the same error. Example: `opencode_cron.log` shows 3 hits that are one `OSError` quoted three times. Counts in the job input overstate distinct failures. Same issue as Bug 2 in `local_bug_hunt_20261218.md`.

## Bug 1 (real, ops, not code): disk nearly full, cron job fails with ENOSPC
- Log: `opencode_cron.log` -> `OSError: [Errno 28] No space left on device`, raised inside `opencode_cron.py:704` (`rc, info = func()`) and re-raised from `:270` / `:303` (`append_jsonl` to `research/issues/box_health_local.jsonl` and `research/data_guardian/freshness_local.jsonl`).
- Root cause: `/dev/vdb` mounted at `/workspace` is 95% used (113G of 125G, 6.4G available). Appends fail once the volume fills. The `:704` frame is only the generic job wrapper and is not the defect.
- Patch: none in code. Free space on the volume (ops decision; nothing was deleted here). Adding a free-space check before `append_jsonl` would only convert the crash into a skipped write.
- Test: `df -P /workspace/master-betting | tail -n 1` (expect Avail well above the 6.4G now shown).

## Bug 2 (already fixed in-session, stale traceback): FBQ-207 `json_clean` bool/int order
- Log: `opencode_fbq207.log` shows `KeyError`, `ValueError`, `NoneType.__format__` and `matmul` shape errors. Those came from earlier iterations. The final run in the transcript exits 0 with assertions OK (`NO EDGE`, 3 folds, 162 metric rows, 180 comparisons, 36 ROI tests).
- One real latent bug in that session: in `json_clean`, `isinstance(True, int)` is True, so `(np.integer, int)` ran before `(np.bool_, bool)` and turned booleans into `1`/`0`. The session moved the bool branch above the int branch.
- Current file: `research/freebuff_runs/fbq207_nhl_pp_toi_goalie_accuracy.py` (already applied before this job). Diff for reference:
```diff
--- a/research/freebuff_runs/fbq207_nhl_pp_toi_goalie_accuracy.py
+++ b/research/freebuff_runs/fbq207_nhl_pp_toi_goalie_accuracy.py
@@ -704,12 +704,12 @@
         return [json_clean(x) for x in obj]
     if isinstance(obj, (np.floating, float)):
         v = float(obj)
         return v if np.isfinite(v) else None
-    if isinstance(obj, (np.integer, int)):
-        return int(obj)
     if isinstance(obj, (np.bool_, bool)):
         return bool(obj)
+    if isinstance(obj, (np.integer, int)):
+        return int(obj)
     return obj
```
- Test: `python3 -c "import json; j=json.load(open('research/freebuff_runs/fbq207_nhl_pp_toi_goalie_accuracy.json')); print(j['verdict']['edge'], j['verdict']['deployable_fix'])"` (expect `False False`, JSON booleans, not `0 0`).

## Bug 3 (stale): XRES-013 `KeyError: 'n_sign_flip_dollar_cap'` at `xres013_liquidity_weighted_edge_reversal.py:534`
- The current `verdict` dict (lines 524-533) defines `n_sign_flip_dollar_cap` at line 530, so the logged KeyError predates the current code. No patch.
- Test: `python3 -c "import ast,sys; ast.parse(open(sys.argv[1]).read())" research/freebuff_runs/xres013_liquidity_weighted_edge_reversal.py` (syntax check, no writes).

## Bug 4 (unverified): XRES-013 `KeyError: 'taker_win'` and `'<' not supported between float and str`
- `load_ess001` (lines 109-125) requests `taker_win` in its column list, so a KeyError there is unlikely in the current code. The `KeyError` is likely from another consumer of ESS-001 rows (`row['taker_win']` near line 311, built by a different loader). Not reproduced; the exact source line was not confirmed within this job's budget.
- The `'<' float vs str` TypeError (with `.dt accessor` AttributeError at line 121) points to a mixed-type `date`/`close_date` column in `ess001_trades.parquet`. Not reproduced.
- Patch: none (root cause not confirmed). Suggested next step: `pd.read_parquet(..., columns=['date','close_date','trade_ts','taker_win'])` and dtype check, read-only.
- Test: `python3 -c "import pandas as pd; print(pd.read_parquet('<BASE>/ess001_trades.parquet', columns=['taker_win']).dtypes)"` (path per `BASE` in the script; read-only).

## Bug 5 (unverified): FBQ-210 `ValueError: fs_nba_base.parquet missing required columns: ['abs_spread', 'rate_proxy']`
- `fbq210_distributional_quantile_gbdt.py:265-267` defines `derived = {"rate_proxy","abs_spread"}` and excludes them from the required list. The base-panel loader that raises for `fs_nba_base.parquet` was not located in this job, so the fault is not pinned. The derivation itself is at lines 274-275 (for another panel) and 660-662 (forward panel, after the `require_columns` call at line 642).
- Patch: none. A diff without a reproduced failure would be guesswork.
- Test: `python3 -c "import ast,sys; ast.parse(open(sys.argv[1]).read())" research/freebuff_runs/fbq210_distributional_quantile_gbdt.py` (syntax only); full reproduction needs the NBA base panel, which is out of this job's read budget.

## Files changed
- `research/bugs/local_bug_hunt_20261222.md` (this report, new file).

No other file was changed by this job. Pre-existing observation, not touched: `git status` shows many deleted files under `data/_guardian_injury_archive/` from before this run.
