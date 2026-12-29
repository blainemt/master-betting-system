# Coach as Blaine — round 136

Round 135 got the arithmetic right but picked a route using the close and tested a within-minute bound that could never prove what happened after the choice. Its prompts demanded clocks and depth, yet delivered neither. Stop recycling a bound as a fill. Drill the next recorded minute, including the cases where the apparent edge reverses; a delayed close still is not an execution.

1. What happens to the cheaper route one minute later? Either it stays cheaper or it flips.
2. Why? Price discovery may persist, or competing liquidity may update.
3. What makes that wrong? Candle close need not be an active, sized quote.
4. Why is the close-selection vulnerable? The selected close happens after earlier minute extremes.
5. What else? A fee can consume a nominally cheaper route.
6. What breaks the comparison? Different settlement and void terms.
7. Does a one-cent arrival penalty wipe out savings, or do they survive?
8. Why only one cent? It is a stress scenario, not measured latency.
9. Why not use fills? None are authenticated in this archive.
10. Do both outcome representations show the same sign or opposing signs?
11. Are dates clustered because multiple games share news and market conditions?
12. What if the sample is selected after the fact? Label it exposed development.
13. Can the alternative update first or the selected route update first? A candle cannot tell.
14. What if the market is closed? Exclude claims of executable trading.
15. What if one market has no next candle? Count it, do not silently impute.
16. What if a next candle is stale carry-forward? Report the uncertainty.
17. Can this be scored against model accuracy? No custodied model forecast is present.
18. Can it prove a 750x payout? No maker offer or joint forecast is present.
19. What is the fair 750x break-even? 0.133333% before costs.
20. What is the fair 1000x break-even? 0.1% before costs.
21. Do we know day-wide ticket counts? No; only report round-created counts.
22. Can 99%-versus-50% be claimed here? No outcome-calibrated real offer exists.
23. What if price selection itself looks ahead? Use only the earlier close for route choice and label the retrospective source selection.
24. Can the next minute overlap tip? Source tips and clock semantics are not authenticated, so do not claim pregame execution.
25. Why not widen the window after seeing results? Freeze one minute and do not tune it.
26. Is a significant mean enough? Both periods, clustered uncertainty, multiplicity and stress must all agree for a developmental lead.
27. What else is missing from true execution? Receipt clocks, quote size, arrival, status and ordered messages.
28. Could a negative selected-route difference be real? Yes, both favorable and unfavorable changes are tested.
29. Is this independent validation? No; dates were already studied and only one completed season is available.
30. What do we do next? Seek a prospectively frozen complete feed and real maker prices rather than promote a retrospective comparison.

## Three-level drill

**Why could apparent value persist?** Different representations may update asynchronously → the earlier cheaper route could remain cheaper at the next observation → compare the same fixed route to its alternative at the following candle close. **What else?** Fees, +1c stress, both winner directions and game/date dependence change the conclusion. **What would make it wrong?** A close can be stale or unsized and the route contracts can settle differently; price persistence alone cannot prove a fill or EV.

**Five blind spots for handoff (untested):** update-arrival ordering versus candle close; quote-size withdrawal at unchanged top; simultaneous book availability; settlement-rule divergence between equivalent routes; clock skew and carry-forward candles. The round-only write boundary prevents editing the shared feature universe. [OURS, OPEN] A close-selected cheaper route can lose its apparent advantage by the next observation; falsify or support it with the fixed two-sided comparison and then independently sequenced future quotes.
