# Head coach: we still haven't proved a fill

Round 131 made an honest start: it stopped calling a quote crossing a fill. Its weakness was that it had no execution-queue drill, so there was no way even to state what a fill certificate needed. This round adds that drill. Next, independently authenticate a real feed's sequence and priority semantics and the availability of an upper bound on queue ahead; a successful simulation is not evidence that the feed provides those facts.

## Verdict: NEEDS_FORWARD_DATA

No maker edge, adverse-selection estimate or model improvement is established. The preregistration and coaching files were committed as `4553cc288` before the tests. We ran **29/29 named synthetic fixtures** and **10,000/10,000 deterministic randomized, fully covered synthetic streams** against a separately written contract-by-contract oracle. Both share the same declared assumptions. The fixture suite checks both YES and NO, price and aggressor, queue equality versus queue plus one, time and expiry, missing attestations, duplicates, sequence/epoch breaks, gaps and halts, and independent +1¢ placement/queue labels. The oracle checks quantity depletion only; neither verifies real exchange mechanics or independent source authenticity. [Code](queue_certificate.py), [tests](test_queue.py), and [results](test_results.json) are reproducible with `python3 test_queue.py` from this directory.

The simulator accepts a hypothetical queue-supported fill only if a separately supplied, complete upper bound on all priority volume is exceeded by uniquely sequenced seller-aggressor trades at exactly the order price and side before expiry. It credits no cancellations, censors on documented gaps or ambiguous ordering, and rechecks passive classification on repricing. A queue certificate is bound to ticker, side, price, arrival and stress; this prevents accidental reuse of the base certificate for a differently priced stress. Evidence identifiers and the Boolean feed/priority attestations are **caller assertions, not authentication**. The program requires a snapshot synchronized to hypothetical arrival, a deliberately strict special case; many real sources may not satisfy it. It models a single one-contract decision only and does not prevent two separate calls from claiming the same observed trade volume. Do not aggregate them as independent real fills without a separate capacity allocator. The code does not obtain trades, verify venue FIFO/hidden priority, establish news timing, independently attest timestamps, check official settlement, compute fees, or calculate economic metrics.

No game, quote, settlement, injury, or holdout observations were read for this round's test. **Economic tests: 0; tested cells: 0/32; evidenced real fills: 0.** Fill rate, time to fill, adverse selection, net edge per contract, game/date-clustered CI, multiple-test adjusted p-values and ROI are **not estimable**, not zero. Insufficient data cannot support either a positive or negative maker verdict. There is no strategy promotion.

## Costs and next drill

The public [Kalshi fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf), effective July 7, 2026, gives a zero default maker multiplier with listed exceptions; the ordinary taker formula uses `0.07 × C × P × (1−P)` before its rounding rules. The [fee page](https://kalshi.com/fee-schedule) identifies maker fees on most combos. Exact series, effective date, account, contract quantity and rounding remain to be verified for a future study. The `0.07 × P × (1−P)` calculation is an unrounded stress, not a verified single-contract maker fee.

The existing [round 37 forward preregistration](../round_37/FORWARD_PREREG.md) remains untouched: discovery October 2027–January 2028, validation February–April 2028, and separately gated sealed October 2028–January 2029. Before enrollment, independently document source sequence and trade-side semantics, queue upper-bound and hidden-liquidity coverage, arrival latency, and a shared trade-capacity allocator. The study then needs prospective paper custody, as-known tip and halt records, independently timestamped injury news and final settlement. Apply the fixed 32-cell BY family, date-clustered inference, fee and +1¢ stress, sample gates and independent validation. An unverified crossing is still a 0–1 possible-fill bound, never a proven fill. No current sealed season is inspected.

## Scoreboard and parlay readiness

| Sport / market | New independently graded priced model legs | Model / market log loss | Calibration and paper ROI at authenticated ask |
|---|---:|---|---|
| NBA player props | 0 | unavailable | unavailable |
| Other sports and market types | not studied | unavailable | unavailable |

The previously exposed, selected mixed-sport reference remains **473 legs**, model/ask log loss **0.375 / 0.313**, hit/model/ask **89.6% / 79.8% / 90.6%**; it is not a new OOS sample. New independent graded legs in 75–<85% / 85–<95% buckets: **0 / 0**. This round built **0** paper 750x+ tickets, obtained **0** authenticated combo prices and recorded **0/0** newly settled hits. Whole-day ticket counts, model joint probability, payout-implied chance at actual fill, and fill haircut are unknown. Gross 750x / 1000x payout implies **0.133333% / 0.100000%** before costs; the model-to-fill gap is unknown. Single-leg maker mechanics do not establish joint calibration or a positive combo EV.

Paper only: no bets, orders, RFQs, venue tickets, services, protected datasets, frozen lists or prior preregistrations were modified. Local commits only.
