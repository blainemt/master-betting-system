# Local bug hunt, 2026-12-27

Scope: tracebacks in the two named logs. Read-only review. No live, protected, or DB files touched.

## Intake notes (mismatches with the job brief)

- Brief said gh026 = 4 tracebacks, xreslive = 2. Actual counts in the logs: gh026 = 10 `Traceback (most recent call` blocks, xreslive = 9.
- Only 2 files were named, so "top 5" is drawn from the error types inside those 2 logs.
- Line numbers in the logs do not match current files. Example: the log's `step1_build.py:123 in _row` is now `inv[e].add(e)`. Several failures were fixed later in the same log session, so the logs are stale.
- Two scripts named in the tracebacks are gone from disk: `gh026_dev.py`, `gh026_metrics.py`, and `gh026_stageA.py`.

## Top 5

### 1. `gh026_pbp_monte_carlo.py` boot: `IndexError: only integers, slices...` (sample_indices)
- Root cause: `sample_indices` indexed a numpy array with a Python list, so the bootstrap crashed. The log shows it was fixed later in the session.
- Status: FIXED in the current file. `sample_indices` now builds `np.array` cluster index lists.
- Test: `cd research/freebuff_runs && timeout 300 python3 -c "import numpy as np;src=open('gh026_pbp_monte_carlo.py').read().replace('if __name__ == \"__main__\":','if False:');ns={};exec(src,ns);df=ns['calibrate'](ns['load_legs']());rows=ns['make_rows'](df);ns['boot_stats'](rows,'J_ind','brier',B=20);print('ok')"`

### 2. `gh026_pbp_monte_carlo.py` boot: runs time out (rc=124)
- Root cause: `boot_stats` calls `sample_indices` B times (B ≥ 1000). Each call rebuilds `idx_lists` with an O(N·G) comprehension over all rows. The log shows repeated `rc=124` runs.
- Patch (research script, not applied):

```diff
--- a/research/freebuff_runs/gh026_pbp_monte_carlo.py
+++ b/research/freebuff_runs/gh026_pbp_monte_carlo.py
@@ def sample_indices(rows, rng, n):
-def sample_indices(rows, rng, n):
-    """Cluster bootstrap sample of n row indices: pick n cluster slots with replacement,
-    then one random row per slot."""
-    gids = sorted(set(r["gid"] for r in rows))
-    idx_lists = {g: np.array([i for i, r in enumerate(rows) if r["gid"] == g]) for g in gids}
+def cluster_index(rows):
+    gids = sorted(set(r["gid"] for r in rows))
+    return gids, {g: np.array([i for i, r in enumerate(rows) if r["gid"] == g]) for g in gids}
+
+def sample_indices(rows, rng, n, cache=None):
+    """Cluster bootstrap sample of n row indices: pick n cluster slots with replacement,
+    then one random row per slot."""
+    gids, idx_lists = cache if cache is not None else cluster_index(rows)
     c = rng.integers(0, len(gids), n)
@@ def boot_stats(rows, model, kind, B=B_BOOT, seed=1):
     rng = np.random.default_rng(seed)
     draws = np.empty(B)
+    cache = cluster_index(rows)
     for b in range(B):
-        idx = sample_indices(rows, rng, n)
+        idx = sample_indices(rows, rng, n, cache)
         draws[b] = v[idx].mean()
```

- Test: `cd research/freebuff_runs && timeout 300 python3 -c "import time;src=open('gh026_pbp_monte_carlo.py').read().replace('if __name__ == \"__main__\":','if False:');ns={};exec(src,ns);df=ns['calibrate'](ns['load_legs']());rows=ns['add_model_js'](ns['make_rows'](df),df,-0.4);t=time.time();ns['boot_stats'](rows,'J_ind','brier',B=50);print(round(time.time()-t,2))"`

### 3. `gh026_metrics.py`: `KeyError: 'brier'` (nested dict overwrite)
- Root cause: `res["full"][m] = {kind: ci}` inside the loop replaced the dict on each kind, so only the last kind survived. Later code reads `["brier"]`.
- Status: fixed in the log session. The file is not on disk, so no patch is needed here. Pattern to avoid: initialise `res[m] = {}`, then assign `res[m][kind] = ci`.

### 4. `xres2136_work/step1_build.py:468`: tz-naive vs tz-aware comparison (latent)
- Root cause: `pd.Timestamp(mt["commence"]).tz_convert("UTC")` raises if `commence` is naive. The log shows "Cannot subtract tz-naive and tz-aware" (2x). Line 405 uses `utc=True`, so the naive case comes from `mt["commence"]`.
- Patch (research script, not applied):

```diff
--- a/research/freebuff_runs/xres2136_work/step1_build.py
+++ b/research/freebuff_runs/xres2136_work/step1_build.py
@@ match loop
-        commence = pd.Timestamp(mt["commence"]).tz_convert("UTC")
+        commence = pd.Timestamp(mt["commence"])
+        commence = commence.tz_localize("UTC") if commence.tzinfo is None else commence.tz_convert("UTC")
```

- Test: `cd research/freebuff_runs/xres2136_work && python3 -m py_compile step1_build.py && python3 -c "import pandas as pd;t=pd.Timestamp('2026-12-17 19:00');t=t.tz_localize('UTC') if t.tzinfo is None else t.tz_convert('UTC');print(t)"`

### 5. `xres2136_work/step1_build.py:123` `_row`: candles silently dropped (unverified)
- Symptom: the log shows `'list' object has no attribute 'get'` (4x). `_row` catches `AttributeError` and returns `None`, so candles are dropped without any trace.
- Root cause: NOT CONFIRMED. The shape of `yes_bid` / `yes_ask` in the candle JSON was not checked. Adding a guessed fix would be unsafe.
- Next step: count `_row` drops by exception type on one real `.json.gz` sample, then decide the handling.

## Other log errors, not triaged (stale or unverified)
- `pyarrow.lib.Table has no attribute game_id`, `No module named rpy2`, `unmatched ')'`, `scipy multivariate_t_gen kwargs`, `Series truth value ambiguous`, `ambiguous column name: sport`. Source files are missing or the code has changed.
- `utf-8 codec can't decode 0x8b`: a gzip file was opened as plain text. Not reproduced in the current step1 code (`parse_candles` uses `gzip.open` for `.gz`).

## Files changed
- `research/bugs/local_bug_hunt_20261227.md` (this report, new)

No code files were modified. Patches above are proposals only.
