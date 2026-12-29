Repo: /workspace/master-betting (git). Local commits only — NEVER push. Never print secrets. No Kalshi orders. No Odds API.

GOAL: With ladders now fresh (kalshi_ladder_snapshot max ~today), revalidate/rebuild Alt50 + daily lists + unders so verified>0 when quotes match, and harden the rebuild so the 5-minute "missing ticker" stale path doesn't wipe a good board (8ec25b7 started this — finish).

Context:
- scripts/rebuild_freezes (or similar from wave3), alt50.py, daily_top50.py, unders_list.py, scripts/freeze_status.py, scripts/kalshi_refresh_loop.sh already calls rebuild.
- Today's alt50:all v3 has n=50 with kalshi_ticker populated; an earlier rebuild had verified=0 / missing ticker due to 5-min window.
- Avoid editing app.py heavily (worker A owns perf). Prefer alt50/daily_top50/unders/rebuild scripts/tests.

Tasks:
1. After confirming ladder freshness via freeze_status, run bounded rebuild so Alt50 verification uses current ladders. Prefer retaining prior good freeze if revalidation would zero it incorrectly.
2. Unders list: rebuild for today/tomorrow; if still empty, empty-state must cite qualification rule + zero candidates reason.
3. Tests for retain-on-stale and ticker match. Commit. Print freeze_status + sample verified counts. DONE summary.
