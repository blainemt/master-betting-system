# Maker execution feature candidates (round 132, research only)

1. Unique trade ID and replay/deduplication evidence: duplicate prints falsely consume queue.
2. Sequence epoch and reset markers: a reconnect can invalidate apparent continuity.
3. Decision-to-exchange-arrival latency bound: queue can change before the hypothetical order arrives.
4. Hidden/reserve and priority depth upper bound: visible depth may understate queue.
5. Cancellation/replacement priority: repricing a bid must establish a fresh queue.
6. Trade aggressor side and exact price: only appropriate sells at the target price can consume same-price queue.

All are unvalidated until feed semantics, historical receipt clocks and venue priority are independently documented. None is a model feature or an execution claim.
