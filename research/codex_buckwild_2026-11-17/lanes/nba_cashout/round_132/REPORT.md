# Head coach: a clean fixture is not a cash-out strategy

Round 131 correctly refused to promote a synthetic survivor price, but its evaluator still trusted asserted provenance and omitted the fixed denominator of scheduled observations. That weakness can hide missing prices and create a selected sample. Round 132 drills those two controls; next time, connect a reviewed read-only source adapter to independently witnessed data and measure actual coverage before attempting any economics.

**Verdict: NOT_GO for a sell rule or model promotion; NEEDS_FORWARD_DATA for NBA and NFL cash-out economics.** Confidence is high only that the specified synthetic cases behaved as recorded; confidence in a sale advantage is unknown. The [preregistration](PREREG.md) and [coaching prompts](COACH_PROMPTS.md) were committed as `aacb53ce0` before the test. No live request, RFQ, order, ticket, account access or trade was made.

## What the drill produced

[slot_audit.py](slot_audit.py) builds a deterministic grid from a small synthetic roster and scheduled decision slots. It emits one status for every combo-slot pair, flags unexpected identities separately and refuses to select among duplicates. Its envelope checks roster and source content hashes, assumed witness status, source/receive/decision ordering, and the witness commitment binding identity, slot, timestamps and content hash. The four-slot control retains all four rows; an empty input retains four explicit missing rows.

**18 of 18 synthetic cases matched their specified outcomes.** They cover valid and missing grids, duplicates, changed payload/identity/slot, reversed or late times, invalid or absent witness, wrong commitment, malformed hash, naive timestamp, duplicate roster/slot, late or tampered roster, and unexpected evidence. The independent SHA-256 `abc` vector and four-row identity reconciliation also passed. Full fixture results are in [results.json](results.json). These are constructed examples, not a real-world error rate or a validation of the venue.

This code is not a production collector, source adapter or independent custody system. A self-reported `witness_verified` flag and a recomputable hash establish neither independent witnessing nor trusted time. Source time may predate a stale book; book payload semantics, YES/NO mapping, actual depth, official settlement, rule changes, execution and fee rounding are not authenticated. The roster must in a future protocol be externally committed **before the first relevant game starts**, a stronger condition than this fixture's before-first-slot clock. Time ordering alone does not prove freshness. This module has not been independently reviewed, connected to round 131's evaluator, or subjected to a real prospective capture. It does not establish a correlation-aware forecast or authenticated combo bid.

## Economic result and next drill

NBA and NFL eligible sale comparisons: **0 and 0**; economic tests run **0 of 2**. Mean sale-minus-hold, confidence intervals, BH/BY q-values, calibrated model-vs-market log loss, and fee-adjusted ROI are **unknown**, not zero. No `k` in `sell_bid > k × fair_remaining` was estimated. An entry RFQ haircut is not a sale bid. Both favorable and unfavorable directions remain open. A real cohort must preregister a roster before first tip, every scheduled slot and denominator, independently witnessed predecision conditional forecasts and timestamps, selected-side finality, full-size bid depth, settlement and actual rounding. Test separately by NBA and NFL, use game-connected clustering and date sensitivity, BH/BY across the planned family, a 1¢ exit stress and 1¢ entry stress with a recorded entry price. Freeze any discovery-fitted threshold before validation; keep the sealed season untouched.

Next round should independently audit this manifest, especially commitment format, timestamp provenance and duplicate policy; build a strictly read-only adapter on documented response specimens with recorded source and local receipt clocks, then simulate delayed/out-of-order delivery and explicitly reconcile roster-to-slot misses. Do not launch a prospective study until the independent witness, before-tip roster custody, source semantics and adverse-selection handling are established. The [prior reports manifest](prior_reports_manifest.json) records complete programmatic byte reads/hashes of 665 top-level prior reports and the five requested context files; it is not individual substantive analysis of every report.

## Scoreboard

| Sport / market | Model vs native ask log loss / calibration | Paper ROI at actual ask / +1¢ |
|---|---|---|
| NBA survivor combos | Unknown; no independently priced and settled cohort | Unknown / unknown |
| NFL survivor combos | Unknown; no independently priced and settled cohort | Unknown / unknown |
| Other sports and markets | Not newly measured | Not newly measured |

New independent graded 75–<85% / 85–<95% legs **0 / 0**. Round-built 750x+ paper constructs / authenticated maker prices / proven +EV / settled / hits **0 / 0 / 0 / 0 / 0**; whole-day totals, calibrated joint chance, actual payout and fill haircut are unknown. Gross 750x / 1000x break-even **0.133333% / 0.100000%** before fees. Previously exposed selected mixed-sport Nov 13–15 context n=473: model/ask log loss .375/.313; observed/model/ask 89.6%/79.8%/90.6%. These are not fresh OOS results. [Scoreboard entry](SCOREBOARD_ENTRY.md).

**[OURS, OPEN]** Source-to-receipt latency may be associated in either direction with sale-bid shortfall and coverage near a live game's decisive events. Falsifier: a future fixed-roster, independently clocked cohort shows no such association under a preregistered, game-clustered comparison, including every missed scheduled slot. No latency association was measured here.
