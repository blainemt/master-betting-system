# Head coach: another unpriced rule is not a win

Round 138 fixed a two-way podcast disagreement rule but had no independently timed signals or prices to grade. This round switched to money-versus-ticket divergence and committed its test before rechecking the permitted data. The actual drill still failed to produce a priced case. Stop calling infrastructure or a hypothetical signal progress against the market: the next useful step is a genuinely captured source-to-ask-to-settlement chain.

**Verdict: NEEDS_FORWARD_DATA.** The fixed F3 follow/fade test could not run: zero eligible contemporaneously captured consensus rows in either permitted historical window. There were **0 games, 0 priced contracts, 0 settlements, 0 directional or log-loss tests actually run**. Planned primary tests m=4, executed m=0; BY q, effect sizes, confidence intervals, calibration, Brier, log loss, net returns and +1¢ stressed returns are undefined. No hypothesis was found profitable or unprofitable; no feature was promoted. Confidence is high for this bounded read-only census, unknown for profitability, unlinked data elsewhere, and future collection.

## Coverage first: where the test stopped

The [preregistration](PREREG.md) and [coaching drill](COACH_PROMPTS.md) were committed as `c05450e3f` before the census. The [read-only script](coverage_audit.py), copied from round 72, joins source rows to NBA schedule dates in the allowed windows only. The [daily CSV](coverage_daily.csv) gives per-day records and 90/30/5-minute counts; [summary JSON](coverage.json) gives first-failure reasons. Counts below are rows, not independent picks or games. This census does not verify upstream receipt, completeness or exact ticker mapping. It is a necessary preliminary screen, not full authentication.

| PT window | Scheduled games | Schedule-linked consensus rows / games | Failed pre-tip flag | Proxy-eligible rows / games at 30 minutes |
|---|---:|---:|---:|---:|
| Discovery Oct 21–Nov 15 | 194 | 4,246 / 187 | 4,246 | 0 / 0 |
| Validation Nov 16–Nov 23 | 61 | 868 / 59 | 868 | 0 / 0 |

All consensus rows in these windows have source `actionnetwork_close` and `scraped_before_tip` other than 1. They therefore fail even the parent 5-minute rule; they also cannot be used at the 30-minute decision because the parent permits close-only data only at ≤5 minutes. At 90 and 5 minutes, the preliminary screen also finds 0 eligible rows. Because the first-failure gate checks the flag first, the table does not assert that later timing checks were independently examined for these rows. The same census found 152/419 schedule-linked pick rows and 7,170/18,900 mention rows in discovery/validation, with 0 passing the source/receipt proxy at any of 90/30/5 minutes; detailed attrition is in the CSV.

The denominator for **eligible signal → exact Kalshi ticker and side mapping is 0**; the mapping rate is undefined (0/0), not 0%. No price, settlement or threshold-specific divergence was queried after this necessary gate failed. The zero is about this schedule-linked database census and does not prove no authenticated archive exists elsewhere. No Nov 25–Dec 21 sealed data was queried. The historical development windows were already exposed; even a future retrospective result would not be independent promotion evidence.

[Collection handoff](REQUEST_UPDATE.md) specifies prospective raw split responses, side and percentage definitions, receipt and schedule custody, polling gaps, native two-sided sized asks and settlement. The explicit round-only scope prevents appending to the shared requests file. No Firecrawl calls were made. The SQL scan was read-only, bounded by permitted game dates and run at low CPU/I/O priority; outputs are small.

## Scoreboard and parlay readiness

| Sport / market | Newly priced / graded | Model vs ask log loss and calibration | Fee-adjusted paper ROI / +1¢ |
|---|---:|---|---|
| NBA game moneyline | 0 / 0 | Unknown / unknown | Unknown / unknown |
| NBA props | 0 / 0 | Unknown / unknown | Unknown / unknown |
| Other sports | Not evaluated | Unknown | Unknown |

New independent graded model legs in 75–<85% / 85–<95% buckets: **0 / 0**. Round-built ≥750x paper tickets / authenticated maker payouts / proven +EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Daily totals, model joint probability and actual payout-implied chance are unknown. Gross fair break-even before costs is **0.133333% at 750x and 0.100000% at 1000x**; no validated joint-probability gap is available. No 99%-versus-50% executable edge was tested. Prior exposed selected mixed-sport n=473, model/ask log loss .375/.313 and hit/model/ask 89.6%/79.8%/90.6%, is context, not this round's result.

## Next drill

Seek genuinely predecision F3 raw captures and correctly matched native asks after the sealed window, retaining missing observations; authenticate exact side, receipt, timestamp, market depth and settlement before scoring both fixed directions. Work with the designated collector owner within the existing budget. Apply the original study's separately sealed confirmation and full multiplicity rules before any promotion. Do not rerun the same empty metadata audit as if it were a new economic test. The governing requirement for a scored real-data round remains unmet.

The 716 root-round reports present at inventory were mechanically read (3,934,644 bytes; path-and-content SHA-256 `1254663d738d85b02857b2b223690e84a4c4b4f26a5f15d0f9e03e55ae9bc2ee`); this is not a claim of substantive review of each report. The shared scoreboard was already modified by concurrent work; this round's entry was appended but is left uncommitted to avoid including another lane's changes.
