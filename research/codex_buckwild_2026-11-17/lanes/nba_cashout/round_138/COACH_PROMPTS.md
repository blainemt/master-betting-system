# Coach as Blaine — round 138

Round 137's coach asked for fresh markets but got stuck at a schedule 403: zero eligible decisions, no bid and no sell rule. Its useful work was fixing the timing and denominator, not finding an edge. My drill: test a new, fixed native-price relationship prospectively while building toward the survivor sale comparison. A public book is a display, not a fill; no live-game model or imagined RFQ.

Every question states why → competing explanation → falsifier / test.

1. Are survivor bids too generous? → liquidity demand → dealer knows bad news → fixed sale-minus-hold both signs after settlement.
2. Are they too stingy? → spread and fees → selected sample can skew negative → include every fixed slot and price missingness.
3. Is one sale a strategy? → selection bias → realized loss is not expected value → compare all eligible decisions over many games.
4. Does a survivor need official finality? → stat corrections → void and result delays → exchange final selected-side status, not scoreboard alone.
5. Can we use entry RFQ haircuts for a sale? → different side and liquidity → a maker can withdraw → require native displayed sell bid.
6. Can a combo bid exceed a constituent ask? → YES combo implies selected leg → asynchronous books/voids can fake it → fixed bid-minus-minimum-ask screen with raw times and fees.
7. Could the sign reverse? → normal spread and maker risk → leg book could be stale → report positive and negative differences and overlap depth.
8. Can we sell at that bid? → size may be tiny → bid can vanish before an order → require full one-contract displayed size, never claim execution.
9. Are YES and NO ask conversions correct? → opposing bid defines ask → fixed-point fields or depth units may differ → keep native book and validate schema before economics.
10. Are displayed prices synchronous? → markets can move quickly → sequential GETs create fake inversions → limit whole-set skew, report all requests.
11. Do settlement rules match? → void/cancel may break implication → a single side could refund → label any price violation conditional until rules are proved.
12. Are candidate tickers enough to know game time? → encoded dates are ambiguous → game moves or postpones → independent official schedule and future starts before enrollment.
13. Can an external schedule authenticate finality? → sources can lag → final score differs from exchange result → exchange settlement is decisive.
14. Are we overfitting the roster? → selecting attractive books biases edge → listing itself contains prices → deterministic ticker selection, never adapt to prices.
15. Is one-contract depth representative? → large accounts move price → depth missing at higher levels → only report one-contract display, never extrapolate.
16. Are missing books random? → news or illiquidity removes them → deletions look profitable → retain the full roster and every failed lookup.
17. Do the fees erase a bound? → both legs have fees → rounding can matter → compute proxy on each side and stress a cent.
18. Is the fair joint a product? → same-game correlation → common news and conditional selection → never substitute product for an independently issued calibrated joint.
19. Is one conditional estimate enough? → poorly calibrated on survivors → a lucky hit masks bias → lock forecasts before slot and evaluate across independent dates.
20. Can thousands of overlapping tickets fake significance? → shared games tie outcomes → dates share shocks → transitive game clusters plus date sensitivity.
21. How do we avoid testing until one result works? → family search creates false positives → unrecorded parallel tests inflate it → BH/BY for all planned tests and disclose wider search.
22. Is a large gap really 99% versus 50%? → stale or mismapped price → missing news/void risk → require sized timed executable quotes and forward calibration.
23. Can a 1000x ticket be positive EV? → it needs >0.1% before fees → fill haircut and correlated misses matter → demand a verified quote and independently tested joint.
24. Does an apparent 750x payout survive fill? → posted price differs from maker fill → exit conditions may be worse → do not assert a payout without a real price.
25. Does a local timestamp prove history? → files and clocks are mutable → delayed writes can mimic custody → separately witnessed before-slot provenance for validation.
26. Could missing official finality cause selection bias? → hard-to-settle props remain pending → books may disappear → log finality latency and missingness before outcomes.
27. Could thin depth create a false inversion? → one-sided stale quotes → another leg lacks executable size → require matched one-contract depth on every compared quote.
28. Could one leg's cancel rule break the upper bound? → settlement treatment differs → delayed void becomes refund → audit exact contract rules and exclude ambiguity.
29. Could game start times change after roster freeze? → scheduling disruptions → ticker dates remain unchanged → save schedule and mark altered games ineligible.
30. Could observed quote time cross the first tip? → sequential capture takes time → one game starts mid-fetch → require all responses complete before earliest verified start.

Five new blind-spot candidates, not assertions of universal novelty: option-like dependence of combo exit depth on outcome correction windows; constituent-side refund asymmetry; cross-contract settlement-delay exposure; stale depth persisting through game postponement notices; one-contract bound failure caused by asynchronous NO complement updates. Explicit lane-only scope prevents editing the shared feature universe/playbook; these are retained here.

Chosen drill: pre-register a two-sided survivor sale study and a pregame combo-versus-constituent feasibility screen, capture native prices now if a deterministically selected and scheduled roster qualifies, and report an honest pending result. The screen is exploratory and cannot establish sale-versus-hold profitability or promotion.
