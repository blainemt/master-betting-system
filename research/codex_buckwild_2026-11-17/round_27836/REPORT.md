# Round 27836 — offensive-line continuity and team sacks

## Head-coach review

R27835 improved a simple shared-snap equation, but it conditioned on observed participation, used exposed history and lacked prices. It did not establish a betting edge. The repeated unpriced retrospective studies and status-only rounds have not solved the market problem. Substantive individual critiques of every previous round remain unfinished. The [preregistration](PREREG.md) considered six ideas and selected backlog B-INJ-07 / idea-bank round 112 item 8: lagged offensive-line continuity and team sack risk.

## Result

Adding recent line disruption **worsened both registered scores**. For each team, disruption counts changed linemen among the five most-used offensive linemen in its two immediately preceding games. The baseline uses the prior eight games' rate of at least two QB-attributed sacks; the candidate adds disruption. Separate logistic models are trained through 2023 and 2024, then evaluated in 2024 and 2025 respectively. Earlier evaluation-season games enter later histories. The target-game line is not used.

The evaluation contained **1,088 team-games in 544 games**, with 544 team-games in each season. The candidate averaged **65.28%**, the baseline **65.27%**, and the event occurred **64.25%**. The inclusive 70–90% candidate band had **242 team-games**, forecast **71.57%** versus **73.55%** observed; it is a descriptive, selected and correlated slice.

| Metric | Baseline | Candidate | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.224146 | 0.224588 | +0.000442 | [+0.000046, +0.000839] | 0.0496 |
| Log loss | 0.639915 | 0.640913 | +0.000998 | [+0.000122, +0.001879] | 0.0496 |

Lower is better. Both differences favor the baseline after the prespecified two-test Holm correction; neither meets the registered improvement criterion. Intervals are unadjusted percentiles from 5,000 whole-game resamples; they do not separately capture shared weeks, repeated teams, model refitting, source corrections or the wider adaptive search. The fitted disruption log-odds coefficients per changed lineman were **−0.0560** in the 2024 fold and **−0.0037** in the 2025 fold. These are predictive coefficients, not causal effects, and no coefficient confidence interval was estimated. This test does not rule out other continuity or injury mechanisms.

The six-year schedule contained 3,230 team-games; QB-attributed sack counts were available for 3,221 and five-player lineups for 3,122. There were 2,853 eligible team-games across all years after the prior-history requirements. Zero eligible OL duplicate rows and zero invalid QB rows were flagged. The event sums sacks attributed to recorded QBs and is not independently verified as official team sacks. Generic `OL` labels are included, unlike R27834's narrower position scope. Historical source timing, corrections and pregame lineup availability are not authenticated. These seasons and records were exposed in prior research: the folds are chronologically out of fit, not blind validation. Games overlap other NFL studies. No contemporaneous Kalshi asks, fees, depth, fills or settlement terms were matched, so market log loss, ask-based ROI and executable value are unavailable. **No promotion or live wiring.**

## Custody and limits

The [protocol](PREREG.md), [input hashes](inputs.sha256) and [planned ledger entry](../../codex_manager/look_ledger/NFL_R27836_OL_DISRUPTION_LOOK.jsonl) were committed as `6d7200218` before scoring. The [implementation](study.py) and synthetic checks were committed as `f895d60f9`; two tests passed for prior-only construction, missing-lineup exclusion, game clustering and Holm bounds. Hashes matched before and after the one-shot score. [Results](results.json) and the [scored entry](../../codex_manager/look_ledger/NFL_R27836_OL_DISRUPTION_SCORED.jsonl) record the first identified family and sample look; older unindexed work may exist. The runner refuses a second score.

**Data-handling limitation:** `nfl_games.csv` was parsed in full before the 2020–25 filter was applied. Later-season rows in that source may therefore have been read into memory. They were not individually inspected or used in features or scores, but this was broader access than the instruction to avoid sealed-look outcomes allows us to certify. The six player and snap inputs were restricted to 2020–25. No fwd_dec3 gate check was performed; no live database, real-bet file, protected process or placement code was accessed; no bets or orders were placed.

The as-of A1/A3/A4 coefficient preregistration remains formally reported unfit and unscored under its unchanged 30-slate and coverage gates; this does not waive or retire it. The requested prior clock, NHL and player-line reliability work is reported in R27761, R27760 and alt-line lane R74. Broad regrading of settled legs was not performed in this single-item round. The [scoreboard entry](SCOREBOARD_ENTRY.md) records the model-only result; no priced 750x+ ticket, fill-adjusted joint chance or new paper hit was produced. Gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x before costs. Disk was below 25 GiB; this round created no bulky derived files eligible for compression and deleted nothing.
