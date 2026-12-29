# Head coach: a real score beats another waiting note

Lane round 162 waited for college finals although already-graded alternatives were available. Main round 1208 subsequently tested a simple tail cap, and 1209–1211 scored rest, recent-form and coaching proxies. All were exposed analyses; the human-factor tests had only three later NFL games. This round extends the cap work with a market-anchored shrink and a pre-specified fee-aware paper selection. **NOT_GO for promotion:** the fitted shrink improves on raw probabilities but loses to both the recorded ask and the existing engine, and its selected hypothetical contracts lose money.

The [protocol](PREREG.md) was committed as `02a0d65e1` before outcomes were read for this calculation. It fits the earlier Nov 21–24 player-prop sides and tests Nov 25–27. Both periods were previously analyzed: this is an **exposed chronological split**, not untouched or independent OOS evidence. The fitted prediction for raw p >90% is `0.77 × ask + 0.23 × raw p`, clipped to [.001,.999]. Train: **381 sides**, **53 ticker event-day keys**, **4 dates**, **318 hits**. These keys are not authenticated game IDs, and multiple related rungs and both sides can share a game outcome.

| Nov 25–27 high band | Sides / keys / dates | Hits | Mean probability | Brier | Log loss | Hit minus p |
|---|---:|---:|---:|---:|---:|---:|
| Raw model | 215 / 47 / 3 | 178 (82.79%) | 92.78% | .15792 | .72179 | −9.98 pp |
| Fitted shrink | 215 / 47 / 3 | 178 | 86.29% | .12406 | .40539 | −3.50 pp |
| Recorded ask | 215 / 47 / 3 | 178 | 84.35% | .11959 | .39573 | −1.56 pp |
| Current engine | 215 / 47 / 3 | 178 | 84.98% | .11910 | .39269 | −2.19 pp |

All engine predictions were available on this population; current parameters were evaluated retrospectively and are not authenticated pregame forecasts. The candidate minus ask log-loss difference was **+0.00966**, game-key bootstrap 95% interval **[−0.00335, +0.02779]**; candidate minus engine was **+0.01270 [ +0.00137, +0.03010 ]**. Positive means the candidate is worse. Candidate minus raw was **−0.31640 [−0.88460, −0.00504]**. These are descriptive fixed-prediction intervals, not independent game or multiple-testing proof; only three dates support the test. Log loss clips probabilities at .001 and .999, so raw-model log loss differs from R1208, which clipped at 1e−6. Brier does not need clipping. The high-band-only rule can jump at the 90% boundary and has not been shown to preserve a coherent ladder.

The unchanged raw-model **70–<80%** control was 877/1,175, mean p 75.10%, model/ask Brier .18821/.17887 and log loss .56343/.53942. The **80–90% inclusive** control was 915/1,097, mean p 84.51%, model/ask Brier .13856/.13238 and log loss .45024/.43126. Combined, 1,792/2,272 hit (78.87%) against mean raw p 79.65%; calibration alone does not establish an edge.

The fixed high-band population cost **$183.89** for one hypothetical contract per side at recorded ask plus per-contract rounded 7% fee, returned $178, and lost **$5.89 (−3.20% ROI)**. The fitted candidate's pre-specified screen selected **41 sides / 18 game keys / 3 dates**, with **30 hits**: hypothetical cost **$34.05**, loss **$4.05 (−11.89%)**. At one cent more per ask, cost was **$34.40**, loss **$4.40 (−12.79%)**, with no excluded stressed prices. These are simulated contract economics, not realized P&L or verified fills. Fee rounding is a proxy, and original quote times, size, exact-side executability, player availability and settlement wording were not independently authenticated.

| High-band sport, all prop types | Sides / hits | Raw / shrink / ask log loss | Hypothetical net / cost |
|---|---:|---:|---:|
| NBA | 100 / 77 | 1.12736 / .45623 / .43214 | −$6.12 / $83.12 |
| NFL | 42 / 32 | .63591 / .57695 / .57162 | −$3.70 / $35.70 |
| NHL player points | 73 / 69 | .21562 / .23704 / .24467 | +$3.93 / $65.07 |

The [results](results.json) give each market type, sport and selected-policy row. Small, dependent subsets and repeated examination preclude a sport-specific discovery. One fitted candidate and three descriptive baseline comparisons are reported; no BH/BY-adjusted significance or edge is claimed. The negative policy result is a later-date replay, not a forward live trade.

## Coaching, fatigue and streak follow-through

The requested third priority was scored in separate, already-completed main rounds: [R1209](../../../round_1209/REPORT.md) tested three rest proxies; [R1210](../../../round_1210/REPORT.md) tested recent threshold success; [R1211](../../../round_1211/REPORT.md) tested a fourth-down coaching-decision proxy. Each used overlapping, previously exposed NFL sides: **12 later sides, three games, seven hits**. Their candidate log losses all exceeded the ask's .72552. These are limited proxies, not validated physical fatigue, coach identity or causal coaching effects. They are not independent samples and do not establish that such effects cannot be useful.

Existing R803 is formally **WAITING** under its previously documented December 18 noon PT, full-finality, venue-rule and overlapping-seal gates; it is neither scored nor retired. December 2 college finals await an 8:00 AM PT first tip and the cohort's original identity and seal conditions. The target 103-pick/1,012-pick reliability example was not separately reconstructed; this analysis uses the already-exposed paper-trial population explicitly identified above. No sealed cohorts were processed.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets and 0 new ticket hits**. Break-even joint chance before costs is 0.1333% at 750x and 0.1000% at 1000x; calibrated joint and fill haircut remain unknown. Do not promote a model from this round. The next useful test is a properly frozen, seal-disjoint, timestamped real-ask cohort with enough distinct games and dates; first score the Dec 2 cohort when its own conditions permit.

Reproduce using `python3 -B .../round_163/score.py`; `verify.py` independently checks the training grid, later counts, candidate Brier/log loss, policy selection and fee costs. Both were run successfully. Free disk was approximately 15 GiB; this round's derived outputs are small. No bets, orders, RFQs, tickets, protected-service edits or push.
