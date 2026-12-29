Repo: /workspace/master-betting (git). Local commits only — NEVER push. Never print secrets. No Kalshi orders. No Odds API spend during this task (no refresh required for the unit fix).

CRITICAL BUG: scripts/rebuild_freezes.py retain_frozen() returns False when readiness['backoff_active'] is True, so offline rebuilds during Kalshi backoff FREEZE empty Alt50 boards and wipe the good board from the UI (latest version wins). Observed: v4 n=50 → v5 n=0 while backoff until 10:39 AM PT. A one-shot DB restore may already have written a newer n=50 version — keep that; still fix the code.

Fix retain_frozen so:
- For kind==alt50, if new data has 0 rows AND (backoff_active OR dropped only in {missing ticker, verification unavailable} OR ladder age>300/None), RETAIN prior n>0 snapshot (do not call freeze with empty rows).
- Never invent rows; retention only.
- Add/extend pytest covering: empty+backoff → retain; empty+missing ticker → retain; non-empty → freeze new; non-alt50 unchanged.
- Optionally make list loaders prefer latest n>0 when the newest version is empty and flagged capture-unavailable (defense in depth) — only if cheap and tested.
- Skip rebuild while backoff_active in kalshi_refresh_loop / rebuild_freezes main (log skip) so we don't even attempt empty freezes.
- Commit. Print test results. DONE.
