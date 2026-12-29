# Round 27839 — joint continuity using recency-weighted marginals

## Head-coach review

R27838 used a listed backup as if it proved actual relief participation. That source error invalidated the intended test. Our long series of exposed, unpriced studies has also failed to demonstrate an executable market edge. R27835's fixed positive-dependence equation improved joint scores, but its report warned that merely lifting underconfident forecasts could explain the gain. This round drills whether the same correction still improves scores using the stronger recency-weighted marginal model from R27834. Six possible directions and the one selected adaptation are in the [preregistration](PREREG.md). Individual substantive critiques of every earlier report remain unfinished.

## Result

For a same-team pair of offensive linemen who actually recorded positive snaps, the event is that both play at least 90% of offensive snaps. Prior appearances provide each player's time-weighted probability; the baseline multiplies them and the candidate applies the previously fixed 0.25 Farlie–Gumbel–Morgenstern correction. Earlier test-season appearances update later predictions. The analysis covers **11,857 pairs in 988 team-games and 534 games** in the exposed 2024 and 2025 seasons. Multiple pairs share players and outcomes. The selected candidate differs from R27835 by using R27834's recency-weighted marginals, with the same dependence equation.

| Metric | Independence baseline | Dependence candidate | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.191724 | 0.190634 | −0.001090 | [−0.001389, −0.000803] | 0.000400 |
| Log loss | 0.569929 | 0.567427 | −0.002502 | [−0.003251, −0.001783] | 0.000400 |

Both comparisons meet the preregistered improvement criterion in this exposed sample. However, baseline average probability was **45.03%**, candidate **45.79%**, and the event occurred **53.23%**. The correction again moves an underconfident aggregate upward, so these comparisons do **not** establish a dependence mechanism or isolate it from marginal miscalibration. The candidate's inclusive 70–90% band contained **1,565 correlated pairs**, forecast **73.25%** versus **83.26%** observed; this descriptive band is not an independent reliability study.

The 5,000-draw bootstrap samples entire games, but does not separately account for repeated players, teams or weeks, input correction, choice of equation after seeing prior results, or the larger adaptive search. Intervals are unadjusted percentile intervals; Holm controls only the two registered loss comparisons. Historical source receipt and correction times are not authenticated. The cohort excludes inactive and zero-snap players and generic `OL` position labels, and it is not a prospective roster. There are no matched native asks, contract terms, fees, depth or fills: market log loss, ask ROI and executable edge are unavailable. No promotion or live wiring.

## Custody and verification

The [protocol](PREREG.md) and [planned ledger record](../../codex_manager/look_ledger/NFL_R27839_OL_PAIR_RECENCY_LOOK.jsonl) were committed as `359ae9b86` before scoring; the [implementation](study.py) and [synthetic checks](test_study.py) were committed as `84c239202`. Three checks passed for prior-only history, pair arithmetic and duplicate rejection, game clustering, score arithmetic and Holm bounds. The one-shot runner verified the earlier helper, all six input hashes, registration, prior look counts, and appearance and pair cohort counts; hashes matched after scoring. [Results](results.json) and the [scored ledger entry](../../codex_manager/look_ledger/NFL_R27839_OL_PAIR_RECENCY_SCORED.jsonl) record the second family look and **third and final sample look**. The sample and its subsets are closed; do not rescore or shift a window to evade the family cap.

The as-of A1/A3/A4 coefficient preregistration remains formally unfit and unscored under its original 30-slate and coverage gates; this does not waive or retire it. No fwd_dec3 gate check, sealed outcomes, live database, real-bet files, placement code or protected process was accessed; no orders or bets were placed.

The [scoreboard entry](SCOREBOARD_ENTRY.md) records the unpriced result separately because the shared scoreboard already contains unrelated working-tree edits. No priced 750x+ ticket, fill-adjusted joint chance, paper ROI or new paper hit was produced. Gross pre-fee fair break-even probabilities are 0.1333% at 750x and 0.1000% at 1000x. Broad regrading was not performed in this one-item round. Disk was under 25 GiB; this round produced no bulky completed derived artifact to compress and deleted nothing.
