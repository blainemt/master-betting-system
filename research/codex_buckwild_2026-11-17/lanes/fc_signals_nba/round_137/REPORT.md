# Head coach: a coverage count is not an NBA edge

Round 136 correctly refused to treat late backfilled injury notes as pregame forecasts, but it still delivered zero priced tests. This round looked for an independently timed receipt in a fixed local historical search and wrote a fail-closed manifest check. Neither is a scored economic hypothesis. The next drill must obtain a real contemporaneous source-to-forecast-to-sized-ask chain and precommit a predictive rule before games; do not spend another round repeating this same missing-receipt inventory.

**Verdict: NEEDS_FORWARD_DATA.** Confidence is high for the bounded search and synthetic gate checks, unknown for actual historical receipt availability elsewhere, model performance and profit. Zero real two-sided economic tests were run; the requirement for a scored real-data round was not met. No model feature was promoted. Coaching and [preregistration](PREREG.md) were committed as `f5e6b29b2` before the search. Historical discovery and validation dates have been repeatedly exposed and are not independent final validation.

## Coverage and fixed provenance search

Round 72's [daily table](../round_72/coverage_daily.csv) has each permitted discovery and validation day and 90/30/5-minute lead. In its snapshot, discovery had 194 scheduled NBA games, 152 linked pick rows, 7,170 mention rows and 4,246 consensus rows; validation had 61 games and 419, 18,900 and 868 respectively. None passed its local source-receipt proxy at any lead. These are mapper rows, not independent signals. Round 136 counted 125/319 structurally nonempty F6 document–game pairs on discovery/validation and found **0/125 and 0/319** passing even a local receipt proxy at each lead; local receipt is itself not proof of actual source or derivation custody. The day-level counts and timing are inherited, not a fresh database census.

The new fixed search ran `git log --all --until='2026-11-24T08:00:00Z' --format='%H %cI %aI %s' -- research/firecrawl_sources` and a recursive `find research/firecrawl_sources/logs -type f ! -newermt '2026-11-24 08:00:00 UTC'`, yielding **0 commits and 0 regular files**, respectively. Git traversal/date semantics and filesystem mtimes limit these commands; this is not proof no independent archive exists outside the specified paths, nor proof of a historical absence. No candidate assertion or extraction receipt was established, and no market prices or settlements were queried. Mapping to an independently authenticated, decision-eligible exact ticker and side is **undefined (0/0)**, not a measured 0% listing rate. No sealed-date records were opened.

## Evidence gate

[manifest_gate.py](manifest_gate.py) checks required identifiers, matching asserted source digests, direction, price and size, timezone-aware clocks with explicit bounded uncertainty, pre-decision event order, 60-second maximum quote age, and cutoffs at 90/30/5 minutes. It refuses Nov 24–Dec 21 and dates outside the permitted historic or post-Dec-21 windows. [Nine offline unit tests](test_gate.py), including 23 invalid-record subcases, passed using `nice -n 10 ionice -c3 python3 -B -m unittest -v test_gate`.

This is an isolated structural filter, **not** a source verifier, collector, execution engine or ready-to-deploy integration. Its acceptance assumes the caller's receipt IDs, claimed independence, digests, uncertainty, source span and exact ticker all describe authentic, complete and correctly linked records. It does not verify original bytes, derive whether a note supports the chosen side, decode contract settlement, prove price availability throughout order latency, validate schedule revisions, certify the frozen forecasting algorithm or infer execution. The timestamp order is deliberately conservative and can reject valid but uncertain observations. The tests use fabricated data and give no information about the frequency of real failures or NBA profitability.

## Scoreboard and economics

| Sport / market | New independently priced graded legs | Model vs market log loss / calibration | Paper ROI at ask incl. fee / +1¢ |
|---|---:|---|---|
| NBA props | 0 | Unknown | Unknown / unknown |
| NBA game lines | 0 | Unknown | Unknown / unknown |
| Other sports | Not newly assessed | Unknown | Unknown / unknown |

Follow/fade economic tests actually run: **m=0**; the historical adaptive family count is unknown. Effect sizes, game-cluster confidence intervals, BY-adjusted p-values, model/market Brier and log loss, calibration, fees and stressed ROI cannot be estimated. The prior selected mixed-sport Nov 13–15 sample n=473, model/ask log loss .375/.313 and hit/model/ask 89.6%/79.8%/90.6%, is exposed context, not this round's validation. New independent graded model 75–<85% / 85–<95% legs: **0 / 0**.

Round-built ≥750x paper tickets / authenticated maker prices / proven +EV / settled / hits: **0 / 0 / 0 / 0 / 0**. Day-wide totals, model joint chance, actual payout-implied chance and fill haircut are unknown. Gross payout-implied break-even is **0.133333% at 750x** and **0.100000% at 1000x**, before fees. No executable 99%-versus-50% gap was established.

## Next drill

The [collection handoff](REQUEST_UPDATE.md) specifies source bytes, digest-bound derivation, versioned schedule, priced exact market and missingness records for a newly preregistered post-Dec-21 cohort; existing shared requests already describe similar needs. The round-only scope prevents editing shared requests, playbook or feature universe. A measured forward test must run both directions, use game-clustered 95% CIs, BY q=.10 over the actual parent-family tests, fee `0.07*P*(1-P)`, +1¢ stress and separate independent confirmation. No Firecrawl calls, bets, orders, RFQs, tickets, protected-service changes or model changes occurred.

The full 708 root-round reports (3,893,573 bytes) were read mechanically for inventory and digest, not substantively reviewed in full. This report relies on the specified governing protocol and recent relevant lane reports; it should not be mistaken for a complete prior-literature review.
