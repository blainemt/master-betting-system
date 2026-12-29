# Coaching board — round 138

Round 137 correctly bounded unknown fills but never estimated a real market edge. The weak point is material: its payoff envelope does not tell us what fraction of ambiguous favorable fills would be required to turn a loss into a gain, and no eligible forward cohort exists yet. This round drills the threshold while keeping the real-economic-test failure visible. No synthetic result can establish a market edge.

1. Where does the apparent spread go when informed sellers choose our fill times? It could be absorbed or survive.
2. Are YES fills more toxic than NO fills, or vice versa?
3. Does −6h information differ from −15m in either direction?
4. Does one cent of price improvement improve edge or worsen queue selection?
5. Does bid+1c cross the midpoint or become marketable?
6. Is a touched ask only a touch, or is it a strict crossing?
7. Can a strict crossing coexist with an unfilled order because of latency or interruption?
8. Could our hypothetical order have altered the later tape?
9. Are stale books making the midpoint look better or worse?
10. Could a queue priority change overturn an inferred fill?
11. What share of unknown favorable orders must fill to overcome certified losses?
12. What if unknown unfavorable orders fill first instead?
13. Does a one-cent stress change eligibility and queue, not only price?
14. What if the exact maker fee is rounded or a series exception applies?
15. Does 0.07 P(1−P) represent a fee stress instead of an authenticated maker fee?
16. What happens to canceled, void, fractional and corrected settlements?
17. Can injuries reprice earlier than our timestamp says, or after it?
18. What does the sample lose when a quote feed goes quiet?
19. Are many player rungs from one game being mistaken for independent evidence?
20. Can a favorable per-fill edge still yield negative or ambiguous per-intention economics?
21. Will the same fixed cell survive independently across dates and both seasons?
22. How many cells were actually attempted, including invalid and missing cells?
23. Can a single-leg maker result say anything about a combo's actual quote? No: separately measure joint chance and fill payout.
24. What evidence would reverse the recommendation? A preregistered, independently replicated positive lower confidence bound after actual fees and one-cent stress.
25. Are we secretly inspecting the sealed 2026–27 NBA season? No; the round 37 protocol keeps it closed.
26. Is a missing cohort evidence of no edge? No; it is failure to measure one.

## Question ladder

- Why can a favorable crossing sample mislead? Fill is selected. Why does selection matter? Unknown winners and losers can fill in unequal proportions. What would make this wrong? An audited, bounded queue/arrival witness with matching settlement and fees. Concrete drill: calculate the exact required fraction of ambiguous positive-payoff orders under favorable and unfavorable assignments of the ambiguous negative orders, retaining an explicit infeasible case.
- Why isn't the threshold a fill rate? It is computed after hypothetical final payoffs are known. Why is that a problem? It selects orders by outcome and cannot be implemented at decision time. What would make it useful? As a sensitivity diagnostic on a legitimately enrolled settled cohort, not as a strategy or estimate.
- Why not score now? The current NBA season is sealed by round 37. Why not use a historical replay? Already exposed rows are not independent validation. What would change this? A genuinely prospective, permitted cohort with immutable preplacement intentions, actual native books, settlement and an independently reviewed gate.

Five additional untested blind spots: simultaneous event ordering across quote/trade channels; fee-rounding interaction with order fragmentation; stale as-known tip revisions; selective feed interruptions during exchange halts; and cross-order interference when several hypothetical bids share the same visible liquidity. These are questions, not observed effects. The lane-only write boundary keeps them here.
