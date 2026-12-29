# research/offfeed_edges — betting on what the data feeds miss (started Nov 25 2026)
Paper only. Three ideas, one loop.
1. **Wind (W1).** Forecast wind for every outdoor NFL + college football game, saved with the time we got it. Windy games (≥10 mph) → paper bet the under on Kalshi totals: once ~1 day early (W1e) and once 2–3.5 h before kickoff (W1a). Stadium wind blockers (new Bills stadium ≈ ⅓ wind) handled in W1a2/W1e2. W1h = history check using archived forecasts (not hindsight wind).
2. **Scorekeepers (S1).** Some arenas hand out assists/blocks more freely. Index in data/arena_index.csv (team-adjusted, shrunk, validated on 2025-26). Applied to Kalshi assist/block ladders 0.4–2 h before tip; every rung logged for a log-loss test (S1L) plus picks that beat ask + fee (S1P).
3. **Shared-feed lag (N1).** When a starter is ruled OUT, check if teammates' Kalshi props haven't moved yet; paper-buy and measure the price 30 min later (N1b).
Files: PREREG.md (frozen rules), OFFFEED_CATALOG.md (ranked list of other off-feed sources), results/STATUS.md (auto every ~6 h), REPORT.md.
Loop: `offfeed_loop.sh` (every ~5 min; PID offfeed_loop.pid). Restart if dead: `cd research/offfeed_edges && setsid nohup ./offfeed_loop.sh >/dev/null 2>&1 < /dev/null &`.
Data: data/offfeed.db. Kalshi data comes from the public market API (read-only, no account, no orders); the recorder and snapshots.db are only read.
Firecrawl: collector `offfeed_edges` via fc_common (15,000-credit floor enforced on every call).
