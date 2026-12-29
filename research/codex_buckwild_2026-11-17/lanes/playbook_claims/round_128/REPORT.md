# Head coach: stop treating an interval as a betting edge

Round 127 correctly showed the previous absolute-error interval undercovered for nonzero effects. Its weakness was stopping without a replacement and without measuring detection power. This round tested a different estimator with unequal player counts, nested ladders and shared game and day shocks. The drill failed the interval screen: the new intervals overcovered, especially at the null, and detection of a 4-point calibration shift was weak. Next drill: derive and preregister inference appropriate to a squared-error contrast near zero, compare a fixed unequal-sample design with a fixed larger-sample design, and evaluate power as well as coverage before touching market outcomes.

**Verdict: NOT_GO for this percentile-bootstrap interval as a generally calibrated 95% procedure; NEEDS_FORWARD_DATA for claim C1.8; NOT_GO for model promotion.** Confidence is high that this procedure fails the specified synthetic screen; applicability to real markets is unknown. This is an alternative squared-calibration estimand, not the frozen absolute-ECE claim, and gives no evidence of a real spread-width effect.

[Coaching](COACH_PROMPTS.md) and [preregistration](PREREG.md) were committed as `6dc274670` before synthetic generation. Each scenario has 600 simulated datasets, each with 48 independent days, 96 games and 864 players. Each player contributes three nested outcomes (2,592 leg observations). The protocol incorrectly called the player counts 864 observations: 288 and 576 are players, so multiplying by three yields 864 narrow and 1,728 wide observations. The code implements the design, not the mistaken observation count.

The estimator compares the average of three **squared** group calibration residuals, debiased using products of distinct days. Dates are resampled as whole clusters; a game, its players and rungs stay together. The known truth is 0 or ±0.0016 in probability-squared units, corresponding to a 4 percentage point miscalibration in one group. The results are synthetic:

| Scenario | True contrast | Mean estimate (Monte Carlo SE) | 95% interval misses truth | 95% Wilson CI for miss rate | BY q |
|---|---:|---:|---:|---:|---:|
| Both calibrated | 0 | −0.000061 (0.000053) | 2/600 = 0.33% | 0.09%–1.21% | 2.99×10⁻¹⁰ |
| Wide shifted +4 pp | +0.0016 | +0.001529 (0.000090) | 19/600 = 3.17% | 2.04%–4.89% | 0.0711 |
| Narrow shifted +4 pp | −0.0016 | −0.001707 (0.000106) | 16/600 = 2.67% | 1.65%–4.29% | 0.0175 |

All three two-sided exact tests of 5% noncoverage pass the prespecified BY deviation threshold (m=3); the deviation is **overcoverage**, not undercoverage. Null coverage is 99.67%, above the 99% failure bound. For the wide-shift scenario, 17/600 (2.83%) intervals excluded zero in the correct positive direction; for the narrow-shift scenario, 41/600 (6.83%) excluded zero in the correct negative direction. Each shifted scenario had one rejection in the wrong direction. No interval was invalid. These are finite-simulation estimates with Monte Carlo uncertainty, not evidence of actual odds or profit.

[Study](study.py), [results](results.json), and [arithmetic checks](verification.json) are included. The independent check recomputed exact p-values, BH/BY, Wilson intervals and sample counts, and checked the cross-day pair identity; it did not rerun the simulation or audit random-number generation. Conditions are fixed, with only 48 independent days, three price bins, one chosen dependence structure and 500 bootstrap replicates. The unequal group sizes and nonlinear boundary limit extrapolation.

## Market scoreboard and ticket readiness

| Sport / market | Model vs market log loss and calibration | Paper ROI at ask + fee / +1¢ |
|---|---|---|
| NBA/NFL/NHL props | No newly scored real observations; unknown | Unknown / unknown |
| Other sports and market types | Not tested | Unknown / unknown |

Previously exposed selected mixed-sport reference, not this round's validation: 473 legs, model / ask log loss 0.375 / 0.313, hit / model / ask 89.6% / 79.8% / 90.6%. New independent model legs in the 75–<85% / 85–<95% buckets: 0 / 0. Round-built 750x+ paper tickets / authenticated maker prices / demonstrated positive EV / settled / hits: 0 / 0 / 0 / 0 / 0; whole-day counts unknown. Gross payout-implied chances are 0.133333% at 750x and 0.100000% at 1000x; model joint chances at actual fill and the break-even gap are unknown.

## Handoff

C1.8 remains OPEN / SPEC; no model rule has been changed. The new original quote-drought/depth idea and its prospective falsifier are in the preregistration; it is a proposal, not a tested or enrolled claim. Because this round's explicit write boundary permits only the round directory and append-only shared logs, the shared playbook, claim registry, integration table, class outline, feature universe and engine were not modified. A later authorized playbook editor can assess and file the idea under its lock. This round does not complete the requested multi-season real-data test, an original frozen-claim validation, or a playbook status reconciliation. The large historical report corpus was not exhaustively reviewed; protected and sealed outcomes were not used for this simulation. No bet, order, RFQ, live ticket, protected-service modification, deletion or push occurred.

The required background read printed historical H_SPREAD aggregate summaries embedded in the coach log. Their relationship to the currently sealed forward pool was not established; no underlying pool rows were opened, and those summaries were not used in this simulation. Future background reads should filter protected-study sections before display.
