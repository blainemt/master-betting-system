# Wave19 W5 verification

Watchdog: `python3 scripts/tip_window_watchdog.py --interval 30`.
Capture remains PID 140391, unchanged, with `--interval 180`.

Initial live check (2026-10-28, before 4:30 PM PT): capture and slate-scoped
lineup_snapshot both confirmed_in=0; watchdog WAITING. No LIVE_TICKETS or
EMPTY_AFTER_TIP claim is made before the relevant condition occurs.

On confirmed_in>0, each poll rebuilds the cached paper board through the existing
rebuild function, runs dump_confident_tickets, curls /status /placeable /hc,
and atomically writes LIVE_TICKETS.md with OUR model_p, asks, freshness,
and route results. Existing admission and NBA rules are unchanged.
If confirmed_in remains zero at/after PHI@WSH 4:30 PM PT, writes
EMPTY_AFTER_TIP.md once and continues watching for later confirmations.
Errors are recorded in watchdog_last.json and retried on the next poll.

Smoke: /status 200, /placeable 200, /hc 200 on 127.0.0.1:8787.
Receipts: routes.json; raw HTML is retained locally beside it.

Validation: 21 passed with
`python3 -m pytest -q tests/test_tip_window_watchdog.py tests/test_dump_confident_tickets.py tests/test_nhl_neartip_capture.py`.
Tests exercise waiting, exact tip boundary, and confirmation-triggered rebuild,
render, and route checks. Actual confirmed-in live rebuild remains pending evidence.

Paper only. No orders. Local commit only; no push.
