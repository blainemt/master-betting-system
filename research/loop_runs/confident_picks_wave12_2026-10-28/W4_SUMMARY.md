# Wave12 W4 — confirm → rebuild READY handoff

- First `confirmed_in > 0` invokes the canonical offline rebuild with `write_placeable=True`. The existing admission guard appends a placeable snapshot only when admitted legs exist; unchanged board content reuses its version.
- A per-day file lock serializes capture handoffs. An atomic per-day receipt remembers the successful lineup evidence fingerprint across process restarts. Repeated fetch timestamps, slots, and duplicate identical lineup rows do not retrigger rebuilding. Changed semantic lineup evidence does; failed rebuilds do not save success and retry next poll.
- Stable daily capture slots remain unchanged. Capture, confirmation reads, and rebuild now share the configured recorder database path.
- The canonical `research/cal89/confident_board_<date>.json` artifact includes `readiness` with READY/EMPTY, admitted and paper-ticket counts, and explicit paper/no-orders fields. Home/Status displays this saved handoff label. READY describes admitted offline paper availability, not calibrated confidence, executable quotes, or placed orders. Zero-admission rebuilds publish EMPTY without appending snapshots.
- Capture additionally saves an atomic `neartip_handoff_<date>.json` receipt in its existing Wave10 runtime directory, pointing to the canonical report; it stops polling on READY. An EMPTY result with unchanged lineup evidence is reused until that evidence changes. Quote-only changes do not trigger this lineup-driven handoff.

## Validation

`python3 -m pytest -q tests/test_nhl_neartip_capture.py tests/test_confident_picks_rebuild.py tests/test_confident_picks_status.py tests/test_nhl_confirm_to_tickets.py tests/test_status_page.py tests/test_ui_home.py`

Result: **28 passed, 4 subtests passed**. Scoped `git diff --check` passed.

Coverage includes waiting before confirmation, first confirmed rebuild, restart reuse, EMPTY → READY on changed evidence, failed-build retry, timestamp/slot-insensitive fingerprints, stable daily slots, guarded append-only snapshot idempotence, READY/EMPTY report metadata, Home/Status display, and stale snapshot suppression.

No live capture/rebuild was run against production data during validation. No orders; no push. Unrelated workspace changes were left untouched.

## Commit limitation

The requested local commit was attempted with message `Wave12 W4: confirm→rebuild ready handoff`, but staging failed: `.git/index.lock` cannot be created because `.git` is mounted read-only in this session. No commit was created. The implementation and summary remain in the working tree.
