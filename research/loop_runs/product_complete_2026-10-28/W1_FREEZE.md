# Worker 1 — Freeze pipeline + history_n (OWN files only)

Work in /workspace/master-betting. Python 3 stdlib preferred; existing numpy/pandas OK. Local commits only — never push, never place/accept/cancel Kalshi orders, never print secrets, never evade DraftKings 403, keep Odds API above 10k remaining (prefer zero Odds API spend; use cached quotes / Kalshi recorder only).

## Exclusive edit scope (do not touch other workers' files)
YOU MAY EDIT: alt50.py, unders_list.py, unders_tracking.py, daily_top50.py, top_lists.py, pregame_freeze.py, scripts/rebuild_freezes.py, scripts/freeze_status.py, scripts/pregame_freeze_check.py, scripts/kalshi_refresh_loop.sh, scripts/ensure_running.sh, models/history_metadata.py, edge_log.py (only history_n/rookie snapshot wiring), docs/FREEZE_PIPELINE.md, docs/RUNBOOK.md (freeze sections only), tests/test_*freeze*.py, tests/test_alt50*.py, tests/test_unders*.py, tests/test_history*.py, research/loop_runs/product_complete_2026-10-28/W1_SUMMARY.md

DO NOT EDIT: app.py, app_picks.py, ui_*.py, picks_view.py, dabble_payouts.py, research/live_snipe/*, ui_games.py, paper_leads.py, ui_evidence.py

## Already done (do not redo)
Kalshi refresh loop supervised; offline rebuild_freezes; Alt50 retain-on-stale; unders empty reasons; SAC@LAC mapping; parlay_rules 89%/90¢/15pt gap; history_metadata.py exists but Alt50/list freeze rows still LACK history_n/rookie fields (verify with latest list:alt50:all rows_json).

## Goals
1. Wire models.history_metadata into EVERY freeze path that publishes pick_log / list_snapshots / Alt50 rows so new freezes include history_n, sample_size, rookie (None unless explicitly known), history_status, history_source. Never invent rookie=True from low n. Cover Alt50, All100, Props50, Unders, pregame_freeze.
2. Keep sport-subset Alt50 from wiping a good ALL board; markdown under data/lists/ must match latest non-empty snapshot (or clearly say empty + reason). Fix any md/db desync for alt50_*_2026-10-28.md.
3. After Kalshi backoff clears (see /status or freeze_status), if needed run `SCHEDULER=0 python3 -m recorder.kalshi_refresh --budget 60` then `SCHEDULER=0 python3 -m scripts.rebuild_freezes --date 2026-10-28 --date 2026-10-29`. Do not delete backoff rows. Do not spam Kalshi.
4. Unders: if candidates are wrongly labeled "not an under in a qualifying market" while assists/threes qualify, fix classification — but do NOT relax qualification gates to fabricate rows.
5. Props50: honest empty state when Dabble quotes missing; document how to populate; no invented quotes.
6. Tests for history fields on freeze snapshots + retention behavior. Run focused unittest for your files.
7. Commit per logical chunk with clear messages. Write W1_SUMMARY.md: what changed, freeze counts for 10-28/10-29, remaining blockers.

Done when: new freezes can carry history_n; rebuild path documented and healthy; focused tests pass; summary written.
