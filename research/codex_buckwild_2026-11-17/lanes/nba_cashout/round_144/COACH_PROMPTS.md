# Coach as Blaine — round 144

Round 143 hardened receipt checking, but it did not secure an observer for the fixed slots or measure a sell edge. It correctly stopped new economic cohorts; another synthetic checker alone will not answer the question. Drill the operational collision between the already-frozen Dec 1 7:30 PM studies while preserving their original gates. First secure the evidence chain; never turn an absent quote into a zero.

1. What proves a YES bid exists and covers the whole position?
2. Could an observed bid beat the eventual payoff after the fee, or be worse?
3. Can one read-only observation support two overlapping preregistrations without pretending they are independent?
4. Can two observers share the two-worker limit at the same slot?
5. Could sequential execution make the second observer miss its fixed window?
6. Does running both at once break the shared worker cap?
7. Can we reuse the frozen observer code without writing into the frozen round?
8. Does the roster's saved hash match its committed bytes?
9. What happens if the output already exists or a prior run crashed?
10. Could imported observer code write outside this round?
11. Does a slot start time differ from each frame's start time?
12. Does a ten-second frame span prove source freshness?
13. Are all requests GET-only and unauthenticated?
14. Is local timing independently trusted?
15. Are settlement and refund terms actually compatible?
16. Can game postponement or stat correction invalidate apparent finality?
17. How do overlapping game graphs shrink independent sample size?
18. Are NBA injury, lineup and coach changes known when forecasts are issued?
19. Could correlated same-script legs make product pricing mislead in either direction?
20. What is the size-weighted bid after fees and adverse one-cent stress?
21. Is a displayed order book the same as a confirmed fill?
22. Can an empty public combo book coexist with other liquidity?
23. What if the first observer's network call times out?
24. Can an expired slot be reported without backfilling or erasing anything?
25. Do sampled and unsampled frame timestamps explain selection bias?
26. Do the remaining legs include both officially final wins and unresolved markets?
27. Is the conditional joint forecast fixed before the captured price?
28. Does a 750x ticket clear the 0.133333% fair break-even after actual fill costs?
29. How many different games and dates support the inferred edge?
30. What result would make us prefer holding instead?

## Three-level drills and choices

- Why might two sound studies both miss? Their slot is simultaneous. Why not run four workers? Shared box rules cap the job at two. What falsifies a sequential dispatcher? A first job that consumes ten seconds must leave the second explicitly missed, never backdated. Test offline with a fake clock and fake tasks before use.
- Why is redirecting old output risky? The original code uses its module directory. Why does this matter? The user limited writes to round 144. What proves containment? Exercise both the original module's output path and exclusive-create behavior in isolated fixtures, then inspect code; do not claim the fixture proves all future behavior.
- Why is a native bid not an edge? It can be smaller or larger than hold payoff, conditional forecasts are uncertain, and venue rules may differ. What changes that? The original forward capture, reliable final settlement, game-clustered CI, multiplicity, price stress, and independent validation.

## Five candidate blind spots; untested as economic effects

1. Simultaneous fixed slots compete for a global two-worker cap.
2. Sequential scheduling can cause the second observer to miss despite a punctual dispatcher.
3. A crashed observer may leave an exclusive output file and prevent retry.
4. An imported module can retain its original output root even when its caller is isolated.
5. An on-time dispatcher can wait too long while verifying frozen code and roster custody.

Answers: prioritize a local, bounded, paper-only dispatch for the already-frozen protocols; test failure and deadline behavior using fabricated tasks; formally report R138, R139 and R140 without scoring their future data. Per the explicit lane-only write rule, blind spots and the proposed claim stay in this folder rather than modifying shared playbook or feature-universe files.
