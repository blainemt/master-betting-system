# Ladder A/B forward spec (750x and 1,000x rungs): exploratory, pricing structure only

Written Thu Dec 3, 2026, ~2:25 PM PT, by Strategy Lab, from Market Scout sweep 13 (H17). Not a formal prereg (registry has 8 open). This lab cannot send RFQs; Bet Placer (or an RFQ-cleared owner) would run it. Not an edge test.

## Source facts (Market Scout, 44 scored RFQs Dec 2-3)
- Rationale (REVISED Dec 3 2026, see Revision 1 at the bottom): quotes saturate above about 750x posted. Median best quote 670x for posted 750-1,500x (n 8) and 667x for posted >= 1,500x (n 9), against 65x for posted < 300x (n 22). The earlier rationale, Spearman(posted, quote / posted) = -0.59, is a ratio artifact (shuffled quotes give a median of -0.73) and is NOT evidence; do not cite it.
- 1 of 44 quotes reached 1,000x (1,102x on an 18-leg ticket posted at 1,047x). Largest of 27 fills: 779x.
- Leg count at the same posted payout: pooled rho -0.54, low, confounded with leg price. Inside posted >= 750x, <= 20 legs median quote 714x vs 588x for > 20 legs (n 6 vs 11), also LOW.

## Arms (for rungs 750x and 1,000x only)
- S: <= 20 legs, posted ask-product payout 1.0-1.4x the target.
- L: usual 30-60 legs, posted at >= 2x the target.
- Same slate, same leg pool and same day for both arms. Assign arm per RFQ round by alternation (S first on even rounds, L first on odd), not by choice.

## Confound to control or report
Leg price differs between arms (S needs lower-priced legs to reach the target in <= 20 legs). Log mean leg ask, min model P, and leg count per RFQ. Report quote / posted split by leg-price tercile as descriptive only.

## Scores per arm
1. Best-quote multiple (median, bootstrap CI by night).
2. Quote / posted (median).
3. Rate of best quote >= target (Wilson CI).
4. Added by Strategy Lab: net payout per $1 at the quote vs the ask-product, i.e. hurdle = ask-product / quote after fee (Market Scout's 2.3x number), so a higher quote at a worse leg price is not mistaken for a gain.

## Sample and decision rule
- Minimum 15 RFQs per arm per rung (60 total), at least 5 distinct PT nights. Quote-only RFQs preferred; if fills are made they are $1 tickets under existing rules.
- Power: with 15 per arm, only a large gap in target-hit rate (roughly 0.5 or more) is detectable. A smaller gap is reported as inconclusive, not as no difference.
- Pass for S as a cheaper way to hit the rung: lower one-sided 90% bound of (rate_S - rate_L) > 0 AND median hurdle for S <= median hurdle for L.
- Even a pass only says S is a cheaper way to buy the multiplier. It does not make any 750x+ ticket +EV: the break-even true joint is still about 2.3x the ask-product.

## Boundaries
No change to the builder, engine, FITTED_MARKUP, tickets or live model from this lab. No RFQs, orders or rest bids from this lab. Overlaps IDEA-209 (twin quotes) and IDEA-217 and needs the same clearance.

---

## Revision 1 (Thu Dec 3, 2026, ~3:35 PM PT, Strategy Lab; supersedes the rationale line and adds a covariate; not frozen, no RFQs sent)
Why: Market Scout (commit a68b3a3d4) and Blindspots showed the -0.59 statistic is a ratio artifact: when q is noisy or flat in posted, correlating posted with q / posted is negative by construction. Shuffling q across rounds gives a median -0.73 [-0.83, -0.60]. The direct statistic, Spearman(posted, q) = +0.884, says the maker pays more when posted is higher, up to a point.

Verified by Strategy Lab (Exp 170, `exp170_PREREG_ladder_saturation_check.md`, `exp170_ladder_saturation_check.py`; rounds re-derived from `safe_leg_requote_log.jsonl`, exact match to sweep 13's 44 (posted, q) pairs through the 2:51:50 PM PT log row; Dec 2-3 = 2 days, 44 rounds, so TOO SHORT by IDEA-56 for anything but descriptive use):
- Spearman(posted, q) +0.884 [0.792, 0.931]. Ratio statistic -0.59 [-0.77, -0.34] reproduced; shuffle null median -0.728, 95% [-0.827, -0.601]. The ratio statistic is inside its own null.
- Median best quote by posted: < 300x 65x (n 22); 300-750x 167x (n 5); 750-1,500x 670x (n 8); >= 1,500x 667x (n 9). 1 of 44 quotes >= 1,000x (1,102x). Max quote 1,102x.
- Slope of log q on log posted: below 750x 0.78 [0.54, 0.88] (n 27); at or above 750x -0.02 [-0.70, 0.29] (n 17). Prereg rule (CI upper < 0.5) = SATURATED, confidence LOW (n < 30, breakpoint 750x chosen after seeing the data).
- Out-of-sample read: 14 rounds were logged after Market Scout's 44 (Dec 3, G/H/I/J grid tickets). Only 2 are >= 750x posted: 1,531x posted quoted 455x, 1,068x posted quoted 200x. Both sit below the ~670x level. With them (58 rounds, n 19 above 750x) the slope CI is [-0.51, 0.57], verdict INCONCLUSIVE by the same rule. So saturation is consistent but not firmly shown.
- Differences from the notes: Spearman(legs, q) inside posted >= 750x is -0.41 here (n 17), not -0.43 (tie handling). Legs split (<= 20 vs > 20 legs) 714x vs 588x, n 6 vs 11, matches. Neither supports a leg-count rule; it is confounded with leg price.

New rationale for the A/B: if quotes flatten near 670x-830x above ~750x posted, posting >= 2x the target (arm L) mainly raises posted size, not the quote. The test is whether a lower posted size (arm S) gets the same or better quote per posted payout, and whether the 750x rung and 1,000x rung are reachable at all. At the 1,000x rung expect target-hit rates near zero in both arms (1 of 44 so far), so that rung will mostly return INCONCLUSIVE on score 3; scores 1, 2 and 4 still read.

Covariate added: posted-payout tercile. The arms differ in posted size by design (S about 1.0-1.4x target, L >= 2x), so raw S vs L mixes leg count with posted size.
- Terciles: cut points are the 33.3 and 66.7 percentiles of posted payout pooled over both arms within a rung, computed once the rung's rounds are in (no peeking at quotes; edges use posted only). Reference only: the Dec 2-3 pooled cut points were 144x and 1,032x, which is below the forward arms' range, so forward edges will be much higher.
- Report every score (best-quote multiple, quote / posted, target-hit rate, hurdle) within each tercile and arm, with n.
- Stratified comparison: in each tercile with at least 4 rounds per arm, the difference rate_S - rate_L and the median difference in quote / posted; combine over estimable terciles with Mantel-Haenszel weights n_S x n_L / (n_S + n_L); 90% bootstrap CI resampling nights within tercile. A tercile with fewer than 4 rounds in either arm is listed NOT ESTIMABLE.
- Overlap warning (design problem, not fixed here): because S and L are separated by posted size, the terciles may contain almost only one arm each, so the stratified comparison may be NOT ESTIMABLE in all or most terciles. If fewer than 2 terciles are estimable the report says "S vs L is confounded with posted size" and the raw pass rule below cannot be read as a leg-count effect. A fix is a third cell, for the owners to choose: L-legs at S-sized posted (30-60 legs posted at 1.0-1.4x target). This lab does not decide that and cannot build or send it.
- Pass rule change: the original pass rule stays as the raw headline. Add: when at least 2 terciles are estimable, the Mantel-Haenszel rate difference point estimate must be >= 0 and its lower one-sided 90% bound must not be below -0.10; otherwise the pass is labeled "confounded, posted-size effect not separated". Confidence in any pass at n 15 per arm per rung stays LOW.
- Unchanged: H17b hurdle about 2.26x (median net PCT 0.44 on 17 rounds at posted >= 750x) and H17c (max quote 1,102x), boundaries below.

