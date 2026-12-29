# Head coach: round 142 left a hole in custody

Round 142 protected the seal and prepared a continuation, but its launcher only checks the original R140 directory and its own destination. Another lane-round reservation for the same date can escape that check. Fixing detection is useful, but it does not collect a slate, score an outcome or establish an edge. Next drill: reconcile the date across rounds immediately before collection, then collect the original R140 protocol on eligible dates and grade only after its original gates.

## Verdict: NEEDS_FORWARD_DATA

**Confidence: high** that the documented launcher check is local and that the eight synthetic checks pass; **unknown** for NBA predictive or economic edge. Three already-open preregs are formally reported below; none is retired or scored. Zero new scientific preregs, zero new market captures, zero scored outcomes and zero model promotions. The [work plan](PREREG.md) was committed as `1eaa358e6` before the checks; it is not a new research preregistration.

| Frozen study | Existing prospective screen, from its prior report | Status |
|---|---|---|
| [R138](../round_138/REPORT.md), opposite winner representations | 8 games, one date; no positive stressed savings in either direction | No settlement read this round. Await full terminal settlement and compatible terms; discovery inference requires 30 games and 10 dates. |
| [R139](../round_139/REPORT.md), opposing width | 8 games, one date; zero eligible scenario selections | No settlement read this round. Discovery inference requires 100 games, 10 dates and 30 unequal-width games. |
| [R140](../round_140/REPORT.md), width changes | 8 games, 16 markets, one date; zero changes and zero scenario selections | No settlement read. Earliest Dec 1-slate scoring is Dec 2, 4 a.m. PT after every eligible market is terminal; inference requires 100 games, 10 dates and 30 changed-width games. |

These are prior recorded quote-screen counts, not outcome scores, fills, or evidence of positive EV. R140 specifies both signs, discovery Dec 1–14, validation Dec 15–28, and a sealed final cohort Dec 29–Jan 11. There are four planned two-sided model slots with BH/BY family m=4; **0/4 ran here**, so no p-values, adjusted q-values, effect sizes or confidence intervals exist for this round. Cost calculations retain its original unrounded fee proxy `0.07*P*(1-P)` and the same-selection +1¢ stress; no new economic calculation is available. Actual arrival prices, liquidity, compatible rules and game settlements remain unverified.

## Custody check

[Advisory scanner](check_r140_duplicates.py) examines names only within this lane for an R140 `r140_YYYY-MM-DD` reservation in another round and original R140 date-specific capture/cohort files. It flags an empty or failed named reservation and fails on filesystem-walk errors; it does not inspect reservation contents, held-out directories or market results. On the Dec 2 date it found no matching names at this inspection, not a guarantee that the date will remain free. Eight [synthetic tests](test_check_r140_duplicates.py) passed, covering cross-round reservations, failed reservations, original files, unrelated files, unsupported dates, unreadable directory errors and the clear case. The first test invocation used a wrong relative path and failed to create or run the tests; the corrected run passed.

**This does not fix the launcher by itself.** The scan is not an atomic lock; another worker can reserve after it runs. It cannot detect differently named copies, symlink targets or captures outside the lane, does not prove a date is uncaptured, and is not integrated with R142's launcher. A future operator must coordinate and reconcile independently immediately before capture, preserve failures, and review both original and continuation files. Later-date scoring and a multi-date analysis remain unimplemented. No future collection was scheduled or performed.

## Scoreboard and parlay readiness

| Sport / market | Newly settled independent observations | Model / ask log loss; calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| NBA game winner, R138–140 | 0 | Unknown; no settled outcomes or trained model | Unknown / unknown |
| Other sports and markets | Not assessed | Unknown | Unknown |

Previously reported selected Nov 13–15 mixed-sport legs: n=473, model/ask log loss approximately .375/.313, hit/model/ask 89.6%/79.8%/90.6%; these are not new NBA forward data. Round-built 750x+ paper constructions / authenticated payouts / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day counts, maker haircut and calibrated joint probability remain unknown. Gross break-even is **0.133333% at 750x** and **0.100000% at 1000x**, before fees; no reliable joint estimate exists to compute a gap.

Next: at or after the original time gates, assess all-market terminal status and score eligible frozen cohorts using their own protocols; do not fetch outcomes early. Continue R140 only on a fresh, reconciled eligible date using unchanged code; develop and validate a multi-date scorer separately before inference. [OURS, OPEN] Depth withdrawal without a price change may predict future price movement or settlement residual in either direction; no claim of novelty or evidence, and no new preregistration, is made here.

A mechanical inventory read 737 main-round reports (4,052,677 bytes; path-and-content SHA-256 `7eb36e821976ff28f40765ce6eb471bd2bbd2d406cde793ed3135f102c31a447`). This is not a substantive individual review of all reports; the recent lane and relevant protocols received targeted review. No bet, order, RFQ, ticket, push, protected-service change, frozen-file modification or sealed-outcome read occurred.

VERDICT_SUMMARY: NEEDS_FORWARD_DATA; three prior studies formally reported, zero new scientific preregs, zero economic tests and promotions; eight synthetic custody checks pass; no future collection scheduled.
