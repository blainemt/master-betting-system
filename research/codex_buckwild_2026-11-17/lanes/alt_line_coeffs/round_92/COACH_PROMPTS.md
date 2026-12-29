# Coach prompts: round 92

Round 91 correctly built and tested prior-only player inputs; it did not deliver fitted coefficients. Synthetic feature correctness cannot establish predictive skill. Build the missing chronological evaluator and challenge every possible source of leakage before touching a real cohort.

1. What prevents a result settled after the next fold opens from entering its training set?
2. Why can a date split leak through multiple legs of the same game?
3. What happens when every feature in a fold is constant?
4. Are YES and NO outcomes actually complements at the same threshold?
5. Is the prediction baseline available at the original decision time?
6. Is a baseline probability of exactly zero or one safe for log loss?
7. Do missing features silently become zero?
8. Can a late correction masquerade as an earlier observation?
9. How is the fold's scaling determined without seeing test data?
10. Does the optimizer fit one family at a time against the same offset?
11. Could multiple thresholds turn one game into a false independent sample?
12. Does the bootstrap keep every leg of a game together?
13. Are both directions of failure evaluated?
14. How many statistical claims need Holm correction?
15. Does a confidence interval represent games rather than isolated contracts?
16. Are there enough games to make bootstrap inference informative?
17. Can an evaluation change by perturbing future labels?
18. Can an apparent NCAAB rest feature be inferred from an incomplete schedule?
19. Is a historical coach identity known when the decision was made?
20. Is player form weighted toward players with unusually complete data?
21. What if both sides are included and thereby double-count a game?
22. Can a model-score gain survive an actual ask and fee?
23. Would correlated same-game misses damage a parlay despite a better Brier score?
24. Have we respected closed families, sealed cohorts, and shared-write boundaries?

## Question ladders and chosen drill
- Leakage: why can training lie? A previous month's game may settle in the next month. What else? A game can have multiple leg rows. What would make the split wrong? A training label or same game enters evaluation across the boundary. Drill: enforce settlement availability and game separation in synthetic folds.
- Sides: why can an apparent NO gain be fake? A sign is reversed inconsistently. What else? Baseline p is already side-specific. What would make it wrong? Failing to apply the feature sign to the logit offset. Drill: test mirrored YES/NO data and independent probability calculations.
- Uncertainty: why can one game pretend to be 20? Multiple alternate thresholds share its final. What else? All four families and both scores create multiple claims. What would make confidence false? Row resampling or uncorrected p-values. Drill: aggregate cluster losses and test resampling and Holm adjustment.

Potential blind spots for later study: score corrections issued after final; tournament games on consecutive dates; date-boundary timezone differences; neutral-site coach assignment changes; duplicate alternate contracts with different settlement conventions. None is treated as a predictive result here.
