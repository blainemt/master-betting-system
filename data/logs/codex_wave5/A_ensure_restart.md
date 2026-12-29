Repo: /workspace/master-betting (git). Local commits only — NEVER push. Never print secrets. No Kalshi orders. No Odds API.

GOAL: Fix scripts/ensure_running.sh so a wedged app (PID alive but HTTP healthcheck fails on :8787) is restarted safely. Today it logs "App HTTP healthcheck failed; recorded PID is alive. Leaving it for operator inspection." which left Blaine on stale code for a long time.

Tasks:
1. If HTTP to 127.0.0.1:8787 fails for N consecutive checks (e.g. 2) while pidfile PID is alive, SIGTERM the app pid, wait, then start a fresh app.py; never kill recorder or kalshi_refresh_loop.
2. Document in docs/RUNBOOK.md.
3. Small shell/python test or dry-runable check if feasible without killing production mid-test — prefer unit-testable helper.
4. Commit. DONE.
Avoid touching picks/games rendering (other workers).
