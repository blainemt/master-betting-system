# Dec 10 loss analysis: DEC10B, GB250, GB500, GB1000 (all settled NO); GB50 and GB100 unsettled at 7:50 PM PT

Source: settlement and leg_grades rows in data/real_kalshi_combos.jsonl (graded by Results & Grading at 6:20–7:20 PM PT) and the placement legs. Lost $8.90 all-in on the 4 settled tickets.

| ticket | leg that missed | side @ ask | raw model_p | final | model_p vs ask |
|---|---|---|---|---|---|
| DEC10B | Anfernee Simons 1+ threes | YES @ 0.83 | 0.854 | 0 | above ask |
| GB250 | Isaiah Joe 6+ assists | NO @ 0.94 | 0.921 | 8 | below ask |
| GB500 | Karl-Anthony Towns 30+ points | NO @ 0.90 | 0.890 | 33 | below ask |
| GB1000 | Mikal Bridges 20+ points | NO @ 0.90 | 0.881 | 20 (exactly on the line) | below ask |
| GB1000 | Trae Young 25+ points | NO @ 0.88 | 0.865 | 26 | below ask |
| GB1000 | Tristan da Silva 2+ rebounds | YES @ 0.87 | 0.852 | 1 | below ask |

Why:
- 5 of the 6 missed legs were bought at an ask above the builder's own raw model probability, so they had no edge at the price.
- 3 of the 5 were NO on star scoring overs (Towns, Bridges, Young). Small-n, but it fits NO-on-a-star-points-over being a fragile leg type: one hot quarter kills it.
- DEC10B's miss was a legit +EV leg (model 0.854 vs ask 0.83) that lost. That's variance, not a rule failure.

Rule that would have avoided them: a per-leg gate of model_p >= side_ask would have removed 5 of the 6 misses. It would also have removed 157 of the 286 legs across the 6 tickets, so GB500 and GB1000 could not have been built at their target multiples. That is the point: those multiples were not available at an edge. The rule is preregistered as H23 in research/market_scout/prereg_2026-12-10_H23_leg_edge_gate.md and gets scored out of sample, not adopted on these 6 legs.


## Update Dec 10 2026 ~9:55 PM PT: GB50 settled NO, GB100 effectively dead (not yet settled)

| ticket | leg that missed | side @ ask | raw model_p | final | model_p vs ask |
|---|---|---|---|---|---|
| GB50 | Sidy Cissoko 4+ threes | NO @ 0.93 | 0.953 | 4 (exactly on the line) | above ask |
| GB100 | Kevin Durant 4+ threes (plus one REB leg) | NO @ 0.89 | 0.900 | YES bid 0.99, not finalized; final stat unverified | above ask |

Both all-edge tickets (0 legs below ask) also lost, so the H23 gate alone would not have produced a winner on this slate. The Dec 10 slate is now 0 for 6 with $9.94 lost; GB100's $1.05 is pending.

New pattern (not a claim, n=2): two misses were NO legs where the stat landed exactly on the threshold (Bridges 20+ points = 20, Cissoko 4+ threes = 4). Kalshi "X+" settles YES at equality, so NO on an X+ market needs the stat to finish at X−1 or lower. Added to H23 monitoring: when scoring H23, report the miss rate of NO legs whose final equals the threshold vs the model's implied mass at that exact value. If the model undercounts that point mass, it overrates NO legs on integer thresholds.


## Final regrade Dec 10 2026 ~11:55 PM PT (leg_grades v3–v5 at 10:18 PM PT; all 6 tickets settled NO, GB100 settled 10:15 PM PT)

**Correction.** The "5 of 6 missed legs were below ask" line above was built on partial leg grades (35–47 legs per ticket still unfinalized). Complete grades: 284 graded legs, 261 hit, 23 miss, 1 void (GB100), 1 unfinalized (GB250). Misses per ticket: DEC10B 1/15, GB50 2/47, GB100 2/39, GB250 7/53, GB500 5/71, GB1000 6/61. Of the 23 misses, 13 had model_p < side_ask and 10 had model_p >= side_ask. Dec 10 total lost: $10.99 all-in across 6 tickets.

Per-leg, realized hit rate vs the side ask paid (in-sample, one slate, legs correlated within games, so SEs below are optimistic):

| group | n | hit % | mean ask % | mean model_p % | hit − ask (pp) |
|---|---|---|---|---|---|
| all graded | 284 | 91.9 | 89.9 | 90.0 | +2.0 |
| model_p >= ask | 128 | 92.2 | 88.6 | 90.5 | +3.6 (SE ~2.4) |
| model_p < ask | 156 | 91.7 | 90.9 | 89.1 | +0.7 (SE ~2.2) |
| NO side | 197 | 92.9 | 90.2 | 89.9 | +2.7 |
| YES side | 87 | 89.7 | 89.2 | 89.5 | +0.5 |
| points (KXNBAPTS) | 72 | 88.9 | 89.8 | 89.4 | −0.9 |
| rebounds | 80 | 92.5 | 90.2 | 90.2 | +2.3 |
| assists | 39 | 92.3 | 90.0 | 89.7 | +2.3 |
| threes | 93 | 93.5 | 89.6 | 89.7 | +3.9 |

What this says (low confidence, n=1 slate):
- The H23 gate direction holds weakly (+3.6pp vs +0.7pp edge vs ask) but the 2.9pp gap is under 1 SE. Not adoptable; H23 stays an out-of-sample test, scored on or after Dec 25.
- Points legs were the only type that hit below their ask. Fits the earlier "NO on star points overs is fragile" note (Durant 30+ =33, Towns 30+ =33, Young 25+ =26, Bridges 20+ =20). Added to H23 scoring: split by stat type.
- Why every ticket lost: leg count, not leg quality. At the realized 91.9% per-leg rate, P(all legs hit) is 0.919^n: 28% at 15 legs, 3.7% at 39, 1.9% at 47, 1.1% at 53, 0.6% at 61, 0.25% at 71. Expected winners across the 6 tickets ≈ 0.36, so 0/6 was the most likely outcome even with legs 2pp cheap. Multiplying a ~2pp per-leg edge over 50+ legs only pays if the per-leg edge is real and the maker's combo price passes most of it through (fill/fair 0.76–1.04 on this wave).
- Threshold equality: 5 of the 14 NO misses finished exactly on the X+ line (Cissoko 3PT 4, Teason 3PT 3, Brooks 3PT 5, Bridges PTS 20, Thybulle REB 6); Kalshi settles YES at equality. 3 of the 5 are threes markets. Model Researcher should check whether the NBA prop model's point mass at the integer threshold is too low for 3PT and REB (a Poisson/negative-binomial check on the model output, not a betting rule yet).

Fix to test out of sample (adds to prereg H23, no new prereg needed for the descriptive splits): score H23 by stat type and side, and log for every NO leg whether final == threshold vs model P(stat == threshold).

**Update Dec 11 2026 ~7:55 AM PT.** The last unfinalized GB250 leg (KXNBAREB-26DEC10DENGSW-GSWDGREEN23-2, Draymond Green rebounds) settled scalar/void in leg_grades v6 (combos row 1207). Totals now 284 graded legs: 261 hit, 23 miss, 2 void, 0 unfinalized. No change to miss counts, the 13/23 below-ask split or any conclusion.

## Note Dec 11 2026 ~11:55 AM PT (wording corrections from Blindspots review)
- The first table (written from partial grades) missed GB250's Tre Jones 2+ assists YES @ 0.93 (model 0.917, final 1). The final regrade above (23 of 284 legs missed) supersedes that table.
- DEC10B Simons: replace "that's variance" with "raw model probability, no calibration logged (p_cal null)". NBA 1+ threes YES legs have hit 217 of 258 (84.1%) against a 79.8% average ask (per Blindspots), so the leg type is not the problem.
- MR-55 found no exact-threshold miscalibration: the model expected 8.2 ties and 20.0 misses among 197 NO legs, against 5 and 14 actual.
