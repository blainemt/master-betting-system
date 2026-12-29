# Head coach: stop treating a clock improvement as a sale signal

Round 129 measured how much two game-state forecasts changed between Q1 and halftime, but it left the joint probability, executable bid and official settlement status unproven. This round tested one weakness in the joint: do fixed pairs of Q1 home leaders win together more or less often than the product of their later forecasts says? The answer on the exposed historical data is inconclusive. Next drill a genuinely timed conditional joint forecast against a position-sized native sell bid; do not fit a cash-out threshold from a synthetic pair.

**Verdict: NOT_GO for a cash-out rule or model promotion; NEEDS_FORWARD_DATA for NBA and NFL sale economics.** Neither of the two preregistered developmental diagnostics passed. This is not evidence that independence is true or that cashing out is unprofitable. [Preregistration](PREREG.md) and [coaching](COACH_PROMPTS.md) were committed as `aebfb99f7` before results were examined.

## What we tested

Fit the fixed round-129 halftime logistic winner model on 951 discovery games with home teams leading after Q1, using halftime margin and total; target includes overtime. In each validation season, pair the eligible games on the same calendar date by sorted numeric ID, no game reused, and compare the product of their predicted home-win probabilities with whether both homes won. This is a synthetic survivor state, not an actual officially settled leg or proof of a simultaneous decision clock. The seasons were previously exposed; this is historical development, not independent prospective OOS. The available 2021–22 play-by-play was absent and 2022–23 incomplete. Current 2026–27 and other sealed data were not opened.

| Historical season | Pairs / dates | Both win: actual vs product | Joint actual minus product; date-cluster 95% CI | Cross-product of leg forecast errors; date-cluster 95% CI |
|---|---:|---:|---:|---:|
| 2024–25 | 246 / 141 | 51.22% vs 51.89% | −0.67 pp [−5.88, +4.45] | +0.0050 [−0.0180, +0.0289] |
| 2025–26 | 242 / 141 | 52.48% vs 51.47% | +1.01 pp [−5.29, +7.32] | +0.0185 [−0.00002, +0.03745] |
| Pooled | 488 / 282 | 51.84% vs 51.69% | +0.16 pp [−3.94, +4.27] | +0.0117 [−0.0032, +0.0272] |

Pooled leg actual vs model was 70.90% vs 71.96%; joint forecast log loss .5781 and Brier .1968. These are **not** comparisons with a native Kalshi ask. Joint calibration can look good even when marginal bias and dependence offset one another. The centered error cross-product does not isolate conditional dependence in the presence of forecast error or omitted factors. Both seasonal joint-calibration estimates even have opposite signs; uncertainty for the error cross-product spans zero.

Pooled two-sided date sign-flip p values were .9392 and .1269; BH q 1.0000 and .5076, BY q 1.0000 and 1.0000. Family **m=4**: two diagnostic tests actually run and two unavailable NBA/NFL economic tests treated as p=1 for multiplicity only. The much larger adaptive search count is unknown. Date-cluster bootstrap uses 10,000 draws; sign flips use 20,000 and require symmetry. No game appears in two pairs, and date clustering joins games and pairs on the same date. These intervals condition on fitted forecasts, pair selection and source records, and do not cover training uncertainty, repeated teams, previous searches, missing-game selection or timing errors. [Study](study.py), [results](results.json), and [verification](verification.json) are reproducible; verification passed 32/32 checks for aggregate arithmetic, multiplicity, gates and committed prereg bytes, but did not independently validate source rows, resampling, venue clocks, finality or execution.

## Cash-out economics and next drill

This round obtained **zero** eligible contemporaneous NBA or NFL combo bid / custodied forecast / official survivor / settlement pairs. The difference between selling and holding, its confidence interval, fee-adjusted ROI and a sell threshold `k` are therefore unknown. The motivating three-ticket NFL episode is a selected, overlapping case, not evidence of expected profit. Entry RFQ haircuts are not sale bids. The proxy fee is `0.07 × P × (1−P)` per contract; actual schedule and rounding are unverified. Without actual entry and sale quotes, neither +1¢ entry nor −1¢ exit stress can be calculated.

The existing [round 59 protocol](../round_59/FORWARD_PREREG.md) and GET-only [collector](../round_59/collector.py) were not deployed or invoked. Next round should independently harden and test the collector's contract before any eligible capture: precommit a deterministic roster and slot, record an independently witnessed conditional joint forecast, verify official selected-side finality, capture the full-position native bid and depth within a fixed freshness window, account for missing/suspended observations, and grade final settlement with game-connected/date clustering. Git commit dates alone are editable and are not trusted timestamps. Test NBA and NFL separately and in both directions, with fees and price stress; fit any `k` on discovery only and validate independently.

## Scoreboard and original claim

| Sport / market | Model vs native ask log loss and calibration | Paper ROI at actual ask / +1¢ stress |
|---|---|---|
| NBA synthetic two-game survivor / winner | Unknown: no native ask or prequote custody | Unknown |
| NBA and NFL actual survivor combo | Unknown: no eligible bid / forecast pair | Unknown |
| Other sports / market types | Not newly measured | Not newly measured |

New independent 75–<85% / 85–<95% graded legs: **0 / 0**. Round-built 750x+ paper constructs / native-priced / proven +EV / settled / hits: **0 / 0 / 0 / 0 / 0**; whole-day totals are unknown. Gross 750x and 1000x break-even are **0.133333% and 0.100000%**, before costs; the gap to a calibrated joint and actual fill remains unknown. The historical Nov 13–15 mixed-sport selected legs are context only: n=473, model/ask log loss .375/.313, actual/model/ask 89.6%/79.8%/90.6%. A scoreboard entry is in [SCOREBOARD_ENTRY.md](SCOREBOARD_ENTRY.md).

**[OURS, OPEN]** A survivor ticket's product forecast can appear calibrated because marginal forecast error and cross-game residual dependence offset each other; overall joint calibration alone cannot distinguish those explanations. Falsifier: in a separately preregistered, independently timestamped prospective sample, estimate marginal calibration, cross-product residuals, and joint calibration together, both directions, with game-connected/date clustering, native quotes, fee and price-stress accounting, and multiplicity correction. This round's estimates are compatible with several explanations and establish no offset or trading advantage.

For context inventory, 658 then-present top-level prior reports were read programmatically and hashed, not each analyzed in detail; key lane reports were reviewed. Paper only. No bets, orders, RFQs, tickets, venue calls, service modifications, sealed-data reads, file deletion or push. No model change was promoted.
