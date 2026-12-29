# Wave19 W3 — NHL confirmed-skater source hardening

Read and honored CLARIFICATION_MODEL_PCT.md. Model probability / ask admission rules are unchanged. No orders, production capture, API calls, or push were performed; Odds API usage was zero, preserving the >10k budget. This audit used saved receipts and offline synthetic fixtures, so no new robots.txt or terms access decision was required.

## Audit and changes

- Saved Wave9/Wave10 RotoWire receipts show goalie-only Confirmed/Expected labels and power-play skaters. They remain projected; this change does not create live confirmed evidence or guarantee a populated placeable list.
- `recorder/nhl_lines.py` now recognizes explicitly confirmed forward lines and defense/defence pairings, including nested label markup and reversed wording. Confirmation still requires both the explicit scoped wording and the `is-confirmed` class.
- Forward and defense section headings now admit their named published skaters. Confirmation is restricted to the matching position group and team. A generic label within a forward/defense section cannot spill into the other group. Expected/projected/unconfirmed labels veto confirmation in the applicable scope.
- Labels inside any player row (including goalies), injuries, bench, scratches, or unknown sections cannot authorize team skaters. Existing event/date/time joins and scratch conflict handling remain intact.
- Audited `Sources.nhl_lines`, `nhl_published_lines`, and `nhl_official_scratches` in `recorder/sources.py`: raw receipts and source-independent error handling already exist. NHL rosterSpots remains unknown; official scratches provide explicit OUT evidence only. No second positive source was added because these existing official inputs do not safely prove active participation. No source adapter changes were needed.

## Validation

Added `tests/fixtures/nhl_lines/scoped_skaters.html`, explicitly labeled synthetic, and saved-fixture/parser/source-insertion regressions. Existing saved real HTML receipts continue to test goalie-only non-confirmation.

`python3 -m pytest -q tests/test_recorder_nhl_lines.py tests/test_nhl_official_scratches.py tests/test_nhl_confirmed_lineup.py tests/test_nhl_neartip_capture.py`

Result: **90 passed, 1 skipped** (live dry-call opt-in).

An earlier broader run including `tests/test_nhl_confirm_to_tickets.py` returned 89 passed, 1 skipped, 1 failed: `test_confirmed_cached_nhl_forms_paper_tickets` expected `Status: READY`, while the report contained stale-quote status. Concurrent edits were observed in ticket/engine files and this test; those files are outside W3 and are not included in this commit. The source-focused suite passes.

Only W3 parser, fixture, tests, and this summary are included in the local commit. Existing unrelated workspace changes are left intact.
