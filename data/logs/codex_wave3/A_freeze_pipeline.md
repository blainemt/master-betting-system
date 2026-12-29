Repo: /workspace/master-betting (git). Local commits only — NEVER push. Never print secrets (no KALSHI_* / ODDS_API_KEY values). Never place/accept/cancel Kalshi orders. Prefer free ESPN CDN/site.api; Kalshi refresh ONLY via existing recorder.kalshi_refresh / kalshi_alt paths. Respect http_backoff. Keep Odds API above 10k floor — do not spend Odds API credits (no props pulls).

GOAL: Restore daily list / Alt 50 freezes so today+forward produce real rows. Root cause (verify): data/snapshots.db kalshi_ladder_snapshot max fetched_at ~2026-10-22; Alt50 for 2026-10-28 shows candidates=0. kalshi_refresh_loop is NOT running (only app.py + recorder.run --loop). Freezes after Oct 22 stalled.

Context:
- scripts/kalshi_refresh_loop.sh → python3 -m recorder.kalshi_refresh every 15m while today_games() has future starts.
- recorder/kalshi_refresh.py writes ladder snapshots; respects http_backoff.
- daily_top50.py freeze(); alt50.py; top_lists.py; pregame_freeze.py; unders_list.py.
- Predictions exist: data/predictions/nba_2026-10-28.json, nba_2026-10-29.json, nhl_*, nfl_*.
- App on :8787.

Tasks:
1. Diagnose precisely why ladder refresh stopped (backoff row? loop not supervised? today_games filter? lock?). Document in docs/FREEZE_PIPELINE.md (how to run freeze/grade/refresh).
2. Fix the pipeline so a single manual refresh + freeze can populate today's lists when Kalshi allows. Wire kalshi_refresh_loop into scripts/ensure_running.sh (or supervisor) without fighting recorder locks. Do not delete backoff rows unless expired; if stuck forever with a past blocked_until, clear only that stale row with a logged reason.
3. Run ONE kalshi refresh (budget-limited) if not in backoff; then rebuild Alt50 + daily top lists + unders for 2026-10-28 (and 10-29 if predictions exist). If Kalshi rate-limits, leave a clear empty-state explaining backoff ETA and make the rebuild command idempotent for later.
4. Add readiness check script scripts/freeze_status.py (or extend scripts/pregame_freeze_check.py): ladder freshness, prediction files, last list_snapshots per tag, backoff status — offline-safe.
5. Focused pytest for any new logic (mock/fixture, no live network in pytest). Curl :8787/top50 and related list pages → 200.
6. Do NOT touch: research/live_snipe/* (B), research/model_shrink/* or picks.py history fields (C), NFL pending grading (D), major nav redesign (E — freeze docs OK).
7. Commit after coherent chunks. Print commit hashes, ladder max fetched_at before/after, list_snapshots new rows, HTTP checks. End with a one-line DONE summary.
