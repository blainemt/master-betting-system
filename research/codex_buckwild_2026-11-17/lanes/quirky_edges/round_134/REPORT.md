# Head coach: five more patterns, zero market wins

Round 133 failed to improve a book-conditioned baseline and never established native-price economics. The correct drill was to challenge a different mechanism and a market benchmark, while keeping a new season sealed. Round 134 tried five pregame relative-quarter-margin features; none met the fixed gate. The next drill is not another rotation-shaped slice of the same exposed seasons. It is an independently committed pregame forecast matched to a timestamped, sized native ask and actual settlement, prioritizing visiting-player assist or block props where the scorekeeper mechanism remains open.

**Verdict: NOT_GO on all five fixed developmental models; NEEDS_FORWARD_DATA for native-price economics. Confidence: moderate in the displayed accounting, low in generalization and unknown in market profitability.** The [preregistration](PREREG.md) and five-candidate [catalog](QUIRKS_CATALOG.csv) were committed as `778f0360d` before the replay. Nothing was promoted.

## Five fixed tests

Regulation quarter margins from each team's prior five same-season games feed a closing-book-conditioned logistic baseline; targets are full-game totals including overtime. Table entries are baseline minus challenger log loss: positive favors the challenger. CIs resample game dates, with same-day games clustered; repeated team dependence across dates remains. Tests are two-sided. The family has five predictive tests and five unavailable native-economics slots at p=1; BH and BY both cover all 10.

| Fixed feature | 2024–25 gain | 2025–26 gain | Pooled gain [95% date CI] | BH q / BY q |
|---|---:|---:|---:|---:|
| Relative second-half margin shift | −.000925 | +.000115 | −.000405 [−.001118, +.000320] | .909 / 1.000 |
| Combined shift instability | +.000462 | +.000214 | +.000338 [−.001165, +.001824] | 1.000 / 1.000 |
| Combined alternating margin imprint | +.000373 | −.001559 | −.000593 [−.001471, +.000299] | .909 / 1.000 |
| Late-quarter closure mismatch | −.000254 | −.000279 | −.000267 [−.000498, −.000035] | .236 / .693 |
| Recent closure shift | +.000595 | −.000895 | −.000150 [−.000932, +.000646] | 1.000 / 1.000 |

The instability feature has the same positive sign in both validation seasons, but its interval crosses zero and correction rejects a lead. Closure mismatch has a nominal interval below zero, yet the family-adjusted q does not support a significant directional finding. The other three reverse signs across seasons. The local family adds five predictive tests to the documented lane lower bound: **308**, or **313** including both round-126 versions. Wider project-wide selection and multiplicity are unknown.

The replay scored 2,301 games on 307 dates (1,151 in 2024–25; 1,150 in 2025–26). Training contained 1,149 games in 2023–24 and zero paired usable 2022–23 games. These evaluation seasons were already exposed repeatedly, and source closing timestamps, pregame availability of revisions, completeness and depth are not independently authenticated. No 2026–27 or other sealed holdout was opened. Training and feature histories are separated by date, not necessarily by truly available timestamp.

## Market hurdle and economic limits

On the matched validation sample, pooled baseline / no-vig book log loss was **.695730 / .692652**, and Brier **.251278 / .249753**. Actual overs were **50.543%**, versus baseline mean **49.775%** and book **50.013%**. This is a bookmaker comparison, not a Kalshi ask comparison.

For the five fixed one-side-per-game selectors, hypothetical converted-book-price ROI after the stipulated fee ranged from **−14.41% to −8.65%**. With a further +1¢ price stress the range was **−15.98% to −10.33%**. For the instability feature, 561 selections yielded **−8.92% [−16.82%, −0.94%]**, or **−10.59% [−18.52%, −2.72%]** after stress, using date-cluster 95% intervals. These are conversions of historical bookmaker prices, not Kalshi asks, paper fills or usable market-price evidence. Native ask ROI, native-price calibration and feature-specific prospective economics are unknown.

No 750x+ ticket was constructed, priced or settled this round; **0 / 0 / 0**, with **0 hits**. Whole-day system counts, model joint probability and fill haircut are unknown. The gross payout break-even rates are 0.133333% at 750x and 0.100000% at 1000x before fees. [Scoreboard entry](SCOREBOARD_ENTRY.md) records these and the sport/market metrics locally; the shared scoreboard has concurrent staged and unstaged changes and was left untouched.

## Forward work, research and checks

Visiting-player assists and blocks need the frozen 150-leg / 90% LCB gate against independently captured pregame prices. The basket-choice mechanism needs captured first- and second-half lines. QO19's 2026 failure was already reported; it was not re-opened. Historical MLB corrupted totals and a candidate open claim are preserved in [handoff](HANDOFF.md). The previous lane priority to inspect 2026–27 now conflicts with this round's sealed-holdout instruction; it remains unopened.

Five [ordinary-web research leads](SOURCES.md) include peer-reviewed studies and a podcast episode page, plus an NBA replay-rule change. They do not establish an edge, and the podcast transcript was not checked. Firecrawl intake, its hidden-instruction audit, a new regime-adjustment test, shared catalog/playbook updates and direct notification of the historical-trends lane remain incomplete: the round-only write boundary precludes the collector's mandatory shared cache and logs and those shared edits; sending a message to another agent was not authorized. No budget safeguard was bypassed.

[Replay](study.py), [results](results.json), and [verification](verification.json) are included. Verification independently recalculates BH/BY and weighted seasonal aggregation from saved summaries; it does not reconstruct source rows or independently verify model fit, confidence intervals, economics or historical quote provenance. One pre-result run hit a variable-name collision and exited before fitting; the naming error was fixed without altering the preregistered features. No protected service was changed. Paper only; no bets, orders, RFQs or tickets.
