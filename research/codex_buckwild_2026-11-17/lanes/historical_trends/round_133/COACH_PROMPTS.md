# Coach as Blaine — round 133

Round 132's genuine model comparison was useful, but the nine-game altitude adjustment was unstable and the validation estimate got worse. Grade C for a transparent test, F for a practical pricing edge. A tiny, filtered altitude subset cannot teach us the general schedule effect. The next drill needs a bigger pregame-defined population, a fixed historical learning step, and forecast/quote custody for games we have not already observed.

1. Does a road team's previous-day game systematically change the home-win residual after the close already prices fatigue?
2. Why would fatigue matter? Recovery is short; why else? Travel adds strain; what could disprove it? Residuals are zero or reversed after price adjustment.
3. Why might the close already incorporate it? Rest is public; what else? Strength and injuries are priced too; what could disprove incremental value? Validation losses worsen.
4. Why widen beyond Denver? Nine training games cannot estimate an altitude effect reliably; what else? A league-wide interaction might be smaller but more measurable; what would make the comparison invalid? Incorrect prior-game identity.
5. Can the effect go the other way? Yes; estimate both signs and both model-score changes.
6. Can a prior-day positive match establish back-to-back despite an incomplete archive? It establishes a recorded prior game but not schedule completeness; verify duplicates and source quality.
7. What if both teams played yesterday? Keep them in the fixed population; interpretation is average visitor-B2B condition, not isolated fatigue.
8. Does a close price mean an executable Kalshi ask? No; it is only a predictive benchmark.
9. Do not make an OOS claim for seasons previously exposed to the lane.
10. Are training and validation separated by season and are all 2025 onward outcomes excluded?
11. Are duplicated games or dates contaminating the lookup?
12. Are prices valid on both sides and normalized consistently?
13. What happens when training residual is near zero or clips the probability?
14. Does date clustering expose shared slate effects? It cannot eliminate repeated-team dependence.
15. How many tests ran, including ones that cannot be estimated?
16. Does local multiplicity account for adaptive lane history? No; the full count is unknown.
17. What if source changes explain the apparent difference between seasons?
18. Can we capture a new outdoor NFL forecast rather than repeat six familiar games?
19. Is the forecast generated and received at least three hours before the actual scheduled start?
20. What if the game moves, has a roof, or is missing from the forecast window? Fail closed and document it.
21. Are the quote and the forecast timestamped, exact side and strike matched, and sized?
22. Is a displayed ask a guaranteed executable fill? No.
23. How do fee rounding and one-cent stress change break-even?
24. Does any of this establish a 750x positive EV? Not without joint calibration and observed maker payout.
25. Can new data support a market feature before promotion? Only a prospectively frozen independent cohort can.

## Five blind spots proposed, not tested this round

- Recent overtime load within a visitor's previous-day game, not just the B2B flag.
- Postponement-induced travel itineraries versus the published initial schedule.
- Rest discrepancy interacted with first road game after a long home stand.
- Stadium wind gust direction relative to the open ends of the playing surface.
- Wind forecast model update latency relative to sportsbook totals repricing.

## Selected drill and original claim

[OURS, OPEN] The average home-win residual in visitor back-to-back NBA games may depart from a normalized closing moneyline, and an additive correction learned on a prior season may improve or worsen later predictive loss. Falsifier: a prospectively preregistered, independent evaluation excludes a prespecified meaningful residual or shows worse predictive loss. Run a fixed two-sided diagnostic; do not promote on exposed history. In parallel, attempt future outdoor forecast custody and a native exact-side book when the API and remaining lead time permit.
