# Local bug hunt 2026-12-23 (job: bug_hunt)

Scope: the 3 log files in the job input (the input listed 3 candidates, so "top 5" is capped at 3).
Method: read-only. Log greps and disk check only. No DB opened, no live/protected code touched, no bets, no git writes, no secrets read.

## Result: no bugs in the last 24h that need a code patch

The "Traceback" hits are not live Python tracebacks from the last 24h:

| File | Hits | Actual status |
|---|---|---|
| `research/freebuff_runs/logs/opencode_cron.log` | 3 | `OSError: [Errno 28] No space left on device` from 2026-12-18 and 2026-12-21, outside the 24h window. Same error as the 2026-12-22 report (Bug 1). |
| `research/freebuff_runs/logs/opencode_gh015.log` | 2 | JSONL agent transcript. "Traceback" appears only inside quoted tool output. Not a runtime failure. |
| `research/freebuff_runs/logs/cron_bug_hunt.oc.log` | 2 | JSONL agent transcript of earlier bug_hunt runs. Quoted text only. |

Other 24h signals in `opencode_cron.log` (2026-12-22 to 2026-12-23), checked for `rc!=0`:
- `game_lines_capture rc=2` on 2026-12-22 10:00 and 16:00: argparse usage error. Not seen in the last 24h window of the current log, so treated as stale.
- `compliance_audit` >5MB committed-file ALERTs (`research/forward_tracker/log.jsonl`, `research/ncaab/creative_angles/phys_features.parquet`). Policy finding, not a bug.

## Disk check (current)
- `/workspace` (`/dev/vdb`): 57% used, 52G available. The 95% / 6.4G condition from 2026-12-22 is no longer present, so the ENOSPC cause of the old cron failures has cleared.

## Bugs

No bug in this window has a root cause that needs a code change. No patch is proposed.

- Test (disk still healthy): `df -P /workspace/master-betting | tail -n 1`
- Test (no real tracebacks in the 24h window): `grep -E "^2026-12-2[23] .*Traceback" research/freebuff_runs/logs/opencode_cron.log | wc -l` (expect 0)

## Files changed
None.
