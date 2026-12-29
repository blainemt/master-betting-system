# Wave20 W1 — candidate quote freshness

Implemented and activated the existing Kalshi loop's NHL points refresh path. No orders; local commit only, no push.

Read Wave20 CLARIFICATION_MODEL_PCT.md and Wave19 W1_SUMMARY.md / W4_CANDIDATES.md (Wave19 has no W4_SUMMARY.md). W4's A group contains 27 observations: 26 NHL points unders plus one NBA points under. NBA admission was not changed.

- Existing loop now pulls only KXNHLPTS every 120 seconds between ordinary full refreshes (full refresh/rebuild retains a >=900-second interval). A nested series response covers all candidate players and strikes together, without per-player calls or catalog discovery. Targeted pulls have an eight-request ceiling, including transport requests; pagination remains supported.
- Capture reuses the recorder's durable series reservation, public receipts, ladder snapshots and app receipt replay. Default recorder throttling remains 300 seconds; targeted points pulls share that reservation with a 120-second interval. Failed attempts reserve the interval too. Refresh instance lock, shared HTTP spacing, robots and backoff remain authoritative. Empty NHL slates make no HTTP calls.
- Rebuild continues consuming cached ladder asks and original capture timestamps. No new network call was added to confirmations or rebuilds. OUR model_p >=89%, 0<ask<=90 cents, gap<=15pp, confirmed participation as of quote, pregame cutoff, and <=5-minute ticket freshness remain unchanged. Missing confirmations, failed pulls, transport delays or backoff can still keep tickets NOT-READY; timestamps are never renewed without a receipt.

## Validation and live receipt

- 76 tests passed across candidate refresh, quote freshness, NHL confirm-to-ticket, Kalshi ladders/mapping, confirmed lineup and recorder suites. Tests use temporary/in-memory DBs and fake transport, including actual capture -> receipt -> app quote replay, shared throttle boundaries, no extra discovery calls, backoff, empty slates, transport timestamp preservation and READY -> stale expiry.
- Shell syntax and scoped git diff whitespace checks passed.
- Safely replaced idle loop PID 14204 (only child was sleep 900) with PID 161940. Neartip PID 140391 and tip_window_watchdog PID 158149 remained active; neither was restarted.
- First targeted live result: refreshed_at=2026-10-28T21:51:04.881957+00:00, quotes=424, errors=[]. Recorder captured 212 KXNHLPTS markets across four matched events at 2026-10-28T21:51:04.761897+00:00. Existing data/kalshi_refresh_loop.log retains the receipt output.
- http://127.0.0.1:8787 returned HTTP 200 before and after activation.
- Read-only cached Odds API remaining=10,255 at 2026-10-28T21:23:01.289761+00:00. This work makes no Odds API requests.
- No live confirmation/READY-ticket success is claimed. Wave19 watchdog last inspected confirmed_in=0; fresh quotes prepare the existing confirmation handoff.
- Unrelated concurrent worktree changes excluded from staging.
