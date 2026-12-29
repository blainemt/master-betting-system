# Head coach review: stop mistaking historical predictions for market proof

Round 130 correctly rejected its venue-specific total model, but its four historical predictions did not resolve the lane's main weakness: no verified native price-to-settlement chain. The next drill needs to authenticate that chain, not multiply synthetic cells. This round found a concrete loader weakness and narrowed the old NBA archive's usable venue coverage; it did not prove an edge.

**Verdict: NEEDS_FORWARD_DATA.** No model, rule or survivor is promoted. Preregistration [bc7a7a030](PREREG.md) was committed before metadata coverage or checks. There are **0** real economic hypotheses, **0** eligible priced cells, **0** discoveries and **0** statistical rejections. Effect sizes, sample n for a priced test, clustered confidence intervals, BH/BY q-values, fee-adjusted ROI and +1¢ ROI are unavailable. Zero tests is not a null result.

## What the old archives actually contain

A read-only, date-bounded **metadata-only** [coverage query](coverage.py) and [results](coverage.json) found the following NBA records. Discovery = games starting Oct 1, 2024–Jun 30, 2025 PT; validation = Oct 1, 2025–Jun 30, 2026 PT. Date bounds are UTC equivalents for those PDT endpoints; source timestamp format and event time accuracy are not independently authenticated. Dates are historical, already exposed development data, not fresh OOS.

| Source metadata | Discovery | Validation |
|---|---:|---:|
| `odds_hist.db` NBA event rows | 1,227 | 1,190 |
| `pm.db` NBA market rows, any venue | 13,604 | 4,016 |
| `pm.db` NBA Kalshi market rows | **0** | **164**, all classified `outcome` |

The discovery market rows are Polymarket outcome/spread/total records; 164 Kalshi validation records are not 164 games, priced observations, fills, or verified settlements. The 2025–26 Polymarket rows additionally include 1,138 props. A populated `rules_url` is not proof of identical rules. This is a census of these two tables only, not proof that another archive lacks suitable data.

The prior [round 2 schema audit](../round_2/schema_inventory.json) found the historical `pm_prices` schema has no recorded side-specific depth or row-level request receipt link, while sportsbook `prop_lines` has no run or ingestion receipt link. Schema inspection alone cannot rule out independently recoverable receipts; no such bridge was established here. With no Kalshi discovery records in this particular archive and no established depth/receipt bridge, no discovery-to-validation market test was attempted. The 2026–27 season and all protected holdouts remained unopened.

## Admission weakness and new guard

A reproducible [synthetic probe](legacy_probe.py) showed the prior round-2 discovery loader accepted **1/1 invented row** with no `ask_size`, no Kalshi ingestion timestamp, and a book ingestion time before its observation. That is a weakness in the current loader's admission checks, not proof that any real accepted row had these faults. The production daemon and prior files were not edited.

The round-local [admission library](admission.py) screens supplied receipt hashes, chronology, 30-minute freshness, positive side depth, match fields, independent book identifiers, both book prices, finality attestations, split separation and historical date windows; it rejects sealed/unknown splits. It recomputes the fee and rejects an unfillable +1¢ price rather than clamping it. Six [synthetic test methods](test_admission.py), including 22 corrupted-record cases, passed. These checks only test program behavior: an embedded hash does not prove when a body was possessed or that parsed fields came from it; caller assertions do not authenticate identity, exclusion, independent books, rule compatibility, settled result, clock bounds or actual execution. This library is not connected to real feeds or a search runner and must not be treated as a certified data builder.

## Counting and parlay readiness

[Local count ledger](TEST_COUNTS.csv): 0 real cells enumerated, 0 tested; the inherited **11,386** is a heterogeneous historical tally, not a unique-cell count or global multiple-testing denominator. No hypothetical or synthetic combinations are counted. The lane-root count file and shared playbook are outside this round's explicit write boundary.

[Scoreboard](SCOREBOARD.md) carries prior exposed sport/market log loss, calibration and fee-proxy ROI as context. No new independent priced legs or model-vs-market comparison were produced. No ≥750x ticket was built this round, no maker price observed, and no newly settled paper ticket hit; system-wide daily totals are unknown. The gross break-even chances are **0.133333% at 750x** and **0.100000% at 1000x** before fees; model joint probability, actual payout and the edge gap remain unknown.

## Next drill

Build a narrow, independently witnessed, prospective NBA native-ask cohort: bind each side's timestamped price and positive depth to the exact body and receipt, as-of book components, event, line and settlement, and precommit exclusion and game/date splits. Require an independently verified final settlement and complete attrition log. Freeze the full 1–4-way search family before outcomes; then count every eligible two-sided game-clustered test, report BH/BY and bootstrap uncertainty, recompute fees after +1¢, and reserve a genuinely forward holdout. The 164 validation market metadata rows may guide a separate source-lineage audit; they are not eligible results merely by existing. A long-ticket edge additionally requires calibrated joint probabilities and observed maker fill pricing.

**[OURS, OPEN; novelty unverified]** At a fixed displayed ask, an asymmetric reduction in same-side depth may predict worse later execution quality than stable depth, in either direction. Falsify with independently witnessed timestamped depth, subsequent movement and actual authorized fill receipts in a separate prospective preregistration. This round measured no execution quality.

Paper only; no orders, RFQs, bets, or venue tickets were placed. No model was changed. Local commits only.
