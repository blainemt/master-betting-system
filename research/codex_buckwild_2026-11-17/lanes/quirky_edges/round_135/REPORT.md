# Head coach: stop mistaking a different slice for an edge

Round 134's quarter-margin models did not beat their fixed development gate, and the price comparison was only a bookmaker conversion. This round asked a different question: does the timing of a team's recent free throws help forecast NBA totals after accounting for a book-conditioned baseline and its overall free-throw volume? None of the five fixed features cleared the gate. The next drill is a precommitted visiting-player assist forecast matched to a timestamped, sized native ask and final settlement; another pass over these exposed seasons will not establish that edge.

**Verdict: NOT_GO for all five developmental models; NEEDS_FORWARD_DATA for native-price economics. Confidence: moderate in the replay accounting, low in generalization, unknown for market profitability.** No model change was promoted. The [preregistration](PREREG.md) and [five-candidate catalog](QUIRKS_CATALOG.csv) were committed as `68f55d080` before the test.

## The fixed test

Five features summarize regulation half free-throw patterns across both teams' previous five valid games, with history updated only after each date. We trained on 1,149 paired 2023–24 games; 2022–23 yielded zero paired usable games. Validation was 1,151 2024–25 games and 1,150 2025–26 games, 2,301 games across 307 dates. Both validation seasons were previously explored; this is a historical development replay, not independent forward evidence. The target is over versus under the full-game closing total including overtime; source pushes excluded (zero in the final pre-push joined subset). The fixed baseline uses bookmaker no-vig over price, total, spread, recent total and prior total free throws. Positive gain means the challenger lowered log loss.

| Prior-five feature | 2024–25 gain | 2025–26 gain | Pooled gain [95% date CI] | BH / BY q |
|---|---:|---:|---:|---:|
| Offensive late-FTA shift | +.000017 | +.000272 | +.000145 [−.000061, +.000350] | .552 / 1.000 |
| Defensive late-FTA shift | +.000094 | −.000244 | −.000075 [−.000392, +.000240] | 1.000 / 1.000 |
| Offense-defense late-shift mismatch | −.002128 | −.002102 | −.002115 [−.003746, −.000473] | .112 / .329 |
| Late-shift instability | +.000474 | −.000552 | −.000039 [−.000934, +.000863] | 1.000 / 1.000 |
| Latest late-shift shock | −.001451 | −.000167 | −.000809 [−.001694, +.000073] | .368 / 1.000 |

The first feature's gain has the same positive sign in both seasons but a CI crossing zero and an adjusted q of 1 under BY. The mismatch feature worsened the model in both seasons and its nominal interval is below zero; it did not pass the family-adjusted threshold, so do not call it a confirmed harmful effect. All other intervals cross zero. Two-sided sign flips and CIs cluster whole dates, capturing games on the same date but not dependence from teams appearing across dates. Five predictive tests and five unavailable native-price tests at p=1 comprise the fixed ten-slot BH/BY family. The documented lane lower bound grows from 308 to **313** predictive tests, or **318** including both round-126 versions; the full adaptive project-wide search is unknown.

## Market hurdle and paper economics

Across the same 2,301 historical games, baseline / no-vig bookmaker log loss was **.696024 / .692652**, and Brier **.251425 / .249753**. Actual overs were **50.543%**, baseline mean **49.934%** and no-vig book **50.013%**. These are bookmaker comparisons, not Kalshi asks; neither the timestamp nor size of these historical closes is independently certified. Historical source revisions, prior-game completeness and pregame availability are also unverified.

Using hypothetical converted bookmaker closes, one selected side per game and the specified binary fee, ROI ranged **−14.42% to −12.22%**; a further +1¢ price stress gave **−15.99% to −13.83%**. For offensive late-shift, 445 selections yielded **−12.46% [−21.34%, −3.61%]**, or **−14.07% [−22.72%, −5.19%]** after stress, using date-cluster 95% intervals. These are descriptive converted-book exercises: they are not actual Kalshi asks, fills or independent paper P&L. Native ask log loss, Brier, calibration and ROI are unknown, as are the probabilities and prices needed for a real combo EV calculation.

No new independent graded model legs in the 75–<85% or 85–<95% buckets. Round-built 750x+ paper constructs / authenticated maker prices / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day ticket counts, calibrated model joint chance, actual payout and haircut are unknown. Gross break-even joint chance is **0.133333% at 750x** or **0.100000% at 1000x**, before fees. [Local scoreboard](SCOREBOARD_ENTRY.md) preserves the sport/market breakdown; the shared scoreboard already contained other lanes' staged changes, so committing it here would include their work.

## Follow-through and limits

The scorekeeper/visiting-player assist idea needs forecasts committed before quote capture and the existing 150-leg, positive 90% lower-bound gate, with fees and side-specific executable depth. Half-market basket-choice lines were not captured; QO19's already-reported 2026 holdout was not reopened. Five online [leads](SOURCES.md), including an indexed podcast transcript and papers, and a local [regime catalog](REGIME_CHANGES.csv) remain untested. They were gathered through ordinary web search; direct access to the podcast transcript returned 403 and Firecrawl's required accounting and full hidden-instruction audit were not run because they write outside the round-only boundary. The guard check may have refreshed its shared balance cache; no billed call was made. The existing MLB corrupted-totals warning and an open claim are in [handoff](HANDOFF.md); shared catalogs and playbook were not edited.

[Study](study.py), two saved [replay results](results.json), and [verification](verification.json) accompany this report. Verification confirms deterministic replay, prereg custody, BH/BY and seasonal pooling, but does not independently reconstruct source rows, confidence intervals or quote provenance. A script initially wrote its output over round 134's results because its output directory still pointed there. That file was immediately restored to the committed version, the output path corrected, and the study rerun; verification confirms round 134's result has no index difference. No sealed season was read. Paper only: no bets, orders, RFQs or tickets; no protected service was touched.
