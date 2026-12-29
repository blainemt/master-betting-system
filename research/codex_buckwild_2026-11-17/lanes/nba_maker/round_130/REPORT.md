# Head coach: a stale placement is not a maker order

Round 129 correctly rejected all 14,246 placements as too stale for the forward protocol, but did not show how the next recorded ask changed the order classification. This round measured that gap without claiming a fill. The next drill is a genuinely prospective book with sequence, depth and queue evidence; another retrospective replay of these stale decisions will not establish edge.

## Verdict: NEEDS_FORWARD_DATA

**No maker EV, model improvement or promotion is established.** Confidence is high in the internal reconstruction and low in generalizing this thin, repeatedly exposed sample. The [coaching prompts](COACH_PROMPTS.md) and [preregistration](PREREG.md) were committed as `7b52431ee` before the test. The prices and timestamps are inherited, not independently authenticated.

The fixed replay matched **14,246 rule rows**, representing **4,015 distinct ticker/horizon decisions in 16 games**, without reconstruction mismatches. Of those, **1,531** decisions had a first subsequent positive-depth ask within 15 minutes and before the inherited expiry; **2,484** had their first later snapshot over 15 minutes away. The quotes used for the initial decisions are stale by the 120-second forward standard. The first later snapshot is not necessarily the book at placement, and cannot reveal intervening moves or an order's execution.

| Intended placement | Matched decisions | Later comparable books / games | Ask rose / fell / unchanged | Mean later-minus-initial ask | Median delay after decision |
|---|---:|---:|---:|---:|---:|
| T−6h | 1,452 | 443 / 2 | 101 / 55 / 287 | +0.196¢ | 60.3 sec |
| T−2h | 1,313 | 841 / 4 | 67 / 42 / 732 | +0.029¢ | 72.9 sec |
| T−60m | 1,250 | 247 / 1 | 20 / 35 / 192 | −0.101¢ | 87.3 sec |
| T−15m | 0 | 0 / 0 | unavailable | unavailable | unavailable |

For the comparable books, median initial quote age was **1,383.0 / 355.1 / 530.9 seconds** at T−6h / T−2h / T−60m. Means above weight ticker decisions, not games; repeated rungs and horizons are correlated. Games represented in the three rows may overlap. The preregistered equally game-weighted mean changes were **+0.216¢ / +0.022¢ / −0.101¢**. There were only **2 / 4 / 1** comparable games, so none of the four horizon slots met the five-game inference requirement: **0 tests run**, no confidence intervals, and BH/BY q=1 are bookkeeping for untestable slots, not evidence of a null. The local four-slot family does not correct prior adaptive research.

## Price-classification drill

For the midpoint rule, all recorded base bids were passive relative to the stale initial quote by construction. Among comparable books, the same bid was at or above the *later* ask for **29/443** T−6h, **25/841** T−2h, and **22/247** T−60m decisions. This means a stale classification can disagree with a later snapshot; it does **not** show that any order actually crossed at placement or that a resting order filled.

The +1¢ bid stress was already at or above the initial ask for **670/1,452** T−6h, **1,169/1,313** T−2h and **919/1,250** T−60m midpoint decisions. A stress test that assumes all of these are resting maker orders would misclassify them against even the saved book. The analysis recomputes original and stressed classifications for all four price rules in [results.json](results.json); their row counts differ because the inherited decision file already selected its rows. In particular, **zero** recorded base bid+1¢ orders were marketable initially; this does not measure the frequency of one-cent spreads in the full market. NO-side depth and the 15-minute cohort are unavailable. All **32** prospective economic slots remain untested; fill rate, time to fill, adverse selection, injury-news timing, profit and CIs are unknown.

[Kalshi's fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf), effective July 7, 2026, states a default maker multiplier of zero with listed exceptions and a general taker formula of `0.07 × contracts × price × (1−price)` before rounding. Its [fee page](https://kalshi.com/fee-schedule) separately lists maker fees on most combos. Exact NBA series, account, date, size and rounding must be checked for any future calculation. The 0.07 term is a taker stress, not a verified NBA maker fee.

## Next drill and parlay readiness

Use the unchanged [round 37 forward protocol](../round_37/FORWARD_PREREG.md) to capture prospectively frozen paper decisions with as-known and actual tip, both sides and depth, venue and receipt sequencing, trades, queue, halts, independently timed injury news and final settlement/voids. Replay actual initial and +1¢ stressed paths; report both game/date dependence and 32-cell multiplicity. Discovery Oct 2027–Jan 2028, validation Feb–Apr 2028; Oct 2028–Jan 2029 final remains separately gated and sealed. The present development audit does not implement the multi-season predictive factors prioritized in NEXT_FOCUS.

A new **open** hypothesis is that a fixed upward stress changes passive/taker classification disproportionately in narrow-spread markets. It could run in the opposite direction for the probability of fill and net return after queue and fees. Falsify it on prospectively captured sequenced books by comparing fixed midpoint and +1¢ decisions within game and date, with no order submissions, independent validation and the registered 32-cell correction. This diagnostic only shows the mechanical classification on a selected historical slice.

| Sport / market | New independent priced model legs | Model vs ask log loss / calibration | Paper ROI at authenticated ask |
|---|---:|---|---|
| NBA player props | 0 | unavailable | unavailable |
| Other sports and market types | not studied | unavailable | unavailable |

The prior mixed-sport, selected and exposed reference is **473 legs**, model/ask log loss **0.375 / 0.313**, hit/model/ask **89.6% / 79.8% / 90.6%**; it is not new OOS evidence. New independently graded 75–<85% / 85–<95% legs: **0 / 0**. This round built **0** 750x+ paper combinations, priced **0**, proved **0** positive EV, and had **0/0** newly settled hits. Whole-day totals, calibrated joint chance and actual fill haircut are unknown. Gross 750x / 1000x break-even joint probabilities are **0.133333% / 0.100000%** before costs; the model-to-fill gap is unknown.

## Verification and boundaries

[study.py](study.py) retains all rule cells and [results.json](results.json) retains source hashes, exclusions, descriptive effects and family accounting. An independently implemented midpoint-only as-of join [verification](verification.json) reproduces counts, ask directions and base/stressed classifications; it shares the same inputs and does not authenticate those inputs, other rules, venue execution or the game-level statistics. The initial attempt exposed a timestamp-unit bug and produced no result; the corrected script converts times explicitly to nanoseconds before replay. No sealed holdout, real-bet data, recorder, watchdog, app, daemon, frozen list or prior preregistration was changed or inspected. No bets, orders, RFQs or venue tickets were placed. Commits are local only.
