# PREREG Hunt A: news latency (written 2026-11-14 ~11:30 AM PT, before any forward watcher data was looked at)
Data: `data/edge_watch/news_watch.db`, written only by `news_latency_watch.py` (ESPN NBA/NHL injuries plus Kalshi NBA/NHL
prop, spread and total ladders; changed quotes only). Suggested cron: `*/3 9-20 * * *` PT. Evaluator: `hunt_a_forward_eval.py`.
Window: news first seen Nov 14 – Dec 5, 2026. If fewer than 20 qualifying events by Dec 5, extend once to Dec 19, then retire.

Qualifying news: an ESPN status change into Out/Doubtful/Questionable, or a shortComment matching
"ruled out|will not play|won't play|will miss|is out|out for", for a player who had an open Kalshi ladder at the previous poll.
Paper trades are taken at the ask of the watcher's first quote state at or before first_seen + 90 s, and only when that price is stale
(|mid change| < 2c vs the previous poll). The side is fixed in advance:
- own player: NO on every rung
- teammates: YES on overs with mid between .10 and .90
- injured team's alt spreads: NO; opponent's alt spreads: YES

Trades are held to Kalshi settlement. DNP "scalar" fair-price settlements count at their settlement value, and the taker fee is
ceil(7·p·(1−p))¢.

PASS requires both:
- at least 20 events, and pooled event-clustered bootstrap (4,000 reps, seed 14) mean P&L per leg with a 95% CI lower bound > 0
- median time from ESPN `date` to the first ≥3c Kalshi move in the expected direction ≥ 120 s

Anything else is a FAIL. No refits and no changes to filters or sides. If it passes, it goes to Blaine as a paper-only proposal. No real money either way.
