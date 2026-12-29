# Round 149 — correct as-of coaching assignment selection

## Head-coach review

Round 148 sourced three historical article assertions, but those assertions do not establish continuous coaching coverage or an empirical coefficient. Before using versioned assignments, the selection logic needs to handle corrections that change team identity.

## Result: regression reproduced and guarded

The round 104 extractor filters records by team before selecting the latest version of an assignment. In a synthetic example, a later-known correction moved an assignment from team A to team B, but the older extractor still returned the coach for team A after the correction. [The round 149 extractor](coaching_asof.py) selects the latest known version for each globally stable assignment ID across teams first, then selects the requested team. The same example now returns no coach for A and returns the coach for B; a decision before the correction still sees the original A assignment. Equal-time conflicting versions are rejected independently of row order, including when a newer version is also present.

The [preregistered engineering protocol](PREREG.md) was committed as `27747cbfb` before implementation or tests. Six [synthetic tests](test_coaching_asof.py) passed, including the old-code regression, correction-time boundary, no future leakage, conflicts, overlapping assignments, coverage and end boundaries, timezone conversion and input immutability. This is a standalone research adapter; existing round 105 integration and production code were not changed.

## Remaining empirical work

**The requested four-family NCAAB historical walk-forward is not complete.** This result is a software correction, not a coaching coefficient or model-performance improvement. Assignment identifiers must be globally stable; coverage and receipt times remain caller assertions. A claimed coverage-through timestamp does not prove continuity or authenticated historical availability. The sample and family caps still apply; round 131 closed the NCAAB team-total fatigue, form and opponent-scoring coefficient families. A new empirical study needs an eligible unclosed family and sample, defensible source coverage and registration in the shared look ledger before scoring. The round's allowed write paths do not include that shared ledger, so no look was registered or scored.

There is no new log loss, Brier score, confidence interval, Holm result, market comparison, ROI or paper ticket to add to the scoreboard. No model was promoted. No forward gate, sealed cohort, live database, placement code, protected process or real-bet data was accessed.
