# Head coach: round 135 found a blocker but left the exchange rule unresolved

Round 135 correctly refused to turn a quote crossing into a fill, but stopped at feed examples and missed the actual priority rule. This round found that rule and drilled whether it solves the missing-arrival problem. It does not. Next drill a **paper-only, bounded-arrival reconstruction** with complete observed event ordering and explicit intervention assumptions, using a fresh forward cohort; do not replay exposed data or treat an API queue position for a real order as a paper-order acknowledgment.

## Verdict: NEEDS_FORWARD_DATA

**No maker edge or model improvement was established.** Economic tests **0**, observed fills **0**, games **0**, 32-cell economic family scored **0/32**, independent priced model legs **0**. Fill rate, time to fill, filled-versus-unfilled calibration, post-fee EV, injury selection, ROI, game/date-clustered confidence intervals, +1¢ economics and BY q-values are not estimable. This round did not show that adverse selection eats the spread. Confidence: **high** for the documented priority text and the finite toy arithmetic; **unknown** for real execution and profitability. The [preregistration](PREREG.md) was committed first as `4cd120111` at 8:40 PM PT Nov 30, before the source audit and toy calculations.

## New source finding: priority is documented, paper arrival is not

- [KalshiEX Rulebook v1.31, rules 5.9–5.10](https://kalshi-public-docs.s3.amazonaws.com/regulatory/rulebook/Kalshi%20DCM%20Rulebook%20v.1.31.pdf#page=52) describes price priority followed by time priority at the same price, with an or-better execution rule and stated exceptions. This is an actual rule, not a claim inferred from examples. The effective dates and historical version applicable to any candidate NBA market still need checking.
- [Kalshi's order-queue API documentation](https://docs.kalshi.com/api-reference/orders/get-queue-positions-for-orders) describes the queue ahead of **actual resting orders**. It is not a priority position or an acknowledgment for an order that was never sent. No account endpoint was accessed.
- The [order-book feed documentation](https://docs.kalshi.com/websockets/orderbook-updates) describes per-subscription `seq`, same-market exchange `clock`, snapshot coverage, and the different semantics of optional conflation. It warns conflated books can appear locked or crossed. The [public-trades documentation](https://docs.kalshi.com/websockets/public-trades) illustrates trade IDs, quantities, sides and timestamps. The inspected pages do not establish a single common total order across both channels or a hypothetical arrival time. Snapshots alone do not certify the intervening events, and published examples do not prove local capture completeness.
- The [fee schedule PDF](https://kalshi.com/docs/kalshi-fee-schedule.pdf), effective July 7, 2026, sets a zero default maker multiplier subject to exceptions and gives the general taker and maker formulas with rounding; the [fee page](https://kalshi.com/fee-schedule) lists maker charges on most combos. We did not authenticate a particular NBA series, account, or future fee schedule. The requested unrounded `0.07 × P × (1−P)` remains a **stress**, not an asserted NBA maker fee. One-contract rounding must be computed from the applicable schedule; it is not safe to substitute an unrounded formula for actual cost.

These sources narrow an earlier documentation gap but do not make an observed strict quote crossing a guaranteed fill: an arrival, uninterrupted live order, market state, priority, and compatible counterfactual event path still have to be demonstrated. The paper order itself can change later matching; silently assuming that the actual public prints remain identical is an additional assumption.

## Finite counterexample, not historical evidence

The committed [test](fifo_audit.py) enumerates 18 synthetic FIFO histories. An incoming order of size `s` meets `q` contracts ahead and, if already active, our one-unit paper order; enough other liquidity behind permits the same total public trade volume in either world. The allocation matched the independent formula `active and s > q` in all 18 cases. This is a mathematical consequence of the stipulated toy assumptions, **not 18 real trades**.

| Incoming size | Fill bounds if active, queue ahead unknown 0–2 | Fill bounds if arrival and queue both unknown |
|---:|---:|---:|
| 1 | 0–1 | 0–1 |
| 2 | 0–1 | 0–1 |
| 3 | 1–1 | 0–1 |

For example, one unit trades with active arrival: zero ahead fills the paper unit, one ahead does not. Keeping zero ahead but moving hypothetical arrival from before to after the trade likewise switches fill to no fill. [Full enumerated results and attaining witnesses](fifo_results.json). The point bounds only apply to this constructed finite domain; observed prices, queues, latency, and fill-rate frequencies were not tested. An authenticated upper bound on queue plus sufficiently large correctly ordered aggressor volume could certify a fill **only under validated counterfactual continuity, order state and venue-rule assumptions**; otherwise retain a range.

## Forward test and next round

Keep [round 37's forward protocol](../round_37/FORWARD_PREREG.md) unchanged: 2027-10-01–2028-01-31 discovery; 2028-02-01–2028-04-30 validation; 2028-10-01–2029-01-31 sealed final, game dates PT. Before enrollment, preserve immutable paper intentions, original nonconflated book and trade events, independent receipt clocks, sequence gaps and maintenance epochs, as-known scheduled tip and halts, settlement corrections, news, and dated series fees. The next round should specify and test a reproducible **arrival-time interval** and worst-case queue bound using only information available at placement, then explicitly label which source and event-order assumptions would certify a conservative fill. If the interval straddles an execution or stream ordering is unresolved, retain fill/no-fill bounds and censor incomplete paths. A +1¢ stress gets a separately recomputed queue and passive-status check. No live order or service change is authorized.

The frozen economic analysis remains both YES/NO × four placement times × four prices, 32 two-sided tests per period, BY correction over all 32, games nested within date clusters, and the original minima, +1¢ and fee stresses. Future data and independent replication are prerequisites to any promotion.

## Scoreboard and parlay readiness

| Sport and market | New independent priced legs | Model / market log loss | Calibration and paper ROI at authenticated ask |
|---|---:|---|---|
| NBA player props | 0 | unavailable | unavailable |
| Other sports / markets | not studied | unavailable | unavailable |

Previously exposed selected mixed-sport Nov 13–15 reference: **473 legs**, model/ask log loss **0.375/0.313**, hit/model/ask **89.6%/79.8%/90.6%**; this is neither a fresh OOS test nor a sport-specific result. Newly independently graded legs in 75–<85% / 85–<95% buckets: **0 / 0**. This round built **0** paper 750x+ tickets, observed **0** authenticated combo payouts and **0/0** newly settled hits. Whole-day counts, calibrated joint probability, payout at a real fill, and fill haircut are unknown. Gross 750x / 1000x implies **0.133333% / 0.100000%** before costs; no ticket EV is established.

[OURS, OPEN] Knowing FIFO may still leave paper fills unidentified when arrival or priority cannot be bounded. A future audited ordering and finite priority witness can falsify that identification concern for specific events. No real orders, tickets, RFQs, bets, data rows, held-out cohorts, daemons, recorder, or app were touched.
