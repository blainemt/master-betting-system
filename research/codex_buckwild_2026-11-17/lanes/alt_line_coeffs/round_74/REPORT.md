# Round 74 — player-line reliability and a fixed paper candidate

## Coach review and verdict

Round 73 repeated a gate status without improving the model. This round provides a concrete deliverable from an already published study: a complete market/side reliability table, a readable curve for the largest available groups, and an exact frozen candidate adjustment. **NEEDS_FORWARD_DATA**: the candidate has not been scored or shown to improve forecasts. It is not wired into any model.

## Previously published reliability

The Dec 3 study's walk-forward subset contains **1,694** binary-graded 70–90% player-line observations across **83 sport/game IDs and six issue dates**. Average forecast was **78.2%**, versus **69.5%** observed hits. The walk-forward designation applies to the earlier study's recalibration fit, not to a previously untouched sample: source models and historical rows had already been researched. Exactly 90% was outside these bins.

The new [market-side table](market_side_curve.csv) reproduces **86** existing cells covering **24** sport/market/side groups. It includes all populated cells, even tiny ones, and copies their original mean, hit rate, count and nominal Wilson interval without recomputing outcomes. The [interactive curve](reliability.html) shows the two market-side groups with at least 100 rows and three populated bins; it loads Plotly from a CDN and requires a network connection. Its selection was fixed in this round's preregistration and is not a significance test.

| NHL market / side | Raw forecast band | Mean p | Hits | n |
|---|---|---:|---:|---:|
| Points NO | 70–75% | 72.4% | 60.9% | 138 |
| Points NO | 75–80% | 77.3% | 68.1% | 135 |
| Points NO | 80–85% | 82.6% | 75.0% | 156 |
| Points NO | 85–90% | 87.0% | 78.7% | 108 |
| Shots on goal NO | 70–75% | 72.2% | 61.1% | 229 |
| Shots on goal NO | 75–80% | 77.3% | 62.8% | 113 |
| Shots on goal NO | 80–85% | 81.8% | 56.7% | 67 |
| Shots on goal NO | 85–90% | 87.1% | 55.0% | 20 |

These are selected and correlated contract rows, not independent trials; the last shots bin is particularly small. Nominal Wilson intervals in the source and CSV assume independent rows and are too optimistic when legs share players or games. They are not Holm-adjusted hypothesis results, and no new inferential tests are reported. Nonbinary outcomes, voids and DNPs were excluded. Exact settle provenance for every NFL/NHL source row was not independently audited, and old mixed-provider records have not been shown representative of today's Kalshi alternatives. There are no matched asks, fees or paper ROI in this aggregate.

## Frozen research-only proposal

For a single existing, side-specific model probability **p** that has not already had this adjustment, use **p − 0.02** when **0.70 ≤ p < 0.90**, otherwise retain p. Apply no more than once. Exactly 0.90 is unchanged. This is a fixed paper candidate, not an estimate of the true adjustment and not a claim that a two-point cut repairs the observed shortfalls. It is discontinuous at its boundaries and might worsen already calibrated groups. The value was chosen after the historical evidence was available, so no result on this exposed data would be a blind validation. It does not amend the separate frozen forward study or authorize an early look.

A later independently authorized study must register its own nonoverlapping prospective sample and comparisons before outcomes are opened, compare raw and adjusted forecasts with game-clustered uncertainty and multiplicity correction, and check actual prices, fees and joint-ticket assumptions before any practical use. The existing prospective study must remain governed by its own unchanged preregistration.

## Verification and scoreboard

The filter reads only the published aggregate CSV; all 86 produced cells were checked for exact field-for-field equality to the source. The source hash and selection are in [manifest.json](manifest.json), and the code is [extract_curve.py](extract_curve.py). The frozen proposal and selection rules were committed as `c3c72e7ab` before running the formatter. No new scoring, hypothesis test, forward gate check, sealed outcome, live DB, betting or process change occurred.

The prior published pooled score is log loss **0.6240** and Brier **0.2150**, with mean p 78.2% and hit rate 69.5%; there is no matched market score or paper ROI. No priced 750x+ ticket, verified fill, joint probability or new paper hit was produced. Existing scoreboard observations remain unchanged because no new outcome was scored.
