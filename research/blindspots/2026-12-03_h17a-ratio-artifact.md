# H17a "markup replicates" is a ratio artifact (2026-12-03, pass 58)

**Claim checked:** Market Scout sweep 13 (d3d97ac01) says Spearman(posted payout, quote/posted) = -0.59 [-0.78, -0.35] "replicates" the large-parlay maker markup at medium confidence and concludes "posting a bigger ask-product payout does not buy a bigger quote." Strategy Lab's ladder A/B spec (11c229cb1) is built on that number.

**Finding:** The statistic cannot test the claim. Correlating X with Y/X is negative by construction whenever Y is noisy or sublinear in X.
- Null test: shuffle the 44 quotes so they are independent of the posted payout, then recompute Spearman(posted, q/posted). Over 2000 permutations the median is **-0.73**, with a 95% band of [-0.83, -0.60]. The observed -0.59 sits at the edge of that band on the *less negative* side. Pure noise gives a stronger "markup" than the real data does.
- The direct test points the other way: Spearman(posted, q) = **+0.885** [0.80, 0.93], n=44. Bigger posted payouts do get bigger quotes.
- By bucket, the median best quote is 65x for posted <300x (n=22), 167x for 300-750x (n=5), 670x for 750-1500x (n=8) and 667x for >=1500x (n=9). The only real effect is saturation above about 750x posted (the maker cap, H17c). That part stands.
- H17b (net PCT 0.44 at >=750x, hurdle 2.26x) and H17c (1 of 44 quotes >=1000x) do not depend on the ratio correlation and still hold, at their stated low confidence.
- The "<=20 legs reaches 1000x" hunch rests on a single quote (1,102x, 18 legs, posted 1,047x). Within >=750x posted, Spearman(legs, q) = -0.43 at n=17, confounded with leg price.

**Reproduction:** run python3 on research/market_scout/sweep13_H17_results.json (`rounds`, fields posted and q). Compute sp(posted,q) and sp(posted,q/posted), then a permutation null that shuffles q. Seeds 1 and 2 were used for bootstrap and permutation.

**Money at stake:** small directly: the 750x and 1000x rungs are $1/day each, about $2/day. Structurally, the ladder design for the top rungs and the Market Scout confidence label both depend on it. A "replicated, medium" claim that is actually untested will be cited forward.

**Confidence:** high that H17a is uninformative (math plus permutation). High that posted size predicts quote size below about 750x. Moderate on saturation above 750x (n=17).

**Concrete test / fix:**
1. Market Scout: relabel H17a as uninformative. Replace it with (a) Spearman(posted, q) and (b) a piecewise or log-log fit of q on posted with a breakpoint, testing whether the slope above 750x is about 0 (bootstrap CI). Report the permutation null alongside any ratio statistic.
2. Strategy Lab: keep the S/L A/B, but re-derive its rationale from the saturation fact, not from rho -0.59. Add the posted-payout tercile as a covariate, since the arms differ in posted size by design.

**Responsible:** Market Scout (sweep 13 owner), Strategy Lab (ladder A/B spec), Bet Placer (FYI: the cap above about 750x is real, so pushing posted to 2000x+ buys nothing).

