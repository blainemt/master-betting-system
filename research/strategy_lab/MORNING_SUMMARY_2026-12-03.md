# Strategy Lab morning summary for Dec 3 tickets (written Dec 3 2026 ~8:40 AM PT). PAPER ONLY.
Sources: HEAD_TO_HEAD_2026-12-03.md (Exp 153), SMALL_LEADS_2026-12-03.md (Exp 154), EXPERIMENT_LOG Exps 144-147, 155-162. Numbers are per $1 staked.

## Strongest counterargument first
No winner exists. Nothing has a positive fee-adjusted return with a CI above 0 on the later forward slice, survives the multiple-comparison correction (leg grid m 3,613, 0 WINNER / 18 LEAD), and has n_days >= 14. The late slice is 10 days. No model-covered graded nights after Nov 29. 0 Dec 3+ tickets were on disk as of 8:10 AM PT. Every "lead" below is either a cost cut on a losing pool or in-sample noise-shaped. Confidence that no ticket shape is +EV today: HIGH (Exp 147: PCT < 1 at every size, 95%).

## Promoted rules
None promoted. Use these cost cuts (they make losses smaller, they do not create an edge):
1. Skip chalk legs (.85-.99) whose ask rose >= 2c in the prior 2-4 h: -5.05c vs -1.68c flat, gap -3.37c [-5.26, -1.62] (21 d; halves 10/11 d too short). Lifts chalk ticket EV +14% to +28%. Confidence it persists: 80%.
2. Prefer tight-spread NBA NO .85-.99 legs (spread <= .02): +3.21c [+1.95, +4.50] vs wide; late +1.89c [-0.08, +3.91]. Tight legs still lose -0.60c. 65%.
3. Enter late (S-2h, not S-5h/S-4h): +0.19c/leg [+0.16, +0.22]. 85%.
4. Fewer, cheaper legs beat long chalk stacks at every target (below). 85%.
5. Bet Placer: log model_floor, target_multiple, slate_date, paper and side_ask on every Dec 3+ ticket. Without them the floor-tier test (Exp 157 v2 scorer) cannot score anything. Old receipts stored the YES ask on NO legs (131 of 131 NO legs on Dec 2).

## Avoid
- Same-game stacks: maker prices them worse, PCT ratio .744 [.555, 1.016] (Exp 147). 85%.
- Same-team NO points pairs: lift .991 [.984, .999], 1,871 pairs (anti-lead).
- NBA NO legs with calibrated p >= .90: -5.83c [-9.85, -1.93]. The model is overconfident above 80%: hit is 2.9 points below p at the 80% floor, 6.6 points below at >= .90 (Exp 144).
- NBA NO high alts (3PM/pts/reb/ast) with cal >= .85: r -2.50c [-4.40, -0.55], n 1,715.
- PRA legs at .90+: 18.8% (YES) and 13.1% (NO) settle scalar on DNP, and a scalar settlement is worth .919 of the ask.
- Do not treat a 73%-hit leg as 80%. Model >= .80 with ask < .80 hits .734 (Exp 146). Use cal >= .80 AND ask >= .80 in ticket math.
- Cost per log-multiplier (Exp 145, wide CIs): NBA .65-.85 = .108 YES / .130 NO; NBA .85-.99 = .204 / .210. Higher-priced legs cost about 2x more per unit of payout.

## Leg count per target: cheap (~.55) vs chalk (.85-.99), EV per $1 [95% CI], no floor (Exp 153)
| target | cheap legs | cheap EV | chalk legs | chalk EV | chalk EV with 2c skip |
|---|---|---|---|---|---|
| 50x | 7 | .661 [.566,.769] | 57 | .300 [.223,.401] | .341 |
| 100x | 9 | .594 [.483,.719] | 69 | .232 [.164,.331] | .271 |
| 250x | 11 | .483 [.381,.604] | 85 | .151 [.098,.233] | .183 |
| 500x | 12 | .311 [.239,.403] | 98 | .080 [.048,.134] | .100 |
| 750x | 13 | .208 [.155,.281] | 105 | .049 [.028,.083] | .062 |
| 1000x | 14 | .139 [.100,.193] | 110 | .031 [.018,.054] | .039 |
Cheap returns 2-4.5x more EV per $1, and the CIs separate at every rung. The 1,000x fill share is the thinnest input (.22-.38 depending on fit).

### By floor
- 70%: cheap legs become "model disagrees with the ask" NO legs at ~.56. EV is 1.30 [.45, 3.27] at 50x and 1.28 [.30, 4.64] at 250x, but there are only 162 legs and this shape can be built on only 18-59% of nights. Earlier tests (Exps 142/145) found no model edge. Too thin to trust.
- 75%: cheap is infeasible (48 legs in 17 nights). Chalk: .307 / .234 / .154 / .082 / .050 / .032 (50x to 1000x).
- 80%: cheap is infeasible (14 legs). Chalk: .302 / .231 / .152 / .081 / .048 / .031.
- 85%: cheap is infeasible (1 leg). Chalk needs 61-120 legs: .291 / .220 / .140 / .075 / .045 / .028.
- Least-bad under the 80% placeholder: use the lowest-ask legs that clear the floor, i.e. the fewest legs. On the Dec 2 17:16 pool that gives 250x = 25 legs (.598 retained) and 500x = 31 legs (.535). 750x+ was infeasible on that pool (Exp 145). The 80% floor adds no EV inside the band: pass-vs-fail +0.35c [-1.5, +2.1] (85% confident). Data says the floor is a no-edge constraint that forces more, pricier legs.

## Pair-packing (IDEA-185)
Two same-direction legs on the same player:
- Lift per pair: cheap YES .55-.75 = 1.088 [1.063, 1.114]; chalk NO .80-.90 = 1.024 [1.015, 1.033]. 90% confident the correlation is real.
- Cheap 50x EV: .852 gross if the maker does not charge for pairs. Net of the same-player charge (x.647) it is .551. Whether the maker charges is untested (~40% that the net beats unpacked).
- Frozen spec SHA befbacc8..., look Dec 17 6:00 AM PT.

## Small positive leads, ranked by strength (all from SMALL_LEADS_2026-12-03.md, checked against Exps 145/147/153/156)
1. **2c rise-skip.** Cost cut. 21 d / 248 games. +3.37c [+1.62, +5.26]. Survives structural m 38. F1 spec SHA c70a757d. Look Dec 17.
2. **Tight-spread gate (IDEA-177).** Cost cut. 21 d / 158 games. +3.21c [+1.95, +4.50]. Late CI touches 0. Frozen SHA cc3cde93. Look Dec 17 6:00 AM PT.
3. **Pair-packing 185/203.** Correlation is real; edge unknown (see above). Next step: IDEA-209 twin-quote test (SHA 1e8c2107).
4. **Cheap-leg shape.** Construction choice, below 1 either way. 17 d / 247 games. Floor-tier scorer v2 is set up for Dec 3+ tickets.
5. **Late entry.** Tiny cost cut. 21 d / 311 games. +0.19c [+0.16, +0.22].
6. **NBA late-lead >= .97 scalp (IDEA-128).** In-sample only, and it is a single in-game leg, not a parlay leg. 37 d / 196 crossings / 0 losses. +1.93c. Loss-rate upper bound 1.86% vs ~2.0% break-even. F2 look about Dec 31.
7. **NBA Q1 total NO.** In-sample, one family. 21 d / 158 games / n 377. +4.31c [+1.50, +6.93], but forward Nov 30-Dec 2 was -4.17c (n 41). Bonferroni p 1. 25% real. Watch spec SHA f158aefa.
8. **Maker-tax drop after Nov 28 (IDEA-208).** Possible cost cut at 500x+. Fill-share ratio 1.085 [.948, 1.250]. 30%. Next look after 20 receipts.
9. **NFL receptions NO < .70.** In-sample, one weekend cluster, 14 games. Late +15.1c [+4.9, +24.3], barred -4.9c. 20% real. F3 about Jan 5.
10. **NCAAB favorites 93-99.5c.** CI includes 0. Holdout +1.36c [-0.29, +2.58], 26 d / 279 games. 25%.
11. **Mid-ask tight legs.** Each leg about breaks even before the fee (h .999 [.987, 1.010]) and loses about 1.5-2c after it. Cost structure, not an edge.
12. **Cheap-anchor arm (IDEA-210).** 50x with 3 anchors = .450 [.369, .544]. Still below 1.

Tested overnight and failed: Exp 155 B2B unders, Exp 156 stale rung / fell-ask, Exp 159 post-OT unders, Exp 160 tier band, Exp 161 spread side / B2B, Exp 162 different-player pair correlation (about zero at the 80% floor).
