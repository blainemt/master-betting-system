# Coach as Blaine: round 132

Round 131 did the basic replay drill, but did not establish a single real fill. Its 26 fixtures and grid only check synthetic mechanics. Grade: useful guardrails, no economic improvement. Stop treating a quote crossing as money made. Drill execution evidence and its failure modes before taking the forward study into the market.

1. Where exactly are we in the queue? Demand price-level depth at decision.
2. What if a cancellation removed someone ahead? Ignore it for conservative evidence.
3. What if a trade was at a different price? Do not count its size at our limit.
4. What if the taker bought instead of sold our side? Reject it as fill evidence.
5. What if a trade happened before our hypothetical order? Do not count it.
6. What if two events have the same timestamp? Require provable sequence ordering.
7. What if a sequence number skips? Censor before the unverified event.
8. What if a heartbeat is missing? Censor before the gap.
9. What if an order was instantly marketable? Exclude it, not a maker fill.
10. What if the last quote is stale? Exclude it.
11. What if the market halts? Stop before the event, do not invent a fill.
12. What if a game starts early? Use as-known tip and independent halt evidence, and call unresolved risk out.
13. What if a trade occurs exactly at expiry? Exclude it under the frozen interval.
14. What if quantity is fractional, negative, missing, or malformed? Fail closed.
15. What if both sides differ? Test YES and NO symmetrically.
16. What if we move the bid a cent? Recompute queue and passive eligibility; do not reuse the original queue.
17. What if orders improve the bid? The initial queue at that price can be zero only with a complete depth snapshot.
18. What if visible depth excludes hidden or priority orders? Require documented venue semantics; otherwise no proven fill.
19. What if there are multiple orders at one price? Do not count correlated hypothetical decisions as separate queue capacity.
20. What if same-game news drives every execution? Record observable receipt times, never infer news causality.
21. What if a favorable return only shows up after choosing a cell? Keep all 32 planned tests and BY correction.
22. What if maker fees change? Keep a documented account-specific fee and taker-fee stress.
23. What if we invent a result from examples? Synthetic checks are software evidence only.
24. What if even a real maker edge won't transfer to a 1000x parlay? Require actual combo quote and calibrated joint probability.
25. What would make this wrong? An incomplete trade tape, priority rules differing from FIFO, missed hidden orders, or clocks without a common order all invalidate the execution certificate.

Three-level ladder: Why does midpoint calibration not guarantee a maker profit? Because fills are selected by later information. Why can't a price crossing establish that selection? It says nothing reliable about queue priority or missing events. What makes the order defensibly filled? A complete, sequenced level-by-level taker tape that consumes a conservatively bounded queue plus our contract, with documented priority, before expiry. What could falsify the certificate? An omitted execution, an unseen priority order, a sequence/coverage break, or unverified feed semantics. Test both exact-queue and beyond-queue cases, both sides, and deliberate stream failures using only artificial data.

Five new execution blind spots: duplicate trade IDs; exchange sequence reset on reconnect; order arrival latency versus decision timestamp; hidden or reserve liquidity priority; cancellation/replacement priority loss. Keep these in this round's local feature list because shared files are outside this lane's authorized write scope.
