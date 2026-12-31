# Local bug hunt, 2026-12-30 (scheduled job `bug_hunt`)

Scope: Python tracebacks in `research/freebuff_runs/logs/` from the last 24h. Top 5 by count: the 3-count log, the 2-count log, and three 1-count logs in listed order. All `*.db` access was read-only or absent. No live, recorder, or protected code touched.

Note: these logs are JSON/agent transcripts. Tracebacks are truncated ("Show N more lines"), so several root causes below are unconfirmed.

## 1. `opencode_fbq962.log` (3 tracebacks): ad-hoc inline queries used wrong column names

Status: CONFIRMED (inline commands, no repo file).

Root cause:
- `nhl_box_player_games.parquet` has `game_id`, not `gid`. Error: `AttributeError: 'DataFrame' object has no attribute 'gid'`.
- `box_pg.parquet` has `nk`, not `nn`. Error: `ArrowInvalid: No match for FieldRef.Name(nn)`.
- NHL box `player` values are abbreviated ("J. Norris"), so name+date joins to F3 full names give 0% match. Use `pid` or a normalized abbreviation for joins.

Minimal fix (inline query, not a file):
```diff
-nb.gid.nunique()
+nb.game_id.nunique()
-bb.gid.nunique()
+bb.game_id.nunique()
-columns=[..., "nn", ...]
+columns=[..., "nk", ...]
```
Test: `python3 -c "import pandas as pd; print(pd.read_parquet('research/runpod_gpu/batch19_build/data/nhl_box_player_games.parquet', columns=['game_id']).game_id.nunique())"`

## 2. `00_FBQ-DREAM-20261229-RFC1-joint.log` (2 tracebacks): KeyError on `k` during merge

Status: UNCONFIRMED. The log's final exception text is truncated and the agent's own notes disagree on which side of the merge is missing `k`.

Suspect: `dream_rfc_work/joint_gamescript_stage_inputs.py:55` sets `nba["k"] = nba["snap_key"]`. If `snap_key` is absent or the frame is empty, the merge at line 98 fails.

Test: `python3 -m py_compile research/freebuff_runs/dream_rfc_work/joint_gamescript_stage_inputs.py` and check that `snap_key` is produced upstream before line 55. No patch proposed until the full traceback is recovered.

## 3. `FBQ-FS-20261229-1749-0129_near_m.log` (1 traceback): failure in `rec()` in `write_report.py`

Status: UNCONFIRMED. The traceback ends at `write_report.py:81` (`d = row.to_dict() if hasattr(...) else dict(row)`), and the exception line is cut off.

Suspect: `r["model_records"]` contains an item that is neither a dict nor row-like, so `dict(row)` raises.

Test: `python3 -m py_compile research/freebuff_runs/fbq_fs_20261229_1749_0129_near_m_work/write_report.py`. Do not patch until the exception type is recovered from the full log.

## 4. `FBQ-964_feat_motivation_incentiv.log` (1 traceback): `.to_pandas()` on a pandas DataFrame

Status: CONFIRMED (inline command, no repo file).

Root cause: `pd.read_parquet(...)` already returns a pandas DataFrame. Calling `.to_pandas()` on it raises `AttributeError: 'DataFrame' object has no attribute 'to_pandas'`. `.to_pandas()` is a pyarrow `Table` method, so the code mixed `pyarrow` and `pandas` APIs.

Minimal fix (inline query):
```diff
-bx=pd.read_parquet('research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet',columns=['game_id','team','pid','player','date']).to_pandas()
+bx=pd.read_parquet('research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet',columns=['game_id','team','pid','player','date'])
```
Test: `python3 -c "import pandas as pd; print(pd.read_parquet('research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet', columns=['game_id','team','pid','player','date']).shape)"`

## 5. `FBQ-944_strat_high_floor_round_r.log` (1 traceback): tuple unpack mismatch, ALREADY FIXED

Status: RESOLVED IN SOURCE. The log predates the fix.

Root cause (historical): `portfolio_rows` stores `(arm, S, tdf)` at line 923, but the loop unpacked `for (arm, S), tdf in ...`, which raises `ValueError`.

Current state: `fbq944_strat_high_floor_round_robin_vs_protected_ladder.py:927` and `:982` both use `for arm, S, tdf in portfolio_rows:`. No patch needed.

Test: `python3 -m py_compile research/freebuff_runs/fbq944_strat_high_floor_round_robin_vs_protected_ladder.py && rg -n "for arm, S, tdf in portfolio_rows" research/freebuff_runs/fbq944_strat_high_floor_round_robin_vs_protected_ladder.py`

## Summary

- Confirmed root causes: 3 (items 1, 4, and the column-name and join issues inside item 1).
- Already fixed: 1 (item 5).
- Unconfirmed, needs full traceback: 2 (items 2, 3).
- Patches applied to repo files: none.

## Files changed

None. This report is the only file written.
