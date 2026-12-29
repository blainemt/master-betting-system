# Head coach: finding notes is not finding an edge

Round 135 fixed its wrong-field search, but only inspected two selected documents and could not authenticate source bytes or extraction timing. That was a valuable correction, not an NBA model improvement. This round drilled the whole permitted F6 document–game population. Next drill: recover independently dated source and extraction artifacts and pair them with real native quotes; do not mistake an early publication flag for an available forecast.

**Verdict: NEEDS_FORWARD_DATA for economic testing.** Confidence is high for the bounded database counts and unknown for the true historical availability of source claims, any predictive effect, and profitability. No feature was promoted. [Coaching prompts](COACH_PROMPTS.md) and [preregistration](PREREG.md) were committed as `a793df7af` before the audit. Dates are repeatedly exposed development data, not independent OOS validation; the sealed Nov 25–Dec 21 pool was not queried.

## F6 coverage and custody

The [read-only audit](audit.py) counts unique document–game pairs, not independent claims or bets; a single document can be linked to multiple games. JSON “nonempty” means the recorded F6 field is a structurally nonempty string/list/object; it does not establish meaningful notes, player mapping, source support, or correct direction. The [daily table](coverage_daily.csv) contains every discovery and validation date, all three lead cutoffs, and zero days. [Machine-readable results](coverage.json):

| Split | NBA scheduled games | All linked document–game pairs / distinct documents / games | Structurally nonempty F6 pairs / distinct documents / games | Empty F6 pairs |
|---|---:|---:|---:|---:|
| Discovery Oct 21–Nov 15 | 194 | 128 / 33 / 27 | 125 / 31 / 27 | 3 |
| Validation Nov 16–23 | 61 | 320 / 82 / 61 | 319 / 81 / 61 | 1 |

At **each** of the 90-, 30-, and 5-minute leads, the 125 discovery F6 pairs break down into 5 failing the stored pre-tip flag, 120 failing the local scrape cutoff, and **0 passing the timestamp proxy**. The corresponding validation counts are 15 / 304 / **0**, of 319. These are mutually exclusive first failures; the scrape-late count excludes records already failing the flag. No pairs failed the tip/flag ambiguity or timestamp-parsing checks. A recorded late scrape does not prove no other source copy or earlier extraction existed; a qualifying scrape, had there been one, would still not authenticate a source claim or independently timestamp the extraction. Tip times, schedules, flag values and scrape clocks were not independently verified. Daily distinct document and game counts are not additive across dates.

Independent assertion-and-extraction-eligible signal to exact ticker/side/rung mapping is **undefined (0/0)**, not an observed zero listing rate. No market price, settlement, player note, or outcome was inspected. Round 72's [coverage report](../round_72/REPORT.md) separately inventories all picks, mentions and consensus by day; this round does not relabel those as F6 signals. The parent-window database does not supply the requested completed-season independent predictive test.

Three bounded synthetic method tests passed: JSON classifications; timezone-aware cutoffs, inconsistent flags and missing timezone; and conservative date-only timing. They test logic, not source truth, production collector behavior, market execution or profitability.

## Model and paper scoreboard

No F1–F6 directional economic hypotheses were tested: local **m=0**, historic adaptive family size unknown. Follow and fade, effect sizes, game-cluster 95% CIs, BY-adjusted q, model versus market Brier/log loss, calibration, ask ROI after `0.07*P*(1-P)` and +1¢ stress are **not estimable**. Future tests require both directions, 2,000 game-cluster resamples, BY q=.10 across actual F1–F6 tests and a separately sealed prospective confirmation. The selected exposed Nov 13–15 mixed-sport baseline n=473, model/ask log loss .375/.313, hit/model/ask 89.6%/79.8%/90.6%, is historical context only.

| Sport / market | New independently priced graded legs | Model vs market LL / calibration | Paper ROI at ask |
|---|---:|---|---|
| NBA props | 0 | Unknown | Unknown |
| NBA game lines | 0 | Unknown | Unknown |
| Other sports | Not newly assessed | Unknown | Unknown |

New independent graded 75–<85% / 85–<95% legs: **0 / 0**. Round-built ≥750x paper constructs / authenticated maker prices / proven +EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Day-wide counts, model joint probability and fill haircut are unknown. Gross break-even at 750x / 1000x is **0.133333% / 0.100000%** before fees; the gap from a validated joint forecast is unknown. No 99%-versus-50% executable gap was established. [Scoreboard entry](SCOREBOARD_ENTRY.md).

## Next drill

Collect source bytes plus independently witnessed source and extraction completion, structured exact-span notes, historical schedule, priced exact contracts, depth, settlement and failure denominators as specified in [the collection handoff](REQUEST_UPDATE.md). If no authenticated archives exist, preregister a new cohort after Dec 21 without accessing the sealed period. The explicit round-only boundary prevents changes to shared Firecrawl requests, feature universe and playbook; candidate factors are recorded locally. No Firecrawl calls, orders, RFQs, tickets, service changes or model changes were made. The large root report corpus was read mechanically but not substantively reviewed in full; conclusions rely on the governing protocol and relevant lane reports.
