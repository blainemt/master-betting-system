# Round 494 — exposed Scout diagnostic, no promotion

The strongest counterargument is decisive: both game-clustered intervals cross zero, the 605 comparisons come from one NCAAB slate, and every scored quote came from the tracker’s very wide early-book cell. The point estimates favor the recorded model probability, but this does not establish an edge. Confidence is **high** in the verified counts and arithmetic; confidence in generalizing the apparent advantage is **low**.

## What was completed

The December 10 printed Model % reliability refresh reproduces the existing table without reopening outcomes. It covers 5,262 source ticker-sides; 242 were excluded, leaving 5,020 sides in 16 games with 2,304 hits. This adds 0 newly scored sides and 0 new held-out comparisons. The recorded asks are quotes, not verified fills. The refresh and its arithmetic check are in [the dated refresh](../reliability_2026-11-29/2026-12-10_REFRESH.md) and [the round verification](reliability_verification.json).

The frozen live-clock test remains **WAITING**. Its last audited output contains 0 eligible clock snapshots in 0 games, 0 timed asks and 0 unpriced prospective scores. The queue bars repeating the source scan until a new eligible capture exists, so this round did not repeat it or open the November 29 live-ticket receipts. The November 29 held-out item remains locked; this round adds 0 qualifying held-out comparisons.

I preregistered and scored a bounded exposed diagnostic for Scout #233. The cohort uses Dec 9 NCAAB ticker-sides whose Kalshi results were recorded as settled Dec 10, after Scout #233’s prior exploratory run. Of 754 settled sides, 622 had a qualifying quote at least 18 hours before tip, across 37 games. The fixed early-width split contained 605 wide sides, 9 middle-width sides and 8 tight sides; only the wide group was scored. This is an exposed diagnostic because the cohort had settled before this round’s hypothesis test was frozen. It is not held-out OOS.

For the 605 wide-book comparisons, the recorded calibrated probability (`cal_p`) averaged 85.17%, the exact-side Kalshi ask averaged 93.01%, and the hit rate was 85.62%. Model-minus-ask Brier was **−0.002070** (95% game-bootstrap interval **−0.014169 to +0.011346**); model-minus-ask log loss was **−0.066259** (interval **−0.141536 to +0.011822**). Both intervals cross zero. The estimated mean quote width was 32.79¢. These are Kalshi quote comparisons from the forward tracker, not verified fills or ticket returns. The full scored rows and source hashes are in [the result file](scout233_result.json); the scoring code is [here](score_scout233.py).

## Decision

No factor coefficient was fitted, and no model or policy was promoted. Production was left unchanged. No bets, orders, RFQs, spending, Firecrawl, or live-database writes occurred. The CBB game-line backfill report was read; this test uses a separate Dec 9 forward-tracker cohort, and it does not continue the historical backfill study.

The next useful step is a multi-date test whose width/lead-time rule is frozen before tip, with model probability and exact-side ask recorded together and final settlement after the freeze. Keep the live-clock item waiting until a new timestamped player-state capture and synchronized ask exist. Do not reuse this Dec 9 cohort as held-out evidence.

VERDICT_SUMMARY: PARTIAL with 0 new factor coefficients fitted, 605 newly scored exposed real-Kalshi comparisons, 0 newly scored prospective real-Kalshi comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
