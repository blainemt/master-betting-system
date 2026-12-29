# Round 27837 — quarterback completion and interception joint probability

## Head-coach review

R27836's lagged offensive-line feature worsened scores against its baseline. The whole sequence of exposed, unpriced historical tests has not proven a betting edge; repeatedly producing more of them is not the same as independent evidence. A substantive individual critique of every earlier round remains unfinished. Six ideas were considered in the [preregistration](PREREG.md); this round selected the idea bank's passing-attempt/completion/interception relationship and tested one fixed joint equation.

## Result

For each appearance-conditioned team-quarterback, use the prior eight recorded appearances (minimum five) to estimate the marginal chance of at least 20 completions and of at least one interception. The baseline multiplies these probabilities. The candidate applies a fixed positive dependence correction, `p*q*(1+0.5*(1-p)*(1-q))`. Its strength is assumed, not estimated, and this is an adaptation of the idea-bank item rather than its exact accounting identity. The events were scored for **1,000 team-quarterback appearances across 541 games**, split evenly across 2024 and 2025. Earlier test-season appearances entered later histories. The sample is already exposed, and selecting a player from recorded participants is not a prospective starter forecast.

| Metric | Independent baseline | Dependence candidate | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.205761 | 0.205223 | −0.000538 | [−0.001900, +0.000796] | 0.4263 |
| Log loss | 0.609502 | 0.604313 | −0.005189 | [−0.009376, −0.001095] | 0.0324 |

The candidate met the registered improvement criterion for log loss, but not for Brier. Intervals are unadjusted percentiles from 5,000 game resamples; Holm covers the two registered loss comparisons only, not the much broader adaptive search. Game clustering does not capture repeated players, teams or weeks, nor uncertainty in choosing the equation. These limitations and the exposed data make this exploratory evidence, not a confirmation of dependence or tradable edge.

The completion marginal averaged **53.58%** versus **54.10%** observed; the interception marginal **46.35%** versus **46.40%**. The joint event occurred **272/1,000 = 27.2%**; the independent baseline averaged **25.12%**, the candidate **27.55%**. No candidate forecast was in the inclusive 70–90% band, so its calibration there is unavailable. Of 112,450 source rows, 108,549 were outside the valid QB criteria; no duplicate player-game or player-week records were removed. Full numeric results are in [results.json](results.json).

## Custody and limits

The [protocol](PREREG.md), [source hashes](inputs.sha256), and [planned look](../../codex_manager/look_ledger/NFL_R27837_QB_COMP_INT_LOOK.jsonl) were committed as `0a23d30c0` before scoring. The [implementation and two synthetic tests](test_study.py) were committed as `a0e506572`; both tests passed, covering prior-only features, duplicate handling, score arithmetic and Holm adjustment. The one-shot runner verified committed preregistration and source hashes before and after scoring. The [scored ledger entry](../../codex_manager/look_ledger/NFL_R27837_QB_COMP_INT_SCORED.jsonl) records this conservatively as the third and final look on the broad overlapping 2024–25 team-QB cohort after R27814 and R27815; its cohort and subsets are closed to further looks. The family is distinct but older unindexed research could overlap.

The data contain no contemporaneous Kalshi asks, verified selection availability, contract settlement mapping, fees, size or fills. Market log loss and paper ROI are unavailable. There is no promotion or live wiring. The as-of coefficient preregistration remains unfit and unscored under its existing 30-slate and coverage gates. No fwd_dec3 gate, sealed outcomes, live database, real-bet files, protected process or placement code was accessed; no orders or bets were placed.

## Scoreboard and parlay readiness

The [separate scoreboard entry](SCOREBOARD_ENTRY.md) records this result without committing unrelated changes already present in the shared scoreboard. No priced 750x+ paper ticket, joint fill-adjusted EV, paper ROI or new ticket hit was produced. Gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x before costs. Disk space was below 25 GB during the round; its own generated files are small, so there was nothing eligible to compress and nothing was deleted.
