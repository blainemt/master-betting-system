# Coach review and questions

Round 162 waited for finals and missed available exposed work; rounds 1208–1211 and the NFL props lane have now scored a cap, market shrink and human-factor proxies. The pooled cap was incoherent across 90% and lost to the ask and incumbent; one pooled market shrink also lost to both. More repetition on these same dates is not independent evidence. The next drill is a single sport-adaptive market shrink, with its split, regularization, benchmarks and uncertainty fixed before computation. No promotion from exposed data.

1. Does the 90% tail fail equally across sports?
2. Why might it differ? Player scoring distributions and model construction differ.
3. What else could explain it? Repeated player rungs, prices, and selection vary by sport.
4. What makes the sport story wrong? Differences disappear on new dated games.
5. Can sport-specific fits avoid overfitting? Shrink weights toward the pooled fit.
6. Could sport effects have either sign? Yes, fit within the same fixed bounds.
7. Does the current engine already handle the tail? Compare its actual `cal_prob` on identical rows.
8. Can the market beat us? Record its same-side ask and proper scores.
9. Are prices fills? No, they are archived asks without verified execution.
10. Do fees erase a score improvement? Calculate fixed-population hypothetical costs.
11. Does an extra cent change economics? Stress each eligible ask.
12. Are rung observations independent? No, cluster by ticker-derived event-day.
13. Do clusters solve everything? No, team identity and temporal dependence remain uncertain.
14. How many dates are in the comparison? Report them and date-cluster intervals.
15. Do 70–90% results change? Report them separately as untouched controls.
16. Is the forecast coherent at 90%? A tail-only switch can jump; do not deploy it.
17. Do rungs preserve monotonicity? Not guaranteed with market anchoring.
18. What about NO sides? Include both sides as supplied, avoid claims about rule authentication.
19. Does coaching affect substitutions? Prior proxy is weak, not a direct coaching test.
20. Could fatigue reverse? Yes; previously tested short-rest proxies are too small to conclude.
21. Can hot streak effects reverse? Yes; previously tested streak proxy is exposed and tiny.
22. Does better log loss imply ticket profitability? No, actual price and joint probabilities decide.
23. What would establish progress? Fresh, seal-disjoint, timestamped forecasts and prices.
24. How do we account for selection? Label historical exposure and avoid OOS promotion.
25. Can we hit 750x? We need proven joint probability and actual fill, neither established here.

Five blind spots: sport-dependent tail errors; repeated player-rung weighting; discontinuity at the activation threshold; stale exact-side quote timestamps; sport-dependent fee and spread drag. No new feature is asserted proven.
