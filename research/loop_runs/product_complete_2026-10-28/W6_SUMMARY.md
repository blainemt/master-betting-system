# W6 — Outside-models disagreement panel

Implemented `/outside` in new `ui_outside.py`, with a minimal app route and Outside available only through More (desktop button and mobile sheet). Added one runbook link.

The page reads only `data/iteration/outside_models.json` (honors `MB_DATA_DIR`). It shows PAPER / Unproven / NO-GO, artifact date, canonical and cohort N, saved source GO statuses, value-add status, proof-tier counts and notes, and source line disagreements sorted by largest comparable gap. Opposite selections are explicitly not comparable. The artifact contains source/reveal/priced-ticket disagreements, not live model-versus-market projections; the UI states this limitation and infers no accuracy. Missing, malformed, and non-object JSON show an honest empty state. All artifact text is HTML escaped. Capper tracker remains separate.

Validation: `python3 -m pytest -q tests/test_ui_outside.py tests/test_outside_models.py tests/test_ui_evidence_dashboard.py` — **27 passed**. Includes temporary missing/present/invalid JSON, gap ordering, opposite-side noncomparison, escaping, More placement, and `/outside` HTTP handler 200 smoke with isolated data and stubbed shared shell. No live server or scheduler launched.

No network calls, Odds API calls, Firecrawl, DraftKings, orders, pushes, or secret output. No outside_models data collection or scoring changes.

Files for orchestrator commit: `ui_outside.py`, `app.py` (6-line diff), `docs/RUNBOOK.md`, `tests/test_ui_outside.py`, and this summary. Changes intentionally remain uncommitted for orchestrator; existing unrelated working-tree changes were left untouched. A fully clean working tree cannot coexist with leaving these changes for the orchestrator to commit.
