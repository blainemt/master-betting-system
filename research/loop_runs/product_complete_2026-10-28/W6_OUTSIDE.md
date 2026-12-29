# Worker 6 — Outside-models disagreement panel (OWN files)

Work in /workspace/master-betting. Local commits attempted but `.git` may be read-only in sandbox — leave working tree clean and write W6_SUMMARY.md; orchestrator commits. Never push. Never place orders. Never print secrets. **ZERO Odds API calls** (plan remaining is critically low). No DraftKings. No Firecrawl unless unavoidable public page already cached.

## Scope
YOU MAY EDIT: outside_models/*.py (read-mostly; small view helpers OK), new ui_outside.py, app.py (minimal route only, <20 lines), docs/RUNBOOK.md (one link), tests/test_ui_outside*.py, research/loop_runs/product_complete_2026-10-28/W6_SUMMARY.md

DO NOT EDIT: alt50.py, daily_top50.py, app_picks.py, picks_view.py, ui_games.py, ui_home.py, ui_evidence.py, dabble_*, research/live_snipe/*, edge_log.py

## Goals
1. Add read-only `/outside` page (or Lab subsection) that loads `data/iteration/outside_models.json` if present and shows: GO status (NO-GO), N, disagreements vs lines, biggest gaps, proof-tier notes. If file missing: honest empty. Never invent accuracy.
2. Nav: add Outside to More menu only (desktop More + mobile sheet) via minimal app.py page()/moreNav edit.
3. Preserve PAPER / unproven labels. Capper tracker remains separate.
4. Tests with temp missing/present JSON. Smoke 200 on /outside.
5. W6_SUMMARY.md

Done when: /outside renders stored evidence or empty; tests pass; no network to Sam/Sasser unless already cached and robots allow — prefer JSON only.
