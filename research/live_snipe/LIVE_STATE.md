Live state and freshness
========================
`live_state.fetch_live_state(event_id)` uses only the free ESPN site summary endpoint,
serialized with a 15-second per-event process cache. It preserves the request-start
stamp on cache hits. It never fetches injury news; parse_summary accepts an optional
already cached injury mapping. No order endpoints are used.

Box possessions provide pace / season_pace; callers may supply a season baseline
(default 100 possessions/48 minutes). Missing possession inputs leave pace unknown.
On-floor is optional. PBP garbage time requires five late plays with a >=20-point
margin, Q4+, and <=6 minutes left; score/period independently flag blowout risk.

Games detail reuses that same summary response for the last 12 scoring, foul, and
substitution events, newest first. Scoring uses ESPN's scoringPlay flag; foul and
substitution events use source type/text. The summary's plays array is assumed
chronological. Only supplied event text is displayed, with source period/clock
when present. There is no separate PBP request, polling loop, or inferred play.
Missing plays show an explicit unavailable message; a supplied feed with no
matching events has a separate empty state. Summary PBP may be incomplete or lag.

On-floor units group box-score athletes by source team and use only explicit
boolean active flags. Missing flags are unknown, not bench evidence; units with
unknown flags or other than five reported players are labeled partial. No unit is
reconstructed from substitutions. Team fouls use box-score totals, not current
quarter fouls or bonus status; absent totals stay unavailable. Pace is a possession
estimate, not an official feed value. Cached injury notes may also lag.

`estimate_live_prop(row, state)` returns (selected-side p_model, risk_flags). It uses
observed rotation minutes and per-minute production, optionally expected_minutes and
rate_per_min priors, then the existing live_v2 prop logit blend. Counting strikes use
>= ceil(strike), as existing scan rows do. This is a heuristic, not new calibration.

rescan_public now recomputes props, marks live_estimated, and copies fresh starter,
foul, minutes and risk evidence. to_leg consumes the blended result without blending
again. Missing inputs set est_stale and abort. check separately rejects state and
market quote ages >60 seconds, missing/non-live state, stale RFQ quotes, price moves,
and any existing parlay_rules failure. A fresh recomputation can pass those gates.

Games and props pages display the shared live panel. Matching /tmp/scan3.json legs
show recomputed Model % only when their numeric scan_ts/quote_ts is <=60 seconds old;
legacy scan rows lacking timestamps show 'Awaiting fresh quote/state'. Browser reload
refreshes the panel; the games page cache is 15 seconds. No automatic orders.

Each cached live candidate shows recomputed Model %, Kalshi ask, probability-minus-
ask gap, and engine.parlay_rules failure chips with full reasons in tooltips. The
paper combo preview describes all displayed candidates, not a selected slip. Its
joint Model % is the independent product of available fresh leg estimates, shown
even when a correlation/admission rule fails; it does not model game/player
dependence and is not calibrated. Missing fresh probabilities leave joint unknown.
Estimated quote/EV are illustrative (fitted markup, not a live RFQ). Rule gates
remain authoritative; engine joint/EV gates run only after leg/ticket gates pass.

Offline verification:
python3 -m pytest -q tests/test_live_state.py tests/test_live_ui.py tests/test_freshness.py tests/test_live_v2.py tests/test_parlay_rules.py
