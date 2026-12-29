# Coach as Blaine — round 143

R142's nine offline cases hardened arithmetic and overlap clustering, but caller assertions do not verify exchange evidence. No timed survivor bid was captured or graded. Its drill improved failure detection, not the model or economics. R141 exposed timing slippage; carry its per-frame evidence forward without changing the preregistered gate. Do not open a fourth economic cohort while three overlap and wait.

1. Where is the actual sized sell bid, and could a missing bid mean unknown rather than zero?
2. Could a maker's quoted price exceed the remaining payoff or fall below it after costs?
3. Did the earliest settled leg really finalize before the observation?
4. Could an apparently final leg be reversed or voided?
5. Do combo and underlying settlement and refunds actually match?
6. Are YES and NO sides correctly complemented and sized?
7. Is the cheapest remaining leg actually executable at the displayed ask?
8. Is a displayed book a fill, or could it disappear?
9. Does the capture hash match its bytes, or has the file changed?
10. Can a duplicated response hide a missing contract?
11. Can a response for another ticker be substituted without detection?
12. Did each frame finish inside its ten-second elapsed window?
13. Could the run start on time while later frames occur much later?
14. How should clock skew or reversed start/end timestamps be handled?
15. Can partial HTTP errors be confused with an empty orderbook?
16. What if the contract roster silently changes after freeze?
17. Which remaining legs are correlated by a common game or shared lineup?
18. Are transitive game overlaps counted as independent tickets?
19. Does fee rounding erase a positive theoretical spread?
20. Does one-cent adverse stress reverse the result?
21. Can we compare with holding without terminal payout and predecision prices?
22. Is model joint probability fixed before the decision and validated separately?
23. Are coaching, player rest, injuries and late lineup changes reflected before a prediction?
24. Can a stale cross-market ladder show a large gap after execution costs?
25. What happens on game postponement, cancellation, or stat correction?
26. Are NFL game starts staggered enough to produce a partially settled survivor?
27. Are 750x payout and chance measured from an actual quote and calibrated joint?
28. What independent forward date and sample could falsify either sale direction?

## Three-level drill

- Why can a missing book look profitable? A missing response can be misread as a zero. Why might it be missing? HTTP error, duplicate endpoint or malformed bytes. What falsifies a validator that says the frame is complete? A fabricated duplicate endpoint or bad digest must be rejected.
- Why can a formally timed run still mislead? Frames are sequential. Why does it matter? A late frame has a different game state. What should be tested? Record run-start offset, every frame-start offset and elapsed span independently, without silently adding a new exclusion to R140.
- Why is a paper cash-out not yet an edge? A contemporaneous sized bid can differ from settled holding return by chance. Why? Many dependent games and dates plus fees. What evidence would change the decision? Original R140 rules, confirmed settlement compatibility, independent prospective validation and multiplicity-corrected uncertainty.

## Five candidate blind spots, untested

1. API response body points to a different ticker than the requested URL.
2. A duplicated response replaces a different required endpoint while aggregate request count remains correct.
3. A negative per-request duration masks a seemingly short overall frame.
4. A declared frame skew disagrees with the individual receipt timestamps.
5. An on-time run with a late frame is incorrectly labeled as a late-starting run.

These are evidence-integrity hypotheses, not observed market edges. The explicit lane-only scope forbids edits to FEATURE_UNIVERSE and the playbook; the candidate claims are preserved here instead.
