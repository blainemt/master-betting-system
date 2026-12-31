# OPEN: Ladder retry drops reused NO legs

Status: diagnosed, not fixed. Resolve before the Dec 30, 2026, 3:25 PM PT ladder. Do not place replacement morning tickets; all five morning tickets already filled.

## Evidence
- First attempt: `d30am_live.json` and `d30am_live.log` in this directory. Both D30_AM_500X and D30_AM_1000X had 17 legs. The 500x attempt failed with an SSL handshake timeout; the 1000x attempt was accepted but did not fill.
- Retry: `d30am_live2.json` and `d30am_live2.log`. The 500x ticket filled with 4 legs (1.46x), and the 1000x ticket filled with 5 legs (1.63x).
- The retry rejected 13 NO legs on the 500x ticket and 12 on the 1000x ticket with "NO contract already on another ticket". Each retry also rejected one leg because its recalibrated probability did not beat the ask plus fee. That recalibration rejection is valid and must remain.
- Cause: `research/live_snipe/leg_policy_v2.py`, `screen()` at line 342-343, unconditionally rejects NO contracts found by `prior_usage()` in previously recorded tickets. A separate retry therefore treats other tiers of the same ladder differently from a single batch run, where the morning's manually supplied tickets shared NO legs across tiers.

## Remaining work
1. Decide a narrow retry behavior before 3:25 PM PT. `BLAINE_STANDING_ORDERS.md` current active rules say legs may be reused across tiers of the daily ladder. The NO reuse restriction instead limits concentrated exposure across tickets.
2. Prefer substituting other qualifying legs on a retry. If the same ladder's original legs are allowed on retry, limit that exception to the same unfilled tier and preserve diversification limits.
3. Keep every model, 87% floor, 0.95 ask cap, side-first, injury, recalibration, duplicate-order, and tighter-NO-ceiling check. Verify the original order did not fill before any retry.
4. Add a dry-run regression test based on this morning's two attempts. No live code or bets were changed when this note was written.
