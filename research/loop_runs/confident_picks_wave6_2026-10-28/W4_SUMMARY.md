# W4 — Placeable / cal89 UI and route smoke

Implemented within W4 scope; no commit and no process restart or signal to :8787.

- Added `/placeable` and desktop/mobile navigation plus home quick link. Reads latest `list:placeable` version for the requested exact date through a read-only SQLite connection. Shows saved count, timestamp, version, readiness/exclusions, W1 `rules.near_misses`, and explicit PAPER / non-executable notice. Missing snapshot means unmeasured, distinct from a saved zero-admission snapshot. No rebuild, quote refresh, order or fallback to an earlier date.
- Calibration now displays saved `research/cal89/w4_confidence_2026-10-28.json`: status, generation time, methodology, probability buckets, counts, hit rates, Wilson intervals, joint/full-admission counts and missing starter evidence. Existing results.json 89% tables remain. Missing audit is explicit; overlapping retrospective evidence does not establish forward readiness.
- Verified `hc_scanner.load_frozen` already accepts `list:placeable` (and suffixed tags). HC now shows `Scanned placeable N frozen rows`, linked to snapshot inspection; other supported frozen lists still participate. The count is source rows before scanner deduplication/admission, not admitted unique legs.
- Extended offline real-handler smoke and shell route list with `/placeable` and NFL/NHL Alt50. Missing NFL/NHL Alt50 lists explicitly remain unpublished; HC explicitly creates no ticket; Unders retains its existing empty guidance. Seeded empty placeable snapshot tests check saved near-miss diagnostics and HTML escaping; a rejected seeded placeable row verifies HC count inclusion without a ticket.

Validation:

- `python3 -m pytest -q tests/test_product_smoke.py tests/test_hc_scanner.py tests/test_evidence_pages.py tests/test_ui_evidence_dashboard.py tests/test_ui_home.py tests/test_status_page.py` — 58 passed, 24 subtests passed.
- Final `python3 -m pytest -q tests/test_product_smoke.py` after added seeded HC assertion — 2 passed, 20 route subtests passed; all routes return HTTP 200 through actual GET handlers against a disposable DB, with feed/network/spend calls prohibited.
- `bash -n scripts/smoke_app.sh` and scoped `git diff --check` pass.

Live listener caveat: no shell smoke was run against the existing :8787 process and no restart was performed. Its imported app routing requires the operator's eventual controlled reload to expose `/placeable`; offline tests exercise the changed source. No production DB/artifact writes were required by W4 verification.
