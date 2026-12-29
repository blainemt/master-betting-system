# Grok round 013 REPORT — held-out r001 check, Dec 11–14 scored, last-hour top-band drift test

Written 2026-12-15 ~10:05 PM PT. Paper only. No bets, orders, or RFQs. No production change.

## Counterargument first
- The held-out r001 PASS has one stale date. Dec 14's last pre-tip tracker snapshots were logged a median **20.9 h** before tip (q10 11.9 h), the same kind of early ask that gave round 001 a false result. The other 4 dates had a median lead of 1.0 h. With Dec 14 dropped, only 4 fresh dates remain, which is below the 5-date minimum, so the strict fresh-only version is not scoreable yet. The 4 fresh dates pool to a ratio of about 0.74 (0.1796 / 0.2435) and Dec 14 alone is 0.77, so the stale date is not what drives the result. Dec 12 also dominates the sample (102 of 189 games).
- The drift test uses the same Dec 3–10 nights as r009–r012. This is look #2 on the disjoint quote-log leg set. The result is exposed. It is not OOS.
- The preregistered verdict came out INCONCLUSIVE, not FALSIFIED. That happened only because the within-leg A−B difference is −0.09pp with a CI of [−0.13, −0.04]pp. That is a tiny, mechanical selection effect: banding by late mid picks legs whose price drifted up. Banded by the early mid, A−B is +0.01pp [−0.03, +0.06].

## 1. Held-out r001 (rules frozen before Dec 10). Result: PASS under the frozen rule
`heldout_2026-12-10_2026-12-14/`. Dates Dec 10–14 (5 held-out dates), 1,989 finalized legs (ncaab/nhl, ask .80–.95).
- K=12: realized parlay rate 0.1755 vs ask-product 0.2362, ratio **0.743, date-bootstrap CI [0.619, 0.852]**, entirely below 1.0 on 5 dates, so **PASS**. Per-date ratios: Dec 10 0.70, Dec 11 0.50, Dec 12 0.83, Dec 13 0.91, Dec 14 0.77.
- K=16 (4 dates with ≥16 games): ratio 0.680 [0.522, 0.833].
- Meaning: on held-out dates, 12-leg ask products overstated the real hit rate by about 26%. Ask-implied parlay odds are too optimistic.

## 2. Dates scored (exposed, `daily/`)
| date | legs / games | median lead |
|---|---|---|
| Dec 11 | 501 / 21 | 1.0 h |
| Dec 12 | 3,302 / 111 | 1.0 h |
| Dec 13 | 1,327 / 34 | 1.0 h |
| Dec 14 | 220 / 13 | **20.9 h (stale)** |

Dec 15 games were still in progress.

## 3. Item: last-hour drift toward favorites in the top band (falsifying r010's watch item)
Cohort: quote-log legs that were never in the tracker, Dec 3–10. The comparison is within-leg: LATE snapshot (lead q10/median/q90 0.29/0.33/0.42 h) vs EARLY snapshot (1.78/1.86/1.94 h) on the same leg. 21,697 settled pairs.
- Primary (late mid .95–.995): **1,545 legs / 363 games / 8 dates**. Hit rate 0.9722 vs late mid 0.9712, so y−mid_late is **+0.10pp [−1.00, +1.09]**. y−mid_early is +0.19pp [−0.90, +1.17]. A−B is −0.09pp [−0.13, −0.04], with 8/8 LODO between −0.07 and −0.10pp. y−ask_late is −1.37pp.
- Secondary (banded by early mid): 1,535 legs. A −0.01pp [−1.20, +1.06], A−B +0.01pp.
- Sport × market (n≥30): every segment's mid drift is ≤0.3pp. NBA spread y−mid is −2.6pp (n=199), descriptive only.
- **Preregistered verdict: INCONCLUSIVE.** In substance, r010's −1.0pp "last-hour drift" is **not reproduced**. Top-band mids 20 min and 2 h before tip are equally fair, to within 0.1pp. The top-band cost sits in the spread: ask is −1.37pp, consistent with r009, r010 and r012.

## Exposed vs held-out counts
- Held-out OOS: 1,989 r001 legs on 5 dates (K=12 PASS).
- Exposed: 5,350 daily legs (Dec 11–14), plus 1,545 primary and 1,535 secondary drift legs (Dec 3–10).
- Promotions: 0.
- Not run: the frozen Dec 11–17 and Dec 12–18 windows (incomplete; no partial runs). Round 450 was not touched.

## Ticket building / promotion
- The r001 held-out PASS supports discounting ask-implied parlay probabilities: 12 legs priced at ask hit about 0.74× as often as the ask product says. A ticket shown as "20x at ask" is really worth about 0.74× that in hit probability. This is a pricing/sizing realism note, not a model promotion.
- Re-run once Dec 15–16 finalize to get ≥5 fresh (≤4 h lead) dates before treating it as firm.
- No lead-time rule. No need to place top-band legs earlier or later.
- Judging legs at mid (not ask) stays the candidate, pending the Dec 11–17 held-out.

VERDICT_SUMMARY: r001 held-out PASS (K=12 realized/ask-product 0.743, CI [0.619, 0.852], 1,989 legs, Dec 10–14, though Dec 14 asks were stale at 20.9 h median lead); Dec 11–14 scored; r010 last-hour top-band drift INCONCLUSIVE by rule but not reproduced (within-leg y−mid_late +0.10pp [−1.00, +1.09], A−B −0.09pp, 1,545 legs/363 games/8 exposed dates; ask −1.37pp); no ticket rule change, 0 promotions; confidence: moderate
