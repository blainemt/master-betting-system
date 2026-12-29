# Head coach review: stop treating simulations as market evidence

Round 129 showed a particular interval has low power on synthetic data, but did not resolve the practical issue that the C3.2 sport comparison reverses when pairs are weighted by game. This round goes back to the exposed discovery data and isolates the mechanical effect of weighting; the next drill needs prospectively fixed rosters, simultaneous sized native quotes, compatible settlement and independently frozen marginal forecasts. More pair counts are not more independent games.

**Verdict: NOT_GO for a model change; C3.2 remains OPEN / SPEC and NEEDS_FORWARD_DATA.** The signed weighting effects below have wide intervals; they are discovery diagnostics, not independent validation and not evidence of an executable edge. [Coaching](COACH_PROMPTS.md) and [preregistration](PREREG.md) were committed as `6c74adb23` before this computation. The original C3.2 protocol and its date split remain unchanged; no sealed outcomes were queried.

## What actually changed the comparison

For each sport, center each player's outcome-minus-saved-ask residual on that sport's pair-weighted average, then calculate the average centered product for every player pair within each game. Using **the same center** for both weighting schemes, the pair-weighted result is the weighted average across games; the game-weighted result is their simple average. Their difference equals the population covariance of pair count and game-average product divided by mean pair count. This is an exact arithmetic identity, not proof that additional rostered players cause dependence.

| Sport | Legs / games | Pair-bearing games / pairs / dates | Pair-weighted moment | Game-weighted moment | Difference: 95% game-bootstrap CI; date-bootstrap sensitivity | BY q (m=2) |
|---|---:|---:|---:|---:|---|---:|
| NBA | 230 / 90 | 67 / 254 / 13 | −.00355 | +.00924 | −.01279 [−.03863, +.00631]; [−.04281, +.00668] | .837 |
| NHL | 1,277 / 93 | 93 / 8,445 / 12 | +.00496 | +.00481 | +.00015 [−.00114, +.00149]; [−.00110, +.00147] | 1.000 |

Each CI uses 5,000 cluster draws; p values .279 and .825, BH q .558 and .825. Independent game resampling ignores repeated-team and cross-date effects; the separate date resampling is a sensitivity check, not two-way clustering. The top 7 NBA games contribute 29.5% of all NBA pairs; the top 10 NHL games contribute 18.6% of NHL pairs. These are selected-market roster counts, not actual complete player populations.

The NHL-minus-NBA moment is **+.00851** pair-weighted and **−.00443** game-weighted under common sport-specific centering. The weighting shifts in the table account exactly for that sign reversal within this estimator; they do not establish a statistically significant within-sport weighting effect or identify a causal mechanism. R122 used a different centering for each weighting; its corresponding sport-specific weighting shifts are −.01240 NBA and +.00015 NHL. The retrospective archive picked the highest saved ask per player/game, and quote simultaneity, depth and official settlement are unauthenticated. Unequal probabilities and price errors can generate pooled product moments without true game-state correlation.

[Study](study.py) includes seeds and verifies the preregistration and source hash; [results](results.json) give counts, moments, CIs and corrections. An [independent explicit pair enumeration](verify.py) passed 18 arithmetic checks, including the decomposition and multiplicity; it did not rerun the bootstrap or authenticate the archive. Local correction covers two hypotheses this round, not the much larger adaptive history.

## Honest market scoreboard

[Scoreboard entry](SCOREBOARD_ENTRY.md) contains model versus saved-ask log loss, calibration and rounded-fee ROI at the saved ask and +1¢ by sport/market. On these exposed points-NO legs, both models lost to saved ask on log loss: NBA .45830 versus .44533, NHL .49182 versus .48691. Hypothetical fee-proxy ROI was −4.46% NBA and −1.45% NHL; neither is a verified executed return. No new independent legs or 750x+ constructs, maker prices, settlements or hits were generated. Daily totals and real joint probabilities remain unknown. Gross break-even is 0.133333% at 750x and 0.100000% at 1000x before costs; the gap at a real maker price is unknown.

## Next round and boundaries

The untested original roster-size × native quote-depth interaction, its falsifier and prospective testing sketch are in [PREREG.md](PREREG.md); novelty is unverified and a complete operational prereg is required before enrollment. Assemble an independently custodied roster and forecasts, timestamp-matched sized asks, void and settlement semantics, and multiple independent dates; hold the original validation and holdout sealed. Compare equal-game and pair-weighted moments with predeclared economic weights and measure joint prediction quality, then paper economics at authentic historical prices.

The round-only write boundary prevents the requested shared playbook, claims.json, integration map, class outline, feature universe, engine and backlog edits. The local handoff is [PLAYBOOK_HANDOFF.md](PLAYBOOK_HANDOFF.md). There is no new OOS validation or historical multi-season predictive test. The requested archive includes hundreds of main-loop reports; a complete substantive review is not claimed. No bet, order, RFQ, venue ticket, protected service edit, deletion or push occurred.
