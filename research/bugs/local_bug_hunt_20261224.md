# Local bug hunt, 2026-12-24

Scope: `research/freebuff_runs/logs/opencode_fbq401.log`, `opencode_fbq402.log` (job list: 2 + 2 tracebacks in last 24h). Logs are opencode JSON event streams, so most "Error" hits are echoed tool text. Real Python tracebacks were extracted by searching for the literal `Traceback (most recent call last)` and reading the final frames.

Read-only throughout. No bets, no trading APIs, no git operations, no DB writes, no protected/live code touched.

## Summary

Of the distinct tracebacks found, only one bug is still live in current code. The rest were fixed in the source after the log was written, or the offending file no longer exists.

| # | Source | Error | Status now |
|---|--------|-------|-----------|
| 1 | `/tmp/opencode/shadow_sim2.py:17-19` | `sqlite3.OperationalError: no such column: r.result` | **LIVE** (dead SQL query left in script) |
| 2 | `fbq401_nba_..._out_shocks.py:508` | `KeyError: 'dnp'` in `build_defender_out_flags` | Fixed (guard `if 'dnp' in d.columns` present) |
| 3 | `fbq401_fast.py:145` | `AttributeError: 'int' object has no attribute 'fillna'` | Fixed (`pd.Series(0, index=...)` fallback present) |
| 4 | `fbq402_nhl_..._no_stacks.py:64,131,202` | `u` column holds arrays: `to_numpy` / `row['u']` / `u[0]` failures | Fixed (`arr_2d(...)`, `np.asarray(row['u'])`, `_scalar(...)` present) |
| 5 | `fbq401_nba_..._out_shocks.py:515-517` (old `rmean` helper) | `KeyError: 'Columns not found: 0.0, 0.03125, ...'` | Stale: `rmean` no longer exists in the file |

Also stale, file gone: `_fbq402_scratch.py` and `_fbq402_stage2.py` (NameError `log`, KeyError `name`/`opp`) were removed from `research/freebuff_runs/`.

## Bug 1 (live): dead SQL in shadow_sim2.py

Root cause: the query at lines 17-19 references `r.result`, but the only join is `LEFT JOIN (SELECT 'x' AS dummy) r ON 1=0`, which has no `result` column. The script crashes before it reaches its pandas section (line 21+). The query's result is never used; the actual logic at lines 21-45 already computes the same thing in pandas.

Minimal patch (remove the dead query):

```diff
--- a//tmp/opencode/shadow_sim2.py
+++ b//tmp/opencode/shadow_sim2.py
@@ -15,6 +15,2 @@
 for r in cur.fetchall(): print(' ', r)
-# 2) E[y | ask_crosses_bid_pretip]
-cur.execute("""SELECT CASE WHEN k.yes_ask > k.no_bid THEN 1 ELSE 0 END AS f, COUNT(*), 
-   SUM(CASE WHEN r.result='yes' THEN 1 ELSE 0 END) FROM kalshi_quotes k JOIN meta_ticker m ON k.tid=m.tid
-   LEFT JOIN (SELECT 'x' AS dummy) r ON 1=0""")
 # do it in pandas instead
```

Test: `python3 -m py_compile /tmp/opencode/shadow_sim2.py && ! grep -q "r.result" /tmp/opencode/shadow_sim2.py && echo OK`

Not applied: the file is in `/tmp/opencode/`, outside `research/`. Apply the diff manually if wanted.

## Bug 2 (fixed): KeyError 'dnp' in NBA defender flags

Root cause: `build_defender_out_flags` indexed `d['dnp']` when the input frame lacked that column.

Current code (fbq401_nba_..._out_shocks.py:508-511) already guards it with `if 'dnp' in d.columns: ... else: d = d[d['min']>0]`.

Patch: none needed.

Test: `python3 -m py_compile research/freebuff_runs/fbq401_nba_tactical_interactions_opening_line_clv_and_defender_out_shocks.py`

## Bug 3 (fixed): int.fillna in fbq401_fast.py

Root cause: `d3.get('dnp', 0)` returned a bare int when the column was absent, so `pd.to_numeric(...).fillna(0)` failed.

Current code (fbq401_fast.py:145) uses `pd.Series(0, index=d3.index)` as the fallback.

Patch: none needed.

Test: `python3 -m py_compile research/freebuff_runs/fbq401_fast.py`

## Bug 4 (fixed): NHL copula per-row arrays

Root cause: the `u` column stores a 1-D array per row. `train['u'].to_numpy(dtype=float)`, `row['u'].to_numpy(...)` and `u[0]` on the scalar-expected path all failed on that shape.

Current code uses `arr_2d(train['u'])` (line 73), `np.asarray(row['u'], dtype=float)` (line 144), and `_scalar(...)` for the predictions.

Patch: none needed.

Test: `python3 -m py_compile research/freebuff_runs/fbq402_nhl_shutout_low_event_asymmetric_clayton_gumbel_copula_no_stacks.py`

## Bug 5 (stale): rmean helper KeyError

Root cause (from traceback): `rmean` was called with an array of values instead of a column name, so `g[col]` got a list of floats.

The helper no longer exists in the current file, so there is nothing to patch. If it reappears, pass the column name, not the values.

## Changed files

None. Only this report was written: `research/bugs/local_bug_hunt_20261224.md`.
