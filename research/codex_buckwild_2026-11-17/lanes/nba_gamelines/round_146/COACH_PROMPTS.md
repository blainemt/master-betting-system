# Coach's prompts — round 146

R145 built a coherent simulation scaffold and five synthetic tests; it did not fit a team model to real records, score a real quote, or estimate an edge. The prompts that asked for execution and independent scoring produced no market result. Drill accurate extreme-tail computation and keep the two existing cohorts sealed; do not pretend a software check is a priced test.

1. Why can 10,000 draws report zero for a possible far-alt outcome, and does that justify zero probability? No; quantify sampling limitation.
2. Could exact Gaussian tails help score forecasts without pretending the Gaussian is calibrated? Test arithmetic on fabricated distributions.
3. Could a heavy-tailed score distribution reverse the apparent far-alt edge? Compare only in a future registered study.
4. Could rest hurt offense or defense more? Both signs must be tested.
5. Does a back-to-back affect a road team differently than a home team, or does the market already adjust?
6. Could travel change performance in either direction after adjustment for body clock?
7. Does altitude matter more when a rotation is short, or is the effect priced?
8. Could a late scratch affect both pace and margin rather than just mean score?
9. Are lineup reports actually available before each captured quote?
10. Do coaches change late-game foul frequency in close games, and does either side benefit?
11. Does a blowout alter the fourth-quarter pace upward or downward?
12. Does recent form add information over a contemporaneous market, or just chase noise?
13. Could opponent matchups reduce effective pace while increasing shooting efficiency?
14. Does home-court advantage change after travel or rest, or has the market adapted?
15. Are spread, full-game total and team-total probabilities internally coherent?
16. Can score covariance create a different same-game joint than the product of marginals?
17. What happens to a ticket's EV when the actual fill haircut is unknown?
18. Does a displayed ask have contemporaneous size and a verified timestamp?
19. Are NO asks native or inferred, and is the inference supported by exact venue rules?
20. Do overtime, ties, voids or pushes change settlement from strict Gaussian tails?
21. Could a feature appear predictive only because its publication arrived after tip?
22. Will clustering by game and date widen the apparent confidence interval?
23. How many adaptive comparisons preceded the new test and what family should correction cover?
24. Can a model beat both ask and midpoint in log loss and Brier, yet lose money after fees?
25. Can a cheaper leg be worse after its own calibration and dependence are considered?
26. Is the prospective cohort independent of tuning and fully settled before grading?
27. How many 750x+ paper constructions have authenticated fill prices and calibrated joints?
28. What evidence would falsify the candidate, and when must it be retired?

## Three-level drills

- Tail accuracy: Why? Rare alt events have too few simulated hits. What else? Even 100,000 draws may miss a real event; exact normal tails can be evaluated without Monte Carlo zeros. What would make this wrong as an edge? A misspecified Gaussian, discrete score rules or wrong inputs; synthetic arithmetic checks establish none of those.
- Shared-score coherence: Why? Margin and total depend on the same score pair. What else? Covariance changes their variance and same-game dependence. What would make this wrong? An in-sample covariance or an invalid positive-semidefinite assumption can generate confident but bad probabilities. Test transformations with constructed covariance only; no outcome access.
- Price threshold: Why? Accuracy does not ensure an edge. What else? Quotes, side-specific depth, fees and fills define economics. What would make this wrong? Stale or nonexecutable quotes and wrong settlement. The existing frozen cohorts stay waiting; no new cohort can be registered while both are open.

Decision: improve an offline analytic normal-tail companion to R145, using fabricated input only; formally report R137 and R139, without unsealing, retirement or a new economic test. No sportsbook, observed outcome or ticket is analyzed.
