# Round 27833 — three-point attempts and opponent foul tendency

## Head-coach review

R27832's turnover-by-steal interaction added nothing, and its already-exposed, unpriced historical sample was a weak basis for a betting decision. The repeated recent exercises do not prove a market edge. The substantive individual critique of every previous round remains unfinished. This round's [preregistration](PREREG.md) listed six ideas and selected the idea bank's three-point attempts × opponent fouling hypothesis. The college aggregate box-score interaction is a proxy; it does not measure closeouts or establish how fouls were drawn.

## Walk-forward result

The interaction **did not improve either proper score**. Both models use a team's prior score, its opponent's prior points allowed, both teams' estimated pace, the team's prior three-point attempt share and the opponent's prior foul rate. The candidate adds the product of the last two features. Regressions and standardization are fitted on earlier encoded seasons; 2025 and 2026 are scored separately. Each history uses only earlier eligible games; earlier games within a scored season can update later features. These seasons were previously exposed, so predictions are chronologically out of fit, **not an independently blinded holdout**.

There were **22,724 team-games in 11,362 games**: 11,308 team-games in season 2025 and 11,416 in 2026. The two training folds contained 18,704 and 30,012 team-games. The four input files had 50,090 rows, of which 41,428 had the required histories across all seasons; three ambiguous same-day games were excluded, and no game failed the added three-attempt/foul checks.

| Score | Baseline | Candidate | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.20840442 | 0.20840459 | +0.00000017 | [−0.00000253, +0.00000292] | 1.000 |
| Log loss | 0.60310622 | 0.60310776 | +0.00000154 | [−0.00000494, +0.00000814] | 1.000 |

Lower loss is better. Neither comparison meets the prespecified negative-difference and Holm-adjusted 5% rule. Intervals are unadjusted percentile intervals from 5,000 whole-game bootstrap draws; both teams remain together. The resampling does not separately account for repeated teams, dates, refitting, input corrections or the broader adaptive search. This outcome does not rule out other foul or shot-mix mechanisms.

The candidate averaged **63.85%**, versus **62.13%** observed. Its descriptive inclusive 70–90% band contained **8,074 team-games**, averaging **78.68%** versus **76.81%** observed. This is a selected, correlated slice, not a validated haircut. Retrospective box scores and estimated possessions do not prove actual pregame availability. No contemporaneous Kalshi asks, venue settlement rules, fees, depth or fills were matched, so market loss, ask-based paper ROI and executable value are unknown. No model is promoted or wired live.

## Custody and verification

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/NCAAB_R27833_THREE_FOUL_LOOK.jsonl) were committed in `8ee570d03` before scoring. The implementation was committed in `a23e9e831`; three synthetic tests passed for strictly earlier feature inputs and opponent matching, invalid-game exclusion, and game-cluster scoring with Holm bounds. The first test runner stalled on filesystem I/O; the completed isolated run passed in 126 seconds. The registered source and imported-helper hashes matched before scoring and the source hashes matched afterward. The [results](results.json) and [scored record](../../codex_manager/look_ledger/NCAAB_R27833_THREE_FOUL_SCORED.jsonl) record the first identified family look and **third and final overlapping team-score sample look**. The sample and its subsets are now closed under the three-look rule. Older unindexed overlap cannot be ruled out. The one-shot runner refuses to score again once either result or scored record exists.

The [scoreboard entry](SCOREBOARD_ENTRY.md) records scores and calibration; a short copy was appended to the shared scoreboard without staging its unrelated pre-existing edits. No priced 750x+ ticket, joint estimate, fill-adjusted EV or new paper hit was produced. Gross fair break-even probability before costs is 0.1333% at 750x and 0.1000% at 1000x. Broad regrading of all settled paper legs was not performed in this single-item round.

The prior clock study, NHL v2/v3 work and 70–90% player-line reliability proposal have reports in R27761, R27760 and alt-line R74. The existing as-of A1/A3/A4 coefficient preregistration remains formally reported **unfit and unscored** under its unchanged 30-slate and coverage gates; no gate was waived or preregistration retired. No fwd_dec3 gate check, sealed outcome, live database, real-bet data, placement code or protected process was accessed, and no bets or orders were placed. Free disk was about 8 GiB, below the 25 GB trigger. This round created no bulky derived output to compress; no files were deleted.
