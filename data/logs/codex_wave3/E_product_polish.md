Repo: /workspace/master-betting (git). Local commits only — NEVER push. Never print secrets. No Kalshi orders. No Odds API spend. Don't fight other workers on freeze runners, live_snipe, model_shrink, or NFL grading files — if conflict, skip that file.

GOAL: End-to-end product polish so the app feels like a daily driver: nav completeness, empty states, server resilience, snapshot/recorder health, operator docs, calibration + paper/CLV surfaces that already half-exist.

Observations:
- Nav in app.py page(): home, picks, top50, gaps, tickets, games, lab, unders, cappers, ledger. /calibration and /paper 404 today but Lab/Home already embed calibration SVG and paper_leads/CLV fragments.
- scripts/ensure_running.sh starts app + recorder only (not kalshi loop — A may add that; if A already did, don't duplicate; if not, add carefully).
- App log showed sqlite database is locked on sched_log inserts — raise busy_timeout / retry like prior pick_settlement fix if still an issue.
- docs/PRODUCT_BRIEF.md, README.md, docs/ui/REDESIGN_SPEC.md.

Tasks:
1. Add first-class routes or clear redirects: /calibration (model reliability + 89% buckets + unders calib from existing scripts/data), /paper (paper_leads + CLV scorecard). Reuse existing helpers; don't invent metrics.
2. Empty states: any list/page with 0 rows should say why (no freeze today / backoff / no eligible unders) with next action. Coordinate with A's freeze empty-state — don't regress.
3. ensure_running.sh: healthcheck app :8787, recorder, and kalshi_refresh_loop if A lands it; restart app if dead; never kill healthy processes. Fix sched_log lock if reproducible (busy_timeout).
4. docs/RUNBOOK.md: how to start app, freeze lists, grade picks, refresh Kalshi, read Unders/Alt50, what NOT to do (no push, no orders without Blaine yes). Link from README.
5. Nav: include Unders, Calibration, Paper where they fit without clutter (More menu OK). Curl all primary routes → 200.
6. Focused tests for new routes/handlers with SCHEDULER=0. Commit in chunks. Print hashes + route status table. End with DONE summary.
