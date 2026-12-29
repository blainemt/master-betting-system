# Worker 2 — Confident-picks readiness board

Implemented a shared **Confident picks status** panel on Home, `/placeable`, and `/status`.

- Shows armed Model ≥89%, YES ask ≤90¢, Model-minus-ask ≤15 percentage points, and starter / confirmed-lineup requirements.
- Reads the latest `list:placeable` version for the displayed Pacific date; shows admitted frozen legs and snapshot version/time.
- Shows HC paper ticket count from the existing bounded offline scanner over that date’s supported frozen sources. Count means best available paper estimate per size (2–4 legs), not all combinations or placed tickets.
- Shows the latest saved cal89 audit with an explicit READY/NOT-READY verdict, source filename and timestamp. Missing audit fails closed as NOT-READY; ticket availability never establishes calibrated confidence.
- Surfaces saved exclusion counts, empty model/ask intersection, missing NHL confirmed lineup evidence where saved candidate evidence supports that diagnosis, and missing/locked/invalid data. Missing snapshots remain unmeasured rather than zero.
- Links to `/placeable`, `/hc`, and `/calibration`. All output explicitly identifies PAPER / not placed and no order creation.

Validation: `python3 -m pytest -q tests/test_confident_picks_status.py tests/test_ui_home.py tests/test_status_page.py tests/test_placeable.py tests/test_hc_scanner.py` — **65 passed, 4 subtests passed**.

Only scoped UI files, the new focused test file, and this summary were edited. Existing unrelated workspace changes were left intact. No commits, pushes, orders, feed refreshes, model builds, or audit regeneration were performed.

Operational limits: Home retains its existing 60-second cache. Counts describe historical frozen evidence, not current executable quotes. The saved cal89 artifact timestamp is shown so an older verdict is visible as such.
