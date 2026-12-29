# Head coach: stop calling a replay a market edge

Round 136's final-margin interactions made forecasts worse on heavily searched history, and its handful of copied asks had no authenticated execution or settlement. The right next drill was a fresh native-price cohort, with contract nesting and depth checked before treating any gap as meaningful. This round did that for one future NBA slate; it did **not** test whether fatigue, coaching or motivation caused any price behavior.

**Verdict: NEEDS_FORWARD_DATA.** For the Dec 1 slate, 286 contemporaneous, sized candidate pairs across eight games had no positive worst-case price margin after the specified fee proxy; none passed an additional one-cent-per-leg stress. That is a narrowly scoped quote screen, not a settled ROI test or proof that other opportunities do not exist. We ran zero settlement tests and promoted no model, feature or ticket rule. The [preregistration](PREREG.md) was committed as `3624ea226` before these market observations.

## What was measured

On Nov 30 in the 10 PM PT hour, a public, GET-only capture returned ESPN's Dec 1 pregame schedule and native Kalshi spread, total and player-points metadata. The later book requests returned both tickers of each retained pair in the same response within five seconds, at least one hour before the independently scheduled start. Each best bid used to infer a corresponding ask had at least one contract displayed. The screen found 324 adjacent, disjoint, matched-rule increasing-threshold pairs; 38 lacked enough book depth and 286 qualified. All games were still upcoming. No other date was collected and no outcome or named sealed pool was accessed.

The hypothetical two-leg construction buys the easier YES and the harder NO, so a binary final settlement pays at least $1 if both contracts actually settle on compatible terms. It is **not** a guaranteed real fill: quote size may disappear, separate execution may fail, and inactivity, cancellation or postponement can produce fair-value settlements rather than binary results. The bound is conditional on compatible binary resolution and is not a joint-probability model. For the fee proxy, margin = $1 − both asks − 0.07 × ask × (1 − ask) for each leg. Actual fees and execution may differ.

| Market | Sized pairs | Games | Positive base / +1¢ margins | Mean margin per pair [95% game-cluster CI] | Mean +1¢ margin |
|---|---:|---:|---:|---:|---:|
| NBA spreads | 108 | 8 | 0 / 0 | −$0.0781 [−$0.0855, −$0.0720] | −$0.0971 |
| NBA totals | 112 | 8 | 0 / 0 | −$0.1110 [−$0.1443, −$0.0863] | −$0.1308 |
| NBA points props | 66 | 5 | 0 / 0 | −$0.3408 [−$0.3786, −$0.3176] | −$0.3603 |

Intervals resample games, 10,000 draws, and describe the observed quote margins, not future ROI; they are fragile with only five to eight games and one slate. The best observed margins were −$0.0227, −$0.0466 and −$0.1717 respectively. The eligible increasing-threshold family had three price screens. The three planned decreasing-threshold slots had no eligible contracts in this capture. Six settlement-test slots remain unscored (provisional p=1 and BH/BY q=1 by the conservative missing-data convention); **actual settled tests run: 0**. One date cannot support a date-cluster interval or satisfy the preregistered 10-date minimum, which also exceeds the seven-day validation window; any promotion requires a separately preregistered extension rather than changing the frozen protocol.

The capture archived parsed response bodies, UTC and monotonic request timestamps, source-body hashes, metadata, and compressed file hashes. The [independent price and timing check](verification_summary.json) reproduced all 286 arithmetic records against the archived parsed order books. It did not independently reauthenticate event-to-schedule identity or settlement rules. The collector retained the parsed JSON, not the exact original response bytes, so the reported upstream byte hashes cannot be rederived from the archive. This weakens forensic custody and must be fixed in a future preregistered collection; it does not turn a displayed quote into a fill. Three untimed diagnostic public GETs of sample order books occurred after the preregistration and before the formal full screen; they were not used to choose or filter the candidates and are not part of the formal receipt.

## Market and parlay scoreboard

| Sport / market | Newly settled independent legs | Model vs ask log loss, calibration | Paper ROI at ask / +1¢ |
|---|---:|---|---|
| NBA spreads | 0 | Unknown / unknown | Unknown / unknown |
| NBA totals | 0 | Unknown / unknown | Unknown / unknown |
| NBA points | 0 | Unknown / unknown | Unknown / unknown |
| Other sports | Not assessed | Unknown | Unknown |

No model forecast was frozen for these legs; an ask-derived nested bound is not an independently calibrated forecast. Newly graded model 75–<85% / 85–<95% legs: **0 / 0**. Earlier selected mixed-sport Nov 13–15 reference remains 473 legs, model/ask log loss approximately .375/.313 and hit/model/ask 89.6%/79.8%/90.6%; it is not a result of this study.

This round built **0** paper 750x+ tickets, captured **0** combo maker prices, and recorded **0** newly settled ticket hits; whole-day counts are unknown. Gross break-even is 0.133333% at 750x and 0.100000% at 1000x before fees. Calibrated joint chance, maker fill haircut and the resulting EV gap remain unknown. No executable 99%-versus-50% gap was established.

## Next drill

After final official settlement, grade the retained Dec 1 contracts, explicitly including nonbinary/void cases and all failed retrievals. Run an independently preregistered forward human-factor test with real prior-day rotation or injury timestamps and native exact-side books, a durable byte-exact receipt, and enough calendar dates for a date-cluster gate. Preserve the Dec 8–14 holdout sealed. A candidate hypothesis for a separate protocol: **a late confirmed injury can widen or narrow a same-player adjacent-rung spread before both quotes disappear**; measure both directions without assuming a causal effect or preselecting on profit. Follow the current head-coach priorities and avoid another historical replay.

A read-only [settlement grader](grade_after_settlement.py) is ready for this exact frozen slate. Its time guard refused to fetch results before Dec 2 at 4:00 AM PT, eight hours after the latest scheduled tip; that does not assert all markets will be final by then. A synthetic check passed binary ROI arithmetic, nonbinary exclusion and nesting-violation handling. It records API errors and preserves exact settlement response bytes, but any settlement report still needs review for market-specific void treatment and date-cluster limitations.
