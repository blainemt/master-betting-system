Repo: /workspace/master-betting (git). Local commits only — NEVER push. Never print secrets. No Kalshi orders. No Odds API spend. Free ESPN CDN/site.api only if a live demo fetch is needed; pytest must be offline.

GOAL: Wire live in-game stats deeply into the Games / live pick UI so Blaine can decide on live legs with Model %, rule failures, and game-state risk visible.

Already shipped (extend, don't rewrite):
- research/live_snipe/live_state.py: score, clock, lead, pace, fouls, minutes, blowout/garbage flags; estimate_live_prop().
- freshness.py recomputes props on rescan.
- app.py ~1079 already has a basic live panel on games.

Tasks:
1. Deepen /games (and any live pick detail): for in-progress NBA (NHL/NFL if cheap from same ESPN payload), show per-game card with score, period/clock, lead, pace vs normal, blowout/garbage chips, on-floor/starters when available, top player mins/fouls, injury notes only from already-cached sources.
2. When showing candidate live legs / slip context: show Model % (live recompute), Kalshi ask if cached, gap, and explicit parlay_rules.admit failure reasons (89%, 90¢, 15-pt gap, fouls, blowout, starters, ≤1/player, ≤2/game, joint/EV). Make failures scannable (badges).
3. Keep dark theme helpers in app.py consistent. Don't break / /picks /top50 /unders /lab /gaps /ledger /cappers.
4. Offline unit tests with fixtures for rendering helpers / rule-failure chips. Optional --live flag script.
5. File ownership: prefer app.py games section, research/live_snipe/*, new ui_games.py if splitting helps, tests/test_live_*. Avoid daily_top50/alt50 freeze pipeline (A), model_shrink/picks history (C), dabble_payouts NFL pending (D), ensure_running/docs polish beyond live docs (E).
6. Commit, pytest focused, curl /games 200, print hashes. End with DONE summary.
