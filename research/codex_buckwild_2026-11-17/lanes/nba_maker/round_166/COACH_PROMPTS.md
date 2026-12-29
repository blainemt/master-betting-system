# Coach prompts — R166

R165's price-anchored tail correction improved on raw forecasts but lost to ask and incumbent. Its real improvement was showing the raw >90% problem survives on the later dates; it did not prove a price edge. Its three test days and repeated outcomes are too weak for promotion. R1241 extends cap fitting by sport, but its separate sport caps may overfit small samples. Test a prespecified pooled penalty against both directions of the loss difference; do not mistake a tiny exposed improvement for discovery.

1. Why trust 95% after repeated tail failures?
2. Which probabilities are fallback prices rather than actual model forecasts?
3. Does a partial-pooling penalty stabilize small sport samples?
4. Could pooling suppress genuine sport differences?
5. Can the adjustment increase loss despite reducing overconfidence?
6. Are losses clustered by game or player?
7. Are ticker-derived events really games?
8. Were settlements available at the historical decision time?
9. Are observed asks executable at the necessary size?
10. What happens after an extra cent and fees?
11. Does a correction change selections or just describe fixed P&L?
12. Does the 70–90% control remain unchanged?
13. Are thresholds discontinuous and ladders nonmonotonic?
14. Is the model better or worse than the ask?
15. Is it better or worse than the current engine?
16. How many tests have we already searched?
17. Which differences survive cluster uncertainty?
18. Are training and evaluation dates really untouched?
19. Do correlations invalidate a product of leg probabilities?
20. Do any actual fills support a 750x ticket?
21. What evidence would change a NOT_GO?
22. When can a sealed forward cohort be scored legitimately?

Question ladder: Why partial pooling? Separate sport caps can be unstable. Why might pooling help? Earlier sports supply a regularizing reference. What could make this wrong? Different sports can have real tail behavior or the pooled cap itself may be biased. Concrete test: fit each sport cap with a fixed penalty toward the earlier-date pooled cap, evaluate later exposed dates versus the engine and ask, with two-sided paired event-proxy bootstrap and BH. No promotion on this exposed archive. Five further blind spots for later work: time of grade availability, correlated strikes per player, fee rounding, threshold discontinuity and ticker event-identity errors. No claim that these are new discoveries.
