# W7 — Pick drawer price history

Implemented explicit Opening → Current → Closing (final picks only) stage labels through `app_picks.movement` and its drawer pass-through. The helper reads the local quotes table only. Opening is the first cached pregame snapshot; current is the latest cached snapshot with a later capture time; closing is the last cached pregame snapshot with a later capture time than opening. A lone snapshot cannot establish a later stage. Missing prices/stages show `missing`, and absent lines show `—`.

Kept the Price history heading and all existing presentation literals. Drawer fallback renders named missing stages and escapes movement text.

Validation: `python3 -m pytest -q tests/test_app_picks.py tests/test_picks_view.py` — **25 passed, 4 subtests passed**. Coverage includes opening only, opening/current, final opening/closing with a later live quote excluded from closing, missing closing, missing quote, book isolation, and drawer escaping. Network and Odds API entry points are guarded in the movement fixture.

Edited only the authorized Python files and this summary. No Odds API requests, orders, secrets, commits, or pushes. Existing unrelated workspace changes were left intact; orchestrator can commit the scoped files.
