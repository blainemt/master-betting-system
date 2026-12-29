# Wave10 W5 — End-to-end rebuild and honest availability

Completed dry-run and report refresh for 2026-10-28: **0 admitted legs, 0 HC paper tickets**. No snapshot append, order or push. Report generated 2026-10-28T19:12:51.413283+00:00; 4,489 cached scored candidates, 31 model/ask matches, 28 numeric passes, zero full admissions. Confirmed-starter evidence remains missing.

Updated the shared Home/placeable/status card to prefer a newer offline report over a stale frozen snapshot, including empty rebuilds. It displays SYSTEM READY (offline rebuild completed) separately from TONIGHT EMPTY / PLACEABLE count and calibration. Clarified missing-snapshot copy on /placeable. No HC or rebuild algorithm changes were necessary. New regressions cover newer empty reports overriding stale nonempty counts and older reports yielding to newer snapshots.

Validation: `python3 -m pytest -q tests/test_confident_picks_rebuild.py tests/test_confident_picks_status.py` — **10 passed**. Direct renders of `/`, `/placeable`, `/status` each contain the offline-ready label, TONIGHT EMPTY, 0 admitted and 0 tickets. W1 completion and production counts polled: zero NHL rows; W1 owns the shared storage autocommit fix.

HTTP smoke attempted exactly as requested: all 24 routes returned 000 because loopback sockets are forbidden (`PermissionError: Operation not permitted` on connect/bind). Invoked `RECORDER=0 KALSHI_REFRESH_LOOP=0 bash scripts/ensure_running.sh` only, exit 0; no blind kills. Live health and deployed-code reload remain unverified. Healthy processes are not reloaded by the helper.

Local commit cannot be created: `.git` is mounted read-only, so staging fails creating `.git/index.lock`. Requested message: `Wave10 W5: e2e rebuild + ready checklist`. No push.

Full blockers, operator actions, caveats, and incomplete checks: [CONFIDENT_PICKS_READY.md](CONFIDENT_PICKS_READY.md).
