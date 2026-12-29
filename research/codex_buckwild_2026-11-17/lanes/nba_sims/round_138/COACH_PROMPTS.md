# Coach as Blaine: round 138

R137 captured native prices but substituted stale minutes and two arbitrary midpoint nudges for a genuine independent simulation. It produced no outcome-scored gain. Drill a model whose predictions do not consume the quote, keep stale inputs visible, and require an independently settled game sample. R137's prompts exposed custody and liquidity but did not yet deliver calibration or a valid simulator.

1. Where does a player's scoring rate come from, and can last season mislead us?
2. Why assume prior season scoring persists after trades, age or role changes?
3. Does the input establish current injury status? If not, how do we label the gap?
4. How could stale projected minutes bias either way after a scratch or promotion?
5. Are all players priced, or only names that happen to match old lineup data?
6. Can a player name match the wrong person or team?
7. What happens when old and current team codes differ?
8. Are minutes genuinely uncertain rather than a single point estimate?
9. Does a blowout reduce correlated minutes across a team?
10. Could overtime increase minutes for players on both teams?
11. Is points dispersion larger than a Poisson distribution?
12. Can shared game pace create correlated points?
13. Is our shared factor actually estimated or only an assumption?
14. Can simulated marginals beat a sized ask in both score and cost?
15. Could the ask itself be biased upward by the spread?
16. What does midpoint versus ask reveal about spread costs?
17. Do we measure both directions, rather than search for one winning sign?
18. What if a player appears but plays very few minutes?
19. How does a void differ from a losing binary result?
20. How much depth exists at the observed price, and does it persist?
21. What if we move the entry price by a cent and recompute the fee?
22. Are several props in one game independent evidence? No: cluster games.
23. Have other rounds already seen this slate's quotes?
24. How many tests were run, and what broader adaptive search remains uncorrected?
25. Would a positive point estimate survive a genuinely separate future slate?
26. Can a 750x payout be estimated without an actual permitted quote? No.
27. Can one longshot hit certify expected value? No.
28. Where do projected 95% tails fail, and how many independent games support them?
29. Can MC uncertainty obscure a one-cent decision? Show standard errors and avoid claiming accuracy beyond them.
30. Does the market already know all the role information? Test against actual price, not a story.

Selected drill: simulate prior-season scoring rates with a fixed shared game shock and projected-minute uncertainty; freeze a forward cohort and compare with actual asks and mids after authentic binary settlement. This is an intentionally transparent prototype, not a calibrated full NBA model.

Question ladder: Why can minutes matter? Opportunity scales with playing time. Why might that fail? Projected minutes can be stale and per-minute production varies with role. What would refute an edge? A two-sided, game-clustered comparison showing no independent improvement against the saved native ask after fees and +1 cent. Why a shared pace shock? Teammates face the same game environment. What else? Rotation substitution can create negative dependence. What would make the joint model wrong? Actual settled same-game outcomes displaying different dependence; no parlay promotion without an independent test.

Five new candidate blind spots (novelty relative to the entire repository unverified): (1) pregame roster lookup ambiguity after a two-team trade; (2) missing projected minutes selectively censoring paywalled players; (3) same-game pace shock coupled to asymmetric blowout substitution; (4) false precision from converting historical minute.second clocks; (5) void rules correlated with the injury signal that also controls availability. These remain OPEN, not modeled facts.
