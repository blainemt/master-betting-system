# Round 27832 — college turnover pressure interaction

## Head-coach review

R27831 found a small improvement from a tempo proxy against an unpriced scoring baseline on exposed data. That is not a betting edge. Prior rounds repeatedly treated recycled historical samples, weak comparators and status checks as progress. A substantive individual critique of every prior round remains unfinished. This round's [preregistration](PREREG.md) considered six possibilities and selected a team-level college adaptation of the idea bank's turnover-burden × opponent-steal interaction. The proxy is not a measured reserve matchup or causal pressure effect.

## Walk-forward result

The interaction **did not improve either forecast score**. Both models use prior team score, opponent points allowed, own and opponent estimated pace, own turnover rate and opponent steal rate. The candidate adds the product of the last two rates. All features use earlier games; regressions and standardization are fitted on earlier encoded seasons, with seasons 2025 and 2026 scored separately. Earlier games within a scored season can update later features. The input seasons were previously exposed, so these forecasts are out-of-fit chronologically but not an independently blinded holdout.

The sample contains **22,724 team-games in 11,362 games**, including 11,308 team-games in season 2025 and 11,416 in 2026. Training folds contained 18,704 and 30,012 team-games. The four source files contained 50,090 rows; 41,428 team-games met the full history requirements across all seasons. Three ambiguous same-day games were excluded; no games had invalid steal fields. The evaluation sample is a subset of R27831's team-score sample, so this is its second registered look.

| Score | Baseline | Candidate | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.20816635 | 0.20817052 | +0.00000417 | [−0.00000691, +0.00001450] | 0.75065 |
| Log loss | 0.60252457 | 0.60253574 | +0.00001117 | [−0.00001463, +0.00003537] | 0.75065 |

Lower loss is better; neither comparison meets the registered negative-difference and Holm-adjusted 5% rule. The intervals are unadjusted percentile intervals from 5,000 resampled whole games; both teams remain together. They do not separately account for teams, dates, parameter refitting, data corrections or the wider adaptive search. This result does not rule out other matchup mechanisms.

The candidate averaged **63.41%** against **62.13%** observed. Its inclusive 70–90% band contained **7,907 team-games**, averaging **78.63%** against **76.97%** observed; this is a correlated, model-selected descriptive slice, not a validated haircut. Retrospective data and estimated possessions do not prove pregame availability or represent tracked possessions. No contemporaneous Kalshi asks, contract terms, fees, depth or fills were joined, so market score, ask-based paper ROI and executable value are unknown. No change is promoted or wired live.

## Custody and checks

The [preregistration](PREREG.md) and [planned look](../../codex_manager/look_ledger/NCAAB_R27832_TURNOVER_STEAL_LOOK.jsonl) were committed in `adc7d441b` before historical outcomes were loaded. The [implementation](study.py) and synthetic tests were committed in `d5db4bed3` before scoring. Three synthetic tests passed for strictly earlier features, opponent matching, bad-game exclusion, whole-game scoring and Holm bounds; the first test run exposed and fixed a missing-column merge before scoring. Input and imported helper hashes matched before analysis, and source hashes matched afterward. The [results](results.json) and [scored ledger record](../../codex_manager/look_ledger/NCAAB_R27832_TURNOVER_STEAL_SCORED.jsonl) record the first identified family look and second overlapping sample look; older unindexed overlapping work cannot be excluded. The one-shot runner refuses to score again.

The [scoreboard entry](SCOREBOARD_ENTRY.md) records the scores and calibration. The shared scoreboard had pre-existing unrelated changes, so this round's entry was appended but those other changes were not staged or committed. No priced 750x+ ticket, joint estimate, fill-adjusted EV, new paper hit or ask-based ROI was produced. Gross fair break-even before costs is 0.1333% at 750x and 0.1000% at 1000x. Broad regrading of all settled paper legs and individual critiques of all past rounds were not completed in this single-item round.

The open A1/A3/A4 as-of coefficient preregistration is formally reported as **unfit and unscored** under its unchanged 30-slate and coverage gates; this does not waive or retire the preregistration. The clock comparison, NHL v2 grade/v3 workload test and player-line reliability proposal already have reports in R27761, R27760 and alt-line R74, respectively. No fwd_dec3 gate check, sealed outcomes, live database, real-bet data, placement code or protected process was accessed; no bets or orders were placed. Free disk was under 25 GB. This round produced no bulky derived files to compress; no files were deleted.
