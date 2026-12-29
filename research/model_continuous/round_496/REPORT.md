# Round 496 — Scout #243 tip-time buckets, post-Dec. 9 settled increment (exposed)

The strongest counterargument is decisive: this is an exposed, retrospective diagnostic. The tip-time buckets came from Scout #243's exploratory Dec. 4–9 sample, the games were already settled before this round's preregistration, the tracker quotes are quotes and not verified fills, and the primary bucket has only 27 games. The result is not held-out OOS and supports no rule, bonus, or promotion. Confidence is **high** in the verified counts, arithmetic, and null finding on this cohort; confidence in any generalization is **low**.

## What was tried

I scored the queue's IN PROGRESS item: Scout #243's tip-time buckets on a disjoint post-Dec. 9 settled increment, using the forward tracker's recorded near-tip calibrated model probability (`cal_p`) versus the exact-side ask and settlement. Held-out OOS, live-clock, reliability, and other assigned checks remain as reported by prior rounds: the Dec. 10 reliability refresh already exists (verified by round 494 and not duplicated), the live-clock audit remains 0 snapshots in 0 games, the Nov. 29 holdout stays blocked, CURRENT 9 waits for the unioned ledger, P1 is locked, P2 is done, and P3–P5 are blocked. Round 450's capture was not opened. No bets, orders, RFQs, spending, Firecrawl, or live-database writes occurred.

The frozen cohort in [PREREG.md](PREREG.md): forward-tracker finalized/settled yes/no tickers with Kalshi settlement converting to a US/Pacific date strictly after 2026-12-09; exclude round 494's 605 scored ticker-sides; use the last pre-tip snapshot with 0 < lead <= 3 hours, positive ask > bid, and midpoint >= 0.75, one row per `(ticker, side)`. Buckets use Scout #243's fixed UTC-5 Eastern clock. Preflight showed 0 existing looks for the new sample ID; the two planned looks were registered in `LOOK_LEDGER.jsonl`.

**Execution note:** the first script execution filtered midpoint before choosing the closest-to-tip snapshot, which did not match the prereg or Scout #243. It was corrected before finalizing; the two provisional rows were removed from the shared ledger under a file lock (only that sample's rows, leaving all other rows untouched), and the prereg-matching run re-registered the two looks. The reported numbers are from the corrected run and pass the recomputation checks in [verification_holm.json](verification_holm.json).

## Results (exposed, not held-out OOS)

Eligible cohort: **4,783** near-tip ticker-sides in **203** games, tip dates Dec. 10–13 PT, settlement dates Dec. 10–13 PT (NBA 2,293; NCAAB 2,084; NHL 406). Round 494's 605 sides are excluded. Quotes average ~1.8–2.5¢ wide.

By tip-time bucket (ET):

| Bucket | n | games | hit | mean cal_p | mean ask | mean mid | Brier cal_p − ask | LL cal_p − ask | hit − ask |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| before 7 PM | 1,958 | 109 | 89.79% | 88.08% | 89.91% | 88.67% | +0.00393 | +0.02560 | −0.13 pp |
| 7–9 PM | 1,859 | 65 | 86.82% | 87.09% | 87.94% | 86.96% | +0.00039 | +0.00108 | −1.11 pp |
| **9–10:30 PM (primary)** | **862** | **27** | **85.27%** | **87.01%** | **87.53%** | **86.62%** | **+0.00104** | **+0.00770** | **−2.26 pp** |
| 10:30 PM + | 104 | 2 | 83.65% | 87.40% | 88.07% | 87.14% | +0.00013 | −0.00171 | −4.41 pp |

Primary comparison (9–10:30 PM ET, 862 sides in 27 games):
- Paired Brier `cal_p − ask` = **+0.001040** (95% game-cluster bootstrap CI **−0.002052 to +0.005566**; Holm p 0.930, not significant). Positive favors the ask.
- Paired log-loss `cal_p − ask` = **+0.007704** (95% CI **−0.012951 to +0.042754**; Holm p 0.930, not significant).
- Mean ask 87.53%, mean `cal_p` 87.01%, hit rate 85.27%; hit-minus-mid = **−1.36 pp**, hit-minus-ask = **−2.26 pp**.

Scout #243's exploratory Dec. 4–9 late bucket showed hit-minus-mid **+1.9 pp** (n=928). On this disjoint post-Dec. 9 increment the point estimate is **−1.36 pp**, and the model's `cal_p` does not beat the exact-side ask on either paired score in any bucket's point estimate (all four Brier and three of four log-loss point estimates favor the ask; every main interval crosses zero). Late (>= 9 PM ET) legs total 966 in 29 games, below Scout #243's own 1,500-leg adoption bar, and the sign did not replicate, so no late-tip bonus is adopted.

By sport in the primary bucket (descriptive only, too few games for split conclusions): NBA n=586/8 games hit 83.96%, Brier −0.00026; NCAAB n=174/12 games hit 85.06%, Brier +0.00705; NHL n=102/7 games hit 93.14%, Brier −0.00177.

## Decision and next step

Nothing was promoted and production is unchanged. The Scout #243 tip-time bucket hypothesis is **DONE** for this fixed post-Dec. 9 increment with no replication of the exploratory late-bucket edge; do not reuse this cohort. A future test of any tip-time effect would need a genuinely new frozen prospective cohort with more late-tip games and independent custody; no new prospective capture is preregistered here. The full row-level result and source SHA-256 hashes are in [scout243_tip_buckets_result.json](scout243_tip_buckets_result.json); scoring code is [here](score_scout243_tip_buckets.py).

VERDICT_SUMMARY: PARTIAL with 0 new factor coefficients fitted, 862 newly scored exposed real-Kalshi comparisons in the primary 9:00–10:30 PM ET bucket (4,783 eligible near-tip sides in 203 games overall; Brier cal_p−ask +0.001040 [−0.002052, +0.005566], log-loss +0.007704 [−0.012951, +0.042754], both crossing zero), 0 newly scored prospective real-Kalshi comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots audited in 0 games (last audit: 0 snapshots), 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
