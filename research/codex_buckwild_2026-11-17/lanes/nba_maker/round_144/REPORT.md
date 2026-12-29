# Head coach: R143 checked the calendar; it did not check the play

R143 correctly showed that the fixed windows cannot reach the 20-date minimum, but repeated readiness checks do not establish whether the saved observation paths obey their own censor rule. This round independently checked the local timing and duplicated labels in the existing real-price discovery record. The next drill is an independently authenticated schedule, continuous trade/queue evidence and official settlements after the original gates; sampled books alone still cannot tell us whether a maker order filled.

## Verdict: NEEDS_FORWARD_DATA

**No economic test was scored and no model or strategy was promoted.** The plan was committed as `ee982784c` before the audit. We formally report the existing R139 and R140 studies below; neither is scored, retired or extended. New economic preregistrations / new cohorts / economic tests: **0 / 0 / 0**. There is no defensible estimate of fill rate, adverse selection, maker EV, return at ask, model/market log loss, calibration, game-clustered CI or corrected p-value. The empty economic result is not a finding of negative or positive EV.

## Existing open studies

| Fixed study | Evidence already reported | Status and original barriers |
|---|---|---|
| [R139](../round_139/PREREG.md), college game winners | 43 games, 532 overlapping rule labels, two sampled book endpoints; 0 observed strict-through indications | **0/8 economic slots scored.** Discovery Dec 1, validation Dec 2–7, final Dec 8–14 sealed. Outcome embargo until Dec 11 noon PT and later applicable gates; independently committed audited grader required after embargo. Original discovery/validation span at most 1/6 dates, so each misses the fixed 20-date gate. |
| [R140](../round_140/PREREG.md), college game winners | 42 games, 512 overlapping labels, seven sampled book endpoints; 0 observed strict-through indications | **0/16 economic slots scored.** Discovery Dec 1–7, validation Dec 15–21, final Dec 22–28 sealed. Outcome embargo and later applicable gates still bind. Discovery and validation each span at most 7 dates, so neither can meet 20. |

The two college cohorts are separate from the sealed NBA prop protocol and cannot demonstrate an NBA edge. Original plans require 200 evidenced fills, 40 games and 20 dates per cell, physical-game/date dependence, all 8 or 16 slots in BY, both directions, authenticated costs, and separately reevaluated +1¢ stress. A separately preregistered extension cannot be opened in this lane while two frozen cohorts remain unscored, unless one is explicitly retired under the manager rule. No seal or original protocol has been changed. The R37 NBA study's discovery starts in October 2027; its 2026–27 holdout remains sealed.

## What the quote-path audit established

The [audit](audit_paths.py) independently reads the already exposed, quote-only R140 discovery cohort and checks the retained local times. Its [aggregate certificate](path_audit.json) contains no contract identifiers or outcomes. It found:

- **512/512** labels have six later sampled endpoints, and all are recorded as censored at the end of the short observation. Across **3,072** label-intervals, the shortest and longest were **29.701 and 31.987 seconds**; none exceeded the frozen 45-second cutoff or moved backward.
- The records cover **42 physical game IDs, 84 ticker IDs and 168 ticker/side pairs**. There are **488 distinct ticker/side/bid-price groups**, with **24 duplicated-price pairs**: in each pair, the `mid` and `bid+1` labels have the same ticker, side and price. Thus 48 labels describe only 24 distinct ticker-side-price combinations. Even 488 is not a count of independent games or proven executions.
- Saved paths are identical across rule labels on each ticker/side. The smallest endpoint-to-recorded-tip margin is **17,776.753 seconds** (about 4h 56m), based on the captured schedule; schedule mapping and revisions were not independently verified.
- R140 computed elapsed time using local monotonic response-end timestamps; UTC response-end differences agree within **0.000004678 seconds** in the saved rows. This is local-clock consistency, not validation of exchange matching-engine time or quote freshness.

These intervals repeat across overlapping rule labels and do not represent 3,072 independent observations. The check has three passing deterministic boundary/malformed-time tests. It verifies the saved cohort, not the raw source bytes, exchange event order, market suspension, hidden quote movement, order arrival, queue priority, trade aggressor, or actual execution. R140's earlier [independent receipt reconciliation](../round_140/verification.json) checked raw response hashes and quote arithmetic; neither audit independently verifies schedule selection or proves a fill. No injury-news effect was measured.

The original strict-through result is **0/512 observed indications**, not a zero fill rate: an order could have interacted or a quote crossed and reverted between the polls. Conversely, a strict-through endpoint cannot by itself prove a hypothetical order filled. Do not infer full order-lifetime nonfill from the end-censored paths.

## Costs and next rep

Kalshi's [published July 7, 2026 fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf) gives default maker multiplier zero and a maker formula of `0.0175 × multiplier × contracts × P × (1−P)`, subject to rounding. Its [current fee page](https://kalshi.com/fee-schedule) lists exceptions, including most combos; the dynamic non-standard series table is not fully exposed in the checked page. Exact dated series/account fees and rounding remain unauthenticated. The protocols' `0.07 × P × (1−P)` is a stress, not an observed maker fee; +1¢ changes eligibility and potentially execution, not merely cost.

After all applicable embargoes, commit the independently audited grader at the time required by each protocol, authenticate exact contract rules and final cash settlement, and score all fixed slots while retaining nonestimable slots. Obtain a genuinely independent as-known schedule and timestamped trades/queue/arrival and order-life coverage before making maker fill or news-selection claims. Without those inputs, retain censoring and report bounds, not guessed queue haircuts. Neither a test of a historic box-score replay nor a new unscored cohort resolves this bottleneck.

## Scoreboard and 750x readiness

| Sport / market | Newly graded independent legs | Model / ask log loss; hit / model / ask | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| NCAAB game winners | 0 | Unknown; no frozen model forecasts or scored outcomes | Unknown / unknown |
| NBA player props | 0 | Unknown | Unknown / unknown |
| Other sports / markets | Not assessed | Unknown | Unknown |

The previously exposed Nov 13–15 selected mixed-sport reference remains **n=473**, model/ask log loss **0.375/0.313**, hit/model/ask **89.6%/79.8%/90.6%**. It is not an independent result of this round. New independently graded 75–<85% and 85–<95% model legs: **0 / 0**; their hit rates and ROI CIs are unavailable. Round-built 750x+ paper constructs / authenticated combo payouts / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day totals, joint model chance and fill haircut are unknown. Before costs, 750x and 1000x require **0.133333% and 0.100000%** joint win probability respectively; no measured gap is available.

[OURS, OPEN] A displayed passive-price cushion may be positive while actual fill-conditioned return is negative, or the reverse. Falsify with an independently registered, sufficiently long dated cohort of queue-evidenced fills, official cash outcomes, actual series fees and untouched validation. This round supplies no economic evidence for either direction.
