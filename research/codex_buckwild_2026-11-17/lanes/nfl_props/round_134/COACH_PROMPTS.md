# Coach as Blaine — round 134

Round 133 asked a useful role-volatility question but conditioned the sample on current-game rows, so its forecasts cannot be used to judge pregame risk. Its dispersion feature failed; adding another cutoff will not fix the missing-player problem. Drill the selection error directly, and do not confuse a data-feed absence with a verified void or zero.

1. What if the prior target leader is inactive? Both predictable and sudden absences matter.
2. Why did we discard him after the fact? That selects on the outcome period.
3. What if an active player has no target? Feed omission and zero targets can look alike.
4. Could filtering improve prediction anyway? Test either sign, with identical evaluation rows.
5. Does the unfiltered model know who is active? No; this is a proxy, not a lineup model.
6. Are prior three games truly available? Revision times are unknown; flag it.
7. What if QB misses while receiver plays? Count both independently.
8. Does missing QB mean zero receiving? No, preserve observed receiving yards.
9. Could an absent receiver settle void? Yes; do not infer Kalshi settlements.
10. Are these players representatively listed? No; never infer actual contract availability.
11. Does the market price lineup uncertainty? Compare only with authenticated ask and forecast custody.
12. Can excluding missing players flatter calibration? Test its direction rather than assume.
13. Will the effect persist in both validation years? Require it rather than cherry-pick.
14. How big is the physical-game dependence? Cluster by game.
15. How many choices did we test? Account for one predictive and two economic family slots.
16. What about player and team repetition? Game bootstrap alone does not capture it.
17. Is the current season available to grade? It is sealed; do not read it.
18. Is a historical forward replay proof? No; these seasons are exposed development.
19. Could roster turnover change role? Obtain timestamped availability before a forward test.
20. Can we pay the spread and fee? Not without a native sized ask and compatible settlement.
21. What does +1 cent do? Compute only when an actual ask exists.
22. Can a 750x ticket be called +EV? Only with a validated joint forecast and maker payout.
23. Are P4 and P5 independent? No; their captures overlap and remain embargoed.
24. What would break the mechanism? If unfiltered training fails to improve truly forward scoring, drop it.

## Three-level question ladder

Why is a good historical receiver-floor score misleading? Current appearance was used to select rows. What else can it exclude? Injury, zero-target and feed omissions; these have different settlement implications. What would falsify the selection-leak concern as a *predictive improvement*? An unconditional historical classifier fails to beat the appearance-conditioned trained classifier on all preselected rows in later years and a separately registered prospective replay.

Why might a QB absence matter? It changes receiver opportunity. What else? A new passer may target him more rather than less. What falsifies the proposal? Verified QB-inactive status adds no forward log-loss or Brier gain on timestamped roster data; this round does not test that interaction.

## Selection
Test one fixed comparison: train the same baseline model either on every preselected team-game or only on current QB-and-receiver observed games, and evaluate both on the full preselected set. Missing receiver rows count as zero only for a synthetic statistical proxy. Track absence rates and coverage; no market or betting inference.
