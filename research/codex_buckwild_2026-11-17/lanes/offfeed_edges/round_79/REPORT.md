# Head coach: round 78 tested a rink effect, but the baseline needed a harder drill

Round 78's visitor-hit multiplier made its team forecast worse in both directions. It still did not have a real matched market or player-level prediction. This round built a separate prior-season index for visiting blocked shots and accounted for opponent shot attempts. The first frozen baseline was badly specified; its apparent improvement was unreliable. After freezing a correction, the fixed rink factor still did not prove useful. Next drill: obtain complete pregame NHL player rosters and histories, build calibrated player forecasts, and match a prospectively frozen forecast to a real ask and size. Do not keep tuning these same exposed seasons until a small positive result appears.

## NHL blocked shots: NOT_GO for promotion

The first [plan](PREREG.md) was committed as `673e26c07` before this round's results. Its prior assumed 150 blocks per 3,000 opponent attempts. That was a serious baseline error: in exposed 2025–26 the 10+ baseline predicted 25.26% against an observed 83.71%. It made the positive rink adjustment appear to improve log loss by .01026 [95% game interval +.00362, +.01680]; this does not show a good rink feature or a tradable edge. The 20+ baseline predicted only .51% versus 14.53% observed. We did not change or suppress that frozen result.

After observing that error, we froze the [adaptive correction](PREREG_v2.md) in `bbbb74295` before running it. It changes the starting block rate to 150/550; all other methods remain the same. This is an adaptive development replay, not a fresh validation. Positive gain means the rink factor improves log loss. Intervals resample games; the second interval resamples dates. BY adjusts all **16** comparisons across both plans, not the much larger prior research search.

| Exposed 2025–26 team blocks | Games | Baseline → adjusted log loss | Gain [95% game interval] | 95% date interval | BY q |
|---|---:|---:|---:|---:|---:|
| 10+, positive factor | 1,074 | .45621 → .45677 | −.00056 [−.00530, +.00396] | [−.00461, +.00363] | 1.000 |
| 10+, reverse factor | 1,074 | .45621 → .46001 | −.00380 [−.00850, +.00100] | [−.00815, +.00056] | .666 |
| 20+, positive factor | 1,074 | .40281 → .40096 | +.00185 [−.00245, +.00617] | [−.00244, +.00618] | 1.000 |
| 20+, reverse factor | 1,074 | .40281 → .40954 | −.00673 [−.01102, −.00232] | [−.01135, −.00226] | .065 |

The last q describes a **worsening**, not a winning direction. For 10+, actual / baseline / positive-factor hit probabilities were 83.71% / 90.78% / 90.88%; Brier scores were .13796 / .13809. For 20+, they were 14.53% / 11.45% / 11.86%; Brier .12055 / .12016. Even the corrected baseline is miscalibrated. In exposed 2024–25, 1,151 games, positive/reverse gains were +.00070/−.00699 for 10+ and −.00320/−.00706 for 20+. Full Brier, calibration, q values and intervals for all 16 comparisons are in [combined results](combined_family.json). The factor uses prior-season visitor rates adjusted for opponent attempts; it does not establish scorer causation. The modal-venue rule excluded 125 games in 2024–25 and 195 in 2025–26. Team and arena dependence is not fully captured by game or date resampling.

An [independent reconstruction](verification.json) reproduced all 16 losses from the saved index and same-day-safe team totals to within 1.3e-9. It does not independently validate the index or underlying source. The initial verifier run failed on a NumPy boolean-negation error; the corrected run passed. Confidence is **moderate** that these exact fixed adjustments lack a demonstrated improvement here; confidence about a different player model or profitable market is **unknown**. The [index](rink_blocks_index_v2.csv) and [code](score_v2.py) are research-only. There is no matched native ask, size or independent pregame prediction for these synthetic team thresholds, so ask log loss, real-fill calibration, paper ROI and +1¢ ROI are unknown. No feature was wired or promoted.

## Existing forward paper: NEEDS_FORWARD_DATA

The [read-only status refresh](results/STATUS.md) reported zero internally graded entries. We independently reconciled the existing Nov 25–29 paper cohort against previously saved public settlement receipts, with no new market requests. The [reconciliation](reconciliation.json) checks ticker, event and binary settlement, but does not independently establish game identity, displayed executable depth or a fill. Results below reuse the earlier cohort; they are not new independent outcomes. ROI uses saved prices and the fee proxy .07 × price × (1 − price), with the fee recomputed at +1¢.

| Frozen wind test | NFL matched wins / games | CFB matched wins / games | Saved-ask ROI / +1¢, NFL then CFB |
|---|---:|---:|---|
| W1 late under | 2/2 | 9/13 | +98.50% / +94.57%; +33.94% / +31.33% |
| W1e early under | 2/2 | 10/19 | +81.97% / +78.67%; −0.64% / −2.53% |
| W1a2 adjusted wind | 1/1 | 9/13 | +85.39% / +81.97%; +33.94% / +31.33% |
| W1m model rungs | 27/32 entries, 2 games | 115/212 entries, 13 games | +58.82% / +55.85%; +9.29% / +7.08% |

CFB W1 late ROI has game-clustered 95% interval −13.32% to +80.84%. Multiple rungs in one game are dependent. The wind rules need at least 40 qualifying windy games **per sport**, plus their other frozen gates. The NFL sample is too small for useful inference.

NBA S1L has 2,611 binary rungs in 25 games: adjusted / market-mid log loss .460480 / .460415, difference +.000065 [−.001107, +.001187] by game; hit / adjusted / midpoint averages 42.05% / 41.82% / 41.94%. Another 74 final nonbinary results were excluded; the midpoint is not an ask. The numerical leg count exceeds 150, but full cohort eligibility, game identity and scalar settlement treatment need independent verification before applying the frozen verdict. S1P has 10 wins in 23 picks from 12 games; saved-ask ROI −10.70% [−38.67%, +25.30%], or −12.57% at +1¢; fewer than 150 picks. N1b has zero signals and verified 30-minute follow-ups against 100 required; N1c has no authenticated qualifying first-public announcement paired to an exact-side quote against 60 required. CLV is unknown. No forward rule is promoted.

## Parlay readiness and operations

This round constructed **0** paper combinations at 750x+, obtained 0 maker prices and had 0 settled hits. Day-wide counts, joint chance and fill haircut are unknown. Gross break-even is .133333% at 750x and .100000% at 1000x; edge and break-even gap are unknown. New independently graded 75–85% and 85–95% legs: 0 and 0. [Ideas and open claim](IDEAS_AND_CLAIM.md) are local handoffs because the explicit scope prohibits editing the shared catalog and playbook.

Firecrawl credits spent this round: **0**. Live balance at 3:55 AM PT: **58,032**, above the 15,000 floor; concurrent use can change it. No Firecrawl harvest was run because its usual collectors write outside the allowed round folder. The collector was alive and untouched. Paper only; no orders, RFQs, tickets or pushes. No 2026–27 historical holdout or named sealed pool was opened.
