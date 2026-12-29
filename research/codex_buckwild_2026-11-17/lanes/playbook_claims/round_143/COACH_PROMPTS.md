# Coach's questions — round 143

Round 142 uncovered a partial-outcome exposure hazard, a real improvement in the safety of future grading. It did not score an economic hypothesis, establish execution, or make the three cohorts independent. Don't create more backlog. Drill the economics that can be established from already-frozen quotes without opening a result.

1. Can an apparently attractive YES and NO price survive both asks and fees?
2. Are both prices from the same ticker, same capture and same decision time?
3. Is visible size actually an executed fill? No: report it as displayed liquidity.
4. What happens if one leg fills and the other does not?
5. Can a simultaneous two-sided payoff be bounded without assuming a probability model?
6. What if the market voids or pays a nonbinary settlement?
7. Does adding one cent to each side change the bound?
8. Is a 100-cent stressed side executable? Label it infeasible rather than call it a fill.
9. Are fee rounding and minimum fees verified for the actual contract? Treat the formula as a proxy.
10. What can the frozen CBB cohort say about executable edge? Only conditional quote arithmetic until identity and rules are authenticated.
11. Does a wide book mean better or worse calibration? Both directions remain possible.
12. Can a tight book still lose after fees? Calculate rather than assume.
13. Are games or tickers the independent unit? Repeated rungs belong to their physical game.
14. Can one date support a 10-date inference gate? No.
15. Does comparing three overlapping cohorts create three independent replications? No.
16. Have we respected the later all-terminal embargo? Do not query outcomes early or partially.
17. Can 750x implied probability tell us actual joint probability? No.
18. Is a posted multiple a real fill? No; fill haircut must be authenticated.
19. Are we measuring forecast quality? Not without independently frozen forecast probabilities and outcomes.
20. What happens if outcome prices are missing or inconsistent? Exclude and count; don't repair using later data.
21. How many new cohorts may we open when two remain unscored? None until one is graded or explicitly retired.
22. What five missing factors deserve later independent testing? Asymmetric depth withdrawal, time since last book refresh, quote synchronization delay, near-tip roster announcement timing, and official void-rule asymmetry. These are hypotheses, not measurements.
23. Could an orderbook opposite-side bid fail to be a marketable ask by our decision time? Yes, receipt latency and queue changes matter.
24. Can one contract's fee be rounded differently from a batch? Yes; verify dated rules before economic interpretation.

## Three-level drill
Why might a two-sided book look cheap? The marginal quoted prices may be seen in isolation. What else? Buying both sides requires both asks, two fee proxies and synchronized availability. What would make the arithmetic wrong? Mismatched snapshots, void/nonbinary payouts, unverified fees or inability to fill. Test the cost bound using the existing quote-only R137 cohort, report exclusions and feasible stress separately, and treat it as a conditional diagnostic, not a scored settlement hypothesis.

## Candidate [OURS], not registered or enrolled
Near tip, abrupt loss of displayed depth on one side of a CBB total may predict subsequent price movement in either direction, after controlling for the initial width and clock. Falsifier: in a separately precommitted forward sample with timestamped complete books, the prespecified signed difference versus matched stable-depth controls has a two-sided game/day-clustered 95% interval wholly inside ±2 percentage points, or independent validation reverses its sign. This is an unverified idea requiring a future operational prereg, not a new frozen cohort or claim of novelty.
