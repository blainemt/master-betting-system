Repo: /workspace/master-betting (git). Local commits only — NEVER push. Never print secrets. No Kalshi orders. No Odds API.

GOAL: Final product-complete polish after waves 3–5.

1. Restart app via ensure_running (should now restart wedged PIDs). Verify routes: / /picks /games /status /calibration /paper /unders /top50?list=alt50 /picks?tickets=1&book=Dabble&mode=hedge&size=16 all 200. Record timings.
2. Confirm Alt50 UI shows n=50 (not empty) after retain/restore.
3. Run scripts/smoke_app.sh if present; fix only clear breakages.
4. Fix nhl runtime 'awayTeam' KeyError if it appears in refresh logs and is a one-line guard (don't deep-rewrite NHL).
5. Update docs/RUNBOOK.md with: never rebuild during active Kalshi backoff; how to restore; /status.
6. Commit any fixes. DONE with route timing table + Alt50 n.
Avoid rewriting retain logic if worker A owns it — coordinate.
