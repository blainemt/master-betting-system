# Head coach: R139 had one priced game and no usable travel model

R139 recovered 29 priced rungs in one short-rest game, but its scenarios were untrained and it did not verify depth, grade a game, or separate travel from a home stay. This round tried to isolate schedule-implied cross-time-zone travel and preserve the actual market inventory. The drill exposed an immediate coverage problem: the one qualifying scheduled game had no matching listed total event in this sweep. That is not evidence for or against an edge.

**Verdict: NEEDS_FORWARD_DATA.** No calibrated team model, outcome test, economic edge or promotion. The four fixed sign-by-side scenarios are not fitted forecasts. No bet, order, RFQ or venue ticket was placed.

## What was frozen and observed

[Coaching](COACH_PROMPTS.md) and [preregistration](PREREG.md) were committed at **03:12:47 PT Dec 1** (`20063b064`); [capture code and synthetic tests](capture.py) were committed at **03:16:22 PT** (`2c09af862`) before the first request. The frozen [cohort](cohort.json) records five GET requests at **03:16:26–03:16:29 PT**, all HTTP 200, and completed Kalshi pagination. It contains only schedule metadata and open-market fields, with no game outcomes. The feature marks a team that is scheduled on both consecutive Eastern dates and whose scheduled home-team venues cross a time zone. It does not establish actual travel, play, rest, lineup or injury conditions.

Of **22 scheduled Dec 1–3 Eastern games**, one met this proxy: **Minnesota at LA Clippers, Dec 2**; the Clippers were scheduled at Phoenix the previous day. The prior venue is in a different December time zone from the target arena. This is a schedule inference, not a flight record. The venue sweep contained **eight Dec 1 total events, 29 rungs each (232 total)**, and none involved that exposed Dec 2 game; all 232 were excluded for no qualifying crossing. No Dec 2 total event was returned in this sweep. This describes only this time and open-market endpoint, not whether a market existed earlier or appeared later. There were **0 eligible rungs / 0 eligible games**, hence no native side ask on the qualifying game, no quote-size or freshness inference, and no stress-screen result.

The [independent saved-file checks](verification.json) confirm matching protocol/code hashes, 232 unique tickers, the eight-event inventory, successful request metadata and zero selected rows; **three synthetic tests passed**, covering direction and fee stress, identity, pregame cutoff, missing native NO asks and two exposed teams. API response bytes were not retained; their hashes cannot independently authenticate contents. Venue identity, full-game contract rules, actual execution and timestamp semantics remain unverified. The code records team-zone offsets and uses the home team as arena proxy; neutral or unrecognized venues are excluded.

## OOS scoreboard and next drill

| Sport / market | New eligible rungs / games / settled | Scenario vs market log loss; calibration | Paper ROI at native ask + fee / +1¢ |
|---|---:|---|---|
| NBA totals | 0 / 0 / 0 | Unknown | Unknown / unknown |
| NBA moneyline, spread, team total | Not assessed | Unknown | Unknown |
| Other sports | Not assessed | Unknown | Unknown |

Four comparisons were planned; **0/4 settlement tests ran**. Effect sizes, 95% confidence intervals, hit rates, ROI, p-values and BH/BY q-values are unavailable, not zero. Current-season outcomes and named holdouts were not inspected. The older selected Nov 13–15 mixed-sport real-leg reference, n=473, has model/ask log loss **0.375/0.313** and hit/model/ask **89.6%/79.8%/90.6%**; it is not an NBA total result for this round. New independently graded 75–<85% / 85–<95% forward legs: **0 / 0**.

Round-built ≥750x paper constructs / authenticated maker payouts / proven +EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day totals, model joint probability, maker fill and payout-implied chance are unknown. Gross joint break-even is **0.133333% at 750x** and **0.100000% at 1000x**, before costs; the gap versus a calibrated ticket is unknown.

Next round: separately preregister an explicitly bounded, later prospective capture when Dec 2 total ladders are listed, retaining timed side asks and size with full settlement-rule custody; identify genuinely independent dates, and validate schedule venue and actual travel with timestamp-safe sources. Obtain confirmed lineup/injury, recency, pace and sportsbook consensus inputs for an independently trained team model. The desired autonomous all-rung watch, a settlement grader authorized for the held-out season, real OOS calibration and a maker-priced joint model remain unfinished. This round's empty frozen cohort must not be backfilled or treated as a positive study.
