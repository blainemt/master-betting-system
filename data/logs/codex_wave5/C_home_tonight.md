Repo: /workspace/master-betting (git). Local commits only — NEVER push. Never print secrets. No Kalshi orders. No Odds API.

GOAL: Home page becomes the daily cockpit: tonight's slate, link to frozen Alt50/Top100 counts, unders status, health chip linking /status, and clear CTA when freezes are stale (from freeze_status reason/next_action) — without slowing home past ~1.5s.

Context: ui_home.py, scripts/freeze_status.py, /status. Cheap SQL/JSON only; 60s cache OK.

Tasks:
1. Add a "Today's boards" card: Alt50 n/version, Top100 nba/nhl n, Unders n or empty reason, ladder age / backoff chip, link to /top50?list=alt50, /unders, /status.
2. Keep PAPER labels. Tests for empty + populated fixtures.
3. Commit. Curl / → 200 <1.5s. DONE.
Avoid ensure_running and heavy picks path edits.
