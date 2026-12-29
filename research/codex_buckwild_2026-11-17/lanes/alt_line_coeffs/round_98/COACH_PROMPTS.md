# Round 98 coaching

Round 97 ended without a report or model result; its log correctly identified closed player samples and the side-interaction coherence defect, but asking for clarification did not resolve the actual modeling issue. Round 96 detected degenerate inference but did not supply a coherent side model. Test a precise fix, and do not disguise a synthetic check as basketball evidence.

1. Can YES and NO each be right if their probabilities sum above one? Why not? What contract event defines the complement? What does this imply for every coefficient?
2. Why is side a choice rather than an independent feature of an event? What happens when the opposite side is requested? Can the same event have two distributions?
3. How can we model a stronger matchup association on baseline-favored outcomes? Why is favored-side status knowable before the game? Does swapping requested side change the event probability?
4. Could that proxy equal the requested side interaction? Why not? What selection bias enters an actual side comparison? What additional study is needed?
5. Why count a paired contract once in training? What happens if some contracts appear twice? Does side selection change training weights?
6. What happens when only NO is observed? How do we recover the YES event? How do we test complemented inputs?
7. Can a score leak through a feature timestamp? What if timestamp equals decision? What if it is later?
8. Can label settlement be late? What if it is exactly at a fold cutoff? Why use strict prior availability?
9. Is a prior month sufficient to prevent leakage? What if a late label crosses months? How must the split be enforced?
10. Can one game straddle folds? What could that leak? How should invalid input fail?
11. Can the optimizer silently fail? What error is acceptable? Should nonfinite coefficients be allowed?
12. What if the feature is constant? Is a standardized slope estimable? What should happen instead of inventing a number?
13. Is a model with zero interaction nested? How do we demonstrate equality? Does an additional coefficient improve fit by definition?
14. What happens when base probability equals 50%? Is favorite orientation identifiable? Which fixed rule resolves the tie?
15. Does an extra feature have an independent effect? Could it be collinear with matchup? What does shrinkage hide?
16. How do you protect against closed samples? Why does a different date window not reset the cap? Where was each look registered?
17. Do historical box scores have genuine known-at timestamps? What if they were corrected later? Can fabricated timestamps support an as-of claim?
18. Is a base probability authentic before tip? What if it was fit using later outcomes? What must a historical study document?
19. Can a game-cluster confidence interval prove a market edge? What does it omit? Why do real asks and fees matter?
20. Does a priced 1000x payout imply a 0.1% fair joint chance? What does correlation change? Are actual fill terms available?
21. Could the coach have changed midseason? What observation authenticates identity at decision? Is a current web roster sufficient?
22. Can repeated player appearances share team or calendar shocks? Does game clustering account for all of them? What caveat must remain?
23. Five candidate blind spots: event-orientation errors; unequal duplicate-side weights; base-probability ties; late box-score corrections; side-dependent missingness. Each could make an apparent effect disappear or reverse; none is established here.

Chosen drill: resolve the complementary-probability and duplicate-pair failure of the unfinished interaction pipeline with a synthetic-only, prior-fold evaluator. This does not open a historical look or claim to complete item (c).
