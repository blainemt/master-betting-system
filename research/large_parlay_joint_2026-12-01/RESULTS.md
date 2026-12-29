# RESULTS — large-parlay joint-probability model vs fill + fees (Dec 1 2026 ~20:50 PT). PAPER ONLY. Promotes nothing.
Prereg + addendum + frozen script + TRAIN-only params were committed before the single TEST look (stamp file `TEST_LOOKED.stamp`). Numbers below are from `results.json` (script `lpj.py test`, `show.py`).
Inputs (sha256 prefix): k_legs 7bc5d3afcb5ca311, sweep2 legs 4c6984a47b51dd33, real_kalshi_combos 978f9a7729e79af3. Day-clustered 95% bootstrap CIs, B=2000, seed 20261201. Nov 28-29 = BARRED, exposed-descriptive only.

## Verdict (confidence: moderate that no edge is detectable here; low that none exists)
**No leg set has model joint > fill + fees that realized a positive ROI with a CI excluding 0, and no model arm beats the ask product on TEST joint log loss with a CI excluding 0 (rule (a)/(b) in the prereg not met). Not powered to prove absence.**
- TEST has 7 days; U1 combos overlap heavily, so effective n is far below the 15,300 combos. TEST real tickets with every leg priced: 8 (0 wins). Real history: 251 settled combos, 4 wins, 0 wins at >=100x (171 combos) and 0 at >=750x (59 combos).

## Data inventory (verified)
- Real combos (Market Scout sweep 2, 264 tickers; first-fill date PT): train 180 (177 settled, 2 wins), TEST 42 (40 settled, 2 wins), barred 39 (34 settled, 0 wins). Payout multiple = contracts/cost. >=100x: 124 / 21 / 26 combos (train/test/barred), wins 0 in all. >=750x: 37 / 5 / 17, wins 0. >=40 legs: 28 / 8 / 8, wins 0.
- Only 96 / 9 / 10 combos have a candle ask on every leg. Fully priced+settled usable tickets: train 93, TEST 8, barred 10. Dropped: 133 no leg ask, 13 scalar/unsettled, 7 no order row. This is why real-ticket joint scoring is **TOO THIN** (TEST: 8 tickets, 4 days, 0 wins).
- Fill price exists for every real ticket (order rows: cost/contracts, fees; fees ~7.0% of cost). **Paper combos have no fill price**: only a modelled fill (ask product x M). Real train M (fill / ask product, medians): 6-10 legs 1.089 (n=15), 11-20 legs 1.462 (n=52), 21+ legs 1.338 (n=21); <=5 legs n=5 (borrowed 1.0). Geometric means are higher (1.16, 1.90, 2.18 for 6-10, 11-20, 21-40 in my exploration), i.e. markup is big and variable. Strategy Lab's own markup experiment is the owner of that question.
- U1 synthetic paper combos (k_legs props, ask 0.55-0.90, one rung per player, seed 20261201): TEST 15,300 combos (6,900 with k>=5) over 7 days; barred 4,800 over 2 days. XG-10 / CL-16 are the closest analogues to a large parlay; k_legs asks cap at 0.90 and are props only (no game lines).

## Fitted dependence (TRAIN only, params.json)
Same-game rho by league (B0 marginals): NBA 0.000 (signed over/under legs cancel), NFL 0.235, NHL 0.095 (n=1,023 pairs, weak); NBA with pregame blowout_high flag True 0.085 (24,842 pairs; log-lik gain 27 vs rho 0), False 0.000. Cross-game same-day rho 0.000 (B0), 0.005 (B2). U2 real legs: same-game 0.04, cross-game 0.02 (3,854 / 74,333 pairs, tiny log-lik gains 0.7 / 3.6).
Pace: no pregame pace feature in the data, NOT tested. Injury: not a dependence term; descriptive only (below).

## TEST (Nov 21-27) leg level (U1, band legs, n=3,705, 104 games, 7 days)
hit 0.692 vs ask 0.720: **hit - ask -2.8 pp [-5.1, -0.7]** (game-clustered). Train was -2.4 pp (n=5,900). Barred: +0.7 pp [-2.8, +4.0]: the sign flips, so the shortfall is not stable across windows.
Mean overround on tickers with both sides listed = +2.8c (n=29,112), i.e. roughly half of -2.8 pp (~1.4 pp) is just the ask/vig, not model error. Devigged base p was available there but the prereg said B0=ask; not changed after the fact.
Model p (B2, saturated p neutralized, 20 legs): Brier minus ask +0.0073 [+0.0007, +0.0150], log loss +0.0185 [+0.0026, +0.0371]: model p is WORSE than the ask at leg level on TEST (also on barred: +0.0087 [+0.0014, +0.0161]). Logit recal B1: -0.0018 [-0.0047, +0.0010] (tie).
Favorite-longshot, relative terms (hit - ask): ask<.2: train -1.5 pp (ask .112 -> hit .096), test -2.4 pp (.111 -> .087, CI excludes 0); .2-.5: -2.1 / -2.1; .5-.8: -2.3 / -3.5; .8-.9: -2.8 / -1.5. Shortfall in every bin; relative shortfall is largest for longshots (-14% train, -22% test) as expected from a flat ~2c cost on small prices. This is a cost/bias on BUYING longshot legs, not a buyable edge.
Injury strings (TEST, n of legs): Active -9.8 pp (n=332, 9 games), Probable -13.7 pp (n=88, 11 games), Not listed -1.0 pp (n=2,771): descriptive, few games, not a model term.

## TEST joint scoring vs ask product (B0,D0), day-clustered (all 15,300 combos / large k>=5, 6,900 combos)
Realized all-hit / ask-product expectation: all 0.841 [0.659, 0.969]; **large k>=5: 233 hits vs 354.1 expected, ratio 0.658 [0.459, 0.843]**. XG-10: 9 vs 30.0 (0.30 [0.04, 0.51]); CL-16: 2 vs 4.9; CL-8 65 vs 108.0 (0.60 [0.32, 0.90]); SG-2 872 vs 993.3; XG-2 896 vs 988.5. So on TEST the ask product OVERSTATES large-combo hit rates by ~1/3; (barred window: 1.09 [0.59, 1.40], large; so again unstable).
| arm (TEST, all / large k>=5) | d log loss vs ask product [95% CI] | calib ratio hits/sum q (large) |
|---|---|---|
| B0 D1 same-game copula | +0.0062 [-0.0002, +0.0177] / +0.0031 [+0.0004, +0.0092] (worse) | 0.608 [0.400, 0.784] |
| B0 D2 + blowout split | +0.0062 [-0.0001, +0.0177] / +0.0033 [+0.0006, +0.0095] (worse) | 0.603 |
| B1 D0 logit recal, independent | -0.0119 [-0.0417, +0.0028] / -0.0033 [-0.0104, +0.0004] | 0.807 [0.582, 1.155] |
| B1 D1 | -0.0101 [-0.0364, +0.0021] / -0.0025 [-0.0084, +0.0002] | 0.767 |
| B2 D0 model p, independent | +0.0199 [+0.0034, +0.0432] / +0.0031 [-0.0063, +0.0179] (worse) | 1.102 [0.675, 1.663] |
| B2 D1/D2 model p + copula | +0.0204 / +0.0033 (worse) | 0.999 / 0.994 |
Reading: the copula terms do not help on TEST (same-game dependence here is ~0 on net in NBA; NFL/NHL have few combos). The only direction that helps point-wise is a shrink of the asks (B1), and it is not significant overall. Subgroup CIs excluding 0 for B1 D0 exist (CL-8 -0.0082 [-0.0221, -0.0005]; XG-10 -0.0026 [-0.0043, -0.0010]), but they are 2 of roughly 70 subgroup-by-arm cells, on 7 days, and **the barred window reverses them** (CL-8 +0.0215 [-0.0004, +0.0434]; XG-10 +0.0126 [+0.0003, +0.0249]). Not a finding.
Counterargument that applies: any recalibration trained on Nov 6-20 and judged on a 7-day window mostly measures regime drift between windows (leg hit-minus-ask -2.4 pp train, -2.8 pp test, +0.7 pp barred).

## Flagged sets: model joint > fill + fees (modelled fill = ask product x train M, +7% fee)
Real-ticket flag (D1,B0 q > fill x 1.07): train 50 of 93 flagged, 1 win, sum q 1.47; TEST 7 of 8 flagged, 0 wins, sum q 0.071; barred 8 of 10, 0 wins, sum q 0.033. Expected wins are far below 1 per cell, so the real-ticket flag test cannot discriminate anything.
Synthetic TEST, k>=5, flagged and realized (hits vs model sum q; ROI per $ at modelled fill+fee, day-clustered):
- B0 D1: 2,137 flagged, **26 hits vs sum q 88.0 (ask-product expectation 61.4)**, ROI -28.9% [-98.9%, +43.6%].
- B1 D1: 776 flagged, 12 hits vs 17.5, ROI +1.9% [-100%, +101.2%] (6 days, UNDERPOWERED, <20 hits).
- B1 D0: 54 flagged, 6 hits vs 5.3, ROI +12.8% [-100%, +404.7%] (5 days, UNDERPOWERED).
- B2 D1 (model p): 379 flagged, 3 hits vs 27.4, ROI -92.3% [-99.4%, -70.5%] (CI excludes 0, negative). B2 D0: 143 flagged, 2 hits vs 13.8, -91.8%.
Counterfactual "fair fill" (M=1, no fee, flag q > ask product): B0 D1 k>=5 4,787 flagged, 118 hits vs 216.2 expected, ROI -36.0% [-83.6%, +17.5%]; B1 D0 1,183 flagged, 37 vs 55.5, ROI +18.0% [-74.9%, +93.0%]. Even with zero markup and zero fees no arm shows a CI above 0.
Winner's curse: flagging where model joint exceeds price selects overestimated joints; realized hits are 30% (B0 D1) and 11% (B2 D1) of model expectation.
Barred (exposed, descriptive): B0 D1 flagged k>=5: 718 combos, 27 hits vs 23.1, ROI -26.0% [-40.7%, -1.4%]; B1 D0: 41 flagged, 3 hits (1 day). No positive result there either.

## Real tickets (U2) joint scoring
TRAIN (in-sample for the copula, descriptive): 93 tickets, 2 wins; expected wins ask product 2.97, D1B0 3.30, FILL-implied 3.23; legsets (ticket x game, >=2 legs) 288 in 127 games: all-hit 141 vs 134.6 under ask product (ratio 1.048 [0.903, 1.190]), copula 136.3 (Brier D1-D0 +0.00008 [-0.0010, +0.0011]): same-game stacking gives no hit lift, in line with Exp 71 and Blindspots (not independently re-derived beyond this).
TEST: 8 tickets, 0 wins, 4 legsets (TOO THIN, numbers in results.json carry no information). Barred: 10 tickets, 0 wins, 12 legsets, 6 hits vs 2.47 ask-product expected (ratio 2.43 [1.52, 5.26], exposed-descriptive, tiny).
U2 leg FLB (hit - ask): train .5-.8 -3.2 pp [-7.2, +0.6] (n=691, 297 games); .8-.9 +1.4 pp; .9-.95 +1.7 pp; .95-1.0 -3.1 pp [-11.6, +4.1] (n=69). TEST bins n<=21, uninformative.

## Questions asked
- How many real settled combos? 251 settled (4 wins). Same-game vs cross-game-only among the 93 priced train tickets: 58 vs 35; >=5 legs 89 of 93; >=40 legs 6. Overall >=5 legs: 243 of 251 settled (173+36+34).
- Does any leg set have model joint > fill + fees OOS? Flags exist (model joint is above the modelled fill for many combos) but none realizes it: see flagged table; the only well-powered flagged sets lose. No positive CI. 
- 750x-1000x: you need ~588,000 (750x) to ~784,000 (1000x) independent tickets for 80% power to detect +10% ROI at 95% (about 784 hits each; analytic, sigma ~ sqrt(M)); at 100x ~78,400 tickets. Real data has 59 combos >=750x, 0 wins; paper-only simulation of the sort above is the only route, but then the fill price is modelled, not observed. Needed to test properly: (1) a pregame snapshot of per-leg bid+ask for both sides (devig), including 0.93-0.99 legs and game lines, at combo build time; (2) RFQ/quote tape for large combos (Strategy Lab Exp 1/2 own this), so the markup M(k) is observed, not inferred from 5-52 tickets per bucket; (3) >= 14-30 days of forward combos with frozen rules.
- Favorite-longshot analysis for large parlays: leg level yes (done above, props only); combo level only descriptively. The combo price vs ask-product markup (which already embeds FLB-type pricing) is Strategy Lab's.

## What this does not show
Does not show an edge exists or that none exists at 750x+. Does not test pace, injury as dependence terms, game lines in U1, ask >0.90 in U1, or any 750x real ticket outcome (n=59, 0 wins, no priced counterparts for most). Real fill prices are for Blaine's placed tickets only (selection: the legs we chose).
Reproduce: `python3 research/large_parlay_joint_2026-12-01/lpj.py fit` (TRAIN, ~2.5 min) then `test` (once; stamp), then `python3 show.py`. Copies of inputs in /workspace/scratch/large_parlay_joint/.
u1_combos_*.csv and __pycache__/ are regenerable; not committed.
