Repo: /workspace/master-betting (git). Local commits only — NEVER push. Never print secrets. No Kalshi orders. No Odds API.

GOAL: Bring /picks under ~2.0s warm and keep payload reasonable. After wave4 + app restart: /picks ~2.93s / 471KB; tickets ~2.70s. Target warm /picks < 2.0s and tickets < 2.5s without dropping required UI markers tests assert.

Context: d1fb5a3 added caches; docs/view-performance.md. Profile remaining hotspots in app_picks.py / picks.py / edge_log enrich. Prefer deeper cache, defer heavy ticket optimize until tickets=1 with size set, limit candidate rows rendered.

Tasks: profile, optimize, focused tests, report before/after curl timings after noting app may need restart (print instructions; you may restart app.py only). Commit. DONE.
