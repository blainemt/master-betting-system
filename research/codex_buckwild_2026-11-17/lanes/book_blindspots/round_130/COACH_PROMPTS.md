# Coach as Blaine — round 130

Round 129 tested two penalties and found a repeatable but tiny 20-point log-loss gain on synthetic unconditional outcomes; it did not verify that missing a box score loses a contract. It did not establish an edge against a sized Kalshi ask. Drill the consequence of conditioning on appearance before talking about trading. Its penalty prompts improved robustness, but its settlement prompt still needs a quantitative check; a protected holdout is not a shortcut.

1. What exactly happens when the player does not play?
2. Does conditioning on action reverse the points improvement?
3. Does it change the minutes conclusion too?
4. Does the direct unconditional forecast understate action-only success?
5. Does the two-stage unconditional product understate it even more?
6. Is the conditional forecast trained only on appearances?
7. Are all three models using the same pregame history and penalty?
8. Is there leakage from the appearance label into predictors?
9. Are all observed appearances included, not just successes?
10. Are the two historical seasons consistent in direction?
11. How do Brier, log loss, and calibration each respond?
12. Does the uncertainty cluster all games on the same date?
13. Are repeated players and refitting risk covered by that interval?
14. Have these seasons been searched before?
15. How many other tests competed for attention?
16. Is actual listed-market selection different from the roster proxy?
17. Can we prove nonappearance means a void for this exact contract?
18. Could an early injury settle rather than void?
19. Is the listed ask real, sized, simultaneous and pregame?
20. Does a one-cent price increase consume any supposed advantage?
21. Do fees swamp a small apparent edge?
22. Does a news source post before the maker reacts?
23. Are thin rung prices updated together or independently?
24. Can maker liability change a response despite public data?
25. How does correlated availability affect a parlay?
26. Does product-of-legs misrepresent joint participation?
27. Can settlement differences make a purported arbitrage disappear?
28. Where is the independent prequote forecast ledger?
29. Has anyone verified actual payout, fill size and joint calibration?
30. What would make a 99%-versus-50% claim false?

Ladder 1: Why condition? Some contracts may void DNP. Why does this change the forecast? A quoted action-only contract requires P(event | action), not the unconditional P(action and event). What falsifies practical transfer? Contract-specific settlement, listing selection, or another source of action is different. Drill: compare both alternatives on appearances only, both directions, two endpoints, unmodified pregame predictors.

Ladder 2: Why compare direct and product? A different unconditional method may accidentally be less miscalibrated when action occurs. Why use paired loss? Outcomes and games are shared. What falsifies generality? Repeated player dependence, data defects, model choice, market selection, or opposite signs on new data. Report uncertainty and do not promote.

Ladder 3: Why do books adjust to statuses? Public cheap feeds plus money at risk favor automation. Why might a gap persist? Contract-specific void logic, depth and linked market costs. What kills a pricing hypothesis? Matched timestamps, genuine sizes, later settlements and fees show no advantage. Predictions are local preregistered proposals, not results.
