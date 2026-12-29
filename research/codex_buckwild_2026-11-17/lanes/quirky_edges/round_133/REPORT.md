# Head coach: a marginal retrospective gain is not a market edge

Round 132's nominal half-profile gain failed correction and still lost to the book. Its next drill needed a different timing mechanism and a real market hurdle. This round tested five prior-quarter rhythm profiles, not five ways to dress up the same positive result. None passed the fixed developmental gate; the baseline itself also lost to the book. Next drill: get an independently custodied forecast and a timestamped, sized native ask for a feature-matched market, and improve the market baseline before considering a parlay rule.

**Verdict: NOT_GO for all five fixed specifications; NEEDS_FORWARD_DATA for native economics. Confidence: moderate in the accounting on these matched source rows, low in generalization.** The [preregistration](PREREG.md) and [catalog](QUIRKS_CATALOG.csv) were committed as `5c5f3b09d` before the replay. No model change or ticket rule was promoted.

## What was tested

We used the preceding five same-season games for each team, computed from regulation quarter scoring before the current date, to add one feature at a time to a logistic baseline that already uses no-vig closing-book probability, closing total, home spread and recent regulation scoring. Results are baseline-minus-challenger log-loss gain; positive is better. Date-cluster 95% intervals keep games on the same day together but do not resolve repeated-team dependence. Sign-flip tests are two-sided. Five prediction tests plus five unavailable native-economic tests (p=1) form the prespecified 10-slot BH/BY family.

| Feature | 2024–25 gain | 2025–26 gain | Pooled gain [95% date CI] | BH q / BY q |
|---|---:|---:|---:|---:|
| Sum of alternating-quarter rhythm | −.000817 | −.000317 | −.000567 [−.001573, +.000418] | 1.000 / 1.000 |
| Home minus visitor late-quarter acceleration | −.000593 | +.000332 | −.000131 [−.000805, +.000527] | 1.000 / 1.000 |
| Sum of late-quarter acceleration volatility | −.002345 | −.000470 | −.001408 [−.002716, −.000153] | .338 / .991 |
| Absolute mismatch of alternating rhythms | +.000305 | −.000302 | +.000002 [−.002431, +.002487] | 1.000 / 1.000 |
| Sum of recent changes in alternating rhythm | −.000273 | +.000277 | +.000002 [−.000321, +.000317] | 1.000 / 1.000 |

No feature had the preregistered positive confidence bound, BY q < .10 and positive gain in both seasons. The volatility result's nominal interval points toward worsening, but its adjusted q does not support a family-level significance claim. Cumulative lane lower bound is 303 predictive tests, or 308 counting both round-126 versions; broader project-wide search multiplicity is unknown.

The replay scored 2,301 exposed validation games across 307 dates: 1,151 in 2024–25 and 1,150 in 2025–26. Training had 1,149 2023–24 games and **zero 2022–23** games with paired usable book odds, so the intended multi-season training did not materialize. Neither validation season is independent after repeated research exposure. No 2026–27 or other sealed holdout was opened. Source close timestamps, completeness, pregame availability of any historical revisions and size are not independently authenticated.

Pooled baseline / no-vig book log loss was **.695730 / .692652**, and Brier was **.251278 / .249753**. Observed over rate was **50.543%**, versus baseline mean **49.775%** and no-vig book **50.013%**. These are book comparisons, not Kalshi ask comparisons. Their sample depends on joined PBP and paired prices; this is not an unbiased league-wide estimate.

The five fixed selectors produced hypothetical converted-book-price ROI from −6.10% to −12.62% before stress; after +1¢ the range was −7.83% to −14.23%. For alternating-rhythm mismatch, 739 selected games gave −6.10% [−12.89%, +0.59%] and, at +1¢, −7.83% [−14.44%, −1.23%], with date-cluster 95% intervals and the stipulated fee formula. These are price conversions of sportsbooks, not recorded Kalshi asks or executable paper fills. No actual-ask economics, calibration, or market-log-loss comparison is available.

## Operational score and next work

No paper 750x+ ticket was built or priced this round; round-built / priced / newly settled / hits were **0 / 0 / 0 / 0**. Whole-day counts, a calibrated model joint and an actual fill haircut remain unknown. Gross break-even joint hit rates are .133333% at 750x and .100000% at 1000x, before fees. The [scoreboard entry](SCOREBOARD_ENTRY.md) records the native-ask gaps and the previously exposed mixed-sport reference.

The lane still needs priced forward scorekeeper assist/block tests, half-total capture and new, independently frozen native-ask evidence. The existing QO19 2026 failure was already reported; its frozen results were not reopened. New Firecrawl collection, the required full-page hidden-instruction check and a new regime-adjustment test remain incomplete because Firecrawl's mandatory guard and logging write outside the explicitly permitted folder. Five ordinary-web source leads are documented separately in [SOURCES.md](SOURCES.md); they are not Firecrawl results, and some related themes were previously studied. [HANDOFF.md](HANDOFF.md) preserves the open claim and MLB data-hygiene warning without changing shared catalogs or playbooks.

[Results](results.json), [replay](study.py) and [accounting verification](verification.json) are included. BH/BY were independently recomputed and source hashes and season aggregation checked; row reconstruction and source provenance were not independently audited. An initial replay accidentally wrote its output into round 132; that file was restored to its prior committed bytes and verified clean before the corrected replay. No protected service was touched. Paper only; no bets, orders, RFQs or tickets.
