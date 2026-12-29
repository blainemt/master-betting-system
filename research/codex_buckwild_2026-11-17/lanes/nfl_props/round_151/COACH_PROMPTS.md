# Coach's board — round 151

Round 150 guarded seals but scored nothing and gave the next grader no new evidence of correctness. Drill a concrete pre-outcome failure mode in existing P4/P5 grading, with synthetic data only; do not pretend that a fixture result establishes an edge.

1. Can short-week fatigue raise or lower efficiency relative to price?
2. Could a receiver injury shift targets either way after the last quote?
3. Does weather change pass volume or alter completion depth in either direction?
4. Could wind also shift rush play share and the opposing team's opportunity?
5. Do fast starts shorten or lengthen passing exposure?
6. Does the game-script distribution differ from its mean?
7. Could quarterback pressure help underneath receptions or suppress them?
8. Does divisional familiarity help offense or defense?
9. Could late travel arrival compound short-week workload?
10. Can substitute offensive linemen change pass attempts in either direction?
11. Are listed player roles and status timestamped before the chosen price?
12. Could quote age overstate the executable opportunity in either direction?
13. Is a NO ask actually available, sized, and attached to the right side?
14. Can a final scalar or void settlement masquerade as a binary result?
15. Are repeated rungs in a game improperly treated as independent?
16. Can selection across hundreds of thresholds manufacture a price edge?
17. Does the last eligible quote occur strictly before kickoff and within six hours?
18. Are both P4 and P5 endpoint boundaries enforced exactly as written?
19. Does a six-hour eligibility screen inadvertently pick an earlier eligible quote when a later one exists?
20. Do fee rounding and the specified +1 cent sensitivity erase an apparent gain?
21. Does a +1 cent stress change selection or only cost on the same cohort?
22. Can a market settlement disagree with its final outcome after corrections?
23. Can overlapping P4 and P5 archives inflate the independent-game count?
24. Are missing quote sizes and stale book timestamps correctly called unknown?
25. Would both winning and losing simulated outcomes be classified correctly?
26. Can a game-cluster interval change sign if all legs move together?
27. Are all selected markets final before an aggregate is released?
28. Does a 750x number refer to an actual maker payout or a nominal illustration?
29. Does correlated same-game exposure help or hurt the joint after the real haircut?
30. What would invalidate our apparent 99%-versus-50% conclusion?
31. Are P4 and P5 already-open tests, rather than permission to open another cohort?
32. Can we exercise a synthetic fail-closed grader without reading sealed rows?

## Question ladders and choices

- **Quote choice:** Why can the wrong row be chosen? Sorting strings, timestamps, or the ask band before choosing the last observation changes the cohort. What else? A post-kickoff snapshot or a stale last quote may be substituted. What would falsify correctness? A small constructed input with a later out-of-band ask and a prior in-band ask, or a post-kickoff row, erroneously enters the sample. Inspect the existing grader and run fixtures only if invocation cannot access a sealed set.
- **Settlement:** Why is a hit ambiguous? Scalar/void or missing result is not a binary final. What else? Dropping only the unresolved legs introduces finality selection. What would falsify release safety? One unresolved selected market yields partial economic statistics. Inspect the code and use a synthetic one-unresolved case.
- **Costs and clustering:** Why can positive raw hit-minus-ask be misleading? Fees and +1c stress can reverse it; dependence shrinks effective sample size. What else? Rung-level bootstrap overstates precision. What would falsify the implementation? Synthetic two-game clusters produce an interval matching independent-leg resampling or fee boundaries differ from prereg. Keep original gate intact; report only what fixtures actually establish.

Five possible blind spots for later research, novelty unverified: quote-band filtering before time ranking; asynchronous quote-side timestamps; game kickoff revision after a snapshot; repeated-rung cluster pseudoreplication; scalar settlement appearing numerically binary after coercion. These are candidate data and modeling hazards, not tested market effects.
