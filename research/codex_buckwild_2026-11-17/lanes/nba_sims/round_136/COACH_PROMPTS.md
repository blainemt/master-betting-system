# Round 136 — coach myself before choosing the test

Round 135: the fixed prior-box disappearance proxy did not improve the selected-player synthetic forecast and flipped by season. It did not verify absences, venue prices, a simulator, or an edge. Its self-prompts led to an actual two-direction test and independent rescore, but did not resolve roster and availability contamination. Drill that weakness; do not relabel a missing box as an injury.

1. Can we independently establish who was actually unavailable before tip?
2. What timestamp proves that information was available before a decision?
3. Are designation records versioned, or only overwritten latest status?
4. Can a return from injury be distinguished from a collector gap?
5. Is the roster independently complete on the team and game date?
6. Do player identifiers and teams match across feeds without hindsight?
7. Are player minutes recorded as seconds, decimals, or whole-minute floors?
8. Can we verify the official clock and appearance count independently?
9. Does a target's role change when a specific teammate is out?
10. Might spacing collapse instead of usage increasing?
11. Does one game's absence persist to the next game?
12. Does the adjustment work in both directions and both seasons?
13. Is the target's own pregame availability known?
14. Are nonappearance and void outcomes being conflated?
15. Can we separate estimated minutes from scoring rate?
16. Does shared game pace induce correlation between players?
17. Does opposing team blowout risk reduce both stars' minutes?
18. Are long-rung Monte Carlo standard errors small enough?
19. Was every exact-side Kalshi ask executable with enough depth?
20. Is the market baseline recorded before tip rather than reconstructed later?
21. How do fees and one extra cent change the value?
22. Did we freeze the rule before validation and before the actual games?
23. How many neighboring features and past tests were already tried?
24. Would date and game clustering change the inference?
25. Can a synthetic historical signal survive genuinely prospective scoring?
26. Does a real maker quote pay 750x after fill haircut?
27. How many ticket attempts and settled outcomes are independently recorded?
28. If the data cannot identify absence, can we quantify a strictly past-box persistence proxy instead?

## Three-level drill
- Why did the absence proxy fail? It could mix persistent and returning players. What else? Clock/feed gaps, trades and genuinely offsetting role effects. What makes that wrong? The most-used player may show no different next-box scoring signal even when disappearance persists across earlier boxes. Test a fixed persistence transformation on strictly lagged historical boxes; never call it verified injury.
- Why not assert a market edge? Historical boxes have no paired, timestamped, executable native asks. What else could break the inference? The contract may void rather than settle as synthetic zero. Falsifier: prospective forecasts matched to exact-side priced contracts with authenticated settlement and positive out-of-sample proper-score and cost performance.
- Why not claim a successful correlated ticket? Marginals don't determine the joint, and listed multiple is not an authenticated fill. What else? Dependence and maker haircut may move in opposite directions. Falsifier: fixed joint forecasts and genuine timestamped quotes assessed on later settled paper observations.

Five new candidate blind spots (all untested): travel-related availability designation delays; player-ID transfer occurring during a team change; rotated second-unit lineups altering offensive rebound opportunities; opposing backup center foul trouble changing rebound distributions; reporting-source clock resolution shifting across seasons. The one selected test and exact split are fixed in PREREG.md. No promotion on historical replay.
