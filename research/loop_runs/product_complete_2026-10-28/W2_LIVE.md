# Worker 2 — Deep live Games UI + PBP (OWN files only)

Work in /workspace/master-betting. Local commits only; never push; never place Kalshi orders; no secrets; no DraftKings evasion; no Odds API spend.

## Exclusive edit scope
YOU MAY EDIT: ui_games.py, research/live_snipe/live_state.py, research/live_snipe/freshness.py, research/live_snipe/LIVE_STATE.md, research/live_snipe/scan_lines.py (read-only prefer), tests/test_live*.py, tests/test_ui_games*.py, research/loop_runs/product_complete_2026-10-28/W2_SUMMARY.md
You may READ app.py routing but only add a games helper import if absolutely required — prefer keeping all HTML in ui_games.py. If app.py must change one import/route line, note it in SUMMARY and make the minimal change.

DO NOT EDIT: alt50.py, daily_top50.py, unders_*, app_picks.py, picks_view.py, dabble_*, ui_home.py, ui_top50.py, ui_evidence.py, paper_leads.py, edge_log.py

## Already done
live_state with score/clock/lead/pace/fouls/minutes/on_floor/blowout; Games panels with Model % + rule badges; freshness recompute before accept.

## Goals
1. Deepen live game detail: play-by-play summary (last N scoring/foul/sub events when ESPN/cache provides them), on-floor unit, team foul/pace/lead strip, injury notes already wired — make empty states explicit when PBP unavailable (never invent plays).
2. For each live prop card: show Model %, Kalshi ask, gap, and engine.parlay_rules leg failure chips; for paper combo preview show joint + rule failures.
3. Cache-friendly: no hammering ESPN; reuse live_state fetch patterns; offline/unit tests with fixtures.
4. Document limitations in LIVE_STATE.md (heuristic Model %, not calibrated).
5. Commit per chunk. Write W2_SUMMARY.md.

Done when: /games live detail shows deeper state + honest empties; tests pass; summary written.
