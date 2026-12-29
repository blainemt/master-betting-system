# Coach's drill — round 141

Round 140 improved a weak model but still lost to the ask and did not establish a forward edge. It answered the equation and calibration questions; it did not validate execution, model custody, or a joint payoff. Grade: useful negative evidence, not a winning system. Drill real priced contracts with a sample size that can actually reach the preregistered gate.

1. Where does our model beat a priced market after fees?
2. What if it loses in the opposite direction?
3. Does the ask exist with visible depth?
4. Can two displayed sides actually fill simultaneously?
5. Are the contract rules and overtime treatment identical?
6. Could a void invalidate the apparent joint floor?
7. How many independent games, not correlated legs, do we have?
8. Is the planned discovery sample large enough to run the registered test?
9. Did we pick a rung by looking at its price and overfit the screen?
10. Can we fix the selection rule before seeing a fresh quote?
11. What happens if fees are a cent higher?
12. What happens when each leg costs another cent?
13. What if the maker reprices when we try to fill both?
14. Is the underdog side systematically different from the favorite?
15. What if favorite size interacts with market width?
16. Does a late injury change both legs at different speeds?
17. What if the team identity or period is mismatched?
18. Does the quote predate tip by enough time to be useful?
19. How does the price compare with the independently forecast probability?
20. What if there is no reliable probability at all?
21. How many distinct hypotheses did we try before choosing this one?
22. Does the result survive game clustering and date variation?
23. Are we mistaking a price relationship for observed profit?
24. What happens to a large parlay when maker payout is capped?
25. What joint chance would 750x or 1000x require?
26. Can another researcher reproduce the receipt without querying results?
27. Which frozen cohort is eligible for analysis today?
28. Why not just wait until its seal opens?
29. What would falsify this idea instead of explaining it away?
30. What precise drill comes next if the test fails?

Five unverified blind-spot ideas: synchronized order-book update skew; half-point strike label revisions; mirrored sides with unequal settlement timing; spread-rung depth cliff; simultaneous two-leg fee rounding. These are proposals, not established features.

Three-level ladder: Why test cross-market pairs? Logical nesting creates a known state-by-state payoff relation. Why may that fail economically? Both asks, fees, asynchronous books and fill slippage consume the floor. What would make our apparent edge wrong? Nonidentical settlement, stale depth, selecting only the cheapest rung after seeing quotes, and multiple correlated contracts in a game. Fixed test: choose the rung closest to 5.5 by rule, retain both directions, and test actual settled paper pair profit with game clustering, two-sided correction and +1c stress. No outcome is needed to establish that the prior study's per-direction maximum of 43 games cannot meet its 100-row discovery gate.

Scope: the explicit round-only instruction prevents edits to FEATURE_UNIVERSE.md and playbook files; new ideas and their falsifiers are recorded here. The specific instruction against reading data/real_bets overrides the coaching file's instruction to read real-bet records.
