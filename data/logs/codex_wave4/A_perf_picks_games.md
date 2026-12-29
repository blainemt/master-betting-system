Repo: /workspace/master-betting (git). Local commits only — NEVER push. Never print secrets. No Kalshi orders. No Odds API spend.

GOAL: Make /picks and /games fast enough for daily use. Measured now: /picks ~11.5s / 759KB HTML; /games ~6.8s / ~2MB HTML. Home is fine (~0.01s). Target: /picks p95 < 2.5s and /games < 2.5s on this box with SCHEDULER still running; payloads leaner.

Context:
- app.py routes; app_picks.py drives picks; ui_games.py + app.py games section; research/live_snipe/live_state used on games.
- Prefer caching (60–120s in-process keyed by cheap DB mtimes/max ids), pagination / lazy sections, deferring live ESPN fetches behind click or limiting to in-progress games only, avoiding N+1.
- Do NOT change model math, parlay_rules thresholds, or freeze writers. Preserve existing test string contracts where tests assert them.
- Other workers will touch tickets UI, status page, alt50 rebuild — minimize app.py surface; extract helpers if needed.

Tasks:
1. Profile briefly (stdlib) what's expensive on /picks and /games.
2. Implement caching and/or leaner rendering. Live panels: only for events currently in progress; don't embed full box for every game.
3. Focused tests that views still return expected markers; optional timing assertion soft (don't flake).
4. Curl before/after timings in the DONE summary. Commit locally. End with DONE.
