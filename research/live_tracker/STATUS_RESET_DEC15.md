# Live tracker status after the Dec 15 2026 box reset

- Published Dec 15 2026, 8:55 PM PT (commit 3139df8); data computed 8:54:09 PM PT. Verified through the GitHub API.
- The tracker reads open Kalshi positions straight from the API, so no ticket registration was needed. All 5 of today's tickets were found, all in subaccount 0.
- Open now (3):
  - OT736F: $1.50 cost, $31.91 payout (21.3x), 28 legs, ALIVE
  - PKOKQD: $1.00 cost, $14.00 payout (14.0x), 22 legs, 11 hit, ALIVE
  - OXWOEE: $4.68 cost (2 buys), $96.44 payout (20.6x), 38 legs, ALIVE
- Settled lost (2), shown in the settled table:
  - D4OJFS: $1.00 cost, 32.3x. Missed leg: Matthew Schaefer 2+ assists NO (he had 2).
  - JSAQWU: $1.64 cost, 183.3x. Missed leg: Victor Eklund 1+ assists NO (he had 1).
- Fix: compute.py only checks box-score stats for legs with a placement-log row, and it doesn't cover NHL assists. As a result, the two self-placed tickets showed ALIVE before Kalshi settled them. New post-check: research/live_tracker/postcheck/stat_check.py. betting-streamlit/tracker_loop.sh now runs it before every publish (committed and pushed). It only ever lowers a chance or marks a ticket busted.
- The tracker loop was not running after the reset. It was restarted with ensure_tracker.sh (pid 47202). It recomputes about every 10 min and publishes.

Update, 9:01 PM PT: republished at 9:00 PM PT (commit 82fcb21), data computed 8:59:45 PM PT, verified through the GitHub API. 3 open tickets, all ALIVE: OT736F 1.55%, PKOKQD 48.0%, OXWOEE 1.51%. JSAQWU and D4OJFS are in the settled-lost table. At 8:57 PM PT another process registered the self-placed tickets in the ledger as U15_*, so the card names now include the order id. The loop is running and publishing.
