# Round 93 coaching drill

Round 92 built a walk-forward evaluator, but its fixed-prediction bootstrap ignores model-fit uncertainty and its coefficients have no intervals. That is not a real coefficient result. This round makes the inference machinery less misleading using synthetic games; it does not establish an edge.

1. Are training games independent observations, or are multiple legs from a single game related?
2. Are we resampling games or incorrectly resampling legs?
3. Does every draw refit the coefficient instead of pretending it is known?
4. Is the normalizing scale itself fitted again on each training draw?
5. Are the same sampled games used for every leg from that game?
6. Are YES and NO encoded consistently?
7. Does a sign reversal support the opposite hypothesis as well?
8. Can a future result influence an earlier fold?
9. Can late-known outcomes enter training prematurely?
10. Does the baseline stay unchanged when the feature model changes?
11. What happens when all sampled features are constant?
12. Are omitted or failed fits honestly counted?
13. Does a coefficient per standard deviation change meaning when scale changes?
14. Can the estimate be expressed per original feature unit?
15. Does a model fit on prior months only?
16. Does correlated multi-leg duplication artificially narrow the interval?
17. Is loss improvement calculated on observations not used for fitting?
18. Does a training-only interval include evaluation-sample uncertainty?
19. Do fold-specific intervals imply overall statistical significance?
20. Can we claim a price edge without prices?
21. Can we claim a real result from fabricated cases?
22. Are closed samples and forward seals completely excluded?

Why game clustering? Multiple legs share a game; why does that matter? Leg-level resampling inflates apparent independent information; what can disprove the implementation? Duplicating every row inside each game must leave the bootstrapped estimates unchanged. Why refit normalization? Each training draw changes its estimated scale; what does that make ambiguous? Standardized betas are on changing units; how to compare? Return raw-unit slopes as well. Why hold evaluation games fixed? This isolates training uncertainty; what does that miss? Evaluation sampling and correlated overlapping training sets; therefore do not call the resulting interval a full OOS confidence interval.
