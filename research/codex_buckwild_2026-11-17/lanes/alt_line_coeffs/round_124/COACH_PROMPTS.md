# Coaching review — round 124

Round 123 found no advantage from a college spread matchup interaction. The weak baseline, exposed archive and missing prices leave market value unresolved. Do not window-hop to repeat that test. Round 114 explicitly left the college player-points matchup-by-side question open.

1. What predicts player scoring besides their average? Opportunity and opponent context.
2. Why might opponent context differ across low and high thresholds? Different tails may react differently.
3. What changes that conclusion? A calibrated baseline or noise.
4. Are we measuring an independently selected YES or NO contract? No: only a complementary binary event.
5. Can a model assign both sides probabilities summing above one? Not here: calculate one and complement it.
6. What distinguishes a favored-side proxy from a market-selected side? The former has no market information.
7. Does the feature exist before tip? Only a lagged historical proxy, without verified receipt timestamps.
8. What if yesterday's score was late? Exclude the previous calendar day's scores.
9. Can today's result leak into its features? Test target and prior-day perturbations.
10. Can a bogus player history contaminate features? Validate all player appearances against reciprocal team games first.
11. What if a player did not appear? The analysis conditions on appearing and cannot model availability.
12. Are 10+ and 20+ real quoted lines? They are manufactured thresholds.
13. Does a recent opponent allow more scoring because of pace? Yes; the proxy mixes pace and defense.
14. What if coefficients change with time? Refit only on prior months.
15. Can correlated legs inflate confidence? Bootstrap entire games.
16. Can a surprising finding be due to testing two metrics? Holm-adjust both tests.
17. Is an effect economically meaningful? No economic conclusion without a timed ask.
18. Are fees and one-cent stress known? The formula is known but cannot be applied without prices.
19. Can we claim a market edge or promote? No; exposed, unpriced and retrospective.
20. Does a new season reset the family cap? Never.
21. Does this use another look at a previously tested game sample? Yes; the third and final conservative 2021–22 look.
22. Are sealed outcomes or gates needed? No.
23. What about long parlays? No ticket EV or fill rates can be computed here.
24. What blind spots deserve later work? Dated player availability, role minutes, venue, team pace, opponent position assignments, and stat corrections; all require separate timely data and eligible protocols.
25. What should be drilled next? A precommitted priced forward cohort with a stronger baseline, subject to the ledger and embargoes.
