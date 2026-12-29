# Wave13 W5 — READY board smoke

**SYSTEM READY (offline rebuild completed) · TONIGHT EMPTY · 0 admitted legs · 0 paper tickets.** Calibration readiness remains separate; offline completion is not an execution or confidence approval.

Ran `python3 scripts/confident_picks_rebuild.py --date 2026-10-28` successfully. Canonical report: [confident_board_2026-10-28.json](../../cal89/confident_board_2026-10-28.json), generated at **2026-10-28T20:17:59.992413+00:00** (13:17:59 PT). This timestamp is the rebuild's evaluation time. Read-only source databases; no quote refresh, no snapshot append requested, no orders.

Cached scan: 4,631 scored candidates; 139 model ≥89%; 3,952 ask ≤90¢; 34 intersections; 31 numeric qualifiers; **0 full admissions**. All 4,631 scored cached props lack required starter/confirmed-lineup admission evidence. Exclusion counters overlap. The final board considers 408 rows (358 frozen source rows plus 50 retained cached near misses); its 31 numeric qualifiers also yield zero admissions. Numeric counts do not establish tickets or calibrated confidence.

Home, Status and Placeable share the same saved-evidence status card. Newer EMPTY rebuilds suppress older snapshot tickets. Added near-tip instructions and read-only, allowlisted links to W6/W12 documents, keeping the selected date in Placeable/HC links.

## Evidence and decisions

- Near-tip watcher: `scripts/nhl_neartip_capture.py`. Inspect [last receipt](../confident_picks_wave10_2026-10-28/neartip_last.json) and [capture log](../confident_picks_wave10_2026-10-28/neartip_capture.log); these are mutable operational evidence, not proof that confirmation occurred. Genuine timely confirmed skaters can trigger its guarded canonical rebuild. Projected lines cannot establish admission. Recheck the rebuild timestamp and counts after any handoff; quotes still require live revalidation. W5 did not start another watcher.
- [W6 calibration / shrink — NOT-READY](../../cal89/W6_CALIBRATION_2026-10-28.md): retrospective evaluation does not supply a prospective locked OOS pass. Ticket availability does not establish calibrated confidence.
- [W12 decision card](../confident_picks_wave12_2026-10-28/BLAINE_DECISION.md) and [scarcity counterfactuals](../../cal89/W12_COUNTERFACTUALS.md): retain 89% / 90¢ / 15pp gates. Archived numeric supply and hypothetical lineup upper bounds are not full admissions, current exhaustive supply, or executable tickets. Any policy change requires its own decision.

## Verification

`python3 -m pytest -q tests/test_confident_picks_status.py tests/test_status_page.py tests/test_ui_home.py tests/test_confident_picks_rebuild.py` — **23 passed, 4 subtests passed**. Includes stale-ticket suppression, EMPTY/READY rebuild fixtures, no-write dry run, and new decision document escaping/unavailable handling.

Direct real-data rendering passed for the shared Home/Status card and Placeable: SYSTEM READY, TONIGHT EMPTY, zero HC tickets, near-tip and W6/W12 pointers. All three decision documents rendered successfully. These are in-process checks; no HTTP/browser or service restart was performed. `git diff --check` passed.

Local commit requested: `Wave13 W5: ready board smoke`. Staging failed: `fatal: Unable to create '/workspace/master-betting/.git/index.lock': Read-only file system`. The environment forbids escalation. No commit could be created; scoped source/test/document changes remain in the working tree. No push or orders.
