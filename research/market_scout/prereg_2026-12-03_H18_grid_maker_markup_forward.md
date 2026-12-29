# Prereg — H18 (forward): floor-test grid tickets, realized hits vs ask-product and vs calibrated model joint

**Frozen:** Thursday, December 3, 2026, ~9:55 PM PT (America/Los_Angeles). No settlement or result for any grid ticket has been looked at. The input is the field list of `data/real_kalshi_combos.jsonl` rows with `model_floor` set: 33 rows, all with slate_date 2026-12-03.
**Question (market structure, not the model):** on the $1 floor-test grid, is the maker markup (sweep 13: at ≥750x a ticket needs true joint ≈2.3x the ask product) beaten by our model floors? Equivalently: do the grid tickets hit more often than the price paid implies?

## Data
- Tickets: rows in `data/real_kalshi_combos.jsonl` with `model_floor` not null, `placed` true and filled contracts > 0, and slate_date from 2026-12-03 through 2026-12-16. One row per order_id. Rows that are paper-only or unfilled are excluded and counted.
- Price paid: all-in cost per $1 payout = stake_allin / payout_if_win (fee included).
- Benchmarks per ticket: ask_joint (product of leg asks) and cal_joint (calibrated model joint), both as logged at placement. They are never recomputed after the fact.
- Settlement: public Kalshi `GET /trade-api/v2/markets` for the combo ticker (result). Void legs follow the sweep-10 rule (H14), and a voided-down ticket is scored at its actual settlement value.

## Tests
- **Primary H18a:** sum(payout won) − sum(all-in cost), i.e. pooled ROI after fees. 95% CI from a slate-clustered bootstrap (2,000 reps, seed 20261218).
- **H18b (calibration of the two benchmarks):** observed hits vs Σcal_joint and vs Σask_joint. The statistic is a Poisson-binomial exact tail p for each.
- Descriptive only: the same results split by model_floor (70/75/80/85) and by target multiple. No claims are made from the slices.

## Bar
Hits on 50x–1000x tickets are rare, so power is very low. Expected hits at about 20 tickets/day × 14 days are on the order of 1–3.
- **high** = ROI CI lower > 0 with ≥ 200 tickets.
- **medium** = Poisson-binomial p < 0.05 that hits exceed Σask-implied, with ≥ 150 tickets.
- Anything else is **low**.
Zero hits is the most likely single outcome and is not evidence against the floors at this n. The report must say so.

## Scoring date
The first run is on or after Thursday, December 17, 2026 PT. Before then only a count check is allowed (tickets and legs, no results).

No changes after outcomes are viewed except as dated, post-hoc-labeled addenda.

## Addendum 1 — POST-HOC, dated Thursday, December 3, 2026, ~11:35 PM PT (raised by Blindspots Bot, research/blindspots/2026-12-03_h18-forward-prereg-includes-settled-day.md)
Correction to the "Frozen" line above. The Dec 3 slate was **not** unseen when this prereg froze. All Dec 3 grid tickets settled by about 7:48 PM PT, and commit 0ca01b3e9 ("results: Dec 3 final, 0 of 30 won ($31.46 lost)") landed at 8:09 PM PT, before this prereg was committed (bc1b7abb5, 9:51 PM PT). The author did not open that result, but it was public in the repo, so Dec 3 cannot count as forward data.
- **Change:** the confirmatory window is now slate_date **2026-12-04 through 2026-12-17** (still 14 slates). The Dec 3 rows are **excluded** from H18a, H18b and the confidence bar.
- Dec 3 is reported separately as a labeled in-sample descriptive line (0/30 hits; Blindspots reports about 0.835 calibrated-model expected hits and 0.931 at the ask). No claim is drawn from it.
- The first scoring run moves to on or after **Friday, December 18, 2026 PT**. All other text stands as frozen.
