# Head coach: round 133 still has not proved a maker fill

The capacity selector caught a way to count the same trade twice, but its queue and trade identities were still assumptions. It did not show that a paper order would fill, and it cannot price the damage when missing fills favor losses. Drill the uncertainty itself: a crossing or a censored path gets an unknown fill label until the queue evidence exists. The next round needs authenticated, prospectively captured evidence, not another winning-looking synthetic replay.

## Verdict: NEEDS_FORWARD_DATA; accounting drill PASS

**No maker edge has been established.** No real game, market, injury, settlement or sealed-holdout observations were examined in this round. Economic tests: **0**, cells tested: **0/32**, independently certified real fills: **0**. Expected net per fill, per-intention return, fill rate, adverse selection, game/date-clustered confidence intervals and adjusted economic p-values are **not estimable**. This is neither GO nor evidence that adverse selection eats the spread. No model change was promoted.

The [preregistration](PREREG.md) and [coaching board](COACH_PROMPTS.md) were committed as `b68259f98` before the test. The [exact-rational bounds code](bounds.py) and [independent exhaustive-subset test](test_bounds.py) passed **9 named synthetic fixtures, 14 invalid-input checks and 10,000 deterministic generated batches**, including reversal invariance. The [result file](test_results.json) records seed `134134`. These are checks of the stated mathematical properties, not an economic sample or evidence that the exchange would execute a paper order.

For a fixed settled cohort, the code bounds both net per intention and net per filled contract across every possible subset of ambiguous orders. If the mandatory fills are empty, a no-fill world remains possible and conditional net is undefined there; if no fills are possible the conditional interval is undefined. Censored noncrossings must also be labeled ambiguous. The shared-capacity fixture demonstrates that unconstrained subset bounds can be strictly wider than a feasible set with a shared volume cap. Thus the interval is an **outer envelope**, not proof its endpoints are jointly executable. If missing settlement, queue evidence, input classifications or fee amounts are wrong, the calculation does not validate them. It neither authenticates data nor constructs a fill, and it does not perform the prospective study's inference or enforce simultaneous queue feasibility.

## Fees and future paper study

The official [Kalshi fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf), last updated and effective July 7, 2026, states a **zero default maker multiplier**, with listed exceptions, and an ordinary taker formula before its specified rounding. The [fee page](https://kalshi.com/fee-schedule) identifies maker fees on most combos. The required `0.07 × P × (1 − P)` term is an unrounded stress, not a verified maker fee for an NBA prop. The precise series, applicable date, quantity, account, and rounding need checking when a future cohort is enrolled. Our arithmetic accepts supplied actual fee amounts; it does not calculate them.

The unchanged [round 37 forward preregistration](../round_37/FORWARD_PREREG.md) fixes discovery **Oct 2027–Jan 2028**, validation **Feb–Apr 2028**, and a separately gated sealed holdout **Oct 2028–Jan 2029**. Before the first eligible placement, freeze each paper intention and obtain complete, verifiable book and trade histories, queue/priority and clock evidence, as-known tip and halt information, independent injury timestamps, actual applicable fees and final settlement. If queue evidence cannot certify execution, report bounds and censoring, never assume a fill haircut. Independently rerun +1¢ with its own passivity and queue; report the 0.07 fee stress separately. Keep all 32 side × timing × offset tests, both directions, whole-date clustering with games nested, BY correction across all 32, and the original sample/validation gates. These dates are future plans, not evidence that a collector is running or that samples exist.

Next drill: determine prospectively whether a read-only historical feed can actually establish coherent cross-stream timing, complete trade identity, and a conservative upper bound on queue ahead for one NBA prop. Test paired YES/NO cases and prove whether recorded settlement and rounded series-specific fees can be joined; report missingness as missingness. A synthetic bound cannot turn missing feed credentials into evidence.

## Scoreboard and parlay readiness

| Sport / market | New independent graded priced legs | Model / market log loss | Calibration and paper ROI at authenticated ask |
|---|---:|---|---|
| NBA player props | 0 | unavailable | unavailable |
| Other sports / market types | not studied | unavailable | unavailable |

Prior exposed selected mixed-sport Nov 13–15 reference: **473 legs**, model/ask log loss **0.375/0.313**, hit/model/ask **89.6%/79.8%/90.6%**. This is not a fresh OOS sample or a sport/market breakdown. New independently graded legs in 75–<85% / 85–<95% buckets: **0 / 0**. This round built **0** 750x+ paper tickets, obtained **0** authenticated combo fills and observed **0/0** newly settled hits. Whole-day totals, modeled joint chance, actual combo payout and fill haircut are unknown. Gross 750x / 1000x implies **0.133333% / 0.100000%** before costs; no joint-model edge is established.

Original open claim: missing-queue fill selection can make a complete-settled-cohort maker backtest switch sign even when all observed quotes are unchanged. Falsify prospectively by measuring whether the validated lower and upper economics bounds exclude opposite signs across the independently observed discovery and validation cohorts, with actual fees, +1¢ stress and 32-cell date-clustered BY inference. This round establishes a computational envelope only, not that such a switch occurs in real NBA markets.

Paper only; no bets, orders, RFQs, tickets, protected services, frozen lists, prior preregistrations, held-out datasets or real-bet records were changed.
