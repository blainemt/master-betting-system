# Round 500 — Scout #243 tip-time contrast, Dec 16, 2026 PT forward-tracker increment (exposed)

The strongest counterargument is decisive: this is a retrospective, exposed diagnostic on a single date. The tip-time buckets came from Scout #243's exploratory sample, the Dec 16 games were already settled before this preregistration, the late arm has only 5 games, and the same Dec 16 tracker date was also inspected by the nightly deep 2026-12-17 report by sport/market. The quotes are recorded quotes, not verified fills. No tip-time rule, calibration change, or promotion follows. Confidence is **high** in the counts, arithmetic, and null interval; confidence in generalization is **low**.

## What was tried

No OPEN `## CURRENT` or P1–P5 item was scoreable this round: CURRENT 9 waits on the unioned historical-tier ledger, CURRENT 10 waits on live clock capture, CURRENT 19 is DONE and already compromised on the Dec 8 tickets, P1 and P3–P5 are BLOCKED, and P2 is DONE. Round 494's Dec 9 cohort and round 496's Dec 10–13 cohort were not reused, and round 450's sealed capture was not opened.

I continued Scout #243's fixed tip-time analysis on the newly finalized **Dec 16, 2026 PT** forward-tracker increment, using the recorded calibrated probability (`cal_p`) versus the exact-side Kalshi ask and binary settlement. To keep the cohort disjoint from round 498's Dec 16 CBB shadow near-tip study (which also uses the same CBB `cal_p` values), every `(ticker, side)` in round 498's 773 result rows was excluded; round 494's 605 scored sides were also excluded. This removed 508 ticker-sides that otherwise pass the near-tip/midpoint filters and 0 from round 494, leaving 1,265 sides in 30 games.

The frozen selection is in [PREREG.md](PREREG.md): finalized/settled yes/no tickers; last snapshot with `0 < lead <= 3h`; `ask > bid > 0`; selected midpoint `>= 0.75`; tip converts to US/Pacific date Dec 16, 2026; one row per `(ticker, side)`; clustered by game. Tip time uses Scout #243's fixed UTC-5 Eastern clock; `late` is `>= 9:00 PM ET` and `early` is `< 9:00 PM ET`. The primary look is the late-minus-early paired Brier difference `(cal_p - y)^2 - (ask - y)^2` (positive means the model is relatively worse than the ask late), with log loss clipped to `[0.001, 0.999]` as the secondary look. Both looks were registered under new sample ID `scout243_tip_time_dec16_2026_excl_r498` after `check_planned_looks` returned 0 existing looks; Holm correction is over these two looks.

**Execution note:** the first scoring run applied the midpoint filter before choosing the closest-to-tip snapshot, which did not match the preregistration (and could select a stale row when the last snapshot was wide). It was corrected to choose the last near-tip snapshot first and then keep selected midpoints `>= 0.75`. The two provisional ledger rows for this sample were removed under a file lock (only this sample's rows), and the corrected run re-registered the two looks; the corrected cohort exactly matches the 1,265-side metadata preflight in PREREG. Reported numbers are from the corrected run and pass [verification.json](verification.json).

## Results (exposed, not held-out OOS)

Eligible cohort: **1,265** near-tip ticker-sides in **30** games (NBA 1,123 sides / 13 games; NCAAB 99 / 13; NHL 43 / 4), tip date Dec 16, 2026 PT and settled Dec 16 PT. Quotes average ~2.1–2.2¢ wide in the two large buckets; the small pre-7 PM bucket is 8.4¢ wide. No overlap remains with round 498 or round 494.

By fixed tip-time bucket (ET):

| Bucket | n | games | hit | mean cal_p | mean ask | mean mid | hit − mid | hit − ask | Brier cal_p − ask | LL cal_p − ask |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| before 7 PM | 21 | 5 | 85.71% | 86.31% | 93.19% | 89.00% | −3.29 pp | −7.48 pp | +0.005311 | +0.022917 |
| 7–9 PM | 1,100 | 20 | 89.09% | 86.74% | 87.38% | 86.31% | +2.78 pp | +1.71 pp | +0.000467 | +0.001659 |
| 9–10:30 PM | 144 | 5 | 83.33% | 87.22% | 87.78% | 86.74% | −3.41 pp | −4.44 pp | +0.001586 | +0.005428 |
| 10:30 PM + | 0 | 0 | — | — | — | — | — | — | — | — |

Contrast (the registered test):

| Group | n | games | hit | mean cal_p | mean ask | hit − mid | Brier cal_p − ask | LL cal_p − ask |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| early (< 9 PM ET) | 1,121 | 25 | 89.03% | 86.73% | 87.49% | +2.66 pp | +0.000558 | +0.002057 |
| late (≥ 9 PM ET) | 144 | 5 | 83.33% | 87.22% | 87.78% | −3.41 pp | +0.001586 | +0.005428 |

- **Primary late-minus-early Brier contrast = +0.001028** (95% game-cluster bootstrap CI **−0.003862 to +0.015466**; Holm p 1.00, raw p 0.680).
- **Secondary late-minus-early log-loss contrast = +0.003371** (95% CI **−0.015469 to +0.067380**; Holm p 1.00, raw p 0.726).

The point estimates are in the direction Scout #243 flagged — the late bucket is worse than the ask on both scores while the early bucket is nearly tied — but the interval is wide and crosses zero, the late arm is only 5 games, and the late hit-minus-mid of −3.41 pp does not reproduce the exploratory +1.9 pp edge (it is negative). The cohort has only 144 late sides, far below Scout #243's 1,500-leg adoption bar, so no late-tip rule is adopted regardless of sign.

By sport in the late bucket (descriptive only; too few games for split inference): NBA 99 sides, NCAAB 15, NHL 30; the early bucket is dominated by NBA props (1,024 of 1,121 sides). Full per-sport tables and row-level data are in [scout243_tip_time_dec16_result.json](scout243_tip_time_dec16_result.json).

## Overlap and limitations

- Round 498's 773 CBB shadow ticker-sides and round 494's 605 sides are excluded by construction; overlap checks in [verification.json](verification.json) confirm 0 remaining ticker-sides from either.
- The Dec 16 forward-tracker date was examined by the nightly deep 2026-12-17 report for sport/market Brier (including NBA props and CBB spread). This round's late-minus-early tip-time contrast is a different aggregation and excludes round 498's CBB contracts, but it is still an additional exposed look on the same date's tracker settlements, not a new independent sample.
- The late arm has 5 game clusters, so the percentile bootstrap interval is fragile and likely understates tail uncertainty. The pre-7 PM bucket is 21 sides in 5 wide-quote NCAAB games and is descriptive only.
- The forward tracker records quotes, not verified fills; model-vs-ask comparisons do not establish executable returns or fee-adjusted edge.

## Decision and next step

No coefficients were fitted, nothing was promoted, and production is unchanged. The Dec 16 tip-time increment is **DONE** as an exposed diagnostic with no significant late-minus-early penalty and no replicated late-bucket edge; do not reuse this cohort. A future test of a tip-time effect would need a prospectively frozen multi-date cohort with more late-tip games and independent quote/model custody, not another slice of this date. No bets, orders, RFQs, spending, Firecrawl, production edits, or live-database writes occurred.

VERDICT_SUMMARY: PARTIAL with 0 new factor coefficients fitted, 1,265 newly paired exposed real-Kalshi comparisons in the Dec 16 tip-time contrast (144 late vs 1,121 early sides across 30 games; late-minus-early Brier +0.001028 [−0.003862, +0.015466], log-loss +0.003371 [−0.015469, +0.067380], both crossing zero and Holm p 1.00), 0 overlap with round 498 or round 494, 0 newly scored prospective real-Kalshi comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots audited in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
