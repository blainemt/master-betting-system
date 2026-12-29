# Head coach: the last drill never reached the market

Round 136 tested a prior-game absence proxy on repeatedly searched NBA history, failed its predictive gate, and had neither target-game availability nor an authenticated Kalshi price. That cannot establish an edge. The next drill is a prospective, priced cohort with both sides, actual book depth, a real settlement and a genuinely independent confirmation period.

**Verdict: NEEDS_FORWARD_DATA.** We froze **94** sized native CBB contracts across **47** scheduled games for Dec 1: 47 spreads and 47 totals. They were selected before tip and have not been graded. There is no measured ROI, calibration, model advantage or new promotion. C1.8 remains OPEN/SPEC under its original NBA/NFL/NHL preregistration; this is a separate CBB adaptation, not a test that can change the original claim's status. C5.5 was not tested.

The [protocol](PREREG.md) and [coaching review](COACH_PROMPTS.md) were committed in `70dfdb23a` before quote retrieval; the [GET-only capture script](capture.py) was committed in `20869ef1c` before retrieval. The new [OURS] contrarian hypothesis is that wide books could be *better* calibrated at their midpoint if asymmetric liquidity withdrawal conveys uncertainty; the opposite direction is equally testable. The mechanism is conjecture. This is T-C1.8-v2, not a modification of the frozen C1.8 test.

## What was actually captured

At 11:05–11:06 p.m. PT Nov 30, the collector obtained the Dec 1 ESPN college schedule, fully paginated native open spread and total event metadata, and the native order books. It requested 1,719 target-date books in 46 total HTTP responses, with no reported retrieval errors; the exact response bytes, local UTC/monotonic request times and hashes are in the compressed [receipt](capture_2026-12-01.json.gz). No orders, accounts or RFQs were requested. The screen used exact normalized team-name matching, half-point contract subtitles and both book sides with at least one displayed contract; it selected the lexicographically first eligible ticker per physical game and family, without using settlement. Every retained book response ended at least one hour before the matched scheduled start. Size is a displayed quote, not a fill, and nonbinary settlement, event matching, official rules and later corrections still require review.

| CBB market | Selected contracts / games | Mean YES bid / ask | Mean width | Narrow <8¢ / wide ≥8¢ |
|---|---:|---:|---:|---:|
| Spread | 47 / 47 | 26.55¢ / 36.94¢ | 10.38¢ | 35 / 12 |
| Total | 47 / 47 | 83.06¢ / 96.38¢ | 13.32¢ | 28 / 19 |

The screen found 94 matched events and 1,353 eligible market rows before choosing one per game/family; it excluded 18 unmatched or ambiguous events, 114 markets with missing required book depth and six markets with unverified semantics. Exclusion counts are at different levels and are not a single funnel denominator. The extreme total asks show that lexicographic threshold selection produces a highly unrepresentative sample; a difference between width groups could also reflect price and rung composition. The precommitted study does not correct this, so even a later descriptive difference must not be interpreted causally or generalized.

The [frozen cohort](frozen_cohort_2026-12-01.json) records each ticker, game, timestamps, asks and sizes. A separately written [verification](verification.json) checked all 46 response hashes and reconstructed both asks, sizes, game/family uniqueness and the one-hour timing guard for all 94 selected contracts. It did not independently reconstruct selection completeness or verify schedule identities, contract terms, venue clocks, settlement or execution. The [selection code](screen.py) was written after the quote capture but applies the earlier committed selection rules; it was not committed before retrieval. That weakens code custody and is not equivalent to a fully precommitted operational pipeline.

## Scoring status and scoreboard

The protocol prohibits accessing this cohort's outcomes before **Dec 2 at 4:00 a.m. PT** and until all selected markets are terminal. A [future grader](grade_after_settlement.py) was prepared and its early guard refused to fetch results. It also requires a separately documented settlement/identity review keyed to the frozen cohort hash; the guard does not prove the remaining grader or venue rules are correct. No task was scheduled and no automatic future capture or grading was started. A reviewer must authenticate terms, corrections, voids and event matches before running it.

| Sport / market | Settled independent contracts | Model / ask log loss and calibration | Paper ROI at ask / +1¢ |
|---|---:|---|---|
| CBB spreads | 0 | Unknown / unknown | Unknown / unknown |
| CBB totals | 0 | Unknown / unknown | Unknown / unknown |
| Other sports and market types | Not assessed | Unknown | Unknown |

Four planned two-sided economic tests (YES and NO, spread and total) remain **unscored**, actual m scored = 0; the prereg's conservative placeholders are p=1 and BH/BY q=1 for each of the four slots. No effect size or confidence interval exists yet. Even once this one date settles, the prereg requires at least 10 dates for inferential testing, so it can only yield descriptive results; a multi-date extension needs its own preregistration before collection. No independent model forecast was frozen. The earlier selected mixed-sport Nov 13–15 reference is n=473, model/ask log loss .375/.313 and observed/model/ask 89.6%/79.8%/90.6%; it is not this round's sample.

This round built **0** 750x+ paper tickets, collected **0** maker combo payouts and has **0** settled ticket hits; full-day totals are unknown. Gross break-even joint probability is **0.133333% at 750x** and **0.100000% at 1000x**, before costs. A calibrated joint chance, actual haircut and EV gap remain unknown. No executable 99%-versus-50% gap was established.

## Next drill and boundaries

After the embargo and terminal settlement, independently verify the 94 event identities and settlement terms, document the review against the cohort hash, and grade every captured side including nonbinary exclusions. Freeze a new, multi-date cohort before collecting its quotes, with price-balanced threshold selection and a separately sealed future replication; do not retrofit those changes into this protocol. Keep C1.8 OPEN/SPEC and do not promote any model or execution rule.

The explicit round-only write boundary prevents edits to shared playbook files, `claims.json`, integration, class outline, engine or feature universe; the [handoff](PLAYBOOK_HANDOFF.md) and [scoreboard entry](SCOREBOARD_ENTRY.md) preserve the requested reconciliation without claiming it was done. The shared scoreboard was not committed because it had concurrent unrelated staged changes. Earlier mandated coach-log reading displayed historical H_SPREAD aggregate summaries; no underlying named protected pool, R18F pool or round 223 embargoed outcomes were opened or used. This was avoidable exposure and those displayed summaries cannot be treated as unseen. The very large prior-report archive and all new literature/other-lane reports were not exhaustively reviewed; no claim of complete novelty is made. No bets, orders, RFQs, tickets, pushes, deletions, protected-service changes or frozen-prereg edits occurred.
