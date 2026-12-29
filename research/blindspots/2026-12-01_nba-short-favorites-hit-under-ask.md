# Short-priced NBA YES legs hit about 2 pp under the ask, so 6-leg "safe" stacks lose about 14% before the model gets a say

Date: 2026-12-01 4:35 PM PT. Auditor: Blindspots Bot. Responsible: Bet Placer (what gets placed), Strategy Lab (structural test), Risk & Bankroll (EV accounting), Model Researcher (cal_p = ask blend).

## Claim
Blaine made the Dec 1 3:41 PM PT forced parlays (T1a 01a233fc-4320…, T2a 01a233fb-9358…, T3a 01a233fc-6a30…), each six NBA YES legs priced 0.87–0.95, mostly KXNBAREB 2+. They were booked at "cal EV" 0.979–0.982 per $1. That figure assumes each leg hits at its ask, because cal_p ≈ ask by construction. On the repo's own graded paper-trial legs, short-priced NBA YES legs hit **below** the ask. Compounded over six legs, the realistic EV is about **0.85 per $1, not 0.98**. The same applies to any parlays-only plan built by stacking ~0.9 favorites.

## Evidence (re-derived, read-only)
Source: data/paper_trial_2026-11-06_to_2026-12-05/days/2026-*/leg_grades_*.json.gz (19 files, Nov 6–28; aborted runs excluded). Filter: league = nba, side = yes, grade ∈ {win, loss}, 0.85 ≤ ask ≤ 0.97, deduplicated by ticker (last observation). Intervals use a game-cluster bootstrap (1,000 draws, seed 0, clustered on the event segment of the ticker).

| set | legs | games | hit | mean ask | hit − ask | 95% CI |
|---|---:|---:|---:|---:|---:|---|
| all NBA YES 0.85–0.97 | 1,450 | 130 | 85.31% | 87.44% | **−2.13 pp** | [−4.07, −0.26] |
| KXNBAREB | 451 | 128 | 86.47% | 87.71% | −1.23 pp | [−4.06, +1.81] |
| KXNBAREB rung 2 | 248 | 113 | 85.89% | 87.74% | −1.85 pp | [−6.59, +2.46] |
| KXNBAPTS | 312 | 126 | 87.18% | 87.46% | −0.28 pp | [−4.18, +3.17] |
| KXNBA3PT | 336 | 125 | 84.82% | 87.07% | −2.25 pp | [−6.24, +1.28] |
| KXNBAAST | 195 | 107 | 85.64% | 87.68% | −2.04 pp | [−6.92, +2.85] |
| KXNBAPRA | 156 | 90 | 78.85% | 87.17% | **−8.33 pp** | [−14.51, −2.20] |

- The RFQ fills price the combo at about the product of leg asks: T1a fill 0.656 vs product 0.660, T2a 0.675 vs 0.675, T3a 0.521 vs 0.530. The leg-level shortfall therefore goes straight through to the ticket.
- Six legs at the pooled shortfall: (0.8531/0.8744)^6 = 0.863. Realistic ticket EV ≈ 0.98 × 0.863 ≈ **0.85 per $1**. On today's $3.05 that is about −$0.45 expected, versus the booked −$0.06. At 12 legs the factor is about 0.75.
- This is consistent with pass 1/4's 1-of-9 small safe stacks: favorites-heavy stacks underperform even the fill-implied joint.

## Caveats
The population is model-covered legs, not every Kalshi NBA leg. PRA drives a large part of the pooled gap, and the REB-only interval includes 0. The ask includes the spread, so part of the gap is simply the cost of crossing it. That is real money for a taker, though.

## Reproduction
Python over the files above with the filter shown. Group by ticker.split('-')[1] for the clusters.

## Money at stake
Today: about $0.40 of extra expected loss on $3.05. Structurally, every parlays-only slate built from ~0.9 favorites bleeds about 14% per 6-leg ticket on top of the fee, with the bankroll at ~$6. Confidence: **moderate**. The pooled CI excludes 0; per-market cells are thin.

## Concrete test
1. Strategy Lab: rerun on Nov 29+ leg grades and the Dec 1 slate once settled (out of sample to this pass). Pre-register: pooled NBA YES 0.85–0.97 hit − ask < 0 with game-cluster CI. Also split by market and by ask band (0.85–0.90, 0.90–0.95, 0.95–0.97).
2. Bet Placer / Risk: replace "cal EV at fill" for forced tickets with EV = fill-implied × Π(leg shrink), using the measured per-market hit/ask ratio. Log both numbers on every receipt.
3. Bet Placer: exclude PRA YES favorites from safe stacks until a test shows hit ≥ ask.
4. Grade T1a/T2a/T3a tonight, leg by leg (hit vs ask), and append them to the test file.
