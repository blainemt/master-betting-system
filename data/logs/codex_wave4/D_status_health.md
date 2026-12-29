Repo: /workspace/master-betting (git). Local commits only — NEVER push. Never print secrets. No Kalshi orders. No Odds API.

GOAL: Add an operator Health/Status surface so Blaine can see at a glance: app up, recorder, kalshi refresh/backoff, ladder age, last list freezes, Odds API remaining (from meta, no spend), pending pick counts, model registry version.

Context:
- scripts/freeze_status.py JSON exists; docs/RUNBOOK.md, docs/FREEZE_PIPELINE.md; ensure_running.sh.
- Prefer new ui_status.py + /status route; link from More nav and RUNBOOK. Minimize fights with A on app.py (small route + nav entry only).
- Classify weird MLB pending 2026-10-29 if season over: report only in research/grading/ or status notes — don't mass-void without rules.

Tasks:
1. /status page rendering freeze_status + process liveness (pid files / port check) + registry current + pending counts by league/date (cheap SQL).
2. Nav More link. Empty/error safe if a db locked.
3. tests/test_status_page.py offline. Commit. Curl /status 200. DONE.
