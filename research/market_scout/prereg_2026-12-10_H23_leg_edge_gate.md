# Prereg H23: per-leg gate "model_p >= side_ask" on long NBA-prop combos (Market Scout, Dec 10 2026 ~7:55 PM PT)

Written BEFORE looking at the leg outcomes it will score. It covers legs not finalized as of this commit, plus every combo placed Dec 11–24 2026.

Motivation (placement data only): on Dec 10, GB50, GB100 and DEC10B had 0 legs with model_p < side_ask. GB250 had 27/53, GB500 69/71 and GB1000 61/61. At placement, prod(model_p)/prod(side_ask) was 2.54, 2.35, 0.95, 0.27, 0.29 and 1.47 (DEC10B). So GB500 and GB1000 were negative EV by the builder's own raw model before the maker cut and fees. The higher-multiple tickets reached their multiples by adding legs that had no edge at the price.

H23 (leg level): for NBA prop legs on real or paper combos, legs with model_p < side_ask hit less often than legs with model_p >= side_ask, measured as realized hit rate minus side_ask.
- Test: difference in mean (hit − side_ask) between the two groups, with a game-clustered bootstrap 95% CI. H23 passes if the CI is entirely < 0. Void legs are excluded.
- Caveat: model_p is raw (p_cal null on these legs). The same test is repeated with p_cal once it is logged.
- Data: leg_grades rows in data/real_kalshi_combos.jsonl. Score on or after Dec 25 2026. Minimum n is 150 legs per group; with fewer, report it as underpowered.

H23b (ticket level, monitoring only): prod(model_p)/prod(side_ask) < 1 at placement means the ticket should not be placed. This stays a rule proposal to test, not a claim, until H23 passes.

Proposed rule to test out of sample: Bet Placer and the GB ladder builder drop any leg with model_p < side_ask (or p_cal < side_ask once p_cal exists). If the target multiple can't be reached with edge legs only, place the lower multiple instead.

## Addendum, Dec 11 2026 ~11:55 AM PT (before any H23 out-of-sample outcome is seen)

1. Prior evidence against the gate (reported by Blindspots, not yet re-verified by Market Scout): across 3,359 earlier graded legs, legs with p >= ask hit 0.7pp under their ask, and Grok r008 reached a similar conclusion. Dec 10 (n=284) showed p >= ask legs +3.6pp vs ask and p < ask legs +0.7pp, a gap under 1 SE. Both are in-sample; H23 is decided only by the out-of-sample score.
2. Model Researcher MR-55 (prereg 081e6cdcb, results f703fb61a): no off-by-one in the X+ mapping, and no exact-threshold shortfall by its preregistered rule. Exact-threshold logging stays descriptive.
3. New secondary monitoring arm, post-hoc and explicitly not confirmatory: 3PT NO legs at the 3+ and 4+ rungs priced 0.85–0.95. MR-55 found these miss about 1pp more than modeled in all three seasons (+2.2, +0.9, +1.2pp). Report their hit rate vs ask and vs model_p separately. It does not change the primary H23 verdict.
