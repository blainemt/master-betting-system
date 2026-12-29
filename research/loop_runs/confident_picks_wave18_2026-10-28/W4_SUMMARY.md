# Wave18 W4 — quote freshness for paper review

READY requires every ticket leg's captured Kalshi ask to be at most N=5 minutes old, inclusive. Missing, invalid, timezone-naive or future capture times block READY. Empty tickets remain EMPTY. This conservative review window exceeds the fastest near-tip cadence while limiting reuse of cached prices; execution still requires live revalidation.

Capture fields: ask_captured_at, shown_at, fetched_at (in that order). Never use report generation, snapshot creation or model timestamps as a freshness substitute. Rebuild JSON records per-leg ages and evaluation time; dump_confident_tickets and status recalculate age when rendered, so old reports expire. Static markdown is only valid at its printed evaluation time.

Model % remains OUR model_p ≥89%; 0<ask≤90¢; model_p−ask≤15pp. NBA gates unchanged. No orders or API calls; Odds API quota untouched (remaining quota not freshly verified).

PHI@WSH: October 28, 4:30 PM PT. Existing Wave15 near-tip collector PID 140391 observed running; left untouched, no duplicate poller.

Validation: 76 targeted tests passed for freshness boundaries, expiration, missing timestamps, dump/status/rebuild, admission rules and near-tip capture.

DONE
